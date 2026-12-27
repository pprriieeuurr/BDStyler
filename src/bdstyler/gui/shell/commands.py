"""The names of the commands, and the search that runs one by its name (Alt+Q)."""

from __future__ import annotations

import html
import re
import unicodedata
from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence, QResizeEvent, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QCompleter, QLineEdit, QWidget

from bdstyler.i18n import tr

from ..design import icons
from ..design.tokens import current

__all__ = ["FIELD_MARGINS", "CommandSearch", "fold", "plain_text", "short_name", "tool_tip"]

#: Matches shown by the search.
_MATCHES = 12
#: The room of a search field beside its text: the magnifier, the padding and the border.
FIELD_MARGINS = 56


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


def fold(text: str) -> str:
    """``text`` without case or accents, to compare what is typed with the names."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


class CommandSearch(QLineEdit):
    """Finds a command by its name, and runs it.

    ``commands``: the actions to search, asked at each keystroke; the disabled ones are left out.
    """

    def __init__(
        self, commands: Callable[[], Sequence[QAction]], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("commandSearch")
        #: What the empty field says: the whole prompt, or a short one where it would be cut.
        self.prompt = tr("Rechercher une commande (Alt+Q)")
        self._short_prompt = tr("Rechercher (Alt+Q)")
        self.setPlaceholderText(self.prompt)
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
        self.textEdited.connect(self.search)
        self.returnPressed.connect(self._run_first)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        room = self.width() - FIELD_MARGINS
        fits = self.fontMetrics().horizontalAdvance(self.prompt) <= room
        self.setPlaceholderText(self.prompt if fits else self._short_prompt)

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
