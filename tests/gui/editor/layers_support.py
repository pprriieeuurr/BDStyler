"""What the tests of the layers panel share: where the cells of a row are, and how to click them."""

from __future__ import annotations

import warnings
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDragMoveEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QTreeWidgetItem

from bdstyler.gui.layers_panel import LayersPanel
from bdstyler.gui.menu_editor.scene import MenuScene

#: The columns of the panel after the name.
EYE, LOCK = 1, 2
NO_KEYS = Qt.KeyboardModifier.NoModifier
CTRL = Qt.KeyboardModifier.ControlModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier

Shape = list[str | tuple[str, list[str]]]


def shape(panel: LayersPanel) -> Shape:
    """The rows by identifier: ``"logo"``, or ``("group", [members])`` for a group."""
    panel.flush()
    found: Shape = []
    for n in range(panel.topLevelItemCount()):
        item = panel.topLevelItem(n)
        assert item is not None
        if item.childCount():
            children = [item.child(m) for m in range(item.childCount())]
            members = [panel.identifier(child) for child in children if child is not None]
            found.append((panel.identifier(item), members))
        else:
            found.append(panel.identifier(item))
    return found


def selected(panel: LayersPanel) -> set[str]:
    """The identifiers of the selected rows."""
    panel.flush()
    return {panel.identifier(item) for item in panel.selectedItems()}


def row(panel: LayersPanel, ident: str) -> QTreeWidgetItem:
    item = panel.element_item(ident) or panel.group_item(ident)
    assert item is not None, ident
    return item


def cell(panel: LayersPanel, ident: str, column: int = 0) -> QPoint:
    """The centre of a cell of a row, in the viewport."""
    rect = panel.visualItemRect(row(panel, ident))
    header = panel.header()
    x = header.sectionViewportPosition(column) + header.sectionSize(column) // 2
    return QPoint(x, rect.center().y())


def click(
    panel: LayersPanel, ident: str, column: int = 0, keys: Qt.KeyboardModifier = NO_KEYS
) -> None:
    QTest.mouseClick(panel.viewport(), Qt.MouseButton.LeftButton, keys, cell(panel, ident, column))
    QApplication.processEvents()


@contextmanager
def selection_changes(scene: MenuScene) -> Iterator[list[list[str]]]:
    """The selections that the scene announces, one list of identifiers per announcement."""
    changes: list[list[str]] = []

    def record() -> None:
        changes.append(scene.selected_ids())

    scene.selectionChanged.connect(record)
    try:
        yield changes
    finally:
        scene.selectionChanged.disconnect(record)


class Drag:
    """What the viewport of the panel receives while rows are dragged, without the drag loop of
    Qt (which an offscreen window cannot run): the drag moves, the drag leaves, the drop.

    The rows ``moved`` are selected first, as a real drag selects the row it starts on.
    """

    def __init__(self, panel: LayersPanel, moved: Sequence[str]) -> None:
        self.panel = panel
        panel.clearSelection()
        for ident in moved:
            row(panel, ident).setSelected(True)
        self.mime: QMimeData = panel.model().mimeData(panel.selectedIndexes())
        self.position = QPointF()
        self.entered = False

    def _at(self, target: str | None, where: str) -> QPointF:
        if target is None:  # the empty space under the last row
            return QPointF(10.0, self.panel.viewport().height() - 5.0)
        rect = self.panel.visualItemRect(row(self.panel, target))
        y = {
            "above": rect.top() + 1,
            "below": rect.bottom() - 1,
            "on": rect.center().y(),
            "upper half": rect.center().y() - 3,
            "lower half": rect.center().y() + 3,
        }[where]
        return QPointF(rect.center().x(), float(y))

    def over(self, target: str | None, where: str = "above") -> bool:
        """The drag is over a row (its upper edge, "above"; its lower edge, "below"; "on" its
        middle, or its "upper half" or "lower half") or the empty space (``None``); tells
        whether the panel accepts a drop there.
        """
        self.position = self._at(target, where)
        if not self.entered:
            self.entered = True
            with warnings.catch_warnings():  # the only constructor of this event is deprecated
                warnings.simplefilter("ignore", DeprecationWarning)
                enter = QDragEnterEvent(
                    self.position.toPoint(),
                    Qt.DropAction.MoveAction,
                    self.mime,
                    Qt.MouseButton.LeftButton,
                    NO_KEYS,
                )
            QApplication.sendEvent(self.panel.viewport(), enter)
        try:
            event = QDragMoveEvent(
                self.position,
                Qt.DropAction.MoveAction,
                self.mime,
                Qt.MouseButton.LeftButton,
                NO_KEYS,
            )
        except TypeError:  # Qt for Python 6.11 (macOS, oldest Qt): this event only takes a QPoint
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", DeprecationWarning)
                event = QDragMoveEvent(
                    self.position.toPoint(),
                    Qt.DropAction.MoveAction,
                    self.mime,
                    Qt.MouseButton.LeftButton,
                    NO_KEYS,
                )
        event.ignore()
        QApplication.sendEvent(self.panel.viewport(), event)
        return event.isAccepted()

    def leave(self) -> None:
        QApplication.sendEvent(self.panel.viewport(), QDragLeaveEvent())
        self.entered = False

    def drop(self, *, settle: bool = True) -> None:
        """Drops where the drag is; ``settle``: lets the events that follow the drop run."""
        event = QDropEvent(
            self.position,
            Qt.DropAction.MoveAction,
            self.mime,
            Qt.MouseButton.LeftButton,
            NO_KEYS,
        )
        QApplication.sendEvent(self.panel.viewport(), event)
        if settle:
            QApplication.processEvents()
