"""Process launcher: output line by line or captured whole, errors, cancellation — with real
processes.

The programs started are small Python scripts (``sys.executable -c …``): they exist on every
test machine and behave as asked (write, fail, linger).
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from bdstyler.encoders import runner
from bdstyler.encoders.runner import (
    CaptureResult,
    ProcessError,
    ProcessResult,
    ProcessTimeout,
    run_capture,
    run_process,
    timed_out,
)
from bdstyler.tasks import BackendUnavailableError, OperationCancelled

#: The real class, kept before the ``spawned`` fixture (``conftest.py``) replaces
#: ``subprocess.Popen``: its methods are what some tests replace.
REAL_POPEN = subprocess.Popen


def python(code: str, *arguments: str) -> list[str]:
    """Command that runs ``code`` in a fresh, isolated interpreter that writes UTF-8 like
    ffmpeg: ``-X utf8``, because before Python 3.15 a pipe gets the Windows ANSI encoding.
    """
    return [sys.executable, "-I", "-X", "utf8", "-c", code, *arguments]


class TestOutput:
    def test_lines_arrive_in_order_without_their_line_breaks(self) -> None:
        lines: list[str] = []
        # raw bytes: Windows and Unix line endings mixed, last line without an ending
        code = "import sys; sys.stdout.buffer.write(b'un\\r\\ndeux\\ntrois')"
        result = run_process(python(code), on_line=lines.append)
        assert lines == ["un", "deux", "trois"]
        assert result == ProcessResult(returncode=0, stderr_tail="")

    def test_utf8_output_is_decoded_whatever_the_system_language(self) -> None:
        lines: list[str] = []
        code = "import sys; sys.stdout.buffer.write('é → ✓\\n'.encode('utf-8'))"
        run_process(python(code), on_line=lines.append)
        assert lines == ["é → ✓"]

    def test_only_the_end_of_the_error_output_is_kept(self) -> None:
        code = "import sys\nfor n in range(50): print(f'erreur {n}', file=sys.stderr)"
        result = run_process(python(code), stderr_lines=3)
        assert result.stderr_tail == "erreur 47\nerreur 48\nerreur 49"

    def test_a_chatty_error_output_never_blocks_the_program(self) -> None:
        # far more than a pipe holds: without a dedicated reader, the program would block
        code = "import sys\nfor n in range(20000): print('x' * 100, file=sys.stderr)\nprint('fin')"
        lines: list[str] = []
        run_process(python(code), on_line=lines.append)
        assert lines == ["fin"]

    def test_each_line_of_the_error_output_goes_to_the_sink(self) -> None:
        # raw bytes: the three kinds of line end, the last line without one
        code = "import sys; sys.stderr.buffer.write(b'un\\rdeux\\r\\ntrois\\nquatre')"
        seen: list[str] = []

        def sink(line: str) -> bool:
            seen.append(line)
            return False

        result = run_process(python(code), stderr_sink=sink)
        assert seen == ["un", "deux", "trois", "quatre"]
        assert result.stderr_tail == "un\ndeux\ntrois\nquatre"  # a sink that refuses keeps all

    def test_a_line_that_the_sink_keeps_is_not_in_the_tail_of_a_failure(self) -> None:
        code = (
            "import sys\n"
            "for line in ('[detector] found 1', 'vrai souci', '[detector] found 2', 'fin'):\n"
            "    print(line, file=sys.stderr)\n"
            "sys.exit(3)"
        )
        kept: list[str] = []

        def sink(line: str) -> bool:
            if line.startswith("[detector]"):
                kept.append(line)
                return True
            return False

        with pytest.raises(ProcessError) as error:
            run_process(python(code), stderr_sink=sink)
        assert kept == ["[detector] found 1", "[detector] found 2"]
        assert error.value.returncode == 3
        assert error.value.stderr_tail == "vrai souci\nfin"

    def test_the_sink_runs_in_the_thread_that_reads_the_pipe(self) -> None:
        threads: list[str] = []

        def sink(line: str) -> bool:
            threads.append(threading.current_thread().name)
            return True

        run_process(python("import sys; print('x', file=sys.stderr)"), stderr_sink=sink)
        assert len(threads) == 1
        assert threads[0].endswith("-stderr") and threads[0] != threading.main_thread().name

    def test_a_chatty_error_output_never_blocks_the_program_with_a_sink_either(self) -> None:
        code = "import sys\nfor n in range(20000): print('x' * 100, file=sys.stderr)"
        count: list[str] = []

        def sink(line: str) -> bool:
            count.append(line)
            return True

        result = run_process(python(code), stderr_sink=sink)
        assert len(count) == 20000
        assert result.stderr_tail == ""

    def test_the_program_reads_nothing_from_us(self) -> None:
        lines: list[str] = []
        run_process(python("import sys; print(len(sys.stdin.read()))"), on_line=lines.append)
        assert lines == ["0"]  # empty standard input: never waits for input

    def test_arguments_are_never_interpreted_by_a_shell(self) -> None:
        lines: list[str] = []
        tricky = 'a & echo injecté | "b" ; $HOME %PATH%'
        run_process(python("import sys; print(sys.argv[1])", tricky), on_line=lines.append)
        assert lines == [tricky]


class TestFailures:
    def test_a_non_zero_exit_raises_with_the_last_error_line(self) -> None:
        code = (
            "import sys; print('détail', file=sys.stderr); print('boom', file=sys.stderr); "
            "sys.exit(3)"
        )
        with pytest.raises(ProcessError, match=r"\(code 3\) : boom") as error:
            run_process(python(code))
        assert error.value.returncode == 3 and error.value.stderr_tail == "détail\nboom"

    def test_check_false_returns_the_code_instead(self) -> None:
        result = run_process(python("raise SystemExit(4)"), check=False)
        assert result.returncode == 4

    def test_an_unknown_program_is_unavailable(self) -> None:
        with pytest.raises(BackendUnavailableError, match="programme-qui-n-existe-pas"):
            run_process(["programme-qui-n-existe-pas-bdstyler"])

    def test_an_empty_command_is_refused(self) -> None:
        with pytest.raises(ValueError, match="vide"):
            run_process([])


class TestCancel:
    LONG = "import sys, time\nprint('prêt', flush=True)\ntime.sleep(60)"

    def test_cancel_stops_a_running_program_at_once(
        self, spawned: list[subprocess.Popen[str]]
    ) -> None:
        ready: list[str] = []
        started = time.monotonic()
        with pytest.raises(OperationCancelled):
            run_process(python(self.LONG), on_line=ready.append, cancel=lambda: bool(ready))
        assert time.monotonic() - started < 10  # and not the program's 60 s
        assert ready == ["prêt"]
        (process,) = spawned
        assert process.poll() is not None  # the program is no longer running

    def test_a_program_ending_in_error_after_a_stop_request_is_cancelled(
        self, spawned: list[subprocess.Popen[str]]
    ) -> None:
        # Ctrl+C in a terminal also reaches the program, which stops by itself, in error: the
        # stop asked meanwhile wins over its exit code
        with pytest.raises(OperationCancelled):
            run_process(
                python("raise SystemExit(255)"), cancel=lambda: spawned[0].poll() is not None
            )

    def test_cancel_works_even_when_the_program_writes_nothing(
        self, spawned: list[subprocess.Popen[str]]
    ) -> None:
        deadline = time.monotonic() + 0.3
        with pytest.raises(OperationCancelled):
            run_process(
                python("import time; time.sleep(60)"), cancel=lambda: time.monotonic() > deadline
            )
        assert spawned[0].poll() is not None

    def test_an_error_in_the_line_callback_stops_the_program(
        self, spawned: list[subprocess.Popen[str]]
    ) -> None:
        code = (
            "import time\nn = 0\nwhile True:\n"
            "    n += 1\n    print(n, flush=True)\n    time.sleep(0.01)"
        )
        seen: list[str] = []

        def on_line(line: str) -> None:
            seen.append(line)
            if len(seen) == 3:
                raise RuntimeError("le rappel a échoué")

        with pytest.raises(RuntimeError, match="le rappel a échoué"):
            run_process(python(code), on_line=on_line)
        assert seen == ["1", "2", "3"] and spawned[0].poll() is not None

    def test_a_stubborn_program_is_killed_after_the_grace_period(
        self, spawned: list[subprocess.Popen[str]], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # "terminate" has no effect (program that ignores SIGTERM): "kill" takes over
        killed: list[bool] = []
        monkeypatch.setattr(REAL_POPEN, "terminate", lambda self: None)
        real_kill = REAL_POPEN.kill

        def kill(self: subprocess.Popen[str]) -> None:
            killed.append(True)
            real_kill(self)

        monkeypatch.setattr(REAL_POPEN, "kill", kill)
        ready: list[str] = []
        with pytest.raises(OperationCancelled):
            run_process(
                python(self.LONG),
                on_line=ready.append,
                cancel=lambda: bool(ready),
                grace_period=0.2,
            )
        assert killed == [True] and spawned[0].poll() is not None


class TestCapture:
    """``run_capture``: the standard output is bytes to keep, whole."""

    def test_the_whole_output_comes_back_intact_with_the_end_of_the_error_output(self) -> None:
        # 2.5 MB of every byte value (far more than a pipe holds), then 4 error lines, one of
        # them blank, with Windows line endings, and an error code
        code = (
            "import sys\n"
            "sys.stdout.buffer.write(bytes(range(256)) * 10_000)\n"
            "sys.stderr.buffer.write(b'un\\r\\n\\r\\ndeux\\r\\ntrois\\nquatre\\n')\n"
            "sys.exit(3)"
        )
        result = run_capture(python(code), timeout=30, tail_lines=2)
        assert result == CaptureResult(3, bytes(range(256)) * 10_000, "trois\nquatre")

    def test_no_error_output_gives_an_empty_tail(self) -> None:
        result = run_capture(python("print('ok')"), timeout=30)
        assert result == CaptureResult(
            0, b"ok" + (b"\r\n" if sys.platform == "win32" else b"\n"), ""
        )

    def test_the_error_output_is_decoded_leniently(self) -> None:
        code = "import sys; sys.stderr.buffer.write(b'caf\\xc3\\xa9 \\xff fin')"
        assert run_capture(python(code), timeout=30).stderr_tail == "café � fin"

    def test_what_arrives_while_waiting_is_kept(self) -> None:
        # the output comes in two halves, a pause apart: the polls in between lose nothing
        code = (
            "import sys, time\n"
            "sys.stdout.buffer.write(b'a' * 1_000_000); sys.stdout.buffer.flush()\n"
            "time.sleep(0.3)\n"
            "sys.stdout.buffer.write(b'b' * 1_000_000)"
        )
        result = run_capture(python(code), timeout=30, poll_interval=0.01)
        assert result.stdout == b"a" * 1_000_000 + b"b" * 1_000_000

    def test_the_program_reads_nothing_from_us(self) -> None:
        result = run_capture(python("import sys; print(len(sys.stdin.read()), end='')"), timeout=30)
        assert result.stdout == b"0"

    def test_a_program_that_outlasts_its_time_is_killed(
        self, spawned: list[subprocess.Popen[str]]
    ) -> None:
        started = time.monotonic()
        with pytest.raises(ProcessTimeout, match=r"n'a pas terminé en 0\.3 s"):
            run_capture(python("import time; time.sleep(30)"), timeout=0.3)
        assert time.monotonic() - started < 10  # and not the program's 30 s
        (process,) = spawned
        assert process.poll() is not None  # the program is no longer running

    def test_the_timeout_error_names_the_program_and_the_time(self) -> None:
        error = timed_out(Path("dossier") / "ffmpeg.exe", 30)
        assert isinstance(error, ProcessTimeout)
        assert str(error) == "« ffmpeg.exe » n'a pas terminé en 30 s : il a été arrêté."
        assert str(timed_out("ffmpeg", 2.5)) == (
            "« ffmpeg » n'a pas terminé en 2.5 s : il a été arrêté."
        )

    def test_cancel_kills_the_program_at_once(self, spawned: list[subprocess.Popen[str]]) -> None:
        deadline = time.monotonic() + 0.2
        started = time.monotonic()
        with pytest.raises(OperationCancelled):
            run_capture(
                python("import time; time.sleep(30)"),
                timeout=60,
                cancel=lambda: time.monotonic() > deadline,
            )
        assert time.monotonic() - started < 10
        assert spawned[0].poll() is not None

    def test_an_error_of_the_cancel_check_kills_the_program_too(
        self, spawned: list[subprocess.Popen[str]]
    ) -> None:
        def broken() -> bool:
            raise RuntimeError("la vérification a échoué")

        with pytest.raises(RuntimeError, match="la vérification a échoué"):
            run_capture(python("import time; time.sleep(30)"), timeout=60, cancel=broken)
        assert spawned[0].poll() is not None

    def test_a_grandchild_holding_the_pipes_does_not_stall_the_stop(
        self,
        spawned: list[subprocess.Popen[str]],
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        # a wrapper script: the program killed has started another one that keeps the pipes open
        # for 30 s; waiting for it to close them would make the stop as long as that
        monkeypatch.setattr(runner, "_REAP_TIMEOUT", 0.2)
        marker = tmp_path / "grandchild.pid"
        code = (
            "import subprocess, sys, time\n"
            "sleeper = 'import time; time.sleep(30)'\n"
            "grandchild = subprocess.Popen([sys.executable, '-I', '-c', sleeper])\n"
            "open(sys.argv[1], 'w').write(str(grandchild.pid))\n"
            "time.sleep(60)"
        )
        started = time.monotonic()
        try:
            with pytest.raises(OperationCancelled):
                run_capture(
                    python(code, str(marker)),
                    timeout=60,
                    cancel=lambda: marker.is_file() and bool(marker.read_text()),
                )
            assert time.monotonic() - started < 20
            assert spawned[0].poll() is not None
        finally:
            if marker.is_file() and marker.read_text():
                os.kill(int(marker.read_text()), signal.SIGTERM)

    def test_an_unknown_program_is_unavailable(self) -> None:
        with pytest.raises(BackendUnavailableError, match="programme-qui-n-existe-pas"):
            run_capture(["programme-qui-n-existe-pas-bdstyler"], timeout=30)

    def test_an_empty_command_is_refused(self) -> None:
        with pytest.raises(ValueError, match="vide"):
            run_capture([], timeout=30)

    def test_arguments_are_never_interpreted_by_a_shell(self) -> None:
        tricky = 'a & echo injecté | "b" ; $HOME %PATH%'
        code = "import sys; sys.stdout.buffer.write(sys.argv[1].encode('utf-8'))"
        assert run_capture(python(code, tricky), timeout=30).stdout.decode("utf-8") == tricky
