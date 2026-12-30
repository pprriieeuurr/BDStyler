"""What the picture goes through before it is fitted to the disc frame: the filters of a title and
the graph that joins them to the fit filter.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.field_coding import BUILT_ORDER
from bdstyler.bdmv.plan import TitlePlan
from bdstyler.bdmv.video_chain import (
    coding_args,
    fit_rate,
    picture_graph,
    post_filters,
    pre_filters,
    video_graph,
)
from bdstyler.encoders.ffmpeg import DEINTERLACE_FILTER, frame_command
from bdstyler.models import FieldOrder
from bdstyler.tasks import BackendError

FIT = "scale=1920:1080,pad=1920:1080,setsar=1,fps=25/1"


SELECT_ONE_IN_TWO = "select='not(mod(n\\,2))'"


def plan_of(
    *,
    deinterlace: bool = False,
    field_coding: FieldOrder | None = None,
    fields_built: bool = False,
    frame_pick: int = 1,
) -> TitlePlan:
    return TitlePlan(
        number=1,
        source_id="t",
        name="Film",
        source=Path("film.mkv"),
        chapters=(0.0,),
        audio=(),
        deinterlace=deinterlace,
        field_coding=field_coding,
        fields_built=fields_built,
        frame_pick=frame_pick,
    )


class TestPreFilters:
    @pytest.mark.parametrize("fps", [(24000, 1001), (25, 1), (30000, 1001)])
    def test_a_title_that_is_not_deinterlaced_has_none(self, fps: tuple[int, int]) -> None:
        assert pre_filters(plan_of(deinterlace=False), fps) == ()

    @pytest.mark.parametrize("fps", [(24000, 1001), (25, 1), (30000, 1001)])
    def test_a_deinterlaced_title_has_the_deinterlacer(self, fps: tuple[int, int]) -> None:
        assert pre_filters(plan_of(deinterlace=True), fps) == (DEINTERLACE_FILTER,)

    @pytest.mark.parametrize("fps", [(24000, 1001), (25, 1), (30000, 1001)])
    def test_a_title_that_keeps_one_picture_in_two_has_the_choice_of_them(
        self, fps: tuple[int, int]
    ) -> None:
        assert pre_filters(plan_of(frame_pick=2), fps) == (SELECT_ONE_IN_TWO,)

    @pytest.mark.parametrize(("pick", "expression"), [(2, "2"), (3, "3"), (4, "4")])
    def test_the_choice_is_one_picture_in_n_counted_from_the_first(
        self, pick: int, expression: str
    ) -> None:
        # n counts the pictures from 0: the first one is kept, then every n-th
        (chosen,) = pre_filters(plan_of(frame_pick=pick), (25, 1))
        assert chosen == f"select='not(mod(n\\,{expression}))'"
        # the comma is escaped (it separates the filters of a chain) and the expression quoted
        assert "\\," in chosen and chosen.startswith("select='") and chosen.endswith("'")

    def test_the_deinterlacer_comes_first_and_the_choice_of_the_pictures_second(self) -> None:
        # the fields are separated before pictures are dropped: dropping one would drop a field
        both = pre_filters(plan_of(deinterlace=True, frame_pick=2), (25, 1))
        assert both == (DEINTERLACE_FILTER, SELECT_ONE_IN_TWO)

    def test_every_picture_is_kept_when_the_pick_is_one(self) -> None:
        assert pre_filters(plan_of(frame_pick=1), (25, 1)) == ()
        assert pre_filters(plan_of(deinterlace=True, frame_pick=1), (25, 1)) == (
            DEINTERLACE_FILTER,
        )

    def test_the_deinterlacer_keeps_one_picture_for_each_picture_and_touches_every_one(
        self,
    ) -> None:
        # send_frame: a disc at 25 or 29.97 pictures a second cannot carry twice as many;
        # deint=all: a picture of a file that is wrongly flagged is not flagged as interlaced
        assert DEINTERLACE_FILTER == "bwdif=mode=send_frame:parity=auto:deint=all"

    @pytest.mark.parametrize(
        ("title", "fps", "start"),
        [
            (plan_of(), (25, 1), "floor(floor(STARTPTS*25/1000000+0.5)*1000000/25+0.5)"),
            (
                plan_of(),
                (30000, 1001),
                "floor(floor(STARTPTS*30000/1001000000+0.5)*1001000000/30000+0.5)",
            ),
            # built fields are fitted at twice the rate of the disc: the first picture falls on a
            # picture of the fit, whose fields the disc weaves two by two
            (
                plan_of(field_coding=FieldOrder.TFF, fields_built=True),
                (25, 1),
                "floor(floor(STARTPTS*50/1000000+0.5)*1000000/50+0.5)",
            ),
        ],
    )
    def test_a_late_video_first_moves_its_first_picture_onto_one_of_the_fit(
        self, title: TitlePlan, fps: tuple[int, int], start: str
    ) -> None:
        assert pre_filters(title, fps, late=True) == (
            "settb=AVTB",
            f"setpts='PTS-STARTPTS+{start}'",
        )
        assert pre_filters(title, fps) == ()

    def test_a_late_video_is_moved_before_it_is_deinterlaced_and_thinned_out(self) -> None:
        title = plan_of(deinterlace=True, frame_pick=2)
        moved, at, deinterlacer, choice = pre_filters(title, (25, 1), late=True)
        assert (moved, deinterlacer, choice) == (
            "settb=AVTB",
            DEINTERLACE_FILTER,
            SELECT_ONE_IN_TWO,
        )
        assert at.startswith("setpts=")

    def test_the_preview_of_the_chapter_editor_uses_the_same_one(self) -> None:
        command = frame_command("ffmpeg", Path("film.mkv"), 1.0, width=320, deinterlace=True)
        assert DEINTERLACE_FILTER in command[command.index("-filter_complex") + 1]


class TestVideoGraph:
    def test_without_a_filter_before_it_is_the_fit_filter_alone(self) -> None:
        assert video_graph(0, (), FIT) == f"[0:0]{FIT}[v]"

    def test_the_filters_come_first_in_order_then_the_fit(self) -> None:
        assert video_graph(0, ("a=1", "b"), FIT) == f"[0:0]a=1,b,{FIT}[v]"

    def test_the_choice_of_the_pictures_is_before_the_fit_filter_that_changes_the_rate(
        self,
    ) -> None:
        graph = video_graph(0, pre_filters(plan_of(frame_pick=2), (25, 1)), FIT)
        assert graph == f"[0:0]{SELECT_ONE_IN_TWO},{FIT}[v]"
        assert graph.index("select=") < graph.index("fps=")

    def test_the_filters_after_the_fit_come_last_in_order(self) -> None:
        assert video_graph(0, (), FIT, ("format=yuv420p", "interlace=scan=tff")) == (
            f"[0:0]{FIT},format=yuv420p,interlace=scan=tff[v]"
        )
        assert video_graph(1, ("a",), FIT, ("b", "c")) == f"[0:1]a,{FIT},b,c[v]"

    def test_the_stream_is_the_absolute_index_of_the_source(self) -> None:
        assert video_graph(3, (DEINTERLACE_FILTER,), FIT) == f"[0:3]{DEINTERLACE_FILTER},{FIT}[v]"


BUILT = plan_of(field_coding=FieldOrder.TFF, fields_built=True)


class TestFitRate:
    @pytest.mark.parametrize(
        ("fps", "doubled"),
        [((24000, 1001), (48000, 1001)), ((25, 1), (50, 1)), ((30000, 1001), (60000, 1001))],
    )
    def test_a_title_that_has_its_fields_built_is_fitted_at_twice_the_rate_of_the_disc(
        self, fps: tuple[int, int], doubled: tuple[int, int]
    ) -> None:
        assert fit_rate(BUILT, fps) == doubled

    @pytest.mark.parametrize("fps", [(24000, 1001), (25, 1), (30000, 1001)])
    @pytest.mark.parametrize(
        "title",
        [
            plan_of(),
            plan_of(deinterlace=True),
            plan_of(frame_pick=2),
            plan_of(field_coding=FieldOrder.BFF),  # the fields of the source are kept, not built
        ],
        ids=["plain", "deinterlaced", "picked", "kept fields"],
    )
    def test_any_other_title_is_fitted_at_the_rate_of_the_disc(
        self, title: TitlePlan, fps: tuple[int, int]
    ) -> None:
        assert fit_rate(title, fps) == fps


class TestPostFilters:
    def test_a_title_that_has_its_fields_built_has_its_colors_set_and_its_pictures_woven(
        self,
    ) -> None:
        # 4:2:0 first, so that the colors are converted on whole pictures; the top field leads
        assert post_filters(BUILT) == ("format=yuv420p", "interlace=scan=tff")

    @pytest.mark.parametrize(
        "title",
        [plan_of(), plan_of(deinterlace=True), plan_of(frame_pick=2)]
        + [plan_of(field_coding=order) for order in FieldOrder],
    )
    def test_any_other_title_has_none(self, title: TitlePlan) -> None:
        assert post_filters(title) == ()

    def test_the_woven_pictures_lead_with_the_order_of_the_module_that_decides_it(self) -> None:
        assert f"interlace=scan={BUILT_ORDER.value}" in post_filters(BUILT)


class TestPictureGraph:
    @staticmethod
    def fake_fit(fps: tuple[int, int]) -> str:
        return f"fit={fps[0]}/{fps[1]}"

    @pytest.mark.parametrize(
        ("fps", "text"),
        [
            ((25, 1), "[0:0]fit=50/1,format=yuv420p,interlace=scan=tff[v]"),
            ((30000, 1001), "[0:0]fit=60000/1001,format=yuv420p,interlace=scan=tff[v]"),
        ],
    )
    def test_the_fields_are_woven_after_a_fit_at_twice_the_rate(
        self, fps: tuple[int, int], text: str
    ) -> None:
        assert picture_graph(0, BUILT, fps, self.fake_fit) == text

    def test_a_plain_title_is_the_fit_filter_alone_at_the_rate_of_the_disc(self) -> None:
        assert picture_graph(2, plan_of(), (25, 1), self.fake_fit) == "[0:2]fit=25/1[v]"

    def test_everything_is_in_its_place(self) -> None:
        # deinterlacer, choice of the pictures, fit, then the fields: the order the module says
        title = plan_of(deinterlace=True, frame_pick=2)
        assert picture_graph(0, title, (25, 1), self.fake_fit) == (
            f"[0:0]{DEINTERLACE_FILTER},{SELECT_ONE_IN_TWO},fit=25/1[v]"
        )

    def test_the_filter_of_the_library_is_asked_for_the_rate_that_the_fit_has(self) -> None:
        asked: list[tuple[int, int]] = []

        def record(fps: tuple[int, int]) -> str:
            asked.append(fps)
            return "fit"

        picture_graph(0, BUILT, (25, 1), record)
        picture_graph(0, plan_of(), (25, 1), record)
        assert asked == [(50, 1), (25, 1)]


#: The options of ``bdmvkit.encode.video_args`` at 25 pictures a second, abridged.
VIDEO = [
    "-c:v", "libx264", "-preset", "medium", "-crf", "19",
    "-x264-params", "bluray-compat=1:keyint=25:force-cfr=1:fake-interlaced=1:pic-struct=1",
    "-r", "25/1", "-forced-idr", "1",
]  # fmt: skip


class TestCodingArgs:
    def test_a_title_that_keeps_no_fields_has_the_options_as_they_are(self) -> None:
        assert coding_args(VIDEO, plan_of()) is VIDEO
        assert coding_args(VIDEO, plan_of(deinterlace=True)) is VIDEO

    @pytest.mark.parametrize("order", FieldOrder)
    def test_the_fields_are_coded_with_the_first_one_leading(self, order: FieldOrder) -> None:
        coded = coding_args(VIDEO, plan_of(field_coding=order))
        index = coded.index("-x264-params") + 1
        assert coded[index] == (
            f"bluray-compat=1:keyint=25:force-cfr=1:{order.value}=1:pic-struct=1"
        )
        assert "fake-interlaced" not in " ".join(coded)
        # nothing but that value changes, and the list given is not changed
        assert [a for a, b in zip(VIDEO, coded, strict=True) if a != b] == [VIDEO[index]]
        assert len(coded) == len(VIDEO) and "fake-interlaced=1" in VIDEO[index]

    @pytest.mark.parametrize(
        "video",
        [
            ["-c:v", "libx264", "-x264-params", "bluray-compat=1:keyint=24:force-cfr=1"],
            ["-c:v", "libx264", "-crf", "19"],
            ["-c:v", "libx264", "-x264-params"],
            [],
        ],
        ids=["progressive settings", "no settings", "no value", "empty"],
    )
    def test_settings_that_do_not_declare_interlaced_pictures_are_refused(
        self, video: list[str]
    ) -> None:
        with pytest.raises(BackendError, match="Film") as refused:
            coding_args(video, plan_of(field_coding=FieldOrder.TFF))
        assert "1080i natif" in str(refused.value)
