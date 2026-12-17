"""The start of the disc in the "Title" panel: the box that says whether the title starts the disc,
what ticking it does, its place and its width among the rows of the group of the playback, and the
two windows that hold the panel, with the right-click menu of a title and the rows that tell which
title or menu starts the disc, in each of them.

What the start is made of: ``tests/core/test_disc_start.py``; what the disc does with it:
``tests/integration/test_first_play.py``; the other places of the command (the ribbon, the
Information page): ``test_modern_window.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QFormLayout, QGroupBox, QMenu

from bdstyler import i18n
from bdstyler.core.disc_start import main_menu_start, title_start
from bdstyler.core.settings import SettingsStore
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern import navigation
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.gui.project_tree import fill_context_menu
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import Action, ActionKind, Project, Title

MakePanel = Callable[..., TitlePanel]


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    return doc.project.titles[0]


@pytest.fixture
def panel(make_panel: MakePanel, doc: ProjectDocument) -> TitlePanel:
    """The panel of the film, wired to the changes of the project as the windows wire it."""
    widget = make_panel()
    doc.projectChanged.connect(widget.on_project_changed)
    return widget


def start_named(project: Project, name: str) -> Action:
    """The start of the disc that each test names; the film is the title of the panel."""
    film, bonus = project.titles
    return {
        "usual": main_menu_start(),
        "the film": title_start(film.id),
        "a chapter of the film": Action(
            kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2
        ),
        "the other title": title_start(bonus.id),
        "a menu": Action(kind=ActionKind.JUMP_MENU, menu_id=project.menus[1].id),
        "nothing": Action(kind=ActionKind.NONE),
    }[name]


# --------------------------------------------------------------------------- #
# The box
# --------------------------------------------------------------------------- #
class TestTheBox:
    def test_it_is_the_first_row_of_the_group_of_the_playback(self, panel: TitlePanel) -> None:
        group = panel.start_check.parentWidget()
        assert isinstance(group, QGroupBox) and group.title() == "Lecture"
        assert panel.end_combo.parentWidget() is group  # the list of the end is in the group too
        form = group.layout()
        assert isinstance(form, QFormLayout)
        first = form.itemAt(0, QFormLayout.ItemRole.SpanningRole)
        assert first is not None and first.widget() is panel.start_check
        assert panel.start_check.text() == "Lire au démarrage du disque"

    def test_it_says_what_it_does_and_where_the_disc_goes_next(self, panel: TitlePanel) -> None:
        tip = panel.start_check.toolTip()
        assert "avant tout menu" in tip and "« À la fin »" in tip and "menu principal" in tip

    @pytest.mark.parametrize(
        ("start", "ticked"),
        [
            ("usual", False),
            ("the film", True),
            ("a chapter of the film", True),  # a project file can start with a chapter
            ("the other title", False),
            ("a menu", False),
            ("nothing", False),
        ],
    )
    def test_it_is_ticked_when_the_title_starts_the_disc(
        self, panel: TitlePanel, doc: ProjectDocument, start: str, ticked: bool
    ) -> None:
        doc.project.first_play = start_named(doc.project, start)
        panel.refresh()
        assert panel.start_check.isChecked() is ticked

    def test_it_is_the_state_of_the_title_shown(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        bonus = doc.project.titles[1]
        doc.project.first_play = title_start(film.id)
        panel.refresh()
        assert panel.start_check.isChecked()
        panel.set_context(doc, bonus.id)
        assert not panel.start_check.isChecked()
        panel.set_context(doc, film.id)
        assert panel.start_check.isChecked()

    def test_showing_a_title_changes_nothing_to_the_start(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = start_named(doc.project, "a menu")
        steps = doc.undo_stack.count()
        panel.set_context(doc, doc.project.titles[1].id)
        panel.set_context(doc, film.id)
        assert doc.project.first_play == start_named(doc.project, "a menu")
        assert doc.undo_stack.count() == steps


# --------------------------------------------------------------------------- #
# What ticking and unticking it does
# --------------------------------------------------------------------------- #
class TestTheChange:
    def test_ticking_it_starts_the_disc_with_the_title_in_one_undo_step(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        steps = doc.undo_stack.count()
        panel.start_check.click()
        assert doc.project.first_play == title_start(film.id)
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Lancement du disque"
        assert doc.is_modified and panel.start_check.isChecked()

    def test_unticking_it_starts_the_disc_on_the_main_menu_again(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = title_start(film.id)
        panel.refresh()
        steps = doc.undo_stack.count()
        panel.start_check.click()
        assert doc.project.first_play == main_menu_start()
        assert doc.undo_stack.count() == steps + 1
        assert not panel.start_check.isChecked()

    def test_the_box_follows_undo_and_redo(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        panel.start_check.click()
        doc.undo_stack.undo()
        assert doc.project.first_play == main_menu_start()
        assert not panel.start_check.isChecked()
        doc.undo_stack.redo()
        assert doc.project.first_play == title_start(film.id)
        assert panel.start_check.isChecked()

    def test_ticking_it_on_another_title_takes_the_start_from_the_first(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        bonus = doc.project.titles[1]
        panel.start_check.click()
        panel.set_context(doc, bonus.id)
        assert not panel.start_check.isChecked()  # one title at a time
        panel.start_check.click()
        assert doc.project.first_play == title_start(bonus.id)
        panel.set_context(doc, film.id)
        assert not panel.start_check.isChecked()

    def test_ticking_it_replaces_a_start_on_a_menu(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        doc.project.first_play = start_named(doc.project, "a menu")
        panel.refresh()
        panel.start_check.click()
        assert doc.project.first_play == title_start(film.id)

    def test_unticking_the_title_of_a_start_from_a_chapter_goes_to_the_main_menu(
        self, panel: TitlePanel, doc: ProjectDocument
    ) -> None:
        doc.project.first_play = start_named(doc.project, "a chapter of the film")
        panel.refresh()
        assert panel.start_check.isChecked()
        panel.start_check.click()
        assert doc.project.first_play == main_menu_start()

    def test_the_panel_is_not_read_again_for_its_own_change_but_is_for_the_others(
        self, panel: TitlePanel, doc: ProjectDocument, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        reads: list[str] = []
        monkeypatch.setattr(panel, "refresh", lambda: reads.append("read"))
        panel.start_check.click()
        assert reads == []  # its own change: the box shows it, and the tables are left as they are
        doc.undo_stack.undo()
        assert reads == ["read"]  # a change that comes from elsewhere


# --------------------------------------------------------------------------- #
# Its width, in each language
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", i18n.available_languages())
def test_the_row_adds_nothing_to_the_width_that_the_group_asks(
    make_panel: MakePanel, language: None, name: str
) -> None:
    """The panel has no room to spare (310 px): the box is not wider than what the group of the
    playback asks without it, whatever the language.
    """
    assert i18n.install(name) == name
    panel = make_panel()
    group = panel.start_check.parentWidget()
    assert isinstance(group, QGroupBox)
    layout = group.layout()
    assert layout is not None
    asked = group.minimumSizeHint().width()
    panel.start_check.hide()
    layout.invalidate()
    assert group.minimumSizeHint().width() == asked


# --------------------------------------------------------------------------- #
# The two windows
# --------------------------------------------------------------------------- #
@pytest.fixture(params=["legacy", "modern"])
def window(
    request: pytest.FixtureRequest, qapp: QApplication, sample_project: Project, tmp_path: Path
) -> MainWindow:
    """The legacy window, then the modern one (which inherits the panel), shown on the sample."""
    document = ProjectDocument(sample_project)
    if request.param == "legacy":
        win: MainWindow = MainWindow(document, restore_state=False)
    else:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        win = ModernWindow(document, restore_state=False, settings=store)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    qapp.processEvents()
    return win


class TestWindows:
    def test_a_title_shown_in_the_window_has_the_box_and_ticking_it_starts_the_disc(
        self, window: MainWindow
    ) -> None:
        project = window.document.project
        film, bonus = project.titles
        window.show_title(film.id)
        box = window._title_panel.start_check
        assert box.isVisibleTo(window) and not box.isChecked()
        box.click()
        assert project.first_play == title_start(film.id)
        assert window.document.undo_stack.undoText() == "Lancement du disque"
        window.show_title(bonus.id)
        assert not window._title_panel.start_check.isChecked()

    def test_the_box_follows_undo_and_redo_made_from_the_window(self, window: MainWindow) -> None:
        film = window.document.project.titles[0]
        window.show_title(film.id)
        box = window._title_panel.start_check
        box.click()
        window.document.undo_stack.undo()
        assert not box.isChecked()
        window.document.undo_stack.redo()
        assert box.isChecked()


# --------------------------------------------------------------------------- #
# The right-click menu of a title
# --------------------------------------------------------------------------- #
def right_click(window: MainWindow, kind: str, identifier: str) -> QMenu:
    """The menu of a right click on the title or the menu ``identifier`` (``kind`` "title" or
    "menu"), in the list where the window shows it: the tree of the legacy window, the pane of
    the modern one.
    """
    if isinstance(window, ModernWindow):
        pane = window._navigation
        view = pane.video_list if kind == "title" else pane.menu_list
        row = view.visualItemRect(view.item(view.row_of(identifier)))
        return pane.context_menu(view, row.center())
    menu = QMenu(window)
    fill_context_menu(menu, window._tree, window.document, kind, identifier)
    return menu


def start_entry(menu: QMenu) -> QAction:
    """The entry of the menu that makes the title start the disc."""
    entries = [a for a in menu.actions() if a.text() == "Lire au démarrage du disque"]
    assert len(entries) == 1 and entries[0].isCheckable()
    return entries[0]


class TestTheMenuOfATitle:
    def test_it_starts_the_disc_with_the_title_and_gives_the_start_back(
        self, window: MainWindow
    ) -> None:
        doc = window.document
        film = doc.project.titles[0]
        entry = start_entry(right_click(window, "title", film.id))
        assert not entry.isChecked()
        entry.trigger()
        assert doc.project.first_play == title_start(film.id)
        assert doc.undo_stack.undoText() == "Lancement du disque"
        again = start_entry(right_click(window, "title", film.id))  # at the next right click
        assert again.isChecked()
        again.trigger()
        assert doc.project.first_play == main_menu_start()
        assert doc.undo_stack.count() == 2

    def test_its_entry_is_ticked_for_the_title_that_starts_the_disc_only(
        self, window: MainWindow
    ) -> None:
        project = window.document.project
        film = project.titles[0]
        ticked = {}
        for start in ("usual", "the film", "a chapter of the film", "the other title", "a menu"):
            project.first_play = start_named(project, start)
            ticked[start] = start_entry(right_click(window, "title", film.id)).isChecked()
        assert ticked == {
            "usual": False,
            "the film": True,
            "a chapter of the film": True,
            "the other title": False,
            "a menu": False,
        }

    def test_the_menu_of_a_menu_does_not_have_it(self, window: MainWindow) -> None:
        main = window.document.project.menus[0]
        entries = [action.text() for action in right_click(window, "menu", main.id).actions()]
        assert entries and "Lire au démarrage du disque" not in entries


# --------------------------------------------------------------------------- #
# The rows of the titles and of the menus
# --------------------------------------------------------------------------- #
def row(window: MainWindow, kind: str, identifier: str) -> tuple[str, str]:
    """What the row of the title or of the menu ``identifier`` says, and its tooltip, in the
    list where the window shows it (a title of the pane has a second line).
    """
    if isinstance(window, ModernWindow):
        pane = window._navigation
        view = pane.video_list if kind == "title" else pane.menu_list
        item = view.item(view.row_of(identifier))
        second = item.data(navigation._DETAIL) if kind == "title" else ""
        return f"{item.text()} {second}", item.toolTip()
    root = window._tree.topLevelItem(0 if kind == "title" else 1)
    assert root is not None
    for position in range(root.childCount()):
        child = root.child(position)
        if child.data(0, Qt.ItemDataRole.UserRole) == (kind, identifier):
            return child.text(0), child.toolTip(0)
    raise AssertionError(f"{kind} {identifier} is not in the tree")


def marked(window: MainWindow, kind: str, identifier: str) -> bool:
    """The row says that the disc starts with it, and so does its tooltip (or neither does)."""
    text, tooltip = row(window, kind, identifier)
    assert ("démarre le disque" in text) == ("démarre le disque" in tooltip)
    return "démarre le disque" in text


class TestTheRows:
    def test_the_title_that_starts_the_disc_says_so(self, window: MainWindow) -> None:
        doc = window.document
        film, bonus = doc.project.titles
        assert not marked(window, "title", film.id) and not marked(window, "title", bonus.id)
        ops.set_disc_start(doc, film.id, True)
        assert marked(window, "title", film.id) and not marked(window, "title", bonus.id)
        ops.set_disc_start(doc, bonus.id, True)
        assert not marked(window, "title", film.id) and marked(window, "title", bonus.id)
        doc.undo_stack.undo()
        assert marked(window, "title", film.id) and not marked(window, "title", bonus.id)
        doc.undo_stack.undo()
        assert not marked(window, "title", film.id) and not marked(window, "title", bonus.id)

    def test_a_start_from_a_chapter_is_the_title_of_that_chapter(self, window: MainWindow) -> None:
        project = window.document.project
        film, bonus = project.titles
        window.document.apply_project_field(
            "first_play", start_named(project, "a chapter of the film")
        )
        assert marked(window, "title", film.id) and not marked(window, "title", bonus.id)

    def test_the_menu_that_starts_the_disc_says_so_unless_it_is_the_main_one(
        self, window: MainWindow
    ) -> None:
        project = window.document.project
        main, other = project.menus
        assert not marked(window, "menu", main.id) and not marked(window, "menu", other.id)
        window.document.apply_project_field("first_play", start_named(project, "a menu"))
        assert marked(window, "menu", other.id) and not marked(window, "menu", main.id)
        # The main menu named by its identifier is the usual start: nothing to say of it.
        named = Action(kind=ActionKind.JUMP_MENU, menu_id=main.id)
        window.document.apply_project_field("first_play", named)
        assert not marked(window, "menu", main.id) and not marked(window, "menu", other.id)
        window.document.apply_project_field("first_play", start_named(project, "the film"))
        assert not marked(window, "menu", main.id) and not marked(window, "menu", other.id)
