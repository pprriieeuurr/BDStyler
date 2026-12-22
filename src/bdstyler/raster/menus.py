"""The pictures of the menus: a background and three pictures per button, as PNG.

Those of the pop-up menu of a title too: its background is transparent, with nothing in the places
of its buttons, and what it shows behind a button is in the pictures of that button
(``gui/menu_raster.py`` says why).

Each element is drawn as ``gui/painting.py`` draws it: see there what it looks like. What the
effects of an element add to it (a shadow, an outline, a gradient) is worked out by
:mod:`bdstyler.core.effects`, for both. ffmpeg reads the pictures that the menus contain.
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

from bdstyler.bdmv.menu_palette import share_palette
from bdstyler.bdmv.plan import DiscPlan, MenuPlan
from bdstyler.core import effects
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
from bdstyler.models.shapes import (
    Point,
    box_drawing,
    box_outline,
    box_stroke_fits,
    drawing,
    quarter_box,
)
from bdstyler.tasks import BackendUnavailableError

from . import RasterError
from .canvas import Box, Canvas, Cover, Polygon, png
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

    def save_shared(pictures: Sequence[tuple[str, Canvas]]) -> None:
        """Saves the pictures that share the palette of a menu."""
        shared = share_palette([picture.rgba() for _, picture in pictures])
        for (name, picture), pixels in zip(pictures, shared, strict=True):
            save(name, pixels, picture.width, picture.height)

    for menu_plan in plan.menus:
        menu = _unchanged(project, menu_plan)
        save(menu_plan.background, _background(menu, fonts).rgb(), *menu.size)
        save_shared(_states(menu, menu_plan, fonts))
    for title in plan.titles:
        if title.popup is None:
            continue
        menu = _unchanged(project, title.popup)
        panel = _panel(menu, fonts)
        states = _states(menu, title.popup, fonts, panel)
        for button_plan in title.popup.buttons:
            rect = button_plan.rect
            panel.clear(rect.x, rect.y, rect.width, rect.height)
        save_shared([(title.popup.background, panel), *states])
    return written


def _unchanged(project: Project, menu_plan: MenuPlan) -> Menu:
    """The menu that ``menu_plan`` was made from, with its buttons where they were then."""
    menu = project.find_menu(menu_plan.source_id)
    if menu is None or menu.size != (menu_plan.width, menu_plan.height):
        raise RasterError(
            tr("Le menu « {name} » a changé depuis la compilation du plan : recompilez.").format(
                name=menu_plan.name
            )
        )
    for button_plan in menu_plan.buttons:
        button = menu.get_button(button_plan.id)
        if button is None or button.rect != button_plan.rect:
            raise RasterError(
                tr(
                    "Le bouton « {label} » a changé depuis la compilation du plan : recompilez."
                ).format(label=button_plan.label)
            )
    return menu


def _states(
    menu: Menu, menu_plan: MenuPlan, fonts: Path, panel: Canvas | None = None
) -> list[tuple[str, Canvas]]:
    """The three pictures of each button, by their names in the plan; ``panel``: what a pop-up menu
    shows behind them.
    """
    return [
        (button_plan.images.for_state(state), _button(button, state, fonts, panel))
        for button_plan in menu_plan.buttons
        if (button := menu.get_button(button_plan.id)) is not None
        for state in ButtonState
    ]


def _background(menu: Menu, fonts: Path) -> _Painter:
    """The color and the picture of the menu, then its visible elements, except the buttons."""
    painter = _Painter(*menu.size, fonts)
    screen = _Area(0, 0, *menu.size)
    painter.box(screen, BLACK)  # a translucent color is composed over black
    painter.box(screen, menu.background.color)
    if menu.background.kind is BackgroundKind.IMAGE:
        painter.image(screen, menu.background.image_path, menu.background.fit)
    return _around(painter, menu)


def _panel(menu: Menu, fonts: Path) -> _Painter:
    """The visible elements of a pop-up menu, except the buttons, on a transparent picture."""
    return _around(_Painter(*menu.size, fonts), menu)


def _around(painter: _Painter, menu: Menu) -> _Painter:
    """``painter`` with the visible elements of the menu, except the buttons."""
    for element in menu.elements:
        if isinstance(element, Button) or not element.visible:
            continue
        area = _Area(element.rect.x, element.rect.y, element.rect.right, element.rect.bottom)
        _element(painter, element, area)
    return painter


def _element(
    painter: _Painter, element: TextElement | ImageElement | ShapeElement, area: _Area
) -> None:
    """A text, a picture or a shape whose box is ``area``, with what its effects draw around."""
    if isinstance(element, TextElement):
        align = _ALIGNMENTS[element.align]
        outlines, box = painter.letters(area, element.text, element.font, align, 0)
        letters: list[Polygon] | Cover = outlines
        if effects.has_underlay(element):
            letters = Cover(outlines)  # drawn twice: under themselves first, then here
            painter.underlays(area, element, letters, box)
        painter.fill(letters, RGBA.from_hex(element.color), box)
    elif isinstance(element, ImageElement):
        if not painter.image(area, element.path, element.fit, element.opacity):
            painter.missing(area, element.path)
    else:
        painter.shape(area, element)


def draw_element(element: TextElement | ShapeElement, fonts: Path) -> Canvas:
    """A text or a shape alone on a transparent picture: what it adds to the background of its
    menu, for the editor of the Android application, which places it itself.

    The picture is as large as what the element draws, and no larger
    (:func:`bdstyler.core.effects.drawn_box`): the box that the element fills, which is not its
    own once a shape is turned, and what goes beyond it (a shadow, the outline of a text, a
    stroke too wide). Its ``left`` and ``top`` tell where its corner is from the corner of the
    box of the element: 0 for an element that stays in its box, negative for one that draws
    before it, positive for a turned shape that starts after it (a band 1920 wide and 40 high,
    turned a quarter turn, has a picture 40 wide and 1920 high, 940 pixels after the left of its
    box and as many above its top).
    """
    left, top, right, bottom = effects.drawn_box(element)
    rect = element.rect
    painter = _Painter(right - left, bottom - top, fonts)
    painter.left, painter.top = left, top
    _element(painter, element, _Area(-left, -top, rect.width - left, rect.height - top))
    return painter


def draw_button(button: Button, state: ButtonState, fonts: Path) -> Canvas:
    """A button in ``state``, at its size, as the disc shows it."""
    return _button(button, state, fonts)


def _button(
    button: Button, state: ButtonState, fonts: Path, panel: Canvas | None = None
) -> _Painter:
    """A button in ``state``, at its size, over what ``panel`` shows in its place."""
    style = button.style.for_state(state)
    painter = _Painter(button.rect.width, button.rect.height, fonts)
    if panel is not None:
        painter.copy(panel, button.rect.x, button.rect.y)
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
    painter.text(content, button.label, button.font, style.text_color, 0.5, 0.5)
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


def _placed(outline: Sequence[Point], area: _Area) -> Polygon:
    """An outline of a shape, where it is in the picture: from the corner of ``area``."""
    return [(area.left + x, area.top + y) for x, y in outline]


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
        """The shape of an element whose box is the area, turned about the middle of that box,
        over its shadow.
        """
        if effects.has_underlay(element):
            outer = _placed(effects.figure_of(element).outer, area)
            self.underlays(area, element, Cover([outer]))
        if element.gradient or element.rotation % 90:
            made = effects.figure_of(element)
            inside = [_placed(made.area, area)]
            if element.gradient:
                left, top, *_ = area.pixels()
                self.shade(inside, effects.gradient_of(element), left, top)
            else:
                self.fill(inside, RGBA.from_hex(element.fill))
            if made.ring:
                edge = [_placed(outline, area) for outline in made.ring]
                self.fill(edge, RGBA.from_hex(element.stroke_color))
            return
        # Upright, or turned by quarter turns: on whole pixels, in the box turned with it.
        width, height, x, y = quarter_box(element.rect.width, element.rect.height, element.rotation)
        own = _Area(area.left + x, area.top + y, area.left + x + width, area.top + y + height)
        if element.shape in (ShapeKind.RECTANGLE, ShapeKind.ELLIPSE):
            radius = math.inf if element.shape is ShapeKind.ELLIPSE else element.corner_radius
            self.box(own, element.fill, radius, element.stroke_color, element.stroke_width)
            return
        color, ring = drawing(
            element.shape,
            width,
            height,
            element.corner_radius,
            element.rotation,
            element.stroke_width,
        )
        self.fill([_placed(color, own)], RGBA.from_hex(element.fill))
        if ring:
            edge = [_placed(outline, own) for outline in ring]
            self.fill(edge, RGBA.from_hex(element.stroke_color))

    def underlays(
        self,
        area: _Area,
        element: TextElement | ShapeElement,
        silhouette: Cover,
        box: Box | None = None,
    ) -> None:
        """What the effects of an element draw under it: its shadow, the outline of its text.

        ``silhouette``: the outlines of the element, where it is drawn, of which nothing counts
        outside ``box``; ``area``: the box of the element.
        """
        left, top, *_ = area.pixels()

        def mask(x: int, y: int, width: int, height: int) -> bytes:
            return silhouette.mask(left + x, top + y, width, height, box)

        for layer in effects.underlays(element, mask):
            self.paste(layer.pixels, layer.width, left + layer.x, top + layer.y)

    def text(
        self, area: _Area, text: str, font: FontStyle, color: str, across: float, down: float
    ) -> None:
        """Lines of text as wide as the area; ``across`` and ``down``: the share of the free room
        that stays at the left of each line, and above the first one.
        """
        letters, box = self.letters(area, text, font, across, down)
        self.fill(letters, RGBA.from_hex(color), box)

    def letters(
        self, area: _Area, text: str, font: FontStyle, across: float, down: float
    ) -> tuple[list[Polygon], Box | None]:
        """The outlines of the letters of a text laid out in the area (see :meth:`text`), and the
        box that cuts them when they do not fit in it.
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
        return polygons, None if fits else area.pixels()

    def image(self, area: _Area, path: Path | None, fit: FitMode, opacity: int = 100) -> bool:
        """A picture fitted to the area, at ``opacity`` percent; ``False`` if it cannot be read."""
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
        done = subprocess.run(command, capture_output=True, check=False)
        if done.returncode:
            return False
        self.paste(effects.faded(done.stdout, opacity), right - left, left, top)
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
