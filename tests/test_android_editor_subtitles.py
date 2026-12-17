"""The look of one subtitle track on the phone (release 1.5): the color and the size that the
editor sets, saves and shows, and the tracks that cannot have them (a PGS track that the disc
copies and a DVD or DVB picture track that it converts keep the pictures they have).
"""

from __future__ import annotations

from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler import i18n
from bdstyler.core import media_import
from bdstyler.core.project_io import load_project
from bdstyler.models import (
    AudioStreamInfo,
    MediaInfo,
    Project,
    SubtitleColor,
    SubtitleSize,
    SubtitleStreamInfo,
    SubtitleTrack,
    VideoStreamInfo,
)

from .test_android_editor import disc, editor, opened, read, touch

__all__ = ["editor"]  # a fixture of test_android_editor, used here


def probe(path: Path) -> MediaInfo:
    """A video with a PGS track, a text track and a DVD one: what each kind of track can do."""
    return MediaInfo(
        path=path,
        container="matroska,webm",
        duration_ms=600_000,
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=6, language="fre")],
        subtitles=[
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=5, codec="dvd_subtitle", language="ger"),
        ],
    )


@pytest.fixture
def session(editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """An editor on a title with the three tracks of the video and an SRT file."""
    monkeypatch.setattr(media_import, "probe_media", probe)
    session = editor.Editor.new("blank")
    video = touch(tmp_path / "a.mkv").as_posix()
    [film] = session.apply("add_videos", {"paths": [video]})["added"]
    session.apply("add_subtitle_file", {"title_id": film, "path": touch(tmp_path / "a.es.srt")})
    session.film = film
    return session


def tracks(session: Any) -> list[dict[str, Any]]:
    [title] = session.state()["titles"]
    return list(title["subtitles"])


def looks(session: Any) -> list[tuple[str, str]]:
    return [(track["color"], track["size"]) for track in tracks(session)]


def look(session: Any, position: int, **values: str) -> None:
    session.apply("set_subtitle", {"title_id": session.film, "position": position, **values})


PGS, TEXT, DVD, FILE = 0, 1, 2, 3


class TestTheState:
    def test_a_track_has_the_look_of_the_disc_until_it_is_given_one(self, session: Any) -> None:
        assert looks(session) == [("", "")] * 4

    def test_the_tracks_that_are_drawn_from_a_text_are_the_ones_that_can_have_one(
        self, session: Any
    ) -> None:
        """A text track of the video and an SRT file are drawn; a PGS track is copied, and a DVD
        picture is converted (EXPERIMENTAL): the last two have their own pictures.
        """
        assert [track["drawn"] for track in tracks(session)] == [False, True, False, True]

    def test_a_dvd_track_is_checked_and_numbered_like_the_others(self, session: Any) -> None:
        """Picture tracks are converted, so they are on the disc by default and take a number;
        what the phone shows of them (its list, its switch) is that of any track."""
        dvd = tracks(session)[DVD]
        assert (dvd["enabled"], dvd["number"], dvd["drawn"]) == (True, 3, False)
        assert [track["number"] for track in tracks(session)] == [1, 2, 3, 4]

    def test_a_pgs_track_made_for_another_size_of_picture_is_not_drawn_either(
        self, session: Any
    ) -> None:
        session.apply("set_disc", {"field": "video_format", "value": "720"})
        assert [track["drawn"] for track in tracks(session)] == [False, True, False, True]

    def test_the_lists_are_offered_with_the_disc_s_entry_first(self, editor: ModuleType) -> None:
        offered = editor.choices()
        assert [each["key"] for each in offered["subtitle_track_colors"]] == ["", "white", "yellow"]
        assert [each["key"] for each in offered["subtitle_track_sizes"]] == [
            "",
            "small",
            "normal",
            "large",
        ]
        assert all(set(each) == {"key", "name"} for each in offered["subtitle_track_colors"])

    @pytest.mark.parametrize(
        ("name", "first", "second"),
        [("fr", "Comme le disque", "Blancs"), ("en", "Like the disc", "White")],
    )
    def test_the_names_are_in_the_language_of_the_interface(
        self, editor: ModuleType, language: None, name: str, first: str, second: str
    ) -> None:
        i18n.install(name)
        offered = editor.choices()["subtitle_track_colors"]
        assert [each["name"] for each in offered[:2]] == [first, second]


class TestSettingIt:
    def test_a_color_and_a_size_are_set_one_at_a_time(self, session: Any) -> None:
        look(session, TEXT, color="yellow")
        assert looks(session)[TEXT] == ("yellow", "")
        look(session, TEXT, size="large")
        assert looks(session)[TEXT] == ("yellow", "large")  # the color stays

    def test_both_can_be_set_in_one_step(self, session: Any) -> None:
        look(session, FILE, color="white", size="small")
        assert looks(session)[FILE] == ("white", "small")
        track = session.project.titles[0].subtitle_tracks[FILE]
        assert (track.color, track.size) == (SubtitleColor.WHITE, SubtitleSize.SMALL)

    @pytest.mark.parametrize("position", [PGS, DVD], ids=["copied", "converted"])
    def test_a_track_with_its_own_pictures_keeps_the_choice_but_is_not_drawn(
        self, session: Any, position: int
    ) -> None:
        """The editor stores what it is told (the file keeps it, a text track of the same title
        may need it later); the phone does not offer it, since the disc does not apply it."""
        look(session, position, color="yellow", size="large")
        assert looks(session)[position] == ("yellow", "large")
        assert tracks(session)[position]["drawn"] is False
        track = session.project.titles[0].subtitle_tracks[position]
        assert (track.color, track.size) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)

    def test_the_empty_text_gives_the_look_of_the_disc_back(self, session: Any) -> None:
        look(session, TEXT, color="yellow", size="large")
        look(session, TEXT, color="")
        assert looks(session)[TEXT] == ("", "large")
        look(session, TEXT, size="")
        assert looks(session)[TEXT] == ("", "")

    def test_the_other_tracks_are_left_as_they_are(self, session: Any) -> None:
        look(session, TEXT, color="yellow", size="large")
        assert [pair for position, pair in enumerate(looks(session)) if position != TEXT] == [
            ("", "")
        ] * 3

    @pytest.mark.parametrize(
        ("field", "value"), [("color", "red"), ("size", "huge"), ("color", "Yellow")]
    )
    def test_a_value_that_does_not_exist_is_an_error_and_changes_nothing(
        self, editor: ModuleType, session: Any, field: str, value: str
    ) -> None:
        look(session, TEXT, color="yellow")
        before = session.project.titles[0].subtitle_tracks[:]
        with pytest.raises(editor.EditError, match="unknown subtitle"):
            look(session, TEXT, **{field: value})
        assert session.project.titles[0].subtitle_tracks == before
        assert looks(session)[TEXT] == ("yellow", "")

    def test_a_good_value_with_a_bad_one_changes_nothing(
        self, editor: ModuleType, session: Any
    ) -> None:
        with pytest.raises(editor.EditError):
            look(session, TEXT, color="yellow", size="huge")
        assert looks(session) == [("", "")] * 4

    @pytest.mark.parametrize("position", [-1, 4, 9])
    def test_a_track_that_the_title_does_not_have_is_an_error(
        self, session: Any, position: int
    ) -> None:
        with pytest.raises(KeyError):
            look(session, position, color="yellow")
        assert looks(session) == [("", "")] * 4

    def test_a_look_goes_with_the_checking_of_a_track_in_the_same_call(self, session: Any) -> None:
        look(session, TEXT, enabled=False, color="yellow", language="ger")
        track = tracks(session)[TEXT]
        assert (track["enabled"], track["language"], track["color"]) == (False, "ger", "yellow")


class TestUndo:
    def test_each_change_is_one_step(self, session: Any) -> None:
        assert session.state()["can_undo"]
        look(session, TEXT, color="yellow")
        look(session, TEXT, size="large")
        session.undo()
        assert looks(session)[TEXT] == ("yellow", "")
        session.undo()
        assert looks(session)[TEXT] == ("", "")
        session.redo()
        session.redo()
        assert looks(session)[TEXT] == ("yellow", "large")

    def test_a_change_that_changes_nothing_is_not_a_step(self, session: Any) -> None:
        look(session, TEXT, color="yellow")
        steps = len(session._undo)
        look(session, TEXT, color="yellow")
        look(session, FILE, color="", size="")
        assert len(session._undo) == steps


class TestTheFile:
    def test_the_look_is_saved_in_the_file_as_the_desktop_writes_it(
        self, session: Any, tmp_path: Path
    ) -> None:
        look(session, FILE, color="yellow", size="large")
        target = tmp_path / "out.bdstyler"
        session.export(target, tmp_path)
        saved = read(target)["project"]["titles"][0]["subtitle_tracks"]
        assert [(each["color"], each["size"]) for each in saved] == [
            (None, None),
            (None, None),
            (None, None),
            ("yellow", "large"),
        ]
        loaded = load_project(target).titles[0].subtitle_tracks
        assert (loaded[FILE].color, loaded[FILE].size) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)

    def test_a_look_that_the_desktop_saved_is_shown_and_kept(
        self, editor: ModuleType, tmp_path: Path, sample_project: Project
    ) -> None:
        srt = touch(tmp_path / "disc" / "film.fr.srt")
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", color=SubtitleColor.YELLOW)
        ]
        file = disc(tmp_path / "disc", sample_project)
        phone = opened(editor, file, file.parent)
        [title, *_] = phone.state()["titles"]
        assert (title["subtitles"][0]["color"], title["subtitles"][0]["size"]) == ("yellow", "")
        phone.apply("set_disc", {"field": "subtitle_size", "value": "large"})  # another change
        copy = tmp_path / "out.bdstyler"
        phone.export(copy, file.parent)
        assert read(copy)["project"]["titles"][0]["subtitle_tracks"][0]["color"] == "yellow"
