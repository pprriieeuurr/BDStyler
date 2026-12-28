"""The names of the commands, the buttons that follow them, and the search that runs one by its
name (Alt+Q).
"""

from __future__ import annotations

import html
import re
import unicodedata
from collections.abc import Callable, Sequence

from PySide6.QtCore import (
    QEvent,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QPoint,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QActionEvent,
    QColor,
    QIcon,
    QKeySequence,
    QPainter,
    QPalette,
    QPixmap,
    QResizeEvent,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtWidgets import (
    QCompleter,
    QLineEdit,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolButton,
    QWidget,
)

from bdstyler.i18n import tr

from ..design import icons
from ..design.tokens import current

__all__ = [
    "FIELD_MARGINS",
    "CommandButton",
    "CommandSearch",
    "fold",
    "plain_text",
    "short_name",
    "tool_tip",
]

#: Matches shown by the search.
_MATCHES = 12
#: The room of a search field beside its text: the magnifier, the padding and the border.
FIELD_MARGINS = 56
#: The shortcut of a command listed (item data), the room between its name and its shortcut, and
#: after the shortcut.
_KEYS = Qt.ItemDataRole.UserRole + 1
_KEYS_GAP = 24
_KEYS_MARGIN = 8
#: The side of the icons of the list (px).
_ICON = 16


def plain_text(text: str) -> str:
    """``text`` of an action without the markers of its access keys ("&&" stays "&")."""
    return re.sub(r"&(.)", r"\1", text)


def short_name(action: QAction) -> str:
    """The name of an action as the label of a button: "Ajouter des vidéos"."""
    return plain_text(action.text()).rstrip("…")


def tool_tip(action: QAction) -> str:
    """The name of the action, its shortcut, then what it does (its status tip)."""
    title = f"<b>{html.escape(plain_text(action.text()))}</b>"
    keys = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
    if keys:
        title += f" ({html.escape(keys)})"
    tip = action.statusTip()
    return f"{title}<br>{html.escape(tip)}" if tip else title


class CommandButton(QToolButton):
    """A button that follows an action of the window.

    The action may disable it while the keyboard is on it, as "Group" does once the elements are
    grouped: Qt would give the keyboard to the next command, where a second Space did something
    else. The window takes it back first (:attr:`focusReleased`); where it has nothing to give it
    to, Qt moves it on.
    """

    #: The keyboard was on the button, which its action is about to disable.
    focusReleased = Signal()

    def actionEvent(self, event: QActionEvent) -> None:
        if (
            event.type() == QEvent.Type.ActionChanged
            and event.action() == self.defaultAction()
            and not event.action().isEnabled()
            and self.window().focusWidget() is self
        ):
            self.focusReleased.emit()
        super().actionEvent(event)  # Qt disables it here


def fold(text: str) -> str:
    """``text`` without case or accents, to compare what is typed with the names."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def _with_keys(text: str) -> str:
    """``text``, its "Alt+Q" written as this system writes the keys ("⌥Q" on a Mac)."""
    keys = QKeySequence("Alt+Q").toString(QKeySequence.SequenceFormat.NativeText)
    return text.replace("Alt+Q", keys)


def _mark(action: QAction) -> QIcon:
    """The icon of ``action`` in the results. One without has a check where it is on, else an
    empty place of the same size: the names stay in line.
    """
    if not action.icon().isNull():
        return action.icon()
    if action.isChecked():
        return icons.themed_icon("check", current())
    blank = QPixmap(_ICON, _ICON)
    blank.fill(Qt.GlobalColor.transparent)
    return QIcon(blank)


class _ResultDelegate(QStyledItemDelegate):
    """A result of the search: the icon and the name of a command, its shortcut at the right."""

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        super().paint(painter, option, index)
        if keys := index.data(_KEYS):
            chosen = option.state & QStyle.StateFlag.State_Selected
            role = QPalette.ColorRole.Text if chosen else QPalette.ColorRole.PlaceholderText
            painter.save()
            painter.setPen(option.palette.color(role))
            painter.drawText(
                option.rect.adjusted(0, 0, -_KEYS_MARGIN, 0),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                str(keys),
            )
            painter.restore()

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        size = super().sizeHint(option, index)
        if keys := index.data(_KEYS):
            width = option.fontMetrics.horizontalAdvance(str(keys))
            size.setWidth(size.width() + _KEYS_GAP + width + _KEYS_MARGIN)
        return size


class CommandSearch(QLineEdit):
    """Finds a command by its name, and runs it.

    ``commands``: the actions to search, asked at each keystroke; the disabled ones are left out.
    """

    def __init__(
        self, commands: Callable[[], Sequence[QAction]], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("commandSearch")
        #: What the empty field says: the whole prompt, or the first of the shorter ones that
        #: would not be cut — the keys alone in the narrowest window.
        self.prompt = _with_keys(tr("Rechercher une commande (Alt+Q)"))
        self._shorter_prompts = (_with_keys(tr("Rechercher (Alt+Q)")), _with_keys("Alt+Q"))
        self.setPlaceholderText(self.prompt)
        self.setAccessibleName(self.prompt)  # the placeholder alone is only a description
        self.setClearButtonEnabled(True)
        self._search_icon = self.addAction(
            icons.muted_icon("search", current()), QLineEdit.ActionPosition.LeadingPosition
        )
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self._commands = commands
        self._found: dict[str, QAction] = {}
        self._model = QStandardItemModel(self)
        completer = QCompleter(self._model, self)
        completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        completer.setMaxVisibleItems(_MATCHES)
        completer.activated.connect(self.run)
        self.setCompleter(completer)
        results = completer.popup()
        assert results is not None  # the completer makes it
        self._results = results
        self._results.setAccessibleName(self.prompt)  # the list of what the field found
        self._results.setItemDelegate(_ResultDelegate(self._results))
        self._results.setIconSize(QSize(_ICON, _ICON))  # that of the empty place of a mark
        self._results.installEventFilter(self)
        self.textEdited.connect(self.search)
        self.returnPressed.connect(self._run_first)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        room = self.width() - FIELD_MARGINS
        prompts = (self.prompt, *self._shorter_prompts)
        fits = (p for p in prompts if self.fontMetrics().horizontalAdvance(p) <= room)
        self.setPlaceholderText(next(fits, prompts[-1]))

    def restyle(self) -> None:
        """The colors changed: the icon of the search is drawn again."""
        self._search_icon.setIcon(icons.muted_icon("search", current()))

    def search(self, text: str) -> list[str]:
        """Fills the list with the commands whose name (or, after them, description) holds every
        word of ``text``; returns the names listed.
        """
        words = fold(text).split()
        by_name: list[tuple[str, QAction]] = []
        by_tip: list[tuple[str, QAction]] = []
        for action in self._commands():
            if not action.isEnabled() or not words:
                continue
            name = short_name(action)
            if all(word in fold(name) for word in words):
                by_name.append((name, action))
            elif all(word in fold(f"{name} {action.statusTip()}") for word in words):
                by_tip.append((name, action))
        self._found = {}
        self._model.clear()
        for name, action in (by_name + by_tip)[:_MATCHES]:
            label = name if name not in self._found else f"{name} ({len(self._found)})"
            self._found[label] = action
            item = QStandardItem(_mark(action), label)
            item.setToolTip(action.statusTip())
            item.setData(action.shortcut().toString(QKeySequence.SequenceFormat.NativeText), _KEYS)
            self._model.appendRow(item)
        if words and not self._found:
            nothing = QStandardItem(tr("Aucune commande disponible"))
            nothing.setFlags(Qt.ItemFlag.NoItemFlags)  # said, never chosen
            nothing.setForeground(QColor(current().muted))
            self._model.appendRow(nothing)
        # as wide as its longest line, the field being narrower than some
        frame = 2 * self._results.frameWidth()
        self._results.setMinimumWidth(self._results.sizeHintForColumn(0) + frame)
        return list(self._found)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        kinds = (QEvent.Type.Show, QEvent.Type.Move, QEvent.Type.Resize)
        if watched is self._results and event.type() in kinds:
            self._end_with_field()
        return super().eventFilter(watched, event)

    def _end_with_field(self) -> None:
        """A list wider than the field ends where the field does: the field is at the right of
        the window, which the list would else pass.
        """
        results = self._results
        if results.width() > self.width():
            area = results.screen().availableGeometry()
            right = min(self.mapToGlobal(QPoint(self.width(), 0)).x(), area.x() + area.width())
            if results.x() != right - results.width():
                results.move(right - results.width(), results.y())

    def run(self, name: str) -> None:
        """Runs the command listed as ``name``, then empties the field.

        Enter on a result that the arrows chose reaches this twice, from the field
        (``returnPressed``) and from the list (``activated``): the list of results is forgotten
        by the first, so that the command runs once.
        """
        action = self._found.get(name)
        if action is None:
            return
        self._found = {}
        self.clearFocus()
        QTimer.singleShot(0, self, self.clear)  # after the list has written its choice
        QTimer.singleShot(0, action, action.trigger)  # once the list is closed

    def _run_first(self) -> None:
        names = list(self._found)
        if self.text() and names:
            self.run(self.text() if self.text() in self._found else names[0])
