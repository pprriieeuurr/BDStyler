"""The chapter menu of a title as operations of the document: generating the pages and updating them
are one step of the history each, and a refusal pushes nothing (issue 16, since 2.2.0).

What the pages are, and what an update changes: ``tests/core/test_chapter_menus*.py`` and
``tests/core/test_chapter_menu_update*.py``; what the window does with the operations:
``tests/gui/test_chapter_menu_window.py``.
"""

from __future__ import annotations

import copy
from collections.abc import Callable

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.core.chapter_menu_update import (
    ChapterMenuUpdate,
    FieldChange,
    PageEdit,
    apply_update,
    plan_update,
)
from bdstyler.core.chapter_menus import ELLIPSIS, ChapterMenuError, ChapterMenuOptions
from bdstyler.gui.chapter_menu_ops import (
    ChapterMenuReport,
    generate_chapter_menu,
    qt_measure,
    update_chapter_menu,
)
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.operations import delete_menu, delete_title, remove_empty_slots
from bdstyler.models import (
    Action,
    ActionKind,
    Chapter,
    FontStyle,
    Project,
    Title,
    pages_of,
    to_jsonable,
    validate_project,
)

from ..core.chapter_menus_support import (
    anonymous,
    chapter_buttons,
    film,
    labels,
    narrow,
    project_of,
)

GENERATED = "Générer le menu de chapitres"
UPDATED = "Mettre à jour le menu de chapitres"


def document(chapters: int = 13, **kwargs: object) -> tuple[ProjectDocument, Title]:
    """A document on a project with a main menu and a film of ``chapters`` chapters."""
    title = film(chapters, duration_ms=1_000_000, **kwargs)  # type: ignore[arg-type]
    return ProjectDocument(project_of(title)), title


def state(doc: ProjectDocument) -> object:
    """The whole project, as the file would hold it."""
    return to_jsonable(doc.project)


def generated(chapters: int = 13) -> tuple[ProjectDocument, Title]:
    """A document whose film already has its pages, in the history of nothing."""
    doc, title = document(chapters)
    generate_chapter_menu(doc, title.id, ChapterMenuOptions(), narrow)
    doc.undo_stack.clear()
    return doc, title


def broken_links(project: Project) -> list[str]:
    """What the checks of the project say about buttons that lead nowhere."""
    return [
        issue.code
        for issue in validate_project(project)
        if issue.code in ("action.target_missing", "button.nav_target_missing")
        or issue.code.startswith("project.")
    ]


@pytest.fixture(autouse=True)
def _application(qapp: QApplication) -> None:
    """The undo stack of a document wants an application."""


# --------------------------------------------------------------------------- #
# Generating
# --------------------------------------------------------------------------- #
class TestGenerate:
    def test_it_adds_every_page_in_one_step_of_the_history(self) -> None:
        doc, title = document(13)
        before = len(doc.project.menus)
        ids = generate_chapter_menu(doc, title.id, ChapterMenuOptions(), narrow)
        assert len(ids) == 3  # 13 chapters in grids of 6
        assert [page.id for page in pages_of(doc.project, title.id)] == ids
        assert [menu.id for menu in doc.project.menus[before:]] == ids  # after the last menu
        assert doc.undo_stack.count() == 1
        assert doc.undo_stack.undoText() == GENERATED
        assert all(page.chapter_pages is not None for page in pages_of(doc.project, title.id))

    def test_a_single_page_is_one_step_too(self) -> None:
        doc, title = document(4)
        assert len(generate_chapter_menu(doc, title.id, ChapterMenuOptions(), narrow)) == 1
        assert doc.undo_stack.count() == 1

    def test_undo_gives_the_project_back_and_redo_the_pages(self) -> None:
        doc, title = document(13)
        before = state(doc)
        copy_before = copy.deepcopy(doc.project)
        generate_chapter_menu(doc, title.id, ChapterMenuOptions(), narrow)
        after = state(doc)
        assert after != before
        doc.undo_stack.undo()
        assert state(doc) == before
        assert doc.project.top_menu_id == copy_before.top_menu_id
        assert doc.project.first_play == copy_before.first_play
        assert [menu.id for menu in doc.project.menus] == [m.id for m in copy_before.menus]
        doc.undo_stack.redo()
        assert state(doc) == after
        assert doc.undo_stack.count() == 1

    def test_the_options_are_those_of_the_pages(self) -> None:
        doc, title = document(13)
        other = doc.project.menus[0].id
        options = ChapterMenuOptions(columns=2, rows=2, back_menu_id=other)
        ids = generate_chapter_menu(doc, title.id, options, narrow)
        assert len(ids) == 4  # 13 chapters in grids of 4
        for page in pages_of(doc.project, title.id):
            assert page.chapter_pages is not None
            assert (page.chapter_pages.columns, page.chapter_pages.rows) == (2, 2)
            back = next(b for b in page.buttons() if b.label == "Retour")
            assert back.actions[0].kind is ActionKind.JUMP_MENU
            assert back.actions[0].menu_id == other

    def test_the_pages_of_a_title_that_starts_late_begin_with_the_start(self) -> None:
        title = film(5, first_ms=4_000, duration_ms=100_000)
        doc = ProjectDocument(project_of(title))
        [first, *_] = generate_chapter_menu(doc, title.id, ChapterMenuOptions(), narrow)
        page = doc.project.get_menu(first)
        assert page is not None
        assert chapter_buttons(page)[0].label == "Depuis le début"

    def test_the_labels_are_cut_with_the_font_of_the_editor(self) -> None:
        names = ["Un chapitre dont le nom est vraiment beaucoup trop long pour son bouton", "Court"]
        title = film(2, names=names, duration_ms=100_000)
        doc = ProjectDocument(project_of(title))
        [first] = generate_chapter_menu(doc, title.id)  # the measure of Qt
        page = doc.project.get_menu(first)
        assert page is not None
        shown = labels(page)
        assert any(text.endswith(ELLIPSIS) for text in shown)
        assert "Court" in shown

    def test_the_measure_of_qt_grows_with_the_text(self) -> None:
        measure, font = qt_measure(), FontStyle(size=40)
        assert measure("Mm", font) > measure("M", font) > 0
        assert measure("", font) == 0


class TestGenerateRefused:
    """What cannot have a chapter menu says why, in the exception, and pushes nothing."""

    def refused(self, doc: ProjectDocument, title_id: str, **kwargs: object) -> str:
        before = state(doc)
        with pytest.raises(ChapterMenuError) as raised:
            generate_chapter_menu(doc, title_id, ChapterMenuOptions(**kwargs), narrow)  # type: ignore[arg-type]
        assert doc.undo_stack.count() == 0
        assert not doc.undo_stack.canUndo()
        assert state(doc) == before
        return str(raised.value)

    def test_a_slot(self) -> None:
        title = film(5, source=False)
        doc = ProjectDocument(project_of(title))
        assert "pas encore de vidéo" in self.refused(doc, title.id)

    def test_a_single_chapter(self) -> None:
        title = film(1, duration_ms=60_000)
        doc = ProjectDocument(project_of(title))
        assert "au moins deux chapitres" in self.refused(doc, title.id)

    def test_pages_that_exist(self) -> None:
        doc, title = generated(13)
        assert "a déjà un menu de chapitres" in self.refused(doc, title.id)

    def test_a_project_without_any_menu(self) -> None:
        title = film(5, duration_ms=100_000)
        project = project_of(title)
        project.menus.clear()
        project.top_menu_id = None
        doc = ProjectDocument(project)
        assert "aucun menu" in self.refused(doc, title.id)

    def test_a_single_main_menu_is_enough(self) -> None:
        title = film(5, duration_ms=100_000)
        doc = ProjectDocument(project_of(title))
        assert len(doc.project.menus) == 1
        generate_chapter_menu(doc, title.id, ChapterMenuOptions(), narrow)
        assert doc.undo_stack.count() == 1

    def test_a_title_that_is_not_there(self) -> None:
        doc, _title = document(5)
        assert "n'existe pas" in self.refused(doc, "no-such-title")

    def test_a_menu_to_go_back_to_that_is_not_there(self) -> None:
        doc, title = document(5)
        self.refused(doc, title.id, back_menu_id="no-such-menu")


# --------------------------------------------------------------------------- #
# Updating
# --------------------------------------------------------------------------- #
def add_chapters(title: Title, count: int) -> None:
    """``count`` chapters more at the end of the title."""
    last = max(chapter.time_ms for chapter in title.chapters)
    title.chapters.extend(Chapter(time_ms=last + 10_000 * n) for n in range(1, count + 1))


def delete_chapters(title: Title, count: int) -> None:
    """The last ``count`` chapters of the title, gone."""
    del title.chapters[len(title.chapters) - count :]


def rename_chapter(title: Title, number: int, name: str = "Le grand final") -> None:
    title.sorted_chapters()[number - 1].name = name


def move_first_chapter(title: Title, ms: int = 3_000) -> None:
    """The first chapter now starts after the beginning: the pages get a button for the start."""
    for chapter in title.chapters:
        chapter.time_ms += ms


Change = Callable[[Title], None]
CHANGES: dict[str, Change] = {
    "one chapter more, on the last page": lambda t: add_chapters(t, 1),
    "enough chapters for a new page": lambda t: add_chapters(t, 6),
    "many chapters more": lambda t: add_chapters(t, 14),
    "chapters deleted, pages left": lambda t: delete_chapters(t, 3),
    "chapters deleted, fewer pages": lambda t: delete_chapters(t, 8),
    "chapters deleted, down to two": lambda t: delete_chapters(t, 11),
    "a chapter renamed": lambda t: rename_chapter(t, 4),
    "the start of the title is a button": move_first_chapter,
}


class TestUpdate:
    def test_a_new_chapter_is_one_step_that_undo_and_redo_give_back(self) -> None:
        doc, title = generated(13)
        add_chapters(title, 1)
        before = state(doc)
        report = update_chapter_menu(doc, title.id, narrow)
        after = state(doc)
        assert report.changed and report.buttons >= 1 and report.pages_added == 0
        assert doc.undo_stack.count() == 1
        assert doc.undo_stack.undoText() == UPDATED
        assert after != before
        doc.undo_stack.undo()
        assert state(doc) == before
        doc.undo_stack.redo()
        assert state(doc) == after

    def test_a_new_page_comes_and_goes_with_undo(self) -> None:
        doc, title = generated(13)
        add_chapters(title, 6)
        before = state(doc)
        report = update_chapter_menu(doc, title.id, narrow)
        assert report.pages_added == 1 and len(pages_of(doc.project, title.id)) == 4
        assert doc.undo_stack.count() == 1
        doc.undo_stack.undo()
        assert state(doc) == before
        assert len(pages_of(doc.project, title.id)) == 3
        doc.undo_stack.redo()
        assert len(pages_of(doc.project, title.id)) == 4

    def test_chapters_deleted_take_pages_away_and_leave_no_dangling_link(self) -> None:
        doc, title = generated(13)
        delete_chapters(title, 8)  # 5 chapters: one page
        before = state(doc)
        report = update_chapter_menu(doc, title.id, narrow)
        assert report.pages_removed == 2 and len(pages_of(doc.project, title.id)) == 1
        assert doc.undo_stack.count() == 1
        assert broken_links(doc.project) == []
        [page] = pages_of(doc.project, title.id)
        assert not any(  # no arrow to the page after, the last one has none
            b.actions and b.actions[0].kind is ActionKind.JUMP_MENU and b.label == "Suivant"
            for b in page.buttons()
        )
        doc.undo_stack.undo()
        assert state(doc) == before
        doc.undo_stack.redo()
        assert broken_links(doc.project) == []

    @pytest.mark.parametrize("which", [0, 1, 2], ids=["first", "middle", "last"])
    def test_a_page_deleted_with_the_command_of_the_menus_is_made_again(self, which: int) -> None:
        doc, title = generated(13)
        delete_menu(doc, pages_of(doc.project, title.id)[which].id)
        assert broken_links(doc.project) != []
        doc.undo_stack.clear()
        before = state(doc)
        report = update_chapter_menu(doc, title.id, narrow)
        assert report.pages_added == 1 and len(pages_of(doc.project, title.id)) == 3
        assert doc.undo_stack.count() == 1
        assert broken_links(doc.project) == []
        assert [issue.code for issue in validate_project(doc.project)] == []
        names = [page.name for page in pages_of(doc.project, title.id)]
        assert len(set(names)) == 3
        assert update_chapter_menu(doc, title.id, narrow) == ChapterMenuReport()  # nothing more
        doc.undo_stack.undo()
        assert state(doc) == before

    def test_a_chapter_renamed_changes_its_label_only(self) -> None:
        doc, title = generated(13)
        rename_chapter(title, 4, "Le grand final")
        report = update_chapter_menu(doc, title.id, narrow)
        assert report == ChapterMenuReport(pages_added=0, pages_removed=0, buttons=1)
        shown = [text for page in pages_of(doc.project, title.id) for text in labels(page)]
        assert any("Le grand final" in text for text in shown)
        assert doc.undo_stack.count() == 1

    def test_what_is_up_to_date_pushes_nothing(self) -> None:
        doc, title = generated(13)
        before = state(doc)
        report = update_chapter_menu(doc, title.id, narrow)
        assert report == ChapterMenuReport()
        assert not report.changed
        assert doc.undo_stack.count() == 0
        assert state(doc) == before

    def test_a_change_to_what_is_already_there_is_not_a_step_of_its_own(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The plan says what to set; a field that holds the value already pushes no command, so
        the history has no step that undo would seem to do nothing with.
        """
        doc, title = generated(13)
        first, second = chapter_buttons(pages_of(doc.project, title.id)[0])[:2]
        page_id = pages_of(doc.project, title.id)[0].id
        plan = ChapterMenuUpdate(
            title.id,
            edits=(
                PageEdit(
                    page_id,
                    changes=(
                        FieldChange(first.id, "label", first.label),  # what it says already
                        FieldChange(second.id, "label", "Autre"),
                    ),
                ),
            ),
        )
        monkeypatch.setattr("bdstyler.gui.chapter_menu_ops.plan_update", lambda *_a, **_k: plan)
        update_chapter_menu(doc, title.id, narrow)
        assert doc.undo_stack.count() == 1
        step = doc.undo_stack.command(0)
        assert step is not None and step.childCount() == 1  # the second label only
        assert second.label == "Autre" and first.label != "Autre"

    def test_updating_twice_changes_nothing_the_second_time(self) -> None:
        doc, title = generated(13)
        add_chapters(title, 3)
        assert update_chapter_menu(doc, title.id, narrow).changed
        assert not update_chapter_menu(doc, title.id, narrow).changed
        assert doc.undo_stack.count() == 1

    def test_the_disc_that_starts_on_a_removed_page_starts_on_the_main_menu(self) -> None:
        doc, title = generated(13)
        last = pages_of(doc.project, title.id)[-1]
        project = doc.project
        project.first_play = copy.deepcopy(project.first_play)
        project.first_play.kind = ActionKind.JUMP_MENU
        project.first_play.menu_id = last.id
        delete_chapters(title, 8)
        update_chapter_menu(doc, title.id, narrow)
        assert project.get_menu(last.id) is None
        assert project.first_play.kind is ActionKind.JUMP_MENU
        assert project.first_play.menu_id is None  # the main menu
        assert broken_links(project) == []
        doc.undo_stack.undo()
        assert project.first_play.menu_id == last.id

    def test_the_menu_that_starts_the_disc_stays_when_it_is_not_a_page(self) -> None:
        doc, title = generated(13)
        top = doc.project.top_menu_id
        delete_chapters(title, 8)
        update_chapter_menu(doc, title.id, narrow)
        assert doc.project.top_menu_id == top

    @pytest.mark.parametrize("change", list(CHANGES))
    def test_the_history_gives_back_what_it_took(self, change: str) -> None:
        doc, title = generated(13)
        CHANGES[change](title)
        before = state(doc)
        report = update_chapter_menu(doc, title.id, narrow)
        assert report.changed
        after = state(doc)
        assert doc.undo_stack.count() == 1
        doc.undo_stack.undo()
        assert state(doc) == before
        doc.undo_stack.redo()
        assert state(doc) == after
        assert broken_links(doc.project) == []

    @pytest.mark.parametrize("change", list(CHANGES))
    def test_it_does_what_the_update_without_a_window_does(self, change: str) -> None:
        doc, title = generated(13)
        CHANGES[change](title)
        expected = copy.deepcopy(doc.project)
        apply_update(expected, plan_update(expected, title.id, measure=narrow))
        update_chapter_menu(doc, title.id, narrow)
        assert anonymous(state(doc)) == anonymous(to_jsonable(expected))


class TestUpdateRefused:
    def refused(self, doc: ProjectDocument, title_id: str) -> str:
        before = state(doc)
        with pytest.raises(ChapterMenuError) as raised:
            update_chapter_menu(doc, title_id, narrow)
        assert doc.undo_stack.count() == 0
        assert state(doc) == before
        return str(raised.value)

    def test_a_title_without_pages(self) -> None:
        doc, title = document(13)
        assert "n'a pas de menu de chapitres à mettre à jour" in self.refused(doc, title.id)

    def test_a_title_that_is_not_there(self) -> None:
        doc, _title = document(13)
        assert "n'existe pas" in self.refused(doc, "no-such-title")

    def test_a_title_left_with_one_chapter(self) -> None:
        doc, title = generated(13)
        delete_chapters(title, 12)
        assert "au moins deux chapitres" in self.refused(doc, title.id)

    def test_a_title_whose_video_was_taken_away(self) -> None:
        doc, title = generated(13)
        title.source_path = None
        assert "pas encore de vidéo" in self.refused(doc, title.id)


# --------------------------------------------------------------------------- #
# Pages that are the disc's menu
# --------------------------------------------------------------------------- #
ALONE = ChapterMenuOptions(standalone=True)


def films(*chapters: int) -> tuple[ProjectDocument, list[Title]]:
    """A document on a new project (its main menu is empty) of films "A", "B"…"""
    project = Project.new("Disque")
    titles = [
        film(count, name=chr(ord("A") + number), duration_ms=1_000_000)
        for number, count in enumerate(chapters)
    ]
    for title in titles:
        project.add_title(title)
    return ProjectDocument(project), titles


def series(*chapters: int) -> tuple[ProjectDocument, list[Title]]:
    """Films whose pages make the disc's menu, in the history of nothing."""
    doc, titles = films(*chapters)
    for title in titles:
        generate_chapter_menu(doc, title.id, ALONE, narrow)
    doc.undo_stack.clear()
    return doc, titles


def leads(doc: ProjectDocument, title: Title) -> list[list[str]]:
    """For each page of the title, the names of the pages that its links go to."""
    project = doc.project
    found = []
    for page in pages_of(project, title.id):
        targets = [
            project.get_menu(b.actions[0].menu_id)
            for b in page.buttons()
            if b.actions[0].kind is ActionKind.JUMP_MENU
        ]
        found.append([target.name for target in targets if target is not None])
    return found


class TestTheDiscsMenu:
    def test_generating_is_one_step_that_sets_the_main_menu_and_drops_the_empty_one(self) -> None:
        doc, [a] = films(9)
        before = state(doc)
        empty = doc.project.menus[0].id
        [first, second] = generate_chapter_menu(doc, a.id, ALONE, narrow)
        assert doc.undo_stack.count() == 1 and doc.undo_stack.undoText() == GENERATED
        assert doc.project.top_menu_id == first
        assert [menu.id for menu in doc.project.menus] == [first, second]
        after = state(doc)
        doc.undo_stack.undo()
        assert state(doc) == before and doc.project.top_menu_id == empty
        doc.undo_stack.redo()
        assert state(doc) == after

    def test_the_end_of_the_empty_main_menu_passes_to_the_first_page_in_the_same_step(
        self,
    ) -> None:
        doc, [a] = films(4)
        empty = doc.project.menus[0]
        empty.end_action, empty.clip_duration_ms = Action(kind=ActionKind.NONE), 45_000
        before = state(doc)
        [page] = generate_chapter_menu(doc, a.id, ALONE, narrow)
        assert doc.undo_stack.count() == 1
        main = doc.project.main_menu()
        assert main is not None and main.id == page and doc.project.get_menu(empty.id) is None
        assert (main.end_action, main.clip_duration_ms) == (Action(kind=ActionKind.NONE), 45_000)
        after = state(doc)
        doc.undo_stack.undo()
        assert state(doc) == before
        doc.undo_stack.redo()
        assert state(doc) == after

    @pytest.mark.parametrize("slot", [False, True])
    @pytest.mark.parametrize("length", [None, 45_000])
    def test_the_end_of_a_main_menu_that_goes_passes_on_in_the_same_step(
        self, slot: bool, length: int | None
    ) -> None:
        doc, [a, b] = series(9, 9)
        gone = pages_of(doc.project, a.id)
        new_main = pages_of(doc.project, b.id)[0]
        gone[0].end_action, gone[0].clip_duration_ms = Action(kind=ActionKind.NONE), length
        new_main.clip_duration_ms = 5_000  # left from an end that it no longer has
        # the new main page showed a page that goes: its end is changed, then replaced
        new_main.end_action = Action(kind=ActionKind.JUMP_MENU, menu_id=gone[1].id)
        if slot:
            a.source_path = None
        before = state(doc)
        if slot:
            remove_empty_slots(doc)
        else:
            delete_title(doc, a.id)
        assert doc.undo_stack.count() == 1
        main = doc.project.main_menu()
        assert main is not None and main.id == new_main.id
        assert (main.end_action, main.clip_duration_ms) == (Action(kind=ActionKind.NONE), length)
        after = state(doc)
        doc.undo_stack.undo()
        assert state(doc) == before
        doc.undo_stack.redo()
        assert state(doc) == after

    def test_a_project_without_a_menu_gets_its_main_menu(self) -> None:
        doc, [a] = films(4)
        doc.project.menus.clear()
        doc.project.top_menu_id = None
        [page] = generate_chapter_menu(doc, a.id, ALONE, narrow)
        assert doc.project.top_menu_id == page
        assert broken_links(doc.project) == []
        doc.undo_stack.undo()
        assert doc.project.menus == [] and doc.project.top_menu_id is None

    def test_a_second_title_joins_the_series_in_the_same_step(self) -> None:
        doc, [a, b] = films(9, 3)
        generate_chapter_menu(doc, b.id, ALONE, narrow)
        before = state(doc)
        generate_chapter_menu(doc, a.id, ALONE, narrow)
        assert doc.undo_stack.count() == 2
        assert leads(doc, a) == [["Page 2 — A"], ["Page 1 — A", "Page 1 — B"]]
        assert leads(doc, b) == [["Page 2 — A"]]
        assert doc.project.main_menu() is pages_of(doc.project, a.id)[0]
        after = state(doc)
        doc.undo_stack.undo()
        assert state(doc) == before
        doc.undo_stack.redo()
        assert state(doc) == after
        assert broken_links(doc.project) == []

    def test_deleting_a_title_joins_its_neighbors_and_moves_the_main_menu(self) -> None:
        doc, [a, b, c] = series(9, 3, 3)
        gone = [page.id for page in pages_of(doc.project, a.id)]
        doc.project.first_play = Action(kind=ActionKind.JUMP_MENU, menu_id=gone[1])
        before = state(doc)
        delete_title(doc, a.id)
        assert doc.undo_stack.count() == 1
        assert all(doc.project.get_menu(menu_id) is None for menu_id in gone)
        assert doc.project.main_menu() is pages_of(doc.project, b.id)[0]
        assert doc.project.first_play == Action(kind=ActionKind.JUMP_MENU)
        assert leads(doc, b) == [["Page 1 — C"]] and leads(doc, c) == [["Page 1 — B"]]
        assert broken_links(doc.project) == []
        doc.undo_stack.undo()
        assert state(doc) == before
        doc.undo_stack.redo()
        assert doc.project.get_title(a.id) is None and broken_links(doc.project) == []

    def test_deleting_the_title_that_starts_the_disc_with_no_menu_left(self) -> None:
        doc, [a, b] = films(3, 3)
        generate_chapter_menu(doc, a.id, ALONE, narrow)
        doc.project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=a.id)
        before = state(doc)
        delete_title(doc, a.id)
        assert doc.project.menus == [] and doc.project.top_menu_id is None
        assert doc.project.first_play == Action(kind=ActionKind.JUMP_TITLE, title_id=b.id)
        doc.undo_stack.undo()
        assert state(doc) == before

    def test_deleting_a_title_leaves_pages_with_retour_as_before(self) -> None:
        doc, title = generated(13)
        pages = [page.id for page in pages_of(doc.project, title.id)]
        delete_title(doc, title.id)
        assert doc.undo_stack.count() == 1
        assert [m.id for m in doc.project.menus if m.chapter_pages is not None] == pages

    def test_removing_the_empty_slots_joins_the_series(self) -> None:
        doc, [a, b, c] = series(9, 9, 3)
        b.source_path = None  # as in a template saved from the project
        before = state(doc)
        removal = remove_empty_slots(doc)
        assert removal.titles == [b.id] and len(removal.menus) == 2
        assert doc.undo_stack.count() == 1
        assert leads(doc, a) == [["Page 2 — A"], ["Page 1 — A", "Page 1 — C"]]
        assert leads(doc, c) == [["Page 2 — A"]]
        assert broken_links(doc.project) == []
        doc.undo_stack.undo()
        assert state(doc) == before
