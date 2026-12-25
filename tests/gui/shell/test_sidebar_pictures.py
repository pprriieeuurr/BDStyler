"""The pictures of the menus in the panel on the left are drawn once for what they show (issue 16,
since 2.2.0): a list made again by each of the dozens of pages of a chapter menu drew every menu of
the project each time, and froze the window for seconds. A picture is kept with what it was drawn
from; it is drawn again when the menu changed, when the width of the card changed, when a picture
of a video of the menu came, and when the menu says it changed.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterator

import pytest
import shiboken6
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from bdstyler.encoders.ffmpeg import Frame
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.design import tokens
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.shell import sidebar
from bdstyler.gui.shell.sidebar import _PICTURE, Sidebar
from bdstyler.models import Button, Menu, Rect

Make = Callable[[], Sidebar]


class FakeLoader(QObject):
    """What the panel asks for the pictures of the videos: the ones that the test sets."""

    changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.frames: dict[str, Frame] = {}

    def frames_for(self, menu: Menu) -> dict[str, Frame]:
        return dict(self.frames)


@pytest.fixture
def renders(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    """How many times each menu was drawn."""
    counts: Counter[str] = Counter()
    draw = sidebar.render_menu_preview

    def spy(menu: Menu, *args: object, **kwargs: object) -> object:
        counts[menu.id] += 1
        return draw(menu, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(sidebar, "render_menu_preview", spy)
    return counts


@pytest.fixture
def make(doc: ProjectDocument, qapp: QApplication) -> Iterator[Make]:
    """``make()``: the panel on ``doc``, alone and not shown."""
    hosts: list[QWidget] = []

    def build() -> Sidebar:
        host = QWidget()
        hosts.append(host)
        panel = Sidebar(tokens.COMFORTABLE, host)
        panel.set_document(doc)
        return panel

    yield build
    for host in hosts:
        shiboken6.delete(host)


def move(doc: ProjectDocument, menu_id: str, element_id: str) -> None:
    """The element, big and in a corner."""
    command = SetFieldCommand.for_element(
        doc, menu_id, element_id, "rect", Rect(0, 0, 1400, 700), "Déplacer"
    )
    doc.undo_stack.push(command)


def picture_of(panel: Sidebar, menu_id: str) -> QPixmap:
    item = panel.menu_list.item(panel.menu_list.row_of(menu_id))
    picture = item.data(_PICTURE)
    assert isinstance(picture, QPixmap)
    return picture


class TestTheCache:
    def test_a_list_made_again_draws_nothing(
        self, make: Make, doc: ProjectDocument, renders: Counter[str]
    ) -> None:
        panel = make()
        assert sorted(renders) == sorted(menu.id for menu in doc.project.menus)
        assert set(renders.values()) == {1}
        renders.clear()
        panel._rebuild_menus()
        panel._rebuild_menus()
        assert sum(renders.values()) == 0

    def test_the_picture_kept_is_the_one_of_the_row(self, make: Make, doc: ProjectDocument) -> None:
        panel = make()
        main = doc.project.menus[0]
        before = picture_of(panel, main.id)
        panel._rebuild_menus()
        assert picture_of(panel, main.id).cacheKey() == before.cacheKey()

    def test_a_menu_added_is_drawn_and_the_others_are_not(
        self, make: Make, doc: ProjectDocument, renders: Counter[str]
    ) -> None:
        panel = make()
        renders.clear()
        new = ops.add_menu(doc)
        assert dict(renders) == {new: 1}
        assert panel.menu_list.row_of(new) >= 0

    def test_an_element_that_moves_draws_that_menu_again(
        self, make: Make, doc: ProjectDocument, renders: Counter[str]
    ) -> None:
        panel = make()
        main = doc.project.menus[0]
        button = main.buttons()[0]
        before = picture_of(panel, main.id).toImage()
        renders.clear()
        move(doc, main.id, button.id)
        panel.refresh_thumbnails()
        assert dict(renders) == {main.id: 1}
        assert picture_of(panel, main.id).toImage() != before

    def test_a_list_made_after_a_change_that_was_not_drawn_yet_draws_it(
        self, make: Make, doc: ProjectDocument, renders: Counter[str]
    ) -> None:
        panel = make()
        main = doc.project.menus[0]
        before = picture_of(panel, main.id).toImage()
        renders.clear()
        move(doc, main.id, main.buttons()[0].id)
        panel._rebuild_menus()  # before the timer of the change fires
        assert renders[main.id] == 1
        assert picture_of(panel, main.id).toImage() != before
        renders.clear()
        panel.refresh_thumbnails()  # nothing is left to draw
        assert sum(renders.values()) == 0

    def test_a_menu_that_says_it_changed_is_drawn_even_when_it_looks_the_same(
        self, make: Make, doc: ProjectDocument, renders: Counter[str]
    ) -> None:
        panel = make()
        main = doc.project.menus[0]
        renders.clear()
        panel._on_element_changed(main.id)  # as the loader does when a file changed on disk
        panel.refresh_thumbnails()
        assert dict(renders) == {main.id: 1}

    def test_a_list_made_before_the_timer_draws_what_a_menu_says_it_changed(
        self, make: Make, doc: ProjectDocument, renders: Counter[str]
    ) -> None:
        """What a menu says it changed is drawn by the list that comes first, even if the menu
        looks the same: a file that its pictures name may have changed on disk.
        """
        panel = make()
        main = doc.project.menus[0]
        renders.clear()
        panel._on_element_changed(main.id)
        panel._rebuild_menus()
        assert dict(renders) == {main.id: 1}
        renders.clear()
        panel._rebuild_menus()  # said once: drawn once
        panel.refresh_thumbnails()
        assert sum(renders.values()) == 0

    def test_a_menu_that_changed_without_a_word_is_drawn_again_by_the_next_list(
        self, make: Make, doc: ProjectDocument, renders: Counter[str]
    ) -> None:
        """A project that comes back whole (an undo, a file opened) says nothing of each menu: what
        the menu is now tells whether its picture is still right.
        """
        panel = make()
        main = doc.project.menus[0]
        before = picture_of(panel, main.id).toImage()
        renders.clear()
        main.buttons()[0].rect = Rect(0, 0, 1400, 700)  # no signal
        panel._rebuild_menus()
        assert dict(renders) == {main.id: 1}
        assert picture_of(panel, main.id).toImage() != before

    def test_another_pixel_ratio_draws_every_menu_again_at_its_size(
        self,
        make: Make,
        doc: ProjectDocument,
        renders: Counter[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A window dragged to another screen: the same menus, more or fewer pixels."""
        panel = make()
        main = doc.project.menus[0]
        width = picture_of(panel, main.id).width()
        renders.clear()
        monkeypatch.setattr(Sidebar, "devicePixelRatioF", lambda self: 2.0)
        panel._rebuild_menus()
        assert sorted(renders) == sorted(menu.id for menu in doc.project.menus)
        assert picture_of(panel, main.id).width() > width

    def test_another_width_draws_every_menu_again(
        self, make: Make, doc: ProjectDocument, renders: Counter[str]
    ) -> None:
        panel = make()
        renders.clear()
        panel._thumbnail += 40
        panel._rebuild_menus()
        assert sorted(renders) == sorted(menu.id for menu in doc.project.menus)
        assert set(renders.values()) == {1}

    def test_a_picture_of_a_video_that_comes_draws_that_menu_again(
        self, make: Make, doc: ProjectDocument, renders: Counter[str]
    ) -> None:
        panel = make()
        loader = FakeLoader()
        panel.set_thumbnails(loader)
        panel._rebuild_menus()  # the loader has nothing yet: the play sign, as before
        main = doc.project.menus[0]
        button = main.buttons()[0]
        renders.clear()
        loader.frames = {button.id: Frame(2, 1, bytes((9, 8, 7, 255, 6, 5, 4, 255)))}
        panel._rebuild_menus()
        assert renders[main.id] == 1  # its pictures are not the ones it was drawn from
        renders.clear()
        panel._rebuild_menus()
        assert sum(renders.values()) == 0  # the same pictures: the same drawing
        loader.frames = {button.id: Frame(2, 1, bytes((1, 2, 3, 255, 4, 5, 6, 255)))}
        loader.changed.emit((main.id,))
        panel.refresh_thumbnails()
        assert renders[main.id] == 1

    def test_a_menu_that_goes_leaves_nothing_behind(self, make: Make, doc: ProjectDocument) -> None:
        panel = make()
        new = ops.add_menu(doc)
        assert new in panel._pictures
        ops.delete_menu(doc, new)
        assert new not in panel._pictures
        assert set(panel._pictures) == {menu.id for menu in doc.project.menus}
        doc.undo_stack.undo()  # it comes back: drawn again
        assert new in panel._pictures

    def test_a_new_document_starts_with_nothing(self, make: Make, doc: ProjectDocument) -> None:
        panel = make()
        other = ProjectDocument()
        panel.set_document(other)
        assert set(panel._pictures) == {menu.id for menu in other.project.menus}

    def test_a_renamed_menu_is_not_confused_with_its_neighbour(
        self, make: Make, doc: ProjectDocument, renders: Counter[str]
    ) -> None:
        """Two menus that look the same are told apart by their identifier: the picture of one is
        never given to the other."""
        panel = make()
        first = ops.add_menu(doc, "A")
        second = ops.add_menu(doc, "A")
        renders.clear()
        panel._rebuild_menus()
        assert sum(renders.values()) == 0
        assert picture_of(panel, first).cacheKey() != picture_of(panel, second).cacheKey()
        button = Button(label="X", rect=Rect(0, 0, 100, 100))
        ops.add_element(doc, second, button)  # only the second changed
        panel.refresh_thumbnails()
        assert renders[first] == 0 and renders[second] >= 1
