"""The look of the other dialogs (Preferences, color palette, templates, recovery, unexpected
error, thumbnail picker): the rules of their style sheet, added to those of :mod:`.theme`, the
title of their sections, the buttons of their footers and their height.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QDialogButtonBox, QHBoxLayout, QLabel, QWidget

from .. import screen_fit
from .chrome import custom_chrome_supported
from .dialog import ShellDialog
from .tokens import Theme, current
from .widgets import Dot, label

__all__ = ["add_footer_box", "grow_to_content", "rules", "section_title", "size_to_content"]


def section_title(title: str | QLabel) -> QWidget:
    """A dot and a title in capitals above a part of a dialog, as in the concept drawings.

    ``title``: the text, or a label of the dialog whose text changes. The capitals are those of
    the font: the text itself stays as written, for the translations and screen readers.
    """
    caption = label(title) if isinstance(title, str) else title
    caption.setProperty("role", "dialogSection")
    font = caption.font()
    font.setCapitalization(QFont.Capitalization.AllUppercase)
    caption.setFont(font)
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(Dot(current().accent, 8), 0, Qt.AlignmentFlag.AlignVCenter)
    layout.addWidget(caption, 1)
    return row


def add_footer_box(dialog: ShellDialog, buttons: QDialogButtonBox) -> None:
    """Puts ``buttons`` across the footer of ``dialog``: the main one at its right, the one that
    gives up beside it, the other ones at its left.
    """
    # The layout of macOS is the one of Qt that does this: the main button last.
    layout = QDialogButtonBox.ButtonLayout.MacLayout.value
    buttons.setStyleSheet(f"QDialogButtonBox {{ button-layout: {layout}; }}")
    dialog.add_footer(buttons)


def size_to_content(dialog: ShellDialog) -> None:
    """Opens ``dialog`` as high as its content, within its screen: the size that Qt gives a
    window stops at two thirds of the screen, which would squeeze the wrapped texts of a dialog
    on a small one. Once built, before it is shown.
    """
    layout = dialog.outer_layout
    width = max(dialog.minimumWidth(), dialog.sizeHint().width())
    if layout.hasHeightForWidth():
        height = layout.totalHeightForWidth(width)
    else:
        height = dialog.sizeHint().height()
    # Where the system draws the title bar, the header is hidden when it is shown.
    if not custom_chrome_supported() and dialog.header.extras.count() == 0:
        height -= dialog.header.maximumHeight()
    _resize_within_screen(dialog, width, height)


def grow_to_content(dialog: ShellDialog) -> None:
    """Makes ``dialog`` higher when a text that changed asks for more room."""
    layout = dialog.outer_layout
    layout.activate()
    needed = layout.totalHeightForWidth(dialog.width())
    if needed > dialog.height():
        _resize_within_screen(dialog, dialog.width(), needed)


def _resize_within_screen(dialog: ShellDialog, width: int, height: int) -> None:
    """Resizes ``dialog``, never beyond the room that its screen leaves a window (the one that
    the dialogs that report on an operation have, see :func:`~bdstyler.gui.screen_fit.room`)."""
    allowed = screen_fit.room(screen_fit.available_geometry(dialog))
    dialog.resize(min(width, allowed.width()), min(height, allowed.height()))


def rules(colors: Theme) -> str:
    """The rules of the other dialogs, in ``colors``."""
    return f"""
/* ==== the other dialogs ==================================================== */
QLabel[role="dialogSection"] {{ color: {colors.link}; font-size: 11px; font-weight: 700; }}
QLabel[role="dialogWarning"] {{ color: {colors.warning_text}; }}
/* A secondary or destructive button keeps its look while it is the one that Enter presses (it
   has the focus): a border of the main color says it, not the look of the primary button. */
QPushButton[variant="secondary"]:default {{
    background: {colors.control}; color: {colors.text}; border: 1px solid {colors.accent};
    font-weight: 400;
}}
QPushButton[variant="secondary"]:default:hover {{ background: {colors.hover}; }}
QPushButton[variant="secondary"]:default:pressed {{ background: {colors.pressed}; }}
QPushButton[variant="danger"]:default {{
    background: {colors.control}; color: {colors.danger}; border: 1px solid {colors.danger};
    font-weight: 400;
}}
QPushButton[variant="danger"]:default:hover {{ background: {colors.hover}; }}
QPushButton[variant="danger"]:default:pressed {{ background: {colors.pressed}; }}
/* What the Preferences find of ffmpeg and ffprobe. */
QFrame#toolStatus {{
    background: {colors.field}; border: 1px solid {colors.border}; border-radius: 8px;
}}
QFrame#toolStatus[problem="true"] {{ border-color: {colors.warning}; }}
/* The swatches of the main color: a ring around the one chosen. */
QToolButton#accentSwatch {{
    background: transparent; border: 1px solid transparent; border-radius: 8px; padding: 2px;
}}
QToolButton#accentSwatch:hover {{ background: {colors.hover}; }}
QToolButton#accentSwatch:checked {{ border-color: {colors.text_soft}; }}
QToolButton#accentSwatch:focus {{ border-color: {colors.accent}; }}
/* The color palette. */
QPushButton#paletteColor {{
    background: {colors.field}; text-align: left; padding: 5px 10px;
}}
QPushButton#paletteColor:hover {{ background: {colors.hover}; }}
QFrame#palettePreview {{
    background: {colors.canvas}; border: 1px solid {colors.border}; border-radius: 10px;
}}
/* The copies of projects to recover, the trace of an error. */
QListWidget#recoveryList::item {{ padding: 7px 10px; }}
QPlainTextEdit#errorDetails {{
    background: {colors.canvas}; color: {colors.text_soft}; padding: 8px 10px;
}}
"""
