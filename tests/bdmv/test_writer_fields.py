"""The command of the clip of a title that keeps the fields of its source (EXPERIMENTAL): the real
functions of the pinned ``bdmvkit``, no ffmpeg run. Only what ``video_chain.coding_args`` changes
differs from the command of any other movie: the settings of x264.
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
        # the plan never asks for both; the command does not depend on it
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
