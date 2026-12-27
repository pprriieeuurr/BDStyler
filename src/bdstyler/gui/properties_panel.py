"""Properties panel: edits the selected element, or the menu when nothing is selected.

Every change goes through an undoable command (:class:`SetFieldCommand`). The panel is never
the source of truth: it *refreshes* itself from the model (:meth:`refresh`) when the model
changes elsewhere (drag in the scene, undo/redo), without rebuilding itself — which keeps the
keyboard focus while typing.
"""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path
from typing import Any

from PySide6.QtCore import QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler.core import media_import
from bdstyler.core.chapters import format_timecode, parse_timecode
from bdstyler.core.frames import availability
from bdstyler.i18n import tr, tr_noop, trn
from bdstyler.models import (
    Action,
    ActionKind,
    BackgroundKind,
    Button,
    ButtonState,
    Direction,
    FitMode,
    ImageElement,
    Menu,
    MenuElement,
    MenuMusic,
    Project,
    ShapeElement,
    ShapeKind,
    TextAlign,
    TextElement,
    Title,
)
from bdstyler.models.shapes import ROUNDED
from bdstyler.tasks import ToolError

from . import operations as ops
from .commands import SetFieldCommand
from .descriptions import describe_action
from .document import ProjectDocument, get_by_path
from .frame_picker import FramePickerDialog
from .frame_preview import unavailable_text
from .pending_entry import LineState
from .qt_utils import (
    AUDIO_FILTER,
    IMAGE_FILTER,
    VIDEO_FILTER,
    BreakableLabel,
    color_swatch_icon,
    from_qcolor,
    literal_tooltip,
    to_qcolor,
)

_ERROR_STYLE = "color: #d32f2f;"

# Labels translated when displayed (tr()), once the interface language is installed.
_DIRECTION_LABELS = {
    Direction.UP: tr_noop("Haut"),
    Direction.DOWN: tr_noop("Bas"),
    Direction.LEFT: tr_noop("Gauche"),
    Direction.RIGHT: tr_noop("Droite"),
}
_STATE_LABELS = {
    ButtonState.NORMAL: tr_noop("Normal"),
    ButtonState.SELECTED: tr_noop("Sélectionné"),
    ButtonState.ACTIVATED: tr_noop("Activé"),
}


def _music_label(music: MenuMusic) -> str:
    """Name of the sound file, and how long it lasts when its analysis said so."""
    if music.duration_ms is None:
        return music.path.name
    seconds = round(music.duration_ms / 1000)
    return f"{music.path.name} ({seconds // 60}:{seconds % 60:02d})"


def _quiet(widget: QWidget, setter: Callable[..., Any], *args: Any) -> None:
    """Applies ``setter`` without ``widget`` emitting a signal (update from the model)."""
    blocker = QSignalBlocker(widget)
    try:
        setter(*args)
    finally:
        blocker.unblock()


def _typed_text(editor: QPlainTextEdit) -> str:
    """The text of ``editor`` as it was typed: ``toPlainText`` would turn its no-break spaces into
    spaces.
    """
    return editor.document().toRawText().replace("\u2029", "\n").replace("\u2028", "\n")


def _file_of(entry: str) -> Path | None:
    """The file that a path field names; ``None`` for an empty field."""
    entry = entry.strip()
    return Path(entry) if entry else None


class _ValueEdit(QLineEdit):
    """The field of a value that is written when its entry ends. It knows the text it was given
    to show: only another one was entered, and is written. A field that merely shows a value
    must not write it back, which would undo an Undo.
    """

    def __init__(self, value: str) -> None:
        super().__init__(value)
        self._shown = self.text()  # as Qt holds it, which may differ
        #: Writes the text that it is given; ``False`` when it is refused. See ``_bind_entry``.
        self.write: Callable[[str], bool] = lambda _entry: False

    def show_value(self, value: str) -> None:
        """Shows a value of the project. A text being entered (the field has the focus and holds
        another text than the one it was given) is left there.
        """
        if self.hasFocus() and self.text() != self._shown:
            return
        if self.text() != value:
            _quiet(self, self.setText, value)
        self._shown = self.text()

    def typed_entry(self) -> str | None:
        """The text entered and not written yet; ``None`` when there is none."""
        entry = self.text()
        return entry if entry != self._shown else None

    def take_entry(self) -> str | None:
        """The text entered, to be written once; ``None`` when nothing was."""
        entry = self.typed_entry()
        if entry is not None:
            self._shown = entry
        return entry

    def enter_in_place(self) -> None:
        """Writes what is typed as the end of the entry does, and leaves the field as it is:
        typing goes on where it was. A text refused stays as typed, to be corrected.
        """
        entry = self.typed_entry()
        if entry is not None and self.write(entry):
            self._shown = entry  # an Undo now shows the value that it gives back


class _FamilyCombo(QFontComboBox):
    """The list of the font families, with a name that may be typed in it: a name typed and not
    yet entered is written when the entry ends, as a text of :class:`_ValueEdit`. A family not
    installed is shown as another one, so only a name that the user typed is ever written,
    never the one merely shown.
    """

    #: The entry ended (Enter, or the list left). Qt has by then chosen the family typed, when
    #: it is one of the list.
    editingFinished = Signal()

    def __init__(self, family: str) -> None:
        super().__init__()
        line = self.lineEdit()
        assert line is not None  # the list of font families is editable
        self._line = line
        self._family = ""  # the family of the project that the list was last given
        self._typed = False  # the user changed the name since it was given
        self._shown = ""  # the name in the line then: another one for a family not installed
        #: Writes the family that it is given; ``False`` when it is refused. See ``_bind_entry``.
        self.write: Callable[[str], bool] = lambda _family: False
        line.textEdited.connect(self._on_typed)
        line.editingFinished.connect(self.editingFinished)  # after Qt's own
        self.show_family(family)

    def show_family(self, family: str) -> None:
        """Shows the family of the project. A name being typed (the list has the focus and holds
        another name than the one it was given) is left there, unless the family itself has
        changed (an Undo of the font): the list then shows what the project holds.
        """
        if family == self._family and self.hasFocus() and self._typed_name() is not None:
            return
        _quiet(self, self.setCurrentFont, QFont(family))
        self.mark_shown(family)

    def mark_shown(self, family: str) -> None:
        """The line holds the name of ``family``, shown or chosen: nothing is left to enter."""
        self._family = family
        self._typed = False
        if isValid(self._line):  # gone before the list itself, when a window is destroyed
            self._shown = self._line.text()

    def typed_entry(self) -> str | None:
        """The family typed and not written yet; ``None`` when nothing was typed, or for a name
        that no family of the list has (Qt writes none either when the list is left).
        """
        name = self._typed_name()
        if name is None:
            return None
        index = self.findText(name, Qt.MatchFlag.MatchFixedString)  # whatever the case
        return self.itemText(index) if index >= 0 else None

    def take_entry(self) -> str | None:
        """The family typed and not chosen yet, to be written once; ``None`` as
        :meth:`typed_entry` says.
        """
        family, name = self.typed_entry(), self._typed_name()
        if name is not None:
            self._typed, self._shown = False, name
        return family

    def enter_in_place(self) -> None:
        """Writes the family typed without ending the entry, as :class:`_ValueEdit` does."""
        family = self.typed_entry()
        if family is None or not self.write(family):
            return
        state = LineState.of(self._line)
        # given to the list, which an Undo of the font would else find unchanged
        self.show_family(family)
        state.put_back(self._line)

    def _typed_name(self) -> str | None:
        if not isValid(self._line):
            return None
        name = self._line.text()
        return name if self._typed and name != self._shown else None

    def _on_typed(self, _name: str) -> None:
        self._typed = True


class ValueCombo(QComboBox):
    """``QComboBox`` associating an arbitrary Python value with each entry.

    ``itemData`` is avoided: PySide converts a ``StrEnum`` into a plain ``str`` when passing it
    through ``QVariant``, which would lose the enumerated type (and break the ``is`` tests).
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._values: list[Any] = []

    def set_options(self, options: Sequence[tuple[Any, str]]) -> None:
        _quiet(self, self.clear)
        self._values = [value for value, _ in options]
        for _, text in options:
            _quiet(self, self.addItem, text)

    def value_at(self, index: int) -> Any:
        return self._values[index] if 0 <= index < len(self._values) else None

    def select_value(self, value: Any) -> bool:
        try:
            index = self._values.index(value)
        except ValueError:
            return False
        _quiet(self, self.setCurrentIndex, index)
        return True


class ColorButton(QPushButton):
    """Button showing a ``#RRGGBBAA`` color; a click opens the color picker (alpha included)."""

    colorChanged = Signal(str)

    def __init__(self, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = color
        self.setMinimumWidth(120)
        self.clicked.connect(self._choose)
        self._update_look()

    def color(self) -> str:
        return self._color

    def set_color(self, color: str, *, notify: bool = False) -> None:
        if color == self._color:
            return
        self._color = color
        self._update_look()
        if notify:
            self.colorChanged.emit(color)

    def _update_look(self) -> None:
        self.setIcon(color_swatch_icon(self._color))
        self.setText(self._color)

    def _choose(self) -> None:
        chosen = QColorDialog.getColor(
            to_qcolor(self._color),
            self,
            tr("Choisir une couleur"),
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if chosen.isValid():
            self.set_color(from_qcolor(chosen), notify=True)


# --------------------------------------------------------------------------- #
# Editor of a button's list of actions
# --------------------------------------------------------------------------- #
_ACTION_KINDS: list[tuple[ActionKind, str]] = [
    (ActionKind.NONE, tr_noop("Aucune action")),
    (ActionKind.JUMP_TITLE, tr_noop("Lire un titre")),
    (ActionKind.JUMP_MENU, tr_noop("Aller à un menu")),
    (ActionKind.PLAY_CHAPTER, tr_noop("Lire à partir d'un chapitre")),
    (ActionKind.SET_AUDIO, tr_noop("Choisir la piste audio")),
    (ActionKind.SET_SUBTITLE, tr_noop("Choisir les sous-titres")),
]


class ActionsEditor(QWidget):
    """Ordered list of actions + form of the current action.

    Emits ``changed(list[Action])`` (a copy) at each change; never touches the model.
    """

    changed = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project: Project | None = None
        self._actions: list[Action] = []
        self._loading = False

        self._list = QListWidget()
        self._list.setMaximumHeight(96)
        self._list.currentRowChanged.connect(self._on_row_changed)

        self._add_button = self._tool_button("+", tr("Ajouter une action"), self._add)
        self._remove_button = self._tool_button("−", tr("Supprimer l'action"), self._remove)
        self._up_button = self._tool_button("↑", tr("Monter"), lambda: self._move(-1))
        self._down_button = self._tool_button("↓", tr("Descendre"), lambda: self._move(1))
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        for button in (self._add_button, self._remove_button, self._up_button, self._down_button):
            buttons.addWidget(button)
        buttons.addStretch(1)

        self._kind = ValueCombo()
        self._kind.set_options([(kind, tr(text)) for kind, text in _ACTION_KINDS])
        self._kind.activated.connect(self._on_kind_activated)
        self._target_label = QLabel()
        self._target = ValueCombo()
        self._target.activated.connect(self._on_target_activated)
        self._number_label = QLabel()
        self._number = QSpinBox()
        self._number.valueChanged.connect(self._on_number_changed)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow(tr("Action"), self._kind)
        form.addRow(self._target_label, self._target)
        form.addRow(self._number_label, self._number)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._list)
        layout.addLayout(buttons)
        layout.addLayout(form)
        self._load_current()

    @staticmethod
    def _tool_button(text: str, tip: str, slot: Callable[[], None]) -> QToolButton:
        button = QToolButton()
        button.setText(text)
        button.setToolTip(tip)
        button.clicked.connect(lambda _checked=False: slot())
        return button

    # -- data -------------------------------------------------------------
    def set_data(self, actions: Sequence[Action], project: Project) -> None:
        self._project = project
        self._actions = copy.deepcopy(list(actions))
        row = max(self._list.currentRow(), 0)
        self._refresh_list(select=min(row, len(self._actions) - 1))

    def current_actions(self) -> list[Action]:
        """Copy of the actions being edited."""
        return copy.deepcopy(self._actions)

    def _emit(self) -> None:
        self.changed.emit(copy.deepcopy(self._actions))

    def _text_for(self, action: Action) -> str:
        return describe_action(self._project, action) if self._project else action.kind.value

    def _refresh_list(self, select: int) -> None:
        self._loading = True
        try:
            self._list.clear()
            for action in self._actions:
                self._list.addItem(self._text_for(action))
            if self._actions:
                self._list.setCurrentRow(max(0, min(select, len(self._actions) - 1)))
        finally:
            self._loading = False
        self._load_current()

    def _refresh_item(self, row: int) -> None:
        item = self._list.item(row)
        if item is not None:
            item.setText(self._text_for(self._actions[row]))

    # -- form of the current action ---------------------------------------
    def _current(self) -> Action | None:
        row = self._list.currentRow()
        return self._actions[row] if 0 <= row < len(self._actions) else None

    def _load_current(self) -> None:
        self._loading = True
        try:
            action = self._current()
            has_action = action is not None
            for widget in (self._kind, self._remove_button):
                widget.setEnabled(has_action)
            row = self._list.currentRow()
            self._up_button.setEnabled(has_action and row > 0)
            self._down_button.setEnabled(has_action and row < len(self._actions) - 1)
            if action is None:
                self._set_target_visible(False)
                self._set_number_visible(False)
                return
            self._kind.select_value(action.kind)
            self._populate_target(action)
            self._configure_number(action)
        finally:
            self._loading = False

    def _set_target_visible(self, visible: bool) -> None:
        self._target_label.setVisible(visible)
        self._target.setVisible(visible)

    def _set_number_visible(self, visible: bool) -> None:
        self._number_label.setVisible(visible)
        self._number.setVisible(visible)

    def _populate_target(self, action: Action) -> None:
        project = self._project
        shows_target = project is not None and action.kind in (
            ActionKind.JUMP_TITLE,
            ActionKind.PLAY_CHAPTER,
            ActionKind.JUMP_MENU,
        )
        self._set_target_visible(shows_target)
        if not shows_target or project is None:
            return
        options: list[tuple[Any, str]]
        if action.kind is ActionKind.JUMP_MENU:
            self._target_label.setText(tr("Menu"))
            options = [(None, tr("(menu principal)"))] + [(m.id, m.name) for m in project.menus]
            current = action.menu_id
        else:
            self._target_label.setText(tr("Titre"))
            options = [(t.id, t.name) for t in project.titles]
            current = action.title_id
            if current is None:  # an action made when the project had no title: say so
                options.insert(0, (None, tr("(aucun)")))
        if current is not None and all(value != current for value, _ in options):
            options.append((current, tr("(introuvable)")))  # broken reference: show it
        self._target.set_options(options)
        if not self._target.select_value(current):
            self._target.setCurrentIndex(0 if options else -1)

    def _configure_number(self, action: Action) -> None:
        kind = action.kind
        shows_number = kind in (
            ActionKind.PLAY_CHAPTER,
            ActionKind.SET_AUDIO,
            ActionKind.SET_SUBTITLE,
        )
        self._set_number_visible(shows_number)
        if not shows_number:
            return
        self._number.setSpecialValueText("")
        if kind is ActionKind.PLAY_CHAPTER:
            self._number_label.setText(tr("Chapitre"))
            self._number.setRange(1, 999)
            self._number.setValue(action.chapter_number)
        elif kind is ActionKind.SET_AUDIO:
            self._number_label.setText(tr("Piste audio"))
            self._number.setRange(1, 32)
            self._number.setValue(action.stream_number or 1)
        else:
            self._number_label.setText(tr("Sous-titres"))
            self._number.setRange(0, 32)
            self._number.setSpecialValueText(tr("Désactivés"))
            self._number.setValue(action.stream_number or 0)

    # -- user reactions ----------------------------------------------
    def _default_action(self, kind: ActionKind) -> Action:
        titles = self._project.titles if self._project is not None else []
        first_title = titles[0].id if titles else None
        if kind in (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER):
            return Action(kind=kind, title_id=first_title)
        if kind is ActionKind.SET_AUDIO:
            return Action(kind=kind, stream_number=1)
        return Action(kind=kind)  # NONE, JUMP_MENU (main menu), SET_SUBTITLE (disabled)

    def _add(self) -> None:
        kind = ActionKind.JUMP_TITLE if self._project and self._project.titles else ActionKind.NONE
        self._actions.append(self._default_action(kind))
        self._refresh_list(select=len(self._actions) - 1)
        self._emit()

    def _remove(self) -> None:
        row = self._list.currentRow()
        if 0 <= row < len(self._actions):
            del self._actions[row]
            self._refresh_list(select=row)
            self._emit()

    def _move(self, delta: int) -> None:
        row = self._list.currentRow()
        target = row + delta
        if 0 <= row < len(self._actions) and 0 <= target < len(self._actions):
            self._actions[row], self._actions[target] = self._actions[target], self._actions[row]
            self._refresh_list(select=target)
            self._emit()

    def _on_row_changed(self, _row: int) -> None:
        if not self._loading:
            self._load_current()

    def _on_kind_activated(self, index: int) -> None:
        row = self._list.currentRow()
        if self._loading or not 0 <= row < len(self._actions):
            return
        kind = self._kind.value_at(index)
        if kind is self._actions[row].kind:
            return  # the same entry chosen again: the action keeps its target and its number
        self._actions[row] = self._default_action(kind)
        self._refresh_list(select=row)
        self._emit()

    def _on_target_activated(self, index: int) -> None:
        action = self._current()
        if self._loading or action is None:
            return
        value = self._target.value_at(index)
        if action.kind is ActionKind.JUMP_MENU:
            action.menu_id = value
        else:
            action.title_id = value
        self._refresh_item(self._list.currentRow())
        self._emit()

    def _on_number_changed(self, value: int) -> None:
        action = self._current()
        if self._loading or action is None:
            return
        if action.kind is ActionKind.PLAY_CHAPTER:
            action.chapter_number = max(1, value)
        elif action.kind is ActionKind.SET_AUDIO:
            action.stream_number = max(1, value)
        elif action.kind is ActionKind.SET_SUBTITLE:
            action.stream_number = value or None
        self._refresh_item(self._list.currentRow())
        self._emit()


# --------------------------------------------------------------------------- #
# Main panel
# --------------------------------------------------------------------------- #
def _several_in_the_edit_menu(count: int) -> str:
    return tr(
        "{count} éléments sélectionnés.\nUtilisez le menu Édition pour les gérer ensemble."
    ).format(count=count)


class PropertiesPanel(QScrollArea):
    """Inspector: menu (no selection), element (one selection) or message (several)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMinimumWidth(310)
        self._doc: ProjectDocument | None = None
        self._menu_id: str | None = None
        self._ids: list[str] = []
        self._refreshers: list[Callable[[], None]] = []
        self._primary_field: QWidget | None = None
        self._pushing = False  # true while the panel itself pushes a command
        # What writes the entry under way of each field written when its entry ends: run when
        # the form is taken down
        self._entries: list[Callable[[], None]] = []
        #: What several selected elements show: how many, and where to act on them (replaced
        #: by the modern interface, which has no Edit menu).
        self.describe_several: Callable[[int], str] = _several_in_the_edit_menu
        self._host = QWidget()
        self._layout = QVBoxLayout(self._host)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._layout.setSpacing(8)
        self.setWidget(self._host)
        self._show_message(tr("Aucun menu ouvert."))

    # ----------------------------------------------------------------- context
    def set_context(
        self, doc: ProjectDocument | None, menu_id: str | None, element_ids: Sequence[str]
    ) -> None:
        """(Re)builds the form for the given selection."""
        self._doc, self._menu_id, self._ids = doc, menu_id, list(element_ids)
        self._clear()
        menu = self._menu()
        if doc is None or menu is None:
            self._show_message(tr("Aucun menu ouvert."))
        elif not self._ids:
            self._build_menu_form(menu)
        elif len(self._ids) == 1 and (element := self._element()) is not None:
            self._build_element_form(element)
        else:
            self._show_message(self.describe_several(len(self._ids)))

    def refresh(self) -> None:
        """Reads the model's values again into the existing widgets (without rebuilding)."""
        if self._ids and self._element() is None:
            return  # the element has disappeared: the scene will send us a new context
        for refresher in self._refreshers:
            refresher()

    def on_element_changed(self, menu_id: str, element_id: str) -> None:
        if not self._pushing and menu_id == self._menu_id and element_id in self._ids:
            self.refresh()
        elif not self._pushing and menu_id == self._menu_id and self._doc is not None:
            self._refresh_menu_lists()

    def on_elements_listed(self, menu_id: str, _element_id: str = "") -> None:
        """An element joined or left the menu while the form stays (an undo, a redo, a change
        from the layers): the lists of buttons and the count of the form follow."""
        if not self._pushing and menu_id == self._menu_id and self._doc is not None:
            self._refresh_menu_lists()

    def on_menu_changed(self, menu_id: str) -> None:
        if self._pushing or menu_id != self._menu_id:
            return
        if self._ids:
            self.refresh()
        else:  # menu form: most of its fields read the model only when built
            self.set_context(self._doc, self._menu_id, [])

    def on_project_changed(self) -> None:
        """Titles / menus added, renamed or deleted: the lists of targets change."""
        if not self._pushing:
            self.refresh()

    def focus_primary_field(self) -> None:
        if self._primary_field is not None:
            self._primary_field.setFocus()
            if isinstance(self._primary_field, QLineEdit):
                self._primary_field.selectAll()

    def _refresh_menu_lists(self) -> None:
        if not self._ids:  # menu form: its default button and its count are read when built
            self.set_context(self._doc, self._menu_id, [])
        elif self._element() is not None:
            self.refresh()  # the labels of other buttons appear in the neighbors

    # ------------------------------------------------------------------- access
    def _menu(self) -> Menu | None:
        if self._doc is None or self._menu_id is None:
            return None
        return self._doc.project.get_menu(self._menu_id)

    def _element(self) -> MenuElement | None:
        menu = self._menu()
        return menu.get_element(self._ids[0]) if menu is not None and self._ids else None

    def _read(self, path: str) -> Any:
        element = self._element()
        assert element is not None
        return get_by_path(element, path)

    def _read_menu(self, path: str) -> Any:
        menu = self._menu()
        assert menu is not None
        return get_by_path(menu, path)

    def _push_element(self, path: str, value: Any, text: str, *, mergeable: bool = True) -> None:
        if self._doc is None or self._menu_id is None or not self._ids:
            return
        command = SetFieldCommand.for_element(
            self._doc, self._menu_id, self._ids[0], path, value, text, mergeable=mergeable
        )
        self._push(command)

    def _push_menu(self, path: str, value: Any, text: str, *, mergeable: bool = False) -> None:
        if self._doc is None or self._menu_id is None:
            return
        self._push(
            SetFieldCommand.for_menu(
                self._doc, self._menu_id, path, value, text, mergeable=mergeable
            )
        )

    def _push(self, command: SetFieldCommand) -> None:
        assert self._doc is not None
        if command.changes_nothing:
            return  # the entry a list already shows, chosen again: not an undo step
        self._pushing = True
        try:
            self._doc.undo_stack.push(command)
        finally:
            self._pushing = False

    # -------------------------------------------------------------- construction
    def _clear(self) -> None:
        # A text being entered in a field bound by ``_bind_entry`` is written to what the form
        # was made for. Nothing else is written through a form taken down: hiding a field moves
        # the focus away from it, when the selection may already be another one, or an undo be
        # under way.
        entries, self._entries = self._entries, []
        for leave in entries:
            leave()
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                for part in (widget, *widget.findChildren(QWidget)):
                    part.blockSignals(True)
                # Hidden first: a form replaced in the turn of the event loop that built it (an
                # element added, then selected) still has its "show" to come, and would be shown
                # without a parent — as a window of its own — until it is deleted.
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._refreshers.clear()
        self._primary_field = None

    def _show_message(self, text: str) -> None:
        self._clear()
        label = QLabel(text)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        label.setEnabled(False)
        self._layout.addWidget(label)
        self._layout.addStretch(1)

    def _group(self, title: str, parent_layout: QVBoxLayout | None = None) -> QFormLayout:
        box = QGroupBox(title)
        form = QFormLayout(box)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        (parent_layout or self._layout).addWidget(box)
        return form

    # -- fields written when their entry ends -------------------------------------
    def _bind_entry(
        self,
        edit: _ValueEdit | _FamilyCombo,
        step: Callable[[str], SetFieldCommand | None],
        entered: Callable[[], None] | None = None,
    ) -> Callable[[], None]:
        """Writes what is entered in ``edit`` when its entry ends: Enter, the focus leaving it,
        or its form taken down under it (:meth:`_clear`). ``step`` makes the undo step from the
        text, for what the form was made for; ``entered`` then shows the field again, also when
        nothing was entered: a field whose text was restored by hand may show a value that an
        Undo has replaced meanwhile. Gives back what ends the entry, for a text put in the field
        by other means (a file chosen).
        """
        doc = self._doc

        def write(entry: str) -> bool:
            command = step(entry)
            if command is not None:
                self._push(command)
            return command is not None

        def finished() -> None:
            entry = edit.take_entry()
            if entry is not None:
                write(entry)
            if entered is not None and not (self._ids and self._element() is None):
                entered()

        def leave() -> None:
            entry = edit.take_entry()
            if entry is None:
                return
            # A font name is not written after an undo or a redo that leaves steps to redo: the
            # write would drop them.
            if isinstance(edit, _FamilyCombo) and doc is not None and doc.undo_stack.redo_remains:
                return
            # Once the change that takes the form down is over: a step is not pushed into an undo
            # or a redo under way.
            QTimer.singleShot(0, self, partial(self._write_left_entry, doc, step, entry))

        edit.write = write
        edit.editingFinished.connect(finished)
        self._entries.append(leave)
        return finished

    def _write_left_entry(
        self,
        doc: ProjectDocument | None,
        step: Callable[[str], SetFieldCommand | None],
        entry: str,
    ) -> None:
        """Writes what was entered in a field whose form was taken down before the entry ended."""
        if doc is None or doc is not self._doc:
            return  # another project is open
        command = step(entry)
        if command is not None and not command.changes_nothing:
            doc.undo_stack.push(command)  # not ``_push``: the form shown now follows the change

    def _element_step(
        self, path: str, label: str, parse: Callable[[str], Any]
    ) -> Callable[[str], SetFieldCommand | None]:
        """Makes, from the text entered in a field of the element shown, the step that gives that
        element the value: none once the element is gone, or for a text that ``parse`` refuses
        with a ``ValueError``.
        """
        doc, menu_id, element_id = self._doc, self._menu_id, self._ids[0]

        def step(entry: str) -> SetFieldCommand | None:
            if doc is None or menu_id is None:
                return None
            menu = doc.project.get_menu(menu_id)
            if menu is None or menu.get_element(element_id) is None:
                return None  # removed since
            try:
                value = parse(entry)
            except ValueError:
                return None
            return SetFieldCommand.for_element(doc, menu_id, element_id, path, value, label)

        return step

    def _menu_step(self, path: str, label: str) -> Callable[[str], SetFieldCommand | None]:
        """:meth:`_element_step` for a file field of the menu shown."""
        doc, menu_id = self._doc, self._menu_id

        def step(entry: str) -> SetFieldCommand | None:
            if doc is None or menu_id is None or doc.project.get_menu(menu_id) is None:
                return None
            return SetFieldCommand.for_menu(doc, menu_id, path, _file_of(entry), label)

        return step

    # -- widgets bound to an element field ---------------------------------------
    def _add_line(
        self, form: QFormLayout, label: str, path: str, *, primary: bool = False
    ) -> QLineEdit:
        edit = QLineEdit(str(self._read(path) or ""))
        edit.textEdited.connect(lambda text, p=path, t=label: self._push_element(p, text, t))

        def refresh() -> None:
            value = str(self._read(path) or "")
            if edit.text() != value:
                edit.setText(value)

        self._refreshers.append(refresh)
        if primary:
            self._primary_field = edit
        form.addRow(label, edit)
        return edit

    def _add_spin(
        self, form: QFormLayout, label: str, path: str, low: int, high: int, suffix: str = " px"
    ) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(low, high)
        spin.setSuffix(suffix)
        spin.setValue(int(self._read(path)))
        spin.valueChanged.connect(lambda value, p=path, t=label: self._push_element(p, value, t))
        self._refreshers.append(lambda: _quiet(spin, spin.setValue, int(self._read(path))))
        form.addRow(label, spin)
        return spin

    def _add_check(self, form: QFormLayout, label: str, path: str) -> QCheckBox:
        box = QCheckBox()
        box.setChecked(bool(self._read(path)))
        box.toggled.connect(
            lambda checked, p=path, t=label: self._push_element(p, checked, t, mergeable=False)
        )
        self._refreshers.append(lambda: _quiet(box, box.setChecked, bool(self._read(path))))
        form.addRow(label, box)
        return box

    def _add_combo(
        self, form: QFormLayout, label: str, path: str, options: Sequence[tuple[Any, str]]
    ) -> ValueCombo:
        combo = ValueCombo()
        combo.set_options(options)
        combo.select_value(self._read(path))
        combo.activated.connect(
            lambda index, c=combo, p=path, t=label: self._push_element(
                p, c.value_at(index), t, mergeable=False
            )
        )

        def refresh() -> None:
            combo.select_value(self._read(path))

        self._refreshers.append(refresh)
        form.addRow(label, combo)
        return combo

    def _add_color(self, form: QFormLayout, label: str, path: str) -> ColorButton:
        button = ColorButton(self._read(path))
        button.colorChanged.connect(
            lambda color, p=path, t=label: self._push_element(p, color, t, mergeable=False)
        )
        self._refreshers.append(lambda: button.set_color(self._read(path)))
        form.addRow(label, button)
        return button

    def _add_font_controls(self, form: QFormLayout, base: str) -> None:
        path = f"{base}.family"
        family = _FamilyCombo(self._read(path))

        def choose(_index: int) -> None:
            # currentFont(), not the text of the line: for a family not installed it keeps its name
            chosen = family.currentFont().family()
            family.mark_shown(chosen)  # the line has nothing left to enter
            self._push_element(path, chosen, tr("Police"), mergeable=False)

        def refresh() -> None:
            family.show_family(self._read(path))

        family.activated.connect(choose)
        # A name typed and neither chosen nor entered: written when the list is left, or when the
        # form is taken down under it.
        self._bind_entry(family, self._element_step(path, tr("Police"), str), refresh)
        self._refreshers.append(refresh)
        form.addRow(tr("Police"), family)
        self._add_spin(form, tr("Taille"), f"{base}.size", 1, 600)
        self._add_check(form, tr("Gras"), f"{base}.bold")
        self._add_check(form, tr("Italique"), f"{base}.italic")

    def _add_path(self, form: QFormLayout, label: str, path: str, file_filter: str) -> QLineEdit:
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        edit = _ValueEdit(str(self._read(path) or ""))
        browse = QToolButton()
        browse.setText("…")
        browse.setToolTip(tr("Parcourir"))
        row.addWidget(edit, 1)
        row.addWidget(browse)

        def refresh() -> None:
            edit.show_value(str(self._read(path) or ""))

        finished = self._bind_entry(edit, self._element_step(path, label, _file_of), refresh)

        def choose() -> None:
            chosen, _ = QFileDialog.getOpenFileName(self, label, edit.text(), file_filter)
            if chosen:
                edit.setText(chosen)
                finished()

        browse.clicked.connect(lambda _checked=False: choose())

        self._refreshers.append(refresh)
        form.addRow(label, host)
        return edit

    def _refresh_rect_spin(self, spin: QSpinBox, attr: str) -> None:
        _quiet(spin, spin.setValue, getattr(self._read("rect"), attr))

    def _add_rect_spins(self, form: QFormLayout, menu: Menu) -> None:
        width, height = menu.size
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(0, 0, 0, 0)
        fields = (
            ("X", "x", 0, width),
            ("Y", "y", 0, height),
            (tr("Largeur"), "width", 1, width),
            (tr("Hauteur"), "height", 1, height),
        )
        for index, (label, attr, low, high) in enumerate(fields):
            spin = QSpinBox()
            spin.setRange(low, high)
            spin.setSuffix(tr(" px"))
            spin.setValue(getattr(self._read("rect"), attr))
            spin.valueChanged.connect(lambda value, a=attr: self._set_rect(a, value))
            self._refreshers.append(partial(self._refresh_rect_spin, spin, attr))
            row, column = divmod(index, 2)
            grid.addWidget(QLabel(label), row, column * 2)
            grid.addWidget(spin, row, column * 2 + 1)
        form.addRow(host)

    def _set_rect(self, attr: str, value: int) -> None:
        element = self._element()
        if element is None:
            return
        rect = dataclasses.replace(element.rect, **{attr: value})
        self._push_element("rect", rect, tr("Géométrie"))

    # -------------------------------------------------------------- form: menu
    def _build_menu_form(self, menu: Menu) -> None:
        form = self._group(tr("Menu"))
        name = QLineEdit(menu.name)
        name.textEdited.connect(
            lambda text: self._push_menu("name", text, tr("Renommer le menu"), mergeable=True)
        )
        self._primary_field = name
        form.addRow(tr("Nom"), name)

        # The size of a menu is the one of the disc: it is shown, not chosen. A menu of the other
        # size (a project of another disc, a menu of an older version) says so and is converted,
        # with its elements, in one step.
        size = QLabel()
        size.setObjectName("menu-size")  # what the tests (and a stylesheet) call these widgets
        size.setWordWrap(True)
        mismatch = QWidget()
        mismatch.setObjectName("menu-mismatch")
        mismatch_layout = QVBoxLayout(mismatch)
        mismatch_layout.setContentsMargins(0, 0, 0, 0)
        note = QLabel()
        note.setObjectName("menu-size-note")
        note.setWordWrap(True)
        note.setStyleSheet(_ERROR_STYLE)
        convert = QPushButton(tr("Convertir au format du disque"))
        convert.setObjectName("menu-convert")
        convert.setToolTip(
            tr(
                "Le menu prend la taille du disque : ses éléments sont déplacés et "
                "redimensionnés dans la même proportion, en une seule étape d'annulation"
            )
        )
        mismatch_layout.addWidget(note)
        mismatch_layout.addWidget(convert, 0, Qt.AlignmentFlag.AlignLeft)

        def show_resolution() -> None:
            current, doc = self._menu(), self._doc
            if current is None or doc is None:
                return
            disc = doc.project.disc.menu_resolution
            width, height = current.size
            fits = current.resolution is disc
            if fits:
                size.setText(
                    tr("{width} × {height} (celle du disque)").format(width=width, height=height)
                )
            else:
                size.setText(f"{width} × {height}")
            note.setText(
                tr(
                    "Ce menu fait {width} × {height} et le disque {disc_width} × {disc_height} : "
                    "il ne pourra pas être gravé tant qu'il n'est pas converti."
                ).format(
                    width=width, height=height, disc_width=disc.size[0], disc_height=disc.size[1]
                )
            )
            mismatch.setVisible(not fits)

        def convert_to_the_disc() -> None:
            if self._doc is None or self._menu_id is None:
                return
            self._pushing = True
            try:
                ops.convert_menu(self._doc, self._menu_id)
            finally:
                self._pushing = False
            show_resolution()  # the panel ignores its own changes: update the size and the note

        form.addRow(tr("Résolution"), size)
        form.addRow(mismatch)  # placed before being shown: never a window of its own
        show_resolution()
        self._refreshers.append(show_resolution)
        convert.clicked.connect(convert_to_the_disc)

        buttons = menu.buttons()
        default = ValueCombo()
        default.set_options(
            [(None, tr("(premier bouton)"))]
            + [(b.id, f"{n}. {b.label}") for n, b in enumerate(buttons, 1)]
        )
        default.select_value(menu.default_button_id)
        default.activated.connect(lambda i: self._set_default_button(default.value_at(i)))
        form.addRow(tr("Bouton par défaut"), default)

        background = self._group(tr("Fond"))
        kind = ValueCombo()
        kind.set_options(
            [
                (BackgroundKind.COLOR, tr("Couleur unie")),
                (BackgroundKind.IMAGE, tr("Image fixe")),
                (BackgroundKind.VIDEO, tr("Vidéo en boucle")),
            ]
        )
        background.addRow(tr("Type"), kind)
        color = ColorButton(menu.background.color)
        color.colorChanged.connect(
            lambda c: self._push_menu("background.color", c, tr("Couleur de fond"))
        )
        background.addRow(tr("Couleur"), color)
        image = self._menu_path_row(
            background, tr("Image"), "background.image_path", tr(IMAGE_FILTER)
        )
        fit = ValueCombo()
        fit.set_options(
            [
                (FitMode.COVER, tr("Remplir (rogner)")),
                (FitMode.CONTAIN, tr("Contenir")),
                (FitMode.STRETCH, tr("Étirer")),
            ]
        )
        fit.select_value(menu.background.fit)
        fit.activated.connect(
            lambda i: self._push_menu("background.fit", fit.value_at(i), tr("Ajustement du fond"))
        )
        background.addRow(tr("Ajustement"), fit)
        video = self._menu_path_row(
            background, tr("Vidéo"), "background.video_path", tr(VIDEO_FILTER)
        )
        # Rows of one type only: all built, those of the other types hidden.
        kind_rows: list[tuple[QWidget, BackgroundKind]] = [
            (image, BackgroundKind.IMAGE),
            (fit, BackgroundKind.IMAGE),
            (video, BackgroundKind.VIDEO),
        ]

        def show_background() -> None:
            current = self._menu()
            if current is None:
                return
            kind.select_value(current.background.kind)
            for field, row_kind in kind_rows:
                background.setRowVisible(field, current.background.kind is row_kind)

        def choose_kind(index: int) -> None:
            self._push_menu("background.kind", kind.value_at(index), tr("Type de fond"))
            show_background()  # the panel ignores its own changes: show the rows of the new type

        show_background()
        self._refreshers.append(show_background)
        kind.activated.connect(choose_kind)
        self._build_menu_music()

        info = QLabel(
            tr("{elements} dont {buttons}").format(
                elements=trn("{count} élément", "{count} éléments", len(menu.elements)).format(
                    count=len(menu.elements)
                ),
                buttons=trn("{count} bouton", "{count} boutons", len(buttons)).format(
                    count=len(buttons)
                ),
            )
        )
        info.setEnabled(False)
        self._layout.addWidget(info)
        self._layout.addStretch(1)

    def _build_menu_music(self) -> None:
        """The music of the menu: a sound file played again and again while the menu is shown."""
        form = self._group(tr("Musique"))
        name = BreakableLabel()
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        choose = QPushButton(tr("Choisir…"))
        remove = QPushButton(tr("Retirer"))
        row.addWidget(choose)
        row.addWidget(remove)
        row.addStretch(1)
        form.addRow(tr("Fichier"), name)
        form.addRow(host)

        def show_music() -> None:
            menu = self._menu()
            if menu is None:
                return
            music = menu.music
            remove.setEnabled(music is not None)
            if music is None:
                name.setText(tr("Aucune : le menu est silencieux."))
                name.setToolTip("")
                return
            name.setText(_music_label(music))
            name.setToolTip(literal_tooltip(str(music.path)))

        def choose_music() -> None:
            menu = self._menu()
            start = str(menu.music.path) if menu is not None and menu.music is not None else ""
            chosen, _ = QFileDialog.getOpenFileName(
                self, tr("Musique du menu"), start, tr(AUDIO_FILTER)
            )
            if not chosen:
                return
            try:
                music = media_import.menu_music(Path(chosen))
            except ToolError as exc:
                QMessageBox.warning(self, tr("Musique du menu"), str(exc))
                return
            self._push_menu("music", music, tr("Musique du menu"))
            show_music()  # the panel ignores its own changes

        def remove_music() -> None:
            self._push_menu("music", None, tr("Retirer la musique du menu"))
            show_music()

        show_music()
        self._refreshers.append(show_music)
        choose.clicked.connect(lambda _checked=False: choose_music())
        remove.clicked.connect(lambda _checked=False: remove_music())

    def _menu_path_row(self, form: QFormLayout, label: str, path: str, file_filter: str) -> QWidget:
        """Adds a "path + browse" row bound to a menu field; returns its field widget."""
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        edit = _ValueEdit(str(self._read_menu(path) or ""))
        browse = QToolButton()
        browse.setText("…")
        row.addWidget(edit, 1)
        row.addWidget(browse)

        finished = self._bind_entry(edit, self._menu_step(path, label))

        def choose() -> None:
            chosen, _ = QFileDialog.getOpenFileName(self, label, edit.text(), file_filter)
            if chosen:
                edit.setText(chosen)
                finished()

        browse.clicked.connect(lambda _checked=False: choose())
        form.addRow(label, host)
        return host

    # ------------------------------------------------------------ form: element
    def _build_element_form(self, element: MenuElement) -> None:
        menu = self._menu()
        assert menu is not None
        titles = {
            TextElement: tr("Texte"),
            ImageElement: tr("Image"),
            ShapeElement: tr("Forme"),
            Button: tr("Bouton"),
        }
        form = self._group(titles[type(element)])
        self._add_line(form, tr("Nom"), "name")
        self._add_rect_spins(form, menu)
        self._add_check(form, tr("Visible"), "visible")
        self._add_check(form, tr("Verrouillé"), "locked")
        if isinstance(element, TextElement):
            self._build_text(element)
        elif isinstance(element, ImageElement):
            self._build_image()
        elif isinstance(element, ShapeElement):
            self._build_shape()
        elif isinstance(element, Button):
            self._build_button(element, menu)
        self._layout.addStretch(1)

    def _build_text(self, element: TextElement) -> None:
        form = self._group(tr("Texte"))
        editor = QPlainTextEdit(element.text)
        editor.setFixedHeight(76)
        editor.textChanged.connect(
            lambda: self._push_element("text", _typed_text(editor), tr("Modifier le texte"))
        )

        def refresh_text() -> None:
            if _typed_text(editor) != self._read("text"):
                _quiet(editor, editor.setPlainText, self._read("text"))

        self._refreshers.append(refresh_text)
        self._primary_field = editor
        form.addRow(tr("Contenu"), editor)
        self._add_font_controls(form, "font")
        self._add_color(form, tr("Couleur"), "color")
        self._add_combo(
            form,
            tr("Alignement"),
            "align",
            [
                (TextAlign.LEFT, tr("Gauche")),
                (TextAlign.CENTER, tr("Centré")),
                (TextAlign.RIGHT, tr("Droite")),
            ],
        )

    def _build_image(self) -> None:
        form = self._group(tr("Image"))
        self._add_path(form, tr("Fichier"), "path", tr(IMAGE_FILTER))
        self._add_combo(
            form,
            tr("Ajustement"),
            "fit",
            [
                (FitMode.CONTAIN, tr("Contenir")),
                (FitMode.COVER, tr("Remplir (rogner)")),
                (FitMode.STRETCH, tr("Étirer")),
            ],
        )

    def _build_shape(self) -> None:
        form = self._group(tr("Forme"))
        kind = self._add_combo(
            form,
            tr("Type"),
            "shape",
            [(shape, tr(label)) for shape, label in ops.SHAPE_LABELS.items()],
        )
        turns = [(0, tr("Aucune")), (90, "90°"), (180, "180°"), (270, "270°")]
        rotation = self._add_combo(form, tr("Rotation"), "rotation", turns)
        self._add_color(form, tr("Remplissage"), "fill")
        self._add_color(form, tr("Contour"), "stroke_color")
        self._add_spin(form, tr("Épaisseur"), "stroke_width", 0, 100)
        radius = self._add_spin(form, tr("Rayon des coins"), "corner_radius", 0, 500)

        def follow_kind() -> None:  # a rectangle and an ellipse turned would look the same
            shape = self._read("shape")
            rotation.setEnabled(shape not in (ShapeKind.RECTANGLE, ShapeKind.ELLIPSE))
            radius.setEnabled(shape in ROUNDED)

        kind.activated.connect(lambda _index: follow_kind())
        self._refreshers.append(follow_kind)
        follow_kind()

    def _build_button(self, button: Button, menu: Menu) -> None:
        assert self._doc is not None
        doc = self._doc
        form = self._group(tr("Contenu"))
        self._add_line(form, tr("Libellé"), "label", primary=True)
        self._add_font_controls(form, "font")

        # -- the three visual states of a Blu-ray button
        states = QTabWidget()
        for state in ButtonState:
            page = QWidget()
            sub = QFormLayout(page)
            base = f"style.{state.value}"
            self._add_color(sub, tr("Fond"), f"{base}.fill")
            self._add_color(sub, tr("Bordure"), f"{base}.border_color")
            self._add_spin(sub, tr("Épaisseur"), f"{base}.border_width", 0, 50)
            self._add_color(sub, tr("Texte"), f"{base}.text_color")
            states.addTab(page, tr(_STATE_LABELS[state]))
        look = self._group(tr("Apparence (3 états)"))
        look.addRow(states)
        self._add_spin(look, tr("Rayon des coins"), "style.corner_radius", 0, 200)

        # -- directional navigation
        navigation = self._group(tr("Navigation"))
        for direction in Direction:
            self._add_navigation_combo(navigation, direction)
        auto = QPushButton(tr("Calculer la navigation du menu"))
        auto.setToolTip(tr("Recalcule les voisins de tous les boutons d'après leur position"))
        auto.clicked.connect(lambda _checked=False: self._auto_navigation())
        navigation.addRow(auto)
        is_default = QCheckBox(tr("Sélectionné à l'ouverture du menu"))
        default = menu.default_button()
        is_default.setChecked(default is not None and default.id == button.id)
        is_default.toggled.connect(lambda checked: self._toggle_default(checked, button.id))
        self._refreshers.append(
            lambda: _quiet(
                is_default,
                is_default.setChecked,
                (m := self._menu()) is not None
                and (d := m.default_button()) is not None
                and d.id == button.id,
            )
        )
        navigation.addRow(is_default)

        # -- actions
        actions_box = self._group(tr("Actions à la validation"))
        editor = ActionsEditor()
        editor.set_data(button.actions, doc.project)
        editor.changed.connect(
            lambda actions: self._push_element(
                "actions", actions, tr("Actions du bouton"), mergeable=False
            )
        )
        self._refreshers.append(lambda: editor.set_data(self._read("actions"), doc.project))
        actions_box.addRow(editor)

        # -- video thumbnail
        thumb = self._group(tr("Vignette vidéo"))
        title_combo = ValueCombo()

        def fill_titles() -> None:
            options: list[tuple[Any, str]] = [(None, tr("(aucune — texte seul)"))]
            options += [(t.id, t.name) for t in doc.project.titles]
            current = self._read("thumbnail_title_id")
            if current is not None and all(v != current for v, _ in options):
                options.append((current, tr("(titre introuvable)")))
            title_combo.set_options(options)
            title_combo.select_value(current)

        fill_titles()
        self._refreshers.append(fill_titles)
        thumb.addRow(tr("Titre source"), title_combo)
        moment = _ValueEdit(format_timecode(button.thumbnail_time_ms))
        moment.setPlaceholderText(tr("HH:MM:SS.mmm"))

        def apply_moment(value: int) -> None:
            self._push_element(
                "thumbnail_time_ms", value, tr("Instant de la vignette"), mergeable=False
            )
            show_moment()

        def show_moment() -> None:
            moment.show_value(format_timecode(self._read("thumbnail_time_ms")))

        step = self._element_step("thumbnail_time_ms", tr("Instant de la vignette"), parse_timecode)
        self._bind_entry(moment, step, show_moment)
        self._refreshers.append(show_moment)

        choose = QPushButton(tr("Choisir sur l'image…"))

        def thumbnail_title() -> Title | None:
            return doc.project.get_title(self._read("thumbnail_title_id"))

        def refresh_choose() -> None:
            title = thumbnail_title()
            reason: str | None = None
            if title is None:
                reason = tr("Choisissez d'abord le titre source de la vignette.")
            elif (why := availability(title)) is not None:
                reason = unavailable_text(why)
            choose.setEnabled(reason is None)
            choose.setToolTip(
                reason or tr("Ouvre l'image de la vidéo pour choisir l'instant de la vignette.")
            )

        def choose_on_picture() -> None:
            title = thumbnail_title()
            if title is None:
                return
            current = self._read("thumbnail_time_ms")
            dialog = FramePickerDialog(title, current, self.window())
            try:
                accepted = dialog.exec() == FramePickerDialog.DialogCode.Accepted
                if accepted and dialog.time_ms != current:
                    apply_moment(dialog.time_ms)
            finally:
                dialog.deleteLater()

        def choose_title(index: int) -> None:
            self._push_element(
                "thumbnail_title_id", title_combo.value_at(index), tr("Vignette"), mergeable=False
            )
            refresh_choose()  # the panel does not refresh itself for its own change

        title_combo.activated.connect(choose_title)
        choose.clicked.connect(lambda _checked=False: choose_on_picture())
        refresh_choose()
        self._refreshers.append(refresh_choose)
        thumb.addRow(tr("Instant"), moment)
        # on a line of its own: beside the field it would leave it narrower than its timecode
        # at the narrowest width of the panel (the field is 43 px wide in English, 60 in French)
        thumb.addRow(choose)

    def _add_navigation_combo(self, form: QFormLayout, direction: Direction) -> None:
        path = f"navigation.{direction.value}"
        label = tr(_DIRECTION_LABELS[direction])
        combo = ValueCombo()

        def populate() -> None:
            menu = self._menu()
            if menu is None or not self._ids:
                return
            current = self._read(path)
            options: list[tuple[Any, str]] = [(None, tr("(aucun)"))]
            for number, other in enumerate(menu.buttons(), 1):
                if other.id != self._ids[0]:
                    options.append((other.id, f"{number}. {other.label}"))
            if current is not None and all(value != current for value, _ in options):
                options.append((current, tr("(bouton introuvable)")))
            combo.set_options(options)
            combo.select_value(current)

        populate()
        combo.activated.connect(
            lambda i: self._push_element(
                path,
                combo.value_at(i),
                tr("Navigation {direction}").format(direction=label.lower()),
                mergeable=False,
            )
        )
        self._refreshers.append(populate)
        form.addRow(label, combo)

    def _auto_navigation(self) -> None:
        if self._doc is None or self._menu_id is None:
            return
        self._pushing = True
        try:
            ops.apply_auto_navigation(self._doc, self._menu_id)
        finally:
            self._pushing = False
        self.refresh()

    def _toggle_default(self, checked: bool, button_id: str) -> None:
        self._set_default_button(button_id if checked else None)

    def _set_default_button(self, button_id: str | None) -> None:
        if self._doc is None or self._menu_id is None:
            return
        self._pushing = True
        try:
            ops.set_default_button(self._doc, self._menu_id, button_id)
        finally:
            self._pushing = False
        self.refresh()
