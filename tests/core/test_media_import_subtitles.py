"""Subtitle tracks of an imported video: the picture tracks of a DVD or a DVB recording are
converted (checked on import, eligible for the start), and the analysis report says what becomes of
each subtitle stream of the file, as the plan decides it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.core.media_import import (
    Analysis,
    describe_title,
    new_title,
    refreshed_fields,
    subtitle_tracks_for,
)
from bdstyler.models import (
    MediaInfo,
    SubtitleStreamInfo,
    Title,
    VideoFormat,
    VideoStreamInfo,
)

FILM = Path("films/film.mkv")


def media(*subtitles: SubtitleStreamInfo, size: tuple[int, int] = (1920, 1080)) -> MediaInfo:
    return MediaInfo(
        path=FILM,
        container="matroska,webm",
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0, codec="h264", profile="High", level="4.1", width=size[0], height=size[1]
        ),
        subtitles=list(subtitles),
    )


def stream(index: int, codec: str, language: str = "fre", **fields: object) -> SubtitleStreamInfo:
    return SubtitleStreamInfo(index=index, codec=codec, language=language, **fields)  # type: ignore[arg-type]


def subtitle_lines(title: Title, video_format: VideoFormat = VideoFormat.HD_1080) -> dict[int, str]:
    """The subtitle lines of the report, by the number of the stream, as the fate that they say."""
    found = (
        re.match(r"(?:Sous-titres|Subtitles) #(\d+)\s?:.* — (.*)$", line)
        for line in describe_title(title, video_format=video_format)
    )
    return {int(match.group(1)): match.group(2) for match in found if match is not None}


def title_of(info: MediaInfo) -> Title:
    return new_title(FILM, Analysis(FILM, info=info))


class TestPictureTracksOnImport:
    def test_a_forced_picture_track_is_eligible_as_the_one_shown_at_start(self) -> None:
        """A DVD or DVB track is converted, so its forced flag is worth what a text track's is:
        the first forced track that can be burned is the one, and only that one."""
        tracks = subtitle_tracks_for(
            media(
                stream(3, "dvd_subtitle", forced=True),
                stream(4, "dvb_subtitle", forced=True),
                stream(5, "subrip", forced=True),
            )
        )
        assert [(t.enabled, t.default) for t in tracks] == [
            (True, True),
            (True, False),
            (True, False),
        ]

    def test_a_picture_track_is_not_the_one_shown_at_start_unless_it_is_forced(self) -> None:
        tracks = subtitle_tracks_for(media(stream(3, "dvd_subtitle"), stream(4, "dvb_subtitle")))
        assert [(t.enabled, t.default) for t in tracks] == [(True, False), (True, False)]

    def test_a_forced_track_that_is_not_burned_is_not_the_one_either(self) -> None:
        tracks = subtitle_tracks_for(
            media(stream(3, "xsub", forced=True), stream(4, "dvd_subtitle", forced=True))
        )
        assert [(t.enabled, t.default) for t in tracks] == [(False, False), (True, True)]

    def test_a_picture_track_keeps_its_choice_when_the_title_is_analyzed_again(self) -> None:
        info = media(stream(3, "dvd_subtitle"), stream(4, "dvb_subtitle", "eng"))
        title = title_of(info)
        title.subtitle_tracks[0].enabled = False  # the user unchecked the first one
        title.subtitle_tracks[1].language = "ger"
        assert "subtitle_tracks" not in refreshed_fields(title, info)  # what the user chose stays
        # a file whose streams are no longer those of the title: the tracks are made again, and
        # a picture track is checked like any other that can be burned
        other = media(stream(9, "dvb_subtitle", "spa"))
        (fresh,) = refreshed_fields(title, other)["subtitle_tracks"]
        assert (fresh.stream_index, fresh.enabled, fresh.language) == (9, True, "spa")


class TestTheReportSaysWhatBecomesOfEachStream:
    """The line used to end with "pas encore gravés" for every stream of the file."""

    def test_each_kind_has_its_own_fate(self) -> None:
        title = title_of(
            media(
                stream(3, "hdmv_pgs_subtitle"),
                stream(4, "subrip", "eng"),
                stream(5, "dvd_subtitle", "ger"),
                stream(6, "dvb_subtitle", "spa"),
                stream(7, "xsub", "ita"),
                stream(8, "eia_608", "eng"),
            )
        )
        for track in title.subtitle_tracks:
            track.enabled = True  # the report is about what the plan does with a checked track
        fates = subtitle_lines(title)
        assert fates[3] == "repris tels quels"
        assert fates[4] == "sous-titres texte : rendus en images PGS à la compilation"
        assert fates[5] == fates[6]
        assert "convertis en PGS à la compilation" in fates[5] and "expérimental" in fates[5]
        assert "platine" in fates[5]
        assert "non convertis" in fates[7] and "XSUB" in fates[7]
        assert "non gravé" in fates[8]
        assert not any("pas encore gravés" in fate for fate in fates.values())

    def test_a_track_that_is_not_checked_is_not_kept(self) -> None:
        title = title_of(media(stream(3, "hdmv_pgs_subtitle"), stream(4, "dvd_subtitle")))
        for track in title.subtitle_tracks:
            track.enabled = False
        assert subtitle_lines(title) == {3: "non retenus", 4: "non retenus"}

    def test_a_stream_without_a_track_is_not_kept(self) -> None:
        title = title_of(media(stream(3, "subrip")))
        title.subtitle_tracks = []
        assert subtitle_lines(title) == {3: "non retenus"}

    @pytest.mark.parametrize(
        ("size", "video_format", "fate"),
        [
            ((1920, 1080), VideoFormat.HD_1080, "repris tels quels"),
            ((1280, 720), VideoFormat.HD_720, "repris tels quels"),
            (
                (1280, 720),
                VideoFormat.HD_1080,
                "non gravés : faits pour une image de 1280×720, le disque est en 1920×1080",
            ),
            (
                (1920, 1080),
                VideoFormat.HD_720,
                "non gravés : faits pour une image de 1920×1080, le disque est en 1280×720",
            ),
        ],
        ids=["1080-on-1080", "720-on-720", "720-on-1080", "1080-on-720"],
    )
    def test_a_pgs_track_is_copied_only_for_the_picture_of_the_disc(
        self, size: tuple[int, int], video_format: VideoFormat, fate: str
    ) -> None:
        """The plan copies a PGS stream made for the size of the disc and refuses another one
        (``title.subtitle_pgs_resized``): the report says the same."""
        title = title_of(media(stream(3, "hdmv_pgs_subtitle"), size=size))
        assert subtitle_lines(title, video_format) == {3: fate}

    def test_a_picture_track_is_converted_whatever_the_size_of_the_video(self) -> None:
        title = title_of(media(stream(3, "dvd_subtitle"), size=(720, 480)))
        assert "convertis en PGS" in subtitle_lines(title, VideoFormat.HD_720)[3]

    def test_the_fates_are_said_in_the_language_of_the_interface(self, language: None) -> None:
        assert i18n.install("en") == "en"
        title = title_of(media(stream(3, "hdmv_pgs_subtitle"), stream(4, "dvd_subtitle")))
        fates = subtitle_lines(title)
        assert fates[3] == "copied as they are"
        assert "converted to PGS when compiling" in fates[4]
        assert "experimental" in fates[4] and "never tried on a player" in fates[4]
