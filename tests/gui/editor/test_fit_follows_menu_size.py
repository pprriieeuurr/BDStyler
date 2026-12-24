"""The editor fits the menu to the window again when its size changes, unless the zoom was chosen
by hand: the picture format of the disc takes the menus from 1080 to 720 lines.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import VideoFormat


def to_720(window: MainWindow) -> None:
    """The disc takes pictures of 720 lines, as the compile dialog sets it."""
    window._set_disc_field("video_format", VideoFormat.HD_720)
    QApplication.processEvents()


def opened(window: MainWindow, menu_id: str) -> MenuView:
    view = window.open_menu(menu_id)
    assert view is not None
    QApplication.processEvents()
    return view


def assert_fitted(view: MenuView) -> None:
    zoom = view.zoom
    view.fit_in_view()
    assert zoom == pytest.approx(view.zoom, rel=0.01)


def test_the_menus_fill_the_editor_again_when_the_disc_changes_its_format(
    window: MainWindow,
) -> None:
    main, other = (menu.id for menu in window.document.project.menus)
    hidden = opened(window, other)  # fitted, then left behind another tab
    view = opened(window, main)
    full_hd = view.zoom
    to_720(window)
    assert view.zoom > full_hd * 1.4  # the smaller menu takes the same room
    assert_fitted(view)
    assert_fitted(opened(window, other))
    assert opened(window, other) is hidden
    window.document.undo_stack.undo()
    QApplication.processEvents()
    assert opened(window, main).zoom == pytest.approx(full_hd, rel=0.01)


def test_a_zoom_chosen_by_hand_stays_when_the_disc_changes_its_format(window: MainWindow) -> None:
    view = window.current_view()
    assert view is not None
    view.set_zoom(0.25)
    to_720(window)
    assert view.zoom == 0.25
