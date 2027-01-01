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
    VideoFormat,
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
FLAC = AudioStreamInfo(
    index=6, codec="flac", channels=6, language="eng", bit_depth=24, channel_layout="5.1(side)"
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


def audio_lines(title: Title, normalize: bool = False) -> dict[int, str]:
    """The lines of the report about audio tracks, by stream (``normalize``: on a disc whose
    sounds are brought to one level).
    """
    report = describe_title(title, FPS_23_976, VideoFormat.HD_1080, normalize)
    lines = [line for line in report if line.startswith("Audio #")]
    return {int(line.split(" ")[1].lstrip("#")): line for line in lines}


class TestWhatTheReportSays:
    def test_the_lines_of_a_title_that_keeps_nothing_are_what_they_always_were(self) -> None:
        assert audio_lines(film(*STREAMS)) == {
            1: "Audio #1 : DTS 5.1 · 1509 kb/s · 48 kHz · fre — encodée en AC-3 6 canaux",
            2: (
                "Audio #2 : TrueHD 5.1 · 48 kHz · eng — encodée en AC-3 6 canaux (TrueHD : gardé "
                "seulement avec le choix expérimental « Son d'origine »)"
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
        assert audio_lines(film(FLAC, mode=AudioMode.KEEP))[6] == (
            "Audio #6 : FLAC 5.1 · 48 kHz · eng — écrite en LPCM 5.1 24 bits 48 kHz "
            "(son d'origine, expérimental)"
        )

    def test_a_truehd_track_that_is_kept_is_said_copied_with_its_core(self) -> None:
        assert audio_lines(film(TRUEHD, mode=AudioMode.KEEP))[2] == (
            "Audio #2 : TrueHD 5.1 · 48 kHz · eng — copiée telle quelle en TrueHD 5.1, avec un "
            "cœur AC-3 (expérimental)"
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
        assert lines[2].endswith("« Son d'origine »)")  # the others, as before
        assert lines[3].endswith("admis sur Blu-ray)")

    def test_a_track_that_is_not_burned_is_not_said_kept(self) -> None:
        title = film(DTS, AC3, mode=AudioMode.KEEP)
        title.audio_tracks[0].enabled = False
        assert audio_lines(title)[1].endswith("— non retenue")

    def test_a_title_of_an_older_analysis_does_not_pretend_to_know(self) -> None:
        # a file analysed before the depth of the sound was read: a sound that would be written
        # as LPCM cannot be kept (a TrueHD, which is copied, can: its depth does not matter)
        old = AudioStreamInfo(index=2, codec="flac", channels=6, language="eng")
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


def dvd_line(title: Title) -> str:
    """The line of the report about the only audio track of ``title``, on a DVD."""
    report = describe_title(title, FPS_23_976, VideoFormat.HD_1080, avchd=True)
    (line,) = [line for line in report if line.startswith("Audio #")]
    return line


class TestADvdCarriesNoTrueHd:
    """An AVCHD disc has no TrueHD: the report does not say what a Blu-ray would do with one."""

    SEVEN = AudioStreamInfo(
        index=2, codec="truehd", channels=8, language="eng", bit_depth=24, channel_layout="7.1"
    )
    CONVERTED = (
        "Audio #2 : TrueHD {layout} · 48 kHz · eng — encodée en AC-3 6 canaux (un disque AVCHD ne "
        "porte pas de TrueHD)"
    )

    def test_a_track_that_is_converted_says_why(self) -> None:
        assert dvd_line(film(TRUEHD)) == self.CONVERTED.format(layout="5.1")
        assert dvd_line(film(self.SEVEN)) == self.CONVERTED.format(layout="7.1")

    def test_a_track_that_is_not_burned_says_the_same(self) -> None:
        title = film(self.SEVEN)
        title.audio_tracks[0].enabled = False
        assert dvd_line(title) == (
            "Audio #2 : TrueHD 7.1 · 48 kHz · eng — non retenue (un disque AVCHD ne porte pas de "
            "TrueHD)"
        )

    def test_a_track_that_lpcm_takes_is_said_written_as_lpcm(self) -> None:
        line = dvd_line(film(TRUEHD, mode=AudioMode.KEEP))
        assert "— écrite en LPCM 5.1 24 bits 48 kHz" in line

    def test_a_track_asked_to_be_kept_that_lpcm_cannot_take_is_not_sent_to_the_choice(
        self,
    ) -> None:
        line = dvd_line(film(self.SEVEN, mode=AudioMode.KEEP))
        start = self.CONVERTED.format(layout="7.1")
        assert line.startswith(f"{start} — le son d'origine ne peut pas être gardé : ")
        assert "« Son d'origine »" not in line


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


#: What a compliant AC-3 track says when the disc copies it, and when it encodes it again.
AC3_COPIED = "Audio #4 : AC-3 5.1 · 448 kb/s · 48 kHz · spa — copiée telle quelle"
AC3_AGAIN = (
    "Audio #4 : AC-3 5.1 · 448 kb/s · 48 kHz · spa — encodée en AC-3 6 canaux (ré-encodée pour en "
    "régler le volume, avec une petite perte)"
)


class TestWhenTheVolumeIsNormalized:
    """On a disc whose sounds are brought to one level, a copy cannot be, so an AC-3 that would be
    copied is encoded again: the report says so, as the plan does, and says nothing else
    differently.
    """

    def test_a_compliant_ac3_is_said_encoded_again_and_why(self) -> None:
        assert audio_lines(film(AC3), normalize=True)[4] == AC3_AGAIN

    def test_the_same_track_is_said_copied_when_the_volume_is_not_set(self) -> None:
        assert audio_lines(film(AC3))[4] == AC3_COPIED
        assert audio_lines(film(AC3), normalize=False)[4] == AC3_COPIED

    def test_what_is_encoded_anyway_says_the_same_as_before(self) -> None:
        # DTS, TrueHD, FLAC, E-AC-3 converted: their reasons are those of the analysis
        title = film(DTS, TRUEHD, MONO_FLAC, EAC3)
        assert audio_lines(title, normalize=True) == audio_lines(title)

    def test_a_sound_that_the_user_keeps_is_not_touched(self) -> None:
        for stream in (DTS, TRUEHD, AC3):
            title = film(stream, mode=AudioMode.KEEP)
            assert audio_lines(title, normalize=True) == audio_lines(title), stream.codec
        assert audio_lines(film(AC3, mode=AudioMode.KEEP), normalize=True)[4] == AC3_COPIED

    def test_a_sound_that_cannot_be_kept_is_encoded_with_its_reason_and_nothing_more(self) -> None:
        title = film(MONO_FLAC, mode=AudioMode.KEEP)
        assert audio_lines(title, normalize=True) == audio_lines(title)
        assert "ré-encodée" not in audio_lines(title, normalize=True)[3]

    def test_each_track_says_its_own_fate(self) -> None:
        title = film(DTS, AC3)
        title.audio_tracks = with_audio_mode(title.audio_tracks, 1, AudioMode.KEEP)
        lines = audio_lines(title, normalize=True)
        assert lines[1].endswith("copiée telle quelle en DTS 5.1 (expérimental)")
        assert lines[4] == AC3_AGAIN

    def test_an_ac3_with_three_channels_is_said_stereo_as_the_plan_writes_it(self) -> None:
        three = AudioStreamInfo(index=4, codec="ac3", channels=3, bit_rate=192_000, language="spa")
        line = audio_lines(film(three), normalize=True)[4]
        assert "encodée en AC-3 2 canaux (ré-encodée pour en régler le volume" in line

    def test_a_track_that_is_not_burned_says_it(self) -> None:
        title = film(DTS, AC3)
        title.audio_tracks[1].enabled = False
        assert audio_lines(title, normalize=True)[4].endswith("— non retenue")

    def test_the_report_of_the_title_is_otherwise_the_same(self) -> None:
        title = film(AC3)
        on, off = (
            describe_title(title, FPS_23_976, VideoFormat.HD_1080, flag) for flag in (True, False)
        )
        assert [line for line in on if not line.startswith("Audio #")] == [
            line for line in off if not line.startswith("Audio #")
        ]
        assert describe_title(title) == off  # the default is a disc without the setting

    @pytest.mark.parametrize(
        ("name", "said"),
        [
            ("en", "(encoded again to set its volume, with a small loss)"),
            ("de", "(erneut kodiert, um die Lautstärke einzustellen, mit geringem Verlust)"),
            ("es", "(codificada de nuevo para ajustar el volumen, con una pequeña pérdida)"),
            ("it", "(codificata di nuovo per regolare il volume, con una piccola perdita)"),
        ],
    )
    def test_the_line_is_in_the_language_of_the_interface(
        self, name: str, said: str, language: None
    ) -> None:
        assert i18n.install(name) == name
        report = describe_title(film(AC3), FPS_23_976, VideoFormat.HD_1080, True)
        [line] = [each for each in report if "#4" in each]
        assert line.endswith(said)
        assert "ré-encodée" not in line
