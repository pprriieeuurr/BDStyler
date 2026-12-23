"""The settings of one subtitle track on the phone (release 1.5): the color and the size that the
editor sets, saves and shows, and the tracks that cannot have them (a PGS track that the disc
copies and a DVD or DVB picture track that it converts keep the pictures they have); and the time
offset, which every track that goes to the disc can have.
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

    def test_a_checked_track_that_the_disc_cannot_take_has_no_number(self, session: Any) -> None:
        """Whoever makes a button reads there the number to ask for: the disc numbers the tracks
        that it has, and it does not have that PGS track."""
        session.apply("set_disc", {"field": "video_format", "value": "720"})
        assert [track["enabled"] for track in tracks(session)] == [True] * 4
        assert [track["on_disc"] for track in tracks(session)] == [False, True, True, True]
        assert [track["number"] for track in tracks(session)] == [None, 1, 2, 3]
        unchecked = {"title_id": session.film, "position": TEXT, "enabled": False}
        session.apply("set_subtitle", unchecked)
        assert [track["number"] for track in tracks(session)] == [None, None, 1, 2]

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


def offsets(session: Any) -> list[int]:
    return [track["offset_ms"] for track in tracks(session)]


def shift(session: Any, position: int, offset_ms: Any, **values: Any) -> None:
    session.apply(
        "set_subtitle",
        {"title_id": session.film, "position": position, "offset_ms": offset_ms, **values},
    )


class TestTheOffset:
    def test_a_track_is_not_shifted_until_it_is(self, session: Any) -> None:
        assert offsets(session) == [0, 0, 0, 0]

    def test_every_track_that_goes_to_the_disc_can_be_shifted_a_copied_one_too(
        self, session: Any
    ) -> None:
        """What a track can have of its look depends on how the disc makes its pictures; the time
        of its screens does not."""
        assert [track["on_disc"] for track in tracks(session)] == [True] * 4
        for position in (PGS, TEXT, DVD, FILE):
            shift(session, position, 1500 + position)
        assert offsets(session) == [1500, 1501, 1502, 1503]
        assert [track.offset_ms for track in session.project.titles[0].subtitle_tracks] == [
            1500,
            1501,
            1502,
            1503,
        ]

    def test_a_track_that_the_disc_does_not_take_says_so(
        self, session: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        session.apply("set_disc", {"field": "video_format", "value": "720"})
        # a PGS track made for 1080 is left out of a 720 disc: nothing to shift on it
        assert [track["on_disc"] for track in tracks(session)] == [False, True, True, True]

    def test_a_negative_offset_is_taken(self, session: Any) -> None:
        shift(session, TEXT, -800)
        assert offsets(session) == [0, -800, 0, 0]

    @pytest.mark.parametrize("value", [3_600_000, -3_600_000, 0])
    def test_the_bounds_are_an_hour_either_way(self, session: Any, value: int) -> None:
        shift(session, FILE, value)
        assert offsets(session)[FILE] == value

    @pytest.mark.parametrize("value", [3_600_001, -3_600_001, 1.5, "100", None, True, [1]])
    def test_what_is_not_a_whole_number_in_range_is_an_error_and_changes_nothing(
        self, editor: ModuleType, session: Any, value: Any
    ) -> None:
        shift(session, TEXT, 100)
        steps = len(session._undo)
        if value is None:
            session.apply("set_subtitle", {"title_id": session.film, "position": TEXT})
            assert offsets(session) == [0, 100, 0, 0]
            return
        with pytest.raises(editor.EditError, match="unknown subtitle offset"):
            shift(session, TEXT, value)
        assert offsets(session) == [0, 100, 0, 0]
        assert len(session._undo) == steps

    @pytest.mark.parametrize("position", [-1, 4, 9])
    def test_a_track_that_the_title_does_not_have_is_an_error(
        self, session: Any, position: int
    ) -> None:
        with pytest.raises(KeyError):
            shift(session, position, 100)
        assert offsets(session) == [0, 0, 0, 0]

    def test_a_good_offset_with_a_bad_look_changes_nothing(
        self, editor: ModuleType, session: Any
    ) -> None:
        """One call is one step, and a refusal rolls the whole of it back."""
        with pytest.raises(editor.EditError):
            shift(session, TEXT, 700, color="red")
        assert offsets(session) == [0, 0, 0, 0]
        with pytest.raises(editor.EditError):
            shift(session, TEXT, 3_600_001, color="yellow")
        assert looks(session)[TEXT] == ("", "")

    def test_the_other_settings_of_the_track_are_left_as_they_are(self, session: Any) -> None:
        look(session, TEXT, color="yellow", size="large", language="ger")
        shift(session, TEXT, 40)
        track = tracks(session)[TEXT]
        assert (track["color"], track["size"], track["language"], track["offset_ms"]) == (
            "yellow",
            "large",
            "ger",
            40,
        )
        assert offsets(session) == [0, 40, 0, 0]

    def test_it_goes_with_the_other_settings_in_one_call(self, session: Any) -> None:
        steps = len(session._undo)
        shift(session, TEXT, 40, enabled=False, color="yellow")
        track = tracks(session)[TEXT]
        assert (track["enabled"], track["color"], track["offset_ms"]) == (False, "yellow", 40)
        assert len(session._undo) == steps + 1  # one call, one step

    def test_each_change_is_one_step_and_a_change_that_changes_nothing_is_not(
        self, session: Any
    ) -> None:
        steps = len(session._undo)
        shift(session, TEXT, 100)
        shift(session, TEXT, 200)
        assert len(session._undo) == steps + 2
        shift(session, TEXT, 200)
        assert len(session._undo) == steps + 2
        session.undo()
        assert offsets(session)[TEXT] == 100
        session.undo()
        assert offsets(session)[TEXT] == 0
        session.redo()
        session.redo()
        assert offsets(session)[TEXT] == 200

    def test_the_offset_is_saved_in_the_file_as_the_desktop_writes_it(
        self, session: Any, tmp_path: Path
    ) -> None:
        shift(session, FILE, -1500)
        shift(session, PGS, 250)
        target = tmp_path / "out.bdstyler"
        session.export(target, tmp_path)
        saved = read(target)["project"]["titles"][0]["subtitle_tracks"]
        assert [each["offset_ms"] for each in saved] == [250, 0, 0, -1500]
        loaded = load_project(target).titles[0].subtitle_tracks
        assert [each.offset_ms for each in loaded] == [250, 0, 0, -1500]

    def test_an_offset_that_the_desktop_saved_is_shown_and_kept(
        self, editor: ModuleType, tmp_path: Path, sample_project: Project
    ) -> None:
        srt = touch(tmp_path / "disc" / "film.fr.srt")
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", offset_ms=-1500)
        ]
        file = disc(tmp_path / "disc", sample_project)
        phone = opened(editor, file, file.parent)
        [title, *_] = phone.state()["titles"]
        assert title["subtitles"][0]["offset_ms"] == -1500
        phone.apply("set_disc", {"field": "subtitle_size", "value": "large"})  # another change
        copy = tmp_path / "out.bdstyler"
        phone.export(copy, file.parent)
        assert read(copy)["project"]["titles"][0]["subtitle_tracks"][0]["offset_ms"] == -1500


def flags(session: Any) -> list[bool]:
    return [track["forced"] for track in tracks(session)]


def flag(session: Any, position: int, forced: Any, **values: Any) -> None:
    session.apply(
        "set_subtitle",
        {"title_id": session.film, "position": position, "forced": forced, **values},
    )


class TestTheForcedFlag:
    """The forced flag (EXPERIMENTAL) on the phone: every track that is drawn or converted can have
    it, a copied PGS track keeps the flags it has."""

    def test_a_track_is_not_forced_until_it_is(self, session: Any) -> None:
        assert flags(session) == [False] * 4

    def test_the_tracks_that_can_be_forced_are_those_that_the_plan_writes(
        self, session: Any
    ) -> None:
        """A text track, a converted DVD track and an SRT file: yes; the copied PGS track: no."""
        assert [track["forceable"] for track in tracks(session)] == [False, True, True, True]

    def test_a_track_that_the_disc_does_not_take_cannot_be_forced(self, session: Any) -> None:
        session.apply("set_disc", {"field": "video_format", "value": "720"})
        assert [track["forceable"] for track in tracks(session)] == [False, True, True, True]
        # a PGS track made for 1080 is left out of a 720 disc: neither forced nor on the disc
        assert tracks(session)[PGS]["on_disc"] is False

    def test_a_track_is_forced_and_cleared(self, session: Any) -> None:
        flag(session, TEXT, True)
        flag(session, FILE, True)
        assert flags(session) == [False, True, False, True]
        assert [t.forced for t in session.project.titles[0].subtitle_tracks] == flags(session)
        flag(session, TEXT, False)
        assert flags(session) == [False, False, False, True]

    def test_a_copied_track_is_not_refused_the_plan_says_it_keeps_its_flags(
        self, session: Any
    ) -> None:
        flag(session, PGS, True)
        assert flags(session)[PGS] is True
        assert tracks(session)[PGS]["forceable"] is False

    @pytest.mark.parametrize("value", ["yes", 1, 0, 1.0, [True]])
    def test_what_is_not_a_boolean_is_an_error_and_changes_nothing(
        self, editor: ModuleType, session: Any, value: Any
    ) -> None:
        flag(session, TEXT, True)
        steps = len(session._undo)
        with pytest.raises(editor.EditError, match="unknown subtitle forced flag"):
            flag(session, TEXT, value)
        assert flags(session) == [False, True, False, False]
        assert len(session._undo) == steps

    def test_without_a_value_the_flag_is_left_alone(self, session: Any) -> None:
        flag(session, TEXT, True)
        session.apply(
            "set_subtitle", {"title_id": session.film, "position": TEXT, "language": "ger"}
        )
        assert flags(session)[TEXT] is True

    @pytest.mark.parametrize("position", [-1, 4, 9])
    def test_a_track_that_the_title_does_not_have_is_an_error(
        self, session: Any, position: int
    ) -> None:
        with pytest.raises(KeyError):
            flag(session, position, True)
        assert flags(session) == [False] * 4

    def test_a_good_flag_with_a_bad_look_changes_nothing(
        self, editor: ModuleType, session: Any
    ) -> None:
        """One call is one step, and a refusal rolls the whole of it back."""
        with pytest.raises(editor.EditError):
            flag(session, TEXT, True, color="red")
        assert flags(session) == [False] * 4
        with pytest.raises(editor.EditError):
            flag(session, TEXT, "yes", color="yellow")
        assert looks(session)[TEXT] == ("", "")

    def test_the_other_settings_of_the_track_are_left_as_they_are(self, session: Any) -> None:
        look(session, TEXT, color="yellow", size="large", language="ger")
        shift(session, TEXT, 40)
        flag(session, TEXT, True)
        track = tracks(session)[TEXT]
        assert (track["color"], track["size"], track["language"], track["offset_ms"]) == (
            "yellow",
            "large",
            "ger",
            40,
        )
        assert track["forced"] is True

    def test_it_goes_with_the_other_settings_in_one_call(self, session: Any) -> None:
        steps = len(session._undo)
        flag(session, TEXT, True, offset_ms=40, color="yellow")
        track = tracks(session)[TEXT]
        assert (track["forced"], track["color"], track["offset_ms"]) == (True, "yellow", 40)
        assert len(session._undo) == steps + 1  # one call, one step

    def test_each_change_is_one_step_and_a_change_that_changes_nothing_is_not(
        self, session: Any
    ) -> None:
        steps = len(session._undo)
        flag(session, TEXT, True)
        flag(session, TEXT, False)
        assert len(session._undo) == steps + 2
        flag(session, TEXT, False)
        assert len(session._undo) == steps + 2
        session.undo()
        assert flags(session)[TEXT] is True
        session.undo()
        assert flags(session)[TEXT] is False
        session.redo()
        assert flags(session)[TEXT] is True

    def test_the_flag_is_saved_in_the_file_as_the_desktop_writes_it(
        self, session: Any, tmp_path: Path
    ) -> None:
        flag(session, FILE, True)
        flag(session, DVD, True)
        target = tmp_path / "out.bdstyler"
        session.export(target, tmp_path)
        saved = read(target)["project"]["titles"][0]["subtitle_tracks"]
        assert [each["forced"] for each in saved] == [False, False, True, True]
        loaded = load_project(target).titles[0].subtitle_tracks
        assert [each.forced for each in loaded] == [False, False, True, True]

    def test_a_flag_that_the_desktop_saved_is_shown_and_kept(
        self, editor: ModuleType, tmp_path: Path, sample_project: Project
    ) -> None:
        srt = touch(tmp_path / "disc" / "film.forced.fr.srt")
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=srt, language="fre", forced=True)
        ]
        file = disc(tmp_path / "disc", sample_project)
        phone = opened(editor, file, file.parent)
        [title, *_] = phone.state()["titles"]
        assert title["subtitles"][0]["forced"] is True
        phone.apply("set_disc", {"field": "subtitle_size", "value": "large"})  # another change
        copy = tmp_path / "out.bdstyler"
        phone.export(copy, file.parent)
        assert read(copy)["project"]["titles"][0]["subtitle_tracks"][0]["forced"] is True

    def test_a_file_added_on_the_phone_is_forced_when_its_name_says_so(
        self, session: Any, tmp_path: Path
    ) -> None:
        for name in ("film.forced.fr.srt", "film.fr.srt", "The.Forced.Hand.fr.srt"):
            session.apply(
                "add_subtitle_file", {"title_id": session.film, "path": touch(tmp_path / name)}
            )
        assert flags(session)[4:] == [True, False, False]

    def test_a_video_analysed_on_the_phone_brings_its_forced_streams(
        self, editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def forced_probe(path: Path) -> MediaInfo:
            info = probe(path)
            info.subtitles = [
                SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre", forced=True),
                SubtitleStreamInfo(index=4, codec="subrip", language="eng", forced=True),
                SubtitleStreamInfo(index=5, codec="dvd_subtitle", language="ger", forced=True),
            ]
            return info

        monkeypatch.setattr(media_import, "probe_media", forced_probe)
        session = editor.Editor.new("blank")
        video = touch(tmp_path / "a.mkv").as_posix()
        [film] = session.apply("add_videos", {"paths": [video]})["added"]
        session.film = film
        assert flags(session) == [False, True, True]  # the copied PGS track keeps its own flags


class TestFilesOfEveryFormat:
    """The phone adds whatever file is chosen (its picker takes any); the plan decides what is a
    subtitle file, by the suffix, as it does on the desktop."""

    def test_an_ass_a_ssa_and_a_webvtt_file_are_tracks_that_are_drawn_and_a_text_file_is_not(
        self, session: Any, tmp_path: Path
    ) -> None:
        for name in ("a.fr.ass", "a.de.SSA", "a.en.vtt", "a.it.txt"):
            session.apply(
                "add_subtitle_file", {"title_id": session.film, "path": touch(tmp_path / name)}
            )
        added = tracks(session)[4:]
        assert [track["label"] for track in added] == [
            "a.fr.ass",
            "a.de.SSA",
            "a.en.vtt",
            "a.it.txt",
        ]
        assert [track["language"] for track in added] == ["fre", "ger", "eng", "ita"]
        assert [track["file"] for track in added] == [True] * 4
        assert [track["on_disc"] for track in added] == [True, True, True, False]
        assert [track["drawn"] for track in added] == [True, True, True, False]
        assert [track["number"] for track in added] == [5, 6, 7, None]  # as on the disc

    def test_an_ass_file_can_be_shifted_and_given_a_look_like_an_srt_one(
        self, session: Any, tmp_path: Path
    ) -> None:
        session.apply(
            "add_subtitle_file", {"title_id": session.film, "path": touch(tmp_path / "a.fr.ass")}
        )
        shift(session, 4, -250, color="yellow")
        added = tracks(session)[4]
        assert (added["offset_ms"], added["color"]) == (-250, "yellow")


class TestKeepingTheStyles:
    """Keeping the colors and the places of an ASS or SSA track (EXPERIMENTAL) on the phone: a
    track that is drawn from an ASS or SSA file or stream can, no other track has any to keep."""

    PGS, SRT_STREAM, DVD, ASS_STREAM, SRT_FILE, ASS_FILE = range(6)

    @pytest.fixture
    def styled(self, editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
        def with_ass(path: Path) -> MediaInfo:
            info = probe(path)
            info.subtitles.append(SubtitleStreamInfo(index=6, codec="ass", language="jpn"))
            return info

        monkeypatch.setattr(media_import, "probe_media", with_ass)
        session = editor.Editor.new("blank")
        video = touch(tmp_path / "a.mkv").as_posix()
        [film] = session.apply("add_videos", {"paths": [video]})["added"]
        for name in ("a.es.srt", "a.fr.ass"):
            session.apply("add_subtitle_file", {"title_id": film, "path": touch(tmp_path / name)})
        session.film = film
        return session

    def kept(self, session: Any) -> list[bool]:
        return [track["keep_styles"] for track in tracks(session)]

    def keep(self, session: Any, position: int, value: Any, **values: Any) -> None:
        session.apply(
            "set_subtitle",
            {"title_id": session.film, "position": position, "keep_styles": value, **values},
        )

    def test_a_track_does_not_keep_its_styles_until_it_is_told_to(self, styled: Any) -> None:
        assert self.kept(styled) == [False] * 6

    def test_the_tracks_that_have_styles_are_the_ass_and_ssa_ones(self, styled: Any) -> None:
        assert [track["styled"] for track in tracks(styled)] == [
            False,  # a PGS track that is copied
            False,  # an SRT stream
            False,  # a DVD track that is converted
            True,  # an ASS stream
            False,  # an SRT file
            True,  # an ASS file
        ]

    def test_an_ssa_stream_and_an_upper_case_file_have_styles_too(
        self, editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def with_ssa(path: Path) -> MediaInfo:
            info = probe(path)
            info.subtitles.append(SubtitleStreamInfo(index=6, codec="ssa", language="jpn"))
            return info

        monkeypatch.setattr(media_import, "probe_media", with_ssa)
        session = editor.Editor.new("blank")
        [film] = session.apply("add_videos", {"paths": [touch(tmp_path / "a.mkv").as_posix()]})[
            "added"
        ]
        session.apply("add_subtitle_file", {"title_id": film, "path": touch(tmp_path / "a.ASS")})
        session.film = film
        assert [track["styled"] for track in tracks(session)] == [False, False, False, True, True]

    def test_a_track_that_the_disc_does_not_take_has_none_to_keep(self, styled: Any) -> None:
        styled.apply("set_disc", {"field": "video_format", "value": "720"})
        assert tracks(styled)[self.PGS]["styled"] is False  # a PGS track made for 1080: left out
        assert tracks(styled)[self.ASS_FILE]["styled"] is True

    def test_it_is_set_and_cleared(self, styled: Any) -> None:
        self.keep(styled, self.ASS_STREAM, True)
        self.keep(styled, self.ASS_FILE, True)
        assert self.kept(styled) == [False, False, False, True, False, True]
        assert [t.keep_styles for t in styled.project.titles[0].subtitle_tracks] == self.kept(
            styled
        )
        self.keep(styled, self.ASS_STREAM, False)
        assert self.kept(styled) == [False, False, False, False, False, True]

    def test_each_change_is_one_step_and_a_change_that_changes_nothing_is_not(
        self, styled: Any
    ) -> None:
        steps = len(styled._undo)
        self.keep(styled, self.ASS_FILE, True)
        self.keep(styled, self.ASS_FILE, False)
        assert len(styled._undo) == steps + 2
        self.keep(styled, self.ASS_FILE, False)
        assert len(styled._undo) == steps + 2
        styled.undo()
        assert self.kept(styled)[self.ASS_FILE] is True
        styled.undo()
        assert self.kept(styled)[self.ASS_FILE] is False
        styled.redo()
        assert self.kept(styled)[self.ASS_FILE] is True

    def test_a_track_that_has_no_styles_is_not_refused_the_plan_says_it_has_none_to_keep(
        self, styled: Any
    ) -> None:
        self.keep(styled, self.SRT_FILE, True)
        assert self.kept(styled)[self.SRT_FILE] is True
        assert tracks(styled)[self.SRT_FILE]["styled"] is False

    @pytest.mark.parametrize("value", ["yes", 1, 0, 1.0, [True]])
    def test_what_is_not_a_boolean_is_an_error_and_changes_nothing(
        self, editor: ModuleType, styled: Any, value: Any
    ) -> None:
        self.keep(styled, self.ASS_FILE, True)
        steps = len(styled._undo)
        with pytest.raises(editor.EditError, match="unknown subtitle keep styles flag"):
            self.keep(styled, self.ASS_FILE, value)
        assert self.kept(styled)[self.ASS_FILE] is True
        assert len(styled._undo) == steps

    def test_without_a_value_the_choice_is_left_alone(self, styled: Any) -> None:
        self.keep(styled, self.ASS_FILE, True)
        styled.apply(
            "set_subtitle",
            {"title_id": styled.film, "position": self.ASS_FILE, "language": "ger"},
        )
        assert self.kept(styled)[self.ASS_FILE] is True

    @pytest.mark.parametrize("position", [-1, 6, 9])
    def test_a_track_that_the_title_does_not_have_is_an_error(
        self, styled: Any, position: int
    ) -> None:
        with pytest.raises(KeyError):
            self.keep(styled, position, True)
        assert self.kept(styled) == [False] * 6

    def test_a_good_choice_with_a_bad_look_changes_nothing(
        self, editor: ModuleType, styled: Any
    ) -> None:
        """One call is one step, and a refusal rolls the whole of it back."""
        with pytest.raises(editor.EditError):
            self.keep(styled, self.ASS_FILE, True, color="red")
        assert self.kept(styled) == [False] * 6

    def test_the_other_settings_of_the_track_are_left_as_they_are(self, styled: Any) -> None:
        look(styled, self.ASS_FILE, color="yellow", size="large", language="ger")
        shift(styled, self.ASS_FILE, 40)
        flag(styled, self.ASS_FILE, True)
        self.keep(styled, self.ASS_FILE, True)
        track = tracks(styled)[self.ASS_FILE]
        assert (track["color"], track["size"], track["language"], track["offset_ms"]) == (
            "yellow",
            "large",
            "ger",
            40,
        )
        assert (track["forced"], track["keep_styles"]) == (True, True)

    def test_it_goes_with_the_other_settings_in_one_call(self, styled: Any) -> None:
        steps = len(styled._undo)
        self.keep(styled, self.ASS_FILE, True, offset_ms=40, forced=True)
        track = tracks(styled)[self.ASS_FILE]
        assert (track["keep_styles"], track["offset_ms"], track["forced"]) == (True, 40, True)
        assert len(styled._undo) == steps + 1  # one call, one step

    def test_the_choice_is_saved_in_the_file_as_the_desktop_writes_it(
        self, styled: Any, tmp_path: Path
    ) -> None:
        self.keep(styled, self.ASS_STREAM, True)
        self.keep(styled, self.ASS_FILE, True)
        target = tmp_path / "out.bdstyler"
        styled.export(target, tmp_path)
        saved = read(target)["project"]["titles"][0]["subtitle_tracks"]
        assert [each["keep_styles"] for each in saved] == [False, False, False, True, False, True]
        loaded = load_project(target).titles[0].subtitle_tracks
        assert [each.keep_styles for each in loaded] == [False, False, False, True, False, True]

    def test_a_choice_that_the_desktop_saved_is_shown_and_kept(
        self, editor: ModuleType, tmp_path: Path, sample_project: Project
    ) -> None:
        ass = touch(tmp_path / "disc" / "film.fr.ass")
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=ass, language="fre", keep_styles=True)
        ]
        file = disc(tmp_path / "disc", sample_project)
        phone = opened(editor, file, file.parent)
        [title, *_] = phone.state()["titles"]
        assert title["subtitles"][0]["keep_styles"] is True and title["subtitles"][0]["styled"]
        phone.apply("set_disc", {"field": "subtitle_size", "value": "large"})  # another change
        copy = tmp_path / "out.bdstyler"
        phone.export(copy, file.parent)
        assert read(copy)["project"]["titles"][0]["subtitle_tracks"][0]["keep_styles"] is True
