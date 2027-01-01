"""Main window driven end to end, without a modal dialog."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, TypeVar

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QAction, QClipboard, QKeyEvent, QTextCursor, QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
)

from bdstyler.core.locations import map_paths
from bdstyler.core.playback import Screen
from bdstyler.core.project_io import FILE_EXTENSION, load_project, save_project
from bdstyler.core.settings import SettingsStore
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.templates import BLANK
from bdstyler.gui import operations as ops
from bdstyler.gui import project_files
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.design.widgets import FocusRing
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.properties_panel import ActionsEditor, PropertiesPanel
from bdstyler.gui.shell.file_view import HOME, NEW, OPEN
from bdstyler.gui.shell.inspector import NAVIGATION, PROPERTIES, STYLE, TITLE
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    ButtonState,
    ElementKind,
    EncodingMode,
    Menu,
    Project,
    ShapeElement,
    ShapeKind,
    SubtitleStreamInfo,
    SubtitleTrack,
    TextElement,
    Title,
)
from bdstyler.tasks import OperationCancelled, TaskContext

from .test_title_panel import film_media

if TYPE_CHECKING:
    from conftest import FakeDetection, FakeFrames, MenuSizeRow, PickerAnswers

T = TypeVar("T")


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> MainWindow:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    qapp.processEvents()
    return win


def key(k: Qt.Key) -> QKeyEvent:
    return QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier)


def click_item(view: QListWidget, row: int) -> None:
    """A click of the user on the item at ``row`` of a list."""
    item = view.item(row)
    view.scrollToItem(item)
    QTest.mouseClick(
        view.viewport(), Qt.MouseButton.LeftButton, pos=view.visualItemRect(item).center()
    )


def menu_names(window: MainWindow) -> list[str]:
    """The names under the thumbnails of the panel on the left, without the card of a new menu."""
    menus = window._navigation.menu_list
    return [menus.item(row).text() for row in range(menus.count() - 1)]


def main_menus(window: MainWindow) -> list[str]:
    """The names of the cards that wear the star of the main menu (what a screen reader says)."""
    menus = window._navigation.menu_list
    return [
        menus.item(row).text()
        for row in range(menus.count() - 1)
        if str(menus.item(row).data(Qt.ItemDataRole.AccessibleTextRole)).endswith(
            "(menu principal)"
        )
    ]


class TestStartup:
    def test_opens_the_main_menu_in_the_editor(self, window: MainWindow) -> None:
        menu = window.document.project.menus[0]
        assert window.open_menu_ids() == [menu.id]
        scene = window.current_scene()
        assert scene is not None and scene.menu().name == "Menu principal"  # type: ignore[union-attr]
        # No tabs over the editor: the panel on the left shows the menus, that one marked.
        assert not window._tabs.tabBar().isVisible()
        assert window._navigation.menu_list.current_id() == menu.id
        assert window._menu_label.text() == "Menu 1 sur 2"

    def test_empty_default_project(self, qapp: QApplication) -> None:
        win = MainWindow(restore_state=False)
        assert len(win.open_menu_ids()) == 1
        assert not win.document.is_modified
        assert "Nouveau projet" in win.windowTitle()

    def test_all_actions_have_text_and_there_is_no_menu_bar(self, window: MainWindow) -> None:
        # Where each command is offered instead of a menu bar: test_actions.py.
        assert window.menuWidget() is None
        # Each action of the application must be labeled (otherwise a toolbar button would be
        # empty). We only look at ours: Qt also creates its own internal QActions.
        ours = {n: a for n, a in vars(window).items() if n.startswith("act_")}
        ours.update({f"state_{s.value}": a for s, a in window.state_actions.items()})
        ours.update({f"align_{mode}": a for mode, a in window.align_actions.items()})
        ours.update({f"distribute_{axis}": a for axis, a in window.distribute_actions.items()})
        assert len(ours) > 30
        assert [n for n, a in ours.items() if not a.text()] == []


class TestEditing:
    def test_add_each_kind_selects_it_and_updates_panel(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        for kind in (ElementKind.TEXT, ElementKind.SHAPE, ElementKind.BUTTON):
            element_id = window.add_element(kind)
            assert element_id is not None
            assert scene.selected_ids() == [element_id]
            assert window.document.is_modified
        assert window.document.undo_stack.count() == 3

    def test_new_element_appears_in_view_center_area(self, window: MainWindow) -> None:
        element_id = window.add_element(ElementKind.BUTTON)
        assert element_id is not None
        menu = window.document.project.menus[0]
        element = menu.get_element(element_id)
        assert element is not None and menu.bounds.contains(element.rect)

    def test_delete_duplicate_and_undo(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        menu = window.document.project.menus[0]
        before = len(menu.elements)
        scene.select_ids(["btn-play"])
        window.duplicate_selection()
        assert len(menu.elements) == before + 1 and len(scene.selected_ids()) == 1
        window.delete_selection()
        assert len(menu.elements) == before
        window.document.undo_stack.undo()
        window.document.undo_stack.undo()
        assert len(menu.elements) == before

    def test_reorder_actions_enabled_only_with_selection(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.clearSelection()
        assert not window.act_delete.isEnabled() and not window.act_front.isEnabled()
        scene.select_ids(["btn-play"])
        assert window.act_delete.isEnabled() and window.act_front.isEnabled()

    def test_auto_navigation_and_status_message(self, window: MainWindow) -> None:
        menu = window.document.project.menus[0]
        for button in menu.buttons():
            button.navigation.up = button.navigation.down = None
        window.auto_navigation()
        assert menu.get_button("btn-scenes").navigation.down == "btn-extras"  # type: ignore[union-attr]
        assert "3 bouton" in window.statusBar().currentMessage()

    def test_background_is_one_undo_step(self, window: MainWindow) -> None:
        menu = window.document.project.menus[0]
        window.set_background(color="#FF0000FF")
        assert menu.background.color == "#FF0000FF"
        assert window.document.undo_stack.count() == 1
        window.document.undo_stack.undo()
        assert menu.background.color != "#FF0000FF"

    def test_dropped_images_become_image_elements(self, window: MainWindow, tmp_path: Path) -> None:
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QImage

        path = tmp_path / "logo.png"
        image = QImage(400, 200, QImage.Format.Format_ARGB32)
        image.fill(0xFF00AA00)
        assert image.save(str(path))
        view = window.current_view()
        assert view is not None
        view.filesDropped.emit([path], QPointF(800, 500))
        menu = window.document.project.menus[0]
        added = menu.elements[-1]
        assert added.KIND is ElementKind.IMAGE and added.rect.center == (800.0, 500.0)
        assert (added.rect.width, added.rect.height) == (400, 200)  # natural size

    def test_add_titles_in_one_step(self, window: MainWindow) -> None:
        count = len(window.document.project.titles)
        window.add_title_paths([Path("a.mkv"), Path("b.mp4")])
        assert len(window.document.project.titles) == count + 2
        window.document.undo_stack.undo()
        assert len(window.document.project.titles) == count


class TestCopyPasteAndAlignment:
    def test_copy_then_paste_into_another_menu(
        self, offscreen_clipboard: QClipboard, window: MainWindow
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play", "btn-scenes"])
        assert window.copy_selection() == 2
        assert window.statusBar().currentMessage() == "2 éléments copiés"
        assert window.act_paste.isEnabled()
        chapters = window.document.project.menus[1]
        assert window.open_menu(chapters.id) is not None
        pasted = window.paste()
        target = window.current_scene()
        assert target is not None and target.menu_id == chapters.id
        assert len(pasted) == 2 and target.selected_ids() == pasted
        assert [element.id for element in chapters.elements][-2:] == pasted
        assert window.document.undo_stack.undoText() == "Coller"

    def test_cut_then_paste_puts_the_element_back_in_place(
        self, offscreen_clipboard: QClipboard, window: MainWindow
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        menu = window.document.project.menus[0]
        logo = menu.elements[2]
        scene.select_ids([logo.id])
        window.cut_selection()
        assert menu.get_element(logo.id) is None
        assert window.document.undo_stack.undoText() == "Couper"
        (pasted,) = window.paste()
        element = menu.get_element(pasted)
        assert element is not None and element.rect == logo.rect  # its place is free again
        assert scene.selected_ids() == [pasted]

    def test_paste_needs_elements_on_the_clipboard(
        self, offscreen_clipboard: QClipboard, window: MainWindow
    ) -> None:
        assert not window.act_paste.isEnabled()
        offscreen_clipboard.setText("texte d'une autre application")
        assert not window.act_paste.isEnabled() and window.paste() == []
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        window.copy_selection()
        assert window.act_paste.isEnabled()  # follows the clipboard
        window.set_simulation(True)
        assert not window.act_paste.isEnabled() and window.paste() == []

    def test_the_keys_copy_elements_in_the_editor_and_text_elsewhere(
        self, qapp: QApplication, offscreen_clipboard: QClipboard, window: MainWindow
    ) -> None:
        window.activateWindow()
        qapp.processEvents()
        assert QApplication.activeWindow() is window
        scene, view = window.current_scene(), window.current_view()
        assert scene is not None and view is not None
        scene.select_ids(["btn-play"])
        table = QTableWidget(1, 1)
        table.setItem(0, 0, QTableWidgetItem("Chapitre 1"))
        window.statusBar().addWidget(table)  # a table of the window, like the chapter list
        table.setCurrentCell(0, 0)
        table.setFocus()
        qapp.processEvents()
        QTest.keyClick(table, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        assert offscreen_clipboard.text() == "Chapitre 1"  # the table copied its cell
        assert not window.act_paste.isEnabled()
        view.setFocus()
        qapp.processEvents()
        QTest.keyClick(view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        assert window.act_paste.isEnabled()  # the canvas copied the selected element
        QTest.keyClick(view, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
        assert len(scene.selected_ids()) == 1 and scene.selected_ids() != ["btn-play"]

    def test_actions_follow_the_selection(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.clearSelection()
        assert not window.act_copy.isEnabled() and not window.act_cut.isEnabled()
        assert not any(action.isEnabled() for action in window.align_actions.values())
        scene.select_ids(["btn-play"])
        assert window.act_copy.isEnabled() and window.act_cut.isEnabled()
        assert all(action.isEnabled() for action in window.align_actions.values())
        assert not any(action.isEnabled() for action in window.distribute_actions.values())
        scene.select_ids(["btn-play", "btn-scenes", "btn-extras"])
        assert all(action.isEnabled() for action in window.distribute_actions.values())

    def test_align_and_distribute(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        menu = window.document.project.menus[0]
        play = menu.get_button("btn-play")
        assert play is not None
        scene.select_ids(["btn-play"])
        assert window.align("hcenter") == 1  # alone: on the menu
        assert play.rect.center[0] == menu.bounds.center[0]
        assert window.align("hcenter") == 0
        assert window.statusBar().currentMessage() == "Rien à déplacer"
        scene.select_ids(["btn-play", "btn-scenes", "btn-extras"])
        assert window.align("left") == 1 and play.rect.x == 160
        assert window.document.undo_stack.undoText() == "Aligner à gauche"
        play.rect = play.rect.moved(0, -50)
        assert window.distribute("vertical") == 1 and play.rect.y == 350
        assert window.distribute("horizontal") == 0  # the same column

    def test_right_click_menu(self, window: MainWindow) -> None:
        view, scene = window.current_view(), window.current_scene()
        assert view is not None and scene is not None
        play = window.document.project.menus[0].get_button("btn-play")
        assert play is not None
        on_play = view.mapFromScene(QPointF(*play.rect.center))
        scene.select_ids(["btn-scenes"])
        menu = window.context_menu(view, on_play)
        assert menu is not None
        assert scene.selected_ids() == ["btn-play"]  # the element under the cursor, alone
        assert {window.act_cut, window.act_copy, window.act_paste} <= set(menu.actions())
        scene.select_ids(["btn-play", "btn-scenes"])
        window.context_menu(view, on_play)
        assert scene.selected_ids() == ["btn-play", "btn-scenes"]  # kept: it includes it
        window.context_menu(view, view.mapFromScene(QPointF(1200, 900)))  # beside them
        assert scene.selected_ids() == [] and not window.act_cut.isEnabled()
        window.set_simulation(True)
        assert window.context_menu(view, on_play) is None


class TestMenus:
    def test_new_menu_is_shown_and_its_removal_takes_it_away(self, window: MainWindow) -> None:
        window.new_menu()
        assert len(window.open_menu_ids()) == 2
        new_id = window.open_menu_ids()[-1]
        assert window.current_scene().menu_id == new_id  # type: ignore[union-attr]
        assert len(menu_names(window)) == 3
        assert window._navigation.menu_list.current_id() == new_id
        window.document.undo_stack.undo()  # undoes the creation: the menu disappears
        assert new_id not in window.open_menu_ids()
        assert len(menu_names(window)) == 2
        assert window.current_scene() is not None  # a menu stays shown

    def test_removing_the_only_menu_opened_shows_the_main_menu(
        self, window: MainWindow, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[str] = []

        def yes(
            _parent: object, title: str, _text: str, _buttons: object, default: object
        ) -> QMessageBox.StandardButton:
            asked.append(title)
            assert default == QMessageBox.StandardButton.No  # Enter keeps the menu
            return QMessageBox.StandardButton.Yes

        monkeypatch.setattr(QMessageBox, "question", yes)
        first, second = window.document.project.menus
        menus = window._navigation.menu_list
        assert window.open_menu_ids() == [first.id]
        click_item(menus, 0)
        QTest.keyClick(menus, Qt.Key.Key_Delete)  # the menu chosen in the panel, not an element
        qapp.processEvents()
        assert asked == ["Supprimer le menu"]
        assert window.document.project.menus == [second]
        scene = window.current_scene()
        assert scene is not None and scene.menu_id == second.id  # no tab to choose it from
        assert menus.current_id() == second.id and window._menu_label.text() == "Menu 1 sur 1"

    def test_the_ampersand_of_the_name_of_a_menu_is_shown(self, window: MainWindow) -> None:
        """A tab takes "&" for the mark of an access key: "Films & bonus" lost its "&", and
        Alt+Space (the "key" it had made) went to that tab. The panel shows the name as it is;
        the tabs behind the editor, hidden, keep it out of the access keys."""
        from PySide6.QtGui import QKeySequence

        menu = window.document.project.menus[0]
        window.document.apply_menu_field(menu.id, "name", "Films & bonus")
        assert menu_names(window)[0] == "Films & bonus"
        assert main_menus(window) == ["Films & bonus"]
        assert window._tabs.tabText(0) == "Films && bonus"  # "&&" is how a tab writes "&"
        assert QKeySequence.mnemonic(window._tabs.tabText(0)).isEmpty()
        other = window.document.project.menus[1]  # not open yet: its tab is made with its name
        window.document.apply_menu_field(other.id, "name", "R&D")
        view = window.open_menu(other.id)
        assert view is not None
        assert menu_names(window)[1] == "R&D"
        assert window._tabs.tabText(window._tabs.indexOf(view)) == "R&&D"

    def test_the_tooltip_of_a_menu_shows_its_name_as_written(self, window: MainWindow) -> None:
        menu = window.document.project.menus[0]
        window.document.apply_menu_field(menu.id, "name", "<b>Bonus</b> <1>")
        document = QTextDocument()
        document.setHtml(window._navigation.menu_list.item(0).toolTip())
        assert document.toPlainText().startswith("<b>Bonus</b> <1> — ")

    def test_renaming_updates_the_panel(self, window: MainWindow) -> None:
        menu = window.document.project.menus[0]
        window.document.apply_menu_field(menu.id, "name", "Accueil")
        assert window._tabs.tabText(0) == "Accueil"
        assert menu_names(window)[0] == "Accueil"
        assert main_menus(window) == ["Accueil"]  # the main menu is marked

    def test_set_main_menu_and_panel_content(self, window: MainWindow) -> None:
        second = window.document.project.menus[1]
        window.set_main_menu(second.id)
        assert window.document.project.top_menu_id == second.id
        assert menu_names(window) == ["Menu principal", "Chapitres"]
        assert main_menus(window) == ["Chapitres"]
        navigation = window._navigation
        assert navigation.menus_label.text() == "MENUS (2)"
        assert navigation.titles_label.text() == "TITRES & VIDÉOS (2)"
        videos = navigation.video_list
        assert [videos.item(row).text() for row in range(videos.count())] == ["Film", "Bonus"]

    def test_a_click_on_its_thumbnail_opens_a_menu(self, window: MainWindow) -> None:
        second = window.document.project.menus[1]
        click_item(window._navigation.menu_list, 1)
        assert window.current_scene().menu_id == second.id  # type: ignore[union-attr]
        assert len(window.open_menu_ids()) == 2
        assert window._menu_label.text() == "Menu 2 sur 2"


class TestFiles:
    def test_save_open_roundtrip_and_clean_state(self, window: MainWindow, tmp_path: Path) -> None:
        window.add_element(ElementKind.TEXT)
        assert window.document.is_modified and window.isWindowModified()
        target = tmp_path / f"disque{FILE_EXTENSION}"
        assert window.save_to(target)
        assert not window.document.is_modified and not window.isWindowModified()
        assert window.document.path == target

        saved = load_project(target)
        # The relative paths of the example start, once saved, from the folder of the project.
        assert saved == map_paths(window.document.project, lambda path: tmp_path / path)

        other = MainWindow(restore_state=False)
        asked: list[list[Path]] = []
        other.ask_missing_folder = lambda missing, note: asked.append(missing)  # open without them
        assert other.open_project_path(target)
        assert other.document.project == saved
        assert not other.document.is_modified
        films, image = tmp_path / "films", tmp_path / "img" / "logo.png"
        assert asked == [[films / "demo.mkv", films / "bonus.mp4", image]]
        assert other.windowTitle().startswith("disque.bdstyler")
        assert "3 fichiers introuvables" in other.statusBar().currentMessage()

    def test_opening_garbage_reports_error_and_keeps_current_project(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        errors: list[tuple[str, str]] = []
        window.report_error = lambda title, text: errors.append((title, text))
        bad = tmp_path / "x.bdstyler"
        bad.write_text("pas du json", encoding="utf-8")
        before = window.document
        assert not window.open_project_path(bad)
        assert errors and "Ouverture impossible" in errors[0][0]
        assert window.document is before

    def test_unsaved_changes_prompt_and_choices(self, window: MainWindow, tmp_path: Path) -> None:
        window.add_element(ElementKind.TEXT)
        asked: list[bool] = []

        def answer(choice: QMessageBox.StandardButton):  # type: ignore[no-untyped-def]
            def ask() -> QMessageBox.StandardButton:
                asked.append(True)
                return choice

            return ask

        window.ask_save_changes = answer(QMessageBox.StandardButton.Cancel)
        assert not window._confirm_discard_changes()
        window.ask_save_changes = answer(QMessageBox.StandardButton.Discard)
        assert window._confirm_discard_changes()
        # "Save" without a path would open a file picker: it is simulated.
        target = tmp_path / "p.bdstyler"
        window.save_as = lambda: window.save_to(target)  # type: ignore[method-assign]
        window.ask_save_changes = answer(QMessageBox.StandardButton.Save)
        assert window._confirm_discard_changes()
        assert target.exists() and len(asked) == 3
        # Clean project: no question.
        window.ask_save_changes = lambda: pytest.fail("must not ask")  # type: ignore[assignment,return-value]
        assert window._confirm_discard_changes()

    def test_close_event_is_refused_when_user_cancels(self, window: MainWindow) -> None:
        window.add_element(ElementKind.TEXT)
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Cancel
        assert not window.close()
        assert window.isVisible()
        window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
        assert window.close()


class TestViewSettings:
    def test_toggles_reach_every_open_scene(self, window: MainWindow) -> None:
        window.new_menu()
        window.act_grid.setChecked(True)
        window.act_links.setChecked(True)
        window.act_snap.setChecked(False)
        window.state_actions[ButtonState.SELECTED].setChecked(True)
        for scene in window._scenes.values():
            assert scene.show_grid and scene.show_navigation and not scene.snap_enabled
            assert scene.preview_state is ButtonState.SELECTED
        window.new_menu()  # a scene created afterwards gets the same settings
        assert window.current_scene().show_grid  # type: ignore[union-attr]

    def test_zoom_actions(self, window: MainWindow, qapp: QApplication) -> None:
        view = window.current_view()
        assert view is not None
        window.zoom_100()
        assert view.zoom == pytest.approx(1.0)
        window.zoom_in()
        assert view.zoom == pytest.approx(1.25)
        window.zoom_out()
        window.zoom_out()
        assert view.zoom == pytest.approx(0.8)
        window.zoom_fit()
        qapp.processEvents()
        assert 0.1 < view.zoom < 1.0
        assert window._zoom_label.text().endswith("%")

    def test_the_panels_hidden_and_their_widths_are_kept(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        first = MainWindow(ProjectDocument(sample_project), restore_state=True)
        # Within the screen of the tests (800 px of width, the frame of the window taken out), or
        # the restored size is clipped to it (``_fit_the_screen``) and the panels with it.
        first.resize(740, 560)
        first.show()
        qapp.processEvents()
        first.act_layers.setChecked(False)
        default = first._splitter.sizes()
        first._splitter.setSizes([220, 180, 320])
        qapp.processEvents()
        widths = first._splitter.sizes()
        assert widths != default
        first.save_window_settings()

        again = MainWindow(ProjectDocument(sample_project), restore_state=True)
        again.show()
        qapp.processEvents()
        assert not again.act_layers.isChecked()
        assert not again._navigation.layers_section.isVisible()
        assert again._navigation.menus_section.isVisible()
        assert again._splitter.sizes() == widths

    def test_simulation_follows_menu_jumps(self, window: MainWindow) -> None:
        window.act_simulation.setChecked(True)
        scene = window.current_scene()
        assert scene is not None and scene.simulation
        assert not window.act_add_text.isEnabled()  # editing disabled
        scene.keyPressEvent(key(Qt.Key.Key_Down))  # "Chapitres"
        scene.keyPressEvent(key(Qt.Key.Key_Return))
        chapters_menu = window.document.project.menus[1]
        assert window.current_scene().menu_id == chapters_menu.id  # type: ignore[union-attr]
        assert window.current_scene().simulation_focus() == "btn-ch1"  # type: ignore[union-attr]
        assert window.statusBar().currentMessage() == "« Chapitres » → menu « Chapitres »"
        window.act_simulation.setChecked(False)
        assert not window.current_scene().simulation  # type: ignore[union-attr]
        assert window.act_add_text.isEnabled()


class TestPlayback:
    """The simulation plays the disc: the movies over the menu, the remote, the disc as it is."""

    @staticmethod
    def start(window: MainWindow) -> MenuScene:
        window.act_simulation.setChecked(True)
        scene = window.current_scene()
        assert scene is not None and scene.simulation
        return scene

    @staticmethod
    def message(window: MainWindow) -> str:
        return window.statusBar().currentMessage()

    def test_a_movie_plays_over_the_menu_then_goes_where_its_end_says(
        self, window: MainWindow
    ) -> None:
        scene = self.start(window)
        assert self.message(window) == (  # the keys of the remote
            "F5 : édition · flèches, Entrée · Début : Top Menu · Pg préc./suiv. : chapitres · "
            "Fin : fin du titre"
        )
        scene.keyPressEvent(key(Qt.Key.Key_Return))  # "Lire le film", the default button
        state = scene.playback()
        assert state is not None and state.screen is Screen.MOVIE
        assert self.message(window) == "« Lire le film » → « Film », chapitre 1"
        scene.keyPressEvent(key(Qt.Key.Key_Down))  # the menu is hidden: nothing moves
        scene.keyPressEvent(key(Qt.Key.Key_Return))
        assert scene.simulation_focus() == "btn-play" and scene.playback() is state
        scene.keyPressEvent(key(Qt.Key.Key_PageDown))
        assert scene.playback_texts()[1] == "Chapitre 2 sur 2 · 10:00"
        assert self.message(window) == "« Film », chapitre 2"
        scene.keyPressEvent(key(Qt.Key.Key_End))  # back to the main menu, the default end
        assert scene.playback() is None and window.current_scene() is scene
        assert self.message(window) == "Fin de « Film » → menu « Menu principal »"

    def test_the_stop_then_top_menu(self, window: MainWindow) -> None:
        window.document.project.titles[1].end_action = Action(kind=ActionKind.NONE)
        scene = self.start(window)
        scene.simulate_click("btn-extras")  # the bonus, which asks for nothing after it
        scene.keyPressEvent(key(Qt.Key.Key_End))
        state = scene.playback()
        assert state is not None and state.screen is Screen.STOPPED
        assert scene.playback_texts() == ["Lecture arrêtée", "Début : Top Menu"]
        scene.keyPressEvent(key(Qt.Key.Key_Home))
        assert scene.playback() is None and scene.simulation_focus() == "btn-play"
        assert self.message(window) == "Top Menu → menu « Menu principal »"

    def test_top_menu_from_another_menu(self, window: MainWindow) -> None:
        scene = self.start(window)
        scene.simulate_click("btn-scenes")
        chapters = window.current_scene()
        assert chapters is not None and chapters is not scene
        chapters.keyPressEvent(key(Qt.Key.Key_Home))
        assert window.current_scene() is scene

    def test_the_menu_chosen_in_the_panel_is_the_one_the_player_shows(
        self, window: MainWindow
    ) -> None:
        scene = self.start(window)
        scene.simulate_click("btn-scenes")
        chapters = window.current_scene()
        assert chapters is not None
        assert window._navigation.menu_list.current_id() == chapters.menu_id
        chapters.simulate_click("btn-ch2")  # the film from its chapter 2, over "Chapitres"
        state = chapters.playback()
        assert state is not None and state.chapter == 2
        click_item(window._navigation.menu_list, 0)  # another menu: the player shows it
        assert window.current_scene() is scene
        assert chapters.playback() is None
        assert self.message(window) == "Menu « Menu principal »"
        scene.keyPressEvent(key(Qt.Key.Key_PageDown))  # no movie: nothing
        assert self.message(window) == "Menu « Menu principal »"

    def test_a_disc_that_cannot_be_made_has_its_menus_simulated(self, window: MainWindow) -> None:
        window.document.project.menus[1].elements.clear()  # "Chapitres" without a button
        scene = self.start(window)
        message = self.message(window)
        assert message.startswith(
            "Simulation des menus seulement, le disque ne peut pas encore être fait : "
        )
        assert "« Chapitres »" in message
        scene.keyPressEvent(key(Qt.Key.Key_Return))  # the film is not played
        assert scene.playback() is None
        assert "→ Lire le titre « Film »" in self.message(window)  # the actions, in words
        scene.keyPressEvent(key(Qt.Key.Key_Home))
        assert self.message(window) == message

    def test_a_change_during_the_simulation_is_played_at_once(self, window: MainWindow) -> None:
        doc = window.document
        film = doc.project.titles[0]
        scene = self.start(window)
        scene.keyPressEvent(key(Qt.Key.Key_Return))
        stop = Action(kind=ActionKind.NONE)
        doc.undo_stack.push(SetFieldCommand.for_title(doc, film.id, "end_action", stop, "Fin"))
        assert scene.playback() is None  # the movie is left: the disc changed
        scene.keyPressEvent(key(Qt.Key.Key_Return))
        scene.keyPressEvent(key(Qt.Key.Key_End))
        state = scene.playback()
        assert state is not None and state.screen is Screen.STOPPED
        ops.add_menu(doc, "Vide")  # its tab opens; without a button, the disc cannot be made
        empty = window.current_scene()
        assert empty is not None and empty is not scene and empty.simulation
        empty.keyPressEvent(key(Qt.Key.Key_Home))
        assert "Le menu « Vide » n'a aucun bouton visible" in self.message(window)
        doc.undo_stack.undo()  # the menu goes: the disc can be made again
        assert window.current_scene() is not empty
        assert self.message(window).startswith("Menu « ")


class TestPopupPlayback:
    """The pop-up menu of a movie in the simulation: the key P is the "Pop-up" key of the remote."""

    KEYS = (
        "F5 : édition · flèches, Entrée · Début : Top Menu · Pg préc./suiv. : chapitres · "
        "Fin : fin du titre"
    )

    @pytest.fixture
    def film(self, sample_project: Project, analysed_title: Callable[..., Title]) -> Title:
        """The film of the sample, analysed, with two sounds, two subtitle tracks and its standard
        pop-up menu."""
        film = sample_project.titles[0]
        analysed = analysed_title(5_400_000, audio=(1, 2), write=False)
        assert analysed.media is not None
        film.media, film.audio_tracks = analysed.media, analysed.audio_tracks
        for track, language in zip(film.audio_tracks, ("fre", "eng"), strict=True):
            track.language = language
        for index, language in ((3, "fre"), (4, "eng")):
            film.media.subtitles.append(
                SubtitleStreamInfo(index=index, codec="subrip", language=language)
            )
            film.subtitle_tracks.append(SubtitleTrack(stream_index=index, language=language))
        film.popup = standard_popup(sample_project, film)
        return film

    @staticmethod
    def shown(window: MainWindow) -> MenuScene:
        scene = window.current_scene()
        assert scene is not None
        return scene

    @staticmethod
    def message(window: MainWindow) -> str:
        return window.statusBar().currentMessage()

    def press(self, window: MainWindow, *keys: Qt.Key) -> None:
        """Keys pressed in the menu that the window shows."""
        for each in keys:
            self.shown(window).keyPressEvent(key(each))

    def choose(self, window: MainWindow, label: str, row: str = "") -> None:
        """A click on the button ``label`` of the pop-up menu, in the part of the menu whose first
        button is ``row`` (two of them may have the same label)."""
        menu = self.shown(window).menu()
        assert menu is not None
        buttons = menu.buttons()
        start = next(i for i, each in enumerate(buttons) if row in ("", each.label))
        button = next(each for each in buttons[start:] if each.label == label)
        self.shown(window).simulate_click(button.id)

    def film_playing(self, window: MainWindow) -> MenuScene:
        """The film started from the main menu, whose scene is given."""
        window.act_simulation.setChecked(True)
        main = self.shown(window)
        self.press(window, Qt.Key.Key_Return)  # "Lire le film", the default button
        state = main.playback()
        assert state is not None and state.screen is Screen.MOVIE
        return main

    def test_p_opens_it_over_the_movie_and_closes_it(self, film: Title, window: MainWindow) -> None:
        main = self.film_playing(window)
        assert main.playback_texts()[-1].endswith("Début : Top Menu · P : menu pop-up")
        self.press(window, Qt.Key.Key_P)
        popup = self.shown(window)
        assert popup is not main and film.popup is not None
        assert popup.menu_id == film.popup.id and popup.simulation
        assert popup.playback() is None and popup.film() is not None  # the movie, behind it
        assert self.message(window) == "Menu pop-up de « Film »"
        self.press(window, Qt.Key.Key_P)
        assert self.shown(window) is popup  # its tab stays, the movie over it
        assert popup.film() is None and popup.playback() is not None
        assert self.message(window) == "Menu pop-up fermé"
        self.press(window, Qt.Key.Key_P, Qt.Key.Key_P, Qt.Key.Key_End)  # and the movie goes on
        assert self.shown(window) is main and main.playback() is None
        assert self.message(window) == "Fin de « Film » → menu « Menu principal »"

    def test_the_arrows_and_enter_use_its_buttons(self, film: Title, window: MainWindow) -> None:
        self.film_playing(window)
        self.press(window, Qt.Key.Key_P)
        popup, menu = self.shown(window), film.popup
        assert menu is not None and popup.simulation_focus() == menu.buttons()[0].id
        self.press(window, Qt.Key.Key_Right, Qt.Key.Key_Return)  # the second sound
        assert self.message(window) == ("« English » : Audio : piste 2 (eng) · Sous-titres : aucun")
        state = popup.playback()
        assert state is not None and (state.audio, state.chapter) == (2, 1)  # closed, playing
        self.press(window, Qt.Key.Key_P)  # open again, from its default button
        assert popup.simulation_focus() == menu.buttons()[0].id
        assert popup.playback_texts()[2] == "Audio : piste 2 (eng) · Sous-titres : aucun"

    def test_a_click_on_each_kind_of_button(self, film: Title, window: MainWindow) -> None:
        main = self.film_playing(window)
        self.press(window, Qt.Key.Key_P)
        self.choose(window, "Français", row="Aucun")  # of the subtitles
        assert self.message(window) == (
            "« Français » : Audio : piste 1 (fre) · Sous-titres : piste 1 (fre)"
        )
        self.press(window, Qt.Key.Key_P)
        self.choose(window, "2")  # a chapter of the same movie
        state = self.shown(window).playback()
        assert state is not None and (state.chapter, state.subtitle) == (2, 1)
        assert self.message(window) == "« 2 » → « Film », chapitre 2"
        self.press(window, Qt.Key.Key_P)
        self.choose(window, "Fermer")
        assert self.message(window) == "« Fermer » : menu pop-up fermé"
        assert self.shown(window).playback_texts()[1] == "Chapitre 2 sur 2 · 10:00"
        self.press(window, Qt.Key.Key_P)
        self.choose(window, "Menu principal")
        assert self.shown(window) is main and main.playback() is None
        assert self.message(window) == "« Menu principal » → menu « Menu principal »"

    def test_a_movie_without_one_says_so(self, film: Title, window: MainWindow) -> None:
        window.act_simulation.setChecked(True)
        main = self.shown(window)
        before = self.message(window)
        self.press(window, Qt.Key.Key_P)  # in a menu of the disc, the key does nothing
        assert self.message(window) == before and main.playback() is None
        main.simulate_click("btn-extras")
        assert "P :" not in main.playback_texts()[-1]
        self.press(window, Qt.Key.Key_P)
        assert self.shown(window) is main and main.playback() is not None
        assert self.message(window) == "« Bonus » n'a pas de menu pop-up."

    def test_the_status_bar_says_the_key_when_the_disc_has_one_only(
        self, film: Title, window: MainWindow
    ) -> None:
        window.act_simulation.setChecked(True)
        assert self.message(window) == f"{self.KEYS} · P : menu pop-up"
        window.act_simulation.setChecked(False)
        assert film.popup is not None
        for button in film.popup.buttons():  # without a button to show, it is not on the disc
            button.visible = False
        window.act_simulation.setChecked(True)
        assert self.message(window) == self.KEYS
        window.act_simulation.setChecked(False)
        film.popup = None
        window.act_simulation.setChecked(True)
        assert self.message(window) == self.KEYS

    def test_from_its_tab_the_movie_plays_with_it_open(
        self, film: Title, window: MainWindow
    ) -> None:
        window.edit_title_popup(film.id)
        popup = self.shown(window)
        window.act_simulation.setChecked(True)
        assert self.shown(window) is popup and popup.film() is not None
        assert popup.playback_texts()[1] == "Chapitre 1 sur 2 · 0:00"
        self.choose(window, "2")
        self.press(window, Qt.Key.Key_P)
        assert popup.playback_texts()[1] == "Chapitre 2 sur 2 · 10:00"  # the movie went on
        window.act_simulation.setChecked(False)  # and the menu is there to edit again
        assert self.shown(window) is popup and popup.film() is None and popup.playback() is None
        assert window.act_add_text.isEnabled() and not window.act_bg_color.isEnabled()

    def test_the_tab_of_one_opened_during_the_simulation(
        self, film: Title, window: MainWindow
    ) -> None:
        """The player shows the menu that the user opens, a pop-up menu over its movie too."""
        window.act_simulation.setChecked(True)
        main = self.shown(window)
        window.edit_title_popup(film.id)
        popup = self.shown(window)
        assert popup is not main and popup.film() is not None
        assert self.message(window) == "Menu pop-up de « Film »"
        click_item(window._navigation.menu_list, 0)  # and a menu of the disc again
        assert self.shown(window) is main and self.message(window) == "Menu « Menu principal »"
        assert popup.film() is None

    def test_one_that_is_not_on_the_disc_leaves_its_movie(
        self, film: Title, window: MainWindow
    ) -> None:
        """Without a button that shows, the disc does not have the menu: from its tab, the movie
        plays alone and the player says why."""
        assert film.popup is not None
        for button in film.popup.buttons():
            button.visible = False
        window.edit_title_popup(film.id)
        popup = self.shown(window)
        window.act_simulation.setChecked(True)
        state = popup.playback()
        assert popup.film() is None and state is not None and state.screen is Screen.MOVIE
        self.press(window, Qt.Key.Key_P)
        assert self.message(window) == "« Film » n'a pas de menu pop-up."

    def test_a_change_during_the_simulation_is_played_at_once(
        self, film: Title, window: MainWindow
    ) -> None:
        doc = window.document
        self.film_playing(window)
        self.press(window, Qt.Key.Key_P)
        popup, menu = self.shown(window), film.popup
        assert menu is not None
        ops.delete_elements(doc, menu.id, [menu.buttons()[0].id])
        assert popup.film() is None  # the movie is left: the disc changed
        self.press(window, Qt.Key.Key_P)  # the disc as it is now, from the menu of the tab
        assert self.shown(window) is popup and popup.playback() is not None
        self.press(window, Qt.Key.Key_P)
        assert popup.film() is not None
        ops.remove_popup(doc, film.id)  # its tab goes, with the menu
        assert self.shown(window) is not popup and self.shown(window).film() is None
        self.press(window, Qt.Key.Key_Home, Qt.Key.Key_Return, Qt.Key.Key_P)
        assert self.message(window) == "« Film » n'a pas de menu pop-up."

    def test_a_disc_that_cannot_be_made_has_its_buttons_said_in_words(
        self, film: Title, window: MainWindow
    ) -> None:
        window.document.project.menus[1].elements.clear()  # "Chapitres" without a button
        window.edit_title_popup(film.id)
        window.act_simulation.setChecked(True)
        popup = self.shown(window)
        assert popup.film() is None and "« Chapitres »" in self.message(window)
        self.choose(window, "English", row="Français")
        assert self.message(window) == "« English » → Choisir la piste audio 2 · English · stéréo"
        self.choose(window, "Fermer")
        assert self.message(window) == "« Fermer » → Fermer le menu"
        self.choose(window, "Menu principal")
        assert self.shown(window) is not popup


class TestPropertiesPanel:
    def test_menu_form_when_nothing_selected(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.clearSelection()
        panel = window._props
        assert window._format_pane.current == PROPERTIES
        assert panel.findChildren(type(panel.widget()))  # the form is built
        assert any(
            w.text() == "Menu principal" and w.isVisible() for w in panel.findChildren(_line_edit())
        )

    def test_editing_a_field_pushes_one_merged_undo_step(self, window: MainWindow) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        panel = window._props
        label_edit = next(e for e in panel.findChildren(_line_edit()) if e.text() == "Lire le film")
        for text in ("L", "Li", "Lis"):
            label_edit.setText(text)
            label_edit.textEdited.emit(text)
        button = window.document.project.menus[0].get_button("btn-play")
        assert button is not None and button.label == "Lis"
        assert window.document.undo_stack.count() == 1
        window.document.undo_stack.undo()
        assert button.label == "Lire le film"
        # after undo the panel reflects the model
        assert any(e.text() == "Lire le film" for e in panel.findChildren(_line_edit()))

    def test_geometry_spinboxes_follow_canvas_moves(self, window: MainWindow) -> None:
        from PySide6.QtWidgets import QSpinBox

        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        panel = window._props
        spins = panel.findChildren(QSpinBox)
        x_spin = spins[0]
        assert x_spin.value() == 160 and x_spin.isVisible()
        from bdstyler.gui import operations as ops

        ops.nudge_elements(window.document, scene.menu_id, ["btn-play"], 5, 0)
        assert x_spin.value() == 165  # refreshed without rebuilding

    def test_navigation_combo_and_default_checkbox(self, window: MainWindow) -> None:
        from PySide6.QtWidgets import QCheckBox

        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-extras"])
        window._format_pane.tabs[NAVIGATION].click()
        panel = window._props
        default_box = next(
            c for c in panel.findChildren(QCheckBox) if c.text().startswith("Sélectionné")
        )
        assert default_box.isVisible() and not default_box.isChecked()
        default_box.setChecked(True)
        assert window.document.project.menus[0].default_button_id == "btn-extras"
        default_box.setChecked(False)
        assert window.document.project.menus[0].default_button_id is None

    def test_a_720p_menu_is_flagged_until_it_is_converted_to_the_disc(
        self, window: MainWindow, menu_size_row: Callable[..., MenuSizeRow]
    ) -> None:
        from bdstyler.models import MenuResolution

        scene = window.current_scene()
        assert scene is not None
        scene.clearSelection()
        panel, doc = window._props, window.document
        menu = doc.project.menus[0]

        row = menu_size_row(panel)
        assert (row.size, row.flagged) == ("1920 × 1080 (celle du disque)", False)
        doc.apply_menu_field(menu.id, "resolution", MenuResolution.HD_720)  # an existing project
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == ("1280 × 720", True)
        assert "le disque 1920 × 1080" in row.note and "converti" in row.note
        assert row.convert.isEnabled()

        count = doc.undo_stack.count()
        row.convert.click()  # the one way out: the menu takes the size of the disc
        assert menu.resolution is MenuResolution.HD_1080
        assert doc.undo_stack.count() == count + 1  # whatever it moved, one step
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == ("1920 × 1080 (celle du disque)", False)

        doc.undo_stack.undo()
        assert menu.resolution is MenuResolution.HD_720
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == ("1280 × 720", True)

    def test_the_menus_of_a_720_disc_are_720_and_a_1080_one_is_flagged(
        self, window: MainWindow, menu_size_row: Callable[..., MenuSizeRow]
    ) -> None:
        from bdstyler.models import MenuResolution, VideoFormat

        scene = window.current_scene()
        assert scene is not None
        scene.clearSelection()
        panel, doc = window._props, window.document
        menu = doc.project.menus[0]
        doc.project.disc.video_format = VideoFormat.HD_720  # what the Compile window now chooses

        doc.apply_menu_field(menu.id, "resolution", MenuResolution.HD_720)
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == ("1280 × 720 (celle du disque)", False)  # nothing to say
        doc.apply_menu_field(menu.id, "resolution", MenuResolution.HD_1080)
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == ("1920 × 1080", True)
        assert "le disque 1280 × 720" in row.note  # what the disc asks for
        assert row.note.count("1920") == 1

    def test_background_rows_follow_the_type_chosen_in_the_panel(self, window: MainWindow) -> None:
        from PySide6.QtWidgets import QComboBox, QFormLayout, QGroupBox, QLabel

        from bdstyler.models import BackgroundKind

        scene = window.current_scene()
        assert scene is not None
        scene.clearSelection()
        panel, doc = window._props, window.document
        menu = doc.project.menus[0]
        assert menu.background.kind is BackgroundKind.COLOR

        def kind_combo() -> QComboBox:
            combos = panel.findChildren(QComboBox)
            return next(c for c in combos if c.count() and c.itemText(0) == "Couleur unie")

        def background() -> tuple[str, list[str]]:
            """The type shown and the labels of the visible rows of the "Fond" group."""
            box = next(b for b in panel.findChildren(QGroupBox) if b.title() == "Fond")
            form = box.layout()
            assert isinstance(form, QFormLayout)
            rows = []
            for row in range(form.rowCount()):
                item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
                label = item.widget() if item is not None else None
                if isinstance(label, QLabel) and form.isRowVisible(row):
                    rows.append(label.text())
            return kind_combo().currentText(), rows

        def choose(text: str) -> None:
            combo = kind_combo()
            index = combo.findText(text)
            combo.setCurrentIndex(index)
            combo.activated.emit(index)

        solid = ("Couleur unie", ["Type", "Couleur"])
        image = ("Image fixe", ["Type", "Couleur", "Image", "Ajustement"])
        video = ("Vidéo en boucle", ["Type", "Couleur", "Vidéo", "Ajustement"])
        assert background() == solid
        choose("Image fixe")  # the menu is not selected again
        assert menu.background.kind is BackgroundKind.IMAGE
        assert background() == image
        choose("Couleur unie")
        assert background() == solid
        choose("Vidéo en boucle")
        assert menu.background.kind is BackgroundKind.VIDEO
        assert background() == video

        doc.undo_stack.undo()
        assert menu.background.kind is BackgroundKind.COLOR
        assert background() == solid
        doc.undo_stack.undo()
        assert menu.background.kind is BackgroundKind.IMAGE
        assert background() == image
        doc.undo_stack.redo()
        doc.undo_stack.redo()
        assert menu.background.kind is BackgroundKind.VIDEO
        assert background() == video

    def test_multiple_selection_shows_message(self, window: MainWindow, qapp: QApplication) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play", "btn-extras"])
        assert window._selection_label.text() == "2 sélectionnés"
        qapp.processEvents()  # the new form is shown
        shown = [w.text() for w in window._props.findChildren(QLabel) if w.isVisible()]
        # where the only commands are that the panel does not offer under it: the stacking order
        assert shown == [
            "2 éléments sélectionnés.\nPour changer leur ordre d'empilement, utilisez les outils "
            "« Organiser » de la barre d'outils.",
            "Zone de la sélection",  # above the fields that move and resize them as one
        ]

    def test_multiple_selection_offers_the_commands_on_the_elements(
        self, window: MainWindow, qapp: QApplication
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play", "btn-extras"])
        qapp.processEvents()
        offered = {
            button.defaultAction(): button
            for button in window._props.findChildren(QToolButton)
            if button.isVisible() and button.defaultAction() is not None
        }
        assert set(offered) == {
            *window.align_actions.values(),
            *window.distribute_actions.values(),
            window.act_group,
            window.act_ungroup,
            window.act_duplicate,
            window.act_delete,
        }
        assert offered[window.act_group].isEnabled()
        assert not offered[window.distribute_actions["horizontal"]].isEnabled()  # three needed
        assert offered[window.act_delete].toolTip().startswith("<b>Supprimer</b>")
        buttons = len(window.document.project.menus[0].elements)
        offered[window.act_duplicate].click()
        assert len(window.document.project.menus[0].elements) == buttons + 2

    def test_a_command_of_the_selection_leaves_the_keyboard_in_the_panel(
        self, window: MainWindow, qapp: QApplication
    ) -> None:
        """Duplicate or Delete, run with the keyboard, rebuild the form with its button: the focus
        went on to the status bar, where Space then opened the view options.
        """
        scene = window.current_scene()
        assert scene is not None
        window.activateWindow()
        scene.select_ids(["btn-play", "btn-extras"])
        qapp.processEvents()

        def button_of(action: QAction) -> QToolButton:
            (button,) = [
                each
                for each in window._props.findChildren(QToolButton)
                if each.isVisible() and each.defaultAction() is action
            ]
            return button

        def press_space() -> None:
            focused = QApplication.focusWidget()
            assert focused is not None
            QTest.keyClick(focused, Qt.Key.Key_Space)
            qapp.processEvents()

        elements = window.document.project.menus[0].elements
        before = len(elements)
        button_of(window.act_duplicate).setFocus(Qt.FocusReason.TabFocusReason)
        for copies in (2, 4):  # the new button does it again
            press_space()
            assert len(elements) == before + copies
            assert QApplication.focusWidget() is button_of(window.act_duplicate)
        button_of(window.act_delete).setFocus(Qt.FocusReason.TabFocusReason)
        press_space()  # the copies selected go, and their buttons with them
        assert len(elements) == before + 2
        assert QApplication.focusWidget() is window.current_view()

    @pytest.mark.parametrize(
        "gesture", [QTest.mouseClick, QTest.mouseDClick], ids=["once", "twice"]
    )
    def test_a_click_on_a_command_of_the_selection_leaves_the_keyboard_to_the_menu(
        self, window: MainWindow, qapp: QApplication, gesture: Callable[..., None]
    ) -> None:
        """Their buttons take no click focus, and the panel took it: the arrows then scrolled it
        instead of moving the elements. A command that is off took it as well.
        """
        scene = window.current_scene()
        view = window.current_view()
        assert scene is not None and view is not None
        window.activateWindow()
        scene.select_ids(["btn-play", "btn-extras"])
        view.setFocus()
        qapp.processEvents()
        handle = window.windowHandle()
        assert handle is not None
        off = window.distribute_actions["horizontal"]  # three elements needed
        commands = [window.align_actions["left"], off]
        if gesture is QTest.mouseClick:
            # Duplicate builds the panel again, and a test sends the second press of a double
            # click before the new buttons are laid out.
            commands.append(window.act_duplicate)
        for action in commands:
            (button,) = [
                each
                for each in window._props.findChildren(QToolButton)
                if each.isVisible() and each.defaultAction() is action
            ]
            at = button.mapTo(window, button.rect().center())
            assert window.childAt(at) is button
            gesture(handle, Qt.MouseButton.LeftButton, pos=at)
            qapp.processEvents()
            assert QApplication.focusWidget() is view, action.text()
        assert not off.isEnabled()

    @pytest.mark.parametrize("name", ["labelPlace-right", "labelPlace-inside"])
    @pytest.mark.parametrize("selected", [["btn-play"], ["btn-play", "btn-scenes"]])
    def test_a_click_on_a_place_of_a_text_leaves_the_keyboard_to_the_menu(
        self, window: MainWindow, qapp: QApplication, selected: list[str], name: str
    ) -> None:
        """The buttons of the places of a video button's text took the keyboard, which the arrows
        then did not give to the elements.
        """
        if name == "labelPlace-inside" and len(selected) == 1:
            pytest.skip("one button has a check box for it")
        title = window.document.project.titles[0]
        title.media = film_media()
        for element_id in ("btn-play", "btn-scenes"):
            button = window.document.project.menus[0].get_button(element_id)
            assert button is not None
            button.thumbnail_title_id = title.id
        scene = window.current_scene()
        view = window.current_view()
        assert scene is not None and view is not None
        window.activateWindow()
        scene.select_ids(selected)
        view.setFocus()
        qapp.processEvents()
        handle = window.windowHandle()
        assert handle is not None
        (place,) = [
            each for each in window._props.findChildren(QPushButton, name) if each.isVisible()
        ]
        window._props.ensureWidgetVisible(place)
        qapp.processEvents()
        at = place.mapTo(window, place.rect().center())
        assert window.childAt(at) is place
        QTest.mouseClick(handle, Qt.MouseButton.LeftButton, pos=at)
        qapp.processEvents()
        assert QApplication.focusWidget() is view

    @pytest.mark.parametrize("where", ["panel", "toolbar"])
    def test_group_and_ungroup_run_from_the_keyboard_give_it_back_to_the_menu(
        self, window: MainWindow, qapp: QApplication, where: str
    ) -> None:
        """Their button is disabled by what it does: Qt gave the focus to the next command, where
        a second Space dissolved the group just made, or duplicated the selection.
        """
        scene = window.current_scene()
        view = window.current_view()
        assert scene is not None and view is not None
        window.activateWindow()
        (ring,) = view.findChildren(FocusRing)
        handle = window.windowHandle()
        assert handle is not None
        stack = window.document.undo_stack
        elements = window.document.project.menus[0].elements

        def button_of(action: QAction) -> QToolButton:
            buttons = (
                window._toolbar.buttons.values()
                if where == "toolbar"
                else window._props.findChildren(QToolButton)
            )
            (button,) = [
                each for each in buttons if each.isVisible() and each.defaultAction() is action
            ]
            return button

        def press_space() -> None:
            QTest.keyClick(handle, Qt.Key.Key_Space)
            qapp.processEvents()

        scene.select_ids(["btn-play", "btn-extras"])
        qapp.processEvents()
        for action in (window.act_group, window.act_ungroup):
            button_of(action).setFocus(Qt.FocusReason.TabFocusReason)
            done = stack.index()
            press_space()
            assert stack.index() == done + 1 and not action.isEnabled()
            assert QApplication.focusWidget() is view and ring.isVisible()
            before = (stack.index(), scene.selected_ids(), len(elements))
            press_space()  # nothing is done on the menu by it
            assert (stack.index(), scene.selected_ids(), len(elements)) == before

    def test_the_only_menu_undone_leaves_the_keyboard_in_the_window(
        self, qapp: QApplication
    ) -> None:
        """With no menu left to take the keyboard from a button that the undo disables, Qt moves
        it on: it was let go, and the next Tab started again from the title bar.
        """
        window = MainWindow(ProjectDocument(Project()), restore_state=False)
        window.show()
        window.activateWindow()
        qapp.processEvents()
        assert window.current_view() is None
        window.act_new_menu.trigger()
        qapp.processEvents()
        (button,) = [
            each
            for each in window._toolbar.buttons.values()
            if each.defaultAction() is window.act_add_text
        ]
        button.setFocus(Qt.FocusReason.TabFocusReason)
        assert QApplication.focusWidget() is button
        window.document.undo_stack.undo()
        qapp.processEvents()
        assert window.current_view() is None and not button.isEnabled()
        assert QApplication.focusWidget() not in (None, button)

    def test_the_menu_given_the_keyboard_back_is_ringed_after_the_keys_only(
        self, window: MainWindow, qapp: QApplication
    ) -> None:
        """Delete run from the keyboard gave the focus back to the menu without a ring: nothing
        said where it had gone. A click shows none, as anywhere else.
        """
        scene = window.current_scene()
        view = window.current_view()
        assert scene is not None and view is not None
        window.activateWindow()
        (ring,) = view.findChildren(FocusRing)
        handle = window.windowHandle()  # what is typed and clicked comes through it
        assert handle is not None

        def offered(action: QAction) -> QToolButton:
            (button,) = [
                each
                for each in window._props.findChildren(QToolButton)
                if each.isVisible() and each.defaultAction() is action
            ]
            return button

        def select_with_the_keyboard_on(action: QAction) -> None:
            scene.select_ids(["btn-play", "btn-extras"])
            qapp.processEvents()
            offered(action).setFocus(Qt.FocusReason.TabFocusReason)
            assert not ring.isVisible()

        def menu_has_the_keyboard() -> bool:
            qapp.processEvents()
            assert QApplication.focusWidget() is view
            return ring.isVisible()

        select_with_the_keyboard_on(window.act_delete)
        QTest.keyClick(handle, Qt.Key.Key_Space)
        assert menu_has_the_keyboard()

        window.document.undo_stack.undo()
        select_with_the_keyboard_on(window.act_duplicate)
        # "Delete" of the layers takes no focus: the click leaves it on the button of the panel
        (delete,) = [
            each
            for each in window._navigation.layer_tools
            if each.defaultAction() is window.act_delete
        ]
        place = delete.mapTo(window, delete.rect().center())
        no_modifier = Qt.KeyboardModifier.NoModifier
        QTest.mouseClick(handle, Qt.MouseButton.LeftButton, no_modifier, place)
        assert not menu_has_the_keyboard()

        window.document.undo_stack.undo()
        select_with_the_keyboard_on(window.act_duplicate)
        QTest.keyClick(handle, Qt.Key.Key_Delete)  # a shortcut, the keys again
        assert menu_has_the_keyboard()

    def test_text_element_panel_edits_text(self, window: MainWindow) -> None:
        from PySide6.QtWidgets import QPlainTextEdit

        menu = window.document.project.menus[0]
        text = next(e for e in menu.elements if isinstance(e, TextElement))
        window.current_scene().select_ids([text.id])  # type: ignore[union-attr]
        editor = window._props.findChild(QPlainTextEdit)
        assert editor is not None and editor.toPlainText() == "Mon disque Blu-ray"
        assert editor.isVisible()
        editor.setPlainText("Autre titre")
        assert text.text == "Autre titre"

    def test_a_text_edited_keeps_its_no_break_spaces(self, window: MainWindow) -> None:
        from PySide6.QtWidgets import QPlainTextEdit

        menu = window.document.project.menus[0]
        text = next(e for e in menu.elements if isinstance(e, TextElement))
        text.text = "Voyage\u00a0: Paris"  # as French typography writes it
        window.current_scene().select_ids([text.id])  # type: ignore[union-attr]
        editor = window._props.findChild(QPlainTextEdit)
        assert editor is not None
        editor.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(editor, "x")
        QTest.keyClick(editor, Qt.Key.Key_Backspace)
        assert text.text == "Voyage\u00a0: Paris"
        QTest.keyClick(editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        QTest.keyClick(editor, Qt.Key.Key_Return)
        assert text.text == "Voyage\u00a0: Paris\n\n"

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

    def test_the_note_about_a_copied_video_follows_the_video_combo(
        self,
        window: MainWindow,
        with_a_thumbnail: Callable[..., Title],
        choose_encoding: Callable[..., None],
    ) -> None:
        film = with_a_thumbnail(window.document.project)
        window.show_title(film.id)
        assert window._format_pane.current == TITLE and window._title_panel.isVisible()
        note = window._title_panel.chapters.preview.note_label
        assert note.isHidden()
        choose_encoding(window._title_panel, EncodingMode.REMUX)
        assert note.isVisible()
        choose_encoding(window._title_panel, EncodingMode.AUTO)
        assert note.isHidden()

    def test_the_chapters_of_a_title_are_detected_from_its_panel_with_one_undo_step(
        self,
        window: MainWindow,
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
        window: MainWindow,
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


class TestShapes:
    def test_the_menu_of_the_shapes_adds_each_one(self, window: MainWindow) -> None:
        menu = window.document.project.menus[0]
        offered = window.act_add_shape.menu()
        assert offered is not None and offered.actions() == list(window.shape_actions.values())
        assert list(window.shape_actions) == list(ShapeKind)
        for shape, action in window.shape_actions.items():
            action.trigger()
            added = menu.elements[-1]
            assert isinstance(added, ShapeElement) and added.shape is shape
            assert added.corner_radius > 0 or shape not in (
                ShapeKind.RECTANGLE,
                ShapeKind.SPEECH_BUBBLE,
            )
        window.add_element(ElementKind.SHAPE)  # the shortcut of old: a rectangle
        added = menu.elements[-1]
        assert isinstance(added, ShapeElement) and added.shape is ShapeKind.RECTANGLE

    def test_the_toolbar_button_opens_the_list(self, window: MainWindow) -> None:
        button = window._toolbar.buttons["Forme"]
        assert button.isVisible() and button.defaultAction() is window.act_add_shape
        assert button.popupMode() == QToolButton.ToolButtonPopupMode.InstantPopup

    def test_no_shape_is_added_in_the_simulation(self, window: MainWindow) -> None:
        window.act_simulation.setChecked(True)
        assert not window.act_add_shape.isEnabled()
        assert not window._toolbar.buttons["Forme"].isEnabled()
        assert not any(action.isEnabled() for action in window.shape_actions.values())
        window.act_simulation.setChecked(False)
        assert window._toolbar.buttons["Forme"].isEnabled()
        assert all(action.isEnabled() for action in window.shape_actions.values())

    def test_every_shape_turns_and_the_corners_follow_the_shape(self, window: MainWindow) -> None:
        window.shape_actions[ShapeKind.RECTANGLE].trigger()
        shape = window.document.project.menus[0].elements[-1]
        assert isinstance(shape, ShapeElement)
        panel = window._props

        def combo(first: str) -> QComboBox:
            combos = panel.findChildren(QComboBox)
            return next(c for c in combos if c.count() and c.itemText(0) == first)

        def rotation() -> QSpinBox:
            for spin in panel.findChildren(QSpinBox):
                form = spin.parentWidget().layout()
                label = form.labelForField(spin) if isinstance(form, QFormLayout) else None
                if isinstance(label, QLabel) and label.text() == "Rotation":
                    return spin
            raise AssertionError("no row for the rotation")

        def radius() -> QSpinBox:
            return next(s for s in panel.findChildren(QSpinBox) if s.maximum() == 500)

        def choose(box: QComboBox, text: str) -> None:
            index = box.findText(text)
            box.setCurrentIndex(index)
            box.activated.emit(index)

        # The corners are on the "Style" tab, the shape and its rotation on "Properties".
        window._format_pane.tabs[STYLE].click()
        assert radius().isVisible() and not rotation().isVisible()
        window._format_pane.tabs[PROPERTIES].click()
        assert rotation().isVisible() and not radius().isVisible()
        assert rotation().isEnabled() and radius().isEnabled()  # a rectangle turns as well
        choose(combo("Rectangle"), "Étoile")
        assert shape.shape is ShapeKind.STAR
        assert rotation().isEnabled() and not radius().isEnabled()
        rotation().setValue(135)
        assert shape.rotation == 135
        choose(combo("Rectangle"), "Bulle de dialogue")
        assert shape.shape is ShapeKind.SPEECH_BUBBLE
        assert rotation().isEnabled() and radius().isEnabled()
        choose(combo("Rectangle"), "Ellipse")
        assert shape.shape is ShapeKind.ELLIPSE
        assert rotation().isEnabled() and not radius().isEnabled()
        undo = window.document.undo_stack.undo
        undo()
        assert shape.shape is ShapeKind.SPEECH_BUBBLE and radius().isEnabled()
        for _ in range(3):
            undo()
        assert shape.shape is ShapeKind.RECTANGLE and shape.rotation == 0
        assert rotation().value() == 0 and rotation().isEnabled() and radius().isEnabled()


class TestActionsEditor:
    def make(self, qapp: QApplication, project: Project, actions: list[Action]) -> ActionsEditor:
        editor = ActionsEditor()
        editor.set_data(actions, project)
        return editor

    def test_an_empty_list_says_how_to_add_an_action(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        editor = self.make(qapp, sample_project, [])
        editor.resize(300, 320)
        viewport = editor._list.viewport()

        def colors_painted() -> int:
            image = viewport.grab().toImage()
            return len(
                {image.pixel(x, y) for x in range(image.width()) for y in range(image.height())}
            )

        assert editor._list.count() == 0 and colors_painted() > 1  # words, not a bare list
        assert editor._list.accessibleDescription() == "Aucune action. Ajoutez-en une avec +."
        editor._add()
        assert editor._list.count() == 1 and editor._list.accessibleDescription() == ""

    def test_the_list_has_a_name_for_a_screen_reader(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        editor = self.make(qapp, sample_project, [])  # empty, its description says how to fill it
        assert editor._list.accessibleName() == "Actions à la validation"

    def test_a_long_action_is_cut_short_and_said_whole_in_its_tooltip(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        sample_project.titles[0].name = "Le grand voyage " * 8
        ids = [title.id for title in sample_project.titles]
        action = Action(kind=ActionKind.PLAY_TITLES, title_ids=ids)
        editor = self.make(qapp, sample_project, [action])
        editor.resize(300, 600)
        editor.show()
        qapp.processEvents()
        item = editor._list.item(0)
        assert item is not None and sample_project.titles[0].name in item.text()
        assert item.toolTip() == item.text()
        assert editor._list.horizontalScrollBar().maximum() == 0
        editor.close()

    def test_a_tooltip_says_a_name_that_looks_like_rich_text_as_written(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        sample_project.titles[0].name = "<i>Alien</i>"
        ids = [title.id for title in sample_project.titles]
        action = Action(kind=ActionKind.PLAY_TITLES, title_ids=ids)
        editor = self.make(qapp, sample_project, [action])
        item, title = editor._list.item(0), editor._titles.item(0)
        assert item is not None and title is not None
        for tooltip, written in ((item.toolTip(), item.text()), (title.toolTip(), "<i>Alien</i>")):
            shown = QTextDocument()
            shown.setHtml(tooltip)
            assert shown.toPlainText() == written

    def test_edit_flow_emits_copies(self, qapp: QApplication, sample_project: Project) -> None:
        editor = self.make(qapp, sample_project, [])
        emitted: list[list[Action]] = []
        editor.changed.connect(emitted.append)
        editor._add()
        assert emitted[-1][0].kind is ActionKind.JUMP_TITLE
        assert emitted[-1][0].title_id == sample_project.titles[0].id

        editor._kind.activated.emit(
            [
                k
                for k, _ in __import__(
                    "bdstyler.gui.properties_panel", fromlist=["x"]
                )._ACTION_KINDS
            ].index(ActionKind.PLAY_CHAPTER)
        )
        assert emitted[-1][0].kind is ActionKind.PLAY_CHAPTER
        editor._number.setValue(2)
        assert emitted[-1][0].chapter_number == 2
        emitted[-1][0].chapter_number = 99  # modifying the copy does not touch the editor
        assert editor.current_actions()[0].chapter_number == 2

    def test_order_remove_and_menu_target(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        first = Action(kind=ActionKind.SET_AUDIO, stream_number=2)
        second = Action(kind=ActionKind.JUMP_MENU)
        editor = self.make(qapp, sample_project, [first, second])
        emitted: list[list[Action]] = []
        editor.changed.connect(emitted.append)
        editor._list.setCurrentRow(1)
        editor._move(-1)
        assert [a.kind for a in emitted[-1]] == [ActionKind.JUMP_MENU, ActionKind.SET_AUDIO]
        editor._remove()
        assert [a.kind for a in emitted[-1]] == [ActionKind.SET_AUDIO]

    def test_subtitle_zero_means_disabled(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        editor = self.make(
            qapp, sample_project, [Action(kind=ActionKind.SET_SUBTITLE, stream_number=3)]
        )
        emitted: list[list[Action]] = []
        editor.changed.connect(emitted.append)
        editor._number.setValue(0)
        assert emitted[-1][0].stream_number is None

    def test_broken_reference_is_displayed_not_hidden(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        editor = self.make(
            qapp, sample_project, [Action(kind=ActionKind.JUMP_TITLE, title_id="disparu")]
        )
        assert editor._target.currentText() == "(introuvable)"

    def test_choosing_the_same_kind_again_changes_nothing(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        """Clicking in the list of kinds the entry it already shows used to make a new action of
        that kind: the title chosen went back to the first one, the chapter to 1, and an undo
        step said so."""
        second = sample_project.titles[-1].id
        action = Action(kind=ActionKind.PLAY_CHAPTER, title_id=second, chapter_number=3)
        editor = self.make(qapp, sample_project, [action])
        emitted: list[list[Action]] = []
        editor.changed.connect(emitted.append)
        editor._kind.activated.emit(editor._kind.currentIndex())
        assert emitted == []
        assert editor.current_actions() == [action]
        assert editor._number.value() == 3

    def test_an_action_without_a_title_does_not_show_the_first_title(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        """An action made while the project had no title has none; the form showed the first
        title of the project, as if the button went there."""
        editor = self.make(qapp, sample_project, [Action(kind=ActionKind.JUMP_TITLE)])
        assert editor._target.currentText() == "(aucun)"
        emitted: list[list[Action]] = []
        editor.changed.connect(emitted.append)
        editor._target.activated.emit(1)  # the first title, chosen for good
        assert emitted[-1][0].title_id == sample_project.titles[0].id
        editor.set_data(emitted[-1], sample_project)  # what the inspector does with a change
        assert editor._target.currentText() == sample_project.titles[0].name
        assert editor._target.findText("(aucun)") == -1


class TestActionsOfAPopupMenu:
    """The actions of a button of a pop-up menu: they act on the title that has the menu, so that
    its chapters and its tracks are chosen by name, in a list."""

    @pytest.fixture
    def film(self, sample_project: Project, analysed_title: Callable[..., Title]) -> Title:
        """The film of the sample, analysed, with two sounds and a subtitle track."""
        film = sample_project.titles[0]
        analysed = analysed_title(5_400_000, audio=(1, 2), write=False)
        assert analysed.media is not None
        film.media, film.audio_tracks = analysed.media, analysed.audio_tracks
        for track, language in zip(film.audio_tracks, ("fre", "eng"), strict=True):
            track.language = language
        for stream in film.media.audio:
            stream.channels = 6
        film.media.subtitles = [SubtitleStreamInfo(index=3, codec="subrip", language="fre")]
        film.subtitle_tracks = [SubtitleTrack(stream_index=3, language="fre")]
        return film

    @staticmethod
    def make(project: Project, film: Title | None, *actions: Action) -> ActionsEditor:
        editor = ActionsEditor()
        editor.set_data(actions, project, film)
        return editor

    @staticmethod
    def listed(combo: QComboBox) -> list[str]:
        return [combo.itemText(index) for index in range(combo.count())]

    @staticmethod
    def choose(combo: QComboBox, text: str) -> None:
        index = combo.findText(text)
        assert index >= 0
        combo.setCurrentIndex(index)
        combo.activated.emit(index)  # what a click in the list does

    @staticmethod
    def rows(editor: ActionsEditor) -> list[str]:
        return [editor._list.item(row).text() for row in range(editor._list.count())]

    def test_the_tracks_and_the_chapters_are_chosen_in_a_list(
        self, qapp: QApplication, sample_project: Project, film: Title
    ) -> None:
        editor = self.make(sample_project, film, Action(kind=ActionKind.SET_AUDIO, stream_number=1))
        emitted: list[list[Action]] = []
        editor.changed.connect(emitted.append)
        combo = editor._choice
        assert not combo.isHidden() and editor._number.isHidden()
        assert editor._choice_label.text() == "Piste audio"
        assert self.listed(combo) == ["1 · Français · 5.1", "2 · English · 5.1"]
        self.choose(combo, "2 · English · 5.1")
        assert emitted[-1] == [Action(kind=ActionKind.SET_AUDIO, stream_number=2)]
        assert self.rows(editor) == ["Choisir la piste audio 2 · English · 5.1"]

        self.choose(editor._kind, "Choisir les sous-titres")
        assert self.listed(combo) == ["Désactivés", "1 · Français"]
        assert emitted[-1] == [Action(kind=ActionKind.SET_SUBTITLE)]  # none, first of the list
        self.choose(combo, "1 · Français")
        assert emitted[-1] == [Action(kind=ActionKind.SET_SUBTITLE, stream_number=1)]
        self.choose(combo, "Désactivés")
        assert emitted[-1] == [Action(kind=ActionKind.SET_SUBTITLE)]

        self.choose(editor._kind, "Lire à partir d'un chapitre")
        assert self.listed(combo) == ["1 · Début · 0:00", "2 · Milieu · 10:00"]
        self.choose(combo, "2 · Milieu · 10:00")
        chapter = Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)
        assert emitted[-1] == [chapter]

    def test_a_new_action_proposes_a_chapter_of_the_title(
        self, qapp: QApplication, sample_project: Project, film: Title
    ) -> None:
        bonus = sample_project.titles[1]
        editor = self.make(sample_project, bonus)
        emitted: list[list[Action]] = []
        editor.changed.connect(emitted.append)
        editor._add()
        assert emitted[-1] == [Action(kind=ActionKind.PLAY_CHAPTER, title_id=bonus.id)]
        self.choose(editor._kind, "Lire un titre")
        assert emitted[-1] == [Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)]

    def test_the_other_titles_and_the_menus_of_the_disc_stay_available(
        self, qapp: QApplication, sample_project: Project, film: Title
    ) -> None:
        """A pop-up menu is nobody's target; the chapters are those of the title chosen."""
        film.popup = standard_popup(sample_project, film)
        editor = self.make(
            sample_project,
            film,
            Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2),
        )
        assert self.listed(editor._target) == ["Film", "Bonus"]
        self.choose(editor._target, "Bonus")  # which has no chapter to list: a number is asked
        assert editor._choice.isHidden() and not editor._number.isHidden()
        assert editor._number.value() == 2 and editor.current_actions()[0].chapter_number == 2
        self.choose(editor._target, "Film")
        assert editor._choice.currentText() == "2 · Milieu · 10:00"
        self.choose(editor._kind, "Aller à un menu")
        assert self.listed(editor._target) == [
            "(menu principal)",
            "Menu principal",
            "Chapitres",
        ]

    def test_a_number_that_the_title_does_not_have_is_shown(
        self, qapp: QApplication, sample_project: Project, film: Title
    ) -> None:
        editor = self.make(sample_project, film, Action(kind=ActionKind.SET_AUDIO, stream_number=7))
        assert editor._choice.currentText() == "7 · (introuvable)"
        assert editor.current_actions()[0].stream_number == 7  # and is not changed
        self.choose(editor._choice, "1 · Français · 5.1")
        assert editor.current_actions()[0].stream_number == 1

    def test_a_title_that_is_not_analysed_has_its_numbers(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        bonus = sample_project.titles[1]
        editor = self.make(
            sample_project, bonus, Action(kind=ActionKind.SET_AUDIO, stream_number=2)
        )
        assert editor._choice.isHidden() and editor._number.value() == 2

    def test_a_button_without_an_action_closes_the_menu(
        self, qapp: QApplication, sample_project: Project, film: Title
    ) -> None:
        editor = self.make(sample_project, film)
        assert self.rows(editor) == ["Fermer le menu"]
        item = editor._list.item(0)
        assert item.flags() == Qt.ItemFlag.NoItemFlags  # it says it, there is nothing to choose
        assert editor._list.currentRow() == -1 and editor.current_actions() == []
        assert editor._kind.isHidden() or not editor._kind.isEnabled()
        assert not editor._closes.isHidden()
        assert "Chaque bouton referme le menu pop-up" in editor._closes.text()
        editor._add()
        assert self.rows(editor) == ["Lire « Film » au chapitre 1"]
        self.choose(editor._kind, "Fermer le menu")
        assert editor.current_actions() == [Action(kind=ActionKind.NONE)]
        editor._remove()
        assert self.rows(editor) == ["Fermer le menu"] and editor.current_actions() == []

    def test_the_buttons_of_the_menus_of_the_disc_are_as_before(
        self, qapp: QApplication, sample_project: Project, film: Title
    ) -> None:
        """Any title may be playing when they are pressed: their tracks are numbers."""
        editor = self.make(sample_project, film, Action(kind=ActionKind.SET_AUDIO, stream_number=2))
        editor.set_data([Action(kind=ActionKind.SET_AUDIO, stream_number=2)], sample_project)
        assert editor._choice.isHidden() and editor._number.value() == 2
        assert self.rows(editor) == ["Choisir la piste audio 2"]
        assert editor._closes.isHidden() and editor._kind.findText("Fermer le menu") == -1
        editor.set_data([], sample_project)
        assert self.rows(editor) == []


def _line_edit():  # type: ignore[no-untyped-def]
    from PySide6.QtWidgets import QLineEdit

    return QLineEdit


def test_main_function_creates_application_once(qapp: QApplication) -> None:
    from bdstyler.gui.app import create_application

    assert create_application([]) is qapp


def test_qt_standard_buttons_speak_french(qapp: QApplication) -> None:
    from PySide6.QtCore import QCoreApplication

    from bdstyler.gui.app import install_qt_translations

    translator = install_qt_translations(qapp, "fr")
    assert translator is not None
    try:
        assert QCoreApplication.translate("QPlatformTheme", "Cancel") == "Annuler"
        assert QCoreApplication.translate("QPlatformTheme", "Save") == "Enregistrer"
    finally:
        qapp.removeTranslator(translator)  # the other tests keep the original texts


def test_qt_needs_no_translation_in_english(qapp: QApplication) -> None:
    from bdstyler.gui.app import install_qt_translations

    assert install_qt_translations(qapp, "en") is None  # Qt is written in English


def test_unused_imports_for_type_checkers(qapp: QApplication) -> None:
    # Keeps the names imported for the annotations above (Button, Menu, PropertiesPanel).
    assert Button and Menu and PropertiesPanel


class TestRecentProjects:
    """The recent projects: in the File view, and in the menu bar of macOS."""

    def test_saving_fills_the_recent_lists_most_recent_first(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        first, second = tmp_path / "a.bdstyler", tmp_path / "b & c.bdstyler"
        assert window.save_to(first) and window.save_to(second)
        assert window.settings_store.settings.recent_projects == [second, first]
        window.open_backstage(HOME)
        for recent in (window._backstage.home_recent, window._backstage.recent_list):
            assert recent.values() == [str(second), str(first)]
            assert [recent.item(row).text() for row in range(recent.count())] == [
                "b & c.bdstyler",
                "a.bdstyler",
            ]
        assert [action.text() for action in window.recent_actions()] == [  # the menu of macOS
            "&1  b && c.bdstyler",
            "&2  a.bdstyler",
        ]

    def test_a_recent_entry_opens_its_project(
        self, window: MainWindow, qapp: QApplication, tmp_path: Path
    ) -> None:
        target = tmp_path / "a.bdstyler"
        assert window.save_to(target)
        window.ask_missing_folder = lambda missing, note: None
        view = window._backstage

        def new_blank_project() -> None:
            window.new_project()  # File > New: the templates
            assert window._backstage_open() and view.current_page == NEW
            view.gallery.setCurrentRow(view.gallery.values().index(BLANK))
            view.create_button.click()
            assert window.document.path is None and not window._backstage_open()

        new_blank_project()
        window.open_backstage(HOME)
        qapp.processEvents()
        click_item(view.home_recent, 0)
        assert window.document.path == target and not window._backstage_open()

        new_blank_project()
        window.open_backstage(OPEN)
        qapp.processEvents()
        click_item(view.recent_list, 0)
        assert window.document.path == target and not window._backstage_open()

        new_blank_project()
        window.recent_actions()[0].trigger()  # the menu of macOS
        assert window.document.path == target

    def test_a_vanished_project_leaves_the_list(
        self, window: MainWindow, qapp: QApplication, tmp_path: Path
    ) -> None:
        errors: list[str] = []
        window.report_error = lambda title, text: errors.append(title)
        target = tmp_path / "a.bdstyler"
        assert window.save_to(target)
        window.open_backstage(OPEN)
        qapp.processEvents()
        target.unlink()  # while the File view lists it
        click_item(window._backstage.recent_list, 0)
        assert errors == ["Projet introuvable"]
        assert window._backstage.recent_list.values() == []
        assert window._backstage.home_recent.values() == []
        assert window.settings_store.settings.recent_projects == []
        assert window.recent_actions() == []
        assert not window._recent_menu.menuAction().isEnabled()

    def test_the_list_can_be_cleared(self, window: MainWindow, tmp_path: Path) -> None:
        assert window.save_to(tmp_path / "a.bdstyler")
        window.open_backstage(OPEN)
        assert window._backstage.recent_list.count() == 1
        window._backstage.clear_button.click()
        assert window._backstage.recent_list.count() == 0
        assert window._backstage.home_recent.count() == 0
        assert window.settings_store.settings.recent_projects == []
        assert window.recent_actions() == []

    def test_recent_projects_are_kept_in_the_settings_file(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path
    ) -> None:
        settings_file = tmp_path / "config" / "settings.json"
        win = MainWindow(
            ProjectDocument(sample_project),
            restore_state=False,
            settings=SettingsStore(settings_file),
        )
        assert win.save_to(tmp_path / "p.bdstyler")
        assert SettingsStore(settings_file).settings.recent_projects == [tmp_path / "p.bdstyler"]


class TestMissingFiles:
    def test_missing_files_are_searched_in_the_chosen_folders(
        self, qapp: QApplication, tmp_path: Path
    ) -> None:
        lost = tmp_path / "ancien" / "film.mkv"
        project = Project.new("Déplacé")
        project.add_title(Title(name="Film", source_path=lost))
        target = tmp_path / "projet" / "p.bdstyler"
        save_project(project, target)
        found = tmp_path / "nouveau" / "sous-dossier" / "film.mkv"
        found.parent.mkdir(parents=True)
        found.write_bytes(b"x")
        (tmp_path / "vide").mkdir()

        win = MainWindow(restore_state=False)
        asked: list[tuple[list[Path], str]] = []
        answers = iter([tmp_path / "vide", tmp_path / "nouveau"])

        def ask(missing: list[Path], note: str) -> Path | None:
            asked.append((missing, note))
            return next(answers)

        win.ask_missing_folder = ask
        assert win.open_project_path(target)
        assert win.document.project.titles[0].source_path == found
        assert win.document.is_modified  # path fixed: to be saved
        assert asked == [
            ([lost], ""),
            ([lost], f"Aucun n'a été retrouvé dans « {tmp_path / 'vide'} »."),
        ]
        assert "1 fichier retrouvé" in win.statusBar().currentMessage()

    def test_a_stopped_search_asks_for_a_folder_again(
        self, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        lost = tmp_path / "ancien" / "film.mkv"
        project = Project.new("Déplacé")
        project.add_title(Title(name="Film", source_path=lost))
        target = tmp_path / "projet" / "p.bdstyler"
        save_project(project, target)
        found = tmp_path / "nouveau" / "film.mkv"
        found.parent.mkdir(parents=True)
        found.write_bytes(b"x")
        stops = iter([True, False])

        def stopped_once(parent: object, text: str, task: Callable[[TaskContext], T]) -> T:
            if next(stops):
                raise OperationCancelled
            return task(TaskContext())

        monkeypatch.setattr(project_files, "run_task", stopped_once)
        win = MainWindow(restore_state=False)
        notes: list[str] = []

        def ask(missing: list[Path], note: str) -> Path | None:
            notes.append(note)
            return tmp_path / "nouveau"

        win.ask_missing_folder = ask
        assert win.open_project_path(target)
        assert win.document.project.titles[0].source_path == found
        assert notes == ["", f"Recherche dans « {tmp_path / 'nouveau'} » annulée."]


class TestPreferences:
    def test_preferences_are_in_the_file_view(self, window: MainWindow) -> None:
        window._header.file_button.click()
        assert window._backstage_open()
        button = next(
            b for b, a in window._backstage.command_buttons if a is window.act_preferences
        )
        assert button.isVisible() and button.isEnabled()
        button.click()
        assert not window._backstage_open()
        (dialog,) = window.findChildren(PreferencesDialog)
        assert dialog.isVisible()
        dialog.reject()
        assert window.act_preferences in window._searchable_commands()  # and Alt+Q finds it
