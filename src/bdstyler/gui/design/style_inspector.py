"""The style sheet rules of the side panels.

Added to those of :mod:`.theme`.
"""

from __future__ import annotations

from .tokens import Theme

__all__ = ["rules"]


def rules(colors: Theme) -> str:
    """The rules of the side panels, in ``colors``."""
    return f"""
/* ==== sections of the inspector ============================================ */
QToolButton#formSectionHeader, QToolButton#formSectionHeader:checked {{
    background: transparent; border: 1px solid transparent; border-radius: 5px;
    color: {colors.text_soft}; font-size: 12px; font-weight: 700; padding: 3px 6px 3px 0;
}}
QToolButton#formSectionHeader:hover {{ color: {colors.text}; }}
QToolButton#formSectionHeader:focus {{ border-color: {colors.accent}; }}
/* The title of the body of a section is drawn by its header, not by the group box. */
QGroupBox#formSectionBox {{ border: none; margin: 0; padding: 0; font-weight: 400; }}
QGroupBox#formSectionBox::title {{
    color: transparent; width: 0; height: 0; margin: 0; padding: 0; top: 0;
}}
#formSection QLineEdit, #formSection QSpinBox, #formSection QComboBox {{ min-height: 20px; }}
/* shown, not chosen: a frame would make it look like a field */
QLabel#menu-size {{ color: {colors.text_soft}; padding: 5px 0; }}
QFrame#discCheck {{
    background: {colors.control}; border: 1px solid {colors.field_border}; border-radius: 8px;
}}
QFrame#discCheck QLabel#discCheckText {{ color: {colors.text_soft}; font-size: 12px; }}
QFrame#discCheck[state="warning"] {{
    background: {colors.warning_soft}; border-color: {colors.warning};
}}
QFrame#discCheck[state="warning"] QLabel#discCheckText {{ color: {colors.warning_text}; }}
QToolButton#paletteSwatch {{ padding: 3px; border-color: {colors.field_border}; }}
QToolButton#paletteSwatch:hover, QToolButton#paletteSwatch:focus {{
    border-color: {colors.accent};
}}
#actionList, #titleList {{ border-color: {colors.field_border}; }}
#actionList:focus, #titleList:focus {{ border-color: {colors.accent}; }}
/* The panel of the layers paints the background of its rows itself, one shape per row. */
QTreeView#layersPanel::item, QTreeView#layersPanel::item:hover,
QTreeView#layersPanel::item:selected {{ background: transparent; border: none; padding: 0; }}
QTreeView#layersPanel QLineEdit {{ min-height: 0; padding: 1px 4px; }}
/* ==== narrower buttons and tables in the panel on the right ================ */
#inspector QPushButton {{ padding-left: 10px; padding-right: 10px; }}
/* for two buttons side by side */
#inspector QPushButton[variant="tight"] {{ padding-left: 8px; padding-right: 8px; }}
#inspector QPushButton[variant="link"] {{ padding: 1px 3px; }}
#inspector QPushButton[variant="primary"]:focus {{ padding-left: 9px; padding-right: 9px; }}
QTableWidget#trackTable QHeaderView::section, QTableWidget#chapterTable QHeaderView::section {{
    padding: 4px;
}}
QTableWidget#chapterTable QHeaderView {{ background: {colors.field}; }}
QTableWidget#chapterTable QTableCornerButton::section {{
    background: {colors.dialog_header}; border: none;
}}
"""
