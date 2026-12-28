"""The pictures of the menus: a background and three pictures per button, as PNG.

Each element is drawn as ``gui/painting.py`` draws it: see there what it looks like. ffmpeg reads
the pictures that the menus contain.
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
from pathlib import Path
from typing import NamedTuple

from bdstyler.bdmv.menu_palette import share_palette
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core.thumbnail_area import label_font, one_line_label, one_line_text
from bdstyler.encoders.console import NO_WINDOW
from bdstyler.encoders.tools import TOOL_HINT
from bdstyler.i18n import tr
from bdstyler.models import (
    BLACK,
    RGBA,
    TRANSPARENT,
    BackgroundKind,
    Button,
    ButtonState,
    FitMode,
    FontStyle,
    ImageElement,
    Menu,
    Project,
    ShapeElement,
    ShapeKind,
    TextAlign,
    TextElement,
)
from bdstyler.models.shapes import box_drawing, box_outline, box_stroke_fits, drawing
from bdstyler.tasks import BackendUnavailableError

from . import RasterError
from .canvas import Box, Canvas, Polygon, png
from .fonts import read_face

__all__ = ["draw_button", "draw_element", "render_menu_assets"]

#: Where Qt cuts a line: after spaces, after a hyphen (or one of a few signs) inside a word, around
#: a dash.
_CUTS = re.compile(r"(?<=[ \t])(?=[^ \t])|(?<=\w[-/!?…|])(?=[^\W\d])|(?<=[–—])(?=[^ \t])|(?=—)")
#: The filters of ffmpeg that fit a picture to a frame.
_FITS = {
    FitMode.STRETCH: "scale={w}:{h}",
    FitMode.COVER: "scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
    FitMode.CONTAIN: "scale={w}:{h}:force_original_aspect_ratio=decrease,"
    "pad={w}:{h}:-1:-1:color=black@0",
}
#: The share of the free room that stays at the left of a line.
_ALIGNMENTS = {TextAlign.LEFT: 0.0, TextAlign.CENTER: 0.5, TextAlign.RIGHT: 1.0}


def render_menu_assets(
    project: Project, plan: DiscPlan, directory: Path, fonts: Path
) -> list[Path]:
    """Writes into ``directory`` all the pictures that ``plan`` names; returns the written files.

    ``plan`` must have been compiled from the *current* state of ``project``: if a menu or a
    button has disappeared or changed size since, :class:`RasterError` asks to recompile.
    """
    written: list[Path] = []

    def save(name: str, pixels: bytes, width: int, height: int) -> None:
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(png(pixels, width, height))
        written.append(path)

    for menu_plan in plan.menus:
        menu = project.get_menu(menu_plan.source_id)
        if menu is None or menu.size != (menu_plan.width, menu_plan.height):
            raise RasterError(
                tr(
                    "Le menu « {name} » a changé depuis la compilation du plan : recompilez."
                ).format(name=menu_plan.name)
            )
        save(menu_plan.background, _background(menu, fonts).rgb(), *menu.size)
        names: list[str] = []
        pictures: list[_Painter] = []
        for button_plan in menu_plan.buttons:
            button = menu.get_button(button_plan.id)
            if button is None or button.rect != button_plan.rect:
                raise RasterError(
                    tr(
                        "Le bouton « {label} » a changé depuis la compilation du plan : recompilez."
                    ).format(label=button_plan.label)
                )
            for state in ButtonState:
                names.append(button_plan.images.for_state(state))
                pictures.append(_button(button, state, fonts))
        shared = share_palette([picture.rgba() for picture in pictures])
        for name, pixels, picture in zip(names, shared, pictures, strict=True):
            save(name, pixels, picture.width, picture.height)
    return written


def _background(menu: Menu, fonts: Path) -> _Painter:
    """The color and the picture of the menu, then its visible elements, except the buttons."""
    painter = _Painter(*menu.size, fonts)
    screen = _Area(0, 0, *menu.size)
    painter.box(screen, BLACK)  # a translucent color is composed over black
    painter.box(screen, menu.background.color)
    if menu.background.kind is BackgroundKind.IMAGE:
        painter.image(screen, menu.background.image_path, menu.background.fit)
    for element in menu.elements:
        if isinstance(element, Button) or not element.visible:
            continue
        area = _Area(element.rect.x, element.rect.y, element.rect.right, element.rect.bottom)
        _element(painter, element, area)
    return painter


def _element(
    painter: _Painter, element: TextElement | ImageElement | ShapeElement, area: _Area
) -> None:
    """A text, a picture or a shape in ``area``."""
    if isinstance(element, TextElement):
        align = _ALIGNMENTS[element.align]
        painter.text(area, element.text, element.font, element.color, align, 0)
    elif isinstance(element, ImageElement):
        if not painter.image(area, element.path, element.fit):
            painter.missing(area, element.path)
    else:
        painter.shape(area, element)


def draw_element(element: TextElement | ShapeElement, fonts: Path) -> Canvas:
    """A text or a shape alone, at its size, on a transparent picture: what it adds to the
    background of its menu, for the editor of the Android application, which places it itself.
    """
    painter = _Painter(element.rect.width, element.rect.height, fonts)
    _element(painter, element, _Area(0, 0, painter.width, painter.height))
    return painter


def draw_button(button: Button, state: ButtonState, fonts: Path) -> Canvas:
    """A button in ``state``, at its size, as the disc shows it."""
    return _button(button, state, fonts)


def _button(button: Button, state: ButtonState, fonts: Path) -> _Painter:
    style = button.style.for_state(state)
    painter = _Painter(button.rect.width, button.rect.height, fonts)
    area = _Area(0, 0, painter.width, painter.height)
    radius = button.style.corner_radius
    painter.box(area, style.fill, radius, style.border_color, style.border_width)
    padding = max(8.0, style.border_width + 4.0)
    content = area.inset(padding, padding / 2)
    if button.thumbnail_title_id is not None:  # a video: the sign that plays it
        video = content._replace(bottom=content.top + content.height * 0.62)
        painter.box(video, "#0000008C", 6)
        x, y = (video.left + video.right) / 2, (video.top + video.bottom) / 2
        size = min(video.width, video.height) * 0.3
        left = x - size * 0.4
        triangle = [(left, y - size / 2), (left, y + size / 2), (left + size, y)]
        painter.fill([triangle], RGBA(255, 255, 255, 210))
        content = content._replace(top=video.bottom + 4)
    one_line = one_line_label(button)
    label = one_line_text(button.label) if one_line else button.label
    painter.text(
        content, label, label_font(button), style.text_color, 0.5, 0.5, one_line=one_line
    )  # fmt: skip
    return painter


class _Area(NamedTuple):
    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top

    def inset(self, x: float, y: float) -> _Area:
        return _Area(self.left + x, self.top + y, self.right - x, self.bottom - y)

    def pixels(self) -> Box:
        return round(self.left), round(self.top), round(self.right), round(self.bottom)


class _Painter(Canvas):
    """Draws what the menus are made of."""

    def __init__(self, width: int, height: int, fonts: Path) -> None:
        super().__init__(width, height)
        self._fonts = fonts

    def box(
        self,
        area: _Area,
        color: str,
        radius: float = 0,
        border: str = TRANSPARENT,
        thickness: int = 0,
    ) -> None:
        """A rectangle, or an ellipse if ``radius`` is infinite, and its border as the pen of Qt
        draws it: inside the area, unless it is wider than a side of it.

        A border that fits well, as nearly all do, is what its two edges leave between them,
        each one the middle of the border moved by half of it; any other one takes more.
        """
        if thickness and not box_stroke_fits(area.width, area.height, radius, thickness):
            inside, ring = box_drawing(*area, radius, thickness)
            self.fill([inside], RGBA.from_hex(color))
            if ring:
                self.fill(ring, RGBA.from_hex(border))
            return
        half = thickness / 2
        edge = area.inset(half, half)  # the middle of the border: the color goes that far
        self.fill([box_outline(*edge, radius)], RGBA.from_hex(color))
        if thickness:
            ring = [box_outline(*edge, radius, half), box_outline(*edge, radius, -half)[::-1]]
            self.fill(ring, RGBA.from_hex(border))

    def shape(self, area: _Area, element: ShapeElement) -> None:
        """The shape of an element, filling the area."""
        if element.shape in (ShapeKind.RECTANGLE, ShapeKind.ELLIPSE):
            radius = math.inf if element.shape is ShapeKind.ELLIPSE else element.corner_radius
            self.box(area, element.fill, radius, element.stroke_color, element.stroke_width)
            return
        color, ring = drawing(
            element.shape,
            element.rect.width,
            element.rect.height,
            element.corner_radius,
            element.rotation,
            element.stroke_width,
        )

        def placed(outline: tuple[tuple[float, float], ...]) -> Polygon:
            return [(area.left + x, area.top + y) for x, y in outline]

        self.fill([placed(color)], RGBA.from_hex(element.fill))
        if ring:
            self.fill([placed(outline) for outline in ring], RGBA.from_hex(element.stroke_color))

    def text(
        self,
        area: _Area,
        text: str,
        font: FontStyle,
        color: str,
        across: float,
        down: float,
        one_line: bool = False,
    ) -> None:
        """Lines of text as wide as the area; ``across`` and ``down``: the share of the free room
        that stays at the left of each line, and above the first one. ``one_line``: only the first
        line.
        """
        face = read_face(self._fonts, font.bold, font.italic)
        lines: list[str] = []
        for paragraph in text.split("\n"):
            lines.append("")
            for piece in _CUTS.split(paragraph):
                longer = lines[-1] + piece
                if lines[-1] and face.place(longer.rstrip(), font.size)[1] > area.width:
                    lines.append(piece)
                else:
                    lines[-1] = longer
        if one_line:
            del lines[1:]
        ascent = face.ascent(font.size)
        height = ascent + face.descent(font.size)
        pitch = math.ceil(height)
        del lines[max(1, 1 + math.ceil((area.height - height) / pitch)) :]  # below the area
        height += pitch * (len(lines) - 1)
        fits = height <= area.height
        polygons: list[Polygon] = []
        for number, line in enumerate(lines):
            placed, width = face.place(line.rstrip(), font.size)
            fits = fits and width <= area.width
            left = area.left + (area.width - width) * across
            top = area.top + (area.height - height) * down + pitch * number
            for glyph, x in placed:
                polygons += face.polygons(glyph, font.size, left + x, round(top + ascent))
        self.fill(polygons, RGBA.from_hex(color), None if fits else area.pixels())

    def image(self, area: _Area, path: Path | None, fit: FitMode) -> bool:
        """A picture fitted to the area; ``False`` if it cannot be read."""
        if path is None or not path.is_file():
            return False
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:
            raise BackendUnavailableError(
                tr("« ffmpeg » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
            )
        left, top, right, bottom = area.pixels()
        filters = f"format=gbrap,premultiply=inplace=1,{_FITS[fit]}"
        command = [
            ffmpeg, "-v", "error", "-nostdin", "-noautorotate", "-i", str(path),
            "-vf", filters.format(w=right - left, h=bottom - top), "-frames:v", "1",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-",
        ]  # fmt: skip
        done = subprocess.run(command, capture_output=True, check=False, creationflags=NO_WINDOW)
        if done.returncode:
            return False
        self.paste(done.stdout, right - left, left, top)
        return True

    def missing(self, area: _Area, path: Path | None) -> None:
        """Hatched marker in place of a picture that cannot be read."""
        left, top, right, bottom = area.pixels()
        height = bottom - top
        hatches: list[Polygon] = [
            [(x, top), (x + 1, top), (x + 1 - height, bottom), (x - height, bottom)]
            for x in range(left, right + height, 8)
        ]
        self.fill(hatches, RGBA(255, 255, 255, 40), area.pixels())
        self.box(area, TRANSPARENT, 0, "#FFFFFF78", 1)
        name = path.name if path else tr("aucune image")
        message = tr("Image introuvable\n{name}").format(name=name)
        font = FontStyle(size=max(12, min(28, round(area.height / 6))))
        self.text(area, message, font, "#FFFFFFC8", 0.5, 0.5)
