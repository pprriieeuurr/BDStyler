"""The pane on the left: the menus as numbered thumbnails, as slides are shown, then the titles,
under the gauge of the size of the disc.

A click shows a menu in the editor or a title in the format pane; a right click offers the same
entries as the project tree of the legacy interface, and the pane emits the same requests. Del
removes the chosen item and F2 renames it. The thumbnails are drawn again shortly after their
menu changes. The title that starts the disc says so, and so does a menu other than the main one
when the disc starts on it. Under the titles, the layers of the menu shown
(:class:`LayersPanel`), which is the one part of the pane that changes the project itself,
through the undo stack.
"""

from __future__ import annotations

from PySide6.QtCore import (
    QEvent,
    QModelIndex,
    QPersistentModelIndex,
    QPoint,
    QRect,
    QSignalBlocker,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QKeyEvent, QPainter, QPen, QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.disc_start import menu_starts_disc, starts_disc
from bdstyler.core.media_import import describe_title, title_status
from bdstyler.core.slots import empty_slots, is_slot
from bdstyler.i18n import tr, trn
from bdstyler.models import Menu, Title

from ..descriptions import start_mark
from ..document import ProjectDocument
from ..layer_delegate import LayerColors
from ..layers_panel import LayersPanel
from ..menu_raster import render_menu_preview
from ..project_tree import fill_context_menu
from ..qt_utils import plain_tooltip
from ..size_gauge import SizeGauge
from .icons import themed_icon
from .theme import Theme

__all__ = ["THUMBNAIL_WIDTH", "NavigationPane"]

#: Width of the thumbnails of the menus, in logical pixels (their height follows the menu).
THUMBNAIL_WIDTH = 160
_ID = Qt.ItemDataRole.UserRole
_PICTURE = Qt.ItemDataRole.UserRole + 1
_DETAIL = Qt.ItemDataRole.UserRole + 2
_SYMBOL = Qt.ItemDataRole.UserRole + 3
_SLOT = Qt.ItemDataRole.UserRole + 4
#: Delay (ms) before the thumbnails of changed menus are drawn again.
_REFRESH_DELAY = 120
#: Width of the column of the numbers of the menus.
_NUMBERS = 26


def _item_id(item: QListWidgetItem | None) -> str:
    """The identifier of what the item shows ("" without an item)."""
    data = item.data(_ID) if item is not None else None
    return data if isinstance(data, str) else ""


def _clock(milliseconds: int) -> str:
    """ "1:42:07" for the duration of a title."""
    seconds = round(milliseconds / 1000)
    return f"{seconds // 3600}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"


def _title_detail(title: Title, status: str, *, starts: bool) -> str:
    """The second line of a title: whether the disc starts with it, what becomes of it, its
    duration, its chapters.
    """
    facts = [start_mark(), status] if starts else [status]
    if title.duration_ms:
        facts.append(_clock(title.duration_ms))
    chapters = len(title.chapters)
    if chapters:
        facts.append(trn("{count} chapitre", "{count} chapitres", chapters).format(count=chapters))
    return " · ".join(facts)


class _ProjectList(QListWidget):
    """A list of the pane: Del and F2 act on its current item."""

    deleteRequested = Signal(str)
    renameRequested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setUniformItemSizes(True)

    def current_id(self) -> str:
        return _item_id(self.currentItem())

    def row_of(self, identifier: str) -> int:
        for row in range(self.count()):
            if _item_id(self.item(row)) == identifier:
                return row
        return -1

    def scroll_back(self, value: int) -> None:
        """Shows again what was shown before the list was made anew, when it scrolled to its
        current item. Its scroll bar knows its range once the items are laid out.
        """
        self.doItemsLayout()
        self.verticalScrollBar().setValue(value)

    def seen(self, height: int | None = None) -> int:
        """How much of the current item is in view: 2 all of it, 1 a part, 0 none, or no current
        item. ``height``: that of the view, before it was resized.
        """
        item: QListWidgetItem | None = self.currentItem()
        if item is None:
            return 0
        area = self.visualItemRect(item)
        bottom = self.viewport().height() if height is None else height
        if area.top() >= 0 and area.bottom() < bottom:
            return 2
        return 1 if area.bottom() >= 0 and area.top() < bottom else 0

    def keep_seen(self, seen: int) -> None:
        """Scrolls to the current item when a change of the list took it out of view: one that was
        seen whole is seen whole again, and one that was seen in part is seen again.
        """
        item: QListWidgetItem | None = self.currentItem()
        if item is not None and seen > self.seen():
            self.scrollToItem(item)

    def doItemsLayout(self) -> None:
        # The items move when the list is laid out again, as when the panel is widened and more
        # cards fit in a row: the current one stays in view if it was.
        seen = self.seen()
        super().doItemsLayout()
        self.keep_seen(seen)

    def resizeEvent(self, event: QResizeEvent) -> None:
        # a view made lower would leave the current item under its bottom edge
        seen = self.seen(event.oldSize().height()) if event.oldSize().isValid() else 0
        super().resizeEvent(event)
        self.keep_seen(seen)

    def event(self, event: QEvent) -> bool:
        # Del is also the shortcut that removes the selected elements: in this list, it means
        # the item of the list, and nothing when there is none (after a deletion no item is
        # current): a second press must not remove what is selected in the menu instead.
        if (
            event.type() == QEvent.Type.ShortcutOverride
            and isinstance(event, QKeyEvent)
            and event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace)
        ):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        identifier = self.current_id()
        if identifier and event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.deleteRequested.emit(identifier)
        elif identifier and event.key() == Qt.Key.Key_F2:
            self.renameRequested.emit(identifier)
        else:
            super().keyPressEvent(event)


class _MenuDelegate(QStyledItemDelegate):
    """A number, the thumbnail framed (in the accent color when chosen) and the name below."""

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.theme = theme

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        picture = index.data(_PICTURE)
        height = (
            picture.deviceIndependentSize().toSize().height()
            if isinstance(picture, QPixmap)
            else THUMBNAIL_WIDTH * 9 // 16
        )
        return QSize(_NUMBERS + THUMBNAIL_WIDTH + 8, height + option.fontMetrics.lineSpacing() + 14)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        theme = self.theme
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        rect = option.rect
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if hovered and not selected:
            painter.fillRect(rect.adjusted(0, 1, 0, -1), QColor(theme.hover))
        number = QFont(option.font)
        number.setBold(selected)
        painter.setFont(number)
        painter.setPen(QColor(theme.accent if selected else theme.muted))
        painter.drawText(
            QRect(rect.left(), rect.top() + 6, _NUMBERS - 6, option.fontMetrics.height()),
            Qt.AlignmentFlag.AlignRight,
            str(index.row() + 1),
        )
        picture = index.data(_PICTURE)
        size = (
            picture.deviceIndependentSize().toSize()
            if isinstance(picture, QPixmap)
            else QSize(THUMBNAIL_WIDTH, THUMBNAIL_WIDTH * 9 // 16)
        )
        frame = QRect(QPoint(rect.left() + _NUMBERS, rect.top() + 6), size)
        if isinstance(picture, QPixmap):
            painter.drawPixmap(frame, picture)
        pen = QPen(QColor(theme.accent if selected else theme.border), 2 if selected else 1)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(frame.adjusted(-1, -1, 1, 1) if selected else frame)
        painter.setFont(option.font)
        painter.setPen(QColor(theme.text))
        label = QRect(frame.left(), frame.bottom() + 4, size.width(), option.fontMetrics.height())
        text = option.fontMetrics.elidedText(
            str(index.data(Qt.ItemDataRole.DisplayRole)),
            Qt.TextElideMode.ElideRight,
            label.width(),
        )
        painter.drawText(label, Qt.AlignmentFlag.AlignLeft, text)
        painter.restore()


class _TitleDelegate(QStyledItemDelegate):
    """The state of a title, its name, and its details on a second line."""

    _COLORS = {"✓": "#1e8e3e", "↻": "#b06000", "⚠": "#b06000", "✗": "#d93025"}

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.theme = theme

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        return QSize(160, 2 * option.fontMetrics.lineSpacing() + 10)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        theme = self.theme
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        rect = option.rect.adjusted(2, 1, -2, -1)
        metrics = option.fontMetrics
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if selected or hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.selected if selected else theme.hover))
            painter.drawRoundedRect(rect, 4, 4)
        symbol = str(index.data(_SYMBOL))
        painter.setPen(QColor(self._COLORS.get(symbol, theme.muted)))
        painter.drawText(
            QRect(rect.left() + 4, rect.top() + 4, 16, metrics.height()),
            Qt.AlignmentFlag.AlignCenter,
            symbol,
        )
        left = rect.left() + 26
        width = rect.right() - left - 4
        name = QFont(option.font)
        name.setItalic(bool(index.data(_SLOT)))
        painter.setFont(name)
        painter.setPen(QColor(theme.text))
        painter.drawText(
            QRect(left, rect.top() + 4, width, metrics.height()),
            Qt.AlignmentFlag.AlignLeft,
            metrics.elidedText(
                str(index.data(Qt.ItemDataRole.DisplayRole)), Qt.TextElideMode.ElideRight, width
            ),
        )
        painter.setFont(option.font)
        painter.setPen(QColor(theme.muted))
        painter.drawText(
            QRect(left, rect.top() + 4 + metrics.lineSpacing(), width, metrics.height()),
            Qt.AlignmentFlag.AlignLeft,
            metrics.elidedText(str(index.data(_DETAIL)), Qt.TextElideMode.ElideRight, width),
        )
        painter.restore()


class NavigationPane(QFrame):
    """Reflects the project; changes nothing itself: it emits requests, like the project tree."""

    menuActivated = Signal(str)
    addMenuRequested = Signal()
    addTitleRequested = Signal()
    renameRequested = Signal(str, str)  # "menu" | "title", identifier
    deleteRequested = Signal(str, str)
    setMainMenuRequested = Signal(str)
    analyzeRequested = Signal(str)
    reportRequested = Signal(str)
    chooseVideoRequested = Signal(str)
    startRequested = Signal(str, bool)  # title identifier, whether the disc starts with it
    removeSlotsRequested = Signal()
    titleSelected = Signal(str)

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("pane")
        self._theme = theme
        self._doc: ProjectDocument | None = None
        self._changed: set[str] = set()  # menus whose thumbnail is out of date
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(_REFRESH_DELAY)
        self._timer.timeout.connect(self.refresh_thumbnails)

        self.menu_list = _ProjectList()
        self.menu_list.setObjectName("menuList")
        self._menu_delegate = _MenuDelegate(theme, self.menu_list)
        self.menu_list.setItemDelegate(self._menu_delegate)
        self.video_list = _ProjectList()
        self.video_list.setObjectName("videoList")
        self._title_delegate = _TitleDelegate(theme, self.video_list)
        self.video_list.setItemDelegate(self._title_delegate)

        self.menus_label, self.add_menu_button, menus = self._section(
            self.menu_list, tr("Nouveau menu"), "menu_new"
        )
        self.add_menu_button.clicked.connect(self.addMenuRequested)
        self.titles_label, self.add_title_button, titles = self._section(
            self.video_list, tr("Ajouter des vidéos…"), "video_add"
        )
        self.add_title_button.clicked.connect(self.addTitleRequested)
        self.slots_label = QLabel()
        self.slots_label.setObjectName("paneEmpty")
        self.slots_label.setWordWrap(True)
        titles.insertWidget(1, self.slots_label)
        #: How full the disc may get; the window feeds it and answers its choices.
        self.size_gauge = SizeGauge(expanding=True)
        titles.insertWidget(1, self.size_gauge)
        self.empty_titles = QLabel(tr("Glissez des vidéos dans la fenêtre pour les ajouter."))
        self.empty_titles.setObjectName("paneEmpty")
        self.empty_titles.setWordWrap(True)
        titles.addWidget(self.empty_titles)

        #: The elements of the menu shown, front first; the window feeds it (``follow``).
        self.layers_panel = LayersPanel()
        self.layers_label = QLabel(tr("Calques"))
        self.layers_label.setObjectName("paneTitle")
        layers = QVBoxLayout()
        layers.setContentsMargins(0, 0, 0, 0)
        layers.setSpacing(2)
        heading = QHBoxLayout()
        heading.setContentsMargins(4, 0, 0, 0)
        heading.addWidget(self.layers_label, 1)
        layers.addLayout(heading)
        layers.addWidget(self.layers_panel, 1)
        self._color_layers()

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setObjectName("modernSplitter")
        splitter.setChildrenCollapsible(False)
        holders = []
        for section in (menus, titles, layers):
            holder = QWidget()
            holder.setLayout(section)
            splitter.addWidget(holder)
            holders.append(holder)
        #: The section of the layers, which the window shows or hides.
        self.layers_section = holders[2]
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setStretchFactor(2, 3)
        splitter.setSizes([300, 190, 260])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(splitter)
        self.setMinimumWidth(THUMBNAIL_WIDTH + _NUMBERS + 40)

        self.menu_list.itemClicked.connect(self._on_menu_clicked)
        self.menu_list.currentItemChanged.connect(self._on_menu_current)
        self.menu_list.deleteRequested.connect(self._delete_menu)
        self.menu_list.renameRequested.connect(self._rename_menu)
        self.menu_list.customContextMenuRequested.connect(self._show_menu_context)
        self.video_list.currentItemChanged.connect(self._on_title_current)
        self.video_list.itemClicked.connect(self._on_title_clicked)
        self.video_list.itemDoubleClicked.connect(self._on_title_double_clicked)
        self.video_list.deleteRequested.connect(self._delete_title)
        self.video_list.renameRequested.connect(self._rename_title)
        self.video_list.customContextMenuRequested.connect(self._show_title_context)

    def _section(
        self, view: _ProjectList, add_text: str, icon: str
    ) -> tuple[QLabel, QToolButton, QVBoxLayout]:
        """A heading with a button that adds, above the list."""
        label = QLabel()
        label.setObjectName("paneTitle")
        button = QToolButton()
        button.setObjectName("paneButton")
        button.setIcon(themed_icon(icon, self._theme))
        button.setIconSize(QSize(18, 18))
        button.setToolTip(add_text.rstrip("…"))
        button.setAccessibleName(add_text.rstrip("…"))
        heading = QHBoxLayout()
        heading.setContentsMargins(4, 0, 0, 0)
        heading.addWidget(label, 1)
        heading.addWidget(button)
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addLayout(heading)
        layout.addWidget(view, 1)
        return label, button, layout

    def _color_layers(self) -> None:
        """The rows of the layers as those of the lists above: the colors of the theme."""
        theme = self._theme
        self.layers_panel.set_colors(
            LayerColors(QColor(theme.text), QColor(theme.selected), QColor(theme.text))
        )

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self._color_layers()
        self._menu_delegate.theme = theme
        self._title_delegate.theme = theme
        self.add_menu_button.setIcon(themed_icon("menu_new", theme))
        self.add_title_button.setIcon(themed_icon("video_add", theme))
        self.menu_list.viewport().update()
        self.video_list.viewport().update()

    # ------------------------------------------------------------------ project
    def set_document(self, doc: ProjectDocument | None) -> None:
        self._doc = doc
        self._changed.clear()
        if doc is not None:
            # Bound methods of this widget: Qt cuts the connections when it is destroyed.
            doc.menuAdded.connect(self._rebuild_menus)
            doc.menuRemoved.connect(self._rebuild_menus)
            doc.projectChanged.connect(self._rebuild_menus)
            doc.menuChanged.connect(self._on_menu_changed)
            for signal in (doc.elementAdded, doc.elementRemoved, doc.elementChanged):
                signal.connect(self._on_element_changed)
            for signal in (doc.titleAdded, doc.titleRemoved, doc.titleChanged, doc.projectChanged):
                signal.connect(self._rebuild_titles)
        self._rebuild_menus()
        self._rebuild_titles()

    def _picture(self, menu: Menu) -> QPixmap:
        ratio = self.devicePixelRatioF()
        pixmap = QPixmap.fromImage(render_menu_preview(menu, round(THUMBNAIL_WIDTH * ratio)))
        pixmap.setDevicePixelRatio(pixmap.width() / THUMBNAIL_WIDTH)
        return pixmap

    def _describe_menu(self, item: QListWidgetItem, menu: Menu) -> None:
        doc = self._doc
        main = doc.project.main_menu() if doc is not None else None
        is_main = main is not None and main.id == menu.id
        starts = doc is not None and menu_starts_disc(doc.project, menu.id)
        label = f"★ {menu.name}" if is_main else menu.name
        item.setText(label + "  —  " + start_mark() if starts else label)
        count = len(menu.buttons())
        item.setToolTip(
            f"{menu.resolution.value} — "
            + trn("{count} bouton", "{count} boutons", count).format(count=count)
            + (" — " + tr("menu principal") if is_main else "")
            + (" — " + start_mark() if starts else "")
        )

    def _rebuild_menus(self, *_args: object) -> None:
        current = self.menu_list.current_id()
        scrolled = self.menu_list.verticalScrollBar().value()
        seen = self.menu_list.seen()
        blocker = QSignalBlocker(self.menu_list)
        try:
            self.menu_list.clear()
            menus = self._doc.project.menus if self._doc is not None else []
            for menu in menus:
                item = QListWidgetItem()
                item.setData(_ID, menu.id)
                item.setData(_PICTURE, self._picture(menu))
                self._describe_menu(item, menu)
                self.menu_list.addItem(item)
            self.menus_label.setText(tr("Menus ({count})").format(count=len(menus)))
            row = self.menu_list.row_of(current)
            if row >= 0:
                self.menu_list.setCurrentRow(row)
        finally:
            blocker.unblock()
        self.menu_list.scroll_back(scrolled)
        # A menu removed above the current one moves it: one that was in view stays so.
        self.menu_list.keep_seen(seen)
        self._changed.clear()

    def _on_menu_changed(self, menu_id: str) -> None:
        menu = self._doc.project.get_menu(menu_id) if self._doc is not None else None
        row = self.menu_list.row_of(menu_id)
        if menu is not None and row >= 0:
            self._describe_menu(self.menu_list.item(row), menu)
            self._on_element_changed(menu_id)

    def _on_element_changed(self, menu_id: str, *_args: object) -> None:
        self._changed.add(menu_id)
        self._timer.start()

    def refresh_thumbnails(self) -> None:
        """Draws again the thumbnails of the menus that changed."""
        doc = self._doc
        changed, self._changed = self._changed, set()
        for menu_id in changed:
            menu = doc.project.get_menu(menu_id) if doc is not None else None
            row = self.menu_list.row_of(menu_id)
            if menu is not None and row >= 0:
                item = self.menu_list.item(row)
                item.setData(_PICTURE, self._picture(menu))
                self._describe_menu(item, menu)

    def set_current_menu(self, menu_id: str | None) -> None:
        """Marks the menu shown in the editor, without asking to open it again, and scrolls to it
        when it was not the one marked: a list made again keeps what it shows.
        """
        blocker = QSignalBlocker(self.menu_list)
        try:
            row = self.menu_list.row_of(menu_id) if menu_id else -1
            comes = menu_id != self.menu_list.current_id()
            self.menu_list.setCurrentRow(row)
            if row < 0:
                self.menu_list.clearSelection()
            elif comes:
                self.menu_list.scrollToItem(self.menu_list.item(row))
        finally:
            blocker.unblock()

    def _rebuild_titles(self, *_args: object) -> None:
        current = self.video_list.current_id()
        scrolled = self.video_list.verticalScrollBar().value()
        blocker = QSignalBlocker(self.video_list)
        try:
            self.video_list.clear()
            project = self._doc.project if self._doc is not None else None
            titles = project.titles if project is not None else []
            for title in titles:
                assert project is not None
                disc = project.disc
                symbol, status = title_status(title, disc.frame_rate, disc.video_format)
                starts = starts_disc(project, title.id)
                item = QListWidgetItem(title.name)
                item.setData(_ID, title.id)
                item.setData(_SYMBOL, symbol)
                item.setData(_DETAIL, _title_detail(title, status, starts=starts))
                item.setData(_SLOT, is_slot(title))
                report = describe_title(
                    title, disc.frame_rate, disc.video_format, disc.normalize_loudness
                )
                heading = f"{title.name} — {status}" + (" — " + start_mark() if starts else "")
                item.setToolTip(plain_tooltip(heading, *report))
                self.video_list.addItem(item)
            self.titles_label.setText(tr("Titres ({count})").format(count=len(titles)))
            free = len(empty_slots(project)) if project is not None else 0
            self.slots_label.setText(
                trn("{count} emplacement libre", "{count} emplacements libres", free).format(
                    count=free
                )
            )
            self.slots_label.setVisible(free > 0)
            self.empty_titles.setVisible(not titles)
            row = self.video_list.row_of(current)
            if row >= 0:
                self.video_list.setCurrentRow(row)
        finally:
            blocker.unblock()
        self.video_list.scroll_back(scrolled)

    def select_title(self, title_id: str) -> None:
        """Makes the title current in the pane (and emits ``titleSelected``)."""
        row = self.video_list.row_of(title_id)
        if row >= 0:
            self.video_list.setCurrentRow(row)

    # ----------------------------------------------------------------- requests
    def _on_menu_clicked(self, item: QListWidgetItem) -> None:
        self.menuActivated.emit(_item_id(item))

    def _on_menu_current(self, current: QListWidgetItem | None, _previous: object) -> None:
        identifier = _item_id(current)
        if identifier:
            self.menuActivated.emit(identifier)

    def _delete_menu(self, menu_id: str) -> None:
        self.deleteRequested.emit("menu", menu_id)

    def _rename_menu(self, menu_id: str) -> None:
        self.renameRequested.emit("menu", menu_id)

    def _on_title_current(self, current: QListWidgetItem | None, _previous: object) -> None:
        identifier = _item_id(current)
        if identifier:
            self.titleSelected.emit(identifier)

    def _on_title_clicked(self, item: QListWidgetItem) -> None:
        self.titleSelected.emit(_item_id(item))  # shown again even if it was already current

    def _on_title_double_clicked(self, item: QListWidgetItem) -> None:
        if item.data(_SLOT):
            self.chooseVideoRequested.emit(_item_id(item))

    def _delete_title(self, title_id: str) -> None:
        self.deleteRequested.emit("title", title_id)

    def _rename_title(self, title_id: str) -> None:
        self.renameRequested.emit("title", title_id)

    def context_menu(self, view: QListWidget, position: QPoint) -> QMenu:
        """The menu of a right click at ``position`` in one of the two lists."""
        identifier = _item_id(view.itemAt(position))
        if view is self.menu_list:
            kind = "menu" if identifier else "menus"
        else:
            kind = "title" if identifier else "titles"
        menu = QMenu(self)
        fill_context_menu(menu, self, self._doc, kind, identifier)
        return menu

    def _show_context(self, view: QListWidget, position: QPoint) -> None:
        menu = self.context_menu(view, position)
        menu.exec(view.viewport().mapToGlobal(position))
        menu.deleteLater()

    def _show_menu_context(self, position: QPoint) -> None:
        self._show_context(self.menu_list, position)

    def _show_title_context(self, position: QPoint) -> None:
        self._show_context(self.video_list, position)
