"""Keeping the styles of an ASS or SSA track (release 1.5, EXPERIMENTAL): ``with_keep_styles_at``,
what an imported video or a subtitle file says of it (nothing: it is a choice), and how the choice
follows its track.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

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
    with_keep_styles_at,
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
    return three_tracks("film.ger.ass")


class TestWithKeepStylesAt:
    def test_it_sets_the_choice_of_a_track_and_clears_it(self, tracks: list[SubtitleTrack]) -> None:
        kept = with_keep_styles_at(tracks, 2, True)
        assert [t.keep_styles for t in kept] == [False, False, True]
        assert [t.keep_styles for t in with_keep_styles_at(kept, 2, False)] == [False] * 3

    def test_a_track_that_is_not_checked_keeps_the_choice(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        result = with_keep_styles_at(tracks, 1, True)
        assert (result[1].enabled, result[1].keep_styles) == (False, True)

    def test_the_other_tracks_and_the_rest_of_the_track_are_left_as_they_are(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        result = with_keep_styles_at(tracks, 2, True)
        assert result[0] == tracks[0] and result[1] == tracks[1]
        undone = copy.copy(result[2])
        undone.keep_styles = False
        assert undone == tracks[2]
        assert [t.default for t in result] == [True, False, False]

    def test_it_does_not_change_the_list_it_is_given(self, tracks: list[SubtitleTrack]) -> None:
        before = copy.deepcopy(tracks)
        result = with_keep_styles_at(tracks, 0, True)
        assert tracks == before
        assert result is not tracks and all(a is not b for a, b in zip(result, tracks, strict=True))

    @pytest.mark.parametrize("value", ["yes", 1, 0, None, 1.0, [True]])
    def test_what_is_not_a_boolean_is_refused(
        self, tracks: list[SubtitleTrack], value: object
    ) -> None:
        with pytest.raises(TrackError, match="garde les styles"):
            with_keep_styles_at(tracks, 0, value)  # type: ignore[arg-type]
        assert not tracks[0].keep_styles

    @pytest.mark.parametrize("position", [-1, 3, 10])
    def test_a_rank_the_title_does_not_have_is_a_key_error(
        self, tracks: list[SubtitleTrack], position: int
    ) -> None:
        with pytest.raises(KeyError):
            with_keep_styles_at(tracks, position, True)

    def test_it_is_independent_of_the_look_the_offset_and_the_flag(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        looked = with_look_at(tracks, 2, SubtitleColor.WHITE, SubtitleSize.LARGE)
        both = with_keep_styles_at(with_forced_at(with_offset_at(looked, 2, 700), 2, True), 2, True)
        track = both[2]
        assert (track.color, track.size, track.offset_ms, track.forced, track.keep_styles) == (
            SubtitleColor.WHITE,
            SubtitleSize.LARGE,
            700,
            True,
            True,
        )
        assert with_look_at(both, 2, None, None)[2].keep_styles
        assert with_offset_at(both, 2, 0)[2].keep_styles
        assert with_forced_at(both, 2, False)[2].keep_styles

    def test_the_choice_goes_with_the_track(self, tracks: list[SubtitleTrack]) -> None:
        kept = with_keep_styles_at(tracks, 2, True)
        moved = moved_at(kept, 2, -2)
        assert [t.keep_styles for t in moved] == [True, False, False]
        assert moved[0].path == Path("film.ger.ass")
        assert toggled_at(kept, 2, False)[2].keep_styles
        assert toggled_at(kept, 2, True)[2].keep_styles
        assert with_default_at(kept, 2)[2].keep_styles
        assert relabeled_at(kept, 2, "fre")[2].keep_styles


class TestWhatIsImported:
    def test_a_subtitle_file_does_not_keep_its_styles_until_it_is_asked_to(self) -> None:
        for name in ("film.fr.ass", "film.fr.ssa", "film.forced.fr.ass", "film.fr.srt"):
            assert subtitle_file_track(Path(name)).keep_styles is False, name

    @pytest.mark.parametrize("codec", ["ass", "ssa", "subrip", "dvd_subtitle", "hdmv_pgs_subtitle"])
    def test_a_stream_of_a_video_does_not_either(self, codec: str) -> None:
        (track,) = subtitle_tracks_for(media(stream(3, codec)))
        assert track.keep_styles is False


class TestANewAnalysis:
    """The choice follows the track, as the offset, the flag and the look do."""

    def styled_title(self) -> Title:
        info = media(stream(4, "ass"), stream(5, "ass"))
        title = Title(name="Film", source_path=Path("films/demo.mkv"), media=info)
        title.subtitle_tracks = [
            *subtitle_tracks_for(info),
            SubtitleTrack(path=Path("film.fr.ass"), language="fre", keep_styles=True),
        ]
        title.subtitle_tracks[1].keep_styles = True
        return title

    def test_the_choice_survives_an_analysis_that_finds_every_stream_again(self) -> None:
        title = self.styled_title()
        before = copy.deepcopy(title.subtitle_tracks)
        fields = refreshed_fields(title, media(stream(4, "ass"), stream(5, "ass")))
        assert "subtitle_tracks" not in fields
        assert title.subtitle_tracks == before

    def test_a_file_keeps_its_choice_when_the_tracks_of_the_video_are_made_again(self) -> None:
        title = self.styled_title()
        fields = refreshed_fields(title, media(stream(4, "ass")))
        tracks = fields["subtitle_tracks"]
        assert isinstance(tracks, list)
        assert [(t.stream_index, t.keep_styles) for t in tracks if not t.is_file] == [(4, False)]
        (file_track,) = [t for t in tracks if t.is_file]
        assert file_track.keep_styles

    def test_a_new_video_brings_its_own_tracks_and_leaves_the_files_theirs(
        self, sample_project: Project
    ) -> None:
        title = sample_project.titles[0]
        title.subtitle_tracks = self.styled_title().subtitle_tracks
        info = media(stream(4, "ass"))
        fields = video_fields(sample_project, title, Analysis(Path("other.mkv"), info))
        tracks = fields["subtitle_tracks"]
        assert [(t.stream_index, t.keep_styles) for t in tracks if not t.is_file] == [(4, False)]
        (file_track,) = [t for t in tracks if t.is_file]
        assert file_track.keep_styles
