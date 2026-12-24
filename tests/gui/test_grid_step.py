"""The step of the grid (5, 10, 20 or 40 pixels of the menu): the command, where the window
has it, what it changes in the open menus, and how it is kept in the settings.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QToolButton

from bdstyler import i18n
from bdstyler.core.settings import DEFAULT_GRID_STEP, GRID_STEPS, SettingsStore
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.shell.status_bar import ViewButton
from bdstyler.models import Project


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "settings.json"


@pytest.fixture
def french() -> Iterator[None]:
    """The language of the tests again after a test that installs another one."""
    previous = i18n.current_language()
    yield
    i18n.install(previous)


def make(project: Project, path: Path) -> MainWindow:
    """A window on ``project`` keeping its preferences in ``path``, shown."""
    store = SettingsStore(path, environ={"PATH": ""})
    window = MainWindow(ProjectDocument(project), restore_state=False, settings=store)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    return window


@pytest.fixture
def window(qapp: QApplication, sample_project: Project, path: Path) -> Iterator[MainWindow]:
    shown = make(sample_project, path)
    yield shown
    shown.document.undo_stack.setClean()  # a test may have made a menu: closing asks nothing
    shown.close()


def checked_steps(window: MainWindow) -> list[int]:
    return [step for step, action in window.grid_step_actions.items() if action.isChecked()]


def scene_of(window: MainWindow) -> MenuScene:
    scene = window.current_scene()
    assert scene is not None
    return scene


def stored(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8")).get("grid_step")


def view_button(window: MainWindow) -> ViewButton:
    """The "Affichage" button of the status bar."""
    (button,) = window.statusBar().findChildren(ViewButton)
    return button


def parts(window: MainWindow) -> list[list[QAction]]:
    """The commands of the list of that button, part by part (between its lines)."""
    found: list[list[QAction]] = [[]]
    for action in view_button(window).menu().actions():
        if action.isSeparator():
            found.append([])
        else:
            found[-1].append(action)
    return found


class TestTheCommand:
    def test_there_is_one_command_per_step_and_the_default_is_checked(
        self, window: MainWindow
    ) -> None:
        assert list(window.grid_step_actions) == list(GRID_STEPS) == [5, 10, 20, 40]
        assert checked_steps(window) == [DEFAULT_GRID_STEP] == [10]
        assert [action.text() for action in window.grid_step_actions.values()] == [
            "5 px",
            "10 px",
            "20 px",
            "40 px",
        ]
        assert all(a.isCheckable() and a.statusTip() for a in window.grid_step_actions.values())

    def test_the_steps_are_the_choices_of_one_menu_and_exclusive(self, window: MainWindow) -> None:
        menu = window.act_grid_step.menu()
        assert isinstance(menu, QMenu)
        assert menu.actions() == list(window.grid_step_actions.values())
        window.grid_step_actions[40].trigger()
        assert checked_steps(window) == [40]
        window.grid_step_actions[5].trigger()
        assert checked_steps(window) == [5]
        window.grid_step_actions[5].trigger()  # the one that is checked stays checked
        assert checked_steps(window) == [5]

    def test_every_open_menu_follows(self, window: MainWindow) -> None:
        other = window.document.project.menus[1]
        window.open_menu(other.id)
        scenes = list(window._scenes.values())
        assert len(scenes) == 2 and all(scene.grid_size == 10 for scene in scenes)
        window.grid_step_actions[20].trigger()
        assert [scene.grid_size for scene in scenes] == [20, 20]
        assert [scene.snap_grid() for scene in scenes] == [20.0, 20.0]

    def test_a_menu_opened_later_has_the_step_too(self, window: MainWindow) -> None:
        window.grid_step_actions[40].trigger()
        window.open_menu(window.document.project.menus[1].id)
        assert scene_of(window).grid_size == 40

    def test_a_new_menu_has_it_too(self, window: MainWindow) -> None:
        window.grid_step_actions[5].trigger()
        window.new_menu()
        assert scene_of(window).grid_size == 5

    def test_snapping_off_leaves_the_step_chosen(self, window: MainWindow) -> None:
        window.grid_step_actions[20].trigger()
        window.act_snap.setChecked(False)
        assert scene_of(window).snap_grid() is None
        window.act_snap.setChecked(True)
        assert scene_of(window).snap_grid() == 20.0


class TestKeptInTheSettings:
    def test_the_choice_is_written_at_once(self, window: MainWindow, path: Path) -> None:
        window.grid_step_actions[20].trigger()
        assert stored(path) == 20
        assert window.settings_store.settings.grid_step == 20

    def test_choosing_what_is_chosen_writes_nothing_new(
        self, window: MainWindow, path: Path
    ) -> None:
        window.grid_step_actions[10].trigger()
        assert not path.exists()  # the default, unchanged: nothing to keep

    def test_the_next_session_starts_with_it(
        self, qapp: QApplication, sample_project: Project, path: Path
    ) -> None:
        first = make(sample_project, path)
        first.grid_step_actions[40].trigger()
        first.close()
        second = make(sample_project, path)
        try:
            assert checked_steps(second) == [40]
            assert scene_of(second).grid_size == 40
            second.open_menu(second.document.project.menus[1].id)
            assert scene_of(second).grid_size == 40
        finally:
            second.close()

    @pytest.mark.parametrize("bad", [7, 0, -10, 20.5, "20", True, None, [20]])
    def test_a_stored_step_that_is_none_of_the_four_is_ignored(
        self, qapp: QApplication, sample_project: Project, path: Path, bad: object
    ) -> None:
        path.write_text(json.dumps({"grid_step": bad}), encoding="utf-8")
        shown = make(sample_project, path)
        try:
            assert checked_steps(shown) == [10]
            assert scene_of(shown).grid_size == 10
        finally:
            shown.close()

    def test_a_step_that_cannot_be_written_still_applies_and_is_reported(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path
    ) -> None:
        (tmp_path / "blocker").write_text("a file where a folder is needed", encoding="utf-8")
        shown = make(sample_project, tmp_path / "blocker" / "settings.json")
        try:
            shown.grid_step_actions[20].trigger()
            assert scene_of(shown).grid_size == 20 and checked_steps(shown) == [20]
            assert shown.statusBar().currentMessage()  # the error, which nothing else says
        finally:
            shown.close()


class TestWhereTheWindowHasIt:
    """The "Affichage" list of the status bar holds what the "View" tab of the ribbon of 1.x
    held; macOS has it in the View menu of its menu bar too.
    """

    def test_the_list_has_a_part_for_the_guides_and_the_grid(self, window: MainWindow) -> None:
        part = next(each for each in parts(window) if window.act_grid_step in each)
        # the rulers are a check box of the part above; then the guides, and the grid
        assert part == [window.act_clear_guides, window.act_grid_step]
        assert not window.act_grid_step.icon().isNull()
        button = view_button(window)
        assert button.popupMode() is QToolButton.ToolButtonPopupMode.InstantPopup

    def test_the_part_comes_between_what_is_shown_and_the_state_of_the_buttons(
        self, window: MainWindow
    ) -> None:
        found = parts(window)
        shown, grid = (
            next(index for index, part in enumerate(found) if action in part)
            for action in (window.act_rulers, window.act_grid_step)
        )
        state = found.index(list(window.state_actions.values()))
        assert shown < grid < state

    def test_the_menu_bar_of_macos_has_it_in_the_view_menu(
        self,
        qapp: QApplication,
        sample_project: Project,
        path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(MainWindow, "_uses_system_menu_bar", lambda self: True)
        shown = make(sample_project, path)
        try:
            menus = [entry.menu() for entry in shown.menuBar().actions()]
            (view_menu,) = [
                menu for menu in menus if menu is not None and shown.act_rulers in menu.actions()
            ]
            actions = view_menu.actions()
            at = actions.index(shown.act_rulers)
            assert actions[at : at + 3] == [
                shown.act_rulers,
                shown.act_clear_guides,
                shown.act_grid_step,
            ]
        finally:
            shown.close()

    def test_the_search_finds_the_command_and_the_steps(self, window: MainWindow) -> None:
        search = window._header.search
        assert "Pas de la grille" in search.search("pas de la grille")
        assert search.search("20 px") == ["20 px"]
        search.run("20 px")
        QApplication.processEvents()
        assert checked_steps(window) == [20]
        assert scene_of(window).grid_size == 20

    def test_the_steps_take_no_shortcut(self, window: MainWindow) -> None:
        assert all(action.shortcut().isEmpty() for action in window.grid_step_actions.values())
        assert window.act_grid_step.shortcut().isEmpty()

    @pytest.mark.parametrize("width", [800, 1000, 1280])
    def test_the_list_stays_in_reach_whatever_the_width(
        self, window: MainWindow, width: int
    ) -> None:
        window.resize(width, 700)
        QApplication.processEvents()
        button, status = view_button(window), window.statusBar()
        assert button.isVisible() and status.rect().contains(button.geometry())
        assert button.width() >= button.sizeHint().width()  # not squeezed
        assert window.act_grid_step in button.menu().actions()


class TestLanguages:
    NAMES = {
        "fr": "&Pas de la grille",
        "en": "G&rid step",
        "de": "Raster&weite",
        "es": "&Paso de la cuadrícula",
        "it": "&Passo della griglia",
        "pl": "&Krok siatki",
    }
    TIPS = {
        "fr": "Écart des lignes de la grille et pas du magnétisme, en pixels du menu",
        "en": "Spacing of the grid lines and step of the snapping, in menu pixels",
        "de": "Abstand der Rasterlinien und Schritt des Einrastens, in Menüpixeln",
        "es": (
            "Separación de las líneas de la cuadrícula y paso del magnetismo, en píxeles del menú"
        ),
        "it": "Distanza delle linee della griglia e passo del magnetismo, in pixel del menu",
        "pl": "Odstęp linii siatki i krok przyciągania, w pikselach menu",
    }

    @pytest.mark.parametrize("language", list(NAMES))
    def test_the_command_is_translated(
        self,
        qapp: QApplication,
        sample_project: Project,
        path: Path,
        french: None,
        language: str,
    ) -> None:
        assert i18n.install(language) == language
        shown = make(sample_project, path)
        try:
            assert shown.act_grid_step.text() == self.NAMES[language]
            assert shown.act_grid_step.statusTip() == self.TIPS[language]
            assert {action.text() for action in shown.grid_step_actions.values()} == {
                f"{step} px" for step in GRID_STEPS
            }
        finally:
            shown.close()
