"""Couleurs RGBA stockées sous forme de texte ``#RRGGBBAA``.

Le texte hexadécimal est lisible dans le fichier projet, indépendant de Qt
(les modèles restent utilisables hors interface) et sans ambiguïté d'ordre des
canaux, contrairement au format ``#AARRGGBB`` de Qt. La conversion vers
``QColor`` se trouve dans :mod:`bdstyler.gui.qt_utils`.

L'alpha compte pour Blu-ray : la palette d'un flux IGS (``PDS``) porte un
canal de transparence 8 bits par entrée.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from bdstyler.i18n import tr

_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


class RGBA(NamedTuple):
    """Couleur 8 bits par canal ; ``a`` = 255 pour opaque."""

    r: int
    g: int
    b: int
    a: int = 255

    @classmethod
    def from_hex(cls, value: str) -> RGBA:
        """Analyse ``#RRGGBB`` ou ``#RRGGBBAA`` (alpha = 255 si absent)."""
        if not _HEX_RE.match(value):
            raise ValueError(
                tr("Couleur invalide : {value!r} (attendu #RRGGBB ou #RRGGBBAA)").format(
                    value=value
                )
            )
        digits = value[1:]
        r, g, b = (int(digits[i : i + 2], 16) for i in (0, 2, 4))
        a = int(digits[6:8], 16) if len(digits) == 8 else 255
        return cls(r, g, b, a)

    def to_hex(self) -> str:
        """Forme canonique ``#RRGGBBAA`` (majuscules)."""
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}{self.a:02X}"


TRANSPARENT = "#00000000"
BLACK = "#000000FF"
WHITE = "#FFFFFFFF"


def normalize_color(value: str) -> str:
    """Retourne la forme canonique ``#RRGGBBAA`` ; lève ``ValueError`` si invalide."""
    return RGBA.from_hex(value).to_hex()


def is_valid_color(value: str) -> bool:
    """Vrai si ``value`` est une couleur ``#RRGGBB`` / ``#RRGGBBAA`` valide."""
    return _HEX_RE.match(value) is not None


def with_alpha(value: str, alpha: int) -> str:
    """Même couleur avec un autre alpha (0–255, borné)."""
    r, g, b, _ = RGBA.from_hex(value)
    return RGBA(r, g, b, max(0, min(255, alpha))).to_hex()
