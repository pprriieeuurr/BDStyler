"""The one window of 2.0 around its editor: every command within reach of a control or of a right
click, the File view over the project, the panels around the menu, the title bar and the status
bar, the search of commands, the main color, the dialogs of burning and the layout kept.

The commands of each bar and of the menu bar of macOS are in ``test_actions.py``, the recent
projects and the panel on the left in ``test_main_window.py``, the bars of a narrow window in
``test_size_gauge_windows.py``.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable, Iterable, Iterator
from functools import partial
from pathlib import Path
from typing import Any

import PySide6
import pytest
import shiboken6
from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QMimeData,
    QPoint,
    QPointF,
    QRect,
    QSettings,
    Qt,
    QUrl,
)
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFont,
    QIcon,
    QImage,
    QKeySequence,
    QPalette,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QStyle,
    QStyleOptionComboBox,
    QStyleOptionViewItem,
    QToolButton,
    QWidget,
)

from bdstyler import i18n
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.core.media_import import audio_tracks_for, subtitle_tracks_for
from bdstyler.core.settings import ACCENT_COLORS, DEFAULT_ACCENT, SettingsStore, read_settings
from bdstyler.core.slots import is_slot
from bdstyler.core.templates import templates
from bdstyler.gui import layer_ops
from bdstyler.gui import main_window as main_window_module
from bdstyler.gui import operations as ops
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.design import icons, tokens
from bdstyler.gui.design import theme as design_theme
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layer_delegate import NAME
from bdstyler.gui.layer_rows import kind_name
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.shell import commands as commands_module
from bdstyler.gui.shell.commands import FIELD_MARGINS, CommandSearch
from bdstyler.gui.shell.drop_overlay import DropOverlay
from bdstyler.gui.shell.file_view import HOME, INFO, NEW, OPEN
from bdstyler.gui.shell.inspector import NAVIGATION, PROPERTIES, TITLE
from bdstyler.gui.shell.project_menu import fill_context_menu
from bdstyler.gui.shell.sidebar import _DETAIL
from bdstyler.gui.shell.status_bar import ViewButton, slider_position
from bdstyler.gui.shell.toolbar import Tool, ToolButton
from bdstyler.i18n import tr
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    Ac3BitRate,
    AudioMode,
    AudioStreamInfo,
    ElementKind,
    MediaInfo,
    Menu,
    Navigation,
    Project,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoStreamInfo,
)

LANGUAGES = ("fr", "en", "de", "es", "it")
#: From this PySide6, reading the chain of the focus is safe, and Tab reaches the status bar.
TAB_REACHES_BAR = PySide6.__version_info__ >= (6, 12, 1)
#: The commands of a click on a title or a menu of the panel on the left, and the buttons of the
#: panels: they have no control of the window that holds their action.
PANELS = {
    # the right click of a menu of the panel on the left
    "act_rename_menu",
    "act_duplicate_menu",
    "act_delete_menu",
    "act_set_main",
    "act_menu_up",
    "act_menu_down",
    # the right click of a title of the panel on the left (and the buttons of its settings)
    "act_title_video",
    "act_title_analyze",
    "act_title_report",
    "act_title_rename",
    "act_title_delete",
    "act_title_start",  # and the box of "Lecture", in the panel of the title
    "act_title_popup",  # and the button of "Menu pop-up", there too
    "act_title_chapter_menu",  # and the button under the chapters, in the panel of the title
    # the buttons of the slots, over the titles (add one, remove the empty ones), and that of the
    # list of names, there too
    "act_add_slot",
    "act_remove_slots",
    "act_name_videos",
    # the right click of the titles of the panel on the left (and the search)
    "act_add_slideshow",
    # the "Style", "Navigation" and "Properties" tabs of the panel on the right
    "act_palette",
    "act_auto_nav",
    "act_bg_color",
    "act_bg_image",
}
#: What is run otherwise still.
ELSEWHERE = {
    # the "New" and "Open" pages of the File view, and the buttons of the latter
    "act_new",
    "act_open",
    "act_import_dvdstyler",
    "act_clear_recent",
    # the field of the title bar
    "act_search",
    # the minus, plus and fit buttons of the status bar, which have icons of their own
    "act_zoom_in",
    "act_zoom_out",
    "act_zoom_fit",
    # the "Help" page of the File view writes what it says
    "act_about",
}


def make_window(project: Project, store: SettingsStore | None = None) -> MainWindow:
    """A window on ``project``, shown, which asks nothing and keeps nothing on the system."""
    window = MainWindow(ProjectDocument(project), restore_state=False, settings=store)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    return window


def card_area(menus: QListWidget, menu_id: str) -> QRect:
    """Where the card of the menu is, in the list of menus of the window."""
    for row in range(menus.count()):
        if menus.item(row).data(Qt.ItemDataRole.UserRole) == menu_id:
            return menus.visualItemRect(menus.item(row))
    raise AssertionError(f"no card for {menu_id}")


def in_view(menus: QListWidget, menu_id: str) -> bool:
    area = card_area(menus, menu_id)
    return area.top() >= 0 and area.bottom() <= menus.viewport().height()


def analysed(project: Project) -> Project:
    """``project`` with its two titles analysed (1 h 30 and 20 min)."""
    for title, seconds in zip(project.titles, (5400, 1200), strict=True):
        title.media = MediaInfo(
            path=title.source_path or Path("film.mkv"),
            duration_ms=seconds * 1000,
            video=VideoStreamInfo(
                codec="h264",
                profile="High",
                level="4.1",
                width=1920,
                height=1080,
                frame_rate=FPS_23_976,
                pixel_format="yuv420p",
            ),
        )
    return project


@pytest.fixture
def store(tmp_path: Path) -> SettingsStore:
    return SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})


@pytest.fixture
def window(qapp: QApplication, sample_project: Project, store: SettingsStore) -> MainWindow:
    return make_window(sample_project, store)


@pytest.fixture(autouse=True)
def usual_colors(qapp: QApplication) -> Iterator[None]:
    """The colors are the usual ones again after each test (the conftest deletes the windows)."""
    yield
    if tokens.current() != tokens.DARK:
        design_theme.ensure(qapp, tokens.DARK)


def alt_q(text: str) -> str:
    """``text``, its "Alt+Q" written as this system writes it (⌥Q on a Mac)."""
    keys = QKeySequence("Alt+Q").toString(QKeySequence.SequenceFormat.NativeText)
    return text.replace("Alt+Q", keys)


def commands(window: MainWindow) -> dict[str, QAction]:
    """Every command of the window, by name, with the entries of its lists."""
    found = {name: action for name, action in vars(window).items() if name.startswith("act_")}
    found.update({f"align_{mode}": a for mode, a in window.align_actions.items()})
    found.update({f"distribute_{axis}": a for axis, a in window.distribute_actions.items()})
    found.update({f"state_{state.value}": a for state, a in window.state_actions.items()})
    found.update({f"shape_{shape.value}": a for shape, a in window.shape_actions.items()})
    found.update({f"grid_step_{step}": a for step, a in window.grid_step_actions.items()})
    found.update({f"accent_{key}": a for key, a in window.accent_actions.items()})
    found.update({f"appearance_{key}": a for key, a in window.appearance_actions.items()})
    return found


def view_button(window: MainWindow) -> ViewButton:
    """The button of the status bar that lists the options of the view."""
    [button] = window.statusBar().findChildren(ViewButton)
    return button


def with_submenus(actions: Iterable[QAction]) -> list[QAction]:
    found: list[QAction] = []
    for action in actions:
        found.append(action)
        if (menu := action.menu()) is not None:
            found += with_submenus(menu.actions())  # the shapes, the alignments, the colors…
    return found


def held_by_the_controls(window: MainWindow) -> list[QAction]:
    """The actions that the toolbar, the title bar, the status bar, the File view and the right
    click of the canvas hold, with the entries of their lists.
    """
    header = window._header
    buttons = [
        *window._toolbar.buttons.values(),
        header.save_button,
        header.undo_button,
        header.redo_button,
        *header.modes.buttons.values(),
    ]
    actions = [button.defaultAction() for button in buttons]
    actions += window._toolbar.burn_button.menu().actions()
    actions += view_button(window).menu().actions()
    backstage = window._backstage
    assert backstage is not None
    actions += [action for _button, action in backstage.command_buttons]
    actions += [action for _button, action in backstage.help_buttons]
    view = window.current_view()
    assert view is not None
    menu = window.context_menu(view, QPoint(0, 0))
    assert menu is not None
    actions += menu.actions()
    return with_submenus(actions)


def labelled(window: MainWindow) -> list[str]:
    """The commands of the toolbar that show their names under their icons."""
    under = Qt.ToolButtonStyle.ToolButtonTextUnderIcon
    return [name for name, b in window._toolbar.buttons.items() if b.toolButtonStyle() == under]


def cut_off(window: MainWindow) -> list[str]:
    """The widgets of the toolbar that are not wholly seen."""
    bar = window._toolbar
    widgets: dict[str, QWidget] = dict(bar.buttons)
    widgets.update(gauge=bar.gauge, compile=bar.compile_button, burn=bar.burn_button)
    return [
        name
        for name, widget in widgets.items()
        if widget.visibleRegion().boundingRect() != widget.rect()
    ]


def button_of(panel: QWidget, text: str) -> QPushButton:
    [button] = [b for b in panel.findChildren(QPushButton) if b.text() == text]
    return button


def right_click(window: MainWindow, listing: QListWidget, row: int) -> dict[str, QAction]:
    """The entries of the right click on the item ``row`` of a list of the panel on the left."""
    position = listing.visualItemRect(listing.item(row)).center()
    menu = window._navigation.context_menu(listing, position)
    return {action.text(): action for action in menu.actions() if not action.isSeparator()}


class TestCommands:
    def test_every_command_is_within_reach(self, window: MainWindow) -> None:
        reach = held_by_the_controls(window)
        missing = {name for name, action in commands(window).items() if action not in reach}
        assert missing == PANELS | ELSEWHERE

    def test_the_buttons_with_icons_of_their_own_run_their_command(
        self, window: MainWindow
    ) -> None:
        controls = window._zoom_controls
        backstage = window._backstage
        assert backstage is not None
        for button, action in [
            (window._toolbar.compile_button, window.act_compile),
            (controls.zoom_out_button, window.act_zoom_out),
            (controls.zoom_in_button, window.act_zoom_in),
            (controls.fit_button, window.act_zoom_fit),
            (backstage.clear_button, window.act_clear_recent),
        ]:
            run: list[bool] = []
            action.triggered.disconnect()  # what the command does is not the matter here
            action.triggered.connect(lambda _checked=False, run=run: run.append(True))
            button.click()
            assert run == [True], action.text()

    def test_the_commands_show_their_icons(self, window: MainWindow) -> None:
        header, controls, bar = window._header, window._zoom_controls, window._toolbar
        buttons = [
            *bar.buttons.values(),
            bar.compile_button,
            bar.burn_button,
            header.save_button,
            header.undo_button,
            header.redo_button,
            controls.zoom_out_button,
            controls.zoom_in_button,
            controls.fit_button,
            view_button(window),
        ]
        assert len(bar.buttons) == 13
        assert [button.toolTip() for button in buttons if button.icon().isNull()] == []
        plain = {name for name, action in commands(window).items() if action.icon().isNull()}
        checks = ("act_grid", "act_snap", "act_safe", "act_links", "act_badges", "act_rulers")
        assert plain == {*checks, *(f"grid_step_{s}" for s in window.grid_step_actions)}

    @pytest.mark.parametrize("code", LANGUAGES)
    def test_the_file_button_has_an_access_key_of_its_own(
        self,
        qapp: QApplication,
        sample_project: Project,
        language: None,
        pump: Callable[..., None],
        code: str,
    ) -> None:
        assert i18n.install(code) == code
        shown = make_window(sample_project)
        match = re.search(r"&([^&])", shown._header.file_button.text())
        assert match is not None
        key = QKeySequence(f"Alt+{match.group(1)}")
        taken = [action.shortcut() for action in commands(shown).values()]
        assert key not in taken  # Alt+Q searches the commands
        if sys.platform == "darwin":
            return  # no access keys on macOS
        shown.activateWindow()
        assert QTest.qWaitForWindowActive(shown)
        combination = key[0]
        QTest.keyClick(shown, combination.key(), combination.keyboardModifiers())
        pump(shown._backstage_open)  # the button is pressed for an instant first


class TestFileView:
    def test_the_editor_waits_while_it_is_open(self, window: MainWindow) -> None:
        assert window.add_element(ElementKind.TEXT) is not None
        assert window.act_undo.isEnabled() and window.act_add_text.isEnabled()
        backstage = window._backstage
        assert backstage is not None
        window._header.file_button.click()
        assert window._backstage_open() and backstage.current_page == HOME
        assert not window.statusBar().isVisible() and not window._toolbar.isVisible()
        stopped = (
            window.act_add_text,
            window.act_undo,
            window.act_new_menu,
            window.act_duplicate_menu,
            window.act_menu_down,  # the menu shown is the first one: nowhere earlier
            window.act_simulation,
        )
        for action in stopped:
            assert not action.isEnabled(), action.text()
        assert window.act_save.isEnabled()
        window._header.back_button.click()
        assert not window._backstage_open() and window.statusBar().isVisible()
        for action in stopped:
            assert action.isEnabled(), action.text()

    def test_escape_goes_back(self, window: MainWindow) -> None:
        window.activateWindow()
        window.open_backstage()
        assert window._backstage is not None
        QTest.keyClick(window._backstage, Qt.Key.Key_Escape)
        assert not window._backstage_open()

    def test_escape_goes_back_from_the_bar_as_well(self, window: MainWindow) -> None:
        """The shortcut of the pages did not reach the bar: with the focus on the back button or in
        the search of the templates, Escape did nothing.
        """
        header = window._header
        window.activateWindow()
        window.open_backstage(NEW)
        header.template_search.setFocus()
        header.template_search.setText("série")
        QTest.keyClick(header.template_search, Qt.Key.Key_Escape)
        assert window._backstage_open() and header.template_search.text() == ""  # emptied first
        QTest.keyClick(header.template_search, Qt.Key.Key_Escape)
        assert not window._backstage_open()
        window.open_backstage()
        header.back_button.setFocus()
        QTest.keyClick(header.back_button, Qt.Key.Key_Escape)
        assert not window._backstage_open()

    def test_escape_in_the_search_of_commands_is_left_to_it(self, window: MainWindow) -> None:
        """The editor is shown: the bar does not take Escape from the field of commands."""
        window.activateWindow()
        search = window._header.search
        search.setFocus()
        search.setText("grille")
        QTest.keyClick(search, Qt.Key.Key_Escape)
        assert not window._backstage_open() and window.isVisible()
        assert not window._header._escape.isEnabled()

    def test_a_new_project_is_chosen_there(self, window: MainWindow) -> None:
        window.act_new.trigger()
        backstage = window._backstage
        assert backstage is not None and backstage.current_page == NEW
        assert backstage.gallery.values() == [template.key for template in templates()]
        assert backstage.home_gallery.values() == [template.key for template in templates()[:4]]
        assert backstage.create_button.isEnabled() and backstage.details.text()
        backstage.gallery.setCurrentRow(backstage.gallery.values().index("series"))
        old = window.document
        backstage.create_button.click()
        assert not window._backstage_open() and window.document is not old
        assert len(window.document.project.titles) > 2

    def test_a_template_of_the_home_page_starts_at_a_click(self, window: MainWindow) -> None:
        window.show_start_dialog()
        assert window._backstage is not None
        gallery = window._backstage.home_gallery
        gallery.setCurrentRow(gallery.values().index("movie"))
        old = window.document
        QTest.keyClick(gallery, Qt.Key.Key_Return)
        assert not window._backstage_open() and window.document is not old
        assert window.document.project.menus[0].background.color == "#0B0B10FF"  # the usual colors

    def test_the_variants_of_a_template_are_chosen_there(self, window: MainWindow) -> None:
        window.new_project()
        backstage = window._backstage
        assert backstage is not None
        assert backstage.variants.isHidden()  # the empty project, chosen at first, has none
        backstage.gallery.setCurrentRow(backstage.gallery.values().index("travel"))
        assert backstage.variants.variant_keys() == ["sand", "ocean", "forest"]
        backstage.variants.select_variant("forest")
        backstage.create_button.click()
        assert not window._backstage_open()
        assert window.document.project.menus[0].background.color == "#132A1BFF"

    @pytest.mark.parametrize("from_gallery", [False, True])
    def test_enter_creates_in_the_chosen_colors(
        self, window: MainWindow, from_gallery: bool
    ) -> None:
        window.new_project()
        backstage = window._backstage
        assert backstage is not None
        backstage.gallery.setCurrentRow(backstage.gallery.values().index("show"))
        backstage.variants.select_variant("blue-stage")
        QTest.keyClick(backstage.gallery if from_gallery else backstage.variants, Qt.Key.Key_Return)
        assert not window._backstage_open()
        assert window.document.project.menus[0].background.color == "#050A18FF"

    def test_the_templates_scroll_above_the_chosen_one(self, window: MainWindow) -> None:
        window.resize(1280, 704)  # a screen of 1280 × 752, less its taskbar
        window.new_project()
        backstage = window._backstage
        assert backstage is not None
        backstage.gallery.setCurrentRow(backstage.gallery.values().index("series"))
        QApplication.processEvents()
        page = backstage.stack.currentWidget()
        assert page.verticalScrollBar().maximum() == 0  # the page itself does not scroll
        assert backstage.gallery.verticalScrollBar().maximum() > 0
        for widget in (backstage.details, backstage.variants, backstage.create_button):
            assert widget.isVisible() and not widget.visibleRegion().isEmpty()

    def test_a_recent_project_whose_file_is_gone_is_not_offered(
        self, window: MainWindow, store: SettingsStore, tmp_path: Path
    ) -> None:
        saved = tmp_path / "Vacances.bdstyler"
        assert window.save_to(saved)
        store.remember(tmp_path / "gone.bdstyler")
        window.open_backstage(OPEN)
        backstage = window._backstage
        assert backstage is not None
        assert backstage.recent_list.values() == [str(saved)] == backstage.home_recent.values()

    def test_the_information_page_describes_the_project(
        self, window: MainWindow, tmp_path: Path, opened_outside: list[str | Path]
    ) -> None:
        backstage = window._backstage
        assert backstage is not None
        window.open_backstage(INFO)
        values = {key: label.text() for key, label in backstage.info_values.items()}
        assert backstage.info_name.text() == window.document.display_name()
        assert values["location"] == "—" and not backstage.folder_button.isEnabled()
        assert values["menus"] == "2" and values["titles"] == "2"
        assert values["state"] == "Pas encore enregistré"
        window.close_backstage()
        assert window.save_to(tmp_path / "p.bdstyler")
        window.open_backstage(INFO)
        assert backstage.info_values["location"].text() == str(tmp_path)
        assert backstage.info_values["state"].text() == "Enregistré"
        backstage.folder_button.click()
        assert opened_outside == [tmp_path]

    def test_the_information_page_follows_a_save_made_while_it_is_open(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        """Ctrl+S in the File view: the page kept saying that the project was not saved."""
        backstage = window._backstage
        assert backstage is not None
        window.open_backstage(INFO)
        assert backstage.info_values["state"].text() == "Pas encore enregistré"
        assert window.save_to(tmp_path / "p.bdstyler")
        assert window._backstage_open()
        assert backstage.info_values["state"].text() == "Enregistré"
        assert backstage.info_values["location"].text() == str(tmp_path)
        assert backstage.info_name.text() == window.document.display_name()
        assert backstage.folder_button.isEnabled()

    def test_the_information_page_shows_the_frame_rate_of_the_disc_and_follows_it(
        self, window: MainWindow, language: None
    ) -> None:
        backstage = window._backstage
        assert backstage is not None
        rate = backstage.info_values["rate"]
        window.open_backstage(INFO)
        assert rate.text() == "23.976 i/s"
        assert list(backstage.info_values)[2:7] == [
            "disc",
            "rate",
            "sound",
            "loudness",
            "volume",
        ]  # after the disc
        assert "Cadence du disque" in [label.text() for label in backstage.findChildren(QLabel)]
        window.close_backstage()
        window._set_disc_field("frame_rate", FPS_25)  # what the Compile dialog does
        window.open_backstage(INFO)
        assert rate.text() == "25 i/s"
        window.close_backstage()
        window.act_undo.trigger()
        window.open_backstage(INFO)
        assert rate.text() == "23.976 i/s"
        window.close_backstage()
        window.document.project.disc.frame_rate = FPS_24  # a file written by hand: said as it is
        window.open_backstage(INFO)
        assert rate.text() == "24 i/s"
        window.close_backstage()
        i18n.install("en")
        window.open_backstage(INFO)
        assert rate.text() == "24 fps"  # the value follows the language of the interface

    def test_the_information_page_shows_the_ac3_bit_rate_of_the_disc_and_follows_it(
        self, window: MainWindow, language: None
    ) -> None:
        backstage = window._backstage
        assert backstage is not None
        sound = backstage.info_values["sound"]
        window.open_backstage(INFO)
        assert sound.text() == "Automatique (192 / 448 kb/s)"
        assert "Débit AC-3" in [label.text() for label in backstage.findChildren(QLabel)]
        window.close_backstage()
        window._set_disc_field("ac3_bit_rate", Ac3BitRate.K384)  # what the Compile dialog does
        window.open_backstage(INFO)
        assert sound.text() == "384 kb/s"
        window.close_backstage()
        window.act_undo.trigger()
        window.open_backstage(INFO)
        assert sound.text() == "Automatique (192 / 448 kb/s)"
        window.close_backstage()
        i18n.install("en")
        window.open_backstage(INFO)
        assert sound.text() == "Automatic (192 / 448 kb/s)"  # the value follows the language

    def test_the_information_page_shows_the_loudness_of_the_disc_and_follows_it(
        self, window: MainWindow, language: None
    ) -> None:
        backstage = window._backstage
        assert backstage is not None
        loudness = backstage.info_values["loudness"]
        window.open_backstage(INFO)
        assert loudness.text() == "Non"
        labels = [label.text() for label in backstage.findChildren(QLabel)]
        assert "Normalisation du volume" in labels
        window.close_backstage()
        window._set_disc_field("normalize_loudness", True)  # what the Compile dialog does
        window.open_backstage(INFO)
        assert loudness.text() == "Oui"
        window.close_backstage()
        window.act_undo.trigger()
        window.open_backstage(INFO)
        assert loudness.text() == "Non"
        window.close_backstage()
        window.act_redo.trigger()
        i18n.install("en")
        window.open_backstage(INFO)
        assert loudness.text() == "Yes"  # the value follows the language of the interface

    def test_a_project_file_that_sets_the_loudness_is_shown_as_it_is(
        self, window: MainWindow
    ) -> None:
        window.document.project.disc.normalize_loudness = True  # a file opened with the switch on
        window.open_backstage(INFO)
        assert window._backstage is not None
        assert window._backstage.info_values["loudness"].text() == "Oui"

    def test_the_commands_of_the_rail_and_of_the_information_page_leave_it_first(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        assert window.save_to(tmp_path / "p.bdstyler")
        backstage = window._backstage
        assert backstage is not None
        buttons = [b for b, action in backstage.command_buttons if action is window.act_save]
        assert len(buttons) == 2  # the rail and the information page
        for button in buttons:
            window.new_menu()
            assert window.document.is_modified
            window.open_backstage(INFO)
            button.click()
            assert not window._backstage_open() and not window.document.is_modified

    def test_opening_a_project_leaves_it(self, window: MainWindow) -> None:
        window.open_backstage()
        window.set_document(ProjectDocument(Project.new()))
        assert not window._backstage_open()


class TestPanels:
    def test_the_tooltip_of_a_video_follows_the_volume_of_the_disc(
        self, window: MainWindow
    ) -> None:
        """A Dolby Digital sound that a disc copies is encoded again when the volume is set: the
        report in the tooltip of the video says so.
        """
        film = analysed(window.document.project).titles[0]
        assert film.media is not None
        film.media.audio = [
            AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000, language="fre")
        ]
        film.audio_tracks = audio_tracks_for(film.media)
        window.document.projectChanged.emit()
        again = "ré-encodée pour en régler le volume"
        videos = window._navigation.video_list
        assert again not in videos.item(0).toolTip()
        window._set_disc_field("normalize_loudness", True)
        assert again in videos.item(0).toolTip()
        window.act_undo.trigger()
        assert again not in videos.item(0).toolTip()

    def test_the_card_after_the_menus_adds_one(self, window: MainWindow) -> None:
        menus = window._navigation.menu_list
        assert menus.count() == 3  # the two menus and the card
        card = menus.visualItemRect(menus.item(2)).center()
        QTest.mouseClick(menus.viewport(), Qt.MouseButton.LeftButton, pos=card)
        assert len(window.document.project.menus) == 3
        assert window._menu_label.text() == "Menu 3 sur 3"

    def test_a_menu_is_always_shown(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            main_window_module.QMessageBox,
            "question",
            lambda *args: QMessageBox.StandardButton.Yes,
        )
        main, chapters = window.document.project.menus
        window.open_menu(chapters.id)
        window.delete_menu(chapters.id)
        scene = window.current_scene()
        assert scene is not None and scene.menu_id == main.id  # not left without a menu
        window.delete_menu(main.id)
        assert window._canvas.currentWidget() is window._empty_canvas
        assert window._menu_label.text() == ""
        button_of(window._empty_canvas, "Nouveau menu").click()
        assert window._canvas.currentWidget() is window._tabs
        assert window._menu_label.text() == "Menu 1 sur 1"

    def test_a_title_is_shown_on_the_right(self, window: MainWindow) -> None:
        film = window.document.project.titles[0]
        window._navigation.video_list.setCurrentRow(0)
        assert window._format_pane.current == TITLE
        assert window._title_panel.title_id == film.id
        for action in (window.act_title_video, window.act_title_analyze, window.act_title_delete):
            assert action.isEnabled(), action.text()
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        assert window._format_pane.current == PROPERTIES
        window.act_title_delete.trigger()
        assert film not in window.document.project.titles
        assert not window.act_title_delete.isEnabled()

    def test_a_double_click_on_an_element_opens_its_settings(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        window.act_format_pane.trigger()  # closed
        scene.editRequested.emit("btn-play")  # what a double click on the element does
        QApplication.processEvents()
        assert window.act_format_pane.isChecked() and window._format_pane.current == PROPERTIES
        focused = window.focusWidget()
        assert focused is not None and window._props.isAncestorOf(focused)

    def test_the_sound_of_a_track_is_chosen_in_the_panel_of_the_window_with_one_undo_step(
        self,
        window: MainWindow,
        analysed_title: Callable[..., Title],
        choose_sound: Callable[..., None],
    ) -> None:
        film = window.document.project.titles[0]
        made = analysed_title(audio=(1,))
        assert made.media is not None
        film.source_path, film.media = made.source_path, made.media
        film.media.audio = [
            AudioStreamInfo(index=1, codec="dts", channels=6, profile="DTS", language="fre")
        ]
        film.audio_tracks = audio_tracks_for(film.media)
        window.show_title(film.id)
        panel = window._title_panel
        assert not panel.audio_mode_box.combo.isEnabled()  # no track selected yet
        panel.audio_tracks.table.selectRow(0)
        steps = window.document.undo_stack.count()
        choose_sound(panel, AudioMode.KEEP)
        assert film.audio_tracks[0].audio_mode is AudioMode.KEEP
        assert window.document.undo_stack.count() == steps + 1
        assert window.document.undo_stack.undoText() == "Son de la piste audio"
        item = panel.audio_tracks.table.item(0, 3)
        assert item is not None and item.text() == "1 · DTS"
        window.act_undo.trigger()
        assert film.audio_tracks[0].audio_mode is AudioMode.AUTO
        item = panel.audio_tracks.table.item(0, 3)
        assert item is not None and item.text() == "1 · AC-3 5.1"

    def test_a_picture_track_of_a_dvd_is_shown_as_converted_in_the_panel_of_the_window(
        self,
        window: MainWindow,
        analysed_title: Callable[..., Title],
    ) -> None:
        """The picture tracks of a DVD or of a TV recording are converted (EXPERIMENTAL), say so,
        and have no look of their own to choose."""
        film = window.document.project.titles[0]
        made = analysed_title()
        assert made.media is not None
        film.source_path, film.media = made.source_path, made.media
        film.media.subtitles = [
            SubtitleStreamInfo(index=3, codec="dvd_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="dvb_subtitle", language="eng"),
            SubtitleStreamInfo(index=5, codec="xsub", language="ger"),
        ]
        film.subtitle_tracks = subtitle_tracks_for(film.media)
        window.show_title(film.id)
        panel = window._title_panel
        table = panel.subtitle_tracks.table
        cells = [table.item(row, 3) for row in range(3)]
        assert all(cell is not None for cell in cells)
        assert [cell.text() for cell in cells if cell] == ["1 · convertie", "2 · convertie", "—"]
        assert cells[0] is not None and "EXPÉRIMENTAL" in cells[0].toolTip()
        table.selectRow(0)
        box = panel.subtitle_track_box
        assert not box.color_combo.isEnabled() and not box.size_combo.isEnabled()
        assert "convertie en PGS avec ses couleurs" in box.reason.text()

    def test_the_offset_of_a_subtitle_track_is_set_in_the_panel_of_the_window_with_one_undo_step(
        self, window: MainWindow
    ) -> None:
        film = window.document.project.titles[0]
        film.subtitle_tracks = [SubtitleTrack(path=Path("film.fr.srt"), language="fre")]
        window.show_title(film.id)
        panel = window._title_panel
        spin = panel.subtitle_track_box.offset_spin
        assert not spin.isEnabled()  # no track selected yet
        panel.subtitle_tracks.table.selectRow(0)
        assert spin.isEnabled() and spin.value() == 0
        steps = window.document.undo_stack.count()
        spin.setValue(1500)
        assert film.subtitle_tracks[0].offset_ms == 1500
        assert window.document.undo_stack.count() == steps + 1
        assert window.document.undo_stack.undoText() == "Décalage d'une piste de sous-titres"
        window.document.undo_stack.undo()
        assert film.subtitle_tracks[0].offset_ms == 0 and spin.value() == 0

    def test_the_forced_flag_of_a_subtitle_track_is_set_in_the_panel_with_one_undo_step(
        self, window: MainWindow
    ) -> None:
        film = window.document.project.titles[0]
        film.subtitle_tracks = [SubtitleTrack(path=Path("film.fr.srt"), language="fre")]
        window.show_title(film.id)
        panel = window._title_panel
        check = panel.subtitle_track_box.forced_check
        assert not check.isEnabled()  # no track selected yet
        panel.subtitle_tracks.table.selectRow(0)
        assert check.isEnabled() and not check.isChecked()
        steps = window.document.undo_stack.count()
        check.click()
        assert film.subtitle_tracks[0].forced
        assert window.document.undo_stack.count() == steps + 1
        assert window.document.undo_stack.undoText() == "Sous-titres forcés d'une piste"
        window.document.undo_stack.undo()
        assert not film.subtitle_tracks[0].forced and not check.isChecked()

    def test_the_panel_of_the_window_takes_an_ass_and_a_webvtt_file(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        film = window.document.project.titles[0]
        film.subtitle_tracks = []
        window.show_title(film.id)
        panel = window._title_panel
        ass, vtt, txt = tmp_path / "film.fr.ass", tmp_path / "film.en.vtt", tmp_path / "film.txt"
        for path in (ass, vtt, txt):
            path.write_text("x", encoding="utf-8")
        panel.choose_subtitle_files = lambda: [ass, vtt, txt]
        panel.add_subtitle_button.click()
        table = panel.subtitle_tracks.table
        rows = [
            (table.item(row, 1).text(), table.item(row, 3).text())  # type: ignore[union-attr]
            for row in range(table.rowCount())
        ]
        assert rows == [
            ("Fichier · film.fr.ass", "1 · rendue"),
            ("Fichier · film.en.vtt", "2 · rendue"),
            ("Fichier · film.txt", "ignorée"),
        ]
        assert panel.add_subtitle_button.text() == "Ajouter…"

    def test_an_empty_slot_has_nothing_to_analyze(self, window: MainWindow) -> None:
        window.new_from_template("movie-bonuses")
        slot = window.document.project.titles[1]
        window.show_title(slot.id)
        assert window.act_title_video.isEnabled() and window.act_title_rename.isEnabled()
        assert not window.act_title_analyze.isEnabled()
        assert not window.act_title_report.isEnabled()

    def test_the_button_of_the_free_slots_removes_them(self, window: MainWindow) -> None:
        window.new_from_template("movie-bonuses")
        panel = window._navigation
        assert any(is_slot(title) for title in window.document.project.titles)
        assert not panel.remove_slots_button.isHidden()
        panel.remove_slots_button.click()
        assert not any(is_slot(title) for title in window.document.project.titles)
        assert panel.remove_slots_button.isHidden()

    def test_the_hint_of_the_status_bar_begins_where_its_messages_do(
        self, window: MainWindow
    ) -> None:
        """2 px from the edge of the window, a text that the messages of the bar then left for
        another place, 6 px from it.
        """
        status = window.statusBar()
        hint = window._hint_label
        left = hint.mapTo(status, hint.contentsRect().topLeft()).x()
        assert left == 6

    def test_the_selection_and_the_place_of_the_pointer_do_not_run_together(
        self, window: MainWindow
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        line = window._position_line
        scene.clearSelection()
        assert window._selection_label.text() == "" and not line.isVisible()
        scene.select_ids(["btn-play"])
        window._on_cursor_moved(120, 40)
        assert window._selection_label.text() == "1 sélectionné"
        assert line.isVisible() and window._cursor_label.text() == "120, 40"
        row = window._position.layout()
        assert row is not None
        order = [row.itemAt(i).widget() for i in range(row.count())]
        assert order == [window._selection_label, line, window._cursor_label]

    def test_no_line_before_the_pointer_has_a_place(self, window: MainWindow) -> None:
        """A selection made at the keyboard: nothing after the line yet, so no line."""
        scene = window.current_scene()
        assert scene is not None and window._cursor_label.text() == ""
        scene.select_ids(["btn-play"])
        assert window._selection_label.text() == "1 sélectionné"
        assert not window._position_line.isVisible()

    def test_the_status_bar_asks_for_videos_only_while_some_are_missing(
        self, window: MainWindow
    ) -> None:
        titles = window.document.project.titles
        hint = window._hint_label
        assert hint.text() == ""  # both titles have their video
        titles[1].source_path = None  # a slot, as a template makes them
        window.update_size_gauge()
        assert hint.text() == "1 emplacement vidéo à remplir  •  Glissez-déposez vos vidéos"
        titles.clear()
        window.update_size_gauge()
        assert hint.text() == "Glissez-déposez vos vidéos"

    def test_the_number_of_the_menu_is_told_where_there_are_several(
        self, window: MainWindow
    ) -> None:
        """The number of a single menu said nothing. A pop-up menu counts: it is one more menu to
        tell the menu of the disc from, also once an undo brought its title back.
        """
        doc, status = window.document, window.statusBar()
        label = window._menu_label
        film, chapters = doc.project.titles[0], doc.project.menus[1]
        assert label.isVisible() and label.text() == "Menu 1 sur 2"
        ops.delete_menu(doc, chapters.id)
        assert label.isHidden()
        status.showMessage("Un message")
        status.clearMessage()  # the bar shows again what it had hidden for the message
        assert label.isHidden()
        ops.add_popup(doc, film.id)
        window.open_menu(doc.project.menus[0].id)
        assert label.isVisible() and label.text() == "Menu 1 sur 1"
        status.showMessage("Un message")
        assert label.isHidden()
        status.clearMessage()
        assert label.isVisible()
        ops.delete_title(doc, film.id)
        assert label.isHidden()
        doc.undo_stack.undo()
        assert label.isVisible()

    def test_the_panels_are_closed_and_shown_from_the_status_bar(self, window: MainWindow) -> None:
        listed = view_button(window).menu().actions()
        for action, panel in (
            (window.act_format_pane, window._format_pane),
            (window.act_layers, window._navigation.layers_section),
            (window.act_navigation_pane, window._navigation),
        ):
            assert action in listed
            action.trigger()
            assert not action.isChecked() and panel.isHidden()
        window.show_title(window.document.project.titles[0].id)  # asked for: shown again
        assert window.act_format_pane.isChecked() and not window._format_pane.isHidden()

    def test_the_right_click_of_a_menu(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            main_window_module.QInputDialog, "getText", lambda *a, **k: ("Scènes", True)
        )
        monkeypatch.setattr(
            main_window_module.QMessageBox,
            "question",
            lambda *args: QMessageBox.StandardButton.Yes,
        )
        project = window.document.project
        main, chapters = project.menus
        listing = window._navigation.menu_list
        right_click(window, listing, 1)["Ouvrir"].trigger()
        scene = window.current_scene()
        assert scene is not None and scene.menu_id == chapters.id
        right_click(window, listing, 1)["Définir comme menu principal"].trigger()
        assert project.main_menu() is chapters
        right_click(window, listing, 1)["Renommer…"].trigger()
        assert chapters.name == "Scènes"
        right_click(window, listing, 1)["Supprimer"].trigger()
        assert [menu.id for menu in project.menus] == [main.id]

    def test_a_menu_is_duplicated_by_the_right_click_and_by_the_command(
        self, window: MainWindow
    ) -> None:
        project = window.document.project
        main, chapters = project.menus
        listing = window._navigation.menu_list
        right_click(window, listing, 1)["Dupliquer"].trigger()
        copied = project.menus[2]
        assert [menu.name for menu in project.menus] == [main.name, "Chapitres", "Chapitres (2)"]
        # the copy is open, its card chosen; the card of a new menu stays after the menus
        scene = window.current_scene()
        assert scene is not None and scene.menu_id == listing.current_id() == copied.id
        assert window._menu_label.text() == "Menu 3 sur 3"
        assert [listing.item(row).text() for row in range(listing.count())] == [
            *(menu.name for menu in project.menus),
            "Nouveau menu",
        ]
        window.act_duplicate_menu.trigger()  # the command: the menu shown
        assert [menu.name for menu in project.menus][3:] == ["Chapitres (3)"]
        window.act_undo.trigger()
        window.act_undo.trigger()
        assert project.menus == [main, chapters]
        scene = window.current_scene()
        assert scene is not None and scene.menu_id == main.id

    def test_ctrl_d_in_the_list_of_menus_duplicates_the_menu_and_no_element(
        self, window: MainWindow
    ) -> None:
        """Ctrl+D duplicates the selected elements everywhere else, as on the menu."""
        window.activateWindow()
        project = window.document.project
        main, chapters = project.menus
        elements = len(main.elements)
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        listing = window._navigation.menu_list
        listing.setFocus()
        QTest.keyClick(listing, Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier)
        assert [menu.name for menu in project.menus] == [
            main.name,
            f"{main.name} (2)",
            chapters.name,
        ]
        assert len(main.elements) == elements
        copied = project.menus[1]
        assert listing.current_id() == copied.id and listing.hasFocus()
        # on the card of a new menu there is none to duplicate, and no element either
        scene = window.current_scene()
        assert scene is not None and scene.menu_id == copied.id
        scene.select_ids([copied.elements[-1].id])
        listing.setCurrentRow(listing.count() - 1)
        QTest.keyClick(listing, Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier)
        assert len(project.menus) == 3 and len(copied.elements) == elements
        # on the menu, the same keys duplicate the selected element
        view = window.current_view()
        assert view is not None
        view.setFocus()
        QTest.keyClick(view, Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier)
        assert len(copied.elements) == elements + 1 and len(project.menus) == 3

    def test_the_right_click_of_a_title(
        self, qapp: QApplication, sample_project: Project, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[tuple[str, str]] = []
        for name in ("choose_title_video", "reanalyze_title", "show_title_report"):
            monkeypatch.setattr(
                MainWindow, name, lambda self, title_id, name=name: asked.append((name, title_id))
            )
        monkeypatch.setattr(
            main_window_module.QInputDialog, "getText", lambda *a, **k: ("Le film", True)
        )
        window = make_window(sample_project)
        film, bonus = window.document.project.titles
        videos = window._navigation.video_list
        for entry in ("Remplacer la vidéo…", "Analyser à nouveau", "Rapport d'analyse…"):
            right_click(window, videos, 0)[entry].trigger()
        assert asked == [
            ("choose_title_video", film.id),
            ("reanalyze_title", film.id),
            ("show_title_report", film.id),
        ]
        right_click(window, videos, 0)["Renommer…"].trigger()
        assert film.name == "Le film"
        right_click(window, videos, 0)["Supprimer"].trigger()
        assert window.document.project.titles == [bonus]

    def test_del_in_the_list_of_titles_never_reaches_the_elements_of_the_menu(
        self, window: MainWindow
    ) -> None:
        """No title is current once one is gone: the key then fell through to the command that
        removes the selected elements of the menu, and a second press removed them too.
        """
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        menu = window.document.project.menus[0]
        elements = len(menu.elements)
        videos = window._navigation.video_list
        videos.setFocus()
        videos.setCurrentRow(0)
        QTest.keyClick(videos, Qt.Key.Key_Delete)
        assert len(window.document.project.titles) == 1 and videos.current_id() == ""
        QTest.keyClick(videos, Qt.Key.Key_Delete)
        assert len(window.document.project.titles) == 1
        assert len(menu.elements) == elements and scene.selected_ids() == ["btn-play"]

    def test_the_main_menu_is_starred_on_its_card_and_keeps_its_whole_name(
        self, window: MainWindow
    ) -> None:
        """The star used to be a character of the name, which then lost its end in a panel of
        a small screen ("Menu princi…").
        """
        menus = window._navigation.menu_list
        assert [menus.item(row).text() for row in range(2)] == ["Menu principal", "Chapitres"]
        badge = QColor(tokens.current().accent_strong)
        picture = menus.viewport().grab().toImage()

        def badges(row: int) -> int:
            card = menus.visualItemRect(menus.item(row))
            return sum(
                picture.pixelColor(x, y) == badge
                for x in range(card.left(), card.right())
                for y in range(card.top(), card.bottom())
            )

        assert badges(0) > 50 and badges(1) == 0

    @pytest.mark.parametrize("language", ["fr", "en", "de", "es", "it"])
    def test_the_default_name_of_the_main_menu_fits_under_its_card_at_every_width(
        self, qapp: QApplication, sample_project: Project, language: str, wider_font: None
    ) -> None:
        """In a font as wide as DejaVu Sans too: "Menu principale", in Italian, is the longest."""
        i18n.install(language)
        try:
            menu = sample_project.menus[0]
            menu.name = tr("Menu principal")
            window = make_window(sample_project)
            menus = window._navigation.menu_list
            for width in (1000, 1280, 1440, 1920):
                window.resize(width, 800)
                qapp.processEvents()
                item = menus.item(0)
                card = menus.visualItemRect(item).width() - 4  # what the delegate draws in
                assert menus.fontMetrics().horizontalAdvance(item.text()) <= card, (language, width)
        finally:
            i18n.install("fr")

    def test_the_menus_have_the_room_of_their_cards_and_no_more(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Two rows of cards are all of the room that two menus and the card that adds a menu
        make; a single menu leaves the room to the lists under it.
        """
        monkeypatch.setattr(
            main_window_module.QMessageBox,
            "question",
            lambda *args: QMessageBox.StandardButton.Yes,
        )
        navigation = window._navigation
        menus, section = navigation.menu_list, navigation.menus_section

        def hidden() -> int:
            last = menus.visualRect(menus.model().index(menus.count() - 1, 0))
            return max(0, last.bottom() - menus.viewport().height())

        assert menus.count() == 3 and hidden() == 0  # two menus and the card that adds one
        assert section.height() == section.maximumHeight()
        two = section.height()
        window.delete_menu(window.document.project.menus[1].id)
        qapp = QApplication.instance()
        assert qapp is not None
        qapp.processEvents()
        assert menus.count() == 2 and hidden() == 0
        assert section.height() < two  # one row: the lists under it have the rest
        window.new_menu()
        qapp.processEvents()
        assert menus.count() == 3 and hidden() == 0 and section.height() == two

    def test_a_video_that_is_not_ready_says_so_in_its_row(self, window: MainWindow) -> None:
        """The mark before a title is a shape, which not everybody sees: the words come first
        when the video needs something, and are left out when it is ready.
        """
        project = window.document.project
        film, bonus = project.titles
        analysed(project)  # 1920 x 1080 at 23.976: ready
        assert film.media is not None and film.media.video is not None
        bonus.media = None
        window.document.titleChanged.emit(film.id)
        videos = window._navigation.video_list
        details = [str(videos.item(row).data(_DETAIL)) for row in range(videos.count())]
        assert details[0] == "1:30:00 · 2 chapitres"  # ready: no word
        assert details[1] == "non analysé"
        film.media.video.codec = "mpeg2video"  # to convert
        window.document.titleChanged.emit(film.id)
        assert str(videos.item(0).data(_DETAIL)) == "à convertir · 1:30:00 · 2 chapitres"

    def test_the_lists_keep_their_scroll_when_a_title_changes(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        for number in range(40):
            sample_project.add_title(Title(name=f"Épisode {number}"))
        window = make_window(sample_project)
        videos = window._navigation.video_list
        bar = videos.verticalScrollBar()
        bar.setValue(bar.maximum())
        scrolled = bar.value()
        assert scrolled > 0
        last = window.document.project.titles[-1]
        window.document.apply_title_field(last.id, "name", "Fin")
        assert bar.value() == scrolled

    def test_the_list_of_menus_scrolls_only_to_another_menu(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        for number in range(20):
            sample_project.add_menu(Menu(name=f"Bonus {number}"))
        window = make_window(sample_project)
        menus = window._navigation.menu_list
        bar = menus.verticalScrollBar()
        ids = [menu.id for menu in window.document.project.menus]
        bar.setValue(bar.maximum())
        scrolled = bar.value()
        assert scrolled > 0 and not in_view(menus, ids[0])
        # Changes of the project, the menu of the editor staying the same.
        window._set_disc_field("normalize_loudness", True)
        assert bar.value() == scrolled
        window.document.undo_stack.undo()
        assert bar.value() == scrolled
        window.set_main_menu(ids[-2])
        assert bar.value() == scrolled
        window.delete_menu(ids[-1])
        assert bar.value() == min(scrolled, bar.maximum())
        # Another menu comes to the editor: the list shows it.
        window.open_menu(ids[1])
        assert in_view(menus, ids[1])

    def test_a_menu_deleted_above_leaves_the_current_one_in_view(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        for number in range(20):
            sample_project.add_menu(Menu(name=f"Bonus {number}"))
        window = make_window(sample_project)
        menus = window._navigation.menu_list
        bar = menus.verticalScrollBar()
        ids = [menu.id for menu in window.document.project.menus]
        # A card of the left column at the very top of the list: with one menu less before it,
        # it goes to the right column of the row above.
        current = next(
            i for i in ids[8:] if card_area(menus, i).left() == card_area(menus, ids[0]).left()
        )
        window.open_menu(current)
        bar.setValue(bar.value() + card_area(menus, current).top())
        assert card_area(menus, current).top() == 0
        window.delete_menu(ids[2])
        assert in_view(menus, current)

    def test_a_current_card_seen_in_part_is_still_seen_after_a_deletion_above(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        for number in range(20):
            sample_project.add_menu(Menu(name=f"Bonus {number}"))
        window = make_window(sample_project)
        menus = window._navigation.menu_list
        bar = menus.verticalScrollBar()
        ids = [menu.id for menu in window.document.project.menus]
        current = next(
            i for i in ids[8:] if card_area(menus, i).left() == card_area(menus, ids[0]).left()
        )
        window.open_menu(current)
        area = card_area(menus, current)
        bar.setValue(bar.value() + area.top() + area.height() * 2 // 3)  # its bottom third
        window.delete_menu(ids[2])
        area = card_area(menus, current)
        assert area.bottom() > 0 and area.top() < menus.viewport().height()

    def test_the_current_card_stays_in_view_when_the_panel_changes_size(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        for number in range(22):
            sample_project.add_menu(Menu(name=f"Bonus {number}"))
        window = make_window(sample_project)
        menus = window._navigation.menu_list
        bar = menus.verticalScrollBar()
        current = window.document.project.menus[8].id
        window.open_menu(current)
        bar.setValue(bar.value() + card_area(menus, current).top())
        assert card_area(menus, current).top() == 0
        width = menus.viewport().width()
        sizes = window._splitter.sizes()
        window._splitter.setSizes([sizes[0] + 150, sizes[1] - 150, sizes[2]])
        QTest.qWait(300)  # the cards are laid out again a moment after the panel
        assert menus.viewport().width() > width + 100, "the panel was not widened"
        assert in_view(menus, current)
        # the section of the menus made lower
        bar.setValue(
            bar.value() + card_area(menus, current).bottom() + 1 - menus.viewport().height()
        )
        assert in_view(menus, current)
        height = menus.viewport().height()
        whole = window._navigation.splitter.sizes()
        window._navigation.splitter.setSizes([80, sum(whole) - 80 - whole[2], whole[2]])
        QTest.qWait(300)
        assert menus.viewport().height() < height, "the menus were not made lower"
        assert in_view(menus, current) or card_area(menus, current).top() == 0

    def test_the_navigation_tab_computes_the_navigation(self, window: MainWindow) -> None:
        menu = window.document.project.menus[0]
        play = menu.get_button("btn-play")
        assert play is not None
        play.navigation = Navigation()
        window._format_pane.tabs[NAVIGATION].click()
        button_of(window._props, "Calculer la navigation du menu").click()
        assert play.navigation != Navigation()

    def test_the_row_of_the_background_shows_its_settings(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        window.act_format_pane.trigger()  # closed: the row opens it
        window._navigation.background_row.click()
        QApplication.processEvents()
        assert scene.selected_ids() == []
        assert window.act_format_pane.isChecked() and window._format_pane.current == PROPERTIES
        kinds = [label for label in window._props.findChildren(QLabel) if label.text() == "Couleur"]
        assert kinds and kinds[0].isVisible()

    def test_the_filter_of_the_layers_shows_the_rows_that_match_and_goes_with_escape(
        self, window: MainWindow
    ) -> None:
        navigation = window._navigation
        panel, edit = navigation.layers_panel, navigation.filter_edit
        button = navigation.filter_button

        def shown() -> list[str]:
            items = [panel.topLevelItem(row) for row in range(panel.topLevelItemCount())]
            return [item.text(NAME) for item in items if item is not None and not item.isHidden()]

        every = shown()
        assert len(every) > 1 and edit.isHidden() and not button.isChecked()
        button.click()
        assert button.isChecked() and not edit.isHidden()
        edit.setText(kind_name(ElementKind.BUTTON).upper())  # the kind of a row, whatever the case
        buttons = shown()
        assert 0 < len(buttons) < len(every)
        edit.setText("zzzz")  # no row has that
        assert shown() == []
        edit.setText("")
        assert shown() == every
        edit.setText("zzzz")
        QTest.keyClick(edit, Qt.Key.Key_Escape)  # closes the filter, which gives every row back
        assert edit.isHidden() and not button.isChecked() and edit.text() == ""
        assert shown() == every

    def test_a_name_being_typed_in_the_layers_survives_a_change_of_its_row(
        self, window: MainWindow
    ) -> None:
        """Choosing a DVD remakes a standard pop-up menu, whose buttons can be renamed with it."""
        panel = window._navigation.layers_panel
        item = panel.topLevelItem(0)
        assert item is not None
        panel.editItem(item, NAME)
        editor = panel.viewport().findChild(QLineEdit)
        assert editor is not None and editor.text() == item.text(NAME)
        item.setText(NAME, "Autre")  # nothing typed yet: the editor follows its row
        assert editor.text() == "Autre"
        QTest.keyClicks(editor, "Mon nom")
        typed = editor.text()
        item.setText(NAME, "English 5.1")  # what a refresh of the row does
        assert editor.text() == typed and "Mon nom" in typed
        QTest.keyClick(editor, Qt.Key.Key_Escape)  # closed before the window goes

    def test_an_undo_after_saving_a_layer_name_is_not_written_over(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        panel = window._navigation.layers_panel
        item = panel.topLevelItem(0)
        assert item is not None
        panel.editItem(item, NAME)
        editor = panel.viewport().findChild(QLineEdit)
        assert editor is not None and editor.hasFocus()
        label = editor.text()
        editor.selectAll()
        QTest.keyClicks(editor, "Mon nom")
        assert window.save_to(tmp_path / "film.bdstyler")  # Ctrl+S: the name stays being typed
        stack = window.document.undo_stack
        assert stack.count() == 1
        stack.undo()  # the button of the title bar takes no focus
        QApplication.processEvents()
        assert editor.text() == label
        window.current_view().setFocus()  # leaves the line
        QApplication.processEvents()
        assert stack.canRedo() and stack.count() == 1

    def test_a_letter_typed_and_erased_in_a_name_saved_leaves_it_to_an_undo(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        panel = window._navigation.layers_panel
        item = panel.topLevelItem(0)
        assert item is not None
        panel.editItem(item, NAME)
        editor = panel.viewport().findChild(QLineEdit)
        assert editor is not None and editor.hasFocus()
        label = editor.text()
        editor.selectAll()
        QTest.keyClicks(editor, "Mon nom")
        assert window.save_to(tmp_path / "film.bdstyler")
        QTest.keyClick(editor, Qt.Key.Key_X)
        QTest.keyClick(editor, Qt.Key.Key_Backspace)  # the line holds the name written again
        stack = window.document.undo_stack
        stack.undo()
        QApplication.processEvents()
        assert editor.text() == label
        window.current_view().setFocus()
        QApplication.processEvents()
        assert stack.canRedo() and stack.count() == 1

    def test_an_erased_name_is_not_written_again_over_an_undo(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        doc = window.document
        menu = doc.project.menus[0]
        titre = next(e for e in menu.elements if e.name == "titre")
        layer_ops.rename_element(doc, menu.id, titre.id, titre.text)  # named as its text
        QApplication.processEvents()
        panel = window._navigation.layers_panel
        item = panel.element_item(titre.id)
        panel.setCurrentItem(item, NAME)
        panel.editItem(item, NAME)
        editor = panel.viewport().findChild(QLineEdit)
        assert editor is not None and editor.hasFocus()
        editor.selectAll()
        QTest.keyClick(editor, Qt.Key.Key_Delete)  # no name: the row still shows the text
        assert window.save_to(tmp_path / "film.bdstyler")
        stack = doc.undo_stack
        stack.undo()
        QApplication.processEvents()
        assert titre.name == titre.text
        assert window.save_to(tmp_path / "film.bdstyler")
        window.current_view().setFocus()
        QApplication.processEvents()
        assert titre.name == titre.text and stack.canRedo() and stack.count() == 2

    @pytest.mark.parametrize("change", ["element added", "element brought to front"])
    def test_an_undo_that_rebuilds_the_layers_drops_the_name_typed(
        self, change: str, window: MainWindow
    ) -> None:
        """Written once the rows are made again, the name would drop the step to redo."""
        doc = window.document
        menu = doc.project.menus[0]
        if change == "element added":
            window.add_element(ElementKind.SHAPE)
        else:
            ops.reorder_elements(doc, menu.id, [menu.elements[0].id], "front")
        QApplication.processEvents()
        panel = window._navigation.layers_panel
        play = next(e for e in menu.elements if getattr(e, "label", "") == "Lire le film")
        item = panel.element_item(play.id)
        panel.setCurrentItem(item, NAME)  # as a double-click does: clearing the rows writes it
        panel.editItem(item, NAME)
        editor = panel.viewport().findChild(QLineEdit)
        assert editor is not None and editor.hasFocus()
        editor.selectAll()
        QTest.keyClicks(editor, "Mon nom")

        QTest.mouseClick(window._header.undo_button, Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        window.current_view().setFocus()
        QApplication.processEvents()
        assert menu.get_element(play.id).name == ""
        assert doc.undo_stack.canRedo() and doc.undo_stack.index() == 0

    def test_the_former_name_typed_again_after_an_undo_is_written(self, window: MainWindow) -> None:
        doc = window.document
        menu = doc.project.menus[0]
        titre = next(e for e in menu.elements if e.name == "titre")
        layer_ops.rename_element(doc, menu.id, titre.id, "Intro")
        QApplication.processEvents()
        panel = window._navigation.layers_panel
        item = panel.element_item(titre.id)
        panel.setCurrentItem(item, NAME)
        panel.editItem(item, NAME)
        editor = panel.viewport().findChild(QLineEdit)
        assert editor is not None and editor.hasFocus()
        editor.selectAll()
        QTest.keyClicks(editor, "Other")
        doc.undo_stack.undo()  # the Undo button takes no focus: the line stays open
        QApplication.processEvents()
        assert titre.name == "titre" and editor.text() == "Other"
        editor.selectAll()
        QTest.keyClicks(editor, "Intro")
        QTest.keyClick(editor, Qt.Key.Key_Return)
        QApplication.processEvents()
        assert titre.name == "Intro"

    def test_typing_taken_back_in_the_line_after_an_undo_writes_nothing(
        self, window: MainWindow
    ) -> None:
        doc = window.document
        menu = doc.project.menus[0]
        titre = next(e for e in menu.elements if e.name == "titre")
        layer_ops.rename_element(doc, menu.id, titre.id, "Intro")
        QApplication.processEvents()
        panel = window._navigation.layers_panel
        item = panel.element_item(titre.id)
        panel.setCurrentItem(item, NAME)
        panel.editItem(item, NAME)
        editor = panel.viewport().findChild(QLineEdit)
        assert editor is not None and editor.hasFocus()
        editor.selectAll()
        QTest.keyClicks(editor, "Other")
        doc.undo_stack.undo()  # the Undo button takes no focus: the line stays open
        QApplication.processEvents()
        QTest.keyClick(editor, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        assert editor.text() == "Intro"  # the line's own undo
        QTest.keyClick(editor, Qt.Key.Key_Return)
        QApplication.processEvents()
        assert titre.name == "titre" and doc.undo_stack.canRedo()

    def test_a_name_typed_is_written_when_the_last_redo_brings_another_menu(
        self, window: MainWindow
    ) -> None:
        doc = window.document
        menu = doc.project.menus[0]
        window.new_menu()
        QApplication.processEvents()
        doc.undo_stack.undo()
        QApplication.processEvents()
        play = next(e for e in menu.elements if getattr(e, "label", "") == "Lire le film")
        panel = window._navigation.layers_panel
        item = panel.element_item(play.id)
        panel.setCurrentItem(item, NAME)
        panel.editItem(item, NAME)
        editor = panel.viewport().findChild(QLineEdit)
        assert editor is not None and editor.hasFocus()
        editor.selectAll()
        QTest.keyClicks(editor, "Mon nom")

        doc.undo_stack.redo()  # the Redo button takes no focus either
        QApplication.processEvents()
        scene = window.current_scene()
        assert scene is not None and scene.menu_id != menu.id
        assert play.name == "Mon nom" and len(doc.project.menus) > 1
        assert not doc.undo_stack.canRedo()

    def test_the_card_of_the_blu_ray_check_says_ready_or_what_blocks_the_disc(
        self, window: MainWindow
    ) -> None:
        props = window._props
        card, status = (
            props.findChild(QFrame, "discCheck"),
            props.findChild(QLabel, "discCheckText"),
        )
        assert card is not None and status is not None
        props.set_disc_check("")
        assert status.text() == tr("Vérification Blu-ray : prêt")
        assert card.property("state") == "ready" and card.toolTip() == ""
        props.set_disc_check("Aucune vidéo sur le disque.")
        assert status.text() == tr("Vérification Blu-ray : à corriger")
        assert card.property("state") == "warning" and "Aucune vidéo" in card.toolTip()
        told: list[tuple[str, str]] = []
        window.show_information = lambda title, text: told.append((title, text))
        button_of(
            props, tr("Détails ›")
        ).click()  # the window lists what keeps the disc from being made
        [(title, text)] = told
        assert title == tr("Vérification Blu-ray")
        assert tr("Le disque peut être compilé.") in text or "✗" in text

    def test_the_card_of_the_blu_ray_check_waits_for_a_first_title(
        self, window: MainWindow
    ) -> None:
        props = window._props
        card, status = (
            props.findChild(QFrame, "discCheck"),
            props.findChild(QLabel, "discCheckText"),
        )
        assert card is not None and status is not None
        titles = window.document.project.titles
        kept, titles[:] = list(titles), []
        props.set_disc_check("Aucune vidéo sur le disque.")
        assert status.text() == tr("Vérification Blu-ray : aucun titre pour l'instant")
        assert card.property("state") == "empty" and "Aucune vidéo" in card.toolTip()
        titles[:] = kept
        props.set_disc_check("Aucune vidéo sur le disque.")
        assert card.property("state") == "warning"


class TestStatusAndTitleBar:
    def test_a_message_is_read_whole_under_the_pointer(self, window: MainWindow) -> None:
        status = window.statusBar()
        message = "<b>Film</b> : une longue phrase, que la barre coupe là où la place manque."
        status.showMessage(message)
        assert status.currentMessage() == message  # never cut for the tooltip
        assert status.toolTip().startswith("<qt>") and "&lt;b&gt;Film" in status.toolTip()
        status.clearMessage()
        assert status.toolTip() == ""

    def test_the_zoom_of_the_status_bar(self, window: MainWindow) -> None:
        window._zoom_controls.slider.setValue(slider_position(0.5))
        view = window.current_view()
        assert view is not None and view.zoom == pytest.approx(0.5, rel=0.02)
        assert "50" in window._zoom_label.text()
        assert window.act_zoom_100 in view_button(window).menu().actions()
        window.act_zoom_100.trigger()
        assert view.zoom == pytest.approx(1.0) and "100" in window._zoom_label.text()

    def test_the_two_modes(self, window: MainWindow) -> None:
        modes = window._header.modes.buttons
        edit, simulation = modes["edit"], modes["simulation"]
        assert window.act_edit_view.isChecked()
        simulation.click()
        assert window.act_simulation.isChecked() and not window.act_edit_view.isChecked()
        edit.click()
        assert not window.act_simulation.isChecked() and window.act_edit_view.isChecked()
        edit.click()  # stays: one mode or the other
        assert window.act_edit_view.isChecked()

    def test_the_status_bar_does_not_repeat_the_choice_of_the_mode(
        self, window: MainWindow
    ) -> None:
        """The title bar holds it; the status bar had a second pair of buttons."""
        shown = {button.defaultAction() for button in window.statusBar().findChildren(QToolButton)}
        assert window.act_edit_view not in shown and window.act_simulation not in shown

    def test_the_title_bar_names_the_project(self, window: MainWindow, tmp_path: Path) -> None:
        header = window._header
        assert header.name_label.text() == f"BDStyler — {window.document.display_name()}"
        assert header.state_label.text() == "Pas encore enregistré"
        window.new_menu()
        assert header.state_label.text() == "Modifications non enregistrées"
        assert window.save_to(tmp_path / "Nouveau.bdstyler")
        assert header.name_label.text() == f"BDStyler — {window.document.display_name()}"
        assert "Nouveau" in header.name_label.text()
        assert header.state_label.text() == "Enregistré"

    def test_the_title_bar_does_not_repeat_the_system_one(self, window: MainWindow) -> None:
        """Under the title bar of the system (Linux, macOS), which names the project and shows
        the icon, the bar shows neither again. Narrow, it gives up the state of the project as
        the title bar of BDStyler does: the line was cut there to a lone "…".
        """
        header = window._header
        assert not window.has_custom_chrome()
        assert header.name_label.isHidden() and header.badge.isHidden()
        for width in (1600, 960):  # the two sizes of the bar: none shows them again
            window.resize(width, 700)
            QApplication.processEvents()
            assert header.name_label.isHidden() and header.badge.isHidden()
        assert header.width() <= 1000 and header.state_label.isHidden()
        assert header.modified_pill.isHidden()  # nothing changed yet
        window.new_menu()  # a change that is not saved
        assert header.modified_pill.isVisible() and header.state_label.isHidden()
        window.resize(1600, 700)
        QApplication.processEvents()
        assert header.modified_pill.isHidden() and header.state_label.isVisible()
        window.resize(960, 700)
        QApplication.processEvents()
        header.set_custom_chrome(True)
        assert header.name_label.isVisible() and header.badge.isVisible()
        assert header.state_label.isHidden()
        window.open_backstage()
        assert header.state_label.isVisible()  # "File view & templates"
        window.close_backstage()
        assert header.state_label.isHidden()

    def test_a_narrow_title_bar_keeps_the_name_and_says_that_it_changed(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        """Where the state gives way, a mark still tells that changes are not saved; where the
        name would be cut, the name of the project comes before that of BDStyler, and the search
        takes a shorter prompt rather than a cut one.
        """
        header = window._header
        header.set_custom_chrome(True)
        window.document.apply_project_field("name", "Les vacances d'été à la montagne")
        window.new_menu()  # a change that is not saved
        name = f"BDStyler — {window.document.display_name()}"
        window.resize(1920, 850)  # room for the whole prompt of the search, in any font
        QApplication.processEvents()
        assert header.modified_pill.isHidden() and header.state_label.isVisible()
        assert header.search.placeholderText() == alt_q("Rechercher une commande (Alt+Q)")
        window.resize(960, 700)
        QApplication.processEvents()
        assert header.state_label.isHidden() and header.modified_pill.isVisible()
        assert header.modified_pill.accessibleName() == "Modifications non enregistrées"
        assert header.name_label.text() == name  # the whole of it, painted short
        assert QLabel.text(header.name_label).startswith("Les vac")
        assert header.search.placeholderText() == alt_q("Rechercher (Alt+Q)")
        assert window.save_to(tmp_path / "vacances.bdstyler")
        assert header.modified_pill.isHidden()

    @pytest.mark.parametrize("custom", [True, False], ids=["its title bar", "the system's"])
    def test_the_mark_of_changes_does_not_widen_the_window(
        self, window: MainWindow, custom: bool
    ) -> None:
        """Shown in a narrow window, it asked for room that the box of the names did not have: a
        window at its narrowest grew by itself at the first change. Nor do the commands after it
        move.
        """
        header = window._header
        header.set_custom_chrome(custom)
        window.resize(300, 700)  # the narrowest the window can be
        for _ in range(3):
            QApplication.processEvents()
        assert header.modified_pill.isHidden()
        width, least = window.width(), window.minimumSizeHint().width()
        place = header.file_button.pos()
        window.new_menu()  # a change that is not saved
        for _ in range(3):
            QApplication.processEvents()
        assert header.modified_pill.isVisible()
        assert header.modified_pill.width() == header.modified_pill.sizeHint().width()  # whole
        assert (window.width(), window.minimumSizeHint().width()) == (width, least)
        assert header.file_button.pos() == place

    def test_a_round_trip_through_the_file_view_does_not_widen_the_window(
        self, window: MainWindow
    ) -> None:
        """The commands of the editor were shown while the search of the templates still was:
        under the title bar of the system, a narrow window grew to hold both, and stayed so.
        """
        header = window._header
        header.set_custom_chrome(False)
        window.resize(300, 700)  # the narrowest the window can be
        for _ in range(3):
            QApplication.processEvents()
        width = window.width()
        window.act_new.trigger()
        for _ in range(3):
            QApplication.processEvents()
        assert header.template_search.isVisible() and header.file_button.isHidden()
        header.back_button.click()
        for _ in range(3):
            QApplication.processEvents()
        assert header.file_button.isVisible() and header.template_search.isHidden()
        assert window.width() == width

    def test_the_box_of_undo_and_redo_is_as_high_as_its_buttons(self, window: MainWindow) -> None:
        """A layout stretched it to the height of the bar: a frame of 64 px around two icons."""
        header = window._header
        box = header.history_box
        assert box.height() == box.sizeHint().height() < header.height() - 10
        top = box.mapTo(header, box.rect().topLeft()).y()
        assert abs(top - (header.height() - box.height() - top)) <= 1  # in the middle

    def test_the_search_fields_give_way_when_the_window_narrows(self, window: MainWindow) -> None:
        """A field of a fixed width made the window as wide as its placeholder asked, in French
        or in German, where the window is the widest. It shrinks before the bar asks for more,
        and takes the room back, up to the width its placeholder wants.
        """
        header = window._header
        for field in (header.search, header.template_search):
            assert field.minimumWidth() <= 150 < field.maximumWidth()
        window.resize(1400, 850)
        QApplication.processEvents()
        assert header.search.width() == header.search.maximumWidth()
        window.resize(300, 700)  # the narrowest the window can be
        for _ in range(3):
            QApplication.processEvents()
        assert header.search.minimumWidth() <= header.search.width() < header.search.maximumWidth()

    def test_the_prompt_of_the_search_is_never_cut(self, window: MainWindow) -> None:
        """In the narrowest window, the field holds neither prompt: it says its keys alone."""
        window._header.set_custom_chrome(True)
        search = window._header.search
        said = []
        for width in (1920, 960, 300):
            window.resize(width, 700)
            for _ in range(3):
                QApplication.processEvents()
            said.append(search.placeholderText())
            room = search.width() - FIELD_MARGINS
            assert search.fontMetrics().horizontalAdvance(search.placeholderText()) <= room
        assert said == [search.prompt, alt_q("Rechercher (Alt+Q)"), alt_q("Alt+Q")]

    def test_over_the_file_view_it_offers_the_way_back(self, window: MainWindow) -> None:
        header = window._header
        backstage = window._backstage
        assert backstage is not None
        hidden = (header.file_button, header.save_button, header.history_box, header.modes)
        window.open_backstage()
        assert header.back_button.isVisible()
        assert header.state_label.text() == "Espace Fichier & modèles"
        assert not any(widget.isVisible() for widget in (*hidden, header.search))
        assert not header.template_search.isVisible()
        backstage.page_buttons[NEW].click()
        assert header.template_search.isVisible()
        series = next(t for t in templates() if t.key == "series")
        header.template_search.setText(series.name)
        row = backstage.gallery.values().index("series")
        assert not backstage.gallery.item(row).isHidden()
        assert any(backstage.gallery.item(r).isHidden() for r in range(backstage.gallery.count()))
        header.back_button.click()
        assert not window._backstage_open() and not header.back_button.isVisible()
        assert all(widget.isVisible() for widget in (*hidden, header.search))
        assert not header.template_search.isVisible() and header.template_search.text() == ""

    def test_the_search_finds_and_runs_a_command(self, window: MainWindow) -> None:
        search = window._header.search
        names = search.search("grille")
        assert names[0] == "Grille"
        search.run(names[0])
        QApplication.processEvents()
        assert window.act_grid.isChecked()
        assert search.search("sécurite") == search.search("securité") != []  # accents ignored
        assert "Coller" not in search.search("coller")  # nothing to paste: left out
        assert search.search("   ") == []

    def test_the_results_show_shortcuts_and_marks(self, window: MainWindow) -> None:
        """The names stay in line: a command to check has a check where it is on, else an empty
        place as wide, and the shortcut stands at the right of the line.
        """
        search = window._header.search
        assert search.search("grille")[0] == "Grille"
        results = search.completer().popup().model()
        shortcuts = {
            results.index(row, 0).data(): results.index(row, 0).data(commands_module._KEYS)
            for row in range(results.rowCount())
        }
        keys = window.act_grid.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        assert shortcuts["Grille"] == keys != ""

        def drawn(name: str) -> QImage:
            search.search(name)
            icon = results.index(0, 0).data(Qt.ItemDataRole.DecorationRole)
            assert isinstance(icon, QIcon) and not icon.isNull()
            return icon.pixmap(16, 16).toImage()

        unchecked = drawn("grille")
        assert not window.act_grid.isChecked()
        assert all(unchecked.pixelColor(x, y).alpha() == 0 for x in range(16) for y in range(16))
        assert window.act_snap.isChecked()
        checked = drawn("magnétisme")
        assert any(checked.pixelColor(x, y).alpha() for x in range(16) for y in range(16))

    def test_a_search_that_finds_nothing_says_so(self, window: MainWindow) -> None:
        search = window._header.search
        search.setFocus()
        QTest.keyClicks(search, "zzzz")
        popup = search.completer().popup()
        results = popup.model()
        assert popup.isVisible() and results.rowCount() == 1
        assert results.index(0, 0).data() == "Aucune commande disponible"
        assert results.flags(results.index(0, 0)) == Qt.ItemFlag.NoItemFlags
        assert search.search("zzzz") == []  # not a command: nothing to run
        QTest.keyClick(popup, Qt.Key.Key_Down)
        QTest.keyClick(popup, Qt.Key.Key_Return)
        QApplication.processEvents()
        assert search.text() == "zzzz"
        assert search.search("") == [] and results.rowCount() == 0

    def test_the_list_of_results_grows_and_ends_with_the_field(self, qapp: QApplication) -> None:
        """A shortcut at the right of a long name needs more than the width of the field, which
        is at the right of the window: the list grows to the left.
        """
        action = QAction("Une commande au nom bien plus long que ne l'est le champ de recherche")
        action.setShortcut("Ctrl+Shift+Alt+F12")
        search = CommandSearch(lambda: [action])
        search.resize(200, 30)
        search.move(300, 100)
        search.show()
        search.setFocus()
        QTest.keyClicks(search, "commande")
        popup = search.completer().popup()
        qapp.processEvents()
        assert popup.isVisible() and popup.width() > search.width()
        screen = search.screen().availableGeometry()
        right = search.mapToGlobal(QPoint(search.width(), 0)).x()
        assert popup.geometry().right() + 1 == min(right, screen.x() + screen.width())
        popup.hide()
        search.close()

    def test_the_prompt_writes_the_keys_as_the_system_does(
        self, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A Mac writes "Alt+Q" as "⌥Q", in the prompt as in its menu bar."""

        class Mac(QKeySequence):
            def toString(self, *_args: object) -> str:
                return "⌥Q"

        monkeypatch.setattr(commands_module, "QKeySequence", Mac)
        search = CommandSearch(list)
        assert search.prompt == "Rechercher une commande (⌥Q)"
        assert search.placeholderText() == search.prompt

    def test_the_results_stay_in_line_checked_or_not(self, window: MainWindow) -> None:
        """A command without an icon and not checked has an empty place of 16 pixels, the
        others had a larger icon: its name stood further left, on a row less high, and the
        list was then too short for its last one, cut under a scroll bar.
        """
        window.show()
        search = window._header.search
        search.setFocus()
        QTest.keyClicks(search, "grille")
        QApplication.processEvents()
        popup = search.completer().popup()
        rows = popup.model().rowCount()
        assert popup.isVisible() and rows >= 2
        places, heights = set(), set()
        for row in range(rows):
            option = QStyleOptionViewItem()
            popup.initViewItemOption(option)
            popup.itemDelegate().initStyleOption(option, popup.model().index(row, 0))
            text = popup.style().subElementRect(
                QStyle.SubElement.SE_ItemViewItemText, option, popup
            )
            places.add(text.left())
            heights.add(popup.sizeHintForRow(row))
        assert (len(places), len(heights)) == (1, 1), (places, heights)
        assert not popup.verticalScrollBar().isVisible()
        popup.hide()

    @pytest.mark.parametrize("way", ["enter", "arrows and enter", "click"])
    def test_a_command_chosen_in_the_list_runs_once(self, window: MainWindow, way: str) -> None:
        """Enter on a result that the arrows chose reached the field and the list, which both
        ran it: "New menu" added two menus, "Grid" turned itself on and off (the search of 1.x
        has the same code).
        """
        search = window._header.search
        menus = len(window.document.project.menus)
        search.setFocus()
        QTest.keyClicks(search, "nouveau menu")
        popup = search.completer().popup()
        assert popup.isVisible()
        if way == "enter":
            QTest.keyClick(search, Qt.Key.Key_Return)
        elif way == "arrows and enter":
            QTest.keyClick(popup, Qt.Key.Key_Down)
            QTest.keyClick(popup, Qt.Key.Key_Return)
        else:
            spot = popup.visualRect(popup.model().index(0, 0)).center()
            QTest.mouseClick(popup.viewport(), Qt.MouseButton.LeftButton, pos=spot)
        QApplication.processEvents()  # the command runs once the list is closed
        assert len(window.document.project.menus) == menus + 1
        assert search.text() == ""

    def test_alt_q_goes_to_the_search(self, window: MainWindow) -> None:
        window.open_backstage()
        window.act_search.trigger()
        assert not window._backstage_open()
        assert window.focusWidget() is window._header.search


class TestTheRightClickMenu:
    def test_the_menus_and_titles_say_their_keys(self, window: MainWindow) -> None:
        """The lists took F2, Delete, Ctrl+D and Ctrl with an arrow, which their right click did
        not tell.
        """
        project = window.document.project

        def keys(kind: str, identifier: str) -> dict[str, str]:
            menu = QMenu()
            fill_context_menu(menu, window._navigation, window.document, kind, identifier)
            return {
                action.text(): action.shortcut().toString()
                for action in menu.actions()
                if not action.shortcut().isEmpty() and action.isShortcutVisibleInContextMenu()
            }

        assert keys("menu", project.menus[0].id) == {
            "Renommer…": "F2",
            "Dupliquer": "Ctrl+D",
            "Monter": "Ctrl+Up",
            "Descendre": "Ctrl+Down",
            "Supprimer": "Del",
        }
        assert keys("title", project.titles[0].id) == {"Renommer…": "F2", "Supprimer": "Del"}

    def test_the_layers_offer_the_commands_of_the_canvas(self, window: MainWindow) -> None:
        """A layer had no right click: the commands on the elements were the canvas's alone."""
        view, scene = window.current_view(), window.current_scene()
        assert view is not None and scene is not None
        canvas = window.context_menu(view, QPoint(0, 0))
        layers = window.layers_context_menu()
        assert canvas is not None and layers is not None

        def entries(menu: QMenu) -> list[QAction | None]:  # None: a separator
            return [None if action.isSeparator() else action for action in menu.actions()]

        assert entries(layers) == entries(canvas)
        assert window.act_duplicate in layers.actions() and window.act_group in layers.actions()
        # The right click reaches it: the panel asks for the menu where it was clicked.
        navigation = window._navigation
        panel = navigation.layers_panel
        assert navigation.receivers("2layersMenuRequested(QPoint)") == 1  # the window answers
        navigation.layersMenuRequested.disconnect(window._on_layers_menu_requested)  # no exec()
        asked: list[QPoint] = []
        navigation.layersMenuRequested.connect(asked.append)
        panel.customContextMenuRequested.emit(QPoint(10, 10))
        assert asked == [panel.viewport().mapToGlobal(QPoint(10, 10))]
        window._view_settings.simulation = True  # played, not edited: no menu
        assert window.layers_context_menu() is None

    def test_the_right_click_hides_and_locks_and_brings_back(self, window: MainWindow) -> None:
        """A hidden element cannot be chosen on the canvas: showing it again took the eye of
        its layer, or Undo.
        """
        scene = window.current_scene()
        assert scene is not None
        shown = scene.menu()
        assert shown is not None
        element_id = shown.elements[-1].id
        words = ("Masquer", "Afficher", "Verrouiller", "Déverrouiller")

        def entries() -> dict[str, QAction]:
            menu = window.layers_context_menu()
            assert menu is not None
            offered = [a for a in menu.actions() if a.text() in words and a.isVisible()]
            return {action.text(): action for action in offered if action.isEnabled()}

        def flags() -> tuple[bool, bool]:
            menu = window.document.project.get_menu(shown.id)
            element = menu.get_element(element_id)
            assert element is not None
            return element.visible, element.locked

        scene.select_ids([])
        window._navigation.layers_panel.flush()
        assert entries() == {}  # nothing chosen
        scene.select_ids([element_id])
        assert list(entries()) == ["Masquer", "Verrouiller"]
        entries()["Masquer"].trigger()
        panel = window._navigation.layers_panel
        panel.flush()
        assert flags() == (False, False) and scene.selected_ids() == []
        row = panel.element_item(element_id)
        assert row is not None
        panel.setCurrentItem(row)  # as a click on its layer does
        assert list(entries()) == ["Afficher", "Verrouiller"]
        entries()["Verrouiller"].trigger()
        panel.flush()
        row = panel.element_item(element_id)
        assert row is not None and row.isSelected()
        entries()["Afficher"].trigger()
        assert flags() == (True, True) and scene.selected_ids() == [element_id]
        assert list(entries()) == ["Masquer", "Déverrouiller"]
        entries()["Déverrouiller"].trigger()
        assert flags() == (True, False)

    def test_the_heading_of_the_layers_holds_the_buttons_that_duplicate_and_delete(
        self, window: MainWindow
    ) -> None:
        navigation = window._navigation
        duplicate, delete = navigation.layer_tools
        assert duplicate.defaultAction() is window.act_duplicate
        assert delete.defaultAction() is window.act_delete
        tools = navigation._layers_heading.tools
        order = [tools.itemAt(i).widget() for i in range(tools.count())]
        assert order[1:] == [duplicate, delete, navigation.filter_button]  # the filter last
        scene = window.current_scene()
        assert scene is not None
        menu = window.document.project.menus[0]
        scene.select_ids([])
        assert not duplicate.isEnabled() and not delete.isEnabled()
        scene.select_ids(["btn-play"])
        elements = len(menu.elements)
        assert duplicate.isEnabled() and delete.isEnabled()
        duplicate.click()
        assert len(menu.elements) == elements + 1
        delete.click()  # the copy is the selection now
        assert len(menu.elements) == elements
        assert "btn-play" in {element.id for element in menu.elements}

    def test_once_closed_it_leaves_the_toolbar_whole(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The menu of a right click held the Align menu; deleting it after use made PySide void
        the Python object of that menu's action, which the "Aligner" button kept: from then on,
        every change of the selection raised an error (seen in 1.0.0rc2).
        """
        errors: list[BaseException] = []
        monkeypatch.setattr(sys, "excepthook", lambda kind, error, trace: errors.append(error))
        view, scene = window.current_view(), window.current_scene()
        assert view is not None and scene is not None
        held = window._align_menu.menuAction()
        aligner = window._toolbar.buttons["Aligner"]
        assert aligner.defaultAction() is held
        menu = window.context_menu(view, QPoint(0, 0))
        assert menu is not None and held in menu.actions()
        shiboken6.delete(menu)  # as its deleteLater() does once closed
        assert shiboken6.isValid(held)
        scene.select_ids(["btn-play"])  # each enables or disables Align
        scene.select_ids([])
        assert errors == []
        assert aligner.toolTip().startswith("<b>Aligner</b>")


class TestMainColor:
    @pytest.mark.parametrize(
        ("accent", "green"),
        [
            ("blue", False),
            ("pink", False),
            ("graphite", False),
            ("#ffd400", False),
            ("red", True),
            ("orange", True),
            ("#f59e0b", True),
        ],
    )
    def test_a_fitting_disc_is_not_painted_as_an_alert(self, accent: str, green: bool) -> None:
        colors = tokens.theme(accent)
        assert tokens.fits_color(colors) == (colors.success if green else colors.accent)

    @pytest.mark.parametrize(
        "accent", [*ACCENT_COLORS, "#000000", "#ffffff", "#ffd400", "#00ff7f", "#7f7f7f"]
    )
    def test_what_the_color_carries_stays_readable(self, accent: str) -> None:
        colors = tokens.theme(accent)
        contrast = tokens.contrast
        assert contrast(colors.accent, colors.panel) >= 3  # marks of selection, focus
        assert contrast(colors.accent, colors.toolbar) >= 3
        assert contrast(colors.accent_text, colors.accent_strong) >= 4.5  # primary buttons
        assert contrast(colors.accent_text, colors.accent) >= 3  # white on the main color
        assert contrast(colors.link, colors.panel) >= 4.5
        assert contrast(colors.text, colors.header) >= 6.9
        assert contrast(colors.text, colors.accent_soft) >= 4.5  # the chosen item of a list
        assert contrast(colors.text, colors.hover) >= 4.5

    def test_the_default_color_keeps_the_colors_drawn_for_it(self) -> None:
        assert DEFAULT_ACCENT == "blue" and tokens.theme("blue") is tokens.DARK

    def test_choosing_a_color_repaints_the_window_and_keeps_it(
        self, qapp: QApplication, window: MainWindow, store: SettingsStore
    ) -> None:
        assert window.accent_actions["blue"].isChecked()
        window.accent_actions["green"].trigger()
        theme = tokens.theme("green")
        assert tokens.current() == theme
        assert window.palette().color(QPalette.ColorRole.Highlight).name() == theme.accent_strong
        assert theme.accent_strong in qapp.styleSheet()
        assert read_settings(store.path).accent == "green"
        assert [key for key, a in window.accent_actions.items() if a.isChecked()] == ["green"]
        view = window.current_view()
        assert view is not None  # the editor keeps its dark ground
        for widget in (view, view.viewport()):
            assert widget.palette().color(QPalette.ColorRole.Base).name() == theme.canvas

    def test_choosing_a_color_changes_the_chosen_mode_of_the_bar_as_well(
        self, window: MainWindow
    ) -> None:
        """The chosen mode is filled with the main color: with a style sheet of its own, which the
        one of the application did not reach, it kept the old color until the next start.
        """
        chosen = window._header.modes.buttons["edit"]

        def filled(color: str) -> int:
            image = chosen.grab().toImage()
            return near(image, color, (0, 0, image.width(), image.height()), within=6)

        assert filled(tokens.DARK.accent_strong) > 100
        window.accent_actions["green"].trigger()
        assert filled(tokens.theme("green").accent_strong) > 100
        assert filled(tokens.DARK.accent_strong) == 0

    def test_a_color_of_ones_own(self, window: MainWindow, store: SettingsStore) -> None:
        asked: list[str] = []

        def pick(initial: str) -> str | None:
            asked.append(initial)
            return "#8040c0" if len(asked) == 1 else None

        window.pick_color = pick
        window.act_choose_accent.trigger()
        assert asked == ["blue"] and read_settings(store.path).accent == "#8040c0"
        assert not any(action.isChecked() for action in window.accent_actions.values())
        window.act_choose_accent.trigger()  # given up: the color stays
        assert asked == ["blue", "#8040c0"] and store.settings.accent == "#8040c0"

    def test_the_colors_are_offered_in_the_list_of_the_view(self, window: MainWindow) -> None:
        assert window.act_accent in view_button(window).menu().actions()
        listed = window.act_accent.menu().actions()
        assert [action for action in listed if not action.isSeparator()] == [
            *window.accent_actions.values(),
            window.act_choose_accent,
        ]

    def test_a_chosen_color_is_there_at_the_next_start(
        self, qapp: QApplication, sample_project: Project, store: SettingsStore
    ) -> None:
        store.set_accent("purple")
        window = make_window(sample_project, store)
        assert tokens.theme("purple").accent_strong in qapp.styleSheet()
        assert window.accent_actions["purple"].isChecked()

    def test_the_preferences_change_it_at_once(
        self, qapp: QApplication, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        dialog_class = partial(PreferencesDialog, inspect=lambda folder: [])  # no ffmpeg run
        monkeypatch.setattr(main_window_module, "PreferencesDialog", dialog_class)
        dialog = window.edit_preferences()
        assert isinstance(dialog, PreferencesDialog)
        dialog.accent_picker.swatches["red"].click()
        dialog.accept()
        assert tokens.theme("red").accent_strong in qapp.styleSheet()
        assert window.accent_actions["red"].isChecked()


def near(image: QImage, color: str, region: tuple[int, int, int, int], within: int = 40) -> int:
    """How many pixels of ``region`` (left, top, right, bottom) are close to ``color``."""
    wanted = QColor(color)
    left, top, right, bottom = region
    count = 0
    for x in range(left, right):
        for y in range(top, bottom):
            pixel = image.pixelColor(x, y)
            distance = (
                abs(pixel.red() - wanted.red())
                + abs(pixel.green() - wanted.green())
                + abs(pixel.blue() - wanted.blue())
            )
            count += distance <= within
    return count


def drawn(
    image: QImage, over: str, region: tuple[int, int, int, int], *, blue: bool = False
) -> int:
    """How many pixels of ``region`` are drawn on a ground of the color ``over``: those that are
    not of it, or with ``blue`` those that lean to blue (the main color of the interface).
    """
    ground = QColor(over)
    left, top, right, bottom = region
    count = 0
    for x in range(left, right):
        for y in range(top, bottom):
            pixel = image.pixelColor(x, y)
            if blue:
                count += pixel.blue() - pixel.red() >= 60
            else:
                count += abs(pixel.lightness() - ground.lightness()) >= 40
    return count


def best_overlap(image: QImage, sample: QImage, region: tuple[int, int, int, int]) -> float:
    """How much of the strokes of ``sample`` (the share of its opaque pixels) ``image`` shows
    drawn, with the sample put at the best place of ``region`` (left, top, right, bottom).
    """
    strong = [
        (x, y)
        for x in range(sample.width())
        for y in range(sample.height())
        if sample.pixelColor(x, y).alpha() >= 200
    ]
    left, top, right, bottom = region
    best = 0
    for dx in range(left, right - sample.width() + 1):
        for dy in range(top, bottom - sample.height() + 1):
            best = max(
                best, sum(image.pixelColor(dx + x, dy + y).lightness() >= 120 for x, y in strong)
            )
    return best / len(strong)


class TestControls:
    """What the style sheet draws of the controls that Qt would otherwise draw itself."""

    @pytest.fixture(autouse=True)
    def dressed(self, qapp: QApplication) -> None:
        design_theme.apply(qapp, tokens.DARK)  # no window yet: the interface is not dressed

    def test_a_disabled_slider_is_not_drawn_as_an_enabled_one(self, qapp: QApplication) -> None:
        colors = tokens.current()
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(80)
        slider.resize(200, 24)
        middle = slider.height() // 2
        before = (50, middle - 1, 51, middle + 1)  # the groove before the handle
        enabled = slider.grab().toImage()
        assert near(enabled, colors.accent, before, within=12) > 0
        slider.setEnabled(False)
        disabled = slider.grab().toImage()
        assert near(disabled, colors.accent, before, within=12) == 0
        assert near(disabled, colors.disabled, before, within=12) > 0
        handle = (150, middle - 3, 160, middle + 3)  # the handle, at four fifths
        assert near(enabled, colors.text, handle, within=12) > 0
        assert near(disabled, colors.text, handle, within=12) == 0

    def test_a_list_leaves_its_width_to_the_text_it_shows(self, qapp: QApplication) -> None:
        """The arrow takes its own 22 px out of the text; a padding as wide again left 144 of
        the 200 px of a field of the inspector for its words.
        """
        combo = QComboBox()
        combo.addItems(["Automatique (selon la source)", "Copie sans réencodage"])
        combo.setFixedWidth(200)
        combo.show()
        qapp.processEvents()
        option = QStyleOptionComboBox()
        combo.initStyleOption(option)
        field = combo.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox,
            option,
            QStyle.SubControl.SC_ComboBoxEditField,
            combo,
        )
        assert field.width() >= 160
        combo.close()

    def test_a_checked_entry_of_a_menu_has_the_check_mark_of_the_interface(
        self, qapp: QApplication
    ) -> None:
        """Qt drew a bitmap of its own, of a few pixels with jagged edges: the mark is now the
        check of the icons, in the color of the text.
        """
        colors = tokens.current()
        menu = QMenu()
        group = QActionGroup(menu)
        checked, plain = menu.addAction("Oui"), menu.addAction("Non")
        for action in (checked, plain):
            action.setCheckable(True)
            group.addAction(action)
        checked.setChecked(True)
        menu.ensurePolished()
        menu.resize(menu.sizeHint())
        image = menu.grab().toImage()

        def mark(action: QAction) -> int:
            row = menu.actionGeometry(action)
            return drawn(
                image, colors.control, (row.left() + 4, row.top(), row.left() + 24, row.bottom())
            )

        assert mark(checked) >= 15 and mark(plain) == 0
        row = menu.actionGeometry(checked)
        sample = icons.pixmap("check", colors.text, 14).toImage()
        region = (row.left() + 2, row.top(), row.left() + 28, row.bottom())
        assert best_overlap(image, sample, region) >= 0.9

    def test_the_menu_of_the_burn_button_is_written_as_any_menu(self, window: MainWindow) -> None:
        """A style sheet set on the button without a selector reached its menu as well, which was
        then bold and as far from its edges as the words of the button.
        """
        bar = window._toolbar
        menu = bar.burn_button.menu()
        plain = QMenu()
        plain.addActions(menu.actions())
        for widget in (menu, plain, bar.compile_button, bar.burn_button):
            widget.ensurePolished()
        assert menu.font().weight() == plain.font().weight()
        assert menu.sizeHint() == plain.sizeHint()
        for button in (bar.compile_button, bar.burn_button):  # the buttons keep their weight
            assert button.font().weight() == QFont.Weight.DemiBold
        assert bar.compile_button.sizeHint().height() == bar.burn_button.sizeHint().height()

    def test_a_checked_entry_with_an_icon_is_shown_in_the_main_color(
        self, qapp: QApplication
    ) -> None:
        """A menu draws no check mark by an action that has an icon: the icon is all it says of
        the state of the three panels of the View menu.
        """
        colors = tokens.current()
        menu = QMenu()
        shown, hidden = (menu.addAction(icons.themed_icon("pane_menus", colors), n) for n in "ab")
        for action in (shown, hidden):
            action.setCheckable(True)
        shown.setChecked(True)
        menu.ensurePolished()
        menu.resize(menu.sizeHint())
        image = menu.grab().toImage()

        def accented(action: QAction) -> int:
            row = menu.actionGeometry(action)
            region = (row.left(), row.top(), row.left() + 26, row.bottom())
            return drawn(image, colors.control, region, blue=True)

        assert accented(shown) >= 8 and accented(hidden) == 0


def test_the_lists_the_canvas_and_the_search_have_names(window: MainWindow) -> None:
    """A screen reader said "list" or nothing where the panels, the menu and the search are."""
    navigation, view = window._navigation, window.current_view()
    backstage = window._backstage
    assert view is not None and backstage is not None
    names = [
        (navigation.menu_list, "Menus"),
        (navigation.video_list, "Vidéos"),
        (view, "Menu"),
        (window._header.search, window._header.search.prompt),
        (backstage.gallery, "Nouveau"),
        (backstage.home_gallery, "Nouveau"),
        (backstage.recent_list, "Projets récents"),
        (backstage.home_recent, "Projets récents"),
    ]
    assert [widget.accessibleName() for widget, _ in names] == [name for _, name in names]


class TestKeyboard:
    def test_tab_goes_through_every_part_of_the_window_and_comes_back_to_its_start(
        self, window: MainWindow
    ) -> None:
        """The tabs of the editor are hidden but stood for their bar for the focus: Tab stopped on
        the background of the menu, and neither the panel on the right nor the menu itself could
        be reached with the keyboard.
        """
        window.activateWindow()
        window.setFocus()
        reached: list[QWidget] = []
        for _ in range(200):
            window.focusNextChild()
            focus = QApplication.focusWidget()
            assert focus is not None
            if focus in reached:
                break
            reached.append(focus)
        assert reached[0] is window._header.file_button  # the cycle closes where it began
        navigation = window._navigation
        view = window.current_view()
        assert view is not None
        for part in (
            window._header.modes.buttons["edit"],
            navigation.menu_list,
            navigation.video_list,
            navigation.layers_panel,
            navigation.background_row,
            view,
        ):
            assert part in reached, part
        names = {widget.objectName() for widget in reached}
        assert "inspectorTab" in names and "backgroundRow" in names
        assert reached.index(navigation.background_row) < reached.index(view)  # not a dead end
        assert len(reached) > 20

    @pytest.mark.skipif(not TAB_REACHES_BAR, reason="below PySide6 6.12.1, Tab passes over it")
    def test_tab_reaches_the_controls_of_the_status_bar_last(self, window: MainWindow) -> None:
        """Out of the keyboard's reach, they were; reached before the menu, or before a field
        made after them, they would come in the middle of the window.
        """
        window.activateWindow()
        window.add_element(ElementKind.BUTTON)  # its fields are made after the status bar
        view = window.current_view()
        assert view is not None
        window.setFocus()
        reached: list[QWidget] = []
        for _ in range(200):
            window.focusNextChild()
            focus = QApplication.focusWidget()
            assert focus is not None
            if focus in reached:
                break
            reached.append(focus)
        status = window._zoom_controls
        (view_button,) = window.statusBar().findChildren(ViewButton)
        controls = [view_button, status.zoom_out_button, status.slider, status.zoom_in_button]
        controls.append(status.fit_button)
        assert reached[-5:] == controls
        assert view in reached[:-5]
        window.focusPreviousChild()  # and back from the File button
        assert QApplication.focusWidget() is status.fit_button

    @pytest.mark.skipif(TAB_REACHES_BAR, reason="from PySide6 6.12.1, Tab reaches it last")
    def test_tab_passes_over_the_status_bar(self, window: MainWindow) -> None:
        """In the order of Qt, its controls would come in the middle of the window, and moving
        them to the end is not safe there: Tab leaves them out, as it did.
        """
        window.activateWindow()
        window.add_element(ElementKind.BUTTON)
        view = window.current_view()
        assert view is not None
        window.setFocus()
        reached: list[QWidget] = []
        for _ in range(200):
            window.focusNextChild()
            focus = QApplication.focusWidget()
            assert focus is not None and not window.statusBar().isAncestorOf(focus)
            if focus in reached:
                break
            reached.append(focus)
        assert view in reached

    def test_the_fields_dropped_after_a_tab_take_nothing_with_them(
        self, window: MainWindow
    ) -> None:
        """Reading the chain of the focus, PySide6 below 6.12.1 took each widget for a child of
        the one before: the fields of the inspector, destroyed with the selection, voided the
        widgets that came after them, and the application crashed.
        """
        window.activateWindow()
        scene = window.current_scene()
        assert scene is not None
        first, second = (element.id for element in scene.menu().elements[:2])
        scene.select_ids([first])
        QApplication.processEvents()
        window.focusNextChild()
        scene.select_ids([second])  # the fields of the first one are dropped
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        QApplication.processEvents()
        window.update_size_gauge()  # raised "Internal C++ object already deleted"

    def test_a_project_shown_gives_the_keyboard_to_its_menu(
        self, window: MainWindow, sample_project: Project
    ) -> None:
        """Left to Qt when the canvas of the former project went, the focus fell to a button of
        the bars or to a tab of the inspector, ringed as if the keyboard had been used.
        """
        window.activateWindow()
        QApplication.processEvents()
        assert QApplication.focusWidget() is window.current_view()
        view = window.current_view()
        assert view is not None
        view.setFocus()
        window.set_document(ProjectDocument(sample_project))
        QApplication.processEvents()
        assert QApplication.focusWidget() is window.current_view()

    def test_a_click_on_the_status_bar_leaves_the_focus_on_the_menu(
        self, window: MainWindow
    ) -> None:
        window.activateWindow()
        view = window.current_view()
        assert view is not None
        view.setFocus()
        status = window._zoom_controls
        QTest.mouseClick(status.zoom_in_button, Qt.MouseButton.LeftButton)
        QTest.mouseClick(status.slider, Qt.MouseButton.LeftButton)
        assert QApplication.focusWidget() is view

    def test_tab_stops_once_on_each_part_in_the_order_of_the_window(
        self, window: MainWindow
    ) -> None:
        window.activateWindow()
        window.setFocus()
        navigation = window._navigation
        order: list[QWidget] = []
        for _ in range(200):
            window.focusNextChild()
            focus = QApplication.focusWidget()
            if focus in (
                window._header.file_button,
                navigation.menu_list,
                navigation.video_list,
                navigation.layers_panel,
                navigation.background_row,
                window.current_view(),
            ):
                if focus in order:
                    break
                order.append(focus)  # type: ignore[arg-type]
        assert order == [
            window._header.file_button,
            navigation.menu_list,
            navigation.video_list,
            navigation.layers_panel,
            navigation.background_row,
            window.current_view(),
        ]


class TestDialogs:
    def test_the_style_of_the_dialogs_leaves_their_rows_whole(
        self,
        window: MainWindow,
        tmp_path: Path,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
    ) -> None:
        """The style of the group boxes once squeezed the row of the burner, its "Refresh"
        button cut at the bottom while a disc was burned.
        """
        image = tmp_path / "film.iso"
        image.write_bytes(bytes(2048 * 1000))
        simulated = burner_on(SimulatedDrive(settle_polls=0, seconds_per_megabyte=0.5))
        dialog = BurnDialog(image, backend=simulated, parent=window)
        dialog.show()
        assert dialog.wait()
        assert dialog.start()  # the progress appears: the dialog makes room for it
        for _ in range(10):
            QApplication.processEvents()
        assert dialog.is_running()
        button = dialog.refresh_button
        height, wanted = button.height(), button.sizeHint().height()
        assert dialog.wait()
        assert height >= wanted
        dialog.stop_looking()
        dialog.close()

    def test_the_burn_dialog_remembers_in_the_preferences_of_the_window(
        self,
        window: MainWindow,
        store: SettingsStore,
        tmp_path: Path,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
    ) -> None:
        image = tmp_path / "film.iso"
        image.write_bytes(bytes(2048 * 40))
        store.set_burn_choices("S:", 17984, False)
        window.burn_backend = lambda: burner_on(SimulatedDrive(settle_polls=0))
        window.choose_image = lambda: image
        window.act_burn.trigger()
        dialog = window.burn_dialog
        assert dialog is not None and dialog.wait()
        assert dialog.speed_combo.currentText() == "4×" and not dialog.eject_check.isChecked()
        dialog.speed_combo.setCurrentIndex(3)
        assert dialog.start() and dialog.wait()
        assert read_settings(tmp_path / "settings.json").burn_speed == 8992
        dialog.stop_looking()
        dialog.close()

    def test_a_disc_folder_is_burned_from_the_toolbar_and_the_file_view(
        self,
        window: MainWindow,
        store: SettingsStore,
        tmp_path: Path,
        disc_folder: Path,
        iso_spy: Any,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
    ) -> None:
        bar = window._toolbar
        assert bar.compile_button.text() == "Compiler" and bar.burn_button.text() == "Graver"
        listed = bar.burn_button.menu().actions()
        assert listed == [window.act_burn, window.act_burn_folder]
        backstage = window._backstage
        assert backstage is not None
        rail = [action for _button, action in backstage.command_buttons]
        assert rail.index(window.act_burn_folder) == rail.index(window.act_burn) + 1
        store.set_burn_choices("S:", 17984, False)
        drive = SimulatedDrive(settle_polls=0)
        window.burn_backend = lambda: burner_on(drive)
        window.choose_folder = lambda: disc_folder
        listed[1].trigger()
        dialog = window.burn_dialog
        assert dialog is not None and dialog.wait()
        assert dialog.windowTitle() == "Graver le disque — Mon disque"
        assert dialog.speed_combo.currentText() == "4×" and not dialog.eject_check.isChecked()
        dialog.eject_check.setChecked(True)  # a choice made in the dialog, which the burn keeps
        assert dialog.start() and dialog.wait()
        assert drive.image == iso_spy.written[0]
        kept = read_settings(tmp_path / "settings.json")
        assert (kept.burn_drive, kept.burn_speed, kept.burn_eject) == ("S:", 17984, True)
        assert not list(disc_folder.parent.glob("bdstyler-image-*"))
        dialog.stop_looking()
        dialog.close()


class TestLayout:
    def test_a_button_that_only_opens_a_menu_shows_a_chevron(self, window: MainWindow) -> None:
        """Forme and Aligner looked like the commands next to them; Fichier, which opens the File
        view, had a chevron.
        """

        def corner_is_plain(button: QToolButton) -> bool:
            image = button.grab().toImage()
            ratio = image.devicePixelRatio()
            x, y = int((button.width() - 12) * ratio), int(1 * ratio)
            side = int(10 * ratio)
            colors = {
                image.pixelColor(x + i, y + j).rgb() for i in range(side) for j in range(side)
            }
            return len(colors) == 1

        buttons = {each.defaultAction(): each for each in window._toolbar.buttons.values()}
        assert corner_is_plain(buttons[window.act_add_text])
        assert not corner_is_plain(buttons[window.act_add_shape])
        assert window._header.file_button.icon().isNull()

    @pytest.mark.parametrize("enabled", [True, False], ids=["enabled", "disabled"])
    def test_the_chevron_of_a_menu_button_is_the_only_one(
        self, window: MainWindow, enabled: bool
    ) -> None:
        """A rule of the style sheet drew a second one over the icons of Forme and Aligner."""

        def outside_corner(button: QToolButton) -> list[int]:
            image = button.grab().toImage()
            ratio = image.devicePixelRatio()
            left, bottom = (button.width() - 14) * ratio, 14 * ratio
            return [
                image.pixel(x, y)
                for x in range(image.width())
                for y in range(image.height())
                if x < left or y >= bottom
            ]

        button = next(
            each
            for each in window._toolbar.buttons.values()
            if each.defaultAction() is window.act_add_shape
        )
        # The same icon and label, without a menu.
        action = QAction(window)
        plain = ToolButton(Tool(action, "shape", button.text()))
        plain.setParent(window)
        plain.resize(button.size())
        window.act_add_shape.setEnabled(enabled)
        action.setEnabled(enabled)
        assert outside_corner(button) == outside_corner(plain)

    def test_the_disc_gauge_shows_that_it_opens_a_menu(self, window: MainWindow) -> None:
        gauge = window._toolbar.gauge
        assert gauge.cursor().shape() == Qt.CursorShape.PointingHandCursor
        image = gauge.grab().toImage()
        ratio = image.devicePixelRatio()
        # the chevron: at the right end, after the bar
        columns = range(int((gauge.width() - 18) * ratio), int((gauge.width() - 8) * ratio))
        rows = range(int((gauge.height() - 12) * ratio), int((gauge.height() - 6) * ratio))
        assert len({image.pixelColor(x, y).rgb() for x in columns for y in rows}) > 1
        gauge.set_locked("Compilation en cours.")
        assert not gauge.testAttribute(Qt.WidgetAttribute.WA_SetCursor)  # nothing to click
        gauge.set_locked("")
        assert gauge.cursor().shape() == Qt.CursorShape.PointingHandCursor

    def test_the_toolbar_gives_up_the_labels_of_the_arrangement_first(
        self, window: MainWindow
    ) -> None:
        bar = window._toolbar
        window.resize(2400, 850)
        QApplication.processEvents()
        everything = list(bar.buttons)
        assert bar.level() == 0 and labelled(window) == everything
        for width in range(2380, 700, -20):
            window.resize(width, 850)
            QApplication.processEvents()
            if bar.level() > 0:
                break
        assert bar.level() == 1
        assert labelled(window) == everything[:6]  # what is added, not the arrangement
        assert cut_off(window) == []

    def test_the_layout_is_kept_for_the_next_start(self, qapp: QApplication) -> None:
        def settings() -> Any:  # the file of the test, not the settings of the system
            return main_window_module.QSettings("BDStyler", "BDStyler")

        for key in ("window/state", "modern/splitter"):
            settings().setValue(key, "as 1.x left it")
        first = MainWindow(restore_state=True)
        first.resize(760, 700)
        first.show()
        QApplication.processEvents()
        first.act_format_pane.trigger()
        first._splitter.setSizes([230, 530, 0])
        first.save_window_settings()
        for key in ("window/state", "modern/splitter"):
            assert settings().value(key) == "as 1.x left it"

        again = MainWindow(restore_state=True)
        again.show()
        QApplication.processEvents()
        assert not again.act_format_pane.isChecked() and again.act_navigation_pane.isChecked()
        assert again.act_layers.isChecked()
        assert again._splitter.sizes()[0] == first._splitter.sizes()[0] == 230

        settings().clear()
        untouched = MainWindow(restore_state=False)
        assert untouched.act_format_pane.isChecked()
        untouched.save_window_settings()
        assert settings().allKeys() == []

    def test_the_panels_follow_the_width_of_the_window_until_dragged(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        def sides(window: MainWindow) -> tuple[int, int]:
            QApplication.processEvents()  # the widths are set once the window is laid out
            sizes = window._splitter.sizes()
            return sizes[0], sizes[2]

        def of(metrics: tokens.Metrics) -> tuple[int, int]:
            return metrics.sidebar_width, metrics.inspector_width

        window = make_window(sample_project)
        window.resize(1280, 750)
        assert sides(window) == of(tokens.COMPACT)
        window.resize(1920, 1000)  # maximized on a Full HD screen
        assert sides(window) == of(tokens.COMFORTABLE)
        window.resize(1280, 750)
        assert sides(window) == of(tokens.COMPACT)

        window._splitter.moveSplitter(262, 1)  # as dragged by the user
        dragged = sides(window)
        assert dragged[0] == 262
        window.resize(1920, 1000)
        # the menu takes the room; a panel grows only to its narrowest on a wider window
        assert sides(window) == (262, max(dragged[1], window._format_pane.minimumWidth()))

        first = MainWindow(ProjectDocument(sample_project), restore_state=True)
        first.resize(760, 700)
        first.show()
        QApplication.processEvents()
        first._splitter.moveSplitter(250, 1)
        kept = sides(first)
        assert kept[0] == 250
        first.save_window_settings()
        again = MainWindow(ProjectDocument(sample_project), restore_state=True)
        again.show()
        assert sides(again) == kept
        again.resize(1920, 1000)
        assert sides(again)[0] == 250

    def test_the_first_window_fits_the_screen(self, qapp: QApplication) -> None:
        window = MainWindow(restore_state=True)
        window.show()
        QApplication.processEvents()
        room = window.screen().availableGeometry()
        assert window.width() < room.width() and window.height() < room.height()

    def test_a_geometry_kept_on_another_screen_leaves_a_window_that_fits_this_one(
        self, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """``restoreGeometry`` answers False and changes nothing when the width of the screen is
        under 0.8 or over 1.25 times that of the screen where the geometry was kept (measured on the
        offscreen platform). The window then keeps its default size, and must still fit this screen.
        """

        def kept(*_names: str) -> QSettings:
            return QSettings(str(tmp_path / "layout.ini"), QSettings.Format.IniFormat)

        monkeypatch.setattr(main_window_module, "QSettings", kept)  # never the system's
        kept().setValue("window/geometry", QWidget().saveGeometry())  # a geometry was kept
        monkeypatch.setattr(MainWindow, "restoreGeometry", lambda self, geometry: False)
        window = MainWindow(restore_state=True)
        window.show()
        QApplication.processEvents()
        room = window.screen().availableGeometry()
        assert window.width() < room.width() and window.height() < room.height()

    def test_a_geometry_kept_larger_than_this_screen_is_cut_to_it_when_it_is_restored(
        self, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The geometry of a window on a larger screen of the same width (a taskbar that has grown,
        a lower resolution): ``restoreGeometry`` takes it, and the window is higher than this
        screen holds."""

        def kept(*_names: str) -> QSettings:
            return QSettings(str(tmp_path / "layout.ini"), QSettings.Format.IniFormat)

        monkeypatch.setattr(main_window_module, "QSettings", kept)  # never the system's
        bigger = QWidget()
        bigger.resize(1000, 900)  # the offscreen screen is 800 x 800
        kept().setValue("window/geometry", bigger.saveGeometry())
        window = MainWindow(restore_state=True)
        window.show()
        QApplication.processEvents()
        screen = window.screen().availableGeometry()
        assert screen.contains(window.frameGeometry()), window.frameGeometry()

    @pytest.mark.parametrize("language", ["fr", "de", "es", "it"])
    def test_the_first_window_fits_the_screen_in_a_wider_font(
        self, wider_font: None, language: str
    ) -> None:
        """DejaVu Sans, the font of many Linux systems, is wider than Segoe UI: the bars gave the
        window a minimum of 836 px there, wider than the screen of the tests (800 px), which the
        window of 1.4 did not ask for.
        """
        i18n.install(language)
        try:
            window = MainWindow(restore_state=True)
            window.show()
            QApplication.processEvents()
            room = window.screen().availableGeometry()
            assert window.width() < room.width() and window.height() < room.height()
        finally:
            i18n.install("fr")


class TestDrop:
    """Videos, a project or a template held over the window."""

    @staticmethod
    def held(window: MainWindow, *paths: Path, at: QPoint | None = None) -> QDragEnterEvent:
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
        event = QDragEnterEvent(
            at or QPoint(10, 10),
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        event.mime = mime  # type: ignore[attr-defined]  # the event does not own it
        window.dragEnterEvent(event)
        return event

    def test_videos_and_files_are_offered_until_they_leave(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        overlay = window.findChild(DropOverlay)
        assert overlay is not None and not overlay.isVisible()
        assert self.held(window, tmp_path / "film.mkv").isAccepted()
        assert overlay.isVisible() and overlay.geometry() == window.rect()
        assert overlay.label.text() == "Relâchez pour ajouter les vidéos"
        handle = window.windowHandle()
        assert handle is not None
        QApplication.sendEvent(handle, QDragLeaveEvent())  # out of the window, or cancelled
        assert not overlay.isVisible()
        assert self.held(window, tmp_path / "disc.bdstyler").isAccepted()
        assert overlay.isVisible()
        assert overlay.label.text() == "Relâchez pour ouvrir le fichier"

    def test_the_hint_of_an_empty_menu_gives_way_to_the_offer(
        self, window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Both stood in the middle, one over the other in a small window."""
        painted: list[int] = []
        monkeypatch.setattr(MenuView, "_paint_empty_hint", lambda *_: painted.append(1))
        view = window.current_view()
        assert view is not None
        menu = view.menu_scene.menu()
        assert menu is not None
        menu.elements.clear()

        def hinted() -> bool:
            painted.clear()
            view.viewport().grab()
            return bool(painted)

        assert hinted()
        assert self.held(window, tmp_path / "film.mkv").isAccepted()  # off the menu
        assert not hinted()
        handle = window.windowHandle()
        assert handle is not None
        QApplication.sendEvent(handle, QDragLeaveEvent())
        assert hinted()

    def test_a_drop_ends_the_offer(self, window: MainWindow, tmp_path: Path) -> None:
        added: list[list[Path]] = []
        window.add_title_paths = added.append  # type: ignore[method-assign]
        event = self.held(window, tmp_path / "film.mkv")
        overlay = window.findChild(DropOverlay)
        assert overlay is not None and overlay.isVisible()
        drop = QDropEvent(
            QPointF(10, 10),
            Qt.DropAction.CopyAction,
            event.mimeData(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        window.dropEvent(drop)
        QApplication.processEvents()
        assert not overlay.isVisible() and added == [[tmp_path / "film.mkv"]]

    @pytest.mark.parametrize("held_with", [[], ["cover.jpg"]], ids=["alone", "with a picture"])
    @pytest.mark.parametrize("field", ["name of a title", "content of a text"])
    @pytest.mark.parametrize("entering", ["over the menu", "over the field"])
    def test_over_a_field_a_drop_does_what_the_offer_says(
        self,
        window: MainWindow,
        tmp_path: Path,
        field: str,
        entering: str,
        held_with: list[str],
    ) -> None:
        """Held over the window, then over a text field, files were typed into it as their
        address when released, while the offer said that they were added. So were files that
        came in over the field itself, from a window that covered this one.
        """
        film = tmp_path / "film.mkv"
        added: list[list[Path]] = []
        window.add_title_paths = added.append  # type: ignore[method-assign]
        window.activateWindow()
        mime = QMimeData()
        mime.setUrls(
            [QUrl.fromLocalFile(str(path)) for path in [film, *map(tmp_path.joinpath, held_with)]]
        )
        if field == "name of a title":
            mime.setText(QUrl.fromLocalFile(str(film)).toString())  # as some file managers do
            window.show_title(window.document.project.titles[0].id)
            panel, kind, read = window._title_panel, QLineEdit, "text"
            said = "Film"
        else:
            scene = window.current_scene()
            assert scene is not None
            scene.select_ids([e.id for e in scene.menu().elements if e.name == "titre"])
            panel, kind, read = window._props, QPlainTextEdit, "toPlainText"
            said = "Mon disque Blu-ray"
        QApplication.processEvents()
        (entry,) = [
            each
            for each in panel.findChildren(kind)
            if each.isVisible() and getattr(each, read)() == said
        ]
        view = window.current_view()
        assert view is not None
        canvas, over = (
            widget.mapTo(window, widget.rect().center()) for widget in (view.viewport(), entry)
        )

        handle = window.windowHandle()
        assert handle is not None
        held = (Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton)
        keys = Qt.KeyboardModifier.NoModifier
        first = canvas if entering == "over the menu" else over
        QApplication.sendEvent(handle, QDragEnterEvent(first, *held, keys))
        for position in (first, over):
            QApplication.sendEvent(handle, QDragMoveEvent(position, *held, keys))
        overlay = window.findChild(DropOverlay)
        assert overlay is not None and overlay.isVisible()
        QApplication.sendEvent(handle, QDropEvent(QPointF(over), *held, keys))
        QApplication.processEvents()

        assert added == [[film]] and getattr(entry, read)() == said
        assert not overlay.isVisible()

    def test_a_mouse_over_the_offer_ends_it(self, window: MainWindow, tmp_path: Path) -> None:
        """Files can be gone without the system saying so: the window must not stay covered.
        No mouse reaches it while files are held over it.
        """
        overlay = window.findChild(DropOverlay)
        assert overlay is not None
        handle = window.windowHandle()
        assert handle is not None
        self.held(window, tmp_path / "film.mkv")
        QTest.mouseMove(handle, QPoint(300, 300))
        assert not overlay.isVisible()
        self.held(window, tmp_path / "film.mkv")
        QTest.mouseClick(handle, Qt.MouseButton.LeftButton, pos=QPoint(300, 300))
        assert not overlay.isVisible()

    def test_images_are_left_to_the_canvas(self, window: MainWindow, tmp_path: Path) -> None:
        overlay = window.findChild(DropOverlay)
        assert overlay is not None
        assert not self.held(window, tmp_path / "logo.png").isAccepted()
        assert not overlay.isVisible()
        view = window.current_view()
        assert view is not None
        canvas = view.viewport().mapTo(window, view.viewport().rect().center())
        self.held(window, tmp_path / "logo.png", tmp_path / "film.mkv", at=canvas)
        assert not overlay.isVisible()  # over the menu, the pictures go where it says
        self.held(window, tmp_path / "logo.png", tmp_path / "film.mkv")
        assert overlay.isVisible()  # elsewhere, the video is added
