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

from .base import COORDINATE_LIMIT, FONT_SIZE_LIMIT, STROKE_LIMIT, check_range, new_id
from .color import TRANSPARENT, WHITE, normalize_color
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


@dataclass(kw_only=True)
class TextElement(ElementBase):
    KIND: ClassVar[ElementKind] = ElementKind.TEXT

    text: str = "Texte"
    font: FontStyle = field(default_factory=FontStyle)
    color: str = WHITE
    align: TextAlign = TextAlign.LEFT

    def __post_init__(self) -> None:
        self.color = normalize_color(self.color)


@dataclass(kw_only=True)
class ImageElement(ElementBase):
    KIND: ClassVar[ElementKind] = ElementKind.IMAGE

    path: Path | None = None
    fit: FitMode = FitMode.CONTAIN


@dataclass(kw_only=True)
class ShapeElement(ElementBase):
    KIND: ClassVar[ElementKind] = ElementKind.SHAPE

    shape: ShapeKind = ShapeKind.RECTANGLE
    fill: str = "#3B82F6CC"
    stroke_color: str = TRANSPARENT
    stroke_width: int = 0
    corner_radius: int = 0  # rectangles and speech bubbles only
    rotation: int = 0  # degrees clockwise: 0, 90, 180 or 270

    def __post_init__(self) -> None:
        self.fill = normalize_color(self.fill)
        self.stroke_color = normalize_color(self.stroke_color)
        if self.stroke_width < 0 or self.corner_radius < 0:
            raise ValueError(tr("ShapeElement : épaisseur et rayon doivent être ≥ 0"))
        if self.rotation not in (0, 90, 180, 270):
            raise ValueError(tr("ShapeElement : la rotation doit être 0, 90, 180 ou 270°"))
        check_range("ShapeElement.stroke_width", self.stroke_width, 0, STROKE_LIMIT)
        check_range("ShapeElement.corner_radius", self.corner_radius, 0, COORDINATE_LIMIT)
