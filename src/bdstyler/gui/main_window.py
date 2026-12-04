"""Main window: menu tabs, side panels, actions, status bar.

The window contains *no* editing logic: it translates the user's actions into calls to
:mod:`bdstyler.gui.operations` (undoable) and orchestrates the views. Dialogs are isolated in
small replaceable methods (``report_error``, ``ask_save_changes``) so that the tests can drive
the window without interaction.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from PySide6.QtCore import QByteArray, QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QDragEnterEvent,
    QDropEvent,
    QImageReader,
    QKeySequence,
)
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QDialog,
    QDockWidget,
    QFileDialog,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QTabWidget,
    QToolBar,
    QToolButton,
    QWidget,
)
from shiboken6 import isValid

from bdstyler import __version__
from bdstyler.core import locations, media_import, pipeline
from bdstyler.core.alignment import AlignMode, Axis
from bdstyler.core.project_io import FILE_EXTENSION, ProjectFormatError, load_project, save_project
from bdstyler.core.settings import SettingsStore
from bdstyler.core.slots import chapters_needed, empty_slots, natural_order
from bdstyler.core.templates import get_template
from bdstyler.i18n import tr, tr_noop, trn
from bdstyler.models import ActionKind, BackgroundKind, ButtonState, ElementKind, Project

from . import clipboard
from . import operations as ops
from .commands import SetFieldCommand
from .compile_dialog import CompileDialog, default_output_base
from .descriptions import describe_actions
from .document import ProjectDocument
from .menu_editor.items import ElementItem
from .menu_editor.scene import MenuScene
from .menu_editor.view import MenuView
from .preferences_dialog import PreferencesDialog
from .project_tree import ProjectTree
from .properties_panel import PropertiesPanel
from .qt_utils import IMAGE_FILTER, VIDEO_EXTENSIONS, VIDEO_FILTER, from_qcolor, to_qcolor
from .template_dialog import StartChoice, TemplateDialog
from .title_panel import TitlePanel

#: Filter of the project file dialog (translated when displayed: ``project_filter()``).
PROJECT_FILTER = tr_noop("Projets BDStyler (*{extension});;Tous les fichiers (*)")
ZOOM_STEP = 1.25


@dataclass
class ViewSettings:
    """Display settings shared by all the open menus."""

    snap: bool = True
    grid: bool = False
    safe_area: bool = False
    navigation: bool = False
    badges: bool = True
    preview: ButtonState = ButtonState.NORMAL
    simulation: bool = False


class MainWindow(QMainWindow):
    def __init__(
        self,
        document: ProjectDocument | None = None,
        *,
        restore_state: bool = True,
        settings: SettingsStore | None = None,
    ) -> None:
        super().__init__()
        #: Preferences (recent projects, ffmpeg folder); without a file if not provided.
        self.settings_store = settings if settings is not None else SettingsStore()
        self._doc: ProjectDocument | None = None
        self._scenes: dict[str, MenuScene] = {}
        self._views: dict[str, MenuView] = {}
        self._view_settings = ViewSettings()
        self._restore_state = restore_state

        # Extension points: replaced by the tests to avoid modal dialogs.
        self.report_error: Callable[[str, str], None] = self._show_error_box
        self.show_information: Callable[[str, str], None] = self._show_information_box
        self.ask_save_changes: Callable[[], QMessageBox.StandardButton] = self._ask_save_changes_box
        #: Missing files on opening: folder to look for them in, or ``None`` (without them).
        self.ask_missing_folder: Callable[[list[Path], str], Path | None] = (
            self._ask_missing_folder_box
        )
        #: Video of a title (its name is given): file chosen, or ``None``.
        self.choose_video: Callable[[str], Path | None] = self._choose_video_box
        #: Start dialog (templates; at startup, the projects to open too): choice, or ``None``.
        self.choose_start: Callable[[bool], StartChoice | None] = self._choose_start_box
        # … and to compile without really encoding (simulated writer and ISO image).
        self.disc_writer: Callable[[], pipeline.BdmvWriter] = pipeline.default_writer
        self.iso_backend: Callable[[], pipeline.IsoBackend | None] = pipeline.default_iso_backend
        self.compile_dialog: CompileDialog | None = None

        self.setAcceptDrops(True)
        self.resize(1440, 900)
        self._tabs = QTabWidget()
        self._tabs.setTabsClosable(True)
        self._tabs.setMovable(True)
        self._tabs.setDocumentMode(True)
        self.setCentralWidget(self._tabs)

        self._build_docks()
        self._build_actions()
        self._build_menus()
        self._build_toolbars()
        self._build_statusbar()
        QApplication.clipboard().dataChanged.connect(self._on_clipboard_changed)

        self._tabs.currentChanged.connect(self._on_tab_changed)
        self._tabs.tabCloseRequested.connect(self._on_tab_close_requested)
        self.set_document(document if document is not None else ProjectDocument())
        if restore_state:
            self._restore_geometry()

    # ================================================================== construction
    def _build_docks(self) -> None:
        self._tree = ProjectTree()
        self._tree.menuActivated.connect(self.open_menu)
        self._tree.addMenuRequested.connect(self.new_menu)
        self._tree.addTitleRequested.connect(self.add_titles)
        self._tree.renameRequested.connect(self._rename_requested)
        self._tree.deleteRequested.connect(self._delete_requested)
        self._tree.setMainMenuRequested.connect(self.set_main_menu)
        self._tree.analyzeRequested.connect(self.reanalyze_title)
        self._tree.reportRequested.connect(self.show_title_report)
        self._tree.titleSelected.connect(self.show_title)
        self._tree.chooseVideoRequested.connect(self.choose_title_video)
        self._tree.removeSlotsRequested.connect(self.remove_empty_slots)
        self._tree_dock = self._dock(
            tr("Projet"), "dock-project", self._tree, Qt.DockWidgetArea.LeftDockWidgetArea
        )

        self._props = PropertiesPanel()
        self._props_dock = self._dock(
            tr("Propriétés"), "dock-properties", self._props, Qt.DockWidgetArea.RightDockWidgetArea
        )
        self._title_panel = TitlePanel()
        self._title_panel.analyzeRequested.connect(self.reanalyze_title)
        self._title_panel.reportRequested.connect(self.show_title_report)
        self._title_panel.chooseVideoRequested.connect(self.choose_title_video)
        self._title_dock = self._dock(
            tr("Titre"), "dock-title", self._title_panel, Qt.DockWidgetArea.RightDockWidgetArea
        )
        # The two panels share the same space: one tab each, properties in front.
        self.tabifyDockWidget(self._props_dock, self._title_dock)
        self.resizeDocks([self._props_dock], [400], Qt.Orientation.Horizontal)
        self._props_dock.raise_()

    def _dock(self, title: str, name: str, widget: QWidget, area: Qt.DockWidgetArea) -> QDockWidget:
        dock = QDockWidget(title, self)
        dock.setObjectName(name)  # required for saveState()
        dock.setWidget(widget)
        self.addDockWidget(area, dock)
        return dock

    def _make_action(
        self,
        text: str,
        slot: Callable[..., object],
        *,
        shortcut: str | QKeySequence.StandardKey | None = None,
        checkable: bool = False,
        checked: bool = False,
        tip: str = "",
    ) -> QAction:
        action = QAction(text, self)
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
        if tip:
            action.setStatusTip(tip)
        if checkable:
            action.setCheckable(True)
            action.setChecked(checked)
            action.toggled.connect(slot)
        else:
            action.triggered.connect(lambda _checked=False, s=slot: s())
        return action

    def _build_actions(self) -> None:
        a = self._make_action
        SK = QKeySequence.StandardKey
        # File
        self.act_new = a(
            tr("&Nouveau projet…"),
            self.new_project,
            shortcut=SK.New,
            tip=tr("Partir d'un modèle (menus et boutons prêts) ou d'un projet vide"),
        )
        self.act_open = a(tr("&Ouvrir…"), self.open_project, shortcut=SK.Open)
        self.act_save = a(tr("&Enregistrer"), self.save, shortcut=SK.Save)
        self.act_save_as = a(tr("Enregistrer &sous…"), self.save_as, shortcut="Ctrl+Shift+S")
        self.act_compile = a(
            tr("&Compiler le disque…"),
            self.compile_disc,
            shortcut="Ctrl+Shift+B",
            tip=tr("Encoder les films, écrire le dossier BDMV et, au choix, l'image ISO"),
        )
        self.act_quit = a(tr("&Quitter"), self.close, shortcut=SK.Quit)
        self.act_clear_recent = a(tr("&Vider la liste"), self.clear_recent_projects)
        # Edit
        self.act_undo = a(tr("&Annuler"), self._undo, shortcut=SK.Undo)
        self.act_redo = a(tr("&Rétablir"), self._redo, shortcut=SK.Redo)
        self.act_cut = a(tr("Co&uper"), self.cut_selection, shortcut=SK.Cut)
        self.act_copy = a(tr("&Copier"), self.copy_selection, shortcut=SK.Copy)
        self.act_paste = a(tr("C&oller"), self.paste, shortcut=SK.Paste)
        # Their keys only act in the menu editor: in a list, a table or a field, Ctrl+X, Ctrl+C
        # and Ctrl+V keep handling text. The entries of the Edit menu work from anywhere.
        for action in (self.act_cut, self.act_copy, self.act_paste):
            action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._tabs.addActions([self.act_cut, self.act_copy, self.act_paste])
        self.act_delete = a(tr("&Supprimer"), self.delete_selection, shortcut=SK.Delete)
        self.act_duplicate = a(tr("&Dupliquer"), self.duplicate_selection, shortcut="Ctrl+D")
        self.act_select_all = a(tr("&Tout sélectionner"), self.select_all, shortcut=SK.SelectAll)
        align_tip = tr("Sur l'ensemble de la sélection ; un élément seul s'aligne sur le menu")
        self.align_actions: dict[AlignMode, QAction] = {
            mode: a(tr(label), partial(self.align, mode), tip=align_tip)
            for mode, label in ops.ALIGN_LABELS.items()
        }
        distribute_tip = tr(
            "Espaces égaux entre au moins trois éléments ; les deux extrêmes ne bougent pas"
        )
        self.distribute_actions: dict[Axis, QAction] = {
            axis: a(tr(label), partial(self.distribute, axis), tip=distribute_tip)
            for axis, label in ops.DISTRIBUTE_LABELS.items()
        }
        self.act_front = a(
            tr("Premier plan"), partial(self.reorder, "front"), shortcut="Ctrl+Shift+]"
        )
        self.act_forward = a(tr("Avancer"), partial(self.reorder, "forward"), shortcut="Ctrl+]")
        self.act_backward = a(tr("Reculer"), partial(self.reorder, "backward"), shortcut="Ctrl+[")
        self.act_back = a(
            tr("Arrière-plan"), partial(self.reorder, "back"), shortcut="Ctrl+Shift+["
        )
        self.act_preferences = a(
            tr("&Préférences…"),
            self.edit_preferences,
            shortcut=SK.Preferences,
            tip=tr("Dossier de ffmpeg et ffprobe"),
        )
        self.act_preferences.setMenuRole(QAction.MenuRole.PreferencesRole)
        # Menus
        self.act_new_menu = a(tr("&Nouveau menu"), self.new_menu)
        self.act_rename_menu = a(tr("&Renommer le menu…"), self.rename_menu)
        self.act_delete_menu = a(tr("&Supprimer le menu"), self.delete_menu)
        self.act_set_main = a(tr("Définir comme menu &principal"), self.set_main_menu)
        self.act_add_text = a(
            tr("&Texte"), partial(self.add_element, ElementKind.TEXT), shortcut="T"
        )
        self.act_add_image = a(tr("&Image…"), self.add_image)
        self.act_add_shape = a(tr("&Forme"), partial(self.add_element, ElementKind.SHAPE))
        self.act_add_button = a(
            tr("&Bouton"), partial(self.add_element, ElementKind.BUTTON), shortcut="B"
        )
        self.act_bg_color = a(tr("Fond : &couleur…"), self.choose_background_color)
        self.act_bg_image = a(tr("Fond : &image…"), self.choose_background_image)
        self.act_auto_nav = a(
            tr("Na&vigation automatique des boutons"),
            self.auto_navigation,
            tip=tr("Recalcule les voisins haut/bas/gauche/droite d'après la position des boutons"),
        )
        # Titles
        self.act_add_title = a(
            tr("&Ajouter des vidéos…"),
            self.add_titles,
            tip=tr(
                "Les vidéos remplissent d'abord les emplacements libres, dans l'ordre de leurs "
                "noms ; les autres deviennent de nouveaux titres"
            ),
        )
        self.act_remove_slots = a(
            tr("&Retirer les emplacements vides"),
            self.remove_empty_slots,
            tip=tr("Retire les titres sans vidéo et les boutons qui y mènent"),
        )
        # View
        self.act_zoom_in = a(tr("Zoom a&vant"), self.zoom_in, shortcut=SK.ZoomIn)
        self.act_zoom_out = a(tr("Zoom a&rrière"), self.zoom_out, shortcut=SK.ZoomOut)
        self.act_zoom_fit = a(tr("Ajuster à la &fenêtre"), self.zoom_fit, shortcut="Ctrl+0")
        self.act_zoom_100 = a("&" + _zoom_text(1.0), self.zoom_100, shortcut="Ctrl+1")
        s = self._view_settings
        self.act_grid = a(
            tr("&Grille"),
            partial(self._set_view_flag, "grid"),
            shortcut="Ctrl+'",
            checkable=True,
            checked=s.grid,
        )
        self.act_snap = a(
            tr("&Magnétisme"), partial(self._set_view_flag, "snap"), checkable=True, checked=s.snap
        )
        self.act_safe = a(
            tr("&Zones de sécurité (action 93 %, titre 90 %)"),
            partial(self._set_view_flag, "safe_area"),
            checkable=True,
            checked=s.safe_area,
        )
        self.act_links = a(
            tr("&Liens de navigation"),
            partial(self._set_view_flag, "navigation"),
            checkable=True,
            checked=s.navigation,
        )
        self.act_badges = a(
            tr("Numéros des &boutons"),
            partial(self._set_view_flag, "badges"),
            checkable=True,
            checked=s.badges,
        )
        self._state_group = QActionGroup(self)
        self._state_group.setExclusive(True)
        self.state_actions: dict[ButtonState, QAction] = {}
        for state, label in (
            (ButtonState.NORMAL, tr("État &normal")),
            (ButtonState.SELECTED, tr("État &sélectionné")),
            (ButtonState.ACTIVATED, tr("État &activé")),
        ):
            action = a(
                label,
                partial(self._set_preview_state, state),
                checkable=True,
                checked=state is s.preview,
            )
            self._state_group.addAction(action)
            self.state_actions[state] = action
        self.act_simulation = a(
            tr("Mode s&imulation (télécommande)"),
            self.set_simulation,
            shortcut="F5",
            checkable=True,
            tip=tr("Flèches : naviguer · Entrée : valider · F5 : revenir à l'édition"),
        )
        # Help
        self.act_about = a(tr("À &propos de BDStyler"), self.about)
        self.act_about_qt = a(tr("À propos de &Qt"), QApplication.aboutQt)

    def _build_menus(self) -> None:
        bar = self.menuBar()
        file_menu = bar.addMenu(tr("&Fichier"))
        file_menu.addActions([self.act_new, self.act_open])
        self._recent_menu = QMenu(tr("Projets &récents"), self)
        self._recent_menu.triggered.connect(self._on_recent_triggered)
        file_menu.addMenu(self._recent_menu)
        self._refresh_recent_menu()
        file_menu.addActions([self.act_save, self.act_save_as])
        file_menu.addSeparator()
        file_menu.addAction(self.act_compile)
        file_menu.addSeparator()
        file_menu.addAction(self.act_quit)

        edit_menu = bar.addMenu(tr("&Édition"))
        edit_menu.addActions([self.act_undo, self.act_redo])
        edit_menu.addSeparator()
        edit_menu.addActions(
            [
                self.act_cut,
                self.act_copy,
                self.act_paste,
                self.act_duplicate,
                self.act_delete,
                self.act_select_all,
            ]
        )
        edit_menu.addSeparator()
        self._align_menu = QMenu(tr("Ali&gner"), self)
        aligns = list(self.align_actions.values())
        self._align_menu.addActions(aligns[:3])  # horizontally
        self._align_menu.addSeparator()
        self._align_menu.addActions(aligns[3:])  # vertically
        self._align_menu.addSeparator()
        self._align_menu.addActions(list(self.distribute_actions.values()))
        edit_menu.addMenu(self._align_menu)
        edit_menu.addSeparator()
        edit_menu.addActions([self.act_front, self.act_forward, self.act_backward, self.act_back])
        edit_menu.addSeparator()
        edit_menu.addAction(self.act_preferences)

        menu_menu = bar.addMenu(tr("&Menu"))
        menu_menu.addActions(
            [self.act_new_menu, self.act_rename_menu, self.act_delete_menu, self.act_set_main]
        )
        menu_menu.addSeparator()
        add_menu = menu_menu.addMenu(tr("&Ajouter"))
        add_menu.addActions(
            [self.act_add_text, self.act_add_image, self.act_add_shape, self.act_add_button]
        )
        background = menu_menu.addMenu(tr("Arrièr&e-plan"))
        background.addActions([self.act_bg_color, self.act_bg_image])
        menu_menu.addSeparator()
        menu_menu.addAction(self.act_auto_nav)

        bar.addMenu(tr("&Titres")).addActions([self.act_add_title, self.act_remove_slots])

        view_menu = bar.addMenu(tr("&Affichage"))
        view_menu.addActions(
            [self.act_zoom_in, self.act_zoom_out, self.act_zoom_fit, self.act_zoom_100]
        )
        view_menu.addSeparator()
        view_menu.addActions(
            [self.act_grid, self.act_snap, self.act_safe, self.act_links, self.act_badges]
        )
        view_menu.addSeparator()
        view_menu.addActions(list(self.state_actions.values()))
        view_menu.addSeparator()
        view_menu.addAction(self.act_simulation)
        view_menu.addSeparator()
        view_menu.addActions(
            [self._tree_dock.toggleViewAction(), self._props_dock.toggleViewAction()]
        )

        help_menu = bar.addMenu(tr("A&ide"))
        help_menu.addActions([self.act_about, self.act_about_qt])

    def _build_toolbars(self) -> None:
        def bar(name: str, title: str, actions: list[QAction | None]) -> QToolBar:
            toolbar = self.addToolBar(title)
            toolbar.setObjectName(f"toolbar-{name}")  # stable: finds the saved state again
            toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            for action in actions:
                toolbar.addSeparator() if action is None else toolbar.addAction(action)
            return toolbar

        bar(
            "fichier",
            tr("Fichier"),
            [
                self.act_new,
                self.act_open,
                self.act_save,
                None,
                self.act_add_title,
                self.act_compile,
            ],
        )
        bar("édition", tr("Édition"), [self.act_undo, self.act_redo])
        align = self._align_menu.menuAction()
        items = bar(
            "éléments",
            tr("Éléments"),
            [
                self.act_add_text,
                self.act_add_image,
                self.act_add_shape,
                self.act_add_button,
                None,
                align,
            ],
        )
        button = items.widgetForAction(align)
        if isinstance(button, QToolButton):  # one click opens the list of alignments
            button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        bar(
            "affichage",
            tr("Affichage"),
            [
                self.act_zoom_out,
                self.act_zoom_fit,
                self.act_zoom_in,
                None,
                *self.state_actions.values(),
                None,
                self.act_simulation,
            ],
        )

    def _build_statusbar(self) -> None:
        status = self.statusBar()
        self._selection_label = QLabel("")
        self._cursor_label = QLabel("")
        self._zoom_label = QLabel("")
        for label in (self._selection_label, self._cursor_label, self._zoom_label):
            label.setMinimumWidth(90)
            status.addPermanentWidget(label)

    # ====================================================================== document
    @property
    def document(self) -> ProjectDocument:
        assert self._doc is not None
        return self._doc

    def set_document(self, doc: ProjectDocument) -> None:
        """Replaces the displayed project (new project, opening a file)."""
        old = self._doc
        for menu_id in list(self._views):
            self._discard_tab(menu_id)
        if old is not None:
            old.blockSignals(True)
            old.deleteLater()
        self._doc = doc
        self._bind(doc)
        self._update_title_actions()
        self._tree.set_document(doc)
        self._title_panel.set_context(doc, None)
        main = doc.project.main_menu()
        if main is not None:
            self.open_menu(main.id)
        self._sync_panels()
        self._update_window_title()
        self._update_undo_actions()
        self._update_actions()

    def _alive(self) -> bool:
        """False while the window is being destroyed.

        Qt destroys the child widgets *before* cutting the window's connections: a scene or a
        document that emits a signal at that moment would call widgets already deleted.
        """
        return (
            isValid(self._tabs)
            and isValid(self._props)
            and isValid(self._tree)
            and isValid(self._title_panel)
        )

    def _bind(self, doc: ProjectDocument) -> None:
        # Only bound methods of Qt objects (never a lambda): Qt then cuts the connection by itself
        # when the receiver is destroyed.
        doc.menuAdded.connect(self.open_menu)
        doc.menuRemoved.connect(self._discard_tab)
        doc.menuChanged.connect(self._on_menu_changed)
        doc.elementChanged.connect(self._props.on_element_changed)
        doc.menuChanged.connect(self._props.on_menu_changed)
        doc.titleChanged.connect(self._title_panel.on_title_changed)
        doc.titleRemoved.connect(self._title_panel.on_title_removed)
        for signal in (
            doc.titleAdded,
            doc.menuAdded,
            doc.menuRemoved,
            doc.menuChanged,  # a renamed menu changes the label of the end-of-playback actions
            doc.projectChanged,
        ):
            signal.connect(self._title_panel.on_project_changed)
        for signal in (
            doc.titleAdded,
            doc.titleRemoved,
            doc.titleChanged,
            doc.menuAdded,
            doc.menuRemoved,
            doc.projectChanged,
        ):
            signal.connect(self._on_structure_changed)
        doc.modifiedChanged.connect(self._on_modified_changed)
        doc.pathChanged.connect(self._update_window_title)
        # We use the *values carried* by the signals rather than reading the stack again: during
        # its destruction, QUndoStack still emits signals while its Python wrapper can no longer
        # be used.
        stack = doc.undo_stack
        stack.canUndoChanged.connect(self.act_undo.setEnabled)
        stack.canRedoChanged.connect(self.act_redo.setEnabled)
        stack.undoTextChanged.connect(self._on_undo_text_changed)
        stack.redoTextChanged.connect(self._on_redo_text_changed)

    def _on_modified_changed(self, modified: bool) -> None:
        if self._alive():
            self.setWindowModified(modified)

    def _on_undo_text_changed(self, text: str) -> None:
        if self._alive():
            self.act_undo.setText(_undo_label(text))

    def _on_redo_text_changed(self, text: str) -> None:
        if self._alive():
            self.act_redo.setText(_redo_label(text))

    def _on_structure_changed(self, *_args: object) -> None:
        if self._alive():
            self._props.on_project_changed()
            self._update_title_actions()

    def _update_title_actions(self) -> None:
        self.act_remove_slots.setEnabled(bool(empty_slots(self.document.project)))

    # ------------------------------------------------------------------ tabs
    def current_view(self) -> MenuView | None:
        if not isValid(self._tabs):
            return None
        widget = self._tabs.currentWidget()
        return widget if isinstance(widget, MenuView) else None

    def current_scene(self) -> MenuScene | None:
        view = self.current_view()
        return view.menu_scene if view is not None else None

    def open_menu_ids(self) -> list[str]:
        """Identifiers of the open menus, in tab order."""
        widgets = (self._tabs.widget(index) for index in range(self._tabs.count()))
        return [w.menu_scene.menu_id for w in widgets if isinstance(w, MenuView)]

    def open_menu(self, menu_id: str) -> MenuView | None:
        """Shows the menu in a tab (creating one if needed) and gives it the focus."""
        doc = self._doc
        menu = doc.project.get_menu(menu_id) if doc is not None else None
        if doc is None or menu is None:
            return None
        view = self._views.get(menu_id)
        if view is None:
            scene = MenuScene(doc, menu_id, self)
            self._apply_view_settings(scene)
            view = MenuView(scene)
            # Bound methods + self.sender() (see _alive): no partial/lambda.
            scene.selectionChanged.connect(self._on_scene_selection_changed)
            scene.editRequested.connect(self._on_edit_requested)
            scene.buttonActivated.connect(self._on_button_activated)
            view.zoomChanged.connect(self._on_zoom_changed)
            view.cursorMoved.connect(self._on_cursor_moved)
            view.filesDropped.connect(self._on_files_dropped)
            view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            view.customContextMenuRequested.connect(self._on_context_menu_requested)
            self._scenes[menu_id] = scene
            self._views[menu_id] = view
            self._tabs.addTab(view, menu.name)
        self._tabs.setCurrentWidget(view)
        return view

    def _discard_tab(self, menu_id: str) -> None:
        view = self._views.pop(menu_id, None)
        scene = self._scenes.pop(menu_id, None)
        if scene is not None:
            scene.dispose()
        if view is not None:
            index = self._tabs.indexOf(view)
            if index >= 0:
                self._tabs.removeTab(index)
            view.setScene(None)
            view.deleteLater()
        if scene is not None:
            scene.deleteLater()
        self._sync_panels()
        self._update_actions()

    def _on_tab_close_requested(self, index: int) -> None:
        widget = self._tabs.widget(index)
        if isinstance(widget, MenuView):
            self._discard_tab(widget.menu_scene.menu_id)  # closes the tab, not the menu

    def _on_tab_changed(self, _index: int) -> None:
        self._sync_panels()
        self._update_actions()
        view = self.current_view()
        self._zoom_label.setText(_zoom_text(view.zoom) if view is not None else "")

    def _on_menu_changed(self, menu_id: str) -> None:
        view, doc = self._views.get(menu_id), self._doc
        menu = doc.project.get_menu(menu_id) if doc is not None else None
        if view is not None and menu is not None:
            self._tabs.setTabText(self._tabs.indexOf(view), menu.name)

    # ------------------------------------------------------------ synchronization
    def _sync_panels(self) -> None:
        if not self._alive():
            return
        scene = self.current_scene()
        if scene is None or self._doc is None:
            self._props.set_context(self._doc, None, [])
            self._selection_label.setText("")
            return
        selected = scene.selected_ids()
        self._props.set_context(self._doc, scene.menu_id, selected)
        self._selection_label.setText(
            trn("{count} sélectionné", "{count} sélectionnés", len(selected)).format(
                count=len(selected)
            )
            if selected
            else ""
        )

    def _on_scene_selection_changed(self) -> None:
        scene = self.sender()
        if self._alive() and isinstance(scene, MenuScene) and scene is self.current_scene():
            self._sync_panels()
            self._update_actions()

    def _on_edit_requested(self, _element_id: str) -> None:
        if self._alive():
            self._props.focus_primary_field()

    def _on_clipboard_changed(self) -> None:
        if self._alive():
            self._update_actions()  # "Paste" follows what the clipboard holds

    def _on_zoom_changed(self, zoom: float) -> None:
        view = self.sender()
        if self._alive() and isinstance(view, MenuView) and view is self.current_view():
            self._zoom_label.setText(_zoom_text(zoom))

    def _on_cursor_moved(self, x: int, y: int) -> None:
        if self._alive():
            self._cursor_label.setText(f"{x}, {y}")

    def _update_window_title(self, *_args: object) -> None:
        if not self._alive():
            return
        name = self._doc.display_name() if self._doc is not None else "BDStyler"
        self.setWindowTitle(tr("{name}[*] — BDStyler").format(name=name))
        self.setWindowModified(bool(self._doc is not None and self._doc.is_modified))

    def _update_undo_actions(self, *_args: object) -> None:
        if self._doc is None or not self._alive():
            return
        stack = self._doc.undo_stack
        self.act_undo.setEnabled(stack.canUndo())
        self.act_redo.setEnabled(stack.canRedo())
        self.act_undo.setText(_undo_label(stack.undoText()))
        self.act_redo.setText(_redo_label(stack.redoText()))

    def _update_actions(self) -> None:
        if not self._alive():
            return
        scene = self.current_scene()
        editing = scene is not None and not self._view_settings.simulation
        selected = scene.selected_ids() if scene is not None and editing else []
        has_selection = bool(selected)
        for action in (
            self.act_add_text,
            self.act_add_image,
            self.act_add_shape,
            self.act_add_button,
            self.act_bg_color,
            self.act_bg_image,
            self.act_auto_nav,
            self.act_select_all,
        ):
            action.setEnabled(editing)
        for action in (
            self.act_cut,
            self.act_copy,
            self.act_delete,
            self.act_duplicate,
            self.act_front,
            self.act_forward,
            self.act_backward,
            self.act_back,
            self._align_menu.menuAction(),
            *self.align_actions.values(),
        ):
            action.setEnabled(has_selection)
        for action in self.distribute_actions.values():
            action.setEnabled(len(selected) >= 3)
        self.act_paste.setEnabled(editing and clipboard.has_elements())
        for action in (self.act_rename_menu, self.act_delete_menu, self.act_set_main):
            action.setEnabled(scene is not None)
        for action in (self.act_zoom_in, self.act_zoom_out, self.act_zoom_fit, self.act_zoom_100):
            action.setEnabled(scene is not None)

    # ====================================================================== files
    def new_project(self) -> None:
        """File → New project: the templates of the start dialog, the empty project first."""
        choice = self.choose_start(False)
        if choice is not None:
            self._start(choice)

    def show_start_dialog(self) -> None:
        """At startup without a project to open: the templates, the recent projects, opening."""
        choice = self.choose_start(True)
        if choice is not None:
            self._start(choice)

    def _start(self, choice: StartChoice) -> None:
        if choice.path is not None:
            self.open_recent(choice.path)
        elif choice.browse:
            self.open_project()
        elif choice.template is not None and self._confirm_discard_changes():
            self.new_from_template(choice.template)

    def new_from_template(self, key: str) -> None:
        """Replaces the project, without asking, by a new one made from the template ``key``."""
        template = get_template(key)
        self.set_document(ProjectDocument(template.build()))
        free = len(empty_slots(self.document.project))
        if free:
            self.statusBar().showMessage(
                trn(
                    "Modèle « {name} » : {count} emplacement vidéo à remplir. Glissez vos vidéos "
                    "dans la fenêtre, ou Titres → Ajouter des vidéos…",
                    "Modèle « {name} » : {count} emplacements vidéo à remplir. Glissez vos vidéos "
                    "dans la fenêtre, ou Titres → Ajouter des vidéos…",
                    free,
                ).format(name=template.name, count=free),
                30000,
            )

    def _choose_start_box(self, startup: bool) -> StartChoice | None:
        recent = self.settings_store.settings.recent_projects if startup else []
        dialog = TemplateDialog(
            startup=startup, recent=[path for path in recent if path.is_file()], parent=self
        )
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        choice = dialog.choice() if accepted else None
        dialog.deleteLater()
        return choice

    def open_project(self) -> None:
        if not self._confirm_discard_changes():
            return
        start = str(self.document.path.parent) if self.document.path else ""
        chosen, _ = QFileDialog.getOpenFileName(
            self, tr("Ouvrir un projet"), start, project_filter()
        )
        if chosen:
            self.open_project_path(Path(chosen))

    def open_project_path(self, path: Path) -> bool:
        try:
            project = load_project(path)
        except (OSError, ProjectFormatError) as exc:
            self.report_error(tr("Ouverture impossible"), f"{path.name}\n\n{exc}")
            return False
        project, found, missing = self._find_missing_files(project)
        document = ProjectDocument(project, path)
        if found:  # paths corrected: the project differs from its file
            document.mark_modified()
        self.set_document(document)
        self._settings_saved(self.settings_store.remember(path))
        message = tr("Projet « {name} » ouvert").format(name=path.name)
        if found:
            message += " — " + trn(
                "{count} fichier retrouvé", "{count} fichiers retrouvés", found
            ).format(count=found)
        if missing:
            message += " — " + trn(
                "{count} fichier introuvable", "{count} fichiers introuvables", len(missing)
            ).format(count=len(missing))
        self.statusBar().showMessage(message, 10000)
        return True

    def _find_missing_files(self, project: Project) -> tuple[Project, int, list[Path]]:
        """Offers to look for the project's missing files; returns the corrected project."""
        missing = locations.missing_files(project)
        found_total, note = 0, ""
        while missing:
            folder = self.ask_missing_folder(missing, note)
            if folder is None:
                break
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                found = locations.find_in_folder(missing, folder)
            finally:
                QApplication.restoreOverrideCursor()
            project = locations.relink(project, found)
            found_total += len(found)
            missing = locations.missing_files(project)
            note = (
                trn(
                    "{count} fichier retrouvé dans « {folder} ».",
                    "{count} fichiers retrouvés dans « {folder} ».",
                    len(found),
                ).format(count=len(found), folder=folder)
                if found
                else tr("Aucun n'a été retrouvé dans « {folder} ».").format(folder=folder)
            )
        return project, found_total, missing

    def _ask_missing_folder_box(self, missing: list[Path], note: str) -> Path | None:
        shown = "\n".join(f"• {path.name} — {path.parent}" for path in missing[:8])
        if len(missing) > 8:
            others = len(missing) - 8
            shown += trn("\n… et {count} autre", "\n… et {count} autres", others).format(
                count=others
            )
        count = trn(
            "{count} fichier de ce projet est introuvable",
            "{count} fichiers de ce projet sont introuvables",
            len(missing),
        ).format(count=len(missing))
        text = f"{note}\n\n" if note else ""
        text += tr(
            "{missing} :\n{shown}\n\nIndiquez un dossier où les chercher (sous-dossiers "
            "compris), ou ouvrez le projet sans eux : la compilation les signalera."
        ).format(missing=count, shown=shown)
        box = QMessageBox(QMessageBox.Icon.Warning, tr("Fichiers introuvables"), text, parent=self)
        search = box.addButton(tr("Chercher dans un dossier…"), QMessageBox.ButtonRole.ActionRole)
        box.addButton(tr("Ouvrir sans eux"), QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() is not search:
            return None
        start = str(missing[0].parent) if missing[0].parent.is_dir() else str(Path.home())
        chosen = QFileDialog.getExistingDirectory(
            self, tr("Dossier où chercher les fichiers"), start
        )
        return Path(chosen) if chosen else None

    # ------------------------------------------------------------ recent projects
    def open_recent(self, path: Path) -> bool:
        """Opens a recent project; if it no longer exists, removes it from the list."""
        if not path.is_file():
            self.report_error(
                tr("Projet introuvable"),
                tr(
                    "{path}\n\nCe projet a été déplacé ou supprimé : il est retiré de la liste "
                    "des projets récents."
                ).format(path=path),
            )
            self._settings_saved(self.settings_store.forget(path))
            return False
        if not self._confirm_discard_changes():
            return False
        return self.open_project_path(path)

    def clear_recent_projects(self) -> None:
        self._settings_saved(self.settings_store.clear_recent())

    def recent_actions(self) -> list[QAction]:
        """The project entries of the recent menu, in the displayed order."""
        return [action for action in self._recent_menu.actions() if action.data()]

    def _on_recent_triggered(self, action: QAction) -> None:
        data = action.data()
        if isinstance(data, str) and data:
            self.open_recent(Path(data))

    def _refresh_recent_menu(self) -> None:
        menu = self._recent_menu
        menu.clear()
        recent = self.settings_store.settings.recent_projects
        for number, path in enumerate(recent, start=1):
            label = path.name.replace("&", "&&")
            action = menu.addAction(f"&{number % 10}  {label}" if number <= 10 else label)
            action.setData(str(path))
            action.setStatusTip(str(path))
            action.setToolTip(str(path))
        menu.addSeparator()
        menu.addAction(self.act_clear_recent)
        menu.menuAction().setEnabled(bool(recent))

    def _settings_saved(self, error: str | None) -> None:
        """After a change of preferences: recent menu up to date, write error reported."""
        if not self._alive():
            return
        self._refresh_recent_menu()
        if error is not None:
            self.statusBar().showMessage(error, 10000)

    def edit_preferences(self) -> PreferencesDialog:
        """Opens the "Preferences" dialog (modal for this window)."""
        dialog = PreferencesDialog(self.settings_store, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()
        return dialog

    def save(self) -> bool:
        path = self.document.path
        return self.save_to(path) if path is not None else self.save_as()

    def save_as(self) -> bool:
        doc = self.document
        suggestion = str(doc.path) if doc.path else f"{doc.project.name}{FILE_EXTENSION}"
        chosen, _ = QFileDialog.getSaveFileName(
            self, tr("Enregistrer le projet"), suggestion, project_filter()
        )
        if not chosen:
            return False
        path = Path(chosen)
        if path.suffix.lower() != FILE_EXTENSION:
            path = path.with_name(path.name + FILE_EXTENSION)
        return self.save_to(path)

    def save_to(self, path: Path) -> bool:
        doc = self.document
        try:
            save_project(doc.project, path)
        except (OSError, TypeError, ValueError) as exc:
            self.report_error(tr("Enregistrement impossible"), f"{path}\n\n{exc}")
            return False
        doc.set_path(path)
        doc.mark_saved()
        self._settings_saved(self.settings_store.remember(path))
        self.statusBar().showMessage(tr("Projet enregistré : {path}").format(path=path), 4000)
        return True

    def _confirm_discard_changes(self) -> bool:
        """True if the project can be replaced/closed (saved, discarded or unchanged)."""
        doc = self._doc
        if doc is None or not doc.is_modified:
            return True
        choice = self.ask_save_changes()
        if choice == QMessageBox.StandardButton.Save:
            return self.save()
        return choice == QMessageBox.StandardButton.Discard

    def _ask_save_changes_box(self) -> QMessageBox.StandardButton:
        buttons = (
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel
        )
        return QMessageBox.question(
            self,
            "BDStyler",
            tr("Enregistrer les modifications de « {display_name} » ?").format(
                display_name=self.document.display_name()
            ),
            buttons,
            QMessageBox.StandardButton.Save,
        )

    def _show_error_box(self, title: str, text: str) -> None:
        QMessageBox.critical(self, title, text)

    def _show_information_box(self, title: str, text: str) -> None:
        QMessageBox.information(self, title, text)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._compiling():
            event.ignore()
            assert self.compile_dialog is not None
            self.compile_dialog.raise_()
            self.show_information(
                tr("Compilation en cours"),
                tr("Annulez la compilation ou attendez sa fin avant de quitter BDStyler."),
            )
            return
        if not self._confirm_discard_changes():
            event.ignore()
            return
        if self._restore_state:
            settings = QSettings("BDStyler", "BDStyler")
            settings.setValue("window/geometry", self.saveGeometry())
            settings.setValue("window/state", self.saveState())
        super().closeEvent(event)

    def _restore_geometry(self) -> None:
        settings = QSettings("BDStyler", "BDStyler")
        geometry, state = settings.value("window/geometry"), settings.value("window/state")
        if isinstance(geometry, QByteArray):
            self.restoreGeometry(geometry)
        if isinstance(state, QByteArray):
            self.restoreState(state)

    # ================================================================= compilation
    def compile_disc(self) -> CompileDialog:
        """Opens the "Compile disc" dialog, modal for this window.

        The dialog works on the project *as it is*: nothing requires saving it first.
        Only one compilation at a time: if one is already running, its dialog comes back to the
        front.
        """
        current = self.compile_dialog
        if current is not None and isValid(current):
            if current.is_running():
                current.raise_()
                current.activateWindow()
                return current
            current.deleteLater()  # dialog of a previous compilation, already closed
        dialog = CompileDialog(
            self.document.project,
            base_dir=default_output_base(self.document.path),
            writer=self.disc_writer(),
            iso_backend=self.iso_backend(),
            parent=self,
        )
        dialog.compiled.connect(self._on_compiled)
        self.compile_dialog = dialog
        dialog.open()
        return dialog

    def _compiling(self) -> bool:
        dialog = self.compile_dialog
        return dialog is not None and isValid(dialog) and dialog.is_running()

    def _on_compiled(self, report: pipeline.CompileReport) -> None:
        if self._alive():
            self.statusBar().showMessage(report.message, 15000)

    # ===================================================================== editing
    def _undo(self) -> None:
        self.document.undo_stack.undo()

    def _redo(self) -> None:
        self.document.undo_stack.redo()

    def add_element(
        self, kind: ElementKind, image_path: Path | None = None, *, at: QPointF | None = None
    ) -> str | None:
        """Adds an element at the center of the visible area (or at ``at``) and selects it."""
        scene, view = self.current_scene(), self.current_view()
        menu = scene.menu() if scene is not None else None
        if scene is None or view is None or menu is None:
            return None
        center = at if at is not None else view.mapToScene(view.viewport().rect().center())
        image_size = None
        if kind is ElementKind.IMAGE and image_path is not None:
            size = QImageReader(str(image_path)).size()
            if size.isValid():
                image_size = (size.width(), size.height())
        element = ops.new_element(
            kind, menu, (center.x(), center.y()), image_path=image_path, image_size=image_size
        )
        element_id = ops.add_element(self.document, menu.id, element)
        scene.select_ids([element_id])
        view.setFocus()
        return element_id

    def add_image(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(self, tr("Ajouter une image"), "", tr(IMAGE_FILTER))
        if chosen:
            self.add_element(ElementKind.IMAGE, Path(chosen))

    def _on_files_dropped(self, paths: list[Path], position: QPointF) -> None:
        for index, path in enumerate(paths):
            self.add_element(ElementKind.IMAGE, path, at=position + QPointF(30, 30) * index)

    def delete_selection(self) -> None:
        scene = self.current_scene()
        if scene is not None:
            ops.delete_elements(self.document, scene.menu_id, scene.selected_ids())

    def duplicate_selection(self) -> None:
        scene = self.current_scene()
        if scene is not None and scene.selected_ids():
            scene.select_ids(
                ops.duplicate_elements(self.document, scene.menu_id, scene.selected_ids())
            )

    def _copy_selected(self) -> int:
        scene = self.current_scene()
        menu = scene.menu() if scene is not None else None
        if scene is None or menu is None:
            return 0
        selected = set(scene.selected_ids())
        elements = [element for element in menu.elements if element.id in selected]
        if elements:
            clipboard.copy_elements(elements)
        return len(elements)

    def copy_selection(self) -> int:
        """Puts the selected elements on the clipboard; returns their number."""
        count = self._copy_selected()
        if count:
            self.statusBar().showMessage(
                trn("{count} élément copié", "{count} éléments copiés", count).format(count=count),
                4000,
            )
        return count

    def cut_selection(self) -> None:
        scene = self.current_scene()
        if scene is not None and self._copy_selected():
            ops.cut_elements(self.document, scene.menu_id, scene.selected_ids())

    def paste(self) -> list[str]:
        """Pastes the elements of the clipboard into the current menu and selects them."""
        scene, view = self.current_scene(), self.current_view()
        if scene is None or view is None or self._view_settings.simulation:
            return []
        pasted = ops.paste_elements(self.document, scene.menu_id, clipboard.clipboard_elements())
        if pasted:
            scene.select_ids(pasted)
            view.setFocus()
        return pasted

    def align(self, mode: AlignMode) -> int:
        """Aligns the selection (see :func:`operations.align_elements`); returns the number of
        elements moved."""
        scene = self.current_scene()
        if scene is None:
            return 0
        moved = ops.align_elements(self.document, scene.menu_id, scene.selected_ids(), mode)
        if not moved:
            self.statusBar().showMessage(tr("Rien à déplacer"), 3000)
        return moved

    def distribute(self, axis: Axis) -> int:
        """Spaces the selection evenly; returns the number of elements moved."""
        scene = self.current_scene()
        if scene is None:
            return 0
        moved = ops.distribute_elements(self.document, scene.menu_id, scene.selected_ids(), axis)
        if not moved:
            self.statusBar().showMessage(tr("Rien à déplacer"), 3000)
        return moved

    def select_all(self) -> None:
        scene = self.current_scene()
        if scene is not None:
            scene.select_all()

    def context_menu(self, view: MenuView, pos: QPoint) -> QMenu | None:
        """Menu of a right click on the canvas at ``pos`` (viewport coordinates).

        A click on an element outside the selection selects that element alone; a click beside
        the elements clears the selection. No menu in simulation mode.
        """
        if self._view_settings.simulation:
            return None
        item = _element_item_at(view, pos)
        scene = view.menu_scene
        if item is None:
            scene.clearSelection()
        elif not item.isSelected():
            scene.select_ids([item.element_id])
        menu = QMenu(view)
        menu.addActions(
            [self.act_cut, self.act_copy, self.act_paste, self.act_duplicate, self.act_delete]
        )
        menu.addSeparator()
        menu.addAction(self.act_select_all)
        menu.addMenu(self._align_menu)
        menu.addSeparator()
        menu.addActions([self.act_front, self.act_forward, self.act_backward, self.act_back])
        return menu

    def _on_context_menu_requested(self, pos: QPoint) -> None:
        view = self.sender()
        if not self._alive() or not isinstance(view, MenuView) or view is not self.current_view():
            return
        menu = self.context_menu(view, pos)
        if menu is not None:
            menu.exec(view.viewport().mapToGlobal(pos))
            menu.deleteLater()

    def reorder(self, mode: ops.ReorderMode) -> None:
        scene = self.current_scene()
        if scene is not None:
            ops.reorder_elements(self.document, scene.menu_id, scene.selected_ids(), mode)

    def auto_navigation(self) -> None:
        scene = self.current_scene()
        if scene is None:
            return
        changed = ops.apply_auto_navigation(self.document, scene.menu_id)
        self.statusBar().showMessage(
            trn(
                "Navigation recalculée pour {count} bouton",
                "Navigation recalculée pour {count} boutons",
                changed,
            ).format(count=changed)
            if changed
            else tr("Navigation déjà à jour"),
            4000,
        )

    # -------------------------------------------------------------------- background
    def choose_background_color(self) -> None:
        scene = self.current_scene()
        menu = scene.menu() if scene is not None else None
        if scene is None or menu is None:
            return
        chosen = QColorDialog.getColor(
            to_qcolor(menu.background.color),
            self,
            tr("Couleur de fond"),
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if chosen.isValid():
            self.set_background(color=from_qcolor(chosen))

    def choose_background_image(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(self, tr("Image de fond"), "", tr(IMAGE_FILTER))
        if chosen:
            self.set_background(image_path=Path(chosen))

    def set_background(self, *, color: str | None = None, image_path: Path | None = None) -> None:
        """Changes the background of the current menu (a single undo step)."""
        scene = self.current_scene()
        if scene is None:
            return
        doc, menu_id = self.document, scene.menu_id
        with doc.macro(tr("Fond du menu")):
            if image_path is not None:
                doc.undo_stack.push(
                    SetFieldCommand.for_menu(
                        doc, menu_id, "background.kind", BackgroundKind.IMAGE, tr("Fond")
                    )
                )
                doc.undo_stack.push(
                    SetFieldCommand.for_menu(
                        doc, menu_id, "background.image_path", image_path, tr("Fond")
                    )
                )
            if color is not None:
                doc.undo_stack.push(
                    SetFieldCommand.for_menu(
                        doc, menu_id, "background.kind", BackgroundKind.COLOR, tr("Fond")
                    )
                )
                doc.undo_stack.push(
                    SetFieldCommand.for_menu(doc, menu_id, "background.color", color, tr("Fond"))
                )

    # ================================================================ menus and titles
    def new_menu(self) -> None:
        ops.add_menu(self.document)  # the menuAdded signal opens the tab

    def _menu_id_or_current(self, menu_id: str | None) -> str | None:
        if isinstance(menu_id, str):
            return menu_id
        scene = self.current_scene()
        return scene.menu_id if scene is not None else None

    def rename_menu(self, menu_id: str | None = None) -> None:
        target = self._menu_id_or_current(menu_id)
        menu = self.document.project.get_menu(target) if target else None
        if menu is None:
            return
        name, accepted = QInputDialog.getText(
            self, tr("Renommer le menu"), tr("Nom du menu :"), text=menu.name
        )
        if accepted and name.strip() and name != menu.name:
            self.document.undo_stack.push(
                SetFieldCommand.for_menu(
                    self.document, menu.id, "name", name.strip(), tr("Renommer le menu")
                )
            )

    def delete_menu(self, menu_id: str | None = None) -> None:
        target = self._menu_id_or_current(menu_id)
        menu = self.document.project.get_menu(target) if target else None
        if menu is None:
            return
        if menu.elements:
            answer = QMessageBox.question(
                self,
                tr("Supprimer le menu"),
                trn(
                    "Supprimer le menu « {name} » et son élément ?\nCette action est annulable.",
                    "Supprimer le menu « {name} » et ses {count} éléments ?\nCette action est "
                    "annulable.",
                    len(menu.elements),
                ).format(name=menu.name, count=len(menu.elements)),
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        ops.delete_menu(self.document, menu.id)

    def set_main_menu(self, menu_id: str | None = None) -> None:
        target = self._menu_id_or_current(menu_id)
        if target is not None:
            self.document.undo_stack.push(
                SetFieldCommand.for_project(
                    self.document, "top_menu_id", target, tr("Menu principal")
                )
            )

    def add_titles(self) -> None:
        chosen, _ = QFileDialog.getOpenFileNames(
            self, tr("Ajouter des vidéos"), "", tr(VIDEO_FILTER)
        )
        self.add_title_paths([Path(p) for p in chosen])

    def add_title_paths(self, paths: list[Path]) -> None:
        """Analyzes each video (ffprobe), then places it: in the free slots of the project first,
        in the order of the names ("Episode 2" before "Episode 10"), then as a new title. A
        failed analysis prevents nothing.
        """
        if not paths:
            return
        analyses = self._analyze_all(natural_order(paths))
        filled, _added = ops.add_videos(self.document, analyses)
        self.statusBar().showMessage(media_import.summarize(analyses, len(filled)), 10000)

    def choose_title_video(self, title_id: str) -> None:
        """Chooses the video of a title: a free slot, or one whose video is replaced. The title
        keeps its name, its end of playback and the buttons that lead to it.
        """
        title = self.document.project.get_title(title_id)
        if title is None:
            return
        path = self.choose_video(title.name)
        if path is None:
            return
        (analysis,) = self._analyze_all([path])
        ops.assign_video(self.document, title_id, analysis)
        title = self.document.require_title(title_id)
        symbol, status = media_import.title_status(title)
        message = tr("« {name} » : {file} — {symbol} {status}").format(
            name=title.name, file=path.name, symbol=symbol, status=status
        )
        needed, count = (
            chapters_needed(self.document.project, title_id),
            max(1, len(title.chapters)),
        )
        if needed > count:
            message += " — " + tr(
                "des boutons mènent au chapitre {needed}, la vidéo n'en a que {count}"
            ).format(needed=needed, count=count)
        if analysis.error:
            message += f". {analysis.error}"
        self.statusBar().showMessage(message, 15000)
        self.show_title(title_id)

    def _choose_video_box(self, name: str) -> Path | None:
        chosen, _ = QFileDialog.getOpenFileName(
            self, tr("Vidéo de « {name} »").format(name=name), "", tr(VIDEO_FILTER)
        )
        return Path(chosen) if chosen else None

    def remove_empty_slots(self) -> None:
        """Removes the titles without a video and the buttons that lead to them (undoable)."""
        removal = ops.remove_empty_slots(self.document)
        slots = len(removal.titles)
        if not slots:
            self.statusBar().showMessage(tr("Aucun emplacement vide à retirer."), 5000)
            return
        message = trn(
            "{count} emplacement vide retiré", "{count} emplacements vides retirés", slots
        ).format(count=slots)
        if removal.button_count:
            message = tr("{slots}, avec {buttons} qui y menaient").format(
                slots=message,
                buttons=trn("{count} bouton", "{count} boutons", removal.button_count).format(
                    count=removal.button_count
                ),
            )
        self.statusBar().showMessage(
            tr("{message} (Édition → Annuler pour revenir en arrière).").format(message=message),
            10000,
        )

    def _analyze_all(self, paths: list[Path]) -> list[media_import.Analysis]:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            return [media_import.analyze(path) for path in paths]
        finally:
            QApplication.restoreOverrideCursor()

    def reanalyze_title(self, title_id: str) -> None:
        title = self.document.project.get_title(title_id)
        if title is None or title.source_path is None:
            return
        (analysis,) = self._analyze_all([title.source_path])
        if analysis.info is None:
            self.report_error(tr("Analyse impossible"), analysis.error or tr("Erreur inconnue"))
            return
        ops.apply_analysis(self.document, title_id, analysis.info)
        symbol, status = media_import.title_status(self.document.require_title(title_id))
        self.statusBar().showMessage(
            tr("« {name} » analysé : {symbol} {status}").format(
                name=title.name, symbol=symbol, status=status
            ),
            6000,
        )

    def show_title(self, title_id: str) -> None:
        """Shows the "Title" panel for this title (chapters, tracks, end of playback…)."""
        if self.document.project.get_title(title_id) is None:
            return
        if self._title_panel.title_id != title_id:
            self._title_panel.set_context(self.document, title_id)
        self._title_dock.show()
        self._title_dock.raise_()

    def show_title_report(self, title_id: str) -> None:
        title = self.document.project.get_title(title_id)
        if title is not None:
            symbol, status = media_import.title_status(title)
            lines = [f"{symbol} {status}", "", *media_import.describe_title(title)]
            self.show_information(
                tr("Analyse de « {name} »").format(name=title.name), "\n".join(lines)
            )

    def _rename_requested(self, kind: str, identifier: str) -> None:
        if kind == "menu":
            self.rename_menu(identifier)
            return
        title = self.document.project.get_title(identifier)
        if title is None:
            return
        name, accepted = QInputDialog.getText(
            self, tr("Renommer le titre"), tr("Nom du titre :"), text=title.name
        )
        if accepted and name.strip() and name != title.name:
            self.document.undo_stack.push(
                SetFieldCommand.for_title(
                    self.document, title.id, "name", name.strip(), tr("Renommer le titre")
                )
            )

    def _delete_requested(self, kind: str, identifier: str) -> None:
        if kind == "menu":
            self.delete_menu(identifier)
        else:
            ops.delete_title(self.document, identifier)

    # =================================================================== view
    def _apply_view_settings(self, scene: MenuScene) -> None:
        s = self._view_settings
        scene.set_snap(s.snap)
        scene.set_show_grid(s.grid)
        scene.set_show_safe_area(s.safe_area)
        scene.set_show_navigation(s.navigation)
        scene.set_show_badges(s.badges)
        scene.set_preview_state(s.preview)
        scene.set_simulation(s.simulation)

    def _set_view_flag(self, name: str, enabled: bool) -> None:
        setattr(self._view_settings, name, enabled)
        for scene in self._scenes.values():
            self._apply_view_settings(scene)

    def _set_preview_state(self, state: ButtonState, checked: bool) -> None:
        if checked:
            self._view_settings.preview = state
            for scene in self._scenes.values():
                scene.set_preview_state(state)

    def set_simulation(self, enabled: bool) -> None:
        self._view_settings.simulation = enabled
        if self.act_simulation.isChecked() != enabled:
            self.act_simulation.setChecked(enabled)
            return  # setChecked triggered this slot again: the work is done on the second pass
        for scene in self._scenes.values():
            scene.set_simulation(enabled)
        self._sync_panels()
        self._update_actions()
        if enabled:
            view = self.current_view()
            if view is not None:
                view.setFocus()
            self.statusBar().showMessage(
                tr("Simulation : flèches pour naviguer, Entrée pour valider, F5 pour quitter"), 8000
            )
        else:
            self.statusBar().clearMessage()

    def _on_button_activated(self, button_id: str) -> None:
        scene = self.sender()
        if not self._alive() or not isinstance(scene, MenuScene):
            return
        doc = self._doc
        menu = scene.menu()
        button = menu.get_button(button_id) if menu is not None else None
        if doc is None or button is None:
            return
        actions = describe_actions(doc.project, button.actions)
        self.statusBar().showMessage(
            tr("« {label} » → {actions}").format(label=button.label, actions=actions), 8000
        )
        for action in button.actions:  # follow the first menu jump, as the player would
            if action.kind is ActionKind.JUMP_MENU:
                target = doc.project.get_menu(action.menu_id) or doc.project.main_menu()
                if target is not None and target.id != scene.menu_id:
                    self.open_menu(target.id)
                    reopened = self._scenes.get(target.id)
                    if reopened is not None and self._view_settings.simulation:
                        reopened.set_simulation(False)
                        reopened.set_simulation(True)  # start again from the default button
                break

    def zoom_in(self) -> None:
        if (view := self.current_view()) is not None:
            view.zoom_by(ZOOM_STEP)

    def zoom_out(self) -> None:
        if (view := self.current_view()) is not None:
            view.zoom_by(1 / ZOOM_STEP)

    def zoom_fit(self) -> None:
        if (view := self.current_view()) is not None:
            view.fit_in_view()

    def zoom_100(self) -> None:
        if (view := self.current_view()) is not None:
            view.set_zoom(1.0)

    # ================================================================= drag and drop
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._video_paths(event):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = self._video_paths(event)
        if paths:
            self.add_title_paths(paths)
            event.acceptProposedAction()

    @staticmethod
    def _video_paths(event: QDragEnterEvent | QDropEvent) -> list[Path]:
        mime = event.mimeData()
        if not mime.hasUrls():
            return []
        paths = [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]
        return [p for p in paths if p.suffix.lower() in VIDEO_EXTENSIONS]

    # ======================================================================== help
    def about(self) -> None:
        QMessageBox.about(self, tr("À propos de BDStyler"), about_text())


def about_text() -> str:
    """Text of Help → About: version, what BDStyler does, and its license (rich text)."""
    description = tr(
        "<b>BDStyler {version}</b><br>Authoring Blu-ray libre inspiré de "
        "DVDStyler.<br><br>Version de développement (pré-alpha) : menus "
        "interactifs, chapitres, pistes audio et sous-titres, compilation du "
        "dossier BDMV et de l'image ISO. Disques lus par une seule platine à ce "
        "jour : aucune compatibilité n'est promise."
    ).format(version=__version__)
    licence = tr(
        "Logiciel libre : vous pouvez le redistribuer et le modifier selon les termes de la "
        "licence publique générale GNU (GPL), version 3 ou ultérieure. Il est fourni sans "
        "aucune garantie."
    )
    return f"{description}<br><br>{licence}"


def project_filter() -> str:
    """Filter of BDStyler projects for the file dialogs, in the language of the interface."""
    return tr(PROJECT_FILTER).format(extension=FILE_EXTENSION)


def _zoom_text(zoom: float) -> str:
    """Zoom text: "31 %" in French, "31%" in English (same text as the compilation progress)."""
    return tr("{percent} %").format(percent=round(zoom * 100))


def _undo_label(action: str) -> str:
    """Undo text: "&Undo Move" for the action to undo (command text), "&Undo" without one."""
    return tr("&Annuler {action}").format(action=action) if action else tr("&Annuler")


def _redo_label(action: str) -> str:
    """Redo text: "&Redo Move" for the action to redo, "&Redo" without one."""
    return tr("&Rétablir {action}").format(action=action) if action else tr("&Rétablir")


def _element_item_at(view: MenuView, pos: QPoint) -> ElementItem | None:
    """The element under ``pos`` (viewport coordinates), its resize handles included."""
    item = view.itemAt(pos)
    while item is not None:
        if isinstance(item, ElementItem):
            return item
        item = item.parentItem()
    return None
