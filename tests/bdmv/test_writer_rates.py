"""The choice of the pictures of a video at twice the rate of the disc in the command of a clip:
before the fit filter of ``bdmvkit`` and nowhere else (the real functions of the pinned version,
no ffmpeg run).
"""

from __future__ import annotations

import pytest

from bdstyler.bdmv.bdmvkit_writer import _ClipTrack
from bdstyler.encoders.ffmpeg import DEINTERLACE_FILTER

from .clip_support import FPS, command_for, fit_filter, graph_of

SELECT = "select='not(mod(n\\,2))'"


class TestTheGraph:
    @pytest.mark.parametrize("rate", FPS)
    def test_the_choice_comes_before_the_fit_filter_and_its_rate(self, rate: str) -> None:
        fps = FPS[rate]
        graph = graph_of(command_for(frame_pick=2, fps=fps))
        assert graph == f"[0:0]{SELECT},{fit_filter(fps)}[v];[0:1]apad[a0]"
        # before the scaling, and before the rate filter that would have chosen by itself
        assert graph.index("select=") < graph.index("scale=") < graph.index("fps=")

    @pytest.mark.parametrize("rate", FPS)
    def test_a_title_that_keeps_every_picture_has_the_fit_filter_alone(self, rate: str) -> None:
        fps = FPS[rate]
        command = command_for(frame_pick=1, fps=fps)
        assert graph_of(command) == f"[0:0]{fit_filter(fps)}[v];[0:1]apad[a0]"
        assert "select" not in " ".join(command)

    def test_the_deinterlacer_is_before_the_choice(self) -> None:
        graph = graph_of(command_for(deinterlace=True, frame_pick=2))
        assert graph.startswith(f"[0:0]{DEINTERLACE_FILTER},{SELECT},")

    def test_the_video_stream_of_the_file_is_the_one_chosen_from(self) -> None:
        graph = graph_of(command_for(frame_pick=2, video_stream=3))
        assert graph.startswith(f"[0:3]{SELECT},") and "[0:0]" not in graph

    def test_the_graph_is_the_only_thing_that_the_choice_changes(self) -> None:
        # the same x264 settings, the same duration, the same streams: only the pictures differ
        theirs = command_for(frame_pick=1, fps=FPS["25"])
        ours = command_for(frame_pick=2, fps=FPS["25"])
        assert len(theirs) == len(ours)
        differing = [(a, b) for a, b in zip(theirs, ours, strict=True) if a != b]
        assert differing == [(graph_of(theirs), graph_of(ours))]

    @pytest.mark.parametrize("draft", [False, True])
    def test_a_draft_chooses_them_too(self, draft: bool) -> None:
        assert SELECT in graph_of(command_for(frame_pick=2, draft=draft))


class TestACopiedVideoHasNoFilter:
    def test_a_copy_never_goes_through_the_choice(self) -> None:
        # the plan never asks for both; the command does not depend on it
        command = command_for(frame_pick=2, copy=True, tracks=(_ClipTrack(1, "ac3", 2),))
        assert "select" not in " ".join(command)
        assert graph_of(command) == "[0:1]apad[a0]"
