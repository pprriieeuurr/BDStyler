"""``--video-menu`` of the qualification tool: a disc whose main menu plays a video.

``tools/make_qualification_disc.py`` builds a disc whose menus are still pictures (with
``--music``, the main one has a sound). With ``--video-menu`` a **video plays behind the main
menu**, again and again (since 2.8.0, experimental, **not tried on a player yet**): a white bar
crossing the screen once per loop, color patches with their names and the elapsed time of the
video, which returns to zero at each loop. The clip of the menu holds the video as many times in
a row as it takes (5 minutes), with the texts and frames of the menu drawn over every picture, then
the player starts it again. ``--music`` may be added: the menu then has its sound too.

The software checks read the clip of the main menu back: how long it lasts, that the picture moves
without a stop where the video loops, and that what the menu draws over it is there. The sheet adds
checklist X of ``docs/QUALIFICATION.md``. The project is ``bdstyler.core.qualification``'s. The
disc is one experiment at a time: the option goes with ``--music`` and no other.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

from PySide6.QtGui import QImage
from qualification_support import FPS, Check, QualificationError, drawtext, run, tool

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import media_import
from bdstyler.core import qualification as q
from bdstyler.gui.menu_raster import render_video_overlay
from bdstyler.models import BackgroundKind, Project

#: Checklist of a disc made with ``--video-menu``, after the others.
START, END = "<!-- video-menu -->", "<!-- /video-menu -->"
#: Frames of the video (at 23.976 a second): 10 s, 2 s with ``--quick``. The bar crosses the
#: width once in that many, so that the video loops without a jump of its own.
FRAMES, QUICK_FRAMES = 240, 48
WIDTH, HEIGHT = 1920, 1080
BAR = 40  # width of the white bar (px)
#: The patches, left to right, below the buttons: their names are written under them.
PATCHES = (
    ("Rouge", "0xFF0000"),
    ("Vert", "0x00FF00"),
    ("Bleu", "0x0000FF"),
    ("Blanc", "0xFFFFFF"),
    ("Gris", "0x808080"),
    ("Noir", "0x000000"),
)
#: The options that this disc is not made with, in the order that a refusal looks at them.
NOT_WITH = (
    "copy",
    "interlaced",
    "fields",
    "cadence",
    "keep_audio",
    "loudness",
    "subtitle_look",
    "bitmap_subtitles",
    "subtitle_formats",
    "popup",
    "image_buttons",
    "thumbnails",
    "chapter_menus",
)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--video-menu",
        action="store_true",
        help="a video plays behind the main menu, again and again (since 2.8.0, experimental, not"
        " tried on a player yet); goes with --music and with no other option",
    )


def selected(args: argparse.Namespace) -> bool:
    return bool(args.video_menu)


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--video-menu`` and another option cannot be asked together, else ``None``."""
    if not selected(args):
        return None
    asked = [f"--{name.replace('_', '-')}" for name in NOT_WITH if getattr(args, name)]
    if args.video_format != "1080":
        asked.append(f"--video-format {args.video_format}")
    if asked:
        return (
            f"--video-menu does not go with {asked[0]}: a video behind a menu is an experiment by"
            " itself, and this disc must be tried alone (it can have the music: --music)."
        )
    return None


def frames_of(spec: q.QualificationSpec) -> int:
    return QUICK_FRAMES if spec is q.QUICK else FRAMES


# --------------------------------------------------------------------------- #
# The video and the menu that plays it
# --------------------------------------------------------------------------- #
def make_source(folder: Path, font: Path, spec: q.QualificationSpec) -> Path:
    """The video behind the main menu, made in ``folder`` (H.264 in MP4, as a user's would be)."""
    frames = frames_of(spec)
    layers = [f"color=c=0x1B2A41:size={WIDTH}x{HEIGHT}:rate={FPS}"]
    (folder / "boucle.txt").write_text("Boucle : %{pts:hms}", encoding="utf-8")
    layers.append(drawtext("boucle.txt", 44, "1150", "800"))
    for index, (name, color) in enumerate(PATCHES):
        left = 100 + index * 120
        (folder / f"pastille{index}.txt").write_text(name, encoding="utf-8")
        layers.append(f"drawbox=x={left}:y=790:w=100:h=100:color={color}:t=fill")
        layers.append(drawtext(f"pastille{index}.txt", 28, str(left), "900"))
    graph = (
        ",".join(layers)
        + f"[fond];color=c=white:size={BAR}x{HEIGHT}:rate={FPS}[barre];"
        # by the time of the picture, not by overlay's n, which counts from 1 in some versions
        + f"[fond][barre]overlay=x='floor(t*{FPS}+0.5)*{WIDTH // frames}':y=0,format=yuv420p[v]"
    )
    source = folder / "fond_menu.mp4"
    shutil.copyfile(font, folder / "police.ttf")
    try:
        run(
            [
                tool("ffmpeg"), "-hide_banner", "-v", "error", "-y", "-filter_complex", graph,
                "-map", "[v]", "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "18", source.name,
            ],
            cwd=folder,
        )  # fmt: skip
    finally:
        (folder / "police.ttf").unlink()
    return source


def configure(project: Project, source: Path) -> None:
    """``source`` behind the main menu of the disc, with its length, as the application sets it."""
    main = project.menus[0]
    main.background = replace(
        main.background,
        kind=BackgroundKind.VIDEO,
        video_path=source,
        video_duration_ms=media_import.menu_video(source),
    )


# --------------------------------------------------------------------------- #
# The checks
# --------------------------------------------------------------------------- #
def pictures(clip: Path, numbers: list[int], pixel_format: str) -> list[bytes]:
    """The pictures ``numbers`` (in order) of the video of ``clip``, as ffmpeg decodes them."""
    wanted = "+".join(f"eq(n,{number})" for number in numbers)
    command = [
        tool("ffmpeg"), "-hide_banner", "-v", "error", "-i", str(clip), "-map", "0:v:0",
        "-vf", f"select='{wanted}'", "-fps_mode", "passthrough", "-frames:v", str(len(numbers)),
        "-pix_fmt", pixel_format, "-f", "rawvideo", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, timeout=900, check=False)
    size = WIDTH * HEIGHT * (3 if pixel_format == "rgb24" else 1)
    if done.returncode != 0 or len(done.stdout) != size * len(numbers):
        raise QualificationError(f"the pictures of {clip.name} cannot be read back")
    return [done.stdout[k * size : (k + 1) * size] for k in range(len(numbers))]


def changed(first: bytes, second: bytes) -> int:
    """How many pixels of two gray pictures differ clearly: what moved, not the encoder's noise."""
    return sum(1 for a, b in zip(first, second, strict=True) if abs(a - b) > 48)


def check_motion(clip: Path, frames: int) -> list[Check]:
    """The picture moves, goes on across the join of the loop, and repeats a loop later."""
    step, join = frames // 4, [frames - 2, frames - 1, frames, frames + 1]
    numbers = [0, step, *join, frames + step]
    found = dict(zip(numbers, pictures(clip, numbers, "gray"), strict=True))
    moved = changed(found[0], found[step])
    joins = [changed(found[a], found[a + 1]) for a in join[:-1]]
    again = [changed(found[0], found[frames]), changed(found[step], found[frames + step])]
    least = 4000  # the bar alone moves more than 10 000 pixels from one picture to the next
    return [
        Check(f"{clip.name} (main menu): the picture moves", moved > least, f"{moved} pixels"),
        Check(
            f"{clip.name} (main menu): no stop where the video loops",
            all(count > least for count in joins),
            "pixels changed from picture to picture: " + ", ".join(map(str, joins)),
        ),
        Check(
            f"{clip.name} (main menu): the same picture one loop later",
            all(count < moved // 10 for count in again),
            "pixels changed: " + ", ".join(map(str, again)),
        ),
    ]


def check_overlay(clip: Path, project: Project, frames: int) -> Check:
    """The opaque pixels of what the menu draws over its video are those of the clip."""
    overlay = render_video_overlay(project.menus[0]).convertToFormat(QImage.Format.Format_RGBA8888)
    drawn = bytes(overlay.constBits())
    (picture,) = pictures(clip, [frames // 4], "rgb24")
    opaque = differing = 0
    for y in range(0, HEIGHT, 4):
        for x in range(0, WIDTH, 4):
            at = y * WIDTH + x
            if drawn[4 * at + 3] < 250:
                continue
            opaque += 1
            want = _luma(drawn, 4 * at)
            differing += abs(_luma(picture, 3 * at) - want) > 32
    return Check(
        f"{clip.name} (main menu): what the menu draws is over the video",
        opaque > 500 and differing < opaque // 50,
        f"{differing} of {opaque} opaque pixels differ",
    )


def _luma(data: bytes, at: int) -> float:
    return 0.2126 * data[at] + 0.7152 * data[at + 1] + 0.0722 * data[at + 2]


def checks(
    plan: DiscPlan, stream_dir: Path, project: Project, spec: q.QualificationSpec
) -> list[Check]:
    """The clip of the main menu (the menus follow the titles), read back."""
    clip = stream_dir / f"{len(plan.titles) + 1:05d}.m2ts"
    estimate = bdmvkit_writer.video_menu_estimate(project.menus[0], avchd=False)
    assert estimate is not None
    seconds = estimate[0]
    length = float(
        run(
            [
                tool("ffprobe"), "-v", "error", "-show_entries", "format=duration",
                "-of", "default=nokey=1:noprint_wrappers=1", str(clip),
            ]
        ).strip()
        or 0
    )  # fmt: skip
    frames = frames_of(spec)
    return [
        Check(
            f"{clip.name} (main menu): {seconds:.1f} s long",
            abs(length - seconds) <= 0.2,
            f"{length:.2f} s",
        ),
        *check_motion(clip, frames),
        check_overlay(clip, project, frames),
    ]


def banner(spec: q.QualificationSpec, music: bool) -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--video-menu``."""
    seconds = frames_of(spec) * 1001 / 24000
    sound = " with the music of `--music`" if music else ", without sound"
    return [
        "> **Video behind the main menu** (`--video-menu`, since 2.8.0, experimental, not tried on"
        f" a player yet): a video of {seconds:.0f} s plays behind the menu{sound}, again and"
        " again — a white bar crosses the screen, color patches with their names and the elapsed"
        " time of the video, which returns to zero at each loop — checklist X at the end.",
        "",
    ]
