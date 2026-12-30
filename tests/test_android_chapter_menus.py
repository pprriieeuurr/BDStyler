"""The chapter menu of a title on the Android application (issue 16, since 2.2.0): the editor
generates the pages and brings them up to date as one step of its history each, with the logic of
the computer and the font of the phone, and tells the Titles screen what it can do.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler import i18n
from bdstyler.core.chapter_menus import (
    ELLIPSIS,
    ChapterMenuOptions,
    estimated_width,
    refusal,
    room,
)
from bdstyler.core.chapter_series import apply_generation, link_role, plan_generation
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    ChapterPages,
    FontStyle,
    Project,
    Rect,
    Role,
    TextElement,
    button_role,
    pages_of,
    validate_project,
)

from .core.chapter_menus_support import (
    chapter_buttons,
    film,
    liberation,
    narrow,
    project_of,
    regenerated,
    shape,
    snapshot,
)

ANDROID_PYTHON = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main" / "python"
LONG = "An extraordinarily long name for a chapter that no button can ever hold in one line"


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import editor

    yield editor


@pytest.fixture
def glue(editor: ModuleType) -> ModuleType:
    from bdstyler_android import chapter_menus

    return chapter_menus


def generate(session: Any, title_id: str) -> list[str]:
    result = session.apply("generate_chapter_menu", {"title_id": title_id})
    assert isinstance(result, dict)
    return list(result["menu_ids"])


def made(editor: ModuleType, chapters: int = 7, **options: Any) -> tuple[Any, str]:
    """An editor on a project with a title of ``chapters`` chapters whose pages are made."""
    title = film(chapters, **options)
    session = editor.Editor(project_of(title))
    generate(session, title.id)
    return session, title.id


def chapter_state(session: Any, title_id: str) -> dict[str, Any]:
    [title] = [each for each in session.state()["titles"] if each["id"] == title_id]
    return {key: title[key] for key in ("chapter_menu_pages", "chapter_menu_reason")}


# --------------------------------------------------------------------------- #
# Generating
# --------------------------------------------------------------------------- #
def test_the_pages_are_added_after_the_last_menu(editor: ModuleType) -> None:
    title = film(7)
    session = editor.Editor(project_of(title, extra_menus=1))
    menus = [menu.id for menu in session.project.menus]

    ids = generate(session, title.id)

    project = session.project
    assert len(ids) == 2  # 7 chapters, 6 a page
    assert [menu.id for menu in project.menus] == [*menus, *ids]
    assert project.top_menu_id == menus[0]
    for page in project.menus[2:]:
        assert page.chapter_pages == ChapterPages(title_id=title.id, columns=3, rows=2)
    assert [page.id for page in pages_of(project, title.id)] == ids


def test_the_pages_have_the_choices_of_the_dialog_of_the_computer(editor: ModuleType) -> None:
    session, title_id = made(editor, 13)

    first, *_, last = pages_of(session.project, title_id)
    main = session.project.menus[0]
    assert len(chapter_buttons(first)) == 6  # 3 columns by 2 rows
    assert [button.label for button in first.buttons()][-2:] == ["Retour", "Suivant"]
    assert [button.label for button in last.buttons()][-2:] == ["Précédent", "Retour"]
    for page in pages_of(session.project, title_id):
        assert page.music is None and main.music is not None  # the music is not copied
        assert page.background == main.background
        assert all(button.thumbnail_title_id is None for button in page.buttons())
        [back] = [b for b in page.buttons() if b.label == "Retour"]
        assert back.actions == [Action(kind=ActionKind.JUMP_MENU)]  # the main menu


def test_the_pages_are_the_ones_that_the_core_makes_with_the_font_of_the_phone(
    editor: ModuleType, bundled_fonts: Path
) -> None:
    names = ["Introduction", LONG, "Fin", "WWWWWWWWWWWWWWWWWWWWWWWWWW"]
    session, title_id = made(editor, 13, names=names, duration_ms=200_000, first_ms=5_000)

    assert shape(session.project, title_id) == regenerated(
        session.project, title_id, measure=liberation(bundled_fonts)
    )
    # ... which the stand-in of the other tests would not give: the font decides what is cut
    assert shape(session.project, title_id) != regenerated(
        session.project, title_id, measure=narrow
    )


def test_a_label_that_is_too_long_is_cut_to_the_room_of_its_button(
    editor: ModuleType, glue: ModuleType
) -> None:
    session, title_id = made(editor, 8, names=["Short", LONG, "WWWWWWWWWWWWWWWWWWWWWWWW"])

    labels = [
        b.label for page in pages_of(session.project, title_id) for b in chapter_buttons(page)
    ]
    assert labels[0] == "Short"
    assert labels[1].endswith(ELLIPSIS) and LONG.startswith(labels[1].removesuffix(ELLIPSIS))
    assert labels[2].endswith(ELLIPSIS)
    assert labels[3] == "Chapitre 4"
    for page in pages_of(session.project, title_id):
        for button in chapter_buttons(page):
            assert glue.measure(button.label, button.font) <= room(button), button.label
    assert session.project.get_title(title_id).chapters[1].name == LONG  # the chapter keeps it


@pytest.mark.parametrize(
    "font",
    [
        FontStyle(size=40, bold=True),
        FontStyle(size=33, bold=False),
        FontStyle(size=28, bold=True, italic=True),
        FontStyle(size=28, bold=False, italic=True),
    ],
)
def test_a_text_is_measured_with_the_bundled_font(
    glue: ModuleType, bundled_fonts: Path, font: FontStyle
) -> None:
    # "AVAV To Ty Te": the pairs that the italic font kerns another way than the upright one
    for text in ("Chapitre 12", "WWWWWWWW", "iiiiiiii", "Épilogue — la fin", "AVAV To Ty Te"):
        assert glue.measure(text, font) == liberation(bundled_fonts)(text, font)
    assert glue.measure("Chapitre 12", font) != estimated_width("Chapitre 12", font)


def test_a_text_that_the_phone_cannot_draw_is_measured_by_estimate_and_kept(
    editor: ModuleType, glue: ModuleType
) -> None:
    font = FontStyle(size=40, bold=True)
    assert glue.measure("第一章", font) == estimated_width("第一章", font)

    session, title_id = made(editor, 3, names=["第一章", "Fin"])

    [first, *_] = chapter_buttons(pages_of(session.project, title_id)[0])
    assert first.label == "第一章"  # made; compiling the menu says that it cannot be drawn


# --------------------------------------------------------------------------- #
# One step of the history
# --------------------------------------------------------------------------- #
def test_generating_is_one_step_of_the_history(editor: ModuleType) -> None:
    title = film(13)
    session = editor.Editor(project_of(title))
    before = copy.deepcopy(session.project)

    ids = generate(session, title.id)

    assert len(ids) == 3
    assert session.state()["can_undo"] is True
    after = copy.deepcopy(session.project)
    session.undo()
    assert session.project == before
    assert session.state()["can_undo"] is False and session.state()["can_redo"] is True
    session.redo()
    assert session.project == after
    assert [page.id for page in pages_of(session.project, title.id)] == ids


def test_updating_is_one_step_of_the_history(editor: ModuleType) -> None:
    session, title_id = made(editor, 6)  # one page, which is full
    session.apply("add_chapter", {"title_id": title_id, "time": "00:10:00.000"})
    before = copy.deepcopy(session.project)

    session.apply("update_chapter_menu", {"title_id": title_id})

    assert len(pages_of(session.project, title_id)) == 2
    after = copy.deepcopy(session.project)
    session.undo()
    assert session.project == before
    session.redo()
    assert session.project == after


def test_an_update_with_nothing_to_change_is_no_step(editor: ModuleType) -> None:
    title = film(7)
    session = editor.Editor(project_of(title))
    before = copy.deepcopy(session.project)
    generate(session, title.id)
    after = copy.deepcopy(session.project)

    session.apply("update_chapter_menu", {"title_id": title.id})

    assert session.project == after
    session.undo()  # undoes the pages, not an update that changed nothing
    assert session.project == before


# --------------------------------------------------------------------------- #
# Updating
# --------------------------------------------------------------------------- #
def test_an_update_adds_a_page_and_the_links_to_it(editor: ModuleType) -> None:
    session, title_id = made(editor, 6)
    [page] = pages_of(session.project, title_id)
    assert "Suivant" not in [button.label for button in page.buttons()]

    session.apply("add_chapter", {"title_id": title_id, "time": "00:10:00.000"})
    session.apply("update_chapter_menu", {"title_id": title_id})

    first, second = pages_of(session.project, title_id)
    assert first.id == page.id
    [following] = [button for button in first.buttons() if button.label == "Suivant"]
    assert following.actions[0].menu_id == second.id
    [previous] = [button for button in second.buttons() if button.label == "Précédent"]
    assert previous.actions[0].menu_id == first.id
    assert [button.label for button in chapter_buttons(second)] == ["Chapitre 7"]


@pytest.mark.parametrize("which", [0, 1, 2], ids=["first", "middle", "last"])
def test_an_update_makes_a_page_that_was_deleted_again(editor: ModuleType, which: int) -> None:
    session, title_id = made(editor, 13)
    session.apply("delete_menu", {"menu_id": pages_of(session.project, title_id)[which].id})
    assert "action.target_missing" in [issue.code for issue in validate_project(session.project)]
    before = copy.deepcopy(session.project)

    session.apply("update_chapter_menu", {"title_id": title_id})

    assert validate_project(session.project) == []
    pages = pages_of(session.project, title_id)
    assert len(pages) == 3
    for index, page in enumerate(pages):
        wording = [button.label for button in page.buttons()]
        assert wording.count("Précédent") == int(index > 0)
        assert wording.count("Suivant") == int(index + 1 < len(pages))
        assert wording.count("Retour") == 1
    assert len({page.name for page in pages}) == 3
    session.undo()  # one step
    assert session.project == before


def test_an_update_makes_the_pages_that_a_new_generation_would_make(
    editor: ModuleType, bundled_fonts: Path
) -> None:
    session, title_id = made(editor, 13, names=["Introduction", LONG])
    session.apply("delete_chapter", {"title_id": title_id, "index": 12})
    session.apply("edit_chapter", {"title_id": title_id, "index": 2, "name": LONG + " bis"})
    session.apply("add_chapter", {"title_id": title_id, "time": "05:00:00.000"})
    session.apply("add_chapter", {"title_id": title_id, "time": "06:00:00.000"})
    session.apply("add_chapter", {"title_id": title_id, "time": "07:00:00.000"})

    session.apply("update_chapter_menu", {"title_id": title_id})

    assert len(pages_of(session.project, title_id)) == 3
    assert shape(session.project, title_id) == regenerated(
        session.project, title_id, measure=liberation(bundled_fonts)
    )


def test_an_update_leaves_what_is_not_a_generated_button(editor: ModuleType) -> None:
    session, title_id = made(editor, 6)
    [page] = pages_of(session.project, title_id)
    decoration = TextElement(rect=Rect(100, 20, 600, 40), text="Mon décor")
    bonus = Button(
        rect=Rect(1400, 900, 300, 80),
        label="Bonus",
        actions=[Action(kind=ActionKind.SET_AUDIO, stream_number=2)],
    )
    page.elements += [decoration, bonus]
    kept = {each.id: repr(each) for each in (decoration, bonus)}
    session.apply("add_chapter", {"title_id": title_id, "time": "00:10:00.000"})

    session.apply("update_chapter_menu", {"title_id": title_id})

    page = pages_of(session.project, title_id)[0]
    assert {key: value for key, value in snapshot(page).items() if key in kept} == kept
    assert len(pages_of(session.project, title_id)) == 2


# --------------------------------------------------------------------------- #
# What is refused
# --------------------------------------------------------------------------- #
def refused(editor: ModuleType, project: Project, operation: str, title_id: str) -> None:
    """The change is refused with the reason that the core gives; nothing is changed or kept."""
    session = editor.Editor(project)
    before = copy.deepcopy(project)
    replacing = operation == "update_chapter_menu"
    reason = refusal(project, title_id, replacing=replacing)
    assert reason

    with pytest.raises(editor.EditError, match=re.escape(reason)):
        session.apply(operation, {"title_id": title_id})

    assert session.project == before
    assert session.state()["can_undo"] is False


def test_a_slot_has_no_chapter_menu(editor: ModuleType) -> None:
    title = film(4, source=False)
    refused(editor, project_of(title), "generate_chapter_menu", title.id)


def test_a_title_with_one_chapter_has_no_chapter_menu(editor: ModuleType) -> None:
    title = film(1)
    refused(editor, project_of(title), "generate_chapter_menu", title.id)


def test_a_project_without_a_menu_has_no_chapter_menu(editor: ModuleType) -> None:
    title = film(4)
    project = project_of(title)
    project.menus.clear()
    project.top_menu_id = None
    refused(editor, project, "generate_chapter_menu", title.id)


def test_the_pages_are_not_generated_twice(editor: ModuleType) -> None:
    title = film(7)
    session = editor.Editor(project_of(title))
    generate(session, title.id)
    before = copy.deepcopy(session.project)

    with pytest.raises(editor.EditError):
        generate(session, title.id)

    assert session.project == before


def test_there_is_nothing_to_update_without_pages(editor: ModuleType) -> None:
    title = film(7)
    refused(editor, project_of(title), "update_chapter_menu", title.id)


def test_a_title_that_has_lost_its_chapters_cannot_be_updated(editor: ModuleType) -> None:
    session, title_id = made(editor, 7)
    for _ in range(6):
        session.apply("delete_chapter", {"title_id": title_id, "index": 1})
    before = copy.deepcopy(session.project)

    with pytest.raises(editor.EditError):
        session.apply("update_chapter_menu", {"title_id": title_id})

    assert session.project == before


@pytest.mark.parametrize("operation", ["generate_chapter_menu", "update_chapter_menu"])
def test_a_title_that_does_not_exist_is_refused(editor: ModuleType, operation: str) -> None:
    session = editor.Editor(project_of(film(7)))

    with pytest.raises(editor.EditError):
        session.apply(operation, {"title_id": "nobody"})


# --------------------------------------------------------------------------- #
# What the Titles screen shows
# --------------------------------------------------------------------------- #
def test_the_state_says_how_many_pages_and_why_not(editor: ModuleType) -> None:
    ready, slot, short = film(7, name="A"), film(4, source=False, name="B"), film(1, name="C")
    session = editor.Editor(project_of(ready, slot, short))
    project = session.project

    state = {title["id"]: title for title in session.state()["titles"]}

    assert state[ready.id]["chapter_menu_pages"] == 0
    assert state[ready.id]["chapter_menu_reason"] == ""
    assert state[slot.id]["chapter_menu_pages"] == 0
    assert state[slot.id]["chapter_menu_reason"] == refusal(project, slot.id)
    assert state[short.id]["chapter_menu_reason"] == refusal(project, short.id)
    assert "chapitres" in state[short.id]["chapter_menu_reason"]

    generate(session, ready.id)
    session.apply("add_chapter", {"title_id": ready.id, "time": "00:10:00.000"})
    assert chapter_state(session, ready.id) == {"chapter_menu_pages": 2, "chapter_menu_reason": ""}
    session.apply("update_chapter_menu", {"title_id": ready.id})
    assert chapter_state(session, ready.id) == {"chapter_menu_pages": 2, "chapter_menu_reason": ""}
    for other in (slot, short):  # the pages of a title are its own
        assert chapter_state(session, other.id)["chapter_menu_pages"] == 0
    session.undo()
    session.undo()
    session.undo()
    assert chapter_state(session, ready.id) == {"chapter_menu_pages": 0, "chapter_menu_reason": ""}


def test_the_state_of_a_title_that_has_pages_says_why_it_cannot_be_updated(
    editor: ModuleType,
) -> None:
    session, title_id = made(editor, 7)
    project = session.project
    title = project.get_title(title_id)
    assert title is not None
    title.source_path = None  # the video was taken away: the title is a slot again

    state = chapter_state(session, title_id)

    assert state["chapter_menu_pages"] == 2
    assert state["chapter_menu_reason"] == refusal(project, title_id, replacing=True) != ""


def test_the_state_of_a_project_without_a_menu_says_why(editor: ModuleType) -> None:
    title = film(4)
    project = project_of(title)
    project.menus.clear()
    project.top_menu_id = None
    session = editor.Editor(project)

    assert chapter_state(session, title.id)["chapter_menu_reason"] == refusal(project, title.id)
    assert chapter_state(session, title.id)["chapter_menu_reason"] != ""


def test_the_reason_is_in_the_language_of_the_phone(editor: ModuleType, language: None) -> None:
    title = film(4, source=False)
    session = editor.Editor(project_of(title))
    french = chapter_state(session, title.id)["chapter_menu_reason"]

    i18n.install("en")
    english = chapter_state(session, title.id)["chapter_menu_reason"]

    assert english != french and "video" in english
    with pytest.raises(editor.EditError, match=re.escape(english)):
        session.apply("generate_chapter_menu", {"title_id": title.id})


# --------------------------------------------------------------------------- #
# A copy of a page
# --------------------------------------------------------------------------- #
def test_a_copy_of_a_page_is_not_one_more_page(editor: ModuleType) -> None:
    session, title_id = made(editor, 13)
    first, second, third = pages_of(session.project, title_id)

    copied = session.apply("duplicate_menu", {"menu_id": second.id})["menu_id"]

    copy_of = session.project.get_menu(copied)
    assert copy_of is not None and copy_of.chapter_pages is None
    assert second.chapter_pages == ChapterPages(title_id=title_id, columns=3, rows=2)
    assert [page.id for page in pages_of(session.project, title_id)] == [
        first.id,
        second.id,
        third.id,
    ]
    assert chapter_state(session, title_id)["chapter_menu_pages"] == 3


def test_an_update_keeps_the_links_across_titles_of_pages_made_on_a_computer(
    editor: ModuleType,
) -> None:
    one, two = film(6, name="One"), film(6, name="Two")
    project = project_of(one, two)
    for title in (one, two):
        options = ChapterMenuOptions(standalone=True)
        apply_generation(project, plan_generation(project, title.id, options, measure=narrow))
    session = editor.Editor(project)
    session.apply("add_chapter", {"title_id": one.id, "time": "00:10:00.000"})

    session.apply("update_chapter_menu", {"title_id": one.id})

    [first, second] = pages_of(session.project, one.id)
    [other] = pages_of(session.project, two.id)
    for page, role, target in (
        (first, Role.NEXT, second),
        (second, Role.PREVIOUS, first),
        (second, Role.NEXT, other),
        (other, Role.PREVIOUS, second),
    ):
        [button] = [b for b in page.buttons() if link_role(session.project, page, b) is role]
        assert button.actions[0].menu_id == target.id
    for page in (first, second, other):
        roles = [button_role(session.project, page, b) for b in page.buttons()]
        assert Role.BACK not in [found[0] for found in roles if found is not None]
    assert validate_project(session.project) == []


@pytest.mark.parametrize("place", ["below", "right", "left", "above"])
def test_an_update_keeps_the_side_of_the_names_of_pages_made_on_a_computer(
    editor: ModuleType, place: str
) -> None:
    title = film(4, duration_ms=3_600_000)
    project = project_of(title)
    options = ChapterMenuOptions(thumbnails=True, label_place=place)  # type: ignore[arg-type]
    apply_generation(project, plan_generation(project, title.id, options, measure=narrow))
    session = editor.Editor(project)
    session.apply("add_chapter", {"title_id": title.id, "time": "00:10:00.000"})

    session.apply("update_chapter_menu", {"title_id": title.id})

    [page] = pages_of(session.project, title.id)
    found = chapter_buttons(page)
    assert len(found) == 5
    assert found[-1].label_rect == found[0].label_rect
    [state] = [menu for menu in session.state()["menus"] if menu["id"] == page.id]
    told = {element["id"]: element for element in state["elements"]}
    assert {told[button.id]["label_place"] for button in found} == {place}
    assert validate_project(session.project) == []


def test_an_update_leaves_the_copy_of_a_page_as_it_is(editor: ModuleType) -> None:
    session, title_id = made(editor, 13)
    second = pages_of(session.project, title_id)[1]
    copied = session.apply("duplicate_menu", {"menu_id": second.id})["menu_id"]
    copy_of = session.project.get_menu(copied)
    assert copy_of is not None
    before = snapshot(copy_of)
    session.apply("edit_chapter", {"title_id": title_id, "index": 7, "name": "Renamed"})

    session.apply("update_chapter_menu", {"title_id": title_id})

    assert "Renamed" in [
        b.label for page in pages_of(session.project, title_id) for b in page.buttons()
    ]
    after = session.project.get_menu(copied)
    assert after is not None and snapshot(after) == before
