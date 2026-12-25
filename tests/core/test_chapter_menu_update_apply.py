"""What ``apply_update`` does to a project, from plans made by hand, and the plan itself (issue 16,
since 2.2.0). The plans that ``plan_update`` makes are tried in ``test_chapter_menu_update.py``.
"""

from __future__ import annotations

import copy
import dataclasses

import pytest

from bdstyler.core.chapter_menu_update import (
    ChapterMenuUpdate,
    FieldChange,
    PageEdit,
    apply_update,
    plan_update,
)
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    Navigation,
    Project,
    Rect,
    Title,
    pages_of,
)

from .chapter_menus_support import chapter_buttons, film, narrow, pages_for, project_of


def made(chapters: int = 7) -> tuple[Project, Title]:
    title = film(chapters)
    project = project_of(title)
    pages_for(project, title, measure=narrow)
    return project, title


class TestAPlanMadeByHand:
    def test_a_button_that_goes_leaves_no_arrow_and_no_default_button(self) -> None:
        project, title = made()
        first = pages_of(project, title.id)[0]
        a, b, c = chapter_buttons(first)[:3]
        a.navigation = Navigation(right=b.id, down=c.id)
        c.navigation = Navigation(left=b.id, up=a.id)
        first.default_button_id = b.id
        apply_update(
            project, ChapterMenuUpdate(title.id, edits=(PageEdit(first.id, remove=(b.id,)),))
        )
        assert first.get_button(b.id) is None
        assert a.navigation == Navigation(down=c.id) and c.navigation == Navigation(up=a.id)
        assert first.default_button_id is None

    def test_a_default_button_that_stays_is_left_alone(self) -> None:
        project, title = made()
        first = pages_of(project, title.id)[0]
        a, b = chapter_buttons(first)[:2]
        first.default_button_id = a.id
        apply_update(
            project, ChapterMenuUpdate(title.id, edits=(PageEdit(first.id, remove=(b.id,)),))
        )
        assert first.default_button_id == a.id

    def test_the_default_button_is_set_when_the_edit_says_so(self) -> None:
        project, title = made()
        first = pages_of(project, title.id)[0]
        c = chapter_buttons(first)[2]
        edit = PageEdit(first.id, set_default=True, default_button_id=c.id)
        apply_update(project, ChapterMenuUpdate(title.id, edits=(edit,)))
        assert first.default_button_id == c.id
        apply_update(
            project,
            ChapterMenuUpdate(title.id, edits=(PageEdit(first.id, set_default=True),)),
        )
        assert first.default_button_id is None

    def test_buttons_are_put_in_at_their_place_in_increasing_order(self) -> None:
        project, title = made()
        first = pages_of(project, title.id)[0]
        before = [e.id for e in first.elements]
        one = Button(label="un", rect=Rect(0, 0, 10, 10))
        two = Button(label="deux", rect=Rect(0, 0, 10, 10))
        edit = PageEdit(first.id, add=((1, one), (4, two)))
        apply_update(project, ChapterMenuUpdate(title.id, edits=(edit,)))
        found = [e.id for e in first.elements]
        assert found[1] == one.id and found[4] == two.id
        assert [i for i in found if i not in (one.id, two.id)] == before

    def test_what_is_put_in_is_a_copy_of_the_plan(self) -> None:
        project, title = made()
        first = pages_of(project, title.id)[0]
        button = Button(label="un", rect=Rect(0, 0, 10, 10))
        action = Action(kind=ActionKind.JUMP_MENU, menu_id=first.id)
        a = chapter_buttons(first)[0]
        plan = ChapterMenuUpdate(
            title.id,
            edits=(
                PageEdit(
                    first.id,
                    add=((0, button),),
                    changes=(FieldChange(a.id, "actions", [action]),),
                ),
            ),
        )
        other = copy.deepcopy(project)
        apply_update(project, plan)
        apply_update(other, plan)
        placed = first.get_button(button.id)
        assert placed is not None and placed is not button
        placed.label = "changé"
        a.actions[0].menu_id = "ailleurs"
        assert button.label == "un" and action.menu_id == first.id
        twin = pages_of(other, title.id)[0]
        assert twin.get_button(button.id) is not None and twin.get_button(button.id).label == "un"  # type: ignore[union-attr]
        assert twin.get_button(a.id).actions[0].menu_id == first.id  # type: ignore[union-attr]

    def test_the_fields_of_a_button_are_set_one_by_one(self) -> None:
        project, title = made()
        first = pages_of(project, title.id)[0]
        a = chapter_buttons(first)[0]
        edit = PageEdit(
            first.id,
            changes=(
                FieldChange(a.id, "label", "Autre"),
                FieldChange(a.id, "rect", Rect(1, 2, 3, 4)),
                FieldChange(a.id, "thumbnail_time_ms", 42),
            ),
        )
        apply_update(project, ChapterMenuUpdate(title.id, edits=(edit,)))
        assert (a.label, a.rect, a.thumbnail_time_ms) == ("Autre", Rect(1, 2, 3, 4), 42)

    def test_a_menu_or_an_element_that_is_not_there_is_refused(self) -> None:
        project, title = made()
        first = pages_of(project, title.id)[0]
        with pytest.raises(KeyError):
            apply_update(
                project, ChapterMenuUpdate(title.id, edits=(PageEdit("absent", remove=("x",)),))
            )
        edit = PageEdit(first.id, changes=(FieldChange("absent", "label", "x"),))
        with pytest.raises(KeyError):
            apply_update(project, ChapterMenuUpdate(title.id, edits=(edit,)))

    def test_an_empty_plan_changes_nothing(self) -> None:
        project, title = made()
        before = copy.deepcopy(project)
        plan = ChapterMenuUpdate(title.id)
        assert plan.is_empty
        apply_update(project, plan)
        assert project == before


class TestThePlan:
    def test_a_plan_is_not_empty_when_it_does_anything(self) -> None:
        project, title = made(12)
        assert plan_update(project, title.id, measure=narrow).is_empty
        title.chapters.append(Chapter(time_ms=999_000))
        assert not plan_update(project, title.id, measure=narrow).is_empty
        assert not ChapterMenuUpdate("t", remove_pages=("m",)).is_empty
        assert not ChapterMenuUpdate("t", edits=(PageEdit("m"),)).is_empty

    def test_a_plan_cannot_be_changed(self) -> None:
        plan = ChapterMenuUpdate("t")
        with pytest.raises(dataclasses.FrozenInstanceError):
            plan.title_id = "u"  # type: ignore[misc]
        with pytest.raises(dataclasses.FrozenInstanceError):
            PageEdit("m").remove = ("x",)  # type: ignore[misc]

    def test_the_plan_names_the_title_it_was_made_for(self) -> None:
        project, title = made(12)
        title.chapters.append(Chapter(time_ms=999_000))
        assert plan_update(project, title.id, measure=narrow).title_id == title.id

    def test_the_page_that_goes_was_the_top_menu_the_main_menu_takes_over(self) -> None:
        project, title = made(13)
        third = pages_of(project, title.id)[2]
        project.top_menu_id = third.id
        title.chapters.pop()
        apply_update(project, plan_update(project, title.id, measure=narrow))
        assert third not in project.menus and project.top_menu_id == project.menus[0].id

    def test_a_top_menu_that_stays_is_left_as_it_is(self) -> None:
        project, title = made(13)
        second = pages_of(project, title.id)[1]
        project.top_menu_id = second.id
        title.chapters.pop()
        apply_update(project, plan_update(project, title.id, measure=narrow))
        assert project.top_menu_id == second.id
