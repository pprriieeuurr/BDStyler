"""Actions, menus and toolbars of the main window (``bdstyler.gui.actions``)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QToolBar, QToolButton

from bdstyler.gui.actions import zoom_text
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import Project


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> Iterator[MainWindow]:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    yield win
    win.close()


def our_actions(window: MainWindow) -> dict[str, QAction]:
    """The actions BDStyler creates (Qt adds internal ones of its own)."""
    ours = {name: a for name, a in vars(window).items() if name.startswith("act_")}
    ours.update({f"state_{s.value}": a for s, a in window.state_actions.items()})
    ours.update({f"align_{mode}": a for mode, a in window.align_actions.items()})
    ours.update({f"distribute_{axis}": a for axis, a in window.distribute_actions.items()})
    return ours


def in_menus(menu: QMenu) -> Iterator[QAction]:
    for action in menu.actions():
        yield action
        if action.menu() is not None:
            yield from in_menus(action.menu())


def test_every_action_is_in_a_menu(window: MainWindow) -> None:
    reachable: set[QAction] = set()
    for entry in window.menuBar().actions():
        reachable.update(in_menus(entry.menu()))
    ours = our_actions(window)
    assert len(ours) > 30
    assert sorted(name for name, action in ours.items() if action not in reachable) == []


def test_no_two_actions_share_a_shortcut(window: MainWindow) -> None:
    # Qt triggers none of two actions with the same keys ("ambiguous shortcut").
    seen: dict[str, str] = {}
    for name, action in our_actions(window).items():
        for sequence in action.shortcuts():
            keys = sequence.toString()
            assert keys not in seen, f"{name} and {seen[keys]}: {keys}"
            seen[keys] = name
    assert len(seen) > 20


def test_toolbars_keep_their_names(window: MainWindow) -> None:
    # The saved window state finds the toolbars again by these names.
    names = [bar.objectName() for bar in window.findChildren(QToolBar)]
    assert names == ["toolbar-fichier", "toolbar-édition", "toolbar-éléments", "toolbar-affichage"]
    items = window.findChild(QToolBar, "toolbar-éléments")
    assert isinstance(items, QToolBar)
    align = next(a for a in items.actions() if a.menu() is not None)
    button = items.widgetForAction(align)
    assert isinstance(button, QToolButton)
    assert button.popupMode() is QToolButton.ToolButtonPopupMode.InstantPopup


def test_view_actions_start_from_the_view_settings(window: MainWindow) -> None:
    assert window.act_snap.isChecked() and window.act_badges.isChecked()
    assert not window.act_grid.isChecked() and not window.act_safe.isChecked()
    assert [a.isChecked() for a in window.state_actions.values()] == [True, False, False]


def test_zoom_text() -> None:
    assert zoom_text(0.314) == "31 %"
    assert zoom_text(1.0) == "100 %"
