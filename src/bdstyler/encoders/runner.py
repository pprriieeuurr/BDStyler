"""Running an external program, cancellable, reading its output as it comes.

``subprocess.run`` waits for the program to end: impossible to show the progress of a
two-hour encode, or to stop it midway. :func:`run_process`:

* starts the program with ``Popen`` and an **argument list** (never a shell), without
  standard input and, on Windows, without opening a console window;
* reads its standard output **line by line** in a dedicated thread and passes each line to
  the ``on_line`` callback *in the calling thread* (the one running the task): the callback
  therefore need not protect itself from concurrent access;
* keeps the **tail** of its error output (the last lines: the useful message of a failure),
  also drained by a dedicated thread so that the program never blocks on a full pipe, and
  offers each of those lines to an optional ``stderr_sink`` first (what some programs report
  there is data, not a failure: the detectors of ffmpeg write their findings to its log);
* polls ``cancel`` several times a second: on request, the program is stopped
  (``terminate``, then ``kill`` if it lingers) and :class:`~bdstyler.tasks.OperationCancelled`
  is raised. An exception raised by ``on_line`` likewise stops the program before being
  propagated: no process is ever left behind in the background.

:func:`run_capture` is the other way to run a program: the standard output is not text to
follow but **bytes to keep** (a picture), read whole, within a time limit and, like the above,
cancellable.

No Qt import: the interface adapts these callbacks to its signals (``gui/compile_dialog.py``).
"""

from __future__ import annotations

import contextlib
import queue
import subprocess
import sys
import threading
import time
from collections import deque
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from bdstyler.i18n import tr
from bdstyler.tasks import BackendUnavailableError, CancelCheck, OperationCancelled, ToolError

__all__ = [
    "CaptureResult",
    "LineCallback",
    "ProcessError",
    "ProcessResult",
    "ProcessTimeout",
    "StderrSink",
    "run_capture",
    "run_process",
    "timed_out",
]

#: Receives each line of the standard output, without its line break.
LineCallback = Callable[[str], None]
#: Receives each line of the error output, without its line break, in the thread that reads
#: it; says whether it kept the line for itself (then it is not part of the tail of a failure).
StderrSink = Callable[[str], bool]

#: On Windows, no black console for each program started from the interface.
_CREATION_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
#: Seconds given to a program that was killed for its pipes to close: a grandchild that inherited
#: them (a wrapper script) keeps them open, and nothing may wait for it.
_REAP_TIMEOUT = 5.0


@dataclass(frozen=True, slots=True)
class ProcessResult:
    returncode: int
    #: Last lines of the error output (empty if the program reported nothing).
    stderr_tail: str


@dataclass(frozen=True, slots=True)
class CaptureResult:
    returncode: int
    #: The whole standard output, as the program wrote it.
    stdout: bytes
    #: Last non-empty lines of the error output (empty if the program reported nothing).
    stderr_tail: str


class ProcessError(ToolError):
    """The program ended with a non-zero return code."""

    def __init__(self, message: str, *, returncode: int, stderr_tail: str) -> None:
        super().__init__(message)
        self.returncode = returncode
        self.stderr_tail = stderr_tail


class ProcessTimeout(ToolError):
    """The program did not end within its time limit and was stopped."""


def run_process(
    command: Sequence[str | Path],
    *,
    on_line: LineCallback | None = None,
    cancel: CancelCheck | None = None,
    check: bool = True,
    cwd: Path | None = None,
    poll_interval: float = 0.1,
    stderr_lines: int = 30,
    stderr_sink: StderrSink | None = None,
    grace_period: float = 5.0,
) -> ProcessResult:
    """Runs ``command`` until it ends, is canceled or ``on_line`` raises an error.

    ``check``: raise :class:`ProcessError` if the return code is not zero (otherwise, the
    result gives it). ``poll_interval``: maximum delay (s) between two checks of ``cancel``.
    ``grace_period``: delay (s) given to the program to stop before ``kill``.

    ``stderr_sink`` gets each line of the error output (a plain function call, from the thread
    that drains the pipe: not the calling one, so it must not raise, and what it shares with the
    caller is read once the program has ended). A line it returns ``True`` for is its own: it
    is left out of the ``stderr_lines`` last ones that explain a failure.
    """
    arguments = [str(argument) for argument in command]
    if not arguments:
        raise ValueError(tr("La commande est vide."))
    name = Path(arguments[0]).name
    try:
        process = subprocess.Popen(
            arguments,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            encoding="utf-8",  # tools' output: UTF-8 whatever the system language
            errors="replace",
            creationflags=_CREATION_FLAGS,
        )
    except OSError as exc:
        raise BackendUnavailableError(
            tr("Impossible de lancer « {name} » : {error}").format(name=name, error=exc)
        ) from exc

    lines: queue.Queue[str | None] = queue.Queue()  # None: the standard output is closed
    tail: deque[str] = deque(maxlen=stderr_lines)

    def pump_stdout() -> None:
        _read_lines(process.stdout, lines.put)
        lines.put(None)

    def keep_in_tail(line: str) -> None:
        if stderr_sink is None or not stderr_sink(line):
            tail.append(line)

    readers = [
        threading.Thread(target=pump_stdout, name=f"{name}-stdout", daemon=True),
        threading.Thread(
            target=_read_lines, args=(process.stderr, keep_in_tail), name=f"{name}-stderr",
            daemon=True,
        ),
    ]  # fmt: skip
    for reader in readers:
        reader.start()
    try:
        returncode = _follow(process, lines, on_line, cancel, poll_interval)
    except BaseException:
        _stop(process, grace_period)
        raise
    finally:
        for reader, stream in zip(readers, (process.stdout, process.stderr), strict=True):
            reader.join(timeout=grace_period)
            # a reader still blocked (pipe inherited by a grandchild) keeps its stream: closing
            # it from this thread would wait for its read to end
            if stream is not None and not reader.is_alive():
                stream.close()

    result = ProcessResult(returncode=returncode, stderr_tail="\n".join(tail))
    if check and returncode != 0:
        if cancel is not None and cancel():
            # A stop asked meanwhile: Ctrl+C in a terminal also reaches the program (same
            # process group, POSIX), which stops by itself, in error. Not a failure.
            raise OperationCancelled
        detail = tail[-1] if tail else tr("aucun message")
        raise ProcessError(
            tr("« {name} » s'est arrêté en erreur (code {returncode}) : {detail}").format(
                name=name, returncode=returncode, detail=detail
            ),
            returncode=returncode,
            stderr_tail=result.stderr_tail,
        )
    return result


def timed_out(program: str | Path, seconds: float) -> ProcessTimeout:
    """The error of a program that did not end within ``seconds`` and was stopped."""
    return ProcessTimeout(
        tr("« {name} » n'a pas terminé en {seconds:g} s : il a été arrêté.").format(
            name=Path(program).name, seconds=seconds
        )
    )


def run_capture(
    command: Sequence[str | Path],
    *,
    timeout: float,
    cancel: CancelCheck | None = None,
    poll_interval: float = 0.05,
    tail_lines: int = 6,
) -> CaptureResult:
    """Runs ``command`` and returns its whole standard output, as bytes.

    The program starts as in :func:`run_process` (argument list, no standard input, no console
    on Windows). Whatever its return code, the result is returned: the caller decides what a
    failure is. ``timeout``: seconds the program may run; ``cancel`` is polled every
    ``poll_interval`` seconds. When the time is up, a stop is asked, or anything else
    interrupts the wait, the program is killed (it is a short job whose partial output is
    worthless) and :class:`ProcessTimeout` or :class:`~bdstyler.tasks.OperationCancelled` is
    raised: no process is ever left behind. The error output is read meanwhile, so that the
    program never blocks on a full pipe; ``tail_lines`` of it are kept.
    """
    arguments = [str(argument) for argument in command]
    if not arguments:
        raise ValueError(tr("La commande est vide."))
    name = Path(arguments[0]).name
    try:
        process = subprocess.Popen(
            arguments,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=_CREATION_FLAGS,
        )
    except OSError as exc:
        raise BackendUnavailableError(
            tr("Impossible de lancer « {name} » : {error}").format(name=name, error=exc)
        ) from exc

    deadline = time.monotonic() + timeout
    try:
        while True:
            try:
                # output already read is kept when the wait times out: nothing is lost
                stdout, stderr = process.communicate(timeout=poll_interval)
                break
            except subprocess.TimeoutExpired:
                if cancel is not None and cancel():
                    raise OperationCancelled from None
                if time.monotonic() >= deadline:
                    raise timed_out(name, timeout) from None
    except BaseException:
        _kill(process)
        raise

    lines = [line.rstrip() for line in stderr.decode("utf-8", errors="replace").splitlines()]
    tail = "\n".join([line for line in lines if line][-tail_lines:])
    return CaptureResult(returncode=process.returncode, stdout=stdout, stderr_tail=tail)


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #
def _kill(process: subprocess.Popen[bytes]) -> None:
    """Kills the program, reaps it, and collects what is left (its pipes close with it)."""
    process.kill()
    process.wait()
    # a grandchild holding the pipes open: the program is dead, which is what matters
    with contextlib.suppress(subprocess.TimeoutExpired):
        process.communicate(timeout=_REAP_TIMEOUT)


def _follow(
    process: subprocess.Popen[str],
    lines: queue.Queue[str | None],
    on_line: LineCallback | None,
    cancel: CancelCheck | None,
    poll_interval: float,
) -> int:
    """Relays the standard output until it is closed, then waits for the program to end."""
    while True:
        if cancel is not None and cancel():
            raise OperationCancelled
        try:
            line = lines.get(timeout=poll_interval)
        except queue.Empty:
            continue
        if line is None:
            break
        if on_line is not None:
            on_line(line)
    while True:  # output closed: the program is ending (usually, it already has)
        try:
            return process.wait(timeout=poll_interval)
        except subprocess.TimeoutExpired:
            if cancel is not None and cancel():
                raise OperationCancelled from None


def _read_lines(stream: Iterable[str] | None, sink: Callable[[str], None]) -> None:
    """Passes each line of ``stream`` to ``sink`` until the end of the stream."""
    if stream is None:
        return
    try:
        for line in stream:
            sink(line.rstrip("\r\n"))
    except (OSError, ValueError):  # pipe closed while reading: the program was forcibly stopped
        return


def _stop(process: subprocess.Popen[str], grace_period: float) -> None:
    """Stops the program: politely first, by force if it does not stop in time."""
    if process.poll() is not None:
        return
    process.terminate()  # Windows: immediate stop; POSIX: SIGTERM (ffmpeg stops cleanly)
    try:
        process.wait(timeout=grace_period)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
