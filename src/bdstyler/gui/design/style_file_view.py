"""The style sheet rules of the File view.

Added to those of :mod:`.theme`.
"""

from __future__ import annotations

from .tokens import Theme

__all__ = ["rules"]


def rules(colors: Theme) -> str:
    """The rules of the File view, in ``colors``."""
    return f"""
/* ==== File view ============================================================ */
/* The lists draw their cards themselves, on the ground of what holds them. */
QListWidget#templateGallery, QListWidget#recentList {{
    background: transparent; border: none; border-radius: 0; padding: 0;
}}
QListWidget#variantPicker {{
    background: transparent; border: 1px solid transparent; border-radius: 0; padding: 0;
}}
QFrame#templateDock {{
    background: {colors.header}; border: none; border-top: 1px solid {colors.border};
}}
QLabel#templateName {{ font-size: 20px; font-weight: 700; }}
QLabel#resolutionBadge {{
    background: {colors.accent_soft}; color: {colors.link}; border: 1px solid {colors.accent};
    border-radius: 8px; padding: 1px 9px; font-size: 11px; font-weight: 600;
}}
QLabel#templateSummary {{ color: {colors.text_soft}; }}
QFrame#templateChip {{
    background: {colors.field}; border: 1px solid {colors.field_border}; border-radius: 7px;
}}
QFrame#templateChip QLabel {{ color: {colors.text_soft}; font-size: 12px; font-weight: 500; }}
QPushButton#fileButton {{ padding: 6px 14px; }}
QPushButton#createButton {{
    padding: 8px 22px; border-radius: 10px; font-size: 15px; min-height: 24px;
}}
"""
