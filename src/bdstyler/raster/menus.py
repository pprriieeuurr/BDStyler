"""The pictures of the menus: a background and three pictures per button, as PNG.

Those of the pop-up menu of a title too: its background is transparent, with nothing in the places
of its buttons, and what it shows behind a button is in the pictures of that button
(``gui/menu_raster.py`` says why). Having no background, it shows no picture of a video: such a
button keeps the play sign.

A menu with a video behind it (since 2.8.0, experimental) has a transparent background: its
elements alone, which its clip lays over the video and the color.

Each element is drawn as ``gui/painting.py`` draws it: see there what it looks like. What the
effects of an element add to it (a shadow, an outline, a gradient) is worked out by
:mod:`bdstyler.core.effects`, for both. ffmpeg reads the pictures that the menus contain.

A button that shows a video is given the picture of its video, extracted beforehand (never here),
by the caller: the picture goes into the background of the menu, where the button is, and the
same area of the three pictures of the button is made transparent (since 2.2.0, experimental);
a button that has no picture keeps the play sign.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import NamedTuple

from bdstyler.bdmv.menu_palette import share_palette
from bdstyler.bdmv.plan import DiscPlan, MenuPlan
from bdstyler.core import effects
from bdstyler.core.thumbnail_area import (
    MenuFrames,
    ProjectFrames,
    frame_box,
    frames_of,
    label_font,
    label_for,
    label_plate,
    layout_of,
    one_line_label,
    one_line_text,
    plate_pieces,
    sign_is_cut,
    smallest_plate_letters,
    widest_border,
)
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.i18n import tr
from bdstyler.models import (
    BLACK,
    RGBA,
    TRANSPARENT,
    BackgroundKind,
    Button,
    ButtonState,
    ButtonStyle,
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
    button_figure,
    drawing,
    label_box,
    quarter_box,
)

from . import RasterError
from .canvas import Box, Canvas, Cover, Polygon, clipped, png
from .fonts import Face, read_face
from .picture_decode import Decoded, decode
from .thumbnails import lay_frame

__all__ = ["draw_button", "draw_element", "render_menu_assets"]

#: Where Qt cuts a line: after spaces, after a hyphen (or one of a few signs) inside a word, around
#: a dash.
_CUTS = re.compile(r"(?<=[ \t])(?=[^ \t])|(?<=\w[-/!?…|])(?=[^\W\d])|(?<=[–—])(?=[^ \t])|(?=—)")


def _lines(
    face: Face,
    text: str,
    size: float,
    width: float,
    cut: Callable[[str], list[str]] = _CUTS.split,
) -> list[str]:
    """The lines of ``text``, cut where Qt cuts them, no wider than ``width`` but for a word that
    is wider alone, each paragraph cut into pieces by ``cut``.
    """
    lines: list[str] = []
    for paragraph in text.split("\n"):
        lines.append("")
        for piece in cut(paragraph):
            longer = lines[-1] + piece
            if lines[-1] and face.place(longer.rstrip(), size)[1] > width:
                lines.append(piece)
            else:
                lines[-1] = longer
    return lines


def _may_part(before: str, part: str) -> bool:
    """Whether a piece of a plate too wide for it may be cut between ``before`` and ``part``, as
    Qt cuts it: before an em dash after a sign or a mark, such as "%" or "#", and after a dash
    before one, such as "\u20ac" or "\u00bf", or before an opening bracket. Elsewhere not: a range
    keeps its two numbers ("9h\u201317h"), and a dash stays with the word that it starts.
    """
    last, first = before[-1:], part[:1]
    if first == "\u2014":
        if last in _KEPT_BEFORE_AN_EM_DASH:
            return False
        kind = unicodedata.category(last)
        return kind[0] == "S" or kind in ("Po", "Pc", "Pd")
    if last not in ("\u2013", "\u2014") or first in _KEPT_AFTER_A_DASH:
        return False
    kind = unicodedata.category(first)
    # a dash that starts a word, after a space or a no-break one, stays with it, but before these
    if last == "\u2013" and before[-2:-1] in ("", "\xa0", "\u2007", "\u2011", "\u202f"):
        return kind in ("Ps", "Sc", "Nd") or first in _BEFORE_AFTER_A_WORD_DASH
    return kind[0] == "S" or kind in ("Ps", "Po", "Pc")


#: Marks that Qt never puts at the start of a line after a dash, marks after which it never cuts
#: before an em dash, and marks before which it cuts after a dash that starts a word.
_KEPT_AFTER_A_DASH = "!,./:;?\u037e\"'|\u2044\u2026\u203c\u205e"
_KEPT_BEFORE_AN_EM_DASH = "\"'\u00a1\u00bf\u2014"
_BEFORE_AFTER_A_WORD_DASH = "%\u2030\u00a1\u00bf+\u00b1\u2212\u00b0\u2116"
#: The share of the free room that stays at the left of a line.
_ALIGNMENTS = {TextAlign.LEFT: 0.0, TextAlign.CENTER: 0.5, TextAlign.RIGHT: 1.0}


def render_menu_assets(
    project: Project,
    plan: DiscPlan,
    directory: Path,
    fonts: Path,
    *,
    frames: ProjectFrames | None = None,
) -> list[Path]:
    """Writes into ``directory`` all the pictures that ``plan`` names; returns the written files.

    ``plan`` must have been compiled from the *current* state of ``project``: if a menu or a
    button has disappeared or changed size since, :class:`RasterError` asks to recompile.

    A picture that several buttons or menus show, at the same size, is read once for this call
    (:mod:`bdstyler.raster.picture_decode`).

    ``frames``: the picture of the video of some buttons, by the id of their menu and of the
    button, each one of the size of its box (:func:`~bdstyler.core.thumbnail_area.frame_box`).
    Such a button has its picture laid in the background of its menu and a transparent hole where
    it is in each of its three pictures; one that has none (or that has one of another size)
    keeps the play sign. Without ``frames`` every picture is what it always was. A button of a
    pop-up menu is never given one: that menu has no background to hold it.
    """
    written: list[Path] = []
    pictures_read: Decoded = {}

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
        shown = frames_of(frames, menu.id, (button.id for button in menu_plan.buttons))
        if menu_plan.video is None:
            background = _background(menu, fonts, pictures_read, shown).rgb()
        else:  # its video and its color are under it in its clip
            background = _around(_Painter(*menu.size, fonts, pictures_read), menu, shown).rgba()
        save(menu_plan.background, background, *menu.size)
        save_shared(_states(menu, menu_plan, fonts, pictures_read, shown=shown))
    for title in plan.titles:
        if title.popup is None:
            continue
        menu = _unchanged(project, title.popup)
        panel = _panel(menu, fonts, pictures_read)
        states = _states(menu, title.popup, fonts, pictures_read, panel=panel)
        for button_plan in title.popup.buttons:  # its own pictures hold what the panel has there
            rect = button_plan.rect
            panel.erase((rect.x, rect.y, rect.right, rect.bottom))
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
        if button is None or button.footprint() != button_plan.rect:
            raise RasterError(
                tr(
                    "Le bouton « {label} » a changé depuis la compilation du plan : recompilez."
                ).format(label=button_plan.label)
            )
    return menu


def _states(
    menu: Menu,
    menu_plan: MenuPlan,
    fonts: Path,
    read: Decoded,
    *,
    panel: Canvas | None = None,
    shown: MenuFrames | None = None,
) -> list[tuple[str, Canvas]]:
    """The three pictures of each button, by their names in the plan; ``panel``: what a pop-up menu
    shows behind them; ``shown``: the pictures of videos that are in the background of a menu of
    the disc, where their buttons have a hole.
    """
    states: list[tuple[str, Canvas]] = []
    for button_plan in menu_plan.buttons:
        button = menu.get_button(button_plan.id)
        if button is None:  # never: ``_unchanged`` refuses such a plan
            continue
        hole = shown is not None and frame_box(button, shown.get(button.id)) is not None
        states += [
            (
                button_plan.images.for_state(state),
                _button(button, state, fonts, read, panel=panel, hole=hole),
            )
            for state in ButtonState
        ]
    return states


def _background(
    menu: Menu, fonts: Path, read: Decoded | None = None, frames: MenuFrames | None = None
) -> _Painter:
    """The color and the picture of the menu, then its visible elements, the buttons only by the
    picture of their video (``frames``, by the id of the button) where they have one, each at its
    place among the others: what is over a button in the editor stays over its picture.
    """
    painter = _Painter(*menu.size, fonts, read)
    screen = _Area(0, 0, *menu.size)
    painter.box(screen, BLACK)  # a translucent color is composed over black
    painter.box(screen, menu.background.color)
    if menu.background.kind is BackgroundKind.IMAGE:
        painter.image(screen, menu.background.image_path, menu.background.fit)
    return _around(painter, menu, frames)


def _panel(menu: Menu, fonts: Path, read: Decoded | None = None) -> _Painter:
    """The visible elements of a pop-up menu, except the buttons, on a transparent picture."""
    return _around(_Painter(*menu.size, fonts, read), menu)


def _around(painter: _Painter, menu: Menu, frames: MenuFrames | None = None) -> _Painter:
    """``painter`` with the visible elements of the menu; a button is there only by the picture of
    its video, if ``frames`` (by the id of the button) has one for it, at its place among them.
    """
    for element in menu.elements:
        if not element.visible:
            continue
        if isinstance(element, Button):
            frame = frames.get(element.id) if frames else None
            if frame is not None and (box := frame_box(element, frame)) is not None:
                outline, _ = _button_outlines(element, widest_border(element.style))
                lay_frame(painter, frame, box, outline, element.rect.x, element.rect.y)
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


def draw_button(
    button: Button,
    state: ButtonState,
    fonts: Path,
    read: Decoded | None = None,
    *,
    frame: Frame | None = None,
    hole: bool = False,
) -> Canvas:
    """A button in ``state``, at its size, as the disc shows it: that of its box, or, with a
    label apart from the picture, that of its ``footprint`` (the picture's ``left`` and ``top``
    then tell where its corner is from the corner of the box, 0 or negative).

    ``read``: the pictures already read by ffmpeg for what is drawn with this one, and where it
    puts those it reads (:data:`~bdstyler.raster.picture_decode.Decoded`); none are kept without.

    ``frame``: the picture of the video of a button that shows one, drawn in its place instead of
    the play sign (what an editor shows); ``hole``: that place is made transparent instead (what
    the disc has, the picture being in its background). Not both. Neither: the play sign.
    """
    return _button(button, state, fonts, read, frame=frame, hole=hole)


def _button(
    button: Button,
    state: ButtonState,
    fonts: Path,
    read: Decoded | None = None,
    *,
    panel: Canvas | None = None,
    frame: Frame | None = None,
    hole: bool = False,
) -> _Painter:
    """The button on a picture of its footprint: its box (:func:`_box_of_button`), then, if its
    label is apart from the picture, that label on its plate, around or over the box.

    In a pop-up menu all of it is drawn over what ``panel`` shows in the place of the button.
    """
    if frame is not None and hole:
        raise ValueError("a button shows the picture of its video or a hole in its place, not both")
    # The picture of its box, without a label apart.
    box = _box_of_button(button, state, fonts, read, panel=panel, frame=frame, hole=hole)
    if button.active_label() is None:
        return box
    rect, whole = button.rect, button.footprint()
    dx, dy = rect.x - whole.x, rect.y - whole.y
    painter = _Painter(whole.width, whole.height, fonts, read)
    if panel is not None:
        painter.copy(panel, whole.x, whole.y)
    painter.put(box, dx, dy)
    _label_on_plate(painter, button, state, dx, dy)
    painter.left, painter.top = -dx, -dy
    return painter


def _label_on_plate(
    painter: _Painter, button: Button, state: ButtonState, dx: int, dy: int
) -> None:
    """The plate of a label apart from the picture (``thumbnail_area.label_plate``), the corner
    of the box of the button being at (``dx``, ``dy``): the fill of the state and its border, as
    those of a rectangle button with the same corners, then the label in the color of the text of
    the state, centred, cut at the text area; a label higher than that area is written from its
    top.
    """
    plate = label_plate(button)
    if plate is None:
        return
    style = button.style.for_state(state)
    box = _Area(*plate.box)
    box = _Area(box.left + dx, box.top + dy, box.right + dx, box.bottom + dy)
    painter.box(box, style.fill, plate.radius, style.border_color, style.border_width)
    if plate.text is None:
        return
    area = _Area(*plate.text)
    area = _Area(area.left + dx, area.top + dy, area.right + dx, area.bottom + dy)
    font = _plate_letters(painter, button, area)
    cut = painter.plate_cut(font, area.width)
    high = painter.text_height(button.label, font, area.width, cut=cut) > area.height
    down = 0.0 if high else 0.5
    painter.label(area, button.label, font, style.text_color, down, button.style, cut=cut)


def _plate_letters(painter: _Painter, button: Button, area: _Area) -> FontStyle:
    """The letters of the label of ``button`` on its plate: those of ``label_font``, made smaller
    still while Liberation Sans draws a line wider than the plate or more lines than it holds (a
    symbol wider than the core counts it, such as "\u25b6" or "\u2192"), down to the same smallest
    size, as the computer does with Qt (``gui.painting._plate_letters``).
    """
    font = label_font(button)

    def holds(size: int) -> bool:
        sized = replace(font, size=size)
        cut = painter.plate_cut(sized, area.width)
        return (
            painter.text_width(button.label, sized, area.width, cut=cut) <= area.width
            and painter.text_height(button.label, sized, area.width, cut=cut) <= area.height
        )

    if holds(font.size):
        return font
    low, high = smallest_plate_letters(button), font.size - 1
    while low < high:  # what fits at a size fits at any smaller one
        middle = (low + high + 1) // 2
        if holds(middle):
            low = middle
        else:
            high = middle - 1
    return replace(font, size=low)


def _box_of_button(
    button: Button,
    state: ButtonState,
    fonts: Path,
    read: Decoded | None,
    *,
    panel: Canvas | None,
    frame: Frame | None,
    hole: bool,
) -> _Painter:
    """The fill of the state, the picture of the button in it, what a video has in its box, the
    border, then the label: the border is over the picture, which is over the fill, and a picture
    that cannot be read leaves the plain box. A label apart from the picture is not drawn here.

    What a video has in its box is its picture, if ``frame`` is the one for the box (cut to the
    outline of the fill of the button with the widest border of its states), else a hole if
    ``hole``, else the play sign, which is drawn over the border as it always was.
    """
    style = button.style.for_state(state)
    painter = _Painter(button.rect.width, button.rect.height, fonts, read)
    if panel is not None:
        painter.copy(panel, button.rect.x, button.rect.y)
    area = _Area(0, 0, painter.width, painter.height)
    inside, ring = _button_outlines(button, style.border_width)
    painter.fill(inside, RGBA.from_hex(style.fill))
    picture = button.style.image_for(state)
    if picture is not None:
        painter.image(area, picture, button.style.image_fit, clip=inside)
    layout = layout_of(button)
    shown = False  # the picture of the video, or its hole, is where the sign would be
    if layout is not None and layout.box is not None:
        if frame is not None and (box := frame_box(button, frame)) is not None:
            outline, _ = _button_outlines(button, widest_border(button.style))
            lay_frame(painter, frame, box, outline)
            shown = True
        elif hole:
            painter.erase(layout.box)
            shown = True
    # beyond the round corners of the button, the play sign is cut and goes under the border, as
    # a picture does
    cut = layout is not None and not shown and sign_is_cut(button, layout.sign)
    if layout is not None and cut:
        within, _ = _button_outlines(button, widest_border(button.style))
        painter.sign(_Area(*layout.sign), within)
    if ring:
        painter.fill(ring, RGBA.from_hex(style.border_color))
    if layout is not None and button.label_rect is not None:  # the label is apart from the box
        if not shown and not cut:
            painter.sign(_Area(*layout.sign))
        return painter
    font = label_font(button)
    one_line = one_line_label(button)
    label = one_line_text(button.label) if one_line else button.label
    if layout is None:
        padding = max(8.0, style.border_width + 4.0)
        taken = painter.text_height(button.label, font, area.width - 2 * padding)
        widest = painter.text_width(button.label, font, area.width - 2 * padding)
        placed = label_box(button.style.shape, area.width, area.height, padding, taken, widest)
        content = _Area(*placed)
    else:
        if not shown and not cut:
            painter.sign(_Area(*layout.sign))
        # taller than counted if the font takes more, so that a shape does not cut the label
        taken = painter.text_height(label, font, layout.label.width, one_line)
        widest = painter.text_width(label, font, layout.label.width, one_line)
        content = _Area(*label_for(button, layout, taken, widest))
    painter.label(content, label, font, style.text_color, 0.5, button.style, one_line)
    return painter


def _button_outlines(button: Button, stroke: int) -> tuple[list[Polygon], list[Polygon]]:
    """What :meth:`_Painter.box_shape` gives, for a button of any shape, from its corner: the
    outlines of its fill, which goes to the middle of a border ``stroke`` wide, and those of that
    border.
    """
    style, rect = button.style, button.rect
    if style.shape is ShapeKind.RECTANGLE:
        area = _Area(0, 0, rect.width, rect.height)
        return _Painter.box_shape(area, style.corner_radius, stroke)
    made = button_figure(style.shape, rect.width, rect.height, style.corner_radius, stroke)
    return [list(made.area)], [list(part) for part in made.ring]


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

    def __init__(self, width: int, height: int, fonts: Path, read: Decoded | None = None) -> None:
        super().__init__(width, height)
        self._fonts = fonts
        self._read = read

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
        inside, ring = self.box_shape(area, radius, thickness)
        self.fill(inside, RGBA.from_hex(color))
        if ring:
            self.fill(ring, RGBA.from_hex(border))

    @staticmethod
    def box_shape(
        area: _Area, radius: float, thickness: int
    ) -> tuple[list[Polygon], list[Polygon]]:
        """The outlines of what :meth:`box` fills with its color (the inside, which goes to the
        middle of the border), and with its border (the ring, none without a border): so that a
        picture can be laid between them.
        """
        if thickness and not box_stroke_fits(area.width, area.height, radius, thickness):
            inside, ring = box_drawing(*area, radius, thickness)
            return [inside], ring
        half = thickness / 2
        edge = area.inset(half, half)  # the middle of the border: the color goes that far
        ring = []
        if thickness:
            ring = [box_outline(*edge, radius, half), box_outline(*edge, radius, -half)[::-1]]
        return [box_outline(*edge, radius)], ring

    def sign(self, area: _Area, within: list[Polygon] | None = None) -> None:
        """The sign that plays a video, where its picture is not: a dark rounded box with a
        triangle in it; cut to the outline ``within``, if given.
        """
        if within is None:
            self._draw_sign(area)
            return
        layer = _Painter(self.width, self.height, self._fonts, self._read)
        layer._draw_sign(area)
        cut = clipped(layer.premultiplied(), self.width, within, 0, 0)
        self.paste(cut, self.width, 0, 0)

    def _draw_sign(self, area: _Area) -> None:
        self.box(area, "#0000008C", 6)
        x, y = (area.left + area.right) / 2, (area.top + area.bottom) / 2
        size = min(area.width, area.height) * 0.3
        left = x - size * 0.4
        triangle = [(left, y - size / 2), (left, y + size / 2), (left + size, y)]
        self.fill([triangle], RGBA(255, 255, 255, 210))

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
        self,
        area: _Area,
        text: str,
        font: FontStyle,
        color: str,
        across: float,
        down: float,
        one_line: bool = False,
        cut: Callable[[str], list[str]] = _CUTS.split,
    ) -> None:
        """Lines of text as wide as the area; ``across`` and ``down``: the share of the free room
        that stays at the left of each line, and above the first one. ``one_line``: only the first
        line. ``cut``: the pieces that its paragraphs are wrapped by.
        """
        letters, box = self.letters(area, text, font, across, down, one_line, cut)
        self.fill(letters, RGBA.from_hex(color), box)

    def label(
        self,
        area: _Area,
        text: str,
        font: FontStyle,
        color: str,
        down: float,
        style: ButtonStyle,
        one_line: bool = False,
        cut: Callable[[str], list[str]] = _CUTS.split,
    ) -> None:
        """The label of a button, centred as :meth:`text` writes it, over the outline and the
        shadow that ``style`` gives it (:func:`bdstyler.core.effects.label_underlays`), which the
        picture drawn on cuts: that of the button.
        """
        if not (text and effects.label_has_underlay(style)):
            self.text(area, text, font, color, 0.5, down, one_line, cut)
            return
        outlines, box = self.letters(area, text, font, 0.5, down, one_line, cut)
        letters = Cover(outlines)  # drawn twice: under themselves first, then here
        mask = partial(letters.mask, box=box)
        for layer in effects.label_underlays(style, area, font.size, mask):
            self.paste(layer.pixels, layer.width, layer.x, layer.y)
        self.fill(letters, RGBA.from_hex(color), box)

    def text_height(
        self,
        text: str,
        font: FontStyle,
        width: float,
        one_line: bool = False,
        cut: Callable[[str], list[str]] = _CUTS.split,
    ) -> float:
        """What the lines of ``text`` take once wrapped to ``width``, as :meth:`letters` lays them
        out.
        """
        face = read_face(self._fonts, font.bold, font.italic)
        height = face.ascent(font.size) + face.descent(font.size)
        lines = _lines(face, text, font.size, width, cut)[: 1 if one_line else None]
        return height + math.ceil(height) * (len(lines) - 1)

    def text_width(
        self,
        text: str,
        font: FontStyle,
        width: float,
        one_line: bool = False,
        cut: Callable[[str], list[str]] = _CUTS.split,
    ) -> float:
        """How wide the widest line of ``text`` is once wrapped to ``width``, as :meth:`letters`
        lays them out.
        """
        face = read_face(self._fonts, font.bold, font.italic)
        lines = _lines(face, text, font.size, width, cut)[: 1 if one_line else None]
        return max(face.place(line.rstrip(), font.size)[1] for line in lines)

    def plate_cut(self, font: FontStyle, width: float) -> Callable[[str], list[str]]:
        """What the text of a plate of ``width`` is wrapped by in this font: the pieces of
        ``plate_pieces``, by which the core counts its lines, and, of a piece wider than the plate
        on its own, the cuts of ``_CUTS`` where Qt cuts it too (:func:`_may_part`).
        """
        face = read_face(self._fonts, font.bold, font.italic)

        def cut(paragraph: str) -> list[str]:
            pieces: list[str] = []
            for piece in plate_pieces(paragraph):
                if face.place(piece.rstrip(), font.size)[1] <= width:
                    pieces.append(piece)
                    continue
                for number, part in enumerate(filter(None, _CUTS.split(piece))):
                    if number and not _may_part(pieces[-1], part):
                        pieces[-1] += part
                    else:
                        pieces.append(part)
            return pieces

        return cut

    def letters(
        self,
        area: _Area,
        text: str,
        font: FontStyle,
        across: float,
        down: float,
        one_line: bool = False,
        cut: Callable[[str], list[str]] = _CUTS.split,
    ) -> tuple[list[Polygon], Box | None]:
        """The outlines of the letters of a text laid out in the area (see :meth:`text`), and the
        box that cuts them when they do not fit in it.
        """
        face = read_face(self._fonts, font.bold, font.italic)
        lines = _lines(face, text, font.size, area.width, cut)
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
        return polygons, None if fits else area.pixels()

    def image(
        self,
        area: _Area,
        path: Path | None,
        fit: FitMode,
        opacity: int = 100,
        clip: list[Polygon] | None = None,
    ) -> bool:
        """A picture fitted to the area, at ``opacity`` percent, and, if ``clip`` is given, only
        where it is inside these outlines, with their smooth edges; ``False`` if it cannot be
        read.
        """
        left, top, right, bottom = area.pixels()
        pixels = decode(path, fit, right - left, bottom - top, self._read)
        if pixels is None:
            return False
        pixels = effects.faded(pixels, opacity)
        if clip is not None:
            pixels = clipped(pixels, right - left, clip, left, top)
        self.paste(pixels, right - left, left, top)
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
