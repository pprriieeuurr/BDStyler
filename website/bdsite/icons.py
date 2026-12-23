"""The icons, as SVG drawings that take the colour of the text around them."""

from __future__ import annotations

import tomllib
from functools import cache

from .config import WEBSITE


@cache
def _drawings() -> dict[str, dict[str, str]]:
    return tomllib.loads((WEBSITE / "data" / "icons.toml").read_text(encoding="utf-8"))


def icon(name: str, size: int = 24, cls: str = "") -> str:
    """The drawing of that name; it says nothing to a screen reader (the text beside it does)."""
    drawings = _drawings()
    more = f' class="{cls}"' if cls else ""
    head = f'<svg{more} width="{size}" height="{size}" viewBox="0 0 24 24" aria-hidden="true"'
    if name in drawings["solid"]:
        return f'{head} fill="currentColor">{drawings["solid"][name]}</svg>'
    return (
        f'{head} fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" '
        f'stroke-linejoin="round">{drawings["line"][name]}</svg>'
    )
