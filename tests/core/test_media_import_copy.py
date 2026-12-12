"""The report of the analysis for a title whose video is copied as it is (EXPERIMENTAL): what it
says of every format that the table of the copies holds, of the formats that it does not, and of
the fields of an interlaced video that a copy keeps as they are (the plan decides, the report
says the same).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from bdstyler import i18n
from bdstyler.bdmv.copy_rules import COPY_RULES
from bdstyler.core.media_import import describe_title, title_status
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    AudioStreamInfo,
    Deinterlace,
    EncodingMode,
    FieldOrder,
    FrameRate,
    MediaInfo,
    ScanType,
    Title,
    VideoFormat,
    VideoStreamInfo,
)

FILM = Path("films/film.mkv")
HD_1080, HD_720 = VideoFormat.HD_1080, VideoFormat.HD_720
INTERLACED = ScanType.INTERLACED
#: The rows of the table: the rate of the disc, the format of the disc, what the analysis says of
#: the video, and the way the report names the format.
ROWS: dict[str, tuple[FrameRate, VideoFormat, dict[str, Any], str]] = {
    "1080p23.976": (FPS_23_976, HD_1080, {}, "1920×1080 progressif à 23.976 i/s"),
    "1440x1080p23.976": (
        FPS_23_976,
        HD_1080,
        {"width": 1440, "display_aspect_ratio": "16:9"},
        "1440×1080 progressif (pixels 4:3) à 23.976 i/s",
    ),
    "1080i25": (
        FPS_25,
        HD_1080,
        {"scan_type": INTERLACED, "field_order": FieldOrder.TFF},
        "1920×1080 entrelacé à 25 i/s",
    ),
    "1080i29.97": (
        FPS_29_97,
        HD_1080,
        {"scan_type": INTERLACED, "field_order": FieldOrder.BFF},
        "1920×1080 entrelacé à 29.97 i/s",
    ),
    "720p23.976": (
        FPS_23_976,
        HD_720,
        {"width": 1280, "height": 720},
        "1280×720 progressif à 23.976 i/s",
    ),
    "720p50": (FPS_50, HD_720, {"width": 1280, "height": 720}, "1280×720 progressif à 50 i/s"),
    "720p59.94": (
        FPS_59_94,
        HD_720,
        {"width": 1280, "height": 720},
        "1280×720 progressif à 59.94 i/s",
    ),
}
FORMATS_1080 = (
    "1920×1080 progressif à 23.976 i/s, 1440×1080 progressif (pixels 4:3) à 23.976 i/s, "
    "1920×1080 entrelacé à 25 ou 29.97 i/s"
)
FORMATS_720 = "1280×720 progressif à 23.976, 50 ou 59.94 i/s"
COPIED = " — copiée sans ré-encodage ({format}) si son examen le permet (expérimental)"
KEPT_FIELDS = (
    "Désentrelacement : aucun : les trames de la source entrelacée sont copiées telles quelles "
    "(expérimental)"
)


def film_of(
    key: str, *, encoding: EncodingMode = EncodingMode.REMUX, **choices: Any
) -> tuple[Title, FrameRate, VideoFormat]:
    """A movie that is the format ``key`` of the table (``choices``: what the title is asked for,
    ``video``: what changes of its video), with its disc.
    """
    rate, video_format, analysis, _ = ROWS[key]
    video = {"frame_rate": rate, "width": 1920, "height": 1080, **analysis}
    video.update(choices.pop("video", {}))
    stream = VideoStreamInfo(
        index=0,
        codec="h264",
        profile="High",
        level="4.1",
        average_frame_rate=video["frame_rate"],
        pixel_format="yuv420p",
        **video,
    )
    info = MediaInfo(
        path=FILM,
        container="matroska,webm",
        duration_ms=3_600_000,
        video=stream,
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000)],
    )
    title = Title(name="Film", source_path=FILM, media=info, encoding=encoding, **choices)
    return title, rate, video_format


def video_line(lines: list[str]) -> str:
    (found,) = [line for line in lines if line.startswith("Vidéo")]
    return found


def fields_line(lines: list[str]) -> str | None:
    found = [line for line in lines if line.startswith("Désentrelacement")]
    assert len(found) <= 1
    return found[0] if found else None


class TestEveryFormatOfTheTable:
    def test_the_formats_here_are_the_rows_of_the_table(self) -> None:
        assert len(ROWS) == len(COPY_RULES) == 7

    @pytest.mark.parametrize("key", ROWS)
    def test_a_title_that_asks_for_the_copy_is_said_copied_with_its_format(self, key: str) -> None:
        title, rate, video_format = film_of(key)
        line = video_line(describe_title(title, rate, video_format))
        assert line.endswith("— conforme" + COPIED.format(format=ROWS[key][3]))
        assert title_status(title) == ("✓", "conforme")

    @pytest.mark.parametrize("key", ROWS)
    def test_the_automatic_mode_is_encoded_whatever_the_format(self, key: str) -> None:
        title, rate, video_format = film_of(key, encoding=EncodingMode.AUTO)
        line = video_line(describe_title(title, rate, video_format))
        assert line.endswith(
            "conforme — ré-encodée quand même (la copie est une option expérimentale)"
        )
        assert "copiée sans" not in line

    @pytest.mark.parametrize("key", ROWS)
    def test_a_video_that_is_encoded_anyway_says_nothing_more(self, key: str) -> None:
        title, rate, video_format = film_of(key, encoding=EncodingMode.TRANSCODE)
        assert video_line(describe_title(title, rate, video_format)).endswith("— conforme")

    @pytest.mark.parametrize("key", ROWS)
    def test_the_disc_left_out_says_the_format_too(self, key: str) -> None:
        title, _, video_format = film_of(key)
        line = video_line(describe_title(title, None, video_format))
        assert line.endswith(COPIED.format(format=ROWS[key][3]))


class TestAFormatThatTheDiscDoesNotCopy:
    @pytest.mark.parametrize("key", ["720p23.976", "720p50", "720p59.94"])
    def test_a_720_video_is_no_copy_for_a_1080_disc_which_names_its_own_formats(
        self, key: str
    ) -> None:
        title, rate, _ = film_of(key)
        line = video_line(describe_title(title, rate, HD_1080))
        assert f"copie impossible : copie limitée pour l'instant au H.264 en {FORMATS_1080}" in line

    @pytest.mark.parametrize("key", ["1080p23.976", "1440x1080p23.976"])
    def test_a_1080_video_is_no_copy_for_a_720_disc_which_names_its_own_formats(
        self, key: str
    ) -> None:
        title, _, _ = film_of(key)
        line = video_line(describe_title(title, FPS_23_976, HD_720))
        assert f"copie impossible : copie limitée pour l'instant au H.264 en {FORMATS_720}" in line

    def test_a_video_at_another_rate_than_the_disc_says_the_rate(self) -> None:
        title, _, video_format = film_of("1080i25")
        line = video_line(describe_title(title, FPS_29_97, video_format))
        assert line.endswith(
            "copie impossible : cadence de 25 i/s, celle du disque est de 29.97 i/s"
        )

    def test_an_anamorphic_video_that_does_not_say_its_shape_is_no_copy(self) -> None:
        title, rate, video_format = film_of(
            "1440x1080p23.976", video={"display_aspect_ratio": None}
        )
        line = video_line(describe_title(title, rate, video_format))
        assert "copie impossible : forme de l'image non indiquée (16:9 attendu)" in line


class TestTheFieldsOfACopiedVideo:
    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    @pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.OFF, Deinterlace.FIELDS])
    def test_an_interlaced_video_that_is_copied_keeps_its_fields_as_they_are(
        self, key: str, mode: Deinterlace
    ) -> None:
        title, rate, video_format = film_of(key, deinterlace=mode)
        lines = describe_title(title, rate, video_format)
        assert fields_line(lines) == KEPT_FIELDS
        assert not [line for line in lines if "bwdif" in line or "impossible" in line]

    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    def test_asking_for_deinterlacing_refuses_the_copy_and_says_it_is_encoded_deinterlaced(
        self, key: str
    ) -> None:
        title, rate, video_format = film_of(key, deinterlace=Deinterlace.ON)
        lines = describe_title(title, rate, video_format)
        assert "copie impossible : désentrelacement demandé" in video_line(lines)
        assert fields_line(lines) == "Désentrelacement : désentrelacée à l'encodage (bwdif)"

    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    def test_the_same_video_in_the_automatic_mode_is_deinterlaced(self, key: str) -> None:
        title, rate, video_format = film_of(key, encoding=EncodingMode.AUTO)
        lines = describe_title(title, rate, video_format)
        assert fields_line(lines) == "Désentrelacement : désentrelacée à l'encodage (bwdif)"

    @pytest.mark.parametrize("key", ["1080i25", "1080i29.97"])
    def test_a_video_that_the_disc_cannot_copy_is_deinterlaced_as_before(self, key: str) -> None:
        title, rate, _ = film_of(key)
        lines = describe_title(title, rate, HD_720)
        assert "copiée sans" not in "\n".join(lines)
        assert "bwdif" in (fields_line(lines) or "")

    @pytest.mark.parametrize("key", ["1080p23.976", "1440x1080p23.976", "720p50"])
    def test_a_progressive_video_that_is_copied_has_no_line_about_the_fields(
        self, key: str
    ) -> None:
        title, rate, video_format = film_of(key)
        assert fields_line(describe_title(title, rate, video_format)) is None

    def test_the_fields_asked_for_of_a_progressive_video_refuse_the_copy(self) -> None:
        title, rate, video_format = film_of("1080p23.976", deinterlace=Deinterlace.FIELDS)
        lines = describe_title(title, rate, video_format)
        assert "ré-encodée, copie impossible : 1080i natif demandé" in video_line(lines)


#: What the report says of the video and of the fields of a copied 1080i title, in each language.
TRANSLATED = {
    "en": (
        "copied without re-encoding (1920×1080 interlaced at 25 fps) if its check allows it "
        "(experimental)",
        "Deinterlacing: none: the fields of the interlaced source are copied as they are "
        "(experimental)",
    ),
    "de": (
        "ohne Neukodierung kopiert (1920×1080 interlaced bei 25 fps), wenn die Prüfung es "
        "erlaubt (experimentell)",
        "Deinterlacing: keines: die Halbbilder der Interlaced-Quelle werden unverändert "
        "kopiert (experimentell)",
    ),
    "es": (
        "copiado sin recodificar (1920×1080 entrelazado a 25 fps) si su examen lo permite "
        "(experimental)",
        "Desentrelazado: ninguno: los campos de la fuente entrelazada se copian tal cual "
        "(experimental)",
    ),
    "it": (
        "copiato senza ricodifica (1920×1080 interlacciato a 25 fps) se il suo esame lo "
        "permette (sperimentale)",
        "Deinterlacciamento: nessuno: i campi della sorgente interlacciata vengono copiati "
        "così come sono (sperimentale)",
    ),
}


class TestTranslated:
    @pytest.mark.usefixtures("language")
    def test_the_lines_of_a_copied_1080i_title_are_in_french(self) -> None:
        assert i18n.install("fr") == "fr"
        title, rate, video_format = film_of("1080i25")
        lines = describe_title(title, rate, video_format)
        assert lines[2].endswith(COPIED.format(format="1920×1080 entrelacé à 25 i/s"))
        assert lines[3] == KEPT_FIELDS

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", TRANSLATED)
    def test_the_lines_of_a_copied_1080i_title_are_in_the_language_of_the_interface(
        self, name: str
    ) -> None:
        assert i18n.install(name) == name
        title, rate, video_format = film_of("1080i25")
        lines = describe_title(title, rate, video_format)
        video, fields = TRANSLATED[name]
        # file, container, video, then the fields
        assert lines[2].endswith(" — " + video) and lines[3] == fields
        assert not [line for line in lines if "{" in line or "expérimental" in line]
