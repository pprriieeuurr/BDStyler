"""The report of the analysis says what the disc does with each audio track, as the plan decides it
(what the user chose for the sound included), and a new analysis keeps what was chosen.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.core.media_import import (
    Analysis,
    describe_title,
    new_title,
    refreshed_fields,
)
from bdstyler.core.tracks import with_audio_mode
from bdstyler.models import (
    FPS_23_976,
    AudioMode,
    AudioStreamInfo,
    MediaInfo,
    Title,
    VideoStreamInfo,
)

FILM = Path("films/film.mkv")

DTS = AudioStreamInfo(
    index=1, codec="dts", channels=6, bit_rate=1_509_000, language="fre", profile="DTS"
)
TRUEHD = AudioStreamInfo(
    index=2, codec="truehd", channels=6, language="eng", bit_depth=24, channel_layout="5.1(side)"
)
MONO_FLAC = AudioStreamInfo(
    index=3, codec="flac", channels=1, language="ger", bit_depth=16, channel_layout="mono"
)
AC3 = AudioStreamInfo(index=4, codec="ac3", channels=6, bit_rate=448_000, language="spa")
EAC3 = AudioStreamInfo(index=5, codec="eac3", channels=6, language="ita")
STREAMS = (DTS, TRUEHD, MONO_FLAC, AC3, EAC3)


def media(*audio: AudioStreamInfo) -> MediaInfo:
    """A compliant movie (H.264) with these audio streams."""
    return MediaInfo(
        path=FILM,
        container="matroska,webm",
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0,
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_23_976,
            pixel_format="yuv420p",
        ),
        audio=list(audio),
    )


def film(*audio: AudioStreamInfo, mode: AudioMode = AudioMode.AUTO) -> Title:
    """The title of an analysed file, all its audio tracks marked ``mode``."""
    title = new_title(FILM, Analysis(FILM, info=media(*audio)))
    for stream in audio:
        title.audio_tracks = with_audio_mode(title.audio_tracks, stream.index, mode)
    return title


def audio_lines(title: Title) -> dict[int, str]:
    """The lines of the report about audio tracks, by stream."""
    lines = [line for line in describe_title(title) if line.startswith("Audio #")]
    return {int(line.split(" ")[1].lstrip("#")): line for line in lines}


class TestWhatTheReportSays:
    def test_the_lines_of_a_title_that_keeps_nothing_are_what_they_always_were(self) -> None:
        assert audio_lines(film(*STREAMS)) == {
            1: "Audio #1 : DTS 5.1 · 1509 kb/s · 48 kHz · fre — encodée en AC-3 6 canaux",
            2: (
                "Audio #2 : TrueHD 5.1 · 48 kHz · eng — encodée en AC-3 6 canaux (TrueHD sans "
                "cœur AC-3 : ne peut pas être repris tel quel)"
            ),
            3: (
                "Audio #3 : FLAC mono · 48 kHz · ger — encodée en AC-3 2 canaux (codec FLAC non "
                "admis sur Blu-ray)"
            ),
            4: "Audio #4 : AC-3 5.1 · 448 kb/s · 48 kHz · spa — copiée telle quelle",
            5: (
                "Audio #5 : E-AC-3 5.1 · 48 kHz · ita — encodée en AC-3 6 canaux (E-AC-3 : "
                "réservé aux pistes secondaires)"
            ),
        }

    def test_a_dts_track_that_is_kept_is_said_copied_and_experimental(self) -> None:
        line = audio_lines(film(DTS, mode=AudioMode.KEEP))[1]
        assert line == (
            "Audio #1 : DTS 5.1 · 1509 kb/s · 48 kHz · fre — copiée telle quelle en DTS 5.1 "
            "(expérimental)"
        )

    def test_a_lossless_track_that_is_kept_is_said_written_as_lpcm(self) -> None:
        # no reason follows: the reasons of the analysis say why a sound is converted, and it is not
        assert audio_lines(film(TRUEHD, mode=AudioMode.KEEP))[2] == (
            "Audio #2 : TrueHD 5.1 · 48 kHz · eng — écrite en LPCM 5.1 24 bits 48 kHz "
            "(son d'origine, expérimental)"
        )

    def test_a_track_that_cannot_be_kept_is_said_converted_with_the_reason(self) -> None:
        assert audio_lines(film(MONO_FLAC, mode=AudioMode.KEEP))[3] == (
            "Audio #3 : FLAC mono · 48 kHz · ger — encodée en AC-3 2 canaux (codec FLAC non admis "
            "sur Blu-ray) — le son d'origine ne peut pas être gardé : piste mono : le disque la "
            "déclarerait en stéréo"
        )

    def test_the_reason_is_not_said_twice_when_the_analysis_says_it(self) -> None:
        # E-AC-3 is converted whatever the user asks, and the analysis says why: nothing more
        auto, keep = (audio_lines(film(EAC3, mode=mode))[5] for mode in AudioMode)
        assert keep == auto
        assert keep.count("réservé aux pistes secondaires") == 1
        assert "ne peut pas être gardé" not in keep

    def test_an_ac3_track_is_copied_whatever_is_asked(self) -> None:
        auto, keep = (audio_lines(film(AC3, mode=mode))[4] for mode in AudioMode)
        assert auto == keep == "Audio #4 : AC-3 5.1 · 448 kb/s · 48 kHz · spa — copiée telle quelle"

    def test_each_track_says_its_own_fate(self) -> None:
        title = film(*STREAMS)
        title.audio_tracks = with_audio_mode(title.audio_tracks, 1, AudioMode.KEEP)
        lines = audio_lines(title)
        assert lines[1].endswith("copiée telle quelle en DTS 5.1 (expérimental)")
        assert lines[2].endswith("ne peut pas être repris tel quel)")  # the others, as before
        assert lines[3].endswith("admis sur Blu-ray)")

    def test_a_track_that_is_not_burned_is_not_said_kept(self) -> None:
        title = film(DTS, AC3, mode=AudioMode.KEEP)
        title.audio_tracks[0].enabled = False
        assert audio_lines(title)[1].endswith("— non retenue")

    def test_a_title_of_an_older_analysis_does_not_pretend_to_know(self) -> None:
        # a file analysed before the depth of the sound was read: the original cannot be kept
        old = AudioStreamInfo(index=2, codec="truehd", channels=6, language="eng")
        line = audio_lines(film(old, mode=AudioMode.KEEP))[2]
        assert "écrite en LPCM" not in line
        assert "le son d'origine ne peut pas être gardé" in line

    @pytest.mark.parametrize("name", ["en", "de", "es", "it"])
    def test_the_lines_are_in_the_language_of_the_interface(
        self, name: str, language: None
    ) -> None:
        assert i18n.install(name) == name
        report = describe_title(film(DTS, TRUEHD, MONO_FLAC, mode=AudioMode.KEEP))
        lines = [line for line in report if any(name in line for name in ("DTS", "TrueHD", "FLAC"))]
        assert len(lines) == 3
        for line in lines:
            assert "expérimental" not in line and "son d'origine" not in line
            assert "ne peut pas" not in line and "copiée" not in line and "encodée" not in line


class TestANewAnalysis:
    def test_the_sound_that_was_chosen_survives_when_every_stream_is_still_there(self) -> None:
        title = film(DTS, TRUEHD)
        title.audio_tracks = with_audio_mode(title.audio_tracks, 1, AudioMode.KEEP)
        fields = refreshed_fields(title, media(DTS, TRUEHD))
        assert "audio_tracks" not in fields  # the selections are the user's, untouched
        assert title.audio_tracks[0].audio_mode is AudioMode.KEEP

    def test_the_depth_and_the_layout_of_the_sound_are_read_again(self) -> None:
        title = film(AudioStreamInfo(index=2, codec="truehd", channels=6, language="eng"))
        title.audio_tracks = with_audio_mode(title.audio_tracks, 2, AudioMode.KEEP)
        fields = refreshed_fields(title, media(TRUEHD))
        refreshed = fields["media"]
        assert isinstance(refreshed, MediaInfo)
        assert (refreshed.audio[0].bit_depth, refreshed.audio[0].channel_layout) == (
            24,
            "5.1(side)",
        )
        assert title.audio_tracks[0].audio_mode is AudioMode.KEEP

    def test_when_a_stream_is_gone_the_tracks_are_made_again_as_the_default(self) -> None:
        title = film(DTS, TRUEHD, mode=AudioMode.KEEP)
        fields = refreshed_fields(title, media(DTS))  # the TrueHD stream is gone
        tracks = fields["audio_tracks"]
        assert isinstance(tracks, list)
        assert [(t.stream_index, t.audio_mode) for t in tracks] == [(1, AudioMode.AUTO)]
