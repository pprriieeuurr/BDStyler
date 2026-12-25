"""The two steps that every laid-out menu goes through: a grid of cells, then its navigation.

The templates (:mod:`bdstyler.core.templates`) draw each menu by hand with these two helpers, and
the chapter menus that BDStyler generates (:mod:`bdstyler.core.chapter_menus`) are laid out with
the same ones, so that a generated page and a template page are made alike. No Qt here.
"""

from __future__ import annotations

from bdstyler.core.navigation import auto_navigation
from bdstyler.models import Menu, Rect

__all__ = ["finish", "grid"]


def grid(
    columns: int, rows: int, *, x: int, y: int, width: int, height: int, gap_x: int, gap_y: int
) -> list[Rect]:
    """Cells of a grid, row by row."""
    return [
        Rect(x + column * (width + gap_x), y + row * (height + gap_y), width, height)
        for row in range(rows)
        for column in range(columns)
    ]


def finish(menu: Menu) -> Menu:
    """Navigation computed from the layout; the first button is selected on opening."""
    buttons = menu.buttons()
    navigation = auto_navigation(buttons)
    for button in buttons:
        button.navigation = navigation[button.id]
    menu.default_button_id = buttons[0].id if buttons else None
    return menu
