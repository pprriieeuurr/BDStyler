"""Discs whose menus have a video behind them (since 2.8.0, issue #2), compiled in draft with the
real ffmpeg and bdmvkit (skipped if missing), in 1080 and in 720: how long the clips of the menus
last, that their pictures move without a stop where a video loops, that what the menu draws is over
them, that the color of the menu shows through and around the video, that only a menu with a music
has a sound, and the judges of ``bdstyler.diagnostics``.

The videos are those that have trouble in real use: a transport stream with B-frames (which
``-stream_loop`` hangs on as it is), a transparent GIF, a portrait video, one longer than the clip
and ones without sound.

This does NOT prove that a player reads them: no video menu of BDStyler has been tried on one.
"""

from __future__ import annotations

import itertools
import json
import math
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core.media_import import menu_video
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.video_format import apply_video_format
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media, probe_sound
from bdstyler.gui.menu_raster import render_menu_assets, render_video_overlay
from bdstyler.models import (
    FPS_23_976,
    FPS_50,
    Action,
    ActionKind,
    Background,
    BackgroundKind,
    Button,
    FitMode,
    Menu,
    MenuMusic,
    Project,
    Rect,
    ShapeElement,
    TextElement,
    Title,
    VideoFormat,
)

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def _listed(option: str) -> str:
    assert FFMPEG is not None
    done = subprocess.run(
        [FFMPEG, "-hide_banner", option], capture_output=True, text=True, timeout=60, check=False
    )
    return done.stdout


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (FFMPEG and FFPROBE and "libx264" in _listed("-encoders")),
        reason="ffmpeg with libx264 required",
    ),
]

#: The color of every menu with a video.
COLOR = (0x33, 0x66, 0x99)


@dataclass(frozen=True)
class Clip:
    """What a menu of the test disc has behind it, and how long its clip is to last (s)."""

    name: str
    video: str
    rate: float  # pictures a second of the video
    seconds: float
    music: bool = False
    fit: FitMode = FitMode.COVER


MENUS = (
    Clip("Boucle", "loop.ts", 25, 8.0),  # 3 s, looped
    Clip("Musique", "longer.mp4", 30, 6.0, music=True),  # 8 s, read as it is
    Clip("GIF", "clear.gif", 10, 5.0),  # 2 s, looped, its left half transparent
    Clip("Portrait", "portrait.mp4", 24, 5.0, fit=FitMode.CONTAIN),  # 2 s, looped
)


def _ffmpeg(*arguments: str) -> None:
    assert FFMPEG is not None
    command = [FFMPEG, "-hide_banner", "-v", "error", "-y", *arguments]
    subprocess.run(command, check=True, capture_output=True, timeout=300)


def _media(root: Path) -> None:
    def pictures(size: str, rate: int, seconds: int) -> list[str]:
        return ["-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}:duration={seconds}"]

    def sound(seconds: int, frequency: int = 440) -> list[str]:
        source = f"sine=frequency={frequency}:sample_rate=48000:duration={seconds}"
        return ["-f", "lavfi", "-i", source]

    h264 = ["-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p"]
    _ffmpeg(*pictures("640x360", 24, 2), *sound(2), *h264, "-c:a", "ac3", str(root / "film.mkv"))
    _ffmpeg(
        *pictures("1280x720", 25, 3), *sound(3), *h264, "-bf", "3", "-c:a", "aac",
        "-f", "mpegts", str(root / "loop.ts"),
    )  # fmt: skip
    _ffmpeg(*pictures("640x360", 30, 8), *sound(8), *h264, "-c:a", "aac", str(root / "longer.mp4"))
    _ffmpeg(*pictures("360x640", 24, 2), *h264, str(root / "portrait.mp4"))
    clear = (
        "[0:v]format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='if(lt(X,160),0,255)',"
        "split[a][b];[a]palettegen=reserve_transparent=1[p];[b][p]paletteuse=alpha_threshold=128"
    )
    _ffmpeg(
        *pictures("320x180", 10, 2), "-filter_complex", clear, "-gifflags", "-transdiff",
        str(root / "clear.gif"),
    )  # fmt: skip
    _ffmpeg(*sound(2, 660), "-ac", "2", str(root / "music.wav"))


def _project(root: Path, video_format: VideoFormat) -> Project:
    project = Project.new("Menus vidéo")
    if video_format is VideoFormat.HD_720:
        apply_video_format(project, video_format)
        project.disc.frame_rate = FPS_50
    else:
        project.disc.frame_rate = FPS_23_976
    title = Title(name="Film", source_path=root / "film.mkv", media=probe_media(root / "film.mkv"))
    project.add_title(title)
    scale = video_format.size[0] / 1920

    def box(x: int, y: int, width: int, height: int) -> Rect:
        return Rect(*(round(value * scale) for value in (x, y, width, height)))

    main = project.menus[0]
    main.name = MENUS[0].name
    menus = [main] + [Menu(name=clip.name, resolution=main.resolution) for clip in MENUS[1:]]
    for menu in menus[1:]:
        project.add_menu(menu)
    for clip, menu in zip(MENUS, menus, strict=True):
        video = root / clip.video
        menu.background = Background(
            kind=BackgroundKind.VIDEO,
            color="#{:02X}{:02X}{:02X}FF".format(*COLOR),
            video_path=video,
            video_duration_ms=menu_video(video),
            fit=clip.fit,
        )
        menu.clip_duration_ms = round(clip.seconds * 1000)
        if clip.music:
            music = root / "music.wav"
            menu.music = MenuMusic(path=music, duration_ms=probe_sound(music).duration_ms)
        menu.elements.append(
            ShapeElement(name="bandeau", rect=box(0, 0, 1920, 240), fill="#202020FF")
        )
        menu.elements.append(TextElement(name="titre", rect=box(160, 80, 900, 140), text=clip.name))
        others = [other for other in menus if other is not menu]
        for k, other in enumerate(others):
            menu.elements.append(
                Button(
                    id=f"{menu.name}-{other.name}",
                    label=other.name,
                    rect=box(1300, 500 + 150 * k, 480, 110),
                    actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=other.id)],
                )
            )
    main.elements.append(
        Button(
            id="play",
            label="Lire le film",
            rect=box(160, 800, 480, 110),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
    )
    return project


@dataclass(frozen=True)
class Made:
    project: Project
    plan: DiscPlan
    folder: Path

    @property
    def size(self) -> tuple[int, int]:
        return self.project.disc.video_format.size

    @property
    def rate(self) -> float:
        return self.project.disc.frame_rate.value

    def clip(self, name: str) -> Path:
        number = len(self.plan.titles) + 1 + [clip.name for clip in MENUS].index(name)
        return self.folder / "BDMV" / "STREAM" / f"{number:05d}.m2ts"


@pytest.fixture(scope="module", params=[VideoFormat.HD_1080, VideoFormat.HD_720], ids=str)
def made(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory, qapp: QApplication
) -> Made:
    root = tmp_path_factory.mktemp("video-menus")
    _media(root)
    project = _project(root, request.param)
    folder = root / "disc"
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return Made(project, job.plan, folder)


def _streams(clip: Path) -> list[dict[str, Any]]:
    assert FFPROBE is not None
    done = subprocess.run(
        [FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(clip)],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    found = json.loads(done.stdout)
    return [{**stream, "format": found["format"]} for stream in found["streams"]]


@pytest.mark.parametrize("clip", MENUS, ids=lambda clip: clip.name)
def test_each_menu_clip_lasts_what_was_chosen_with_sound_only_with_music(
    made: Made, clip: Clip
) -> None:
    streams = _streams(made.clip(clip.name))
    (video,) = [s for s in streams if s["codec_type"] == "video"]
    assert (video["codec_name"], video["width"], video["height"]) == ("h264", *made.size)
    assert video.get("field_order", "progressive") == "progressive"
    assert float(video["format"]["duration"]) == pytest.approx(clip.seconds, abs=0.15)
    sound = [(s["codec_name"], s["channels"]) for s in streams if s["codec_type"] == "audio"]
    assert sound == ([("ac3", 2)] if clip.music else [])


def _frames(clip: Path, *, size: str, pixel_format: str = "gray") -> list[bytes]:
    """Every picture of the video of ``clip``, scaled to ``size``."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-v", "error", "-i", str(clip), "-map", "0:v:0",
        "-vf", f"scale={size.replace('x', ':')}", "-fps_mode", "passthrough",
        "-pix_fmt", pixel_format, "-f", "rawvideo", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, check=True, timeout=300)
    width, height = map(int, size.split("x"))
    length = width * height * (3 if pixel_format == "rgb24" else 1)
    return [done.stdout[k : k + length] for k in range(0, len(done.stdout), length)]


def _changed(first: bytes, second: bytes) -> int:
    return sum(1 for a, b in zip(first, second, strict=True) if abs(a - b) > 24)


@pytest.mark.parametrize("clip", MENUS, ids=lambda clip: clip.name)
def test_the_picture_moves_without_a_stop(made: Made, clip: Clip) -> None:
    """A freeze where the video starts again would show as a long run of the same picture; a video
    of fewer pictures a second than the disc shows each a few times."""
    frames = _frames(made.clip(clip.name), size="320x180")
    assert len(frames) == pytest.approx(clip.seconds * made.rate, abs=2)
    still = longest = 0
    for first, second in itertools.pairwise(frames):
        still = still + 1 if _changed(first, second) == 0 else 0
        longest = max(longest, still)
    assert longest <= math.ceil(made.rate / clip.rate), longest


def test_a_looped_video_starts_again_after_each_of_its_lengths(made: Made) -> None:
    frames = _frames(made.clip("Boucle"), size="320x180")
    period = round(3 * made.rate)  # the 3 s of the video, in pictures of the disc
    assert len(frames) > 2 * period
    for start in (0, period // 3, period // 2):
        again = [_changed(frames[start], frames[start + k * period]) for k in (1, 2)]
        moved = _changed(frames[start], frames[start + period // 2])
        assert max(again) < moved / 10, (start, again, moved)


@pytest.mark.parametrize("clip", MENUS, ids=lambda clip: clip.name)
def test_what_the_menu_draws_is_over_the_video(made: Made, clip: Clip) -> None:
    menu = next(menu for menu in made.project.menus if menu.name == clip.name)
    overlay = render_video_overlay(menu).convertToFormat(QImage.Format.Format_RGBA8888)
    drawn = bytes(overlay.constBits())
    width, height = made.size
    frames = _frames(made.clip(clip.name), size=f"{width}x{height}", pixel_format="rgb24")
    picture = frames[len(frames) // 2]
    opaque = [at for at in range(0, width * height, 3) if drawn[4 * at + 3] >= 250]

    def luma(data: bytes, at: int) -> float:
        return 0.2126 * data[at] + 0.7152 * data[at + 1] + 0.0722 * data[at + 2]

    differing = sum(abs(luma(drawn, 4 * at) - luma(picture, 3 * at)) > 40 for at in opaque)
    assert len(opaque) > 500 and differing < len(opaque) // 20, (differing, len(opaque))


@pytest.mark.parametrize(
    ("name", "x"),
    [("GIF", 0.25), ("Portrait", 0.1)],  # its transparent half; beside a narrow video
)
def test_the_color_of_the_menu_shows_where_the_video_does_not(
    made: Made, name: str, x: float
) -> None:
    width, height = made.size
    frames = _frames(made.clip(name), size=f"{width}x{height}", pixel_format="rgb24")
    at = 3 * (int(height * 0.55) * width + int(width * x))
    found = tuple(frames[len(frames) // 2][at : at + 3])
    assert all(abs(value - want) <= 8 for value, want in zip(found, COLOR, strict=True)), found


def test_the_disc_does_what_the_plan_asks(made: Made) -> None:
    expected = expectations_from_plan(made.plan)
    assert semantics.failures(semantics.check_disc(expected, bdparse.read_disc(made.folder))) == []
