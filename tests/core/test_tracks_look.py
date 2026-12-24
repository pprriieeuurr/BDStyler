"""The look of one subtitle track (release 1.5): ``with_look_at``, pure like the other functions of
``core/tracks.py``, and the lists that the title panel and the Android editor offer for it
(``core/subtitle_choices.py``).
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.core.disc_choices import SUBTITLE_COLOR, SUBTITLE_SIZE
from bdstyler.core.media_import import Analysis, refreshed_fields, subtitle_tracks_for
from bdstyler.core.slots import video_fields
from bdstyler.core.subtitle_choices import (
    SUBTITLE_TRACK_COLORS,
    SUBTITLE_TRACK_SIZES,
    look_summary,
    track_look_option,
)
from bdstyler.core.tracks import moved_at, toggled_at, with_default_at, with_look_at
from bdstyler.models import (
    MediaInfo,
    Project,
    SubtitleColor,
    SubtitleSize,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoStreamInfo,
)


@pytest.fixture
def tracks() -> list[SubtitleTrack]:
    return [
        SubtitleTrack(stream_index=3, language="fre", default=True),
        SubtitleTrack(stream_index=4, language="eng", enabled=False),
        SubtitleTrack(path=Path("film.ger.srt"), language="ger", color=SubtitleColor.YELLOW),
    ]


class TestWithLookAt:
    def test_it_gives_a_track_a_color_and_a_size(self, tracks: list[SubtitleTrack]) -> None:
        result = with_look_at(tracks, 1, SubtitleColor.YELLOW, SubtitleSize.LARGE)
        assert (result[1].color, result[1].size) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)

    def test_it_can_give_only_one_of_them(self, tracks: list[SubtitleTrack]) -> None:
        only_size = with_look_at(tracks, 0, None, SubtitleSize.SMALL)
        assert (only_size[0].color, only_size[0].size) == (None, SubtitleSize.SMALL)
        only_color = with_look_at(tracks, 0, SubtitleColor.WHITE, None)
        assert (only_color[0].color, only_color[0].size) == (SubtitleColor.WHITE, None)

    def test_none_gives_back_the_look_of_the_disc(self, tracks: list[SubtitleTrack]) -> None:
        """``None`` clears the choice: the track follows the disc again (and white is a choice)."""
        result = with_look_at(tracks, 2, None, None)
        assert (result[2].color, result[2].size) == (None, None)
        assert result[2] != tracks[2]

    def test_the_other_tracks_and_the_rest_of_the_track_are_left_as_they_are(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        result = with_look_at(tracks, 1, SubtitleColor.YELLOW, SubtitleSize.LARGE)
        assert result[0] == tracks[0] and result[2] == tracks[2]
        kept = copy.copy(result[1])
        kept.color = kept.size = None
        assert kept == tracks[1]  # the stream, the language, the check, "at startup": as they were
        assert [t.default for t in result] == [True, False, False]
        assert [t.enabled for t in result] == [True, False, True]

    def test_it_does_not_change_the_list_it_is_given(self, tracks: list[SubtitleTrack]) -> None:
        before = copy.deepcopy(tracks)
        result = with_look_at(tracks, 0, SubtitleColor.YELLOW, SubtitleSize.LARGE)
        assert tracks == before
        assert result is not tracks and all(a is not b for a, b in zip(result, tracks, strict=True))

    @pytest.mark.parametrize("position", [-1, 3, 10])
    def test_a_rank_the_title_does_not_have_is_a_key_error(
        self, tracks: list[SubtitleTrack], position: int
    ) -> None:
        with pytest.raises(KeyError):
            with_look_at(tracks, position, SubtitleColor.WHITE, None)

    def test_the_look_goes_with_the_track_when_it_is_moved_checked_or_made_the_default(
        self, tracks: list[SubtitleTrack]
    ) -> None:
        styled = with_look_at(tracks, 2, SubtitleColor.YELLOW, SubtitleSize.LARGE)
        moved = moved_at(styled, 2, -2)
        assert (moved[0].path, moved[0].color, moved[0].size) == (
            Path("film.ger.srt"),
            SubtitleColor.YELLOW,
            SubtitleSize.LARGE,
        )
        unchecked = toggled_at(styled, 2, False)
        assert (unchecked[2].color, unchecked[2].size) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)
        default = with_default_at(styled, 2)
        assert default[2].default and (default[2].color, default[2].size) == (
            SubtitleColor.YELLOW,
            SubtitleSize.LARGE,
        )


class TestTheLists:
    def test_the_first_entry_is_the_disc_s_and_the_rest_are_the_disc_s_own_values(self) -> None:
        for track_options, setting in (
            (SUBTITLE_TRACK_COLORS, SUBTITLE_COLOR),
            (SUBTITLE_TRACK_SIZES, SUBTITLE_SIZE),
        ):
            assert track_options[0].value is None and track_options[0].key == ""
            assert [o.key for o in track_options[1:]] == [o.key for o in setting.options]
            assert [o.name for o in track_options[1:]] == [o.name for o in setting.options]

    def test_the_values_are_the_enumerations_of_the_model(self) -> None:
        assert [o.value for o in SUBTITLE_TRACK_COLORS] == [None, *SubtitleColor]
        assert [o.value for o in SUBTITLE_TRACK_SIZES] == [None, *SubtitleSize]

    def test_the_keys_are_the_texts_of_the_project_file(self) -> None:
        assert [o.key for o in SUBTITLE_TRACK_COLORS] == ["", "white", "yellow"]
        assert [o.key for o in SUBTITLE_TRACK_SIZES] == ["", "small", "normal", "large"]

    def test_the_first_entry_says_what_it_is_and_has_a_hint(self) -> None:
        assert SUBTITLE_TRACK_COLORS[0].name == "Comme le disque"
        assert "couleur" in SUBTITLE_TRACK_COLORS[0].tooltip
        assert "taille" in SUBTITLE_TRACK_SIZES[0].tooltip
        assert SUBTITLE_TRACK_COLORS[1].tooltip == ""  # the disc's own names say it all

    def test_an_entry_is_found_by_its_value(self) -> None:
        assert track_look_option(SUBTITLE_TRACK_COLORS, None) is SUBTITLE_TRACK_COLORS[0]
        assert track_look_option(SUBTITLE_TRACK_COLORS, SubtitleColor.YELLOW).key == "yellow"
        assert track_look_option(SUBTITLE_TRACK_SIZES, SubtitleSize.LARGE).key == "large"

    @pytest.mark.parametrize(
        ("name", "names"),
        [
            ("en", ["Like the disc", "White", "Yellow"]),
            ("de", ["Wie die Disc", "Weiß", "Gelb"]),
            ("es", ["Como el disco", "Blancos", "Amarillos"]),
            ("it", ["Come il disco", "Bianchi", "Gialli"]),
            ("pl", ["Jak dla płyty", "Biały", "Żółty"]),
        ],
    )
    def test_the_names_follow_the_language_of_the_interface(
        self, language: None, name: str, names: list[str]
    ) -> None:
        i18n.install(name)
        assert [option.name for option in SUBTITLE_TRACK_COLORS] == names


class TestTheSummary:
    def test_a_track_that_has_the_look_of_the_disc_says_nothing(self) -> None:
        assert look_summary(None, None) == ""

    @pytest.mark.parametrize(
        ("color", "size", "said"),
        [
            (SubtitleColor.YELLOW, SubtitleSize.LARGE, "jaune, grande"),
            (SubtitleColor.WHITE, None, "blanche"),
            (None, SubtitleSize.SMALL, "petite"),
            (None, SubtitleSize.NORMAL, "normale"),
            (SubtitleColor.WHITE, SubtitleSize.NORMAL, "blanche, normale"),
        ],
    )
    def test_it_names_what_the_track_has_of_its_own(
        self, color: SubtitleColor | None, size: SubtitleSize | None, said: str
    ) -> None:
        assert look_summary(color, size) == said

    @pytest.mark.parametrize(
        ("name", "said"),
        [
            ("en", "yellow, large"),
            ("de", "gelb, groß"),
            ("es", "amarilla, grande"),
            ("it", "gialla, grande"),
            ("pl", "żółte, duże"),
        ],
    )
    def test_it_is_translated(self, language: None, name: str, said: str) -> None:
        i18n.install(name)
        assert look_summary(SubtitleColor.YELLOW, SubtitleSize.LARGE) == said


SUBRIP = SubtitleStreamInfo(index=4, codec="subrip", language="eng")
SECOND = SubtitleStreamInfo(index=5, codec="subrip", language="ger")


def media(*subtitles: SubtitleStreamInfo, path: str = "films/demo.mkv") -> MediaInfo:
    return MediaInfo(
        path=Path(path),
        duration_ms=3_600_000,
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        subtitles=list(subtitles),
    )


def styled_title() -> Title:
    """A title with a text track of its video and an SRT file, both with a look of their own."""
    title = Title(name="Film", source_path=Path("films/demo.mkv"), media=media(SUBRIP, SECOND))
    title.subtitle_tracks = [
        *subtitle_tracks_for(title.media),
        SubtitleTrack(path=Path("film.fr.srt"), language="fre"),
    ]
    for track in (title.subtitle_tracks[0], title.subtitle_tracks[2]):
        track.color, track.size = SubtitleColor.YELLOW, SubtitleSize.LARGE
    return title


class TestANewAnalysis:
    """The look of a track follows the track, as what a title does with the sound of one does."""

    def test_the_look_survives_an_analysis_that_finds_every_stream_again(self) -> None:
        title = styled_title()
        before = copy.deepcopy(title.subtitle_tracks)
        fields = refreshed_fields(title, media(SUBRIP, SECOND))
        assert "subtitle_tracks" not in fields  # the selection is the user's, untouched
        assert title.subtitle_tracks == before

    def test_an_srt_file_keeps_its_look_when_the_tracks_of_the_video_are_made_again(self) -> None:
        title = styled_title()
        fields = refreshed_fields(title, media(SUBRIP))  # the second stream is gone
        tracks = fields["subtitle_tracks"]
        assert isinstance(tracks, list)
        assert [(t.stream_index, t.color, t.size) for t in tracks if not t.is_file] == [
            (4, None, None)  # the tracks of the video are those of the file again
        ]
        (file_track,) = [t for t in tracks if t.is_file]
        assert (file_track.color, file_track.size) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)

    def test_a_new_video_brings_its_own_tracks_and_leaves_the_files_theirs(
        self, sample_project: Project
    ) -> None:
        title = sample_project.titles[0]
        title.subtitle_tracks = styled_title().subtitle_tracks
        fields = video_fields(sample_project, title, Analysis(Path("other.mkv"), media(SUBRIP)))
        tracks = fields["subtitle_tracks"]
        assert [(t.stream_index, t.color, t.size) for t in tracks if not t.is_file] == [
            (4, None, None)
        ]
        (file_track,) = [t for t in tracks if t.is_file]
        assert (file_track.color, file_track.size) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)
