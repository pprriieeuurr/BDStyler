"""The chapter menu of a title in the window: the tabs that its pages get, what it costs to make
and undo dozens of them, the dialog that asks how, and what the three entry points (the button of
the Title panel, the right click on the title, the command of the window) say and do together
(issue 16, since 2.2.0).

The operations themselves: ``tests/gui/test_chapter_menu_ops.py``; the dialog:
``tests/gui/test_chapter_menu_dialog.py``; the pictures of the panel on the left:
``tests/gui/shell/test_sidebar_pictures.py``.
"""

from __future__ import annotations

import copy
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QMenu, QStyleOptionViewItem, QWidget

from bdstyler import i18n
from bdstyler.core.chapter_menus import ChapterMenuOptions
from bdstyler.core.settings import SettingsStore
from bdstyler.gui import chapter_menu_actions, title_panel
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell import sidebar
from bdstyler.models import Menu, Project, Title, pages_of, validate_project

from ..core.chapter_menus_support import chapter_buttons, film, project_of

GENERATE = "Générer le menu de chapitres…"
UPDATE = "Mettre à jour le menu de chapitres"
#: Chapters for seven pages of 3 x 2 buttons, and for seventeen.
SEVEN, SEVENTEEN = 37, 100

Asked = list[tuple[Project, Title]]


class Window:
    """A window on a film with ``chapters`` chapters, and what the tests watch of it."""

    def __init__(self, window: MainWindow, title: Title) -> None:
        self.window, self.title = window, title
        self.errors: list[tuple[str, str]] = []
        self.asked: Asked = []
        self.options = ChapterMenuOptions()
        window.report_error = lambda caption, text: self.errors.append((caption, text))
        window.ask_chapter_menu = self._ask

    def _ask(self, project: Project, title: Title) -> ChapterMenuOptions | None:
        self.asked.append((project, title))
        return self.options

    @property
    def doc(self) -> ProjectDocument:
        return self.window.document

    @property
    def tabs(self) -> list[str]:
        return self.window.open_menu_ids()

    def pages(self) -> list[Menu]:
        return pages_of(self.doc.project, self.title.id)


@pytest.fixture
def make_window(qapp: QApplication, tmp_path: Path) -> Callable[..., Window]:
    """``make_window(chapters, **project)``: the window, shown, on a project of a film and its
    main menu, with the film shown in the panel; no dialog is ever run.
    """
    made: list[MainWindow] = []

    def build(chapters: int = 13, **kwargs: object) -> Window:
        title = film(chapters, duration_ms=2_000_000, **kwargs)  # type: ignore[arg-type]
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        window = MainWindow(ProjectDocument(project_of(title)), restore_state=False, settings=store)
        window.resize(1400, 850)
        window.show()
        qapp.processEvents()
        window.show_title(title.id)
        made.append(window)
        return Window(window, title)

    return build


# --------------------------------------------------------------------------- #
# The tabs
# --------------------------------------------------------------------------- #
class TestTheTabs:
    def test_only_the_first_page_gets_a_tab(self, make_window: Callable[..., Window]) -> None:
        w = make_window(SEVEN)
        before = w.tabs
        w.window.request_chapter_menu(w.title.id)
        pages = w.pages()
        assert len(pages) == 7
        assert w.tabs == [*before, pages[0].id]
        assert [m.id for m in pages if m.id in w.tabs] == [pages[0].id]
        scene = w.window.current_scene()
        assert scene is not None and scene.menu_id == pages[0].id
        assert w.errors == []

    def test_undo_takes_that_tab_away_and_redo_gives_one_back(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(SEVEN)
        before = w.tabs
        w.window.request_chapter_menu(w.title.id)
        first = w.pages()[0].id
        w.doc.undo_stack.undo()
        assert w.tabs == before and w.pages() == []
        w.doc.undo_stack.redo()
        assert w.tabs == [*before, first]
        assert len(w.pages()) == 7

    def test_a_page_added_by_an_update_gets_none(self, make_window: Callable[..., Window]) -> None:
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)
        tabs = w.tabs
        for _ in range(7):
            ops.add_chapter(w.doc, w.title.id)  # 20 chapters: a fourth page
        w.window.request_chapter_menu(w.title.id)
        assert len(w.pages()) == 4
        assert w.tabs == tabs
        w.doc.undo_stack.undo()  # the page goes, and comes back with redo, with no tab
        w.doc.undo_stack.redo()
        assert w.tabs == tabs

    def test_a_page_that_comes_back_with_undo_gets_none(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)
        tabs = w.tabs
        ops.delete_chapters(w.doc, w.title.id, list(range(6, 13)))  # 6 chapters: one page
        w.window.request_chapter_menu(w.title.id)
        assert len(w.pages()) == 1
        w.doc.undo_stack.undo()  # the two pages that went come back
        assert len(w.pages()) == 3
        assert w.tabs == tabs

    def test_the_other_menus_still_open_a_tab_each(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(SEVEN)
        before = w.tabs
        w.window.new_menu()
        w.window.new_menu()
        assert len(w.tabs) == len(before) + 2

    def test_it_opens_the_first_page_of_each_title(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        other = film(13, name="Bonus", duration_ms=2_000_000)
        w.doc.apply_insert_title(other)
        w.window.request_chapter_menu(w.title.id)
        w.window.show_title(other.id)
        w.window.request_chapter_menu(other.id)
        project = w.doc.project
        firsts = [pages_of(project, t.id)[0].id for t in (w.title, other)]
        pages = {page.id for t in (w.title, other) for page in pages_of(project, t.id)}
        assert [menu_id for menu_id in w.tabs if menu_id in pages] == firsts

    def test_the_rule_asks_the_set_a_page_is_in_not_the_position(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)
        first, second, _third = w.pages()
        w.window._on_menu_added(second.id)
        assert second.id not in w.tabs
        w.window._on_menu_added(first.id)
        assert first.id in w.tabs


# --------------------------------------------------------------------------- #
# What it costs
# --------------------------------------------------------------------------- #
def slideshow_menu(w: Window, folder: Path, count: int) -> str:
    """A slideshow of ``count`` photos with a chapter menu with thumbnails, shown in the panel:
    its title.
    """
    photos = [folder / f"{number}.jpg" for number in range(count)]
    for path in photos:
        path.write_bytes(b"photo")
    title_id = ops.add_slideshow(w.doc, photos, "Vacances")
    w.options = ChapterMenuOptions(columns=4, rows=3, thumbnails=True)
    w.window.request_chapter_menu(title_id)
    assert w.errors == []
    w.window.show_title(title_id)
    return title_id


def moments(w: Window, title_id: str) -> dict[tuple[str, str], int]:
    """The instant that each button of the pages of ``title_id`` takes its picture at."""
    return {
        (page.id, button.id): button.thumbnail_time_ms
        for page in pages_of(w.doc.project, title_id)
        for button in page.buttons()
        if button.thumbnail_title_id == title_id
    }


class TestCost:
    @pytest.fixture
    def renders(self, monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
        """How many times the panel on the left drew each menu."""
        counts: Counter[str] = Counter()
        draw = sidebar.render_menu_preview

        def spy(menu: Menu, *args: object, **kwargs: object) -> object:
            counts[menu.id] += 1
            return draw(menu, *args, **kwargs)  # type: ignore[arg-type]

        monkeypatch.setattr(sidebar, "render_menu_preview", spy)
        return counts

    def test_seventeen_pages_draw_each_page_once_and_nothing_else(
        self, make_window: Callable[..., Window], renders: Counter[str]
    ) -> None:
        w = make_window(SEVENTEEN)
        before = {menu.id for menu in w.doc.project.menus}
        renders.clear()
        w.window.request_chapter_menu(w.title.id)
        pages = w.pages()
        assert len(pages) == 17
        assert not [menu_id for menu_id in before if renders[menu_id]]
        assert {page.id for page in pages} >= set(renders)
        assert max(renders.values()) == 1
        assert sum(renders.values()) == 17

    def test_undo_draws_nothing_and_redo_each_page_once(
        self, make_window: Callable[..., Window], renders: Counter[str]
    ) -> None:
        w = make_window(SEVENTEEN)
        w.window.request_chapter_menu(w.title.id)
        renders.clear()
        w.doc.undo_stack.undo()
        assert sum(renders.values()) == 0
        w.doc.undo_stack.redo()
        assert len(w.pages()) == 17
        assert max(renders.values()) == 1 and sum(renders.values()) == 17

    def test_one_tab_is_opened_for_the_whole_operation(
        self, make_window: Callable[..., Window], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        w = make_window(SEVENTEEN)
        opened: list[str] = []
        real = w.window.open_menu
        monkeypatch.setattr(
            w.window, "open_menu", lambda menu_id: opened.append(menu_id) or real(menu_id)
        )
        w.window.request_chapter_menu(w.title.id)
        first = w.pages()[0].id
        assert opened == [first]
        opened.clear()
        w.doc.undo_stack.undo()
        assert opened == []
        w.doc.undo_stack.redo()
        assert opened == [first]

    def test_a_step_that_moves_many_chapter_buttons_reads_the_pages_once_done(
        self, make_window: Callable[..., Window], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """A photo shown longer moves the chapters after it, and the picture of each of their
        buttons: what the entries of the chapter menu say is read for the step, not once for
        each button (each reading goes through all the pages).
        """
        w = make_window()
        title_id = slideshow_menu(w, tmp_path, 25)
        looks: list[str] = []
        for module in (chapter_menu_actions, title_panel):
            real = module.chapter_menu_entry

            def counted(project: Project, title: str, real: Callable[..., object] = real) -> object:
                looks.append(title)
                return real(project, title)

            monkeypatch.setattr(module, "chapter_menu_entry", counted)
        show = w.doc.require_title(title_id).slideshow
        assert show is not None
        slides = [replace(show.slides[0], duration_ms=9_000), *show.slides[1:]]
        for step in (
            lambda: ops.set_slideshow(w.doc, title_id, replace(show, slides=slides)),
            w.doc.undo_stack.undo,
            w.doc.undo_stack.redo,
        ):
            before = moments(w, title_id)
            looks.clear()
            step()
            moved = [key for key, ms in moments(w, title_id).items() if before[key] != ms]
            assert len(moved) >= 24
            assert 0 < len(looks) < 10

    def test_the_handler_of_the_tabs_hears_every_page(
        self, make_window: Callable[..., Window], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        w = make_window(SEVEN)
        heard: list[str] = []
        real = w.window._on_menu_added
        monkeypatch.setattr(
            w.window, "_on_menu_added", lambda menu_id: heard.append(menu_id) or real(menu_id)
        )
        # the connection of the document holds the bound method of the window as it was
        w.window._bind(w.doc)
        heard.clear()
        w.window.request_chapter_menu(w.title.id)
        assert heard.count(w.pages()[1].id) >= 1  # told of each page, opens one of them


# --------------------------------------------------------------------------- #
# What the window says and does
# --------------------------------------------------------------------------- #
class TestGenerating:
    def test_it_asks_how_then_makes_the_pages_in_one_step(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        w.options = ChapterMenuOptions(columns=2, rows=2)
        w.window.request_chapter_menu(w.title.id)
        assert len(w.asked) == 1 and w.asked[0][1] is w.title
        assert len(w.pages()) == 4
        assert w.doc.undo_stack.count() == 1
        assert w.doc.undo_stack.undoText() == "Générer le menu de chapitres"

    def test_it_says_which_page_a_button_is_still_to_lead_to(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)
        message = w.window.statusBar().currentMessage()
        assert "Aller à un menu" in message and w.pages()[0].name in message
        keys = w.window.act_undo.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        assert keys  # the message gives the shortcut of the system: Ctrl+Z, or ⌘Z on a Mac
        assert "3 pages" in message and keys in message

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("code", ["fr", "en", "de", "es", "it"])
    def test_that_page_is_named_before_the_place_where_the_status_bar_cuts(
        self, make_window: Callable[..., Window], code: str
    ) -> None:
        """The status bar gives its message the room that its permanent widgets leave (about
        half of a window of 1400 pixels) and cuts what does not fit at the end: the page to lead
        to must be read whole, in each language, with its name as the generator writes it.
        """
        i18n.install(code)
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)
        bar = w.window.statusBar()
        message, name = bar.currentMessage(), w.pages()[0].name
        assert name in message
        needed = bar.fontMetrics().horizontalAdvance(message[: message.index(name) + len(name)])
        widgets = bar.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
        room = min(child.x() for child in widgets if child.isVisible() and child.x() > 0)
        assert needed <= room, (message, needed, room)

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("code", ["fr", "en", "de", "es", "it"])
    def test_pages_that_are_the_disc_menu_say_which_page_is_the_main_menu(
        self, make_window: Callable[..., Window], code: str
    ) -> None:
        """Nothing is left to do: the message names the main menu, which the status bar must
        not cut off (see the test before).
        """
        i18n.install(code)
        w = make_window(13)
        w.options = ChapterMenuOptions(standalone=True)
        w.window.request_chapter_menu(w.title.id)
        bar = w.window.statusBar()
        message, name = bar.currentMessage(), w.pages()[0].name
        assert w.doc.project.main_menu() is w.pages()[0]
        assert "3" in message and name in message
        needed = bar.fontMetrics().horizontalAdvance(message[: message.index(name) + len(name)])
        widgets = bar.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
        room = min(child.x() for child in widgets if child.isVisible() and child.x() > 0)
        assert needed <= room, (message, needed, room)

    def test_the_empty_menu_of_a_new_project_goes_with_its_tab(
        self, qapp: QApplication, tmp_path: Path
    ) -> None:
        title = film(13, duration_ms=2_000_000)
        project = Project.new()
        project.add_title(title)
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        window = MainWindow(ProjectDocument(project), restore_state=False, settings=store)
        window.show()
        qapp.processEvents()
        empty = project.menus[0].id
        assert window.open_menu_ids() == [empty]
        window.ask_chapter_menu = lambda _project, _title: ChapterMenuOptions(standalone=True)
        window.request_chapter_menu(title.id)
        first = pages_of(window.document.project, title.id)[0].id
        assert window.open_menu_ids() == [first]
        window.document.undo_stack.undo()
        assert [menu.id for menu in window.document.project.menus] == [empty]
        assert window.open_menu_ids() == [empty]

    def test_giving_up_pushes_nothing(self, make_window: Callable[..., Window]) -> None:
        w = make_window(13)
        w.window.ask_chapter_menu = lambda project, title: None
        before = w.tabs
        w.window.request_chapter_menu(w.title.id)
        assert w.doc.undo_stack.count() == 0 and w.pages() == []
        assert w.tabs == before and w.errors == []

    def test_a_refusal_is_said_and_pushes_nothing(self, make_window: Callable[..., Window]) -> None:
        w = make_window(13)
        w.options = ChapterMenuOptions(back_menu_id="no-such-menu")
        before = w.tabs
        w.window.request_chapter_menu(w.title.id)
        assert w.doc.undo_stack.count() == 0 and w.pages() == [] and w.tabs == before
        [(caption, text)] = w.errors
        assert caption == "Menu de chapitres" and "« Retour » mène n'existe pas" in text

    def test_a_slot_is_refused_without_asking(self, make_window: Callable[..., Window]) -> None:
        w = make_window(13)
        slot = film(5, name="Libre", source=False)
        w.doc.apply_insert_title(slot)
        w.window.request_chapter_menu(slot.id)
        assert w.asked == [] and w.doc.undo_stack.count() == 0
        [(_caption, text)] = w.errors
        assert "pas encore de vidéo" in text

    def test_a_title_that_is_gone_does_nothing(self, make_window: Callable[..., Window]) -> None:
        w = make_window(13)
        w.window.request_chapter_menu("no-such-title")
        assert w.asked == [] and w.errors == [] and w.doc.undo_stack.count() == 0


class TestUpdating:
    def test_it_does_not_ask_and_makes_one_step(self, make_window: Callable[..., Window]) -> None:
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)
        ops.add_chapter(w.doc, w.title.id)
        steps = w.doc.undo_stack.count()
        w.window.request_chapter_menu(w.title.id)
        assert len(w.asked) == 1  # the dialog came for the generation only
        assert w.doc.undo_stack.count() == steps + 1
        assert w.doc.undo_stack.undoText() == UPDATE
        message = w.window.statusBar().currentMessage()
        keys = w.window.act_undo.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        assert keys  # the message gives the shortcut of the system: Ctrl+Z, or ⌘Z on a Mac
        assert "mis à jour" in message and keys in message

    def test_a_page_that_was_deleted_by_hand_is_made_again_and_the_project_is_whole(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)
        ops.delete_menu(w.doc, w.pages()[1].id)
        before = [issue.code for issue in validate_project(w.doc.project)]
        assert "action.target_missing" in before and "menu.chapters_stale" in before
        w.window.request_chapter_menu(w.title.id)
        assert [issue.code for issue in validate_project(w.doc.project)] == []
        assert len(w.pages()) == 3 and w.doc.undo_stack.undoText() == UPDATE
        assert "1 page ajoutée" in w.window.statusBar().currentMessage()
        w.window.request_chapter_menu(w.title.id)  # and a second time there is nothing to do
        assert w.window.statusBar().currentMessage() == "Le menu de chapitres est déjà à jour"

    def test_pages_that_are_up_to_date_say_so_and_push_nothing(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)
        steps = w.doc.undo_stack.count()
        w.window.request_chapter_menu(w.title.id)
        assert w.doc.undo_stack.count() == steps
        assert w.window.statusBar().currentMessage() == "Le menu de chapitres est déjà à jour"

    def test_a_title_left_with_one_chapter_is_refused_with_its_reason(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)
        ops.delete_chapters(w.doc, w.title.id, list(range(1, 13)))
        steps = w.doc.undo_stack.count()
        w.window.request_chapter_menu(w.title.id)
        assert w.doc.undo_stack.count() == steps
        [(_caption, text)] = w.errors
        assert "au moins deux chapitres" in text


class TestTheNamesOfThePages:
    def test_the_cards_of_the_panel_cut_a_long_title_not_the_number_of_the_page(
        self, make_window: Callable[..., Window]
    ) -> None:
        """A card shows a menu in about a hundred pixels and cuts its name at the end: pages whose
        names began with the title read the same ("Vacances d'été en…" seven times).
        """
        w = make_window(SEVEN, name="Vacances d'été en famille")
        w.window.request_chapter_menu(w.title.id)
        pages = w.pages()
        assert len(pages) == 7
        view = w.window._navigation.menu_list
        option = QStyleOptionViewItem()
        option.initFrom(view)
        delegate = view.itemDelegate()
        model = view.model()
        shown = []
        for page in pages:
            [index] = [
                model.index(row, 0)
                for row in range(model.rowCount())
                if model.index(row, 0).data(sidebar._ID) == page.id
            ]
            text = str(index.data(Qt.ItemDataRole.DisplayRole))
            assert text == page.name
            width = delegate.sizeHint(option, index).width() - 4  # what paint() gives the name
            shown.append(option.fontMetrics.elidedText(text, Qt.TextElideMode.ElideRight, width))
        assert any(text != page.name for text, page in zip(shown, pages, strict=True))  # cut
        assert len(set(shown)) == 7, shown


# --------------------------------------------------------------------------- #
# The three entry points
# --------------------------------------------------------------------------- #
def right_click_entry(window: MainWindow, title_id: str) -> QAction:
    """The entry of the chapter menu in the right click on the title, in the panel on the left."""
    pane = window._navigation
    view = pane.video_list
    row = view.visualItemRect(view.item(view.row_of(title_id)))
    menu: QMenu = pane.context_menu(view, row.center())
    entries = [a for a in menu.actions() if a.text() in (GENERATE, UPDATE)]
    assert len(entries) == 1
    return entries[0]


def seen(w: Window, title: Title | None = None) -> list[tuple[str, bool]]:
    """What the button, the right click and the command say and allow, in this order."""
    title = title or w.title
    w.window.show_title(title.id)
    button = w.window._title_panel.chapter_menu_button
    entry = right_click_entry(w.window, title.id)
    command = w.window.act_title_chapter_menu
    return [(x.text(), x.isEnabled()) for x in (button, entry, command)]


class TestTheEntryPoints:
    def test_they_follow_a_step_that_changes_only_the_pages_and_its_undo(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)

        def stale() -> list[bool]:
            tips = (
                w.window._title_panel.chapter_menu_button.toolTip(),
                w.window.act_title_chapter_menu.statusTip(),
            )
            return [tip.startswith("Les chapitres ont changé") for tip in tips]

        def delete_two_chapter_buttons() -> None:
            page = w.pages()[0]
            ops.delete_elements(w.doc, page.id, [b.id for b in chapter_buttons(page)[:2]])

        w.window.show_title(w.title.id)
        assert stale() == [False, False]
        delete_two_chapter_buttons()
        assert stale() == [True, True]
        w.doc.undo_stack.undo()
        assert stale() == [False, False]
        # another project, whose history the window follows as well
        w.window.set_document(ProjectDocument(copy.deepcopy(w.doc.project)))
        w.window.show_title(w.title.id)
        delete_two_chapter_buttons()
        assert stale() == [True, True]
        w.doc.undo_stack.undo()
        assert stale() == [False, False]

    def test_they_offer_the_generation_then_the_update(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        assert seen(w) == [(GENERATE, True)] * 3
        w.window.request_chapter_menu(w.title.id)
        assert seen(w) == [(UPDATE, True)] * 3
        w.doc.undo_stack.undo()
        assert seen(w) == [(GENERATE, True)] * 3

    @pytest.mark.parametrize("entry", ["button", "right click", "command"])
    def test_each_one_makes_the_pages(self, make_window: Callable[..., Window], entry: str) -> None:
        w = make_window(13)
        window = w.window
        {
            "button": window._title_panel.chapter_menu_button.click,
            "right click": right_click_entry(window, w.title.id).trigger,
            "command": window.act_title_chapter_menu.trigger,
        }[entry]()
        assert len(w.pages()) == 3 and w.doc.undo_stack.count() == 1
        assert len(w.asked) == 1

    @pytest.mark.parametrize("entry", ["button", "right click", "command"])
    def test_each_one_updates_the_pages(
        self, make_window: Callable[..., Window], entry: str
    ) -> None:
        w = make_window(13)
        window = w.window
        window.request_chapter_menu(w.title.id)
        ops.add_chapter(w.doc, w.title.id)
        steps = w.doc.undo_stack.count()
        {
            "button": window._title_panel.chapter_menu_button.click,
            "right click": right_click_entry(window, w.title.id).trigger,
            "command": window.act_title_chapter_menu.trigger,
        }[entry]()
        assert w.doc.undo_stack.count() == steps + 1
        assert len(w.asked) == 1  # no dialog

    def test_a_slot_has_them_all_disabled_with_the_reason(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        slot = film(5, name="Libre", source=False)
        w.doc.apply_insert_title(slot)
        assert seen(w, slot) == [(GENERATE, False)] * 3
        window = w.window
        reason = window._title_panel.chapter_menu_button.toolTip()
        assert "pas encore de vidéo" in reason
        assert "pas encore de vidéo" in right_click_entry(window, slot.id).statusTip()
        assert "pas encore de vidéo" in window.act_title_chapter_menu.statusTip()

    def test_one_chapter_is_not_enough(self, make_window: Callable[..., Window]) -> None:
        w = make_window(13)
        ops.delete_chapters(w.doc, w.title.id, list(range(1, 13)))
        assert seen(w) == [(GENERATE, False)] * 3
        assert "au moins deux chapitres" in w.window._title_panel.chapter_menu_button.toolTip()

    def test_a_project_without_a_menu_can_have_one(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        for menu in list(w.doc.project.menus):
            ops.delete_menu(w.doc, menu.id)
        assert seen(w) == [(GENERATE, True)] * 3  # pages that are the disc's menu

    def test_a_single_menu_is_enough(self, make_window: Callable[..., Window]) -> None:
        w = make_window(13)
        assert len(w.doc.project.menus) == 1
        assert seen(w) == [(GENERATE, True)] * 3

    def test_they_follow_the_chapters_the_window_shows(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(2)
        assert seen(w) == [(GENERATE, True)] * 3
        ops.delete_chapters(w.doc, w.title.id, [1])
        assert seen(w) == [(GENERATE, False)] * 3
        w.doc.undo_stack.undo()
        assert seen(w) == [(GENERATE, True)] * 3

    def test_the_tip_of_an_update_says_when_the_chapters_changed(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        w.window.request_chapter_menu(w.title.id)
        button = w.window._title_panel.chapter_menu_button
        assert "ont changé" not in button.toolTip()
        ops.add_chapter(w.doc, w.title.id)
        assert "Les chapitres ont changé" in button.toolTip()
        w.window.request_chapter_menu(w.title.id)
        assert "ont changé" not in button.toolTip()

    def test_the_right_click_of_a_menu_has_no_such_entry(
        self, make_window: Callable[..., Window]
    ) -> None:
        w = make_window(13)
        pane = w.window._navigation
        view = pane.menu_list
        row = view.visualItemRect(view.item(0))
        menu = pane.context_menu(view, row.center())
        assert not [a for a in menu.actions() if a.text() in (GENERATE, UPDATE)]
