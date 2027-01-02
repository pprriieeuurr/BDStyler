"""Main window: the title bar, the toolbar, the menus and titles on the left, the menu editor, the
inspector on the right and the status bar — and the File view over the editor.

The window contains *no* editing logic: it translates the user's actions into calls to
:mod:`bdstyler.gui.operations` (undoable) and orchestrates the views. The actions themselves come
from its base class (:mod:`bdstyler.gui.actions`), the parts around the editor from
:mod:`bdstyler.gui.shell` and their look from :mod:`bdstyler.gui.design`. Dialogs are isolated in
small replaceable methods (``report_error``, ``ask_save_changes``) so that the tests can drive the
window without interaction.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from PySide6.QtCore import (
    QByteArray,
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QSettings,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QGuiApplication,
    QImageReader,
    QKeySequence,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from bdstyler import __version__
from bdstyler import burn as burning
from bdstyler.bdmv import PlanError, compile_project
from bdstyler.burn import Backend, BurnReport
from bdstyler.burn.system_tool import handed_over
from bdstyler.core import media_import, pipeline
from bdstyler.core.alignment import AlignMode, Axis
from bdstyler.core.chapter_menus import ChapterMenuOptions
from bdstyler.core.disc_choices import DiscValue, field_heading
from bdstyler.core.disc_start import starts_disc
from bdstyler.core.group_resize import ResizeOptions
from bdstyler.core.groups import ReorderMode
from bdstyler.core.playback import Playback, Player, RemoteKey, Screen
from bdstyler.core.recovery import Recovery
from bdstyler.core.restyle import Restyle, RestyleChoices
from bdstyler.core.settings import DEFAULT_GRID_STEP, SettingsStore
from bdstyler.core.slots import chapters_needed, empty_slots, is_slot, natural_order
from bdstyler.core.templates import infer_coloring
from bdstyler.core.title_names import NamesError, names_beyond, read_names, showing_names
from bdstyler.core.user_templates import TemplateStore, UserTemplate, is_template_file
from bdstyler.core.video_format import picture_name
from bdstyler.i18n import current_language, tr, trc, trn
from bdstyler.models import (
    MAX_SLIDES,
    ActionKind,
    BackgroundKind,
    ButtonState,
    ElementKind,
    Menu,
    Project,
    ShapeKind,
    Slide,
    Slideshow,
    Title,
    VideoFormat,
)
from bdstyler.models.validation import popup_name
from bdstyler.tasks import OperationCancelled

from . import clipboard, links
from . import operations as ops
from .actions import zoom_text
from .arrange_actions import ArrangeActions
from .background import run_task
from .burn import Burner
from .burn_dialog import BurnDialog
from .chapter_menu_actions import ChapterMenuActions
from .commands import SetFieldCommand
from .compile_dialog import CompileDialog, DiscChoice, default_output_base
from .descriptions import describe_actions
from .design import theme as design_theme
from .design import tokens
from .design.accent import ask_accent
from .design.chrome import ChromeMixin
from .design.widgets import ElidedLabel, separator
from .diagnosis_dialog import DiagnosisDialog
from .document import ProjectDocument
from .guide_actions import GuideActions
from .menu_editor.items import ElementItem, GroupHandle
from .menu_editor.scene import MenuScene, popup_key
from .menu_editor.view import MenuView
from .palette_dialog import PaletteDialog
from .pending_entry import enter_typed_field, hold_keys
from .preferences_dialog import PreferencesDialog
from .project_files import is_project_file
from .properties_panel import PropertiesPanel
from .qt_utils import (
    IMAGE_EXTENSIONS,
    IMAGE_FILTER,
    VIDEO_EXTENSIONS,
    VIDEO_FILTER,
    from_qcolor,
    literal_tooltip,
    to_qcolor,
)
from .recovery import RecoveryChoice, RecoveryKeeper
from .shell.drop_overlay import DropOverlay
from .shell.file_view import HOME, NEW, FileView
from .shell.inspector import PROPERTIES, TITLE, Inspector
from .shell.sidebar import Sidebar
from .shell.status_bar import TAB_REACHES_BAR, ViewButton, ZoomControls, editing_hint
from .shell.title_bar import TitleBar, saved_state
from .shell.toolbar import Tool, Toolbar
from .size_gauge import SizeGauge, StatusRoom
from .slideshow_editor import choose_photo_files
from .start_folders import (
    DOCUMENTS,
    PICTURES,
    VIDEOS,
    dialog_start,
    last_folder,
    remember_folder,
)
from .template_files import NAMES_FILTER, TemplateFiles, named_message
from .template_form import TemplateForm
from .template_gallery import StartChoice
from .thumbnail_loader import ThumbnailLoader
from .title_panel import TitlePanel

ZOOM_STEP = 1.25
#: Left free around a new window for its frame and its title bar.
_FRAME_ROOM = QSize(32, 64)
#: Pause (ms) after the last change of the project before the size gauges are computed again:
#: a drag changes an element at the rate of the mouse.
_GAUGE_DELAY_MS = 200
#: Width (px) that the name of the menu shown takes in the status bar at the most; and the one that
#: a narrow window always leaves it, which holds the number of any menu ("Menu 12 sur 12").
_WIDEST_MENU_LABEL = 320
_NARROWEST_MENU_LABEL = 120
#: Keys of the settings of the layout (the geometry of the window is under "window/").
_SPLITTER_KEY = "editor/splitter"
#: Whether the user set the widths of the panels, which then stay as they are.
_DRAGGED_KEY = "editor/splitter_dragged"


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
    #: Step of the grid, in pixels of the menu (kept in the settings, unlike the rest).
    grid_step: int = DEFAULT_GRID_STEP
    #: The rulers, and with them the guides.
    rulers: bool = False


class MainWindow(ChromeMixin, TemplateFiles, ArrangeActions, GuideActions, ChapterMenuActions):
    """The window of BDStyler."""

    def __init__(
        self,
        document: ProjectDocument | None = None,
        *,
        restore_state: bool = True,
        settings: SettingsStore | None = None,
        recovery_dir: Path | None = None,
        log_dir: Path | None = None,
        template_store: TemplateStore | None = None,
    ) -> None:
        super().__init__()
        #: Preferences (recent projects, ffmpeg folder); without a file if not provided.
        self.settings_store = settings if settings is not None else SettingsStore()
        #: The templates of the user; without a folder, there are none and none can be saved.
        self.template_store = template_store if template_store is not None else TemplateStore(None)
        #: Recovery copies of the unsaved changes; without a folder, none is written.
        self.recovery = RecoveryKeeper(self, recovery_dir)
        #: Folder of the journal, which the Help menu opens; ``None``: no journal is kept.
        self.log_dir = log_dir
        self._doc: ProjectDocument | None = None
        #: The pictures of the videos that buttons show (the editor and the thumbnails of the
        #: menus draw them where the play sign was), got outside the interface thread.
        self._thumbnails = ThumbnailLoader(self)
        self._scenes: dict[str, MenuScene] = {}
        self._views: dict[str, MenuView] = {}
        self._view_settings = ViewSettings(grid_step=self.settings_store.settings.grid_step)
        #: What the resizes of several elements keep, shared by the menus and the inspector.
        self._resize_options = ResizeOptions()
        self._restore_state = restore_state
        # Simulation: the player of the disc (none if the disc cannot be made: the problem says
        # why), made again when the project has changed since (see _simulated_player).
        self._player: Player | None = None
        self._player_problem = ""
        self._player_made_at: int | None = None
        self._disc_changes = 0
        # The size gauges (the toolbar makes one and registers it): one pause after the last
        # change, one computation of the usage of the disc feeds them all.
        self._size_gauges: list[SizeGauge] = []
        self._disc_usage: pipeline.DiscUsage | None = None
        self._size_timer = QTimer(self)
        self._size_timer.setSingleShot(True)
        self._size_timer.setInterval(_GAUGE_DELAY_MS)
        self._size_timer.timeout.connect(self.update_size_gauge)
        self._backstage: FileView | None = None

        # Extension points: replaced by the tests to avoid modal dialogs.
        self.report_error: Callable[[str, str], None] = self._show_error_box
        self.show_information: Callable[[str, str], None] = self._show_information_box
        #: After an analysis without ffprobe (its message is given): whether to open the
        #: Preferences, where its folder is set.
        self.ask_open_preferences: Callable[[str], bool] = self._ask_open_preferences_box
        self.ask_save_changes: Callable[[], QMessageBox.StandardButton] = self._ask_save_changes_box
        #: Missing files on opening: folder to look for them in, or ``None`` (without them).
        self.ask_missing_folder: Callable[[list[Path], str], Path | None] = (
            self._ask_missing_folder_box
        )
        #: Video of a title (its name is given): file chosen, or ``None``.
        self.choose_video: Callable[[str], Path | None] = self._choose_video_box
        #: Photos of a slideshow (the title of the dialog is given): files chosen, in any order.
        self.choose_photos: Callable[[str], list[Path]] = self._choose_photos_box
        #: Whether the slideshow of a title is given up for a video.
        self.confirm_replace_slideshow: Callable[[Title], bool] = (
            self._confirm_replace_slideshow_box
        )
        #: The DVDStyler project to import, or ``None``; what the import could not convert.
        self.choose_dvdstyler_file: Callable[[], Path | None] = self._choose_dvdstyler_file_box
        self.show_import_notes: Callable[[str, list[str]], None] = self._show_import_notes_box
        #: Template made from the project: what names it, or ``None``.
        self.ask_new_template: Callable[[Project], TemplateForm | None] = self._ask_new_template_box
        #: Template applied to the open project: what is chosen, or ``None``.
        self.ask_apply_template: Callable[
            [str, Callable[[RestyleChoices], Restyle], list[Title]], RestyleChoices | None
        ] = self._ask_apply_template_box
        #: How the chapter menu of a title is made: the choices of the user, or ``None``.
        self.ask_chapter_menu: Callable[[Project, Title], ChapterMenuOptions | None] = (
            self._ask_chapter_menu_box
        )
        #: A template of the user renamed: its new name and description, or ``None``.
        self.ask_template_name: Callable[[UserTemplate], tuple[str, str] | None] = (
            self._ask_template_name_box
        )
        #: Whether the template of that name is deleted.
        self.confirm_delete_template: Callable[[str], bool] = self._confirm_delete_template_box
        #: Template file to import, and where to export one (a file name is proposed).
        self.choose_template_file: Callable[[], Path | None] = self._choose_template_file_box
        self.choose_template_destination: Callable[[str], Path | None] = (
            self._choose_template_destination_box
        )
        #: A list of the names of the videos (the one used last is given), or ``None``.
        self.choose_names_file: Callable[[Path | None], Path | None] = self._choose_names_file_box
        #: A main color of one's own: the one chosen, or ``None``.
        self.pick_color: Callable[[str], str | None] = lambda initial: ask_accent(self, initial)
        # … and to compile without really encoding (simulated writer and ISO image).
        self.disc_writer: Callable[[], pipeline.BdmvWriter] = pipeline.default_writer
        self.iso_backend: Callable[[], pipeline.IsoBackend | None] = pipeline.default_iso_backend
        self.compile_dialog: CompileDialog | None = None
        self.diagnosis_dialog: DiagnosisDialog | None = None
        #: ISO image to burn: file chosen, or ``None``.
        self.choose_image: Callable[[], Path | None] = self._choose_image_box
        #: Disc folder to burn (the one that holds ``BDMV``): folder chosen, or ``None``.
        self.choose_folder: Callable[[], Path | None] = self._choose_folder_box
        #: What burns on this system; ``None``: only the tool of the system does.
        self.burn_backend: Callable[[], Backend | None] = burning.backend
        #: Hands an image to the burning tool of the system (its attributes are replaceable).
        self.burner = Burner(self)
        self.burn_dialog: BurnDialog | None = None
        #: Unsaved changes found at startup: the copy to open and those to delete.
        self.ask_recovery: Callable[[list[Recovery]], RecoveryChoice] = self._ask_recovery_box
        #: A page in the browser, a folder in the file manager (never opened by the tests).
        self.open_url: Callable[[str], object] = links.open_url
        self.open_folder: Callable[[Path], object] = links.open_folder

        #: True while the colors are being given: a change of the system's scheme that this
        #: provokes is not one to follow.
        self._theming = False
        self._use_theme()  # before the widgets, which read the colors as they are built
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._on_system_scheme_changed)
        self.setAcceptDrops(True)
        self._drop_overlay = DropOverlay(self)
        #: Whether a click came after the last key of the window: see _focus_canvas.
        self._mouse_last = False
        self.resize(1440, 900)
        self._metrics = tokens.metrics_for(self.width())
        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(True)
        self._tabs.tabBar().hide()  # the panel on the left shows the menus
        # The widget stands for its tab bar for the focus, and the bar is hidden: the Tab key
        # stopped there, and never reached the panel on the right.
        self._tabs.setFocusProxy(None)  # type: ignore[arg-type]  # the stub has no None
        self._tabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._build_panels()
        self._build_actions()
        self._navigation.add_layer_tools(
            [(self.act_duplicate, "duplicate"), (self.act_delete, "delete")]
        )
        self._props.set_selection_tools(self._selection_commands())
        self._build_menus()
        self._build_window()
        self._build_statusbar()
        self._show_accent()
        self._show_appearance()
        QApplication.clipboard().dataChanged.connect(self._on_clipboard_changed)

        self._tabs.currentChanged.connect(self._on_tab_changed)
        self.set_document(document if document is not None else ProjectDocument())
        if restore_state:
            self._restore_geometry()

    # ================================================================== construction
    def _build_panels(self) -> None:
        """The menus, titles and layers on the left; the inspector and the panel of a title on
        the right.
        """
        navigation = Sidebar(self._metrics)
        navigation.set_thumbnails(self._thumbnails)
        self._connect_tree(navigation)
        #: The menus, titles and layers, on the left.
        self._navigation = self._tree = navigation
        self._layers = navigation.layers_panel
        self._props = PropertiesPanel()
        self._props.resize_options = self._resize_options
        self._props.checkDetailsRequested.connect(self.show_disc_check)
        self._props.paletteRequested.connect(self._on_palette_requested)
        self._props.focusReleased.connect(self._focus_canvas)
        navigation.backgroundRequested.connect(self._show_background)
        navigation.layersMenuRequested.connect(self._on_layers_menu_requested)
        self._title_panel = TitlePanel()
        self._title_panel.analyzeRequested.connect(self.reanalyze_title)
        self._title_panel.reportRequested.connect(self.show_title_report)
        self._title_panel.chooseVideoRequested.connect(self.choose_title_video)
        self._title_panel.choosePhotosRequested.connect(self.choose_title_photos)
        self._title_panel.popupRequested.connect(self.edit_title_popup)
        self._title_panel.popupAgainRequested.connect(self.make_title_popup)
        self._title_panel.popupRemovalRequested.connect(self.remove_title_popup)
        self._title_panel.chapterMenuRequested.connect(self.request_chapter_menu)
        self._format_pane = Inspector(self._props, self._title_panel, self._metrics)
        navigation.menuActivated.connect(self._format_pane.show_selection)

    def _connect_tree(self, tree: Sidebar) -> None:
        """The window answers the requests of the panel on the left."""
        tree.menuActivated.connect(self.open_menu)
        tree.addMenuRequested.connect(self.new_menu)
        tree.addTitleRequested.connect(self.add_titles)
        tree.addSlideshowRequested.connect(self.add_slideshow)
        tree.renameRequested.connect(self._rename_requested)
        tree.duplicateRequested.connect(self.duplicate_menu)
        tree.moveRequested.connect(self.move_menu_by)
        tree.movedTo.connect(self.move_menu_to)
        tree.deleteRequested.connect(self._delete_requested)
        tree.setMainMenuRequested.connect(self.set_main_menu)
        tree.analyzeRequested.connect(self.reanalyze_title)
        tree.reportRequested.connect(self.show_title_report)
        tree.titleSelected.connect(self.show_title)
        tree.chooseVideoRequested.connect(self.choose_title_video)
        tree.choosePhotosRequested.connect(self.choose_title_photos)
        tree.startRequested.connect(self.set_disc_start)
        tree.popupRequested.connect(self.edit_title_popup)
        tree.popupRemovalRequested.connect(self.remove_title_popup)
        tree.chapterMenuRequested.connect(self.request_chapter_menu)
        tree.removeSlotsRequested.connect(self.remove_empty_slots)
        tree.addSlotRequested.connect(self.add_slot)
        tree.nameVideosRequested.connect(self.name_videos_from_list)

    def _build_window(self) -> None:
        """The title bar over the editor — the toolbar, then the panels around the menu — and,
        when asked for, over the File view.
        """
        self._header = TitleBar(
            self,
            save=self.act_save,
            undo=self.act_undo,
            redo=self.act_redo,
            edit=self.act_edit_view,
            simulation=self.act_simulation,
            commands=self._searchable_commands,
            metrics=self._metrics,
        )
        self._header.fileRequested.connect(self.open_backstage)
        self._header.backRequested.connect(self.close_backstage)

        self._editor = QWidget()
        column = QVBoxLayout(self._editor)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self._toolbar = self._make_toolbar()
        self._toolbar.focusReleased.connect(self._focus_canvas)
        column.addWidget(self._toolbar)
        self._canvas = QStackedWidget()
        self._canvas.setObjectName("canvasArea")
        self._canvas.addWidget(self._tabs)
        self._empty_canvas = self._make_empty_canvas()
        self._canvas.addWidget(self._empty_canvas)
        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.setObjectName("editorSplitter")
        self._splitter.setChildrenCollapsible(False)
        self._splitter.setHandleWidth(1)
        for widget in (self._navigation, self._canvas, self._format_pane):
            self._splitter.addWidget(widget)
        self._splitter.setStretchFactor(1, 1)
        #: Whether the widths of the panels are the user's own, kept whatever the window.
        self._panels_dragged = False
        self._splitter.splitterMoved.connect(self._on_splitter_moved)
        self._size_panels(self.width())
        column.addWidget(self._splitter, 1)

        self._root = QStackedWidget()
        self._root.addWidget(self._editor)
        self._backstage = self._make_file_view()
        self._root.addWidget(self._backstage)

        central = QWidget()
        central.setObjectName("shell")
        column = QVBoxLayout(central)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self._header)
        column.addWidget(self._root, 1)
        self.setCentralWidget(central)
        self.install_chrome(self._header, self._header.window_buttons.maximize_button)
        self._header.set_custom_chrome(self.has_custom_chrome())

    def _make_toolbar(self) -> Toolbar:
        toolbar = Toolbar(
            add=[
                Tool(self.act_add_text, "text", tr("Texte")),
                Tool(self.act_add_image, "image", tr("Image")),
                Tool(self.act_add_shape, "shape", tr("Forme")),
                Tool(self.act_add_button, "button", tr("Bouton")),
            ],
            media=[
                Tool(self.act_add_title, "video_add", tr("Ajouter vidéos")),
                Tool(self.act_new_menu, "menu_new", tr("Nouveau menu")),
            ],
            organise=[
                # Short captions of their own: translations of the menu entries are too long.
                Tool(self._align_menu.menuAction(), "align_left", trc("barre d'outils", "Aligner")),
                Tool(self.act_front, "front", trc("barre d'outils", "Premier plan")),
                Tool(self.act_back, "back", trc("barre d'outils", "Arrière-plan")),
                Tool(self.act_forward, "forward", trc("barre d'outils", "Avancer")),
                Tool(self.act_backward, "backward", trc("barre d'outils", "Reculer")),
                Tool(self.act_group, "group", trc("barre d'outils", "Grouper")),
                Tool(self.act_ungroup, "ungroup", trc("barre d'outils", "Dissocier")),
            ],
            compile_action=self.act_compile,
            burn_actions=[self.act_burn, self.act_burn_folder],
            metrics=self._metrics,
        )
        self._register_size_gauge(toolbar.gauge)
        return toolbar

    def _make_empty_canvas(self) -> QWidget:
        """What the canvas shows without a menu to show."""
        empty = QWidget()
        empty.setObjectName("canvasEmpty")
        label = QLabel(tr("Aucun menu à afficher."))
        label.setProperty("role", "muted")
        button = QPushButton(tr("Nouveau menu"))
        button.setProperty("variant", "primary")
        button.clicked.connect(self.new_menu)
        layout = QVBoxLayout(empty)
        layout.addStretch(1)
        layout.addWidget(label, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
        return empty

    def _make_file_view(self) -> FileView:
        view = FileView(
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
        view.backRequested.connect(self.close_backstage)
        view.pageChanged.connect(self._on_file_page_changed)
        view.templateChosen.connect(self._create_from_backstage)
        view.templateApplied.connect(self._apply_from_backstage)
        view.importRequested.connect(self.import_template)
        view.exportRequested.connect(self.export_template)
        view.renameRequested.connect(self.rename_template)
        view.deleteRequested.connect(self.delete_template)
        view.recentChosen.connect(self._open_from_backstage)
        view.browseRequested.connect(self._browse_from_backstage)
        view.dvdstylerRequested.connect(self.import_dvdstyler)
        view.folderRequested.connect(self._open_project_folder)
        view.namesListToggled.connect(self._use_names_file)
        view.namesListRequested.connect(self._choose_names_for_templates)
        settings = self.settings_store.settings
        view.set_names_list(settings.names_file, settings.use_names_file)
        self._header.templateSearchChanged.connect(view.set_template_filter)
        return view

    def _build_statusbar(self) -> None:
        status = self.statusBar()
        status.setObjectName("statusBar")
        status.setSizeGripEnabled(False)
        status.setFixedHeight(self._metrics.status_height)
        #: What to do next (a status message takes its place for a while).
        self._hint_label = ElidedLabel(role="muted")
        # Its text begins where the messages of the bar do (Qt draws those 6 px from the edge),
        # and not 2 px from it as the bar places a widget.
        self._hint_label.setContentsMargins(4, 0, 0, 0)
        status.addWidget(self._hint_label, 1)
        #: The menu shown. A pop-up menu has the name of its title, which may be a long one: it
        #: is cut where there is no room for it, and never keeps the window wide.
        self._menu_label = ElidedLabel()
        self._menu_label.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        self._menu_label.setMaximumWidth(_WIDEST_MENU_LABEL)
        status.addWidget(self._menu_label)
        self._menu_told = False  # whether it says something (see _follow_current_menu)
        # Qt hides the widgets on the left of the bar while a message is shown, then shows them
        # again unless hidden on purpose: the label is taken out again when it says nothing.
        status.messageChanged.connect(self._fit_menu_label)
        # A message longer than its room is cut without a sign of it: the pointer reads it whole.
        status.messageChanged.connect(lambda text: status.setToolTip(literal_tooltip(text)))
        self._selection_label = QLabel()
        self._cursor_label = QLabel()
        self._cursor_label.setMinimumWidth(70)
        #: The selection and the place of the pointer: they leave a status bar that has no room
        #: for them beside its buttons, or a message that they would cut.
        self._position = QWidget()
        # As wide as its texts, never less: what StatusRoom counts is what the bar gives it.
        self._position.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        row = QHBoxLayout(self._position)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        #: A line between the two, once there is a selection: run together, they read as one.
        self._position_line = separator(Qt.Orientation.Vertical)
        self._position_line.setFixedHeight(14)
        self._position_line.hide()
        for label in (self._selection_label, self._cursor_label):
            label.setProperty("role", "muted")
        row.addWidget(self._selection_label)
        row.addWidget(self._position_line, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self._cursor_label)
        status.addPermanentWidget(self._position)
        view_button = ViewButton(
            [
                [
                    self.act_grid,
                    self.act_snap,
                    self.act_safe,
                    self.act_links,
                    self.act_badges,
                    self.act_rulers,
                ],
                [self.act_clear_guides, self.act_grid_step],
                list(self.state_actions.values()),
                [self.act_zoom_100],
                [self.act_navigation_pane, self.act_layers, self.act_format_pane],
                [self.act_accent, self.act_appearance],  # the lists of the colors and the looks
            ]
        )
        status.addPermanentWidget(view_button)
        self._zoom_controls = ZoomControls(
            zoom_out=self.act_zoom_out,
            zoom_in=self.act_zoom_in,
            fit=self.act_zoom_fit,
        )
        self._zoom_label = self._zoom_controls.percent
        self._zoom_controls.zoomRequested.connect(self._zoom_to)
        status.addPermanentWidget(self._zoom_controls)
        StatusRoom(status, self._position)
        controls = self._zoom_controls
        #: The controls of the bar, in the order in which Tab reaches them: after the rest.
        self._status_controls: tuple[QWidget, ...] = (
            view_button,
            controls.zoom_out_button,
            controls.slider,
            controls.zoom_in_button,
            controls.fit_button,
        )

    def _apply_metrics(self, metrics: tokens.Metrics) -> None:
        """A wider or narrower window: the sizes that go with it."""
        self._metrics = metrics
        self._header.set_metrics(metrics)
        self._toolbar.set_metrics(metrics)
        self._navigation.set_metrics(metrics)
        self._format_pane.set_metrics(metrics)
        self.statusBar().setFixedHeight(metrics.status_height)
        if not self._panels_dragged:
            # once the window has laid out its new width
            QTimer.singleShot(0, self, lambda: self._size_panels(self._splitter.width()))

    def _size_panels(self, width: int) -> None:
        """Gives the panels the widths that go with the size of the window (``width`` pixels in
        all), and the rest to the menu.
        """
        left, right = self._metrics.sidebar_width, self._metrics.inspector_width
        self._splitter.setSizes([left, max(width - left - right, 400), right])

    def _on_splitter_moved(self, position: int, index: int) -> None:
        self._panels_dragged = True

    def focusNextPrevChild(self, forward: bool) -> bool:
        if TAB_REACHES_BAR:  # else reading the chain voids widgets (see status_bar)
            self._keep_status_bar_last()
        return super().focusNextPrevChild(forward)

    def _keep_status_bar_last(self) -> None:
        """Qt puts each new widget at the end of the chain of the focus, after the status bar:
        Tab would reach its controls before the menu, or before the fields made since. They go
        back to the end.
        """
        status = self.statusBar()
        last: QWidget | None = None
        widget = self.nextInFocusChain()
        while widget is not None and widget is not self:
            # setTabOrder() ignores a widget that takes no focus
            if widget.focusPolicy() != Qt.FocusPolicy.NoFocus and not status.isAncestorOf(widget):
                last = widget
            widget = widget.nextInFocusChain()
        for control in self._status_controls:
            if last is not None:
                QWidget.setTabOrder(last, control)
            last = control

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        metrics = tokens.metrics_for(event.size().width())
        if self._backstage is not None and metrics != self._metrics:
            self._apply_metrics(metrics)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        # The window of the system hears of a drag before the widget under the pointer: see
        # eventFilter.
        if (handle := self.windowHandle()) is not None:
            handle.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        # The window of the system, where every press comes through: the keys or the mouse.
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress:
            self._mouse_last = True
        elif kind in (QEvent.Type.KeyPress, QEvent.Type.ShortcutOverride):
            self._mouse_last = False  # a key that is a shortcut comes as the latter alone
        # A drag over a text field, as it moves or as it comes in from a window that covered
        # this one: the field would take the files for text. The offer covers it first, and the
        # window gets them.
        elif kind in (QEvent.Type.DragEnter, QEvent.Type.DragMove) and isinstance(
            event, QDragMoveEvent
        ):
            self._offer_drop(event)
        return False

    def toolbar_commands(self) -> list[str]:
        """The labels of the commands of the toolbar."""
        return list(self._toolbar.buttons)

    # ====================================================================== theme
    def _use_theme(self) -> None:
        """Gives the application the colors of the interface, with the appearance and the main
        color chosen.
        """
        app = QApplication.instance()
        if isinstance(app, QApplication):
            settings = self.settings_store.settings
            appearance = settings.chosen_appearance()
            colors = tokens.theme(settings.chosen_accent(), design_theme.scheme_for(appearance))
            design_theme.ensure(app, colors, follow_system=appearance == "system")

    def _show_accent(self) -> None:
        accent = self.settings_store.settings.chosen_accent()
        for key, action in self.accent_actions.items():
            action.setChecked(key == accent)

    def _show_appearance(self) -> None:
        appearance = self.settings_store.settings.chosen_appearance()
        for key, action in self.appearance_actions.items():
            action.setChecked(key == appearance)

    def _apply_theme(self) -> None:
        """The main color or the appearance changed: everything that shows them is drawn again."""
        if self._theming:
            return
        self._theming = True
        try:
            self._use_theme()
            self._show_accent()
            self._show_appearance()
            self._apply_icons()
            design_theme.restyle_all()
            for view in self._views.values():
                view.viewport().update()
        finally:
            self._theming = False

    def _on_system_scheme_changed(self, _scheme: Qt.ColorScheme) -> None:
        """The system went light or dark: an interface that follows it does the same."""
        if self.settings_store.settings.chosen_appearance() == "system":
            self._apply_theme()

    def set_accent(self, accent: str) -> None:
        """Takes ``accent`` as the main color of the interface, and keeps it: a name of
        :data:`~bdstyler.core.settings.ACCENT_COLORS` or "#rrggbb".
        """
        self._settings_saved(self.settings_store.set_accent(accent))
        self._apply_theme()

    def set_appearance(self, appearance: str) -> None:
        """Takes ``appearance`` (one of :data:`~bdstyler.core.settings.APPEARANCES`: dark, light
        or the system's) for the interface, and keeps it.
        """
        self._settings_saved(self.settings_store.set_appearance(appearance))
        self._apply_theme()

    def choose_accent(self) -> None:
        """A color of one's own, from the dialog of the system."""
        chosen = self.pick_color(self.settings_store.settings.chosen_accent())
        if chosen is not None:
            self.set_accent(chosen)

    # ====================================================================== File view
    @property
    def file_view(self) -> FileView:
        """The File view (:mod:`bdstyler.gui.shell.file_view`), which the File button shows in
        place of the editor.
        """
        assert self._backstage is not None
        return self._backstage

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
        settings = self.settings_store.settings  # the list may have come or gone since
        backstage.set_names_list(settings.names_file, settings.use_names_file)
        self._root.setCurrentWidget(backstage)
        backstage.show_page(page)
        self._header.set_backstage(True, templates=page == NEW)
        self.statusBar().setVisible(False)
        self._update_actions()
        self._update_undo_actions()
        backstage.setFocus()

    def close_backstage(self) -> None:
        """Goes back from the File view to the project."""
        if not self._backstage_open():
            return
        self._root.setCurrentWidget(self._editor)
        self._header.set_backstage(False)
        self.statusBar().setVisible(True)
        for action in (self.act_new_menu, self.act_simulation):
            action.setEnabled(True)
        self._update_actions()
        self._update_undo_actions()
        view = self.current_view()
        if view is not None:
            view.setFocus()

    def _on_file_page_changed(self, page: str) -> None:
        if self._backstage_open():
            self._header.set_backstage(True, templates=page == NEW)

    def new_project(self) -> None:
        """File → New: the templates, in the File view."""
        self.open_backstage(NEW)

    def show_start_dialog(self) -> None:
        """At startup without a project to open: the Home page of the File view."""
        self.open_backstage(HOME)

    def _create_from_backstage(self, key: str, variant: str) -> None:
        self._start(StartChoice(template=key, variant=variant or None))

    def _apply_from_backstage(self, key: str, variant: str) -> None:
        self.apply_template(key, variant or None)

    def _open_from_backstage(self, path: str) -> None:
        self._start(StartChoice(path=Path(path)))

    def _browse_from_backstage(self) -> None:
        self._start(StartChoice(browse=True))

    def _use_names_file(self, use: bool) -> None:
        """The check box of the New page: a list is chosen first if there is none yet."""
        path = self.settings_store.settings.names_file
        if use and path is None:
            path = self.choose_names_file(None)
        self.keep_names_file(path, use and path is not None)

    def _choose_names_for_templates(self) -> None:
        chosen = self.choose_names_file(self.settings_store.settings.names_file)
        if chosen is not None:
            self.keep_names_file(chosen, True)

    def _open_project_folder(self, folder: str) -> None:
        self.open_folder(Path(folder))

    def _refresh_recent_menu(self) -> None:
        super()._refresh_recent_menu()
        if self._backstage is not None:
            self._backstage.set_recent(self._existing_recent())

    def search_commands(self) -> None:
        """Alt+Q: the search of commands, ready to be typed in."""
        self.close_backstage()
        self._header.search.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self._header.search.selectAll()

    # ====================================================================== document
    @property
    def document(self) -> ProjectDocument:
        assert self._doc is not None
        return self._doc

    def set_document(self, doc: ProjectDocument) -> None:
        """Replaces the displayed project (new project, opening a file)."""
        self.close_backstage()
        old = self._doc
        for menu_id in list(self._views):
            self._close_view(menu_id)
        if old is not None:
            old.blockSignals(True)
            old.deleteLater()
        self._doc = doc
        self._disc_changes += 1  # another disc: the simulation plays this one
        self.recovery.bind(doc)  # the previous project was saved or given up: its copy goes
        self._bind(doc)
        self.update_size_gauge()
        self._thumbnails.set_document(doc)
        self._tree.set_document(doc)
        self._layers.set_document(doc)
        self._title_panel.set_context(doc, None)
        # Connected after the panel on the left, which has its new list by then.
        for signal in (
            doc.menuAdded,
            doc.menuRemoved,
            doc.titleAdded,
            doc.titleRemoved,
            doc.projectChanged,
        ):
            signal.connect(self._follow_current_menu)
        main = doc.project.main_menu()
        if main is not None:
            self.open_menu(main.id)
        self._follow_current_menu()
        self._update_title_actions()
        self._sync_panels()
        self._update_window_title()
        self._update_undo_actions()
        self._update_actions()
        # The canvas of the former project went with the focus, which Qt would give to a button
        # of the bars, ringed as if the keyboard had been used: the menu shown takes it.
        view = self.current_view()
        if view is not None:
            view.setFocus()

    def _alive(self) -> bool:
        """False while the window is being destroyed.

        Qt destroys the child widgets *before* cutting the window's connections: a scene or a
        document that emits a signal at that moment would call widgets already deleted.
        """
        return (
            isValid(self._tabs)
            and isValid(self._props)
            and isValid(self._tree)
            and isValid(self._layers)
            and isValid(self._title_panel)
        )

    def _bind(self, doc: ProjectDocument) -> None:
        # Only bound methods of Qt objects (never a lambda): Qt then cuts the connection by itself
        # when the receiver is destroyed.
        # First of all, before the tab of a new menu opens: the simulation must know that the
        # disc changed when it shows that menu.
        for signal in (
            doc.titleAdded,
            doc.titleRemoved,
            doc.titleChanged,
            doc.menuAdded,
            doc.menuRemoved,
            doc.menuChanged,
            doc.projectChanged,
            doc.elementAdded,
            doc.elementRemoved,
            doc.elementChanged,
        ):
            signal.connect(self._on_disc_changed)
            # The elements too: one that leaves its menu or aims at nothing makes the project
            # impossible to compile, and the gauge then has no size to show.
            signal.connect(self._schedule_size_gauge)
        doc.menuAdded.connect(self._on_menu_added)
        doc.menuRemoved.connect(self._discard_tab)
        doc.menuRemoved.connect(self._keep_a_menu_shown)  # after its view is gone
        doc.menuChanged.connect(self._on_menu_changed)
        doc.elementChanged.connect(self._props.on_element_changed)
        # an element that comes or goes without the selection changing (an undo, a redo): the
        # inspector still lists the buttons of the menu
        doc.elementAdded.connect(self._props.on_elements_listed)
        doc.elementRemoved.connect(self._props.on_elements_listed)
        doc.elementChanged.connect(self._on_arrangement_changed)  # Group, Ungroup
        doc.guidesChanged.connect(self._on_guides_changed)  # Clear the guides
        doc.menuChanged.connect(self._props.on_menu_changed)
        doc.titleChanged.connect(self._title_panel.on_title_changed)
        doc.titleChanged.connect(self._on_title_changed)
        doc.titleRemoved.connect(self._title_panel.on_title_removed)
        for signal in (doc.elementAdded, doc.elementRemoved, doc.elementChanged):
            signal.connect(self._title_panel.on_element_changed)  # the buttons of its pop-up menu
        for signal in (
            doc.titleAdded,
            doc.titleRemoved,  # another title than the one shown: it leaves the ends of playback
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
        # the pages of a chapter menu edited: "up to date" or not, for its button and its command
        for signal in (doc.menuChanged, doc.elementAdded, doc.elementRemoved, doc.elementChanged):
            signal.connect(self._on_menu_edited)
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

    def _on_disc_changed(self, *_args: object) -> None:
        """The project changed: the simulation will play the disc as it is now, from the menu of
        the tab (a movie playing is left).
        """
        self._disc_changes += 1
        if self._alive() and self._view_settings.simulation:
            for scene in self._scenes.values():
                scene.set_playback(None)

    def _on_modified_changed(self, modified: bool) -> None:
        if self._alive():
            self.setWindowModified(modified)
            self._update_header()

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
            self._update_actions()  # the menu shown may have another place in the list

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
        """Shows the menu in the editor (creating its view if needed) and gives it the focus; the
        pop-up menu of a title is opened like the menus of the disc.
        """
        doc = self._doc
        menu = doc.project.find_menu(menu_id) if doc is not None else None
        if doc is None or menu is None:
            return None
        view = self._views.get(menu_id)
        if view is None:
            scene = MenuScene(doc, menu_id, self)
            scene.set_thumbnails(self._thumbnails)
            self._apply_view_settings(scene)
            view = MenuView(scene)
            view.set_rulers_visible(self._view_settings.rulers)
            # Bound methods + self.sender() (see _alive): no partial/lambda.
            scene.selectionChanged.connect(self._on_scene_selection_changed)
            scene.editRequested.connect(self._on_edit_requested)
            scene.buttonActivated.connect(self._on_button_activated)
            scene.remotePressed.connect(self._on_remote_pressed)
            view.zoomChanged.connect(self._on_zoom_changed)
            view.cursorMoved.connect(self._on_cursor_moved)
            view.filesDropped.connect(self._on_files_dropped)
            view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            view.customContextMenuRequested.connect(self._on_context_menu_requested)
            self._scenes[menu_id] = scene
            self._views[menu_id] = view
            self._tabs.addTab(view, _tab_text(self._menu_name(menu)))
        self._tabs.setCurrentWidget(view)
        self._thumbnails.request_menu(menu)
        self._follow_current_menu()
        self._show_popup_owner()
        return view

    def _discard_tab(self, menu_id: str) -> None:
        """A menu is no longer in the project: its view closes. If it was the one shown, a menu of
        the disc takes its place, and not the pop-up menu of another title, which would bring that
        title with it to the list on the left and to the title panel: what is done next would be
        done to that one.
        """
        view = self._views.get(menu_id)
        if view is not None and view is self.current_view():
            self._show_a_menu_of_the_disc()
        self._close_view(menu_id)

    def _show_a_menu_of_the_disc(self) -> None:
        """The next open one, as the tabs would choose it, else the main menu. Without any menu of
        the disc, the views of the other pop-up menus close: the canvas then has nothing to show.
        """
        project, shown = self.document.project, self._tabs.currentIndex()
        for index in (*range(shown + 1, self._tabs.count()), *reversed(range(shown))):
            view = self._tabs.widget(index)
            if isinstance(view, MenuView) and project.get_menu(view.menu_scene.menu_id) is not None:
                self._tabs.setCurrentIndex(index)
                return
        main = project.main_menu()
        if main is not None:
            self.open_menu(main.id)
            return
        for menu_id in [each for each in self._views if project.popup_owner(each) is not None]:
            self._close_view(menu_id)

    def _close_view(self, menu_id: str) -> None:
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
        self._follow_current_menu()

    def _on_tab_changed(self, _index: int) -> None:
        self._sync_panels()
        self._update_actions()
        view = self.current_view()
        self._show_zoom(view.zoom if view is not None else None)
        self._follow_tab_in_simulation()
        self._follow_current_menu()
        self._show_popup_owner()

    def _on_menu_changed(self, menu_id: str) -> None:
        view, doc = self._views.get(menu_id), self._doc
        menu = doc.project.find_menu(menu_id) if doc is not None else None
        if view is not None and menu is not None:
            self._tabs.setTabText(self._tabs.indexOf(view), _tab_text(self._menu_name(menu)))

    def _on_title_changed(self, title_id: str) -> None:
        """A title renamed: its pop-up menu has its name."""
        if not self._alive() or self._doc is None:
            return
        title = self._doc.project.get_title(title_id)
        if title is not None and title.popup is not None:
            self._on_menu_changed(title.popup.id)
            self._follow_current_menu()

    def _menu_name(self, menu: Menu) -> str:
        """What the window calls a menu: its name, or the title whose pop-up menu it is."""
        owner = self.document.project.popup_owner(menu.id)
        return popup_name(owner) if owner is not None else menu.name

    def _popup_shown(self) -> Title | None:
        """The title whose pop-up menu is in the editor; ``None``: a menu of the disc is."""
        scene = self.current_scene()
        if scene is None or self._doc is None:
            return None
        return self._doc.project.popup_owner(scene.menu_id)

    def _show_popup_owner(self) -> None:
        """A pop-up menu came to the editor: its title is the one of the list on the left and of
        the title panel, on which the commands of the titles act. The inspector stays where it is.
        """
        owner = self._popup_shown() if self._alive() else None
        if owner is None:
            return
        self._navigation.mark_title(owner.id)
        if self._title_panel.title_id != owner.id:
            self._title_panel.set_context(self.document, owner.id)
            self._update_title_actions()

    def _keep_a_menu_shown(self, *_args: object) -> None:
        """Without tabs, nothing else brings back a menu when the one shown is removed."""
        if not self._alive() or self._doc is None or self.current_view() is not None:
            return
        main = self._doc.project.main_menu()
        if main is not None:
            self.open_menu(main.id)

    def _follow_current_menu(self, *_args: object) -> None:
        """The menu shown: its thumbnail chosen, its number in the status bar, and the canvas
        — or, without a menu to show, the way to make one. The pop-up menu of a title has no
        thumbnail and no number: the status bar says whose it is.
        """
        if not self._alive() or self._doc is None or not isValid(self._canvas):
            return
        scene = self.current_scene()
        self._canvas.setCurrentWidget(self._tabs if scene is not None else self._empty_canvas)
        menu_id = scene.menu_id if scene is not None else None
        self._navigation.set_current_menu(menu_id)
        menus = [menu.id for menu in self._doc.project.menus]
        text = ""
        if (owner := self._popup_shown()) is not None:
            text = popup_name(owner)
        elif menu_id is not None and menu_id in menus:
            text = tr("Menu {number} sur {count}").format(
                number=menus.index(menu_id) + 1, count=len(menus)
            )
        label = self._menu_label
        label.setText(text)
        label.setMinimumWidth(min(label.sizeHint().width(), _NARROWEST_MENU_LABEL))
        # "Menu 1 sur 1" says nothing: the number is shown where there is another menu to tell
        # it apart from, the pop-up menus of the titles included.
        self._menu_told = bool(text) and (
            len(menus) > 1 or any(title.popup is not None for title in self._doc.project.titles)
        )
        self._fit_menu_label()

    def _fit_menu_label(self, *_args: object) -> None:
        """Shows the label of the menu where it says something, unless a message of the status
        bar takes its place.
        """
        if self._alive():
            self._menu_label.setVisible(self._menu_told and not self.statusBar().currentMessage())

    def _focus_canvas(self) -> None:
        """The keyboard goes back to the menu from a button of a command, where only the
        keyboard puts it: the menu is ringed, to show where it went, unless the command was
        clicked.
        """
        if (view := self.current_view()) is not None:
            view.setFocus(
                Qt.FocusReason.MouseFocusReason
                if self._mouse_last
                else Qt.FocusReason.TabFocusReason
            )

    # ------------------------------------------------------------ synchronization
    def _sync_panels(self) -> None:
        if not self._alive():
            return
        scene = self.current_scene()
        self._layers.follow(scene if self._doc is not None else None)
        if scene is None or self._doc is None:
            self._props.set_context(self._doc, None, [])
            self._selection_label.setText("")
            self._fit_position_line()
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
        self._fit_position_line()

    def _fit_position_line(self) -> None:
        """The line between the selection and the place of the pointer: only between the two."""
        self._position_line.setVisible(
            bool(self._selection_label.text()) and bool(self._cursor_label.text())
        )

    def _on_scene_selection_changed(self) -> None:
        scene = self.sender()
        if self._alive() and isinstance(scene, MenuScene) and scene is self.current_scene():
            self._sync_panels()
            self._update_actions()
            # not while a pop-up menu is made again as a name is typed: the field keeps the focus
            if scene.selected_ids() and not self.document.replacing_elements:
                self._show_the_selection()

    def _show_the_selection(self) -> None:
        """Turns the inspector from the title panel to the selection. An Undo or a Redo that does
        so hides the panel under the keys: they stay in the inspector, those still coming no
        shortcut of the window (:func:`~.pending_entry.hold_keys`).
        """
        focused = self.focusWidget()
        in_title = focused is not None and (
            focused is self._title_panel or self._title_panel.isAncestorOf(focused)
        )
        self._format_pane.show_selection()
        if in_title and self.document.undo_stack.busy and not self._title_panel.isVisible():
            self._props.setFocus()
            hold_keys(self._props)

    def _on_edit_requested(self, _element_id: str) -> None:
        if self._alive():
            self._show_format_pane(PROPERTIES)
            self._props.focus_primary_field()

    def _on_clipboard_changed(self) -> None:
        if self._alive():
            self._update_actions()  # "Paste" follows what the clipboard holds

    def _on_zoom_changed(self, zoom: float) -> None:
        view = self.sender()
        if self._alive() and isinstance(view, MenuView) and view is self.current_view():
            self._show_zoom(zoom)

    def _show_zoom(self, zoom: float | None) -> None:
        """The zoom of the menu shown, in the status bar (``None``: no menu is shown)."""
        self._zoom_label.setText(zoom_text(zoom) if zoom is not None else "")
        self._zoom_controls.set_zoom(zoom)

    def _zoom_to(self, zoom: float) -> None:
        if (view := self.current_view()) is not None:
            view.set_zoom(zoom)

    def _on_cursor_moved(self, x: int, y: int) -> None:
        if self._alive():
            self._cursor_label.setText(f"{x}, {y}")
            self._fit_position_line()

    def _update_window_title(self, *_args: object) -> None:
        if not self._alive():
            return
        name = self._doc.display_name() if self._doc is not None else "BDStyler"
        self.setWindowTitle(tr("{name}[*] — BDStyler").format(name=name))
        self.setWindowModified(bool(self._doc is not None and self._doc.is_modified))
        self._update_header()

    def _update_header(self) -> None:
        if self._alive() and self._doc is not None:
            self._header.set_document(
                self._doc.display_name(), saved_state(self._doc), modified=self._doc.is_modified
            )
            if self._backstage_open():  # a save made from the File view: its page says so
                self.file_view.set_info(self._doc)

    def _update_undo_actions(self, *_args: object) -> None:
        if self._doc is None or not self._alive():
            return
        stack = self._doc.undo_stack
        shown = not self._backstage_open()
        self.act_undo.setEnabled(shown and stack.canUndo())
        self.act_redo.setEnabled(shown and stack.canRedo())
        self.act_undo.setText(_undo_label(stack.undoText()))
        self.act_redo.setText(_redo_label(stack.redoText()))

    def _update_actions(self) -> None:
        if not self._alive():
            return
        scene = self.current_scene()
        editing = scene is not None and not self._view_settings.simulation
        selected = scene.selected_ids() if scene is not None and editing else []
        has_selection = bool(selected)
        self._layers.setEnabled(editing)  # a simulation plays the menu: nothing to arrange
        self._navigation.background_row.setEnabled(editing)
        for action in (
            self.act_add_text,
            self.act_add_image,
            self.act_add_shape,
            *self.shape_actions.values(),
            self.act_add_button,
            self.act_auto_nav,
            self.act_select_all,
        ):
            action.setEnabled(editing)
        # A pop-up menu has the movie behind it, and the name of its title.
        popup = self._popup_shown() is not None
        for action in (self.act_bg_color, self.act_bg_image):
            action.setEnabled(editing and not popup)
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
        self._update_arrange_actions(editing, selected)
        self._update_guide_actions(editing)
        self.act_paste.setEnabled(editing and clipboard.has_elements())
        # the colors of all the menus, whichever one is shown
        has_menus = self._doc is not None and bool(self._doc.project.every_menu())
        self.act_palette.setEnabled(has_menus and not self._view_settings.simulation)
        self.act_delete_menu.setEnabled(scene is not None)
        # a pop-up menu has the name of its title, which has one at most; it has no place among the
        # menus of the disc and cannot be their main menu
        for action in (self.act_rename_menu, self.act_duplicate_menu, self.act_set_main):
            action.setEnabled(scene is not None and not popup)
        ids = [menu.id for menu in self._doc.project.menus] if self._doc is not None else []
        # nowhere earlier for the first menu, nowhere later for the last one
        place = ids.index(scene.menu_id) if scene is not None and scene.menu_id in ids else -1
        self.act_menu_up.setEnabled(place > 0)
        self.act_menu_down.setEnabled(0 <= place < len(ids) - 1)
        for action in (self.act_zoom_in, self.act_zoom_out, self.act_zoom_fit, self.act_zoom_100):
            action.setEnabled(scene is not None)
        if self._backstage_open():
            for action in self._editing_actions():
                action.setEnabled(False)
            self._layers.setEnabled(False)  # the File view hides the menu: nothing to arrange
            self._navigation.background_row.setEnabled(False)

    def _editing_actions(self) -> list[QAction]:
        """What changes the project or the canvas, which the File view hides."""
        return [
            self.act_add_text,
            self.act_add_image,
            self.act_add_shape,
            self.act_add_button,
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
            self.act_duplicate_menu,
            self.act_delete_menu,
            self.act_set_main,
            self.act_menu_up,
            self.act_menu_down,
            self.act_simulation,
        ]

    # ------------------------------------------------------------------ the title shown
    def _selected_title(self) -> Title | None:
        """The title that the title panel shows."""
        doc = self._doc
        return doc.project.get_title(self._title_panel.title_id) if doc is not None else None

    def _update_title_actions(self) -> None:
        self.act_remove_slots.setEnabled(bool(empty_slots(self.document.project)))
        self.act_name_videos.setEnabled(bool(self.document.project.titles))
        title = self._selected_title()
        for action in (self.act_title_video, self.act_title_rename, self.act_title_delete):
            action.setEnabled(title is not None)
        self.act_title_analyze.setEnabled(title is not None and title.source_path is not None)
        self.act_title_report.setEnabled(title is not None and not is_slot(title))
        self._update_chapter_menu_action(title.id if title is not None else None)
        self.act_title_start.setEnabled(title is not None)
        self.act_title_start.setChecked(
            title is not None and starts_disc(self.document.project, title.id)
        )
        has_popup = title is not None and title.popup is not None
        self.act_title_popup.setEnabled(title is not None)
        self.act_title_popup.setText(
            tr("Modifier le menu pop-up") if has_popup else tr("Créer le menu pop-up")
        )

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

    def _edit_selected_popup(self) -> None:
        if (title := self._selected_title()) is not None:
            self.edit_title_popup(title.id)

    # ===================================================================== window
    def edit_preferences(self) -> PreferencesDialog:
        """Opens the "Preferences" dialog (modal for this window)."""
        dialog = PreferencesDialog(self.settings_store, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.accepted.connect(self._follow_preferences)
        dialog.open()
        return dialog

    def _follow_preferences(self) -> None:
        """After the Preferences: the main color may have changed, and ffmpeg may be found now,
        so the pictures of the videos that failed are asked for again.
        """
        self._apply_theme()
        self._thumbnails.forget_failures()

    def _show_error_box(self, title: str, text: str) -> None:
        self._show_box(QMessageBox.Icon.Critical, title, text)

    def _show_information_box(self, title: str, text: str) -> None:
        self._show_box(QMessageBox.Icon.Information, title, text)

    def _show_box(self, kind: QMessageBox.Icon, title: str, text: str) -> None:
        box = QMessageBox(kind, title, text, parent=self._dialog_parent())
        box.setTextFormat(Qt.TextFormat.PlainText)  # names and paths shown as they are
        box.exec()
        box.deleteLater()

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
        if self._burning():
            event.ignore()
            if self._only_checking():
                self.show_information(
                    tr("Vérification en cours"),
                    tr("Arrêtez la vérification ou attendez sa fin avant de quitter BDStyler."),
                )
            else:
                self.show_information(
                    tr("Gravure en cours"),
                    tr("Arrêtez la gravure ou attendez sa fin avant de quitter BDStyler."),
                )
            return
        if not self._confirm_discard_changes():
            event.ignore()
            return
        self.save_window_settings()
        self.recovery.close()  # closed normally: nothing to recover at the next start
        self._thumbnails.dispose()
        super().closeEvent(event)

    def _layout_toggles(self) -> tuple[tuple[str, QAction], ...]:
        return (
            ("editor/navigation_pane", self.act_navigation_pane),
            ("editor/layers_pane", self.act_layers),
            ("editor/format_pane", self.act_format_pane),
        )

    def save_window_settings(self) -> None:
        """Keeps the size of the window, the widths of the panels and which are shown (see
        :meth:`_restore_geometry`); nothing for a window made without ``restore_state``.
        """
        if self._restore_state:
            settings = QSettings("BDStyler", "BDStyler")
            settings.setValue("window/geometry", self.saveGeometry())
            settings.setValue(_SPLITTER_KEY, self._splitter.saveState())
            settings.setValue(_DRAGGED_KEY, self._panels_dragged)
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
        self._panels_dragged = bool(settings.value(_DRAGGED_KEY, False, type=bool))
        for key, action in self._layout_toggles():
            if settings.contains(key):
                action.setChecked(bool(settings.value(key, False, type=bool)))

    def _fit_the_screen(self) -> None:
        """A window no larger than the screen, its frame included: a laptop that shows its Full HD
        screen at 150 % has 1280 × 752 pixels for it. It is for the first start, and for the start
        where restoreGeometry gave up on the geometry that was kept: it does when the width of the
        screen is under 0.8 or over 1.25 times that of the screen where it was kept.
        """
        screen = self.screen()
        if screen is not None:
            room = screen.availableGeometry().size() - _FRAME_ROOM
            self.resize(self.size().boundedTo(room))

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
        enter_typed_field(self)  # the dialog takes no cell editor with it
        self.recovery.save_now()  # hours of encoding ahead: the unsaved changes are put aside
        dialog = CompileDialog(
            self.document.project,
            base_dir=self._output_base(),
            writer=self.disc_writer(),
            iso_backend=self.iso_backend(),
            set_disc_field=self._set_disc_field,
            settings_store=self.settings_store,
            parent=self,
        )
        dialog.compiled.connect(self._on_compiled)
        dialog.diagnosis_requested.connect(self._diagnose_compiled)
        dialog.videos_requested.connect(self.add_titles)
        dialog.retry_requested.connect(self._compile_again)
        self.compile_dialog = dialog
        dialog.finished.connect(self._refresh_gauge_lock)
        dialog.open()
        self._refresh_gauge_lock()
        return dialog

    def _compile_again(self, earlier: CompileDialog) -> None:
        """Back to the settings after a compilation that did not succeed."""
        self.compile_disc().take_over(earlier)

    def _set_disc_field(self, name: str, value: DiscChoice) -> None:
        """A choice of the disc or of the encoding (a value of a list, that of a box, or a text):
        into the project, undoable like any change. The video format also moves the frame rate and
        the menus, in the same step.
        """
        if name == "video_format":
            assert isinstance(value, VideoFormat)
            change = ops.set_video_format(self.document, value)
            if change is not None:
                self.statusBar().showMessage(ops.describe_format_change(change), 10000)
            return
        self.document.undo_stack.push(
            SetFieldCommand.for_project(self.document, f"disc.{name}", value, field_heading(name))
        )

    def _compiling(self) -> bool:
        dialog = self.compile_dialog
        return dialog is not None and isValid(dialog) and dialog.is_running()

    # ================================================================== size gauges
    def _register_size_gauge(self, gauge: SizeGauge) -> None:
        """The window feeds ``gauge`` and answers its choices of the disc and of the video."""
        self._size_gauges.append(gauge)
        gauge.choiceRequested.connect(self._on_gauge_choice)

    def _schedule_size_gauge(self, *_args: object) -> None:
        """The project changed: the gauges are computed again once the changes stop."""
        if self._alive():
            self._size_timer.start()

    def update_size_gauge(self) -> None:
        """Shows how full the disc may get and whether it can be made, for the project as it is
        now.
        """
        if not self._alive() or self._doc is None:
            return
        self._size_timer.stop()
        usage = pipeline.disc_usage(self._doc.project, writer=self.disc_writer())
        self._disc_usage = usage
        self._toolbar.gauge.set_format(picture_name(self._doc.project.disc))
        for gauge in self._size_gauges:
            if isValid(gauge):
                gauge.set_usage(usage)
        self._props.set_disc_check(usage.problem)
        self._hint_label.setText(editing_hint(self._doc.project))

    def show_disc_check(self) -> None:
        """Everything that keeps the disc from being made, or that will not be as intended."""
        try:
            plan = compile_project(self.document.project)
        except PlanError as error:
            lines = [f"✗ {issue.message}" for issue in error.issues]
        else:
            lines = [tr("Le disque peut être compilé.")]
            lines += [f"⚠ {issue.message}" for issue in plan.warnings]
        self.show_information(tr("Vérification Blu-ray"), "\n\n".join(lines))

    def _compile_dialog_open(self) -> bool:
        """The Compile dialog is shown, to choose or to compile (it cannot be closed while
        compiling): the project is not changed behind its back.
        """
        dialog = self.compile_dialog
        return dialog is not None and isValid(dialog) and dialog.isVisible()

    def _gauge_lock_reason(self) -> str:
        """Why the gauges cannot choose now; empty when they can."""
        if self._compile_dialog_open():
            return tr(
                "Le disque et la vidéo ne se changent pas pendant que la fenêtre de "
                "compilation est ouverte."
            )
        return ""

    def _refresh_gauge_lock(self, *_args: object) -> None:
        reason = self._gauge_lock_reason()
        for gauge in self._size_gauges:
            if isValid(gauge):
                gauge.set_locked(reason)

    def _on_gauge_choice(self, field: str, value: DiscValue) -> None:
        """The disc or the quality chosen in a gauge: one undoable step, shown at once."""
        if (
            not self._alive()
            or self._gauge_lock_reason()
            or getattr(self.document.project.disc, field) == value
        ):
            return
        self._set_disc_field(field, value)
        self.update_size_gauge()

    def _on_compiled(self, report: pipeline.CompileReport) -> None:
        if self._alive():
            self.statusBar().showMessage(report.message, 15000)

    def diagnose_disc(self, path: Path | None = None, *, compare: bool = False) -> DiagnosisDialog:
        """Opens the "Diagnose a disc" dialog, modal for this window.

        ``path``: a disc folder or an ISO image to put in it; ``compare``: compare the folder
        with what the project asks of its disc.
        """
        previous = self.diagnosis_dialog
        if previous is not None and isValid(previous):
            previous.deleteLater()  # dialog of a previous diagnosis, already closed
        dialog = DiagnosisDialog(
            self.document.project,
            base_dir=self._output_base(),
            path=path,
            compare=compare,
            parent=self,
        )
        self.diagnosis_dialog = dialog
        dialog.open()
        return dialog

    def burn_image(self, path: Path | None = None) -> bool:
        """Opens the burn dialog on an ISO image; ``path``: the image, which is asked for when
        it is not given. Where BDStyler burns nothing itself, the image is handed to the
        burning tool of the system.

        ``False``: nothing was opened (no image chosen, no tool, or the user declined).
        """
        image = path if path is not None else self.choose_image()
        if image is None:
            return False
        backend = self.burn_backend()
        if backend is None:
            tool = self.burner.burn(image)
            if tool is None:
                return False
            self.statusBar().showMessage(handed_over(tool), 15000)
            return True
        self._open_burn_dialog(image, backend)
        return True

    def burn_folder(self, path: Path | None = None) -> bool:
        """Opens the burn dialog on a disc folder, the one that holds ``BDMV``; ``path``: the
        folder, which is asked for when it is not given. BDStyler writes its ISO image itself,
        burns it, and erases it. Where BDStyler burns nothing itself, a folder cannot be handed
        to the burning tool of the system, which takes an image only: the reason is said.

        ``False``: nothing was opened (no folder chosen, or no burner that BDStyler drives).
        """
        folder = path if path is not None else self.choose_folder()
        if folder is None:
            return False
        backend = self.burn_backend()
        if backend is None:
            self.burner.refuse_folder()
            return False
        self._open_burn_dialog(folder, backend)
        return True

    def _open_burn_dialog(self, source: Path, backend: Backend) -> None:
        previous = self.burn_dialog
        if previous is not None and isValid(previous):
            previous.deleteLater()  # dialog of a previous burn, already closed
        dialog = BurnDialog(source, backend=backend, settings=self.settings_store, parent=self)
        dialog.system_burner = self.burner
        dialog.burned.connect(self._on_burned)
        self.burn_dialog = dialog
        dialog.open()

    def _burning(self) -> bool:
        """A burn, or the check of a disc, is in progress, from here or from the "Compile disc"
        dialog: the drive is busy."""
        dialog = self.burn_dialog
        if dialog is not None and isValid(dialog) and dialog.is_running():
            return True
        compiling = self.compile_dialog
        return compiling is not None and isValid(compiling) and compiling.is_burning()

    def _only_checking(self) -> bool:
        """What the drive is busy with is the check of a disc: no burn is in progress."""
        dialogs = [self.burn_dialog]
        compiling = self.compile_dialog
        if compiling is not None and isValid(compiling):
            dialogs.append(compiling.burn_dialog)
        running = [d for d in dialogs if d is not None and isValid(d) and d.is_running()]
        return bool(running) and all(d.is_checking() for d in running)

    def _on_burned(self, report: BurnReport) -> None:
        if self._alive():
            self.statusBar().showMessage(report.summary(), 15000)

    def _choose_image_box(self) -> Path | None:
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            tr("Image ISO à graver"),
            dialog_start(VIDEOS, self._output_base()),
            tr("Images ISO (*.iso);;Tous les fichiers (*)"),
        )
        return Path(chosen) if chosen else None

    def _choose_folder_box(self) -> Path | None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            tr("Dossier du disque à graver (celui qui contient BDMV)"),
            dialog_start(VIDEOS, self._output_base()),
        )
        return Path(chosen) if chosen else None

    def _output_base(self) -> Path:
        """Where the discs are: the folder chosen for them, else next to the project."""
        return default_output_base(self.document.path, self.settings_store.settings.output_dir)

    def _diagnose_compiled(self, disc_dir: Path) -> None:
        """The disc just compiled, compared with the project that gave it: at once."""
        if self._alive():
            dialog = self.diagnose_disc(disc_dir, compare=True)
            QTimer.singleShot(0, dialog.start)  # once the dialog is shown

    # ===================================================================== editing
    def _undo(self) -> None:
        self.document.undo_stack.undo()

    def _redo(self) -> None:
        self.document.undo_stack.redo()

    def add_element(
        self,
        kind: ElementKind,
        image_path: Path | None = None,
        *,
        at: QPointF | None = None,
        shape: ShapeKind = ShapeKind.RECTANGLE,
    ) -> str | None:
        """Adds an element at the center of the visible area (or at ``at``) and selects it;
        ``shape``: that of a shape.
        """
        enter_typed_field(self)  # first: the form of the element is replaced by the new one's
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
            kind,
            menu,
            (center.x(), center.y()),
            image_path=image_path,
            image_size=image_size,
            shape=shape,
        )
        element_id = ops.add_element(self.document, menu.id, element)
        scene.select_ids([element_id])
        view.setFocus()
        return element_id

    def add_image(self) -> None:
        chosen = self._choose_picture_box(tr("Ajouter une image"))
        if chosen is not None:
            self.add_element(ElementKind.IMAGE, chosen)

    def _choose_picture_box(self, caption: str) -> Path | None:
        start = dialog_start(PICTURES, last_folder(PICTURES), self._project_folder())
        chosen, _ = QFileDialog.getOpenFileName(self, caption, start, tr(IMAGE_FILTER))
        if not chosen:
            return None
        remember_folder(PICTURES, chosen)
        return Path(chosen)

    def _on_files_dropped(self, paths: list[Path], position: QPointF) -> None:
        if self._view_settings.simulation:
            return  # the menu is being played: nothing is added to it, as with the commands
        for index, path in enumerate(paths):
            self.add_element(ElementKind.IMAGE, path, at=position + QPointF(30, 30) * index)

    def delete_selection(self) -> None:
        scene = self.current_scene()
        if scene is not None and not self._on_label(scene):
            ops.delete_elements(self.document, scene.menu_id, scene.selected_ids())

    def _on_label(self, scene: MenuScene) -> bool:
        """Whether the label of a button apart from its picture is selected on ``scene``, which
        neither Delete nor Cut takes: says so then.
        """
        if scene.label_selected() is None:
            return False
        self.statusBar().showMessage(
            tr("Le texte d'un bouton ne se supprime pas seul : Échap revient au bouton."), 5000
        )
        return True

    def duplicate_selection(self) -> None:
        scene = self.current_scene()
        # read first: a track's language typed makes the pop-up menu again, which deselects the
        # buttons that it changes
        ids = scene.selected_ids() if scene is not None else []
        enter_typed_field(self)  # first, as its own step: the copy takes it too
        scene = self.current_scene()
        if scene is not None and ids:
            scene.select_ids(ops.duplicate_elements(self.document, scene.menu_id, ids))

    def _copy_selected(self) -> int:
        scene = self.current_scene()
        menu = scene.menu() if scene is not None else None
        if scene is None or menu is None:
            return 0
        selected = set(scene.selected_ids())
        elements = [element for element in menu.elements if element.id in selected]
        if elements:
            clipboard.copy_elements(elements, showing_names(self.document.project, elements))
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
        if scene is not None and not self._on_label(scene) and self._copy_selected():
            ops.cut_elements(self.document, scene.menu_id, scene.selected_ids())

    def paste(self) -> list[str]:
        """Pastes the elements of the clipboard into the current menu and selects them."""
        scene, view = self.current_scene(), self.current_view()
        if scene is None or view is None or self._view_settings.simulation:
            return []
        pasted = ops.paste_elements(
            self.document,
            scene.menu_id,
            clipboard.clipboard_elements(),
            clipboard.clipboard_named(),
        )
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
        the elements clears the selection. No menu in simulation mode. A right click while a
        button is held gives up the gesture going on (a drag, a resize, a rubber band, a guide in
        hand, the panning) before the menu opens: the menu takes the release of that button. The
        element under the pointer is picked first, where it is drawn, so that a click on the
        element being dragged keeps it selected; but a rubber band is given up first, as it moves
        nothing and, while it is drawn, no locked element is found under the pointer.
        """
        if self._view_settings.simulation:
            return None
        if view.menu_scene.banding():
            view.cancel_gesture()
        item = _element_item_at(view, pos)
        # a click on a handle around several elements, or during their resize, keeps them
        keep = view.menu_scene.group_resizing() or isinstance(view.itemAt(pos), GroupHandle)
        view.cancel_gesture()
        scene = view.menu_scene
        scene.select_label(None)  # the commands are those of the button
        if not keep:  # whatever lies under the handle
            if item is None:
                scene.clearSelection()
            elif not item.isSelected():
                scene.select_ids([item.element_id])
        return self._element_menu(view)

    def layers_context_menu(self) -> QMenu | None:
        """Menu of a right click on the layers: the commands of the canvas, on the layers that
        are selected (the panel has selected the row clicked). None in simulation mode. As the
        menu of the canvas does, it gives up the gesture that the canvas still holds: when its
        release went to another window no button is down, and the right click is the list's.
        """
        if self._view_settings.simulation:
            return None
        view = self.current_view()
        if view is not None:
            view.cancel_gesture()
            view.menu_scene.select_label(None)
        return self._element_menu(self._navigation.layers_panel)

    def _on_layers_menu_requested(self, where: QPoint) -> None:
        menu = self.layers_context_menu() if self._alive() else None
        if menu is not None:
            menu.exec(where)
            menu.deleteLater()

    def _element_menu(self, parent: QWidget) -> QMenu:
        """The commands on the selected elements, as the canvas and the layers offer them."""
        menu = QMenu(parent)
        menu.addActions(
            [self.act_cut, self.act_copy, self.act_paste, self.act_duplicate, self.act_delete]
        )
        menu.addSeparator()
        menu.addAction(self.act_select_all)
        # its action, not the menu: PySide takes a menu added by addMenu() for a child of this
        # one, and deleting this one then voids the Python object of that action everywhere
        menu.addAction(self._align_menu.menuAction())
        menu.addSeparator()
        menu.addActions([self.act_group, self.act_ungroup])
        menu.addSeparator()
        menu.addActions([self.act_front, self.act_forward, self.act_backward, self.act_back])
        menu.addSeparator()
        menu.addActions(self.flag_entries())
        return menu

    def _on_context_menu_requested(self, pos: QPoint) -> None:
        view = self.sender()
        if not self._alive() or not isinstance(view, MenuView) or view is not self.current_view():
            return
        menu = self.context_menu(view, pos)
        if menu is not None:
            menu.exec(view.viewport().mapToGlobal(pos))
            menu.deleteLater()

    def reorder(self, mode: ReorderMode) -> None:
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
        if menu is None or self._popup_shown() is not None:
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
        if self._popup_shown() is not None:
            return
        chosen = self._choose_picture_box(tr("Image de fond"))
        if chosen is not None:
            self.set_background(image_path=chosen)

    def _on_palette_requested(self) -> None:
        """The Style tab asks for the palette: the command, which does nothing when disabled."""
        self.act_palette.trigger()

    def _show_background(self) -> None:
        """The row of the background, under the layers: its settings in the inspector, those of
        the menu, which shows them without a selection.
        """
        scene = self.current_scene()
        if scene is None or self._view_settings.simulation:
            return
        scene.clearSelection()
        self._show_format_pane(PROPERTIES)
        self._props.show_background()

    def edit_palette(self) -> PaletteDialog:
        """Opens the "Color palette" dialog (modal for this window); once accepted, the colors
        change in one undo step.
        """
        project = self.document.project
        scene = self.current_scene()
        dialog = PaletteDialog(
            project,
            scene.menu_id if scene is not None else None,
            coloring=project.coloring or infer_coloring(project),
            parent=self,
        )
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.accepted.connect(self._apply_palette)
        dialog.open()
        return dialog

    def _apply_palette(self) -> None:
        dialog = self.sender()
        if isinstance(dialog, PaletteDialog) and dialog.is_changed():
            ops.recolor(self.document, dialog.changes(), dialog.coloring())

    def set_background(self, *, color: str | None = None, image_path: Path | None = None) -> None:
        """Changes the background of the current menu (a single undo step); a pop-up menu, which
        has the movie behind it, is left as it is."""
        scene = self.current_scene()
        if scene is None or self._popup_shown() is not None:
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
        enter_typed_field(self)  # first: the name of a layer goes with the menu shown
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

    def duplicate_menu(self, menu_id: str | None = None) -> None:
        enter_typed_field(self)  # first, as its own step: the copy takes it too
        target = self._menu_id_or_current(menu_id)
        if target is not None and self.document.project.get_menu(target) is not None:
            ops.duplicate_menu(self.document, target)  # the menuAdded signal opens the copy

    def move_menu_by(self, menu_id: str | None, delta: int) -> None:
        """Takes the menu (the one shown by default) ``delta`` places later in the list of
        menus, earlier if it is negative.
        """
        target = self._menu_id_or_current(menu_id)
        ids = [menu.id for menu in self.document.project.menus]
        if target is not None and target in ids:
            self.move_menu_to(target, ids.index(target) + delta)

    def move_menu_to(self, menu_id: str, index: int) -> None:
        if self.document.project.get_menu(menu_id) is not None and ops.move_menu(
            self.document, menu_id, index
        ):
            # the list keeps its scroll after a change, but the card moved where the user asked
            self._navigation.show_menu_card(menu_id)

    def delete_menu(self, menu_id: str | None = None) -> None:
        """Removes a menu, or takes its pop-up menu away from a title, once confirmed."""
        target = self._menu_id_or_current(menu_id)
        project = self.document.project
        menu = project.find_menu(target) if target else None
        if menu is None:
            return
        owner = project.popup_owner(menu.id)
        if menu.elements:
            count = len(menu.elements)
            if owner is None:
                heading, name = tr("Supprimer le menu"), menu.name
                question = trn(
                    "Supprimer le menu « {name} » et son élément ?\nCette action est annulable.",
                    "Supprimer le menu « {name} » et ses {count} éléments ?\nCette action est "
                    "annulable.",
                    count,
                )
            else:
                heading, name = tr("Retirer le menu pop-up"), owner.name
                question = trn(
                    "Retirer le menu pop-up de « {name} » et son élément ?\nCette action est "
                    "annulable.",
                    "Retirer le menu pop-up de « {name} » et ses {count} éléments ?\nCette action "
                    "est annulable.",
                    count,
                )
            # a message box guesses rich text as a tooltip does
            question = literal_tooltip(question.format(name=name, count=count))
            answer = QMessageBox.question(
                self,
                heading,
                question,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,  # Enter keeps the menu
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        ops.delete_menu(self.document, menu.id)

    def edit_title_popup(self, title_id: str) -> None:
        """Opens the pop-up menu of the title in the editor, after making the standard one if the
        title has none."""
        enter_typed_field(self)  # first: the name of a layer goes with the menu shown
        title = self.document.project.get_title(title_id)
        if title is None:
            return
        if title.popup is None:
            self.make_title_popup(title_id)
            return
        self.open_menu(title.popup.id)
        self._format_pane.show_selection()

    def make_title_popup(self, title_id: str) -> None:
        """Gives the title the standard pop-up menu, in place of the one it has, and opens it."""
        enter_typed_field(self)  # first: the name of a layer goes with the menu shown
        title = self.document.project.get_title(title_id)
        if title is None:
            return
        again = title.popup is not None
        ops.add_popup(self.document, title_id)  # the menuAdded signal opens it
        self._format_pane.show_selection()
        message = (
            tr("Menu pop-up de « {name} » refait")
            if again
            else tr("Menu pop-up de « {name} » créé")
        )
        self.statusBar().showMessage(self._with_undo_advice(message.format(name=title.name)), 10000)

    def remove_title_popup(self, title_id: str) -> None:
        """Takes its pop-up menu away from the title, once confirmed."""
        title = self.document.project.get_title(title_id)
        if title is not None and title.popup is not None:
            self.delete_menu(title.popup.id)

    def set_main_menu(self, menu_id: str | None = None) -> None:
        """Makes a menu of the disc its main menu (never the pop-up menu of a title)."""
        target = self._menu_id_or_current(menu_id)
        project = self.document.project
        if project.get_menu(target) is not None and target != project.top_menu_id:
            self.document.undo_stack.push(
                SetFieldCommand.for_project(
                    self.document, "top_menu_id", target, tr("Menu principal")
                )
            )

    def set_disc_start(self, title_id: str, on: bool) -> None:
        """The disc starts by playing the title (``on``), or on its main menu again."""
        ops.set_disc_start(self.document, title_id, on)

    def add_titles(self) -> None:
        start = dialog_start(VIDEOS, last_folder(VIDEOS), self._project_folder())
        chosen, _ = QFileDialog.getOpenFileNames(
            self, tr("Ajouter des vidéos"), start, tr(VIDEO_FILTER)
        )
        if chosen:
            remember_folder(VIDEOS, chosen[0])
        self.add_title_paths([Path(p) for p in chosen])

    def add_title_paths(self, paths: list[Path]) -> None:
        """Analyzes each video (ffprobe), then places it: in the free slots of the project first,
        in the order of the names ("Episode 2" before "Episode 10"), then as a new title. A
        failed analysis prevents nothing.
        """
        if not paths:
            return
        analyses = self._analyze_all(natural_order(paths))
        if analyses is None:
            return
        filled, _added = ops.add_videos(self.document, analyses)
        avchd = self.document.project.disc.disc_type.avchd
        summary = media_import.summarize(analyses, len(filled), avchd)
        self.statusBar().showMessage(summary, 10000)
        self._offer_preferences(analyses)

    def add_slot(self) -> None:
        """Adds a title without a video to the project, and shows it, to name it: the videos added
        afterwards fill it. Undoable.
        """
        enter_typed_field(self)  # first: the panel of the title is filled for the new one
        title_id = ops.add_slot(self.document)
        name = self.document.require_title(title_id).name
        message = tr("Emplacement « {name} » ajouté").format(name=name)
        self.statusBar().showMessage(self._with_undo_advice(message), 10000)
        self._navigation.select_title(title_id)
        self.show_title(title_id)

    def add_slideshow(self) -> None:
        """Asks for photos and adds a title that shows them in a slideshow, sorted by name, one
        chapter a photo (EXPERIMENTAL).
        """
        paths = natural_order(self.choose_photos(tr("Ajouter un diaporama")))
        if paths:
            title_id = ops.add_slideshow(self.document, paths[:MAX_SLIDES])
            self._show_new_slideshow(title_id, len(paths))

    def choose_title_photos(self, title_id: str) -> None:
        """Gives a title without a video a slideshow of photos (EXPERIMENTAL): it keeps its name,
        its end of playback and the buttons that lead to it.
        """
        title = self.document.project.get_title(title_id)
        if title is None or not is_slot(title):
            return
        heading = tr("Photos de « {name} »").format(name=title.name)
        paths = natural_order(self.choose_photos(heading))
        if paths:
            show = Slideshow(slides=[Slide(path=path) for path in paths[:MAX_SLIDES]])
            ops.set_slideshow(self.document, title_id, show, tr("Choisir des photos"))
            self._show_new_slideshow(title_id, len(paths))

    def _show_new_slideshow(self, title_id: str, chosen: int) -> None:
        """Shows the slideshow that a title was given, and says what was made of the ``chosen``
        photos.
        """
        title = self.document.require_title(title_id)
        assert title.slideshow is not None
        count = len(title.slideshow.slides)
        message = trn(
            "« {name} » : diaporama de {count} photo",
            "« {name} » : diaporama de {count} photos",
            count,
        ).format(name=title.name, count=count)
        if left := chosen - count:
            message += " — " + trn(
                "{count} photo de trop n'a pas été ajoutée",
                "{count} photos de trop n'ont pas été ajoutées",
                left,
            ).format(count=left)
        needed = chapters_needed(self.document.project, title_id)
        if needed > count:
            message += " — " + tr(
                "des boutons mènent au chapitre {needed}, le diaporama n'en a que {count}"
            ).format(needed=needed, count=count)
        self.statusBar().showMessage(self._with_undo_advice(message), 15000)
        self.show_title(title_id)

    def choose_title_video(self, title_id: str) -> None:
        """Chooses the video of a title: a free slot, or one whose video or slideshow is replaced
        (a slideshow once confirmed, as its photos go). The title keeps its name, its end of
        playback and the buttons that lead to it.
        """
        title = self.document.project.get_title(title_id)
        if title is None:
            return
        show = title.slideshow
        lost = show is not None and (show.slides or show.music is not None)
        if lost and not self.confirm_replace_slideshow(title):
            return
        path = self.choose_video(title.name)
        if path is None:
            return
        analyses = self._analyze_all([path])
        if analyses is None:
            return
        (analysis,) = analyses
        ops.assign_video(self.document, title_id, analysis)
        title = self.document.require_title(title_id)
        disc = self.document.project.disc
        symbol, status = media_import.title_status(
            title, disc.frame_rate, disc.video_format, disc.disc_type.avchd
        )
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
        self._offer_preferences(analyses)

    def _choose_names_file_box(self, previous: Path | None) -> Path | None:
        start = dialog_start(
            DOCUMENTS,
            last_folder(DOCUMENTS),
            self._project_folder(),
            current=str(previous) if previous is not None else "",
        )
        chosen, _ = QFileDialog.getOpenFileName(
            self, tr("Choisir la liste des noms"), start, tr(NAMES_FILTER)
        )
        if not chosen:
            return None
        remember_folder(DOCUMENTS, chosen)
        return Path(chosen)

    def _choose_photos_box(self, heading: str) -> list[Path]:
        return choose_photo_files(self, heading, self._project_folder())

    def _confirm_replace_slideshow_box(self, title: Title) -> bool:
        assert title.slideshow is not None
        count = len(title.slideshow.slides)
        question = trn(
            "« {name} » est un diaporama de {count} photo. Le remplacer par une vidéo retire la "
            "photo, sa durée, la transition et la musique ; « Annuler » les fait revenir.\n\n"
            "Choisir une vidéo ?",
            "« {name} » est un diaporama de {count} photos. Le remplacer par une vidéo retire les "
            "photos, leurs durées, la transition et la musique ; « Annuler » les fait revenir."
            "\n\nChoisir une vidéo ?",
            count,
        ).format(name=title.name, count=count)
        answer = QMessageBox.question(
            self,
            tr("Remplacer le diaporama"),
            literal_tooltip(question),  # a message box guesses rich text as a tooltip does
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,  # Enter keeps the photos
        )
        return bool(answer == QMessageBox.StandardButton.Yes)

    def _choose_video_box(self, name: str) -> Path | None:
        start = dialog_start(VIDEOS, last_folder(VIDEOS), self._project_folder())
        chosen, _ = QFileDialog.getOpenFileName(
            self, tr("Vidéo de « {name} »").format(name=name), start, tr(VIDEO_FILTER)
        )
        if not chosen:
            return None
        remember_folder(VIDEOS, chosen)
        return Path(chosen)

    def name_videos_from_list(self) -> None:
        """Gives the videos the names of a list, one per line in their order (undoable); the
        texts that show their names follow (:mod:`bdstyler.core.title_names`). The list is found
        again on the New page.
        """
        settings = self.settings_store.settings
        chosen = self.choose_names_file(settings.names_file)
        if chosen is None:
            return
        try:
            names = read_names(chosen)
        except NamesError as exc:
            self.report_error(tr("Liste de noms non utilisée"), str(exc))
            return
        self.keep_names_file(chosen, settings.use_names_file)
        count = ops.name_videos(self.document, names)
        spare = names_beyond(self.document.project, names)
        self.statusBar().showMessage(named_message(count, chosen, spare), 8000)

    def keep_names_file(self, path: Path | None, use: bool) -> None:
        """Keeps the list of names in the preferences and shows it on the New page."""
        self._settings_saved(self.settings_store.set_names_file(path, use))
        settings = self.settings_store.settings
        self.file_view.set_names_list(settings.names_file, settings.use_names_file)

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
        if removal.led_count:
            message = tr("{slots}, avec {buttons} qui y menaient").format(
                slots=message,
                buttons=trn("{count} bouton", "{count} boutons", removal.led_count).format(
                    count=removal.led_count
                ),
            )
        if removal.menus:
            menus = trn(
                "{count} menu resté sans vidéo",
                "{count} menus restés sans vidéo",
                len(removal.menus),
            ).format(count=len(removal.menus))
            message = tr("{message}, ainsi que {menus}").format(message=message, menus=menus)
        self.statusBar().showMessage(self._with_undo_advice(message), 10000)

    def _with_undo_advice(self, message: str) -> str:
        """``message``, followed by how to undo what it says was done."""
        keys = self.act_undo.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        return tr("{message} ({keys} pour revenir en arrière).").format(message=message, keys=keys)

    def _offer_preferences(self, analyses: list[media_import.Analysis]) -> None:
        """Without ffprobe nothing is known of the videos, which the status bar says only for a
        while: a box says it once, with the way to the folder of ffmpeg.
        """
        missing = next((each for each in analyses if each.tool_missing), None)
        if missing is not None and self.ask_open_preferences(missing.error or ""):
            self.edit_preferences()

    def _ask_open_preferences_box(self, text: str) -> bool:
        box = QMessageBox(
            QMessageBox.Icon.Warning, tr("Analyse impossible"), text, parent=self._dialog_parent()
        )
        box.setTextFormat(Qt.TextFormat.PlainText)  # a path shown as it is
        preferences = box.addButton(tr("&Préférences…"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr("Fermer"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(preferences)
        box.exec()
        chosen = box.clickedButton() is preferences
        box.deleteLater()
        return chosen

    def _analyze_all(self, paths: list[Path]) -> list[media_import.Analysis] | None:
        """Analyzes ``paths`` with ffprobe, outside the interface thread; None if the user
        stopped it (nothing changes then).
        """
        try:
            return run_task(
                self,
                tr("Analyse des vidéos…"),
                lambda context: media_import.analyze_all(paths, context),
            )
        except OperationCancelled:
            self.statusBar().showMessage(tr("Analyse annulée : rien n'a changé."), 6000)
            return None

    def reanalyze_title(self, title_id: str) -> None:
        title = self.document.project.get_title(title_id)
        if title is None or title.source_path is None:
            return
        analyses = self._analyze_all([title.source_path])
        if analyses is None:
            return
        (analysis,) = analyses
        if analysis.tool_missing:
            self._offer_preferences(analyses)
            return
        if analysis.info is None:
            self.report_error(tr("Analyse impossible"), analysis.error or tr("Erreur inconnue"))
            return
        ops.apply_analysis(self.document, title_id, analysis.info)
        disc = self.document.project.disc
        symbol, status = media_import.title_status(
            self.document.require_title(title_id),
            disc.frame_rate,
            disc.video_format,
            disc.disc_type.avchd,
        )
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
        self._show_format_pane(TITLE)
        self._update_title_actions()

    def show_title_report(self, title_id: str) -> None:
        title = self.document.project.get_title(title_id)
        if title is not None:
            disc = self.document.project.disc
            avchd = disc.disc_type.avchd
            symbol, status = media_import.title_status(
                title, disc.frame_rate, disc.video_format, avchd
            )
            report = media_import.describe_title(
                title, disc.frame_rate, disc.video_format, disc.normalize_loudness, avchd
            )
            lines = [f"{symbol} {status}", "", *report]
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
        if accepted and name.strip() and name.strip() != title.name:
            self.document.undo_stack.push(
                SetFieldCommand.for_title(
                    self.document, title.id, "name", name.strip(), tr("Renommer le titre")
                )
            )

    def _delete_requested(self, kind: str, identifier: str) -> None:
        if kind == "menu":
            self.delete_menu(identifier)
            return
        title = self.document.project.get_title(identifier)
        ops.delete_title(self.document, identifier)
        if title is not None:
            message = tr("Titre « {name} » supprimé").format(name=title.name)
            self.statusBar().showMessage(self._with_undo_advice(message), 10000)

    # =================================================================== view
    def _show_format_pane(self, page: str) -> None:
        self.act_format_pane.setChecked(True)
        self._format_pane.show_page(page)

    def _set_navigation_visible(self, visible: bool) -> None:
        self._navigation.setVisible(visible)

    def _set_layers_visible(self, visible: bool) -> None:
        self._navigation.layers_section.setVisible(visible)

    def _set_format_visible(self, visible: bool) -> None:
        self._format_pane.setVisible(visible)

    def _apply_view_settings(self, scene: MenuScene) -> None:
        s = self._view_settings
        scene.resize_options = self._resize_options
        scene.set_snap(s.snap)
        scene.set_show_grid(s.grid)
        scene.set_grid_size(s.grid_step)
        scene.set_show_safe_area(s.safe_area)
        scene.set_show_navigation(s.navigation)
        scene.set_show_badges(s.badges)
        scene.set_preview_state(s.preview)
        scene.set_simulation(s.simulation)
        if (view := self._views.get(scene.menu_id)) is not None:
            view.set_rulers_visible(s.rulers)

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
        self._player, self._player_problem, self._player_made_at = None, "", None
        self._sync_panels()
        self._update_actions()
        if enabled:
            view = self.current_view()
            if view is not None:
                view.setFocus()
            if self._simulated_player() is not None:  # otherwise the reason is shown
                self.statusBar().showMessage(self._simulation_keys())
        else:
            self.statusBar().clearMessage()
        self.act_edit_view.setChecked(not self._view_settings.simulation)

    def _show_editing(self) -> None:
        self.act_simulation.setChecked(False)
        self.act_edit_view.setChecked(True)  # the click had unchecked it

    def _simulation_keys(self) -> str:
        """The keys of the remote, which the status bar says when the simulation starts."""
        keys = tr(
            "F5 : édition · flèches, Entrée · Début : Top Menu · Pg préc./suiv. : chapitres · "
            "Fin : fin du titre"
        )
        # those of the disc that is played: a menu without a button to show is not on it
        titles = self._player.plan.titles if self._player is not None else ()
        if any(title.popup is not None for title in titles):
            keys = f"{keys} · {popup_key()}"
        menus = self._player.plan.menus if self._player is not None else ()
        if any(menu.end is not None for menu in menus):
            keys = f"{keys} · " + tr("Fin, dans un menu : la fin de sa durée")
        return keys

    def _simulated_player(self) -> Player | None:
        """The player of the simulation, made again if the project has changed since: it then
        plays the disc as it is now, from the menu of the tab (a pop-up menu: from the start of
        its movie, the menu open). ``None`` outside the simulation, or when the disc cannot be
        made (``_player_problem`` says why).
        """
        if not self._view_settings.simulation or self._doc is None:
            return None
        if self._player_made_at != self._disc_changes:
            self._player_made_at = self._disc_changes
            for each in self._scenes.values():
                each.set_playback(None)
            try:
                plan = compile_project(self._doc.project, slots=True)
            except PlanError as error:
                problem = error.issues[0].message if error.issues else str(error)
                self._player, self._player_problem = None, problem
                self.statusBar().showMessage(self._menus_only())
                return None
            self._player, self._player_problem = Player(plan), ""
            scene = self.current_scene()
            menus = {menu.source_id for menu in plan.menus}
            if scene is not None and (scene.menu_id in menus or scene.is_popup()):
                self._show_playback(self._show_in_player(self._player, scene.menu_id))
        return self._player

    def _show_in_player(self, player: Player, menu_id: str) -> Playback:
        """The simulated player goes to a menu of the disc, or to a movie with its pop-up menu
        open."""
        owner = self.document.project.popup_owner(menu_id)
        return player.show_popup(owner.id) if owner is not None else player.show_menu(menu_id)

    def _menus_only(self) -> str:
        return tr(
            "Simulation des menus seulement, le disque ne peut pas encore être fait : {problem}"
        ).format(problem=self._player_problem)

    def _follow_tab_in_simulation(self) -> None:
        """The menu of the tab shown is what the simulated player shows."""
        scene = self.current_scene() if self._alive() else None
        if scene is None:
            return
        player = self._simulated_player()
        if player is not None and not _shows_menu(player.state, scene.menu_id):
            self._show_playback(self._show_in_player(player, scene.menu_id))

    def _show_playback(self, state: Playback) -> None:
        """Shows what the simulated player shows: a menu in its tab, from its default button if
        the key entered it; a pop-up menu in its own, the movie behind it; a movie, or the stop,
        over the menu of the tab. The status bar says what the key did, and what the plan warns
        of about it.
        """
        shown = state.menu if state.screen is Screen.MENU else state.popup
        if shown is not None:
            for each in self._scenes.values():
                each.set_playback(None)
            view = self.open_menu(shown.source_id)
            if view is not None:
                view.menu_scene.set_playback(state)  # the movie behind it, if it is a pop-up menu
                if state.entered:
                    view.menu_scene.restart_simulation()
                view.setFocus()
        elif (scene := self.current_scene()) is not None:
            scene.set_playback(state)
        self.statusBar().showMessage(" — ⚠ ".join((state.message, *state.notes)))

    def _on_remote_pressed(self, key: str) -> None:
        """A key of the remote other than those of a menu (simulation)."""
        if not self._alive():
            return
        player = self._simulated_player()
        if player is None:
            if self._player_problem:
                self.statusBar().showMessage(self._menus_only())
            return
        before = player.state
        state = player.press(RemoteKey(key))
        if state is not before:
            self._show_playback(state)

    def _on_button_activated(self, button_id: str) -> None:
        scene = self.sender()
        if not self._alive() or not isinstance(scene, MenuScene):
            return
        player = self._simulated_player()
        if player is None:
            self._follow_menu_jump(scene, button_id)
            return
        if not _shows_menu(player.state, scene.menu_id):
            self._show_in_player(player, scene.menu_id)  # the menu that is seen
        self._show_playback(player.activate(button_id))

    def _follow_menu_jump(self, scene: MenuScene, button_id: str) -> None:
        """Without a player (the disc cannot be made yet): the actions of the button in words,
        and its first menu jump followed.
        """
        doc = self._doc
        menu = scene.menu()
        button = menu.get_button(button_id) if menu is not None else None
        if doc is None or button is None:
            return
        actions = describe_actions(doc.project, button.actions, self._popup_shown())
        self.statusBar().showMessage(
            tr("« {label} » → {actions}").format(label=button.label, actions=actions), 8000
        )
        for action in button.actions:  # follow the first menu jump, as the player would
            if action.kind is ActionKind.JUMP_MENU:
                target = doc.project.get_menu(action.menu_id) or doc.project.main_menu()
                if target is not None and target.id != scene.menu_id:
                    self.open_menu(target.id)
                    reopened = self._scenes.get(target.id)
                    if reopened is not None:
                        reopened.restart_simulation()  # from its default button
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
        if self._offer_drop(event):
            event.acceptProposedAction()

    def _offer_drop(self, event: QDragMoveEvent) -> bool:
        """Shows over the window what dropping the files held would do; False where the window
        takes none of them.
        """
        dropped = self._dropped_file(event)
        if dropped is None and not self._video_paths(event):
            return False
        # Images are for the canvas, which says where they go: over it, they stay its own.
        if self._holds_images(event) and self._over_canvas(event.position().toPoint()):
            self._drop_overlay.hide()
        elif not self._drop_overlay.isVisible():
            self._drop_overlay.offer(
                tr("Relâchez pour ouvrir le fichier")
                if dropped is not None
                else tr("Relâchez pour ajouter les vidéos")
            )
        return True

    def _over_canvas(self, position: QPoint) -> bool:
        """Whether ``position``, in the window, is on a menu that takes pictures."""
        view = self.current_view()
        if view is None or not view.isVisible() or view.menu_scene.simulation:
            return False
        viewport = view.viewport()
        return viewport.rect().contains(viewport.mapFrom(self, position))

    def dropEvent(self, event: QDropEvent) -> None:
        self._drop_overlay.hide()
        self.close_backstage()
        dropped = self._dropped_file(event)
        paths = self._video_paths(event)
        if dropped is not None:
            event.acceptProposedAction()
            # Opened once the drop is over: the program the file comes from waits for it, and
            # the question about unsaved changes must not be asked inside the drop.
            QTimer.singleShot(0, partial(self.open_file, dropped))
        elif paths:
            event.acceptProposedAction()
            # Analyzed once the drop is over, for the same reason.
            QTimer.singleShot(0, partial(self.add_title_paths, paths))

    @staticmethod
    def _dropped_paths(event: QDragEnterEvent | QDropEvent) -> list[Path]:
        mime = event.mimeData()
        if not mime.hasUrls():
            return []
        return [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]

    @classmethod
    def _holds_images(cls, event: QDragMoveEvent) -> bool:
        return any(p.suffix.lower() in IMAGE_EXTENSIONS for p in cls._dropped_paths(event))

    @classmethod
    def _video_paths(cls, event: QDragEnterEvent | QDropEvent) -> list[Path]:
        paths = cls._dropped_paths(event)
        return [p for p in paths if p.suffix.lower() in VIDEO_EXTENSIONS]

    @classmethod
    def _dropped_file(cls, event: QDragEnterEvent | QDropEvent) -> Path | None:
        """The project or template file among what is dropped (the first one): a project is
        opened, a template added to those of the user.
        """
        return next(
            (
                path
                for path in cls._dropped_paths(event)
                if is_project_file(path) or is_template_file(path)
            ),
            None,
        )

    # ======================================================================== help
    def about(self) -> None:
        QMessageBox.about(self, tr("À propos de BDStyler"), about_text())

    def show_documentation(self) -> None:
        """Help → Documentation: the guides on the web site, in the language of the interface."""
        self.open_url(links.documentation_url(current_language()))

    def report_problem(self) -> None:
        """Help → Report a problem: the page of the project where one is described."""
        self.open_url(links.ISSUES_URL)

    def show_releases(self) -> None:
        """Help → Latest version: the page of the newest release (nothing is read from here:
        the user compares it with the version of Help → About).
        """
        self.open_url(links.RELEASES_URL)

    def show_log_folder(self) -> None:
        """Help → Open the journal folder: the files to attach to a report."""
        if self.log_dir is None:
            self.show_information(tr("Journal"), tr("Aucun journal n'est tenu pour cette fenêtre."))
            return
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            self.report_error(tr("Journal"), f"{self.log_dir}\n\n{error}")
            return
        self.open_folder(self.log_dir)


def about_text() -> str:
    """Text of Help → About: version, what BDStyler does, and its license (rich text)."""
    description = tr(
        "<b>BDStyler {version}</b><br>Authoring Blu-ray libre inspiré de "
        "DVDStyler.<br><br>Menus interactifs, chapitres, pistes audio et "
        "sous-titres, compilation du dossier BDMV et de l'image ISO, gravure du "
        "disque. Disques lus par deux platines seulement à ce jour : aucune "
        "compatibilité n'est promise."
    ).format(version=__version__)
    licence = tr(
        "Logiciel libre : vous pouvez le redistribuer et le modifier selon les termes de la "
        "licence publique générale GNU (GPL), version 3 ou ultérieure. Il est fourni sans "
        "aucune garantie."
    )
    return f"{description}<br><br>{licence}"


def _tab_text(name: str) -> str:
    """The text of the tab of a menu named ``name``: a tab reads "&" as the mark of an access
    key, so "Films & bonus" would be shown as "Films _bonus"."""
    return name.replace("&", "&&")


def _undo_label(action: str) -> str:
    """Undo text: "&Undo Move" for the action to undo (command text), "&Undo" without one."""
    return tr("&Annuler {action}").format(action=action) if action else tr("&Annuler")


def _redo_label(action: str) -> str:
    """Redo text: "&Redo Move" for the action to redo, "&Redo" without one."""
    return tr("&Rétablir {action}").format(action=action) if action else tr("&Rétablir")


def _shows_menu(state: Playback, menu_id: str) -> bool:
    """The simulated player shows the menu ``menu_id``, with nothing over it: a menu of the disc,
    or the pop-up menu open over its movie."""
    menu = state.menu if state.screen is Screen.MENU else state.popup
    return menu is not None and menu.source_id == menu_id


def _element_item_at(view: MenuView, pos: QPoint) -> ElementItem | None:
    """The element under ``pos`` (viewport coordinates), its resize handles included."""
    item = view.itemAt(pos)
    while item is not None:
        if isinstance(item, ElementItem):
            return item
        item = item.parentItem()
    return None
