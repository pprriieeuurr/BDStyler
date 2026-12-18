"""The font of the subtitles on the phone (release 1.5): the project holds the family that the
desktop application chose, the phone keeps it, saves it and never changes it (it draws every
subtitle with Liberation Sans), and it reports a family that it does not have, as the desktop does.
"""

from __future__ import annotations

from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core.pipeline import PipelineError
from bdstyler.core.project_io import load_project
from bdstyler.core.subtitle_look import font_note
from bdstyler.models import Project, SubtitleTrack

from .test_android_editor import disc, editor, ffprobe, opened, read, touch

__all__ = ["editor", "ffprobe"]  # fixtures of test_android_editor, used here

#: A family that a computer may have chosen and a phone does not have.
DESKTOP_FONT = "Garamond Premier Pro"


@pytest.fixture
def drawn(sample_project: Project, tmp_path: Path) -> Project:
    """The sample project with a subtitle file, and the font of a computer."""
    srt = tmp_path / "film.fr.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
    sample_project.disc.subtitle_font = DESKTOP_FONT
    return sample_project


@pytest.fixture
def rendering(editor: ModuleType) -> ModuleType:
    """The module of the phone that says which fonts it draws with (``editor`` sets its path)."""
    from bdstyler_android import rendering

    return rendering


class TestWhatThePhoneDrawsWith:
    def test_it_has_liberation_sans_and_nothing_else(
        self, rendering: ModuleType, bundled_fonts: Path
    ) -> None:
        assert tuple(rendering.installed_fonts()) == ("Liberation Sans",)
        assert (bundled_fonts / "LiberationSans-Regular.ttf").is_file()  # the one it draws with


class TestTheStateAndTheFile:
    def test_a_new_project_has_no_font(self, editor: ModuleType) -> None:
        assert editor.Editor.new("movie").state()["disc"]["subtitle_font"] == ""

    def test_the_font_of_a_computer_is_in_the_state_as_it_is(
        self, editor: ModuleType, tmp_path: Path, drawn: Project
    ) -> None:
        session = opened(editor, disc(tmp_path / "disc", drawn), tmp_path / "disc")
        assert session.state()["disc"]["subtitle_font"] == DESKTOP_FONT

    def test_the_phone_does_not_offer_to_change_it(self, editor: ModuleType) -> None:
        offered = editor.choices()
        assert not [name for name in offered if "font" in name]  # a list of families: none
        session = editor.Editor.new("movie")
        with pytest.raises(editor.EditError, match="unknown setting: subtitle_font"):
            session.apply("set_disc", {"field": "subtitle_font", "value": "Arial"})
        assert session.state()["disc"]["subtitle_font"] == ""
        assert session.state()["can_undo"] is False

    def test_the_font_is_kept_when_the_phone_saves_the_project(
        self, editor: ModuleType, tmp_path: Path, drawn: Project
    ) -> None:
        file = disc(tmp_path / "disc", drawn)
        session = opened(editor, file, file.parent)
        session.apply("set_disc", {"field": "subtitle_size", "value": "large"})
        copy = tmp_path / "out.bdstyler"
        session.export(copy, file.parent)
        assert read(copy)["project"]["disc"]["subtitle_font"] == DESKTOP_FONT
        assert load_project(copy).disc.subtitle_font == DESKTOP_FONT

    def test_the_font_is_kept_through_an_undo_and_a_redo(
        self, editor: ModuleType, tmp_path: Path, drawn: Project
    ) -> None:
        file = disc(tmp_path / "disc", drawn)
        session = opened(editor, file, file.parent)
        session.apply("set_disc", {"field": "subtitle_box", "value": "on"})
        session.undo()
        session.redo()
        assert session.project.disc.subtitle_font == DESKTOP_FONT


class TestTheWarning:
    def test_a_font_that_the_phone_lacks_is_reported_by_the_check(
        self, editor: ModuleType, tmp_path: Path, drawn: Project, rendering: ModuleType
    ) -> None:
        file = disc(tmp_path / "disc", drawn)
        session = opened(editor, file, file.parent)
        warnings = session.check(tmp_path / "work")["warnings"]
        note = font_note(DESKTOP_FONT, True, rendering.installed_fonts)
        assert note is not None and warnings.count(note) == 1

    def test_the_font_of_the_phone_is_not_reported(
        self, editor: ModuleType, tmp_path: Path, drawn: Project
    ) -> None:
        drawn.disc.subtitle_font = "Liberation Sans"
        file = disc(tmp_path / "disc", drawn)
        session = opened(editor, file, file.parent)
        warnings = session.check(tmp_path / "work")["warnings"]
        assert [each for each in warnings if "Liberation Sans" in each] == []

    def test_a_project_with_no_font_says_nothing(
        self, editor: ModuleType, tmp_path: Path, drawn: Project
    ) -> None:
        drawn.disc.subtitle_font = ""
        file = disc(tmp_path / "disc", drawn)
        warnings = opened(editor, file, file.parent).check(tmp_path / "work")["warnings"]
        assert [each for each in warnings if "police des sous-titres" in each.lower()] == []

    def test_the_compilation_of_the_phone_gives_its_fonts_to_the_preparation(
        self,
        editor: ModuleType,
        rendering: ModuleType,
        drawn: Project,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from bdstyler_android import compiling

        seen: dict[str, Any] = {}

        def prepare(*args: Any, **kwargs: Any) -> Any:
            seen.update(kwargs)
            raise PipelineError(["stop"])

        monkeypatch.setattr(compiling, "prepare", prepare)
        result = compiling.compile_and_check(
            drawn, tmp_path / "disc", tmp_path / "disc.iso", lambda *_: None
        )
        assert result["ok"] is False
        assert seen["fonts"] is rendering.installed_fonts

    def test_the_disc_of_videos_gives_its_fonts_to_the_assessment_too(
        self,
        editor: ModuleType,
        rendering: ModuleType,
        tmp_path: Path,
        ffprobe: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from bdstyler_android import films_disc

        seen: dict[str, Any] = {}
        assess = films_disc.assess

        def spying(*args: Any, **kwargs: Any) -> Any:
            seen.update(kwargs)
            return assess(*args, **kwargs)

        monkeypatch.setattr(films_disc, "assess", spying)
        films_disc.plan_disc([touch(tmp_path / "DCIM" / "clip.mp4")], "movie", tmp_path / "disc")
        assert seen["fonts"] is rendering.installed_fonts
