"""Lanceur de processus : sortie ligne à ligne, erreurs, annulation — avec de vrais processus.

Les programmes lancés sont de petits scripts Python (``sys.executable -c …``) : ils existent sur
toutes les machines de test et se comportent comme on le leur demande (écrire, échouer, traîner).
"""

from __future__ import annotations

import subprocess
import sys
import time
from typing import Any

import pytest

from bdstyler.encoders import runner
from bdstyler.encoders.runner import ProcessError, ProcessResult, run_process
from bdstyler.tasks import BackendUnavailableError, OperationCancelled

#: La vraie classe, gardée avant que la fixture ``spawned`` ne remplace ``subprocess.Popen``.
REAL_POPEN = subprocess.Popen


def python(code: str, *arguments: str) -> list[str]:
    """Commande qui exécute ``code`` dans un interpréteur neuf et isolé, qui écrit en UTF-8 comme
    ffmpeg : ``-X utf8``, car avant Python 3.15, un tube reçoit l'encodage ANSI de Windows."""
    return [sys.executable, "-I", "-X", "utf8", "-c", code, *arguments]


@pytest.fixture
def spawned(monkeypatch: pytest.MonkeyPatch) -> list[subprocess.Popen[str]]:
    """Garde chaque processus lancé, pour vérifier qu'aucun ne survit à une annulation."""
    processes: list[subprocess.Popen[str]] = []

    def popen(*args: Any, **kwargs: Any) -> subprocess.Popen[str]:
        process: subprocess.Popen[str] = REAL_POPEN(*args, **kwargs)
        processes.append(process)
        return process

    monkeypatch.setattr(runner.subprocess, "Popen", popen)
    return processes


class TestOutput:
    def test_lines_arrive_in_order_without_their_line_breaks(self) -> None:
        lines: list[str] = []
        # octets bruts : fins de ligne Windows et Unix mêlées, dernière ligne sans fin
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
        # bien plus que la capacité d'un tube : sans lecteur dédié, le programme resterait bloqué
        code = "import sys\nfor n in range(20000): print('x' * 100, file=sys.stderr)\nprint('fin')"
        lines: list[str] = []
        run_process(python(code), on_line=lines.append)
        assert lines == ["fin"]

    def test_the_program_reads_nothing_from_us(self) -> None:
        lines: list[str] = []
        run_process(python("import sys; print(len(sys.stdin.read()))"), on_line=lines.append)
        assert lines == ["0"]  # entrée standard vide : jamais d'attente d'une saisie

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
        assert time.monotonic() - started < 10  # et non les 60 s du programme
        assert ready == ["prêt"]
        (process,) = spawned
        assert process.poll() is not None  # le programme ne tourne plus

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
        # « terminate » sans effet (programme qui ignore SIGTERM) : « kill » prend le relais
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
