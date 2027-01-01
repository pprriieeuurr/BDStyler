"""Chapter editor of a title: the picture of the video to place chapters on, ``HH:MM:SS.mmm``
input, adding, removing, automatic chapters, taking over the file's chapters, and detecting
chapters in the video itself.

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

"Detect" looks for the chapters in the video (black pictures, silences, scene changes:
:mod:`bdstyler.core.chapter_detection`): the whole file is decoded, so it runs in a task with
progress and Cancel, outside this thread, and only afterwards does the list change, in one undo
step, like "Chapter every N minutes". Cancel, a missing ffmpeg and every other failure are told
under the table and change nothing.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QItemSelectionModel,
    QModelIndex,
    QObject,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import QFocusEvent, QFontMetrics
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.core.chapter_detection import (
    DEFAULT_MIN_GAP_MINUTES,
    MAX_GAP_MINUTES,
    MIN_GAP_MINUTES,
    Method,
    Sensitivity,
    detect_chapters,
    request_for,
)
from bdstyler.core.chapter_files import CHAPTER_FILE_PATTERNS, summary
from bdstyler.core.chapters import format_timecode, parse_timecode
from bdstyler.core.frames import availability, unavailable_text
from bdstyler.core.slideshow import chapters_locked_text
from bdstyler.core.slots import chapters_needed
from bdstyler.i18n import format_decimal, tr, trn
from bdstyler.models import Chapter, EncodingMode, Title
from bdstyler.tasks import OperationCancelled, ToolError

from . import operations as ops
from .background import run_task
from .design import icons
from .design.tokens import current as theme_colors
from .design.widgets import icon_button, set_tone
from .document import ProjectDocument
from .frame_preview import FramePreview
from .pending_entry import (
    PASSING_FOCUS,
    SELECT_ALONE,
    CellEntry,
    hold_keys,
    put_cell_entry,
    take_cell_entry,
)
from .properties_panel import ValueCombo
from .qt_utils import NamedEditorDelegate, breakable, literal_tooltip
from .start_folders import VIDEOS, dialog_start, last_folder, remember_folder

_TIME_COLUMN, _NAME_COLUMN = 0, 1
#: Selects a row too, keeping those selected already.
_ADD_ROW = QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows


def _same_chapters(before: list[tuple[int, str]], now: list[tuple[int, str]]) -> dict[int, int]:
    """The row of ``now`` that the chapter of each row of ``before`` is in; those that are gone are
    left out. A chapter, told as its instant and name, is the same one with both, or with one of
    the two when it is the only one that differs: it was renamed, or moved.
    """
    rows = {chapter: row for row, chapter in enumerate(now)}
    same = {row: rows[chapter] for row, chapter in enumerate(before) if chapter in rows}
    gone = [row for row in range(len(before)) if row not in same]
    new = sorted(set(range(len(now))) - set(same.values()))
    if len(gone) == 1 and len(new) == 1:
        (time_ms, name), (new_time_ms, new_name) = before[gone[0]], now[new[0]]
        if time_ms == new_time_ms or name == new_name:
            same[gone[0]] = new[0]
    return same


def _still_holds(entry: CellEntry, given: tuple[int, str], chapter: Chapter) -> bool:
    """Whether the value of the cell being typed in is still the one that its row was ``given``
    (instant and name), or what was typed, entered meanwhile (typing goes on after Save): the text
    typed then stays. Else the cell shows the new value, as after an Undo of it.
    """
    if entry.column == _NAME_COLUMN:
        return chapter.name in (given[1], entry.line.text.strip())
    if chapter.time_ms == given[0]:
        return True
    try:
        return chapter.time_ms == parse_timecode(entry.line.text)
    except ValueError:
        return False


def _locked(title: Title | None) -> bool:
    """Whether the chapters of ``title`` follow something else than the user: its photos."""
    return title is not None and title.slideshow is not None


class _Message(QLabel):
    """The message under the table: it takes the width that the panel gives it, never the one of
    its text, and wraps what it holds.

    A label that wraps asks for the width of its longest word (its minimum size), which is the
    width of a path with no space in it: the panel would grow to hold it, past the window. The
    policy ignores the size of the text sideways (``Ignored``) and keeps the height that follows
    from the width (``setHeightForWidth``). The whole text is also the tooltip.
    """

    def __init__(self) -> None:
        super().__init__()
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.PlainText)  # a failure quotes paths
        policy = QSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def show_message(self, text: str) -> None:
        self.setText(breakable(text))
        self.setToolTip(literal_tooltip(text))
        self.setVisible(bool(text))


class _Fold(QWidget):
    """A part of the editor that folds under a header of its own, as a section of the inspector
    does; folded until its header is clicked. :attr:`rows` is the layout of what it holds.
    """

    def __init__(self, title: str) -> None:
        super().__init__()
        self.header = QToolButton()
        self.header.setObjectName("formSectionHeader")  # the look of the headers of the sections
        self.header.setText(title)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setIconSize(QSize(12, 12))
        self.header.setCheckable(True)
        self.header.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.header.setCursor(Qt.CursorShape.PointingHandCursor)
        self.body = QWidget()
        self.rows = QVBoxLayout(self.body)
        self.rows.setContentsMargins(0, 0, 0, 0)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.header, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.body)
        self.header.toggled.connect(self._show_fold)
        self._show_fold()

    def _show_fold(self) -> None:
        self.restyle()
        self.body.setVisible(self.header.isChecked())

    def restyle(self) -> None:
        """The colors changed: the chevron is drawn again."""
        chevron = "chevron_down" if self.header.isChecked() else "chevron_right"
        self.header.setIcon(icons.muted_icon(chevron, theme_colors()))


class ChapterEditor(QWidget):
    """Table of a title's chapters and tools to create them."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._doc: ProjectDocument | None = None
        self._title_id: str | None = None
        self._loading = False
        self._busy = False  # true during a change coming from the table itself
        self._select_after: int | None = None
        self._edited: int | None = None  # the row entered, if _select_after is its new row
        #: The instant and the name that each row was given, and the project, title and video
        #: whose chapters these are.
        self._rows: list[tuple[int, str]] = []
        self._rows_of: Hashable = None
        self._instant_dropped = False  # see set_context

        self.table = QTableWidget(0, 2)
        self.table.setObjectName("chapterTable")
        self.table.setAccessibleName(tr("Chapitres"))
        self.table.setHorizontalHeaderLabels([tr("Début"), tr("Nom")])
        self.table.setItemDelegate(NamedEditorDelegate(self.table))
        header = self.table.horizontalHeader()
        # Fixed width computed from the format: a timecode is never truncated.
        header.setSectionResizeMode(_TIME_COLUMN, QHeaderView.ResizeMode.Fixed)
        timecode_width = QFontMetrics(self.table.font()).horizontalAdvance("00:00:00.000")
        self.table.setColumnWidth(_TIME_COLUMN, timecode_width + 28)
        header.setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setTabKeyNavigation(False)  # Tab leaves the table; the arrows move in it
        self.table.setMinimumHeight(140)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.cellClicked.connect(self._on_cell_clicked)

        self.time_input = QLineEdit()
        self.time_input.setAccessibleName(tr("Instant"))
        # Only the format: what an empty field does does not fit in the field of a narrow
        # panel, and a placeholder that is cut says nothing; the tooltip says it.
        self.time_input.setPlaceholderText("HH:MM:SS.mmm")
        self.time_input.setToolTip(
            tr("L'instant du nouveau chapitre. Laissez vide pour le placer après le dernier.")
        )
        self.time_input.returnPressed.connect(self._on_time_entered)
        self.time_input.installEventFilter(self)  # see _on_time_entered
        self.time_input.textChanged.connect(self._on_time_typed)
        self.add_button = QPushButton(tr("Ajouter"))
        self.add_button.clicked.connect(self._add)
        # an icon: the word left the field of the instant no room to show its format whole
        self.remove_button = icon_button("delete", tr("Supprimer"), variant="box")
        self.remove_button.clicked.connect(self._remove)

        self.interval_input = QDoubleSpinBox()
        self.interval_input.setRange(0.5, 240.0)
        self.interval_input.setDecimals(1)
        self.interval_input.setSingleStep(1.0)
        self.interval_input.setValue(5.0)
        self.interval_input.setSuffix(tr(" min"))
        # A spin box asks for the room of its longest value, 240,0 min: it may take less when the
        # row (the label, the box, the button) has not that much in a panel of 310 px.
        self.interval_input.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.auto_button = QPushButton(tr("Chapitrer"))
        self.auto_button.setToolTip(tr("Remplace les chapitres par un toutes les N minutes."))
        self.auto_button.clicked.connect(self._auto)
        self.import_button = QPushButton(tr("Reprendre ceux du fichier"))
        self.import_button.setToolTip(tr("Remplace les chapitres par ceux que contient la vidéo."))
        self.import_button.clicked.connect(self._import)
        self.file_button = QPushButton(tr("Importer un fichier de chapitres…"))
        self.file_button.setToolTip(
            tr(
                "Remplace les chapitres par ceux d'un fichier : texte OGM (CHAPTER01=…), XML "
                "Matroska, ffmetadata, ou un instant HH:MM:SS.mmm ou un numéro d'image par ligne."
            )
        )
        self.file_button.clicked.connect(self._import_file)
        #: Asks for the file (tests replace it).
        self.choose_chapter_file: Callable[[], Path | None] = self._choose_chapter_file_box

        self.method_combo = ValueCombo()
        self.method_combo.set_options([(method, method.label) for method in Method])
        self.method_combo.setToolTip(
            tr(
                "Images noires ou silences : les coupures entre séquences, par exemple les "
                "pauses publicitaires d'un enregistrement. Noir et silence : les deux à la "
                "fois, le plus fiable. Changements de scène : le plus bruyant, à régler avec "
                "l'écart minimum."
            )
        )
        self.gap_input = QDoubleSpinBox()
        self.gap_input.setRange(MIN_GAP_MINUTES, MAX_GAP_MINUTES)
        self.gap_input.setDecimals(1)
        self.gap_input.setSingleStep(0.5)
        self.gap_input.setValue(DEFAULT_MIN_GAP_MINUTES)
        self.gap_input.setSuffix(tr(" min"))
        self.gap_input.setToolTip(
            tr("Distance minimale entre deux chapitres trouvés (le premier est à 0).")
        )
        self.sensitivity_combo = ValueCombo()
        self.sensitivity_combo.set_options([(level, level.label) for level in Sensitivity])
        self.sensitivity_combo.select_value(Sensitivity.NORMAL)
        self.sensitivity_combo.setToolTip(
            tr("Plus elle est haute, plus de coupures sont trouvées.")
        )
        for combo in (self.method_combo, self.sensitivity_combo):
            # as wide as the longest text, but no wider than 8 characters ask: the panel is narrow
            combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            combo.setMinimumContentsLength(8)
        self.detect_button = QPushButton(tr("Détecter"))
        self.detect_button.clicked.connect(self._detect)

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
        for button in (self.here_button, self.move_button):
            button.setProperty("variant", "tight")  # side by side in the narrowest panel

        self.message_label = _Message()
        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        self.info_label.setProperty("role", "subtle")  # quiet: just information

        here_row = QHBoxLayout()
        here_row.setSpacing(4)  # the two names fill the narrowest panel, in German
        here_row.addWidget(self.here_button, 1)
        here_row.addWidget(self.move_button, 1)
        add_row = QHBoxLayout()
        add_row.addWidget(self.time_input, 1)
        add_row.addWidget(self.add_button)
        add_row.addWidget(self.remove_button)
        interval_label = QLabel(tr("Toutes les"))
        interval_label.setBuddy(self.interval_input)  # its name, for a screen reader
        interval_row = QHBoxLayout()
        interval_row.addWidget(interval_label)
        interval_row.addWidget(self.interval_input, 1)
        detect_form = QFormLayout()
        detect_form.setContentsMargins(0, 0, 0, 0)
        detect_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        # The name above its field, as in the groups of the panel: beside it, a list gets what the
        # longest name leaves of the narrowest panel, which is too little for "Fotogramas negros".
        detect_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        detect_form.addRow(tr("Méthode"), self.method_combo)
        detect_form.addRow(tr("Écart minimum"), self.gap_input)
        detect_form.addRow(tr("Sensibilité"), self.sensitivity_combo)
        detect_form.addRow(self.detect_button)
        # The tools that make chapters in one go, folded away: they are used once per title, and
        # made the panel of a title very long.
        self.automatic = _Fold(tr("Créer automatiquement"))
        self.automatic.rows.addLayout(interval_row)
        # on a row of its own: beside the number, it did not fit in the narrowest panel
        self.automatic.rows.addWidget(self.auto_button)
        self.automatic.rows.addSpacing(4)  # three tools, apart from one another
        self.automatic.rows.addWidget(self.import_button)
        self.automatic.rows.addWidget(self.file_button)
        self.automatic.rows.addSpacing(4)
        self.automatic.rows.addLayout(detect_form)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.preview)
        layout.addLayout(here_row)
        layout.addWidget(self.table)
        layout.addLayout(add_row)
        layout.addWidget(self.automatic)
        layout.addWidget(self.message_label)
        layout.addWidget(self.info_label)
        self.refresh()

    # ----------------------------------------------------------------- context
    def set_context(self, doc: ProjectDocument | None, title_id: str | None) -> None:
        if title_id != self._title_id:
            self.table.clearSelection()  # a row of another title is no row of this one
            self._select_after = self._edited = None  # asked for by a change of that title
            if self.time_input.hasFocus() and self.time_input.text():
                self.time_input.clear()  # typed for the title shown, not for this one
                self._instant_dropped = True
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
            # The selection goes with its chapter. A cell left by clicking another row leaves it
            # there: the row entered is selected only while the selection is still on it.
            rows = self._selected_rows()
            current, column = self.table.currentRow(), self.table.currentColumn()
            if self._edited is not None and rows not in ([], [self._edited]):
                self._select_after = None
            self._edited = None
            # A cell being typed in is taken out of the table, which would write over it, and put
            # back for the same chapter.
            entry = take_cell_entry(self.table)
            now = [(chapter.time_ms, chapter.name) for chapter in chapters]
            of = (self._doc, self._title_id, title and title.source_path)
            before, self._rows = self._rows, now
            same = _same_chapters(before, now) if of == self._rows_of else {}
            self._rows_of = of
            self.table.setRowCount(len(chapters))
            timed = not _locked(title)  # of a slideshow, the instants are those of its photos
            for row, chapter in enumerate(chapters):
                time_item = QTableWidgetItem(format_timecode(chapter.time_ms))
                time_item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
                if not timed:
                    time_item.setFlags(time_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row, _TIME_COLUMN, time_item)
                self.table.setItem(row, _NAME_COLUMN, QTableWidgetItem(chapter.name))
            if entry is not None and entry.row in same:
                row = same[entry.row]
                keep = _still_holds(entry, before[entry.row], chapters[row])
                put_cell_entry(self.table, row, entry, keep=keep)
                self._select_after = None  # moving the selection would end the entry
            elif entry is not None:  # its chapter is gone: typing on edits none that took its row
                self.table.clearSelection()
                self.table.setCurrentIndex(QModelIndex())
                hold_keys(self.table)
            elif self._select_after is None:
                moved = sorted(same[row] for row in rows if row in same)
                if moved != rows:
                    self._select_rows(moved, same.get(current), column)
            if self._select_after is not None and 0 <= self._select_after < len(chapters):
                self._select_row(self._select_after)
            self._select_after = None
        finally:
            self._loading = False
        enabled = title is not None
        locked = _locked(title)  # a slideshow: its chapters follow its photos (names aside)
        self.table.setEnabled(enabled)
        # what adds or moves chapters is not even shown for a slideshow: its photos make them
        for tool in (
            self.time_input,
            self.add_button,
            self.remove_button,
            self.here_button,
            self.move_button,
            self.automatic,
        ):
            tool.setVisible(not locked)
        for widget in (
            self.time_input,
            self.add_button,
            self.file_button,
            self.interval_input,
            self.method_combo,
            self.gap_input,
            self.sensitivity_combo,
        ):
            widget.setEnabled(enabled and not locked)
        duration = title.duration_ms if title is not None else None
        self.auto_button.setEnabled(bool(duration) and not locked)
        self.auto_button.setToolTip(
            chapters_locked_text()
            if locked
            else tr("Remplace les chapitres par un toutes les N minutes.")
            if duration
            else tr("Durée inconnue : analysez d'abord la vidéo.")
        )
        has_source_chapters = bool(title is not None and title.media and title.media.chapters)
        self.import_button.setEnabled(has_source_chapters)
        # The video is looked at when the button is pressed: a file that has gone since the
        # analysis is told then (one ``stat``), not at every refresh.
        why_not = availability(title) if title is not None else None
        self.detect_button.setEnabled(title is not None and why_not is None and not locked)
        self.detect_button.setToolTip(
            chapters_locked_text()
            if locked
            else unavailable_text(why_not)
            if why_not is not None
            else tr(
                "Cherche dans la vidéo les images noires, les silences ou les changements de "
                "scène, et remplace les chapitres."
            )
        )
        self.info_label.setText(self._info(title, len(chapters)))
        self._sync_preview(title)
        self._update_buttons()

    @staticmethod
    def _info(title: Title | None, count: int) -> str:
        if title is None:
            return ""
        parts = [trn("{count} chapitre", "{count} chapitres", count).format(count=count)]
        if title.duration_ms:
            said = (
                tr("durée du diaporama : {timecode}")
                if title.slideshow is not None
                else tr("durée de la vidéo : {timecode}")
            )
            parts.append(said.format(timecode=format_timecode(title.duration_ms)))
        text = " — ".join(parts) + "."
        if _locked(title):
            text += " " + chapters_locked_text()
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

    def refresh_video_handling(self) -> None:
        """Shows the preview and the note about a copied video again for the title's way of
        handling its video: the encoding, which decides the note, and the deinterlacing, which
        decides the picture. The title panel calls it for its own changes of either, which it
        does not refresh itself for.
        """
        self._sync_preview(self._title())

    def refresh_copy_note(self) -> None:
        """Shows the note about key pictures exactly when the title's video is copied."""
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
        has_title = self._title() is not None and not _locked(self._title())
        self.remove_button.setEnabled(bool(rows) and has_title)
        placing = has_title and self.preview.can_seek
        self.here_button.setEnabled(placing)
        self.move_button.setEnabled(placing and len(rows) == 1)

    def _select_row(self, row: int, column: int | None = None) -> None:
        """Selects ``row`` alone, the current cell in ``column`` (by default, the current one)."""
        if column is None:
            column = self.table.currentColumn()
        self.table.setCurrentCell(row, max(column, _TIME_COLUMN), SELECT_ALONE)

    def _select_rows(self, rows: list[int], current: int | None, column: int) -> None:
        """Selects ``rows`` and no other: where the chapters that were selected are now. The
        current cell goes with its chapter, now in the row ``current``, in the same ``column``.
        """
        if not rows:
            self.table.clearSelection()
            self.table.setCurrentIndex(QModelIndex())
            return
        first = current if current in rows else rows[0]
        self._select_row(first, column)
        model, selection = self.table.model(), self.table.selectionModel()
        for row in rows:
            if row != first:
                selection.select(model.index(row, _TIME_COLUMN), _ADD_ROW)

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
        """The preview goes to the chapter of the selected row, when exactly one is selected. A
        time just typed may have moved the chapters before the table shows it: the chapter of
        the row is found again.
        """
        rows, title = self._selected_rows(), self._title()
        if len(rows) != 1 or title is None:
            return
        chapters = sorted(title.chapters, key=lambda c: c.time_ms)
        row = _same_chapters(self._rows, [(c.time_ms, c.name) for c in chapters]).get(rows[0])
        if row is not None:
            self.preview.seek(chapters[row].time_ms, exact=True)

    def _on_time_typed(self, text: str) -> None:
        """A timecode typed in the input moves the preview; text that is not (yet) one does not."""
        if text:
            self._instant_dropped = False
        try:
            time_ms = parse_timecode(text)
        except ValueError:
            return
        self.preview.seek(time_ms)

    # ----------------------------------------------------------------- messages
    def _show(self, text: str, *, error: bool = False) -> None:
        set_tone(self.message_label, "error" if error else None)
        self.message_label.show_message(text)

    # ---------------------------------------------------------------- actions
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            watched is self.time_input
            and isinstance(event, QFocusEvent)
            and event.lostFocus()
            and event.reason() not in PASSING_FOCUS
        ):
            self._instant_dropped = False  # an Enter later is one of its own
        return False

    def _on_time_entered(self) -> None:
        """Enter in the field of the new chapter. None right after the instant was dropped as
        another title came: it would add a chapter after the last one there.
        """
        if self._instant_dropped and not self.time_input.text():
            self._instant_dropped = False
        else:
            self._add()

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
        self._select_after, self._edited = index, None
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
        self._select_after, self._edited = position, None
        self.refresh()

    def _remove(self) -> None:
        rows = self._selected_rows()
        if self._doc is None or self._title_id is None or not rows:
            return
        self._select_after, self._edited = rows[0], None  # the chapter that takes their place
        try:
            ops.delete_chapters(self._doc, self._title_id, rows)
        except ValueError as exc:  # the Del key, on a slideshow
            self._show(str(exc), error=True)
            return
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

    def _import_file(self) -> None:
        """Replaces the chapters with those of a file that the user chooses."""
        doc, title_id = self._doc, self._title_id
        if doc is None or title_id is None:
            return
        path = self.choose_chapter_file()
        if path is None or not self._shows(doc, title_id):
            return  # cancelled, or the editor went elsewhere while the dialog was open

        def run_probe(read: Callable[[], int]) -> int:
            title = self._title()
            assert title is not None and title.media is not None  # asked for an analysed video
            value = run_task(
                self.window(),
                tr("Analyse de « {name} »…").format(name=title.media.path.name),
                lambda _context: read(),
            )
            if not self._shows(doc, title_id):
                raise OperationCancelled  # the editor went elsewhere (or away) meanwhile
            return value

        try:
            imported = ops.import_chapter_file(doc, title_id, path, run_probe=run_probe)
        except OperationCancelled:
            return
        except ValueError as exc:
            self._show(str(exc), error=True)
            # under the fold and the detection, it may be out of view: once it is laid out
            QTimer.singleShot(0, self, self._reveal_message)
            return
        self._show(summary(imported, *self._missing(doc, title_id, len(imported.chapters))))
        self.refresh()

    def _reveal_message(self) -> None:
        """Scrolls the panel that holds the editor until its message is in view."""
        area = self.parentWidget()
        while area is not None and not isinstance(area, QScrollArea):
            area = area.parentWidget()
        if area is not None:
            area.ensureWidgetVisible(self.message_label, 0, 8)

    def _choose_chapter_file_box(self) -> Path | None:
        title = self._title()
        video = title.source_path.parent if title and title.source_path else None
        project = self._doc.path if self._doc else None
        start = dialog_start(
            VIDEOS, video, last_folder(VIDEOS), project.parent if project else None
        )
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            tr("Importer un fichier de chapitres"),
            start,
            tr("Chapitres ({patterns});;Tous les fichiers (*)").format(
                patterns=" ".join(CHAPTER_FILE_PATTERNS)
            ),
        )
        if not chosen:
            return None
        remember_folder(VIDEOS, chosen)
        return Path(chosen)

    def _detect(self) -> None:
        """Looks for the chapters in the video and replaces the list with them.

        The request is made here, from the model; ffmpeg runs in a task (progress, Cancel) that
        touches neither the model nor a widget; the list changes afterwards, in one undo step.
        Cancel and every failure say so under the table and change nothing.
        """
        title, doc, title_id = self._title(), self._doc, self._title_id
        if title is None or doc is None or title_id is None:
            return
        method = self.method_combo.value_at(self.method_combo.currentIndex())
        level = self.sensitivity_combo.value_at(self.sensitivity_combo.currentIndex())
        gap_ms = round(self.gap_input.value() * 60_000)
        error, changed = False, False
        try:
            request = request_for(title, method, level, gap_ms)
            chapters = run_task(
                self.window(),
                tr("Recherche des chapitres dans « {name} »…").format(name=request.path.name),
                lambda context: detect_chapters(request, context),
            )
            if not self._shows(doc, title_id):
                return  # the editor went elsewhere (or away) while the dialog was open
            count = ops.detect_chapter_title(doc, title_id, chapters)
        except OperationCancelled:
            message = tr("Détection annulée : les chapitres n'ont pas changé.")
        except (ToolError, ValueError) as exc:
            message, error = str(exc), True
        else:
            message, changed = self._detected(doc, title_id, count), True
        if not self._shows(doc, title_id):
            return
        self._show(message, error=error)
        if changed:
            self.refresh()

    def _shows(self, doc: ProjectDocument, title_id: str) -> bool:
        """Whether the editor is alive and still on this title of this document."""
        return isValid(self) and self._doc is doc and self._title_id == title_id

    @classmethod
    def _detected(cls, doc: ProjectDocument, title_id: str, count: int) -> str:
        """What a detection that found ``count`` chapters says."""
        parts = [
            trn("{count} chapitre détecté", "{count} chapitres détectés", count).format(count=count)
        ]
        return " — ".join([*parts, *cls._missing(doc, title_id, count)]) + "."

    @staticmethod
    def _missing(doc: ProjectDocument, title_id: str, count: int) -> list[str]:
        """The warning that buttons ask for chapters that are not there any more (the
        compilation would refuse them) once the title has ``count`` chapters, if any.
        """
        needed = chapters_needed(doc.project, title_id)
        if needed <= count:
            return []
        return [
            tr("des boutons mènent au chapitre {needed}, la vidéo n'en a que {count}").format(
                needed=needed, count=count
            )
        ]

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading or self._doc is None or self._title_id is None:
            return
        if self._doc.project.get_title(self._title_id) is None:
            return  # being removed: a cell still open commits as the panel hides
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
                # the picture of the new start
                self.preview.seek(parse_timecode(text), exact=True)
        finally:
            self._busy = False
        self._select_after, self._edited = position, row
        # Never rebuild the table while it emits ``itemChanged`` (the edit in progress still
        # refers to it): the model is read again at the next turn of the event loop.
        QTimer.singleShot(0, self.refresh)
