"""The journal of the application (``bdstyler.core.logs``): a file that helps, never in the way."""

from __future__ import annotations

import logging
import subprocess
import sys
from collections.abc import Iterator
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import TextIO

import pytest

from bdstyler import __version__
from bdstyler.core import logs


class FakeFaults:
    """Stands for ``faulthandler`` in the test process, which keeps its own: pytest's, which
    says where each thread was when a test run dies. The real one is tried in a process of its
    own (``test_a_hard_crash_leaves_its_trace_in_the_crash_file``).
    """

    def __init__(self) -> None:
        self.enabled = False
        self.files: list[TextIO | None] = []

    def is_enabled(self) -> bool:
        return self.enabled

    def enable(self, file: TextIO | None = None) -> None:
        self.enabled = True
        self.files.append(file)

    def disable(self) -> None:
        self.enabled = False


@pytest.fixture(autouse=True)
def faults(monkeypatch: pytest.MonkeyPatch) -> FakeFaults:
    fake = FakeFaults()
    monkeypatch.setattr(logs, "faulthandler", fake)
    return fake


@pytest.fixture(autouse=True)
def journal_closed(faults: FakeFaults) -> Iterator[None]:
    """Each test starts and ends without a journal: the next ones write nowhere."""
    logs.stop()
    yield
    logs.stop()


def lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def test_the_journal_lives_in_the_configuration_folder(tmp_path: Path) -> None:
    environ = {"BDSTYLER_CONFIG_DIR": str(tmp_path)}
    assert logs.log_dir(environ) == tmp_path / "logs"
    assert logs.log_file(environ) == tmp_path / "logs" / "bdstyler.log"
    assert logs.crash_file(environ) == tmp_path / "logs" / "crash.log"


def test_what_the_modules_log_is_written_with_its_level_and_its_module(tmp_path: Path) -> None:
    target = tmp_path / "deep" / "folder" / "bdstyler.log"
    assert logs.start(target) == target
    logging.getLogger("bdstyler.gui.somewhere").info("Projet ouvert : %s", "été.bdstyler")
    logging.getLogger("bdstyler.core.else").warning("attention")
    logging.getLogger("bdstyler.core.else").debug("too much detail")
    logs.stop()
    first, second = lines(target)
    assert first.endswith("INFO    bdstyler.gui.somewhere: Projet ouvert : été.bdstyler")
    assert second.endswith("WARNING bdstyler.core.else: attention")


def test_nothing_is_written_once_the_journal_is_stopped(tmp_path: Path) -> None:
    target = tmp_path / "bdstyler.log"
    logs.start(target)
    logging.getLogger("bdstyler.x").info("one")
    logs.stop()
    logging.getLogger("bdstyler.x").info("two")
    assert len(lines(target)) == 1


def test_starting_again_moves_the_journal_to_the_new_file(tmp_path: Path) -> None:
    first, second = tmp_path / "a.log", tmp_path / "b.log"
    logs.start(first)
    logs.start(second)
    logging.getLogger("bdstyler.x").info("where")
    logs.stop()
    assert not first.exists()  # opened only when a line is written
    assert len(lines(second)) == 1


def test_a_folder_that_cannot_be_made_leaves_the_application_without_a_journal(
    tmp_path: Path,
) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("not a folder", encoding="utf-8")
    assert logs.start(blocker / "logs" / "bdstyler.log") is None
    logging.getLogger("bdstyler.x").error("lost, silently")  # no exception, nothing written
    assert logs.watch_crashes(blocker / "logs" / "crash.log") is None


def test_a_file_that_cannot_be_renamed_keeps_receiving_the_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Two BDStyler share the file: Windows refuses to rename it while the other holds it.
    def refused(self: RotatingFileHandler) -> None:
        if self.stream is not None:
            self.stream.close()
            self.stream = None  # type: ignore[assignment]  # as the real one leaves it
        raise PermissionError(32, "used by another process")

    monkeypatch.setattr(RotatingFileHandler, "doRollover", refused)
    monkeypatch.setattr(logs, "_MAX_BYTES", 200)
    target = tmp_path / "bdstyler.log"
    logs.start(target)
    for number in range(20):
        logging.getLogger("bdstyler.x").info("line %02d %s", number, "x" * 40)
    logs.stop()
    assert len(lines(target)) == 20
    assert capsys.readouterr().err == ""  # no "--- Logging error ---" on the error output


def test_the_journal_starts_a_new_file_at_its_size_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(logs, "_MAX_BYTES", 300)
    target = tmp_path / "bdstyler.log"
    logs.start(target)
    for number in range(40):
        logging.getLogger("bdstyler.x").info("line %02d %s", number, "x" * 40)
    logs.stop()
    kept = sorted(path.name for path in tmp_path.iterdir())
    assert kept == ["bdstyler.log", "bdstyler.log.1", "bdstyler.log.2", "bdstyler.log.3"]
    assert lines(target)[-1].endswith("line 39 " + "x" * 40)


def test_the_environment_says_what_runs() -> None:
    told = logs.environment((("Qt", "6.12.1"), ("Interface language", "fr")))
    assert told[0] == f"BDStyler {__version__} (from source)"
    assert told[1].startswith("Python ") and told[2].startswith("System: ")
    assert told[-2:] == ["Qt: 6.12.1", "Interface language: fr"]


def test_the_crash_file_is_dated_and_kept_small(tmp_path: Path, faults: FakeFaults) -> None:
    target = tmp_path / "logs" / "crash.log"
    assert logs.watch_crashes(target) == target
    opened = faults.files[-1]
    assert opened is not None and Path(opened.name) == target and not opened.closed
    logs.stop()
    assert opened.closed and not faults.enabled
    (header,) = lines(target)
    assert header.startswith(f"--- BDStyler {__version__}, started ")
    assert logs.watch_crashes(target) == target  # a second start adds its line
    logs.stop()
    assert len(lines(target)) == 2
    target.write_text("x" * 1_200_000, encoding="utf-8")  # traces of old versions
    logs.watch_crashes(target)
    logs.stop()
    assert len(lines(target)) == 1


def test_watching_again_moves_the_traces_to_the_new_file(
    tmp_path: Path, faults: FakeFaults
) -> None:
    first, second = tmp_path / "a.log", tmp_path / "b.log"
    logs.watch_crashes(first)
    logs.watch_crashes(second)
    old, new = faults.files
    assert old is not None and new is not None
    assert old.closed and not new.closed and Path(new.name) == second
    logs.stop()
    assert new.closed


def test_the_fault_handler_is_given_back_as_it_was_found(
    tmp_path: Path, faults: FakeFaults
) -> None:
    # python -X faulthandler: on before the journal took it, on again (the error output) after.
    faults.enabled = True
    logs.watch_crashes(tmp_path / "a.log")
    logs.watch_crashes(tmp_path / "b.log")  # still "on before": the second call changes nothing
    logs.stop()
    assert faults.enabled and faults.files[-1] is None
    faults.enabled = False  # off before: off after
    logs.watch_crashes(tmp_path / "a.log")
    logs.stop()
    assert not faults.enabled


def test_the_level_of_the_package_is_given_back(tmp_path: Path) -> None:
    package = logging.getLogger("bdstyler")
    logs.start(tmp_path / "bdstyler.log")
    assert package.level == logging.INFO
    logs.stop()
    assert package.level == logging.NOTSET


def test_a_hard_crash_leaves_its_trace_in_the_crash_file(tmp_path: Path) -> None:
    # A real one, in a process of its own: Python aborts, faulthandler says where it was.
    target = tmp_path / "crash.log"
    script = (
        "import sys, faulthandler\n"
        "from pathlib import Path\n"
        "from bdstyler.core import logs\n"
        "logs.watch_crashes(Path(sys.argv[1]))\n"
        "faulthandler._sigabrt()\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", script, str(target)], capture_output=True, text=True, check=False
    )
    assert done.returncode != 0
    text = target.read_text(encoding="utf-8")
    assert text.startswith("--- BDStyler ") and "most recent call first" in text


def test_without_a_journal_the_modules_log_nowhere(capsys: pytest.CaptureFixture[str]) -> None:
    # Python's handler of last resort would print warnings on the error output of the command
    # line: the package drops them until an entry point starts the journal.
    logging.getLogger("bdstyler.anything").warning("not for the terminal")
    assert capsys.readouterr().err == ""
