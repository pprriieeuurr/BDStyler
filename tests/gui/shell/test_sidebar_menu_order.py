"""The menus put in another order from the panel on the left (issue #38): Ctrl with an arrow, the
right click, the commands, and a card dragged to another place.

The drags are made of events sent to the viewport of the list, as for the layers: an offscreen
window cannot run the drag loop of Qt. Qt knows no source for such events, as for a drag from
another program: the list then goes by the menu that the data of the drag name.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import (
    QAction,
    QColor,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QMouseEvent,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QListWidget, QWidget

from bdstyler.core.settings import SettingsStore
from bdstyler.gui import operations as ops
from bdstyler.gui.design import tokens
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import Menu, Project, to_jsonable

MAIN, CHAPTERS, SCENES = "Menu principal", "Chapitres", "Scènes"
NO_KEYS = Qt.KeyboardModifier.NoModifier
CONTROL = Qt.KeyboardModifier.ControlModifier


@pytest.fixture
def window(qapp: QApplication, sample_project: Project, tmp_path: Path) -> MainWindow:
    """A window on the sample project with a third menu: the cards of the three menus, then the
    card of a new one, two side by side.
    """
    sample_project.add_menu(Menu(name=SCENES))
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    window = MainWindow(ProjectDocument(sample_project), restore_state=False, settings=store)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    window.activateWindow()
    QApplication.processEvents()
    return window


def listing_of(window: MainWindow) -> QListWidget:
    return window._navigation.menu_list


def names(window: MainWindow) -> list[str]:
    return [menu.name for menu in window.document.project.menus]


def cards(window: MainWindow) -> list[str]:
    listing = listing_of(window)
    return [listing.item(row).text() for row in range(listing.count())]


def shown(window: MainWindow) -> str:
    """The name of the menu shown in the editor, which the list has chosen."""
    scene = window.current_scene()
    assert scene is not None
    assert listing_of(window).current_id() == scene.menu_id
    return window.document.project.get_menu(scene.menu_id).name


def _id_of(listing: QListWidget, row: int) -> str:
    return str(listing.item(row).data(Qt.ItemDataRole.UserRole))


def right_click(window: MainWindow, row: int) -> dict[str, QAction]:
    listing = listing_of(window)
    position = listing.visualItemRect(listing.item(row)).center()
    menu = window._navigation.context_menu(listing, position)
    return {action.text(): action for action in menu.actions() if not action.isSeparator()}


def painted(listing: QListWidget, x: int, y: int) -> bool:
    """Whether the pixel (x, y) of the list has the main color, that of the bar of a drag."""
    pixel = listing.viewport().grab().toImage().pixelColor(x, y)
    return pixel == QColor(tokens.current().accent)


def movable(window: MainWindow) -> tuple[bool, bool]:
    """Whether the commands take the menu shown earlier, and later."""
    return window.act_menu_up.isEnabled(), window.act_menu_down.isEnabled()


def entering(position: QPoint, action: Qt.DropAction, mime: QMimeData) -> QDragEnterEvent:
    with warnings.catch_warnings():  # the only constructor of this event is deprecated
        warnings.simplefilter("ignore", DeprecationWarning)
        return QDragEnterEvent(position, action, mime, Qt.MouseButton.LeftButton, NO_KEYS)


def moving(position: QPoint, action: Qt.DropAction, mime: QMimeData) -> QDragMoveEvent:
    try:
        return QDragMoveEvent(QPointF(position), action, mime, Qt.MouseButton.LeftButton, NO_KEYS)
    except TypeError:  # Qt for Python 6.11 (macOS, oldest Qt): this event only takes a QPoint
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            return QDragMoveEvent(position, action, mime, Qt.MouseButton.LeftButton, NO_KEYS)


def dropping(position: QPoint, action: Qt.DropAction, mime: QMimeData) -> QDropEvent:
    return QDropEvent(QPointF(position), action, mime, Qt.MouseButton.LeftButton, NO_KEYS)


class TestKeys:
    @pytest.mark.parametrize("keypad", [NO_KEYS, Qt.KeyboardModifier.KeypadModifier])
    @pytest.mark.parametrize(
        ("key", "order"),
        [
            (Qt.Key.Key_Up, [CHAPTERS, MAIN, SCENES]),
            (Qt.Key.Key_Left, [CHAPTERS, MAIN, SCENES]),
            (Qt.Key.Key_Down, [MAIN, SCENES, CHAPTERS]),
            (Qt.Key.Key_Right, [MAIN, SCENES, CHAPTERS]),
        ],
    )
    def test_ctrl_with_an_arrow_takes_the_current_menu_earlier_or_later(
        self, window: MainWindow, key: Qt.Key, order: list[str], keypad: Qt.KeyboardModifier
    ) -> None:
        listing = listing_of(window)
        listing.setFocus()
        listing.setCurrentRow(1)  # chosen: shown in the editor
        QTest.keyClick(listing, key, CONTROL | keypad)
        assert names(window) == order
        assert cards(window) == [*order, "Nouveau menu"]
        assert shown(window) == CHAPTERS and listing.hasFocus()
        assert window._menu_label.text() == f"Menu {order.index(CHAPTERS) + 1} sur 3"
        assert window.document.project.main_menu().name == MAIN

    def test_the_same_keys_again_take_it_further(self, window: MainWindow) -> None:
        listing = listing_of(window)
        listing.setFocus()
        listing.setCurrentRow(2)
        for _ in range(2):
            QTest.keyClick(listing, Qt.Key.Key_Up, CONTROL)
        assert names(window) == [SCENES, MAIN, CHAPTERS] and window.document.undo_stack.count() == 2

    def test_at_the_ends_and_on_the_card_of_a_new_menu_nothing_moves(
        self, window: MainWindow
    ) -> None:
        listing = listing_of(window)
        listing.setFocus()
        for row, key in ((0, Qt.Key.Key_Up), (2, Qt.Key.Key_Down), (3, Qt.Key.Key_Up)):
            listing.setCurrentRow(row)
            QTest.keyClick(listing, key, CONTROL)
        assert names(window) == [MAIN, CHAPTERS, SCENES]
        assert window.document.undo_stack.count() == 0

    def test_the_arrows_alone_still_go_from_card_to_card(self, window: MainWindow) -> None:
        listing = listing_of(window)
        listing.setFocus()
        listing.setCurrentRow(1)
        QTest.keyClick(listing, Qt.Key.Key_Left)
        assert shown(window) == MAIN and names(window) == [MAIN, CHAPTERS, SCENES]


class TestCommands:
    def test_the_right_click_moves_the_menu_of_the_card(self, window: MainWindow) -> None:
        offered = []
        for row in range(3):
            entries = right_click(window, row)
            offered.append((entries["Monter"].isEnabled(), entries["Descendre"].isEnabled()))
        assert offered == [(False, True), (True, True), (True, False)]
        right_click(window, 2)["Monter"].trigger()
        assert names(window) == [MAIN, SCENES, CHAPTERS]
        assert shown(window) == MAIN  # the menu shown stays the one that was
        right_click(window, 0)["Descendre"].trigger()
        assert names(window) == [SCENES, MAIN, CHAPTERS]
        assert window.document.project.main_menu().name == MAIN

    def test_the_commands_move_the_menu_shown_and_follow_its_place(
        self, window: MainWindow
    ) -> None:
        assert window.act_menu_up.text() == "&Monter le menu"
        assert window.act_menu_down.text() == "Descendre le men&u"
        assert movable(window) == (False, True)  # the main menu, the first one
        listing_of(window).setCurrentRow(1)
        assert movable(window) == (True, True)
        window.act_menu_up.trigger()
        assert names(window) == [CHAPTERS, MAIN, SCENES] and shown(window) == CHAPTERS
        assert movable(window) == (False, True)
        assert window._menu_label.text() == "Menu 1 sur 3"
        window.act_menu_down.trigger()
        window.act_menu_down.trigger()
        assert names(window) == [MAIN, SCENES, CHAPTERS] and movable(window) == (True, False)
        window.act_undo.trigger()
        assert names(window) == [MAIN, CHAPTERS, SCENES] and movable(window) == (True, True)
        window.act_redo.trigger()
        assert names(window) == [MAIN, SCENES, CHAPTERS] and movable(window) == (True, False)

    def test_the_search_of_commands_lists_them_while_they_can_run(self, window: MainWindow) -> None:
        search = window._header.search
        assert "Monter le menu" not in search.search("monter le menu")  # the first one
        assert search.search("descendre le menu") == ["Descendre le menu"]
        listing_of(window).setCurrentRow(1)
        assert search.search("monter le menu") == ["Monter le menu"]

    def test_an_order_is_refused_unless_it_names_every_menu_once(self, window: MainWindow) -> None:
        doc = window.document
        ids = [menu.id for menu in doc.project.menus]
        for wrong in (ids[:2], [ids[0], *ids], [*ids[:2], "gone"]):
            with pytest.raises(ValueError, match="ordre"):
                doc.apply_menu_order(wrong)
        assert [menu.id for menu in doc.project.menus] == ids


class Drag:
    """What the viewport of the list of menus receives while the card ``row`` is dragged, its
    data included.
    """

    def __init__(self, window: MainWindow, row: int, mime: QMimeData | None = None) -> None:
        self.listing = listing_of(window)
        self.mime = mime or self.listing.model().mimeData([self.listing.model().index(row, 0)])
        self.entered = False

    def card(self, row: int) -> QPoint:
        return self.listing.visualItemRect(self.listing.item(row)).center()

    def half(self, row: int, side: str) -> QPoint:
        """A point of the left or right half of the card ``row``."""
        rect = self.listing.visualItemRect(self.listing.item(row))
        x = rect.center().x() + (-rect.width() // 4 if side == "left" else rect.width() // 4)
        return QPoint(x, rect.center().y())

    def below(self) -> QPoint:
        """A point of the list under all its cards."""
        return QPoint(20, self.listing.viewport().height() - 2)

    def over(self, position: QPoint) -> bool:
        """The drag is at ``position``; tells whether the list takes a drop there."""
        viewport, action = self.listing.viewport(), Qt.DropAction.MoveAction
        if not self.entered:
            enter = entering(position, action, self.mime)
            QApplication.sendEvent(viewport, enter)
            if not enter.isAccepted():
                return False  # Qt sends the moves and the drop of a drag to what took its entry
            self.entered = True
        move = moving(position, action, self.mime)
        move.ignore()
        QApplication.sendEvent(viewport, move)
        return move.isAccepted()

    def leave(self) -> None:
        QApplication.sendEvent(self.listing.viewport(), QDragLeaveEvent())
        self.entered = False  # Qt sends the moves of a drag to what took its entry

    def drop(self, position: QPoint) -> None:
        self.over(position)
        if self.entered:
            event = dropping(position, Qt.DropAction.MoveAction, self.mime)
            QApplication.sendEvent(self.listing.viewport(), event)
            self.entered = False
        QApplication.processEvents()  # the menu moves once the drag is over


def pointer_moved(viewport: QWidget, position: QPoint) -> None:
    """The pointer at ``position`` of ``viewport``, its left button held."""
    local = QPointF(position)
    event = QMouseEvent(
        QEvent.Type.MouseMove,
        local,
        viewport.mapToGlobal(local),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
        NO_KEYS,
    )
    QApplication.sendEvent(viewport, event)


class TestDrag:
    def test_a_card_dropped_out_of_view_is_scrolled_to(self, window: MainWindow) -> None:
        # The list scrolls during a long drag, so that the old place of the card is out of view,
        # and the list keeps its scroll after a change of the project: it showed no move at all.
        for number in range(27):
            window.document.apply_insert_menu(Menu(name=f"Page {number}"))
        QApplication.processEvents()
        listing = listing_of(window)
        bar, viewport = listing.verticalScrollBar(), listing.viewport()
        listing.setCurrentRow(0)
        listing.scrollToItem(listing.item(0))
        bar.setValue(bar.maximum())  # as the drag scrolls at the edge
        row = next(
            row
            for row in range(2, listing.count() - 1)
            if listing.visualItemRect(listing.item(row)).top() >= 0
            and listing.visualItemRect(listing.item(row)).bottom() < viewport.height()
        )
        drag = Drag(window, 0)
        card = listing.visualItemRect(listing.item(row))
        moved = names(window)[0]
        drag.drop(QPoint(card.left() + 4, card.center().y()))
        place = names(window).index(moved)
        assert place == row - 1
        area = listing.visualItemRect(listing.item(place))
        assert area.top() >= 0 and area.bottom() < viewport.height()

    def test_a_click_on_a_card_seen_in_part_drags_nothing(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # The press scrolls the list to the card, which Qt counts as a move of the pointer: a
        # click moved by a pixel started to drag the card.
        for number in range(12):
            window.document.apply_insert_menu(Menu(name=f"Page {number}"))
        QApplication.processEvents()
        listing = listing_of(window)
        started: list[object] = []
        monkeypatch.setattr(listing, "startDrag", started.append)
        viewport, bar = listing.viewport(), listing.verticalScrollBar()
        bar.setValue(0)
        row, rect = next(
            (row, rect)
            for row in range(listing.count() - 1)
            for rect in [listing.visualItemRect(listing.item(row))]
            if rect.bottom() > viewport.height()
        )
        bar.setValue(rect.top() - viewport.height() + 10)  # 10 pixels of that card show
        rect = listing.visualItemRect(listing.item(row))
        pressed = QPoint(rect.center().x(), viewport.height() - 3)
        scrolled = bar.value()
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, NO_KEYS, pressed)
        assert listing.current_id() == _id_of(listing, row)
        assert bar.value() > scrolled  # the press moved the list
        pointer_moved(viewport, pressed + QPoint(1, 0))
        pointer_moved(viewport, pressed + QPoint(1, 1))
        assert not started
        far = QApplication.startDragDistance() + 2
        pointer_moved(viewport, pressed + QPoint(far, 0))
        assert len(started) == 1  # a real drag still starts
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, NO_KEYS, pressed)

    def test_the_cards_of_menus_can_be_dragged_and_no_other(self, window: MainWindow) -> None:
        listing = listing_of(window)
        assert listing.dragEnabled() and listing.viewport().acceptDrops()
        draggable = [
            bool(listing.item(row).flags() & Qt.ItemFlag.ItemIsDragEnabled)
            for row in range(listing.count())
        ]
        assert draggable == [True, True, True, False]  # the last adds a menu

    @pytest.mark.parametrize(
        ("moved", "row", "side", "order"),
        [
            (2, 0, "left", [SCENES, MAIN, CHAPTERS]),
            (2, 0, "right", [MAIN, SCENES, CHAPTERS]),
            (0, 1, "right", [CHAPTERS, MAIN, SCENES]),
            (0, 2, "left", [CHAPTERS, MAIN, SCENES]),
            (0, 2, "right", [CHAPTERS, SCENES, MAIN]),
            (1, 0, "left", [CHAPTERS, MAIN, SCENES]),
        ],
    )
    def test_a_card_goes_before_the_card_under_the_pointer_or_after_it(
        self, window: MainWindow, moved: int, row: int, side: str, order: list[str]
    ) -> None:
        listing = listing_of(window)
        listing.setCurrentRow(moved)  # as the press that starts a drag
        chosen = names(window)[moved]
        before = to_jsonable(window.document.project)
        drag = Drag(window, moved)
        assert drag.over(drag.half(row, side))
        drag.drop(drag.half(row, side))
        assert names(window) == order and cards(window) == [*order, "Nouveau menu"]
        assert shown(window) == chosen
        assert window.document.project.main_menu().name == MAIN
        assert window.document.undo_stack.count() == 1
        window.document.undo_stack.undo()
        assert to_jsonable(window.document.project) == before

    @pytest.mark.parametrize("where", ["card of a new menu", "below the cards"])
    def test_a_card_goes_last_on_the_card_of_a_new_menu_and_under_the_cards(
        self, window: MainWindow, where: str
    ) -> None:
        drag = Drag(window, 0)
        position = drag.card(3) if where == "card of a new menu" else drag.below()
        drag.drop(position)
        assert names(window) == [CHAPTERS, SCENES, MAIN]

    @pytest.mark.parametrize(
        ("moved", "row", "side"), [(1, 1, "left"), (1, 1, "right"), (1, 0, "right"), (1, 2, "left")]
    )
    def test_a_drop_that_moves_nothing_is_no_step(
        self, window: MainWindow, moved: int, row: int, side: str
    ) -> None:
        drag = Drag(window, moved)
        drag.drop(drag.half(row, side))
        assert names(window) == [MAIN, CHAPTERS, SCENES]
        assert window.document.undo_stack.count() == 0

    def test_a_bar_shows_where_the_card_would_go(self, window: MainWindow) -> None:
        listing = listing_of(window)
        first = listing.visualItemRect(listing.item(0))
        last = listing.visualItemRect(listing.item(2))
        before_first = (first.left() - 1, first.center().y())
        after_last = (last.right() + 1, last.center().y())
        assert not painted(listing, *before_first) and not painted(listing, *after_last)
        drag = Drag(window, 2)
        assert drag.over(drag.half(0, "left"))
        assert painted(listing, *before_first)
        drag.leave()
        assert not painted(listing, *before_first)
        drag = Drag(window, 0)
        assert drag.over(drag.card(3))
        assert painted(listing, *after_last) and not painted(listing, *before_first)
        assert drag.over(drag.half(0, "left"))  # where it is: nothing would move
        assert not painted(listing, *after_last) and not painted(listing, *before_first)
        drag.leave()

    def test_at_the_end_of_a_row_the_bar_shows_beside_the_pointer(self, window: MainWindow) -> None:
        for name in ("Bonus", "Langues"):  # five menus: the third row of cards is below
            ops.add_menu(window.document, name)
        QApplication.processEvents()
        listing = listing_of(window)
        listing.setCurrentRow(0)
        corner = listing.visualItemRect(listing.item(3))  # the last card shown in full
        assert listing.visualItemRect(listing.item(4)).bottom() > listing.viewport().height()
        drag = Drag(window, 0)
        assert drag.over(drag.half(3, "right"))
        assert painted(listing, corner.right() + 1, corner.center().y())
        drag.leave()
        # scrolled to the end, the pointer just above the first card shown: the bar is before it,
        # not after the card of the row scrolled out of the list
        listing.verticalScrollBar().setValue(listing.verticalScrollBar().maximum())
        card = listing.visualItemRect(listing.item(2))
        assert drag.over(QPoint(card.center().x(), card.top() - 1))
        assert painted(listing, card.left() - 1, card.center().y())
        drag.leave()

    def test_a_card_brings_its_menu_and_no_row_for_the_layers(self, window: MainWindow) -> None:
        # the list of layers takes rows dragged from nowhere Qt knows of, as those of another
        # BDStyler, as its own: a card must bring none
        listing = listing_of(window)
        mime = listing.model().mimeData([listing.model().index(2, 0)])
        assert mime.formats() == ["application/x-bdstyler-menu"]
        layers = window._layers.viewport()
        enter = entering(QPoint(20, 20), Qt.DropAction.MoveAction, mime)
        QApplication.sendEvent(layers, enter)
        assert not enter.isAccepted()

    def test_another_drag_than_a_card_of_the_list_is_refused(self, window: MainWindow) -> None:
        videos = window._navigation.video_list
        rows = videos.model().mimeData([videos.model().index(0, 0)])
        of_another_window = QMimeData()
        of_another_window.setData("application/x-bdstyler-menu", b"a-menu-of-another-project")
        for mime in (rows, of_another_window):
            drag = Drag(window, 0, mime)
            assert not drag.over(drag.half(2, "right"))
            drag.drop(drag.half(2, "right"))
        assert names(window) == [MAIN, CHAPTERS, SCENES]
        assert window.document.undo_stack.count() == 0

    def test_a_video_dragged_over_the_list_still_reaches_the_window(
        self, window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        listing = listing_of(window)
        added: list[list[Path]] = []
        monkeypatch.setattr(window, "add_title_paths", added.append)
        video = tmp_path / "film.mkv"
        video.touch()
        mime = QMimeData()  # the events do not own it
        mime.setUrls([QUrl.fromLocalFile(str(video))])
        position = listing.viewport().mapTo(
            window, listing.visualItemRect(listing.item(1)).center()
        )
        action, handle = Qt.DropAction.CopyAction, window.windowHandle()
        enter = entering(position, action, mime)
        QApplication.sendEvent(handle, enter)
        assert enter.isAccepted()
        QApplication.sendEvent(handle, moving(position, action, mime))
        QApplication.sendEvent(handle, dropping(position, action, mime))
        QApplication.processEvents()
        assert added == [[video]]
        assert names(window) == [MAIN, CHAPTERS, SCENES]


def test_a_project_without_titles_offers_to_add_videos(window: MainWindow) -> None:
    """Under the line that says to drag them: the button asks what the one of the heading asks,
    and goes once there is a title.
    """
    panel = window._navigation
    button = panel.empty_titles_button
    assert not button.isVisible()
    window.set_document(ProjectDocument(Project.new("Vide")))
    asked: list[bool] = []
    panel.addTitleRequested.disconnect()  # the window would open the dialog of files
    panel.addTitleRequested.connect(lambda: asked.append(True))
    assert button.isVisible() and button.text() == "Ajouter des vidéos…"
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    assert asked == [True]
