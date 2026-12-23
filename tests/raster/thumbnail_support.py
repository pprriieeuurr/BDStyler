"""The pictures of videos in the buttons, in the tests: frames made here (raw RGBA, no ffmpeg), the
buttons that show a video, the menus that hold them, and what a picture of a menu must be once a
frame is laid on it or a hole is made in it, worked out from the pixels alone.

A frame is what ``extract_frame`` gives (a ``Frame`` of 4 bytes a pixel); these are made at the
size of the box of their button, which is what the renderers are given.
"""

from __future__ import annotations

import copy
import functools
import math
import random
from collections.abc import Callable
from typing import NamedTuple

from bdstyler.core.thumbnail_area import Box, ProjectFrames, layout_of
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.models import (
    Button,
    ButtonState,
    ButtonStyle,
    Menu,
    MenuElement,
    Project,
    Rect,
    StateStyle,
)
from bdstyler.models.base import new_id

from .test_menus import project_with

Pixel = tuple[int, int, int, int]
#: The colour of the menus that ``project_with`` makes: no frame has it.
MENU_PIXEL: Pixel = (0x20, 0x30, 0x40, 255)
MENU_RGB = bytes(MENU_PIXEL[:3])
FrameMaker = Callable[[int, int], Frame]
#: Where a button is on its menu: neither at its corner nor at its edge. The box of a new button
#: is then 604 x 63, at (108, 84) on the menu.
PLACE = Rect(100, 80, 620, 110)
BOX_AT = (108, 84)


@functools.cache
def gradient(width: int, height: int) -> Frame:
    """A picture whose corners and edges have each their own colour: red grows to the right,
    green downwards, blue with the sum of both.
    """
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            red = x * 255 // max(width - 1, 1)
            green = y * 255 // max(height - 1, 1)
            pixels += bytes((red, green, (x + y) * 5 % 256, 255))
    return Frame(width, height, bytes(pixels))


@functools.cache
def photograph(width: int, height: int, seed: int = 1) -> Frame:
    """What a frame of a film is for a palette: thousands of colours, none of them flat."""
    rng = random.Random(seed)
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            red = x * 255 // max(width - 1, 1)
            green = y * 255 // max(height - 1, 1)
            pixels += bytes(
                (
                    min(255, red + rng.randrange(24)),
                    min(255, green + rng.randrange(24)),
                    min(255, 255 - red + rng.randrange(24)),
                    255,
                )
            )
    return Frame(width, height, bytes(pixels))


def faint(frame: Frame, opacity: int = 7) -> Frame:
    """The same colours with another fourth byte: a frame has no opacity to give."""
    pixels = bytearray(frame.rgba)
    pixels[3::4] = bytes([opacity]) * (len(pixels) // 4)
    return Frame(frame.width, frame.height, bytes(pixels))


def pixel_of(frame: Frame, x: int, y: int) -> Pixel:
    start = 4 * (y * frame.width + x)
    red, green, blue, opacity = frame.rgba[start : start + 4]
    return red, green, blue, opacity


def video_button(
    rect: Rect | None = None,
    *,
    style: ButtonStyle | None = None,
    label: str = "",
    radius: int | None = None,
    visible: bool = True,
) -> Button:
    """A button that shows a video: 620 x 110 with the look of a new button unless told otherwise.
    Its title is a made-up one; ``menu_project`` gives it that of the film.
    """
    style = style or ButtonStyle()
    if radius is not None:
        style = ButtonStyle(
            normal=style.normal,
            selected=style.selected,
            activated=style.activated,
            corner_radius=radius,
        )
    return Button(
        label=label,
        rect=rect or Rect(0, 0, 620, 110),
        style=style,
        thumbnail_title_id="film",
        visible=visible,
    )


def without_video(button: Button) -> Button:
    """The same button, which shows none."""
    plain = copy.deepcopy(button)
    plain.thumbnail_title_id = None
    return plain


def box_of(button: Button) -> Box:
    """Where the picture of the video of ``button`` goes, from its corner."""
    layout = layout_of(button)
    assert layout is not None and layout.box is not None
    return layout.box


def frame_for(button: Button, maker: FrameMaker = gradient) -> Frame:
    """A picture for the box of ``button``."""
    left, top, right, bottom = box_of(button)
    return maker(right - left, bottom - top)


def thick(*borders: int, fill: str = "#1F2937CC", color: str = "#FF00FF") -> ButtonStyle:
    """A look whose states have these borders (normal, selected, activated; one number is all
    three) and this fill, which is not transparent: a pixel that is, is one that a hole made.
    """
    normal, selected, activated = borders * 3 if len(borders) == 1 else borders
    states = [
        StateStyle(fill=fill, border_color=color, border_width=width, text_color="#FFFFFF")
        for width in (normal, selected, activated)
    ]
    return ButtonStyle(normal=states[0], selected=states[1], activated=states[2])


#: The colour of the pictures that ``solid`` makes: nothing else in these menus has it.
GREEN = (0, 255, 0)
#: How far from the outline a pixel must be for the picture to be sure of being on one side of it
#: (the edge of a clip is smooth over a pixel or two).
EDGE = 1.5


def solid(red: int, green: int, blue: int) -> FrameMaker:
    """A maker of pictures of one colour."""

    def make(width: int, height: int) -> Frame:
        return Frame(width, height, bytes((red, green, blue, 255)) * (width * height))

    return make


def outline_distance(button: Button, x: int, y: int) -> float:
    """How far the middle of the pixel (``x``, ``y``) of ``button`` (from its corner) is from the
    outline of its fill as it is with the widest border of its three states, which goes to the
    middle of that border: negative inside, positive outside. Worked out from the rectangle and
    the radius alone, for a radius of at most half of the smaller side (a bigger one makes the
    corners elliptical, in both renderers, which this does not tell).
    """
    border = max(button.style.for_state(state).border_width for state in ButtonState)
    half_width = button.rect.width / 2 - border / 2
    half_height = button.rect.height / 2 - border / 2
    radius = button.style.corner_radius
    assert radius <= min(half_width, half_height), "the corners would be ellipses"
    across = abs(x + 0.5 - button.rect.width / 2) - (half_width - radius)
    down = abs(y + 0.5 - button.rect.height / 2) - (half_height - radius)
    return math.hypot(max(across, 0), max(down, 0)) + min(max(across, down), 0) - radius


def check_the_cut(rgb: bytes, width: int, button: Button, color: tuple[int, int, int]) -> int:
    """Holds the RGB pixels of a menu ``width`` pixels wide to what a picture of one ``color`` in
    the box of ``button`` must be: that colour wherever the box is clearly inside the outline of the
    button, and that of the menu wherever it is clearly outside. Returns how many pixels are
    clearly outside (the corners of the box that the outline cuts).
    """
    left, top, right, bottom = box_of(button)
    cut = 0
    for y in range(top, bottom):
        for x in range(left, right):
            distance = outline_distance(button, x, y)
            if abs(distance) < EDGE:
                continue
            found = rgb_pixel(rgb, width, button.rect.x + x, button.rect.y + y)
            expected = bytes(color) if distance < 0 else MENU_RGB
            assert found == expected, (x, y, distance, found, expected)
            cut += distance > 0
    return cut


def menu_project(*elements: MenuElement) -> Project:
    """A project with one menu made of these elements: the buttons play the film, and those that
    show a video show the film.
    """
    project = project_with(*elements)
    film = project.titles[0]
    for button in project.menus[0].buttons():
        if button.thumbnail_title_id is not None:
            button.thumbnail_title_id = film.id
    return project


class Scene(NamedTuple):
    """A menu of three buttons that show a video: one that will have its picture, one that will
    have none, and one that is hidden (and so is not on the disc).
    """

    project: Project
    menu: Menu
    framed: Button
    unframed: Button
    hidden: Button

    def frames(self, *buttons: Button, maker: FrameMaker = gradient) -> ProjectFrames:
        """A picture for each of these buttons, the way the project is given them."""
        return {(self.menu.id, button.id): frame_for(button, maker) for button in buttons}


def scene() -> Scene:
    style = thick(2)
    framed = video_button(Rect(50, 50, 620, 110), style=style)
    unframed = video_button(Rect(50, 300, 620, 110), style=style)
    hidden = video_button(Rect(50, 600, 620, 110), style=style, visible=False)
    project = menu_project(framed, unframed, hidden)
    return Scene(project, project.menus[0], framed, unframed, hidden)


def twin_menu(project: Project) -> Menu:
    """A second menu, added to the project, whose buttons have the ids of those of the first:
    button ids are only unique in their menu.
    """
    first = project.menus[0]
    second = copy.deepcopy(first)
    second.id = new_id()
    second.name = "Second"
    project.add_menu(second)
    assert [b.id for b in second.buttons()] == [b.id for b in first.buttons()]
    return second


# --------------------------------------------------------------------------- #
# What a picture must be, worked out pixel by pixel
# --------------------------------------------------------------------------- #
def without_alpha(rgba: bytes) -> bytes:
    """The R, G and B of 4-byte pixels."""
    rgb = bytearray(len(rgba) // 4 * 3)
    for plane in range(3):
        rgb[plane::3] = rgba[plane::4]
    return bytes(rgb)


def laid(
    size: tuple[int, int], frame: Frame, left: int, top: int, color: bytes = MENU_RGB
) -> bytes:
    """The RGB pixels of a picture of one colour once ``frame`` is on it at (left, top)."""
    width, height = size
    picture = bytearray(color * (width * height))
    for row in range(frame.height):
        line = frame.rgba[4 * row * frame.width :][: 4 * frame.width]
        start = 3 * ((top + row) * width + left)
        picture[start : start + 3 * frame.width] = without_alpha(line)
    return bytes(picture)


def rgb_pixel(rgb: bytes, width: int, x: int, y: int) -> bytes:
    start = 3 * (y * width + x)
    return rgb[start : start + 3]


def region(pixels: bytes, width: int, box: Box) -> bytes:
    """The 4-byte pixels of a box, row after row, of a picture ``width`` pixels wide."""
    left, top, right, bottom = box
    return b"".join(
        pixels[4 * (row * width + left) : 4 * (row * width + right)] for row in range(top, bottom)
    )


def erased(pixels: bytes, width: int, box: Box) -> bytes:
    """The 4-byte pixels of a picture, those of the box being nothing: what a hole is."""
    left, top, right, bottom = box
    result = bytearray(pixels)
    for row in range(top, bottom):
        start = 4 * (row * width + left)
        result[start : start + 4 * (right - left)] = bytes(4 * (right - left))
    return bytes(result)


def holes(pixels: bytes, width: int) -> set[tuple[int, int]]:
    """The places of the pixels (4 bytes each, straight or premultiplied) that have no opacity."""
    return {(n % width, n // width) for n, opacity in enumerate(pixels[3::4]) if opacity == 0}


def made_by(hole: bytes, plain: bytes, width: int) -> set[tuple[int, int]]:
    """The pixels that a hole made transparent: those that are in ``hole`` and were not in
    ``plain`` (two pictures of 4-byte pixels, ``width`` pixels wide).
    """
    return holes(hole, width) - holes(plain, width)


def places(box: Box) -> set[tuple[int, int]]:
    """Every pixel of a box."""
    left, top, right, bottom = box
    return {(x, y) for x in range(left, right) for y in range(top, bottom)}


def visible_colors(pictures: list[bytes]) -> set[bytes]:
    """The colours (4 bytes) of the pixels of these pictures that are not transparent."""
    return {
        picture[i : i + 4]
        for picture in pictures
        for i in range(0, len(picture), 4)
        if picture[i + 3]
    }
