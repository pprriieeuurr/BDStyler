"""Bouton interactif de menu Blu-ray : trois états visuels, navigation, actions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar

from bdstyler.i18n import tr

from .action import Action
from .color import WHITE, normalize_color
from .elements import ElementBase, FontStyle
from .enums import ButtonState, Direction, ElementKind
from .geometry import Rect


@dataclass(kw_only=True)
class StateStyle:
    """Apparence d'un bouton dans *un* état (fond, bordure, couleur du texte)."""

    fill: str = "#00000000"
    border_color: str = WHITE
    border_width: int = 0
    text_color: str = WHITE

    def __post_init__(self) -> None:
        self.fill = normalize_color(self.fill)
        self.border_color = normalize_color(self.border_color)
        self.text_color = normalize_color(self.text_color)
        if self.border_width < 0:
            raise ValueError(tr("StateStyle : l'épaisseur de bordure doit être ≥ 0"))


@dataclass(kw_only=True)
class ButtonStyle:
    """Les trois apparences obligatoires d'un bouton Blu-ray (normal / sélectionné / activé).

    À la compilation chaque état est rasterisé en un objet graphique distinct
    (ODS) du flux IGS ; les trois partagent la palette (≤ 255 couleurs + transparence)
    de la page du menu.
    """

    normal: StateStyle = field(
        default_factory=lambda: StateStyle(
            fill="#1F2937CC", border_color="#4B5563FF", border_width=2, text_color="#E5E7EBFF"
        )
    )
    selected: StateStyle = field(
        default_factory=lambda: StateStyle(
            fill="#2563EBE6", border_color="#FBBF24FF", border_width=4, text_color="#FFFFFFFF"
        )
    )
    activated: StateStyle = field(
        default_factory=lambda: StateStyle(
            fill="#F59E0BF2", border_color="#FFFFFFFF", border_width=4, text_color="#111827FF"
        )
    )
    corner_radius: int = 12

    def __post_init__(self) -> None:
        if self.corner_radius < 0:
            raise ValueError(tr("ButtonStyle : le rayon de coin doit être ≥ 0"))

    def for_state(self, state: ButtonState) -> StateStyle:
        if state is ButtonState.SELECTED:
            return self.selected
        if state is ButtonState.ACTIVATED:
            return self.activated
        return self.normal


@dataclass(kw_only=True)
class Navigation:
    """Voisins directionnels d'un bouton (identifiants de boutons du *même* menu).

    Correspond à ``neighbor_info`` d'un bouton IGS (``upper/lower/left/right_button_id_ref``).
    ``None`` = la touche correspondante ne déplace pas la sélection.
    """

    up: str | None = None
    down: str | None = None
    left: str | None = None
    right: str | None = None

    def get(self, direction: Direction) -> str | None:
        return getattr(self, direction.value)  # type: ignore[no-any-return]

    def set(self, direction: Direction, button_id: str | None) -> None:
        setattr(self, direction.value, button_id)

    def targets(self) -> list[str]:
        """Identifiants cibles non nuls (dans l'ordre haut, bas, gauche, droite)."""
        return [t for t in (self.up, self.down, self.left, self.right) if t is not None]

    def clear_target(self, button_id: str) -> bool:
        """Supprime toute référence à ``button_id`` ; ``True`` si quelque chose a changé."""
        changed = False
        for direction in Direction:
            if self.get(direction) == button_id:
                self.set(direction, None)
                changed = True
        return changed


@dataclass(kw_only=True)
class Button(ElementBase):
    """Bouton : texte et/ou vignette vidéo, trois états, navigation et actions."""

    KIND: ClassVar[ElementKind] = ElementKind.BUTTON

    rect: Rect = field(default_factory=lambda: Rect(0, 0, 360, 90))
    label: str = "Bouton"
    font: FontStyle = field(default_factory=lambda: FontStyle(size=40, bold=True))
    style: ButtonStyle = field(default_factory=ButtonStyle)
    navigation: Navigation = field(default_factory=Navigation)
    actions: list[Action] = field(default_factory=list)
    #: Vignette vidéo : titre dont on extraira une image (à la compilation) à ``thumbnail_time_ms``.
    thumbnail_title_id: str | None = None
    thumbnail_time_ms: int = 0

    def __post_init__(self) -> None:
        if self.thumbnail_time_ms < 0:
            raise ValueError(tr("Button : le temps de vignette ne peut pas être négatif"))
