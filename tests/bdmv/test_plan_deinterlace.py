"""Deinterlacing in the plan: what ``Title.deinterlace`` and the analysis make of ``TitlePlan``,
which notes the user reads about it, and that a video copied as it is is never filtered (an
interlaced one is copied with its fields; the plan keeps what would encode it otherwise).
"""

from __future__ import annotations

import copy
import itertools

import pytest

from bdstyler.bdmv.plan import (
    DiscPlan,
    TitlePlan,
    compile_project,
    deinterlace_for,
    plan_from_json,
    plan_to_json,
)
from bdstyler.core.media_import import describe_title
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    Deinterlace,
    EncodingMode,
    FieldOrder,
    FrameRate,
    Project,
    ScanType,
    Title,
)

from .film_support import analyze_film, film_warnings

#: What the analysis of the file says about its video.
ANALYSES = ("interlaced", "progressive", "unanalysed", "no video stream")


def analysed(project: Project, analysis: str, rate: FrameRate = FPS_23_976) -> Title:
    """The film of ``project`` as ``analysis`` says, its video and its disc at ``rate``."""
    project.disc.frame_rate = rate
    interlaced = analysis == "interlaced"
    film = analyze_film(
        project,
        frame_rate=rate,
        scan=ScanType.INTERLACED if interlaced else ScanType.PROGRESSIVE,
        field_order=FieldOrder.TFF if interlaced else None,
    )
    if analysis == "unanalysed":
        film.media = None
        film.audio_tracks = []
    elif analysis == "no video stream":
        assert film.media is not None
        film.media.video = None
    return film


def message(plan: DiscPlan, code: str) -> str:
    (found,) = [warning.message for warning in plan.warnings if warning.code == code]
    return found


class TestWhichTitlesAreDeinterlaced:
    @pytest.mark.parametrize(
        ("mode", "expected"),
        [
            # in the order of ANALYSES: interlaced, progressive, unanalysed, no video stream
            (Deinterlace.AUTO, (True, False, False, False)),
            (Deinterlace.OFF, (False, False, False, False)),
            (Deinterlace.ON, (True, True, True, True)),
            # the fields kept when they can be, else as in the automatic mode (the plan decides
            # which: tests/bdmv/test_plan_fields.py)
            (Deinterlace.FIELDS, (True, False, False, False)),
        ],
    )
    def test_the_choice_and_the_analysis_decide(
        self, sample_project: Project, mode: Deinterlace, expected: tuple[bool, ...]
    ) -> None:
        found = []
        for analysis in ANALYSES:
            film = analysed(sample_project, analysis)
            film.deinterlace = mode
            found.append(deinterlace_for(film))
            assert compile_project(sample_project).titles[0].deinterlace is found[-1]
        assert tuple(found) == expected

    def test_a_title_made_without_a_choice_is_automatic(self, sample_project: Project) -> None:
        film = analysed(sample_project, "interlaced")
        assert film.deinterlace is Deinterlace.AUTO
        assert compile_project(sample_project).titles[0].deinterlace is True

    def test_the_choice_is_per_title(self, sample_project: Project) -> None:
        film = analysed(sample_project, "interlaced")
        bonus = sample_project.titles[1]
        bonus.media = copy.deepcopy(film.media)
        bonus.deinterlace = Deinterlace.OFF
        plan = compile_project(sample_project)
        assert [title.deinterlace for title in plan.titles] == [True, False]
        assert film_warnings(plan, film) >= {"title.deinterlaced"}
        assert film_warnings(plan, bonus) >= {"title.interlaced_source"}

    def test_the_flag_survives_the_json_roundtrip(self, sample_project: Project) -> None:
        analysed(sample_project, "interlaced")
        plan = compile_project(sample_project)
        assert plan.titles[0].deinterlace is True
        assert plan_from_json(plan_to_json(plan)) == plan

    def test_a_project_without_interlaced_video_is_planned_as_before(
        self, sample_project: Project
    ) -> None:
        film = analysed(sample_project, "progressive")
        plan = compile_project(sample_project)
        assert not any(title.deinterlace for title in plan.titles)
        assert film_warnings(plan, film) == {"title.audio_lossy", "title.video_reencoded"}

    def test_a_project_that_is_not_analysed_is_planned_as_before(
        self, sample_project: Project
    ) -> None:
        plan = compile_project(sample_project)
        assert not any(title.deinterlace for title in plan.titles)
        codes = {warning.code for warning in plan.warnings}
        assert not {"title.deinterlaced", "title.interlaced_source"} & codes


class TestNotes:
    def test_an_interlaced_source_says_it_is_deinterlaced_and_no_longer_that_it_combs(
        self, sample_project: Project
    ) -> None:
        film = analysed(sample_project, "interlaced")
        plan = compile_project(sample_project)
        found = film_warnings(plan, film)
        assert "title.deinterlaced" in found and "title.interlaced_source" not in found
        assert "désentrelacée à l'encodage (bwdif)" in message(plan, "title.deinterlaced")

    def test_the_comb_is_announced_only_when_deinterlacing_is_off(
        self, sample_project: Project
    ) -> None:
        film = analysed(sample_project, "interlaced")
        film.deinterlace = Deinterlace.OFF
        plan = compile_project(sample_project)
        found = film_warnings(plan, film)
        assert "title.interlaced_source" in found and "title.deinterlaced" not in found
        assert "effet de peigne" in message(plan, "title.interlaced_source")

    @pytest.mark.parametrize("analysis", ["progressive", "unanalysed", "no video stream"])
    def test_a_forced_deinterlacing_says_the_source_is_not_announced_interlaced(
        self, sample_project: Project, analysis: str
    ) -> None:
        film = analysed(sample_project, analysis)
        film.deinterlace = Deinterlace.ON
        plan = compile_project(sample_project)
        found = film_warnings(plan, film)
        assert "title.deinterlaced" in found and "title.interlaced_source" not in found
        text = message(plan, "title.deinterlaced")
        assert "désentrelacement forcé" in text and "n'est pas annoncée entrelacée" in text

    @pytest.mark.parametrize("analysis", ["progressive", "unanalysed", "no video stream"])
    def test_a_source_that_is_not_interlaced_says_nothing_by_default(
        self, sample_project: Project, analysis: str
    ) -> None:
        film = analysed(sample_project, analysis)
        found = film_warnings(compile_project(sample_project), film)
        assert not {"title.deinterlaced", "title.interlaced_source"} & found

    def test_forced_deinterlacing_of_an_interlaced_source_is_the_plain_note(
        self, sample_project: Project
    ) -> None:
        film = analysed(sample_project, "interlaced")
        film.deinterlace = Deinterlace.ON
        text = message(compile_project(sample_project), "title.deinterlaced")
        assert "désentrelacée à l'encodage" in text and "forcé" not in text

    def test_a_rate_that_is_not_the_discs_is_still_reported_next_to_it(
        self, sample_project: Project
    ) -> None:
        film = analyze_film(sample_project, frame_rate=FPS_29_97, scan=ScanType.INTERLACED)
        plan = compile_project(sample_project)  # a 23.976 disc
        assert film_warnings(plan, film) >= {"title.frame_rate_resampled", "title.deinterlaced"}
        text = message(plan, "title.frame_rate_resampled")
        assert "29.97 i/s convertis en 23.976 i/s pour le disque" in text
        assert "6 par seconde (une sur 5)" in text  # one picture in five goes, after the fields

    def test_the_notes_about_the_title_name_it(self, sample_project: Project) -> None:
        analysed(sample_project, "interlaced")
        assert message(compile_project(sample_project), "title.deinterlaced").startswith(
            "« Film » : "
        )

    def test_a_25_i_s_source_on_a_25_i_s_disc_is_only_deinterlaced(
        self, sample_project: Project
    ) -> None:
        sample_project.disc.frame_rate = FPS_25
        film = analyze_film(sample_project, frame_rate=FPS_25, scan=ScanType.INTERLACED)
        found = film_warnings(compile_project(sample_project), film)
        assert "title.deinterlaced" in found and "title.frame_rate_resampled" not in found


class TestACopiedVideoIsNeverFiltered:
    def test_a_progressive_video_is_copied_and_left_alone(self, sample_project: Project) -> None:
        film = analysed(sample_project, "progressive")
        film.encoding = EncodingMode.REMUX
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video and not plan.titles[0].deinterlace
        assert not {"title.deinterlaced", "title.interlaced_source"} & film_warnings(plan, film)

    def test_asking_for_deinterlacing_refuses_the_copy_and_says_why(
        self, sample_project: Project
    ) -> None:
        film = analysed(sample_project, "progressive")
        film.encoding = EncodingMode.REMUX
        film.deinterlace = Deinterlace.ON
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and plan.titles[0].deinterlace
        found = film_warnings(plan, film)
        assert {"title.copy_refused", "title.deinterlaced"} <= found
        assert "title.video_copied" not in found
        assert "copie de la vidéo impossible (désentrelacement demandé)" in message(
            plan, "title.copy_refused"
        )

    def test_a_title_that_is_not_analysed_gives_both_reasons(self, sample_project: Project) -> None:
        film = analysed(sample_project, "unanalysed")
        film.encoding = EncodingMode.REMUX
        film.deinterlace = Deinterlace.ON
        refused = message(compile_project(sample_project), "title.copy_refused")
        assert "titre non analysé ; désentrelacement demandé" in refused

    def test_an_interlaced_video_that_the_disc_cannot_copy_is_encoded_deinterlaced(
        self, sample_project: Project
    ) -> None:
        # 23.976 images a second, interlaced: no format of the table
        film = analysed(sample_project, "interlaced")
        film.encoding = EncodingMode.REMUX
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and plan.titles[0].deinterlace
        # the copy was already refused for its coding: no second reason for the same thing
        assert "désentrelacement demandé" not in message(plan, "title.copy_refused")

    def test_an_interlaced_video_that_the_disc_cannot_copy_is_encoded_as_it_is_when_off(
        self, sample_project: Project
    ) -> None:
        film = analysed(sample_project, "interlaced")
        film.encoding = EncodingMode.REMUX
        film.deinterlace = Deinterlace.OFF
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and not plan.titles[0].deinterlace
        assert "title.interlaced_source" in film_warnings(plan, film)

    def test_a_1080i_video_is_copied_with_its_fields_and_says_nothing_of_a_deinterlacing(
        self, sample_project: Project
    ) -> None:
        film = analysed(sample_project, "interlaced", FPS_25)
        film.encoding = EncodingMode.REMUX
        plan = compile_project(sample_project)
        assert plan.titles[0].copy_video
        assert not {"title.deinterlaced", "title.interlaced_source"} & film_warnings(plan, film)
        assert "title.video_copied" in film_warnings(plan, film)

    def test_asking_for_deinterlacing_refuses_the_copy_of_a_1080i_video(
        self, sample_project: Project
    ) -> None:
        film = analysed(sample_project, "interlaced", FPS_25)
        film.encoding, film.deinterlace = EncodingMode.REMUX, Deinterlace.ON
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and plan.titles[0].deinterlace
        assert "copie de la vidéo impossible (désentrelacement demandé)" in message(
            plan, "title.copy_refused"
        )

    def test_both_are_never_planned_together_where_nothing_can_be_copied_as_it_is(
        self, sample_project: Project
    ) -> None:
        plans: list[TitlePlan] = []
        for mode, analysis, encoding in itertools.product(Deinterlace, ANALYSES, EncodingMode):
            film = analysed(sample_project, analysis)
            film.deinterlace, film.encoding = mode, encoding
            plans.append(compile_project(sample_project).titles[0])
        assert len(plans) == len(Deinterlace) * len(ANALYSES) * len(EncodingMode)
        assert any(plan.copy_video for plan in plans) and any(plan.deinterlace for plan in plans)
        assert not any(plan.copy_video and plan.deinterlace for plan in plans)

    def test_the_plan_of_a_copied_1080i_video_keeps_the_deinterlacing_that_would_replace_it(
        self, sample_project: Project
    ) -> None:
        # the clip is examined when it is written: if it refuses the copy, the title is encoded
        # as the plan says, and the plan says what the title asks for as it would for an encoding
        together = set()
        for mode, analysis, encoding in itertools.product(Deinterlace, ANALYSES, EncodingMode):
            film = analysed(sample_project, analysis, FPS_25)
            film.deinterlace, film.encoding = mode, encoding
            title = compile_project(sample_project).titles[0]
            if title.copy_video and title.deinterlace:
                together.add((mode, analysis, encoding))
        assert together == {(Deinterlace.AUTO, "interlaced", EncodingMode.REMUX)}


class TestTheReportOfTheAnalysisAgreesWithThePlan:
    """``describe_title`` (project tree, status bar, Android) says what ``compile_project`` does."""

    def test_for_every_choice_and_way_of_encoding_a_1080i_video(
        self, sample_project: Project
    ) -> None:
        copied = set()
        for mode, encoding in itertools.product(Deinterlace, EncodingMode):
            film = analysed(sample_project, "interlaced", FPS_25)
            film.deinterlace, film.encoding = mode, encoding
            plan = compile_project(sample_project)
            report = "\n".join(describe_title(film, FPS_25))
            planned = plan.titles[0]
            context = (mode, encoding)
            kept = "les trames de la source entrelacée sont copiées telles quelles" in report
            assert kept is planned.copy_video, context
            found = film_warnings(plan, film)
            if planned.copy_video:
                # said once, as a copy
                assert "Désentrelacement : désentrelacée" not in report, context
                assert not {"title.deinterlaced", "title.interlaced_source"} & found, context
                copied.add(mode)
            else:
                deinterlaced = "Désentrelacement : désentrelacée" in report
                assert deinterlaced is planned.deinterlace, context
        assert copied == {Deinterlace.AUTO, Deinterlace.OFF, Deinterlace.FIELDS}

    def test_for_every_choice_analysis_and_way_of_encoding(self, sample_project: Project) -> None:
        outcomes = set()
        for mode, analysis, encoding in itertools.product(
            Deinterlace, ("interlaced", "progressive"), EncodingMode
        ):
            film = analysed(sample_project, analysis)
            film.deinterlace, film.encoding = mode, encoding
            plan = compile_project(sample_project)
            report = "\n".join(describe_title(film, sample_project.disc.frame_rate))
            context = (mode, analysis, encoding)
            planned = plan.titles[0]
            deinterlaced = "Désentrelacement : désentrelacée" in report
            deinterlaced |= "Désentrelacement : forcé" in report
            left_interlaced = "Désentrelacement : aucun" in report
            assert deinterlaced is planned.deinterlace, context
            assert left_interlaced is ("title.interlaced_source" in film_warnings(plan, film)), (
                context
            )
            assert ("copiée sans ré-encodage" in report) is planned.copy_video, context
            outcomes.add((deinterlaced, left_interlaced, planned.copy_video))
        # every outcome was met: deinterlaced, left interlaced, copied, and none of the three
        assert outcomes == {
            (True, False, False),
            (False, True, False),
            (False, False, True),
            (False, False, False),
        }
