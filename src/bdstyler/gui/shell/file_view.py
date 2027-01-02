"""The File view of BDStyler: the pages behind the File button of the title bar.

On its left, a rail: Home, New and Open; the project and the disc (Information, then the
commands that save, compile, burn and diagnose); Preferences, Help and Quit. New is the gallery
of the templates and, below it, what the chosen one holds, its colors and the button that
creates the project.

The window draws the title bar above it, with the way back and, on the New page, the search of
the templates (:meth:`FileView.set_template_filter`). The view only says what was chosen: the
window does it.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from functools import partial
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QItemSelectionModel,
    QModelIndex,
    QPersistentModelIndex,
    QRect,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QKeyEvent,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
    QResizeEvent,
    QShortcut,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.disc_choices import AC3_BIT_RATE, NORMALIZE_LOUDNESS, frame_rate_name
from bdstyler.core.slots import empty_slots
from bdstyler.core.user_templates import TemplateStore
from bdstyler.i18n import tr, trn

from ..descriptions import describe_action
from ..design import icons, tokens
from ..design.tokens import current
from ..design.widgets import ElidedLabel, icon_button, label, separator
from ..document import ProjectDocument
from ..qt_utils import literal_tooltip
from ..template_gallery import (
    CardDelegate,
    Offered,
    TemplateDetails,
    caption_label,
    key_after_refill,
    offered_templates,
    preview_icon,
    template_tooltip,
)
from .commands import fold, plain_text, tool_tip
from .title_bar import saved_state

__all__ = ["HELP", "HOME", "INFO", "NEW", "OPEN", "FileView"]

HOME = "home"
NEW = "new"
OPEN = "open"
INFO = "info"
HELP = "help"

#: Templates offered on the Home page.
_HOME_TEMPLATES = 4
#: The previews of the cards at their largest (drawn at this size, shown at that of the cards).
_PREVIEW = QSize(368, 207)
#: The narrowest preview of a card, in a narrow gallery and in a wide one (``_WIDE_GALLERY``).
_NARROW_PREVIEW = 200
_WIDE_PREVIEW = 300
_WIDE_GALLERY = 1200
#: The previews of the colors, in a wide window and in a narrow one.
_VARIANT = QSize(170, 96)
_VARIANT_COMPACT = QSize(128, 72)
#: From this width of the view on, what the chosen template holds is on one line.
_WIDE_DOCK = 1600
#: The least width that the "ready" line leaves to the text of the template, and what separates it
#: from the colors.
_TEXT_ROOM = 300
_BESIDE_TEXT = 33
#: Width of the rail: comfortable, compact, and at most (long translations).
_RAIL_WIDE = 276
_RAIL_NARROW = 232
_RAIL_MAX = 340
_RAIL_MARGIN = 14
#: Lists of projects and cards of text do not stretch further.
_COLUMN = 860

_KEY = Qt.ItemDataRole.UserRole


def _value(item: QListWidgetItem | None) -> str:
    value = item.data(_KEY) if item is not None else None
    return value if isinstance(value, str) else ""


def _tinted(icon: QIcon, color: str, size: int, ratio: float) -> QPixmap:
    """``icon`` in one color."""
    pixmap = icon.pixmap(QSize(size, size), ratio)
    if not pixmap.isNull():
        painter = QPainter(pixmap)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(QRect(0, 0, size, size), QColor(color))
        painter.end()
    return pixmap


class _RailButton(QPushButton):
    """A line of the rail (or of the Help page): an icon and a name. The page shown is a pill of
    the main color. ``icon_name``: an icon of the interface; else that of ``action``.
    """

    HEIGHT = 36
    _TEXT = 44  # where the name starts

    def __init__(
        self,
        text: str,
        *,
        icon_name: str = "",
        action: QAction | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text.replace("&", "&&"), parent)  # a "&" of the name, not a key
        self._icon_name = icon_name
        self._action = action
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        if action is not None:
            action.changed.connect(self._follow_action)
            self._follow_action()

    def _follow_action(self) -> None:
        assert self._action is not None
        self.setEnabled(self._action.isEnabled())
        self.setToolTip(tool_tip(self._action))
        self.update()

    def _name(self) -> str:
        return plain_text(self.text())

    def _font(self, *, chosen: bool) -> QFont:
        font = QFont(self.font())
        font.setWeight(QFont.Weight.DemiBold if chosen else QFont.Weight.Normal)
        return font

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(self._font(chosen=True))
        return QSize(self._TEXT + metrics.horizontalAdvance(self._name()) + 10, self.HEIGHT)

    def minimumSizeHint(self) -> QSize:
        return QSize(self._TEXT, self.HEIGHT)

    def paintEvent(self, event: QPaintEvent) -> None:
        colors = current()
        chosen = self.isChecked()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pill = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if chosen:
            painter.setPen(QPen(QColor(colors.accent), 1))
            painter.setBrush(QColor(colors.accent_soft))
            painter.drawRoundedRect(pill, 8, 8)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colors.accent))
            painter.drawRoundedRect(
                QRectF(pill.left(), pill.center().y() - 10, 3.5, 20), 1.75, 1.75
            )
        elif self.isDown() or (self.underMouse() and self.isEnabled()):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colors.pressed if self.isDown() else colors.hover))
            painter.drawRoundedRect(pill, 8, 8)
        if self.hasFocus():  # reached with the keyboard: a click does not give the focus
            painter.setPen(QPen(QColor(colors.link), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(pill, 8, 8)
        if not self.isEnabled():
            tint, ink = colors.disabled, colors.disabled
        elif chosen:
            tint, ink = colors.link, colors.text
        else:
            tint, ink = colors.muted, colors.text_soft
        self._draw_icon(painter, tint)
        font = self._font(chosen=chosen)
        painter.setFont(font)
        painter.setPen(QColor(ink))
        room = QRectF(self._TEXT, 0, self.width() - self._TEXT - 6, self.height())
        shown = QFontMetrics(font).elidedText(
            self._name(), Qt.TextElideMode.ElideRight, int(room.width())
        )
        painter.drawText(room, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, shown)

    def _draw_icon(self, painter: QPainter, color: str) -> None:
        if self._icon_name:
            source = icons.icon(self._icon_name, color, color, color)
        elif self._action is not None:
            source = self._action.icon()
        else:
            return
        pixmap = _tinted(source, color, 18, self.devicePixelRatioF())
        if not pixmap.isNull():
            painter.drawPixmap(15, (self.height() - 18) // 2, pixmap)


class _Fade(QWidget):
    """The bottom of a list that goes on below, fading into the ground."""

    HEIGHT = 36

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event: QPaintEvent) -> None:
        ground = QColor(current().canvas)
        clear = QColor(ground)
        clear.setAlpha(0)
        gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0, clear)
        gradient.setColorAt(1, ground)
        QPainter(self).fillRect(self.rect(), gradient)


class _Gallery(QListWidget):
    """Templates as cards, as many side by side as fit. One click (``single_click``) or a double
    click chooses one, and Enter in both. A gallery that ``scrolls`` keeps one of them chosen;
    else it is as high as its cards, and the page scrolls.
    """

    chosen = Signal(str)  # its key

    def __init__(self, *, single_click: bool, scrolls: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("templateGallery")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setMouseTracking(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.cards = CardDelegate(self, preview=_PREVIEW, gap=16, inset=7, badge=not single_click)
        self.cards.focus_only = single_click
        self.setItemDelegate(self.cards)
        self._scrolls = scrolls
        self._fade: _Fade | None = None
        if scrolls:
            self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            self.verticalScrollBar().setSingleStep(32)
            self._fade = _Fade(self)
            self.verticalScrollBar().valueChanged.connect(self._show_fade)
            self.verticalScrollBar().rangeChanged.connect(self._show_fade)
            self.itemDoubleClicked.connect(self._choose)
        else:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.itemClicked.connect(self._choose)
        if single_click:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fit()

    def values(self) -> list[str]:
        return [_value(self.item(row)) for row in range(self.count())]

    def current_value(self) -> str:
        return _value(self.currentItem())

    def fit(self) -> None:
        """Sizes the cards to the width, and the list to them if it does not scroll."""
        bar = self.verticalScrollBar().sizeHint().width() if self._scrolls else 0
        available = max(1, self.width() - bar - 2 * self.frameWidth() - 1)
        cards = self.cards
        around = 2 * cards.inset + cards.gap  # a cell is this much wider than its preview
        narrowest = _WIDE_PREVIEW if available >= _WIDE_GALLERY else _NARROW_PREVIEW
        # As many columns as fit, and enough of them for the previews not to be stretched.
        columns = max(
            1, available // (narrowest + around), math.ceil(available / (_PREVIEW.width() + around))
        )
        width = max(64, available // columns - around)
        cards.preview = QSize(width, round(width * 9 / 16))
        cell = cards.cell_size()
        if cell != self.gridSize():
            self.setGridSize(cell)
        if self._scrolls:
            self.setMinimumHeight(cell.height())
        else:
            shown = sum(not self.item(row).isHidden() for row in range(self.count()))
            rows = max(1, -(-shown // columns))
            self.setFixedHeight(rows * cell.height() + 2 * self.frameWidth())

    def selectionCommand(
        self, index: QModelIndex | QPersistentModelIndex, event: QEvent | None = None
    ) -> QItemSelectionModel.SelectionFlag:
        # a click beside the cards leaves the chosen template chosen
        if not index.isValid():
            return QItemSelectionModel.SelectionFlag.NoUpdate
        return super().selectionCommand(index, event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        item = self.currentItem()
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and item is not None:
            if not item.isHidden():
                self.chosen.emit(_value(item))
        else:
            super().keyPressEvent(event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        self.fit()
        super().resizeEvent(event)
        self._show_fade()

    def _show_fade(self, *_args: object) -> None:
        """Fades the card that the bottom of the list cuts, from its top at most: a card that is
        seen whole is never veiled.
        """
        if self._fade is None:
            return
        height = self.viewport().height()
        cut = []
        for row in range(self.count()):
            item = self.item(row)
            if item.isHidden():
                continue
            card = self.cards.card_rect(self.visualItemRect(item))
            if card.top() < height <= card.bottom():
                cut.append(max(0, card.top()))
        if cut:
            faded = min(_Fade.HEIGHT, height - min(cut))
            viewport = self.viewport().geometry()
            self._fade.setGeometry(
                viewport.left(), viewport.bottom() - faded + 1, viewport.width(), faded
            )
            self._fade.raise_()
        self._fade.setVisible(bool(cut))

    def _choose(self, item: QListWidgetItem) -> None:
        self.chosen.emit(_value(item))


class _RecentDelegate(QStyledItemDelegate):
    """A recent project as a card: its name, its folder below."""

    HEIGHT = 56
    _ROOM = 8

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        return QSize(200, self.HEIGHT + self._ROOM)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        colors = current()
        marked = option.state & (QStyle.StateFlag.State_MouseOver | QStyle.StateFlag.State_HasFocus)
        card = QRectF(option.rect.adjusted(0, 0, 0, -self._ROOM)).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(colors.accent if marked else colors.border), 1))
        painter.setBrush(QColor(colors.card_selected if marked else colors.card))
        painter.drawRoundedRect(card, 10, 10)
        badge = QRectF(card.left() + 10, card.center().y() - 17, 34, 34)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors.accent_soft))
        painter.drawRoundedRect(badge, 8, 8)
        ratio = painter.device().devicePixelRatioF()
        disc = icons.pixmap("disc", colors.link, 20, ratio)
        painter.drawPixmap(int(badge.left()) + 7, int(badge.top()) + 7, disc)
        left = badge.right() + 14
        width = card.right() - left - 12
        name = QFont(option.font)
        name.setWeight(QFont.Weight.DemiBold)
        folder = QFont(option.font)
        folder.setPixelSize(12)
        top = card.center().y() - (QFontMetrics(name).height() + QFontMetrics(folder).height()) / 2
        path = Path(str(index.data(_KEY)))
        for font, color, text, mode in (
            (name, colors.text, str(index.data()), Qt.TextElideMode.ElideRight),
            (folder, colors.muted, str(path.parent), Qt.TextElideMode.ElideMiddle),
        ):
            metrics = QFontMetrics(font)
            painter.setFont(font)
            painter.setPen(QColor(color))
            painter.drawText(
                QRectF(left, top, width, metrics.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                metrics.elidedText(text, mode, int(width)),
            )
            top += metrics.height()
        painter.restore()


class _RecentList(QListWidget):
    """The recent projects, the latest first."""

    chosen = Signal(str)  # its path

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("recentList")
        self.setAccessibleName(tr("Projets récents"))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMouseTracking(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setItemDelegate(_RecentDelegate(self))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.itemClicked.connect(self._choose)

    def values(self) -> list[str]:
        return [_value(self.item(row)) for row in range(self.count())]

    def current_value(self) -> str:
        return _value(self.currentItem())

    def set_paths(self, paths: Sequence[Path]) -> None:
        self.clear()
        for path in paths:
            item = QListWidgetItem(path.name)
            item.setData(_KEY, str(path))
            item.setToolTip(literal_tooltip(str(path)))
            self.addItem(item)
        row = _RecentDelegate.HEIGHT + _RecentDelegate._ROOM
        self.setFixedHeight(row * len(paths) + 2 * self.frameWidth())
        self.setVisible(bool(paths))

    def keyPressEvent(self, event: QKeyEvent) -> None:
        item = self.currentItem()
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and item is not None:
            self.chosen.emit(_value(item))
        else:
            super().keyPressEvent(event)

    def _choose(self, item: QListWidgetItem) -> None:
        self.chosen.emit(_value(item))


def _muted(text: str) -> QLabel:
    result = label(text, "muted")
    result.setWordWrap(True)
    return result


def _heading(title: str, subtitle: str) -> QVBoxLayout:
    """The title of a page and what it is for."""
    layout = QVBoxLayout()
    layout.setSpacing(2)
    layout.addWidget(label(title, "title"))
    layout.addWidget(_muted(subtitle))
    return layout


def _row(*widgets: QWidget, spacing: int = 8) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch(1)
    return layout


def _titled(title: str, button: QPushButton) -> QHBoxLayout:
    """A part of a page: its title, and a button at the right."""
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(caption_label(title), 1, Qt.AlignmentFlag.AlignVCenter)
    layout.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
    return layout


def _button(text: str, variant: str = "") -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("fileButton")
    if variant:
        button.setProperty("variant", variant)
    button.setIconSize(QSize(16, 16))
    button.setAutoDefault(False)
    return button


class _NamesRow(QWidget):
    """Whether a project made from a template names its videos after a list, and which list."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.box = QCheckBox(tr("Nommer les vidéos d'après une liste"))
        self.box.setToolTip(
            tr(
                "Un fichier texte, un nom par ligne, dans l'ordre des vidéos ; les boutons et les "
                "textes qui les montrent suivent. Une ligne vide garde le nom."
            )
        )
        self.path = ElidedLabel(role="muted", mode=Qt.TextElideMode.ElideMiddle)
        # No wider than the path, and cut in its middle when there is less room.
        self.path.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        self.choose = icon_button("folder", tr("Choisir la liste…"), size=16)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self.box)
        layout.addWidget(self.path, 1)
        layout.addWidget(self.choose)
        layout.addStretch(0)
        policy = self.sizePolicy()
        policy.setRetainSizeWhenHidden(True)  # the empty project has no video: nothing moves
        self.setSizePolicy(policy)

    def show_list(self, path: Path | None, use: bool) -> None:
        self.box.setChecked(use and path is not None)
        if path is None:
            self.path.setText("")
        elif path.is_file():
            self.path.setText(str(path))
        else:
            self.path.setText(tr("{path} (introuvable)").format(path=path))


def _card() -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setProperty("card", True)
    card.setMaximumWidth(_COLUMN)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(12)
    return card, layout


class FileView(QWidget):
    """The File view. ``commands``: the actions of the rail that work on the project (save,
    compile…); ``preferences`` and ``quit_action``: those at the bottom of the rail;
    ``help_actions``: those of the Help page, below the ``about`` text. With a ``store``, the
    templates of the user are offered too, and can be managed: the signals below ask the window
    to do it, which it has done when they return.
    """

    backRequested = Signal()
    pageChanged = Signal(str)  # HOME, NEW, OPEN, INFO or HELP
    templateChosen = Signal(str, str)  # key of the template, of its variant ("": the usual one)
    templateApplied = Signal(str, str)  # the same, for the menus of the project that is open
    importRequested = Signal()  # a template of the user from a file
    exportRequested = Signal(str)  # key of a template of the user
    renameRequested = Signal(str)
    deleteRequested = Signal(str)
    recentChosen = Signal(str)  # path of a recent project
    browseRequested = Signal()  # another project is to be opened
    dvdstylerRequested = Signal()  # a DVDStyler project is to be imported
    folderRequested = Signal(str)  # the folder of the project is to be shown
    namesListToggled = Signal(bool)  # whether a new project takes its names from the list
    namesListRequested = Signal()  # a list of names is to be chosen

    def __init__(
        self,
        *,
        commands: Sequence[QAction],
        compile_action: QAction,
        save_action: QAction,
        preferences: QAction,
        quit_action: QAction,
        help_actions: Sequence[QAction],
        clear_recent: QAction,
        about: str,
        store: TemplateStore | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("fileView")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        # Not a stop of the Tab key, which shows nothing: the window gives the view the focus.
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self._store = store
        self._folder: Path | None = None
        self._page = HOME
        self._filter = ""
        #: Whether the open project has videos or video slots, which a template can take.
        self._has_titles = False
        #: The template of the New page whose details are shown.
        self._shown: Offered | None = None
        self._view_width = 1280  # what _fit_width last laid the view out for
        # The previews of the templates are drawn when first needed, then again once the files
        # of the templates of the user have changed: what they were when the galleries were drawn.
        self._filled: tuple[tuple[str, int, int], ...] | None = None
        self._templates: dict[str, Offered] = {}
        #: Buttons that run an action of the window, with that action.
        self.command_buttons: list[tuple[QPushButton, QAction]] = []
        #: The buttons of the Help page, with their actions.
        self.help_buttons: list[tuple[QPushButton, QAction]] = []
        #: The pages shown by the rail.
        self.page_buttons: dict[str, QPushButton] = {}
        #: Buttons with an icon of the interface, painted again with its colors.
        self._painted: list[tuple[QPushButton, str, str]] = []
        #: The pages of text and lists: their margins follow the width.
        self._text_pages: list[QLayout] = []

        self.stack = QStackedWidget()
        self._pages: dict[str, QScrollArea] = {}
        self._build_home()
        self._build_new()
        self._build_open(clear_recent)
        self._build_info(compile_action, save_action)
        self._build_help(about, help_actions)
        self._rail = self._build_rail(commands, compile_action, preferences, quit_action)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._rail)
        layout.addWidget(self.stack, 1)

        escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        escape.activated.connect(self.backRequested)
        self.stack.setCurrentWidget(self._pages[HOME])
        self.page_buttons[HOME].setChecked(True)
        self._paint_icons()
        self._fit_width(1280)

    # ------------------------------------------------------------------ the rail
    def _build_rail(
        self,
        commands: Sequence[QAction],
        compile_action: QAction,
        preferences: QAction,
        quit_action: QAction,
    ) -> QWidget:
        contents = QWidget()
        layout = QVBoxLayout(contents)
        layout.setContentsMargins(_RAIL_MARGIN, 16, _RAIL_MARGIN, 12)
        layout.setSpacing(2)
        group = QButtonGroup(self)
        group.setExclusive(True)

        def page_button(key: str, text: str, icon_name: str) -> QPushButton:
            button = _RailButton(text, icon_name=icon_name)
            button.setCheckable(True)
            button.clicked.connect(partial(self.show_page, key))
            group.addButton(button)
            self.page_buttons[key] = button
            return button

        def command_button(action: QAction) -> QPushButton:
            button = _RailButton(plain_text(action.text()).rstrip("…"), action=action)
            button.clicked.connect(partial(self._run, action))
            self.command_buttons.append((button, action))
            return button

        def line() -> None:
            layout.addSpacing(6)
            layout.addWidget(separator())
            layout.addSpacing(6)

        layout.addWidget(page_button(HOME, tr("Accueil"), "home"))
        layout.addWidget(page_button(NEW, tr("Nouveau"), "new"))
        layout.addWidget(page_button(OPEN, tr("Ouvrir"), "open"))
        line()
        caption = caption_label(tr("Projet & disque"))
        caption.setContentsMargins(8, 0, 0, 4)
        layout.addWidget(caption)
        layout.addWidget(page_button(INFO, tr("Informations"), "info"))
        for action in commands:
            if action is compile_action:  # from here on, the commands that make the disc
                disc = caption_label(tr("Disque"))
                disc.setContentsMargins(8, 10, 0, 4)
                layout.addWidget(disc)
            layout.addWidget(command_button(action))
        layout.addStretch(1)
        line()
        layout.addWidget(command_button(preferences))
        layout.addWidget(page_button(HELP, tr("Aide"), "help"))
        layout.addWidget(command_button(quit_action))

        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFocusPolicy(Qt.FocusPolicy.ClickFocus)  # its buttons are the stops
        scroll.setWidget(contents)
        contents.setAutoFillBackground(False)
        scroll.viewport().setAutoFillBackground(False)
        rail = QWidget()
        rail.setObjectName("fileRail")
        rail.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        outer = QVBoxLayout(rail)
        outer.setContentsMargins(0, 0, 1, 0)  # the border at the right
        outer.addWidget(scroll)
        return rail

    def _run(self, action: QAction) -> None:
        """Goes back to the project, then runs the command, which may open a dialog over it."""
        self.backRequested.emit()
        action.trigger()

    # ------------------------------------------------------------------ the pages
    def _page_widget(self, key: str) -> QWidget:
        contents = QWidget()
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setFocusPolicy(Qt.FocusPolicy.ClickFocus)  # what is on the page is the stops
        scroll.setWidget(contents)
        contents.setAutoFillBackground(False)
        scroll.viewport().setAutoFillBackground(False)
        self.stack.addWidget(scroll)
        self._pages[key] = scroll
        return contents

    def _text_page(self, key: str, title: str, subtitle: str) -> QVBoxLayout:
        """A page of text and lists, which scrolls as a whole."""
        layout = QVBoxLayout(self._page_widget(key))
        layout.setSpacing(12)
        self._text_pages.append(layout)
        layout.addLayout(_heading(title, subtitle))
        layout.addSpacing(10)
        return layout

    def _build_home(self) -> None:
        layout = self._text_page(
            HOME, tr("Accueil"), tr("Commencez un nouveau disque ou reprenez un projet récent.")
        )
        self.more_button = _button(tr("Tous les modèles"), "link")
        self.more_button.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.more_button.clicked.connect(partial(self.show_page, NEW))
        self._painted.append((self.more_button, "arrow_right", "link"))
        layout.addLayout(_titled(tr("Nouveau"), self.more_button))
        self.home_gallery = _Gallery(single_click=True, scrolls=False)
        self.home_gallery.setAccessibleName(tr("Nouveau"))
        self.home_gallery.chosen.connect(self._create_usual)
        layout.addWidget(self.home_gallery)
        layout.addSpacing(10)
        browse = _button(tr("Ouvrir un projet…"))
        browse.clicked.connect(self.browseRequested)
        self._painted.append((browse, "open", "text_soft"))
        layout.addLayout(_titled(tr("Projets récents"), browse))
        self.home_recent = _RecentList()
        self.home_recent.chosen.connect(self.recentChosen)
        layout.addWidget(self.home_recent)
        self.home_no_recent = _muted(tr("Aucun projet récent."))
        layout.addWidget(self.home_no_recent)
        layout.addStretch(1)

    def _build_new(self) -> None:
        contents = self._page_widget(NEW)
        layout = QVBoxLayout(contents)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QHBoxLayout()
        header.setSpacing(16)
        intro = tr(
            "Partez d'un modèle : menus, boutons et navigation sont prêts, il ne reste qu'à "
            "ajouter vos vidéos. Tout reste modifiable."
        )
        #: The list that a new project takes the names of its videos from: a choice of the page,
        #: on the line of its title, where it takes no room from the details of the template.
        self.names_row = _NamesRow()
        self.names_row.box.clicked.connect(self.namesListToggled)
        self.names_row.choose.clicked.connect(self.namesListRequested)
        title_line = QHBoxLayout()
        title_line.setSpacing(16)
        title_line.addWidget(label(tr("Nouveau"), "title"))
        title_line.addWidget(self.names_row, 1, Qt.AlignmentFlag.AlignVCenter)
        heading = QVBoxLayout()
        heading.setSpacing(2)
        heading.addLayout(title_line)
        heading.addWidget(_muted(intro))
        header.addLayout(heading, 1)
        self.import_button = _button(tr("Importer un modèle…"))
        self.import_button.setToolTip(tr("Ajouter à vos modèles celui d'un fichier reçu"))
        self.import_button.clicked.connect(self._import)
        self._painted.append((self.import_button, "import", "text_soft"))
        header.addWidget(self.import_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.import_button.setVisible(self._store is not None and self._store.available)
        layout.addLayout(header)
        self._header_layout = header

        self.gallery = _Gallery(single_click=False, scrolls=True)
        self.gallery.setAccessibleName(tr("Nouveau"))
        self.gallery.chosen.connect(self._create)
        self.gallery.currentItemChanged.connect(self._show_details)
        #: What the search shows when no template has its words.
        self.no_match = _muted("")
        self.no_match.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.no_match.setVisible(False)
        cards = QVBoxLayout()
        cards.addWidget(self.gallery, 1)
        cards.addWidget(self.no_match, 1)
        layout.addLayout(cards, 1)
        #: The room around the cards, so that they line up with the title above them.
        self._cards_layout = cards

        #: What the chosen template holds, below the cards.
        self._dock = QFrame()
        self._dock.setObjectName("templateDock")
        self._dock_layout = QVBoxLayout(self._dock)
        self.details_panel = TemplateDetails(variant_size=_VARIANT)
        self.details_panel.variantChosen.connect(self._create)
        self.details_panel.exportRequested.connect(self.exportRequested)
        self.details_panel.renameRequested.connect(self._rename)
        self.details_panel.deleteRequested.connect(self._delete)
        self._dock_layout.addWidget(self.details_panel)
        layout.addWidget(self._dock)

        self.details_title = self.details_panel.title
        self.details = self.details_panel.text
        self.variants = self.details_panel.variants
        self.variants.currentItemChanged.connect(self._show_ready)
        #: "Ready to edit", and the colors chosen.
        self.ready_label = label("", "subtle")
        self.create_button = QPushButton(tr("Créer le projet"))
        self.create_button.setObjectName("createButton")
        self.create_button.setProperty("variant", "primary")
        self.create_button.setLayoutDirection(Qt.LayoutDirection.RightToLeft)  # the arrow after
        self.create_button.setIconSize(QSize(18, 18))
        self.create_button.setEnabled(False)
        self.create_button.clicked.connect(self._create)
        self._painted.append((self.create_button, "arrow_right", "accent_text"))
        #: The template for the project that is open, whose videos stay.
        self.apply_button = QPushButton(tr("Appliquer au projet ouvert"))
        self.apply_button.setProperty("variant", "secondary")
        self.apply_button.setToolTip(
            tr("Les menus du projet ouvert deviennent ceux du modèle ; ses vidéos restent.")
        )
        self.apply_button.setAutoDefault(False)  # Enter creates the project
        self.apply_button.clicked.connect(self._apply)
        self.apply_button.setVisible(False)
        for widget in (self.ready_label, self.apply_button, self.create_button):
            self.details_panel.action_row.addWidget(
                widget, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )

    def _build_open(self, clear_recent: QAction) -> None:
        layout = self._text_page(
            OPEN,
            tr("Ouvrir"),
            tr("Rouvrez un projet récent ou cherchez-en un sur l'ordinateur."),
        )
        column = QWidget()
        column.setMaximumWidth(_COLUMN)
        inside = QVBoxLayout(column)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(12)
        self.browse_button = _button(tr("Ouvrir un projet…"), "primary")
        self.browse_button.clicked.connect(self.browseRequested)
        self._painted.append((self.browse_button, "open", "accent_text"))
        inside.addLayout(_row(self.browse_button))
        self.dvdstyler_button = _button(tr("Importer un projet DVDStyler…"))
        self.dvdstyler_button.clicked.connect(self.dvdstylerRequested)
        self._painted.append((self.dvdstyler_button, "import", "text_soft"))
        inside.addLayout(_row(self.dvdstyler_button))
        inside.addSpacing(10)
        self.clear_button = _button(plain_text(clear_recent.text()), "ghost")
        self.clear_button.clicked.connect(clear_recent.trigger)
        self._painted.append((self.clear_button, "delete", "muted"))
        inside.addLayout(_titled(tr("Projets récents"), self.clear_button))
        self.recent_list = _RecentList()
        self.recent_list.chosen.connect(self.recentChosen)
        inside.addWidget(self.recent_list)
        self.no_recent = _muted(tr("Aucun projet récent."))
        inside.addWidget(self.no_recent)
        layout.addWidget(column)
        layout.addStretch(1)

    def _build_info(self, compile_action: QAction, save_action: QAction) -> None:
        layout = self._text_page(
            INFO, tr("Informations"), tr("Le projet ouvert et le disque qu'il donnera.")
        )
        card, inside = _card()
        self.info_name = label("", "heading")
        self.info_name.setTextFormat(Qt.TextFormat.PlainText)
        self.info_name.setWordWrap(True)
        inside.addWidget(self.info_name)
        inside.addWidget(separator())
        form = QFormLayout()
        form.setHorizontalSpacing(28)
        form.setVerticalSpacing(8)
        self.info_values: dict[str, QLabel] = {}
        for key, text in (
            ("location", tr("Emplacement")),
            ("state", tr("État")),
            ("disc", tr("Type de disque")),
            ("rate", tr("Cadence du disque")),
            ("sound", AC3_BIT_RATE.heading),
            ("loudness", NORMALIZE_LOUDNESS.heading),
            ("volume", tr("Nom du volume")),
            ("start", tr("Au démarrage du disque")),
            ("menus", tr("Menus")),
            ("titles", tr("Titres")),
        ):
            value = QLabel()
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setWordWrap(True)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            form.addRow(label(text, "muted"), value)
            self.info_values[key] = value
        inside.addLayout(form)
        layout.addWidget(card)
        layout.addSpacing(6)
        compile_button = _button(plain_text(compile_action.text()), "primary")
        compile_button.clicked.connect(partial(self._run, compile_action))
        self.command_buttons.append((compile_button, compile_action))
        self._painted.append((compile_button, "bolt", "accent_text"))
        save_button = _button(plain_text(save_action.text()))
        save_button.clicked.connect(partial(self._run, save_action))
        self.command_buttons.append((save_button, save_action))
        self._painted.append((save_button, "save", "text_soft"))
        self.folder_button = _button(tr("Ouvrir le dossier du projet"))
        self.folder_button.clicked.connect(self._open_folder)
        self._painted.append((self.folder_button, "folder", "text_soft"))
        layout.addLayout(_row(compile_button, save_button, self.folder_button))
        layout.addStretch(1)

    def _build_help(self, about: str, help_actions: Sequence[QAction]) -> None:
        layout = self._text_page(
            HELP, tr("Aide"), tr("La documentation, les versions et le signalement d'un problème.")
        )
        card, inside = _card()
        text = QLabel(about)
        text.setTextFormat(Qt.TextFormat.RichText)
        text.setWordWrap(True)
        inside.addWidget(text)
        layout.addWidget(card)
        links, inside = _card()
        inside.setContentsMargins(8, 8, 8, 8)
        inside.setSpacing(2)
        for action in help_actions:
            button = _RailButton(plain_text(action.text()), action=action)
            button.clicked.connect(action.trigger)  # a page or a folder: the view stays
            inside.addWidget(button)
            self.help_buttons.append((button, action))
        layout.addWidget(links)
        layout.addStretch(1)

    # ------------------------------------------------------------------ appearance
    def restyle(self) -> None:
        """After the main color changed: everything drawn with it is drawn again."""
        self._paint_icons()
        self.details_panel.restyle()
        for view in (self.gallery, self.home_gallery, self.recent_list, self.home_recent):
            view.viewport().update()
        for button in self.findChildren(_RailButton):
            button.update()
        self.update()

    def _paint_icons(self) -> None:
        colors = current()
        for button, name, color in self._painted:
            value = getattr(colors, color)
            button.setIcon(icons.icon(name, value, value, colors.disabled))

    def _fit_width(self, width: int) -> None:
        """The margins, the rail and the details of the templates for a view ``width`` wide."""
        compact = tokens.metrics_for(width).compact
        margin, top = (32, 18) if compact else (48, 28)
        for page in self._text_pages:
            page.setContentsMargins(margin, top, margin, margin)
        self._header_layout.setContentsMargins(margin, top, margin, 0)
        # A card sits inside its cell (its glow): the gap after the last column and the scroll
        # bar go into the margin at the right.
        cards, glow = self.gallery.cards, self.gallery.cards.MARGIN
        bar = self.gallery.verticalScrollBar().sizeHint().width()
        self._cards_layout.setContentsMargins(
            margin - glow, 12, max(0, margin - glow - bar - cards.gap), 0
        )
        self._dock_layout.setContentsMargins(margin, 14, margin, 14)
        self._view_width = width
        self.details_panel.set_wide(width >= _WIDE_DOCK)
        self.variants.set_shown_size(_VARIANT_COMPACT if compact else _VARIANT)
        buttons = self._rail.findChildren(_RailButton)
        needed = max(button.sizeHint().width() for button in buttons) + 2 * _RAIL_MARGIN + 1
        base = _RAIL_NARROW if compact else _RAIL_WIDE
        self._rail.setFixedWidth(min(max(base, needed), _RAIL_MAX))
        self._show_ready_line()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._fit_width(event.size().width())

    def showEvent(self, event: QShowEvent) -> None:
        if self._page in (HOME, NEW):
            self._fill_galleries()
        super().showEvent(event)

    # ------------------------------------------------------------------ contents
    def _fill_galleries(self) -> None:
        """Draws the templates, the first time one of their pages is shown, and again once those
        of the user have changed.
        """
        signature = self._store.signature() if self._store is not None else ()
        if signature == self._filled:
            return
        self._filled = signature
        before, chosen = self.gallery.values(), self.gallery.current_value()
        self.gallery.clear()
        self.home_gallery.clear()
        self._templates.clear()
        ratio = self.devicePixelRatioF()
        for number, (template, project) in enumerate(offered_templates(self._store)):
            self._templates[template.key] = template
            picture = preview_icon(template, project, ratio, _PREVIEW)
            galleries = [self.gallery]
            if number < _HOME_TEMPLATES:
                galleries.append(self.home_gallery)
            for gallery in galleries:
                item = QListWidgetItem(picture, template.name)
                item.setData(_KEY, template.key)
                item.setToolTip(template_tooltip(template))
                gallery.addItem(item)
        self.home_gallery.fit()
        keys = self.gallery.values()
        self.gallery.setCurrentRow(keys.index(key_after_refill(before, chosen or None, keys)))
        self._apply_filter()

    def reload(self) -> None:
        """Draws the templates again, after those of the user changed."""
        self._filled = None
        self._fill_galleries()

    def set_template_filter(self, text: str) -> None:
        """Shows only the templates of the New page whose name or description has every word
        of ``text`` (case and accents apart).
        """
        self._filter = text
        self._apply_filter()

    def _apply_filter(self) -> None:
        words = fold(self._filter).split()
        shown: list[QListWidgetItem] = []
        for row in range(self.gallery.count()):
            item = self.gallery.item(row)
            template = self._templates.get(_value(item))
            text = fold(f"{template.name} {template.description}") if template else ""
            matches = all(word in text for word in words)
            item.setHidden(not matches)
            if matches:
                shown.append(item)
        current_item = self.gallery.currentItem()
        if shown and (current_item is None or current_item.isHidden()):
            self.gallery.setCurrentItem(shown[0])
        nothing = bool(self.gallery.count()) and not shown
        self.gallery.setVisible(not nothing)
        self.no_match.setVisible(nothing)
        self._dock.setVisible(not nothing)
        self.no_match.setText(
            tr("Aucun modèle ne correspond à « {text} ».").format(text=self._filter.strip())
            if nothing
            else ""
        )
        self._show_details(self.gallery.currentItem())

    def _import(self) -> None:
        self.importRequested.emit()  # done when it returns
        self.reload()

    def _rename(self, key: str) -> None:
        self.renameRequested.emit(key)
        self.reload()

    def _delete(self, key: str) -> None:
        self.deleteRequested.emit(key)
        self.reload()

    def _show_details(self, item: QListWidgetItem | None, _previous: object = None) -> None:
        if item is not None and item.isHidden():
            item = None
        template = self._shown = self._templates.get(_value(item))
        self.details_panel.show_template(template)
        self.names_row.setVisible(template is not None and bool(empty_slots(template.build())))
        self.create_button.setEnabled(template is not None)
        self._show_apply()
        self._show_ready()

    def _show_apply(self) -> None:
        """A template can be applied to the open project if it has videos to take and the
        template has places for them.
        """
        template = self._shown
        self.apply_button.setVisible(
            self._has_titles and template is not None and bool(template.build().titles)
        )
        self._show_ready_line()

    def _show_ready_line(self) -> None:
        """The "ready" line gives way to the button for the open project where both would narrow
        the text of the template too much.
        """
        shown = True
        wide = self._view_width >= _WIDE_DOCK  # the buttons are then one above the other
        if not self.apply_button.isHidden() and not wide:
            widgets = (self.ready_label, self.apply_button, self.create_button)
            row = sum(widget.sizeHint().width() for widget in widgets)
            row += (len(widgets) - 1) * self.details_panel.action_row.spacing()
            side = max(row, self.details_panel.side.sizeHint().width())
            margin = self._dock_layout.contentsMargins().left()
            used = self._rail.minimumWidth() + 2 * margin + _BESIDE_TEXT + side
            shown = self._view_width - used >= _TEXT_ROOM
        self.ready_label.setVisible(shown)

    def _show_ready(self, *_args: object) -> None:
        self._show_ready_text()
        self._show_ready_line()

    def _show_ready_text(self) -> None:
        if not self.create_button.isEnabled():
            self.ready_label.setText("")
        elif self.variants.currentRow() < 0:  # no color chosen
            self.ready_label.setText(tr("Prêt à modifier"))
        else:
            self.ready_label.setText(
                tr("Prêt à modifier • Coloris {name}").format(
                    name=self.variants.currentItem().text()
                )
            )

    def _create(self, *_args: object) -> None:
        """The template of the New page, in the colors chosen there."""
        key = self.gallery.current_value()
        if key and self.create_button.isEnabled():
            self.templateChosen.emit(key, self.variants.current_variant() or "")

    def _apply(self, *_args: object) -> None:
        """The template of the New page, in the colors chosen there, for the open project."""
        key = self.gallery.current_value()
        if key and not self.apply_button.isHidden():
            self.templateApplied.emit(key, self.variants.current_variant() or "")

    def _create_usual(self, key: str) -> None:
        """A template of the Home page starts at once, in its usual colors."""
        self.templateChosen.emit(key, "")

    def set_names_list(self, path: Path | None, use: bool) -> None:
        """The list of names that a new project takes, and whether it does."""
        self.names_row.show_list(path, use)

    def set_recent(self, paths: Sequence[Path]) -> None:
        """The recent projects that exist, on the Home and Open pages."""
        for listing, empty in (
            (self.home_recent, self.home_no_recent),
            (self.recent_list, self.no_recent),
        ):
            listing.set_paths(paths)
            empty.setVisible(not paths)
        self.clear_button.setVisible(bool(paths))

    def set_info(self, doc: ProjectDocument) -> None:
        """What the Information page says about the project, and whether a template can be
        applied to it.
        """
        project = doc.project
        self._has_titles = bool(project.titles)
        self._show_apply()
        self._folder = doc.path.parent if doc.path is not None else None
        self.info_name.setText(doc.display_name())
        titles = str(len(project.titles))
        free = len(empty_slots(project))
        if free:
            titles += " — " + trn(
                "{count} emplacement libre", "{count} emplacements libres", free
            ).format(count=free)
        values = {
            "location": str(self._folder) if self._folder is not None else "—",
            "state": saved_state(doc),
            "disc": project.disc.disc_type.label,
            "rate": frame_rate_name(project.disc.frame_rate),
            "sound": AC3_BIT_RATE.option(project.disc.ac3_bit_rate).name,
            "loudness": NORMALIZE_LOUDNESS.value_name(project.disc.normalize_loudness),
            "volume": project.disc.volume_label,
            "start": describe_action(project, project.first_play),
            "menus": str(len(project.menus)),
            "titles": titles,
        }
        for key, value in values.items():
            self.info_values[key].setText(value)
        self.folder_button.setEnabled(self._folder is not None)

    def _open_folder(self) -> None:
        if self._folder is not None:
            self.folderRequested.emit(str(self._folder))

    # ------------------------------------------------------------------ showing
    @property
    def current_page(self) -> str:
        return self._page

    def show_page(self, key: str) -> None:
        """Shows the page ``key``: HOME, NEW, OPEN, INFO or HELP."""
        if key in (HOME, NEW):
            self._fill_galleries()
        self.stack.setCurrentWidget(self._pages[key])
        self.page_buttons[key].setChecked(True)
        for button, action in self.command_buttons:
            button.setEnabled(action.isEnabled())
        if key != self._page:
            self._page = key
            self.pageChanged.emit(key)
