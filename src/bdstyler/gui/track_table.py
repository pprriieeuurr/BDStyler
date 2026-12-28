"""Table of a title's tracks, shared by the audio and subtitle lists of the title panel.

Only the **checked** tracks are burned, in the **order** of the table. The widget shows the rows
the panel computed from the model (:class:`TrackRow`) and tells, through its signals, what the
user asks for: burn a track or not, change its language, move it. It never changes the project
itself; the panel does, then gives it its rows again. The panel adds its own buttons before the
arrows (the subtitles' "Add…" and "Remove") and its own rows below them ("At startup").

The "Track" column takes the room that the others leave; the "Disc" column asks for the width of
its longest text, and no more than leaves the "Track" column its minimum: the table never scrolls
sideways because of it (a text that is cut is whole in the tooltip of its cell). The first column,
which holds a box, is as wide as the box and has no title: the word took the room of the names of
the tracks; its tooltip says what the box does. A name too long for its column goes on to the next
lines (the name of a file, which has no space, after its dots and underscores), and a row is as
tall as its lines. Where a name would still be cut, "Disc" gives it room: what it says goes on to
a second line, as a track with a look of its own already does. The table is as tall as its rows,
and scrolls only past the height of ten single ones.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass
from functools import partial

from PySide6.QtCore import (
    QEvent,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QRect,
    Qt,
    Signal,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QScrollArea,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from bdstyler.i18n import tr

from .design.widgets import icon_button, set_tone
from .pending_entry import SELECT_ALONE, hold_keys, put_cell_entry, take_cell_entry
from .qt_utils import NamedEditorDelegate, literal_tooltip

__all__ = ["CHECK", "DISC", "LANGUAGE", "TRACK", "TrackRow", "TrackTable"]

CHECK, TRACK, LANGUAGE, DISC = range(4)  # columns of the table
_READ_ONLY = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
_LEAST_HEIGHT = 110  # of the table, with one track or none
_NAME_LINES = 3  # of a name in "Track", at the most: the rest is cut, and whole in the tooltip
_LEAST_BOX = 24  # the least width of a column: that of the column of the boxes
_LEAST_TRACK = 40  # that of "Track", whatever the other columns say
_UNIT = re.compile(r"(?<=\d) (?=kHz|kb/s)")  # the space between a number and its unit
_AFTER_NUMBER = re.compile(r"(?<=\d) (?=·)")  # that between the number of a track and its dot
#: Where the name of a file, which has no space, may go on to the next line: after an underscore
#: or a dot that a letter or a digit follows, but neither after the dot of a number ("5.1") nor in
#: the name of a video codec ("H.264"). After a number, a year or a number of lines ("E02.2019",
#: "2019.720p") still starts a line.
_SEPARATOR = re.compile(
    r"(?<=_)(?=[^\W_])|(?<=\.)(?=[^\W\d_])|(?<=[^\d\s]\.)(?<!\b[HhXx]\.)(?=\d)"
    r"|(?<=\d\.)(?=(?:\d{4}|\d{3}[pi])(?!\d))"
)


def _painted(name: str) -> str:
    """``name`` as it is wrapped and painted: a number stays on the line of its unit, which is
    not cut after its "/" (a joiner of no width: U+2060, drawn in another font, made the line
    taller), and a file name can go on after its separators (a space of no width, which shows
    nothing)."""
    name = _UNIT.sub("\u00a0", name).replace("kb/s", "kb/\ufeffs")
    return _SEPARATOR.sub("\u200b", name)


def _painted_within(name: str, fits: Callable[[str], bool]) -> str:
    """``name`` as ``_painted`` makes it where that fits its cell, as ``fits`` tells. Else its
    number may leave "kb/s", and else nothing is held together: what keeps "192 kb/s" in one
    piece must not cut off the end of a name."""
    painted = _painted(name)
    forms = (painted, painted.replace("\u00a0kb/", " kb/"), _SEPARATOR.sub("\u200b", name))
    return next((form for form in forms if fits(form)), painted)


def _margin(table: QTableWidget) -> int:
    """What a cell of ``table`` leaves on each side of its text."""
    style = table.style()
    return style.pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, None, table) + 1


def _lines(table: QTableWidget, painted: str, column: int) -> int:
    """The lines that a text takes, as painted, in a column of ``table`` ``column`` pixels wide."""
    metrics = table.fontMetrics()
    area = QRect(0, 0, column - 2 * _margin(table) - 1, 10_000)  # one pixel for the grid
    height = metrics.boundingRect(area, Qt.TextFlag.TextWordWrap, painted).height()
    return max(1, round(height / metrics.lineSpacing()))


def _name_in(table: QTableWidget, name: str, column: int) -> str:
    """``name`` as it is painted in a "Track" column of ``table`` ``column`` pixels wide."""
    return _painted_within(
        name, lambda form: column <= 1 or _lines(table, form, column) <= _NAME_LINES
    )


def _painted_disc(text: str) -> str:
    """What "Disc" says, as it is wrapped and painted: the number stays on the line of its dot."""
    return _AFTER_NUMBER.sub("\u00a0", text)


class _PaintedDelegate(QStyledItemDelegate):
    """Paints the text of a cell as ``painted`` makes it for the width of its column (1 where no
    cell is asked for); the text of the item stays as the panel wrote it."""

    def __init__(self, painted: Callable[[str, int], str], parent: QObject) -> None:
        super().__init__(parent)
        self._painted = painted

    def initStyleOption(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> None:
        super().initStyleOption(option, index)
        option.text = self._painted(option.text, option.rect.width() + 1)  # a pixel of grid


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
    """Table "(burned) · Track · Language · Disc", ↑ ↓ arrows and a message line."""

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
        self.table.setItemDelegateForColumn(
            TRACK, _PaintedDelegate(partial(_name_in, self.table), self.table)
        )
        self.table.setItemDelegateForColumn(
            DISC, _PaintedDelegate(lambda text, _: _painted_disc(text), self.table)
        )
        self.table.setItemDelegateForColumn(LANGUAGE, NamedEditorDelegate(self.table))
        self.table.setHorizontalHeaderLabels(["", tr("Piste"), tr("Langue"), tr("Disque")])
        self._describe_header(CHECK, tr("Gravée sur le disque"))
        self._describe_header(DISC, tr("Numéro de la piste sur le disque, et ce qu'elle y devient"))
        header = self.table.horizontalHeader()
        header.setMinimumSectionSize(_LEAST_BOX)
        header.setSectionResizeMode(LANGUAGE, QHeaderView.ResizeMode.ResizeToContents)
        # their widths are worked out by ``_fit_columns``
        for column in (CHECK, DISC):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(TRACK, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setTabKeyNavigation(False)  # Tab leaves the table; the arrows move in it
        self.table.setMinimumHeight(_LEAST_HEIGHT)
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

    def _describe_header(self, column: int, text: str) -> None:
        """What the title of ``column``, empty or short, does not say: in its tooltip, and for a
        screen reader."""
        item = self.table.horizontalHeaderItem(column)
        assert item is not None  # the labels of the header made it
        item.setToolTip(text)
        item.setData(Qt.ItemDataRole.AccessibleDescriptionRole, text)
        if not item.text():
            item.setData(Qt.ItemDataRole.AccessibleTextRole, text)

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
            self._fit_rows()  # a narrower column wraps a name, a wider one does not
            self._fit_height()
        return False

    def _fit_columns(self) -> None:
        """Gives each column but "Track" the width of its contents, and the "Disc" one no
        more than leaves the "Track" column its minimum width. The table is then never wider
        than its room, whatever the language, the font or the text of a cell. Where a name would
        be cut, "Disc" keeps only the width that shows its texts on two lines.

        The first column holds a box: it is as wide as the box.
        """
        header = self.table.horizontalHeader()
        least = header.minimumSectionSize()
        header.resizeSection(CHECK, max(self.table.sizeHintForColumn(CHECK), least))
        self.table.resizeColumnToContents(LANGUAGE)  # even if the table is not displayed yet
        others = header.sectionSize(CHECK) + header.sectionSize(LANGUAGE)
        # Worked out as beside the scroll bars, shown or not: told by a bar that is shown, "Disc"
        # would take its room again once the shorter rows had sent the bar away, endlessly.
        shared = self.table.viewport().width() - others - self._room_of_hidden_bars()
        title = header.sectionSizeHint(DISC)
        disc = min(
            max(title, self.table.sizeHintForColumn(DISC)), max(shared - _LEAST_TRACK, least)
        )
        if self._cuts_a_name(shared - disc):
            disc = min(disc, max(title, self._two_line_room()))
        header.resizeSection(DISC, disc)

    def _room_of_hidden_bars(self) -> int:
        """The width that the vertical scroll bars not shown would take from the columns: that of
        the table, and that of the panel that scrolls it."""
        bar = self.table.verticalScrollBar()
        room = 0 if bar.isVisibleTo(self.table) else bar.sizeHint().width()
        area = self.parentWidget()
        while area is not None and not isinstance(area, QScrollArea):
            area = area.parentWidget()
        if area is not None and (content := area.widget()) is not None:
            # as told by its width: the bar of an area is shown after its content is resized
            beside = (
                area.width() - 2 * area.frameWidth() - area.verticalScrollBar().sizeHint().width()
            )
            room += max(0, content.width() - beside)
        return room

    def _cuts_a_name(self, column: int) -> bool:
        """Whether a name takes more than ``_NAME_LINES`` lines in a "Track" column that wide."""
        items = [self.table.item(row, TRACK) for row in range(self.table.rowCount())]
        return any(
            _lines(self.table, _painted(item.text()), column) > _NAME_LINES
            for item in items
            if item is not None
        )

    def _two_line_room(self) -> int:
        """The least width of "Disc" that shows each of its texts on two lines: that of the
        longer half, cut where the halves are the closest."""
        metrics = self.table.fontMetrics()

        def width(text: str) -> int:  # as ``_lines`` wraps it, a fraction of a pixel rounded up
            return metrics.boundingRect(
                QRect(0, 0, 10_000, 100), Qt.TextFlag.TextWordWrap, text
            ).width()

        need = 0
        for row in range(self.table.rowCount()):
            item = self.table.item(row, DISC)
            if item is None:
                continue
            lines = _painted_disc(item.text()).split("\n")
            if len(lines) == 1:
                words = lines[0].split(" ")
                halves = [
                    (" ".join(words[:cut]), " ".join(words[cut:]))
                    for cut in range(1, len(words) + 1)
                ]
                need = max(need, min(max(map(width, pair)) for pair in halves))
            else:  # two already, each as it is
                need = max(need, *map(width, lines))
        return need + 2 * _margin(self.table) + 1

    def _fit_rows(self) -> None:
        """Gives each row the height of its lines. A table keeps the height of one line whatever
        the text of its cells: the name of a track goes on to more where the column is narrow (cut
        after the third, and whole in the tooltip), and so does what "Disc" says, as of a subtitle
        track with a look of its own, whose two lines were cut, the first ending in "…"."""
        usual = self.table.verticalHeader().defaultSectionSize()
        line = self.table.fontMetrics().lineSpacing()
        header = self.table.horizontalHeader()
        # the width that "Track" has, which a stretched column only takes at the next layout
        others = sum(header.sectionSize(column) for column in (CHECK, LANGUAGE, DISC))
        track = max(self.table.viewport().width() - others, _LEAST_TRACK)
        for row in range(self.table.rowCount()):
            name, disc = self.table.item(row, TRACK), self.table.item(row, DISC)
            lines = max(
                _lines(self.table, _painted(name.text()), track) if name is not None else 1,
                _lines(self.table, _painted_disc(disc.text()), header.sectionSize(DISC))
                if disc is not None
                else 1,
            )
            self.table.setRowHeight(row, usual + (min(_NAME_LINES, lines) - 1) * line)

    def _fit_height(self) -> None:
        """As tall as its rows, no more: a short list keeps the least height, without blank room,
        and one of a few tracks is read whole, without scrolling in the middle of the panel."""
        rows = sum(self.table.rowHeight(row) for row in range(self.table.rowCount()))
        head = self.table.horizontalHeader().sizeHint().height() + 2 * self.table.frameWidth()
        most = head + 10 * self.table.verticalHeader().defaultSectionSize()
        self.table.setMaximumHeight(max(_LEAST_HEIGHT, head + rows))
        self.table.setMinimumHeight(max(_LEAST_HEIGHT, min(head + rows, most)))

    @staticmethod
    def _items(row: TrackRow) -> tuple[QTableWidgetItem, ...]:
        """The cells of ``row``, in the order of the columns."""
        check = QTableWidgetItem()
        check.setFlags(_READ_ONLY | Qt.ItemFlag.ItemIsUserCheckable)
        check.setCheckState(Qt.CheckState.Checked if row.burned else Qt.CheckState.Unchecked)
        check.setToolTip(row.burn_tip)
        check.setData(Qt.ItemDataRole.AccessibleTextRole, tr("Gravée"))  # a box with no words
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
        set_tone(self.message, "error" if error else None)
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
