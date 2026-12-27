"""Changing the interface without restarting: the project, its history and what the window shows
go to the window of the other interface; the replaced one goes.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from functools import partial
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QLineEdit

from bdstyler.core.recovery import FILE_SUFFIX
from bdstyler.core.settings import (
    LEGACY_INTERFACE,
    MODERN_INTERFACE,
    SettingsStore,
    ToolInfo,
    read_settings,
)
from bdstyler.gui import guide_ops
from bdstyler.gui import main_window as main_window_module
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layer_delegate import NAME
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.gui.operations import ElementKind
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.switching import InterfaceSwitcher
from bdstyler.models import Button, ButtonState, Guide, GuideOrientation, Project

from .test_entry_fields import added_family, family_to_type, field, font_list, open_form, type_in

__all__ = ["added_family"]  # the fixture of a font family that is installed

_CLASSES: dict[str, type[MainWindow]] = {
    MODERN_INTERFACE: ModernWindow,
    LEGACY_INTERFACE: MainWindow,
}


def delete_retired_windows() -> None:
    """Runs the deletions asked with ``deleteLater``, which ``processEvents`` leaves waiting."""
    QCoreApplication.sendPostedEvents(None, int(QEvent.Type.DeferredDelete.value))


@pytest.fixture
def settings_path(tmp_path: Path) -> Path:
    return tmp_path / "settings.json"


@pytest.fixture
def switcher(
    qapp: QApplication,
    sample_project: Project,
    settings_path: Path,
    tmp_path: Path,
) -> Iterator[InterfaceSwitcher]:
    """The switcher of an application whose first window is the modern one, on the sample
    project, shown. No window asks anything or writes in the settings of the system.
    """
    store = SettingsStore(settings_path, environ={"PATH": ""})

    def create(interface: str) -> MainWindow:
        window = _CLASSES[interface](
            restore_state=False, settings=store, recovery_dir=tmp_path / "recovery"
        )
        window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
        return window

    made = InterfaceSwitcher(create)
    first = made.open(MODERN_INTERFACE)
    first.set_document(ProjectDocument(sample_project))
    first.resize(760, 640)  # within the screen of the tests, which restoreGeometry respects
    first.show()
    qapp.processEvents()
    yield made
    made.window.retire()
    delete_retired_windows()


@pytest.fixture
def unexpected(monkeypatch: pytest.MonkeyPatch) -> list[BaseException]:
    """The errors raised in slots, which PySide only prints."""
    errors: list[BaseException] = []
    monkeypatch.setattr(sys, "excepthook", lambda kind, error, trace: errors.append(error))
    return errors


def wait_for(condition: Callable[[], bool]) -> None:
    for _ in range(100):
        if condition():
            return
        QApplication.processEvents()
    pytest.fail("what was waited for did not happen")


class TestTakingOver:
    def test_the_other_interface_shows_the_same_project(
        self, switcher: InterfaceSwitcher, unexpected: list[BaseException]
    ) -> None:
        old = switcher.window
        doc = old.document
        chapters = doc.project.menus[1]
        old.open_menu(chapters.id)
        title = doc.project.titles[1]
        old.show_title(title.id)
        old.act_grid.setChecked(True)
        old.act_snap.setChecked(False)
        old.state_actions[ButtonState.SELECTED].trigger()
        assert old.add_element(ElementKind.TEXT) is not None  # a change that can be undone
        size = old.size()
        shown = old.open_menu_ids()

        new = switcher.switch(LEGACY_INTERFACE)
        assert new is switcher.window and new is not old
        assert type(new) is MainWindow and new.INTERFACE == LEGACY_INTERFACE
        assert new.document is doc
        assert doc.undo_stack.count() == 1 and new.act_undo.isEnabled()
        assert new.open_menu_ids() == shown
        scene = new.current_scene()
        assert scene is not None and scene.menu_id == chapters.id
        assert new.work_state().title_id == title.id
        assert new.act_grid.isChecked() and not new.act_snap.isChecked()
        assert new.state_actions[ButtonState.SELECTED].isChecked()
        assert new.isVisible() and new.size() == size

        assert not old.isVisible()
        delete_retired_windows()
        assert not shiboken6.isValid(old)
        assert shiboken6.isValid(doc)  # the project outlives the window it came from
        doc.undo_stack.undo()
        QApplication.processEvents()
        assert unexpected == []

    def test_the_commands_of_the_title_that_the_panel_shows_come_with_it(
        self, switcher: InterfaceSwitcher, unexpected: list[BaseException]
    ) -> None:
        legacy = switcher.switch(LEGACY_INTERFACE)
        delete_retired_windows()
        film = legacy.document.project.titles[0]
        legacy.show_title(film.id)

        modern = switcher.switch(MODERN_INTERFACE)
        delete_retired_windows()
        assert isinstance(modern, ModernWindow)
        assert modern.work_state().title_id == film.id
        title_actions = (
            modern.act_title_video,
            modern.act_title_analyze,
            modern.act_title_report,
            modern.act_title_rename,
            modern.act_title_delete,
        )
        for action in title_actions:
            assert action.isEnabled(), action.text()
        assert unexpected == []

    def test_the_toggle_of_the_start_comes_ticked_with_the_title_of_the_panel(
        self, switcher: InterfaceSwitcher, unexpected: list[BaseException]
    ) -> None:
        legacy = switcher.switch(LEGACY_INTERFACE)
        delete_retired_windows()
        film = legacy.document.project.titles[0]
        legacy.show_title(film.id)
        legacy.set_disc_start(film.id, True)

        modern = switcher.switch(MODERN_INTERFACE)
        delete_retired_windows()
        assert isinstance(modern, ModernWindow)
        toggle = modern.act_title_start
        assert toggle.isEnabled() and toggle.isChecked()
        assert modern._title_panel.start_check.isChecked()  # the box and the toggle agree
        assert unexpected == []

    def test_the_grid_step_goes_with_the_project(
        self, switcher: InterfaceSwitcher, unexpected: list[BaseException]
    ) -> None:
        switcher.window.grid_step_actions[20].trigger()
        for interface in (LEGACY_INTERFACE, MODERN_INTERFACE):
            window = switcher.switch(interface)
            delete_retired_windows()
            scene = window.current_scene()
            assert scene is not None and scene.grid_size == 20
            assert [s for s, a in window.grid_step_actions.items() if a.isChecked()] == [20]
        assert unexpected == []

    def test_the_rulers_and_the_guides_go_with_the_project(
        self, switcher: InterfaceSwitcher, unexpected: list[BaseException]
    ) -> None:
        old = switcher.window
        old.act_rulers.setChecked(True)
        menu_id = old.document.project.menus[0].id
        assert guide_ops.add_guide(old.document, menu_id, GuideOrientation.VERTICAL, 800)
        for interface in (LEGACY_INTERFACE, MODERN_INTERFACE):
            window = switcher.switch(interface)
            delete_retired_windows()
            view = window.current_view()
            assert view is not None and view.rulers_visible and window.act_rulers.isChecked()
            assert window.document.project.menus[0].guides == [
                Guide(GuideOrientation.VERTICAL, 800)
            ]
            assert window.act_clear_guides.isEnabled()
        assert unexpected == []

    def test_back_and_forth(
        self, switcher: InterfaceSwitcher, unexpected: list[BaseException]
    ) -> None:
        doc = switcher.window.document
        main = doc.project.main_menu()
        assert main is not None
        count = len(main.elements)
        for interface in (LEGACY_INTERFACE, MODERN_INTERFACE, LEGACY_INTERFACE):
            switcher.switch(interface)
            delete_retired_windows()
        window = switcher.window
        assert window.document is doc and window.INTERFACE == LEGACY_INTERFACE
        window.new_menu()
        assert len(doc.project.menus) == 3 and len(window.open_menu_ids()) >= 2
        doc.undo_stack.undo()
        assert len(doc.project.menus) == 2 and len(main.elements) == count
        QApplication.processEvents()
        assert unexpected == []

    def test_the_unsaved_changes_stay_on_disk(
        self, switcher: InterfaceSwitcher, tmp_path: Path
    ) -> None:
        old = switcher.window
        old.new_menu()
        assert old.recovery.save_now()
        before = old.recovery.session
        new = switcher.switch(LEGACY_INTERFACE)
        delete_retired_windows()
        written = [path.name for path in (tmp_path / "recovery").glob(f"*{FILE_SUFFIX}")]
        assert written == [f"{new.recovery.session}{FILE_SUFFIX}"]
        assert new.recovery.session != before

    def test_the_followers_of_the_window_get_the_new_one(self, switcher: InterfaceSwitcher) -> None:
        followed: list[MainWindow] = []
        switcher.replaced.append(followed.append)
        assert switcher.switch(MODERN_INTERFACE) is switcher.window  # already the one shown
        assert followed == []
        new = switcher.switch(LEGACY_INTERFACE)
        assert followed == [new]

    def test_a_hidden_window_stays_hidden(self, switcher: InterfaceSwitcher) -> None:
        switcher.window.hide()
        assert not switcher.switch(LEGACY_INTERFACE).isVisible()


class TestAsking:
    def test_a_request_is_followed_once_the_window_is_done(
        self, switcher: InterfaceSwitcher, settings_path: Path
    ) -> None:
        old = switcher.window
        old.request_interface(LEGACY_INTERFACE)
        assert read_settings(settings_path).interface == LEGACY_INTERFACE
        assert switcher.window is old  # still running the code that asked
        wait_for(lambda: switcher.window is not old)
        assert switcher.window.INTERFACE == LEGACY_INTERFACE

    def test_the_command_of_each_interface_asks_for_the_other(
        self, switcher: InterfaceSwitcher
    ) -> None:
        for expected in (LEGACY_INTERFACE, MODERN_INTERFACE):
            old = switcher.window
            old.act_switch_interface.trigger()
            wait_for(lambda: switcher.window is not old)  # noqa: B023 (used at once)
            assert expected == switcher.window.INTERFACE

    def test_the_preferences_choose_the_interface(
        self, switcher: InterfaceSwitcher, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def inspect(folder: Path | None) -> list[ToolInfo]:
            return [ToolInfo("ffmpeg", problem="introuvable")]  # no tool is started

        monkeypatch.setattr(
            main_window_module, "PreferencesDialog", partial(PreferencesDialog, inspect=inspect)
        )
        old = switcher.window
        dialog = old.edit_preferences()
        dialog.interface_radios[LEGACY_INTERFACE].setChecked(True)
        dialog.accept()
        wait_for(lambda: switcher.window is not old)
        assert switcher.window.INTERFACE == LEGACY_INTERFACE

    @pytest.mark.parametrize("busy", ["_compiling", "_burning"])
    def test_the_interface_does_not_change_while_a_disc_is_made(
        self,
        switcher: InterfaceSwitcher,
        settings_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        busy: str,
    ) -> None:
        window = switcher.window
        said: list[str] = []
        window.show_information = lambda title, text: said.append(text)
        monkeypatch.setattr(window, busy, lambda: True)
        window.request_interface(LEGACY_INTERFACE)
        QApplication.processEvents()
        assert switcher.window is window
        assert said == ["L'interface ne peut pas changer pendant une compilation ou une gravure."]
        assert read_settings(settings_path).interface is None


def type_a_family(window: MainWindow, _family: str) -> str:
    open_form(window, 0, "btn-play")
    family = family_to_type(window)  # not the one that the list shows already (Linux)
    type_in(font_list(window).lineEdit(), family, enter=False)
    return family


def type_a_layer_name(window: MainWindow, family: str) -> str:
    open_form(window, 0, "btn-play")
    panel = window._layers
    panel.editItem(panel.element_item("btn-play"), NAME)
    editor = panel.viewport().findChild(QLineEdit)
    assert editor is not None
    type_in(editor, "Lecture", enter=False)
    return family


def type_an_instant(window: MainWindow, family: str) -> str:
    open_form(window, 0, "btn-play")
    type_in(field(window, "00:00:00.000"), "00:00:05.000", enter=False)
    return family


#: What is typed in each field (with the family typed, if it is one), and whether the button has got
#: it.
TYPED: dict[str, tuple[Callable[[MainWindow, str], str], Callable[[Button, str], bool]]] = {
    "font family": (type_a_family, lambda button, family: button.font.family == family),
    "layer name": (type_a_layer_name, lambda button, _: button.name == "Lecture"),
    "instant": (type_an_instant, lambda button, _: button.thumbnail_time_ms == 5000),
}


@pytest.mark.parametrize("preferences", [False, True], ids=["command", "preferences"])
@pytest.mark.parametrize("typed", list(TYPED))
@pytest.mark.parametrize("interface", [MODERN_INTERFACE, LEGACY_INTERFACE])
def test_what_is_typed_and_not_entered_is_kept_when_the_interface_changes(
    switcher: InterfaceSwitcher,
    interface: str,
    typed: str,
    preferences: bool,
    added_family: str,
    unexpected: list[BaseException],
) -> None:
    """The Preferences cases guard a path that kept the value already: opening the dialog
    takes the focus. The command takes none.
    """
    window = switcher.switch(interface)  # the first window is the modern one
    delete_retired_windows()
    window.activateWindow()
    put, arrived = TYPED[typed]
    family = put(window, added_family)
    doc = window.document

    if preferences:
        dialog = window.edit_preferences()
        QApplication.processEvents()  # the dialog is up, the field is left to it
        other = LEGACY_INTERFACE if interface == MODERN_INTERFACE else MODERN_INTERFACE
        dialog.interface_radios[other].setChecked(True)
        dialog.accept()
    else:
        window.act_switch_interface.trigger()  # its button and its menu take no focus
    wait_for(lambda: switcher.window is not window)
    delete_retired_windows()

    button = doc.project.menus[0].get_button("btn-play")
    assert button is not None and arrived(button, family)
    assert unexpected == []
