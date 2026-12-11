"""The writer and a 720 disc (EXPERIMENTAL, never tried on a player): what it accepts, the
command of the clip of a movie (the real functions of the pinned ``bdmvkit``, no ffmpeg run), what
bounds the size of a disc, and that a 1080 disc is written as it always was.

``test_disc_720.py`` tests the module that writes the folder; ``tests/integration/test_disc_720.py``
writes a real disc.
"""

from __future__ import annotations

import dataclasses
import re
import struct
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import WriteOptions, bdmvkit_writer, disc_720
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter, _ClipTrack
from bdstyler.bdmv.plan import AudioPlan, DiscPlan, SubtitlePlan, SubtitleSource
from bdstyler.encoders.ffmpeg import DEINTERLACE_FILTER
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    DiscType,
    FieldOrder,
    FrameRate,
    VideoFormat,
    VideoQuality,
)
from bdstyler.tasks import UnsupportedPlanError

from . import disc_720_support
from .clip_support import (
    FPS,
    FPS_720,
    SQUARE_720,
    SQUARE_1080,
    command_for,
    fit_filter,
    graph_of,
    x264_params,
)
from .writer_support import FakeDisc, Prepared, disc_720_of, media, option

HD_720 = VideoFormat.HD_720
RATE_TEXT_720 = "(23.976, 50 ou 59.94 seulement)"
RATE_TEXT_1080 = "(23.976, 25 ou 29.97 seulement)"


def with_title(plan: DiscPlan, **changes: object) -> DiscPlan:
    """``plan`` whose first movie has ``changes``."""
    first, *others = plan.titles
    return dataclasses.replace(plan, titles=(dataclasses.replace(first, **changes), *others))


class TestWhatItAccepts:
    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_50, FPS_59_94], ids=lambda rate: rate.label)
    def test_the_three_rates_of_a_720_disc_have_no_problem(
        self, prepared: Prepared, rate: FrameRate
    ) -> None:
        assert BdmvkitWriter().unsupported(disc_720_of(prepared.plan, frame_rate=rate)) == []

    @pytest.mark.parametrize(
        "rate", [FPS_24, FPS_25, FPS_29_97, FrameRate(30), FrameRate(60)], ids=lambda r: r.label
    )
    def test_the_other_rates_are_refused_with_the_720_list(
        self, prepared: Prepared, rate: FrameRate
    ) -> None:
        problems = BdmvkitWriter().unsupported(disc_720_of(prepared.plan, frame_rate=rate))
        assert problems == [f"cadence de {rate.label} i/s non prise en charge {RATE_TEXT_720}"]

    def test_the_1080_rates_stay_what_they_were_and_say_what_they_were(
        self, prepared: Prepared
    ) -> None:
        for rate in (FPS_23_976, FPS_25, FPS_29_97):
            assert (
                BdmvkitWriter().unsupported(dataclasses.replace(prepared.plan, frame_rate=rate))
                == []
            )
        for rate in (FPS_24, FPS_50, FPS_59_94):
            problems = BdmvkitWriter().unsupported(
                dataclasses.replace(prepared.plan, frame_rate=rate)
            )
            assert problems == [f"cadence de {rate.label} i/s non prise en charge {RATE_TEXT_1080}"]

    def test_a_menu_of_the_other_size_is_refused_on_both_formats(self, prepared: Prepared) -> None:
        menu = prepared.plan.menus[0]
        plan_720 = disc_720_of(prepared.plan)
        wrong_for_720 = dataclasses.replace(
            plan_720,
            menus=(dataclasses.replace(menu, width=1920, height=1080), *plan_720.menus[1:]),
        )
        assert BdmvkitWriter().unsupported(wrong_for_720) == [
            f"menu « {menu.name} » en 1920×1080 : seul 1280×720 est géré"
        ]
        wrong_for_1080 = dataclasses.replace(
            prepared.plan,
            menus=(dataclasses.replace(menu, width=1280, height=720), *prepared.plan.menus[1:]),
        )
        assert BdmvkitWriter().unsupported(wrong_for_1080) == [
            f"menu « {menu.name} » en 1280×720 : seul 1920×1080 est géré"
        ]

    def test_a_720_disc_that_is_wrong_in_every_way_says_all_of_it(self, prepared: Prepared) -> None:
        menu = prepared.plan.menus[0]
        plan = disc_720_of(
            prepared.plan,
            frame_rate=FPS_25,
            menus=(dataclasses.replace(menu, width=1920, height=1080),),
            titles=(),
        )
        problems = BdmvkitWriter().unsupported(plan)
        assert problems[0] == "au moins un titre est nécessaire"
        assert RATE_TEXT_720 in problems[1] and "seul 1280×720 est géré" in problems[2]
        assert len(problems) == 3

    def test_the_copy_of_the_video_is_not_written_on_a_720_disc(self, prepared: Prepared) -> None:
        plan = with_title(disc_720_of(prepared.plan), copy_video=True)
        (problem,) = BdmvkitWriter().unsupported(plan)
        assert "la copie sans ré-encodage n'est pas encore gérée sur un disque 720p" in problem
        assert prepared.plan.titles[0].name in problem

    @pytest.mark.parametrize(
        "changes", [{"field_coding": FieldOrder.TFF}, {"fields_built": True}], ids=["kept", "built"]
    )
    def test_the_fields_of_a_1080i_have_no_use_on_a_720_disc(
        self, prepared: Prepared, changes: dict[str, object]
    ) -> None:
        plan = with_title(disc_720_of(prepared.plan), **changes)
        (problem,) = BdmvkitWriter().unsupported(plan)
        assert "le 1080i natif n'existe pas sur un disque 720p" in problem

    def test_the_copy_and_the_fields_stay_what_they_were_on_a_1080_disc(
        self, prepared: Prepared
    ) -> None:
        # the judging of a 1080 plan does not go through the 720 module at all
        plan = with_title(prepared.plan, copy_video=True)
        assert BdmvkitWriter().unsupported(plan) == []

    def test_a_720_disc_is_judged_without_the_library(
        self, monkeypatch: pytest.MonkeyPatch, prepared: Prepared
    ) -> None:
        # the plan is judged before anything is imported: the library may be missing
        monkeypatch.setitem(sys.modules, "bdmvkit", None)
        assert BdmvkitWriter().unsupported(disc_720_of(prepared.plan)) == []
        assert disc_720.unsupported(disc_720_of(prepared.plan, frame_rate=FPS_25)) != []

    def test_the_fit_to_disc_that_has_no_room_is_told_on_a_720_disc_too(
        self, prepared: Prepared
    ) -> None:
        titles = tuple(
            dataclasses.replace(title, duration_s=seconds, audio=(AudioPlan(),), subtitles=())
            for title, seconds in zip(prepared.plan.titles, (1_000_000.0, 600.0), strict=True)
        )
        plan = disc_720_of(
            prepared.plan, titles=titles, video_quality=VideoQuality.FIT, disc_type=DiscType.BD25
        )  # the sound alone fills a BD-25
        assert BdmvkitWriter().unsupported(plan) == [
            "le son, les sous-titres et les menus remplissent déjà un BD-25 : il ne reste rien "
            "pour la vidéo ajustée au disque"
        ]

    def test_nothing_is_written_for_a_plan_that_it_refuses(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        plan = disc_720_of(prepared.plan, frame_rate=FPS_29_97)
        with pytest.raises(UnsupportedPlanError):
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert FakeDisc.instances == [] and fake_kit.encodes == []


class TestTheClipCommand720:
    @pytest.mark.parametrize("rate", FPS_720)
    def test_the_picture_is_fitted_to_1280x720_at_the_rate_of_the_disc(self, rate: str) -> None:
        fps = FPS_720[rate]
        graph = graph_of(command_for(fps=fps, video_format=HD_720))
        fit = (
            "scale=1280:720:force_original_aspect_ratio=decrease,"
            "pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,"
            f"fps={fps[0]}/{fps[1]}"
        )
        # the picture whose pixels are not square is given its shape in the 1280×720 frame first
        assert graph == f"[0:0]{SQUARE_720},{fit}[v];[0:1]apad[a0]"
        assert "1920" not in graph and "1080" not in graph

    @pytest.mark.parametrize("rate", FPS_720)
    def test_the_rate_is_the_one_asked_everywhere(self, rate: str) -> None:
        fps = FPS_720[rate]
        command = command_for(fps=fps, video_format=HD_720)
        assert option(command, "-r") == f"{fps[0]}/{fps[1]}"
        assert f"fps={fps[0]}/{fps[1]}" in graph_of(command)

    @pytest.mark.parametrize(
        ("rate", "keyint"), [("23.976", 24), ("50", 50), ("59.94", 60)], ids=str
    )
    def test_a_key_picture_every_second_whatever_the_rate(self, rate: str, keyint: int) -> None:
        params = x264_params(command_for(fps=FPS_720[rate], video_format=HD_720))
        assert f"keyint={keyint}:" in params and "min-keyint=1" in params
        assert "bluray-compat=1" in params

    @pytest.mark.parametrize("rate", FPS_720)
    def test_the_pictures_are_whole_pictures(self, rate: str) -> None:
        command = command_for(fps=FPS_720[rate], video_format=HD_720)
        everything = " ".join(command)
        for word in ("fake-interlaced", "tff", "bff", "pic-struct", "interlace"):
            assert word not in everything
        assert option(command, "-aspect") == "16:9"

    @pytest.mark.parametrize("rate", FPS_720)
    def test_the_profile_and_the_limits_are_the_ones_of_a_1080_disc(self, rate: str) -> None:
        # level 4.1 holds 1280×720 at 60 pictures a second, and the peak rate is the same
        command = command_for(fps=FPS_720[rate], video_format=HD_720)
        assert option(command, "-profile:v") == "high" and option(command, "-level") == "4.1"
        assert option(command, "-maxrate") == "40000000"
        assert option(command, "-bufsize") == "30000000"

    def test_at_23_976_only_the_fit_differs_from_a_1080_disc(self) -> None:
        # the proof that the x264 settings of a 720 disc are those of bdmvkit's
        theirs = command_for(fps=FPS["23.976"])
        ours = command_for(fps=FPS["23.976"], video_format=HD_720)
        assert len(theirs) == len(ours)
        differing = [(a, b) for a, b in zip(theirs, ours, strict=True) if a != b]
        assert differing == [(graph_of(theirs), graph_of(ours))]

    def test_the_deinterlacer_comes_first_for_an_interlaced_source(self) -> None:
        fps = FPS_720["50"]
        graph = graph_of(command_for(deinterlace=True, fps=fps, video_format=HD_720))
        assert graph.startswith(f"[0:0]{DEINTERLACE_FILTER},{SQUARE_720},scale=1280:720:")
        assert "fps=50/1[v]" in graph

    def test_the_choice_of_the_pictures_comes_before_the_fit(self) -> None:
        graph = graph_of(command_for(frame_pick=2, fps=FPS_720["50"], video_format=HD_720))
        assert graph.index("select=") < graph.index("scale=") < graph.index("fps=")

    @pytest.mark.parametrize("rate", FPS_720)
    def test_the_encoding_modes_are_those_of_a_1080_disc(self, rate: str) -> None:
        fps = FPS_720[rate]
        standard = command_for(fps=fps, video_format=HD_720)
        assert option(standard, "-crf") == "19" and option(standard, "-preset") == "medium"
        draft = command_for(fps=fps, video_format=HD_720, draft=True)
        assert option(draft, "-crf") == "24" and option(draft, "-preset") == "ultrafast"
        high = command_for(fps=fps, video_format=HD_720, high=True)
        assert option(high, "-crf") == "17" and "-b:v" not in high
        fitted = command_for(fps=fps, video_format=HD_720, video_bps=23_456_789)
        assert option(fitted, "-b:v") == "23456789" and "-crf" not in fitted

    def test_the_average_rate_of_a_draft_is_forgotten_as_on_a_1080_disc(self) -> None:
        command = command_for(
            fps=FPS_720["50"], video_format=HD_720, draft=True, video_bps=20_000_000
        )
        assert "-b:v" not in command and option(command, "-crf") == "24"

    def test_the_streams_and_the_pids_are_those_of_a_1080_disc(self) -> None:
        tracks = (_ClipTrack(1, "ac3", 2), _ClipTrack(2, "ac3", 6))
        ours = command_for(fps=FPS["23.976"], video_format=HD_720, tracks=tracks)
        theirs = command_for(fps=FPS["23.976"], tracks=tracks)
        pids = [ours[k + 1] for k, argument in enumerate(ours) if argument == "-streamid"]
        assert pids == ["0:4113", "1:4352", "2:4353"]
        assert [a for a in ours if a != graph_of(ours)] == [
            a for a in theirs if a != graph_of(theirs)
        ]

    def test_a_1080_command_is_still_fitted_by_the_library(self) -> None:
        for fps in FPS.values():
            assert fit_filter(fps) in graph_of(command_for(fps=fps))
            assert "1280" not in graph_of(command_for(fps=fps))


class TestTheBoundsOfTheSize:
    """``size_bound`` and ``video_rates`` count bit rates and lengths: the size of the picture
    is nowhere in them, so a 720 disc is bounded as a 1080 one (it will not be smaller: a 720
    picture coded at the peak rate takes as much).
    """

    @staticmethod
    def fitted(plan: DiscPlan, quality: VideoQuality) -> DiscPlan:
        titles = tuple(
            dataclasses.replace(title, duration_s=seconds, audio=(AudioPlan(),), subtitles=())
            for title, seconds in zip(plan.titles, (5400.0, 1800.0), strict=True)
        )
        return dataclasses.replace(plan, titles=titles, video_quality=quality)

    @pytest.mark.parametrize(
        "quality", [VideoQuality.STANDARD, VideoQuality.HIGH, VideoQuality.FIT]
    )
    @pytest.mark.parametrize("rate", [FPS_23_976, FPS_50, FPS_59_94], ids=lambda rate: rate.label)
    def test_the_bound_and_the_rates_are_those_of_the_1080_disc(
        self, prepared: Prepared, quality: VideoQuality, rate: FrameRate
    ) -> None:
        writer = BdmvkitWriter()
        plan_1080 = self.fitted(prepared.plan, quality)
        plan_720 = self.fitted(disc_720_of(prepared.plan, frame_rate=rate), quality)
        assert writer.size_bound(plan_720) == writer.size_bound(plan_1080) is not None
        assert writer.video_rates(plan_720) == writer.video_rates(plan_1080)
        assert (quality is VideoQuality.FIT) == (writer.video_rates(plan_720) is not None)

    def test_the_menus_count_as_much_at_1280x720(self, prepared: Prepared) -> None:
        # the allowance for a menu does not look at its size: only at its music
        plan_720 = self.fitted(disc_720_of(prepared.plan), VideoQuality.STANDARD)
        plan_1080 = self.fitted(prepared.plan, VideoQuality.STANDARD)
        assert [bdmvkit_writer._menu_bytes(m) for m in plan_720.menus] == [
            bdmvkit_writer._menu_bytes(m) for m in plan_1080.menus
        ]


class TestThousandEightyUnchanged:
    """What a 1080 disc is written with, which the format of a disc must never change."""

    def test_the_command_of_a_1080_clip_is_the_one_it_always_was(self) -> None:
        command = command_for(fps=FPS["25"])
        # since release 1.2.1 the picture whose pixels are not square is shaped first
        graph = (
            f"[0:0]{SQUARE_1080},scale=1920:1080:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=25/1[v];[0:1]apad[a0]"
        )
        assert graph_of(command) == graph
        assert "-aspect" in command and option(command, "-r") == "25/1"
        # bdmvkit's own x264 settings: it declares a 25 i/s picture interlaced, 1080i
        assert "fake-interlaced=1" in x264_params(command)

    def test_the_format_that_the_writer_defaults_to_is_1080(self) -> None:
        # a caller that does not know the formats (the clip of a copy, a test) gets a 1080 clip
        import inspect

        default = inspect.signature(bdmvkit_writer._clip_command).parameters["video_format"].default
        assert default is VideoFormat.HD_1080

    def test_a_1080_disc_goes_to_the_library_as_it_always_did(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        (disc,) = FakeDisc.instances
        assert disc.write_call == {
            "out_dir": str(prepared.out),
            "move": True,
            "play_all": False,
            "fast": False,
        }
        # the movies and the menus are added at the rate of the plan
        assert {title["fps"] for title in disc.titles} == {(24000, 1001)}
        assert {menu["fps"] for menu in disc.menus} == {(24000, 1001)}
        assert all(not re.search(r"1280[x:]720", " ".join(e["command"])) for e in fake_kit.encodes)

    @pytest.mark.parametrize("rate", [FPS_25, FPS_29_97], ids=lambda rate: rate.label)
    def test_a_1080i_disc_is_added_at_its_own_rate(
        self, fake_kit: SimpleNamespace, prepared: Prepared, rate: FrameRate
    ) -> None:
        plan = dataclasses.replace(prepared.plan, frame_rate=rate)
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        (disc,) = FakeDisc.instances
        expected = (rate.numerator, rate.denominator)
        assert {title["fps"] for title in disc.titles} == {expected}
        assert {menu["fps"] for menu in disc.menus} == {expected}

    def test_a_draft_1080_disc_is_written_fast(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        from bdstyler.bdmv import WriteOptions

        BdmvkitWriter().write(
            prepared.plan, prepared.assets, prepared.out, options=WriteOptions(draft=True)
        )
        assert FakeDisc.instances[0].write_call is not None
        assert FakeDisc.instances[0].write_call["fast"] is True


class TestSubtitlesOnA720Disc:
    """A PGS track of the source with no composition at all is written again with an empty one
    that opens it: at the size of the pictures of the disc (the library's default is 1920×1080).
    """

    @staticmethod
    def opening_size(work: Path) -> tuple[int, int]:
        written = (work / "title01-pgs5.sup").read_bytes()
        kind = written[10]
        (size,) = struct.unpack_from(">H", written, 11)
        assert kind == 0x16  # the presentation composition that opens the stream
        width, height = struct.unpack_from(">HH", written, 13)
        assert size > 4
        return width, height

    @staticmethod
    def plan_with_a_pgs_track(prepared: Prepared) -> DiscPlan:
        film, bonus = prepared.plan.titles
        subtitles = (SubtitlePlan(source=SubtitleSource.PGS, language="eng", stream_index=5),)
        film = dataclasses.replace(film, subtitles=subtitles)
        return dataclasses.replace(prepared.plan, titles=(film, bonus))

    def test_the_empty_opening_has_the_size_of_a_720_disc(
        self, fake_kit: SimpleNamespace, prepared: Prepared, tmp_path: Path, monkeypatch: Any
    ) -> None:
        disc_720_support.install(monkeypatch)
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), pgs=(5,))
        fake_kit.extracted = b""  # a track with nothing in it
        plan = disc_720_of(self.plan_with_a_pgs_track(prepared))
        work = tmp_path / "work"
        BdmvkitWriter().write(
            plan, prepared.assets, prepared.out, options=WriteOptions(work_dir=work)
        )
        assert self.opening_size(work) == (1280, 720)

    def test_it_is_1920x1080_on_a_1080_disc_as_it_always_was(
        self, fake_kit: SimpleNamespace, prepared: Prepared, tmp_path: Path
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), pgs=(5,))
        fake_kit.extracted = b""
        work = tmp_path / "work"
        BdmvkitWriter().write(
            self.plan_with_a_pgs_track(prepared),
            prepared.assets,
            prepared.out,
            options=WriteOptions(work_dir=work),
        )
        assert self.opening_size(work) == (1920, 1080)
