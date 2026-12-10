"""Native 1080i in the plan (EXPERIMENTAL): when a title keeps the fields of its source, and what
the plan does and says otherwise.
"""

from __future__ import annotations

import itertools

import pytest

from bdstyler.bdmv.field_coding import FIELD_RATES, field_coding_for, field_coding_problems
from bdstyler.bdmv.plan import DiscPlan, compile_project, plan_from_json, plan_to_json
from bdstyler.core.media_import import describe_title
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    Deinterlace,
    EncodingMode,
    FieldOrder,
    FrameRate,
    Project,
    ScanType,
    Title,
)

from .film_support import analyze_film, film_warnings

ORDERS = (FieldOrder.TFF, FieldOrder.BFF)


def interlaced_film(
    project: Project,
    *,
    disc: FrameRate = FPS_25,
    mode: Deinterlace = Deinterlace.FIELDS,
    order: FieldOrder | None = FieldOrder.TFF,
    **video: object,
) -> Title:
    """The film of ``project`` as a 1920x1080 interlaced 4:2:0 video at the rate of ``disc`` (what
    ``video`` changes), the disc at that rate, the choice ``mode``.
    """
    project.disc.frame_rate = disc
    changes: dict[str, object] = {
        "frame_rate": disc,
        "scan": ScanType.INTERLACED,
        "field_order": order,
    }
    film = analyze_film(project, **{**changes, **video})  # type: ignore[arg-type]
    film.deinterlace = mode
    return film


def message(plan: DiscPlan, code: str) -> str:
    (found,) = [warning.message for warning in plan.warnings if warning.code == code]
    return found


class TestWhenTheFieldsAreKept:
    @pytest.mark.parametrize("order", ORDERS)
    @pytest.mark.parametrize("disc", [FPS_25, FPS_29_97], ids=["25", "29.97"])
    def test_a_1080i_source_of_the_rate_of_the_disc_keeps_its_fields(
        self, sample_project: Project, disc: FrameRate, order: FieldOrder
    ) -> None:
        film = interlaced_film(sample_project, disc=disc, order=order)
        assert field_coding_problems(film, disc) == []
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert title.field_coding is order
        assert not title.deinterlace and not title.copy_video
        assert field_coding_for(film, disc) is order

    def test_the_plan_calls_it_experimental_and_untried_and_names_the_first_field(
        self, sample_project: Project
    ) -> None:
        interlaced_film(sample_project, order=FieldOrder.BFF)
        plan = compile_project(sample_project)
        text = message(plan, "title.fields_native")
        assert "1080i natif" in text and "expérimental" in text
        assert "non essayé sur une platine" in text and "la trame du bas en premier" in text
        top = interlaced_film(sample_project, order=FieldOrder.TFF)
        plan = compile_project(sample_project)
        assert "la trame du haut en premier" in message(plan, "title.fields_native")
        # nothing else is said about the fields: they are kept, not deinterlaced, not lost
        assert film_warnings(plan, top).isdisjoint(
            {
                "title.deinterlaced",
                "title.interlaced_source",
                "title.fields_unavailable",
                "title.frame_rate_converted",
            }
        )

    @pytest.mark.parametrize("pixel_format", ["yuv420p", "yuvj420p", "yuv420p10le"])
    def test_every_4_2_0_format_is_good(self, sample_project: Project, pixel_format: str) -> None:
        interlaced_film(sample_project, pixel_format=pixel_format)
        assert compile_project(sample_project).titles[0].field_coding is FieldOrder.TFF

    def test_a_copy_that_was_asked_for_is_refused_and_the_fields_are_kept_instead(
        self, sample_project: Project
    ) -> None:
        film = interlaced_film(sample_project)
        film.encoding = EncodingMode.REMUX
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and plan.titles[0].field_coding is FieldOrder.TFF
        assert "1080i natif demandé" in message(plan, "title.copy_refused")

    def test_the_plan_travels_as_json_with_the_order(self, sample_project: Project) -> None:
        interlaced_film(sample_project, order=FieldOrder.BFF)
        plan = compile_project(sample_project)
        assert plan_from_json(plan_to_json(plan)) == plan
        assert plan_from_json(plan_to_json(plan)).titles[0].field_coding is FieldOrder.BFF


class TestWhenTheyCannotBe:
    """Each condition alone: the title is treated as in the automatic mode and the plan says why."""

    @pytest.mark.parametrize(
        ("change", "reason"),
        [
            pytest.param(
                {"disc": FPS_23_976}, "disque à 23.976 i/s, il faut 25 ou 29.97", id="disc"
            ),
            pytest.param({"disc": FPS_24}, "disque à 24 i/s, il faut 25 ou 29.97", id="disc 24"),
            pytest.param({"width": 1280, "height": 720}, "image de 1280×720", id="720p"),
            pytest.param({"width": 1440, "height": 1080}, "image de 1440×1080", id="1440x1080"),
            pytest.param({"width": 1920, "height": 1088}, "image de 1920×1088", id="1088 lines"),
            pytest.param(
                {"frame_rate": FPS_29_97}, "source à 29.97 i/s, le disque est à 25", id="rate"
            ),
            pytest.param({"frame_rate": FPS_50}, "source à 50 i/s, le disque est à 25", id="50"),
            pytest.param(
                {"frame_rate": None}, "cadence de la source inconnue, le disque est à 25", id="none"
            ),
            pytest.param(
                {"order": None}, "ordre des trames inconnu (analysez de nouveau", id="order"
            ),
            pytest.param(
                {"pixel_format": "yuv422p"}, "couleurs en yuv422p, il faut du 4:2:0", id="4:2:2"
            ),
            pytest.param({"pixel_format": "yuv444p"}, "couleurs en yuv444p", id="4:4:4"),
            pytest.param({"pixel_format": "yuva420p"}, "couleurs en yuva420p", id="alpha"),
            pytest.param({"pixel_format": None}, "format des couleurs inconnu", id="no format"),
        ],
    )
    def test_one_failing_condition_gives_deinterlacing_and_the_reason(
        self, sample_project: Project, change: dict[str, object], reason: str
    ) -> None:
        film = interlaced_film(sample_project, **change)  # type: ignore[arg-type]
        (problem,) = field_coding_problems(film, sample_project.disc.frame_rate)
        assert reason in problem
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert title.field_coding is None
        assert title.deinterlace  # the video is interlaced: as in the automatic mode
        text = message(plan, "title.fields_unavailable")
        assert reason in text and "traitée comme en mode automatique" in text
        codes = {w.code for w in plan.warnings}
        assert "title.deinterlaced" in codes and "title.fields_native" not in codes

    def test_a_source_of_another_rate_is_also_converted_as_before(
        self, sample_project: Project
    ) -> None:
        film = interlaced_film(sample_project, frame_rate=FPS_29_97)
        codes = film_warnings(compile_project(sample_project), film)
        assert {"title.frame_rate_converted", "title.fields_unavailable"} <= codes

    def test_all_the_reasons_are_given(self, sample_project: Project) -> None:
        interlaced_film(
            sample_project,
            disc=FPS_23_976,
            width=1280,
            height=720,
            pixel_format="yuv422p",
            order=None,
        )
        text = message(compile_project(sample_project), "title.fields_unavailable")
        for reason in ("disque à 23.976", "1280×720", "yuv422p", "ordre des trames inconnu"):
            assert reason in text

    def test_a_source_that_is_not_announced_interlaced_is_left_as_it_is(
        self, sample_project: Project
    ) -> None:
        film = interlaced_film(sample_project, scan=ScanType.PROGRESSIVE, order=None)
        plan = compile_project(sample_project)
        assert plan.titles[0].field_coding is None
        assert not plan.titles[0].deinterlace  # there is nothing to deinterlace: no softening
        assert "source non annoncée entrelacée" in message(plan, "title.fields_unavailable")
        assert "title.deinterlaced" not in film_warnings(plan, film)

    def test_a_title_that_is_not_analysed_is_left_as_it_is(self, sample_project: Project) -> None:
        film = interlaced_film(sample_project)
        film.media = None
        film.audio_tracks = []
        plan = compile_project(sample_project)
        assert plan.titles[0].field_coding is None and not plan.titles[0].deinterlace
        assert "titre non analysé" in message(plan, "title.fields_unavailable")

    def test_a_source_without_a_video_stream_is_left_as_it_is(
        self, sample_project: Project
    ) -> None:
        film = interlaced_film(sample_project)
        assert film.media is not None
        film.media.video = None
        plan = compile_project(sample_project)
        assert plan.titles[0].field_coding is None
        assert "titre non analysé" in message(plan, "title.fields_unavailable")

    def test_what_only_the_disc_decides_is_left_out_when_it_is_not_known(
        self, sample_project: Project
    ) -> None:
        film = interlaced_film(sample_project, disc=FPS_29_97)
        assert field_coding_problems(film, None) == []
        assert field_coding_for(film, None) is FieldOrder.TFF
        assert film.media is not None and film.media.video is not None
        film.media.video.height = 720
        assert field_coding_problems(film, None) == ["image de 1920×720, il faut 1920×1080"]


class TestOnlyTheChoiceTurnsItOn:
    @pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.OFF, Deinterlace.ON])
    @pytest.mark.parametrize("order", ORDERS)
    def test_the_other_choices_never_keep_the_fields(
        self, sample_project: Project, mode: Deinterlace, order: FieldOrder
    ) -> None:
        film = interlaced_film(sample_project, mode=mode, order=order)
        plan = compile_project(sample_project)
        assert plan.titles[0].field_coding is None
        assert field_coding_for(film, FPS_25) is None
        assert not {"title.fields_native", "title.fields_unavailable"} & {
            w.code for w in plan.warnings
        }

    def test_the_rates_of_the_disc_are_the_two_of_the_format(self) -> None:
        assert set(FIELD_RATES) == {FPS_25, FPS_29_97}


class TestTheInvariant:
    def test_the_fields_are_never_kept_with_a_deinterlacing_or_a_copy(
        self, sample_project: Project
    ) -> None:
        kept = 0
        for mode, encoding, disc, scan, order, size in itertools.product(
            Deinterlace,
            EncodingMode,
            (FPS_23_976, FPS_25, FPS_29_97),
            ScanType,
            (None, *ORDERS),
            ((1920, 1080), (1280, 720)),
        ):
            film = interlaced_film(
                sample_project,
                disc=disc,
                mode=mode,
                order=order,
                scan=scan,
                width=size[0],
                height=size[1],
            )
            film.encoding = encoding
            title = compile_project(sample_project).titles[0]
            kept += title.field_coding is not None
            assert not (title.field_coding and (title.deinterlace or title.copy_video)), (
                mode,
                encoding,
                disc,
                scan,
                order,
                size,
            )
        assert kept > 0


class TestTheReportOfTheAnalysisAgreesWithThePlan:
    """``describe_title`` (project tree, status bar, Android) says what ``compile_project`` does
    with the fields, for every choice, analysis, disc rate and way of encoding.
    """

    NATIVE = "1080i natif, les trames sont gardées"
    IMPOSSIBLE = "1080i natif impossible"

    def test_the_fields_are_said_to_be_kept_exactly_when_the_plan_keeps_them(
        self, sample_project: Project
    ) -> None:
        outcomes = set()
        for mode, encoding, disc, scan, order in itertools.product(
            Deinterlace,
            EncodingMode,
            (FPS_23_976, FPS_25, FPS_29_97),
            ScanType,
            (None, *ORDERS),
        ):
            film = interlaced_film(sample_project, disc=disc, mode=mode, order=order, scan=scan)
            film.encoding = encoding
            plan = compile_project(sample_project)
            report = "\n".join(describe_title(film, disc))
            context = (mode, encoding, disc, scan, order)
            planned = plan.titles[0]
            kept = self.NATIVE in report
            assert kept is (planned.field_coding is not None), context
            assert kept is ("title.fields_native" in film_warnings(plan, film)), context
            # what cannot be kept is said as the plan says it, for the choice that asked for it
            asked = mode is Deinterlace.FIELDS and not kept
            assert (self.IMPOSSIBLE in report) is asked, context
            assert asked is ("title.fields_unavailable" in film_warnings(plan, film)), context
            if kept:  # the fields are kept: neither a deinterlacing nor a copy to report
                assert "désentrelacée" not in report and "copiée sans" not in report, context
                assert "Désentrelacement : aucun" not in report, context
            outcomes.add((kept, asked))
        assert outcomes == {(True, False), (False, True), (False, False)}

    @pytest.mark.parametrize("order", ORDERS)
    def test_the_order_of_the_fields_is_named_as_the_plan_names_it(
        self, sample_project: Project, order: FieldOrder
    ) -> None:
        film = interlaced_film(sample_project, order=order)
        plan = compile_project(sample_project)
        first = message(plan, "title.fields_native").split("(")[1].split(" en premier")[0]
        report = describe_title(film, FPS_25)[3]
        assert f"({first} en premier ; expérimental)" in report
        assert first == ("la trame du haut" if order is FieldOrder.TFF else "la trame du bas")
