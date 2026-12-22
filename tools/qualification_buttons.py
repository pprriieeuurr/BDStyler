"""``--image-buttons`` of the qualification tool: a disc whose main menu shows pictures on its
buttons.

``tools/make_qualification_disc.py`` builds a disc whose buttons are boxes of colour with a text.
With ``--image-buttons`` the six buttons of the main menu keep their texts and their actions and
get a look each (since 2.1.0, **not tried on a player yet**): a picture for each of the three
states, one picture for the three states with a border of its own in each, a picture with
transparent parts in front of an opaque plate, a smooth picture of more colours than a palette
holds, a picture whose file does not exist (the button is burned as a plain box) and no picture.
The pictures are made here, with the formulas of ``bdstyler.core.qualification_buttons``, and
written as PNG files with the standard library alone: no file is shipped.

The software judge reads the written clip back with the code of ``bdstyler.diagnostics`` (which
shares nothing with the writer): the run-length coded objects of the menu's stream and its
palettes, laid over black and over white as a viewer sees them. ``bdstyler.core.
qualification_buttons`` measures them against what the formulas say each state must show. The
compilation must also say that the picture of the fifth button was not found. The sheet adds
checklist S of ``docs/QUALIFICATION.md``. The project is ``bdstyler.core.qualification``'s.
"""

from __future__ import annotations

import argparse
import struct
import zlib
from collections.abc import Sequence
from pathlib import Path

from qualification_support import Check, QualificationError

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import qualification_buttons as pictures
from bdstyler.diagnostics import bdparse, ig_pictures

#: Checklist of a disc made with ``--image-buttons``, after the others.
START, END = "<!-- image-buttons -->", "<!-- /image-buttons -->"
#: Where the pictures are written, in the folder of the media of the disc.
FOLDER = "images"
#: The three states of a button in the page of the stream, in the order of the judge's pictures.
STATES = ("normal", "selected", "activated")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--image-buttons",
        action="store_true",
        help="pictures on the six buttons of the main menu: one for each state, one shared with a"
        " border of its own in each state, one with transparent parts on a plate, a smooth one of"
        " many colors, one that is not found and none (since 2.1.0, not tried on a player yet);"
        " not with --copy, --music, --interlaced, --fields, --cadence, --keep-audio, --loudness,"
        " --subtitle-look, --bitmap-subtitles, --subtitle-formats or --video-format 720",
    )


def selected(args: argparse.Namespace) -> bool:
    """Whether the disc of the picture buttons is asked for."""
    return bool(args.image_buttons)


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--image-buttons`` and another option cannot be asked together, else ``None``."""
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
    if asked:
        return (
            f"--image-buttons does not go with {asked[0]}: the buttons of the main menu of this"
            " disc show pictures, and this disc must be tried alone."
        )
    return None


# --------------------------------------------------------------------------- #
# The media
# --------------------------------------------------------------------------- #
def png(width: int, height: int, rgba: bytes) -> bytes:
    """A PNG file of the picture (8 bits, RGBA, rows unfiltered, not interlaced): the same bytes
    for the same picture, with the standard library alone."""
    if len(rgba) != 4 * width * height:
        raise ValueError(f"{len(rgba)} bytes for a picture of {width} × {height} pixels")

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    stride = 4 * width
    rows = b"".join(b"\x00" + rgba[start : start + stride] for start in range(0, len(rgba), stride))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows, 9))
        + chunk(b"IEND", b"")
    )


def write_sources(folder: Path) -> Path:
    """Writes the pictures of the buttons in ``folder / FOLDER`` (the one of the fifth button is
    not written: it is the picture that is not there) and returns that folder."""
    where = folder / FOLDER
    where.mkdir(parents=True, exist_ok=True)
    width, height = pictures.SIZE
    for name in pictures.PICTURES:
        (where / name).write_bytes(png(width, height, pictures.render(name)))
    return where


# --------------------------------------------------------------------------- #
# Reading the clip back
# --------------------------------------------------------------------------- #
def read_page(clip: Path) -> pictures.Reading:
    """The pictures of the buttons of the first page of the menu stream of ``clip``, decoded by
    ``bdstyler.diagnostics``; ``QualificationError`` if the stream cannot be read."""
    try:
        segments = bdparse.read_m2ts(clip)["ig_segments"]
        summary = bdparse.summarize_ig(segments)
        page = summary["ics"]["pages"][0]
        shown = ig_pictures.pictures(segments, page["palette_id"])
        written = [button for group in page["bogs"] for button in group["buttons"]]
        buttons = tuple(
            tuple(
                pictures.Picture(
                    shown[ids[state]["start"]].width,
                    shown[ids[state]["start"]].height,
                    shown[ids[state]["start"]].rgba,
                )
                for state in STATES
            )
            for ids in written
        )
        palettes = summary["palettes"]
        entries = max((palette["entries"] for palette in palettes), default=0)
        highest = max((palette["max_index"] or 0 for palette in palettes), default=0)
    except (bdparse.ParseError, ValueError, KeyError, IndexError, TypeError, OSError) as exc:
        raise QualificationError(f"the menu stream of {clip.name} cannot be read: {exc!r}") from exc
    return pictures.Reading(buttons, entries, highest)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- #
# The checks
# --------------------------------------------------------------------------- #
def check_announced(warnings: Sequence[str]) -> Check:
    """The compilation says, once, that the picture of the fifth button is not found, and names
    none of the pictures that are there (by their file names, in whatever language it speaks)."""
    missing = pictures.LOOKS[4]
    found = [w for w in warnings if pictures.ABSENT in w and missing.label in w]
    others = [w for w in warnings if any(name in w for name in pictures.PICTURES)]
    return Check(
        "the compilation says that the picture of button 5 is not found, and no other",
        len(found) == 1 and not others,
        f"{len(found)} warning(s) for {pictures.ABSENT}"
        + (f", {len(others)} for the other pictures" if others else ""),
    )


def checks(plan: DiscPlan, warnings: Sequence[str], stream_dir: Path) -> list[Check]:
    """Every judge of the picture buttons that this disc adds: the pictures of the main menu read
    back from its clip and judged against the formulas, and the warning of the compilation."""
    clip = stream_dir / f"{plan.menu_title_number(plan.menus[0].number):05d}.m2ts"
    try:
        reading = read_page(clip)
    except QualificationError as exc:
        found = [Check("the pictures of the main menu are read back", False, str(exc))]
    else:
        detail = f"{len(reading.buttons)} buttons, 3 states each"
        found = [Check("the pictures of the main menu are read back", True, detail)]
        found += [Check(*verdict) for verdict in pictures.judge(reading)]
    return [*found, check_announced(warnings)]


def banner() -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--image-buttons``."""
    return [
        "> **Pictures on the buttons** (`--image-buttons`, since 2.1.0, not tried on a player yet):"
        " the six buttons of the main menu keep their texts and their actions and show pictures"
        " that the tool makes with formulas: a picture for each state (button 1), one picture for"
        " the three states with a border of its own in each (2), a picture with transparent parts"
        " in front of a plate (3), a smooth picture of many colors (4), a picture that is not"
        " there, burned as a plain box (5) and no picture (6) — checklist S at the end.",
        "",
    ]
