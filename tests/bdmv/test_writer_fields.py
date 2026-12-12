"""The command of the clip of a title that keeps the fields of its source, or builds them from its
pictures (EXPERIMENTAL): the real functions of the pinned ``bdmvkit``, no ffmpeg run. What the
fields change in the command of any other movie is the settings of x264 (``coding_args``) and,
for the fields built, the graph of the picture (fitted at twice the rate, then woven).
"""

from __future__ import annotations

import pytest

from bdstyler.bdmv.bdmvkit_writer import _ClipTrack
from bdstyler.models import FieldOrder
from bdstyler.tasks import BackendError

from .clip_support import FPS, command_for, fit_filter, graph_of, x264_params

DECLARED = "fake-interlaced=1:pic-struct=1"
FIELD_RATES = ("25", "29.97")


class TestWhatBdmvkitWrites:
    """The marker that ``coding_args`` replaces: a new version of ``bdmvkit`` that drops it makes
    these tests fail before it makes a clip that says progressive what is not.
    """

    @pytest.mark.parametrize("rate", FIELD_RATES)
    def test_at_25_and_29_97_the_pictures_are_declared_interlaced(self, rate: str) -> None:
        assert DECLARED in x264_params(command_for(fps=FPS[rate]))

    def test_at_23_976_nothing_is_declared_interlaced(self) -> None:
        params = x264_params(command_for(fps=FPS["23.976"]))
        assert "interlaced" not in params and "pic-struct" not in params


class TestTheFieldsAreCoded:
    @pytest.mark.parametrize("order", FieldOrder)
    @pytest.mark.parametrize("rate", FIELD_RATES)
    @pytest.mark.parametrize("draft", [False, True], ids=["medium", "draft"])
    def test_only_the_marker_of_x264_changes(
        self, rate: str, order: FieldOrder, draft: bool
    ) -> None:
        fps = FPS[rate]
        theirs = command_for(fps=fps, draft=draft)
        ours = command_for(fps=fps, draft=draft, field_coding=order)
        assert len(ours) == len(theirs)
        differing = [(a, b) for a, b in zip(theirs, ours, strict=True) if a != b]
        assert differing == [(x264_params(theirs), x264_params(ours))]
        assert x264_params(ours) == x264_params(theirs).replace(
            DECLARED, f"{order.value}=1:pic-struct=1"
        )
        assert "fake-interlaced" not in x264_params(ours)

    @pytest.mark.parametrize("rate", FIELD_RATES)
    def test_the_average_rate_of_a_disc_to_fill_is_kept(self, rate: str) -> None:
        fps = FPS[rate]
        command = command_for(fps=fps, field_coding=FieldOrder.BFF, video_bps=20_000_000)
        assert command[command.index("-b:v") + 1] == "20000000"
        assert "bff=1:pic-struct=1" in x264_params(command) and "-crf" not in command

    @pytest.mark.parametrize("order", FieldOrder)
    def test_the_picture_is_fitted_and_nothing_else(self, order: FieldOrder) -> None:
        # no deinterlacer: the fields are what is kept; the fit is the one of the others
        fps = FPS["25"]
        graph = graph_of(command_for(fps=fps, field_coding=order))
        assert graph == f"[0:0]{fit_filter(fps)}[v];[0:1]apad[a0]"
        assert "bwdif" not in graph

    def test_a_copied_video_has_no_coding_to_change(self) -> None:
        # the plan of a copy of an interlaced video carries the order of its fields (what would
        # code them if the copy were refused when the clip is examined); a copy never uses it
        command = command_for(
            fps=FPS["25"],
            field_coding=FieldOrder.TFF,
            copy=True,
            tracks=(_ClipTrack(1, "copy", 2),),
        )
        assert command[command.index("-c:v") + 1] == "copy" and "-x264-params" not in command


class TestWhereTheDiscHasNoFields:
    @pytest.mark.parametrize("order", FieldOrder)
    def test_a_disc_at_23_976_cannot_write_them(self, order: FieldOrder) -> None:
        with pytest.raises(BackendError, match="1080i natif"):
            command_for(fps=FPS["23.976"], field_coding=order)

    def test_nothing_changes_at_23_976_for_a_title_that_keeps_no_fields(self) -> None:
        assert command_for(fps=FPS["23.976"]) == command_for(fps=FPS["23.976"], field_coding=None)


class TestTheFieldsAreBuilt:
    """A title whose fields are made of the pictures of a progressive video at twice the rate of
    the disc: the picture is fitted at that rate and its pictures are woven in pairs.
    """

    DOUBLE = {"25": (50, 1), "29.97": (60000, 1001)}

    @pytest.mark.parametrize("rate", FIELD_RATES)
    def test_the_graph_is_a_fit_at_twice_the_rate_then_the_pictures_woven_into_fields(
        self, rate: str
    ) -> None:
        command = command_for(fps=FPS[rate], field_coding=FieldOrder.TFF, fields_built=True)
        assert graph_of(command) == (
            f"[0:0]{fit_filter(self.DOUBLE[rate])},format=yuv420p,interlace=scan=tff[v];"
            "[0:1]apad[a0]"
        )

    @pytest.mark.parametrize(("rate", "fps"), [("25", "fps=50/1"), ("29.97", "fps=60000/1001")])
    def test_the_fit_of_the_library_accepts_the_rate_that_is_not_the_one_of_a_disc(
        self, rate: str, fps: str
    ) -> None:
        # ``bdmvkit.encode.fit_filter`` only writes the filter: it does not check the rate against
        # its table, which is how the doubled rate gets through (a library that did would break
        # this before it broke a disc)
        graph = graph_of(command_for(fps=FPS[rate], field_coding=FieldOrder.TFF, fields_built=True))
        assert graph.count("fps=") == 1 and fps in graph
        assert graph.index("fps=") < graph.index("interlace=")

    @pytest.mark.parametrize("rate", FIELD_RATES)
    @pytest.mark.parametrize("draft", [False, True], ids=["medium", "draft"])
    def test_the_x264_settings_code_the_top_field_first_and_the_disc_has_its_own_rate(
        self, rate: str, draft: bool
    ) -> None:
        fps = FPS[rate]
        ours = command_for(fps=fps, draft=draft, field_coding=FieldOrder.TFF, fields_built=True)
        params = x264_params(ours)
        assert "tff=1:pic-struct=1" in params and "fake-interlaced" not in params
        # the encoder is told the rate of the disc: two pictures of the source make one of it
        assert ours[ours.index("-r") + 1] == f"{fps[0]}/{fps[1]}"
        assert f"keyint={round(fps[0] / fps[1])}:" in params

    @pytest.mark.parametrize("rate", FIELD_RATES)
    def test_only_the_graph_and_the_marker_differ_from_the_command_of_a_kept_field(
        self, rate: str
    ) -> None:
        fps = FPS[rate]
        kept = command_for(fps=fps, field_coding=FieldOrder.TFF)
        built = command_for(fps=fps, field_coding=FieldOrder.TFF, fields_built=True)
        assert len(built) == len(kept)
        differing = [(a, b) for a, b in zip(kept, built, strict=True) if a != b]
        assert [a for a, _ in differing] == [graph_of(kept)]  # nothing else changes
        assert x264_params(built) == x264_params(kept)

    @pytest.mark.parametrize("rate", FIELD_RATES)
    def test_a_title_that_builds_none_has_the_command_it_always_had(self, rate: str) -> None:
        fps = FPS[rate]
        command = command_for(fps=fps)
        assert graph_of(command) == f"[0:0]{fit_filter(fps)}[v];[0:1]apad[a0]"
        assert "interlace=" not in " ".join(command) and "fps=50" not in " ".join(command)

    def test_a_disc_at_23_976_cannot_write_them(self) -> None:
        with pytest.raises(BackendError, match="1080i natif"):
            command_for(fps=FPS["23.976"], field_coding=FieldOrder.TFF, fields_built=True)

    def test_a_copied_video_goes_through_no_filter(self) -> None:
        command = command_for(
            fps=FPS["25"],
            field_coding=FieldOrder.TFF,
            fields_built=True,
            copy=True,
            tracks=(_ClipTrack(1, "copy", 2),),
        )
        assert "-filter_complex" not in command
