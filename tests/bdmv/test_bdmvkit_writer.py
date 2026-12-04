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
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, ClassVar

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.ats import ats_regressions
from bdstyler.bdmv.backend import BdmvWriter, WriteOptions
from bdstyler.bdmv.bdmvkit_writer import (
    BdmvkitWriter,
    _action,
    _button_arguments,
    _clip_command,
    _ClipJob,
    _ClipSubtitle,
    _ClipTrack,
    _navigation,
)
from bdstyler.bdmv.capacity import BD25_BYTES, BD50_BYTES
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
    TitlePlan,
    compile_project,
)
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.ffprobe import ProbeError
from bdstyler.models import (
    FPS_24,
    AudioStreamInfo,
    DiscType,
    MediaInfo,
    Project,
    Rect,
    SubtitleStreamInfo,
    TrackSelection,
    VideoQuality,
    VideoStreamInfo,
)
from bdstyler.tasks import (
    BackendError,
    BackendUnavailableError,
    OperationCancelled,
    UnsupportedPlanError,
)

BuildClip = Callable[..., Path]


# --------------------------------------------------------------------------- #
# Simulated bdmvkit
# --------------------------------------------------------------------------- #
class FakeBdmvError(Exception):
    pass


@dataclasses.dataclass
class FakeAudioTrack:
    source: str | None = None
    codec: str = "ac3"
    channels: int = 2
    stream: int = 0
    bitrate: int | None = None


@dataclasses.dataclass
class FakeMenuButton:
    id: str
    x: int
    y: int
    selected: str
    activated: str | None = None
    normal: str | None = None
    action: str | None = None
    nav: dict[str, str] = dataclasses.field(default_factory=dict)
    auto: bool = False
    audio: int | None = None
    subtitle: int | None = None
    override: str | None = None


class FakeDisc:
    """Records the calls; ``write`` "moves" the clips as the real one does."""

    instances: ClassVar[list[FakeDisc]] = []
    fail_on_write: ClassVar[bool] = False
    template: ClassVar[Path]

    def __init__(self, first_play: str | None = None, title_key: str | None = None) -> None:
        self.first_play, self.title_key = first_play, title_key
        self.titles: list[dict[str, Any]] = []
        self.menus: list[dict[str, Any]] = []
        self.write_call: dict[str, Any] | None = None
        FakeDisc.instances.append(self)

    def add_title(self, clip: str, **kwargs: Any) -> int:
        self.titles.append({"clip": clip, **kwargs})
        return len(self.titles)

    def add_menu(self, menu_id: str, background: str, buttons: list[Any], **kwargs: Any) -> None:
        self.menus.append({"id": menu_id, "background": background, "buttons": buttons, **kwargs})

    def write(self, out_dir: str, **kwargs: Any) -> dict[str, int]:
        self.write_call = {"out_dir": out_dir, **kwargs}
        if FakeDisc.fail_on_write:
            raise FakeBdmvError("un flux est introuvable")
        stream = Path(out_dir) / "BDMV" / "STREAM"
        stream.mkdir(parents=True, exist_ok=True)
        for number, title in enumerate(self.titles, 1):
            shutil.move(title["clip"], stream / f"{number:05d}.m2ts")
        for number, _ in enumerate(self.menus, len(self.titles) + 1):
            shutil.copy(FakeDisc.template, stream / f"{number:05d}.m2ts")
        (Path(out_dir) / "BDMV" / "index.bdmv").write_bytes(b"INDX0200")
        return {"titles": len(self.titles), "menus": len(self.menus)}


def media(
    source: Path,
    *,
    seconds: float = 1800.0,
    video_seconds: float | None = None,
    audio: Sequence[int] = (1, 2),
    video: int | None = 0,
    pgs: Sequence[int] = (),
) -> MediaInfo:
    """Simulated analysis: by default one video (stream 0) and two audio streams (index 1 and 2);
    ``pgs``: indexes of PGS subtitle streams.
    """
    return MediaInfo(
        path=source,
        duration_ms=round(seconds * 1000),
        video=(
            VideoStreamInfo(
                index=video,
                duration_ms=round(video_seconds * 1000) if video_seconds is not None else None,
            )
            if video is not None
            else None
        ),
        audio=[AudioStreamInfo(index=index) for index in audio],
        subtitles=[SubtitleStreamInfo(index=index, codec="hdmv_pgs_subtitle") for index in pgs],
    )


def option(command: Sequence[str], name: str) -> str:
    """Value of the ``name`` option in a command line."""
    return command[list(command).index(name) + 1]


@pytest.fixture
def fake_kit(monkeypatch: pytest.MonkeyPatch, build_m2ts: BuildClip) -> SimpleNamespace:
    """Installs fake ``bdmvkit`` (+ ``encode``, ``formats``), ffmpeg, ffprobe and analysis."""
    FakeDisc.instances = []
    FakeDisc.fail_on_write = False
    FakeDisc.template = build_m2ts("template.m2ts", packets=200)  # ATS "the ffmpeg way", to fix
    state = SimpleNamespace(
        encodes=[],
        media={"film.mkv": media(Path("film.mkv"), seconds=1800.0), "bonus.mkv": None},
        ffmpeg_error=None,
    )

    def run_ffmpeg(
        command: list[str],
        *,
        duration_s: float,
        on_fraction: Callable[[float], None] | None = None,
        cancel: Callable[[], bool] | None = None,
    ) -> None:
        out = Path(command[-1])
        state.encodes.append({"command": command, "out": out, "duration_s": duration_s})
        shutil.copy(FakeDisc.template, out)  # the clip exists from the start of the encoding
        if state.ffmpeg_error is not None:
            raise FfmpegError(state.ffmpeg_error)
        if on_fraction is not None:
            on_fraction(0.5)  # a cancellation point, like ffmpeg's real progress report
            on_fraction(1.0)

    def probe(self: BdmvkitWriter, source: Path) -> MediaInfo:
        info = state.media.get(source.name)
        return info if info is not None else media(source, seconds=600.0)

    kit = ModuleType("bdmvkit")
    kit.Disc = FakeDisc  # type: ignore[attr-defined]
    kit.MenuButton = FakeMenuButton  # type: ignore[attr-defined]
    kit.BdmvError = FakeBdmvError  # type: ignore[attr-defined]
    encode = ModuleType("bdmvkit.encode")
    encode.fit_filter = lambda fps: f"fit={fps[0]}/{fps[1]}"  # type: ignore[attr-defined]
    encode.video_args = lambda fps, max_bps, fast=False, keys=(), bitrate=None: [  # type: ignore[attr-defined]
        "-c:v", "x264", "-preset", "ultrafast" if fast else "medium",
        *(["-b:v", str(bitrate)] if bitrate else ["-crf", "24" if fast else "19"]),
        "-maxrate", str(max_bps), "-keys", ",".join(f"{time:g}" for time in keys),
    ]  # fmt: skip
    encode.audio_args = lambda codec="ac3", channels=2, k=0, bitrate=None: [  # type: ignore[attr-defined]
        f"-c:a:{k}", codec, f"-ac:a:{k}", str(channels),
    ]  # fmt: skip
    formats = ModuleType("bdmvkit.formats")
    formats.VIDEO_PID, formats.AUDIO_PID, formats.PMT_PID = 0x1011, 0x1100, 0x0100  # type: ignore[attr-defined]
    formats.MAX_VIDEO_BPS = 40_000_000  # type: ignore[attr-defined]
    formats.PG_PID = 0x1200  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "bdmvkit", kit)
    monkeypatch.setitem(sys.modules, "bdmvkit.encode", encode)
    monkeypatch.setitem(sys.modules, "bdmvkit.formats", formats)
    monkeypatch.setattr(shutil, "which", lambda name, *args, **kwargs: f"/fake/{name}")
    monkeypatch.setattr(bdmvkit_writer, "run_ffmpeg", run_ffmpeg)
    monkeypatch.setattr(BdmvkitWriter, "_probe", probe)
    return state


@dataclasses.dataclass
class Prepared:
    project: Project
    plan: DiscPlan
    assets: Path
    out: Path


@pytest.fixture
def prepared(tmp_path: Path, sample_project: Project) -> Prepared:
    """Plan of the sample project, with real (empty) sources and fake images."""
    folder = tmp_path / "media"
    folder.mkdir()
    for title in sample_project.titles:
        source = folder / f"{title.name.lower()}.mkv"
        source.write_bytes(b"x")
        title.source_path = source
    sample_project.titles[0].audio_tracks = [TrackSelection(stream_index=2, language="eng")]
    plan = compile_project(sample_project)
    assets = tmp_path / "assets"
    for menu in plan.menus:
        names = [menu.background]
        for button in menu.buttons:
            names += [button.images.normal, button.images.selected, button.images.activated]
        for name in names:
            (assets / name).parent.mkdir(parents=True, exist_ok=True)
            (assets / name).write_bytes(b"png")
    return Prepared(sample_project, plan, assets, tmp_path / "disc")


def work_dirs(out: Path) -> list[Path]:
    return [path for path in out.iterdir() if path.name.startswith(".bdstyler-work")]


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
        assert rates == bdmvkit_writer._AC3_BPS
        lpcm = encode.audio_args("lpcm", 6, 0)  # 16-bit stereo at 48 kHz, whatever the source
        assert [option(lpcm, name) for name in ("-sample_fmt:a:0", "-ar:a:0", "-ac:a:0")] == [
            "s16", "48000", "2",
        ]  # fmt: skip
        assert bdmvkit_writer._LPCM_BPS == 16 * 48_000 * 2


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
        assert option(film, "-filter_complex") == "[0:0]fit=24000/1001[v];[0:2]apad[a0]"
        assert option(bonus, "-filter_complex") == "[0:0]fit=24000/1001[v];[0:1]apad[a0]"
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
        assert option(command, "-filter_complex") == "[0:0]fit=24000/1001[v]"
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
        assert option(bonus, "-filter_complex") == "[0:0]fit=24000/1001[v]"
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
        assert option(command, "-filter_complex").startswith("[0:1]fit=")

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
        maps = [film[k + 1] for k, arg in enumerate(film) if arg == "-map"]
        assert maps == ["[v]", "[a0]", "1:s:0", "0:5"]
        assert option(film, "-c:s") == "copy"
        streamids = [film[k + 1] for k, arg in enumerate(film) if arg == "-streamid"]
        assert streamids == ["0:4113", "1:4352", "2:4608", "3:4609"]  # PG: 0x1200, 0x1201
        bonus = fake_kit.encodes[1]["command"]
        assert "-c:s" not in bonus  # no subtitles: command unchanged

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
    have passed to ffmpeg. Only accepted (intended) difference: the streams designated by their
    absolute index rather than by their rank. A failure here after an update of ``bdmvkit``
    means that its encoding settings changed: to be reviewed before accepting the version.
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
        title = TitlePlan(
            number=1, source_id="t", name="Film", source=Path("film.mkv"),
            chapters=(0.0, 600.0), audio=(),
        )  # fmt: skip
        encode = importlib.import_module("bdmvkit.encode")
        formats = importlib.import_module("bdmvkit.formats")
        job = _ClipJob(
            title=title, video_stream=0, tracks=tracks, duration_s=59.5, subtitles=subtitles,
            video_bps=video_bps,
        )  # fmt: skip
        return _clip_command(
            encode, formats, "ffmpeg", job, Path("out.m2ts"), fps=(24000, 1001), draft=draft,
            high=high,
        )  # fmt: skip

    @staticmethod
    def by_index(command: list[str]) -> list[str]:
        """bdmvkit command, stream ranks replaced by the absolute indexes of the file."""
        text = "\x00".join(command).replace("[0:v:0]", "[0:0]")
        for rank, index in enumerate(TestSameCommandAsBdmvkit.FILE_AUDIO):
            text = text.replace(f"[0:a:{rank}]", f"[0:{index}]").replace(
                f"\x000:a:{rank}\x00", f"\x000:{index}\x00"
            )
        return text.split("\x00")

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
        assert ours == self.by_index(theirs)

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
        capacity = {disc.value: size for disc, size in bdmvkit_writer._DISC_BYTES.items()}
        assert capacity == planner.CAPACITY
        assert bdmvkit_writer._RESERVE == planner.RESERVE
        assert bdmvkit_writer._MAX_TS_BPS == planner.MAX_TS_BPS
        assert bdmvkit_writer._MUX_OVERHEAD == planner.MUX_OVERHEAD

    @pytest.mark.parametrize("disc", list(DiscType))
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
        assert rates is not None and max(rates) < 40_000_000  # nothing held back by the peak
        bound = BdmvkitWriter().size_bound(plan)
        usable = int(bdmvkit_writer._DISC_BYTES[disc] * (1 - bdmvkit_writer._RESERVE))
        assert bound is not None and usable * 0.9999 <= bound <= usable
        assert bound < (BD25_BYTES if disc is DiscType.BD25 else BD50_BYTES)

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
