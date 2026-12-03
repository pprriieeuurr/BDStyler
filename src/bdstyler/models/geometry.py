"""Géométrie entière des éléments de menu (coordonnées en pixels du plan graphique)."""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.i18n import tr


@dataclass(frozen=True, slots=True)
class Rect:
    """Rectangle en pixels ; l'origine (0, 0) est le coin haut-gauche du menu.

    Immuable : on remplace le rectangle d'un élément au lieu de le modifier, ce
    qui simplifie l'annulation/rétablissement (l'ancienne valeur est conservée
    telle quelle). Les coordonnées sont entières car ``button_horizontal_position``
    et ``object_horizontal_position`` d'un flux IGS sont des entiers 16 bits.
    """

    # Pas de valeurs par défaut : un fichier projet dont une coordonnée manque est corrompu et
    # doit être signalé, pas « réparé » silencieusement.
    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width < 1 or self.height < 1:
            raise ValueError(
                tr("Rect : dimensions invalides ({width}×{height})").format(
                    width=self.width, height=self.height
                )
            )

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.width / 2, self.y + self.height / 2

    def moved(self, dx: int, dy: int) -> Rect:
        return Rect(self.x + dx, self.y + dy, self.width, self.height)

    def contains(self, other: Rect) -> bool:
        """Vrai si ``other`` est entièrement à l'intérieur de ce rectangle."""
        return (
            other.x >= self.x
            and other.y >= self.y
            and other.right <= self.right
            and other.bottom <= self.bottom
        )

    def intersects(self, other: Rect) -> bool:
        return not (
            other.x >= self.right
            or other.right <= self.x
            or other.y >= self.bottom
            or other.bottom <= self.y
        )

    def clamped_into(self, bounds: Rect) -> Rect:
        """Décale le rectangle (sans le redimensionner) pour qu'il tienne dans ``bounds``.

        Si le rectangle est plus grand que ``bounds`` il est aligné sur son bord
        haut-gauche.
        """
        x = min(max(self.x, bounds.x), max(bounds.x, bounds.right - self.width))
        y = min(max(self.y, bounds.y), max(bounds.y, bounds.bottom - self.height))
        return Rect(x, y, self.width, self.height)
