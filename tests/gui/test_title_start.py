"""The start of the disc in the "Title" panel: the box that says whether the title starts the disc,
what ticking it does, its place and its width among the rows of the group of the playback, and the
window that holds the panel, with the right-click menu of a title, the rows that tell which title
or menu starts the disc, the command of the search and the row of the Information page.

What the start is made of: ``tests/core/test_disc_start.py``; what the disc does with it:
``tests/integration/test_first_play.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import QApplication, QFormLayout, QGroupBox, QLabel, QMenu

from bdstyler import i18n
from bdstyler.core.disc_start import main_menu_start, title_start
from bdstyler.core.settings import SettingsStore
from bdstyler.gui import operations as ops
from bdstyler.gui.design.tokens import current
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell.file_view import INFO
from bdstyler.gui.shell.sidebar import _DETAIL, _STARTS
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
# The window
# --------------------------------------------------------------------------- #
@pytest.fixture
def window(qapp: QApplication, sample_project: Project, tmp_path: Path) -> MainWindow:
    """The window, shown on the sample."""
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    win = MainWindow(ProjectDocument(sample_project), restore_state=False, settings=store)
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
    "menu"), in the list of the panel on the left that shows it.
    """
    pane = window._navigation
    view = pane.video_list if kind == "title" else pane.menu_list
    row = view.visualItemRect(view.item(view.row_of(identifier)))
    return pane.context_menu(view, row.center())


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
    list of the panel on the left that shows it: a title has a second part, after its name; a
    menu is a card, whose mark is a picture and whose words are the name read to a person who
    does not see it.
    """
    pane = window._navigation
    view = pane.video_list if kind == "title" else pane.menu_list
    item = view.item(view.row_of(identifier))
    if kind == "title":
        return f"{item.text()} {item.data(_DETAIL)}", item.toolTip()
    return str(item.data(Qt.ItemDataRole.AccessibleTextRole)), item.toolTip()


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

    def test_the_title_that_starts_the_disc_carries_the_mark_of_play_whatever_its_name(
        self, window: MainWindow
    ) -> None:
        """A long name leaves no room for the words after it: the mark is at the end of the row,
        which a person who does not see it is told, with the state of the title."""
        doc = window.document
        film, bonus = doc.project.titles
        film.name = "Épisode 01 - Le grand départ (version intégrale non coupée)"
        ops.set_disc_start(doc, film.id, True)
        titles = window._navigation.video_list
        window._navigation.resize(256, 600)
        QApplication.processEvents()
        accent = QColor(current().accent_strong)

        def marked_pixels(identifier: str) -> int:
            item = titles.item(titles.row_of(identifier))
            image = titles.viewport().grab(titles.visualItemRect(item)).toImage()
            right = image.width() - 40
            return sum(
                image.pixelColor(x, y) == accent
                for x in range(right, image.width())
                for y in range(image.height())
            )

        assert marked_pixels(film.id) > 40  # a disc of 17 px, with the sign of play on it
        assert marked_pixels(bonus.id) == 0
        item = titles.item(titles.row_of(film.id))
        assert (
            item.data(_STARTS) is True
            and titles.item(titles.row_of(bonus.id)).data(_STARTS) is False
        )
        assert "démarre le disque" in str(item.data(Qt.ItemDataRole.AccessibleTextRole))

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
        cards = window._navigation.menu_list  # and its card carries the mark of "play"
        assert cards.item(cards.row_of(other.id)).data(_STARTS) is True
        assert cards.item(cards.row_of(main.id)).data(_STARTS) is False
        # The main menu named by its identifier is the usual start: nothing to say of it.
        named = Action(kind=ActionKind.JUMP_MENU, menu_id=main.id)
        window.document.apply_project_field("first_play", named)
        assert not marked(window, "menu", main.id) and not marked(window, "menu", other.id)
        window.document.apply_project_field("first_play", start_named(project, "the film"))
        assert not marked(window, "menu", main.id) and not marked(window, "menu", other.id)


# --------------------------------------------------------------------------- #
# The command of the window, and the Information page
# --------------------------------------------------------------------------- #
class TestTheCommand:
    """The title that the disc starts with: its command (the macOS menu bar and the search of
    commands) and its row on the Information page; the box of the panel, the right-click menu and
    the rows are above.
    """

    def test_the_command_starts_the_disc_with_the_title_shown(self, window: MainWindow) -> None:
        doc = window.document
        film, bonus = doc.project.titles
        toggle = window.act_title_start
        assert toggle.isCheckable() and not toggle.isEnabled() and not toggle.isChecked()
        window.show_title(film.id)
        assert toggle.isEnabled() and not toggle.isChecked()
        steps = doc.undo_stack.count()
        toggle.trigger()
        assert doc.project.first_play == title_start(film.id) and toggle.isChecked()
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Lancement du disque"
        window.show_title(bonus.id)
        assert not toggle.isChecked()  # one title at a time
        window.show_title(film.id)
        assert toggle.isChecked()
        toggle.trigger()
        assert doc.project.first_play == main_menu_start() and not toggle.isChecked()

    def test_the_command_follows_undo_redo_and_the_other_ways_to_change_the_start(
        self, window: MainWindow
    ) -> None:
        film = window.document.project.titles[0]
        window.show_title(film.id)
        box = window._title_panel.start_check
        box.click()
        assert window.act_title_start.isChecked()
        window.act_undo.trigger()
        assert not window.act_title_start.isChecked() and not box.isChecked()
        window.act_redo.trigger()
        assert window.act_title_start.isChecked() and box.isChecked()
        window.set_disc_start(film.id, False)  # the right-click menu
        assert not window.act_title_start.isChecked() and not box.isChecked()

    def test_the_search_of_commands_offers_it_with_a_title_shown(self, window: MainWindow) -> None:
        search = window._header.search
        assert search.search("démarrage") == []  # without a title, the command is disabled
        window.show_title(window.document.project.titles[0].id)
        assert "Lire au démarrage du disque" in search.search("démarrage")

    def test_the_information_page_says_how_the_disc_starts(self, window: MainWindow) -> None:
        backstage = window._backstage
        film = window.document.project.titles[0]
        window.open_backstage(INFO)
        assert backstage.info_values["start"].text() == "Aller au menu principal « Menu principal »"
        assert "Au démarrage du disque" in [
            label.text() for label in backstage.findChildren(QLabel)
        ]
        assert list(backstage.info_values)[7] == "start"  # after the name of the volume
        window.close_backstage()
        window.set_disc_start(film.id, True)
        window.open_backstage(INFO)
        assert backstage.info_values["start"].text() == "Lire le titre « Film »"
