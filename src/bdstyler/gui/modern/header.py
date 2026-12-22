"""The strip above the ribbon: quick access to save, undo and redo, the name of the project and
whether it is saved, and the search of commands (Alt+Q).
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Sequence

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionEvent, QIcon, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QCompleter,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QToolButton,
    QWidget,
)

from bdstyler.i18n import tr

from ..document import ProjectDocument
from ..icon import app_icon
from .ribbon import plain_text, tooltip

__all__ = ["CommandSearch", "Header", "QuickButton", "fold", "saved_state"]

#: Matches shown by the search.
_MATCHES = 12


def fold(text: str) -> str:
    """``text`` without case or accents, to compare what is typed with the names."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def saved_state(doc: ProjectDocument) -> str:
    """Whether the changes of the project are saved, in words."""
    if doc.is_modified:
        return tr("Modifications non enregistrées")
    return tr("Enregistré") if doc.path is not None else tr("Pas encore enregistré")


class QuickButton(QToolButton):
    """An icon of the header that follows an action."""

    def __init__(self, action: QAction, icon: QIcon, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._icon = icon
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.setIconSize(QSize(18, 18))
        self.setDefaultAction(action)
        self._restore_look()

    def set_icon(self, icon: QIcon) -> None:
        self._icon = icon
        self.setIcon(icon)

    def actionEvent(self, event: QActionEvent) -> None:
        super().actionEvent(event)  # Qt copies the icon of the action again
        if event.type() == QEvent.Type.ActionChanged:
            self._restore_look()

    def _restore_look(self) -> None:
        self.setIcon(self._icon)
        action = self.defaultAction()  # as Qt holds it (see RibbonButton._restore_look)
        if action is not None:
            self.setToolTip(tooltip(action))


class CommandSearch(QLineEdit):
    """Finds a command by its name, and runs it.

    ``commands``: the actions to search, asked at each keystroke; the disabled ones are left out.
    """

    def __init__(
        self, commands: Callable[[], Sequence[QAction]], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("headerSearch")
        self.setPlaceholderText(tr("Rechercher une commande (Alt+Q)"))
        self.setClearButtonEnabled(True)
        self.setMinimumWidth(220)
        self.setMaximumWidth(320)
        self._commands = commands
        self._found: dict[str, QAction] = {}
        self._model = QStandardItemModel(self)
        completer = QCompleter(self._model, self)
        completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        completer.setMaxVisibleItems(_MATCHES)
        completer.activated.connect(self.run)
        self.setCompleter(completer)
        self.textEdited.connect(self.search)
        self.returnPressed.connect(self._run_first)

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
            name = plain_text(action.text()).rstrip("…")
            if all(word in fold(name) for word in words):
                by_name.append((name, action))
            elif all(word in fold(f"{name} {action.statusTip()}") for word in words):
                by_tip.append((name, action))
        self._found = {}
        self._model.clear()
        for name, action in (by_name + by_tip)[:_MATCHES]:
            label = name if name not in self._found else f"{name} ({len(self._found)})"
            self._found[label] = action
            item = QStandardItem(action.icon(), label)
            item.setToolTip(action.statusTip())
            self._model.appendRow(item)
        return list(self._found)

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


class Header(QWidget):
    """The strip at the top of the window, in the accent color."""

    def __init__(
        self,
        quick: Sequence[tuple[QAction, QIcon]],
        commands: Callable[[], Sequence[QAction]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("header")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(2)
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(QSize(20, 20), self.devicePixelRatioF()))
        layout.addWidget(logo)
        name = QLabel("BDStyler")
        font = name.font()
        font.setBold(True)
        name.setFont(font)
        layout.addSpacing(4)
        layout.addWidget(name)
        layout.addSpacing(14)
        self.quick_buttons = [QuickButton(action, icon) for action, icon in quick]
        for button in self.quick_buttons:
            layout.addWidget(button)
        layout.addStretch(1)
        self.document_label = QLabel()
        self.document_label.setTextFormat(Qt.TextFormat.PlainText)
        self.state_label = QLabel()
        self.state_label.setObjectName("headerState")
        layout.addWidget(self.document_label)
        layout.addSpacing(8)
        layout.addWidget(self.state_label)
        layout.addStretch(1)
        self.search = CommandSearch(commands)
        layout.addWidget(self.search)

    def set_document(self, name: str, state: str) -> None:
        """The project shown and whether its changes are saved."""
        self.document_label.setText(name)
        self.state_label.setText(state)
