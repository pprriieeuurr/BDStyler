"""The forced flag of one subtitle track (release 1.5, EXPERIMENTAL): ``with_forced_at``, the
``forced`` word of the name of a subtitle file (``has_forced_token``), what an imported video says
of it (``subtitle_tracks_for``), and how it follows its track.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from bdstyler.core.languages import guess_language, has_forced_token
from bdstyler.core.media_import import Analysis, refreshed_fields, subtitle_tracks_for
from bdstyler.core.slots import video_fields
from bdstyler.core.tracks import (
    TrackError,
    moved_at,
    relabeled_at,
    subtitle_file_track,
    toggled_at,
    with_default_at,
    with_forced_at,
    with_look_at,
    with_offset_at,
)
from bdstyler.models import (
    Project,
    SubtitleColor,
    SubtitleSize,
    SubtitleTrack,
    Title,
)

from .test_tracks_look import media
from .tracks_support import stream, three_tracks


@pytest.fixture
def tracks() -> list[SubtitleTrack]:
    return three_tracks()


class TestWithForcedAt:
    def test_it_flags_a_track_and_clears_the_flag(self, tracks: list[SubtitleTrack]) -> None:
        flagged = with_forced_at(tracks, 2, True)
        assert [t.forced for t in flagged] == [False, False, True]
        assert [t.forced for t in with_forced_at(flagged, 2, False)] == [False] * 3

    def test_a_track_that_is_not_checked_keeps_the_choice(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        result = with_forced_at(tracks, 1, True)
        assert (result[1].enabled, result[1].forced) == (False, True)

    def test_the_other_tracks_and_the_rest_of_the_track_are_left_as_they_are(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        result = with_forced_at(tracks, 2, True)
        assert result[0] == tracks[0] and result[1] == tracks[1]
        kept = copy.copy(result[2])
        kept.forced = False
        assert kept == tracks[2]
        assert [t.default for t in result] == [True, False, False]

    def test_it_does_not_change_the_list_it_is_given(self, tracks: list[SubtitleTrack]) -> None:
        before = copy.deepcopy(tracks)
        result = with_forced_at(tracks, 0, True)
        assert tracks == before
        assert result is not tracks and all(a is not b for a, b in zip(result, tracks, strict=True))

    @pytest.mark.parametrize("value", ["yes", 1, 0, None, 1.0, [True]])
    def test_what_is_not_a_boolean_is_refused(
        self, tracks: list[SubtitleTrack], value: object
    ) -> None:
        with pytest.raises(TrackError, match="forcée"):
            with_forced_at(tracks, 0, value)  # type: ignore[arg-type]
        assert not tracks[0].forced

    @pytest.mark.parametrize("position", [-1, 3, 10])
    def test_a_rank_the_title_does_not_have_is_a_key_error(
        self, tracks: list[SubtitleTrack], position: int
    ) -> None:
        with pytest.raises(KeyError):
            with_forced_at(tracks, position, True)

    def test_it_is_independent_of_the_look_and_of_the_offset(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        looked = with_look_at(tracks, 0, SubtitleColor.YELLOW, SubtitleSize.LARGE)
        both = with_forced_at(with_offset_at(looked, 0, 700), 0, True)
        assert (both[0].color, both[0].size, both[0].offset_ms, both[0].forced) == (
            SubtitleColor.YELLOW,
            SubtitleSize.LARGE,
            700,
            True,
        )
        assert with_look_at(both, 0, None, None)[0].forced
        assert with_offset_at(both, 0, 0)[0].forced

    def test_the_flag_goes_with_the_track(self, tracks: list[SubtitleTrack]) -> None:
        flagged = with_forced_at(tracks, 2, True)
        moved = moved_at(flagged, 2, -2)
        assert [t.forced for t in moved] == [True, False, False]
        assert moved[0].path == Path("film.ger.srt")
        assert toggled_at(flagged, 2, False)[2].forced
        assert toggled_at(flagged, 2, True)[2].forced
        assert with_default_at(flagged, 2)[2].forced
        assert relabeled_at(flagged, 2, "fre")[2].forced


class TestTheWordForcedInTheNameOfAFile:
    @pytest.mark.parametrize(
        "name",
        [
            "film.forced.fr.srt",
            "film.fr.forced.srt",
            "film.FORCED.deu.srt",
            "Film - forced - English.ass",
            "film.pt-BR.forced.vtt",
            "film.forced.pt-BR.srt",
            "film.forced.es-419.srt",
            "film.forced.zh-Hant.srt",
            "film.forced.fr-CA.ssa",
            "film_forced_fr.srt",
            "film.forced.srt",
            "film.en.hi.forced.srt",
            "Film Name.[forced].srt",
            "Film (2020) forced.srt",
            "film.forced.FR.SRT",
        ],
    )
    def test_a_word_of_the_end_of_the_name_that_says_forced(self, name: str) -> None:
        assert has_forced_token(Path(name))

    @pytest.mark.parametrize(
        "name",
        [
            "film.fr.srt",
            "film.srt",
            "film.en.hi.srt",
            "The.Forced.Hand.fr.srt",  # a word of the title
            "forced.fr.srt",  # the first word is the title, as for the language
            "Forced.srt",
            "Forced.Hand.srt",
            "film.forcedfr.srt",
            "film.reinforced.fr.srt",
            "film.forced.hand.fr.srt",
            "film.fr.forced.hand.srt",
            "film.forced_BR.srt",
            "a.b.forced.c.srt",
        ],
    )
    def test_a_word_of_the_title_or_none_is_not_the_flag(self, name: str) -> None:
        assert not has_forced_token(Path(name))

    def test_the_folders_are_not_read(self) -> None:
        assert not has_forced_token(Path("forced/films/film.fr.srt"))
        assert has_forced_token(Path("/films/film.forced.fr.srt"))

    def test_only_the_suffix_is_left_out(self) -> None:
        for suffix in (".srt", ".ass", ".ssa", ".vtt", ".SRT"):
            assert has_forced_token(Path("film.forced.fr" + suffix))
            assert not has_forced_token(Path("film.fr" + suffix))

    @pytest.mark.parametrize(
        ("name", "language"),
        [
            ("film.forced.fr.srt", "fre"),
            ("film.fr.forced.srt", "fre"),
            ("film.FORCED.deu.srt", "ger"),
            ("film.pt-BR.forced.vtt", "por"),
            ("film.forced.pt-BR.srt", "por"),
            ("film.forced.es-419.srt", "spa"),
            ("film.forced.zh-Hant.srt", "chi"),
            ("Film - forced - English.ass", "eng"),
            ("film.forced.srt", "und"),
            ("The.Forced.Hand.fr.srt", "fre"),
        ],
    )
    def test_the_language_is_still_the_right_one(self, name: str, language: str) -> None:
        """Reading the word does not change what the name says of the language."""
        assert guess_language(Path(name)) == language
        assert subtitle_file_track(Path(name)).language == language


class TestAFileTrack:
    def test_a_file_named_forced_is_a_forced_track(self) -> None:
        track = subtitle_file_track(Path("film.forced.fr.srt"))
        assert (track.forced, track.language, track.enabled) == (True, "fre", True)

    def test_any_other_file_is_not(self) -> None:
        assert not subtitle_file_track(Path("film.fr.srt")).forced
        assert not subtitle_file_track(Path("The.Forced.Hand.fr.srt")).forced

    def test_the_rest_of_the_track_is_what_it_was(self) -> None:
        track = subtitle_file_track(Path("films/film.forced.fr.ass"))
        assert track == SubtitleTrack(
            path=Path("films/film.forced.fr.ass"),
            enabled=True,
            language="fre",
            label="film.forced.fr.ass",
            forced=True,
        )
        assert (track.default, track.offset_ms, track.color, track.size) == (False, 0, None, None)


class TestTheTracksOfAVideo:
    def test_a_forced_text_stream_is_a_forced_track(self) -> None:
        (track,) = subtitle_tracks_for(media(stream(3, "subrip", forced=True)))
        assert (track.forced, track.enabled, track.default) == (True, True, True)

    @pytest.mark.parametrize("codec", ["dvd_subtitle", "dvb_subtitle", "ass", "ssa", "mov_text"])
    def test_so_is_a_forced_picture_stream_and_any_other_text_stream(self, codec: str) -> None:
        (track,) = subtitle_tracks_for(media(stream(3, codec, forced=True)))
        assert (track.forced, track.enabled) == (True, True)

    def test_a_forced_pgs_stream_is_not(self) -> None:
        """A copied track keeps the flags of its own pictures: nothing is set for it, and a forced
        PGS stream of a disc rip raises no warning of the plan."""
        (track,) = subtitle_tracks_for(media(stream(3, "hdmv_pgs_subtitle", forced=True)))
        assert (track.forced, track.enabled) == (False, True)
        assert track.default  # it is still the track shown when the title starts

    def test_a_stream_that_is_not_forced_is_not(self) -> None:
        tracks = subtitle_tracks_for(
            media(stream(3, "subrip"), stream(4, "dvd_subtitle"), stream(5, "hdmv_pgs_subtitle"))
        )
        assert [t.forced for t in tracks] == [False, False, False]

    def test_a_stream_that_is_not_burned_is_not_flagged(self) -> None:
        (track,) = subtitle_tracks_for(media(stream(3, "dvb_teletext", forced=True)))
        assert (track.forced, track.enabled, track.default) == (False, False, False)

    def test_the_first_forced_stream_is_still_the_one_shown_at_start(self) -> None:
        tracks = subtitle_tracks_for(
            media(
                stream(3, "subrip"),
                stream(4, "hdmv_pgs_subtitle", forced=True),
                stream(5, "subrip", forced=True),
                stream(6, "dvd_subtitle", forced=True),
            )
        )
        assert [t.default for t in tracks] == [False, True, False, False]
        assert [t.forced for t in tracks] == [False, False, True, True]

    def test_the_choice_of_the_track_at_start_is_not_the_flag(self) -> None:
        tracks = subtitle_tracks_for(media(stream(3, "subrip", forced=True)))
        assert [(t.default, t.forced) for t in with_default_at(tracks, None)] == [(False, True)]


class TestANewAnalysis:
    """The flag follows the track, as the offset and the look do."""

    def flagged_title(self) -> Title:
        info = media(stream(4, "subrip"), stream(5, "subrip"))
        title = Title(name="Film", source_path=Path("films/demo.mkv"), media=info)
        title.subtitle_tracks = [
            *subtitle_tracks_for(info),
            SubtitleTrack(path=Path("film.forced.fr.srt"), language="fre", forced=True),
        ]
        title.subtitle_tracks[1].forced = True
        return title

    def test_the_flag_survives_an_analysis_that_finds_every_stream_again(self) -> None:
        title = self.flagged_title()
        before = copy.deepcopy(title.subtitle_tracks)
        fields = refreshed_fields(title, media(stream(4, "subrip"), stream(5, "subrip")))
        assert "subtitle_tracks" not in fields
        assert title.subtitle_tracks == before

    def test_a_file_keeps_its_flag_when_the_tracks_of_the_video_are_made_again(self) -> None:
        title = self.flagged_title()
        fields = refreshed_fields(title, media(stream(4, "subrip", forced=True)))
        tracks = fields["subtitle_tracks"]
        assert isinstance(tracks, list)
        assert [(t.stream_index, t.forced) for t in tracks if not t.is_file] == [(4, True)]
        (file_track,) = [t for t in tracks if t.is_file]
        assert file_track.forced

    def test_a_new_video_brings_its_own_tracks_and_leaves_the_files_theirs(
        self, sample_project: Project
    ) -> None:
        title = sample_project.titles[0]
        title.subtitle_tracks = self.flagged_title().subtitle_tracks
        info = media(stream(4, "dvd_subtitle", forced=True))
        fields = video_fields(sample_project, title, Analysis(Path("other.mkv"), info))
        tracks = fields["subtitle_tracks"]
        assert [(t.stream_index, t.forced) for t in tracks if not t.is_file] == [(4, True)]
        (file_track,) = [t for t in tracks if t.is_file]
        assert file_track.forced
