"""RGBA colors stored as ``#RRGGBBAA`` text.

Hexadecimal text is readable in the project file, independent of Qt (the models remain
usable outside the interface) and unambiguous about the order of the channels, unlike Qt's
``#AARRGGBB`` format. The conversion to ``QColor`` is in :mod:`bdstyler.gui.qt_utils`.

Alpha matters for Blu-ray: the palette of an IGS stream (``PDS``) carries an 8-bit
transparency channel per entry.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from bdstyler.i18n import tr

_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


class RGBA(NamedTuple):
    """8 bits per channel color; ``a`` = 255 for opaque."""

    r: int
    g: int
    b: int
    a: int = 255

    @classmethod
    def from_hex(cls, value: str) -> RGBA:
        """Parses ``#RRGGBB`` or ``#RRGGBBAA`` (alpha = 255 if absent)."""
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
        """Canonical ``#RRGGBBAA`` form (uppercase)."""
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}{self.a:02X}"


TRANSPARENT = "#00000000"
BLACK = "#000000FF"
WHITE = "#FFFFFFFF"
#: The color of a shadow until another one is chosen: black, which lets what is under it show.
SHADOW = "#00000099"


def normalize_color(value: str) -> str:
    """Returns the canonical ``#RRGGBBAA`` form; raises ``ValueError`` if invalid."""
    return RGBA.from_hex(value).to_hex()


def is_valid_color(value: str) -> bool:
    """True if ``value`` is a valid ``#RRGGBB`` / ``#RRGGBBAA`` color."""
    return _HEX_RE.match(value) is not None


def with_alpha(value: str, alpha: int) -> str:
    """Same color with another alpha (0–255, clamped)."""
    r, g, b, _ = RGBA.from_hex(value)
    return RGBA(r, g, b, max(0, min(255, alpha))).to_hex()
