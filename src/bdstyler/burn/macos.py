"""macOS: the burn is done by ``hdiutil burn``, which BDStyler starts and follows.

macOS keeps its optical drives for its own burning engine (DiscRecording): the SCSI commands of
:mod:`.engine` have no simple way to them from a Python program. ``hdiutil`` is the tool of the
system that burns a disc image with that engine. BDStyler starts it with ``-puppetstrings`` —
its progress, one fact per line, made to be read by a program — and shows that progress in its
own window, with the drive, the speed, the check and the ejection that were chosen::

    PERCENT:-1.000000
    MESSAGE:Preparing data for burn
    PERCENT:12.345678

The image is burned as it is (no partition map added, no hybrid file system made of it) and the
disc is closed for good. The disc is not examined beforehand: hdiutil asks for one and checks
it itself, which is why :meth:`HdiutilBackend.disc` knows nothing (:attr:`.DiscState.UNKNOWN`).
A rewritable disc that holds data is erased (``-erase``) only when the user asked for it
(:attr:`.BurnOptions.overwrite`: ``--overwrite`` on the command line).

For the same reason a disc cannot be read back without burning it: :meth:`HdiutilBackend.verify`
says so. ``-verifyburn`` checks a burn, never a disc that was burned before.

A stop is a Ctrl+C sent to hdiutil, as in a terminal; one that does not obey is ended.

Never tried on a Mac with a burner: BDStyler's own trials were made on Windows. What is read
of hdiutil is read with tolerance (an unknown line is kept for the journal, never fatal), and
"Burn with the tool of the system" stays there, which opens hdiutil in a Terminal window.

Nothing here needs macOS to be tested: the tests replace the search of the program and its
start. No Qt import.
"""

from __future__ import annotations

import contextlib
import logging
import queue
import re
import shutil
import signal
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import IO, Protocol

from bdstyler.i18n import tr
from bdstyler.tasks import TaskContext

from .job import (
    BD_1X_BYTES,
    FASTEST_KBPS,
    PRUDENT_KBPS,
    BurnCancelled,
    BurnError,
    BurnOptions,
    BurnReport,
    Disc,
    DiscState,
    Drive,
    VerifyReport,
)
from .system_tool import system_environment

__all__ = [
    "HdiutilBackend",
    "Process",
    "burn_command",
    "parse_devices",
    "parse_progress",
    "speed_argument",
]

_LOG = logging.getLogger(__name__)

#: Seconds between two looks at a stop request while hdiutil says nothing.
_POLL = 0.25
#: Seconds given to hdiutil to stop after a Ctrl+C, then after being told to end.
_INTERRUPT_PATIENCE, _END_PATIENCE = 30.0, 5.0
#: Seconds given to ``hdiutil burn -list``.
_LIST_TIMEOUT = 20.0
#: Lines of hdiutil kept to explain a failure.
_KEPT_LINES = 6

#: " 1  HL-DT-ST BD-RE BU40N": a burner of ``hdiutil burn -list``.
_NUMBERED = re.compile(r"^\s*(\d+)\s*[:.)]?\s+(\S.*)$")
#: "IOService:/…", "IODeviceTree:/…": the path that ``-device`` takes.
_REGISTRY_PATH = re.compile(r"^\s*(\w+:/\S.*)$")


class Process(Protocol):
    """What is needed of a started program (``subprocess.Popen``)."""

    stdout: IO[str] | None

    def poll(self) -> int | None: ...

    def wait(self, timeout: float | None = None) -> int: ...

    def send_signal(self, sig: int) -> None: ...

    def terminate(self) -> None: ...

    def kill(self) -> None: ...


#: Starts a program whose output is read line by line.
Start = Callable[[Sequence[str]], Process]
#: Runs a program to its end: its return code and what it wrote.
Run = Callable[[Sequence[str]], tuple[int, str]]
#: Full path of a program of the PATH, or ``None`` (``shutil.which``).
Which = Callable[[str], str | None]


def parse_devices(text: str) -> list[Drive]:
    """The burners that ``hdiutil burn -list`` names: a numbered line that says who the burner
    is, then the line of its path in the registry of the system.

    A path without a numbered line before it is still a burner; a numbered line without a path
    is not one that can be chosen.
    """
    drives: list[Drive] = []
    name = ""
    for line in text.splitlines():
        path = _REGISTRY_PATH.match(line)
        if path is not None:
            address = path.group(1).strip()
            drives.append(Drive(address=address, name=name or address.rsplit("/", 1)[-1]))
            name = ""
            continue
        numbered = _NUMBERED.match(line)
        if numbered is not None:
            name = " ".join(numbered.group(2).split())
    return drives


def speed_argument(kbps: int | None, factor: float | None = None) -> str:
    """What ``-speed`` takes for a speed: a whole multiple of the nominal one, or "max". The
    multiple that ``--speed`` names (``factor``) goes as it is: ``hdiutil`` counts it on the disc
    it holds, BD or DVD.
    """
    if kbps is None and factor is not None:
        return str(max(1, int(factor + 0.1)))
    if kbps is None:
        kbps = PRUDENT_KBPS
    if kbps >= FASTEST_KBPS:
        return "max"
    return str(max(1, int(kbps * 1000 / BD_1X_BYTES + 0.1)))


def burn_command(program: str, image: Path, drive: Drive, options: BurnOptions) -> list[str]:
    """The command that makes hdiutil burn ``image`` as it is, and say its progress."""
    command = [
        program,
        "burn",
        "-puppetstrings",
        "-noaddpmap",
        "-nosynthesize",
        "-forceclose",
        "-speed",
        speed_argument(options.speed, options.factor),
        "-verifyburn" if options.verify else "-noverifyburn",
        "-eject" if options.eject else "-noeject",
    ]
    if options.overwrite:
        command.append("-erase")
    if drive.address:
        command += ["-device", drive.address]
    return [*command, str(image)]


def parse_progress(line: str) -> tuple[str, float | str] | None:
    """A line of ``-puppetstrings``: ``("percent", 12.3)`` (negative: hdiutil cannot tell),
    ``("message", "Writing track")``, or ``None`` for anything else."""
    kind, colon, value = line.strip().partition(":")
    if not colon:
        return None
    if kind == "PERCENT":
        try:
            return "percent", float(value)
        except ValueError:
            return None
    if kind == "MESSAGE":
        return ("message", value.strip()) if value.strip() else None
    return None


def _start(command: Sequence[str]) -> Process:
    return subprocess.Popen(
        list(command),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=system_environment(),
    )


def _run(command: Sequence[str]) -> tuple[int, str]:
    done = subprocess.run(
        list(command),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=system_environment(),
        timeout=_LIST_TIMEOUT,
        check=False,
    )
    return done.returncode, done.stdout


class HdiutilBackend:
    """Burns with ``hdiutil`` (see the module); ``which``, ``run`` and ``start`` are replaced
    by the tests."""

    def __init__(
        self,
        *,
        which: Which = shutil.which,
        run: Run | None = None,
        start: Start | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._which = which
        self._run = run
        self._start = start
        self._clock = clock

    def drives(self) -> list[Drive]:
        program = self._which("hdiutil")
        if program is None:
            return []
        try:
            code, text = (self._run or _run)([program, "burn", "-list"])
        except (OSError, subprocess.SubprocessError) as exc:
            _LOG.warning("hdiutil burn -list: %s", exc)
            return []
        drives = parse_devices(text) if code == 0 else []
        if not drives:
            _LOG.info("hdiutil burn -list (code %d) names no burner: %s", code, text.strip())
        return drives

    def disc(self, drive: Drive) -> Disc:
        return Disc(DiscState.UNKNOWN)

    def burn(
        self,
        image: Path,
        drive: Drive,
        options: BurnOptions,
        context: TaskContext | None = None,
    ) -> BurnReport:
        try:
            size = image.stat().st_size
        except OSError as exc:
            raise BurnError(
                tr("L'image « {path} » est illisible : {error}").format(
                    path=image, error=exc.strerror or exc
                )
            ) from exc
        program = self._which("hdiutil")
        if program is None:
            raise BurnError(tr("hdiutil, l'outil de gravure de macOS, est introuvable."))
        command = burn_command(program, image.absolute(), drive, options)
        _LOG.info("%s", " ".join(command))
        started = self._clock()
        try:
            process = (self._start or _start)(command)
        except OSError as exc:
            raise BurnError(
                tr("Impossible de lancer « {name} » : {error}").format(
                    name="hdiutil", error=exc.strerror or exc
                )
            ) from exc
        follower = _Follower(process, context, self._clock)
        code = follower.follow()
        if follower.stopped:
            raise BurnCancelled(written=follower.acted, complete=False)
        if code != 0:
            detail = " ".join(follower.said) or tr("aucune explication")
            _LOG.error("hdiutil ended with code %d: %s", code, detail)
            raise BurnError(
                tr("hdiutil n'a pas gravé le disque (code {code}) : {detail}").format(
                    code=code, detail=detail
                ),
                written=follower.acted,
            )
        seconds = self._clock() - started
        report = BurnReport(
            drive=drive,
            size=size,
            write_seconds=seconds,
            total_seconds=seconds,
            verified=True if options.verify else None,
            ejected=options.eject,
        )
        if context is not None and context.progress is not None:
            context.progress(report.summary(), 1.0)
        return report

    def verify(
        self,
        image: Path,
        drive: Drive,
        context: TaskContext | None = None,
        *,
        eject: bool = False,
    ) -> VerifyReport:
        raise BurnError(
            tr(
                "macOS ne relit pas un disque sans le graver : hdiutil ne vérifie un disque que "
                "pendant la gravure, quand la vérification est demandée."
            )
        )


class _Follower:
    """Reads what hdiutil says, tells the progress, and stops it when asked."""

    def __init__(
        self, process: Process, context: TaskContext | None, clock: Callable[[], float]
    ) -> None:
        self._process = process
        self._context = context
        self._clock = clock
        self._message = tr("Gravure par hdiutil…")
        self._fraction = 0.0
        #: hdiutil began to act on the disc: a disc that is written once is not blank any more.
        self.acted = False
        #: The burn was stopped at the user's request.
        self.stopped = False
        #: The last lines that were no progress: what explains a failure.
        self.said: list[str] = []

    def follow(self) -> int:
        """Follows hdiutil to its end; its return code."""
        lines: queue.Queue[str | None] = queue.Queue()
        reader = threading.Thread(
            target=_read, args=(self._process.stdout, lines), name="hdiutil-output", daemon=True
        )
        reader.start()
        self._tell()
        deadline: float | None = None  # when an interrupted hdiutil is not waited for any more
        while True:
            try:
                line = lines.get(timeout=_POLL)
            except queue.Empty:
                line = ""
            if line is None:
                break
            if line:
                self._take(line)
            if deadline is not None:
                if self._clock() >= deadline:
                    _LOG.warning("hdiutil does not stop: it is ended")
                    break
            elif self._stop_requested():
                # Ctrl+C, as in a terminal: hdiutil stops its burn and says so
                _LOG.info("burn stopped by the user: hdiutil is interrupted")
                self.stopped = True
                with contextlib.suppress(OSError, ValueError):
                    self._process.send_signal(signal.SIGINT)
                deadline = self._clock() + _INTERRUPT_PATIENCE
        return self._end()

    def _stop_requested(self) -> bool:
        context = self._context
        return context is not None and context.cancel is not None and context.cancel()

    def _tell(self) -> None:
        context = self._context
        if context is not None and context.progress is not None:
            context.progress(self._message, self._fraction)

    def _take(self, line: str) -> None:
        fact = parse_progress(line)
        if fact is None:
            text = line.strip()
            if text:
                _LOG.info("hdiutil: %s", text)
                self.said = [*self.said, text][-_KEPT_LINES:]
                self._message = text
                self._tell()
            return
        kind, value = fact
        if kind == "percent":
            assert isinstance(value, float)
            if value >= 0:
                if value > 0:
                    self.acted = True
                self._fraction = min(1.0, value / 100)
                self._tell()
            return
        assert isinstance(value, str)
        _LOG.info("hdiutil: %s", value)
        self._message = value
        self._tell()

    def _end(self) -> int:
        """The return code of hdiutil; one that is still there after its output ended, or
        after it was interrupted in vain, is told to end, then killed."""
        process = self._process
        if process.poll() is None:
            try:
                return process.wait(timeout=_END_PATIENCE)
            except subprocess.TimeoutExpired:
                pass
            with contextlib.suppress(OSError):
                process.terminate()
            try:
                return process.wait(timeout=_END_PATIENCE)
            except subprocess.TimeoutExpired:
                pass
            with contextlib.suppress(OSError):
                process.kill()
        return process.wait()


def _read(stream: IO[str] | None, lines: queue.Queue[str | None]) -> None:
    """Puts the lines of ``stream`` in the queue, then ``None`` at its end."""
    try:
        if stream is not None:
            for line in stream:
                lines.put(line)
    except (OSError, ValueError):
        pass
    finally:
        lines.put(None)
