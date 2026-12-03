"""Éléments graphiques d'un menu : texte, image, forme (les boutons sont dans :mod:`.button`).

Note : les imports de ce module sont volontairement *non différés* (pas de
``if TYPE_CHECKING``) car :func:`typing.get_type_hints` doit pouvoir résoudre
toutes les annotations lors de la désérialisation JSON.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

from bdstyler.i18n import tr

from .base import new_id
from .color import TRANSPARENT, WHITE, normalize_color
from .enums import ElementKind, FitMode, ShapeKind, TextAlign
from .geometry import Rect


@dataclass(kw_only=True)
class FontStyle:
    """Police d'un texte ou d'un bouton ; la taille est en pixels du plan graphique."""

    family: str = "Arial"
    size: int = 48
    bold: bool = False
    italic: bool = False

    def __post_init__(self) -> None:
        if self.size < 1:
            raise ValueError(tr("FontStyle : la taille doit être ≥ 1 px"))


@dataclass(kw_only=True)
class ElementBase:
    """Propriétés communes à tous les éléments posés sur un menu.

    L'ordre dans ``Menu.elements`` est l'ordre d'empilement (le dernier est au premier plan).
    """

    id: str = field(default_factory=new_id)
    name: str = ""  # nom libre affiché dans l'éditeur (facultatif)
    rect: Rect = field(default_factory=lambda: Rect(0, 0, 200, 100))
    visible: bool = True  # décoché : ni affiché dans l'éditeur, ni gravé sur le disque
    locked: bool = False  # verrouillé : ni déplaçable ni redimensionnable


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
    corner_radius: int = 0  # rectangles uniquement

    def __post_init__(self) -> None:
        self.fill = normalize_color(self.fill)
        self.stroke_color = normalize_color(self.stroke_color)
        if self.stroke_width < 0 or self.corner_radius < 0:
            raise ValueError(tr("ShapeElement : épaisseur et rayon doivent être ≥ 0"))
