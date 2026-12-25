"""A copy of a menu (``core/menu_copies.py``), which the desktop and the Android editors make: its
identifiers, its links, its name and its colors. No Qt.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from bdstyler.core.menu_copies import coloring_with_copy, copy_menu, copy_name
from bdstyler.core.palette import apply_changes, color_uses, use_variant
from bdstyler.core.templates import get_template, templates
from bdstyler.models import (
    Action,
    ActionKind,
    Background,
    BackgroundKind,
    Button,
    ChapterPages,
    Guide,
    GuideOrientation,
    Menu,
    MenuMusic,
    Navigation,
    Project,
    Rect,
    ShapeElement,
    TextElement,
    to_jsonable,
)


def menu() -> Menu:
    """A menu with all that a copy takes: a group, an element beyond the frame, two buttons linked
    one to the other, a default button, a background, a music and a guide.
    """
    return Menu(
        id="m",
        name="Extras",
        background=Background(kind=BackgroundKind.IMAGE, image_path=Path("back.png")),
        music=MenuMusic(path=Path("music.mp3"), duration_ms=60_000),
        elements=[
            ShapeElement(id="s", rect=Rect(-40, 10, 300, 100), group_id="g"),
            TextElement(id="t", rect=Rect(10, 200, 300, 80), group_id="g", locked=True),
            Button(id="a", rect=Rect(10, 400, 300, 80), navigation=Navigation(down="b")),
            Button(id="b", rect=Rect(10, 500, 300, 80), navigation=Navigation(up="a")),
        ],
        default_button_id="b",
        guides=[Guide(orientation=GuideOrientation.VERTICAL, position=960)],
    )


class TestTheCopy:
    def test_it_has_all_that_the_menu_has_with_identifiers_of_its_own(self) -> None:
        source = menu()
        written = to_jsonable(source)
        clone, ids = copy_menu(source, "Extras (2)")
        assert to_jsonable(source) == written  # the menu copied is left as it was
        assert clone.name == "Extras (2)"
        assert ids == {
            "m": clone.id,
            "s": clone.elements[0].id,
            "t": clone.elements[1].id,
            "a": clone.elements[2].id,
            "b": clone.elements[3].id,
        }
        assert len(set(ids.values())) == 5 and not set(ids.values()) & set(ids)
        assert clone.background == source.background and clone.music == source.music
        assert clone.guides == source.guides and clone.guides is not source.guides
        # not moved, even the one beyond the frame; the same stacking order, locked included
        assert [e.rect for e in clone.elements] == [e.rect for e in source.elements]
        assert [type(e) for e in clone.elements] == [type(e) for e in source.elements]
        assert [e.locked for e in clone.elements] == [False, True, False, False]
        groups = {e.group_id for e in clone.elements[:2]}
        assert len(groups) == 1 and groups != {"g"} and groups != {None}
        assert [e.group_id for e in clone.elements[2:]] == [None, None]

    def test_a_copy_of_a_page_of_a_chapter_menu_is_a_menu_of_its_own(self) -> None:
        source = menu()
        source.chapter_pages = ChapterPages(title_id="film", columns=3, rows=2)
        clone, _ids = copy_menu(source, "Page 1 (2)")
        assert clone.chapter_pages is None  # not one more page: an update leaves it alone
        assert source.chapter_pages == ChapterPages(title_id="film", columns=3, rows=2)

    def test_the_navigation_and_the_default_button_lead_to_the_copies(self) -> None:
        clone, ids = copy_menu(menu(), "Extras (2)")
        first, second = clone.buttons()
        assert first.navigation == Navigation(down=ids["b"])
        assert second.navigation == Navigation(up=ids["a"])
        assert clone.default_button_id == ids["b"]

    def test_a_target_that_is_not_in_the_menu_is_cleared(self) -> None:
        source = menu()
        source.default_button_id = "gone"
        source.buttons()[0].navigation = Navigation(up="gone", down="b")
        clone, ids = copy_menu(source, "Extras (2)")
        assert clone.default_button_id is None
        assert clone.buttons()[0].navigation == Navigation(down=ids["b"])

    def test_a_jump_to_the_menu_itself_goes_to_the_copy_and_other_jumps_stay(self) -> None:
        source = menu()
        first, second = source.buttons()
        first.actions = [
            Action(kind=ActionKind.SET_AUDIO, stream_number=2),
            Action(kind=ActionKind.JUMP_MENU, menu_id="m"),
        ]
        second.actions = [
            Action(kind=ActionKind.JUMP_MENU),  # the main menu
            Action(kind=ActionKind.JUMP_MENU, menu_id="other"),
            Action(kind=ActionKind.JUMP_TITLE, title_id="film"),
        ]
        clone, _ids = copy_menu(source, "Extras (2)")
        assert [a.menu_id for a in clone.buttons()[0].actions] == [None, clone.id]
        assert clone.buttons()[1].actions == second.actions
        assert first.actions[1].menu_id == "m"  # the menu copied is left as it was


class TestTheName:
    @pytest.mark.parametrize(
        ("name", "taken", "expected"),
        [
            ("Menu", ["Menu"], "Menu (2)"),
            ("Menu", ["Menu", "Menu (2)"], "Menu (3)"),
            ("Menu", ["Menu", "Menu (3)"], "Menu (2)"),  # the first one free
            ("Menu (2)", ["Menu", "Menu (2)"], "Menu (3)"),  # not "Menu (2) (2)"
            ("Menu (2)", ["Menu (2)"], "Menu (3)"),  # "Menu" is gone: still not a second "(2)"
            ("Bonus", ["Bonus", "bonus  (2)"], "Bonus (3)"),  # whatever the case and the spaces
            ("Noël (2024)", ["Noël (2024)"], "Noël (2024) (2)"),  # a year is part of the name
            ("(2)", ["(2)"], "(2) (2)"),
        ],
    )
    def test_the_first_free_number(self, name: str, taken: list[str], expected: str) -> None:
        assert copy_name(name, taken) == expected


def _look(project: Project, menu_id: str) -> list[tuple[str, str, str]]:
    """What paints each field of a menu, in the order of the elements."""
    return [(u.kind, u.field, u.color) for u in color_uses(project) if u.menu_id == menu_id]


@pytest.mark.parametrize("key", [t.key for t in templates() if len(t.looks) > 1])
def test_a_copy_follows_the_variants_of_the_template_as_its_menu_does(key: str) -> None:
    template = get_template(key)
    for look in template.looks:
        fresh = template.build(look.key)
        assert fresh.coloring is not None
        for source in fresh.menus:
            project = copy.deepcopy(fresh)
            clone, ids = copy_menu(source, copy_name(source.name, []))
            project.menus.append(clone)
            coloring = coloring_with_copy(fresh.coloring, ids)
            assert _look(project, clone.id) == _look(project, source.id)
            for other in template.looks:
                changes, coloring = use_variant(project, coloring, other.key)
                apply_changes(project, changes)
                assert _look(project, clone.id) == _look(project, source.id), (
                    f"{key}: {source.name} of the {look.key} look, to {other.key}"
                )


def test_the_copy_of_a_menu_whose_elements_another_menu_shares_the_identifiers_of() -> None:
    """The template "movie" copies its two frame shapes, identifiers included, into both of its
    menus: the copy of one gets identifiers of its own, which the coloring names once.
    """
    project = get_template("movie").build()
    main, chapters = project.menus
    shared = {e.id for e in main.elements} & {e.id for e in chapters.elements}
    assert shared, "the template no longer shares identifiers: this test checks nothing"
    clone, ids = copy_menu(chapters, "Copy")
    assert not {e.id for e in clone.elements} & shared
    assert project.coloring is not None
    before = [use for slot in project.coloring.slots for use in slot.uses]
    after = [use for slot in coloring_with_copy(project.coloring, ids).slots for use in slot.uses]
    frame = next(iter(shared))
    assert before.count(f"{frame}:fill") == 2  # once for each menu
    assert after.count(f"{ids[frame]}:fill") == 1
