"""The style sheet rules of the menu editor.

Added to those of :mod:`.theme`.
"""

from __future__ import annotations

from .tokens import Theme

__all__ = ["rules"]


def rules(colors: Theme) -> str:
    """The rules of the menu editor, in ``colors``."""
    # The view paints its canvas itself (menu_editor/view.py): a background given to it here
    # would not reach its viewport. These rules are about its scroll bars, shown when zoomed in.
    return f"""
/* ==== menu editor ========================================================== */
#menuCanvas {{ border: none; }}
#menuCanvas QScrollBar {{ background: {colors.canvas}; }}
#menuCanvas::corner {{ background: {colors.canvas}; border: none; }}
"""
