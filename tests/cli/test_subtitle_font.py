"""The font of the subtitles on the command line (release 1.5): ``validate`` and ``compile``
announce a font that the machine lacks, as the dialog does, with the project's value and no new
option.

The machine is a fake list of families, never the fonts of the computer that runs the tests. Qt is
started only when a project names a font and draws subtitles from a text: a project that names
none never starts it (``validate`` has no Qt application of its own).
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler import cli
from bdstyler.core.project_io import save_project
from bdstyler.core.subtitle_look import font_note
from bdstyler.models import Project, SubtitleTrack

from .disc_support import Writer

MACHINE = ["Arial", "DejaVu Sans", "Liberation Sans"]
#: A family that is not on the machine of the tests.
MISSING = "Garamond Premier Pro"


class Machine:
    """The fonts of a machine, asked for by a command: remembers how often."""

    def __init__(self) -> None:
        self.asked = 0

    def __call__(self) -> list[str]:
        self.asked += 1
        return list(MACHINE)


@pytest.fixture
def made(sample_project: Project, sample_media: Path, writer: Writer) -> Callable[[str], Path]:
    """``made(font)``: a project file whose disc names this font and has a subtitle file."""

    def make(font: str) -> Path:
        srt = sample_media / "film.fr.srt"
        srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        sample_project.disc.subtitle_font = font
        path = sample_media / "police.bdstyler"
        save_project(sample_project, path)
        return path

    return make


@pytest.fixture
def machine(monkeypatch: pytest.MonkeyPatch) -> Machine:
    """The command reads the fonts of this machine."""
    fake = Machine()
    monkeypatch.setattr(cli, "_qt_fonts", lambda: fake)
    return fake


def note() -> str:
    text = font_note(MISSING, True, Machine())
    assert text is not None
    return text


def warnings_of(run_cli: Callable[..., int], capsys: Any, project: Path) -> list[str]:
    assert run_cli("validate", project, "--json") == cli.SUCCESS
    return list(json.loads(capsys.readouterr().out)["warnings"])


class TestValidate:
    def test_a_font_that_the_machine_lacks_is_a_warning(
        self,
        made: Callable[[str], Path],
        machine: Machine,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        warnings = warnings_of(run_cli, capsys, made(MISSING))
        assert warnings.count(note()) == 1
        assert machine.asked == 1

    def test_it_is_a_warning_and_never_an_error(
        self,
        made: Callable[[str], Path],
        machine: Machine,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("validate", made(MISSING)) == cli.SUCCESS  # the project can be compiled
        lines = capsys.readouterr().out.splitlines()
        assert f"Avertissement : {note()}" in lines
        assert lines[-1] == "Le projet peut être compilé."

    def test_a_font_that_the_machine_has_is_not_announced(
        self,
        made: Callable[[str], Path],
        machine: Machine,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert [w for w in warnings_of(run_cli, capsys, made("arial")) if "arial" in w] == []
        assert machine.asked == 1  # it was asked: the project names a font

    def test_the_message_is_in_the_language_of_the_command(
        self,
        made: Callable[[str], Path],
        machine: Machine,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("validate", made(MISSING), "--json", language="en") == cli.SUCCESS
        warnings = json.loads(capsys.readouterr().out)["warnings"]
        assert [each for each in warnings if "is not installed on this device" in each]

    def test_without_a_font_the_machine_is_not_asked_and_qt_is_not_started(
        self,
        made: Callable[[str], Path],
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        started: list[str] = []
        monkeypatch.setattr(cli, "_start_qt", lambda: started.append("started"))
        monkeypatch.setattr(cli, "_font_families", lambda: started.append("asked") or [])
        assert warnings_of(run_cli, capsys, made("")) is not None
        assert started == []

    def test_a_font_with_no_subtitle_to_draw_does_not_start_qt_either(
        self,
        sample_project: Project,
        sample_media: Path,
        writer: Writer,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        sample_project.disc.subtitle_font = MISSING
        path = sample_media / "sans-sous-titres.bdstyler"
        save_project(sample_project, path)
        started: list[str] = []
        monkeypatch.setattr(cli, "_start_qt", lambda: started.append("started"))
        assert [w for w in warnings_of(run_cli, capsys, path) if MISSING in w] == []
        assert started == []

    def test_a_named_font_starts_qt_once_and_reads_its_families(
        self,
        made: Callable[[str], Path],
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        started: list[str] = []
        machine = Machine()
        monkeypatch.setattr(cli, "_start_qt", lambda: started.append("started") or object())
        monkeypatch.setattr(cli, "_font_families", machine)
        assert note() in warnings_of(run_cli, capsys, made(MISSING))
        assert started == ["started"] and machine.asked == 1

    def test_where_qt_cannot_be_loaded_nothing_is_announced(
        self,
        made: Callable[[str], Path],
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setitem(sys.modules, "bdstyler.gui.qt_utils", None)  # the import fails
        assert cli._qt_fonts() is None
        assert [w for w in warnings_of(run_cli, capsys, made(MISSING)) if MISSING in w] == []


class TestCompile:
    @pytest.fixture(autouse=True)
    def qt(self, qapp: QApplication) -> None:
        """The menus and the subtitles are drawn by Qt: the application of the session."""

    def test_a_font_that_the_machine_lacks_is_announced_before_the_encoding(
        self,
        made: Callable[[str], Path],
        run_cli: Callable[..., int],
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(cli, "_font_families", Machine())
        assert run_cli("compile", made(MISSING), "--out", tmp_path / "DISQUE") == cli.SUCCESS
        lines = capsys.readouterr().out.splitlines()
        announced = lines.index(f"Avertissement : {note()}")
        encoding = next(i for i, line in enumerate(lines) if line.startswith("Vidéo : "))
        assert announced < encoding  # said before the long encode, as every warning of the plan

    def test_a_font_that_the_machine_has_is_not(
        self,
        made: Callable[[str], Path],
        run_cli: Callable[..., int],
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(cli, "_font_families", Machine())
        assert run_cli("compile", made("DejaVu Sans"), "--out", tmp_path / "DISQUE") == cli.SUCCESS
        assert "police des sous-titres" not in capsys.readouterr().out
