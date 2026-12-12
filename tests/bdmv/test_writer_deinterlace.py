"""The deinterlacer in the command of a clip: before the fit filter of ``bdmvkit`` and nowhere
else (the real functions of the pinned version, no ffmpeg run).
"""

from __future__ import annotations

import pytest

from bdstyler.bdmv.bdmvkit_writer import _ClipTrack
from bdstyler.encoders.ffmpeg import DEINTERLACE_FILTER

from .clip_support import FPS, command_for, fit_filter, graph_of


class TestTheGraph:
    @pytest.mark.parametrize("rate", FPS)
    def test_bwdif_comes_before_the_fit_filter(self, rate: str) -> None:
        fps = FPS[rate]
        graph = graph_of(command_for(deinterlace=True, fps=fps))
        assert graph == f"[0:0]{DEINTERLACE_FILTER},{fit_filter(fps)}[v];[0:1]apad[a0]"
        # before any scaling and before the change of rate, which would blend or drop fields
        assert graph.index("bwdif") < graph.index("scale=") < graph.index("fps=")

    @pytest.mark.parametrize("rate", FPS)
    def test_a_title_that_is_not_deinterlaced_has_the_fit_filter_alone(self, rate: str) -> None:
        fps = FPS[rate]
        command = command_for(deinterlace=False, fps=fps)
        assert graph_of(command) == f"[0:0]{fit_filter(fps)}[v];[0:1]apad[a0]"
        assert "bwdif" not in " ".join(command)

    def test_the_video_stream_of_the_file_is_the_one_filtered(self) -> None:
        graph = graph_of(command_for(deinterlace=True, video_stream=3))
        assert graph.startswith(f"[0:3]{DEINTERLACE_FILTER},")
        assert "[0:0]" not in graph

    def test_the_graph_is_the_only_thing_that_the_deinterlacer_changes(self) -> None:
        theirs = command_for(deinterlace=False)
        ours = command_for(deinterlace=True)
        assert len(theirs) == len(ours)
        differing = [(a, b) for a, b in zip(theirs, ours, strict=True) if a != b]
        assert differing == [(graph_of(theirs), graph_of(ours))]

    @pytest.mark.parametrize("draft", [False, True])
    def test_a_draft_is_deinterlaced_too(self, draft: bool) -> None:
        assert DEINTERLACE_FILTER in graph_of(command_for(deinterlace=True, draft=draft))

    def test_the_graph_is_still_the_picture_the_encoder_gets(self) -> None:
        command = command_for(deinterlace=True)
        assert command[command.index("-map") + 1] == "[v]"
        assert graph_of(command).split(";")[0].endswith("[v]")


class TestACopiedVideoHasNoFilter:
    def test_a_copy_has_no_graph_at_all_when_its_sound_is_copied_too(self) -> None:
        command = command_for(deinterlace=False, copy=True, tracks=(_ClipTrack(1, "copy", 2),))
        assert "-filter_complex" not in command
        assert command[command.index("-c:v") + 1] == "copy"

    def test_a_copy_never_goes_through_the_deinterlacer(self) -> None:
        # the plan of a copy of an interlaced video carries the deinterlacing (what would encode
        # it if the copy were refused when the clip is examined); a copy never uses it
        command = command_for(deinterlace=True, copy=True)
        assert "bwdif" not in " ".join(command)
        assert graph_of(command) == "[0:1]apad[a0]"
