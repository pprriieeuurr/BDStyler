"""Values typed and not entered yet: the cell of a table of the panel of a title, kept while the
table is filled again under it, and the field in use, whose value is entered before it is too late.

The panel is filled again from the project after any change, also one that has nothing to do with
the cell being typed in (a menu reordered, a disc chosen in the toolbar). Writing an item over an
open editor replaces its text with the value of the project: the entry is taken out first, and put
back for the same chapter or track.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from PySide6.QtCore import QItemSelectionModel
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QLineEdit,
    QTableWidget,
    QWidget,
)
from shiboken6 import isValid

__all__ = [
    "SELECT_ALONE",
    "CellEntry",
    "InPlaceField",
    "LineState",
    "enter_typed_field",
    "put_cell_entry",
    "take_cell_entry",
]

#: Selects a row and no other. Without it, ``selectRow`` and ``setCurrentCell`` add the row to an
#: extended selection, or take it out of it, while Ctrl is held, as it is at Ctrl+S or Ctrl+Z.
SELECT_ALONE = (
    QItemSelectionModel.SelectionFlag.ClearAndSelect | QItemSelectionModel.SelectionFlag.Rows
)


@runtime_checkable
class InPlaceField(Protocol):
    """A field written when its entry ends, which can take what is typed without being left."""

    def enter_in_place(self) -> None: ...


@dataclass(frozen=True)
class LineState:
    """What a line holds while it is typed in."""

    text: str
    typed: bool  # changed by the user since the line was given its text
    cursor: int
    selection_start: int  # -1 without a selection
    selection_length: int

    @classmethod
    def of(cls, line: QLineEdit) -> LineState:
        return cls(
            line.text(),
            line.isModified(),
            line.cursorPosition(),
            line.selectionStart(),
            len(line.selectedText()),
        )

    def put_back(self, line: QLineEdit) -> None:
        """Gives ``line`` the text, the cursor and the selection again."""
        line.setText(self.text)
        self.put_back_cursor(line)

    def put_back_cursor(self, line: QLineEdit) -> None:
        """The cursor and the selection of a ``line`` that holds the text already."""
        line.setModified(self.typed)
        start, length = self.selection_start, self.selection_length
        if start < 0:
            line.setCursorPosition(self.cursor)
        elif self.cursor == start:  # selected towards the left
            line.setSelection(start + length, -length)
        else:
            line.setSelection(start, length)


@dataclass(frozen=True)
class CellEntry:
    """A cell being typed in: where it was, and what its editor held."""

    row: int
    column: int
    line: LineState


def take_cell_entry(table: QTableWidget) -> CellEntry | None:
    """The entry under way in ``table``, if any: its editor is closed without writing."""
    index = table.currentIndex()
    editor = table.indexWidget(index) if index.isValid() else None
    if not isinstance(editor, QLineEdit):
        return None
    entry = CellEntry(index.row(), index.column(), LineState.of(editor))
    table.closeEditor(editor, QAbstractItemDelegate.EndEditHint.NoHint)
    return entry


def put_cell_entry(table: QTableWidget, row: int, entry: CellEntry, *, keep: bool) -> None:
    """Opens the cell of ``entry`` again, in ``row``: as it was left (``keep``), else with the
    value that the project now has there.
    """
    table.setCurrentCell(row, entry.column, SELECT_ALONE)
    item = table.item(row, entry.column)
    if item is not None:
        table.editItem(item)
    editor = table.indexWidget(table.currentIndex())
    if keep and isinstance(editor, QLineEdit):
        entry.line.put_back(editor)


def enter_typed_field(window: QWidget) -> None:
    """Enters what is typed in the field in use in ``window`` and not entered yet, as leaving the
    field does, without leaving it: saving the project, compiling it or giving it up sees what was
    typed (a shortcut or a button that takes no focus leaves no field), and typing goes on where
    it was. The editor of a cell stays open.
    """
    field = QApplication.focusWidget()
    if field is None or not _is_in(field, window):
        field = window.focusWidget()  # the window not active yet, after a dialog
    if isinstance(field, InPlaceField):
        field.enter_in_place()
        return
    line = field.lineEdit() if isinstance(field, QAbstractSpinBox) else field
    if field is None or not isinstance(line, QLineEdit) or not line.isModified():
        return
    state = LineState.of(line)
    view = _view_of_editor(field)
    if view is not None:
        view.commitData(field)  # written, and the editor stays open
        if isValid(line):
            state.put_back(line)  # the view has given the editor its text again
            # Written: nothing is left to enter. Still marked as typed, the name of a layer would
            # stay in its line at an Undo (``LayerDelegate``), and be written again on leaving it.
            line.setModified(False)
    elif isinstance(field, QAbstractSpinBox) and field.hasAcceptableInput():
        field.interpretText()  # not for a number half typed, which would give way to the old one
        if line.text() == state.text:
            state.put_back_cursor(line)


def _is_in(widget: QWidget, window: QWidget) -> bool:
    parent: QWidget | None = widget
    while parent is not None and parent is not window:
        parent = parent.parentWidget()
    return parent is window


def _view_of_editor(field: QWidget) -> QAbstractItemView | None:
    """The view that ``field`` is the editor of a cell of, if it is one."""
    viewport = field.parentWidget()
    view = viewport.parentWidget() if viewport is not None else None
    if isinstance(view, QAbstractItemView) and view.viewport() is viewport:
        return view
    return None
