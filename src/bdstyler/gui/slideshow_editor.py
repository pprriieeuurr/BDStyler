"""The photos of a slideshow title (EXPERIMENTAL, since 2.11.0), in the panel of the title: the
list of the photos with their thumbnails, their order and how long each one stays on screen, then
the transition, how a photo of another shape fills the screen, and the music.

Like the panel, it is never the source of truth: each change makes a new slideshow, given to
:func:`~bdstyler.gui.operations.set_slideshow` in one undo step (the chapters of the title follow
the photos), and the list is read again from the project. Only the thumbnails that show are read
(:mod:`bdstyler.gui.photo_thumbnails`).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QItemSelectionModel,
    QPoint,
    QPointF,
    QSignalBlocker,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QFocusEvent,
    QIcon,
    QKeyEvent,
    QKeySequence,
    QPainter,
    QPixmap,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.core import media_import
from bdstyler.core.slots import natural_order
from bdstyler.i18n import format_decimal, tr, tr_noop, trn
from bdstyler.models import (
    DEFAULT_SLIDE_MS,
    MAX_SLIDES,
    MAX_TRANSITION_MS,
    MIN_SLIDE_MS,
    MIN_TRANSITION_MS,
    FitMode,
    Slide,
    Slideshow,
    SlideTransition,
    Title,
)
from bdstyler.tasks import ToolError

from . import operations as ops
from .design import icons
from .design.tokens import current as theme_colors
from .design.widgets import icon_button, set_tone
from .document import ProjectDocument
from .photo_thumbnails import PhotoThumbnails, Thumbnail
from .properties_panel import ValueCombo
from .qt_utils import (
    AUDIO_FILTER,
    IMAGE_EXTENSIONS,
    IMAGE_FILTER,
    BreakableLabel,
    WrappedLabel,
    breakable,
    literal_tooltip,
)
from .start_folders import MUSIC, PICTURES, dialog_start, last_folder, remember_folder

__all__ = [
    "PhotoList",
    "SlideshowEditor",
    "choose_photo_files",
    "least_duration",
    "long_enough",
]

#: The box of the thumbnails of the list, in points, and the size of what stands for one.
_THUMBNAIL = QSize(96, 54)
_PLACEHOLDER = 32
#: Rows of the list that show without scrolling, at least and at most.
_ROWS = (2, 5)
#: The step of the arrows of the times.
_STEP_MS = 500
#: A photo stays at most this long on screen (a value beyond, written by hand, is left).
_LONGEST_MS = 3_600_000
#: What a row of the list shows of its thumbnail, so that the icon is made once.
_SHOWN = Qt.ItemDataRole.UserRole
#: The arrows that move the photos selected, with Ctrl.
_STEPS: dict[int, int] = {Qt.Key.Key_Up: -1, Qt.Key.Key_Down: 1}
_TRANSITIONS = [  # labels translated when displayed
    (SlideTransition.FADE, tr_noop("Fondu enchaîné")),
    (SlideTransition.CUT, tr_noop("Coupe franche")),
]


def least_duration(show: Slideshow) -> int:
    """The shortest time that a photo of ``show`` may stay on screen, its fades included."""
    return max(MIN_SLIDE_MS, 2 * show.fade_ms)


def long_enough(show: Slideshow) -> tuple[Slideshow, int]:
    """``show`` with the photos shorter than :func:`least_duration` given that time, and how
    many there were.
    """
    least = least_duration(show)
    slides = [
        slide if slide.duration_ms >= least else replace(slide, duration_ms=least)
        for slide in show.slides
    ]
    count = sum(new is not old for new, old in zip(slides, show.slides, strict=True))
    return (replace(show, slides=slides) if count else show), count


def choose_photo_files(parent: QWidget, heading: str, project_folder: Path | None) -> list[Path]:
    """Asks for photos, in the order that the dialog gives them; empty when given up."""
    start = dialog_start(PICTURES, last_folder(PICTURES), project_folder)
    chosen, _ = QFileDialog.getOpenFileNames(parent, heading, start, tr(IMAGE_FILTER))
    if chosen:
        remember_folder(PICTURES, chosen[0])
    return [Path(name) for name in chosen]


def _seconds(milliseconds: int) -> str:
    """A time in seconds as the language writes it: "5", "2,5"."""
    return format_decimal(milliseconds / 1000, 0 if milliseconds % 1000 == 0 else 1)


def _lengthened_note(count: int, show: Slideshow) -> str:
    if not count:
        return ""
    return trn(
        "{count} photo allongée à {seconds} s, le minimum avec cette transition.",
        "{count} photos allongées à {seconds} s, le minimum avec cette transition.",
        count,
    ).format(count=count, seconds=_seconds(least_duration(show)))


def _dropped_photos(event: QDropEvent) -> list[Path]:
    """The pictures among the files that ``event`` holds."""
    mime = event.mimeData()
    if not mime.hasUrls():
        return []
    paths = [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]
    return [path for path in paths if path.suffix.lower() in IMAGE_EXTENSIONS]


def _step(event: QKeyEvent) -> int:
    """The places that ``event`` moves the photos selected: Ctrl (⌘ on a Mac) with an arrow."""
    # macOS says that its arrows are those of the numeric keypad
    modifiers = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
    if modifiers != Qt.KeyboardModifier.ControlModifier:
        return 0
    return _STEPS.get(event.key(), 0)


class PhotoList(QListWidget):
    """The photos of a slideshow in the order shown: dragged to another place, taken away with
    Delete, moved with Ctrl and an arrow; pictures dragged from a folder are added where dropped.
    The list is filled from the project: it never moves its rows itself.
    """

    removeRequested = Signal()
    #: Ctrl with an arrow: the photos selected go one place earlier (-1) or later (1).
    shiftRequested = Signal(int)
    #: The rows dragged, and the row before which they were dropped (``count()``: at the end).
    moveRequested = Signal(object, int)
    #: The pictures dropped from a folder, and the row before which they go.
    filesDropped = Signal(object, int)
    #: Other rows may be shown: the list was scrolled, resized or shown.
    viewChanged = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setIconSize(_THUMBNAIL)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.setUniformItemSizes(True)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.verticalScrollBar().valueChanged.connect(lambda _value: self.viewChanged.emit())

    def selected_rows(self) -> list[int]:
        return sorted(index.row() for index in self.selectedIndexes())

    def select_rows(self, rows: Sequence[int]) -> None:
        """Selects ``rows`` and no other, the current one the first of them."""
        self.clearSelection()
        self.setCurrentRow(rows[0] if rows else -1, QItemSelectionModel.SelectionFlag.NoUpdate)
        for row in rows:
            if item := self.item(row):
                item.setSelected(True)

    def visible_rows(self) -> range:
        """The rows on screen; none for a list that is not."""
        count = self.count()
        if not count or not self.isVisible():
            return range(0)
        first = self.indexAt(QPoint(1, 1))
        last = self.indexAt(QPoint(1, self.viewport().height() - 1))
        return range(
            first.row() if first.isValid() else 0, last.row() + 1 if last.isValid() else count
        )

    def place_at(self, point: QPoint) -> int:
        """The row before which a drop at ``point`` (of the viewport) goes."""
        index = self.indexAt(point)
        if not index.isValid():
            return self.count()
        return index.row() + int(point.y() > self.visualRect(index).center().y())

    def _takes(self, event: QKeyEvent) -> bool:
        return bool(
            event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace)
            or _step(event)
            or event.matches(QKeySequence.StandardKey.SelectAll)
        )

    def event(self, event: QEvent) -> bool:
        # Delete and Ctrl+A are also shortcuts of the window, which act on the menu shown: in
        # this list they mean its photos.
        if (
            event.type() == QEvent.Type.ShortcutOverride
            and isinstance(event, QKeyEvent)
            and self._takes(event)
        ):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.removeRequested.emit()
        elif step := _step(event):
            self.shiftRequested.emit(step)
        else:
            super().keyPressEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.source() is self:
            super().dragEnterEvent(event)
        elif _dropped_photos(event):
            event.setDropAction(Qt.DropAction.CopyAction)  # never a move of the files
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        super().dragMoveEvent(event)  # scrolls at the edges; shows where the rows dragged go
        if event.source() is self:
            return
        if _dropped_photos(event):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        place = self.place_at(event.position().toPoint())
        if event.source() is self:
            rows = self.selected_rows()
            # Ignored: Qt would else take away the rows dragged, which the project moves.
            event.setDropAction(Qt.DropAction.IgnoreAction)
            event.accept()
            self._end_drag()
            self.moveRequested.emit(rows, place)
        elif photos := _dropped_photos(event):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            self._end_drag()
            self.filesDropped.emit(photos, place)
        else:
            event.ignore()

    def _end_drag(self) -> None:
        self.stopAutoScroll()
        self.setState(QAbstractItemView.State.NoState)
        self.viewport().update()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.viewChanged.emit()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self.viewChanged.emit()


class _SecondsSpin(QDoubleSpinBox):
    """A time in seconds, blank with "(plusieurs)" when those of the photos selected differ: a
    number typed is then given to all of them, and the arrows add to or take from each one. A
    number is taken once entered, as one step (keyboard tracking off).
    """

    #: A time entered (ms), for every photo selected.
    entered = Signal(int)
    #: The arrows while the times differ: how many steps, up (positive) or down.
    stepped = Signal(int)

    _several = False  # also asked by Qt before __init__ is over

    def __init__(self) -> None:
        super().__init__()
        self._shown: tuple[object, ...] = ()  # what was last given
        self.setDecimals(1)
        self.setSingleStep(_STEP_MS / 1000)
        self.setKeyboardTracking(False)
        self.setSuffix(tr(" s"))
        self.setRange(MIN_SLIDE_MS / 1000, _LONGEST_MS / 1000)
        self.valueChanged.connect(lambda seconds: self.entered.emit(round(seconds * 1000)))

    def show_times(self, of: object, times: Sequence[int], least: int, label: str) -> None:
        """Shows the ``times`` of the photos selected (ms), none if there is none; ``least`` is
        the shortest time that may be entered, ``label`` the name of the row. ``of`` says which
        photos they are: a number being typed is left there while nothing of this changed, and
        is else dropped, never written to other photos.
        """
        shown = (of, least, *times)
        if shown == self._shown and self.hasFocus() and self._typing():
            return
        self._shown = shown
        self._several = len(set(times)) != 1
        several = bool(times) and self._several
        with QSignalBlocker(self):
            # the range admits what a project written by hand holds
            self.setRange(min((least, *times)) / 1000, max((_LONGEST_MS, *times)) / 1000)
            self.setSuffix("" if self._several else tr(" s"))
            self.lineEdit().setPlaceholderText(tr("(plusieurs)") if several else "")
            self.setValue((times[0] if times else least) / 1000)
        self.setAccessibleName(f"{label} {tr('(plusieurs)')}" if several else "")

    def textFromValue(self, value: float) -> str:
        return "" if self._several else super().textFromValue(value)

    def stepBy(self, steps: int) -> None:
        if self._several and not self._typing():
            self.stepped.emit(steps)  # each photo from its own time
            return
        super().stepBy(steps)

    def stepEnabled(self) -> QAbstractSpinBox.StepEnabledFlag:
        if self._several:  # the number held is not shown: an arrow must not be refused
            step = QAbstractSpinBox.StepEnabledFlag
            return step.StepUpEnabled | step.StepDownEnabled
        return super().stepEnabled()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        enters = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        typed, before = self._typed_value() if enters else None, self.value()
        super().keyPressEvent(event)
        self._entered(typed, before)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        typed, before = self._typed_value(), self.value()
        super().focusOutEvent(event)
        self._entered(typed, before)

    def enter_in_place(self) -> None:
        """Writes the number typed without leaving the field, as
        :func:`~.pending_entry.enter_typed_field` asks.
        """
        typed, before = self._typed_value(), self.value()
        if self._typing() and self.hasAcceptableInput():
            self.interpretText()
        self._entered(typed, before)

    def _typing(self) -> bool:
        return self.lineEdit().text() != self.textFromValue(self.value()) + self.suffix()

    def _typed_value(self) -> float | None:
        if not self._typing() or not self.hasAcceptableInput():
            return None
        return self.valueFromText(self.lineEdit().text())

    def _entered(self, typed: float | None, before: float) -> None:
        """Gives the time entered to all, also when Qt takes it for unchanged: the field of times
        that differ holds one of them.
        """
        if self._several and typed is not None and typed == before:
            self.entered.emit(round(typed * 1000))


class SlideshowEditor(QWidget):
    """The list of the photos of a slideshow title, and how they are shown."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._doc: ProjectDocument | None = None
        self._title_id: str | None = None
        self._loading = False
        self._shown_of: object = None  # the project and title that the list is of
        self._select_after: list[int] | None = None
        #: Extension points: replaced by the tests (no file dialog).
        self.choose_photos: Callable[[], list[Path]] = self._choose_photos_box
        self.choose_music: Callable[[], Path | None] = self._choose_music_box

        self.photos = PhotoList()
        self.photos.setAccessibleName(tr("Photos du diaporama"))
        self.thumbnails = PhotoThumbnails(_THUMBNAIL * self.devicePixelRatioF(), self)
        # the rows shown are read once the list is laid out, however many times it changed
        self._view_timer = QTimer(self)
        self._view_timer.setSingleShot(True)
        self._view_timer.timeout.connect(self._read_visible)

        self.add_button = QPushButton(tr("Ajouter…"))
        self.add_button.setToolTip(tr("Ajouter des photos à la fin du diaporama"))
        self.remove_button = QPushButton(tr("Retirer"))
        self.remove_button.setToolTip(tr("Retirer les photos sélectionnées du diaporama"))
        self.up_button = icon_button("chevron_up", tr("Monter"), variant="box")
        self.down_button = icon_button("chevron_down", tr("Descendre"), variant="box")
        self.message_label = WrappedLabel()
        self.message_label.setTextFormat(Qt.TextFormat.PlainText)  # a failure quotes paths
        self.message_label.setProperty("role", "subtle")
        self.message_label.hide()

        self.duration_spin = _SecondsSpin()
        self.duration_spin.setToolTip(
            tr(
                "Temps à l'écran de chaque photo sélectionnée, fondus compris ; les chapitres "
                "suivent."
            )
        )
        self.apply_all_button = QPushButton(tr("Appliquer à toutes les photos"))
        self.apply_all_button.setToolTip(tr("Donne cette durée à toutes les photos."))
        self.transition_combo = ValueCombo()
        self.transition_combo.set_options([(value, tr(text)) for value, text in _TRANSITIONS])
        self.fade_spin = QDoubleSpinBox()
        self.fade_spin.setRange(MIN_TRANSITION_MS / 1000, MAX_TRANSITION_MS / 1000)
        self.fade_spin.setDecimals(1)
        self.fade_spin.setSingleStep(0.5)
        self.fade_spin.setSuffix(tr(" s"))
        self.fade_spin.setKeyboardTracking(False)
        self.fit_combo = ValueCombo()
        self.fit_combo.set_options(
            [
                (FitMode.CONTAIN, tr("Contenir")),
                (FitMode.COVER, tr("Remplir (rogner)")),
                (FitMode.STRETCH, tr("Étirer")),
            ]
        )
        self.fit_combo.setToolTip(tr("Comment une photo d'une autre forme que l'écran le remplit."))
        self.music_label = BreakableLabel()
        self.music_button = QPushButton(tr("Choisir…"))
        self.music_button.setToolTip(
            tr("La musique est répétée jusqu'à la fin du diaporama, puis s'éteint en fondu.")
        )
        self.remove_music_button = QPushButton(tr("Retirer"))
        self.remove_music_button.setToolTip(tr("Retirer la musique du diaporama"))

        buttons = QHBoxLayout()
        buttons.setSpacing(4)
        buttons.addWidget(self.add_button)
        buttons.addWidget(self.remove_button)
        buttons.addStretch(1)
        buttons.addWidget(self.up_button)
        buttons.addWidget(self.down_button)
        music_buttons = QHBoxLayout()
        music_buttons.setSpacing(8)
        music_buttons.addWidget(self.music_button)
        music_buttons.addWidget(self.remove_music_button)
        music_buttons.addStretch(1)
        self.form = QFormLayout()
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setHorizontalSpacing(0)  # each name holds it (see align_names)
        self.form.setVerticalSpacing(8)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.form.addRow(tr("Durée"), self.duration_spin)
        self.form.addRow(self.apply_all_button)
        self.form.addRow(tr("Transition"), self.transition_combo)
        self.form.addRow(tr("Durée du fondu"), self.fade_spin)
        self.form.addRow(tr("Ajustement"), self.fit_combo)
        self.form.addRow(tr("Musique"), self.music_label)
        self.form.addRow(music_buttons)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self.photos)
        layout.addLayout(buttons)
        layout.addWidget(self.message_label)
        layout.addLayout(self.form)

        self.photos.itemSelectionChanged.connect(self._show_selection)
        self.photos.removeRequested.connect(self._remove)
        self.photos.shiftRequested.connect(self._shift)
        self.photos.moveRequested.connect(self._move)
        self.photos.filesDropped.connect(self._insert)
        self.photos.viewChanged.connect(self._view_timer.start)
        self.thumbnails.read.connect(self._on_read)
        self.add_button.clicked.connect(self._add)
        self.remove_button.clicked.connect(self._remove)
        self.up_button.clicked.connect(lambda: self._shift(-1))
        self.down_button.clicked.connect(lambda: self._shift(1))
        self.duration_spin.entered.connect(self._set_times)
        self.duration_spin.stepped.connect(self._step_times)
        self.apply_all_button.clicked.connect(self._apply_to_all)
        self.transition_combo.activated.connect(self._on_transition)
        self.fade_spin.valueChanged.connect(self._on_fade)
        self.fit_combo.activated.connect(self._on_fit)
        self.music_button.clicked.connect(self._choose_new_music)
        self.remove_music_button.clicked.connect(self._remove_music)

    # ----------------------------------------------------------------- context
    def set_context(self, doc: ProjectDocument | None, title_id: str | None) -> None:
        if doc is not self._doc or title_id != self._title_id:
            self._show_message("")
            self.thumbnails.forget()  # a photo changed on disk, or come back, is read again
        self._doc, self._title_id = doc, title_id
        self.refresh()

    def _title(self) -> Title | None:
        if self._doc is None or self._title_id is None:
            return None
        return self._doc.project.get_title(self._title_id)

    def _slideshow(self) -> Slideshow | None:
        title = self._title()
        return title.slideshow if title is not None else None

    def refresh(self) -> None:
        """Reads the slideshow from the project again (after a change, an undo…)."""
        if not isValid(self.photos):
            return
        show = self._slideshow()
        if show is None:
            self._shown_of = None
            self.photos.clear()
            return
        of = (self._doc, self._title_id)
        other = of != self._shown_of  # another title: what is typed for the last one goes
        if self._select_after is not None:
            rows = self._select_after
        elif not other:
            rows = self.photos.selected_rows()
        else:
            rows = [0]  # the time of the first photo, to be changed at once
        self._shown_of = of
        self._loading = True
        try:
            self._fill_list(show)
            self.photos.select_rows([row for row in rows if row < len(show.slides)])
            if self._select_after and (item := self.photos.item(self._select_after[0])):
                self.photos.scrollToItem(item)
            self.transition_combo.select_value(show.transition)
            self.form.setRowVisible(self.fade_spin, show.transition is SlideTransition.FADE)
            if other or round(self.fade_spin.value() * 1000) != show.transition_ms:
                with QSignalBlocker(self.fade_spin):
                    self.fade_spin.setValue(show.transition_ms / 1000)
            self.fit_combo.select_value(show.fit)
            self._show_music(show)
            self.add_button.setEnabled(len(show.slides) < MAX_SLIDES)
        finally:
            self._loading = False
        self._show_selection()
        self._view_timer.start()

    def _fill_list(self, show: Slideshow) -> None:
        while self.photos.count() > len(show.slides):
            self.photos.takeItem(self.photos.count() - 1)
        while self.photos.count() < len(show.slides):
            item = QListWidgetItem()
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)  # between rows only
            self.photos.addItem(item)
        for row, slide in enumerate(show.slides):
            self._show_row(row, slide)
        rows = min(max(self.photos.count(), _ROWS[0]), _ROWS[1])
        height = max(self.photos.sizeHintForRow(0), _THUMBNAIL.height() + 6)
        self.photos.setFixedHeight(rows * height + 2 * self.photos.frameWidth())

    def _show_row(self, row: int, slide: Slide) -> None:
        item = self.photos.item(row)
        found = self.thumbnails.get(slide.path)
        duration = tr("{seconds} s").format(seconds=_seconds(slide.duration_ms))
        if found is not None and found.missing:
            duration = tr("{duration} · introuvable").format(duration=duration)
        elif found is not None and found.unreadable:
            duration = tr("{duration} · illisible").format(duration=duration)
        item.setText(f"{row + 1}. {slide.path.name}\n{duration}")
        tip = f"{slide.path}\n{slide.name}" if slide.name else str(slide.path)
        item.setToolTip(literal_tooltip(tip))
        state = "wait" if found is None else "shown" if found.image is not None else "failed"
        shown = f"{state} {theme_colors().muted} {slide.path}"
        if item.data(_SHOWN) != shown:
            item.setData(_SHOWN, shown)
            item.setIcon(self._icon(found))

    def _icon(self, found: Thumbnail | None) -> QIcon:
        """The thumbnail, or what stands for it, in a box of the same size for every row."""
        ratio = self.thumbnails.box.width() / _THUMBNAIL.width()
        if found is not None and found.image is not None:
            picture = QPixmap.fromImage(found.image)
            picture.setDevicePixelRatio(ratio)
        else:
            name = "image" if found is None else "warning"
            picture = icons.pixmap(name, theme_colors().muted, _PLACEHOLDER, ratio)
        box = QPixmap(self.thumbnails.box)
        box.setDevicePixelRatio(ratio)
        box.fill(Qt.GlobalColor.transparent)
        size = picture.deviceIndependentSize()
        painter = QPainter(box)
        painter.drawPixmap(
            QPointF(
                (_THUMBNAIL.width() - size.width()) / 2,
                (_THUMBNAIL.height() - size.height()) / 2,
            ),
            picture,
        )
        painter.end()
        icon = QIcon(box)
        icon.addPixmap(box, QIcon.Mode.Selected)  # not tinted in a selected row
        return icon

    def _read_visible(self) -> None:
        show = self._slideshow()
        if show is None:
            return
        rows = self.photos.visible_rows()
        self.thumbnails.want([show.slides[row].path for row in rows if row < len(show.slides)])

    def _on_read(self, path: object) -> None:
        show = self._slideshow()
        if show is None:
            return
        for row, slide in enumerate(show.slides):
            if slide.path == path:
                self._show_row(row, slide)

    def _show_selection(self) -> None:
        """The buttons and the time follow the photos selected."""
        show = self._slideshow()
        if show is None or self._loading:
            return
        count = len(show.slides)
        rows = [row for row in self.photos.selected_rows() if row < count]
        self.remove_button.setEnabled(bool(rows))
        self.up_button.setEnabled(bool(rows) and rows != list(range(len(rows))))
        self.down_button.setEnabled(bool(rows) and rows != list(range(count - len(rows), count)))
        times = [show.slides[row].duration_ms for row in rows]
        self.duration_spin.setEnabled(bool(rows))
        photos = tuple((row, show.slides[row].path) for row in rows)
        of = (self._shown_of, photos)
        self.duration_spin.show_times(of, times, least_duration(show), tr("Durée"))
        self.apply_all_button.setEnabled(
            len(set(times)) == 1 and any(slide.duration_ms != times[0] for slide in show.slides)
        )

    def _show_music(self, show: Slideshow) -> None:
        music = show.music
        self.remove_music_button.setEnabled(music is not None)
        missing = music is not None and not music.is_file()
        set_tone(self.music_label, "warning" if missing else None)
        if music is None:
            self.music_label.setText(tr("Aucune : le diaporama est silencieux."))
            self.music_label.setToolTip("")
            return
        said = tr("{name} (introuvable)").format(name=music.name) if missing else music.name
        self.music_label.setText(said)
        self.music_label.setToolTip(literal_tooltip(str(music)))

    def _show_message(self, text: str, tone: str | None = None) -> None:
        set_tone(self.message_label, tone)
        self.message_label.setText(breakable(text))
        self.message_label.setVisible(bool(text))

    # ------------------------------------------------------------- changes
    def _change(self, show: Slideshow, text: str, select: list[int] | None = None) -> None:
        """Gives the title ``show``, in one undo step named ``text``; the rows ``select`` are
        then selected (those selected now, by default).
        """
        if self._doc is None or self._title_id is None or self._loading:
            return
        self._show_message("")
        self._select_after = self.photos.selected_rows() if select is None else select
        try:
            ops.set_slideshow(self._doc, self._title_id, show, text)
            self.refresh()  # also when nothing tells the panel of the change
        finally:
            self._select_after = None

    def _add(self) -> None:
        show = self._slideshow()
        if show is None:
            return
        if paths := self.choose_photos():
            self._insert(paths, len(show.slides))

    def _insert(self, paths: Sequence[Path], place: int) -> None:
        """Adds the photos ``paths``, sorted by name, before the row ``place``. They stay as long
        as the others do, if those all stay as long.
        """
        show = self._slideshow()
        if show is None:
            return
        ordered = natural_order(paths)
        added = ordered[: max(0, MAX_SLIDES - len(show.slides))]
        notes = []
        if added:
            times = {slide.duration_ms for slide in show.slides}
            time = times.pop() if len(times) == 1 else DEFAULT_SLIDE_MS
            slides = list(show.slides)
            slides[place:place] = [Slide(path=path, duration_ms=time) for path in added]
            new, lengthened = long_enough(replace(show, slides=slides))
            self._change(new, tr("Ajouter des photos"), list(range(place, place + len(added))))
            notes.append(_lengthened_note(lengthened, new))
        if left := len(ordered) - len(added):
            notes.append(
                trn(
                    "Un diaporama a {limit} photos au plus : {count} photo n'a pas été ajoutée.",
                    "Un diaporama a {limit} photos au plus : {count} photos n'ont pas été "
                    "ajoutées.",
                    left,
                ).format(limit=MAX_SLIDES, count=left)
            )
        self._show_message(" ".join(note for note in notes if note), "warning" if notes else None)

    def _remove(self) -> None:
        show = self._slideshow()
        rows = set(self.photos.selected_rows())
        if show is None or not rows:
            return
        slides = [slide for row, slide in enumerate(show.slides) if row not in rows]
        following = [min(min(rows), len(slides) - 1)] if slides else []
        self._change(replace(show, slides=slides), tr("Retirer des photos"), following)

    def _shift(self, step: int) -> None:
        """Each photo selected goes one place earlier (-1) or later (1), those at the end of the
        list staying.
        """
        show = self._slideshow()
        rows = set(self.photos.selected_rows())
        if show is None or not rows:
            return
        order = list(range(len(show.slides)))
        for row in sorted(rows, reverse=step > 0):
            target = row + step
            if 0 <= target < len(order) and target not in rows:
                order[row], order[target] = order[target], order[row]
                rows.remove(row)
                rows.add(target)
        self._reorder(show, order, sorted(rows))

    def _move(self, rows: Sequence[int], place: int) -> None:
        """The photos ``rows`` go together before the row ``place``."""
        show = self._slideshow()
        moved = sorted(set(rows))
        if show is None or not moved:
            return
        order = [row for row in range(len(show.slides)) if row not in moved]
        at = place - sum(row < place for row in moved)
        order[at:at] = moved
        self._reorder(show, order, list(range(at, at + len(moved))))

    def _reorder(self, show: Slideshow, order: list[int], selected: list[int]) -> None:
        if order == list(range(len(show.slides))):
            return
        slides = [show.slides[row] for row in order]
        self._change(replace(show, slides=slides), tr("Déplacer des photos"), selected)

    def _set_times(self, milliseconds: int) -> None:
        show = self._slideshow()
        rows = set(self.photos.selected_rows())
        if show is None or not rows:
            return
        slides = [
            replace(slide, duration_ms=milliseconds) if row in rows else slide
            for row, slide in enumerate(show.slides)
        ]
        self._change(replace(show, slides=slides), tr("Durée des photos"))

    def _step_times(self, steps: int) -> None:
        show = self._slideshow()
        rows = set(self.photos.selected_rows())
        if show is None or not rows:
            return
        least = least_duration(show)

        def stepped(time: int) -> int:  # a time beyond a limit does not move against the arrow
            return max(min(least, time), min(time + steps * _STEP_MS, max(_LONGEST_MS, time)))

        slides = [
            replace(slide, duration_ms=stepped(slide.duration_ms)) if row in rows else slide
            for row, slide in enumerate(show.slides)
        ]
        self._change(replace(show, slides=slides), tr("Durée des photos"))

    def _apply_to_all(self) -> None:
        show = self._slideshow()
        rows = self.photos.selected_rows()
        if show is None or not rows:
            return
        time = show.slides[rows[0]].duration_ms
        slides = [
            slide if slide.duration_ms == time else replace(slide, duration_ms=time)
            for slide in show.slides
        ]
        self._change(replace(show, slides=slides), tr("Durée de toutes les photos"))

    def _on_transition(self, index: int) -> None:
        show = self._slideshow()
        value = self.transition_combo.value_at(index)
        if show is not None and value is not show.transition:
            self._change_fades(replace(show, transition=value), tr("Transition du diaporama"))

    def _on_fade(self, seconds: float) -> None:
        show = self._slideshow()
        milliseconds = round(seconds * 1000)
        if show is not None and not self._loading and milliseconds != show.transition_ms:
            self._change_fades(
                replace(show, transition_ms=milliseconds), tr("Durée du fondu du diaporama")
            )

    def _change_fades(self, show: Slideshow, text: str) -> None:
        """Gives the title ``show``, whose fades changed: the photos too short for them are
        lengthened in the same step.
        """
        new, lengthened = long_enough(show)
        self._change(new, text)
        note = _lengthened_note(lengthened, new)
        self._show_message(note, "warning" if note else None)

    def _on_fit(self, index: int) -> None:
        show = self._slideshow()
        value = self.fit_combo.value_at(index)
        if show is not None and value is not show.fit:
            self._change(replace(show, fit=value), tr("Ajustement des photos"))

    def _choose_new_music(self) -> None:
        if self._slideshow() is None or (path := self.choose_music()) is None:
            return
        failure = ""
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)  # ffprobe reads the file
        try:
            media_import.menu_music(path)  # refuses a file without sound
        except ToolError as exc:
            failure = str(exc)
        finally:
            QApplication.restoreOverrideCursor()
        if failure:
            self._show_message(failure, "error")
        elif show := self._slideshow():
            self._change(replace(show, music=path), tr("Choisir la musique du diaporama"))

    def _remove_music(self) -> None:
        if show := self._slideshow():
            self._change(replace(show, music=None), tr("Retirer la musique du diaporama"))

    # ------------------------------------------------------------- dialogs
    def _project_folder(self) -> Path | None:
        project = self._doc.path if self._doc is not None else None
        return project.parent if project is not None else None

    def _choose_photos_box(self) -> list[Path]:
        return choose_photo_files(self, tr("Ajouter des photos"), self._project_folder())

    def _choose_music_box(self) -> Path | None:
        show = self._slideshow()
        current = str(show.music) if show is not None and show.music is not None else ""
        start = dialog_start(MUSIC, last_folder(MUSIC), self._project_folder(), current=current)
        chosen, _ = QFileDialog.getOpenFileName(
            self, tr("Choisir la musique du diaporama"), start, tr(AUDIO_FILTER)
        )
        if not chosen:
            return None
        remember_folder(MUSIC, chosen)
        return Path(chosen)
