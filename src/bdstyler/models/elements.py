"""Graphics elements of a menu: text, image, shape (the buttons are in :mod:`.button`).

Note: the imports of this module are deliberately *not deferred* (no ``if TYPE_CHECKING``)
because :func:`typing.get_type_hints` must be able to resolve all the annotations during
JSON deserialization.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

from bdstyler.i18n import tr

from . import shapes
from .base import (
    BLUR_LIMIT,
    COORDINATE_LIMIT,
    FONT_SIZE_LIMIT,
    OUTLINE_LIMIT,
    SHADOW_OFFSET_LIMIT,
    STROKE_LIMIT,
    check_range,
    new_id,
)
from .color import BLACK, SHADOW, TRANSPARENT, WHITE, normalize_color
from .enums import ElementKind, FitMode, ShapeKind, TextAlign
from .geometry import Rect


@dataclass(kw_only=True)
class FontStyle:
    """Font of a text or a button; the size is in pixels of the graphics plane."""

    family: str = "Arial"
    size: int = 48
    bold: bool = False
    italic: bool = False

    def __post_init__(self) -> None:
        if self.size < 1:
            raise ValueError(tr("FontStyle : la taille doit être ≥ 1 px"))
        check_range("FontStyle.size", self.size, 1, FONT_SIZE_LIMIT)


@dataclass(kw_only=True)
class ElementBase:
    """Properties shared by all the elements placed on a menu.

    The order in ``Menu.elements`` is the stacking order (the last one is in the foreground).
    """

    id: str = field(default_factory=new_id)
    name: str = ""  # free name shown in the editor (optional)
    rect: Rect = field(default_factory=lambda: Rect(0, 0, 200, 100))
    visible: bool = True  # unchecked: neither shown in the editor nor burned on the disc
    locked: bool = False  # locked: neither movable nor resizable
    #: Elements that share it are grouped (the editor selects and moves them together); ``None``:
    #: not grouped. A group of a single element is none (see :mod:`bdstyler.core.groups`).
    group_id: str | None = None

    def extent_of(self, rect: Rect) -> Rect:
        """The box by which the element would be placed in its menu if ``rect`` were its own:
        what is kept inside the frame, snapped and aligned.

        It is ``rect`` itself, but for a shape turned a quarter turn. A shadow, an outline or a
        shape turned by another angle may go beyond it: the edge of the picture cuts them.
        """
        return rect

    @property
    def extent(self) -> Rect:
        """The box by which the element is placed in its menu (:meth:`extent_of` its ``rect``)."""
        return self.extent_of(self.rect)

    def rect_of(self, extent: Rect) -> Rect:
        """The ``rect`` that the element has when the box by which it is placed in its menu is
        ``extent``: the one that :meth:`extent_of` gives ``extent`` for.
        """
        return extent

    def footprint(self, rect: Rect | None = None) -> Rect:
        """What the element must keep inside the frame and clear of the other buttons, if ``rect``
        (its own without it) were its own: its :meth:`extent_of`, and for a button whose label is
        apart from its video picture, that label too (:meth:`.button.Button.footprint`).
        """
        return self.extent_of(self.rect if rect is None else rect)

    def kept_inside(self, rect: Rect, bounds: Rect) -> Rect:
        """``rect`` moved, without a change of size, so that the :meth:`footprint` that it would
        give the element lies inside ``bounds``; larger than them, that box starts at their
        corner.
        """
        footprint = self.footprint(rect)
        inside = footprint.clamped_into(bounds)
        return rect.moved(inside.x - footprint.x, inside.y - footprint.y)

    def in_frame(self, rect: Rect, bounds: Rect) -> bool:
        """Whether the element would be in the frame ``bounds`` of its menu if ``rect`` were its
        own: what the check of a project asks of each element (``element.outside``).

        ``rect`` must lie inside the frame: a button is an object of the disc, which must fit in
        the graphics plane (with its label if that is apart from it, see :meth:`footprint`), and
        a text or an image is judged as one. Only a shape may go beyond the frame
        (:meth:`ShapeElement.in_frame`).
        """
        return bounds.contains(self.footprint(rect))


@dataclass(kw_only=True)
class TextElement(ElementBase):
    KIND: ClassVar[ElementKind] = ElementKind.TEXT

    text: str = "Texte"
    font: FontStyle = field(default_factory=FontStyle)
    color: str = WHITE
    align: TextAlign = TextAlign.LEFT
    #: The title whose name the text shows: renamed, the video renames the text too
    #: (:mod:`bdstyler.core.title_names`). ``None``: a text of its own.
    name_title_id: str | None = None
    outline_color: str = BLACK
    outline_width: int = 0  # pixels around the letters; 0: no outline
    shadow: bool = False
    shadow_color: str = SHADOW
    shadow_dx: int = 4  # pixels to the right (negative: to the left)
    shadow_dy: int = 4  # pixels down (negative: up)
    shadow_blur: int = 6  # pixels; 0: sharp edges

    def __post_init__(self) -> None:
        self.color = normalize_color(self.color)
        self.outline_color = normalize_color(self.outline_color)
        check_range("TextElement.outline_width", self.outline_width, 0, OUTLINE_LIMIT)
        check_shadow(self)


@dataclass(kw_only=True)
class ImageElement(ElementBase):
    KIND: ClassVar[ElementKind] = ElementKind.IMAGE

    path: Path | None = None
    fit: FitMode = FitMode.CONTAIN
    opacity: int = 100  # percent; 0: the picture is not drawn

    def __post_init__(self) -> None:
        check_range("ImageElement.opacity", self.opacity, 0, 100)


@dataclass(kw_only=True)
class ShapeElement(ElementBase):
    KIND: ClassVar[ElementKind] = ElementKind.SHAPE

    shape: ShapeKind = ShapeKind.RECTANGLE
    fill: str = "#3B82F6CC"
    stroke_color: str = TRANSPARENT
    stroke_width: int = 0
    corner_radius: int = 0  # rectangles and speech bubbles only
    rotation: int = 0  # degrees clockwise about the centre of the box, 0 to 359
    gradient: bool = False  # the fill goes from ``fill`` to ``gradient_color``
    gradient_color: str = "#1E3A8ACC"
    #: Degrees clockwise, 0 to 359: 0 goes from left to right, 90 from top to bottom. It turns
    #: with the shape.
    gradient_angle: int = 90
    shadow: bool = False
    shadow_color: str = SHADOW
    shadow_dx: int = 4  # pixels to the right (negative: to the left)
    shadow_dy: int = 4  # pixels down (negative: up)
    shadow_blur: int = 6  # pixels; 0: sharp edges

    def __post_init__(self) -> None:
        self.fill = normalize_color(self.fill)
        self.stroke_color = normalize_color(self.stroke_color)
        self.gradient_color = normalize_color(self.gradient_color)
        if self.stroke_width < 0 or self.corner_radius < 0:
            raise ValueError(tr("ShapeElement : épaisseur et rayon doivent être ≥ 0"))
        check_range("ShapeElement.rotation", self.rotation, 0, 359)
        check_range("ShapeElement.stroke_width", self.stroke_width, 0, STROKE_LIMIT)
        check_range("ShapeElement.corner_radius", self.corner_radius, 0, COORDINATE_LIMIT)
        check_range("ShapeElement.gradient_angle", self.gradient_angle, 0, 359)
        check_shadow(self)

    def extent_of(self, rect: Rect) -> Rect:
        return shapes.extent(rect, self.rotation)

    def rect_of(self, extent: Rect) -> Rect:
        return shapes.unturned(extent, self.rotation)

    def in_frame(self, rect: Rect, bounds: Rect) -> bool:
        """A shape may go beyond its menu, where it is cut: it is in the frame as long as some of
        ``rect``, or of the box that ``rect`` becomes at a quarter turn, is in it. Two boxes that
        only share an edge have nothing in common: a shape is refused when neither of these two
        boxes has a pixel in the menu.

        A shape is only painted into the background picture, where both renderers cut what is
        beyond the menu: nothing else on the disc is made from it. Its rotation is not read, so
        turning a shape never changes the answer: a shape that passes may show nothing, when its
        angle puts all that it draws beyond the menu. And :meth:`kept_inside`, which brings one
        of the two boxes into the frame at any angle, never gives a rectangle that is refused
        here.
        """
        return bounds.intersects(rect) or bounds.intersects(shapes.extent(rect, 90))


def check_shadow(owner: object, prefix: str = "") -> None:
    """The color and the limits of a shadow: the same under a text, under a shape and under the
    label of a button, whose settings are named ``prefix`` and then as those of the elements.
    """
    kind = type(owner).__name__
    color = f"{prefix}shadow_color"
    setattr(owner, color, normalize_color(getattr(owner, color)))
    for axis in ("dx", "dy"):
        name = f"{prefix}shadow_{axis}"
        offset = getattr(owner, name)
        check_range(f"{kind}.{name}", offset, -SHADOW_OFFSET_LIMIT, SHADOW_OFFSET_LIMIT)
    blur = f"{prefix}shadow_blur"
    check_range(f"{kind}.{blur}", getattr(owner, blur), 0, BLUR_LIMIT)
