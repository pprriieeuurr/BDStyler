"""A video behind a menu (since 2.8.0, issue #2): what the plan says of it, the commands of
:mod:`bdstyler.bdmv.video_menu` that make its clip, how the writer hands it to ``bdmvkit`` for a
1080 disc and to :mod:`bdstyler.bdmv.disc_720` for a 720 one, and the room it takes. ffmpeg and
``bdmvkit`` are simulated; the real ones are tried in tests/integration/test_video_menu_disc.py.
"""

from __future__ import annotations

import dataclasses
import math
import shutil
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, ClassVar

import pytest

from bdstyler.bdmv import WriteOptions, bdmvkit_writer, disc_720, video_menu
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter, menu_room, video_menu_estimate
from bdstyler.bdmv.plan import (
    AVCHD_MENU_VIDEO_BPS,
    MENU_VIDEO_BPS,
    DiscPlan,
    MenuPlan,
    PlanError,
    compile_project,
    plan_from_json,
    plan_to_json,
)
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.ffprobe import MenuVideo, ProbeError
from bdstyler.encoders.tools import SOUND_INPUT, VIDEO_INPUT
from bdstyler.models import (
    FPS_50,
    Background,
    BackgroundKind,
    DiscType,
    FitMode,
    MenuMusic,
    Project,
)
from bdstyler.tasks import BackendError, OperationCancelled

from . import disc_720_support
from .writer_support import FakeDisc, Prepared, disc_720_of, media, option


def formats(**changes: Any) -> SimpleNamespace:
    """What ``bdmvkit.formats`` says of the disc."""
    values: dict[str, Any] = {
        "VIDEO_PID": 0x1011,
        "AUDIO_PID": 0x1100,
        "IG_PID": 0x1400,
        "PMT_PID": 0x0100,
        "MAX_VIDEO_BPS": 40_000_000,
        "VBV_BUFFER": 30_000_000,
        "FRAMES": {"1080": (1920, 1080), "720": (1280, 720)},
        "FORMATS": {(24000, 1001): (6, 1)},
    }
    return SimpleNamespace(**{**values, **changes})


def menu_plan(**changes: Any) -> MenuPlan:
    menu = MenuPlan(
        number=1,
        slug="m1",
        source_id="m",
        name="Menu principal",
        width=1920,
        height=1080,
        background="menus/m1/background.png",
        default_button="b",
        buttons=(),
        video=Path("loop.ts"),
        video_s=3.0,
        video_stream=0,
        background_color="#336699",
    )
    return dataclasses.replace(menu, **changes)


# --------------------------------------------------------------------------- #
# What the plan says
# --------------------------------------------------------------------------- #
def video_background(path: Path | None, **changes: Any) -> Background:
    return Background(kind=BackgroundKind.VIDEO, video_path=path, **changes)


def test_the_plan_carries_the_video_behind_a_menu(sample_project: Project, tmp_path: Path) -> None:
    video = tmp_path / "loop.ts"
    video.write_bytes(b"x")
    main, _ = sample_project.menus
    main.background = video_background(
        video, video_duration_ms=12_500, color="#FF000080", fit=FitMode.CONTAIN
    )
    plan = compile_project(sample_project)
    first, second = plan.menus
    assert (first.video, first.video_s, first.video_fit) == (video, 12.5, FitMode.CONTAIN)
    assert first.background_color == "#800000"  # over black
    assert first.video_max_bps == MENU_VIDEO_BPS
    assert (second.video, second.video_s) == (None, None)
    assert plan_from_json(plan_to_json(plan)) == plan


def test_the_video_of_a_dvd_menu_peaks_lower(sample_project: Project, tmp_path: Path) -> None:
    video = tmp_path / "loop.ts"
    video.write_bytes(b"x")
    sample_project.disc.disc_type = DiscType.DVD5
    sample_project.menus[0].background = video_background(video, video_duration_ms=3000)
    assert compile_project(sample_project).menus[0].video_max_bps == AVCHD_MENU_VIDEO_BPS


def test_a_video_background_without_a_file_shows_the_color(sample_project: Project) -> None:
    sample_project.menus[0].background = video_background(None)
    plan = compile_project(sample_project)
    assert plan.menus[0].video is None
    (warning,) = [w for w in plan.warnings if w.code == "menu.video_background_empty"]
    assert sample_project.menus[0].name in warning.message
    assert not [w for w in plan.warnings if w.code == "menu.video_experimental"]


def test_a_missing_video_stops_the_compilation(sample_project: Project, tmp_path: Path) -> None:
    sample_project.menus[0].background = video_background(tmp_path / "gone.mp4")
    with pytest.raises(PlanError) as error:
        compile_project(sample_project)
    assert "menu.video_file_missing" in {issue.code for issue in error.value.issues}


@pytest.mark.parametrize("count", [1, 2])
def test_the_video_menus_are_announced_once_with_their_room(
    sample_project: Project, tmp_path: Path, count: int
) -> None:
    video = tmp_path / "loop.ts"
    video.write_bytes(b"x")
    for menu in sample_project.menus[:count]:
        menu.background = video_background(video, video_duration_ms=3000)
    plan = compile_project(sample_project)
    (note,) = [w for w in plan.warnings if w.code == "menu.video_experimental"]
    assert "jamais essayée" in note.message
    assert (str(count) in note.message) == (count > 1)
    assert "environ" in note.message


def test_no_room_is_announced_while_the_length_of_a_music_is_not_known(
    sample_project: Project, tmp_path: Path
) -> None:
    video, music = tmp_path / "loop.ts", tmp_path / "music.wav"
    video.write_bytes(b"x")
    music.write_bytes(b"x")
    menu = sample_project.menus[0]
    menu.background = video_background(video, video_duration_ms=3000)
    menu.music = MenuMusic(path=music)  # chosen without ffprobe: its length is not known
    (note,) = [
        w for w in compile_project(sample_project).warnings if w.code == "menu.video_experimental"
    ]
    assert "jamais essayée" in note.message
    assert "environ" not in note.message
    menu.clip_duration_ms = 60_000  # the length of the clip is chosen: its room is known
    (note,) = [
        w for w in compile_project(sample_project).warnings if w.code == "menu.video_experimental"
    ]
    assert "environ" in note.message


# --------------------------------------------------------------------------- #
# The commands
# --------------------------------------------------------------------------- #
FIT_OF_A_1080_FRAME = {
    FitMode.COVER: ["scale=w='2*round(max(1920,1080*dar)/2)'", "crop=1920:1080"],
    FitMode.CONTAIN: ["scale=w='max(2,2*round(min(1920,1080*dar)/2))'"],
    FitMode.STRETCH: ["scale=1920:1080:out_range=tv"],
}


@pytest.mark.parametrize("fit", list(FitMode))
def test_the_background_fits_the_frame_as_the_menu_says(fit: FitMode) -> None:
    graph = video_menu.background_graph(menu_plan(video_fit=fit), "[0:0]", (1920, 1080), (25, 1))
    assert graph.startswith(
        "color=c=0x336699:s=1920x1080:r=25/1,format=rgb24,format=yuv420p[base];"
    )
    assert "[0:0]setpts=PTS-STARTPTS,bwdif=deint=interlaced," in graph
    for wanted in FIT_OF_A_1080_FRAME[fit]:
        assert wanted in graph
    assert ("crop=" in graph) == (fit is FitMode.COVER)
    assert "setsar=1,fps=25/1,format=yuva420p[video];" in graph
    assert graph.endswith("overlay=x=(W-w)/2:y=(H-h)/2:shortest=1:format=yuv420[bg]")


def test_the_period_is_made_clean_to_loop(tmp_path: Path) -> None:
    menu = menu_plan(video_stream=1)
    out = tmp_path / "period.mkv"
    command = video_menu.period_command(
        "ffmpeg", menu, out, size=(1920, 1080), fps=(25, 1), seconds=9.0
    )
    graph = video_menu.background_graph(menu, "[0:1]", (1920, 1080), (25, 1))
    assert command == [
        "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", *VIDEO_INPUT, "-i", "loop.ts",
        "-filter_complex", graph, "-map", "[bg]", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "16", "-bf", "0", "-pix_fmt", "yuv420p", "-color_primaries", "bt709",
        "-color_trc", "bt709", "-colorspace", "bt709", "-t", "10.000", "-f", "matroska", str(out),
    ]  # fmt: skip


@pytest.mark.parametrize("music", [None, "theme.flac"], ids=["silent", "with music"])
def test_the_clip_of_a_looped_video_reads_its_period(music: str | None) -> None:
    command = video_menu.clip_command(
        formats(), "ffmpeg", menu_plan(), Path("menu.sup"), Path("overlay.png"), "out.m2ts",
        size=(1920, 1080), fps=(25, 1), seconds=9.0, coding=["-c:v", "libx264"],
        sound=["-c:a", "ac3"], music=music, period=Path("period.mkv"),
    )  # fmt: skip
    inputs = ["-stream_loop", "-1", "-i", "period.mkv", "-f", "sup", "-i", "menu.sup"]
    over = 2
    maps = ["-map", "[v]", "-map", "1:0"]
    ids = ["-streamid", "0:4113", "-streamid", "1:5120"]
    graph = "[0:v]null[bg];[2:v]format=yuva420p[fg];[bg][fg]overlay=format=yuv420,format=yuv420p[v]"
    sound: list[str] = []
    if music is not None:
        inputs += [*SOUND_INPUT, "-i", music]
        over = 3
        maps += ["-map", "[a]"]
        ids += ["-streamid", "2:4352"]
        graph = graph.replace("[2:v]", "[3:v]") + ";[2:a:0]apad[a]"
        sound = ["-c:a", "ac3"]
    inputs += ["-i", "overlay.png"]
    assert f"[{over}:v]" in graph
    assert command == [
        "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", *inputs,
        "-filter_complex", graph, *maps, "-c:v", "libx264", *sound, "-c:s", "copy", *ids,
        "-metadata", "service_name=BDStyler",  # not the video's title, past 255 bytes a failure
        "-t", "9.000", "-f", "mpegts", "-mpegts_m2ts_mode", "1",
        "-mpegts_pmt_start_pid", "256", "out.m2ts",
    ]  # fmt: skip


def test_a_video_long_enough_is_read_as_it_is() -> None:
    command = video_menu.clip_command(
        formats(), "ffmpeg", menu_plan(video_s=20.0), Path("menu.sup"), Path("overlay.png"),
        "out.m2ts", size=(1920, 1080), fps=(25, 1), seconds=9.0, coding=[],
    )  # fmt: skip
    start = command.index("-t")  # no more read than the clip takes
    assert command[start : start + 2 + len(VIDEO_INPUT) + 2] == [
        "-t", "10.000", *VIDEO_INPUT, "-i", "loop.ts",
    ]  # fmt: skip
    graph = option(command, "-filter_complex")
    assert "tpad=stop=-1:stop_mode=clone" in graph and "-stream_loop" not in command


def test_the_rate_of_the_video_of_a_menu_never_passes_that_of_the_disc() -> None:
    def video_args(fps: Any, peak: int, draft: bool, keys: Any) -> list[str]:
        return ["-crf", "24" if draft else "19", "-maxrate", str(peak), "-bufsize", "1"]

    menu = menu_plan()
    coding = video_menu._coding(video_args, formats(), menu, (25, 1), False)
    assert coding == ["-crf", "19", "-maxrate", "10000000", "-bufsize", "10000000"]
    dvd = formats(MAX_VIDEO_BPS=15_000_000, VBV_BUFFER=14_000_000)
    coding = video_menu._coding(video_args, dvd, menu_plan(video_max_bps=20_000_000), (25, 1), True)
    assert coding == ["-crf", "24", "-maxrate", "15000000", "-bufsize", "14000000"]


def test_a_library_without_the_method_that_makes_a_menu_is_refused() -> None:
    with pytest.raises(BackendError, match=r"Disc\._encode_menu"):
        video_menu.check_disc(object())


# --------------------------------------------------------------------------- #
# The writer
# --------------------------------------------------------------------------- #
class VideoDisc(FakeDisc):
    """A ``FakeDisc`` whose ``write`` makes the clip of each menu with ``_encode_menu``, as the
    real one does."""

    skip: ClassVar[bool] = False  # as a library that would not call it

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.delegated: list[str] = []

    def add_menu(self, menu_id: str, background: str, buttons: list[Any], **kwargs: Any) -> None:
        self.menus.append(  # type: ignore[arg-type]
            SimpleNamespace(
                id=menu_id,
                background=background,
                buttons=buttons,
                default=kwargs.get("default_button"),
                fps=(24000, 1001),
                seconds=kwargs.get("seconds"),
                music=kwargs.get("music"),
                given=kwargs,
            )
        )

    def _encode_menu(self, menu: Any, planned: Any, navigation: Any, fast: bool) -> None:
        self.delegated.append(menu.id)
        shutil.copy(FakeDisc.template, planned.clip)

    def write(self, out_dir: str, **kwargs: Any) -> dict[str, int]:
        self.write_call = {"out_dir": out_dir, **kwargs}
        stream = Path(out_dir) / "BDMV" / "STREAM"
        stream.mkdir(parents=True, exist_ok=True)
        for number, title in enumerate(self.titles, 1):
            shutil.move(title["clip"], stream / f"{number:05d}.m2ts")
        for number, menu in enumerate(self.menus, len(self.titles) + 1):
            clip = stream / f"{number:05d}.m2ts"
            planned = SimpleNamespace(clip=str(clip), buttons=[None] * len(menu.buttons))
            if VideoDisc.skip:
                shutil.copy(FakeDisc.template, clip)
            else:
                self._encode_menu(menu, planned, "navigation", True)
        (Path(out_dir) / "BDMV" / "index.bdmv").write_bytes(b"INDX0200")
        return {"titles": len(self.titles), "menus": len(self.menus)}


@pytest.fixture(autouse=True)
def _pgs_of_bdmvkit() -> None:
    """The writer cuts the pictures of the menus with the real ``bdmvkit.pgs``: imported before
    ``fake_kit`` takes the place of ``bdmvkit``, or a test run alone does not find it."""
    pytest.importorskip("bdmvkit.pgs")


@pytest.fixture
def video(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """A video of 3 s, and what the writer and the clip of its menu are simulated with: the
    probe, the IG stream and ffmpeg of :mod:`~bdstyler.bdmv.video_menu`."""
    path = tmp_path / "loop.ts"
    path.write_bytes(b"ts")
    state = SimpleNamespace(
        path=path, seconds=3.0, probed=[], commands=[], patched=[], ffmpeg_error=None, cancel=False
    )

    def probe(source: Path) -> MenuVideo:
        state.probed.append(source)
        if state.seconds is None:
            raise ProbeError("pas une vidéo")
        return MenuVideo(0, state.seconds)

    def run_ffmpeg(command: list[str], *, duration_s: float, on_fraction: Any, cancel: Any) -> None:
        state.commands.append({"command": command, "duration_s": duration_s})
        out = Path(command[-1])
        out.write_bytes(b"partial")
        if state.ffmpeg_error is not None:
            raise FfmpegError(state.ffmpeg_error)
        if state.cancel:
            raise OperationCancelled
        shutil.copy(FakeDisc.template, out)
        on_fraction(1.0)

    monkeypatch.setattr(bdmvkit_writer, "probe_menu_video", probe)
    monkeypatch.setattr(video_menu, "run_ffmpeg", run_ffmpeg)
    monkeypatch.setattr(video_menu, "find_ffmpeg", lambda: "/fake/ffmpeg")
    monkeypatch.setattr(bdmvkit_writer, "MUSIC_AT_LEAST_S", 7.0)  # 3 plays of 3 s, not 100
    return state


@pytest.fixture
def video_disc(fake_kit: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The library of ``fake_kit`` able to write a video menu; returns the patched clips."""
    patched: list[str] = []
    igs = ModuleType("bdmvkit.igs")
    igs.patch_ig_stream_type = patched.append  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "bdmvkit.igs", igs)
    fake = sys.modules["bdmvkit.formats"]
    for name, value in vars(formats()).items():
        monkeypatch.setattr(fake, name, value, raising=False)
    monkeypatch.setattr(sys.modules["bdmvkit"], "Disc", VideoDisc)
    VideoDisc.skip = False
    monkeypatch.setattr(disc_720, "ig_stream_of", lambda *args, **kwargs: b"SUP")
    return patched


def with_video(plan: DiscPlan, video: Path, **changes: Any) -> DiscPlan:
    """``plan``, its first menu (the main one) with ``video`` behind it."""
    main, *others = plan.menus
    main = dataclasses.replace(main, video=video, video_s=None, **changes)
    return dataclasses.replace(plan, menus=(main, *others))


def write(plan: DiscPlan, prepared: Prepared, **options: Any) -> Any:
    return BdmvkitWriter().write(
        plan, prepared.assets, prepared.out, options=WriteOptions(**options)
    )


def test_a_library_that_cannot_make_a_menu_is_refused_before_anything(
    fake_kit: SimpleNamespace, video: SimpleNamespace, prepared: Prepared
) -> None:
    with pytest.raises(BackendError, match="_encode_menu"):
        write(with_video(prepared.plan, video.path), prepared)
    assert fake_kit.encodes == [] and video.probed == [] and not prepared.out.exists()


def test_the_clip_of_a_video_menu_is_made_here_and_the_others_by_bdmvkit(
    fake_kit: SimpleNamespace, video: SimpleNamespace, video_disc: list[str], prepared: Prepared
) -> None:
    work = prepared.out.parent / "work"
    write(with_video(prepared.plan, video.path), prepared, work_dir=work)
    (disc,) = FakeDisc.instances
    main, chapters = disc.menus
    # bdmvkit is given the video, so that the menu moves, and the length of its clip
    assert (main.background, main.seconds) == (str(video.path), 9.0)
    assert chapters.seconds is None and disc.delegated == [chapters.id]
    assert video.probed == [video.path]
    period, clip = video.commands
    assert (period["duration_s"], clip["duration_s"]) == (3.0, 9.0)
    assert option(clip["command"], "-i") == str(work / "menu03-period.mkv")  # looped
    assert str(prepared.assets / prepared.plan.menus[0].background) in clip["command"]
    assert option(clip["command"], "-maxrate") == str(MENU_VIDEO_BPS)
    assert [Path(path).name for path in video_disc] == ["00003.m2ts"]
    assert not (work / "menu03.sup").exists() and not (work / "menu03-period.mkv").exists()


def test_a_video_longer_than_the_clip_needs_no_period(
    fake_kit: SimpleNamespace, video: SimpleNamespace, video_disc: list[str], prepared: Prepared
) -> None:
    write(with_video(prepared.plan, video.path, length_s=2.0), prepared)
    (clip,) = video.commands
    assert "-stream_loop" not in clip["command"] and str(video.path) in clip["command"]
    assert FakeDisc.instances[0].menus[0].seconds == 2.0


def test_an_automatic_length_is_that_of_the_plays_as_written(
    fake_kit: SimpleNamespace,
    video: SimpleNamespace,
    video_disc: list[str],
    prepared: Prepared,
    tmp_path: Path,
) -> None:
    """Looped, an Opus file brings its pre-skip again at each play: the clip is as long as the
    sound file written, not as many times the length of one play, which cut the last one."""
    music = tmp_path / "jingle.opus"
    music.write_bytes(b"opus")
    fake_kit.media[music.name] = media(music, seconds=3.0, audio=(0,), video=None)
    work = prepared.out.parent / "work"
    looped = work / "menu01-music.flac"
    fake_kit.media[looped.name] = media(looped, seconds=300.65, audio=(0,), video=None)
    plan = with_video(prepared.plan, video.path, music=music, music_s=3.0)
    write(plan, prepared, work_dir=work)
    assert FakeDisc.instances[0].menus[0].seconds == pytest.approx(300.65)


def test_each_video_is_measured_once(
    fake_kit: SimpleNamespace, video: SimpleNamespace, video_disc: list[str], prepared: Prepared
) -> None:
    plan = with_video(prepared.plan, video.path)
    main, chapters = plan.menus
    chapters = dataclasses.replace(chapters, video=video.path)
    write(dataclasses.replace(plan, menus=(main, chapters)), prepared)
    assert video.probed == [video.path]


def test_a_file_without_a_video_is_refused_before_anything_is_encoded(
    fake_kit: SimpleNamespace, video: SimpleNamespace, video_disc: list[str], prepared: Prepared
) -> None:
    video.seconds = None
    with pytest.raises(BackendError, match="pas une vidéo"):
        write(with_video(prepared.plan, video.path), prepared)
    assert fake_kit.encodes == [] and video.commands == []


def test_a_video_gone_is_told_before_anything(
    fake_kit: SimpleNamespace, video: SimpleNamespace, video_disc: list[str], prepared: Prepared
) -> None:
    video.path.unlink()
    with pytest.raises(BackendError, match="vidéo de fond introuvable"):
        write(with_video(prepared.plan, video.path), prepared)
    assert video.probed == []


def test_a_library_that_would_not_call_it_fails_the_writing(
    fake_kit: SimpleNamespace, video: SimpleNamespace, video_disc: list[str], prepared: Prepared
) -> None:
    VideoDisc.skip = True
    name = prepared.plan.menus[0].name
    with pytest.raises(BackendError, match=f"le fond vidéo de : {name}"):
        write(with_video(prepared.plan, video.path), prepared)


@pytest.mark.parametrize("cancel", [False, True], ids=["ffmpeg fails", "canceled"])
def test_a_clip_that_fails_leaves_no_file(
    fake_kit: SimpleNamespace,
    video: SimpleNamespace,
    video_disc: list[str],
    prepared: Prepared,
    cancel: bool,
) -> None:
    video.cancel, video.ffmpeg_error = cancel, None if cancel else "cassé"
    work = prepared.out.parent / "work"
    expected = OperationCancelled if cancel else BackendError
    with pytest.raises(expected):
        write(with_video(prepared.plan, video.path), prepared, work_dir=work)
    assert not list(work.glob("menu*")) and video_disc == []


def test_a_720_disc_makes_the_clip_of_a_video_menu(
    fake_kit: SimpleNamespace,
    video: SimpleNamespace,
    prepared: Prepared,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = disc_720_support.install(monkeypatch)
    plan = disc_720_of(with_video(prepared.plan, video.path), frame_rate=FPS_50)
    write(plan, prepared)
    assert len(state.commands) == len(plan.menus) - 1  # the other menus, as before
    period, clip = video.commands
    assert "s=1280x720:r=50/1" in option(period["command"], "-filter_complex")
    assert option(clip["command"], "-i").endswith("-period.mkv")
    assert state.igs[0]["size"] == (1280, 720)
    assert len(state.patched) == len(plan.menus)


# --------------------------------------------------------------------------- #
# The room it takes
# --------------------------------------------------------------------------- #
def room(bits_per_second: int, seconds: float) -> int:
    bytes_ = math.ceil(bits_per_second * seconds / 8 * bdmvkit_writer._MUX_OVERHEAD)
    return bdmvkit_writer._MENU_BYTES + bytes_


@pytest.mark.parametrize("music", [False, True], ids=["silent", "with music"])
def test_the_room_of_a_video_menu_is_that_of_its_video_at_its_peak(music: bool) -> None:
    sound = bdmvkit_writer.AC3_STEREO_BPS if music else 0
    menu = menu_plan(music=Path("theme.flac") if music else None, music_s=5.0, length_s=60.0)
    assert bdmvkit_writer._menu_bytes(menu) == room(MENU_VIDEO_BPS + sound, 60.0)
    assert menu_room(menu) == bdmvkit_writer._menu_bytes(menu)


def test_a_video_not_analyzed_counts_as_long_as_it_may_last() -> None:
    menu = menu_plan(video_s=None, video_max_bps=AVCHD_MENU_VIDEO_BPS)
    assert menu_room(menu) == room(AVCHD_MENU_VIDEO_BPS, 600.0)


def test_the_estimate_from_the_model(sample_project: Project) -> None:
    main = sample_project.menus[0]
    assert video_menu_estimate(main, avchd=False) is None
    main.background = video_background(Path("loop.ts"), video_duration_ms=90_000)
    assert video_menu_estimate(main, avchd=False) == (360.0, room(MENU_VIDEO_BPS, 360.0))
    main.music = MenuMusic(path=Path("theme.mp3"), duration_ms=None)
    assert video_menu_estimate(main, avchd=False) is None  # the length of the clip is unknown
    main.clip_duration_ms = 30_000
    sound = bdmvkit_writer.AC3_STEREO_BPS
    assert video_menu_estimate(main, avchd=True) == (30.0, room(AVCHD_MENU_VIDEO_BPS + sound, 30.0))
