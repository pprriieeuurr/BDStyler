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
            "copie impossible : cadence de 25 i/s, celle du disque est de 29.97 i/s ; il faut "
            "un disque 1080i à 25 i/s, à régler dans la fenêtre de compilation"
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


class TestAForcedCopy:
    """A copy that the user forces (``Title.copy_unchecked``, issue #30): the report says that it
    is one, and that what the analysis finds against the video is what the copy goes without —
    not that the video is "to convert", which the plan does not do with it.
    """

    @staticmethod
    def forced(
        key: str, *, encoding: EncodingMode = EncodingMode.REMUX, **video: Any
    ) -> tuple[Title, FrameRate, VideoFormat]:
        """The title of the format ``key`` with its copy forced; ``video``: what its analysis
        says of the video, over what the format has it say.
        """
        title, rate, video_format = film_of(key, encoding=encoding, copy_unchecked=True)
        assert title.media is not None and title.media.video is not None
        for name, value in video.items():
            setattr(title.media.video, name, value)
        return title, rate, video_format

    @pytest.mark.parametrize("key", ROWS)
    def test_a_forced_copy_is_a_warning_of_the_list_of_titles(self, key: str) -> None:
        assert title_status(self.forced(key)[0]) == ("⚠", "copie forcée")
        assert title_status(film_of(key)[0]) == ("✓", "conforme")  # the same title, not forced

    @pytest.mark.parametrize("key", ROWS)
    def test_it_is_one_for_the_disc_that_takes_it_too(self, key: str) -> None:
        title, rate, video_format = self.forced(key)
        assert title_status(title, rate, video_format) == ("⚠", "copie forcée")
        assert title_status(film_of(key)[0], rate, video_format) == ("✓", "conforme")

    def test_what_the_analysis_finds_against_the_video_changes_nothing_for_the_status(self) -> None:
        title, rate, video_format = self.forced("1080p23.976", level="5.1")
        assert title_status(title, rate, video_format) == ("⚠", "copie forcée")

    @pytest.mark.parametrize(
        ("key", "video_format", "rate"),
        [
            ("720p50", HD_1080, FPS_23_976),  # the trap: a 720p50 video on the default disc
            ("720p50", HD_1080, FPS_50),
            ("1080p23.976", HD_720, FPS_23_976),
            ("1080p23.976", HD_1080, FPS_25),  # not the rate of the disc
            ("1080i25", HD_1080, FPS_29_97),
        ],
    )
    def test_it_is_an_error_of_the_list_for_a_disc_that_cannot_take_the_video(
        self, key: str, video_format: VideoFormat, rate: FrameRate
    ) -> None:
        """The compilation would stop: the list says so, it does not promise a copy."""
        title = self.forced(key)[0]
        assert title_status(title, rate, video_format) == ("✗", "copie forcée impossible")
        assert title_status(title) == ("⚠", "copie forcée")  # no disc at hand: some disc could

    @pytest.mark.parametrize("mode", [Deinterlace.ON, Deinterlace.FIELDS])
    def test_a_filter_that_is_asked_for_is_an_error_of_the_list(self, mode: Deinterlace) -> None:
        title, rate, video_format = film_of("1080p23.976", copy_unchecked=True, deinterlace=mode)
        assert title_status(title, rate, video_format) == ("✗", "copie forcée impossible")

    def test_a_title_that_is_not_analysed_or_has_no_video_keeps_its_own_status(self) -> None:
        title = Title(name="Film", source_path=FILM, encoding=EncodingMode.REMUX)
        title.copy_unchecked = True
        assert title_status(title, FPS_23_976, HD_1080) == ("?", "non analysé")

    @pytest.mark.parametrize("key", ROWS)
    def test_a_video_that_passes_says_it_is_copied_forced_with_its_format(self, key: str) -> None:
        title, rate, video_format = self.forced(key)
        line = video_line(describe_title(title, rate, video_format))
        fate = f"copiée sans ré-encodage ({ROWS[key][3]}), copie forcée (à vos risques)"
        assert line.endswith(f"— conforme — {fate}")
        assert "si son examen le permet" not in line

    @pytest.mark.parametrize(
        ("changes", "said"),
        [
            ({"level": "5.1"}, "niveau 5.1 (4.1 au plus)"),
            ({"profile": "High 10", "pixel_format": "yuv420p10le"}, "profil High 10 non admis"),
            ({"bit_rate": 90_000_000}, "débit 90.0 Mb/s (40 Mb/s au plus)"),
        ],
    )
    def test_what_the_analysis_finds_against_the_video_is_what_the_copy_goes_without(
        self, changes: dict[str, Any], said: str
    ) -> None:
        title, rate, video_format = self.forced("1080p23.976", **changes)
        line = video_line(describe_title(title, rate, video_format))
        assert said in line and "à convertir" not in line
        assert line.endswith(
            "— mais copiée sans ré-encodage (1920×1080 progressif à 23.976 i/s) : copie forcée "
            "(à vos risques)"
        )
        assert title_status(title) == ("⚠", "copie forcée")

    def test_the_same_video_whose_copy_is_not_forced_is_to_convert(self) -> None:
        title, rate, video_format = film_of("1080p23.976")
        assert title.media is not None and title.media.video is not None
        title.media.video.level = "5.1"
        line = video_line(describe_title(title, rate, video_format))
        assert line.endswith("— à convertir : niveau 5.1 (4.1 au plus)")
        assert title_status(title) == ("↻", "à convertir")

    @pytest.mark.parametrize("encoding", [EncodingMode.AUTO, EncodingMode.TRANSCODE])
    def test_a_title_that_is_encoded_has_no_copy_to_force(self, encoding: EncodingMode) -> None:
        title, rate, video_format = self.forced("1080p23.976", encoding=encoding, level="5.1")
        line = video_line(describe_title(title, rate, video_format))
        assert line.endswith("— à convertir : niveau 5.1 (4.1 au plus)")
        assert title_status(title) == ("↻", "à convertir")
        title, rate, video_format = self.forced("1080p23.976", encoding=encoding)
        assert title_status(title) == ("✓", "conforme")
        assert "forcée" not in video_line(describe_title(title, rate, video_format))

    def test_a_disc_that_cannot_take_the_video_says_that_the_compilation_stops(self) -> None:
        stops = " (la compilation s'arrêtera)"
        title, rate, _ = self.forced("1080p23.976", level="5.1")
        line = video_line(describe_title(title, rate, HD_720))
        assert "— à convertir : niveau 5.1 (4.1 au plus) — copie forcée impossible : " in line
        assert line.endswith(stops) and "ré-encodée" not in line
        title, rate, _ = self.forced("720p50")
        line = video_line(describe_title(title, rate, HD_1080))
        assert "conforme — copie forcée impossible : copie limitée" in line
        assert line.endswith(stops) and "ré-encodée" not in line

    def test_a_title_that_is_not_forced_is_encoded_for_that_disc_and_says_why(self) -> None:
        title, rate, _ = film_of("1080p23.976")
        assert title.media is not None and title.media.video is not None
        title.media.video.level = "5.1"
        line = video_line(describe_title(title, rate, HD_720))
        assert line.endswith("— à convertir : niveau 5.1 (4.1 au plus)")  # no copy, no forcing
        title, rate, _ = film_of("720p50")
        line = video_line(describe_title(title, rate, HD_1080))
        assert "conforme — ré-encodée, copie impossible : copie limitée" in line
        assert "forcée" not in line

    def test_a_filter_that_is_asked_for_is_told_with_the_copy_that_it_stops(self) -> None:
        title, rate, video_format = film_of(
            "1080p23.976", copy_unchecked=True, deinterlace=Deinterlace.ON
        )
        line = video_line(describe_title(title, rate, video_format))
        assert line.endswith(
            "— conforme — copie forcée impossible : désentrelacement demandé "
            "(la compilation s'arrêtera)"
        )

    def test_the_disc_to_choose_is_told_with_the_copy_that_stops(self) -> None:
        """The 720p50 video on the default disc (issue #30): the way out is the disc."""
        title, rate, _ = self.forced("720p50")
        line = video_line(describe_title(title, rate, HD_1080))
        assert "il faut un disque 720p à 50 i/s, à régler dans la fenêtre de compilation" in line
        assert line.endswith("(la compilation s'arrêtera)")

    @pytest.mark.parametrize(
        ("key", "video_format", "rate"),
        [
            ("720p50", HD_1080, FPS_23_976),
            ("1080p23.976", HD_1080, FPS_25),
            ("1080i25", HD_1080, FPS_23_976),  # an interlaced video is not said to be deinterlaced
        ],
    )
    def test_a_title_at_which_the_compilation_stops_is_not_said_to_be_converted(
        self, key: str, video_format: VideoFormat, rate: FrameRate
    ) -> None:
        """Nothing is converted, woven or deinterlaced at a title that stops the compilation: the
        lines about the rate and the fields describe an encoding that will not happen.
        """
        title = self.forced(key)[0]
        lines = describe_title(title, rate, video_format)
        assert [line for line in lines if line.startswith(("Cadence", "Désentrelacement"))] == []
        # the same title, not forced, is encoded: the line about its rate is there
        title = film_of(key)[0]
        lines = describe_title(title, rate, video_format)
        assert [line for line in lines if line.startswith("Cadence")]

    def test_an_interlaced_video_keeps_the_line_about_its_fields(self) -> None:
        title, rate, video_format = self.forced("1080i25", level="5.1")
        assert fields_line(describe_title(title, rate, video_format)) == KEPT_FIELDS

    @pytest.mark.parametrize("key", ["1080p23.976", "720p50"])
    def test_a_video_that_no_disc_could_copy_is_no_forced_copy(self, key: str) -> None:
        title, _, _ = self.forced(key, codec="hevc")
        assert title_status(title) == ("↻", "à convertir")
        title, _, _ = self.forced(key, width=1000, height=500)
        assert title_status(title)[0] != "⚠"


#: What the report says of a forced copy, in each language: the label of the title in the list,
#: and the end of the line of its video, whose format is named as in the language.
FORCED_TRANSLATED = {
    "en": ("forced copy", "forced copy (at your own risk)"),
    "de": ("erzwungene Kopie", "erzwungene Kopie (auf eigenes Risiko)"),
    "es": ("copia forzada", "copia forzada (por tu cuenta y riesgo)"),
    "it": ("copia forzata", "copia forzata (a proprio rischio)"),
    "pl": ("wymuszona kopia", "wymuszona kopia (na własne ryzyko)"),
}
#: ... and of a forced copy that the disc cannot take: the label, and the end of the line.
FORCED_IMPOSSIBLE_TRANSLATED = {
    "en": ("forced copy impossible", "forced copy impossible: "),
    "de": ("erzwungene Kopie unmöglich", "erzwungene Kopie unmöglich: "),
    "es": ("copia forzada imposible", "copia forzada imposible: "),
    "it": ("copia forzata impossibile", "copia forzata impossibile: "),
    "pl": ("wymuszona kopia niemożliwa", "wymuszona kopia niemożliwa: "),
}
STOPS_TRANSLATED = {
    "en": "(the compilation will stop)",
    "de": "(die Kompilierung bricht ab)",
    "es": "(la compilación se detendrá)",
    "it": "(la compilazione si fermerà)",
    "pl": "(kompilacja zostanie przerwana)",
}


class TestAForcedCopyTranslated:
    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", FORCED_TRANSLATED)
    def test_the_status_and_the_line_are_in_the_language_of_the_interface(self, name: str) -> None:
        assert i18n.install(name) == name
        label, fate = FORCED_TRANSLATED[name]
        title, rate, video_format = TestAForcedCopy.forced("1080p23.976")
        assert title_status(title) == ("⚠", label)
        # the file, the container, then the video
        line = describe_title(title, rate, video_format)[2]
        assert fate in line and "{" not in line and "forcée" not in line
        title, rate, video_format = TestAForcedCopy.forced("1080p23.976", level="5.1")
        line = describe_title(title, rate, video_format)[2]
        assert fate in line and "{" not in line
        assert "forcée" not in line and "à convertir" not in line

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("name", FORCED_IMPOSSIBLE_TRANSLATED)
    def test_the_status_and_the_line_of_a_copy_that_the_disc_cannot_take_are_translated(
        self, name: str
    ) -> None:
        assert i18n.install(name) == name
        label, said = FORCED_IMPOSSIBLE_TRANSLATED[name]
        title, rate, _ = TestAForcedCopy.forced("720p50")
        assert title_status(title, rate, HD_1080) == ("✗", label)
        line = describe_title(title, rate, HD_1080)[2]
        assert said in line and line.endswith(STOPS_TRANSLATED[name])
        assert "{" not in line and "impossible :" not in line.replace(said, "")
        assert "forcée" not in line and "stopp" not in line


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
    "pl": (
        "kopiowane bez ponownego kodowania (1920×1080 z przeplotem przy 25 fps), jeśli "
        "sprawdzenie na to pozwoli (eksperymentalnie)",
        "Usuwanie przeplotu: brak: pola źródła z przeplotem są kopiowane bez zmian "
        "(eksperymentalnie)",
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
