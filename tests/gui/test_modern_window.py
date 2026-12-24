"""The modern interface: every command within reach from the ribbon, the header and the File view,
the panes around the editor, the status bar, the search of commands, the animation of the tabs,
the colors and the main color chosen, the layout kept.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable, Iterator
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
import shiboken6
from PySide6.QtCore import QAbstractAnimation, QDeadlineTimer, QPoint, QRect, QSettings, Qt
from PySide6.QtGui import QAction, QColor, QGuiApplication, QIcon, QPalette, QStatusTipEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton, QToolButton, QWidget

from bdstyler import i18n
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.core.disc_start import main_menu_start, title_start
from bdstyler.core.media_import import audio_tracks_for, subtitle_tracks_for
from bdstyler.core.project_io import save_project
from bdstyler.core.settings import ACCENT_COLORS, SettingsStore, read_settings
from bdstyler.core.templates import templates
from bdstyler.gui import main_window as main_window_module
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern import window as window_module
from bdstyler.gui.modern.backstage import HOME, INFO, NEW, OPEN
from bdstyler.gui.modern.format_pane import PROPERTIES, TITLE
from bdstyler.gui.modern.motion import animations_wanted
from bdstyler.gui.modern.ribbon import RibbonButton, RibbonPage
from bdstyler.gui.modern.status import slider_position
from bdstyler.gui.modern.theme import DARK, LIGHT, Theme, accented, contrast
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.gui.operations import ElementKind
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.qt_utils import tone
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    Ac3BitRate,
    AudioMode,
    AudioStreamInfo,
    DiscType,
    EncodingMode,
    MediaInfo,
    Menu,
    Project,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoStreamInfo,
)

if TYPE_CHECKING:
    from conftest import FakeDetection, FakeFrames, PickerAnswers

LANGUAGES = ("fr", "en", "de", "es", "it")


def make_window(project: Project, store: SettingsStore | None = None) -> ModernWindow:
    """A window on ``project``, shown, which asks nothing and keeps nothing on the system."""
    window = ModernWindow(ProjectDocument(project), restore_state=False, settings=store)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    return window


def analysed(project: Project) -> Project:
    """``project`` with its two titles analysed (1 h 30 and 20 min): the size gauge has a size
    to show.
    """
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
def window(qapp: QApplication, sample_project: Project, store: SettingsStore) -> ModernWindow:
    return make_window(sample_project, store)


@pytest.fixture
def french() -> Iterator[None]:
    """The language of the tests again after a test that installs another one."""
    previous = i18n.current_language()
    yield
    i18n.install(previous)


def commands(window: MainWindow) -> dict[str, QAction]:
    """Every command of the window, by name."""
    found = {name: action for name, action in vars(window).items() if name.startswith("act_")}
    found.update({f"align_{mode}": a for mode, a in window.align_actions.items()})
    found.update({f"distribute_{axis}": a for axis, a in window.distribute_actions.items()})
    found.update({f"state_{state.value}": a for state, a in window.state_actions.items()})
    found.update({f"shape_{shape.value}": a for shape, a in window.shape_actions.items()})
    return found


def within_reach(window: ModernWindow) -> list[QAction]:
    """The actions that the ribbon, the quick access toolbar, the File view and the status bar
    run, with the entries of their menus.
    """
    ribbon = [
        action
        for page in window._ribbon.pages().values()
        for group in page.groups
        for action in group.actions_list
    ]
    buttons = [*window._header.quick_buttons, *window._zoom_controls.findChildren(QToolButton)]
    backstage = [action for _button, action in window._backstage.command_buttons]
    actions = [*ribbon, *backstage]
    actions += [action for button in buttons for action in button.actions()]
    actions += [button.defaultAction() for button in buttons if button.defaultAction()]
    for action in list(actions):
        if (menu := action.menu()) is not None:
            actions += menu.actions()  # the alignments, in the menu of "Align"
    return actions


def letters(window: ModernWindow) -> list[str]:
    """The access letters of the "File" button and of the tabs of the ribbon."""
    found = [re.search(r"&([^&])", title) for title in window._ribbon.titles.values()]
    return [match.group(1).lower() for match in found if match is not None]


class TestCommands:
    def test_every_command_is_within_reach(self, window: ModernWindow) -> None:
        reach = within_reach(window)
        elsewhere = {
            "act_new",  # the "New" page of the File view
            "act_open",  # its "Open" page
            "act_clear_recent",  # the button of that page
            "act_search",  # the field of the header
        }
        missing = [
            name
            for name, action in commands(window).items()
            if action not in reach and name not in elsewhere
        ]
        assert missing == []
        assert {name for name in commands(window) if name in elsewhere} == elsewhere

    def test_the_ribbon_shows_an_icon_for_each_command(self, window: ModernWindow) -> None:
        buttons = window._ribbon.findChildren(RibbonButton)
        assert len(buttons) > 30
        assert [button.text() for button in buttons if button.icon().isNull()] == []

    def test_shortcuts_work_without_a_menu_bar(self, window: ModernWindow) -> None:
        if sys.platform == "darwin":
            pytest.skip("macOS keeps its menu bar")
        assert window.menuBar().actions() == []
        editor_only = (window.act_cut, window.act_copy, window.act_paste)
        unheld = [
            name
            for name, action in commands(window).items()
            if not action.shortcut().isEmpty()
            and action not in window.actions()
            and action not in editor_only
        ]
        assert unheld == []
        window.activateWindow()
        QTest.keyClick(window, Qt.Key.Key_F1, Qt.KeyboardModifier.ControlModifier)
        assert window._ribbon.collapsed

    def test_the_menu_bar_of_macos(
        self, qapp: QApplication, sample_project: Project, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(ModernWindow, "_uses_system_menu_bar", lambda self: True)
        shown = make_window(sample_project)
        titles = [action.text() for action in shown.menuBar().actions()]
        assert titles == ["&Fichier", "&Édition", "&Menu", "&Titres", "&Affichage", "A&ide"]

    @pytest.mark.parametrize("language", LANGUAGES)
    def test_each_tab_has_its_own_access_key(
        self, qapp: QApplication, sample_project: Project, french: None, language: str
    ) -> None:
        assert i18n.install(language) == language
        shown = make_window(sample_project)
        found = letters(shown)
        assert len(found) == 8  # "File" and the seven tabs
        assert len(set(found)) == len(found), found
        assert "q" not in found  # Alt+Q searches the commands
        if sys.platform != "darwin":
            assert len(shown._ribbon.access_keys) == len(found)

    def test_an_access_key_shows_its_tab(self, window: ModernWindow) -> None:
        ribbon = window._ribbon
        ribbon.set_collapsed(True)
        ribbon.show_tab("disc")
        assert ribbon.current_key() == "disc" and not ribbon.collapsed
        assert not window.act_collapse_ribbon.isChecked()


class TestFileView:
    def test_the_editor_waits_while_it_is_open(self, window: ModernWindow) -> None:
        assert window.add_element(ElementKind.TEXT) is not None
        assert window.act_undo.isEnabled() and window.act_add_text.isEnabled()
        window._ribbon.file_button.click()
        assert window._backstage_open() and window._backstage.current_page == HOME
        assert not window.statusBar().isVisible()
        for action in (window.act_add_text, window.act_undo, window.act_new_menu):
            assert not action.isEnabled(), action.text()
        assert window.act_save.isEnabled()
        window._backstage.back_button.click()
        assert not window._backstage_open() and window.statusBar().isVisible()
        for action in (window.act_add_text, window.act_undo, window.act_new_menu):
            assert action.isEnabled(), action.text()

    def test_escape_goes_back(self, window: ModernWindow) -> None:
        window.activateWindow()
        window.open_backstage()
        QTest.keyClick(window._backstage, Qt.Key.Key_Escape)
        assert not window._backstage_open()

    def test_a_new_project_is_chosen_there(self, window: ModernWindow) -> None:
        window.new_project()
        backstage = window._backstage
        assert backstage.current_page == NEW
        assert backstage.gallery.values() == [template.key for template in templates()]
        assert backstage.home_gallery.values() == [template.key for template in templates()[:4]]
        assert backstage.create_button.isEnabled() and backstage.details.text()
        backstage.gallery.setCurrentRow(backstage.gallery.values().index("series"))
        old = window.document
        backstage.create_button.click()
        assert not window._backstage_open() and window.document is not old
        assert len(window.document.project.titles) > 2

    def test_a_template_of_the_home_page_starts_at_a_click(self, window: ModernWindow) -> None:
        window.show_start_dialog()
        gallery = window._backstage.home_gallery
        gallery.setCurrentRow(gallery.values().index("movie"))
        old = window.document
        QTest.keyClick(gallery, Qt.Key.Key_Return)
        assert not window._backstage_open() and window.document is not old
        assert window.document.project.menus[0].background.color == "#0B0B10FF"  # the usual colors

    def test_the_variants_of_a_template_are_chosen_there(self, window: ModernWindow) -> None:
        window.new_project()
        backstage = window._backstage
        assert backstage.variants.isHidden()  # the empty project, chosen at first, has none
        backstage.gallery.setCurrentRow(backstage.gallery.values().index("travel"))
        assert backstage.variants.variant_keys() == ["sand", "ocean", "forest"]
        backstage.variants.select_variant("forest")
        backstage.create_button.click()
        assert not window._backstage_open()
        assert window.document.project.menus[0].background.color == "#132A1BFF"

    @pytest.mark.parametrize("from_gallery", [False, True])
    def test_enter_creates_in_the_chosen_colors(
        self, window: ModernWindow, from_gallery: bool
    ) -> None:
        window.new_project()
        backstage = window._backstage
        backstage.gallery.setCurrentRow(backstage.gallery.values().index("show"))
        backstage.variants.select_variant("blue-stage")
        QTest.keyClick(backstage.gallery if from_gallery else backstage.variants, Qt.Key.Key_Return)
        assert not window._backstage_open()
        assert window.document.project.menus[0].background.color == "#050A18FF"

    def test_the_templates_scroll_above_the_chosen_one(self, window: ModernWindow) -> None:
        window.resize(1280, 704)  # a screen of 1280 × 752, less its taskbar
        window.new_project()
        backstage = window._backstage
        backstage.gallery.setCurrentRow(backstage.gallery.values().index("series"))
        QApplication.processEvents()
        page = backstage.stack.currentWidget()
        assert page.verticalScrollBar().maximum() == 0  # the page itself does not scroll
        assert backstage.gallery.verticalScrollBar().maximum() > 0
        for widget in (backstage.details, backstage.variants, backstage.create_button):
            assert widget.isVisible() and not widget.visibleRegion().isEmpty()

    def test_recent_projects_are_opened_from_there(
        self,
        qapp: QApplication,
        sample_project: Project,
        store: SettingsStore,
        tmp_path: Path,
    ) -> None:
        saved = tmp_path / "Vacances.bdstyler"
        save_project(sample_project, saved)
        store.remember(tmp_path / "gone.bdstyler")  # no longer there: not offered
        store.remember(saved)
        shown = make_window(Project.new(), store)
        shown.ask_missing_folder = lambda missing, note: None
        shown.open_backstage(OPEN)
        recent = shown._backstage.recent_list
        assert recent.values() == [str(saved)] == shown._backstage.home_recent.values()
        recent.setCurrentRow(0)
        QTest.keyClick(recent, Qt.Key.Key_Return)
        assert shown.document.path == saved and not shown._backstage_open()
        shown.open_backstage(OPEN)
        shown._backstage.clear_button.click()
        assert shown._backstage.recent_list.values() == []
        assert not shown._backstage.clear_button.isVisible()

    def test_the_information_page_describes_the_project(
        self, window: ModernWindow, tmp_path: Path, opened_outside: list[str | Path]
    ) -> None:
        backstage = window._backstage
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
        self, window: ModernWindow, language: None
    ) -> None:
        backstage = window._backstage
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
        self, window: ModernWindow, language: None
    ) -> None:
        sound = window._backstage.info_values["sound"]
        window.open_backstage(INFO)
        assert sound.text() == "Automatique (192 / 448 kb/s)"
        assert "Débit AC-3" in [label.text() for label in window._backstage.findChildren(QLabel)]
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
        self, window: ModernWindow, language: None
    ) -> None:
        loudness = window._backstage.info_values["loudness"]
        window.open_backstage(INFO)
        assert loudness.text() == "Non"
        assert "Normalisation du volume" in [
            label.text() for label in window._backstage.findChildren(QLabel)
        ]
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
        self, window: ModernWindow
    ) -> None:
        window.document.project.disc.normalize_loudness = True  # a file opened with the switch on
        window.open_backstage(INFO)
        assert window._backstage.info_values["loudness"].text() == "Oui"

    def test_a_command_of_the_rail_leaves_it_first(
        self, window: ModernWindow, tmp_path: Path
    ) -> None:
        assert window.save_to(tmp_path / "p.bdstyler")
        window.new_menu()
        window.open_backstage()
        button = next(
            button
            for button, action in window._backstage.command_buttons
            if action is window.act_save
        )
        button.click()
        assert not window._backstage_open() and not window.document.is_modified

    def test_opening_a_project_leaves_it(
        self, window: ModernWindow, sample_project: Project
    ) -> None:
        window.open_backstage()
        window.set_document(ProjectDocument(Project.new()))
        assert not window._backstage_open()


class TestPanes:
    def test_the_tooltip_of_a_video_follows_the_volume_of_the_disc(
        self, window: ModernWindow
    ) -> None:
        """A Dolby Digital sound that a disc copies is encoded again when the volume is set: the
        report in the tooltip of the video, as that of the tree of the classic window, says so.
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

    def test_the_left_pane_lists_the_menus_and_titles(self, window: ModernWindow) -> None:
        pane = window._navigation
        project = window.document.project
        assert pane.menu_list.count() == 2 and pane.video_list.count() == 2
        assert pane.menu_list.current_id() == project.menus[0].id
        assert window._menu_label.text() == "Menu 1 sur 2"
        pane.menu_list.setCurrentRow(1)
        scene = window.current_scene()
        assert scene is not None and scene.menu_id == project.menus[1].id
        assert window._menu_label.text() == "Menu 2 sur 2"

    def test_a_menu_is_always_shown(
        self, window: ModernWindow, monkeypatch: pytest.MonkeyPatch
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
        window.new_menu()
        assert window._canvas.currentWidget() is window._tabs
        assert window._menu_label.text() == "Menu 1 sur 1"

    def test_a_title_is_shown_on_the_right(self, window: ModernWindow) -> None:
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

    @pytest.mark.parametrize("name", ["menu_list", "video_list"])
    def test_delete_in_a_list_without_a_current_item_leaves_the_menu_alone(
        self, window: ModernWindow, name: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Del is also the command that removes the selected elements of the menu: typed in a
        list of the pane it stays with the list, which does nothing without a current item.
        """
        monkeypatch.setattr(
            main_window_module.QMessageBox, "question", lambda *args: pytest.fail("asked")
        )
        view = getattr(window._navigation, name)
        scene = window.current_scene()
        assert scene is not None
        window.activateWindow()
        view.setFocus()
        QApplication.processEvents()
        view.setCurrentRow(-1)  # after the focus, which would make the first item current
        scene.select_ids(["btn-extras"])
        assert QApplication.focusWidget() is view and not view.current_id()
        QTest.keyClick(view, Qt.Key.Key_Delete)
        QApplication.processEvents()
        menu = scene.menu()
        assert menu is not None and menu.get_element("btn-extras") is not None

    def test_a_second_delete_in_the_list_of_titles_leaves_the_menu_alone(
        self, window: ModernWindow
    ) -> None:
        """After a deletion no title is current, and the next Del deleted what was selected in
        the menu.
        """
        videos = window._navigation.video_list
        scene = window.current_scene()
        assert scene is not None
        window.activateWindow()
        videos.setCurrentRow(0)
        videos.setFocus()
        QApplication.processEvents()
        scene.select_ids(["btn-extras"])
        assert QApplication.focusWidget() is videos and videos.current_id()
        QTest.keyClick(videos, Qt.Key.Key_Delete)  # the title
        QApplication.processEvents()
        assert len(window.document.project.titles) == 1 and not videos.current_id()
        QTest.keyClick(videos, Qt.Key.Key_Delete)
        QApplication.processEvents()
        assert len(window.document.project.titles) == 1
        menu = scene.menu()
        assert menu is not None and menu.get_element("btn-extras") is not None

    def test_the_lists_keep_their_scroll_when_they_are_made_again(
        self, qapp: QApplication, sample_project: Project, store: SettingsStore
    ) -> None:
        """A change of the project makes the lists again: they scrolled to their current item,
        and the menus to the one shown, away from what was looked at.
        """
        for number in range(30):
            sample_project.add_title(Title(name=f"Épisode {number}"))
        for number in range(8):
            sample_project.add_menu(Menu(name=f"Page {number}"))
        window = make_window(sample_project, store)
        pane = window._navigation
        titles = window.document.project.titles
        videos = pane.video_list.verticalScrollBar()
        menus = pane.menu_list.verticalScrollBar()
        pane.video_list.setCurrentRow(0)  # a title shown, its list then scrolled past it
        videos.setValue(videos.maximum())
        menus.setValue(menus.maximum())  # the main menu, shown, is out of sight
        scrolled = (videos.value(), menus.value())
        assert min(scrolled) > 0
        window.document.apply_title_field(titles[-1].id, "name", "Fin")
        QApplication.processEvents()
        assert (videos.value(), menus.value()) == scrolled
        window.document.apply_project_field("name", "Autre")  # makes both lists again
        QApplication.processEvents()
        assert (videos.value(), menus.value()) == scrolled

    def test_the_current_menu_stays_in_view_when_the_list_moves_under_it(
        self, qapp: QApplication, sample_project: Project, store: SettingsStore
    ) -> None:
        for number in range(12):
            sample_project.add_menu(Menu(name=f"Page {number}"))
        window = make_window(sample_project, store)
        view = window._navigation.menu_list
        bar = view.verticalScrollBar()
        ids = [menu.id for menu in window.document.project.menus]

        def current_area() -> QRect:
            item = view.currentItem()
            assert item is not None
            return view.visualItemRect(item)

        window.open_menu(ids[6])
        QApplication.processEvents()
        bar.setValue(bar.value() + current_area().top())  # at the top of the list
        window.delete_menu(ids[2])  # it goes up
        QApplication.processEvents()
        assert view.viewport().rect().contains(current_area())
        height = view.viewport().height()
        bar.setValue(bar.value() + current_area().bottom() + 1 - height)  # at the bottom
        assert view.viewport().rect().contains(current_area())
        view.setFixedHeight(view.height() - current_area().height() // 2)  # made lower
        QTest.qWait(300)
        assert view.viewport().height() < height, "the list was not made lower"
        assert view.viewport().rect().contains(current_area())

    def test_the_list_of_menus_shows_the_one_that_comes_to_the_editor(
        self, qapp: QApplication, sample_project: Project, store: SettingsStore
    ) -> None:
        for number in range(8):
            sample_project.add_menu(Menu(name=f"Page {number}"))
        window = make_window(sample_project, store)
        view = window._navigation.menu_list

        def in_sight() -> bool:
            item = view.currentItem()
            return item is not None and view.viewport().rect().contains(view.visualItemRect(item))

        window.open_menu(window.document.project.menus[-1].id)
        assert in_sight()
        view.verticalScrollBar().setValue(0)
        window.new_menu()
        QApplication.processEvents()
        assert view.current_id() == window.document.project.menus[-1].id and in_sight()

    def test_the_sound_of_a_track_is_chosen_in_the_panel_of_the_window_with_one_undo_step(
        self,
        window: ModernWindow,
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
        window: ModernWindow,
        analysed_title: Callable[..., Title],
    ) -> None:
        """The window shows the same panel as the other one: the picture tracks of a DVD or of a TV
        recording are converted (EXPERIMENTAL), say so, and have no look of their own to choose."""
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
        self, window: ModernWindow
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
        self, window: ModernWindow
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
        self, window: ModernWindow, tmp_path: Path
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

    def test_the_note_about_a_copied_video_follows_the_video_combo(
        self,
        window: ModernWindow,
        with_a_thumbnail: Callable[..., Title],
        choose_encoding: Callable[..., None],
    ) -> None:
        film = with_a_thumbnail(window.document.project)
        window.show_title(film.id)
        note = window._title_panel.chapters.preview.note_label
        assert note.isHidden()
        choose_encoding(window._title_panel, EncodingMode.REMUX)
        assert not note.isHidden()
        choose_encoding(window._title_panel, EncodingMode.AUTO)
        assert note.isHidden()

    def test_the_chapters_of_a_title_are_detected_from_its_panel_with_one_undo_step(
        self,
        window: ModernWindow,
        with_a_thumbnail: Callable[..., Title],
        fake_detection: FakeDetection,
    ) -> None:
        film = with_a_thumbnail(window.document.project)
        window.show_title(film.id)
        editor = window._title_panel.chapters
        before = [(chapter.time_ms, chapter.name) for chapter in film.sorted_chapters()]
        assert editor.detect_button.isEnabled()
        fake_detection.finds(0, 20_000, 40_000)
        editor.detect_button.click()
        assert [chapter.time_ms for chapter in film.sorted_chapters()] == [0, 20_000, 40_000]
        assert editor.message_label.text() == "3 chapitres détectés."
        assert fake_detection.parents == [window]  # the dialog of the task is the window's
        window.document.undo_stack.undo()
        assert [(chapter.time_ms, chapter.name) for chapter in film.sorted_chapters()] == before

    def test_a_thumbnail_instant_is_chosen_on_the_picture_of_its_title(
        self,
        window: ModernWindow,
        with_a_thumbnail: Callable[..., Title],
        fake_frames: FakeFrames,
        picker_answers: PickerAnswers,
        choose_button: Callable[..., QPushButton],
        pump: Callable[..., None],
    ) -> None:
        film = with_a_thumbnail(window.document.project)
        window.show_title(
            film.id
        )  # the pane that shows the picture of the title, to place chapters
        pump(lambda: fake_frames.calls)
        assert [(key.path, key.time_ms) for key in fake_frames.calls] == [(film.source_path, 0)]
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        picker_answers.move_to = 30_000
        choose_button(window._props).click()
        button = window.document.project.menus[0].get_button("btn-play")
        assert button is not None and button.thumbnail_time_ms == 30_030
        window.document.undo_stack.undo()
        assert button.thumbnail_time_ms == 0

    def test_an_empty_slot_has_nothing_to_analyze(self, window: ModernWindow) -> None:
        window.new_from_template("movie-bonuses")
        slot = window.document.project.titles[1]
        window.show_title(slot.id)
        assert window.act_title_video.isEnabled() and window.act_title_rename.isEnabled()
        assert not window.act_title_analyze.isEnabled()
        assert not window.act_title_report.isEnabled()

    def test_the_panes_can_be_closed(self, window: ModernWindow) -> None:
        window._format_pane.close_button.click()
        assert not window.act_format_pane.isChecked() and window._format_pane.isHidden()
        window.show_title(window.document.project.titles[0].id)
        assert window.act_format_pane.isChecked() and not window._format_pane.isHidden()
        window.act_navigation_pane.trigger()
        assert window._navigation.isHidden()


class TestStatusAndHeader:
    def test_the_zoom_of_the_status_bar(self, window: ModernWindow) -> None:
        window._zoom_controls.slider.setValue(slider_position(0.5))
        view = window.current_view()
        assert view is not None and view.zoom == pytest.approx(0.5, rel=0.02)
        assert "50" in window._zoom_label.text()

    def test_a_status_tip_moves_nothing(self, window: ModernWindow) -> None:
        """The tip of a button under the mouse takes the place of "Menu 1 sur 2", on the left:
        what is on the right, the buttons included, stays where it was to be clicked.
        """
        status = window.statusBar()
        controls = window._zoom_controls
        watched = [*controls.findChildren(QToolButton), controls.slider, window._zoom_label]
        watched += [window._cursor_label, window._selection_label]

        def places() -> list[tuple[int, int]]:
            QApplication.processEvents()
            return [(each.mapTo(status, QPoint(0, 0)).x(), each.width()) for each in watched]

        before = places()
        tip = window.act_edit_view.statusTip()
        QApplication.sendEvent(controls.edit_button, QStatusTipEvent(tip))  # as hovering does
        assert tip and status.currentMessage() == tip
        assert places() == before
        status.clearMessage()
        assert places() == before

    @pytest.mark.parametrize("language", LANGUAGES)
    def test_a_status_tip_moves_not_the_gauge(
        self, qapp: QApplication, sample_project: Project, french: None, language: str
    ) -> None:
        """The size gauge is the first of the permanent widgets, left of the zoom controls:
        neither a status tip nor a text of its own, in any language, moves it or what is on its
        right.
        """
        assert i18n.install(language) == language
        shown = make_window(analysed(sample_project))
        status, controls, gauge = shown.statusBar(), shown._zoom_controls, shown._status_gauge
        watched = [gauge, *controls.findChildren(QToolButton), controls.slider, shown._zoom_label]
        watched += [shown._cursor_label, shown._selection_label]

        def places() -> list[tuple[int, int]]:
            QApplication.processEvents()
            return [(each.mapTo(status, QPoint(0, 0)).x(), each.width()) for each in watched]

        before = places()
        sizes = gauge.text()
        assert sizes.startswith("≤")
        tip = shown.act_edit_view.statusTip()
        QApplication.sendEvent(controls.edit_button, QStatusTipEvent(tip))  # as hovering does
        assert tip and status.currentMessage() == tip
        assert places() == before
        status.clearMessage()
        assert places() == before
        shown._set_disc_field("disc_type", DiscType.BD50)  # another disc: another text
        shown.update_size_gauge()
        assert gauge.text() != sizes and places() == before
        shown.document.project.titles[0].media = None  # no size to tell: another text again
        shown.update_size_gauge()
        assert gauge.text() == i18n.tr("Taille inconnue") and places() == before

    def test_the_two_modes(self, window: ModernWindow) -> None:
        assert window.act_edit_view.isChecked()
        window._zoom_controls.simulation_button.click()
        assert window.act_simulation.isChecked() and not window.act_edit_view.isChecked()
        # the keys of the remote, the Home key as it is named on it
        assert "Début : Top Menu" in window.statusBar().currentMessage()
        window._zoom_controls.edit_button.click()
        assert not window.act_simulation.isChecked() and window.act_edit_view.isChecked()
        window._zoom_controls.edit_button.click()  # stays: one mode or the other
        assert window.act_edit_view.isChecked()

    def test_the_header_names_the_project(self, window: ModernWindow, tmp_path: Path) -> None:
        header = window._header
        assert header.document_label.text() == window.document.display_name()
        window.new_menu()
        assert header.state_label.text() == "Modifications non enregistrées"
        assert window.save_to(tmp_path / "Nouveau.bdstyler")
        assert header.document_label.text() == window.document.display_name()
        assert header.state_label.text() == "Enregistré"

    def test_the_search_finds_and_runs_a_command(self, window: ModernWindow) -> None:
        search = window._header.search
        names = search.search("grille")
        assert names[0] == "Grille"
        search.run(names[0])
        QApplication.processEvents()
        assert window.act_grid.isChecked()
        assert search.search("sécurite") == search.search("securité") != []  # accents ignored
        assert "Coller" not in search.search("coller")  # nothing to paste: left out
        assert search.search("   ") == []

    def test_a_command_chosen_with_the_arrows_and_enter_runs_once(
        self, window: ModernWindow
    ) -> None:
        """Enter on a result of the list reaches the search twice, from the list
        (``activated``) and from the field (``returnPressed``): the command runs once all the
        same, and a command that opens a dialog opens it once.
        """
        search = window._header.search
        ran: list[bool] = []
        window.act_grid.triggered.connect(lambda: ran.append(True))
        names = search.search("grille")
        search.setText(names[0])  # what the arrows leave in the field
        search.completer().activated.emit(names[0])
        search.returnPressed.emit()
        QTest.qWait(0)
        assert len(ran) == 1

    def test_alt_q_goes_to_the_search(self, window: ModernWindow) -> None:
        window.open_backstage()
        window.act_search.trigger()
        assert not window._backstage_open()
        assert window.focusWidget() is window._header.search


class TestTheRightClickMenu:
    def test_once_closed_it_leaves_the_ribbon_whole(
        self, window: ModernWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The menu of a right click held the Align menu; deleting it after use made PySide void
        the Python object of that menu's action, which the "Aligner" button of the ribbon kept:
        from then on, every change of the selection raised an error (seen in 1.0.0rc2).
        """
        errors: list[BaseException] = []
        monkeypatch.setattr(sys, "excepthook", lambda kind, error, trace: errors.append(error))
        view, scene = window.current_view(), window.current_scene()
        assert view is not None and scene is not None
        held = window._align_menu.menuAction()
        aligner = next(
            button for button in window.findChildren(RibbonButton) if button.defaultAction() is held
        )
        menu = window.context_menu(view, QPoint(0, 0))
        assert menu is not None and held in menu.actions()
        shiboken6.delete(menu)  # as its deleteLater() does once closed
        assert shiboken6.isValid(held)
        scene.select_ids(["btn-play"])  # each enables or disables Align
        scene.select_ids([])
        assert errors == []
        assert aligner.toolTip().startswith("<b>Aligner</b>")


class TestTheStartOfTheDisc:
    """The title that the disc starts with: its toggle in the ribbon and its row on the
    Information page (the box of the panel, the menu and the rows: ``test_title_start.py``).
    """

    def test_the_toggle_of_the_ribbon_starts_the_disc_with_the_title_shown(
        self, window: ModernWindow
    ) -> None:
        doc = window.document
        film, bonus = doc.project.titles
        toggle = window.act_title_start
        assert toggle.isCheckable() and not toggle.isEnabled() and not toggle.isChecked()
        window.show_title(film.id)
        assert toggle.isEnabled() and not toggle.isChecked()
        steps = doc.undo_stack.count()
        toggle.trigger()
        assert doc.project.first_play == title_start(film.id) and toggle.isChecked()
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Lancement du disque"
        window.show_title(bonus.id)
        assert not toggle.isChecked()  # one title at a time
        window.show_title(film.id)
        assert toggle.isChecked()
        toggle.trigger()
        assert doc.project.first_play == main_menu_start() and not toggle.isChecked()

    def test_the_toggle_follows_undo_redo_and_the_other_ways_to_change_the_start(
        self, window: ModernWindow
    ) -> None:
        doc = window.document
        film = doc.project.titles[0]
        window.show_title(film.id)
        box = window._title_panel.start_check
        box.click()
        assert window.act_title_start.isChecked()
        window.act_undo.trigger()
        assert not window.act_title_start.isChecked() and not box.isChecked()
        window.act_redo.trigger()
        assert window.act_title_start.isChecked() and box.isChecked()
        window.set_disc_start(film.id, False)  # the right-click menu
        assert not window.act_title_start.isChecked() and not box.isChecked()

    def test_the_search_of_commands_offers_it_with_a_title_shown(
        self, window: ModernWindow
    ) -> None:
        search = window._header.search
        assert search.search("démarrage") == []  # without a title, the command is disabled
        window.show_title(window.document.project.titles[0].id)
        assert "Lire au démarrage du disque" in search.search("démarrage")

    def test_the_information_page_says_how_the_disc_starts(self, window: ModernWindow) -> None:
        backstage = window._backstage
        film = window.document.project.titles[0]
        window.open_backstage(INFO)
        assert backstage.info_values["start"].text() == "Aller au menu principal « Menu principal »"
        assert "Au démarrage du disque" in [
            label.text() for label in backstage.findChildren(QLabel)
        ]
        assert list(backstage.info_values)[7] == "start"  # after the name of the volume
        window.close_backstage()
        window.set_disc_start(film.id, True)
        window.open_backstage(INFO)
        assert backstage.info_values["start"].text() == "Lire le titre « Film »"


def settle_animation(animation: QAbstractAnimation) -> None:
    """Waits for ``animation`` to end, however busy the machine is."""
    deadline = QDeadlineTimer(10_000)
    while animation.state() != QAbstractAnimation.State.Stopped and not deadline.hasExpired():
        QTest.qWait(20)
    assert animation.state() == QAbstractAnimation.State.Stopped


class TestTabAnimation:
    def test_the_line_and_the_commands_slide_to_the_tab_chosen(self, window: ModernWindow) -> None:
        ribbon = window._ribbon
        ribbon.animate = lambda: True  # whatever the system asks of animations
        before = ribbon.tabs.line()
        ribbon.set_current("insert")
        ribbon.tabs.slide.pause()
        ribbon.transition.animation.pause()
        ribbon.tabs.slide.setCurrentTime(60)
        assert ribbon.transition.isVisible()
        assert ribbon.tabs.line_under(1) != before
        on_the_way = ribbon.tabs.line()
        assert before.left() < on_the_way.left() < ribbon.tabs.line_under(1).left()
        ribbon.tabs.slide.resume()
        ribbon.transition.animation.resume()
        settle_animation(ribbon.tabs.slide)
        settle_animation(ribbon.transition.animation)
        assert not ribbon.transition.isVisible()
        assert ribbon.tabs.line() == ribbon.tabs.line_under(1)

    def test_the_commands_below_take_the_clicks(self, window: ModernWindow) -> None:
        ribbon = window._ribbon
        ribbon.animate = lambda: True
        ribbon.set_current("insert")
        assert ribbon.transition.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        ribbon.set_current("home")  # again before the end: one movement, from where it was
        assert ribbon.transition.isVisible() and ribbon.current_key() == "home"
        settle_animation(ribbon.tabs.slide)
        assert ribbon.tabs.line() == ribbon.tabs.line_under(0)

    def test_nothing_moves_where_the_system_asks_for_it(self, window: ModernWindow) -> None:
        ribbon = window._ribbon
        ribbon.animate = lambda: False
        ribbon.set_current("insert")
        assert not ribbon.transition.isVisible()
        assert ribbon.tabs.slide.state() == QAbstractAnimation.State.Stopped
        assert ribbon.tabs.line() == ribbon.tabs.line_under(1)

    def test_a_folded_ribbon_only_moves_the_line(self, window: ModernWindow) -> None:
        ribbon = window._ribbon
        ribbon.animate = lambda: True
        ribbon.set_collapsed(True)
        ribbon.set_current("view")
        assert not ribbon.transition.isVisible()

    def test_the_system_says_whether_to_animate(self) -> None:
        assert animations_wanted() in (True, False)


class TestMainColor:
    @pytest.mark.parametrize(
        "accent", [*ACCENT_COLORS, "#000000", "#ffffff", "#ffd400", "#00ff7f", "#7f7f7f"]
    )
    @pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
    def test_what_the_color_carries_stays_readable(self, theme: Theme, accent: str) -> None:
        colored = accented(theme, accent)
        assert contrast(colored.accent, colored.surface) >= 4.5  # marks, links, focus
        assert contrast(colored.accent_text, colored.accent) >= 4.5  # primary buttons
        assert contrast(colored.header_text, colored.header) >= 6.9
        assert contrast(colored.text, colored.selected) >= 4.5
        assert contrast(colored.text, colored.hover) >= 4.5

    def test_the_default_color_keeps_the_theme_drawn_for_it(self) -> None:
        assert accented(LIGHT, "blue") is LIGHT and accented(DARK, "blue") is DARK

    def test_choosing_a_color_repaints_the_window_and_keeps_it(
        self, window: ModernWindow, store: SettingsStore, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(window_module, "current_theme", lambda: LIGHT)
        window._apply_theme()
        assert window.accent_actions["blue"].isChecked()
        window.accent_actions["green"].trigger()
        theme = accented(LIGHT, "green")
        assert window.palette().color(QPalette.ColorRole.Highlight).name() == theme.accent
        assert theme.header in window.styleSheet()
        assert read_settings(store.path).accent == "green"
        checked = [key for key, a in window.accent_actions.items() if a.isChecked()]
        assert checked == ["green"]

    def test_a_color_of_ones_own(self, window: ModernWindow, store: SettingsStore) -> None:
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

    def test_the_colors_are_offered_in_the_view_tab(self, window: ModernWindow) -> None:
        reach = within_reach(window)
        assert window.act_accent in reach and window.act_choose_accent in reach
        assert all(action in reach for action in window.accent_actions.values())
        group = next(
            group
            for group in window._ribbon.page("view").groups
            if window.act_accent in group.actions_list
        )
        assert window.act_switch_interface in group.actions_list

    def test_a_chosen_color_is_there_at_the_next_start(
        self,
        qapp: QApplication,
        sample_project: Project,
        store: SettingsStore,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(window_module, "current_theme", lambda: LIGHT)
        store.set_accent("purple")
        window = make_window(sample_project, store)
        assert accented(LIGHT, "purple").header in window.styleSheet()
        assert window.accent_actions["purple"].isChecked()

    def test_the_preferences_change_it_at_once(
        self, window: ModernWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(window_module, "current_theme", lambda: LIGHT)
        dialog_class = partial(PreferencesDialog, inspect=lambda folder: [])  # no ffmpeg run
        monkeypatch.setattr(main_window_module, "PreferencesDialog", dialog_class)
        dialog = window.edit_preferences()
        assert isinstance(dialog, PreferencesDialog)
        dialog.accent_picker.swatches["red"].click()
        dialog.accept()
        assert accented(LIGHT, "red").header in window.styleSheet()
        assert window.accent_actions["red"].isChecked()


class TestDialogs:
    def test_the_style_of_the_dialogs_leaves_their_rows_whole(
        self,
        window: ModernWindow,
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
        window: ModernWindow,
        store: SettingsStore,
        tmp_path: Path,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
    ) -> None:
        image = tmp_path / "film.iso"
        image.write_bytes(bytes(2048 * 40))
        store.set_burn_choices("S:", 17984, False)
        window.burn_backend = lambda: burner_on(SimulatedDrive(settle_polls=0))
        window.choose_image = lambda: image
        window.act_burn.trigger()  # the same action as in the classic window
        dialog = window.burn_dialog
        assert dialog is not None and dialog.wait()
        assert dialog.speed_combo.currentText() == "4×" and not dialog.eject_check.isChecked()
        dialog.speed_combo.setCurrentIndex(3)
        assert dialog.start() and dialog.wait()
        assert read_settings(tmp_path / "settings.json").burn_speed == 8992
        dialog.stop_looking()
        dialog.close()

    def test_a_disc_folder_is_burned_from_the_ribbon_and_the_file_view(
        self,
        window: ModernWindow,
        store: SettingsStore,
        tmp_path: Path,
        disc_folder: Path,
        iso_spy: Any,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
    ) -> None:
        group = next(g for g in window._ribbon.page("disc").groups if g.caption == "Fabrication")
        assert group.actions_list == [window.act_compile, window.act_burn, window.act_burn_folder]
        captions = [button.text().replace("\n", " ") for button in group.findChildren(RibbonButton)]
        assert captions == [
            "Compiler",
            "Graver une image",
            "Graver un dossier",
        ]
        backstage = [action for _button, action in window._backstage.command_buttons]
        assert backstage.index(window.act_burn_folder) == backstage.index(window.act_burn) + 1
        store.set_burn_choices("S:", 17984, False)
        drive = SimulatedDrive(settle_polls=0)
        window.burn_backend = lambda: burner_on(drive)
        window.choose_folder = lambda: disc_folder
        window.act_burn_folder.trigger()  # the same action as in the classic window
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
    def test_groups_fold_when_the_window_is_narrow(self, window: ModernWindow) -> None:
        page = window._ribbon.page("home")
        assert not any(group.folded for group in page.groups)
        window.resize(760, 700)
        QApplication.processEvents()
        assert any(group.folded for group in page.groups) and not page.groups[0].folded
        assert sum(group.width() for group in page.groups) <= page.width()
        window.resize(1400, 850)
        QApplication.processEvents()
        assert not any(group.folded for group in page.groups)

    def test_a_wide_group_folded_spares_those_on_its_right(self, qapp: QApplication) -> None:
        page = RibbonPage()
        first, wide, last = (page.add_group(name, QIcon()) for name in ("One", "Two", "Three"))
        first.add_large(QAction("A", page), "A")
        for number in range(6):
            wide.add_large(QAction(f"B{number}", page), "A much longer label")
        for number in range(3):
            last.add_large(QAction(f"C{number}", page), "C")
        assert last.expanded_width() > last.folded_width()  # folding it saves a little
        margins = page.layout().contentsMargins()
        room = margins.left() + margins.right() + 2  # and the two separators
        room += first.expanded_width() + wide.folded_width() + last.expanded_width()
        page.fit(room)  # folding "last" is not enough: "wide" folds, and "last" comes back
        assert [group.folded for group in page.groups] == [False, True, False]

    def test_the_colors_follow_the_system(
        self, window: ModernWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        view = window.current_view()
        assert view is not None
        for theme in (DARK, LIGHT):
            monkeypatch.setattr(window_module, "current_theme", lambda theme=theme: theme)
            window._apply_theme()
            for widget in (view, view.viewport()):
                assert widget.palette().color(QPalette.ColorRole.Base).name() == theme.canvas
            for role, color in (
                (QPalette.ColorRole.Window, theme.surface),
                (QPalette.ColorRole.Text, theme.text),
            ):
                assert window.palette().color(role).name() == color

    @pytest.mark.parametrize("kind", [ModernWindow, MainWindow])
    def test_the_sentences_of_a_track_follow_the_system(
        self,
        qapp: QApplication,
        sample_project: Project,
        store: SettingsStore,
        kind: type[MainWindow],
    ) -> None:
        """What the settings of a subtitle track and of a sound that cannot be kept say is in the
        tone of warnings of the mode that the system shows: it stayed in the one of the mode of
        the time the window was built.
        """
        saved = qapp.palette()
        light, dark = QPalette(saved), QPalette(saved)
        light.setColor(QPalette.ColorRole.Window, QColor("#f0f0f0"))
        dark.setColor(QPalette.ColorRole.Window, QColor("#202124"))
        try:
            qapp.setPalette(light)
            window = kind(ProjectDocument(sample_project), restore_state=False, settings=store)
            window.show()
            qapp.processEvents()
            panel = window._title_panel
            sentences = (
                panel.audio_mode_box.reason,
                panel.subtitle_track_box.reason,
                panel.subtitle_track_box.forced_reason,
            )
            seen = []
            for palette, scheme in (
                (dark, Qt.ColorScheme.Dark),
                (light, Qt.ColorScheme.Light),
                (dark, Qt.ColorScheme.Dark),
            ):
                qapp.setPalette(palette)  # what the system does when it changes
                QGuiApplication.styleHints().colorSchemeChanged.emit(scheme)
                qapp.processEvents()
                seen.append(tone("warning"))
                assert [sentence.styleSheet() for sentence in sentences] == [
                    f"color: {tone('warning')};"
                ] * 3, scheme
            assert seen[0] != seen[1]  # the two modes do not share it: the test proves something
        finally:
            qapp.setPalette(saved)

    def test_the_layout_is_kept_apart_from_the_legacy_one(
        self,
        qapp: QApplication,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        kept = tmp_path / "layout.ini"

        def settings(*_names: str) -> QSettings:
            return QSettings(str(kept), QSettings.Format.IniFormat)

        monkeypatch.setattr(window_module, "QSettings", settings)  # never the system's
        monkeypatch.setattr(main_window_module, "QSettings", settings)
        settings().setValue("window/state", "as the legacy interface left it")

        first = ModernWindow(restore_state=True)
        first.act_collapse_ribbon.trigger()
        first.act_format_pane.trigger()
        first.save_window_settings()
        assert settings().value("window/state") == "as the legacy interface left it"

        again = ModernWindow(restore_state=True)
        assert again._ribbon.collapsed and again.act_collapse_ribbon.isChecked()
        assert not again.act_format_pane.isChecked() and again.act_navigation_pane.isChecked()

        untouched = ModernWindow(restore_state=False)
        assert not untouched._ribbon.collapsed

    @pytest.mark.parametrize("kind", [ModernWindow, MainWindow])
    def test_the_first_window_fits_the_screen(
        self,
        qapp: QApplication,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        kind: type[MainWindow],
    ) -> None:
        def nothing_kept(*_names: str) -> QSettings:
            return QSettings(str(tmp_path / "layout.ini"), QSettings.Format.IniFormat)

        monkeypatch.setattr(window_module, "QSettings", nothing_kept)  # never the system's
        monkeypatch.setattr(main_window_module, "QSettings", nothing_kept)
        window = kind(restore_state=True)
        window.show()
        QApplication.processEvents()
        room = window.screen().availableGeometry()
        assert window.width() < room.width() and window.height() < room.height()

    @pytest.mark.parametrize("kind", [ModernWindow, MainWindow])
    def test_a_geometry_kept_on_another_screen_leaves_a_window_that_fits_this_one(
        self,
        qapp: QApplication,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        kind: type[MainWindow],
    ) -> None:
        """``restoreGeometry`` answers False and changes nothing when the width of the screen is
        under 0.8 or over 1.25 times that of the screen where the geometry was kept (measured on the
        offscreen platform). The window then keeps its default size, and must still fit this screen.
        """

        def kept(*_names: str) -> QSettings:
            return QSettings(str(tmp_path / "layout.ini"), QSettings.Format.IniFormat)

        monkeypatch.setattr(window_module, "QSettings", kept)  # never the system's
        monkeypatch.setattr(main_window_module, "QSettings", kept)
        kept().setValue("window/geometry", QWidget().saveGeometry())  # a geometry was kept
        monkeypatch.setattr(kind, "restoreGeometry", lambda self, geometry: False)
        window = kind(restore_state=True)
        window.show()
        QApplication.processEvents()
        room = window.screen().availableGeometry()
        assert window.width() < room.width() and window.height() < room.height()

    @pytest.mark.parametrize("kind", [ModernWindow, MainWindow])
    def test_a_geometry_kept_larger_than_this_screen_is_cut_to_it_when_it_is_restored(
        self,
        qapp: QApplication,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        kind: type[MainWindow],
    ) -> None:
        """The geometry of a window on a larger screen of the same width (a taskbar that has grown,
        a lower resolution): ``restoreGeometry`` takes it, and the window is higher than this
        screen holds."""

        def kept(*_names: str) -> QSettings:
            return QSettings(str(tmp_path / "layout.ini"), QSettings.Format.IniFormat)

        monkeypatch.setattr(window_module, "QSettings", kept)  # never the system's
        monkeypatch.setattr(main_window_module, "QSettings", kept)
        bigger = QWidget()
        bigger.resize(1000, 900)  # the offscreen screen is 800 x 800
        kept().setValue("window/geometry", bigger.saveGeometry())
        window = kind(restore_state=True)
        window.show()
        QApplication.processEvents()
        screen = window.screen().availableGeometry()
        assert screen.contains(window.frameGeometry()), window.frameGeometry()
