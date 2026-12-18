"""The time offset of one subtitle track (release 1.5): ``with_offset_at``, pure like the other
functions of ``core/tracks.py``, and how it follows its track when the title is analysed again.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from bdstyler.core.media_import import Analysis, refreshed_fields
from bdstyler.core.slots import video_fields
from bdstyler.core.tracks import (
    TrackError,
    moved_at,
    relabeled_at,
    subtitle_file_track,
    toggled_at,
    with_default_at,
    with_look_at,
    with_offset_at,
)
from bdstyler.models import (
    MAX_SUBTITLE_OFFSET_MS,
    Project,
    SubtitleColor,
    SubtitleSize,
    SubtitleTrack,
    Title,
)

from .test_tracks_look import SECOND, SUBRIP, media, styled_title
from .tracks_support import three_tracks


@pytest.fixture
def tracks() -> list[SubtitleTrack]:
    return three_tracks()


class TestWithOffsetAt:
    def test_it_shifts_a_track(self, tracks: list[SubtitleTrack]) -> None:
        assert with_offset_at(tracks, 2, 1500)[2].offset_ms == 1500
        assert with_offset_at(tracks, 0, -800)[0].offset_ms == -800

    def test_zero_gives_the_track_back_its_times(self, tracks: list[SubtitleTrack]) -> None:
        shifted = with_offset_at(tracks, 1, 900)
        assert with_offset_at(shifted, 1, 0)[1].offset_ms == 0
        assert with_offset_at(shifted, 1, 0) == tracks

    def test_it_applies_to_a_track_that_is_not_checked_too(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        """The choice is not lost when a track is unchecked: it is simply not applied."""
        result = with_offset_at(tracks, 1, 250)
        assert (result[1].enabled, result[1].offset_ms) == (False, 250)

    def test_the_other_tracks_and_the_rest_of_the_track_are_left_as_they_are(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        result = with_offset_at(tracks, 2, 1500)
        assert result[0] == tracks[0] and result[1] == tracks[1]
        kept = copy.copy(result[2])
        kept.offset_ms = 0
        assert kept == tracks[2]  # the file, the language, the colour: as they were
        assert [t.default for t in result] == [True, False, False]

    def test_it_does_not_change_the_list_it_is_given(self, tracks: list[SubtitleTrack]) -> None:
        before = copy.deepcopy(tracks)
        result = with_offset_at(tracks, 0, 1500)
        assert tracks == before
        assert result is not tracks and all(a is not b for a, b in zip(result, tracks, strict=True))

    @pytest.mark.parametrize("value", [MAX_SUBTITLE_OFFSET_MS, -MAX_SUBTITLE_OFFSET_MS, 1, -1])
    def test_the_bounds_are_an_hour_either_way_and_included(
        self, tracks: list[SubtitleTrack], value: int
    ) -> None:
        assert with_offset_at(tracks, 0, value)[0].offset_ms == value

    @pytest.mark.parametrize("value", [MAX_SUBTITLE_OFFSET_MS + 1, -MAX_SUBTITLE_OFFSET_MS - 1])
    def test_a_number_beyond_an_hour_is_refused(
        self, tracks: list[SubtitleTrack], value: int
    ) -> None:
        with pytest.raises(TrackError, match="3600000"):
            with_offset_at(tracks, 0, value)

    @pytest.mark.parametrize("value", [1.5, 2.0, "100", None, True, False, [1]])
    def test_what_is_not_a_whole_number_of_milliseconds_is_refused(
        self, tracks: list[SubtitleTrack], value: object
    ) -> None:
        with pytest.raises(TrackError, match="entier"):
            with_offset_at(tracks, 0, value)  # type: ignore[arg-type]

    @pytest.mark.parametrize("position", [-1, 3, 10])
    def test_a_rank_the_title_does_not_have_is_a_key_error(
        self, tracks: list[SubtitleTrack], position: int
    ) -> None:
        with pytest.raises(KeyError):
            with_offset_at(tracks, position, 100)

    def test_a_refusal_changes_nothing(self, tracks: list[SubtitleTrack]) -> None:
        before = copy.deepcopy(tracks)
        with pytest.raises(TrackError):
            with_offset_at(tracks, 0, 10**9)
        assert tracks == before

    def test_the_offset_and_the_look_are_independent(self, tracks: list[SubtitleTrack]) -> None:
        looked = with_look_at(tracks, 0, SubtitleColor.YELLOW, SubtitleSize.LARGE)
        both = with_offset_at(looked, 0, 700)
        assert (both[0].color, both[0].size, both[0].offset_ms) == (
            SubtitleColor.YELLOW,
            SubtitleSize.LARGE,
            700,
        )
        again = with_look_at(both, 0, None, None)
        assert again[0].offset_ms == 700


class TestTheOffsetFollowsItsTrack:
    def test_it_goes_with_the_track_when_it_is_moved_checked_or_made_the_default(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        shifted = with_offset_at(tracks, 2, 1500)
        moved = moved_at(shifted, 2, -2)
        assert [t.offset_ms for t in moved] == [1500, 0, 0]
        assert moved[0].path == Path("film.ger.srt")
        assert toggled_at(shifted, 2, False)[2].offset_ms == 1500
        assert toggled_at(shifted, 2, True)[2].offset_ms == 1500
        assert with_default_at(shifted, 2)[2].offset_ms == 1500
        assert relabeled_at(shifted, 2, "fre")[2].offset_ms == 1500

    def test_a_new_file_is_not_shifted(self) -> None:
        assert subtitle_file_track(Path("film.fr.srt")).offset_ms == 0


class TestANewAnalysis:
    """The offset of a track follows the track, as its look does."""

    def shifted_title(self) -> Title:
        title = styled_title()
        title.subtitle_tracks[0].offset_ms = 1500
        title.subtitle_tracks[2].offset_ms = -800
        return title

    def test_the_offset_survives_an_analysis_that_finds_every_stream_again(self) -> None:
        title = self.shifted_title()
        before = copy.deepcopy(title.subtitle_tracks)
        fields = refreshed_fields(title, media(SUBRIP, SECOND))
        assert "subtitle_tracks" not in fields  # the selection is the user's, untouched
        assert title.subtitle_tracks == before

    def test_a_file_keeps_its_offset_when_the_tracks_of_the_video_are_made_again(self) -> None:
        title = self.shifted_title()
        fields = refreshed_fields(title, media(SUBRIP))  # the second stream is gone
        tracks = fields["subtitle_tracks"]
        assert isinstance(tracks, list)
        assert [(t.stream_index, t.offset_ms) for t in tracks if not t.is_file] == [(4, 0)]
        (file_track,) = [t for t in tracks if t.is_file]
        assert file_track.offset_ms == -800

    def test_a_new_video_brings_its_own_tracks_and_leaves_the_files_theirs(
        self, sample_project: Project
    ) -> None:
        title = sample_project.titles[0]
        title.subtitle_tracks = self.shifted_title().subtitle_tracks
        fields = video_fields(sample_project, title, Analysis(Path("other.mkv"), media(SUBRIP)))
        tracks = fields["subtitle_tracks"]
        assert [(t.stream_index, t.offset_ms) for t in tracks if not t.is_file] == [(4, 0)]
        (file_track,) = [t for t in tracks if t.is_file]
        assert file_track.offset_ms == -800
