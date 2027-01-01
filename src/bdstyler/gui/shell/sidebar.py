"""The panel on the left, as in the concept drawing: the menus as numbered thumbnails, the
titles and their videos, then the layers of the menu shown, its background last.

A click shows a menu in the editor or a title in the inspector; a right click offers the
commands of the item, and the panel emits the same requests. Del removes the chosen item, F2
renames it and, in the list of the menus, Ctrl+D duplicates the menu and Ctrl with an arrow
moves it in the list, as a drag of its card does. The title that starts the disc says so, and
so does a menu other than the main one when the disc starts on it. The thumbnails are drawn
again shortly after their menu changes. The layers are the one part of the panel that changes
the project itself, through the undo stack; a filter shows only those whose kind or name
contain a text.
"""

from __future__ import annotations

import contextlib
from collections.abc import Sequence

from PySide6.QtCore import (
    QEvent,
    QMimeData,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSignalBlocker,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFocusEvent,
    QFont,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QPolygonF,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QApplication,
    QHBoxLayout,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSizePolicy,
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
from bdstyler.models import Background, BackgroundKind, ElementKind, Menu, Title

from ..descriptions import start_mark
from ..design import icons
from ..design.tokens import Metrics, current
from ..design.widgets import icon_button, label, paint_focus_frame
from ..document import ProjectDocument
from ..layer_delegate import CELL, KIND_ROOM, LOCK, LayerColors
from ..layer_glyphs import paint_kind, paint_lock
from ..layer_rows import Toggle
from ..layers_panel import LayersPanel
from ..menu_raster import render_menu_preview
from ..qt_utils import literal_tooltip, plain_tooltip, to_qcolor
from ..thumbnail_loader import ThumbnailLoader
from ..thumbnail_painting import frame_image
from .project_menu import fill_context_menu
from .title_bar import ActionButton

__all__ = ["Sidebar"]

_ID = Qt.ItemDataRole.UserRole
_PICTURE = Qt.ItemDataRole.UserRole + 1
_DETAIL = Qt.ItemDataRole.UserRole + 2
_SYMBOL = Qt.ItemDataRole.UserRole + 3
_SLOT = Qt.ItemDataRole.UserRole + 4
#: Whether the menu of a card is the main menu (the one the disc opens on).
_MAIN = Qt.ItemDataRole.UserRole + 6
#: Whether the disc starts on the menu of a card, which is not the main menu, or with a title.
_STARTS = Qt.ItemDataRole.UserRole + 7
#: Id of the card that adds a menu, after the thumbnails.
NEW_MENU = "+"
#: The format in which a drag of a card carries the identifier of its menu.
_MENU_MIME = "application/x-bdstyler-menu"
#: How many places Ctrl with an arrow takes a menu later in the list (earlier if negative).
_STEPS: dict[int, int] = {
    Qt.Key.Key_Up: -1,
    Qt.Key.Key_Left: -1,
    Qt.Key.Key_Down: 1,
    Qt.Key.Key_Right: 1,
}
#: Delay (ms) before the thumbnails of changed menus are drawn again.
_REFRESH_DELAY = 120
#: Margin of a card of a thumbnail around its picture.
_CARD = 4


def _thumbnail_width(metrics: Metrics, panel: int) -> int:
    """The width of the thumbnails of the menus in a panel ``panel`` pixels wide: two cards fit
    side by side, margins of the section and room of a scroll bar included.
    """
    return max(40, min(metrics.thumbnail_width, (panel - 48) // 2))


def _item_id(item: QListWidgetItem | None) -> str:
    """The identifier of what the item shows ("" without an item)."""
    data = item.data(_ID) if item is not None else None
    return data if isinstance(data, str) else ""


def _clock(milliseconds: int) -> str:
    """ "1:42:07" for the duration of a title."""
    seconds = round(milliseconds / 1000)
    return f"{seconds // 3600}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"


def _title_detail(title: Title, symbol: str, status: str, *, starts: bool = False) -> str:
    """What follows the name of a title: whether the disc starts with it, whether it has a pop-up
    menu, whether it is a slideshow, its duration, its chapters, or what it needs. A video that is
    to convert, that is copied whatever the checks of a copy say (a forced copy) or that is
    unusable (no video, or a forced copy that the disc cannot take) says so before its duration:
    the mark before the name is a shape, and the words are what a person who does not see it is
    told. A narrow row cuts the end: what nothing else on the row shows comes first.
    """
    marks = [*([start_mark()] if starts else []), *_popup_mark(title), *_slideshow_mark(title)]
    if is_slot(title):
        return " · ".join([*marks, tr("(à choisir)")])
    facts: list[str] = []
    if symbol in ("↻", "⚠", "✗"):
        facts.append(status)
    if title.duration_ms:
        facts.append(_clock(title.duration_ms))
    chapters = len(title.chapters)
    if not starts and not facts and not chapters:
        facts.append(status)
    if chapters:
        facts.append(trn("{count} chapitre", "{count} chapitres", chapters).format(count=chapters))
    return " · ".join([*marks, *facts])


def _popup_mark(title: Title) -> list[str]:
    """What the row of a title says of its pop-up menu: nothing if it has none."""
    return [tr("menu pop-up")] if title.popup is not None else []


def _slideshow_mark(title: Title) -> list[str]:
    """What the row of a title says of its slideshow: nothing if it plays a video."""
    return [tr("diaporama")] if title.slideshow is not None else []


class _ProjectList(QListWidget):
    """A list of the panel: Del and F2 act on its current item."""

    deleteRequested = Signal(str)
    renameRequested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        item = self.currentItem()  # one scrolled out of view marks nothing
        if self.hasFocus() and (
            item is None or not self.visualItemRect(item).intersects(self.viewport().rect())
        ):
            paint_focus_frame(self.viewport())

    def currentChanged(
        self,
        chosen: QModelIndex | QPersistentModelIndex,
        before: QModelIndex | QPersistentModelIndex,
        /,
    ) -> None:
        super().currentChanged(chosen, before)
        self.viewport().update()  # all of it: the frame comes or goes

    def current_id(self) -> str:
        identifier = _item_id(self.currentItem())
        return "" if identifier == NEW_MENU else identifier

    def row_of(self, identifier: str) -> int:
        for row in range(self.count()):
            if _item_id(self.item(row)) == identifier:
                return row
        return -1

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
        elif _item_id(self.currentItem()) == NEW_MENU and event.key() in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Space,
        ):
            self.itemClicked.emit(self.currentItem())
        else:
            super().keyPressEvent(event)


class _MenuList(_ProjectList):
    """The list of the menus of the disc: Ctrl+D also duplicates its current one, Ctrl with an
    arrow takes it earlier or later, and a card dragged to another place takes its menu there.
    None is current while the editor shows the pop-up menu of a title, which has no thumbnail.
    """

    duplicateRequested = Signal(str)
    #: A menu asked to go that many places later in the list (earlier if negative).
    moveRequested = Signal(str, int)
    #: A menu was dragged to a place of the list: its index once there.
    movedTo = Signal(str, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        #: While a menu is dragged over the list, where the bar shows that it would go: the row of
        #: a card, and whether the bar is after that card rather than before it; None without a
        #: drop that would move the menu.
        self._bar: tuple[int, bool] | None = None
        #: The menu dropped and its new index, until the drag is over.
        self._dropped: tuple[str, int] | None = None
        #: Where the left button went down on the screen, None without it.
        self._pressed: QPointF | None = None

    @staticmethod
    def _duplicates(event: QKeyEvent) -> bool:
        """Whether ``event`` is Ctrl+D (⌘D on a Mac), the key of "Dupliquer"."""
        return (
            event.key() == Qt.Key.Key_D and event.modifiers() == Qt.KeyboardModifier.ControlModifier
        )

    @staticmethod
    def _step(event: QKeyEvent) -> int:
        """The places that ``event`` moves the current menu: Ctrl (⌘ on a Mac) with an arrow,
        0 for any other key.
        """
        # macOS says that its arrows are those of the numeric keypad
        modifiers = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        if modifiers != Qt.KeyboardModifier.ControlModifier:
            return 0
        return _STEPS.get(event.key(), 0)

    def event(self, event: QEvent) -> bool:
        # Ctrl+D is also the shortcut that duplicates the selected elements: in this list, it
        # means the menu of the list, and nothing on the card of a new menu or when no menu is
        # current. It must not duplicate elements of the menu instead. Ctrl with an arrow is
        # the list's too.
        if (
            event.type() == QEvent.Type.ShortcutOverride
            and isinstance(event, QKeyEvent)
            and (self._duplicates(event) or self._step(event))
        ):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if step := self._step(event):
            # not on to the list, which would only move its focus rectangle or scroll
            if identifier := self.current_id():
                self.moveRequested.emit(identifier, step)
            event.accept()
        elif not self._duplicates(event):
            super().keyPressEvent(event)
        elif identifier := self.current_id():
            self.duplicateRequested.emit(identifier)

    def focusInEvent(self, event: QFocusEvent) -> None:
        """The keyboard comes to the list. Qt then makes its first item current if it has none,
        and the menu that becomes current is shown: the Tab key alone would replace the pop-up
        menu. Nothing is chosen yet, and a frame says where the keyboard is.
        """
        if self.currentItem() is not None:
            super().focusInEvent(event)
            return
        blocker = QSignalBlocker(self)
        try:
            super().focusInEvent(event)
            self.setCurrentRow(-1)
        finally:
            blocker.unblock()

    # ------------------------------------------------------------------- drag and drop
    # Static cards: Qt moves none itself. The default dragEnterEvent refuses files, so that a
    # video dropped on the list still reaches the window.
    def mousePressEvent(self, event: QMouseEvent) -> None:
        left = event.button() == Qt.MouseButton.LeftButton
        self._pressed = event.globalPosition() if left else None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        # A press on a card seen in part scrolls the list to it, and Qt counts that scroll as a
        # move of the pointer: a click moved by a pixel started to drag the card. Only the pointer
        # moved far enough on the screen is passed on while the button is held.
        if (
            self._pressed is not None
            and event.buttons() & Qt.MouseButton.LeftButton
            and (event.globalPosition() - self._pressed).manhattanLength()
            < QApplication.startDragDistance()
        ):
            return
        super().mouseMoveEvent(event)

    def mimeTypes(self) -> list[str]:
        # The format of the list alone: with that of the rows of Qt's item views too, a card
        # dragged onto the list of layers of another BDStyler would reorder its selected layers
        return [_MENU_MIME]

    def mimeData(self, items: Sequence[QListWidgetItem]) -> QMimeData:
        data = super().mimeData(items)  # Qt writes what the card holds in that format: replaced
        data.setData(_MENU_MIME, _item_id(next(iter(items), None)).encode())
        return data

    def _dragged(self, event: QDragMoveEvent | QDropEvent) -> str:
        """The menu of this list that the drag brings, "" for anything else: files, rows of
        another view or cards of another BDStyler.
        """
        if event.source() not in (None, self):  # None: another program, or a synthetic event
            return ""
        identifier = bytes(event.mimeData().data(_MENU_MIME).data()).decode()
        return identifier if self.row_of(identifier) >= 0 else ""

    def _gap_for(self, identifier: str, position: QPoint) -> int | None:
        """The card before which the menu ``identifier`` dropped at ``position`` (of the
        viewport) goes: the card under the pointer from its left half, the next one from its
        right half; after all the menus on the card of a new one and below the cards. None where
        the menu would not move.
        """
        menus = self.count() - 1  # the last card adds a menu
        gap = menus
        for row in range(menus):
            card = self.visualItemRect(self.item(row))
            if position.y() < card.top() or (
                position.y() <= card.bottom() and position.x() < card.center().x()
            ):
                gap = row
                break
        place = self.row_of(identifier)
        return None if gap in (place, place + 1) else gap

    def _bar_for(self, gap: int | None, position: QPoint) -> tuple[int, bool] | None:
        """Where the bar shows that the menu goes before the card ``gap`` (:meth:`_gap_for`) while
        the pointer is at ``position``: before that card, but after the one before it when the
        pointer is above that card, at the end of a row say, for the next row may not even be on
        screen (unless the one before is scrolled out of the list); after the last menu when the
        menu goes after them all.
        """
        if gap is None:
            return None
        if gap == self.count() - 1:
            return gap - 1, True
        if gap and position.y() < self.visualItemRect(self.item(gap)).top():
            previous = self.visualItemRect(self.item(gap - 1))
            if previous.center().y() > 0:  # half of it at least, not scrolled out of the list
                return gap - 1, True
        return gap, False

    def _show_bar(self, bar: tuple[int, bool] | None) -> None:
        if bar != self._bar:
            self._bar = bar
            self.viewport().update()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        super().dragMoveEvent(event)  # the scrolling at the edges
        identifier = self._dragged(event)
        if not identifier:
            self._show_bar(None)
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.MoveAction)
        event.accept()
        position = event.position().toPoint()
        self._show_bar(self._bar_for(self._gap_for(identifier, position), position))

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._show_bar(None)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        # Qt must not move the cards, nor remove them where they were dragged from: the
        # document is changed, and the cards are made again. That is done once the drag is over.
        identifier = self._dragged(event)
        gap = self._gap_for(identifier, event.position().toPoint()) if identifier else None
        self._show_bar(None)
        self.stopAutoScroll()  # what Qt does at the end of a drop
        self.setState(QAbstractItemView.State.NoState)
        if not identifier:
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.IgnoreAction)
        event.accept()
        if gap is not None:
            # once it is out of the list, the menus after it are one card earlier
            self._dropped = identifier, gap - 1 if gap > self.row_of(identifier) else gap
            QTimer.singleShot(0, self, self._apply_drop)

    def _apply_drop(self) -> None:
        dropped, self._dropped = self._dropped, None
        if dropped is not None and self.row_of(dropped[0]) >= 0:
            self.movedTo.emit(*dropped)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        bar = self._bar
        if bar is not None and bar[0] >= self.count() - 1:  # its card gone since
            bar = None
        if bar is None:
            return
        row, after = bar  # a bar where the menu dragged would go, beside a card
        card = self.visualItemRect(self.item(row))
        left = card.right() if after else card.left() - 2
        painter = QPainter(self.viewport())
        painter.fillRect(QRect(left, card.top(), 3, card.height()), QColor(current().accent))


def _ring_of_focus(
    painter: QPainter, option: QStyleOptionViewItem, rect: QRectF, radius: float
) -> None:
    """The line around the current card or row of a list while the keyboard is on the list."""
    if option.state & QStyle.StateFlag.State_HasFocus:
        painter.setPen(QPen(QColor(current().accent), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)


class _MenuDelegate(QStyledItemDelegate):
    """A card: the thumbnail framed (in the main color when chosen), its number on it, and the
    name below; the last card adds a menu.
    """

    def __init__(self, width: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.width = width

    def _height(self, index: QModelIndex | QPersistentModelIndex) -> int:
        picture = index.data(_PICTURE)
        if isinstance(picture, QPixmap):
            return picture.deviceIndependentSize().toSize().height()
        return self.width * 9 // 16

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        height = self._height(index) + 2 * _CARD + option.fontMetrics.lineSpacing() + 6
        return QSize(self.width + 2 * _CARD, height)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        colors = current()
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        rect = option.rect
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        picture = index.data(_PICTURE)
        size = (
            picture.deviceIndependentSize().toSize()
            if isinstance(picture, QPixmap)
            else QSize(self.width, self.width * 9 // 16)
        )
        frame = QRectF(rect.left() + _CARD, rect.top() + _CARD, size.width(), size.height())
        if str(index.data(_ID)) == NEW_MENU:
            pen = QPen(QColor(colors.accent if hovered else colors.field_border), 1)
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(QColor(colors.hover if hovered else colors.card))
            painter.drawRoundedRect(frame, 7, 7)
            plus = icons.pixmap("plus", colors.muted, 18, painter.device().devicePixelRatioF())
            center = frame.center()
            painter.drawPixmap(int(center.x()) - 9, int(center.y()) - 18, plus)
            painter.setPen(QColor(colors.muted))
            painter.drawText(
                QRectF(frame.left(), center.y() + 4, frame.width(), 20),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                option.fontMetrics.elidedText(
                    str(index.data(Qt.ItemDataRole.DisplayRole)),
                    Qt.TextElideMode.ElideRight,
                    int(frame.width()) - 8,
                ),
            )
            _ring_of_focus(painter, option, QRectF(rect), 8)
            painter.restore()
            return
        if isinstance(picture, QPixmap):
            painter.drawPixmap(frame.toRect(), picture)
        if selected:
            painter.setPen(QPen(QColor(colors.accent), 2))
        else:
            painter.setPen(QPen(QColor(colors.scrollbar if hovered else colors.border), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(frame.adjusted(-1, -1, 1, 1), 6, 6)
        badge = QRectF(frame.left() + 4, frame.top() + 4, 17, 17)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors.header))
        painter.drawEllipse(badge)
        if index.data(_MAIN) or index.data(_STARTS):
            # The main menu: a star in the main color, on the other corner. A menu that the disc
            # starts on instead: the mark of "play" in its place.
            mark = QRectF(frame.right() - 21, frame.top() + 4, 17, 17)
            painter.setBrush(QColor(colors.accent_strong))
            painter.drawEllipse(mark)
            sign = icons.pixmap(
                "star" if index.data(_MAIN) else "play",
                colors.accent_text,
                11,
                painter.device().devicePixelRatioF(),
            )
            painter.drawPixmap(QPointF(mark.left() + 3, mark.top() + 3), sign)
        number = QFont(option.font)
        number.setPixelSize(10)
        number.setBold(True)
        painter.setFont(number)
        painter.setPen(QColor(colors.text))
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, str(index.row() + 1))
        painter.setFont(option.font)
        painter.setPen(QColor(colors.text if selected else colors.muted))
        # The name may take the margins of the card too, "Menu principal" is long for 98 pixels.
        label_rect = QRect(
            rect.left() + 2,
            int(frame.bottom()) + 5,
            rect.width() - 4,
            option.fontMetrics.height(),
        )
        text = option.fontMetrics.elidedText(
            str(index.data(Qt.ItemDataRole.DisplayRole)),
            Qt.TextElideMode.ElideRight,
            label_rect.width(),
        )
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignHCenter, text)
        _ring_of_focus(painter, option, QRectF(rect), 8)
        painter.restore()


def _state_mark(symbol: str, center: QPointF) -> QPainterPath:
    """The mark before a title, a shape for each state of its analysis (``symbol`` of
    ``title_status``), which the color alone would not tell to everybody: a diamond (to
    convert), a square (a forced copy, in the color of the diamond), a triangle (unusable), a
    dash (not analyzed), else a disc (ready, or a slot).
    """
    x, y = center.x(), center.y()
    path = QPainterPath()
    if symbol == "↻":
        corners = [(x, y - 4), (x + 4, y), (x, y + 4), (x - 4, y)]
    elif symbol == "⚠":
        path.addRect(QRectF(x - 3, y - 3, 6, 6))
        return path
    elif symbol == "✗":
        corners = [(x, y - 4.5), (x + 4.5, y + 3.5), (x - 4.5, y + 3.5)]
    elif symbol == "?":
        path.addRect(QRectF(x - 3.5, y - 1.5, 7, 3))
        return path
    else:
        path.addEllipse(center, 3, 3)
        return path
    path.addPolygon(QPolygonF([QPointF(*corner) for corner in corners]))
    path.closeSubpath()
    return path


def _without_signs(parts: list[str]) -> list[str]:
    """The details of a title less what a sign of its row says: the start of the disc and the
    pop-up menu (signs at its end), and the conversion and the forced copy (shapes of its mark).
    """
    shown = {start_mark(), tr("menu pop-up"), tr("à convertir"), tr("copie forcée")}
    return [part for part in parts if part not in shown]


class _TitleDelegate(QStyledItemDelegate):
    """One line: the state of the title, its name, its details, and the signs of a pop-up menu
    and of the start of the disc.
    """

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        return QSize(160, max(28, option.fontMetrics.height() + 12))

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        colors = current()
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        rect = QRectF(option.rect).adjusted(0, 1, 0, -1)
        metrics = option.fontMetrics
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if selected or hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colors.accent_soft if selected else colors.hover))
            painter.drawRoundedRect(rect, 6, 6)
        slot = bool(index.data(_SLOT))
        ratio = painter.device().devicePixelRatioF()
        symbol = str(index.data(_SYMBOL))
        dot = {
            "✓": colors.success,
            "↻": colors.warning,
            "⚠": colors.warning,
            "✗": colors.danger,
        }.get(symbol)
        if slot:
            dot = colors.warning if index.data(Qt.ItemDataRole.UserRole + 5) else colors.faint
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(dot or colors.faint))
        painter.drawPath(
            _state_mark("" if slot else symbol, QPointF(rect.left() + 12, rect.center().y()))
        )
        left = int(rect.left()) + 22
        width = int(rect.right()) - left - 6
        parts = str(index.data(_DETAIL)).split(" · ")
        if index.data(_STARTS):
            # The title that the disc starts with carries the mark of "play" at the end of its
            # row, as the card of a menu does, whatever room its name leaves: the words that say
            # it are part of the details, which a long name leaves no room for.
            width -= 23
            mark = QRectF(left + width + 4, rect.center().y() - 8.5, 17, 17)
            painter.setBrush(QColor(colors.accent_strong))
            painter.drawEllipse(mark)
            sign = icons.pixmap("play", colors.accent_text, 11, ratio)
            painter.drawPixmap(QPointF(mark.left() + 3, mark.top() + 3), sign)
        if tr("menu pop-up") in parts:
            width -= 19
            sign = icons.pixmap("menu", colors.muted, 15, ratio)
            painter.drawPixmap(QPointF(left + width + 4, rect.center().y() - 7.5), sign)
        name = str(index.data(Qt.ItemDataRole.DisplayRole))
        painter.setPen(QColor(colors.text if selected else colors.text_soft))
        shown = metrics.elidedText(name, Qt.TextElideMode.ElideRight, width)
        baseline = QRect(left, int(rect.top()), width, int(rect.height()))
        painter.drawText(
            baseline, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, shown
        )
        used = metrics.horizontalAdvance(shown) + 10
        if width - used > 30:
            # A row too narrow for all of its details leaves out what a sign of it says, so as
            # to show what only words say.
            if metrics.horizontalAdvance(" · ".join(parts)) > width - used:
                parts = _without_signs(parts)
            # Words that are read (the duration, the state): not in the faint of the marks.
            painter.setPen(QColor(colors.muted if selected or hovered else colors.subtle))
            painter.drawText(
                baseline.adjusted(used, 0, 0, 0),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                metrics.elidedText(" · ".join(parts), Qt.TextElideMode.ElideRight, width - used),
            )
        _ring_of_focus(painter, option, rect, 6)
        painter.restore()


class _FilterEdit(QLineEdit):
    """The text that the layers shown contain; Escape closes the filter."""

    dismissed = Signal()

    def event(self, event: QEvent) -> bool:
        # Escape may be the shortcut of a command of the window: here it closes the filter.
        if (
            event.type() == QEvent.Type.ShortcutOverride
            and isinstance(event, QKeyEvent)
            and event.key() == Qt.Key.Key_Escape
        ):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.dismissed.emit()
        else:
            super().keyPressEvent(event)


class _BackgroundRow(QAbstractButton):
    """The background of the menu under its layers, in their columns: it stays behind every
    element and can neither be moved nor renamed. A click shows its settings.
    """

    def __init__(self, panel: LayersPanel) -> None:
        super().__init__()
        self.setObjectName("backgroundRow")
        self._panel = panel
        self._kind = BackgroundKind.COLOR
        self._color = QColor()
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip(tr("Le fond reste derrière tous les éléments : cliquez pour le régler."))

    def show_background(self, background: Background) -> None:
        names = {
            BackgroundKind.COLOR: tr("Couleur unie"),
            BackgroundKind.IMAGE: tr("Image fixe"),
            BackgroundKind.VIDEO: tr("Vidéo en boucle"),
        }
        self._kind = background.kind
        self._color = to_qcolor(background.color)
        self.setText(tr("Fond : {type}").format(type=names[background.kind]))
        self.setAccessibleName(self.text())
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(80, max(30, self.fontMetrics().height() + 14))

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        colors = current()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        hovered = self.underMouse() and self.isEnabled()
        if hovered or self.hasFocus():
            pen = QPen(QColor(colors.accent), 1) if self.hasFocus() else Qt.PenStyle.NoPen
            painter.setPen(pen)
            painter.setBrush(QColor(colors.hover) if hovered else Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 1.5, -0.5, -1.5), 6, 6)
        glyph = QColor(colors.muted if self.isEnabled() else colors.disabled)
        left = self._panel.indentation()  # where the kinds of the rows above are
        centre = QPointF(left + KIND_ROOM / 2, self.height() / 2)
        if self._kind is BackgroundKind.IMAGE:
            paint_kind(painter, ElementKind.IMAGE, centre, glyph)
        else:
            frame = QRectF(centre.x() - 6.5, centre.y() - 6, 13, 12)
            painter.setPen(QPen(glyph, 1.3))
            solid = self._kind is BackgroundKind.COLOR
            painter.setBrush(self._color if solid else Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(frame, 2.5, 2.5)
            if not solid:  # a looping video: a play mark
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(glyph)
                painter.drawPolygon(
                    [centre + QPointF(-2, -3), centre + QPointF(3.5, 0), centre + QPointF(-2, 3)]
                )
        # The lock of the column of the locks: the background never moves.
        lock = self._panel.columnViewportPosition(LOCK) + CELL / 2
        faint = QColor(colors.faint if self.isEnabled() else colors.disabled)
        paint_lock(painter, Toggle.ON, QPointF(lock, centre.y()), faint)
        room = QRectF(left + KIND_ROOM, 0, lock - CELL / 2 - left - KIND_ROOM - 4, self.height())
        painter.setPen(QColor(colors.text_soft if self.isEnabled() else colors.disabled))
        painter.drawText(
            room,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            painter.fontMetrics().elidedText(
                self.text(), Qt.TextElideMode.ElideRight, int(room.width())
            ),
        )
        painter.end()


class _Heading(QWidget):
    """The title of a part of the panel, with its buttons at the right."""

    def __init__(self) -> None:
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 4, 2, 0)
        row.setSpacing(2)
        self.label = label("", "caption")
        row.addWidget(self.label, 1)
        self.tools = row

    def add_button(self, button: QToolButton) -> None:
        self.tools.addWidget(button)


class Sidebar(QWidget):
    """Reflects the project; changes nothing itself: it emits requests."""

    menuActivated = Signal(str)
    addMenuRequested = Signal()
    addTitleRequested = Signal()
    addSlideshowRequested = Signal()
    renameRequested = Signal(str, str)  # "menu" | "title", identifier
    duplicateRequested = Signal(str)  # menu identifier
    moveRequested = Signal(str, int)  # menu identifier, places later in the list of menus
    movedTo = Signal(str, int)  # menu identifier, its index in the list once moved
    deleteRequested = Signal(str, str)
    setMainMenuRequested = Signal(str)
    analyzeRequested = Signal(str)
    reportRequested = Signal(str)
    chooseVideoRequested = Signal(str)
    choosePhotosRequested = Signal(str)  # title without a video, to be filled with photos
    startRequested = Signal(str, bool)  # title identifier, whether the disc starts with it
    popupRequested = Signal(str)  # title whose pop-up menu to open, made first if it has none
    popupRemovalRequested = Signal(str)  # title whose pop-up menu to take away
    #: The chapter menu of this title is to be generated, or updated if it has pages.
    chapterMenuRequested = Signal(str)
    removeSlotsRequested = Signal()
    addSlotRequested = Signal()
    nameVideosRequested = Signal()
    titleSelected = Signal(str)
    #: The settings of the background of the menu shown were asked for.
    backgroundRequested = Signal()
    #: A right click on the layers, at this place of the screen: the window has the commands.
    layersMenuRequested = Signal(QPoint)

    def __init__(self, metrics: Metrics, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._doc: ProjectDocument | None = None
        self._changed: set[str] = set()  # menus whose thumbnail is out of date
        self._editor_menu = ""  # the menu of the editor that the list last scrolled to
        #: The picture of each menu in its card, with what it was drawn from: a list made again
        #: draws only the menus that are not as they were (``_picture``).
        self._pictures: dict[str, tuple[tuple[object, ...], QPixmap]] = {}
        #: Where the pictures of the videos that buttons show come from, if the window has one.
        self._thumbnails: ThumbnailLoader | None = None
        self._metrics = metrics
        self._thumbnail = _thumbnail_width(metrics, metrics.sidebar_width)
        #: The height that the section of the menus was last given for its cards.
        self._menus_height = 0
        #: The buttons of the commands on the layers (``add_layer_tools``).
        self.layer_tools: list[ActionButton] = []
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(_REFRESH_DELAY)
        self._timer.timeout.connect(self.refresh_thumbnails)

        # -- the menus ---------------------------------------------------------
        self.menu_list = _MenuList()
        self.menu_list.setObjectName("menuList")
        self.menu_list.setAccessibleName(tr("Menus"))
        self.menu_list.setViewMode(QListView.ViewMode.IconMode)
        self.menu_list.setFlow(QListView.Flow.LeftToRight)
        self.menu_list.setWrapping(True)
        self.menu_list.setResizeMode(QListView.ResizeMode.Adjust)
        self.menu_list.setMovement(QListView.Movement.Static)
        self.menu_list.setSpacing(2)
        # A card dragged to another place moves its menu (after setMovement, which turns drag
        # and drop off).
        self.menu_list.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.menu_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.menu_list.setDropIndicatorShown(False)  # the list draws its own, between cards
        self.menu_list.viewport().setAcceptDrops(True)  # an icon view refuses drops otherwise
        self._menu_delegate = _MenuDelegate(self._thumbnail, self.menu_list)
        self.menu_list.setItemDelegate(self._menu_delegate)
        menus_heading = _Heading()
        self.menus_label = menus_heading.label
        self.add_menu_button = icon_button("plus", tr("Nouveau menu"), size=15)
        self.add_menu_button.clicked.connect(self.addMenuRequested)
        menus_heading.add_button(self.add_menu_button)

        # -- the titles --------------------------------------------------------
        self.video_list = _ProjectList()
        self.video_list.setObjectName("videoList")
        self.video_list.setAccessibleName(tr("Vidéos"))
        self.video_list.setItemDelegate(_TitleDelegate(self.video_list))
        self.video_list.setUniformItemSizes(True)
        titles_heading = _Heading()
        self.titles_label = titles_heading.label
        self.titles_label.setWordWrap(True)  # the count, under it, in the narrowest window
        self.name_videos_button = icon_button(
            "name_list", tr("Nommer les vidéos d'après une liste…"), size=15
        )
        self.name_videos_button.clicked.connect(self.nameVideosRequested)
        titles_heading.add_button(self.name_videos_button)
        self.remove_slots_button = icon_button(
            "slots_remove", tr("Retirer les emplacements vides"), size=15
        )
        self.remove_slots_button.clicked.connect(self.removeSlotsRequested)
        titles_heading.add_button(self.remove_slots_button)
        self.add_slot_button = icon_button("slot", tr("Ajouter un emplacement vide"), size=16)
        self.add_slot_button.clicked.connect(self.addSlotRequested)
        titles_heading.add_button(self.add_slot_button)
        self.add_title_button = icon_button("video_add", tr("Ajouter des vidéos…"), size=16)
        self.add_title_button.clicked.connect(self.addTitleRequested)
        titles_heading.add_button(self.add_title_button)
        # a right click on the heading has the commands of the titles, as under the videos
        self._titles_heading = titles_heading
        titles_heading.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        titles_heading.customContextMenuRequested.connect(self._show_titles_context)
        self.slots_label = label("", "subtle")
        self.slots_label.setContentsMargins(6, 0, 0, 0)
        self.empty_titles = label(
            tr("Glissez des vidéos dans la fenêtre pour les ajouter."), "subtle"
        )
        self.empty_titles.setWordWrap(True)
        self.empty_titles.setContentsMargins(6, 0, 6, 0)
        self.empty_titles_button = QPushButton(tr("Ajouter des vidéos…"))
        self.empty_titles_button.clicked.connect(self.addTitleRequested)
        # Shown only without titles: visible now, it would widen their section for good, at the
        # expense of the layers, as the splitter keeps the first sizes it computes.
        self.empty_titles_button.hide()

        # -- the layers --------------------------------------------------------
        #: The elements of the menu shown, front first; the window feeds it (``follow``).
        self.layers_panel = LayersPanel()
        layers_heading = _Heading()
        self._layers_heading = layers_heading
        self.layers_label = layers_heading.label
        self.layers_label.setText(tr("CALQUES"))
        self.filter_button = icon_button("filter", tr("Filtrer les calques"), size=15)
        self.filter_button.setCheckable(True)
        self.filter_button.toggled.connect(self._show_filter)
        layers_heading.add_button(self.filter_button)
        self.filter_edit = _FilterEdit()
        self.filter_edit.setPlaceholderText(tr("Nom ou genre du calque"))
        self.filter_edit.setAccessibleName(tr("Filtrer les calques"))
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self.layers_panel.set_filter)
        self.filter_edit.dismissed.connect(self._close_filter)
        self.filter_edit.hide()
        #: The background of the menu, under its layers.
        self.background_row = _BackgroundRow(self.layers_panel)
        self.background_row.hide()
        self.background_row.clicked.connect(self.backgroundRequested)
        self.layers_panel.rowsChanged.connect(self._follow_layers)
        self.layers_panel.itemExpanded.connect(self._fit_layers)
        self.layers_panel.itemCollapsed.connect(self._fit_layers)
        self.layers_panel.installEventFilter(self)  # disabled, it takes its background along
        self.layers_panel.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.layers_panel.customContextMenuRequested.connect(self._on_layers_menu)
        self._color_layers()

        sections = []
        for heading, widgets in (
            (menus_heading, [self.menu_list]),
            (
                titles_heading,
                [self.slots_label, self.video_list, self.empty_titles, self.empty_titles_button],
            ),
            (layers_heading, [self.filter_edit, self.layers_panel, self.background_row]),
        ):
            section = QWidget()
            column = QVBoxLayout(section)
            column.setContentsMargins(6, 6, 6, 6)
            column.setSpacing(4)
            column.addWidget(heading)
            for widget in widgets:
                column.addWidget(widget, 1 if isinstance(widget, (QListWidget, LayersPanel)) else 0)
            if self.layers_panel in widgets or self.video_list in widgets:
                # The background follows the last row while the layers all fit, and the heading
                # of the titles stays at the top of its section when there is no title to list.
                column.addStretch()
            sections.append(section)
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setObjectName("sidebarSplitter")
        splitter.setChildrenCollapsible(False)
        for section in sections:
            splitter.addWidget(section)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 4)
        splitter.setSizes([170, 260, 330])
        #: The sections of the panel, which the window may show or hide.
        self.menus_section, self.titles_section, self.layers_section = sections
        self.splitter = splitter
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(splitter)
        self.set_metrics(metrics)

        self.menu_list.itemClicked.connect(self._on_menu_clicked)
        self.menu_list.currentItemChanged.connect(self._on_menu_current)
        self.menu_list.deleteRequested.connect(self._delete_menu)
        self.menu_list.renameRequested.connect(self._rename_menu)
        self.menu_list.duplicateRequested.connect(self.duplicateRequested)
        self.menu_list.moveRequested.connect(self.moveRequested)
        self.menu_list.movedTo.connect(self.movedTo)
        self.menu_list.customContextMenuRequested.connect(self._show_menu_context)
        self.video_list.currentItemChanged.connect(self._on_title_current)
        self.video_list.itemClicked.connect(self._on_title_clicked)
        self.video_list.itemDoubleClicked.connect(self._on_title_double_clicked)
        self.video_list.deleteRequested.connect(self._delete_title)
        self.video_list.renameRequested.connect(self._rename_title)
        self.video_list.customContextMenuRequested.connect(self._show_title_context)

    def set_metrics(self, metrics: Metrics) -> None:
        self._metrics = metrics
        self.setMinimumWidth(metrics.sidebar_width - 40)
        self._fit_thumbnails(self.width() if self.isVisible() else metrics.sidebar_width)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._fit_thumbnails(event.size().width())

    def _fit_thumbnails(self, panel: int) -> None:
        """Two cards side by side in a panel ``panel`` pixels wide."""
        thumbnail = _thumbnail_width(self._metrics, panel)
        if abs(thumbnail - self._thumbnail) > 1:  # not for each pixel of a drag of the splitter
            self._thumbnail = thumbnail
            self._menu_delegate.width = self._thumbnail
            self._rebuild_menus()
        self._fit_menus()

    def _fit_menus(self) -> None:
        """The list of the menus takes the rows of cards that its cards make, two at most (the
        others scroll), and no more: what it would leave empty goes to the lists under it. The
        card that adds a menu counts, two cards fit side by side (:func:`_thumbnail_width`).
        """
        view = self.menu_list
        card = self._thumbnail * 9 // 16 + 2 * _CARD + view.fontMetrics().lineSpacing() + 6
        row = card + view.spacing()
        view.setMinimumHeight(row + view.spacing() + 2 * view.frameWidth() + 4)
        rows = min(2, max(1, -(-view.count() // 2)))
        wanted = rows * row + view.spacing() + 2 * view.frameWidth() + 4
        view.setMaximumHeight(wanted)
        column = self.menus_section.layout()
        heading = self.menus_label.parentWidget()
        if column is not None and heading is not None:
            margins = column.contentsMargins()
            chrome = (
                margins.top() + margins.bottom() + column.spacing() + heading.sizeHint().height()
            )
            self.menus_section.setMaximumHeight(chrome + wanted)
            if chrome + wanted != self._menus_height:  # rows came or went: the room follows
                self._menus_height = chrome + wanted
                self._give_room_to_menus(self._menus_height)

    def _give_room_to_menus(self, wanted: int) -> None:
        """The section of the menus has ``wanted`` pixels, what the others had is shared again
        as they shared it: a splitter keeps the sizes it has when a maximum is raised.
        """
        sizes = self.splitter.sizes()
        whole = sum(sizes)
        if whole <= 0 or sizes[0] == wanted:
            return
        others = sizes[1] + sizes[2]
        titles = round((whole - wanted) * sizes[1] / others) if others > 0 else 0
        self.splitter.setSizes([wanted, titles, whole - wanted - titles])

    def _color_layers(self) -> None:
        """The rows of the layers as those of the lists above."""
        colors = current()
        self.layers_panel.set_colors(
            LayerColors(
                QColor(colors.text_soft),
                QColor(colors.accent_soft),
                QColor(colors.text),
                selected_border=QColor(colors.accent),
                hovered=QColor(colors.hover),
                glyph=QColor(colors.muted),
            )
        )

    def add_layer_tools(self, commands: Sequence[tuple[QAction, str]]) -> None:
        """Buttons of ``commands`` (an action and the name of its icon) that act on the layers
        selected, in the heading of the layers before the filter.
        """
        tools = self._layers_heading.tools
        for action, icon_name in commands:
            button = ActionButton(action, icon_name, 15)
            tools.insertWidget(tools.indexOf(self.filter_button), button)
            self.layer_tools.append(button)

    def _on_layers_menu(self, position: QPoint) -> None:
        self.layersMenuRequested.emit(self.layers_panel.viewport().mapToGlobal(position))

    def restyle(self) -> None:
        """The main color changed: what shows it is drawn again."""
        self._color_layers()
        for view in (self.menu_list, self.video_list):
            view.viewport().update()
        self.background_row.update()

    # ------------------------------------------------------------------- layers
    def _follow_layers(self) -> None:
        """The number of elements in the header of the layers, and the background under them (a
        pop-up menu has none: the movie is behind it)."""
        menu = self.layers_panel.menu()
        if menu is None:
            self.layers_label.setText(tr("CALQUES"))
            self.background_row.hide()
            self.layers_panel.setMaximumHeight(16777215)  # QWIDGETSIZE_MAX
            return
        self.layers_label.setText(tr("CALQUES ({count})").format(count=len(menu.elements)))
        self.background_row.show_background(menu.background)
        popup = self._doc is not None and self._doc.project.popup_owner(menu.id) is not None
        self.background_row.setVisible(not popup)
        self._fit_layers()

    def _fit_layers(self) -> None:
        """No more height to the layers than their rows take, so that the background comes
        right after the last one; a short list still has room to say that it is empty.
        """
        self.layers_panel.setMaximumHeight(self.layers_panel.content_height() or 60)

    def _show_filter(self, shown: bool) -> None:
        self.filter_edit.setVisible(shown)
        if shown:
            self.filter_edit.setFocus()
        else:
            self.filter_edit.clear()

    def _close_filter(self) -> None:
        self.filter_button.setChecked(False)
        self.layers_panel.setFocus()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.layers_panel and event.type() == QEvent.Type.EnabledChange:
            self.background_row.setEnabled(self.layers_panel.isEnabled())
        return super().eventFilter(watched, event)

    # ------------------------------------------------------------------ project
    def set_document(self, doc: ProjectDocument | None) -> None:
        self._doc = doc
        self._changed.clear()
        self._editor_menu = ""
        self._pictures.clear()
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

    def set_thumbnails(self, loader: ThumbnailLoader | None) -> None:
        """Draws the buttons that show a video with their picture, as ``loader`` has it, and draws
        again the menus whose pictures it gets (``None``: the play sign).
        """
        if self._thumbnails is not None:
            with contextlib.suppress(RuntimeError, TypeError):
                self._thumbnails.changed.disconnect(self._on_pictures_changed)
        self._thumbnails = loader
        if loader is not None:
            loader.changed.connect(self._on_pictures_changed)

    def _on_pictures_changed(self, menu_ids: object) -> None:
        for menu_id in menu_ids if isinstance(menu_ids, tuple) else ():
            self._on_element_changed(menu_id)

    def _picture(self, menu: Menu, *, fresh: bool = False) -> QPixmap:
        """The picture of ``menu`` for its card: the one drawn before if the menu, the width and
        the pictures of its videos are as they were (a menu is drawn in about 12 ms, and a list
        made again for each of the pages of a chapter menu drew all of them each time), drawn
        again if ``fresh``: what a menu says it changed has to show whatever the cache holds,
        as the files it names are not looked at.
        """
        pixels = round(self._thumbnail * self.devicePixelRatioF())
        frames = self._thumbnails.frames_for(menu) if self._thumbnails is not None else None
        behind = None  # a picture of the video behind the menu, if it has one
        if self._thumbnails is not None and menu.background.video is not None:
            behind = self._thumbnails.background_frame(menu)
        signature = (
            self._thumbnail,
            pixels,
            repr(menu),
            tuple(sorted((button, id(frame)) for button, frame in (frames or {}).items())),
            id(behind),
        )
        cached = self._pictures.get(menu.id)
        if cached is not None and cached[0] == signature and not fresh:
            return cached[1]
        poster = None if behind is None else frame_image(behind)
        pixmap = QPixmap.fromImage(render_menu_preview(menu, pixels, frames=frames, poster=poster))
        pixmap.setDevicePixelRatio(pixmap.width() / self._thumbnail)
        self._pictures[menu.id] = (signature, pixmap)
        return pixmap

    def _describe_menu(self, item: QListWidgetItem, menu: Menu) -> None:
        doc = self._doc
        main = doc.project.main_menu() if doc is not None else None
        is_main = main is not None and main.id == menu.id
        starts = doc is not None and menu_starts_disc(doc.project, menu.id)
        item.setText(menu.name)
        item.setData(_MAIN, is_main)
        item.setData(_STARTS, starts)
        notes = [tr("menu principal")] if is_main else [start_mark()] if starts else []
        item.setData(
            Qt.ItemDataRole.AccessibleTextRole,
            f"{menu.name} ({', '.join(notes)})" if notes else menu.name,
        )
        count = len(menu.buttons())
        item.setToolTip(
            literal_tooltip(
                f"{menu.name} — {menu.resolution.value} — "
                + trn("{count} bouton", "{count} boutons", count).format(count=count)
                + (" — " + tr("menu principal") if is_main else "")
                + (" — " + start_mark() if starts else "")
            )
        )

    @staticmethod
    def _keep_scroll(view: QListWidget, value: int) -> None:
        """A list made again starts at its top and scrolls to its current item: it shows what it
        showed. The scroll bar knows its range once the items are laid out.
        """
        view.doItemsLayout()
        view.verticalScrollBar().setValue(value)

    def _rebuild_menus(self, *_args: object) -> None:
        current_id = self.menu_list.current_id()
        scrolled = self.menu_list.verticalScrollBar().value()
        seen = self.menu_list.seen()
        blocker = QSignalBlocker(self.menu_list)
        try:
            self.menu_list.clear()
            menus = self._doc.project.menus if self._doc is not None else []
            for menu in menus:
                item = QListWidgetItem()
                item.setData(_ID, menu.id)
                item.setData(_PICTURE, self._picture(menu, fresh=menu.id in self._changed))
                self._describe_menu(item, menu)
                self.menu_list.addItem(item)
            card = QListWidgetItem(tr("Nouveau menu"))
            card.setData(_ID, NEW_MENU)
            card.setToolTip(tr("Nouveau menu"))
            card.setFlags(card.flags() & ~Qt.ItemFlag.ItemIsDragEnabled)  # no menu to move
            self.menu_list.addItem(card)
            self.menus_label.setText(tr("MENUS ({count})").format(count=len(menus)))
            for gone in self._pictures.keys() - {menu.id for menu in menus}:
                del self._pictures[gone]
            row = self.menu_list.row_of(current_id) if current_id else -1
            if row >= 0:
                self.menu_list.setCurrentRow(row)
        finally:
            blocker.unblock()
        self._keep_scroll(self.menu_list, scrolled)
        self._fit_menus()
        self._changed.clear()
        # A menu removed above the current one moves its card: one that was in view stays so.
        self.menu_list.keep_seen(seen)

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
                item.setData(_PICTURE, self._picture(menu, fresh=True))
                self._describe_menu(item, menu)

    def show_menu_card(self, menu_id: str) -> None:
        """Scrolls the list of menus to the card of ``menu_id``, unless it is in view."""
        row = self.menu_list.row_of(menu_id)
        if row >= 0:
            self.menu_list.scrollToItem(self.menu_list.item(row))

    def set_current_menu(self, menu_id: str | None) -> None:
        """Marks the menu shown in the editor, without asking to open it again. The list scrolls
        to it when another menu comes to the editor; after a change of the project, it stays
        where the user left it.
        """
        bar = self.menu_list.verticalScrollBar()
        blocker = QSignalBlocker(self.menu_list)
        try:
            row = self.menu_list.row_of(menu_id) if menu_id else -1
            scrolled = bar.value()
            self.menu_list.setCurrentRow(row)  # Qt scrolls to it when the current item changes
            if row < 0:  # none, or a pop-up menu: the next menu of the disc is another one
                self.menu_list.clearSelection()
                self._editor_menu = ""
            elif menu_id == self._editor_menu:
                bar.setValue(scrolled)
            else:
                self.menu_list.scrollToItem(self.menu_list.item(row))
                self._editor_menu = menu_id or ""
        finally:
            blocker.unblock()

    def _rebuild_titles(self, *_args: object) -> None:
        current_id = self.video_list.current_id()
        scrolled = self.video_list.verticalScrollBar().value()
        blocker = QSignalBlocker(self.video_list)
        try:
            self.video_list.clear()
            project = self._doc.project if self._doc is not None else None
            titles = project.titles if project is not None else []
            first_slot = True
            for title in titles:
                assert project is not None
                # The state of a video is judged against the disc: a forced copy that the disc
                # cannot take (another size, another frame rate) is a failure, not a warning.
                disc = project.disc
                avchd = disc.disc_type.avchd
                symbol, status = title_status(title, disc.frame_rate, disc.video_format, avchd)
                starts = starts_disc(project, title.id)
                item = QListWidgetItem(title.name)
                item.setData(_ID, title.id)
                item.setData(_SYMBOL, symbol)
                item.setData(_DETAIL, _title_detail(title, symbol, status, starts=starts))
                item.setData(_STARTS, starts)
                slot = is_slot(title)
                item.setData(_SLOT, slot)
                if slot:
                    item.setData(Qt.ItemDataRole.UserRole + 5, first_slot)  # the next to fill
                    first_slot = False
                report = describe_title(
                    title, disc.frame_rate, disc.video_format, disc.normalize_loudness, avchd
                )
                marks = [*([start_mark()] if starts else []), *_popup_mark(title)]
                heading = " — ".join([title.name, status, *marks])
                item.setToolTip(plain_tooltip(heading, *report))
                item.setData(Qt.ItemDataRole.AccessibleTextRole, heading)
                self.video_list.addItem(item)
            self.titles_label.setText(tr("TITRES & VIDÉOS ({count})").format(count=len(titles)))
            free = len(empty_slots(project)) if project is not None else 0
            self.slots_label.setText(
                trn("{count} emplacement libre", "{count} emplacements libres", free).format(
                    count=free
                )
            )
            self.slots_label.setVisible(free > 0)
            self.remove_slots_button.setVisible(free > 0)
            self.name_videos_button.setVisible(bool(titles))
            self.empty_titles.setVisible(not titles)
            self.empty_titles_button.setVisible(not titles)
            self.video_list.setVisible(bool(titles))
            row = self.video_list.row_of(current_id)
            if row >= 0:
                self.video_list.setCurrentRow(row)
        finally:
            blocker.unblock()
        self._keep_scroll(self.video_list, scrolled)

    def select_title(self, title_id: str) -> None:
        """Makes the title current in the panel (and emits ``titleSelected``)."""
        row = self.video_list.row_of(title_id)
        if row >= 0:
            self.video_list.setCurrentRow(row)

    def mark_title(self, title_id: str) -> None:
        """Marks the title whose pop-up menu the editor shows, without asking for its settings."""
        row = self.video_list.row_of(title_id)
        if row < 0:
            return
        blocker = QSignalBlocker(self.video_list)
        try:
            self.video_list.setCurrentRow(row)
            self.video_list.scrollToItem(self.video_list.item(row))
        finally:
            blocker.unblock()

    # ----------------------------------------------------------------- requests
    def _on_menu_clicked(self, item: QListWidgetItem) -> None:
        identifier = _item_id(item)
        if identifier == NEW_MENU:
            self.addMenuRequested.emit()
        elif identifier:
            self.menuActivated.emit(identifier)

    def _on_menu_current(self, item: QListWidgetItem | None, _previous: object) -> None:
        identifier = _item_id(item)
        if identifier and identifier != NEW_MENU:
            self.menuActivated.emit(identifier)

    def _delete_menu(self, menu_id: str) -> None:
        self.deleteRequested.emit("menu", menu_id)

    def _rename_menu(self, menu_id: str) -> None:
        self.renameRequested.emit("menu", menu_id)

    def _on_title_current(self, item: QListWidgetItem | None, _previous: object) -> None:
        identifier = _item_id(item)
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
        if identifier == NEW_MENU:
            identifier = ""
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

    def titles_menu(self) -> QMenu:
        """The menu of a right click on the heading of the titles."""
        menu = QMenu(self)
        fill_context_menu(menu, self, self._doc, "titles", "")
        return menu

    def _show_titles_context(self, position: QPoint) -> None:
        menu = self.titles_menu()
        menu.exec(self._titles_heading.mapToGlobal(position))
        menu.deleteLater()

    def _show_menu_context(self, position: QPoint) -> None:
        self._show_context(self.menu_list, position)

    def _show_title_context(self, position: QPoint) -> None:
        self._show_context(self.video_list, position)
