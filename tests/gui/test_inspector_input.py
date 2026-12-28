"""The keyboard and the wheel over the inspector (the panels on the right of the window).

A wheel turned to scroll a panel must not change the setting that the pointer passes over, and
Tab, which brings the keyboard from a control to the next, must leave the tables and the box of a
text element instead of going round in the first ones and writing a tab in the second.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
import shiboken6
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QPlainTextEdit,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTabWidget,
    QWidget,
)

from bdstyler.core import media_import
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.properties_panel import PropertiesPanel
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import Button, Project, TextElement, Title

from .test_title_panel import film_media


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    film = sample_project.titles[0]
    film.media = film_media()
    film.audio_tracks = media_import.audio_tracks_for(film.media)
    film.subtitle_tracks = media_import.subtitle_tracks_for(film.media)
    return ProjectDocument(sample_project)


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    return doc.project.titles[0]


@pytest.fixture
def shown(qapp: QApplication) -> Iterator[Callable[[QScrollArea, int], None]]:
    """``shown(panel, height)``: ``panel`` in a window of that height, hidden again at the end."""
    made: list[QScrollArea] = []

    def show(panel: QScrollArea, height: int) -> None:
        made.append(panel)
        panel.resize(340, height)
        panel.show()
        panel.activateWindow()
        qapp.processEvents()

    yield show
    for panel in made:
        panel.hide()
        shiboken6.delete(panel)


def turn_wheel_over(panel: QScrollArea, widget: QWidget) -> None:
    """A wheel turned over ``widget``: it comes from the window system, as a real one does."""
    panel.ensureWidgetVisible(widget)
    QApplication.processEvents()
    window = panel.windowHandle()
    assert window is not None
    middle = widget.mapTo(panel, widget.rect().center())
    QTest.wheelEvent(window, QPointF(middle), QPoint(0, -120))
    QApplication.processEvents()


def press_tab(widget: QWidget, *, backwards: bool = False) -> None:
    if backwards:
        QTest.keyClick(widget, Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier)
    else:
        QTest.keyClick(widget, Qt.Key.Key_Tab)
    QApplication.processEvents()


def focus_is_in(widget: QWidget) -> bool:
    focused = QApplication.focusWidget()
    return focused is not None and (focused is widget or widget.isAncestorOf(focused))


class TestTheWheelOverTheTitlePanel:
    def test_a_list_that_is_only_passed_over_does_not_change_and_the_panel_scrolls(
        self, doc: ProjectDocument, film: Title, shown: Callable[[QScrollArea, int], None]
    ) -> None:
        panel = TitlePanel()
        panel.set_context(doc, film.id)
        shown(panel, 320)
        assert panel.verticalScrollBar().maximum() > 0
        combo = panel.end_combo
        panel.ensureWidgetVisible(combo)
        chosen, place = combo.currentIndex(), panel.verticalScrollBar().value()
        turn_wheel_over(panel, combo)
        assert combo.currentIndex() == chosen
        assert doc.undo_stack.count() == 0  # nothing of the project changed
        assert panel.verticalScrollBar().value() > place  # the wheel went to the panel

    def test_a_list_that_has_the_focus_takes_the_wheel(
        self, doc: ProjectDocument, film: Title, shown: Callable[[QScrollArea, int], None]
    ) -> None:
        panel = TitlePanel()
        panel.set_context(doc, film.id)
        shown(panel, 320)
        combo = panel.end_combo
        combo.setFocus()
        QApplication.processEvents()
        assert combo.hasFocus()
        chosen = combo.currentIndex()
        turn_wheel_over(panel, combo)
        assert combo.currentIndex() != chosen

    def test_where_nothing_scrolls_the_list_still_waits_for_the_focus(
        self, doc: ProjectDocument, film: Title, shown: Callable[[QScrollArea, int], None]
    ) -> None:
        panel = TitlePanel()
        panel.set_context(doc, film.id)
        shown(panel, 6000)
        assert panel.verticalScrollBar().maximum() == 0
        combo = panel.end_combo
        chosen = combo.currentIndex()
        turn_wheel_over(panel, combo)
        assert combo.currentIndex() == chosen  # the wheel was on its way to another control
        assert doc.undo_stack.count() == 0


class TestTheWheelOverThePropertiesPanel:
    def test_the_number_of_a_button_is_not_changed_by_a_wheel_that_scrolls(
        self, doc: ProjectDocument, shown: Callable[[QScrollArea, int], None]
    ) -> None:
        menu = doc.project.menus[0]
        button = next(element for element in menu.elements if isinstance(element, Button))
        panel = PropertiesPanel()
        panel.set_context(doc, menu.id, [button.id])
        shown(panel, 260)
        assert panel.verticalScrollBar().maximum() > 0
        for box in panel.findChildren(QSpinBox) + panel.findChildren(QComboBox):
            if not box.isVisible() or not box.isEnabled():
                continue
            panel.verticalScrollBar().setValue(0)
            turn_wheel_over(panel, box)
        assert doc.undo_stack.count() == 0

    def test_the_opacity_of_the_background_is_not_changed_by_a_wheel_that_scrolls(
        self, doc: ProjectDocument, shown: Callable[[QScrollArea, int], None]
    ) -> None:
        menu = doc.project.menus[0]
        panel = PropertiesPanel()
        panel.set_context(doc, menu.id, [])
        shown(panel, 260)
        slider = panel.findChild(QSlider)
        assert slider is not None and slider.isVisible()
        opacity = slider.value()
        turn_wheel_over(panel, slider)
        assert slider.value() == opacity
        assert doc.undo_stack.count() == 0

    def test_the_boxes_of_a_form_made_again_are_guarded_too(
        self, doc: ProjectDocument, shown: Callable[[QScrollArea, int], None]
    ) -> None:
        menu = doc.project.menus[0]
        buttons = [element for element in menu.elements if isinstance(element, Button)]
        panel = PropertiesPanel()
        panel.set_context(doc, menu.id, [buttons[0].id])
        shown(panel, 260)
        panel.set_context(doc, menu.id, [buttons[1].id])
        QApplication.processEvents()
        box = next(box for box in panel.findChildren(QSpinBox) if box.isVisible())
        value = box.value()
        turn_wheel_over(panel, box)
        assert box.value() == value
        assert doc.undo_stack.count() == 0

    def test_where_nothing_scrolls_a_number_still_waits_for_the_focus(
        self, doc: ProjectDocument, shown: Callable[[QScrollArea, int], None]
    ) -> None:
        menu = doc.project.menus[0]
        button = next(element for element in menu.elements if isinstance(element, Button))
        panel = PropertiesPanel()
        panel.set_context(doc, menu.id, [button.id])
        shown(panel, 6000)
        assert panel.verticalScrollBar().maximum() == 0
        box = next(box for box in panel.findChildren(QSpinBox) if box.isVisible())
        value = box.value()
        turn_wheel_over(panel, box)
        assert box.value() == value
        assert doc.undo_stack.count() == 0


    def test_the_states_of_a_button_stay_under_a_wheel_that_scrolls(
        self, doc: ProjectDocument, shown: Callable[[QScrollArea, int], None]
    ) -> None:
        """The row of Normal, Selected and Activated is a row of tabs: a notch would show
        another state, whose colors would then be edited unnoticed.
        """
        menu = doc.project.menus[0]
        button = next(element for element in menu.elements if isinstance(element, Button))
        panel = PropertiesPanel()
        panel.set_context(doc, menu.id, [button.id])
        panel.set_tab("style")
        shown(panel, 400)
        states = panel.findChild(QTabWidget, "buttonStates")
        assert states is not None
        panel.ensureWidgetVisible(states.tabBar())
        place = panel.verticalScrollBar().value()
        turn_wheel_over(panel, states.tabBar())
        assert states.currentIndex() == 0
        assert panel.verticalScrollBar().value() > place  # the wheel went to the panel
        states.tabBar().setFocus()  # as Tab does: the wheel changes what has the focus
        turn_wheel_over(panel, states.tabBar())
        assert states.currentIndex() == 1


class TestTabLeavesTheTables:
    @pytest.mark.parametrize("name", ["chapters", "audio", "subtitles"])
    def test_tab_and_shift_tab_leave_the_table(
        self,
        doc: ProjectDocument,
        film: Title,
        shown: Callable[[QScrollArea, int], None],
        name: str,
    ) -> None:
        panel = TitlePanel()
        panel.set_context(doc, film.id)
        shown(panel, 900)
        table: QTableWidget = {
            "chapters": panel.chapters.table,
            "audio": panel.audio_tracks.table,
            "subtitles": panel.subtitle_tracks.table,
        }[name]
        assert table.rowCount() >= 1
        for backwards in (False, True):
            table.setFocus()
            table.setCurrentCell(0, 0)
            QApplication.processEvents()
            assert focus_is_in(table)
            press_tab(table, backwards=backwards)
            assert not focus_is_in(table), f"Shift+Tab: {backwards}"

    def test_the_arrows_still_move_from_a_cell_to_the_next(
        self, doc: ProjectDocument, film: Title, shown: Callable[[QScrollArea, int], None]
    ) -> None:
        panel = TitlePanel()
        panel.set_context(doc, film.id)
        shown(panel, 900)
        table = panel.audio_tracks.table
        table.setFocus()
        table.setCurrentCell(0, 0)
        QTest.keyClick(table, Qt.Key.Key_Right)
        assert table.currentColumn() == 1


class TestTabLeavesTheTextOfAnElement:
    def test_tab_brings_the_keyboard_to_the_next_control_and_writes_nothing(
        self, doc: ProjectDocument, shown: Callable[[QScrollArea, int], None]
    ) -> None:
        menu = doc.project.menus[0]
        element = next(item for item in menu.elements if isinstance(item, TextElement))
        panel = PropertiesPanel()
        panel.set_context(doc, menu.id, [element.id])
        shown(panel, 900)
        editor = panel.findChild(QPlainTextEdit)
        assert editor is not None
        editor.setFocus()
        QApplication.processEvents()
        assert focus_is_in(editor)
        press_tab(editor)
        assert not focus_is_in(editor)
        assert editor.toPlainText() == element.text
        assert doc.undo_stack.count() == 0
