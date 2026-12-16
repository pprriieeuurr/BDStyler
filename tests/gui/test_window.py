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

import pytest
import shiboken6
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QKeySequence, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QWidget,
)

from bdstyler import i18n
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.core.media_import import audio_tracks_for
from bdstyler.core.settings import ACCENT_COLORS, DEFAULT_ACCENT, SettingsStore, read_settings
from bdstyler.core.slots import is_slot
from bdstyler.core.templates import templates
from bdstyler.gui import main_window as main_window_module
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.design import theme as design_theme
from bdstyler.gui.design import tokens
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.shell.file_view import HOME, INFO, NEW, OPEN
from bdstyler.gui.shell.inspector import NAVIGATION, PROPERTIES, TITLE
from bdstyler.gui.shell.status_bar import ViewButton, slider_position
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    Ac3BitRate,
    AudioMode,
    AudioStreamInfo,
    ElementKind,
    MediaInfo,
    Navigation,
    Project,
    Title,
    VideoStreamInfo,
)

LANGUAGES = ("fr", "en", "de", "es", "it")
#: The commands of a click on a title or a menu of the panel on the left, and the buttons of the
#: panels: they have no control of the window that holds their action.
PANELS = {
    # the right click of a menu of the panel on the left
    "act_rename_menu",
    "act_delete_menu",
    "act_set_main",
    # the right click of a title of the panel on the left (and the buttons of its settings)
    "act_title_video",
    "act_title_analyze",
    "act_title_report",
    "act_title_rename",
    "act_title_delete",
    # the button of the free slots, over the titles
    "act_remove_slots",
    # the "Style", "Navigation" and "Properties" tabs of the panel on the right
    "act_palette",
    "act_auto_nav",
    "act_bg_color",
    "act_bg_image",
}
#: What is run otherwise still.
ELSEWHERE = {
    # the "New" and "Open" pages of the File view, and the button of the latter
    "act_new",
    "act_open",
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


def commands(window: MainWindow) -> dict[str, QAction]:
    """Every command of the window, by name, with the entries of its lists."""
    found = {name: action for name, action in vars(window).items() if name.startswith("act_")}
    found.update({f"align_{mode}": a for mode, a in window.align_actions.items()})
    found.update({f"distribute_{axis}": a for axis, a in window.distribute_actions.items()})
    found.update({f"state_{state.value}": a for state, a in window.state_actions.items()})
    found.update({f"shape_{shape.value}": a for shape, a in window.shape_actions.items()})
    found.update({f"grid_step_{step}": a for step, a in window.grid_step_actions.items()})
    found.update({f"accent_{key}": a for key, a in window.accent_actions.items()})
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
        window._zoom_controls.edit_button,
        window._zoom_controls.simulation_button,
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
        stopped = (window.act_add_text, window.act_undo, window.act_new_menu, window.act_simulation)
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


class TestStatusAndTitleBar:
    def test_the_zoom_of_the_status_bar(self, window: MainWindow) -> None:
        window._zoom_controls.slider.setValue(slider_position(0.5))
        view = window.current_view()
        assert view is not None and view.zoom == pytest.approx(0.5, rel=0.02)
        assert "50" in window._zoom_label.text()
        assert window.act_zoom_100 in view_button(window).menu().actions()
        window.act_zoom_100.trigger()
        assert view.zoom == pytest.approx(1.0) and "100" in window._zoom_label.text()

    @pytest.mark.parametrize("where", ["status bar", "title bar"])
    def test_the_two_modes(self, window: MainWindow, where: str) -> None:
        if where == "status bar":
            controls = window._zoom_controls
            edit, simulation = controls.edit_button, controls.simulation_button
        else:
            modes = window._header.modes.buttons
            edit, simulation = modes["edit"], modes["simulation"]
        assert window.act_edit_view.isChecked()
        simulation.click()
        assert window.act_simulation.isChecked() and not window.act_edit_view.isChecked()
        edit.click()
        assert not window.act_simulation.isChecked() and window.act_edit_view.isChecked()
        edit.click()  # stays: one mode or the other
        assert window.act_edit_view.isChecked()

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

    def test_alt_q_goes_to_the_search(self, window: MainWindow) -> None:
        window.open_backstage()
        window.act_search.trigger()
        assert not window._backstage_open()
        assert window.focusWidget() is window._header.search


class TestTheRightClickMenu:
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
        assert contrast(colors.accent_text, colors.accent) >= 3  # the light end of their gradient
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
