"""Table of a title's tracks, shared by the audio and subtitle lists of the title panel.

Only the **checked** tracks are burned, in the **order** of the table. The widget shows the rows
the panel computed from the model (:class:`TrackRow`) and tells, through its signals, what the
user asks for: burn a track or not, change its language, move it. It never changes the project
itself; the panel does, then gives it its rows again. The panel adds its own buttons before the
arrows (the subtitles' "Add…" and "Remove") and its own rows below them ("At startup").

The "Track" column takes the room that the others leave; the "On the disc" column asks for the
width of its longest text, and no more than leaves the "Track" column its minimum: the table
never scrolls sideways because of it (a text that is cut is whole in the tooltip of its cell). The
title of the first column, which holds a box, gives way before the words of a track do. A row is
as tall as the lines of its "On the disc" cell (a track with a look of its own has two).
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QModelIndex, QObject, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from bdstyler.i18n import tr

from .design.widgets import icon_button
from .pending_entry import SELECT_ALONE, hold_keys, put_cell_entry, take_cell_entry
from .qt_utils import literal_tooltip, tone

__all__ = ["CHECK", "DISC", "LANGUAGE", "TRACK", "TrackRow", "TrackTable"]

CHECK, TRACK, LANGUAGE, DISC = range(4)  # columns of the table
_READ_ONLY = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable


@dataclass(frozen=True)
class TrackRow:
    """A track as the table shows it, computed by the panel from the model."""

    burned: bool
    name: str  # "#3 · PGS · fre", "Fichier · film.srt"…
    language: str  # ISO 639-2 code: the only cell the user edits
    disc: str = ""  # what the burned track becomes on the disc: "1 · copiée"…
    name_tip: str = ""
    disc_tip: str = ""
    burn_tip: str = ""


class TrackTable(QWidget):
    """Table "Burned · Track · Language · On the disc", ↑ ↓ arrows and a message line."""

    burnToggled = Signal(int, bool)  # row, checked
    languageEdited = Signal(int, str)  # row, text typed
    moveRequested = Signal(int, int)  # selected row, -1 (up) or 1 (down)
    selectionChanged = Signal()  # not when set_rows selects a row

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._keys: list[Hashable] = []  # what track each row is, as set_rows was told
        self._languages: list[str] = []  # the language that each row was given
        self.table = QTableWidget(0, 4)
        self.table.setObjectName("trackTable")
        self.table.setHorizontalHeaderLabels(
            [tr("Gravée"), tr("Piste"), tr("Langue"), tr("Sur le disque")]
        )
        header = self.table.horizontalHeader()
        for column in (LANGUAGE, DISC):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        # its width is worked out by ``_fit_columns``: the title of a box is no reason to take the
        # room of a text ("Masterizzata" does not leave "3 · convertita" its own, in a narrow panel)
        header.setSectionResizeMode(CHECK, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(TRACK, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(110)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.viewport().installEventFilter(self)  # the width that the columns share
        self.up_button = icon_button(
            "chevron_up",
            tr("Monter la piste (elle prend un numéro plus petit sur le disque)"),
            size=14,
            variant="box",
        )
        self.up_button.clicked.connect(self._move_up)
        self.down_button = icon_button(
            "chevron_down", tr("Descendre la piste"), size=14, variant="box"
        )
        self.down_button.clicked.connect(self._move_down)
        self._buttons = QHBoxLayout()
        self._buttons.addWidget(self.up_button)
        self._buttons.addWidget(self.down_button)
        self._buttons.addStretch(1)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self._rows = QVBoxLayout(self)
        self._rows.setContentsMargins(0, 0, 0, 0)
        self._rows.addWidget(self.table)
        self._rows.addLayout(self._buttons)
        self._rows.addWidget(self.message)
        self.show_message("")
        self._update_arrows()

    # ---------------------------------------------------------- the panel's own parts
    def add_buttons(self, *buttons: QWidget) -> None:
        """Buttons of the panel, placed before the arrows, in this order."""
        for position, button in enumerate(buttons):
            self._buttons.insertWidget(position, button)

    def add_row(self, row: QLayout) -> None:
        """A row of the panel, between the buttons and the message."""
        self._rows.insertLayout(self._rows.indexOf(self.message), row)

    # ------------------------------------------------------------------- contents
    def set_rows(
        self,
        rows: Sequence[TrackRow],
        *,
        select: int | None = None,
        keys: Sequence[Hashable] = (),
    ) -> None:
        """Shows ``rows``, then selects the row ``select`` (the last one if there are fewer).

        The table's signals are blocked meanwhile: filling it is not an edit by the user. The
        selection of a row that is still there is kept. ``keys`` say what track each row is:
        the selection goes with its track when the rows move, and a language being typed stays
        with it while the track has the language that the row was given, or the one just entered.
        """
        old, self._keys = self._keys, list(keys) or list(range(len(rows)))
        given, self._languages = self._languages, [row.language for row in rows]
        selected = self.selected_row()
        if select is None and selected is not None and selected < len(old):
            select = self._keys.index(old[selected]) if old[selected] in self._keys else None
        current = self.table.currentColumn()  # kept: selecting a row would move it to the box
        blocked = self.table.blockSignals(True)
        try:
            entry = take_cell_entry(self.table)  # closed first: the rows would write over it
            key, language = None, ""
            if entry is not None and entry.row < len(old):
                key, language = old[entry.row], given[entry.row]
            self.table.setRowCount(len(rows))
            for number, row in enumerate(rows):
                for column, item in enumerate(self._items(row)):
                    self.table.setItem(number, column, item)
            self._fit_columns()
            self._fit_rows()
            self._fit_height()
            if select is not None and rows:
                if current < 0:
                    self.table.selectRow(min(select, len(rows) - 1))
                else:
                    self.table.setCurrentCell(min(select, len(rows) - 1), current, SELECT_ALONE)
            if entry is not None and key in self._keys:
                moved = self._keys.index(key)
                entered = entry.line.text.strip().lower()  # as a language is taken in
                keep = rows[moved].language in (language, entered)
                put_cell_entry(self.table, moved, entry, keep=keep)
            elif entry is not None:  # its track is gone: typing on edits none that took its row
                self.table.clearSelection()
                self.table.setCurrentIndex(QModelIndex())
                hold_keys(self.table)
        finally:
            self.table.blockSignals(blocked)
        self._update_arrows()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """The columns are fitted again when the room they share changes (the panel is resized,
        a vertical scroll bar comes or goes)."""
        if watched is self.table.viewport() and event.type() == QEvent.Type.Resize:
            self._fit_columns()
        return False

    def _fit_columns(self) -> None:
        """Gives each column but "Track" the width of its contents, and the "On the disc" one no
        more than leaves the "Track" column its minimum width. The table is then never wider
        than its room, whatever the language, the font or the text of a cell.

        The first column holds a box, and its title can be long ("Masterizzata"): where the room
        is short, the title is cut (down to the box) before the words of a track are.
        """
        header = self.table.horizontalHeader()
        least = header.minimumSectionSize()
        header.setMaximumSectionSize(-1)  # Qt's default: the limit of the last time no longer holds
        for column in (LANGUAGE, DISC):  # even if the table is not displayed yet
            self.table.resizeColumnToContents(column)
        box = max(self.table.sizeHintForColumn(CHECK), least)
        titled = max(box, header.sectionSizeHint(CHECK))
        shared = self.table.viewport().width() - header.sectionSize(LANGUAGE) - least
        header.resizeSection(CHECK, min(titled, max(shared - header.sectionSize(DISC), box)))
        room = shared - header.sectionSize(CHECK)
        if header.sectionSize(DISC) > room:
            header.setMaximumSectionSize(max(room, least))
            self.table.resizeColumnToContents(DISC)

    def _fit_rows(self) -> None:
        """Gives each row the height of the lines of its "On the disc" cell: a table keeps the
        height of one line whatever the text of its cells, and the second one (the look of its own
        that a subtitle track says) was cut, the first ending in "…"."""
        usual = self.table.verticalHeader().defaultSectionSize()
        line = self.table.fontMetrics().lineSpacing()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, DISC)
            more = item.text().count("\n") if item is not None else 0
            self.table.setRowHeight(row, usual + more * line)

    def _fit_height(self) -> None:
        """No taller than its rows: a short list keeps its minimum, without blank room."""
        rows = sum(self.table.rowHeight(row) for row in range(self.table.rowCount()))
        height = self.table.horizontalHeader().sizeHint().height() + rows
        height += 2 * self.table.frameWidth()
        self.table.setMaximumHeight(max(self.table.minimumHeight(), height))

    @staticmethod
    def _items(row: TrackRow) -> tuple[QTableWidgetItem, ...]:
        """The cells of ``row``, in the order of the columns."""
        check = QTableWidgetItem()
        check.setFlags(_READ_ONLY | Qt.ItemFlag.ItemIsUserCheckable)
        check.setCheckState(Qt.CheckState.Checked if row.burned else Qt.CheckState.Unchecked)
        check.setToolTip(row.burn_tip)
        name = QTableWidgetItem(row.name)
        name.setFlags(_READ_ONLY)
        name.setToolTip(literal_tooltip(row.name_tip))
        language = QTableWidgetItem(row.language)
        language.setToolTip(tr("Code ISO 639-2 à trois lettres : fre, eng, ger, spa, und…"))
        disc = QTableWidgetItem(row.disc if row.burned else "—")
        disc.setToolTip(row.disc_tip if row.burned else tr("Non gravée"))
        disc.setFlags(_READ_ONLY)
        return check, name, language, disc

    def selected_row(self) -> int | None:
        rows = {index.row() for index in self.table.selectedIndexes()}
        return rows.pop() if len(rows) == 1 else None

    def show_message(self, text: str, *, error: bool = False) -> None:
        """A sentence under the table, in red for a refusal; hidden when ``text`` is empty."""
        self.message.setText(text)
        self.message.setStyleSheet(f"color: {tone('error')};" if error else "")
        self.message.setVisible(bool(text))

    # -------------------------------------------------------------- user's changes
    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() == CHECK:
            self.burnToggled.emit(item.row(), item.checkState() == Qt.CheckState.Checked)
        elif item.column() == LANGUAGE:
            self.languageEdited.emit(item.row(), item.text())

    def _on_selection_changed(self) -> None:
        self._update_arrows()
        self.selectionChanged.emit()

    def _update_arrows(self) -> None:
        row = self.selected_row()
        self.up_button.setEnabled(row is not None and row > 0)
        self.down_button.setEnabled(row is not None and row < self.table.rowCount() - 1)

    def _move_up(self) -> None:
        self._move(-1)

    def _move_down(self) -> None:
        self._move(1)

    def _move(self, delta: int) -> None:
        row = self.selected_row()
        if row is not None:
            self.moveRequested.emit(row, delta)
