"""Actions, menus and toolbars of the main window.

:class:`WindowActions` is the base class of :class:`~bdstyler.gui.main_window.MainWindow`. It
creates every action (``act_*``, ``align_actions``, ``distribute_actions``, ``state_actions``),
then places them in the menus and the toolbars; what they do stays in the window, whose slots
they call. The window enables them as the project, the selection and the undo stack change.

The modern interface (:mod:`bdstyler.gui.modern`) keeps these actions and places them in its
ribbon instead.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING, cast

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QApplication, QMainWindow, QMenu, QToolBar, QToolButton

from bdstyler.core.alignment import AlignMode, Axis
from bdstyler.core.settings import LEGACY_INTERFACE, MODERN_INTERFACE
from bdstyler.i18n import tr
from bdstyler.models import ButtonState, ElementKind, ShapeElement, ShapeKind

from . import operations as ops
from .painting import shape_icon

if TYPE_CHECKING:
    from .main_window import MainWindow

__all__ = ["WindowActions", "zoom_text"]


def zoom_text(zoom: float) -> str:
    """Zoom text: "31 %" in French, "31%" in English (same text as the compilation progress)."""
    return tr("{percent} %").format(percent=round(zoom * 100))


class WindowActions(QMainWindow):
    """Actions of the main window, in its menus and toolbars.

    Its construction methods only run on the :class:`MainWindow` that derives from it: they
    see it as such (``window``), so that each action is checked against one of its slots.
    """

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
        window = cast("MainWindow", self)
        a = self._make_action
        SK = QKeySequence.StandardKey
        # File
        self.act_new = a(
            tr("&Nouveau projet…"),
            window.new_project,
            shortcut=SK.New,
            tip=tr("Partir d'un modèle (menus et boutons prêts) ou d'un projet vide"),
        )
        self.act_open = a(tr("&Ouvrir…"), window.open_project, shortcut=SK.Open)
        self.act_save = a(tr("&Enregistrer"), window.save, shortcut=SK.Save)
        self.act_save_as = a(tr("Enregistrer &sous…"), window.save_as, shortcut="Ctrl+Shift+S")
        self.act_save_template = a(
            tr("Enregistrer comme &modèle…"),
            window.save_as_template,
            tip=tr("Garder ces menus comme modèle, à réutiliser et à partager"),
        )
        self.act_save_template.setEnabled(window.template_store.available)
        self.act_compile = a(
            tr("&Compiler le disque…"),
            window.compile_disc,
            shortcut="Ctrl+Shift+B",
            tip=tr("Encoder les films, écrire le dossier BDMV et, au choix, l'image ISO"),
        )
        self.act_diagnose = a(
            tr("&Diagnostiquer un disque…"),
            window.diagnose_disc,
            tip=tr(
                "Relire un disque déjà écrit, dossier ou image ISO : juges indépendants, puis "
                "libbluray"
            ),
        )
        self.act_burn = a(
            tr("&Graver une image ISO…"),
            window.burn_image,
            tip=tr(
                "Graver une image ISO sur un BD-R ou un BD-RE, celle d'un disque compilé par "
                "exemple"
            ),
        )
        self.act_burn_folder = a(
            tr("Graver un dossier de d&isque…"),
            window.burn_folder,
            tip=tr(
                "Graver sur un BD-R ou un BD-RE un dossier de disque (celui qui contient BDMV) : "
                "BDStyler en écrit d'abord l'image ISO, puis l'efface"
            ),
        )
        self.act_quit = a(tr("&Quitter"), self.close, shortcut=SK.Quit)
        self.act_clear_recent = a(tr("&Vider la liste"), window.clear_recent_projects)
        # Edit
        self.act_undo = a(tr("&Annuler"), window._undo, shortcut=SK.Undo)
        self.act_redo = a(tr("&Rétablir"), window._redo, shortcut=SK.Redo)
        self.act_cut = a(tr("Co&uper"), window.cut_selection, shortcut=SK.Cut)
        self.act_copy = a(tr("&Copier"), window.copy_selection, shortcut=SK.Copy)
        self.act_paste = a(tr("C&oller"), window.paste, shortcut=SK.Paste)
        # Their keys only act in the menu editor: in a list, a table or a field, Ctrl+X, Ctrl+C
        # and Ctrl+V keep handling text. The entries of the Edit menu work from anywhere.
        for action in (self.act_cut, self.act_copy, self.act_paste):
            action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        window._tabs.addActions([self.act_cut, self.act_copy, self.act_paste])
        self.act_delete = a(tr("&Supprimer"), window.delete_selection, shortcut=SK.Delete)
        self.act_duplicate = a(tr("&Dupliquer"), window.duplicate_selection, shortcut="Ctrl+D")
        self.act_select_all = a(tr("&Tout sélectionner"), window.select_all, shortcut=SK.SelectAll)
        align_tip = tr("Sur l'ensemble de la sélection ; un élément seul s'aligne sur le menu")
        self.align_actions: dict[AlignMode, QAction] = {
            mode: a(tr(label), partial(window.align, mode), tip=align_tip)
            for mode, label in ops.ALIGN_LABELS.items()
        }
        distribute_tip = tr(
            "Espaces égaux entre au moins trois éléments ; les deux extrêmes ne bougent pas"
        )
        self.distribute_actions: dict[Axis, QAction] = {
            axis: a(tr(label), partial(window.distribute, axis), tip=distribute_tip)
            for axis, label in ops.DISTRIBUTE_LABELS.items()
        }
        self.act_front = a(
            tr("Premier plan"), partial(window.reorder, "front"), shortcut="Ctrl+Shift+]"
        )
        self.act_forward = a(tr("Avancer"), partial(window.reorder, "forward"), shortcut="Ctrl+]")
        self.act_backward = a(tr("Reculer"), partial(window.reorder, "backward"), shortcut="Ctrl+[")
        self.act_back = a(
            tr("Arrière-plan"), partial(window.reorder, "back"), shortcut="Ctrl+Shift+["
        )
        window._build_arrange_actions()  # Group, Ungroup
        self.act_preferences = a(
            tr("&Préférences…"),
            window.edit_preferences,
            shortcut=SK.Preferences,
            tip=tr("Dossier de ffmpeg et ffprobe, interface et langue"),
        )
        self.act_preferences.setMenuRole(QAction.MenuRole.PreferencesRole)
        # The other interface: the window asks the application to replace it.
        legacy = window.INTERFACE == LEGACY_INTERFACE
        self.act_switch_interface = a(
            tr("Interface m&oderne") if legacy else tr("Interface &classique (legacy)"),
            partial(window.request_interface, MODERN_INTERFACE if legacy else LEGACY_INTERFACE),
            tip=tr("Changer d'interface sans fermer le projet"),
        )
        # Menus
        self.act_new_menu = a(tr("&Nouveau menu"), window.new_menu)
        self.act_rename_menu = a(tr("&Renommer le menu…"), window.rename_menu)
        self.act_delete_menu = a(tr("&Supprimer le menu"), window.delete_menu)
        self.act_set_main = a(tr("Définir comme menu &principal"), window.set_main_menu)
        self.act_add_text = a(
            tr("&Texte"), partial(window.add_element, ElementKind.TEXT), shortcut="T"
        )
        self.act_add_image = a(tr("&Image…"), window.add_image)
        self.act_add_shape = a(tr("&Forme"), partial(window.add_element, ElementKind.SHAPE))
        #: The shapes one by one: the menu of "Shape".
        self.shape_actions: dict[ShapeKind, QAction] = {}
        shapes = QMenu(self)
        shape_color = ShapeElement().fill  # that of a new shape: it reads in both color schemes
        for shape, label in ops.SHAPE_LABELS.items():
            action = a(
                tr(label),
                partial(window.add_element, ElementKind.SHAPE, shape=shape),
                tip=tr("Ajouter une forme au menu"),
            )
            action.setIcon(shape_icon(shape, shape_color))
            self.shape_actions[shape] = action
            shapes.addAction(action)
        self.act_add_shape.setMenu(shapes)
        self.act_add_button = a(
            tr("&Bouton"), partial(window.add_element, ElementKind.BUTTON), shortcut="B"
        )
        self.act_bg_color = a(tr("Fond : &couleur…"), window.choose_background_color)
        self.act_bg_image = a(tr("Fond : &image…"), window.choose_background_image)
        self.act_palette = a(
            tr("Palette de &couleurs…"),
            window.edit_palette,
            tip=tr("Changer une couleur dans tous les menus, ou le coloris du modèle"),
        )
        self.act_auto_nav = a(
            tr("Na&vigation automatique des boutons"),
            window.auto_navigation,
            tip=tr("Recalcule les voisins haut/bas/gauche/droite d'après la position des boutons"),
        )
        # Titles
        self.act_add_title = a(
            tr("&Ajouter des vidéos…"),
            window.add_titles,
            tip=tr(
                "Les vidéos remplissent d'abord les emplacements libres, dans l'ordre de leurs "
                "noms ; les autres deviennent de nouveaux titres"
            ),
        )
        self.act_remove_slots = a(
            tr("&Retirer les emplacements vides"),
            window.remove_empty_slots,
            tip=tr("Retire les titres sans vidéo et les boutons qui y mènent"),
        )
        # View
        self.act_zoom_in = a(tr("Zoom a&vant"), window.zoom_in, shortcut=SK.ZoomIn)
        self.act_zoom_out = a(tr("Zoom a&rrière"), window.zoom_out, shortcut=SK.ZoomOut)
        self.act_zoom_fit = a(tr("Ajuster à la &fenêtre"), window.zoom_fit, shortcut="Ctrl+0")
        self.act_zoom_100 = a("&" + zoom_text(1.0), window.zoom_100, shortcut="Ctrl+1")
        s = window._view_settings
        self.act_grid = a(
            tr("&Grille"),
            partial(window._set_view_flag, "grid"),
            shortcut="Ctrl+'",
            checkable=True,
            checked=s.grid,
        )
        self.act_snap = a(
            tr("&Magnétisme"),
            partial(window._set_view_flag, "snap"),
            checkable=True,
            checked=s.snap,
        )
        self.act_safe = a(
            tr("&Zones de sécurité (action 93 %, titre 90 %)"),
            partial(window._set_view_flag, "safe_area"),
            checkable=True,
            checked=s.safe_area,
        )
        self.act_links = a(
            tr("&Liens de navigation"),
            partial(window._set_view_flag, "navigation"),
            checkable=True,
            checked=s.navigation,
        )
        self.act_badges = a(
            tr("Numéros des &boutons"),
            partial(window._set_view_flag, "badges"),
            checkable=True,
            checked=s.badges,
        )
        window._build_guide_actions()  # the step of the grid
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
                partial(window._set_preview_state, state),
                checkable=True,
                checked=state is s.preview,
            )
            self._state_group.addAction(action)
            self.state_actions[state] = action
        self.act_simulation = a(
            tr("Mode s&imulation (télécommande)"),
            window.set_simulation,
            shortcut="F5",
            checkable=True,
            tip=tr(
                "Flèches : naviguer · Entrée : valider · Origine : Top Menu · Pg préc. / Pg "
                "suiv. : chapitres · Fin : fin du titre · F5 : revenir à l'édition"
            ),
        )
        # Help
        self.act_documentation = a(
            tr("&Documentation en ligne"),
            window.show_documentation,
            shortcut=SK.HelpContents,
            tip=tr("Ouvrir le mode d'emploi de BDStyler dans le navigateur"),
        )
        self.act_report_problem = a(
            tr("&Signaler un problème…"),
            window.report_problem,
            tip=tr(
                "Ouvrir la page de BDStyler où décrire un problème ; rien n'est envoyé "
                "automatiquement"
            ),
        )
        self.act_log_folder = a(
            tr("Ouvrir le dossier du &journal"),
            window.show_log_folder,
            tip=tr(
                "Les fichiers à joindre à un signalement : ce que BDStyler a fait et ses erreurs"
            ),
        )
        self.act_releases = a(
            tr("Dernière &version en ligne"),
            window.show_releases,
            tip=tr("Ouvrir la page de la dernière version publiée, à comparer avec la vôtre"),
        )
        self.act_about = a(tr("À &propos de BDStyler"), window.about)
        self.act_about_qt = a(tr("À propos de &Qt"), QApplication.aboutQt)

    def _build_align_menu(self) -> None:
        """The list of alignments, of the Edit menu, the toolbar and the canvas."""
        self._align_menu = QMenu(tr("Ali&gner"), self)
        aligns = list(self.align_actions.values())
        self._align_menu.addActions(aligns[:3])  # horizontally
        self._align_menu.addSeparator()
        self._align_menu.addActions(aligns[3:])  # vertically
        self._align_menu.addSeparator()
        self._align_menu.addActions(list(self.distribute_actions.values()))

    def _panel_actions(self) -> list[QAction]:
        """The entries of the View menu that show or hide the panels."""
        window = cast("MainWindow", self)
        return [
            window._tree_dock.toggleViewAction(),
            window._layers_dock.toggleViewAction(),
            window._props_dock.toggleViewAction(),
        ]

    def _build_menus(self) -> None:
        window = cast("MainWindow", self)
        bar = self.menuBar()
        file_menu = bar.addMenu(tr("&Fichier"))
        file_menu.addActions([self.act_new, self.act_open])
        self._recent_menu = QMenu(tr("Projets &récents"), self)
        self._recent_menu.triggered.connect(window._on_recent_triggered)
        file_menu.addMenu(self._recent_menu)
        window._refresh_recent_menu()
        file_menu.addActions([self.act_save, self.act_save_as, self.act_save_template])
        file_menu.addSeparator()
        file_menu.addActions(
            [self.act_compile, self.act_diagnose, self.act_burn, self.act_burn_folder]
        )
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
        self._build_align_menu()
        edit_menu.addMenu(self._align_menu)
        edit_menu.addSeparator()
        edit_menu.addActions([window.act_group, window.act_ungroup])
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
        menu_menu.addAction(self.act_palette)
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
        view_menu.addActions([window.act_rulers, window.act_clear_guides, window.act_grid_step])
        view_menu.addSeparator()
        view_menu.addActions(list(self.state_actions.values()))
        view_menu.addSeparator()
        view_menu.addAction(self.act_simulation)
        view_menu.addSeparator()
        view_menu.addActions(self._panel_actions())
        view_menu.addSeparator()
        view_menu.addAction(self.act_switch_interface)

        help_menu = bar.addMenu(tr("A&ide"))
        help_menu.addActions([self.act_documentation, self.act_releases])
        help_menu.addSeparator()
        help_menu.addActions([self.act_report_problem, self.act_log_folder])
        help_menu.addSeparator()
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
        for action in (align, self.act_add_shape):  # one click opens their list
            button = items.widgetForAction(action)
            if isinstance(button, QToolButton):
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
