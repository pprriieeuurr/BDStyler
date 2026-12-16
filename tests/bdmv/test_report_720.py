"""The report of the analysis of a title on a 720 disc (EXPERIMENTAL): it tells what the plan does
(the plan and the report share their rules), the precise reasons of what a 720 disc cannot do, and
says the same as it always has for a 1080 disc.
"""

from __future__ import annotations

import pytest

from bdstyler.bdmv.plan import compile_project
from bdstyler.core.media_import import describe_title
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Deinterlace,
    EncodingMode,
    FieldOrder,
    FrameRate,
    Project,
    ScanType,
    Title,
    VideoFormat,
)

from .film_support import analyze_film, film_warnings, to_720

COPY_REASON = (
    "copie limitée pour l'instant au H.264 en 1280×720 progressif à 23.976, 50 ou 59.94 i/s"
)
FIELDS_REASON = "disque 720p : le 1080i natif n'existe qu'à 25 ou 29.97 i/s sur un disque 1080"
TFF = FieldOrder.TFF


def report(film: Title, rate: FrameRate, video_format: VideoFormat = VideoFormat.HD_720) -> str:
    """The lines of the report of ``film``, as one text."""
    return "\n".join(describe_title(film, rate, video_format))


def lines(film: Title, rate: FrameRate, prefix: str) -> list[str]:
    return [
        line for line in describe_title(film, rate, VideoFormat.HD_720) if line.startswith(prefix)
    ]


def film_720(project: Project, disc: FrameRate, **video: object) -> Title:
    """The film as a video that ``video`` changes from a compliant 1080p 23.976, on a 720 disc."""
    to_720(project, disc)
    return analyze_film(project, **video)  # type: ignore[arg-type]


class TestTheRateOfTheDisc:
    @pytest.mark.parametrize(
        ("source", "disc"), [(FPS_25, FPS_50), (FPS_29_97, FPS_59_94)], ids=["25-50", "29.97-59.94"]
    )
    def test_a_video_at_half_the_rate_is_said_to_have_each_picture_shown_twice(
        self, sample_project: Project, source: FrameRate, disc: FrameRate
    ) -> None:
        film = film_720(sample_project, disc, frame_rate=source)
        (line,) = lines(film, disc, "Cadence")
        assert line == (
            f"Cadence : {source.label} i/s convertis en {disc.label} i/s pour le disque — "
            "chaque image de la source est affichée 2 fois."
        )

    def test_a_video_at_the_rate_of_the_disc_has_no_line_about_it(
        self, sample_project: Project
    ) -> None:
        film = film_720(sample_project, FPS_50, frame_rate=FPS_50, width=1280, height=720)
        assert lines(film, FPS_50, "Cadence") == []

    def test_the_report_and_the_plan_tell_the_same_story(self, sample_project: Project) -> None:
        film = film_720(sample_project, FPS_50, frame_rate=FPS_25)
        plan = compile_project(sample_project)
        assert "title.frame_rate_resampled" in film_warnings(plan, film)
        assert "affichée 2 fois" in report(film, FPS_50)


class TestNoFieldsOnA720Disc:
    def test_the_choice_of_fields_is_said_impossible_with_the_reason_of_the_format(
        self, sample_project: Project
    ) -> None:
        film = film_720(
            sample_project,
            FPS_59_94,
            frame_rate=FPS_29_97,
            scan=ScanType.INTERLACED,
            field_order=TFF,
        )
        film.deinterlace = Deinterlace.FIELDS
        (line,) = lines(film, FPS_59_94, "Désentrelacement")
        assert line == (
            "Désentrelacement : désentrelacée à l'encodage (bwdif) ; "
            f"1080i natif impossible ({FIELDS_REASON})"
        )
        assert "trames fabriquées" not in report(film, FPS_59_94)
        assert "les trames sont gardées" not in report(film, FPS_59_94)

    def test_a_progressive_video_does_not_get_fields_built_in_the_report(
        self, sample_project: Project
    ) -> None:
        film = film_720(sample_project, FPS_50, frame_rate=FPS_50)
        film.deinterlace = Deinterlace.FIELDS
        (line,) = lines(film, FPS_50, "Désentrelacement")
        assert line == f"Désentrelacement : 1080i natif impossible ({FIELDS_REASON})"
        assert "trames fabriquées" not in report(film, FPS_50)

    @pytest.mark.parametrize(
        ("source", "disc", "scan"),
        [
            (FPS_25, FPS_25, ScanType.INTERLACED),
            (FPS_29_97, FPS_29_97, ScanType.INTERLACED),
            (FPS_50, FPS_25, ScanType.PROGRESSIVE),
            (FPS_59_94, FPS_29_97, ScanType.PROGRESSIVE),
        ],
        ids=["25i-25", "29.97i-29.97", "50p-25", "59.94p-29.97"],
    )
    def test_a_rate_that_a_1080_disc_has_does_not_give_fields_on_720(
        self, sample_project: Project, source: FrameRate, disc: FrameRate, scan: ScanType
    ) -> None:
        # a project file can say a rate that the application never offers for 720
        film = film_720(sample_project, disc, frame_rate=source, scan=scan, field_order=TFF)
        film.deinterlace = Deinterlace.FIELDS
        text = report(film, disc)
        assert "1080i natif impossible" in text and FIELDS_REASON in text
        assert "trames fabriquées" not in text and "les trames sont gardées" not in text
        assert "vraies trames" not in text
        assert "garde tout le mouvement" not in text  # no offer of what this disc cannot do

    def test_the_same_choice_on_a_1080_disc_is_kept_in_the_report(
        self, sample_project: Project
    ) -> None:
        sample_project.disc.frame_rate = FPS_29_97
        film = analyze_film(
            sample_project, frame_rate=FPS_29_97, scan=ScanType.INTERLACED, field_order=TFF
        )
        film.deinterlace = Deinterlace.FIELDS
        text = report(film, FPS_29_97, VideoFormat.HD_1080)
        assert "1080i natif, les trames sont gardées" in text and "impossible" not in text

    @pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.ON], ids=lambda m: m.value)
    def test_an_interlaced_video_is_deinterlaced_as_it_is_on_a_1080_disc(
        self, sample_project: Project, mode: Deinterlace
    ) -> None:
        film = film_720(
            sample_project,
            FPS_59_94,
            frame_rate=FPS_29_97,
            scan=ScanType.INTERLACED,
            field_order=TFF,
        )
        film.deinterlace = mode
        (line,) = lines(film, FPS_59_94, "Désentrelacement")
        assert "bwdif" in line and "impossible" not in line


class TestTheCopyOnA720Disc:
    def test_a_video_that_a_1080_disc_would_keep_is_encoded_with_the_reason_of_the_format(
        self, sample_project: Project
    ) -> None:
        film = film_720(sample_project, FPS_23_976)
        film.encoding = EncodingMode.REMUX
        (line,) = lines(film, FPS_23_976, "Vidéo")
        assert line.endswith(
            f"conforme — ré-encodée, copie impossible : {COPY_REASON} ; il faut un disque "
            "1080p à 23.976 i/s, à régler dans la fenêtre de compilation"
        )

    def test_the_automatic_mode_says_what_it_says_on_a_1080_disc(
        self, sample_project: Project
    ) -> None:
        film = film_720(sample_project, FPS_23_976)
        (line,) = lines(film, FPS_23_976, "Vidéo")
        assert line.endswith(
            "conforme — ré-encodée quand même (la copie est une option expérimentale)"
        )
        assert COPY_REASON not in line

    def test_a_video_that_is_encoded_anyway_says_nothing_more(
        self, sample_project: Project
    ) -> None:
        film = film_720(sample_project, FPS_23_976)
        film.encoding = EncodingMode.TRANSCODE
        (line,) = lines(film, FPS_23_976, "Vidéo")
        assert line.endswith("— conforme")

    @pytest.mark.parametrize(
        ("rate", "said"), [(FPS_23_976, "23.976"), (FPS_50, "50"), (FPS_59_94, "59.94")]
    )
    def test_a_video_made_for_the_disc_is_said_copied_with_its_format(
        self, sample_project: Project, rate: FrameRate, said: str
    ) -> None:
        film = film_720(sample_project, rate, frame_rate=rate, width=1280, height=720)
        film.encoding = EncodingMode.REMUX
        (line,) = lines(film, rate, "Vidéo")
        assert line.endswith(
            f"conforme — copiée sans ré-encodage (1280×720 progressif à {said} i/s) "
            "si son examen le permet (expérimental)"
        )
        assert COPY_REASON not in report(film, rate)

    def test_a_video_made_for_the_disc_at_another_rate_is_said_encoded_with_the_rate(
        self, sample_project: Project
    ) -> None:
        film = film_720(sample_project, FPS_59_94, frame_rate=FPS_50, width=1280, height=720)
        film.encoding = EncodingMode.REMUX
        (line,) = lines(film, FPS_59_94, "Vidéo")
        assert "copie impossible : cadence de 50 i/s, celle du disque est de 59.94 i/s" in line
        assert "copiée sans ré-encodage" not in line

    def test_the_other_reasons_follow_the_one_of_the_format(self, sample_project: Project) -> None:
        film = film_720(
            sample_project,
            FPS_59_94,
            frame_rate=FPS_29_97,
            scan=ScanType.INTERLACED,
            field_order=TFF,
        )
        film.encoding = EncodingMode.REMUX
        film.deinterlace = Deinterlace.ON
        (line,) = lines(film, FPS_59_94, "Vidéo")
        assert (
            f"copie impossible : {COPY_REASON} ; "
            "cadence de 29.97 i/s, celle du disque est de 59.94 i/s ; désentrelacement demandé"
        ) in line

    def test_the_fields_asked_for_of_an_interlaced_video_are_no_reason_to_refuse_the_copy(
        self, sample_project: Project
    ) -> None:
        film = film_720(
            sample_project,
            FPS_59_94,
            frame_rate=FPS_29_97,
            scan=ScanType.INTERLACED,
            field_order=TFF,
        )
        film.encoding = EncodingMode.REMUX
        film.deinterlace = Deinterlace.FIELDS
        (line,) = lines(film, FPS_59_94, "Vidéo")
        assert "1080i natif demandé" not in line and COPY_REASON in line

    def test_the_report_of_a_1080_disc_is_the_one_that_it_has_been(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project)
        film.encoding = EncodingMode.REMUX
        text = report(film, FPS_23_976, VideoFormat.HD_1080)
        assert (
            "copiée sans ré-encodage (1920×1080 progressif à 23.976 i/s) "
            "si son examen le permet (expérimental)"
        ) in text
        film.encoding = EncodingMode.AUTO
        text = report(film, FPS_23_976, VideoFormat.HD_1080)
        assert "ré-encodée quand même (la copie est une option expérimentale)" in text
        assert COPY_REASON not in text

    def test_the_format_is_optional_and_means_1080(self, sample_project: Project) -> None:
        film = analyze_film(sample_project)
        assert describe_title(film, FPS_23_976) == describe_title(
            film, FPS_23_976, VideoFormat.HD_1080
        )
        assert describe_title(film) == describe_title(film, None, VideoFormat.HD_1080)
