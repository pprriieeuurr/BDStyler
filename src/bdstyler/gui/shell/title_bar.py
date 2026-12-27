"""The title bar, as in the concept drawings: the icon, the name of the project and whether it
is saved, the File view, save, undo and redo, the choice between editing and simulation, the
search, and the buttons of the window. Over the File view, a back button and the search of the
templates instead.

It is the title bar of the window on Windows (:mod:`bdstyler.gui.design.chrome`); elsewhere the
system draws one above it, and it leaves out the buttons of the window, and the icon and the name
of the project, which that title bar shows.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QEvent, QObject, QSize, Qt, Signal
from PySide6.QtGui import QAction, QActionEvent, QIcon, QKeySequence, QResizeEvent, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from bdstyler.i18n import tr

from ..design import icons
from ..design.dialog import app_badge, window_button
from ..design.tokens import Metrics, current
from ..design.widgets import ElidedLabel, Pill, SegmentedControl, separator
from ..document import ProjectDocument
from .commands import FIELD_MARGINS, CommandButton, CommandSearch, plain_text, tool_tip

__all__ = ["ActionButton", "TitleBar", "WindowButtons", "saved_state"]


def saved_state(doc: ProjectDocument) -> str:
    """Whether the changes of the project are saved, in words."""
    if doc.is_modified:
        return tr("Modifications non enregistrées")
    return tr("Enregistré") if doc.path is not None else tr("Pas encore enregistré")


class ActionButton(CommandButton):
    """An icon that follows an action: its state, its name and shortcut in the tool tip."""

    def __init__(self, action: QAction, icon_name: str, size: int = 18) -> None:
        super().__init__()
        self._icon_name = icon_name
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.setIconSize(QSize(size, size))
        self.setDefaultAction(action)
        self._restore_look()

    def actionEvent(self, event: QActionEvent) -> None:
        super().actionEvent(event)  # Qt copies the icon of the action again
        if event.type() == QEvent.Type.ActionChanged:
            self._restore_look()

    def restyle(self) -> None:
        """The colors changed: the icon is drawn again."""
        self._restore_look()

    def _restore_look(self) -> None:
        self.setIcon(icons.themed_icon(self._icon_name, current()))
        action = self.defaultAction()
        if action is not None:
            self.setToolTip(tool_tip(action))
            self.setAccessibleName(plain_text(action.text()).rstrip("…"))


#: The narrowest a search field of the bar gets (px), and its stretch against the space before it:
#: it takes the room first, up to the width its placeholder wants. Its narrowest makes up for the
#: room that the bar keeps for the mark of unsaved changes.
_SEARCH_LEAST = 104
_SEARCH_STRETCH = 100


def _width_of(field: QLineEdit, prompt: str, width: int) -> int:
    """``width``, or more where ``prompt``, beside the icons of ``field``, would not fit."""
    field.ensurePolished()
    text = field.fontMetrics().horizontalAdvance(prompt)
    return max(width, min(text + FIELD_MARGINS, width + 50))


class WindowButtons(QWidget):
    """Minimize, maximize and close, drawn by BDStyler."""

    def __init__(self, window: QWidget, height: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._window = window
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        size = QSize(46, height - 1)
        self.minimize_button = window_button("minimize", tr("Réduire"), size=size)
        self.maximize_button = window_button("maximize", tr("Agrandir"), size=size)
        self.close_button = window_button("window_close", tr("Fermer"), size=size, close=True)
        self.minimize_button.clicked.connect(window.showMinimized)
        self.maximize_button.clicked.connect(self.toggle_maximized)
        self.close_button.clicked.connect(window.close)
        for button in (self.minimize_button, self.maximize_button, self.close_button):
            layout.addWidget(button)
        window.installEventFilter(self)

    def set_height(self, height: int) -> None:
        for button in (self.minimize_button, self.maximize_button, self.close_button):
            button.setFixedSize(46, height - 1)

    def toggle_maximized(self) -> None:
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._window and event.type() == QEvent.Type.WindowStateChange:
            maximized = self._window.isMaximized()
            self.maximize_button.set_icon_name("restore" if maximized else "maximize")
            text = tr("Niveau inférieur") if maximized else tr("Agrandir")
            self.maximize_button.setToolTip(text)
            self.maximize_button.setAccessibleName(text)
        return super().eventFilter(watched, event)


class TitleBar(QWidget):
    """The top of the window: see the module."""

    #: "Fichier" was clicked: the File view.
    fileRequested = Signal()
    #: The back button of the File view.
    backRequested = Signal()
    #: What is typed in the search of the templates.
    templateSearchChanged = Signal(str)

    def __init__(
        self,
        window: QWidget,
        *,
        save: QAction,
        undo: QAction,
        redo: QAction,
        edit: QAction,
        simulation: QAction,
        commands: Callable[[], Sequence[QAction]],
        metrics: Metrics,
    ) -> None:
        super().__init__(window)
        self.setObjectName("titleBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._window = window
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # -- the left: back, icon, name, File, save, undo, redo ---------------
        left = QWidget()
        left.setProperty("chromeDrag", True)
        row = QHBoxLayout(left)
        row.setContentsMargins(12, 0, 8, 0)
        row.setSpacing(6)
        self.back_button = QToolButton()
        self.back_button.setObjectName("backButton")
        self.back_button.setIcon(icons.themed_icon("arrow_left", current()))
        self.back_button.setIconSize(QSize(16, 16))
        self.back_button.setFixedSize(30, 30)
        self.back_button.setToolTip(tr("Revenir au projet (Échap)"))
        self.back_button.setAccessibleName(tr("Revenir au projet"))
        self.back_button.clicked.connect(self.backRequested)
        row.addWidget(self.back_button)
        self.badge = app_badge(28)
        row.addWidget(self.badge)
        row.addSpacing(4)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.setContentsMargins(0, 0, 0, 0)
        self.name_label = ElidedLabel()
        self.name_label.setObjectName("titleName")
        self.state_label = ElidedLabel()
        self.state_label.setObjectName("titleState")
        # Their own width, given up only when the bar lacks room: an elided label otherwise asks
        # for none, and the box of the names then has none.
        for text in (self.name_label, self.state_label):
            text.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        #: In place of the state where the bar is too narrow for it: changes are not saved.
        self.modified_pill = Pill(tr("Modifié"), "warning")
        self.modified_pill.setObjectName("modifiedPill")
        unsaved = tr("Modifications non enregistrées")
        self.modified_pill.setToolTip(unsaved)
        self.modified_pill.setAccessibleName(unsaved)
        self.modified_pill.hide()
        names.addStretch(1)
        names.addWidget(self.name_label)
        names.addWidget(self.state_label)
        names.addWidget(self.modified_pill, 0, Qt.AlignmentFlag.AlignLeft)
        names.addStretch(1)
        self.names_box = QWidget()
        self.names_box.setProperty("chromeDrag", True)
        self.names_box.setLayout(names)
        row.addWidget(self.names_box)
        row.addSpacing(8)
        self.file_button = QToolButton()
        self.file_button.setObjectName("fileButton")
        self.file_button.setProperty("variant", "box")
        self.file_button.setText(tr("&Fichier"))  # opens the File view, not a menu
        self.file_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.file_button.setToolTip(tr("Nouveau, ouvrir, enregistrer, compiler, graver…"))
        self.file_button.clicked.connect(self.fileRequested)
        row.addWidget(self.file_button)
        self.save_button = ActionButton(save, "save")
        self.save_button.setProperty("variant", "box")
        row.addWidget(self.save_button)
        history = QFrame()
        history.setObjectName("historyBox")
        history_row = QHBoxLayout(history)
        history_row.setContentsMargins(0, 0, 0, 0)
        history_row.setSpacing(0)
        self.undo_button = ActionButton(undo, "undo")
        self.redo_button = ActionButton(redo, "redo")
        history_row.addWidget(self.undo_button)
        history_row.addWidget(separator(Qt.Orientation.Vertical))
        history_row.addWidget(self.redo_button)
        # Its own height: a layout otherwise stretches the box to the bar, and its frame with it.
        row.addWidget(history, 0, Qt.AlignmentFlag.AlignVCenter)
        self.history_box = history
        row.addStretch(1)
        outer.addWidget(left, 1)

        # -- the middle: editing or simulation --------------------------------
        self.modes = SegmentedControl()
        self.modes.add_action("edit", edit)
        self.modes.add_action("simulation", simulation)
        outer.addWidget(self.modes, 0, Qt.AlignmentFlag.AlignCenter)

        # -- the right: searches and the buttons of the window ----------------
        right = QWidget()
        right.setProperty("chromeDrag", True)
        row = QHBoxLayout(right)
        row.setContentsMargins(8, 0, 0, 0)
        row.setSpacing(8)
        row.addStretch(1)
        self.search = CommandSearch(commands)
        row.addWidget(self.search, _SEARCH_STRETCH)
        self.template_search = QLineEdit()
        self.template_search.setObjectName("commandSearch")
        prompt = tr("Rechercher un modèle…")
        self.template_search.setPlaceholderText(prompt)
        # the placeholder alone is only a description
        self.template_search.setAccessibleName(prompt.rstrip("…"))
        self.template_search.setClearButtonEnabled(True)
        self._template_search_icon = self.template_search.addAction(
            icons.muted_icon("search", current()), QLineEdit.ActionPosition.LeadingPosition
        )
        self.template_search.textChanged.connect(self.templateSearchChanged)
        row.addWidget(self.template_search, _SEARCH_STRETCH)
        row.addSpacing(6)
        self.window_buttons = WindowButtons(window, metrics.title_height)
        row.addWidget(self.window_buttons, 0, Qt.AlignmentFlag.AlignTop)
        outer.addWidget(right, 1)

        self._left, self._right = left, right
        self._custom_chrome = True  # the bar is the title bar: see set_custom_chrome
        self._modified = False
        self._backstage = False
        self._templates_search = False
        # Escape leaves the File view from the bar as it does from the pages (the shortcut of the
        # View does not reach the bar): the search of the templates is emptied first.
        self._escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self._escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._escape.activated.connect(self._escape_pressed)
        self._escape.setEnabled(False)
        self.set_metrics(metrics)
        self.set_backstage(False)

    # ------------------------------------------------------------------ state
    def set_document(self, name: str, state: str, *, modified: bool) -> None:
        """The project shown, and whether its changes are saved (``state`` in words)."""
        self._name, self._state, self._modified = name, state, modified
        self._show_names()
        self._show_state()

    def set_backstage(self, shown: bool, *, templates: bool = False) -> None:
        """Over the File view (``shown``): a back button, and the search of the templates on the
        page that lists them; over the editor, the commands of the project.
        """
        self._backstage, self._templates_search = shown, templates
        self._escape.setEnabled(shown)  # over the editor, the search of commands has its own
        editor = (self.file_button, self.save_button, self.history_box, self.modes, self.search)
        parts: list[tuple[QWidget, bool]] = [(widget, not shown) for widget in editor]
        parts += [(self.back_button, shown), (self.template_search, shown and templates)]
        # What goes is hidden before what comes is shown: both at once widened a narrow window
        for widget, visible in sorted(parts, key=lambda part: part[1]):
            widget.setVisible(visible)
        if not shown:
            self.template_search.clear()
        self._show_names()
        self._show_state()

    def _escape_pressed(self) -> None:
        if self.template_search.hasFocus() and self.template_search.text():
            self.template_search.clear()
        else:
            self.backRequested.emit()

    def set_custom_chrome(self, custom: bool) -> None:
        """Whether the bar stands for the title bar. Its window buttons, the icon and the name of
        the project are shown only then: the title bar of the system says them otherwise.
        """
        self._custom_chrome = custom
        for widget in (self.window_buttons, self.badge, self.name_label):
            widget.setVisible(custom)
        self._show_state()

    def set_metrics(self, metrics: Metrics) -> None:
        self.setFixedHeight(metrics.title_height)
        self.window_buttons.set_height(metrics.title_height)
        width = 230 if metrics.compact else 290
        for field, prompt in (
            (self.search, self.search.prompt),
            (self.template_search, self.template_search.placeholderText()),
        ):
            # As wide as its placeholder wants while the window is wide, narrower when it is not:
            # a field of a fixed width made the window as wide as the longest placeholder asks.
            wanted = _width_of(field, prompt, width)
            field.setMaximumWidth(wanted)
            field.setMinimumWidth(min(wanted, _SEARCH_LEAST))
        self.names_box.setMaximumWidth(260 if metrics.compact else 380)
        # The mark of unsaved changes has its room from the start: shown where the bar had none,
        # it would move the commands after it, and could make a window at its narrowest grow.
        self.modified_pill.ensurePolished()
        self.names_box.setMinimumWidth(self.modified_pill.sizeHint().width())

    def _show_names(self) -> None:
        name, state = getattr(self, "_name", ""), getattr(self, "_state", "")
        self.name_label.setText(tr("BDStyler — {name}").format(name=name) if name else "BDStyler")
        self.name_label.set_short(name)  # the name of the project before that of BDStyler
        self.state_label.setText(tr("Espace Fichier & modèles") if self._backstage else state)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._show_state()

    def _show_state(self) -> None:
        # Narrow windows give up the state of the project before the commands, under the title
        # bar of the system too. A mark stays where changes are not saved.
        whole = self.width() > 1000 or self._backstage
        self.state_label.setVisible(whole)
        self.modified_pill.setVisible(not whole and self._modified)

    def restyle(self) -> None:
        """The colors changed: the icons of the bar are drawn again."""
        self.back_button.setIcon(icons.themed_icon("arrow_left", current()))
        self._template_search_icon.setIcon(icons.muted_icon("search", current()))

    def icon(self) -> QIcon:
        """The icon of the application, as the bar shows it."""
        return QIcon(self.badge.pixmap())
