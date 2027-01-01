"""Blu-ray compliance: verdicts per stream, descriptions, overall report."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.compliance import (
    VIDEO_FORMATS,
    SubtitleFormat,
    Verdict,
    check_audio,
    check_copy,
    check_media,
    check_subtitle,
    check_video,
    describe_audio,
    describe_video,
    is_lossless,
    subtitle_format,
)
from bdstyler.bdmv.copy_rules import COPY_RULES, CopyRule, has_rule_at
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    AudioStreamInfo,
    FrameRate,
    MediaInfo,
    ScanType,
    SubtitleStreamInfo,
    VideoFormat,
    VideoStreamInfo,
)

INTER, PROG = ScanType.INTERLACED, ScanType.PROGRESSIVE


def video(**changes: Any) -> VideoStreamInfo:
    """A compliant video stream, to be modified field by field."""
    fields: dict[str, Any] = {
        "index": 0,
        "codec": "h264",
        "profile": "High",
        "level": "4.1",
        "width": 1920,
        "height": 1080,
        "frame_rate": FPS_23_976,
        "scan_type": PROG,
        "bit_rate": 25_000_000,
        "pixel_format": "yuv420p",
    }
    return VideoStreamInfo(**{**fields, **changes})


def audio(**changes: Any) -> AudioStreamInfo:
    fields: dict[str, Any] = {
        "index": 1,
        "codec": "ac3",
        "channels": 6,
        "sample_rate": 48_000,
        "bit_rate": 448_000,
        "language": "fre",
    }
    return AudioStreamInfo(**{**fields, **changes})


class TestVideo:
    def test_a_typical_blu_ray_stream_is_kept(self) -> None:
        check = check_video(video())
        assert check.verdict is Verdict.KEEP and check.reasons == ()
        assert check.description == "H.264 High@4.1 · 1920×1080 · 23.976p · 25.0 Mb/s"

    @pytest.mark.parametrize(
        ("size", "rate", "scan"),
        [
            ((1920, 1080), FPS_23_976, PROG),
            ((1920, 1080), FPS_24, PROG),
            ((1920, 1080), FPS_25, INTER),
            ((1920, 1080), FPS_29_97, INTER),
            ((1440, 1080), FPS_23_976, PROG),
            ((1280, 720), FPS_50, PROG),
            ((1280, 720), FPS_59_94, PROG),
            ((720, 576), FPS_25, INTER),
            ((720, 480), FPS_29_97, INTER),
        ],
    )
    def test_admitted_formats(self, size: tuple[int, int], rate: FrameRate, scan: ScanType) -> None:
        width, height = size
        check = check_video(video(width=width, height=height, frame_rate=rate, scan_type=scan))
        assert check.verdict is Verdict.KEEP, check.reasons

    @pytest.mark.parametrize(
        ("changes", "fragment"),
        [
            ({"codec": "hevc", "profile": "Main"}, "codec HEVC non admis"),
            ({"profile": "High 10"}, "profil High 10"),
            ({"profile": "Constrained Baseline"}, "profil Constrained Baseline"),
            ({"level": "5.1"}, "niveau 5.1"),
            ({"level": None}, "niveau inconnu"),
            ({"pixel_format": "yuv420p10le"}, "échantillonnage yuv420p10le"),
            ({"pixel_format": "yuvj420p"}, "échantillonnage yuvj420p"),
            ({"width": 1920, "height": 800}, "résolution 1920×800"),
            ({"frame_rate": FPS_25, "scan_type": PROG}, "cadence 25 progressive"),
            ({"frame_rate": FPS_50}, "cadence 50 progressive non admise en 1920×1080"),
            ({"frame_rate": None}, "cadence inconnue"),
            ({"bit_rate": 45_000_000}, "débit 45.0 Mb/s"),
        ],
    )
    def test_each_rule_explains_itself(self, changes: dict[str, Any], fragment: str) -> None:
        check = check_video(video(**changes))
        assert check.verdict is Verdict.CONVERT
        assert any(fragment in reason for reason in check.reasons), check.reasons

    def test_mpeg2_main_profile_is_kept(self) -> None:
        assert check_video(video(codec="mpeg2video", profile="Main", level="High")).verdict is (
            Verdict.KEEP
        )

    def test_description_of_an_interlaced_stream(self) -> None:
        described = describe_video(video(frame_rate=FPS_29_97, scan_type=INTER, bit_rate=None))
        assert described == "H.264 High@4.1 · 1920×1080 · 29.97i"

    @pytest.mark.parametrize("rate", [FPS_25, FPS_29_97], ids=["25", "29.97"])
    def test_progressive_pictures_coded_as_interlaced_are_compliant(self, rate: FrameRate) -> None:
        """PsF: what a Blu-ray disc carries at 25 and 29.97 pictures a second."""
        check = check_video(video(frame_rate=rate, interlaced_coding=True, bit_rate=None))
        assert check.verdict is Verdict.KEEP and check.reasons == ()
        assert check.description == f"H.264 High@4.1 · 1920×1080 · {rate.label}PsF"


ALL_1080 = (
    "1920×1080 progressif à 23.976 i/s, 1440×1080 progressif (pixels 4:3) à 23.976 i/s, "
    "1920×1080 entrelacé à 25 ou 29.97 i/s"
)
ALL_720 = "1280×720 progressif à 23.976, 50 ou 59.94 i/s"
HD_1080, HD_720 = VideoFormat.HD_1080, VideoFormat.HD_720
#: A 1440×1080 stream whose pixels are 4:3: ffprobe reads its display ratio as 16:9.
ANAMORPHIC: dict[str, Any] = {"width": 1440, "display_aspect_ratio": "16:9"}


def not_copied(video_format: VideoFormat) -> str:
    """The reason that a format no row of the table is gives, naming the formats of the disc."""
    formats = ALL_1080 if video_format is HD_1080 else ALL_720
    return f"copie limitée pour l'instant au H.264 en {formats}"


class TestCopy:
    def test_a_typical_blu_ray_stream_may_be_copied(self) -> None:
        assert check_copy(video()) == ()
        assert check_copy(video(display_aspect_ratio="16:9"), FPS_23_976) == ()

    def test_a_non_compliant_video_gives_its_reasons_alone(self) -> None:
        assert check_copy(video(codec="hevc", profile="Main", frame_rate=FPS_25)) == (
            "codec HEVC non admis (H.264, MPEG-2 ou VC-1)",
            "cadence 25 progressive non admise en 1920×1080",
        )
        # whichever the disc is: a 720 video that is not progressive is no format at all
        interlaced = video(width=1280, height=720, frame_rate=FPS_50, scan_type=INTER)
        assert check_copy(interlaced, FPS_50, HD_720) == (
            "cadence 50 entrelacée non admise en 1280×720",
        )
        # nor is 1080i at 23.976, which no disc has
        assert check_copy(video(scan_type=INTER)) == (
            "cadence 23.976 entrelacée non admise en 1920×1080",
        )

    @pytest.mark.parametrize(
        ("changes", "disc", "video_format"),
        [
            ({}, FPS_23_976, HD_1080),
            (ANAMORPHIC, FPS_23_976, HD_1080),
            ({"frame_rate": FPS_25, "scan_type": INTER}, FPS_25, HD_1080),
            ({"frame_rate": FPS_29_97, "scan_type": INTER}, FPS_29_97, HD_1080),
            ({"width": 1280, "height": 720}, FPS_23_976, HD_720),
            ({"width": 1280, "height": 720, "frame_rate": FPS_50}, FPS_50, HD_720),
            ({"width": 1280, "height": 720, "frame_rate": FPS_59_94}, FPS_59_94, HD_720),
        ],
        ids=[
            "1080p23.976",
            "1440x1080",
            "1080i25",
            "1080i29.97",
            "720p23.976",
            "720p50",
            "720p59.94",
        ],
    )
    def test_every_format_of_the_table_may_be_copied_onto_the_disc_of_its_rate(
        self, changes: dict[str, Any], disc: FrameRate, video_format: VideoFormat
    ) -> None:
        assert check_copy(video(**changes), disc, video_format) == ()
        assert check_copy(video(**changes), None, video_format) == ()

    @pytest.mark.parametrize(
        ("changes", "video_format"),
        [
            ({"codec": "mpeg2video", "profile": "Main", "level": "High"}, HD_1080),
            # the rows are the ones of the table: 1440×1080 is copied progressive at 23.976 only
            ({"width": 1440, "frame_rate": FPS_25, "scan_type": INTER}, HD_1080),
            ({"width": 1440, "frame_rate": FPS_29_97, "scan_type": INTER}, HD_1080),
            # a format is the disc's: a 1280×720 video is no copy for a 1080 disc, nor the reverse
            ({"width": 1280, "height": 720}, HD_1080),
            ({"width": 1280, "height": 720, "frame_rate": FPS_50}, HD_1080),
            ({}, HD_720),
            ({"frame_rate": FPS_25, "scan_type": INTER}, HD_720),
        ],
        ids=[
            "mpeg2",
            "1440x1080i25",
            "1440x1080i29.97",
            "720p-on-1080",
            "720p50-on-1080",
            "1080p-on-720",
            "1080i-on-720",
        ],
    )
    def test_what_is_not_a_row_is_refused_with_the_formats_of_the_disc(
        self, changes: dict[str, Any], video_format: VideoFormat
    ) -> None:
        assert check_video(video(**changes)).verdict is Verdict.KEEP  # a format of the media
        assert check_copy(video(**changes), None, video_format) == (not_copied(video_format),)

    def test_the_formats_are_the_ones_of_the_table(self) -> None:
        assert check_copy(video(codec="mpeg2video", profile="Main", level="High")) == (
            not_copied(HD_1080),
        )
        assert check_copy(video(), None, HD_720) == (not_copied(HD_720),)
        assert not_copied(HD_720).endswith(ALL_720)

    @pytest.mark.parametrize("size", [(1280, 720), (1440, 1080), (1920, 1080)])
    def test_24_images_a_second_say_that_no_disc_declares_them(self, size: tuple[int, int]) -> None:
        # bdmvkit has no (24, 1) format: the table has no row at 24, whatever the size
        found = check_copy(video(width=size[0], height=size[1], frame_rate=FPS_24))
        assert found == ("24 images par seconde : le disque ne les déclare pas",)

    def test_a_row_and_the_sentence_about_24_images_agree(self) -> None:
        # the sentence is for a rate that no row has; a rate that a row has gets the formats
        assert FPS_24 not in {rule.rate for rule in COPY_RULES}
        assert not has_rule_at(FPS_24)
        assert all(has_rule_at(rule.rate) for rule in COPY_RULES)
        # MPEG-2 at 24 is no 24 images sentence: the codec is the first thing a copy asks
        mpeg = check_copy(
            video(codec="mpeg2video", profile="Main", level="High", frame_rate=FPS_24)
        )
        assert mpeg == (not_copied(HD_1080),)

    def test_pixels_that_are_not_square(self) -> None:
        assert check_copy(video(display_aspect_ratio="64:27")) == (
            "image au format 64:27 (16:9 attendu)",
        )

    def test_a_1440x1080_video_whose_pixels_are_square_is_not_16_9(self) -> None:
        assert check_copy(video(width=1440, display_aspect_ratio="4:3")) == (
            "image au format 4:3 (16:9 attendu)",
        )

    def test_an_anamorphic_video_that_does_not_say_its_shape_is_refused(self) -> None:
        # nothing says that its pixels are 4:3: the stream would be refused for it
        assert check_copy(video(width=1440)) == ("forme de l'image non indiquée (16:9 attendu)",)
        # while a 1920×1080 video that says nothing is taken for square pixels
        assert check_copy(video(display_aspect_ratio=None)) == ()

    def test_the_shape_is_the_one_of_the_row(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # every row is shown 16:9; the test reads the shape from the row, not from a constant
        wide = CopyRule(HD_1080, (1920, 1080), FPS_23_976, ScanType.PROGRESSIVE, (4, 3))
        monkeypatch.setattr("bdstyler.bdmv.copy_rules.COPY_RULES", (wide,))
        assert check_copy(video(display_aspect_ratio="16:9")) == (
            "image au format 16:9 (64:27 attendu)",
        )
        assert check_copy(video(display_aspect_ratio="64:27")) == ()
        assert check_copy(video(display_aspect_ratio="128:54")) == ()  # the same shape

    def test_a_ratio_that_is_not_a_ratio_is_refused(self) -> None:
        assert check_copy(video(display_aspect_ratio="0:1")) == (
            "image au format 0:1 (16:9 attendu)",
        )
        assert check_copy(video(display_aspect_ratio="wide")) == (
            "image au format wide (16:9 attendu)",
        )

    def test_the_frame_rate_of_the_disc(self) -> None:
        assert check_copy(video(), FPS_25) == (
            "cadence de 23.976 i/s, celle du disque est de 25 i/s",
        )
        assert check_copy(video(frame_rate=FPS_24), FPS_23_976) == (
            "24 images par seconde : le disque ne les déclare pas",
            "cadence de 24 i/s, celle du disque est de 23.976 i/s",
        )

    @pytest.mark.parametrize(
        ("changes", "disc", "video_format", "found"),
        [
            # a stream that has a row, onto a disc of another rate: only the rate is wrong
            ({"frame_rate": FPS_25, "scan_type": INTER}, FPS_23_976, HD_1080, "25"),
            ({"frame_rate": FPS_25, "scan_type": INTER}, FPS_29_97, HD_1080, "25"),
            ({"frame_rate": FPS_29_97, "scan_type": INTER}, FPS_25, HD_1080, "29.97"),
            ({}, FPS_25, HD_1080, "23.976"),
            ({"width": 1280, "height": 720, "frame_rate": FPS_50}, FPS_59_94, HD_720, "50"),
            ({"width": 1280, "height": 720, "frame_rate": FPS_59_94}, FPS_50, HD_720, "59.94"),
            ({"width": 1280, "height": 720}, FPS_50, HD_720, "23.976"),
        ],
    )
    def test_the_rate_of_every_family_is_the_one_of_the_disc(
        self, changes: dict[str, Any], disc: FrameRate, video_format: VideoFormat, found: str
    ) -> None:
        assert check_copy(video(**changes), disc, video_format) == (
            f"cadence de {found} i/s, celle du disque est de {disc.label} i/s",
        )

    def test_the_reasons_come_in_the_order_format_shape_rate(self) -> None:
        found = check_copy(video(width=1440, display_aspect_ratio="4:3"), FPS_25)
        assert found == (
            "image au format 4:3 (16:9 attendu)",
            "cadence de 23.976 i/s, celle du disque est de 25 i/s",
        )


class TestAudio:
    def test_conformant_ac3_is_kept(self) -> None:
        check = check_audio(audio())
        assert check.verdict is Verdict.KEEP
        assert check.description == "AC-3 5.1 · 448 kb/s · 48 kHz · fre"

    @pytest.mark.parametrize(
        ("changes", "fragment"),
        [
            ({"sample_rate": 44_100}, "44.1 kHz"),
            ({"channels": 8}, "8 canaux"),
            ({"bit_rate": 768_000}, "768 kb/s"),
            ({"codec": "eac3"}, "secondaires"),
            ({"codec": "truehd", "channels": 8}, "choix expérimental « Son d'origine »"),
            ({"codec": "truehd", "channels": 1}, "TrueHD : ne peut pas être repris tel quel"),
            ({"codec": "pcm_s24le"}, "LPCM"),
            ({"codec": "aac"}, "codec AAC non admis"),
            ({"codec": "opus"}, "codec Opus non admis"),
            ({"codec": "dts", "profile": "DTS Express"}, "DTS Express"),
            ({"codec": "dts", "profile": "DTS", "sample_rate": 44_100}, "44.1 kHz"),
        ],
    )
    def test_each_rule_explains_itself(self, changes: dict[str, Any], fragment: str) -> None:
        check = check_audio(audio(**changes))
        assert check.verdict is Verdict.CONVERT
        assert any(fragment in reason for reason in check.reasons), check.reasons

    @pytest.mark.parametrize("profile", ["DTS", "DTS-ES", "DTS-HD MA", "DTS-HD HRA"])
    def test_dts_family_is_conformant(self, profile: str) -> None:
        check = check_audio(audio(codec="dts", profile=profile, bit_rate=None))
        assert check.verdict is Verdict.KEEP
        assert check.description.startswith(f"{profile} 5.1")

    @pytest.mark.parametrize("rate", [96_000, 192_000])
    @pytest.mark.parametrize("profile", ["DTS", "DTS-ES"])
    def test_a_dts_core_above_48_khz_does_not_go_on_a_disc(self, profile: str, rate: int) -> None:
        """The core is 48 kHz on a Blu-ray: bdmvkit writes no other rate for it."""
        check = check_audio(audio(codec="dts", profile=profile, bit_rate=None, sample_rate=rate))
        assert check.verdict is Verdict.CONVERT
        assert check.reasons == (f"fréquence {rate / 1000:g} kHz",)

    @pytest.mark.parametrize("rate", [96_000, 192_000])
    @pytest.mark.parametrize("profile", ["DTS-HD MA", "DTS-HD HRA", "DTS-HD MA + DTS:X"])
    def test_dts_hd_goes_to_96_and_192_khz(self, profile: str, rate: int) -> None:
        check = check_audio(audio(codec="dts", profile=profile, bit_rate=None, sample_rate=rate))
        assert check.verdict is Verdict.KEEP

    @pytest.mark.parametrize(
        ("changes", "lossless"),
        [
            ({"codec": "dts", "profile": "DTS-HD MA + DTS:X"}, True),
            ({"codec": "dts", "profile": "DTS-HD HRA"}, False),
            ({"codec": "dts", "profile": None}, False),
            ({"codec": "truehd"}, True),
            ({"codec": "flac"}, True),
            ({"codec": "pcm_s16le"}, True),
            ({"codec": "dts", "profile": "DTS-HD MA"}, True),
            ({"codec": "dts", "profile": "DTS"}, False),
            ({"codec": "ac3"}, False),
            ({"codec": "aac"}, False),
        ],
    )
    def test_lossless_sources(self, changes: dict[str, Any], lossless: bool) -> None:
        assert is_lossless(audio(**changes)) is lossless

    def test_layout_names(self) -> None:
        assert describe_audio(audio(channels=1, bit_rate=None)).startswith("AC-3 mono · 48 kHz")
        assert describe_audio(audio(codec="aac", channels=2)).startswith("AAC stéréo")
        assert describe_audio(audio(channels=3)).startswith("AC-3 3 canaux")


class TestSubtitles:
    @pytest.mark.parametrize(
        ("codec", "verdict", "fragment"),
        [
            ("hdmv_pgs_subtitle", Verdict.KEEP, ""),
            ("subrip", Verdict.CONVERT, "texte"),
            ("ass", Verdict.CONVERT, "texte"),
            ("dvd_subtitle", Verdict.CONVERT, "convertis en PGS à la compilation"),
            ("dvb_subtitle", Verdict.CONVERT, "convertis en PGS à la compilation"),
            ("xsub", Verdict.CONVERT, "non convertis"),
            ("eia_608", Verdict.CONVERT, "non admis"),
        ],
    )
    def test_formats(self, codec: str, verdict: Verdict, fragment: str) -> None:
        check = check_subtitle(
            SubtitleStreamInfo(index=3, codec=codec, language="eng", forced=True)
        )
        assert check.verdict is verdict
        assert bool(check.reasons) is (verdict is Verdict.CONVERT)
        assert all(fragment in reason for reason in check.reasons)
        assert check.description.endswith("eng · forcés")

    @pytest.mark.parametrize("codec", ["dvd_subtitle", "dvb_subtitle"])
    def test_a_picture_track_is_converted_and_labelled_experimental(self, codec: str) -> None:
        (reason,) = check_subtitle(SubtitleStreamInfo(index=3, codec=codec)).reasons
        assert reason == (
            "sous-titres image (DVD, DVB) : convertis en PGS à la compilation (expérimental, "
            "jamais essayé sur une platine)"
        )

    def test_xsub_has_its_own_sentence(self) -> None:
        check = check_subtitle(SubtitleStreamInfo(index=3, codec="xsub", language="eng"))
        assert check.reasons == (
            "sous-titres image DivX (XSUB) : non convertis en PGS, non gravés",
        )
        assert check.description == "XSUB · eng"

    def test_the_families_of_the_picture_formats(self) -> None:
        assert subtitle_format("dvd_subtitle") is SubtitleFormat.BITMAP
        assert subtitle_format("dvb_subtitle") is SubtitleFormat.BITMAP
        assert subtitle_format("xsub") is SubtitleFormat.OTHER  # not converted
        assert subtitle_format("dvb_teletext") is SubtitleFormat.OTHER
        assert subtitle_format("eia_608") is SubtitleFormat.OTHER

    def test_a_picture_track_does_not_touch_what_the_video_and_sound_allow(self) -> None:
        """Subtitles never count in ``remux_possible``: the verdict of the stream says CONVERT
        (the stream itself is not copied) and the file can still be kept as it is."""
        info = MediaInfo(
            path=Path("film.mkv"),
            duration_ms=60_000,
            video=video(),
            audio=[audio(index=1)],
            subtitles=[SubtitleStreamInfo(index=3, codec="dvd_subtitle")],
        )
        assert check_media(info).remux_possible


class TestReport:
    def media(self, **changes: Any) -> MediaInfo:
        fields: dict[str, Any] = {
            "path": Path("film.mkv"),
            "duration_ms": 60_000,
            "video": video(),
            "audio": [audio(index=1), audio(index=2, codec="dts", profile="DTS")],
            "subtitles": [SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle")],
        }
        return MediaInfo(**{**fields, **changes})

    def test_remux_is_possible_when_video_and_audio_are_conformant(self) -> None:
        report = check_media(self.media())
        assert report.remux_possible and report.notes == ()
        assert report.audio_check(2) is not None and report.audio_check(9) is None

    def test_one_non_conformant_audio_track_prevents_remux(self) -> None:
        report = check_media(self.media(audio=[audio(index=1), audio(index=2, codec="aac")]))
        assert not report.remux_possible

    def test_subtitles_do_not_prevent_remux(self) -> None:
        report = check_media(self.media(subtitles=[SubtitleStreamInfo(index=3, codec="subrip")]))
        assert report.remux_possible

    def test_notes_for_odd_files(self) -> None:
        report = check_media(self.media(video=None, audio=[], duration_ms=0))
        assert not report.remux_possible and report.video is None
        assert len(report.notes) == 3
        assert "aucune piste vidéo" in report.notes[0] and "silence" in report.notes[1]


class TestTheFormatOf720:
    """The 1280 x 720 row of the table that judges a source (EXPERIMENTAL as a disc): what the
    standard admits is not all that the writer makes, and the codes that a disc of it declares
    are those of libbluray.
    """

    def test_the_standard_admits_four_rates_all_progressive(self) -> None:
        assert VIDEO_FORMATS[(1280, 720)] == {
            (FPS_23_976, PROG),
            (FPS_24, PROG),
            (FPS_50, PROG),
            (FPS_59_94, PROG),
        }

    def test_the_writer_makes_the_three_that_it_has_codes_for(self) -> None:
        formats = pytest.importorskip("bdmvkit.formats")
        admitted = {(rate.numerator, rate.denominator) for rate, _ in VIDEO_FORMATS[(1280, 720)]}
        made = set(formats.FORMATS_720)
        # 24 is admitted (code 2 of libbluray) and has no code in the writer's table: a disc is
        # never made at it, and a 24 fps video goes onto a 23.976 disc
        assert admitted - made == {(24, 1)}
        assert made < admitted

    def test_the_codes_are_the_ones_of_libbluray(self) -> None:
        # bd_video_format_e and bd_video_rate_e of bluray.h: BD_VIDEO_FORMAT_720P = 5, and the
        # rates BD_VIDEO_RATE_24000_1001 = 1, _24 = 2, _25 = 3, _30000_1001 = 4, _50 = 6,
        # _60000_1001 = 7
        formats = pytest.importorskip("bdmvkit.formats")
        assert formats.FORMATS_720 == {
            (24000, 1001): (5, 1),
            (50, 1): (5, 6),
            (60000, 1001): (5, 7),
        }
        assert {video_format for video_format, _ in formats.FORMATS_720.values()} == {5}

    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_24, FPS_50, FPS_59_94], ids=str)
    def test_a_video_of_these_rates_is_judged_compliant(self, rate: FrameRate) -> None:
        check = check_video(video(width=1280, height=720, frame_rate=rate, scan_type=PROG))
        assert check.verdict is Verdict.KEEP, check.reasons

    @pytest.mark.parametrize("rate", [FPS_25, FPS_29_97], ids=str)
    def test_the_rates_that_a_720_disc_doubles_are_not_the_standards_for_720(
        self, rate: FrameRate
    ) -> None:
        check = check_video(video(width=1280, height=720, frame_rate=rate, scan_type=PROG))
        assert check.verdict is Verdict.CONVERT
        assert f"cadence {rate.label} progressive non admise en 1280×720" in check.reasons[0]
