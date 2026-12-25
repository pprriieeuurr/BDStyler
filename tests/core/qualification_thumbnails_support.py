"""What the tests of the frames in the buttons of the qualification disc share: the project of the
disc, and what the clips of its two menus hold when a writer does everything right, made without
Qt and without ffmpeg, read as the tool reads them.

The background of a menu is a whole 1920 x 1080 picture with each frame laid in its box; a picture
of a button is a whole 620 x 110 picture (its fill, its border, the hole over its box where it shows
a video); the tests change what they want of it. The look of a button is written out here (the
colors and widths of ``ButtonStyle()``, which a test of ``test_qualification_thumbnails.py`` pins),
so that nothing here leans on what the judge says.
"""

from __future__ import annotations

from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any

from bdstyler.core import qualification as q
from bdstyler.core import qualification_thumbnails as shots
from bdstyler.models import FPS_23_976, Project

from .qualification_support import make_sources, media

__all__ = [
    "BACKGROUND",
    "COLUMNS",
    "FILLS",
    "RINGS",
    "ROWS",
    "frame_of",
    "ideal",
    "ideal_reading",
    "laid",
    "pages_of",
    "project_of",
    "sources_in",
    "with_pixels",
]

Picture = shots.Picture
#: The color of the menu behind the buttons, opaque.
BACKGROUND = (8, 12, 20, 255)
#: The fill, the border (color, width) of the three states, written out (``ButtonStyle()``).
FILLS = ((31, 41, 55, 204), (37, 99, 235, 230), (245, 158, 11, 242))
RINGS = (((75, 85, 99, 255), 2), ((251, 191, 36, 255), 4), ((255, 255, 255, 255), 4))
#: Where the buttons of the two menus stand (``core/qualification.py``): two columns of rows.
COLUMNS = (240, 1060)
ROWS = (330, 480, 630)
SCREEN = (1920, 1080)


def sources_in(folder: Path) -> q.QualificationSources:
    """The sources of the tool (its subtitle files written), without the source of a cadence."""
    return replace(make_sources(folder), cadence=None)


def project_of(sources: q.QualificationSources, *, configured: bool = True) -> Project:
    """The project of the plain disc, with its five buttons that show a video unless ``configured``
    is false (a disc made without the option)."""
    project = q.build_project(sources, **media(sources, FPS_23_976))
    if configured:
        shots.configure(project)
    return project


def frame_of(colour: tuple[int, int, int], *, bars: bool = False) -> Picture:
    """A picture of the size of a box, of one color; ``bars``: white and black stripes of 75
    pixels, as a stand-in for the bonus."""
    width, height = shots.BOX_SIZE
    if bars:
        row = b"".join(
            bytes((255, 255, 255, 255) if (x // 75) % 2 else (0, 0, 0, 255)) for x in range(width)
        )
    else:
        row = bytes((*colour, 255)) * width
    return Picture(width, height, row * height)


def spot_frames() -> tuple[Picture, ...]:
    """What each of the five spots must show: a band color for each chapter, the bars for the bonus.
    They are far apart, as the real ones are (43 levels at least)."""
    return (
        *(frame_of(colour) for colour in shots.BAND_COLOURS),
        frame_of((0, 0, 0), bars=True),
    )


@cache
def ideal(state: int, hole: bool) -> Picture:
    """What a writer that does everything right gives for a button in ``state``: the fill, the
    border of its color and width over it, the hole (clear) over the box if ``hole``."""
    width, height = shots.SIZE
    fill = bytes(FILLS[state])
    ring, thick = RINGS[state]
    pixels = bytearray()
    for y in range(height):
        row = bytearray()
        for x in range(width):
            edge = x < thick or x >= width - thick or y < thick or y >= height - thick
            row += bytes(ring) if edge else fill
        pixels += row
    picture = Picture(width, height, bytes(pixels))
    if hole:
        left, top, right, bottom = shots.BOX
        changes = {(x, y): (0, 0, 0, 0) for y in range(top, bottom) for x in range(left, right)}
        picture = with_pixels(picture, changes)
    return picture


def with_pixels(
    picture: Picture, changes: dict[tuple[int, int], tuple[int, int, int, int]]
) -> Picture:
    """``picture`` with the pixels at (x, y) of ``changes`` replaced."""
    pixels = bytearray(picture.rgba)
    for (x, y), value in changes.items():
        start = (y * picture.width + x) * 4
        pixels[start : start + 4] = bytes(value)
    return Picture(picture.width, picture.height, bytes(pixels))


def laid(background: Picture, frame: Picture, left: int, top: int) -> Picture:
    """``background`` with ``frame`` laid on it, its top left corner at (``left``, ``top``)."""
    pixels = bytearray(background.rgba)
    for y in range(frame.height):
        start = ((top + y) * background.width + left) * 4
        pixels[start : start + frame.width * 4] = frame.rgba[
            y * frame.width * 4 : (y + 1) * frame.width * 4
        ]
    return Picture(background.width, background.height, bytes(pixels))


def position(menu: int, number: int) -> tuple[int, int]:
    """Where button ``number`` of ``menu`` stands: down the left column, then the right one. The
    five buttons of the "Chapitres" menu have 3 + 2, the six of the main menu 3 + 3."""
    return COLUMNS[number // 3], ROWS[number % 3]


def pages_of(frames: tuple[Picture, ...], *, holes: bool = True) -> tuple[shots.Page, shots.Page]:
    """The two pages of a disc made right: each frame in the background at the box of its button,
    the three pictures of the buttons that show one with a hole over it, the others plain."""
    shown = {(spot.menu, spot.button): number for number, spot in enumerate(shots.SPOTS)}
    pages = []
    for menu, count in shots.BUTTONS.items():
        background = Picture(*SCREEN, bytes(BACKGROUND) * (SCREEN[0] * SCREEN[1]))
        buttons = []
        for number in range(count):
            x, y = position(menu, number)
            hole = (menu, number) in shown
            if hole:
                left, top, _, _ = shots.BOX
                background = laid(background, frames[shown[menu, number]], x + left, y + top)
            states = (ideal(0, hole and holes), ideal(1, hole and holes), ideal(2, hole and holes))
            buttons.append(shots.Placed(x, y, states))
        pages.append(shots.Page(background, tuple(buttons), 255, 254))
    return pages[0], pages[1]


@cache
def made_right() -> shots.Reading:
    frames = spot_frames()
    return shots.Reading(pages_of(frames), frames)


def ideal_reading(**changes: Any) -> shots.Reading:
    """What the clips of a disc made right hold; ``changes`` replace fields of the reading."""
    return replace(made_right(), **changes)
