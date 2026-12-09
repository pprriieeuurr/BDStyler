"""The ribbon: a "File" button and tabs, each showing groups of commands.

A group holds large buttons, columns of up to three small buttons or check boxes, and buttons
that open a list. Each button follows a ``QAction`` of the window: enabled, checked, triggered
as the action is. When the window is too narrow for the groups of a tab, those on the right fold
into a single button that opens a list of their commands.

Double-clicking a tab, the chevron on the right or the window's Ctrl+F1 folds the ribbon away;
clicking a tab brings it back. Alt and the letter marked "&" in the title of a tab shows it; the
letters are not underlined.

Changing tabs moves, as in office suites: the line under the current tab slides to the new one,
whose commands come in from its side — unless the system turned animations off (:mod:`.motion`).
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable, Sequence
from functools import partial

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QActionEvent,
    QColor,
    QIcon,
    QKeySequence,
    QPainter,
    QPaintEvent,
    QPalette,
    QPixmap,
    QRegion,
    QResizeEvent,
    QShortcut,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMenu,
    QSizePolicy,
    QStackedWidget,
    QTabBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .motion import animations_wanted

__all__ = [
    "SLIDE_MS",
    "ActionCheckBox",
    "Ribbon",
    "RibbonButton",
    "RibbonGroup",
    "RibbonPage",
    "plain_text",
    "tooltip",
    "wrapped",
]

LARGE_ICON = 32
SMALL_ICON = 16
#: Longest label of a large button kept on one line.
_ONE_LINE = 11
_ARROW = "▾"
#: How long a change of tab moves, in milliseconds.
SLIDE_MS = 220
#: How far from its place the commands of a new tab come, in pixels.
_TRAVEL = 36
#: Height of the line under the current tab.
_LINE = 3
#: Left and right of the commands, left unpainted by the transition: the corners are round there.
_EDGE = 8


def plain_text(text: str) -> str:
    """``text`` of an action without the markers of its access keys ("&&" stays "&")."""
    return re.sub(r"&(.)", r"\1", text)


def wrapped(label: str, limit: int = _ONE_LINE) -> str:
    """``label`` on two lines when it is long, cut at the space nearest to its middle."""
    spaces = [index for index, character in enumerate(label) if character == " "]
    if len(label) <= limit or not spaces:
        return label
    cut = min(spaces, key=lambda index: abs(index - len(label) / 2))
    return f"{label[:cut]}\n{label[cut + 1 :]}"


def tooltip(action: QAction) -> str:
    """The name of the action, its shortcut, then what it does (its status tip)."""
    title = f"<b>{html.escape(plain_text(action.text()))}</b>"
    keys = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
    if keys:
        title += f" ({html.escape(keys)})"
    tip = action.statusTip()
    return f"{title}<br>{html.escape(tip)}" if tip else title


class RibbonButton(QToolButton):
    """A button of the ribbon that follows an action, with its own short label."""

    def __init__(
        self,
        action: QAction,
        label: str,
        *,
        large: bool = False,
        icon: QIcon | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._label = label.replace("&", "&&")
        self._icon = icon
        self.setProperty("ribbon", "large" if large else "small")
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the editor keeps the keyboard
        if large:
            self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            self.setIconSize(QSize(LARGE_ICON, LARGE_ICON))
            self.setMinimumSize(44, LARGE_ICON + 2 * self.fontMetrics().lineSpacing() + 14)
        else:
            self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            self.setIconSize(QSize(SMALL_ICON, SMALL_ICON))
            self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.setDefaultAction(action)
        if action.menu() is not None:
            self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._restore_look()

    def actionEvent(self, event: QActionEvent) -> None:
        super().actionEvent(event)  # Qt copies the text and icon of the action again
        if event.type() == QEvent.Type.ActionChanged:
            self._restore_look()

    def _restore_look(self) -> None:
        self.setText(self._label)
        if self._icon is not None:
            self.setIcon(self._icon)
        # the action as Qt holds it: a Python object kept since may have been voided by PySide
        # while the action lives on (see MainWindow.context_menu)
        action = self.defaultAction()
        if action is not None:
            self.setToolTip(tooltip(action))

    def set_ribbon_icon(self, icon: QIcon) -> None:
        """An icon of the button's own, other than the action's (primary button, theme)."""
        self._icon = icon
        self.setIcon(icon)


class ActionCheckBox(QCheckBox):
    """A check box that follows a checkable action, both ways."""

    def __init__(self, action: QAction, label: str, parent: QWidget | None = None) -> None:
        super().__init__(label.replace("&", "&&"), parent)
        self.setProperty("ribbon", "check")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._action = action
        self.setToolTip(tooltip(action))
        self.setStatusTip(action.statusTip())
        self._follow()
        action.changed.connect(self._follow)
        action.toggled.connect(self._follow)
        self.toggled.connect(self._push)

    def _follow(self, *_args: object) -> None:
        self.setEnabled(self._action.isEnabled())
        if self.isChecked() != self._action.isChecked():
            self.setChecked(self._action.isChecked())

    def _push(self, checked: bool) -> None:
        if self._action.isChecked() != checked:
            self._action.trigger()  # toggles it, as its menu entry would


class RibbonGroup(QWidget):
    """Commands with a caption below them; folded into one button when space is short."""

    def __init__(self, caption: str, icon: QIcon, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.caption = caption
        #: Everything the group holds, in order, for the list of the folded button.
        self.actions_list: list[QAction] = []

        self._content = QWidget()
        self._row = QHBoxLayout(self._content)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(2)
        self._caption = QLabel(caption)
        self._caption.setObjectName("ribbonCaption")
        self._caption.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.folded_menu = QMenu(self)
        self.folded_button = QToolButton()
        self.folded_button.setProperty("ribbon", "large")
        self.folded_button.setAutoRaise(True)
        self.folded_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.folded_button.setText(f"{wrapped(caption)} {_ARROW}".replace("&", "&&"))
        self.folded_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.folded_button.setIconSize(QSize(LARGE_ICON, LARGE_ICON))
        self.folded_button.setIcon(icon)
        self.folded_button.setMenu(self.folded_menu)
        self.folded_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.folded_button.setVisible(False)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(4, 3, 4, 2)
        self._layout.setSpacing(1)
        self._layout.addWidget(self._content, 1)
        self._layout.addWidget(self.folded_button, 0, Qt.AlignmentFlag.AlignHCenter)
        self._layout.addWidget(self._caption)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)

    def _remember(self, action: QAction) -> None:
        self.actions_list.append(action)
        self.folded_menu.addAction(action)

    def add_large(
        self, action: QAction, label: str, *, icon: QIcon | None = None, primary: bool = False
    ) -> RibbonButton:
        """A large button: icon above a label of one or two lines."""
        text = wrapped(label)
        if action.menu() is not None:
            text = f"{text} {_ARROW}"
        button = RibbonButton(action, text, large=True, icon=icon)
        if primary:
            button.setProperty("primary", True)
        self._row.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
        self._remember(action)
        return button

    def add_column(self, entries: Sequence[tuple[QAction, str]]) -> list[RibbonButton]:
        """Up to three small buttons above one another, icon beside the label."""
        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        buttons = []
        for action, label in entries:
            text = f"{label} {_ARROW}" if action.menu() is not None else label
            button = RibbonButton(action, text)
            column.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
            buttons.append(button)
            self._remember(action)
        column.addStretch(1)
        self._row.addLayout(column)
        return buttons

    def add_checks(self, entries: Sequence[tuple[QAction, str]]) -> list[ActionCheckBox]:
        """Up to three check boxes above one another."""
        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(2)
        boxes = []
        for action, label in entries:
            box = ActionCheckBox(action, label)
            column.addWidget(box)
            boxes.append(box)
            self._remember(action)
        column.addStretch(1)
        self._row.addLayout(column)
        return boxes

    # -------------------------------------------------------------- folding
    @property
    def folded(self) -> bool:
        return not self.folded_button.isHidden()

    def set_folded(self, folded: bool) -> None:
        self._content.setVisible(not folded)
        self._caption.setVisible(not folded)
        self.folded_button.setVisible(folded)
        self.updateGeometry()

    def expanded_width(self) -> int:
        margins = self._layout.contentsMargins()
        inner = max(self._content.sizeHint().width(), self._caption.sizeHint().width())
        return inner + margins.left() + margins.right()

    def folded_width(self) -> int:
        margins = self._layout.contentsMargins()
        return self.folded_button.sizeHint().width() + margins.left() + margins.right()


class RibbonPage(QWidget):
    """The groups of one tab, folded from the right while they do not fit."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.groups: list[RibbonGroup] = []
        self._separators: list[QFrame] = []
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(4, 0, 4, 0)
        self._layout.setSpacing(0)
        self._layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self._layout.addStretch(1)

    def add_group(self, caption: str, icon: QIcon) -> RibbonGroup:
        group = RibbonGroup(caption, icon)
        if self.groups:
            separator = QFrame()
            separator.setObjectName("ribbonSeparator")
            separator.setFixedWidth(1)
            self._separators.append(separator)
            self._layout.insertWidget(self._layout.count() - 1, separator)
        self.groups.append(group)
        self._layout.insertWidget(self._layout.count() - 1, group)
        return group

    def minimumSizeHint(self) -> QSize:
        # Never wider than the window: the groups fold instead.
        return QSize(0, super().minimumSizeHint().height())

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.fit(event.size().width())

    def fit(self, width: int) -> None:
        """Folds the groups on the right until the others fit in ``width`` pixels."""
        margins = self._layout.contentsMargins()
        total = margins.left() + margins.right() + len(self._separators)
        total += sum(group.expanded_width() for group in self.groups)
        saved = [group.expanded_width() - group.folded_width() for group in self.groups]
        folded: list[int] = []  # the rightmost first
        for index in range(len(self.groups) - 1, -1, -1):
            if total <= width:
                break
            if saved[index] > 0:
                total -= saved[index]
                folded.append(index)
        # Folding a wide group may leave room for those on its right, folded before it: they
        # come back, the rightmost first (that of "Compile", on the Home tab).
        for index in list(folded):
            if total + saved[index] <= width:
                total += saved[index]
                folded.remove(index)
        for index, group in enumerate(self.groups):
            if group.folded != (index in folded):
                group.set_folded(index in folded)


def _slide(parent: QObject) -> QVariantAnimation:
    """From 0 to 1 in :data:`SLIDE_MS`, fast at first then slower."""
    animation = QVariantAnimation(parent)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setDuration(SLIDE_MS)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    return animation


def _done(animation: QVariantAnimation) -> float:
    value = animation.currentValue()
    return float(value) if isinstance(value, float) else 0.0


class _RibbonTabs(QTabBar):
    """The tabs of the ribbon, with the line under the current one, which slides to the tab
    chosen.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.line_color = self.palette().color(QPalette.ColorRole.Highlight)
        self.slide = _slide(self)
        self.slide.valueChanged.connect(self._repaint)
        self._start = QRectF()
        self._drawn = QRectF()

    def line_under(self, index: int) -> QRectF:
        """Where the line goes under the tab ``index`` (nowhere without such a tab)."""
        if not 0 <= index < self.count():
            return QRectF()
        tab = QRectF(self.tabRect(index))
        return QRectF(tab.left() + 1, tab.bottom() - _LINE, tab.width() - 2, _LINE)

    def line(self) -> QRectF:
        """The line as it is now: under the current tab, or on its way there."""
        end = self.line_under(self.currentIndex())
        if self.slide.state() == QAbstractAnimation.State.Stopped or end.isEmpty():
            return end
        done = _done(self.slide)
        left = self._start.left() + (end.left() - self._start.left()) * done
        width = self._start.width() + (end.width() - self._start.width()) * done
        return QRectF(left, end.top(), width, end.height())

    def slide_from(self, index: int) -> None:
        """The line leaves the tab ``index``, or where it was on its way, for the current one."""
        sliding = self.slide.state() != QAbstractAnimation.State.Stopped
        on_its_way = sliding and not self._drawn.isEmpty()
        self._start = QRectF(self._drawn) if on_its_way else self.line_under(index)
        self.slide.stop()
        self.slide.start()

    def _repaint(self, _value: object) -> None:
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        self._drawn = self.line()
        if self._drawn.isEmpty():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.line_color)
        painter.drawRoundedRect(self._drawn, _LINE / 2, _LINE / 2)
        painter.end()


class _PageTransition(QWidget):
    """Over the commands of the tab just chosen, their picture coming in from the side of that
    tab; the real commands, already there below, take the clicks.
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.color = self.palette().color(QPalette.ColorRole.Window)
        self.animation = _slide(self)
        self.animation.valueChanged.connect(self._repaint)
        self.animation.finished.connect(self.hide)
        self._picture = QPixmap()
        self._travel = 0.0
        self.hide()

    def play(self, page: QWidget, area: QRect, direction: int) -> None:
        """Brings ``page`` into ``area`` (in the coordinates of the parent), from the right
        (``direction`` 1) or from the left (-1).
        """
        ratio = page.devicePixelRatioF()
        picture = QPixmap(page.size() * ratio)
        picture.setDevicePixelRatio(ratio)
        picture.fill(Qt.GlobalColor.transparent)
        page.render(picture, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
        self._picture = picture
        self._travel = float(_TRAVEL * direction)
        self.setGeometry(area)
        self.animation.stop()
        self.show()
        self.raise_()
        self.animation.start()

    def stop(self) -> None:
        self.animation.stop()
        self.hide()

    def _repaint(self, _value: object) -> None:
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        done = _done(self.animation)
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.color)
        painter.setOpacity(done)
        painter.drawPixmap(QPointF(self._travel * (1.0 - done) - _EDGE, 0.0), self._picture)
        painter.end()


class Ribbon(QWidget):
    """The "File" button, the tabs and the groups of the current tab."""

    fileRequested = Signal()
    collapsedChanged = Signal(bool)

    def __init__(self, file_text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._keys: list[str] = []
        self._pages: dict[str, RibbonPage] = {}
        self._collapsed_at_press = False
        self._shown = -1  # the tab whose commands show
        #: Whether a change of tab moves the line and the commands; asked at each change.
        self.animate: Callable[[], bool] = animations_wanted

        #: Titles with their access letter marked "&": of the "File" button ("") and tabs.
        self.titles: dict[str, str] = {}
        #: Alt and a letter, for the "File" button and each tab.
        self.access_keys: dict[str, QShortcut] = {}
        self.file_button = QToolButton()
        self.file_button.setObjectName("ribbonFile")
        self.file_button.setText(plain_text(file_text))
        self.file_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.file_button.clicked.connect(self.fileRequested)
        self._add_access_key("", file_text, self.fileRequested.emit)

        self.tabs = _RibbonTabs()
        self.tabs.setObjectName("ribbonTabs")
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setElideMode(Qt.TextElideMode.ElideNone)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabs.currentChanged.connect(self._on_current_changed)
        self.tabs.tabBarClicked.connect(self._on_tab_clicked)
        self.tabs.tabBarDoubleClicked.connect(self._on_tab_double_clicked)

        self.collapse_button = QToolButton()
        self.collapse_button.setObjectName("ribbonCollapse")
        self.collapse_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.collapse_button.setIconSize(QSize(SMALL_ICON, SMALL_ICON))

        strip = QHBoxLayout()
        strip.setContentsMargins(0, 0, 0, 0)
        strip.setSpacing(0)
        strip.addWidget(self.file_button)
        strip.addWidget(self.tabs, 1)
        strip.addWidget(self.collapse_button)

        self.body = QFrame()
        self.body.setObjectName("ribbonBody")
        body_layout = QVBoxLayout(self.body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        body_layout.addWidget(self.stack)
        #: What moves over the commands during a change of tab.
        self.transition = _PageTransition(self.body)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(strip)
        framed = QHBoxLayout()
        framed.setContentsMargins(8, 2, 8, 0)
        framed.addWidget(self.body)
        layout.addLayout(framed)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    # ---------------------------------------------------------------- pages
    def add_page(self, key: str, title: str) -> RibbonPage:
        """A new tab named ``title`` (with its access key), and its empty page."""
        page = RibbonPage()
        self._keys.append(key)
        self._pages[key] = page
        self.stack.addWidget(page)
        self.tabs.addTab(plain_text(title))
        self._add_access_key(key, title, partial(self.show_tab, key))
        return page

    def _add_access_key(self, key: str, title: str, slot: Callable[[], object]) -> None:
        self.titles[key] = title
        sequence = QKeySequence.mnemonic(title)  # none on macOS
        if not sequence.isEmpty():
            shortcut = QShortcut(sequence, self)
            shortcut.activated.connect(slot)
            self.access_keys[key] = shortcut

    def show_tab(self, key: str) -> None:
        """Shows the tab ``key``, the ribbon unfolded."""
        self.set_collapsed(False)
        self.set_current(key)

    def page(self, key: str) -> RibbonPage:
        return self._pages[key]

    def pages(self) -> dict[str, RibbonPage]:
        return dict(self._pages)

    def current_key(self) -> str:
        index = self.tabs.currentIndex()
        return self._keys[index] if 0 <= index < len(self._keys) else ""

    def set_current(self, key: str) -> None:
        self.tabs.setCurrentIndex(self._keys.index(key))

    def set_colors(self, line: str, background: str) -> None:
        """The color of the line under the current tab, and that behind the commands."""
        self.tabs.line_color = QColor(line)
        self.tabs.update()
        self.transition.color = QColor(background)

    def _on_current_changed(self, index: int) -> None:
        if not 0 <= index < len(self._keys):
            return
        previous, self._shown = self._shown, index
        page = self._pages[self._keys[index]]
        self.stack.setCurrentWidget(page)
        self.transition.stop()
        if previous in (-1, index) or not self.isVisible() or not self.animate():
            return
        self.tabs.slide_from(previous)
        if not self.collapsed:
            page.setGeometry(self.stack.contentsRect())  # where the stack puts it
            area = self.stack.geometry().adjusted(_EDGE, 0, -_EDGE, 0)
            self.transition.play(page, area, 1 if index > previous else -1)

    def resizeEvent(self, event: QResizeEvent) -> None:
        self.transition.stop()  # its picture has the size of before
        super().resizeEvent(event)

    # ------------------------------------------------------------- collapse
    @property
    def collapsed(self) -> bool:
        return self.body.isHidden()

    def set_collapsed(self, collapsed: bool) -> None:
        if collapsed == self.collapsed:
            return
        self.body.setVisible(not collapsed)
        self.updateGeometry()
        self.collapsedChanged.emit(collapsed)

    def _on_tab_clicked(self, index: int) -> None:
        self._collapsed_at_press = self.collapsed
        if index >= 0:
            self.set_collapsed(False)

    def _on_tab_double_clicked(self, index: int) -> None:
        if index >= 0:
            self.set_collapsed(not self._collapsed_at_press)
