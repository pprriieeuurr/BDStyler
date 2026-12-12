"""Native 1080i in the plan (EXPERIMENTAL): when a title keeps the fields of its source, and what
the plan does and says otherwise.
"""

from __future__ import annotations

import itertools
import json

import pytest

from bdstyler.bdmv.field_coding import (
    BUILT_ORDER,
    FIELD_RATES,
    field_coding_for,
    field_coding_problems,
    first_field_name,
)
from bdstyler.bdmv.plan import (
    DiscPlan,
    compile_project,
    copy_refusals,
    plan_from_json,
    plan_to_json,
)
from bdstyler.core.media_import import describe_title
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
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
        assert "essayé en partie sur une seule platine" in text
        assert "la trame du bas en premier" in text
        top = interlaced_film(sample_project, order=FieldOrder.TFF)
        plan = compile_project(sample_project)
        assert "la trame du haut en premier" in message(plan, "title.fields_native")
        # nothing else is said about the fields: they are kept, not deinterlaced, not lost
        assert film_warnings(plan, top).isdisjoint(
            {
                "title.deinterlaced",
                "title.interlaced_source",
                "title.fields_unavailable",
                "title.frame_rate_resampled",
            }
        )

    @pytest.mark.parametrize("pixel_format", ["yuv420p", "yuvj420p", "yuv420p10le"])
    def test_every_4_2_0_format_is_good(self, sample_project: Project, pixel_format: str) -> None:
        interlaced_film(sample_project, pixel_format=pixel_format)
        assert compile_project(sample_project).titles[0].field_coding is FieldOrder.TFF

    def test_a_copy_that_was_asked_for_is_made_and_the_fields_are_kept_as_they_are(
        self, sample_project: Project
    ) -> None:
        film = interlaced_film(sample_project)
        film.encoding = EncodingMode.REMUX
        plan = compile_project(sample_project)
        title = plan.titles[0]
        # the fields of the source are copied, not coded: the plan keeps the order that the
        # encoding would code if the examination of the copy refused it, and says one thing
        assert title.copy_video and not title.deinterlace and not title.fields_built
        assert title.field_coding is FieldOrder.TFF
        assert "title.copy_refused" not in film_warnings(plan, film)
        assert "title.fields_native" not in film_warnings(plan, film)
        assert "title.video_copied" in film_warnings(plan, film)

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
        assert {"title.frame_rate_resampled", "title.fields_unavailable"} <= codes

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
        assert plan.titles[0].field_coding is None and not plan.titles[0].fields_built
        assert not plan.titles[0].deinterlace  # there is nothing to deinterlace: no softening
        # a progressive source has its fields built from twice the pictures, or has none: the
        # reason is what the disc asks of it
        assert "un disque à 25 i/s demande une source progressive à 50 i/s ou entrelacée à 25" in (
            message(plan, "title.fields_unavailable")
        )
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
    def test_the_fields_are_never_kept_with_a_deinterlacing_and_with_a_copy_only_as_asked(
        self, sample_project: Project
    ) -> None:
        kept = copied = 0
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
            context = (mode, encoding, disc, scan, order, size)
            assert not (title.field_coding and title.deinterlace), context
            if title.field_coding and title.copy_video:
                # the one copy that carries the fields is the copy of an interlaced video
                # for which the fields were asked
                assert (mode, encoding, scan) == (
                    Deinterlace.FIELDS,
                    EncodingMode.REMUX,
                    ScanType.INTERLACED,
                ), context
                copied += 1
        assert kept > 0 and copied > 0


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
        copied: set[Deinterlace] = set()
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
            # a copy keeps the fields as they are, which it says as a copy and not as an encoding
            coded = planned.field_coding is not None and not planned.copy_video
            assert kept is coded, context
            assert kept is ("title.fields_native" in film_warnings(plan, film)), context
            # what cannot be kept is said as the plan says it, for the choice that asked for it
            asked = mode is Deinterlace.FIELDS and not kept and not planned.copy_video
            assert (self.IMPOSSIBLE in report) is asked, context
            assert asked is ("title.fields_unavailable" in film_warnings(plan, film)), context
            if kept:  # the fields are kept: neither a deinterlacing nor a copy to report
                assert "désentrelacée" not in report and "copiée sans" not in report, context
                assert "Désentrelacement : aucun" not in report, context
            if planned.copy_video and scan is ScanType.INTERLACED:
                assert "les trames de la source entrelacée sont copiées telles quelles" in report
                assert self.NATIVE not in report and self.IMPOSSIBLE not in report, context
                copied.add(mode)
            outcomes.add((kept, asked))
        assert outcomes == {(True, False), (False, True), (False, False)}
        assert copied == set(Deinterlace) - {Deinterlace.ON}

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


# --------------------------------------------------------------------------- #
# Fields built from the pictures of a progressive video
# --------------------------------------------------------------------------- #
FPS_60 = FrameRate(60)
FPS_100 = FrameRate(100)
FPS_47_952 = FrameRate(48000, 1001)

#: The progressive videos that have their fields built, and the disc that makes them so.
BUILT_PAIRS = [
    pytest.param(FPS_50, FPS_25, id="50 on 25"),
    pytest.param(FPS_59_94, FPS_29_97, id="59.94 on 29.97"),
    pytest.param(FPS_60, FPS_29_97, id="60 on 29.97"),
]
INTERLACED_NOTE = "title.frame_rate_interlaced"
RESAMPLED_NOTE = "title.frame_rate_resampled"
#: What is said about the rate or the fields of a title, and which of it a built title never says.
OTHER_NOTES = {
    "title.frame_rate_resampled",
    "title.fields_native",
    "title.fields_unavailable",
    "title.deinterlaced",
    "title.interlaced_source",
}


def progressive_film(
    project: Project,
    rate: FrameRate | None,
    disc: FrameRate,
    mode: Deinterlace = Deinterlace.FIELDS,
    **video: object,
) -> Title:
    """The film of ``project`` as a progressive video at ``rate`` on a disc at ``disc``, the
    choice ``mode``.
    """
    project.disc.frame_rate = disc
    film = analyze_film(project, frame_rate=rate, scan=ScanType.PROGRESSIVE, **video)  # type: ignore[arg-type]
    film.deinterlace = mode
    return film


class TestWhenTheFieldsAreBuilt:
    @pytest.mark.parametrize(("rate", "disc"), BUILT_PAIRS)
    def test_a_progressive_video_at_twice_the_rate_has_its_fields_built(
        self, sample_project: Project, rate: FrameRate, disc: FrameRate
    ) -> None:
        film = progressive_film(sample_project, rate, disc)
        title = compile_project(sample_project).titles[0]
        assert title.fields_built and title.field_coding is FieldOrder.TFF
        # nothing else is done to the pictures: they are all kept, none is deinterlaced or copied
        assert title.frame_pick == 1 and not title.deinterlace and not title.copy_video
        assert field_coding_for(film, disc) is FieldOrder.TFF

    @pytest.mark.parametrize(("rate", "disc"), BUILT_PAIRS)
    def test_one_note_says_what_is_done_and_that_it_is_experimental(
        self, sample_project: Project, rate: FrameRate, disc: FrameRate
    ) -> None:
        film = progressive_film(sample_project, rate, disc)
        plan = compile_project(sample_project)
        positions = "50" if disc == FPS_25 else "59.94"
        text = message(plan, INTERLACED_NOTE)
        assert text.startswith(
            f"« Film » : {rate.label} i/s convertis en {disc.label} i/s pour le disque : "
        )
        for word in (
            "vraies trames",
            "1080i",
            f"{positions} positions de mouvement par seconde",
            first_field_name(BUILT_ORDER) + " en premier",
            "expérimental",
            "non essayé sur une platine",
        ):
            assert word in text, (word, text)
        # that is all that is said about the rate and the fields: not "one picture in two is
        # dropped", not "the fields are kept" (they are not the source's), not "deinterlaced"
        assert not film_warnings(plan, film) & OTHER_NOTES
        assert [w.code for w in plan.warnings if w.title_id == film.id].count(INTERLACED_NOTE) == 1

    def test_the_size_and_the_colors_of_the_source_are_not_conditions(
        self, sample_project: Project
    ) -> None:
        for change in (
            {"width": 1280, "height": 720},
            {"pixel_format": "yuv422p"},
            {"width": 1920, "height": 800},
        ):
            progressive_film(sample_project, FPS_50, FPS_25, **change)
            assert compile_project(sample_project).titles[0].fields_built, change

    def test_a_copy_that_was_asked_for_is_refused_and_the_fields_are_built_instead(
        self, sample_project: Project
    ) -> None:
        film = progressive_film(sample_project, FPS_50, FPS_25)
        film.encoding = EncodingMode.REMUX
        assert "1080i natif demandé" in copy_refusals(film, FPS_25)
        plan = compile_project(sample_project)
        assert not plan.titles[0].copy_video and plan.titles[0].fields_built
        assert "1080i natif demandé" in message(plan, "title.copy_refused")
        assert "title.video_copied" not in film_warnings(plan, film)

    def test_the_plan_travels_as_json_with_the_fields_built(self, sample_project: Project) -> None:
        progressive_film(sample_project, FPS_59_94, FPS_29_97)
        plan = compile_project(sample_project)
        back = plan_from_json(plan_to_json(plan))
        assert back == plan and back.titles[0].fields_built
        assert back.titles[0].field_coding is FieldOrder.TFF

    def test_a_plan_written_before_it_existed_builds_none(self, sample_project: Project) -> None:
        progressive_film(sample_project, FPS_50, FPS_25)
        data = json.loads(plan_to_json(compile_project(sample_project)))
        for title in data["titles"]:
            del title["fields_built"]
        assert not plan_from_json(json.dumps(data)).titles[0].fields_built


class TestWhenTheyCannotBeBuilt:
    """The title is treated as in the automatic mode, and the plan says why; the rate is
    converted as for any other title.
    """

    @pytest.mark.parametrize(
        ("rate", "disc", "reason"),
        [
            pytest.param(
                FPS_25,
                FPS_25,
                "source à 25 i/s : un disque à 25 i/s demande une source progressive à 50 i/s "
                "ou entrelacée à 25 i/s",
                id="25 on 25",
            ),
            pytest.param(
                FPS_50,
                FPS_29_97,
                "source à 50 i/s : un disque à 29.97 i/s demande une source progressive à "
                "59.94 i/s ou entrelacée à 29.97 i/s",
                id="50 on 29.97",
            ),
            pytest.param(FPS_59_94, FPS_25, "source à 59.94 i/s : un disque à 25 i/s", id="59.94"),
            pytest.param(FPS_100, FPS_25, "source à 100.000 i/s : un disque à 25 i/s", id="100"),
            pytest.param(
                None,
                FPS_25,
                "cadence de la source inconnue, le disque est à 25 i/s",
                id="unknown rate",
            ),
            pytest.param(FPS_50, FPS_23_976, "disque à 23.976 i/s, il faut 25 ou 29.97", id="disc"),
            pytest.param(
                FPS_47_952, FPS_23_976, "disque à 23.976 i/s, il faut 25 ou 29.97", id="2:1 disc"
            ),
        ],
    )
    def test_the_reason_is_in_the_plan_and_the_title_is_left_to_the_automatic_mode(
        self, sample_project: Project, rate: FrameRate | None, disc: FrameRate, reason: str
    ) -> None:
        film = progressive_film(sample_project, rate, disc)
        plan = compile_project(sample_project)
        title = plan.titles[0]
        assert not title.fields_built and title.field_coding is None
        assert not title.deinterlace  # a progressive source is not deinterlaced
        text = message(plan, "title.fields_unavailable")
        assert reason in text and "traitée comme en mode automatique" in text
        assert not film_warnings(plan, film) & {INTERLACED_NOTE, "title.fields_native"}

    def test_the_rate_is_converted_as_for_any_other_title(self, sample_project: Project) -> None:
        film = progressive_film(sample_project, FPS_50, FPS_29_97)
        plan = compile_project(sample_project)
        assert {"title.fields_unavailable", RESAMPLED_NOTE} <= film_warnings(plan, film)
        assert plan.titles[0].frame_pick == 1  # 50 on 29.97 is not a whole multiple
        film = progressive_film(sample_project, FPS_100, FPS_25)
        plan = compile_project(sample_project)
        assert {"title.fields_unavailable", RESAMPLED_NOTE} <= film_warnings(plan, film)
        assert plan.titles[0].frame_pick == 4  # but 100 on 25 keeps one picture in four

    def test_a_video_at_the_rate_of_the_disc_has_nothing_to_convert_and_nothing_built(
        self, sample_project: Project
    ) -> None:
        film = progressive_film(sample_project, FPS_25, FPS_25)
        codes = film_warnings(compile_project(sample_project), film)
        assert "title.fields_unavailable" in codes
        assert not codes & {RESAMPLED_NOTE, INTERLACED_NOTE, "title.fields_native"}

    def test_a_title_that_is_not_analysed_says_so(self, sample_project: Project) -> None:
        film = progressive_film(sample_project, FPS_50, FPS_25)
        film.media = None
        film.audio_tracks = []
        plan = compile_project(sample_project)
        assert not plan.titles[0].fields_built
        assert "titre non analysé" in message(plan, "title.fields_unavailable")

    def test_an_interlaced_source_at_twice_the_rate_is_not_built_either(
        self, sample_project: Project
    ) -> None:
        # the route that builds is for the progressive video: this one is judged as it always was
        interlaced_film(sample_project, disc=FPS_25, frame_rate=FPS_50)
        plan = compile_project(sample_project)
        assert not plan.titles[0].fields_built and plan.titles[0].field_coding is None
        assert "source à 50 i/s, le disque est à 25 i/s" in message(
            plan, "title.fields_unavailable"
        )
        assert plan.titles[0].deinterlace and plan.titles[0].frame_pick == 1


class TestOnlyTheChoiceBuildsThem:
    @pytest.mark.parametrize("mode", [Deinterlace.AUTO, Deinterlace.OFF, Deinterlace.ON])
    @pytest.mark.parametrize(("rate", "disc"), BUILT_PAIRS)
    def test_the_other_choices_drop_one_picture_in_two_as_before(
        self, sample_project: Project, mode: Deinterlace, rate: FrameRate, disc: FrameRate
    ) -> None:
        film = progressive_film(sample_project, rate, disc, mode)
        plan = compile_project(sample_project)
        assert not plan.titles[0].fields_built and plan.titles[0].field_coding is None
        assert plan.titles[0].frame_pick == 2
        assert film_warnings(plan, film) & {RESAMPLED_NOTE}
        assert INTERLACED_NOTE not in film_warnings(plan, film)

    @pytest.mark.parametrize(
        ("rate", "disc", "told"),
        [
            pytest.param(FPS_50, FPS_25, True, id="50 on 25"),
            pytest.param(FPS_59_94, FPS_29_97, True, id="59.94 on 29.97"),
            pytest.param(FPS_60, FPS_29_97, True, id="60 on 29.97"),
            pytest.param(FPS_47_952, FPS_23_976, False, id="2:1 on a disc without fields"),
            pytest.param(FPS_50, FPS_29_97, False, id="not 2:1"),
            pytest.param(FPS_100, FPS_25, False, id="4:1"),
        ],
    )
    def test_the_note_of_the_conversion_points_to_the_choice_only_when_it_could_be_made(
        self, sample_project: Project, rate: FrameRate, disc: FrameRate, told: bool
    ) -> None:
        progressive_film(sample_project, rate, disc, Deinterlace.AUTO)
        text = message(compile_project(sample_project), RESAMPLED_NOTE)
        assert ("« 1080i natif (expérimental) » du titre garde tout le mouvement" in text) is told

    def test_a_title_that_asks_for_them_and_cannot_is_not_told_it_could(
        self, sample_project: Project
    ) -> None:
        progressive_film(sample_project, FPS_47_952, FPS_23_976, Deinterlace.FIELDS)
        text = message(compile_project(sample_project), RESAMPLED_NOTE)
        assert "garde tout le mouvement" not in text and "une image sur deux supprimée" in text


RATES = (FPS_23_976, FPS_25, FPS_29_97, FPS_50, FPS_59_94, FPS_60, FPS_100, None)


class TestTheInvariants:
    def test_fields_built_are_never_with_a_copy_a_deinterlacing_or_a_pick(
        self, sample_project: Project
    ) -> None:
        built = copied = 0
        for mode, encoding, disc, rate, scan in itertools.product(
            Deinterlace, EncodingMode, (FPS_23_976, FPS_25, FPS_29_97), RATES, ScanType
        ):
            film = analyze_film(
                sample_project,
                frame_rate=rate,
                scan=scan,
                field_order=FieldOrder.BFF if scan is ScanType.INTERLACED else None,
            )
            film.deinterlace = mode
            film.encoding = encoding
            sample_project.disc.frame_rate = disc
            plan = compile_project(sample_project)
            title = plan.titles[0]
            context = (mode, encoding, disc, rate, scan)
            if title.fields_built:
                built += 1
                assert title.field_coding is BUILT_ORDER, context
                assert not (title.copy_video or title.deinterlace), context
                assert title.frame_pick == 1, context
                assert mode is Deinterlace.FIELDS and scan is ScanType.PROGRESSIVE, context
                assert disc in FIELD_RATES and rate is not None, context
                assert rate.value / disc.value == pytest.approx(2, rel=0.004), context
                assert film_warnings(plan, film) & {INTERLACED_NOTE}, context
            else:
                assert INTERLACED_NOTE not in film_warnings(plan, film), context
            if title.copy_video:  # a copied video goes onto the disc as it is: never converted
                copied += 1
                # what the plan keeps of the encoding that would replace the copy, if the
                # examination of the clip refused it, is never one of the fields built
                assert title.frame_pick == 1 and not title.fields_built, context
                assert not (title.field_coding and title.deinterlace), context
                assert not film_warnings(plan, film) & {RESAMPLED_NOTE, INTERLACED_NOTE}, context
        assert built > 0 and copied > 0  # the property is not an empty one


class TestTheReportAgreesWithThePlan:
    """``describe_title`` says what ``compile_project`` does with the fields it builds, for every
    choice, way of encoding, disc, source rate and scan.
    """

    BUILT = "Désentrelacement : 1080i natif, trames fabriquées à partir des images de la source"

    def test_the_fields_are_said_to_be_built_exactly_when_the_plan_builds_them(
        self, sample_project: Project
    ) -> None:
        said = 0
        for mode, encoding, disc, rate, scan in itertools.product(
            Deinterlace, EncodingMode, (FPS_23_976, FPS_25, FPS_29_97), RATES, ScanType
        ):
            film = analyze_film(
                sample_project,
                frame_rate=rate,
                scan=scan,
                field_order=FieldOrder.TFF if scan is ScanType.INTERLACED else None,
            )
            film.deinterlace = mode
            film.encoding = encoding
            sample_project.disc.frame_rate = disc
            plan = compile_project(sample_project)
            report = describe_title(film, disc)
            context = (mode, encoding, disc, rate, scan)
            built = plan.titles[0].fields_built
            assert any(line.startswith(self.BUILT) for line in report) is built, context
            assert any("vraies trames" in line for line in report) is built, context
            assert (INTERLACED_NOTE in film_warnings(plan, film)) is built, context
            told = [line for line in report if line.startswith("Cadence :")]
            if built:
                said += 1
                (cadence,) = told
                (warning,) = [w.message for w in plan.warnings if w.code == INTERLACED_NOTE]
                # « Film » : <rate> i/s convertis en <disc> i/s pour le disque : <sentence>
                # Cadence : <rate> i/s convertis en <disc> i/s pour le disque — <sentence>
                assert (
                    warning.split(" pour le disque : ", 1)[1]
                    == (cadence.split(" pour le disque — ", 1)[1])
                ), context
                assert "supprimée" not in cadence and "expérimental" in cadence, context
                # the fields are built: nothing is kept, deinterlaced or copied
                assert not any(
                    "désentrelacée" in line
                    or "copiée sans" in line
                    or "trames sont gardées" in line
                    for line in report
                ), context
        assert said == len(BUILT_PAIRS) * len(EncodingMode)  # the choice, every encoding
