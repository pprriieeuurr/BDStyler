"""``--thumbnails`` of the qualification tool: a disc whose buttons show a picture of a video.

``tools/make_qualification_disc.py`` builds a disc whose buttons are boxes of colour with a text
(and a play sign where a button shows a video). With ``--thumbnails`` five buttons keep their texts
and their actions and show **the video** instead (since 2.1.0, **not tried on a player yet**): the
four buttons of the "Chapitres" menu show the movie one second after the start of their chapter,
the "Bonus" button of the main menu shows the bonus five seconds in. The picture is cut from the
video when the disc is compiled (``bdstyler.core.thumbnails``, before the menus are drawn), burned
in the background of the menu, and the same area of the three pictures of the button is
transparent. To tell the four strips of the movie apart, the tool burns a band across the middle
of its picture whose color is that of the chapter (``bdstyler.core.qualification_thumbnails``).

The software judge reads the first picture of the clip of each of the two menus (decoded by
ffmpeg), the pictures of the buttons of their pages (``bdstyler.diagnostics``, which shares nothing
with the writer), and the picture that each box must show, cut straight from the video with
ffmpeg and not with the code of the application. ``bdstyler.core.qualification_thumbnails``
compares them. The compilation must also have got the five pictures and announced the experiment.
The sheet adds checklist T of ``docs/QUALIFICATION.md``. The project is
``bdstyler.core.qualification``'s.
"""

from __future__ import annotations

import argparse
import itertools
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from qualification_support import Check, QualificationError, tool

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import qualification as q
from bdstyler.core import qualification_thumbnails as shots
from bdstyler.core.pipeline import RenderAssets
from bdstyler.core.thumbnails import (
    ThumbnailBatch,
    extract_thumbnails,
    thumbnail_warnings,
    with_frames,
)
from bdstyler.diagnostics import bdparse, ig_pictures
from bdstyler.models import Project
from bdstyler.tasks import TaskContext

#: Checklist of a disc made with ``--thumbnails``, after the others.
START, END = "<!-- thumbnails -->", "<!-- /thumbnails -->"
#: The three states of a button in the page of the stream, in the order of the judge's pictures.
STATES = ("normal", "selected", "activated")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--thumbnails",
        action="store_true",
        help="five buttons show a picture of a video: the four of the 'Chapitres' menu the movie"
        " at their chapter, 'Bonus' the bonus; the picture is burned in the background of the menu"
        " and the button is transparent over it (since 2.1.0, not tried on a player yet); not with"
        " --copy, --music, --interlaced, --fields, --cadence, --keep-audio, --loudness,"
        " --subtitle-look, --bitmap-subtitles, --subtitle-formats, --image-buttons or"
        " --video-format 720",
    )


def selected(args: argparse.Namespace) -> bool:
    """Whether the disc of the thumbnails is asked for."""
    return bool(args.thumbnails)


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--thumbnails`` and another option cannot be asked together, else ``None``."""
    if not selected(args):
        return None
    asked = [
        f"--{name.replace('_', '-')}"
        for name in ("copy", "music", "interlaced", "fields", "keep_audio", "loudness")
        if getattr(args, name)
    ]
    if args.cadence:
        asked.append("--cadence")
    if args.subtitle_look:
        asked.append("--subtitle-look")
    if args.bitmap_subtitles:
        asked.append("--bitmap-subtitles")
    if args.subtitle_formats:
        asked.append("--subtitle-formats")
    if args.video_format != "1080":
        asked.append(f"--video-format {args.video_format}")
    if args.image_buttons:
        asked.append("--image-buttons")
    if asked:
        return (
            f"--thumbnails does not go with {asked[0]}: five buttons of this disc show a video,"
            " and this disc must be tried alone."
        )
    return None


# --------------------------------------------------------------------------- #
# The media and the project
# --------------------------------------------------------------------------- #
def with_bands(graph: str, chapters: Sequence[int], seconds: int) -> str:
    """The lavfi graph of the movie ``graph`` with, right after its source and under its texts, a
    band across the middle of the picture whose color is that of the chapter being played."""
    source, _, texts = graph.partition(",")
    top, height = shots.BAND_ROWS
    bands = [
        f"drawbox=x=0:y={top}:w=iw:h={height}:color=0x{red:02X}{green:02X}{blue:02X}:t=fill"
        f":enable='between(t,{start},{end})'"
        for (start, end), (red, green, blue) in zip(
            itertools.pairwise([*chapters, seconds]), shots.BAND_COLOURS, strict=True
        )
    ]
    return ",".join([source, *bands, texts])


def configure(project: Project) -> None:
    """Makes the five buttons show their video (``bdstyler.core.qualification_thumbnails``);
    ``QualificationError`` if the project is not the plain disc of this tool."""
    try:
        shots.configure(project)
    except ValueError as exc:
        raise QualificationError(str(exc)) from exc


def burned(
    project: Project, render_assets: RenderAssets, asked: bool
) -> tuple[RenderAssets, ThumbnailBatch | None]:
    """The renderer of the menus, that burns the pictures of the videos if ``asked``, and the batch
    that got them (cut before the menus are drawn, with its progress and what it found on the way
    written out). Not asked: the renderer as it is, and no batch."""
    if not asked:
        return render_assets, None

    def progress(message: str, fraction: float) -> None:
        print(f"  {fraction:6.1%}  {message}", flush=True)

    batch = extract_thumbnails(project, context=TaskContext(progress=progress))
    for warning in batch.warnings:
        print(f"  ⚠ {warning}")
    print(f"  {batch.log_line()}", flush=True)
    return with_frames(render_assets, batch), batch


# --------------------------------------------------------------------------- #
# Reading the clips back
# --------------------------------------------------------------------------- #
def _rgba(command: list[str], size: tuple[int, int], what: str) -> shots.Picture:
    """The picture that ``ffmpeg`` writes with ``command`` (its last argument is the output)."""
    done = subprocess.run(
        [tool("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", *command, "-frames:v", "1",
         "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
        capture_output=True, timeout=300, check=False,
    )  # fmt: skip
    if done.returncode != 0 or len(done.stdout) != 4 * size[0] * size[1]:
        detail = done.stderr.decode("utf-8", errors="replace").strip()[-300:]
        raise QualificationError(f"ffmpeg did not give {what}: {detail or 'wrong size'}")
    return shots.Picture(size[0], size[1], done.stdout)


def expected_picture(video: Path, second: int) -> shots.Picture:
    """What a box must show: the picture of ``video`` at ``second``, scaled to cover the box and
    cropped in the middle, cut by ffmpeg alone (nothing of the application)."""
    width, height = shots.BOX_SIZE
    graph = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
    return _rgba(
        ["-ss", str(second), "-i", str(video), "-vf", graph], shots.BOX_SIZE, str(video.name)
    )


def first_picture(clip: Path, size: tuple[int, int]) -> shots.Picture:
    """The first picture of ``clip``, as ffmpeg decodes it, with the colors the stream announces."""
    return _rgba(["-i", str(clip)], size, f"the first picture of {clip.name}")


def read_page(clip: Path, size: tuple[int, int]) -> shots.Page:
    """The first page of the menu stream of ``clip`` (its buttons, where they stand and their
    pictures, decoded by ``bdstyler.diagnostics``) and the first picture of the clip, of ``size``;
    ``QualificationError`` if the stream cannot be read."""
    try:
        segments = bdparse.read_m2ts(clip)["ig_segments"]
        summary = bdparse.summarize_ig(segments)
        page = summary["ics"]["pages"][0]
        shown = ig_pictures.pictures(segments, page["palette_id"])
        buttons = tuple(
            shots.Placed(button["x"], button["y"], _pictures_of(button, shown))
            for group in page["bogs"]
            for button in group["buttons"]
        )
        palettes = summary["palettes"]
        entries = max((palette["entries"] for palette in palettes), default=0)
        highest = max((palette["max_index"] or 0 for palette in palettes), default=0)
    except (bdparse.ParseError, ValueError, KeyError, IndexError, TypeError, OSError) as exc:
        raise QualificationError(f"the menu stream of {clip.name} cannot be read: {exc!r}") from exc
    return shots.Page(first_picture(clip, size), buttons, entries, highest)


def _pictures_of(button: dict[str, Any], shown: dict[int, Any]) -> shots.Pictures:
    """The pictures of the three states of ``button`` (the page's object ids, then ``shown``)."""
    normal, selected, activated = (
        shots.Picture(found.width, found.height, found.rgba)
        for found in (shown[button[state]["start"]] for state in STATES)
    )
    return normal, selected, activated


# --------------------------------------------------------------------------- #
# The checks
# --------------------------------------------------------------------------- #
def check_batch(batch: ThumbnailBatch | None) -> Check:
    """The compilation got the picture of each of the five buttons before it drew the menus, and
    none keeps the play sign nor left a sentence behind."""
    found = 0 if batch is None else batch.extracted
    kept = 0 if batch is None else batch.kept
    said = 0 if batch is None else len(batch.warnings)
    return Check(
        f"the pictures of the {len(shots.SPOTS)} videos were got before the menus were drawn, none "
        "kept with the play sign",
        found == len(shots.SPOTS) and kept == 0 and said == 0,
        f"{found} got, {kept} kept with the play sign, {said} warning(s)",
    )


def check_announced(project: Project, warnings: Sequence[str]) -> Check:
    """The compilation announced, once, that a picture burned in a menu is experimental (the one
    sentence about the thumbnails that ``core.pipeline.assess`` has for this project)."""
    wanted = thumbnail_warnings(project)
    return Check(
        "the compilation says once that the thumbnails are experimental",
        len(wanted) == 1 and warnings.count(wanted[0]) == 1,
        f"{len(wanted)} sentence(s) about the thumbnails, "
        f"{sum(warnings.count(sentence) for sentence in wanted)} in the compilation's warnings",
    )


def checks(
    plan: DiscPlan,
    warnings: Sequence[str],
    stream_dir: Path,
    sources: q.QualificationSources,
    spec: q.QualificationSpec,
    batch: ThumbnailBatch | None,
    project: Project,
) -> list[Check]:
    """Every judge of the thumbnails that this disc adds: the first picture and the page of the
    clip of each of the two menus read back and judged against the pictures that their boxes must
    show, the batch of the pictures and the warning of the compilation."""
    found = [check_batch(batch), check_announced(project, warnings)]
    clips = [
        stream_dir / f"{plan.menu_title_number(plan.menus[number].number):05d}.m2ts"
        for number in (shots.MAIN, shots.CHAPTERS)
    ]
    videos = {shots.FILM: sources.film, shots.BONUS: sources.bonus}
    starts = spec.film_chapters
    try:
        pages = tuple(read_page(clip, plan.frame_size) for clip in clips)
        expected = tuple(
            expected_picture(videos[spot.video], shots.instant_s(spot, starts))
            for spot in shots.SPOTS
        )
    except QualificationError as exc:
        found.append(Check("the menus are read back", False, str(exc)))
        return found
    found.append(
        Check(
            "the menus are read back",
            True,
            f"{len(pages[0].buttons)} and {len(pages[1].buttons)} buttons",
        )
    )
    for verdict in shots.judge(shots.Reading(pages, expected)):
        found.append(Check(verdict.name, verdict.ok, verdict.detail))
    return found


def banner() -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--thumbnails``."""
    return [
        "> **Thumbnails** (`--thumbnails`, since 2.1.0, not tried on a player yet): five buttons"
        " keep their texts and their actions and show a picture of a video instead of the play"
        ' sign — the four of the "Chapitres" menu the movie one second after the start of their'
        " chapter (a band across the middle of the movie has the color of the chapter: red,"
        ' green, blue, yellow), "Bonus" of the main menu the bonus, the color bars. The picture'
        " is burned in the background of the menu and the button is transparent over it —"
        " checklist T at the end.",
        "",
    ]
