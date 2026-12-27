"""The shell that the dialogs share (``bdstyler.gui.design.dialog``)."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication, QLayout

from bdstyler.gui.design.dialog import SIDE_MARGIN, ShellDialog


def sides(layout: QLayout) -> tuple[int, int]:
    margins = layout.contentsMargins()
    return margins.left(), margins.right()


def test_the_header_the_body_and_the_footer_start_at_the_same_edge(qapp: QApplication) -> None:
    dialog = ShellDialog()
    header = dialog.header.layout()
    assert header is not None
    assert header.contentsMargins().left() == SIDE_MARGIN == 24  # the close button stays at 0
    assert sides(dialog.body_layout) == sides(dialog.footer_layout) == (SIDE_MARGIN, SIDE_MARGIN)
