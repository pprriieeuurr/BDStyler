"""The tooltip of a title shows its name as it is written, in both interfaces.

Qt guesses whether a tooltip is rich text: a title named "<b>Film</b>" was shown in bold without
its tags, and what followed a "<" in a name was lost.
"""

from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QApplication

from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern.window import ModernWindow

NAME = "<b>Film</b> & <suite"


def shown(tooltip: str) -> list[str]:
    """The lines that Qt shows for ``tooltip``, as it reads it."""
    document = QTextDocument()
    document.setHtml(tooltip)
    return re.split("[\n\u2028]", document.toPlainText())


def tooltip(window: MainWindow, title_id: str) -> str:
    """The tooltip of the title where the window lists the titles."""
    if isinstance(window, ModernWindow):
        videos = window._navigation.video_list
        rows = [videos.item(row) for row in range(videos.count())]
        role = Qt.ItemDataRole.UserRole
        return next(item.toolTip() for item in rows if item.data(role) == title_id)
    root = window._tree.topLevelItem(0)
    assert root is not None
    children = [root.child(row) for row in range(root.childCount())]
    return next(
        child.toolTip(0)
        for child in children
        if child.data(0, Qt.ItemDataRole.UserRole) == ("title", title_id)
    )


def test_the_tooltip_of_a_title_shows_its_name_as_written(window: MainWindow) -> None:
    doc = window.document
    title = doc.project.titles[0]
    doc.apply_title_field(title.id, "name", NAME)
    QApplication.processEvents()
    first, *report = shown(tooltip(window, title.id))
    assert first.startswith(f"{NAME} — ")
    assert report  # the lines of the report stay lines
