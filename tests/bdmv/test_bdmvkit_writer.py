"""``bdmvkit`` adapter: translation of the plan, flow, errors (simulated library).

The real library is exercised by ``tests/integration/test_disc_pipeline.py``; here we check
*what the adapter asks* of ``bdmvkit`` and of ffmpeg (actions, navigation, audio tracks,
encoding command, order of the calls) without ffmpeg or encoding, hence instantly and without
depending on the installed version — except :class:`TestSameCommandAsBdmvkit`, which compares
our encoding command with the one of the pinned version of ``bdmvkit``.
"""

from __future__ import annotations

import dataclasses
import importlib
import itertools
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, ClassVar

import pytest

from bdstyler.bdmv import audio_chain, avchd, bdmvkit_writer
from bdstyler.bdmv.ats import ats_regressions
from bdstyler.bdmv.backend import BdmvWriter, WriteOptions
from bdstyler.bdmv.bdmvkit_writer import (
    _SQUARE_PIXELS,
    BdmvkitWriter,
    _action,
    _button_arguments,
    _clip_command,
    _ClipJob,
    _ClipSubtitle,
    _ClipTrack,
    _navigation,
)
from bdstyler.bdmv.capacity import BD25_BYTES, BD50_BYTES, DVD5_BYTES, DVD9_BYTES
from bdstyler.bdmv.plan import (
    STOP,
    AudioPlan,
    ButtonImages,
    ButtonPlan,
    Destination,
    DiscPlan,
    NeighborsPlan,
    SubtitlePlan,
    SubtitleSource,
    without_forced_copy_box,
)
from bdstyler.bdmv.video_copy import scan_video
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.ffprobe import DEEP_PROBE, ProbeError
from bdstyler.encoders.tools import SOUND_INPUT
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_50,
    AudioStreamInfo,
    DiscType,
    FrameRate,
    MediaInfo,
    Rect,
    VideoFormat,
    VideoQuality,
)
from bdstyler.tasks import (
    BackendError,
    BackendUnavailableError,
    OperationCancelled,
    TaskContext,
    UnsupportedPlanError,
)

from .writer_support import (
    FakeDisc,
    Prepared,
    copied_video,
    disc_720_of,
    media,
    option,
    real_clip_command,
    work_dirs,
)


# --------------------------------------------------------------------------- #
class TestContract:
    def test_it_is_a_bdmv_writer(self) -> None:
        assert isinstance(BdmvkitWriter(), BdmvWriter)
        assert BdmvkitWriter.name == "bdmvkit"

    def test_missing_requirements_name_each_missing_piece(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        real_import = importlib.import_module

        def import_module(name: str, *args: Any) -> ModuleType:
            if name.startswith("bdmvkit"):
                raise ImportError(name)
            return real_import(name, *args)

        monkeypatch.setattr(importlib, "import_module", import_module)
        monkeypatch.setattr(shutil, "which", lambda *args, **kwargs: None)
        missing = BdmvkitWriter().missing_requirements()
        assert len(missing) == 3
        assert "bdmvkit" in missing[0] and "ffmpeg" in missing[1] and "ffprobe" in missing[2]

    def test_nothing_is_missing_when_everything_is_there(self, fake_kit: SimpleNamespace) -> None:
        assert BdmvkitWriter().missing_requirements() == []

    def test_an_ffmpeg_without_libx264_is_refused_before_anything_is_encoded(
        self, monkeypatch: pytest.MonkeyPatch, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        asked: list[str] = []

        def lacks(ffmpeg: str) -> bool:
            asked.append(ffmpeg)
            return True

        monkeypatch.setattr(bdmvkit_writer, "lacks_libx264", lacks)
        missing = BdmvkitWriter().missing_requirements()
        assert len(missing) == 1 and "libx264" in missing[0] and "/fake/ffmpeg" in missing[0]
        assert asked == ["/fake/ffmpeg"]
        with pytest.raises(BackendUnavailableError, match="libx264"):
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert not prepared.out.exists() and fake_kit.encodes == []

    def test_write_refuses_to_start_without_the_library(
        self, monkeypatch: pytest.MonkeyPatch, prepared: Prepared
    ) -> None:
        monkeypatch.setattr(BdmvkitWriter, "missing_requirements", lambda self: ["quelque chose"])
        with pytest.raises(BackendUnavailableError, match="quelque chose"):
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert not prepared.out.exists()

    def test_supported_plan_has_no_problem(self, prepared: Prepared) -> None:
        assert BdmvkitWriter().unsupported(prepared.plan) == []

    def test_unsupported_frame_rate_and_menu_size(self, prepared: Prepared) -> None:
        plan = dataclasses.replace(
            prepared.plan,
            frame_rate=FPS_24,
            menus=(
                dataclasses.replace(prepared.plan.menus[0], width=1280, height=720),
                *prepared.plan.menus[1:],
            ),
        )
        problems = BdmvkitWriter().unsupported(plan)
        assert len(problems) == 2
        assert "24" in problems[0] and "1280×720" in problems[1]

    def test_write_raises_for_an_unsupported_plan(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        plan = dataclasses.replace(prepared.plan, frame_rate=FPS_24)
        with pytest.raises(UnsupportedPlanError) as error:
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert "cadence" in error.value.problems[0]
        assert FakeDisc.instances == [] and not prepared.out.exists()

    def test_a_720_disc_is_judged_by_its_own_rates_and_menu_size(self, prepared: Prepared) -> None:
        # it was refused outright (format not written yet) before bdstyler.bdmv.disc_720
        assert BdmvkitWriter().unsupported(disc_720_of(prepared.plan)) == []

    def test_a_720_disc_without_menus_has_no_problem_either(self, prepared: Prepared) -> None:
        plan = disc_720_of(prepared.plan, menus=(), first_play=STOP)
        assert BdmvkitWriter().unsupported(plan) == []

    def test_a_720_disc_that_has_no_title_says_so_and_nothing_else(
        self, prepared: Prepared
    ) -> None:
        plan = disc_720_of(prepared.plan, titles=())
        assert BdmvkitWriter().unsupported(plan) == ["au moins un titre est nécessaire"]

    def test_a_720_disc_at_a_1080_rate_is_not_written(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        plan = disc_720_of(prepared.plan, frame_rate=FPS_25)
        with pytest.raises(UnsupportedPlanError) as error:
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert error.value.problems == (
            "cadence de 25 i/s non prise en charge (23.976, 50 ou 59.94 seulement)",
        )
        assert FakeDisc.instances == [] and not prepared.out.exists()

    def test_a_1080_plan_is_judged_as_it_always_was(self, prepared: Prepared) -> None:
        assert prepared.plan.video_format is VideoFormat.HD_1080
        assert BdmvkitWriter().unsupported(prepared.plan) == []


class TestSizeBound:
    """The most room a disc may take, from the plan alone: nothing is encoded."""

    def test_unknown_while_a_movie_has_no_length(self, prepared: Prepared) -> None:
        assert prepared.plan.titles[0].duration_s is None  # titles never analyzed
        assert BdmvkitWriter().size_bound(prepared.plan) is None

    def test_each_movie_counts_at_the_peak_rate_with_its_sound(self, prepared: Prepared) -> None:
        film, bonus = prepared.plan.titles
        sound = (AudioPlan(channels=6, copy=True), AudioPlan(channels=6))  # 640 + 448 kbit/s
        subtitles = (SubtitlePlan(source=SubtitleSource.PGS, stream_index=4),)  # 256 kbit/s
        plan = dataclasses.replace(
            prepared.plan,
            titles=(
                dataclasses.replace(film, duration_s=3600.0, audio=sound, subtitles=subtitles),
                dataclasses.replace(  # 16-bit stereo LPCM, stereo AC-3
                    bonus, duration_s=600.0, audio=(AudioPlan(codec="lpcm"), AudioPlan())
                ),
            ),
        )
        film_bits = (40_000_000 + 640_000 + 448_000 + 256_000) * 3600 + 30_000_000
        bonus_bits = (40_000_000 + 1_536_000 + 192_000) * 600 + 30_000_000
        files = 16_000_000 + 2 * 32_000_000 + 2 * 2_000_000  # the disc, 2 menus, 2 movies
        expected = (film_bits + bonus_bits) / 8 * 1.08 + files
        assert BdmvkitWriter().size_bound(plan) == pytest.approx(expected, abs=2)

    def test_the_limits_are_those_of_bdmvkit(self) -> None:
        encode = pytest.importorskip("bdmvkit.encode")
        formats = importlib.import_module("bdmvkit.formats")
        planner = importlib.import_module("bdmvkit.plan")
        assert bdmvkit_writer._MAX_VIDEO_BPS == formats.MAX_VIDEO_BPS
        assert bdmvkit_writer._VBV_BITS == formats.VBV_BUFFER
        assert bdmvkit_writer._MUX_OVERHEAD >= planner.MUX_OVERHEAD
        rates = tuple(int(option(encode.audio_args("ac3", n, 0), "-b:a:0")) for n in (2, 6))
        assert rates == (audio_chain.AC3_STEREO_BPS, audio_chain.AC3_SURROUND_BPS)
        lpcm = encode.audio_args("lpcm", 6, 0)  # 16-bit stereo at 48 kHz, whatever the source
        assert [option(lpcm, name) for name in ("-sample_fmt:a:0", "-ar:a:0", "-ac:a:0")] == [
            "s16", "48000", "2",
        ]  # fmt: skip
        assert audio_chain.lpcm_bps(2, 48_000, 16) == 16 * 48_000 * 2  # what its LPCM counts as


class TestTranslation:
    def button(self, **changes: Any) -> ButtonPlan:
        fields: dict[str, Any] = {
            "id": "b",
            "label": "B",
            "rect": Rect(0, 0, 10, 10),
            "images": ButtonImages(normal="n", selected="s", activated="a"),
            "neighbors": NeighborsPlan(),
        }
        return ButtonPlan(**{**fields, **changes})

    def test_destinations_become_bdmvkit_actions(self) -> None:
        slugs = {1: "m1", 2: "m2"}
        assert _action(Destination.to_title(2), slugs) == "title:2"
        assert _action(Destination.to_chapter(1, 3), slugs) == "chapter:1:3"
        assert _action(Destination.to_menu(2), slugs) == "menu:m2"
        assert _action(STOP, slugs) == "stop"

    def test_a_jump_keeps_its_settings(self) -> None:
        button = self.button(jump=Destination.to_title(1), audio=2, subtitle=0)
        assert _button_arguments(button, {}) == ("title:1", 2, 0)

    def test_a_lone_setting_becomes_the_action_itself(self) -> None:
        assert _button_arguments(self.button(audio=2), {}) == ("audio:2", None, None)
        assert _button_arguments(self.button(subtitle=0), {}) == ("subtitle:off", None, None)
        assert _button_arguments(self.button(subtitle=3), {}) == ("subtitle:3", None, None)
        assert _button_arguments(self.button(audio=2, subtitle=1), {}) == ("audio:2", None, 1)

    def test_a_button_without_anything_has_no_action(self) -> None:
        assert _button_arguments(self.button(), {}) == (None, None, None)

    def test_stationary_directions_point_at_the_button_itself(self) -> None:
        button = self.button(neighbors=NeighborsPlan(down="other"))
        assert _navigation(button) == {"up": "b", "down": "other", "left": "b", "right": "b"}


class TestWrite:
    def run(self, prepared: Prepared, **kwargs: Any) -> Any:
        return BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out, **kwargs)

    def test_the_disc_is_built_as_the_plan_says(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        self.run(prepared)
        (disc,) = FakeDisc.instances
        assert (disc.first_play, disc.title_key) == ("menu:m1", "menu:m1")
        film, bonus = disc.titles
        assert film["fps"] == (24000, 1001) and film["chapters"] == [0.0, 600.0]
        assert film["audio"] == [("ac3", 2, "eng")] and bonus["audio"] == [("ac3", 2, "und")]
        assert film["end"] == bonus["end"] == "menu:m1"
        assert Path(film["clip"]).name == "title01.m2ts"

    def test_menus_and_buttons_are_translated(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        self.run(prepared)
        (disc,) = FakeDisc.instances
        main, chapters = disc.menus
        assert (main["id"], main["default"], main["fps"]) == ("m1", "btn-play", (24000, 1001))
        assert Path(main["background"]) == (prepared.assets / "menus/m1/background.png").resolve()
        play, scenes, extras = main["buttons"]
        assert (play.action, scenes.action, extras.action) == ("title:1", "menu:m2", "title:2")
        assert (play.x, play.y) == (160, 400)
        assert Path(play.selected).name == "button01_selected.png"
        assert Path(play.activated).name == "button01_activated.png"
        assert Path(play.normal).name == "button01_normal.png"
        assert play.nav == {
            "up": "btn-play",
            "down": "btn-scenes",
            "left": "btn-play",
            "right": "btn-play",
        }
        assert [b.action for b in chapters["buttons"]] == ["chapter:1:1", "chapter:1:2"]

    def test_the_folder_is_written_by_moving_the_clips_and_without_play_all(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        self.run(prepared)
        (disc,) = FakeDisc.instances
        assert disc.write_call is not None
        assert disc.write_call["move"] is True and disc.write_call["play_all"] is False
        assert disc.write_call["fast"] is False
        assert Path(disc.write_call["out_dir"]) == prepared.out
        assert disc.written_remembering  # the menus' subtitle choice, kept by the disc
        assert disc.written_keeping  # and the button chosen in a menu with music
        assert not FakeDisc.remembering and not FakeDisc.keeping  # bdmvkit left as it was

    def test_ats_of_every_clip_are_fixed_and_the_result_lists_them(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        assert ats_regressions(FakeDisc.template) > 100  # starting point: wrong ATS
        result = self.run(prepared)
        assert [clip.name for clip in result.clips] == [f"0000{n}.m2ts" for n in (1, 2, 3, 4)]
        assert all(ats_regressions(clip) == 0 for clip in result.clips)
        assert result.disc_dir == prepared.out and result.warnings == ()

    def test_the_work_folder_is_removed_unless_asked_otherwise(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        self.run(prepared)
        assert work_dirs(prepared.out) == []

    def test_a_read_only_work_folder_is_removed_too(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        monkeypatch: pytest.MonkeyPatch,
        read_only: Any,
    ) -> None:
        fix_ats = BdmvkitWriter._fix_ats

        def fix_then_mark(self: BdmvkitWriter, out_dir: Path, context: Any) -> list[Path]:
            clips = fix_ats(self, out_dir, context)
            for work in work_dirs(out_dir):  # like a folder of Documents on some Windows profiles
                (work / "ffmpeg2pass-0.log").write_text("journal")
                read_only.tree(work)
            return clips

        monkeypatch.setattr(BdmvkitWriter, "_fix_ats", fix_then_mark)
        result = self.run(prepared)
        assert work_dirs(prepared.out) == [] and result.warnings == ()

    def test_a_work_folder_that_stays_is_a_warning(
        self, fake_kit: SimpleNamespace, prepared: Prepared, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(path: Path) -> None:
            raise PermissionError(13, "fichier ouvert", str(path))

        monkeypatch.setattr(bdmvkit_writer, "remove_tree", refuse)
        result = self.run(prepared)
        (work,) = work_dirs(prepared.out)
        assert result.warnings == (
            f"Le dossier de travail « {work} » n'a pas pu être effacé : supprimez-le vous-même "
            "(il n'entre pas dans l'image ISO).",
        )

    def test_keep_work_dir_keeps_it(self, fake_kit: SimpleNamespace, prepared: Prepared) -> None:
        self.run(prepared, options=WriteOptions(keep_work_dir=True))
        assert len(work_dirs(prepared.out)) == 1

    def test_a_given_work_dir_is_used_and_never_deleted(
        self, fake_kit: SimpleNamespace, prepared: Prepared, tmp_path: Path
    ) -> None:
        mine = tmp_path / "mon-travail"
        mine.mkdir()
        (mine / "precieux.txt").write_text("à conserver")
        self.run(prepared, options=WriteOptions(work_dir=mine))
        assert (mine / "precieux.txt").exists()
        assert [call["out"].parent for call in fake_kit.encodes] == [mine, mine]

    def test_draft_mode_is_passed_on_and_flagged(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        result = self.run(prepared, options=WriteOptions(draft=True))
        assert all(option(call["command"], "-preset") == "ultrafast" for call in fake_kit.encodes)
        assert FakeDisc.instances[0].write_call["fast"] is True  # type: ignore[index]
        assert len(result.warnings) == 1 and "NON conforme" in result.warnings[0]

    @pytest.mark.parametrize("quality", [VideoQuality.HIGH, VideoQuality.FIT])
    def test_a_draft_stays_a_draft_whatever_the_encoding(
        self, fake_kit: SimpleNamespace, prepared: Prepared, quality: VideoQuality
    ) -> None:
        plan = dataclasses.replace(prepared.plan, video_quality=quality)
        BdmvkitWriter().write(plan, prepared.assets, prepared.out, options=WriteOptions(draft=True))
        for call in fake_kit.encodes:
            assert option(call["command"], "-crf") == "24" and "-b:v" not in call["command"]

    def test_progress_is_monotonic_and_ends_at_one(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        seen: list[tuple[str, float]] = []
        self.run(prepared, progress=lambda message, fraction: seen.append((message, fraction)))
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == 1.0
        messages = [message for message, _ in seen]
        assert messages[0] == "Analyse des sources"
        assert "Encodage du film 1/2 : Film" in messages
        assert "Encodage du film 2/2 : Bonus" in messages
        assert any("ATS" in message for message in messages)

    def test_each_film_gets_a_share_of_the_encoding_in_proportion_to_its_length(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        seen: list[tuple[str, float]] = []
        self.run(prepared, progress=lambda message, fraction: seen.append((message, fraction)))
        film = [f for m, f in seen if m == "Encodage du film 1/2 : Film"]
        bonus = [f for m, f in seen if m == "Encodage du film 2/2 : Bonus"]
        # 30 then 10 min over 80 % of the encoding: the movie up to 60 %, the bonus from 60 to 80 %
        assert film == pytest.approx([0.0, 0.3, 0.6])
        assert bonus == pytest.approx([0.6, 0.7, 0.8])

    def test_cancel_stops_before_writing_and_cleans_up(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        stop = {"asked": False}

        def progress(message: str, fraction: float) -> None:
            if message.startswith("Encodage du film 2"):
                stop["asked"] = True  # the user cancels during the 2nd movie

        with pytest.raises(OperationCancelled):
            self.run(prepared, progress=progress, cancel=lambda: stop["asked"])
        assert FakeDisc.instances[0].write_call is None  # the disc was not written
        assert work_dirs(prepared.out) == []

    def test_cancel_during_an_encode_removes_the_partial_clip(
        self, fake_kit: SimpleNamespace, prepared: Prepared, tmp_path: Path
    ) -> None:
        mine = tmp_path / "mon-travail"  # folder provided: it is not deleted, the clip is
        stop = {"asked": False}

        def progress(message: str, fraction: float) -> None:
            stop["asked"] = stop["asked"] or (message.startswith("Encodage") and fraction > 0)

        with pytest.raises(OperationCancelled):
            self.run(
                prepared,
                options=WriteOptions(work_dir=mine),
                progress=progress,
                cancel=lambda: stop["asked"],
            )
        assert len(fake_kit.encodes) == 1 and not fake_kit.encodes[0]["out"].exists()

    def test_an_ffmpeg_failure_names_the_film_and_cleans_up(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.ffmpeg_error = "ffmpeg s'est arrêté en erreur (code 1) : Invalid data"
        with pytest.raises(BackendError, match=r"Encodage de « Film » impossible — .*Invalid data"):
            self.run(prepared)
        assert not fake_kit.encodes[0]["out"].exists() and work_dirs(prepared.out) == []

    def test_a_bdmvkit_error_becomes_a_backend_error(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        FakeDisc.fail_on_write = True
        with pytest.raises(BackendError, match="bdmvkit : un flux est introuvable"):
            self.run(prepared)
        assert work_dirs(prepared.out) == []

    def test_a_cancel_that_stops_the_ffmpeg_of_bdmvkit_is_a_cancellation(
        self, fake_kit: SimpleNamespace, prepared: Prepared, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # bdstyler-cli: Ctrl+C reaches the ffmpeg of the library, whose error it then raises
        stop = {"asked": False}
        write = FakeDisc.write

        def interrupted(disc: FakeDisc, out_dir: str, **kwargs: Any) -> dict[str, int]:
            stop["asked"] = True
            return write(disc, out_dir, **kwargs)

        monkeypatch.setattr(FakeDisc, "write", interrupted)
        FakeDisc.fail_on_write = True
        with pytest.raises(OperationCancelled):
            self.run(prepared, cancel=lambda: stop["asked"])
        assert work_dirs(prepared.out) == []


#: The picture of a movie in the filter graph of the simulated kit: square pixels, then its fit.
FIT = f"{_SQUARE_PIXELS},fit=24000/1001"


class TestEncoding:
    """The ffmpeg command of each movie, from the analysis of its source."""

    def test_the_clip_command_carries_the_bluray_settings(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        film = fake_kit.encodes[0]["command"]
        assert film[:8] == ["/fake/ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-i",
                            str(prepared.plan.titles[0].source)]  # fmt: skip
        assert option(film, "-preset") == "medium" and option(film, "-maxrate") == "40000000"
        assert option(film, "-crf") == "19"  # the standard encoding: constant quality
        assert option(film, "-keys") == "600"  # chapter at 10 min → keyframe; 0 s excluded
        assert option(film, "-t") == "1800.000" and fake_kit.encodes[0]["duration_s"] == 1800.0
        assert film[film.index("-streamid") :][:4] == ["-streamid", "0:4113", "-streamid", "1:4352"]
        assert film[-7:-1] == ["-f", "mpegts", "-mpegts_m2ts_mode", "1",
                               "-mpegts_pmt_start_pid", "256"]  # fmt: skip
        assert Path(film[-1]).name == "title01.m2ts"

    def test_the_picture_gets_square_pixels_before_it_is_fitted(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        """A copy of a DVD has pixels that are not square: bdmvkit's fit counts the pixels, then
        calls them square, and a 16:9 picture of 720 × 576 filled 1350 × 1080 of the frame."""
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        for call in fake_kit.encodes:
            graph = option(call["command"], "-filter_complex").split(";")[0]
            assert graph == f"[0:0]{_SQUARE_PIXELS},fit=24000/1001[v]" == f"[0:0]{FIT}[v]"
        # by the display aspect, in the frame of the disc, in one step; nothing on square pixels
        assert _SQUARE_PIXELS == (
            "scale=w='if(eq(sar,1),iw,min(1920,max(2,2*round(1080*dar/2))))'"
            ":h='if(eq(sar,1),ih,min(1080,max(2,2*round(1920/dar/2))))',setsar=1"
        )

    def test_high_quality_lowers_the_crf_and_nothing_else(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        plan = dataclasses.replace(prepared.plan, video_quality=VideoQuality.HIGH)
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        for call in fake_kit.encodes:
            command = call["command"]
            assert option(command, "-crf") == "17" and option(command, "-preset") == "medium"
            assert option(command, "-maxrate") == "40000000" and "-b:v" not in command

    def test_audio_tracks_designate_their_source_stream(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        film, bonus = (call["command"] for call in fake_kit.encodes)
        # the movie designates stream 2; the bonus designates nothing → first audio stream (index 1)
        assert option(film, "-filter_complex") == f"[0:0]{FIT}[v];[0:2]apad[a0]"
        assert option(bonus, "-filter_complex") == f"[0:0]{FIT}[v];[0:1]apad[a0]"
        assert film[film.index("-map") :][:4] == ["-map", "[v]", "-map", "[a0]"]
        assert (option(film, "-c:a:0"), option(film, "-ac:a:0")) == ("ac3", "2")

    def test_a_copied_track_is_mapped_without_a_filter(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        film, bonus = prepared.plan.titles
        copied = dataclasses.replace(film.audio[0], copy=True)
        plan = dataclasses.replace(
            prepared.plan, titles=(dataclasses.replace(film, audio=(copied,)), bonus)
        )
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        command = fake_kit.encodes[0]["command"]
        assert option(command, "-filter_complex") == f"[0:0]{FIT}[v]"
        assert command[command.index("-map") :][:4] == ["-map", "[v]", "-map", "0:2"]
        assert option(command, "-c:a:0") == "copy"
        assert FakeDisc.instances[0].titles[0]["audio"] == [("ac3", 2, "eng")]  # codec of the disc

    def test_a_file_without_sound_gets_silence(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["bonus.mkv"] = media(Path("bonus.mkv"), seconds=20.0, audio=())
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        bonus = fake_kit.encodes[1]["command"]
        assert bonus[7:12] == [
            str(prepared.plan.titles[1].source), "-f", "lavfi", "-i",
            "anullsrc=channel_layout=stereo:sample_rate=48000",
        ]  # fmt: skip
        assert option(bonus, "-filter_complex") == f"[0:0]{FIT}[v]"
        assert bonus[bonus.index("-map") :][:4] == ["-map", "[v]", "-map", "1:a:0"]

    def test_the_picture_length_ends_the_clip(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        # sound longer than the picture: the duration of the video stream wins over the file's
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=1801.0, video_seconds=1799.5)
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert option(fake_kit.encodes[0]["command"], "-t") == "1799.500"

    def test_the_video_stream_is_designated_by_its_index(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), video=1, audio=(0, 2))
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        command = fake_kit.encodes[0]["command"]
        assert option(command, "-filter_complex").startswith(f"[0:1]{FIT}[v]")

    def test_an_audio_stream_that_is_not_audio_is_reported_before_writing(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), audio=(1,))
        with pytest.raises(BackendError, match="le flux 2 n'est pas une piste audio"):
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert not prepared.out.exists() and fake_kit.encodes == []

    def test_a_source_without_video_is_reported(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["bonus.mkv"] = media(Path("bonus.mkv"), video=None)
        with pytest.raises(BackendError, match=r"« Bonus » : bonus\.mkv ne contient aucune piste"):
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert not prepared.out.exists()

    def test_a_source_of_unknown_length_is_reported(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["bonus.mkv"] = media(Path("bonus.mkv"), seconds=0.0)
        with pytest.raises(BackendError, match=r"durée de bonus\.mkv inconnue"):
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)

    def test_a_chapter_past_the_end_of_the_picture_is_reported_before_writing(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        # the sound goes on, but the picture stops right at the chapter of 10 min: too late
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=600.5, video_seconds=600.0)
        with pytest.raises(BackendError) as caught:
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert str(caught.value) == (
            "« Film » : le chapitre à 00:10:00.000 est au-delà de la fin de la vidéo de film.mkv "
            "(00:10:00.000). Analysez à nouveau le titre, puis corrigez ses chapitres."
        )
        assert not prepared.out.exists() and fake_kit.encodes == []

    def test_the_first_late_chapter_is_named_and_nothing_is_encoded(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        # the bonus was shortened since its analysis; the movie, analyzed first, is fine
        fake_kit.media["bonus.mkv"] = media(Path("bonus.mkv"), seconds=3725.25)
        film, bonus = prepared.plan.titles
        late = dataclasses.replace(bonus, chapters=(0.0, 1800.0, 3725.5, 3726.0))
        plan = dataclasses.replace(prepared.plan, titles=(film, late))
        with pytest.raises(
            BackendError, match=r"à 01:02:05\.500 .* de bonus\.mkv \(01:02:05\.250\)"
        ):
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert not prepared.out.exists() and fake_kit.encodes == []

    def test_a_chapter_just_before_the_end_is_kept(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=600.001)
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert option(fake_kit.encodes[0]["command"], "-keys") == "600"

    def test_copying_from_a_file_without_sound_is_refused(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        film, bonus = prepared.plan.titles
        copied = dataclasses.replace(bonus.audio[0], copy=True)
        plan = dataclasses.replace(
            prepared.plan, titles=(film, dataclasses.replace(bonus, audio=(copied,)))
        )
        fake_kit.media["bonus.mkv"] = media(Path("bonus.mkv"), audio=())
        with pytest.raises(BackendError, match="aucune piste audio à copier"):
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)

    def test_each_source_is_analysed_once(
        self, fake_kit: SimpleNamespace, prepared: Prepared, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film, _ = prepared.plan.titles
        twice = dataclasses.replace(film, number=2)  # the same file for two movies
        plan = dataclasses.replace(prepared.plan, titles=(film, twice))
        probed: list[Path] = []
        monkeypatch.setattr(
            BdmvkitWriter,
            "_probe",
            lambda self, source: probed.append(source) or media(source),
        )
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert probed == [film.source]


class TestSubtitles:
    """Subtitle tracks: .sup streams produced (images folder) and PGS of the source."""

    def plan_with_subtitles(self, prepared: Prepared, *, pgs_stream: int = 5) -> DiscPlan:
        film, bonus = prepared.plan.titles
        asset = "subtitles/t01_s01.sup"
        (prepared.assets / asset).parent.mkdir(parents=True, exist_ok=True)
        (prepared.assets / asset).write_bytes(b"PG")
        subtitles = (
            SubtitlePlan(source=SubtitleSource.FILE, language="fre", asset=asset),
            SubtitlePlan(source=SubtitleSource.PGS, language="eng", stream_index=pgs_stream),
        )
        film = dataclasses.replace(film, subtitles=subtitles, default_subtitle=2)
        return dataclasses.replace(prepared.plan, titles=(film, bonus))

    def test_the_clip_muxes_both_kinds_with_their_pids(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), pgs=(5,))
        BdmvkitWriter().write(self.plan_with_subtitles(prepared), prepared.assets, prepared.out)
        film = fake_kit.encodes[0]["command"]
        sup = (prepared.assets / "subtitles/t01_s01.sup").resolve()
        assert film[film.index("-i", 7) :][:2] == ["-i", str(sup)]  # 2nd input: the produced stream
        work = fake_kit.encodes[0]["out"].parent
        assert film[film.index("-i", 9) :][:2] == ["-i", str(work / "title01-pgs5.sup")]
        maps = [film[k + 1] for k, arg in enumerate(film) if arg == "-map"]
        assert maps == ["[v]", "[a0]", "1:s:0", "2:s:0"]  # never the stream of the video itself
        assert option(film, "-c:s") == "copy"
        streamids = [film[k + 1] for k, arg in enumerate(film) if arg == "-streamid"]
        assert streamids == ["0:4113", "1:4352", "2:4608", "3:4609"]  # PG: 0x1200, 0x1201
        bonus = fake_kit.encodes[1]["command"]
        assert "-c:s" not in bonus  # no subtitles: command unchanged

    def test_a_pgs_track_of_the_source_is_extracted_then_written_again(
        self, fake_kit: SimpleNamespace, prepared: Prepared, tmp_path: Path
    ) -> None:
        """Copied straight from a Matroska file, it reached the disc a whole display set per PES
        packet and without DTS: a Panasonic DP-UB150 showed nothing of it (C11).
        """
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), pgs=(5,))
        work = tmp_path / "travail"
        seen: list[str] = []
        BdmvkitWriter().write(
            self.plan_with_subtitles(prepared),
            prepared.assets,
            prepared.out,
            options=WriteOptions(work_dir=work),
            progress=lambda message, fraction: seen.append(message),
        )
        film = prepared.plan.titles[0]
        (extraction,) = fake_kit.extractions  # the bonus has no such track: nothing to extract
        assert extraction[6:] == [
            "-i", str(film.source),
            "-map", "0:0", "-map", "0:2", "-c", "copy", "-f", "null", "-",  # the clip's times
            "-map", "0:5", "-c:s", "copy", "-avoid_negative_ts", "disabled", "-f", "sup",
            str(work / "title01-pgs5-source.sup"),
        ]  # fmt: skip
        assert not (work / "title01-pgs5-source.sup").exists()
        written = (work / "title01-pgs5.sup").read_bytes()
        found, offset = [], 0
        while offset < len(written):
            pts, dts, kind, size = struct.unpack_from(">IIBH", written, offset + 2)
            found.append((kind, pts, dts))
            offset += 13 + size
        assert found == [
            (0x16, 0, 0), (0x17, 1, 1), (0x80, 2, 2),  # the opening that the track lacked
            (0x16, 180_000, 179_910), (0x17, 180_000, 179_911), (0x80, 179_912, 179_912),
        ]  # fmt: skip
        assert seen.index("Préparation des sous-titres PGS du film 1/2 : Film") < seen.index(
            "Encodage du film 1/2 : Film"
        )

    def test_two_pgs_tracks_of_a_source_are_extracted_in_one_read(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), pgs=(5, 6))
        film, bonus = self.plan_with_subtitles(prepared).titles
        german = SubtitlePlan(source=SubtitleSource.PGS, language="ger", stream_index=6)
        film = dataclasses.replace(film, subtitles=(film.subtitles[1], german, film.subtitles[0]))
        plan = dataclasses.replace(prepared.plan, titles=(film, bonus))
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        (extraction,) = fake_kit.extractions
        assert [extraction[k + 1] for k, arg in enumerate(extraction) if arg == "-map"] == [
            "0:0",
            "0:2",
            "0:5",
            "0:6",
        ]
        command = fake_kit.encodes[0]["command"]
        inputs = [Path(command[k + 1]).name for k, arg in enumerate(command) if arg == "-i"]
        assert inputs == ["film.mkv", "title01-pgs5.sup", "title01-pgs6.sup", "t01_s01.sup"]
        maps = [command[k + 1] for k, arg in enumerate(command) if arg == "-map"]
        assert maps == ["[v]", "[a0]", "1:s:0", "2:s:0", "3:s:0"]

    def test_pgs_tracks_that_ffmpeg_cannot_extract_stop_the_writing(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), pgs=(5,))
        fake_kit.extraction_error = "ffmpeg s'est arrêté en erreur (code 1) : Invalid data"
        with pytest.raises(
            BackendError,
            match=r"« Film » : les sous-titres PGS de film\.mkv n'ont pas pu être extraits "
            r"\(.*Invalid data\)",
        ):
            BdmvkitWriter().write(self.plan_with_subtitles(prepared), prepared.assets, prepared.out)
        assert fake_kit.encodes == [] and work_dirs(prepared.out) == []

    def test_a_pgs_track_that_cannot_be_read_stops_the_writing(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), pgs=(5,))
        fake_kit.extracted = b"RIFF" + bytes(20)
        with pytest.raises(
            BackendError,
            match=r"« Film » : la piste de sous-titres PGS \(flux 5\) de film\.mkv est illisible "
            r"\(Ce n'est pas un flux PGS\.\)",
        ):
            BdmvkitWriter().write(self.plan_with_subtitles(prepared), prepared.assets, prepared.out)
        assert fake_kit.encodes == [] and work_dirs(prepared.out) == []

    def test_the_disc_declares_languages_and_the_default_track(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), pgs=(5,))
        BdmvkitWriter().write(self.plan_with_subtitles(prepared), prepared.assets, prepared.out)
        film, bonus = FakeDisc.instances[0].titles
        assert (film["subtitles"], film["default_subtitle"]) == (["fre", "eng"], 2)
        assert (bonus["subtitles"], bonus["default_subtitle"]) == ([], None)

    def test_a_missing_subtitle_stream_is_a_preflight_error(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        plan = self.plan_with_subtitles(prepared)
        (prepared.assets / "subtitles/t01_s01.sup").unlink()
        with pytest.raises(BackendError, match=r"sous-titres manquants : subtitles/t01_s01\.sup"):
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert not prepared.out.exists()

    def test_a_pgs_stream_that_vanished_from_the_source(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), pgs=(6,))
        with pytest.raises(BackendError, match="le flux 5 n'est pas une piste de sous-titres PGS"):
            BdmvkitWriter().write(self.plan_with_subtitles(prepared), prepared.assets, prepared.out)
        assert not prepared.out.exists()


class TestSameCommandAsBdmvkit:
    """Our encoding command = the one of ``bdmvkit.encode.encode_clip`` (pinned version).

    ``encode_clip`` is really run, with ``subprocess.run`` simulated: we get the command it would
    have passed to ffmpeg. Accepted (intended) differences: the streams designated by their
    absolute index rather than by their rank, the filter that gives square pixels to a picture
    that has others, before bdmvkit's fit, and the name of service given to the clip, which keeps
    the title of the file out of it. A failure here after an update of ``bdmvkit`` means that its
    encoding settings changed: to be reviewed before accepting the version.
    """

    FILE_AUDIO: ClassVar[tuple[int, ...]] = (1, 2)  # the file: video 0, audio 1 and 2

    def bdmvkit_command(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tracks: list[Any],
        *,
        sound: bool,
        draft: bool,
        sups: tuple[str, ...] = (),
        bitrate: int | None = None,
    ) -> list[str]:
        encode = pytest.importorskip("bdmvkit.encode")
        captured: list[list[str]] = []

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            if command[0] == "ffprobe" and "stream=duration" in command:
                return subprocess.CompletedProcess(command, 0, "59.500000\n", "")
            if command[0] == "ffprobe":  # "does this file have audio stream n?"
                return subprocess.CompletedProcess(command, 0, "1\n" if sound else "", "")
            captured.append(command)
            return subprocess.CompletedProcess(command, 0, "", "")

        monkeypatch.setattr(encode.subprocess, "run", run)
        monkeypatch.setattr(encode.shutil, "which", lambda name, *a, **k: name)
        encode.encode_clip(
            "film.mkv", "out.m2ts", fps=(24000, 1001), chapters=[0.0, 600.0], audio=tracks,
            fast=draft, sups=list(sups), bitrate=bitrate,
        )  # fmt: skip
        (command,) = captured
        return command

    def our_command(
        self,
        tracks: tuple[_ClipTrack, ...],
        *,
        draft: bool,
        subtitles: tuple[_ClipSubtitle, ...] = (),
        video_bps: int | None = None,
        high: bool = False,
    ) -> list[str]:
        return real_clip_command(
            tracks, draft=draft, subtitles=subtitles, video_bps=video_bps, high=high
        )

    @staticmethod
    def by_index(command: list[str]) -> list[str]:
        """bdmvkit command, stream ranks replaced by the absolute indexes of the file, the
        picture given square pixels before bdmvkit's fit, and the clip given a name of service
        before its length."""
        text = "\x00".join(command).replace("[0:v:0]", f"[0:0]{_SQUARE_PIXELS},")
        for rank, index in enumerate(TestSameCommandAsBdmvkit.FILE_AUDIO):
            text = text.replace(f"[0:a:{rank}]", f"[0:{index}]").replace(
                f"\x000:a:{rank}\x00", f"\x000:{index}\x00"
            )
        ours = text.split("\x00")
        at = ours.index("-t")
        return [*ours[:at], "-metadata", "service_name=BDStyler", *ours[at:]]

    @pytest.mark.parametrize("draft", [False, True])
    def test_encoded_and_copied_tracks(self, monkeypatch: pytest.MonkeyPatch, draft: bool) -> None:
        encode = pytest.importorskip("bdmvkit.encode")
        theirs = self.bdmvkit_command(
            monkeypatch,
            [encode.AudioTrack(None, "ac3", 6, 1), encode.AudioTrack(None, "copy", 2, 0)],
            sound=True,
            draft=draft,
        )
        ours = self.our_command((_ClipTrack(2, "ac3", 6), _ClipTrack(1, "copy", 2)), draft=draft)
        assert ours == self.by_index(theirs)

    @pytest.mark.parametrize("draft", [False, True])
    def test_encoded_tracks_at_the_bit_rate_of_the_plan(
        self, monkeypatch: pytest.MonkeyPatch, draft: bool
    ) -> None:
        """``AudioTrack.bitrate`` of ``encode_clip`` is the ``bit_rate`` of the plan's track."""
        encode = pytest.importorskip("bdmvkit.encode")
        theirs = self.bdmvkit_command(
            monkeypatch,
            [
                encode.AudioTrack(None, "ac3", 6, 1, 384_000),
                encode.AudioTrack(None, "ac3", 2, 0, 640_000),
                encode.AudioTrack(None, "ac3", 2, 0),
            ],
            sound=True,
            draft=draft,
        )
        tracks = (
            _ClipTrack(2, "ac3", 6, 384_000),
            _ClipTrack(1, "ac3", 2, 640_000),
            _ClipTrack(1, "ac3", 2),
        )
        assert self.our_command(tracks, draft=draft) == self.by_index(theirs)

    def test_silence_for_a_file_without_sound(self, monkeypatch: pytest.MonkeyPatch) -> None:
        encode = pytest.importorskip("bdmvkit.encode")
        theirs = self.bdmvkit_command(
            monkeypatch,
            [encode.AudioTrack(None, "ac3", 2, 0), encode.AudioTrack(None, "lpcm", 2, 1)],
            sound=False,
            draft=False,
        )
        ours = self.our_command(
            (_ClipTrack(None, "ac3", 2), _ClipTrack(None, "lpcm", 2)), draft=False
        )
        # the one difference: our LPCM arguments never ask for a number of channels (ffmpeg takes
        # the source's: bdmvkit's ``-ac:a:1 2`` would drop a channel of quad, 6.0 and 6.1)
        expected = self.by_index(theirs)
        at = expected.index("-ac:a:1")
        assert ours == [*expected[:at], *expected[at + 2 :]]

    def test_subtitle_streams(self, monkeypatch: pytest.MonkeyPatch) -> None:
        encode = pytest.importorskip("bdmvkit.encode")
        sups = ("fre.sup", "eng.sup")
        theirs = self.bdmvkit_command(
            monkeypatch,
            [encode.AudioTrack(None, "ac3", 2, 0)],
            sound=False,  # silence: the "silence" input goes before the subtitles
            draft=False,
            sups=sups,
        )
        ours = self.our_command(
            (_ClipTrack(None, "ac3", 2),),
            draft=False,
            subtitles=tuple(_ClipSubtitle(sup=Path(name)) for name in sups),
        )
        assert ours == self.by_index(theirs)

    def test_fitted_to_the_disc(self, monkeypatch: pytest.MonkeyPatch) -> None:
        encode = pytest.importorskip("bdmvkit.encode")
        track = [encode.AudioTrack(None, "ac3", 2, 0)]
        theirs = self.bdmvkit_command(
            monkeypatch, track, sound=True, draft=False, bitrate=17_800_000
        )
        ours = self.our_command((_ClipTrack(1, "ac3", 2),), draft=False, video_bps=17_800_000)
        assert ours == self.by_index(theirs)

    def test_high_quality_differs_by_its_crf_alone(self, monkeypatch: pytest.MonkeyPatch) -> None:
        encode = pytest.importorskip("bdmvkit.encode")
        track = [encode.AudioTrack(None, "ac3", 2, 0)]
        theirs = self.by_index(self.bdmvkit_command(monkeypatch, track, sound=True, draft=False))
        crf = theirs.index("-crf")
        assert theirs[crf + 1] == "19"
        ours = self.our_command((_ClipTrack(1, "ac3", 2),), draft=False, high=True)
        assert ours == [*theirs[: crf + 1], "17", *theirs[crf + 2 :]]

    @pytest.mark.parametrize("high", [False, True])
    def test_a_draft_ignores_the_encoding_asked(
        self, monkeypatch: pytest.MonkeyPatch, high: bool
    ) -> None:
        encode = pytest.importorskip("bdmvkit.encode")
        track = [encode.AudioTrack(None, "ac3", 2, 0)]
        theirs = self.bdmvkit_command(monkeypatch, track, sound=True, draft=True)
        ours = self.our_command(
            (_ClipTrack(1, "ac3", 2),),
            draft=True,
            video_bps=None if high else 17_800_000,
            high=high,
        )
        assert ours == self.by_index(theirs)


class TestFitToDisc:
    """ "Fit to disc": the average rates of ``bdmvkit.plan``, room kept for the rest of the plan."""

    @staticmethod
    def fitted(plan: DiscPlan, *durations: float, disc: DiscType = DiscType.BD25) -> DiscPlan:
        """``plan`` fitted to ``disc``, its movies that long, each with a stereo AC-3 track."""
        titles = tuple(
            dataclasses.replace(title, duration_s=seconds, audio=(AudioPlan(),), subtitles=())
            for title, seconds in zip(plan.titles, durations, strict=True)
        )
        return dataclasses.replace(
            plan, titles=titles, disc_type=disc, video_quality=VideoQuality.FIT
        )

    def test_the_numbers_are_those_of_bdmvkit_plan(self) -> None:
        planner = pytest.importorskip("bdmvkit.plan")
        capacity = {
            disc.value: size
            for disc, size in bdmvkit_writer._DISC_BYTES.items()
            if not disc.avchd  # bdmvkit plans no DVD
        }
        assert capacity == planner.CAPACITY
        assert bdmvkit_writer._RESERVE == planner.RESERVE
        assert bdmvkit_writer._MAX_TS_BPS == planner.MAX_TS_BPS
        assert bdmvkit_writer._MUX_OVERHEAD == planner.MUX_OVERHEAD

    @pytest.mark.parametrize("disc", [DiscType.BD25, DiscType.BD50])  # bdmvkit plans no DVD
    @pytest.mark.parametrize(
        "durations",
        [(5400.0, 1800.0), (600.0, 300.0), (30_000.0, 9_000.0)],
        ids=["two hours", "short: the peak rate", "eleven hours: below the floor"],
    )
    def test_the_rates_are_those_of_bdmvkit_plan(
        self, prepared: Prepared, disc: DiscType, durations: tuple[float, float]
    ) -> None:
        """The room for the menus and the files that ``plan_disc`` leaves to its reserve is taken
        off the disc beforehand: given to ``plan_disc`` as more reserve, the rates are its own.
        """
        planner = pytest.importorskip("bdmvkit.plan")
        plan = self.fitted(prepared.plan, *durations, disc=disc)
        ours = BdmvkitWriter().video_rates(plan)
        reserve = planner.RESERVE + bdmvkit_writer._fixed_bytes(plan) / planner.CAPACITY[disc]
        sessions = [
            {"title": title.name, "start": 0.0, "end": title.duration_s} for title in plan.titles
        ]
        theirs = planner.plan_disc(sessions, disc=disc.value, audio_bps=192_000, reserve=reserve)
        assert ours is not None
        assert ours == pytest.approx([title["video_bps"] for title in theirs["titles"]], abs=2)

    def test_a_movie_leaves_room_for_its_sound_in_the_stream(self, prepared: Prepared) -> None:
        plan = self.fitted(prepared.plan, 600.0, 300.0)  # short: the peak rate
        film, bonus = plan.titles
        loud = (AudioPlan(codec="lpcm"),) * 3  # 3 × 1.536 Mbit/s
        subtitles = (SubtitlePlan(source=SubtitleSource.PGS, stream_index=4),) * 4  # 4 × 256 kbit/s
        plan = dataclasses.replace(
            plan, titles=(dataclasses.replace(film, audio=loud, subtitles=subtitles), bonus)
        )
        stream = int(48_000_000 / 1.08 - 3 * 1_536_000 - 4 * 256_000)
        assert BdmvkitWriter().video_rates(plan) == (stream, 40_000_000)

    @pytest.mark.parametrize("disc", list(DiscType))
    def test_the_fitted_disc_fills_its_disc_and_no_more(
        self, prepared: Prepared, disc: DiscType
    ) -> None:
        plan = self.fitted(prepared.plan, 7200.0, 3600.0, disc=disc)
        rates = BdmvkitWriter().video_rates(plan)
        peak = 16_000_000 if disc.avchd else 40_000_000
        assert rates is not None and max(rates) < peak  # nothing held back by the peak
        bound = BdmvkitWriter().size_bound(plan)
        usable = int(bdmvkit_writer._DISC_BYTES[disc] * (1 - bdmvkit_writer._RESERVE))
        assert bound is not None and usable * 0.9999 <= bound <= usable
        room = {
            DiscType.BD25: BD25_BYTES,
            DiscType.BD50: BD50_BYTES,
            DiscType.DVD5: DVD5_BYTES,
            DiscType.DVD9: DVD9_BYTES,
        }
        assert bound < room[disc]

    def test_no_rate_at_constant_quality_or_while_a_length_is_unknown(
        self, prepared: Prepared
    ) -> None:
        writer = BdmvkitWriter()
        known = self.fitted(prepared.plan, 3600.0, 600.0)
        assert writer.video_rates(known) is not None
        standard = dataclasses.replace(known, video_quality=VideoQuality.STANDARD)
        high = dataclasses.replace(known, video_quality=VideoQuality.HIGH)
        assert writer.video_rates(standard) is None and writer.video_rates(high) is None
        assert writer.size_bound(high) == writer.size_bound(standard)  # at the peak rate
        never_analyzed = dataclasses.replace(prepared.plan, video_quality=VideoQuality.FIT)
        assert writer.video_rates(never_analyzed) is None
        assert writer.size_bound(never_analyzed) is None
        assert writer.unsupported(never_analyzed) == []  # the writing measures the lengths

    def test_no_room_left_for_the_picture_is_refused(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        plan = self.fitted(prepared.plan, 1_000_000.0, 600.0)  # the sound alone fills a BD-25
        writer = BdmvkitWriter()
        assert writer.video_rates(plan) is None
        assert writer.unsupported(plan) == [
            "le son, les sous-titres et les menus remplissent déjà un BD-25 : il ne reste rien "
            "pour la vidéo ajustée au disque"
        ]
        with pytest.raises(UnsupportedPlanError):
            writer.write(plan, prepared.assets, prepared.out)
        assert fake_kit.encodes == [] and not prepared.out.exists()
        assert writer.unsupported(dataclasses.replace(plan, disc_type=DiscType.BD50)) == []

    def test_the_lengths_measured_can_leave_no_room(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=1_000_000.0)
        plan = dataclasses.replace(prepared.plan, video_quality=VideoQuality.FIT)  # not analyzed
        with pytest.raises(UnsupportedPlanError, match="il ne reste rien"):
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert fake_kit.encodes == [] and not prepared.out.exists()

    def test_each_movie_is_encoded_at_the_rate_of_the_lengths_measured(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=9000.0)
        plan = dataclasses.replace(prepared.plan, video_quality=VideoQuality.FIT)  # not analyzed
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        expected = bdmvkit_writer._fit_rates(plan, [9000.0, 600.0])  # the bonus: 10 minutes
        assert expected is not None and max(expected) < 40_000_000
        commands = [call["command"] for call in fake_kit.encodes]
        assert [option(command, "-b:v") for command in commands] == [str(r) for r in expected]
        assert all("-crf" not in command for command in commands)


class TestPreflight:
    def test_missing_source(self, fake_kit: SimpleNamespace, prepared: Prepared) -> None:
        prepared.plan.titles[1].source.unlink()
        with pytest.raises(BackendError, match="source introuvable"):
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert FakeDisc.instances == [] and not prepared.out.exists()

    def test_missing_image(self, fake_kit: SimpleNamespace, prepared: Prepared) -> None:
        (prepared.assets / prepared.plan.menus[1].buttons[0].images.selected).unlink()
        with pytest.raises(
            BackendError, match=r"image manquante : menus/m2/button01_selected\.png"
        ):
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert FakeDisc.instances == []

    def test_output_folder_must_be_empty(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        prepared.out.mkdir()
        (prepared.out / "deja-la.txt").write_text("x")
        with pytest.raises(BackendError, match="doit être vide ou absent"):
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert (prepared.out / "deja-la.txt").exists() and FakeDisc.instances == []

    def test_an_existing_empty_folder_is_fine(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        prepared.out.mkdir()
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        assert (prepared.out / "BDMV" / "index.bdmv").exists()

    def test_output_that_is_a_file_is_refused(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        prepared.out.write_text("je suis un fichier")
        with pytest.raises(BackendError, match="doit être vide ou absent"):
            BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)


class TestProbe:
    def test_analysis_failures_become_backend_errors(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def fail(path: Path, **kwargs: Any) -> MediaInfo:
            raise ProbeError("ffprobe n'a pas pu lire « film.mkv » : Invalid data")

        monkeypatch.setattr(bdmvkit_writer, "probe_media", fail)
        with pytest.raises(BackendError, match="Invalid data"):
            BdmvkitWriter()._probe(Path("film.mkv"))

    def test_a_missing_ffprobe_stays_a_missing_requirement(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def missing(path: Path, **kwargs: Any) -> MediaInfo:
            raise BackendUnavailableError("« ffprobe » est introuvable")

        monkeypatch.setattr(bdmvkit_writer, "probe_media", missing)
        with pytest.raises(BackendUnavailableError):
            BdmvkitWriter()._probe(Path("film.mkv"))

    def test_a_music_that_is_not_a_sound_becomes_a_backend_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refused(path: Path, **kwargs: Any) -> MediaInfo:
            raise ProbeError("ffprobe n'a pas pu lire « music1.m4a » : Format not on whitelist")

        monkeypatch.setattr(bdmvkit_writer, "probe_sound", refused)
        with pytest.raises(BackendError, match="whitelist"):
            BdmvkitWriter()._probe_sound(Path("music1.m4a"))


# --------------------------------------------------------------------------- #
# Copy of the video as it is
# --------------------------------------------------------------------------- #
class TestVideoCopy:
    """A video copied as it is: made first, examined, then put on the disc or encoded after all."""

    @pytest.fixture
    def copying(
        self, fake_kit: SimpleNamespace, prepared: Prepared, avc: SimpleNamespace, tmp_path: Path
    ) -> DiscPlan:
        """The plan, its movie (4 s long, chapters at 0 and 2.1 s) to be copied."""
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=4.0)
        fake_kit.copied_video = copied_video(avc, tmp_path)
        film, bonus = prepared.plan.titles
        film = dataclasses.replace(film, copy_video=True, chapters=(0.0, 2.1))
        return dataclasses.replace(prepared.plan, titles=(film, bonus))

    @staticmethod
    def write(plan: DiscPlan, prepared: Prepared, **kwargs: Any) -> Any:
        return BdmvkitWriter().write(plan, prepared.assets, prepared.out, **kwargs)

    def test_the_command_of_a_copy(self, fake_kit: SimpleNamespace, copying: DiscPlan) -> None:
        encode, formats = sys.modules["bdmvkit.encode"], sys.modules["bdmvkit.formats"]
        job = _ClipJob(
            title=copying.titles[0],
            video_stream=0,
            tracks=(_ClipTrack(2, "ac3", 2), _ClipTrack(1, "copy", 6)),
            duration_s=4.0,
            subtitles=(_ClipSubtitle(sup=Path("piste.sup")),),
            copy=True,
        )
        command = _clip_command(
            encode, formats, "ffmpeg", job, Path("title01.m2ts"), fps=(24000, 1001), draft=False
        )
        assert option(command, "-filter_complex") == "[0:2]apad[a0]"  # the sound alone
        assert command[command.index("-map") :][:8] == [
            "-map", "0:0", "-map", "[a0]", "-map", "0:1", "-map", "1:s:0",
        ]  # fmt: skip
        assert option(command, "-c:v") == "copy" and option(command, "-c:a:1") == "copy"
        assert not {"-crf", "-b:v", "-keys", "-preset", "-bsf:v"} & set(command)  # not touched
        assert option(command, "-t") == "4.000"
        assert command[command.index("-streamid") :][:2] == ["-streamid", "0:4113"]

    def test_a_copy_without_sound_to_encode_has_no_filter(
        self, fake_kit: SimpleNamespace, copying: DiscPlan
    ) -> None:
        encode, formats = sys.modules["bdmvkit.encode"], sys.modules["bdmvkit.formats"]
        job = _ClipJob(
            title=copying.titles[0],
            video_stream=0,
            tracks=(_ClipTrack(1, "copy", 6),),
            duration_s=4.0,
            copy=True,
        )
        command = _clip_command(
            encode, formats, "ffmpeg", job, Path("title01.m2ts"), fps=(24000, 1001), draft=False
        )
        assert "-filter_complex" not in command
        assert command[command.index("-map") :][:4] == ["-map", "0:0", "-map", "0:1"]

    def test_a_copy_that_passes_goes_onto_the_disc_its_chapters_on_key_pictures(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        result = self.write(copying, prepared)
        copy, bonus = (call["command"] for call in fake_kit.encodes)
        assert option(copy, "-c:v") == "copy" and option(bonus, "-c:v") == "x264"
        assert "-bsf:v" not in copy  # nothing is asked of ffmpeg that a copy never was
        film, _ = FakeDisc.instances[0].titles
        assert Path(film["clip"]).name == "title01.m2ts"
        assert film["chapters"] == [0.0, 2.002]  # the IDR picture of the third second
        assert result.warnings == (
            "« Film » : vidéo copiée sans ré-encodage ; ses chapitres ont été déplacés de "
            "0.098 s au plus, sur ses images clés.",
        )

    def test_chapters_already_on_idr_pictures_are_not_mentioned(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        film, bonus = copying.titles
        plan = dataclasses.replace(
            copying, titles=(dataclasses.replace(film, chapters=(0.0, 3.003)), bonus)
        )
        assert self.write(plan, prepared).warnings == ()
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0, 3.003]

    @pytest.mark.parametrize(
        ("options", "reason"),
        [
            ({"slices": 1}, "96 images en moins de 4 tranches"),
            ({"idr": False}, "ne commence pas par une image IDR"),
        ],
    )
    def test_a_copy_refused_by_its_examination_is_encoded(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
        options: dict[str, Any],
        reason: str,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path, **options)
        result = self.write(copying, prepared)
        copy, film, bonus = (call["command"] for call in fake_kit.encodes)
        assert option(copy, "-c:v") == "copy"
        assert option(film, "-c:v") == option(bonus, "-c:v") == "x264"
        assert option(film, "-keys") == "2.1"  # the chapter becomes a key frame, as encoded
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0, 2.1]
        assert Path(film[-1]).name == "title01.m2ts" and Path(film[-1]).is_file() is False
        assert result.warnings[0].startswith(
            f"« Film » : copie de la vidéo refusée après examen ({reason}"
        )
        assert result.warnings[0].endswith(") ; elle a été ré-encodée.")

    def test_two_chapters_on_the_same_key_picture_refuse_the_copy(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        film, bonus = copying.titles
        plan = dataclasses.replace(
            copying, titles=(dataclasses.replace(film, chapters=(0.0, 1.9, 2.1)), bonus)
        )
        result = self.write(plan, prepared)
        assert len(fake_kit.encodes) == 3
        assert FakeDisc.instances[0].titles[0]["chapters"] == [0.0, 1.9, 2.1]
        assert result.warnings == (
            "« Film » : copie de la vidéo refusée après examen (les chapitres à 00:00:01.900 "
            "et à 00:00:02.100 tomberaient sur la même image clé ; la vidéo a 4 images clés où "
            "un chapitre puisse aller, avec au plus 1.001 s d'écart entre deux voisines) ; elle "
            "a été ré-encodée.",
        )

    def test_a_copy_whose_peak_leaves_no_room_for_a_kept_sound_is_encoded(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        """40 Mbit/s of video and 13.8 Mbit/s of LPCM do not fit in a stream of 44.4 Mbit/s."""
        flac = AudioStreamInfo(
            index=1, codec="flac", channels=6, sample_rate=96_000, bit_depth=24,
            channel_layout="5.1(side)",
        )  # fmt: skip
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=4.0, audio=(flac,))
        lpcm = AudioPlan(codec="lpcm", channels=6, sample_rate=96_000, bit_depth=24, stream_index=1)
        film, bonus = copying.titles
        plan = dataclasses.replace(
            copying, titles=(dataclasses.replace(film, audio=(lpcm,)), bonus)
        )
        result = self.write(plan, prepared)
        copy, encoded, _ = (call["command"] for call in fake_kit.encodes)
        assert option(copy, "-c:v") == "copy" and option(encoded, "-c:v") == "x264"
        assert option(encoded, "-maxrate") == "30620444"
        assert result.warnings[0].startswith("« Film » : copie de la vidéo refusée après examen")
        assert (
            "débit de crête de 40.0 Mbit/s annoncé (30.6 au plus avec les pistes audio de ce titre)"
            in (result.warnings[0])
        )

    def test_a_copy_beside_a_kept_dts_core_is_still_accepted(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        """The core takes 1.5 Mbit/s: the 40 Mbit/s peak of the video still fits in the stream."""
        core = AudioStreamInfo(index=1, codec="dts", profile="DTS", channels=6)
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=4.0, audio=(core,))
        dts = AudioPlan(codec="dts", channels=6, copy=True, stream_index=1)
        film, bonus = copying.titles
        plan = dataclasses.replace(copying, titles=(dataclasses.replace(film, audio=(dts,)), bonus))
        self.write(plan, prepared)
        assert [option(call["command"], "-c:v") for call in fake_kit.encodes] == ["copy", "x264"]

    @pytest.mark.parametrize(
        ("video_format", "rate"),
        [(VideoFormat.HD_1080, FPS_23_976), (VideoFormat.HD_720, FPS_50)],
        ids=["a 1080 disc", "a 720 disc"],
    )
    def test_the_copy_is_examined_as_the_format_and_the_rate_of_the_disc_say(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        tmp_path: Path,
        video_format: VideoFormat,
        rate: FrameRate,
    ) -> None:
        asked: list[tuple[Any, ...]] = []

        def copy_problems(*arguments: Any, **options: Any) -> list[str]:
            asked.append(arguments)  # what is asked, not how the first picture is dealt with
            return []

        monkeypatch.setattr(bdmvkit_writer, "copy_problems", copy_problems)
        # the command of a 720 clip needs the real tables of bdmvkit: it is the 1080 one here
        command = bdmvkit_writer._clip_command
        monkeypatch.setattr(
            bdmvkit_writer,
            "_clip_command",
            lambda *args, **kwargs: command(
                *args, **{**kwargs, "video_format": VideoFormat.HD_1080}
            ),
        )
        plan = dataclasses.replace(copying, video_format=video_format, frame_rate=rate)
        job = _ClipJob(
            title=plan.titles[0],
            video_stream=0,
            tracks=(_ClipTrack(1, "copy", 6),),
            duration_s=4.0,
            copy=True,
        )
        copied = BdmvkitWriter()._copy_clip(
            sys.modules["bdmvkit.encode"],
            sys.modules["bdmvkit.formats"],
            "ffmpeg",
            plan,
            job,
            tmp_path / "title01.m2ts",
            TaskContext(),
            0.0,
            1.0,
            lambda: (0.0, 1.0),  # the plan of a second pass, which nothing here asks for
        )
        assert isinstance(copied, bdmvkit_writer._Copy)  # not refused
        ((scan, frame_rate, peak, asked_format, unchecked),) = asked
        assert not unchecked
        assert (scan.pictures, frame_rate, peak, asked_format) == (
            96,
            rate,
            40_000_000,
            video_format,
        )

    def test_a_copy_that_ffmpeg_cannot_make_is_encoded(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        fake_kit.copy_error = "ffmpeg s'est arrêté en erreur (code 1) : no startcode found"
        result = self.write(copying, prepared)
        assert [option(call["command"], "-c:v") for call in fake_kit.encodes] == [
            "copy", "x264", "x264",
        ]  # fmt: skip
        assert result.warnings == (
            "« Film » : copie de la vidéo refusée après examen (ffmpeg n'a pas pu la copier : "
            "ffmpeg s'est arrêté en erreur (code 1) : no startcode found) ; elle a été "
            "ré-encodée.",
        )

    def test_a_clip_that_is_not_bdav_is_refused(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        fake_kit.copied_video = b"\x47" * 100  # not a multiple of 192 bytes
        result = self.write(copying, prepared)
        assert len(fake_kit.encodes) == 3
        assert "taille qui n'est pas un multiple de 192" in result.warnings[0]

    def test_a_draft_copies_too(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        result = self.write(copying, prepared, options=WriteOptions(draft=True))
        copy, bonus = (call["command"] for call in fake_kit.encodes)
        assert option(copy, "-c:v") == "copy" and option(bonus, "-preset") == "ultrafast"
        assert "NON conforme" in result.warnings[0]

    def test_progress_copies_first_then_encodes(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        seen: list[tuple[str, float]] = []
        self.write(copying, prepared, progress=lambda text, fraction: seen.append((text, fraction)))
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == 1.0
        messages = list(dict.fromkeys(text for text, _ in seen))
        copy = messages.index("Copie de la vidéo du film 1/2 : Film")
        examination = messages.index("Examen de la vidéo copiée : title01.m2ts")
        assert copy < examination < messages.index("Encodage du film 2/2 : Bonus")
        # 4 s copied, at a tenth of the cost of an encoding, beside 600 s encoded
        share = 0.8 * 0.4 / 600.4
        assert max(f for t, f in seen if t.startswith(("Copie", "Examen"))) == pytest.approx(share)

    def test_cancel_during_a_copy_removes_its_clip(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, tmp_path: Path
    ) -> None:
        mine = tmp_path / "mon-travail"
        stop = {"asked": False}

        def progress(text: str, fraction: float) -> None:
            stop["asked"] = stop["asked"] or (text.startswith("Copie") and fraction > 0)

        with pytest.raises(OperationCancelled):
            self.write(
                copying,
                prepared,
                options=WriteOptions(work_dir=mine),
                progress=progress,
                cancel=lambda: stop["asked"],
            )
        assert len(fake_kit.encodes) == 1 and not (mine / "title01.m2ts").exists()

    def test_fitted_to_the_disc_the_encodings_share_what_the_copy_leaves(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        plan = dataclasses.replace(copying, video_quality=VideoQuality.FIT)
        self.write(plan, prepared)
        clip = prepared.out / "BDMV" / "STREAM" / "00001.m2ts"
        measured = round(scan_video(clip).video_bytes * 8 / 4.0)
        expected = bdmvkit_writer._fit_rates(plan, [4.0, 600.0], [measured, None])
        assert expected is not None and expected[0] == measured
        copy, bonus = (call["command"] for call in fake_kit.encodes)
        assert "-b:v" not in copy and option(bonus, "-b:v") == str(expected[1])

    def test_a_refused_copy_is_fitted_with_the_encodings(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path, slices=2)
        plan = dataclasses.replace(copying, video_quality=VideoQuality.FIT)
        self.write(plan, prepared)
        expected = bdmvkit_writer._fit_rates(plan, [4.0, 600.0], [None, None])
        assert expected is not None
        _, film, bonus = (call["command"] for call in fake_kit.encodes)
        assert [option(film, "-b:v"), option(bonus, "-b:v")] == [str(r) for r in expected]

    # ------------------------------------------------------------------ a forced copy
    @staticmethod
    def forced(plan: DiscPlan) -> DiscPlan:
        """``plan`` with the copy of its first movie forced (``Title.copy_unchecked``)."""
        film, bonus = plan.titles
        return dataclasses.replace(
            plan, titles=(dataclasses.replace(film, copy_unchecked=True), bonus)
        )

    @pytest.mark.parametrize(
        ("peak", "suggested"),
        [(40_000_000, False), (14_000_000, True)],
        ids=["above the rate of a DVD", "within it"],
    )
    def test_on_a_dvd_the_box_is_suggested_only_within_its_rate(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        peak: int,
        suggested: bool,
    ) -> None:
        # what a DVD changes of bdmvkit, which the fake one has not
        encode, formats = sys.modules["bdmvkit.encode"], sys.modules["bdmvkit.formats"]
        given = encode.video_args
        monkeypatch.setattr(
            encode, "video_args", lambda *a, **k: [*given(*a, **k), "-bufsize", "30000000"]
        )
        for module, name in itertools.product((encode, formats), ("MAX_VIDEO_BPS", "VBV_BUFFER")):
            monkeypatch.setattr(module, name, 40_000_000, raising=False)
        monkeypatch.setattr(avchd, "finish", lambda disc, playlist: None)  # its own tests
        sps = avc.Sps(nal_hrd=((peak, 14_000_000, False),)).nal()
        fake_kit.copied_video = copied_video(avc, tmp_path, slices=1, sps=sps)
        result = self.write(dataclasses.replace(copying, disc_type=DiscType.DVD5), prepared)
        said = " ".join(result.warnings)
        assert "moins de 4 tranches" in said and ("Forcer la copie" in said) is suggested
        assert ("sur un disque AVCHD" in said) is not suggested

    def test_the_size_of_a_forced_copy_counts_its_own_rate(
        self, prepared: Prepared, copying: DiscPlan
    ) -> None:
        film, bonus = copying.titles
        film = dataclasses.replace(film, duration_s=3600.0, copy_bps=38_000_000)
        bonus = dataclasses.replace(bonus, duration_s=60.0)
        plan = dataclasses.replace(copying, disc_type=DiscType.DVD5, titles=(film, bonus))
        held = BdmvkitWriter().size_bound(plan)  # its examination holds it to the peak of the disc
        forced = BdmvkitWriter().size_bound(self.forced(plan))
        assert held is not None and forced is not None
        more = (38_000_000 - 16_000_000) * 3600 / 8 * bdmvkit_writer._MUX_OVERHEAD
        assert forced - held == pytest.approx(more, rel=0.001)

    def test_on_a_dvd_a_copy_takes_no_more_room_than_its_title_may_carry(
        self, copying: DiscPlan
    ) -> None:
        film, bonus = copying.titles
        # one hour at 14 Mbit/s with a LPCM sound, which leaves about 12 Mbit/s to the picture:
        # the examination cannot take the copy, which must not take all the room
        sound = dataclasses.replace(film.audio[0], codec="lpcm", channels=6, bit_rate=None)
        film = dataclasses.replace(film, audio=(sound,), duration_s=3600.0, copy_bps=14_000_000)
        bonus = dataclasses.replace(bonus, duration_s=300.0)
        plan = dataclasses.replace(
            copying,
            disc_type=DiscType.DVD9,
            titles=(film, bonus),
            video_quality=VideoQuality.FIT,
        )
        writer = BdmvkitWriter()
        rates = writer.video_rates(plan)
        assert rates is not None and rates[0] < 14_000_000
        assert not any("ne reste rien" in problem for problem in writer.unsupported(plan))
        # forced, it goes onto the disc as it is, at its own rate
        forced = writer.video_rates(self.forced(plan))
        assert forced is None or forced[0] == 14_000_000

    def test_a_forced_copy_goes_onto_the_disc_and_says_what_it_went_without(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path, slices=1)  # refused when not forced
        result = self.write(self.forced(copying), prepared)
        copy, bonus = (call["command"] for call in fake_kit.encodes)  # the film is not encoded
        assert option(copy, "-c:v") == "copy" and option(bonus, "-c:v") == "x264"
        film, _ = FakeDisc.instances[0].titles
        assert Path(film["clip"]).name == "title01.m2ts"
        assert film["chapters"] == [0.0, 2.002]  # on its key pictures, as any copy
        moved, skipped = result.warnings
        assert moved.startswith("« Film » : vidéo copiée sans ré-encodage ; ses chapitres")
        assert skipped == (
            "« Film » : copie forcée de la vidéo, malgré ce que l'examen d'une copie lui "
            "reproche (96 images en moins de 4 tranches)."
        )

    def test_a_forced_copy_that_passes_the_examination_has_nothing_to_say(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        film, bonus = copying.titles
        plan = self.forced(
            dataclasses.replace(copying, titles=(dataclasses.replace(film, chapters=(0.0,)), bonus))
        )
        assert self.write(plan, prepared).warnings == ()
        assert [option(call["command"], "-c:v") for call in fake_kit.encodes] == ["copy", "x264"]

    def test_a_forced_copy_whose_chapters_share_a_key_picture_stops_the_compilation(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        """Not an encoding of the movie that the user asked not to have: the compilation stops."""
        film, bonus = copying.titles
        plan = self.forced(
            dataclasses.replace(
                copying, titles=(dataclasses.replace(film, chapters=(0.0, 1.9, 2.1)), bonus)
            )
        )
        with pytest.raises(BackendError) as refused:
            self.write(plan, prepared)
        message = str(refused.value)
        assert message.startswith(
            "« Film » : la copie forcée de la vidéo est impossible (les chapitres à "
            "00:00:01.900 et à 00:00:02.100 tomberaient sur la même image clé ; la vidéo a 4 "
            "images clés où un chapitre puisse aller, avec au plus 1.001 s d'écart entre deux "
            "voisines). Décochez « Forcer la copie (à vos risques) » pour que la vidéo soit "
            "ré-encodée, ou corrigez ce qui l'en empêche."
        )
        assert message.endswith("ou supprimez-en un.")  # what to do about the chapters
        assert len(fake_kit.encodes) == 1  # the copy, and no encoding after it
        assert work_dirs(prepared.out) == []

    def test_a_forced_copy_that_ffmpeg_cannot_make_stops_the_compilation(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        fake_kit.copy_error = "ffmpeg s'est arrêté en erreur (code 1) : no startcode found"
        with pytest.raises(BackendError, match="la copie forcée de la vidéo est impossible") as e:
            self.write(self.forced(copying), prepared)
        assert "ffmpeg n'a pas pu la copier" in str(e.value)
        assert "Éloignez les chapitres" not in str(e.value)  # chapters are not what is wrong
        assert len(fake_kit.encodes) == 1

    def test_a_forced_copy_of_another_size_than_the_discs_stops_the_compilation(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """The disc declares its video: a stream that is not what it declares cannot go onto it."""
        fake_kit.copied_video = copied_video(avc, tmp_path, sps=avc.Sps(width_mbs=80).nal())
        with pytest.raises(BackendError, match=r"image de 1280×1080") as refused:
            self.write(self.forced(copying), prepared)
        assert "la copie forcée de la vidéo est impossible" in str(refused.value)

    def test_a_forced_copy_that_does_not_start_on_an_idr_picture_stops_the_compilation(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """Its chapters would go on other pictures than the ones that the plan counts, unless its
        first picture is made an IDR picture (``bdmv/idr_start.py``): this clip has no I picture
        that the module can take, and the reason is the module's.
        """
        fake_kit.copied_video = copied_video(avc, tmp_path, idr=False)
        with pytest.raises(BackendError) as refused:
            self.write(self.forced(copying), prepared)
        message = str(refused.value)
        assert message.startswith(
            "« Film » : la copie forcée de la vidéo est impossible (ne commence pas par une "
            "image IDR, et sa première image ne peut pas en devenir une : "
        )
        assert message.endswith(
            "). Décochez « Forcer la copie (à vos risques) » pour que la vidéo soit "
            "ré-encodée, ou corrigez ce qui l'en empêche."
        )
        assert len(fake_kit.encodes) == 1  # the copy, and no encoding after it
        assert work_dirs(prepared.out) == []

    def test_a_copy_that_does_not_start_on_an_idr_picture_is_encoded_and_the_box_is_no_help(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        """Forcing it would not keep the copy: the advice to tick the box is not given."""
        fake_kit.copied_video = copied_video(avc, tmp_path, idr=False)
        result = self.write(copying, prepared)
        (refused,) = result.warnings
        assert "ne commence pas par une image IDR" in refused
        assert "Forcer la copie" not in refused and len(fake_kit.encodes) == 3

    def test_a_forced_copy_is_not_one_of_a_title_that_is_encoded(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        """No copy, nothing to force: the movie is encoded as any other (the plan decides it)."""
        film, bonus = prepared.plan.titles
        plan = dataclasses.replace(
            prepared.plan, titles=(dataclasses.replace(film, copy_unchecked=True), bonus)
        )
        assert self.write(plan, prepared).warnings == ()
        assert [option(call["command"], "-c:v") for call in fake_kit.encodes] == ["x264", "x264"]

    # ------------------------------------------------------------------ what a refusal says
    def test_a_refusal_that_forcing_would_overcome_says_how(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path, slices=1)
        seen: list[str] = []
        result = self.write(copying, prepared, progress=lambda text, _: seen.append(text))
        refused, advice = result.warnings
        assert refused.startswith("« Film » : copie de la vidéo refusée après examen (")
        assert advice == (
            "« Film » : pour garder la copie malgré tout, cochez « Forcer la copie (à vos "
            "risques) » dans le panneau du titre."
        )
        # said when it is known, before the encoding that follows (which takes the time it takes)
        announced = [text for text in dict.fromkeys(seen) if text.startswith("Copie de la vidéo r")]
        assert announced == [
            "Copie de la vidéo refusée (96 images en moins de 4 tranches) : la vidéo de « Film » "
            "va être ré-encodée"
        ]
        messages = list(dict.fromkeys(seen))
        assert messages.index(announced[0]) < messages.index("Encodage du film 1/2 : Film")

    def test_a_refusal_that_forcing_would_overcome_does_not_say_how_where_there_is_no_box(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path, slices=1)
        with without_forced_copy_box():
            result = self.write(copying, prepared)
        (refused,) = result.warnings  # the refusal is said, the box is not
        assert refused.startswith("« Film » : copie de la vidéo refusée après examen (")

    def test_a_refusal_that_forcing_would_not_overcome_does_not_say_so(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan
    ) -> None:
        film, bonus = copying.titles
        plan = dataclasses.replace(
            copying, titles=(dataclasses.replace(film, chapters=(0.0, 1.9, 2.1)), bonus)
        )
        (refused,) = self.write(plan, prepared).warnings  # the chapters: forcing is no help
        assert "tomberaient sur la même image clé" in refused
        assert "Forcer la copie" not in refused

    def test_a_forced_copy_is_held_to_the_declarations_then_asked_what_it_went_without(
        self,
        monkeypatch: pytest.MonkeyPatch,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        copying: DiscPlan,
    ) -> None:
        asked: list[bool] = []

        def copy_problems(*arguments: Any, **options: Any) -> list[str]:
            asked.append(bool(arguments[4:]) and bool(arguments[4]))
            return []

        monkeypatch.setattr(bdmvkit_writer, "copy_problems", copy_problems)
        self.write(self.forced(copying), prepared)
        assert asked == [True, False]  # only the declarations count; then the checks it skipped

    # ------------------------------------------------------------------ the bar of a refusal
    @staticmethod
    def reports(message: str, seen: list[tuple[str, float]]) -> list[float]:
        """The fractions that ``message`` was reported at, in order."""
        return [fraction for text, fraction in seen if text == message]

    @pytest.fixture
    def all_copied(self, fake_kit: SimpleNamespace, copying: DiscPlan) -> DiscPlan:
        """Every movie of the disc is to be copied: the film (4 s) and the bonus (8 s). The copy of
        the film is refused once its clip is examined (two of its chapters fall on the same key
        picture), the bonus's is taken.
        """
        fake_kit.media["bonus.mkv"] = media(Path("bonus.mkv"), seconds=8.0)
        film, bonus = copying.titles
        return dataclasses.replace(
            copying,
            titles=(
                dataclasses.replace(film, chapters=(0.0, 1.9, 2.1)),
                dataclasses.replace(bonus, copy_video=True, chapters=(0.0, 2.1)),
            ),
        )

    def test_the_bar_goes_on_while_a_copy_that_was_refused_is_encoded(
        self, fake_kit: SimpleNamespace, prepared: Prepared, all_copied: DiscPlan
    ) -> None:
        """The copies took the 80 % of the bar for themselves, and the bar stood there while the
        title of the refused copy was encoded (hours, with the time left that grew)."""
        seen: list[tuple[str, float]] = []
        self.write(
            all_copied, prepared, progress=lambda text, fraction: seen.append((text, fraction))
        )
        assert [option(call["command"], "-c:v") for call in fake_kit.encodes] == [
            "copy", "copy", "x264",
        ]  # fmt: skip
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == 1.0
        # The film's 4 s are copied first: 0.4 of the 1.2 that both copies cost, of the 80 %.
        refused = 0.8 * 0.4 / 1.2
        # What is left of the bar is shared again between the bonus's copy (0.8), the encoding of
        # the film (4.0) and what comes after the clips, at the cost it had (a quarter of 1.2).
        scale = (1 - refused) * 4.8 / (4.8 + 0.3)
        taken = refused + scale * 0.8 / 4.8
        end = refused + scale
        (said,) = {text for text, _ in seen if text.startswith("Copie de la vidéo refusée")}
        assert self.reports(said, seen) == pytest.approx([refused])
        assert self.reports("Encodage du film 1/2 : Film", seen) == pytest.approx(
            [taken, (taken + end) / 2, end]
        )
        assert end > 0.8  # the encoding has what the copies had no room to leave it
        writing = self.reports("Écriture du disque : listes de lecture, menus, index…", seen)
        assert writing == pytest.approx([end])  # what comes after begins where the clips end

    def test_the_order_of_the_messages_is_the_one_of_the_work(
        self, fake_kit: SimpleNamespace, prepared: Prepared, all_copied: DiscPlan
    ) -> None:
        seen: list[str] = []
        self.write(all_copied, prepared, progress=lambda text, _: seen.append(text))
        messages = list(dict.fromkeys(seen))
        refusal = next(text for text in messages if text.startswith("Copie de la vidéo refusée"))
        order = [
            "Copie de la vidéo du film 1/2 : Film",
            refusal,
            "Copie de la vidéo du film 2/2 : Bonus",
            "Encodage du film 1/2 : Film",
            "Écriture du disque : listes de lecture, menus, index…",
            "Dossier BDMV terminé",
        ]
        assert [messages.index(text) for text in order] == sorted(
            messages.index(text) for text in order
        )

    def test_a_disc_whose_copies_are_all_taken_has_the_bar_it_always_had(
        self, fake_kit: SimpleNamespace, prepared: Prepared, all_copied: DiscPlan
    ) -> None:
        film, bonus = all_copied.titles
        plan = dataclasses.replace(
            all_copied, titles=(dataclasses.replace(film, chapters=(0.0, 2.1)), bonus)
        )  # both copies are taken
        seen: list[tuple[str, float]] = []
        self.write(plan, prepared, progress=lambda text, fraction: seen.append((text, fraction)))
        assert len(fake_kit.encodes) == 2
        writing = self.reports("Écriture du disque : listes de lecture, menus, index…", seen)
        assert writing == [bdmvkit_writer._ENCODE_SHARE]  # exactly, as the folder always began
        assert max(f for text, f in seen if text.startswith(("Copie", "Examen"))) == pytest.approx(
            bdmvkit_writer._ENCODE_SHARE
        )

    def test_what_the_writing_of_the_disc_reports_is_on_the_bar_that_the_clips_leave(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        all_copied: DiscPlan,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A 720p disc makes its menus inside ``write_disc`` and reports them there: they come
        after the clips, wherever the clips end, and not in the part of the bar that the plan gave
        them, which the encoding of a refused copy has taken from the clips' own."""
        original = bdmvkit_writer.disc_720.write_disc

        def reporting(
            disc: Any, plan: DiscPlan, out_dir: Path, *, context: TaskContext, **kwargs: Any
        ) -> None:
            context.report("menus", 0.0)
            context.report("menus", 1.0)
            original(disc, plan, out_dir, context=context, **kwargs)

        monkeypatch.setattr(bdmvkit_writer.disc_720, "write_disc", reporting)
        seen: list[tuple[str, float]] = []
        self.write(
            all_copied, prepared, progress=lambda text, fraction: seen.append((text, fraction))
        )
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions)
        refused = 0.8 * 0.4 / 1.2
        end = refused + (1 - refused) * 4.8 / (4.8 + 0.3)
        # the menus take the first 60 % of what comes after the clips (0.80 to 0.92 of the plan)
        assert self.reports("menus", seen) == pytest.approx([end, end + (1 - end) * 0.6])

    def test_a_refusal_among_several_copies_changes_the_bar_from_there_on_only(
        self, fake_kit: SimpleNamespace, prepared: Prepared, copying: DiscPlan, tmp_path: Path
    ) -> None:
        """Three movies copied, the middle one refused: the first keeps the part of the bar that
        the plan gave it, and what comes after the refusal is planned again."""
        extra = tmp_path / "media" / "extra.mkv"
        extra.write_bytes(b"x")
        fake_kit.media["bonus.mkv"] = media(Path("bonus.mkv"), seconds=8.0)
        fake_kit.media["extra.mkv"] = media(extra, seconds=12.0)
        film, bonus = copying.titles
        bonus = dataclasses.replace(bonus, copy_video=True, chapters=(0.0, 1.9, 2.1))  # refused
        last = dataclasses.replace(
            bonus, number=3, source_id="extra", name="Extra", source=extra, chapters=(0.0,)
        )
        plan = dataclasses.replace(copying, titles=(film, bonus, last))
        seen: list[tuple[str, float]] = []
        self.write(plan, prepared, progress=lambda text, fraction: seen.append((text, fraction)))
        assert [option(call["command"], "-c:v") for call in fake_kit.encodes] == [
            "copy", "copy", "copy", "x264",
        ]  # fmt: skip
        assert Path(fake_kit.encodes[-1]["command"][-1]).name == "title02.m2ts"  # the bonus
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == 1.0
        # 4, 8 and 12 s copied at a tenth of their cost: the film takes 0.4 of the 2.4 of the 80 %
        # as planned, the bonus 0.8 of it, up to the refusal.
        first = 0.8 * 0.4 / 2.4
        refused = first + 0.8 * 0.8 / 2.4
        # The bar left is shared between the copy of the last movie (1.2), the encoding of the
        # bonus (8.0) and what comes after the clips, at the cost it had (a quarter of 2.4).
        scale = (1 - refused) * 9.2 / (9.2 + 0.6)
        third = refused + scale * 1.2 / 9.2
        examined = {
            number: max(self.reports(f"Examen de la vidéo copiée : title0{number}.m2ts", seen))
            for number in (1, 2, 3)
        }  # where the bar is when the copy of each movie has been examined
        assert examined == pytest.approx({1: first, 2: refused, 3: third})
        end = refused + scale
        encoding = self.reports("Encodage du film 2/3 : Bonus", seen)
        assert encoding == pytest.approx([third, (third + end) / 2, end])
        said = dict.fromkeys(text for text, _ in seen)
        refusals = [text for text in said if text.startswith("Copie de la vidéo r")]
        assert len(refusals) == 1 and "« Bonus »" in refusals[0]


class TestCopyEstimates:
    """Before anything is copied: the room of a copy as the analysis estimates it."""

    @staticmethod
    def plan(
        prepared: Prepared, copy_bps: int | None, *, disc: DiscType = DiscType.BD25
    ) -> DiscPlan:
        film, bonus = prepared.plan.titles
        titles = (
            dataclasses.replace(film, duration_s=7200.0, copy_video=True, copy_bps=copy_bps),
            dataclasses.replace(bonus, duration_s=3600.0),
        )
        return dataclasses.replace(
            prepared.plan, titles=titles, disc_type=disc, video_quality=VideoQuality.FIT
        )

    @pytest.mark.parametrize(("copy_bps", "taken"), [(20_000_000, 20_000_000), (None, 40_000_000)])
    def test_a_copy_takes_its_room_first(
        self, prepared: Prepared, copy_bps: int | None, taken: int
    ) -> None:
        plan = self.plan(prepared, copy_bps, disc=DiscType.BD50)
        rates = BdmvkitWriter().video_rates(plan)
        expected = bdmvkit_writer._fit_rates(plan, [7200.0, 3600.0], [taken, None])
        assert rates is not None and rates == expected and rates[0] == taken

    def test_the_encodings_fill_what_the_copy_leaves(self, prepared: Prepared) -> None:
        plan = self.plan(prepared, None, disc=DiscType.BD50)  # the copy at the peak rate
        rates = BdmvkitWriter().video_rates(plan)
        assert rates is not None and rates[1] < 40_000_000  # nothing held back by the peak
        others = [bdmvkit_writer._other_bps(title) for title in plan.titles]
        bits = sum(
            (rate + other) * seconds
            for rate, other, seconds in zip(rates, others, (7200.0, 3600.0), strict=True)
        )
        usable = int(bdmvkit_writer._DISC_BYTES[DiscType.BD50] * (1 - bdmvkit_writer._RESERVE))
        room = (usable - bdmvkit_writer._fixed_bytes(plan)) * 8 / bdmvkit_writer._MUX_OVERHEAD
        assert bits == pytest.approx(room, abs=3600)  # less than a bit per second lost

    def test_copies_that_fill_the_disc_leave_no_room(self, prepared: Prepared) -> None:
        plan = self.plan(prepared, 30_000_000)  # 27 GB of picture: more than a BD-25
        writer = BdmvkitWriter()
        assert writer.video_rates(plan) is None
        assert writer.unsupported(plan) == [
            "le son, les sous-titres, les menus et les vidéos copiées remplissent déjà un "
            "BD-25 : il ne reste rien pour la vidéo ajustée au disque"
        ]

    def test_nothing_to_fit_when_every_video_is_copied(self, prepared: Prepared) -> None:
        plan = self.plan(prepared, 20_000_000, disc=DiscType.BD50)
        titles = tuple(dataclasses.replace(t, copy_video=True) for t in plan.titles)
        both = dataclasses.replace(plan, titles=titles)
        assert BdmvkitWriter().video_rates(both) == (20_000_000, 40_000_000)
        assert BdmvkitWriter().unsupported(both) == []

    def test_at_constant_quality_a_copy_counts_at_the_peak_rate(self, prepared: Prepared) -> None:
        plan = dataclasses.replace(
            self.plan(prepared, 20_000_000), video_quality=VideoQuality.STANDARD
        )
        copied = BdmvkitWriter().size_bound(plan)
        film, bonus = plan.titles
        encoded = dataclasses.replace(
            plan, titles=(dataclasses.replace(film, copy_video=False, copy_bps=None), bonus)
        )
        assert copied == BdmvkitWriter().size_bound(encoded)  # refused, it is encoded

    def test_a_forced_copy_takes_the_room_that_its_video_takes(self, prepared: Prepared) -> None:
        """Nothing holds a forced copy to the peak: a video heavier than that counts for what it
        is, or the disc would be said to fit a BD-25 that it does not.
        """
        plan = dataclasses.replace(
            self.plan(prepared, 60_000_000), video_quality=VideoQuality.STANDARD
        )
        film, bonus = plan.titles

        def bound(**changes: Any) -> int:
            titles = (dataclasses.replace(film, **changes), bonus)
            found = BdmvkitWriter().size_bound(dataclasses.replace(plan, titles=titles))
            assert found is not None
            return found

        at_the_peak = bound()  # not forced: the examination holds it to the peak
        more = (60_000_000 - 40_000_000) * 7200 / 8 * bdmvkit_writer._MUX_OVERHEAD
        assert bound(copy_unchecked=True) - at_the_peak == pytest.approx(more, abs=2)
        assert bound(copy_unchecked=True, copy_bps=20_000_000) == at_the_peak
        assert bound(copy_unchecked=True, copy_bps=None) == at_the_peak


class TestMenuMusic:
    """A menu with music: the sound file goes to bdmvkit, which makes the clip of the menu as
    long as it, the music played as many times in a row as it takes to last five minutes; its
    length is measured before anything is encoded, and counted in the sizes.
    """

    @staticmethod
    def with_music(plan: DiscPlan, music: Path, seconds: float | None = None) -> DiscPlan:
        """``plan``, its first menu (the main one) with ``music``, of a length known or not."""
        main, *others = plan.menus
        return dataclasses.replace(
            plan, menus=(dataclasses.replace(main, music=music, music_s=seconds), *others)
        )

    @pytest.fixture
    def music(self, tmp_path: Path, fake_kit: SimpleNamespace) -> Path:
        """A sound file of 95 s, with one audio stream and no picture."""
        path = tmp_path / "theme.mp3"
        path.write_bytes(b"mp3")
        fake_kit.media["theme.mp3"] = media(path, seconds=95.0, audio=(0,), video=None)
        return path

    def test_the_music_goes_to_bdmvkit_played_until_its_menu_lasts_five_minutes(
        self, fake_kit: SimpleNamespace, prepared: Prepared, music: Path, tmp_path: Path
    ) -> None:
        plan = self.with_music(prepared.plan, music)
        work = tmp_path / "work"
        BdmvkitWriter().write(
            plan, prepared.assets, prepared.out, options=WriteOptions(work_dir=work)
        )
        (disc,) = FakeDisc.instances
        main, chapters = disc.menus
        looped = work / "menu01-music.flac"
        assert main["music"] == str(looped)
        assert "music" not in chapters  # a silent menu: added as it always was
        play = work / "menu01-play.wav"  # one play decoded first, which is repeated
        (decoded,) = [job for job in fake_kit.encodes if job["out"] == play]
        assert decoded["command"][-8:-1] == [
            "0:a:0", "-af", "asetpts=N/SR/TB,aresample=48000",
            "-c:a", "pcm_s24le", "-rf64", "auto",
        ]  # fmt: skip
        assert str(music) in decoded["command"]
        (repeat,) = [job for job in fake_kit.encodes if job["out"] == looped]
        assert repeat["command"][1:] == [
            "-hide_banner", "-nostdin", "-v", "error", "-y",
            "-stream_loop", "3", *SOUND_INPUT, "-i", str(play),  # 4 times 95 s: 380 s
            "-map", "0:a:0", "-c:a", "flac", str(looped),
        ]  # fmt: skip
        assert repeat["duration_s"] == pytest.approx(380.0)

    def test_a_music_is_analysed_as_a_sound_only(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        music: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        probed: list[Path] = []

        def probe(self: BdmvkitWriter, source: Path) -> MediaInfo:
            probed.append(source)
            return media(source, seconds=300.0, audio=(0,), video=None)

        monkeypatch.setattr(BdmvkitWriter, "_probe_sound", probe)
        BdmvkitWriter().write(self.with_music(prepared.plan, music), prepared.assets, prepared.out)
        assert probed == [music]

    def test_a_music_of_five_minutes_or_more_goes_as_it_is(
        self, fake_kit: SimpleNamespace, prepared: Prepared, music: Path
    ) -> None:
        fake_kit.media["theme.mp3"] = media(music, seconds=300.0, audio=(0,), video=None)
        BdmvkitWriter().write(self.with_music(prepared.plan, music), prepared.assets, prepared.out)
        main, _ = FakeDisc.instances[0].menus
        assert main["music"] == str(music)
        assert not [job for job in fake_kit.encodes if "-stream_loop" in job["command"]]

    def test_a_music_that_cannot_be_repeated_stops_the_writing(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        music: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        encoding = bdmvkit_writer.run_ffmpeg  # the fake one, for the movies

        def run_ffmpeg(command: list[str], **kwargs: Any) -> None:
            if "-stream_loop" in command:
                raise FfmpegError("Invalid data found when processing input")
            encoding(command, **kwargs)

        monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", run_ffmpeg)
        plan = self.with_music(prepared.plan, music)
        with pytest.raises(BackendError, match=r"theme\.mp3 n'a pas pu être répétée \(Invalid"):
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        (disc,) = FakeDisc.instances
        assert disc.menus == [] and disc.write_call is None

    def test_the_step_that_encodes_the_music_says_it_may_last(
        self, prepared: Prepared, music: Path
    ) -> None:
        def steps(plan: DiscPlan, out: Path) -> list[str]:
            seen: list[str] = []
            BdmvkitWriter().write(
                plan, prepared.assets, out, progress=lambda message, _: seen.append(message)
            )
            return [message for message in seen if message.startswith("Écriture du disque")]

        (silent,) = set(steps(prepared.plan, prepared.out))
        assert silent == "Écriture du disque : listes de lecture, menus, index…"
        (loud,) = set(steps(self.with_music(prepared.plan, music), prepared.out.with_name("b")))
        assert "leur musique (cette étape peut durer plusieurs minutes)" in loud

    def test_a_missing_music_stops_everything_before_any_encoding(
        self, fake_kit: SimpleNamespace, prepared: Prepared, tmp_path: Path
    ) -> None:
        plan = self.with_music(prepared.plan, tmp_path / "absente.mp3", 95.0)
        with pytest.raises(BackendError, match=r"musique introuvable : .*absente\.mp3"):
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert fake_kit.encodes == [] and not prepared.out.exists()

    def test_a_file_without_sound_is_refused_before_any_encoding(
        self, fake_kit: SimpleNamespace, prepared: Prepared, music: Path
    ) -> None:
        fake_kit.media["theme.mp3"] = media(music, seconds=95.0, audio=())
        plan = self.with_music(prepared.plan, music, 95.0)
        with pytest.raises(BackendError, match=r"theme\.mp3 ne contient aucune piste audio"):
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert fake_kit.encodes == []

    def test_a_music_without_a_length_is_refused(
        self, fake_kit: SimpleNamespace, prepared: Prepared, music: Path
    ) -> None:
        fake_kit.media["theme.mp3"] = media(music, seconds=0.0, audio=(0,), video=None)
        with pytest.raises(BackendError, match=r"durée de theme\.mp3 inconnue"):
            BdmvkitWriter().write(
                self.with_music(prepared.plan, music), prepared.assets, prepared.out
            )
        assert fake_kit.encodes == []

    def test_the_menu_counts_for_as_long_as_its_clip_lasts(self, prepared: Prepared) -> None:
        silent = TestFitToDisc.fitted(prepared.plan, 3600.0, 600.0)
        silent = dataclasses.replace(silent, video_quality=VideoQuality.STANDARD)
        writer = BdmvkitWriter()
        without = writer.size_bound(silent)
        with_it = writer.size_bound(self.with_music(silent, Path("theme.mp3"), 180.0))
        assert without is not None and with_it is not None
        # the picture held (8 Mbit/s allowed) and the AC-3 stereo sound, for three minutes twice
        assert with_it - without == pytest.approx((8_000_000 + 192_000) * 360 / 8 * 1.08, abs=1)

    def test_nothing_is_counted_while_the_length_of_a_music_is_unknown(
        self, prepared: Prepared
    ) -> None:
        fitted = TestFitToDisc.fitted(prepared.plan, 3600.0, 600.0)
        unknown = self.with_music(fitted, Path("theme.mp3"))
        writer = BdmvkitWriter()
        assert writer.size_bound(unknown) is None and writer.video_rates(unknown) is None
        assert writer.unsupported(unknown) == []  # nothing to say yet

    def test_fit_to_disc_leaves_the_music_its_room(self, prepared: Prepared) -> None:
        fitted = TestFitToDisc.fitted(prepared.plan, 7200.0, 3600.0)
        writer = BdmvkitWriter()
        silent = writer.video_rates(fitted)
        loud = writer.video_rates(self.with_music(fitted, Path("theme.mp3"), 600.0))
        assert silent is not None and loud is not None
        room = (8_000_000 + 192_000) * 600  # bits of the menu, taken off the pictures of 3 hours
        assert [a - b for a, b in zip(silent, loud, strict=True)] == pytest.approx(
            [room / 10_800] * 2, abs=2
        )
        bound = writer.size_bound(self.with_music(fitted, Path("theme.mp3"), 600.0))
        assert bound is not None and bound <= int(25_025_000_000 * 0.97)  # still fills, no more

    def test_the_rates_are_fitted_to_the_length_measured_at_writing(
        self, fake_kit: SimpleNamespace, prepared: Prepared, music: Path
    ) -> None:
        """The project said nothing of the length of the music (or something out of date): the
        rates of the movies are computed from what the file lasts now.
        """
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=7200.0)
        fake_kit.media["bonus.mkv"] = media(Path("bonus.mkv"), seconds=3600.0)
        fitted = TestFitToDisc.fitted(prepared.plan, 7200.0, 3600.0)
        fitted = dataclasses.replace(
            fitted, titles=tuple(dataclasses.replace(t, audio=()) for t in fitted.titles)
        )
        BdmvkitWriter().write(
            self.with_music(fitted, music, 5.0), prepared.assets, prepared.out
        )  # 5 s said, 95 s measured
        expected = BdmvkitWriter().video_rates(self.with_music(fitted, music, 95.0))
        assert expected is not None
        movies = [j for j in fake_kit.encodes if j["out"].suffix not in (".flac", ".wav")]
        used = tuple(int(option(job["command"], "-b:v")) for job in movies)
        assert used == expected


class TestASoundThatStartsLate:
    """A transport stream whose sound starts after what ffmpeg reads to analyze it."""

    @staticmethod
    def late(monkeypatch: pytest.MonkeyPatch, names: tuple[str, ...] = ("film.mkv",)) -> None:
        monkeypatch.setattr(
            BdmvkitWriter,
            "_probing",
            lambda self, source, info: DEEP_PROBE if source.name in names else (),
        )

    def test_the_encoding_reads_more_of_the_source(
        self, fake_kit: SimpleNamespace, prepared: Prepared, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.late(monkeypatch)
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        film, bonus = (call["command"] for call in fake_kit.encodes)
        source = str(prepared.plan.titles[0].source)
        assert film[6:12] == [*DEEP_PROBE, "-i", source]
        assert "-probesize" not in bonus

    def test_a_copied_ac3_that_the_project_took_for_stereo_asks_for_a_new_analysis(
        self, fake_kit: SimpleNamespace, prepared: Prepared, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film, bonus = prepared.plan.titles
        copied = dataclasses.replace(film.audio[0], copy=True)  # stream 2, in stereo
        plan = dataclasses.replace(
            prepared.plan, titles=(dataclasses.replace(film, audio=(copied,)), bonus)
        )
        fake_kit.media["film.mkv"] = media(
            Path("film.mkv"), audio=(1, AudioStreamInfo(index=2, codec="ac3", channels=6))
        )
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)  # not late: as it always was
        self.late(monkeypatch)
        with pytest.raises(BackendError, match="Analysez à nouveau le titre"):
            BdmvkitWriter().write(plan, prepared.assets, prepared.out.with_name("again"))
        fake_kit.media["film.mkv"] = media(
            Path("film.mkv"), audio=(1, AudioStreamInfo(index=2, codec="ac3", channels=2))
        )
        BdmvkitWriter().write(plan, prepared.assets, prepared.out.with_name("same"))

    def test_only_a_transport_stream_is_read_for_it(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(bdmvkit_writer, "late_sound_probing", lambda source: DEEP_PROBE)
        writer = BdmvkitWriter()
        for container, expected in (("mpegts", DEEP_PROBE), ("matroska,webm", ()), (None, ())):
            info = MediaInfo(path=Path("a"), container=container)
            assert writer._probing(Path("a"), info) == expected
