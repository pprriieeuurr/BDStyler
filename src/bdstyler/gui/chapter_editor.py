"""Chapter editor of a title: the picture of the video to place chapters on, ``HH:MM:SS.mmm``
input, adding, removing, automatic chapters, taking over the file's chapters.

The widget keeps no state of its own: it reads the title's chapters from the document and
pushes each change through :mod:`bdstyler.gui.operations` (one undo step each). A refusal —
duplicate, instant beyond the video, unreadable timecode — is shown under the table, without
a modal dialog, and the table goes back to the state of the model.

The row numbers are the chapter numbers (chronological order). The disc always starts with a
chapter at 0 s: if it is missing, the compilation adds it (and shifts the numbers).

The picture (:class:`~bdstyler.gui.frame_preview.FramePreview`, ``editor.preview``) shows the
video at an instant, the chapters marked on its slider. "Add here" and "Move here" put a chapter
at the instant shown, through the same operations as the typed ones. The instant follows what is
chosen, never what is merely refreshed: selecting one row (or clicking the one that is selected),
or typing a timecode (in the input or in a cell of the table), moves it; an edit of another part of
the title leaves it where the user put it. Without a picture (a slot, a file that is gone, ffmpeg
missing) the buttons are off and the typed timecode works as before.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.core.chapters import format_timecode, parse_timecode
from bdstyler.i18n import format_decimal, tr, trn
from bdstyler.models import EncodingMode, Title

from . import operations as ops
from .document import ProjectDocument
from .frame_preview import FramePreview

_ERROR_STYLE = "color: #d32f2f;"
_TIME_COLUMN, _NAME_COLUMN = 0, 1


class ChapterEditor(QWidget):
    """Table of a title's chapters and tools to create them."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._doc: ProjectDocument | None = None
        self._title_id: str | None = None
        self._loading = False
        self._busy = False  # true during a change coming from the table itself
        self._select_after: int | None = None

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([tr("Début"), tr("Nom")])
        header = self.table.horizontalHeader()
        # Fixed width computed from the format: a timecode is never truncated.
        header.setSectionResizeMode(_TIME_COLUMN, QHeaderView.ResizeMode.Fixed)
        timecode_width = QFontMetrics(self.table.font()).horizontalAdvance("00:00:00.000")
        self.table.setColumnWidth(_TIME_COLUMN, timecode_width + 28)
        header.setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setMinimumHeight(140)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.cellClicked.connect(self._on_cell_clicked)

        self.time_input = QLineEdit()
        self.time_input.setPlaceholderText(tr("HH:MM:SS.mmm (vide : après le dernier)"))
        self.time_input.returnPressed.connect(self._add)
        self.time_input.textChanged.connect(self._on_time_typed)
        self.add_button = QPushButton(tr("Ajouter"))
        self.add_button.clicked.connect(self._add)
        self.remove_button = QPushButton(tr("Supprimer"))
        self.remove_button.clicked.connect(self._remove)

        self.interval_input = QDoubleSpinBox()
        self.interval_input.setRange(0.5, 240.0)
        self.interval_input.setDecimals(1)
        self.interval_input.setSingleStep(1.0)
        self.interval_input.setValue(5.0)
        self.interval_input.setSuffix(tr(" min"))
        self.auto_button = QPushButton(tr("Chapitrer"))
        self.auto_button.setToolTip(tr("Remplace les chapitres par un toutes les N minutes."))
        self.auto_button.clicked.connect(self._auto)
        self.import_button = QPushButton(tr("Reprendre ceux du fichier"))
        self.import_button.setToolTip(tr("Remplace les chapitres par ceux que contient la vidéo."))
        self.import_button.clicked.connect(self._import)

        self.preview = FramePreview()
        self.preview.sourceChanged.connect(self._update_buttons)
        self.here_button = QPushButton(tr("Ajouter ici"))
        self.here_button.setToolTip(tr("Ajoute un chapitre à l'instant de l'image affichée."))
        self.here_button.clicked.connect(self._add_here)
        self.move_button = QPushButton(tr("Déplacer ici"))
        self.move_button.setToolTip(
            tr("Déplace le chapitre sélectionné à l'instant de l'image affichée.")
        )
        self.move_button.clicked.connect(self._move_here)

        self.message_label = QLabel()
        self.message_label.setWordWrap(True)
        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        self.info_label.setEnabled(False)  # grayed-out text: just information

        here_row = QHBoxLayout()
        here_row.addWidget(self.here_button, 1)
        here_row.addWidget(self.move_button, 1)
        add_row = QHBoxLayout()
        add_row.addWidget(self.time_input, 1)
        add_row.addWidget(self.add_button)
        add_row.addWidget(self.remove_button)
        auto_row = QHBoxLayout()
        auto_row.addWidget(QLabel(tr("Toutes les")))
        auto_row.addWidget(self.interval_input)
        auto_row.addWidget(self.auto_button, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.preview)
        layout.addLayout(here_row)
        layout.addWidget(self.table)
        layout.addLayout(add_row)
        layout.addLayout(auto_row)
        layout.addWidget(self.import_button)
        layout.addWidget(self.message_label)
        layout.addWidget(self.info_label)
        self.refresh()

    # ----------------------------------------------------------------- context
    def set_context(self, doc: ProjectDocument | None, title_id: str | None) -> None:
        if title_id != self._title_id:
            self.table.clearSelection()  # a row of another title is no row of this one
        self._doc, self._title_id = doc, title_id
        self._show("")
        self.refresh()

    def _title(self) -> Title | None:
        if self._doc is None or self._title_id is None:
            return None
        return self._doc.project.get_title(self._title_id)

    def refresh(self) -> None:
        """Reads the chapters from the model again (after a change, an undo…)."""
        if self._busy or not isValid(self.table):
            return  # during an edit of the table: the refresh is deferred (see below)
        title = self._title()
        chapters = sorted(title.chapters, key=lambda c: c.time_ms) if title is not None else []
        self._loading = True
        try:
            self.table.setRowCount(len(chapters))
            for row, chapter in enumerate(chapters):
                time_item = QTableWidgetItem(format_timecode(chapter.time_ms))
                time_item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
                self.table.setItem(row, _TIME_COLUMN, time_item)
                self.table.setItem(row, _NAME_COLUMN, QTableWidgetItem(chapter.name))
            if self._select_after is not None and 0 <= self._select_after < len(chapters):
                self.table.selectRow(self._select_after)
            self._select_after = None
        finally:
            self._loading = False
        enabled = title is not None
        for widget in (self.table, self.time_input, self.add_button, self.interval_input):
            widget.setEnabled(enabled)
        duration = title.duration_ms if title is not None else None
        self.auto_button.setEnabled(bool(duration))
        self.auto_button.setToolTip(
            tr("Remplace les chapitres par un toutes les N minutes.")
            if duration
            else tr("Durée inconnue : analysez d'abord la vidéo.")
        )
        has_source_chapters = bool(title is not None and title.media and title.media.chapters)
        self.import_button.setEnabled(has_source_chapters)
        self.info_label.setText(self._info(title, len(chapters)))
        self._sync_preview(title)
        self._update_buttons()

    @staticmethod
    def _info(title: Title | None, count: int) -> str:
        if title is None:
            return ""
        parts = [trn("{count} chapitre", "{count} chapitres", count).format(count=count)]
        if title.duration_ms:
            parts.append(
                tr("durée de la vidéo : {timecode}").format(
                    timecode=format_timecode(title.duration_ms)
                )
            )
        text = " — ".join(parts) + "."
        times = [chapter.time_ms for chapter in title.chapters]
        if times and min(times) > 0:
            text += " " + tr(
                "Un chapitre à 00:00:00.000 sera ajouté à la compilation (le disque l'exige)."
            )
        return text

    def _sync_preview(self, title: Title | None) -> None:
        """The preview shows the video of ``title`` and its chapters, and says whether a copied
        video starts them where they are. It keeps its instant: only a selection moves it.
        """
        self.preview.set_source(title)
        self._mark_chapters()
        self.refresh_copy_note()

    def refresh_copy_note(self) -> None:
        """Shows the note about key pictures exactly when the title's video is copied. The title
        panel calls it for its own change of the encoding, which it does not refresh itself for.
        """
        title = self._title()
        self.preview.set_copy_note(title is not None and title.encoding is EncodingMode.REMUX)

    def _chapter_times(self) -> list[int]:
        """The instants of the chapters in the order of the rows."""
        title = self._title()
        return sorted(chapter.time_ms for chapter in title.chapters) if title is not None else []

    def _mark_chapters(self) -> None:
        """The chapters on the slider of the preview, the selected row's one stressed."""
        times, rows = self._chapter_times(), self._selected_rows()
        selected = times[rows[0]] if len(rows) == 1 and rows[0] < len(times) else None
        self.preview.set_chapters(times, selected)

    def _update_buttons(self) -> None:
        rows = self._selected_rows()
        has_title = self._title() is not None
        self.remove_button.setEnabled(bool(rows) and has_title)
        placing = has_title and self.preview.can_seek
        self.here_button.setEnabled(placing)
        self.move_button.setEnabled(placing and len(rows) == 1)

    def _selected_rows(self) -> list[int]:
        return sorted({index.row() for index in self.table.selectedIndexes()})

    def _on_selection_changed(self) -> None:
        """A row chosen by the user: the preview goes to its chapter. Not while the table is
        rebuilt (a refresh selects the row it was asked to, which is where the preview is).
        """
        self._update_buttons()
        if self._loading:
            return
        self._mark_chapters()
        self._seek_to_selected()

    def _on_cell_clicked(self, _row: int, _column: int) -> None:
        """A click on the row that is selected already changes no selection, and is how the user
        goes back to its chapter after looking elsewhere in the video.
        """
        if not self._loading:
            self._seek_to_selected()

    def _seek_to_selected(self) -> None:
        """The preview goes to the chapter of the selected row, when exactly one is selected."""
        rows, times = self._selected_rows(), self._chapter_times()
        if len(rows) == 1 and rows[0] < len(times):
            self.preview.seek(times[rows[0]])

    def _on_time_typed(self, text: str) -> None:
        """A timecode typed in the input moves the preview; text that is not (yet) one does not."""
        try:
            time_ms = parse_timecode(text)
        except ValueError:
            return
        self.preview.seek(time_ms)

    # ----------------------------------------------------------------- messages
    def _show(self, text: str, *, error: bool = False) -> None:
        self.message_label.setText(text)
        self.message_label.setStyleSheet(_ERROR_STYLE if error else "")
        self.message_label.setVisible(bool(text))

    # ---------------------------------------------------------------- actions
    def _add(self) -> None:
        if self._doc is None or self._title_id is None:
            return
        text = self.time_input.text().strip()
        try:
            time_ms = parse_timecode(text) if text else None
        except ValueError as exc:
            self._show(str(exc), error=True)
            return
        if self._add_at(time_ms):
            self.time_input.clear()

    def _add_here(self) -> None:
        self._add_at(self.preview.time_ms)

    def _add_at(self, time_ms: int | None) -> bool:
        """Adds a chapter at ``time_ms`` (``None``: after the last one) and selects it; whether
        it was added (a refusal is shown).
        """
        if self._doc is None or self._title_id is None:
            return False
        try:
            index = ops.add_chapter(self._doc, self._title_id, time_ms)
        except ValueError as exc:
            self._show(str(exc), error=True)
            return False
        self._show("")
        self._select_after = index
        self.refresh()
        return True

    def _move_here(self) -> None:
        """Moves the selected chapter to the instant shown."""
        rows = self._selected_rows()
        if self._doc is None or self._title_id is None or len(rows) != 1:
            return
        try:
            position = ops.update_chapter(
                self._doc, self._title_id, rows[0], time_ms=self.preview.time_ms
            )
        except ValueError as exc:
            self._show(str(exc), error=True)
            return
        self._show("")
        self._select_after = position
        self.refresh()

    def _remove(self) -> None:
        rows = self._selected_rows()
        if self._doc is None or self._title_id is None or not rows:
            return
        ops.delete_chapters(self._doc, self._title_id, rows)
        self._show("")
        self.refresh()

    def _auto(self) -> None:
        if self._doc is None or self._title_id is None:
            return
        try:
            count = ops.auto_chapter_title(self._doc, self._title_id, self.interval_input.value())
        except ValueError as exc:
            self._show(str(exc), error=True)
            return
        minutes = self.interval_input.value()
        interval = format_decimal(minutes, 0 if minutes.is_integer() else 1)
        self._show(
            trn(
                "{count} chapitre créé, un toutes les {interval} min.",
                "{count} chapitres créés, un toutes les {interval} min.",
                count,
            ).format(count=count, interval=interval)
        )
        self.refresh()

    def _import(self) -> None:
        if self._doc is None or self._title_id is None:
            return
        try:
            count = ops.import_source_chapters(self._doc, self._title_id)
        except ValueError as exc:
            self._show(str(exc), error=True)
            return
        self._show(
            trn(
                "{count} chapitre repris du fichier.", "{count} chapitres repris du fichier.", count
            ).format(count=count)
        )
        self.refresh()

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading or self._doc is None or self._title_id is None:
            return
        row, column, text = item.row(), item.column(), item.text()
        self._busy = True
        try:
            if column == _TIME_COLUMN:
                position = ops.update_chapter(
                    self._doc, self._title_id, row, time_ms=parse_timecode(text)
                )
            else:
                position = ops.update_chapter(self._doc, self._title_id, row, name=text)
        except ValueError as exc:
            self._show(str(exc), error=True)
            position = row
        else:
            self._show("")
            if column == _TIME_COLUMN:
                self.preview.seek(parse_timecode(text))  # the picture of the new start
        finally:
            self._busy = False
        self._select_after = position
        # Never rebuild the table while it emits ``itemChanged`` (the edit in progress still
        # refers to it): the model is read again at the next turn of the event loop.
        QTimer.singleShot(0, self.refresh)
