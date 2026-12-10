"""What the picture goes through before it is fitted to the disc frame: the filters of a title and
the graph that joins them to the fit filter.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.bdmv.plan import TitlePlan
from bdstyler.bdmv.video_chain import coding_args, pre_filters, video_graph
from bdstyler.encoders.ffmpeg import DEINTERLACE_FILTER, frame_command
from bdstyler.models import FieldOrder
from bdstyler.tasks import BackendError

FIT = "scale=1920:1080,pad=1920:1080,setsar=1,fps=25/1"


def plan_of(*, deinterlace: bool = False, field_coding: FieldOrder | None = None) -> TitlePlan:
    return TitlePlan(
        number=1,
        source_id="t",
        name="Film",
        source=Path("film.mkv"),
        chapters=(0.0,),
        audio=(),
        deinterlace=deinterlace,
        field_coding=field_coding,
    )


class TestPreFilters:
    @pytest.mark.parametrize("fps", [(24000, 1001), (25, 1), (30000, 1001)])
    def test_a_title_that_is_not_deinterlaced_has_none(self, fps: tuple[int, int]) -> None:
        assert pre_filters(plan_of(deinterlace=False), fps) == ()

    @pytest.mark.parametrize("fps", [(24000, 1001), (25, 1), (30000, 1001)])
    def test_a_deinterlaced_title_has_the_deinterlacer(self, fps: tuple[int, int]) -> None:
        assert pre_filters(plan_of(deinterlace=True), fps) == (DEINTERLACE_FILTER,)

    def test_the_deinterlacer_keeps_one_picture_for_each_picture_and_touches_every_one(
        self,
    ) -> None:
        # send_frame: a disc at 25 or 29.97 pictures a second cannot carry twice as many;
        # deint=all: a picture of a file that is wrongly flagged is not flagged as interlaced
        assert DEINTERLACE_FILTER == "bwdif=mode=send_frame:parity=auto:deint=all"

    def test_the_preview_of_the_chapter_editor_uses_the_same_one(self) -> None:
        command = frame_command("ffmpeg", Path("film.mkv"), 1.0, width=320, deinterlace=True)
        assert DEINTERLACE_FILTER in command[command.index("-filter_complex") + 1]


class TestVideoGraph:
    def test_without_a_filter_before_it_is_the_fit_filter_alone(self) -> None:
        assert video_graph(0, (), FIT) == f"[0:0]{FIT}[v]"

    def test_the_filters_come_first_in_order_then_the_fit(self) -> None:
        assert video_graph(0, ("a=1", "b"), FIT) == f"[0:0]a=1,b,{FIT}[v]"

    def test_the_stream_is_the_absolute_index_of_the_source(self) -> None:
        assert video_graph(3, (DEINTERLACE_FILTER,), FIT) == f"[0:3]{DEINTERLACE_FILTER},{FIT}[v]"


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
