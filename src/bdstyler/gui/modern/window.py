"""The window of the modern interface, as in office suites: a header (quick access, name of the
project, search of commands), the ribbon, the menus and titles on the left, the editor, the
format pane on the right, a status bar with the size of the disc and the zoom — and the File
view.

:class:`ModernWindow` derives from the legacy :class:`~bdstyler.gui.main_window.MainWindow`: the
same actions, the same editor, the same panels and dialogs. Only what surrounds them differs,
through the ``_build_*`` methods and the hooks of the legacy window.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import QByteArray, QSettings, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QDropEvent,
    QGuiApplication,
    QKeySequence,
    QPalette,
)
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QMenu,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from bdstyler.core.alignment import AlignMode, Axis
from bdstyler.core.disc_start import starts_disc
from bdstyler.core.settings import ACCENT_COLORS, MODERN_INTERFACE
from bdstyler.core.slots import is_slot
from bdstyler.i18n import tr
from bdstyler.models import ButtonState, Title

from ..actions import zoom_text
from ..document import ProjectDocument
from ..main_window import MainWindow, about_text
from ..menu_editor.scene import MenuScene
from ..menu_editor.view import MenuView
from ..painting import shape_icon
from ..template_dialog import StartChoice
from .accent import ACCENT_NAMES, ask_accent, swatch_icon
from .backstage import HOME, NEW, Backstage
from .format_pane import PROPERTIES, TITLE, FormatPane
from .header import Header, saved_state
from .icons import icon, primary_icon, themed_icon
from .navigation import NavigationPane
from .ribbon import Ribbon, RibbonButton, RibbonGroup, RibbonPage, plain_text, tooltip
from .status import ZoomControls
from .theme import Theme, accented, current_theme, palette, stylesheet

__all__ = ["ModernWindow"]

#: Icon of each action of the window.
_ICONS = {
    "act_new": "new",
    "act_open": "open",
    "act_save": "save",
    "act_save_as": "save_as",
    "act_save_template": "template",
    "act_compile": "compile",
    "act_diagnose": "diagnose",
    "act_burn": "burn",
    "act_burn_folder": "burn",
    "act_quit": "quit",
    "act_undo": "undo",
    "act_redo": "redo",
    "act_cut": "cut",
    "act_copy": "copy",
    "act_paste": "paste",
    "act_delete": "delete",
    "act_duplicate": "duplicate",
    "act_select_all": "select_all",
    "act_group": "group",
    "act_ungroup": "ungroup",
    "act_front": "front",
    "act_forward": "forward",
    "act_backward": "backward",
    "act_back": "back",
    "act_preferences": "preferences",
    "act_switch_interface": "switch_interface",
    "act_choose_accent": "palette",
    "act_new_menu": "menu_new",
    "act_rename_menu": "menu_rename",
    "act_delete_menu": "menu_delete",
    "act_set_main": "star",
    "act_add_text": "text",
    "act_add_image": "image",
    "act_add_shape": "shape",
    "act_add_button": "button",
    "act_bg_color": "bg_color",
    "act_bg_image": "bg_image",
    "act_palette": "swatches",
    "act_auto_nav": "auto_nav",
    "act_add_title": "video_add",
    "act_remove_slots": "slots_remove",
    "act_title_video": "video_choose",
    "act_title_analyze": "analyze",
    "act_title_report": "report",
    "act_title_rename": "menu_rename",
    "act_title_delete": "delete",
    "act_title_start": "play",
    "act_zoom_in": "zoom_in",
    "act_zoom_out": "zoom_out",
    "act_zoom_fit": "zoom_fit",
    "act_zoom_100": "zoom_100",
    "act_grid_step": "grid_step",
    "act_clear_guides": "clear_guides",
    "act_edit_view": "edit_view",
    "act_simulation": "simulation",
    "act_navigation_pane": "pane_menus",
    "act_format_pane": "pane_format",
    "act_layers": "pane_layers",
    "act_collapse_ribbon": "chevron_up",
    "act_search": "search",
    "act_documentation": "documentation",
    "act_releases": "releases",
    "act_report_problem": "report_problem",
    "act_log_folder": "log_folder",
    "act_about": "about",
    "act_about_qt": "qt",
}
#: Commands without an icon: check boxes of the View tab.
_PLAIN_COMMANDS = ("act_grid", "act_snap", "act_safe", "act_links", "act_badges", "act_rulers")
_ALIGN_ICONS: dict[AlignMode, str] = {
    "left": "align_left",
    "hcenter": "align_hcenter",
    "right": "align_right",
    "top": "align_top",
    "vcenter": "align_vcenter",
    "bottom": "align_bottom",
}
_DISTRIBUTE_ICONS: dict[Axis, str] = {"horizontal": "distribute_h", "vertical": "distribute_v"}
_STATE_ICONS = {
    ButtonState.NORMAL: "state_normal",
    ButtonState.SELECTED: "state_selected",
    ButtonState.ACTIVATED: "state_activated",
}
#: Keys of the settings of the layout (the geometry is shared with the legacy interface).
_SPLITTER_KEY = "modern/splitter"


def _short(action: QAction) -> str:
    """The name of an action, as a label of the ribbon: "Ajouter des vidéos"."""
    return plain_text(action.text()).rstrip("…")


def _several_in_the_ribbon(count: int) -> str:
    return tr(
        "{count} éléments sélectionnés.\nUtilisez l'onglet Accueil du ruban pour les gérer "
        "ensemble."
    ).format(count=count)


class ModernWindow(MainWindow):
    """The main window with the modern interface."""

    INTERFACE = MODERN_INTERFACE

    # ================================================================== construction
    def _build_central(self) -> None:
        """The editor (the menus, without their tabs: the pane on the left shows them) and,
        over it when asked for, the File view.
        """
        #: A color of one's own: the one chosen, or ``None`` (extension point of the tests).
        self.pick_color: Callable[[str], str | None] = lambda initial: ask_accent(self, initial)
        self._theme = self._chosen_theme()
        self._backstage: Backstage | None = None
        self._tabs.tabBar().hide()
        self._canvas = QStackedWidget()
        self._canvas.addWidget(self._tabs)
        self._empty_canvas = self._make_empty_canvas()
        self._canvas.addWidget(self._empty_canvas)
        self._editor = QWidget()
        self._editor_layout = QVBoxLayout(self._editor)
        self._editor_layout.setContentsMargins(0, 0, 0, 0)
        self._editor_layout.setSpacing(0)
        self._root = QStackedWidget()
        self._root.setObjectName("modernRoot")
        self._root.addWidget(self._editor)
        self.setCentralWidget(self._root)

    def _make_empty_canvas(self) -> QWidget:
        """What the canvas shows without a menu to show."""
        empty = QWidget()
        empty.setObjectName("canvasEmpty")
        empty.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        label = QLabel(tr("Aucun menu à afficher."))
        label.setObjectName("paneEmpty")
        button = QPushButton(tr("Nouveau menu"))
        button.clicked.connect(self.new_menu)
        layout = QVBoxLayout(empty)
        layout.addStretch(1)
        layout.addWidget(label, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
        return empty

    def _build_docks(self) -> None:
        """Menus and titles on the left, properties and title on the right of the canvas."""
        navigation = NavigationPane(self._theme)
        self._connect_tree(navigation)
        navigation.menuActivated.connect(self._show_properties)
        self._navigation = navigation
        self._tree = navigation
        self._layers = navigation.layers_panel
        self._register_size_gauge(navigation.size_gauge)
        self._build_panels()
        # The texts of the panels that name parts of the legacy interface.
        self._props.describe_several = _several_in_the_ribbon
        self._title_panel.empty_label.setText(tr("Sélectionnez un titre dans le volet de gauche."))
        self._format_pane = FormatPane(self._props, self._title_panel, self._theme)
        self._format_pane.closeRequested.connect(self._close_format_pane)

        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.setObjectName("modernSplitter")
        self._splitter.setChildrenCollapsible(False)
        self._splitter.setHandleWidth(6)
        for widget in (navigation, self._canvas, self._format_pane):
            self._splitter.addWidget(widget)
        self._splitter.setStretchFactor(1, 1)
        self._splitter.setSizes([230, 820, 390])  # the title panel, in German too
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.addWidget(self._splitter)
        self._editor_layout.addWidget(body, 1)

    def _build_actions(self) -> None:
        """The actions of the legacy window, with icons, and those of this interface."""
        super()._build_actions()
        a = self._make_action
        self.act_edit_view = QAction(tr("Mode é&dition"), self)
        self.act_edit_view.setIconText(tr("Édition"))
        self.act_edit_view.setStatusTip(tr("Modifier les menus"))
        self.act_edit_view.setCheckable(True)
        self.act_edit_view.setChecked(True)
        self.act_edit_view.triggered.connect(self._show_editing)
        self.act_simulation.setIconText(tr("Simulation"))
        self.act_search = a(tr("&Rechercher une commande"), self.search_commands, shortcut="Alt+Q")
        self.act_collapse_ribbon = a(
            tr("Réduire le &ruban"),
            self._set_ribbon_collapsed,
            shortcut="Ctrl+F1",
            checkable=True,
        )
        self.act_navigation_pane = a(
            tr("Volet des &menus et des titres"),
            self._set_navigation_visible,
            checkable=True,
            checked=True,
        )
        self.act_format_pane = a(
            tr("Volet des &propriétés"), self._set_format_visible, checkable=True, checked=True
        )
        self.act_layers = a(
            tr("Volet des &calques"), self._set_layers_visible, checkable=True, checked=True
        )
        # The title shown by the title panel.
        self.act_title_video = a(tr("&Choisir la vidéo…"), self._choose_selected_video)
        self.act_title_analyze = a(tr("&Analyser à nouveau"), self._analyze_selected_title)
        self.act_title_report = a(tr("&Rapport d'analyse…"), self._report_selected_title)
        self.act_title_rename = a(tr("Re&nommer le titre…"), self._rename_selected_title)
        self.act_title_delete = a(tr("&Supprimer le titre"), self._delete_selected_title)
        # Not made by ``a``, which follows ``toggled``: the box shows what the project says, and
        # must not push a command when it is set to it.
        self.act_title_start = QAction(tr("Lire au démarrage du disque"), self)
        self.act_title_start.setStatusTip(tr("Le disque démarre par ce titre, avant tout menu"))
        self.act_title_start.setCheckable(True)
        self.act_title_start.triggered.connect(self._start_with_selected_title)
        self._build_accent_actions()
        self._apply_icons()
        # Without a menu bar, an action's shortcut works once the window holds the action
        # (cut, copy and paste only act in the editor, which already holds them).
        clipboard_actions = (self.act_cut, self.act_copy, self.act_paste)
        self.addActions(
            [action for action in self._command_actions() if action not in clipboard_actions]
        )

    def _build_accent_actions(self) -> None:
        """The main color of this interface: the colors offered, and one of one's own."""
        colors = QMenu(self)
        group = QActionGroup(self)
        #: The main colors offered, by name.
        self.accent_actions: dict[str, QAction] = {}
        for key, color in ACCENT_COLORS.items():
            action = QAction(swatch_icon(color), tr(ACCENT_NAMES[key]), self)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, k=key: self.set_accent(k))
            group.addAction(action)
            colors.addAction(action)
            self.accent_actions[key] = action
        colors.addSeparator()
        self.act_choose_accent = self._make_action(
            tr("Autre c&ouleur principale…"),
            self.choose_accent,
            tip=tr("Choisir une couleur à soi pour l'interface"),
        )
        colors.addAction(self.act_choose_accent)
        self.act_accent = QAction(tr("&Couleur principale"), self)
        self.act_accent.setStatusTip(tr("La couleur de l'interface, bleue à l'origine"))
        self.act_accent.setMenu(colors)

    def _command_actions(self) -> list[QAction]:
        """Every command of the window, for the shortcuts and the search."""
        # The grid step comes last, so that a search for "grille" finds the check box first.
        names = [name for name in (*_ICONS, *_PLAIN_COMMANDS) if name != "act_grid_step"]
        named: list[QAction] = [getattr(self, name) for name in names]
        return [
            *named,
            *self.shape_actions.values(),
            *self.align_actions.values(),
            *self.distribute_actions.values(),
            *self.state_actions.values(),
            self.act_grid_step,
            *self.grid_step_actions.values(),
        ]

    def _searchable_commands(self) -> list[QAction]:
        return [action for action in self._command_actions() if action is not self.act_search]

    def _uses_system_menu_bar(self) -> bool:
        """macOS keeps a menu bar at the top of the screen, which this interface fills too."""
        return QGuiApplication.platformName() == "cocoa"

    def _build_menus(self) -> None:
        """No menu bar in the window: the ribbon holds the commands. Only the two lists that
        the ribbon, the canvas and the File view use — or, on macOS, the whole menu bar.
        """
        if self._uses_system_menu_bar():
            super()._build_menus()
            return
        self._recent_menu = QMenu(tr("Projets &récents"), self)
        self._recent_menu.triggered.connect(self._on_recent_triggered)
        self._refresh_recent_menu()
        self._build_align_menu()

    def _panel_actions(self) -> list[QAction]:
        return [self.act_navigation_pane, self.act_layers, self.act_format_pane]

    def _build_toolbars(self) -> None:
        """Header, ribbon and File view, in place of the toolbars."""
        self._header = Header(
            [(action, action.icon()) for action in (self.act_save, self.act_undo, self.act_redo)],
            self._searchable_commands,
        )
        self._group_icons: list[tuple[RibbonGroup, str]] = []
        self._primary_buttons: list[tuple[RibbonButton, str]] = []
        self._ribbon = self._make_ribbon()
        self._editor_layout.insertWidget(0, self._header)
        self._editor_layout.insertWidget(1, self._ribbon)
        backstage = Backstage(
            self._theme,
            commands=[
                self.act_save,
                self.act_save_as,
                self.act_save_template,
                self.act_compile,
                self.act_burn,
                self.act_burn_folder,
                self.act_diagnose,
            ],
            compile_action=self.act_compile,
            save_action=self.act_save,
            preferences=self.act_preferences,
            quit_action=self.act_quit,
            help_actions=[
                self.act_documentation,
                self.act_releases,
                self.act_report_problem,
                self.act_log_folder,
                self.act_about_qt,
            ],
            clear_recent=self.act_clear_recent,
            about=about_text(),
            store=self.template_store,
        )
        backstage.backRequested.connect(self.close_backstage)
        backstage.templateChosen.connect(self._create_from_backstage)
        backstage.importRequested.connect(self.import_template)
        backstage.exportRequested.connect(self.export_template)
        backstage.renameRequested.connect(self.rename_template)
        backstage.deleteRequested.connect(self.delete_template)
        backstage.recentChosen.connect(self._open_from_backstage)
        backstage.browseRequested.connect(self._browse_from_backstage)
        backstage.folderRequested.connect(self._open_project_folder)
        self._root.addWidget(backstage)
        self._backstage = backstage

    def ribbon_tabs(self) -> list[str]:
        """The titles of the tabs of the ribbon."""
        return [self._ribbon.tabs.tabText(index) for index in range(self._ribbon.tabs.count())]

    def _make_ribbon(self) -> Ribbon:
        ribbon = Ribbon(tr("&Fichier"))
        ribbon.fileRequested.connect(self.open_backstage)
        ribbon.collapsedChanged.connect(self._on_ribbon_collapsed)
        ribbon.collapse_button.clicked.connect(self.act_collapse_ribbon.trigger)
        self._fill_home_tab(ribbon.add_page("home", tr("&Accueil")))
        self._fill_insert_tab(ribbon.add_page("insert", tr("&Insertion")))
        self._fill_design_tab(ribbon.add_page("design", tr("&Création")))
        self._fill_titles_tab(ribbon.add_page("titles", tr("&Titres")))
        self._fill_disc_tab(ribbon.add_page("disc", tr("&Disque")))
        self._fill_view_tab(ribbon.add_page("view", tr("Afficha&ge")))
        self._fill_help_tab(ribbon.add_page("help", tr("Aid&e")))
        return ribbon

    def _group(self, page: RibbonPage, caption: str, icon_name: str) -> RibbonGroup:
        group = page.add_group(caption, themed_icon(icon_name, self._theme))
        self._group_icons.append((group, icon_name))
        return group

    def _primary(self, group: RibbonGroup, action: QAction, label: str, icon_name: str) -> None:
        button = group.add_large(
            action, label, icon=primary_icon(icon_name, self._theme), primary=True
        )
        self._primary_buttons.append((button, icon_name))

    def _large(self, group: RibbonGroup, actions: Sequence[QAction]) -> None:
        for action in actions:
            group.add_large(action, _short(action))

    def _insert_actions(self) -> list[QAction]:
        return [self.act_add_text, self.act_add_image, self.act_add_shape, self.act_add_button]

    def _menu_entries(self) -> list[tuple[QAction, str]]:
        return [
            (self.act_rename_menu, tr("Renommer")),
            (self.act_delete_menu, tr("Supprimer")),
            (self.act_set_main, tr("Menu principal")),
        ]

    def _fill_home_tab(self, page: RibbonPage) -> None:
        group = self._group(page, tr("Presse-papiers"), "paste")
        group.add_large(self.act_paste, _short(self.act_paste))
        group.add_column(
            [(a, _short(a)) for a in (self.act_cut, self.act_copy, self.act_duplicate)]
        )
        group = self._group(page, tr("Menus"), "menu")
        group.add_large(self.act_new_menu, _short(self.act_new_menu))
        group.add_column(self._menu_entries())
        self._large(self._group(page, tr("Insérer"), "button"), self._insert_actions())
        group = self._group(page, tr("Organiser"), "front")
        group.add_large(self._align_menu.menuAction(), tr("Aligner"))
        # Grouping takes the third row of the two columns of the stacking order, so that the
        # group is no wider than it was: the commands fit in the ribbon at its default width.
        group.add_column(
            [(a, _short(a)) for a in (self.act_front, self.act_back)]
            + [(self.act_group, tr("Grouper"))]
        )
        group.add_column(
            [(a, _short(a)) for a in (self.act_forward, self.act_backward)]
            + [(self.act_ungroup, tr("Dissocier"))]
        )
        group = self._group(page, tr("Édition"), "select_all")
        group.add_column([(a, _short(a)) for a in (self.act_select_all, self.act_delete)])
        self._large(self._group(page, tr("Vidéos"), "video_add"), [self.act_add_title])
        group = self._group(page, tr("Disque"), "compile")
        self._primary(group, self.act_compile, tr("Compiler"), "compile")

    def _fill_insert_tab(self, page: RibbonPage) -> None:
        self._large(self._group(page, tr("Éléments"), "button"), self._insert_actions())
        self._large(self._group(page, tr("Menus"), "menu_new"), [self.act_new_menu])
        self._large(self._group(page, tr("Vidéos"), "video_add"), [self.act_add_title])

    def _fill_design_tab(self, page: RibbonPage) -> None:
        group = self._group(page, tr("Fond"), "bg_image")
        group.add_large(self.act_bg_color, tr("Couleur de fond"))
        group.add_large(self.act_bg_image, tr("Image de fond"))
        group = self._group(page, tr("Couleurs"), "swatches")
        group.add_large(self.act_palette, tr("Palette de couleurs"))
        group = self._group(page, tr("Navigation"), "auto_nav")
        group.add_large(self.act_auto_nav, tr("Navigation automatique"))
        group = self._group(page, tr("Menu"), "menu")
        group.add_column(self._menu_entries())

    def _fill_titles_tab(self, page: RibbonPage) -> None:
        self._large(
            self._group(page, tr("Vidéos"), "video_add"),
            [self.act_add_title, self.act_remove_slots],
        )
        group = self._group(page, tr("Titre sélectionné"), "video")
        group.add_large(self.act_title_video, _short(self.act_title_video))
        group.add_column([(a, _short(a)) for a in (self.act_title_analyze, self.act_title_report)])
        group.add_column(
            [
                (self.act_title_rename, tr("Renommer")),
                (self.act_title_delete, tr("Supprimer")),
                (self.act_title_start, _short(self.act_title_start)),
            ]
        )

    def _fill_disc_tab(self, page: RibbonPage) -> None:
        group = self._group(page, tr("Fabrication"), "compile")
        self._primary(group, self.act_compile, tr("Compiler"), "compile")
        group.add_large(self.act_burn, tr("Graver une image"))
        group.add_large(self.act_burn_folder, tr("Graver un dossier"))
        group = self._group(page, tr("Vérification"), "diagnose")
        group.add_large(self.act_diagnose, tr("Diagnostiquer"))
        self._large(self._group(page, tr("Réglages"), "preferences"), [self.act_preferences])

    def _fill_view_tab(self, page: RibbonPage) -> None:
        group = self._group(page, tr("Modes"), "edit_view")
        group.add_large(self.act_edit_view, tr("Édition"))
        group.add_large(self.act_simulation, tr("Simulation"))
        group = self._group(page, tr("Afficher"), "select_all")
        group.add_checks(
            [
                (self.act_grid, _short(self.act_grid)),
                (self.act_snap, _short(self.act_snap)),
                (self.act_safe, tr("Zones de sécurité")),
            ]
        )
        group.add_checks(
            [(a, _short(a)) for a in (self.act_links, self.act_badges, self.act_rulers)]
        )
        group = self._group(page, tr("Repères et grille"), "grid_step")
        group.add_large(self.act_clear_guides, _short(self.act_clear_guides))
        group.add_large(self.act_grid_step, _short(self.act_grid_step))
        group = self._group(page, tr("État des boutons"), "state_selected")
        labels = (tr("Normal"), tr("Sélectionné"), tr("Activé"))
        group.add_column(list(zip(self.state_actions.values(), labels, strict=True)))
        group = self._group(page, tr("Zoom"), "zoom_in")
        group.add_large(self.act_zoom_fit, tr("Ajuster"))
        group.add_column(
            [
                (self.act_zoom_in, _short(self.act_zoom_in)),
                (self.act_zoom_out, _short(self.act_zoom_out)),
                (self.act_zoom_100, zoom_text(1.0)),
            ]
        )
        group = self._group(page, tr("Volets"), "pane_menus")
        group.add_checks(
            [
                (self.act_navigation_pane, tr("Menus et titres")),
                (self.act_layers, tr("Calques")),
                (self.act_format_pane, tr("Propriétés")),
                (self.act_collapse_ribbon, _short(self.act_collapse_ribbon)),
            ]
        )
        group = self._group(page, tr("Interface"), "switch_interface")
        group.add_large(self.act_accent, tr("Couleur principale"))
        self._large(group, [self.act_switch_interface])

    def _fill_help_tab(self, page: RibbonPage) -> None:
        group = self._group(page, tr("Aide"), "help")
        group.add_large(self.act_documentation, tr("Documentation"))
        group.add_large(self.act_releases, tr("Dernière version"))
        group = self._group(page, tr("En cas de problème"), "report_problem")
        group.add_large(self.act_report_problem, _short(self.act_report_problem))
        group.add_large(self.act_log_folder, tr("Dossier du journal"))
        group = self._group(page, tr("À propos"), "about")
        group.add_large(self.act_about, tr("À propos de BDStyler"))
        group.add_large(self.act_about_qt, _short(self.act_about_qt))

    def _build_statusbar(self) -> None:
        status = self.statusBar()
        status.setObjectName("modernStatus")
        status.setSizeGripEnabled(False)
        self._menu_label = QLabel()
        status.addWidget(self._menu_label)
        super()._build_statusbar()
        self._zoom_controls = ZoomControls(
            edit=self.act_edit_view,
            simulation=self.act_simulation,
            zoom_out=self.act_zoom_out,
            zoom_in=self.act_zoom_in,
            fit=self.act_zoom_fit,
        )
        self._zoom_controls.zoomRequested.connect(self._zoom_to)
        status.addPermanentWidget(self._zoom_controls)
        status.removeWidget(self._zoom_label)  # the percentage comes last, after the slider
        status.addPermanentWidget(self._zoom_label)
        self._zoom_label.setMinimumWidth(48)
        self._zoom_label.show()
        self._apply_theme()
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._on_color_scheme_changed)

    # ====================================================================== theme
    def _apply_icons(self) -> None:
        theme = self._theme
        for name, icon_name in _ICONS.items():
            getattr(self, name).setIcon(themed_icon(icon_name, theme))
        for shape, action in self.shape_actions.items():
            action.setIcon(shape_icon(shape, theme.icon_accent))
        for mode, action in self.align_actions.items():
            action.setIcon(themed_icon(_ALIGN_ICONS[mode], theme))
        for axis, action in self.distribute_actions.items():
            action.setIcon(themed_icon(_DISTRIBUTE_ICONS[axis], theme))
        for state, action in self.state_actions.items():
            action.setIcon(themed_icon(_STATE_ICONS[state], theme))
        self.act_accent.setIcon(themed_icon("palette", theme))

    def _chosen_theme(self) -> Theme:
        """The colors of the color scheme of the system, with the main color chosen."""
        return accented(current_theme(), self.settings_store.settings.chosen_accent())

    def _apply_theme(self) -> None:
        """The colors of the color scheme of the system and the main color: palette, style
        sheet and icons.
        """
        theme = self._theme = self._chosen_theme()
        accent = self.settings_store.settings.chosen_accent()
        for key, action in self.accent_actions.items():
            action.setChecked(key == accent)
        # Without the sheet first: removing it puts back the palette it found when it was set,
        # which would replace the one of the new color scheme.
        self.setStyleSheet("")
        self.setPalette(palette(theme))
        self.setStyleSheet(stylesheet(theme))
        self._apply_icons()
        self._align_menu.setIcon(themed_icon("align_left", theme))
        self._recent_menu.setIcon(themed_icon("recent", theme))
        for button, name in zip(self._header.quick_buttons, ("save", "undo", "redo"), strict=True):
            button.set_icon(icon(name, theme.header_text, theme.header_text, theme.header_disabled))
        for group, name in self._group_icons:
            group.folded_button.setIcon(themed_icon(name, theme))
        for primary, name in self._primary_buttons:
            primary.set_ribbon_icon(primary_icon(name, theme))
        self._ribbon.set_colors(theme.accent, theme.surface)
        self._show_collapse_icon(self._ribbon.collapsed)
        self._navigation.set_theme(theme)
        self._format_pane.set_theme(theme)
        if self._backstage is not None:
            self._backstage.set_theme(theme)
        for view in self._views.values():
            self._style_view(view)

    def set_accent(self, accent: str) -> None:
        """Takes ``accent`` as the main color of this interface, and keeps it: a name of
        :data:`~bdstyler.core.settings.ACCENT_COLORS` or "#rrggbb".
        """
        self._settings_saved(self.settings_store.set_accent(accent))
        self._apply_theme()

    def choose_accent(self) -> None:
        """A color of one's own, from the dialog of the system."""
        chosen = self.pick_color(self.settings_store.settings.chosen_accent())
        if chosen is not None:
            self.set_accent(chosen)

    def _follow_preferences(self) -> None:
        super()._follow_preferences()
        self._apply_theme()  # the main color may have changed

    def _on_color_scheme_changed(self, *_args: object) -> None:
        QTimer.singleShot(0, self, self._apply_theme)  # once the palette has changed

    def _style_view(self, view: MenuView) -> None:
        """Around the menu, the color of the theme."""
        # The viewport too: the style sheet of the window keeps the colors it first had.
        for widget in (view, view.viewport()):
            colors = widget.palette()
            colors.setColor(QPalette.ColorRole.Base, QColor(self._theme.canvas))
            widget.setPalette(colors)
        view.setFrameShape(QFrame.Shape.NoFrame)

    # ====================================================================== File view
    def _backstage_open(self) -> bool:
        return self._backstage is not None and self._root.currentWidget() is self._backstage

    def _existing_recent(self) -> list[Path]:
        return [path for path in self.settings_store.settings.recent_projects if path.is_file()]

    def open_backstage(self, page: str = HOME) -> None:
        """Shows the File view on one of its pages."""
        backstage = self._backstage
        assert backstage is not None
        backstage.set_recent(self._existing_recent())
        backstage.set_info(self.document)
        self._root.setCurrentWidget(backstage)
        backstage.show_page(page)
        self.statusBar().setVisible(False)
        self._update_actions()
        self._update_undo_actions()
        backstage.setFocus()

    def close_backstage(self) -> None:
        """Goes back from the File view to the project."""
        if not self._backstage_open():
            return
        self._root.setCurrentWidget(self._editor)
        self.statusBar().setVisible(True)
        for action in (self.act_new_menu, self.act_simulation):
            action.setEnabled(True)
        self._update_actions()
        self._update_undo_actions()
        view = self.current_view()
        if view is not None:
            view.setFocus()

    def new_project(self) -> None:
        """File → New: the templates, in the File view."""
        self.open_backstage(NEW)

    def show_start_dialog(self) -> None:
        """At startup without a project to open: the Home page of the File view."""
        self.open_backstage(HOME)

    def _create_from_backstage(self, key: str, variant: str) -> None:
        self._start(StartChoice(template=key, variant=variant or None))

    def _open_from_backstage(self, path: str) -> None:
        self._start(StartChoice(path=Path(path)))

    def _browse_from_backstage(self) -> None:
        self._start(StartChoice(browse=True))

    def _open_project_folder(self, folder: str) -> None:
        self.open_folder(Path(folder))

    def _refresh_recent_menu(self) -> None:
        super()._refresh_recent_menu()
        if self._backstage is not None:
            self._backstage.set_recent(self._existing_recent())

    def dropEvent(self, event: QDropEvent) -> None:
        self.close_backstage()
        super().dropEvent(event)

    # ====================================================================== document
    def set_document(self, doc: ProjectDocument) -> None:
        self.close_backstage()
        super().set_document(doc)
        # Connected after the pane on the left, which has its new list by then.
        for signal in (doc.menuAdded, doc.menuRemoved, doc.projectChanged):
            signal.connect(self._follow_current_menu)
        self._follow_current_menu()
        self._update_title_actions()

    def _bind(self, doc: ProjectDocument) -> None:
        super()._bind(doc)
        doc.menuRemoved.connect(self._keep_a_menu_shown)  # after its view is gone

    def _keep_a_menu_shown(self, *_args: object) -> None:
        """Without tabs, nothing else brings back a menu when the one shown is removed."""
        if not self._alive() or self._doc is None or self.current_view() is not None:
            return
        main = self._doc.project.main_menu()
        if main is not None:
            self.open_menu(main.id)

    def open_menu(self, menu_id: str) -> MenuView | None:
        view = super().open_menu(menu_id)
        if view is not None:
            self._style_view(view)
            self._follow_current_menu()
        return view

    def _discard_tab(self, menu_id: str) -> None:
        super()._discard_tab(menu_id)
        self._follow_current_menu()

    def _on_tab_changed(self, index: int) -> None:
        super()._on_tab_changed(index)
        self._follow_current_menu()

    def _follow_current_menu(self, *_args: object) -> None:
        """The menu shown: its thumbnail chosen, its number in the status bar, and the canvas
        — or, without a menu to show, the way to make one.
        """
        if not self._alive() or self._doc is None:
            return
        scene = self.current_scene()
        self._canvas.setCurrentWidget(self._tabs if scene is not None else self._empty_canvas)
        menu_id = scene.menu_id if scene is not None else None
        self._navigation.set_current_menu(menu_id)
        menus = [menu.id for menu in self._doc.project.menus]
        text = ""
        if menu_id is not None and menu_id in menus:
            text = tr("Menu {number} sur {count}").format(
                number=menus.index(menu_id) + 1, count=len(menus)
            )
        self._menu_label.setText(text)

    def _update_window_title(self, *args: object) -> None:
        super()._update_window_title(*args)
        self._update_header()

    def _on_modified_changed(self, modified: bool) -> None:
        super()._on_modified_changed(modified)
        self._update_header()

    def _update_header(self) -> None:
        if self._alive() and self._doc is not None:
            self._header.set_document(self._doc.display_name(), saved_state(self._doc))

    # ====================================================================== actions
    def _editing_actions(self) -> list[QAction]:
        """What changes the project or the canvas, which the File view hides."""
        return [
            *self._insert_actions(),
            *self.shape_actions.values(),
            self.act_bg_color,
            self.act_bg_image,
            self.act_palette,
            self.act_auto_nav,
            self.act_select_all,
            self.act_cut,
            self.act_copy,
            self.act_paste,
            self.act_delete,
            self.act_duplicate,
            self.act_group,
            self.act_ungroup,
            self.act_clear_guides,
            self.act_front,
            self.act_forward,
            self.act_backward,
            self.act_back,
            self._align_menu.menuAction(),
            *self.align_actions.values(),
            *self.distribute_actions.values(),
            self.act_new_menu,
            self.act_rename_menu,
            self.act_delete_menu,
            self.act_set_main,
            self.act_simulation,
        ]

    def _update_actions(self) -> None:
        super()._update_actions()
        if self._alive() and self._backstage_open():
            for action in self._editing_actions():
                action.setEnabled(False)
            self._layers.setEnabled(False)  # the File view hides the menu: nothing to arrange

    def _update_undo_actions(self, *args: object) -> None:
        super()._update_undo_actions(*args)
        if self._alive() and self._backstage_open():
            self.act_undo.setEnabled(False)
            self.act_redo.setEnabled(False)

    def _selected_title(self) -> Title | None:
        """The title that the title panel shows."""
        doc = self._doc
        return doc.project.get_title(self._title_panel.title_id) if doc is not None else None

    def _update_title_actions(self) -> None:
        super()._update_title_actions()
        title = self._selected_title()
        for action in (self.act_title_video, self.act_title_rename, self.act_title_delete):
            action.setEnabled(title is not None)
        for action in (self.act_title_analyze, self.act_title_report):
            action.setEnabled(title is not None and not is_slot(title))
        self.act_title_start.setEnabled(title is not None)
        self.act_title_start.setChecked(
            title is not None and starts_disc(self.document.project, title.id)
        )

    def show_title(self, title_id: str) -> None:
        super().show_title(title_id)
        self._update_title_actions()

    def _choose_selected_video(self) -> None:
        if (title := self._selected_title()) is not None:
            self.choose_title_video(title.id)

    def _analyze_selected_title(self) -> None:
        if (title := self._selected_title()) is not None:
            self.reanalyze_title(title.id)

    def _report_selected_title(self) -> None:
        if (title := self._selected_title()) is not None:
            self.show_title_report(title.id)

    def _rename_selected_title(self) -> None:
        if (title := self._selected_title()) is not None:
            self._rename_requested("title", title.id)

    def _delete_selected_title(self) -> None:
        if (title := self._selected_title()) is not None:
            self._delete_requested("title", title.id)

    def _start_with_selected_title(self, on: bool) -> None:
        if (title := self._selected_title()) is not None:
            self.set_disc_start(title.id, on)

    def _with_undo_advice(self, message: str) -> str:
        keys = self.act_undo.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        return tr("{message} ({keys} pour revenir en arrière).").format(message=message, keys=keys)

    def search_commands(self) -> None:
        """Alt+Q: the search of commands, ready to be typed in."""
        self.close_backstage()
        self._header.search.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self._header.search.selectAll()

    # ======================================================================== view
    def _simulation_keys(self) -> str:
        # Shorter: the status bar of this interface holds the view buttons and the zoom too.
        return tr(
            "F5 : édition · flèches, Entrée · Origine : Top Menu · Pg préc./suiv. : chapitres · "
            "Fin : fin du titre"
        )

    def set_simulation(self, enabled: bool) -> None:
        super().set_simulation(enabled)
        self.act_edit_view.setChecked(not self._view_settings.simulation)

    def _show_editing(self) -> None:
        self.act_simulation.setChecked(False)
        self.act_edit_view.setChecked(True)  # the click had unchecked it

    def _show_zoom(self, zoom: float | None) -> None:
        super()._show_zoom(zoom)
        self._zoom_controls.set_zoom(zoom)

    def _zoom_to(self, zoom: float) -> None:
        if (view := self.current_view()) is not None:
            view.set_zoom(zoom)

    def _set_ribbon_collapsed(self, collapsed: bool) -> None:
        self._ribbon.set_collapsed(collapsed)

    def _on_ribbon_collapsed(self, collapsed: bool) -> None:
        self.act_collapse_ribbon.setChecked(collapsed)
        self._show_collapse_icon(collapsed)

    def _show_collapse_icon(self, collapsed: bool) -> None:
        button = self._ribbon.collapse_button
        button.setIcon(themed_icon("chevron_down" if collapsed else "chevron_up", self._theme))
        button.setToolTip(tooltip(self.act_collapse_ribbon))
        button.setAccessibleName(_short(self.act_collapse_ribbon))

    def _set_navigation_visible(self, visible: bool) -> None:
        self._navigation.setVisible(visible)

    def _set_layers_visible(self, visible: bool) -> None:
        self._navigation.layers_section.setVisible(visible)

    def _set_format_visible(self, visible: bool) -> None:
        self._format_pane.setVisible(visible)

    def _close_format_pane(self) -> None:
        self.act_format_pane.setChecked(False)

    def _show_format_pane(self, page: str) -> None:
        self.act_format_pane.setChecked(True)
        self._format_pane.show_page(page)

    def _show_properties(self, *_args: object) -> None:
        self._format_pane.show_page(PROPERTIES)

    def _reveal_title_panel(self) -> None:
        self._show_format_pane(TITLE)

    def _on_scene_selection_changed(self) -> None:
        super()._on_scene_selection_changed()
        scene = self.sender()
        if (
            self._alive()
            and isinstance(scene, MenuScene)
            and scene is self.current_scene()
            and scene.selected_ids()
        ):
            self._format_pane.show_page(PROPERTIES)

    def _on_edit_requested(self, element_id: str) -> None:
        if self._alive():
            self._show_format_pane(PROPERTIES)
        super()._on_edit_requested(element_id)

    # ===================================================================== layout
    def _layout_toggles(self) -> tuple[tuple[str, QAction], ...]:
        return (
            ("modern/ribbon_collapsed", self.act_collapse_ribbon),
            ("modern/navigation_pane", self.act_navigation_pane),
            ("modern/layers_pane", self.act_layers),
            ("modern/format_pane", self.act_format_pane),
        )

    def save_window_settings(self) -> None:
        """Keeps the size of the window, the widths of the panes and what is shown; the dock
        layout of the legacy interface is left as it was.
        """
        if self._restore_state:
            settings = QSettings("BDStyler", "BDStyler")
            settings.setValue("window/geometry", self.saveGeometry())
            settings.setValue(_SPLITTER_KEY, self._splitter.saveState())
            for key, action in self._layout_toggles():
                settings.setValue(key, action.isChecked())

    def _restore_geometry(self) -> None:
        settings = QSettings("BDStyler", "BDStyler")
        geometry, sizes = settings.value("window/geometry"), settings.value(_SPLITTER_KEY)
        if isinstance(geometry, QByteArray):
            # Qt gives up unless the width of the screen is 0.8 to 1.25 times that of last time
            self.restoreGeometry(geometry)
        self._fit_the_screen()
        if isinstance(sizes, QByteArray):
            self._splitter.restoreState(sizes)
        for key, action in self._layout_toggles():
            if settings.contains(key):
                action.setChecked(bool(settings.value(key, False, type=bool)))
