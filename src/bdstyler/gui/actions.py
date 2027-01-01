"""Every action of the main window, their icons, and the menu bar of macOS.

:class:`WindowActions` is the base class of :class:`~bdstyler.gui.main_window.MainWindow`. It
creates every action (``act_*``, ``align_actions``, ``distribute_actions``, ``shape_actions``,
``state_actions``, ``accent_actions``, ``appearance_actions``); what they do stays in the window,
whose slots they call.
The title bar, the toolbar, the File view, the status bar and the search of commands place them;
the window enables them as the project, the selection and the undo stack change.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING, cast

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QApplication, QMainWindow, QMenu

from bdstyler.core.alignment import AlignMode, Axis
from bdstyler.core.settings import ACCENT_COLORS, APPEARANCES
from bdstyler.i18n import tr
from bdstyler.models import ButtonState, ElementKind, ShapeKind

from . import operations as ops
from .design import icons
from .design.accent import ACCENT_NAMES, swatch_icon
from .design.appearance import (
    APPEARANCE_COMMANDS,
    APPEARANCE_ICONS,
    APPEARANCE_TIPS,
)
from .design.tokens import current
from .painting import shape_icon
from .shell.commands import plain_text

if TYPE_CHECKING:
    from .main_window import MainWindow

__all__ = ["WindowActions", "zoom_text"]

#: Icon of each action of the window.
_ICONS = {
    "act_new": "new",
    "act_open": "open",
    "act_import_dvdstyler": "import",
    "act_save": "save",
    "act_save_as": "save_as",
    "act_save_template": "template",
    "act_compile": "compile",
    "act_diagnose": "diagnose",
    "act_burn": "burn",
    "act_burn_folder": "folder_disc",
    "act_quit": "quit",
    "act_clear_recent": "delete",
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
    "act_choose_accent": "palette",
    "act_accent": "palette",
    "act_appearance": "appearance_system",
    "act_new_menu": "menu_new",
    "act_rename_menu": "menu_rename",
    "act_duplicate_menu": "duplicate",
    "act_delete_menu": "menu_delete",
    "act_set_main": "star",
    "act_menu_up": "chevron_up",
    "act_menu_down": "chevron_down",
    "act_add_text": "text",
    "act_add_image": "image",
    "act_add_shape": "shape",
    "act_add_button": "button",
    "act_bg_color": "bg_color",
    "act_bg_image": "bg_image",
    "act_palette": "swatches",
    "act_auto_nav": "auto_nav",
    "act_add_title": "video_add",
    "act_add_slideshow": "slideshow_add",
    "act_add_slot": "slot",
    "act_remove_slots": "slots_remove",
    "act_name_videos": "name_list",
    "act_title_video": "video_choose",
    "act_title_analyze": "analyze",
    "act_title_report": "report",
    "act_title_rename": "menu_rename",
    "act_title_delete": "delete",
    "act_title_start": "play",
    "act_title_popup": "menu",
    "act_title_chapter_menu": "chapter_menu",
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
    "act_search": "search",
    "act_documentation": "documentation",
    "act_releases": "releases",
    "act_report_problem": "report_problem",
    "act_log_folder": "log_folder",
    "act_about": "about",
    "act_about_qt": "qt",
}
#: Commands without an icon: the check boxes of the view options.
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
#: Actions that are not commands of their own in the search: a list and the search itself.
_NOT_SEARCHED = ("act_search", "act_accent", "act_appearance")


def zoom_text(zoom: float) -> str:
    """Zoom text: "31 %" in French, "31%" in English (same text as the compilation progress)."""
    return tr("{percent} %").format(percent=round(zoom * 100))


class WindowActions(QMainWindow):
    """Actions of the main window.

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
            action.setShortcutVisibleInContextMenu(True)  # macOS leaves them out otherwise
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
        self.act_import_dvdstyler = a(
            tr("&Importer un projet DVDStyler…"),
            window.import_dvdstyler,
            tip=tr(
                "Reprendre les vidéos, les menus et les boutons d'un projet .dvds (expérimental)"
            ),
        )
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
                "Graver une image ISO sur un BD ou un DVD enregistrable, celle d'un disque "
                "compilé par exemple"
            ),
        )
        self.act_burn_folder = a(
            tr("Graver un dossier de d&isque…"),
            window.burn_folder,
            tip=tr(
                "Graver sur un BD ou un DVD enregistrable un dossier de disque (celui qui "
                "contient BDMV) : BDStyler en écrit d'abord l'image ISO, puis l'efface"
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
        # and Ctrl+V keep handling text. The entries of a menu work from anywhere.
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
            tip=tr("Dossier de ffmpeg et ffprobe, langue et couleur principale"),
        )
        self.act_preferences.setMenuRole(QAction.MenuRole.PreferencesRole)
        # Menus
        self.act_new_menu = a(tr("&Nouveau menu"), window.new_menu)
        self.act_rename_menu = a(tr("&Renommer le menu…"), window.rename_menu)
        # No key of its own: Ctrl+D duplicates the selected elements, and the menu in the list
        # of the menus only (:class:`~bdstyler.gui.shell.sidebar.Sidebar`).
        self.act_duplicate_menu = a(tr("&Dupliquer le menu"), window.duplicate_menu)
        self.act_delete_menu = a(tr("&Supprimer le menu"), window.delete_menu)
        self.act_set_main = a(tr("Définir comme menu &principal"), window.set_main_menu)
        # The menu shown, one place earlier or later in the list. No key of their own either: Ctrl
        # with an arrow moves a menu in the list of the menus only (as Ctrl+D duplicates it there).
        self.act_menu_up = a(tr("&Monter le menu"), partial(window.move_menu_by, None, -1))
        self.act_menu_down = a(tr("Descendre le men&u"), partial(window.move_menu_by, None, 1))
        self.act_add_text = a(
            tr("&Texte"), partial(window.add_element, ElementKind.TEXT), shortcut="T"
        )
        self.act_add_image = a(tr("&Image…"), window.add_image)
        self.act_add_shape = a(tr("&Forme"), partial(window.add_element, ElementKind.SHAPE))
        #: The shapes one by one: the menu of "Shape".
        self.shape_actions: dict[ShapeKind, QAction] = {}
        shapes = QMenu(self)
        for shape, label in ops.SHAPE_LABELS.items():
            action = a(
                tr(label),
                partial(window.add_element, ElementKind.SHAPE, shape=shape),
                tip=tr("Ajouter une forme au menu"),
            )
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
        self.act_add_slideshow = a(
            tr("Ajouter un &diaporama…"),
            window.add_slideshow,
            tip=tr(
                "Un titre qui montre des photos, une par chapitre, avec la musique de votre "
                "choix (expérimental)"
            ),
        )
        self.act_add_slot = a(
            tr("Ajouter un &emplacement vide"),
            window.add_slot,
            tip=tr(
                "Un titre sans vidéo, à remplir plus tard ou à garder dans un modèle ; les "
                "vidéos ajoutées ensuite le remplissent"
            ),
        )
        self.act_remove_slots = a(
            tr("&Retirer les emplacements vides"),
            window.remove_empty_slots,
            tip=tr("Retire les titres sans vidéo et les boutons qui y mènent"),
        )
        self.act_name_videos = a(
            tr("Nommer les vidéos d'après une &liste…"),
            window.name_videos_from_list,
            tip=tr("Un fichier texte, un nom par ligne, dans l'ordre des vidéos"),
        )
        self.act_title_video = a(tr("&Choisir la vidéo…"), window._choose_selected_video)
        self.act_title_analyze = a(tr("&Analyser à nouveau"), window._analyze_selected_title)
        self.act_title_report = a(tr("&Rapport d'analyse…"), window._report_selected_title)
        self.act_title_rename = a(tr("Re&nommer le titre…"), window._rename_selected_title)
        self.act_title_delete = a(tr("&Supprimer le titre"), window._delete_selected_title)
        # Its text and its tip are those of ``chapter_menu_entry``, which follow the title shown.
        self.act_title_chapter_menu = a(
            tr("Générer le menu de chapitres…"), window._chapter_menu_of_selected_title
        )
        # Not made by ``a``, which follows ``toggled``: the box shows what the project says, and
        # must not push a command when it is set to it.
        self.act_title_start = QAction(tr("Lire au démarrage du disque"), self)
        self.act_title_start.setStatusTip(tr("Le disque démarre par ce titre, avant tout menu"))
        self.act_title_start.setCheckable(True)
        self.act_title_start.triggered.connect(window._start_with_selected_title)
        # Its text follows the title selected, which may have the menu already.
        self.act_title_popup = a(
            tr("Créer le menu pop-up"),
            window._edit_selected_popup,
            tip=tr("Les boutons que la touche Pop-up de la télécommande affiche pendant ce titre"),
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
        self.act_edit_view = QAction(tr("Mode é&dition"), self)
        self.act_edit_view.setIconText(tr("Édition"))
        self.act_edit_view.setStatusTip(tr("Modifier les menus"))
        self.act_edit_view.setCheckable(True)
        self.act_edit_view.setChecked(True)
        self.act_edit_view.triggered.connect(window._show_editing)
        self.act_simulation = a(
            tr("Mode s&imulation (télécommande)"),
            window.set_simulation,
            shortcut="F5",
            checkable=True,
            tip=tr(
                "Flèches : naviguer · Entrée : valider · Début : Top Menu · Pg préc. / Pg "
                "suiv. : chapitres · Fin : fin du titre · F5 : revenir à l'édition"
            ),
        )
        self.act_simulation.setIconText(tr("Simulation"))
        # Without their access keys, as the panel toggles of the menu bar of 1.x: in the view
        # options of the status bar they would take those of its other entries (the same for the
        # main color, below).
        self.act_navigation_pane = a(
            plain_text(tr("Volet des &menus et des titres")),
            window._set_navigation_visible,
            checkable=True,
            checked=True,
        )
        self.act_format_pane = a(
            plain_text(tr("Volet des &propriétés")),
            window._set_format_visible,
            checkable=True,
            checked=True,
        )
        self.act_layers = a(
            plain_text(tr("Volet des &calques")),
            window._set_layers_visible,
            checkable=True,
            checked=True,
        )
        self.act_search = a(
            tr("&Rechercher une commande"), window.search_commands, shortcut="Alt+Q"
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
        self._build_accent_actions()
        self._build_appearance_actions()
        self._apply_icons()
        # Without a menu bar, an action's shortcut works once the window holds the action
        # (cut, copy and paste only act in the editor, which already holds them).
        clipboard_actions = (self.act_cut, self.act_copy, self.act_paste)
        self.addActions(
            [action for action in self._command_actions() if action not in clipboard_actions]
        )

    def _build_accent_actions(self) -> None:
        """The main color of the interface: the colors offered, and one of one's own."""
        window = cast("MainWindow", self)
        colors = QMenu(self)
        group = QActionGroup(self)
        #: The main colors offered, by name.
        self.accent_actions: dict[str, QAction] = {}
        for key, color in ACCENT_COLORS.items():
            action = QAction(swatch_icon(color), tr(ACCENT_NAMES[key]), self)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, k=key: window.set_accent(k))
            group.addAction(action)
            colors.addAction(action)
            self.accent_actions[key] = action
        colors.addSeparator()
        self.act_choose_accent = self._make_action(
            tr("Autre c&ouleur principale…"),
            window.choose_accent,
            tip=tr("Choisir une couleur à soi pour l'interface"),
        )
        colors.addAction(self.act_choose_accent)
        self.act_accent = QAction(plain_text(tr("&Couleur principale")), self)
        self.act_accent.setStatusTip(tr("La couleur de l'interface, bleue à l'origine"))
        self.act_accent.setMenu(colors)

    def _build_appearance_actions(self) -> None:
        """The appearance of the interface: dark, light or the system's."""
        window = cast("MainWindow", self)
        appearances = QMenu(self)
        group = QActionGroup(self)
        #: The appearances offered, by name.
        self.appearance_actions: dict[str, QAction] = {}
        for key in APPEARANCES:
            action = QAction(tr(APPEARANCE_COMMANDS[key]), self)
            action.setStatusTip(tr(APPEARANCE_TIPS[key]))
            action.setCheckable(True)
            action.setIconVisibleInMenu(
                False
            )  # the check mark is the sign; the search shows the icon
            action.triggered.connect(lambda _checked=False, k=key: window.set_appearance(k))
            group.addAction(action)
            appearances.addAction(action)
            self.appearance_actions[key] = action
        self.act_appearance = QAction(plain_text(tr("&Apparence")), self)
        self.act_appearance.setStatusTip(tr("Interface sombre, claire ou celle du système"))
        self.act_appearance.setMenu(appearances)

    def _apply_icons(self) -> None:
        """The icons of the actions, in the colors of the interface."""
        theme = current()
        for name, icon_name in _ICONS.items():
            getattr(self, name).setIcon(icons.themed_icon(icon_name, theme))
        for key, action in self.appearance_actions.items():
            action.setIcon(icons.themed_icon(APPEARANCE_ICONS[key], theme))
        # The lists that carry an icon of their own, once they are built.
        for menu_name, icon_name in (("_align_menu", "align_left"), ("_recent_menu", "recent")):
            menu = getattr(self, menu_name, None)
            if menu is not None:
                menu.setIcon(icons.themed_icon(icon_name, theme))
        for shape, action in self.shape_actions.items():
            action.setIcon(shape_icon(shape, theme.text_soft))
        for mode, action in self.align_actions.items():
            action.setIcon(icons.themed_icon(_ALIGN_ICONS[mode], theme))
        for axis, action in self.distribute_actions.items():
            action.setIcon(icons.themed_icon(_DISTRIBUTE_ICONS[axis], theme))
        for state, action in self.state_actions.items():
            action.setIcon(icons.themed_icon(_STATE_ICONS[state], theme))

    def _selection_commands(self) -> list[list[list[tuple[QAction, str]]]]:
        """The commands on several elements, with their icons, in rows of groups: what the panel
        on the right offers under its message."""
        window = cast("MainWindow", self)
        aligns = [(action, _ALIGN_ICONS[mode]) for mode, action in self.align_actions.items()]
        spread = [
            (action, _DISTRIBUTE_ICONS[axis]) for axis, action in self.distribute_actions.items()
        ]
        return [
            [aligns[:3], aligns[3:]],
            [
                spread,
                [(window.act_group, "group"), (window.act_ungroup, "ungroup")],
                [(self.act_duplicate, "duplicate"), (self.act_delete, "delete")],
            ],
        ]

    def _command_actions(self) -> list[QAction]:
        """Every command of the window, for the shortcuts and the search."""
        # The grid step comes last, so that a search for "grille" finds the check box first.
        names = [
            name
            for name in (*_ICONS, *_PLAIN_COMMANDS)
            if name not in ("act_grid_step", "act_accent", "act_appearance", "act_clear_recent")
        ]
        named: list[QAction] = [getattr(self, name) for name in names]
        window = cast("MainWindow", self)  # the actions of the guides are made by another mixin
        return [
            *named,
            *self.shape_actions.values(),
            *self.align_actions.values(),
            *self.distribute_actions.values(),
            *self.state_actions.values(),
            *self.appearance_actions.values(),
            window.act_grid_step,
            *window.grid_step_actions.values(),
        ]

    def _searchable_commands(self) -> list[QAction]:
        hidden = [getattr(self, name) for name in _NOT_SEARCHED]
        return [action for action in self._command_actions() if action not in hidden]

    # ================================================================== menus
    def _build_align_menu(self) -> None:
        """The list of alignments, of the toolbar, the canvas and the menu bar."""
        self._align_menu = QMenu(tr("Ali&gner"), self)
        aligns = list(self.align_actions.values())
        self._align_menu.addActions(aligns[:3])  # horizontally
        self._align_menu.addSeparator()
        self._align_menu.addActions(aligns[3:])  # vertically
        self._align_menu.addSeparator()
        self._align_menu.addActions(list(self.distribute_actions.values()))
        self._align_menu.setIcon(icons.themed_icon("align_left", current()))

    def _build_recent_menu(self) -> None:
        window = cast("MainWindow", self)
        self._recent_menu = QMenu(tr("Projets &récents"), self)
        self._recent_menu.setIcon(icons.themed_icon("recent", current()))
        self._recent_menu.triggered.connect(window._on_recent_triggered)
        window._refresh_recent_menu()

    def _uses_system_menu_bar(self) -> bool:
        """macOS keeps a menu bar at the top of the screen, which the interface fills."""
        return QApplication.platformName() == "cocoa"

    def _build_menus(self) -> None:
        """No menu bar in the window: the toolbar, the panels, the File view and the search hold
        the commands. Only the two lists that they share — or, on macOS, the whole menu bar.
        """
        if not self._uses_system_menu_bar():
            self._build_recent_menu()
            self._build_align_menu()
            return
        window = cast("MainWindow", self)
        bar = self.menuBar()
        file_menu = bar.addMenu(tr("&Fichier"))
        file_menu.addActions([self.act_new, self.act_open])
        self._build_recent_menu()
        file_menu.addMenu(self._recent_menu)
        file_menu.addAction(self.act_import_dvdstyler)
        file_menu.addSeparator()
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
            [
                self.act_new_menu,
                self.act_rename_menu,
                self.act_duplicate_menu,
                self.act_delete_menu,
                self.act_set_main,
            ]
        )
        menu_menu.addSeparator()
        menu_menu.addActions([self.act_menu_up, self.act_menu_down])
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

        titles_menu = bar.addMenu(tr("&Titres"))
        titles_menu.addActions(
            [
                self.act_add_title,
                self.act_add_slideshow,
                self.act_add_slot,
                self.act_remove_slots,
                self.act_name_videos,
            ]
        )
        titles_menu.addSeparator()
        titles_menu.addActions(
            [
                self.act_title_video,
                self.act_title_analyze,
                self.act_title_report,
                self.act_title_rename,
                self.act_title_delete,
            ]
        )
        titles_menu.addSeparator()
        titles_menu.addActions(
            [self.act_title_chapter_menu, self.act_title_start, self.act_title_popup]
        )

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
        view_menu.addActions([self.act_edit_view, self.act_simulation])
        view_menu.addSeparator()
        view_menu.addActions([self.act_navigation_pane, self.act_layers, self.act_format_pane])
        view_menu.addSeparator()
        view_menu.addActions([self.act_search, self.act_accent, self.act_appearance])

        help_menu = bar.addMenu(tr("A&ide"))
        help_menu.addActions([self.act_documentation, self.act_releases])
        help_menu.addSeparator()
        help_menu.addActions([self.act_report_problem, self.act_log_folder])
        help_menu.addSeparator()
        help_menu.addActions([self.act_about, self.act_about_qt])
