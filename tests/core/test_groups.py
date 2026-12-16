"""The logic of the groups of menu elements (``core/groups.py``): pure, no Qt."""

from __future__ import annotations

import itertools
import random
from collections.abc import Callable, Collection, Sequence
from typing import Any

import pytest

from bdstyler.core.groups import (
    ReorderMode,
    expand_groups,
    followers,
    fresh_group_ids,
    gathered,
    group_of,
    groups_of,
    new_group_id,
    reordered,
    selection_with_groups,
    with_followers,
)
from bdstyler.models import Button, Rect, ShapeElement, ShapeKind, TextElement

MODES: tuple[ReorderMode, ...] = ("front", "back", "forward", "backward")


def element(element_id: str, group: str | None = None, **fields: Any) -> ShapeElement:
    return ShapeElement(id=element_id, group_id=group, **fields)


def menu_of(*spec: str) -> list[ShapeElement]:
    """``"a"`` an ungrouped element, ``"b:g"`` an element of the group ``g``."""
    return [element(*item.split(":")) for item in spec]


# --------------------------------------------------------------------------- #
# Who is in a group
# --------------------------------------------------------------------------- #
class TestMembership:
    def test_groups_of_gives_the_members_in_stacking_order(self) -> None:
        elements = menu_of("a:g1", "b", "c:g2", "d:g1", "e:g2", "f:g1")
        assert groups_of(elements) == {"g1": ["a", "d", "f"], "g2": ["c", "e"]}
        assert list(groups_of(elements)) == ["g1", "g2"]  # in the order of their first member

    def test_a_group_of_one_is_none(self) -> None:
        elements = menu_of("a:lone", "b", "c:g", "d:g")
        assert groups_of(elements) == {"g": ["c", "d"]}
        assert group_of(elements) == {"c": "g", "d": "g"}

    def test_without_groups_nothing(self) -> None:
        assert groups_of([]) == {} and group_of([]) == {}
        assert groups_of(menu_of("a", "b")) == {}

    def test_group_of_maps_every_member_to_its_group(self) -> None:
        elements = menu_of("a:g1", "b:g2", "c:g1", "d:g2", "e")
        assert group_of(elements) == {"a": "g1", "c": "g1", "b": "g2", "d": "g2"}

    def test_it_works_for_every_kind_of_element(self) -> None:
        elements = [Button(id="a", group_id="g"), TextElement(id="b", group_id="g")]
        assert groups_of(elements) == {"g": ["a", "b"]}


class TestExpandGroups:
    elements = menu_of("a", "b:g", "c", "d:g", "e:h", "f:h", "g:g")

    def test_the_members_of_a_group_come_with_the_one_that_is_asked_for(self) -> None:
        assert expand_groups(self.elements, ["d"]) == ["b", "d", "g"]

    def test_the_result_is_in_stacking_order_whatever_the_order_asked(self) -> None:
        assert expand_groups(self.elements, ["f", "a", "g"]) == ["a", "b", "d", "e", "f", "g"]

    def test_ungrouped_elements_are_themselves(self) -> None:
        assert expand_groups(self.elements, ["c", "a"]) == ["a", "c"]

    def test_an_unknown_identifier_is_ignored(self) -> None:
        assert expand_groups(self.elements, ["zzz", "c"]) == ["c"]
        assert expand_groups(self.elements, ["zzz"]) == []
        assert expand_groups(self.elements, []) == []

    def test_an_identifier_given_twice_is_given_once(self) -> None:
        assert expand_groups(self.elements, ["c", "c"]) == ["c"]

    def test_a_lone_group_id_expands_to_nothing_more(self) -> None:
        assert expand_groups(menu_of("a:x", "b", "c:y", "d:y"), ["a"]) == ["a"]

    def test_the_input_may_be_a_generator(self) -> None:
        assert expand_groups(self.elements, (i for i in ("e",))) == ["e", "f"]


# --------------------------------------------------------------------------- #
# Copies
# --------------------------------------------------------------------------- #
def counter() -> Callable[[], str]:
    numbers = itertools.count(1)
    return lambda: f"new{next(numbers)}"


class TestFreshGroupIds:
    def test_two_copies_of_a_group_share_a_new_id(self) -> None:
        copies = menu_of("a:old", "b:old")
        fresh_group_ids(copies, counter())
        assert [c.group_id for c in copies] == ["new1", "new1"]

    def test_the_new_id_is_never_the_old_one(self) -> None:
        copies = menu_of("a:old", "b:old")
        fresh_group_ids(copies)
        assert copies[0].group_id == copies[1].group_id
        assert copies[0].group_id not in (None, "old")

    def test_a_group_copied_with_one_member_is_ungrouped(self) -> None:
        copies = menu_of("a:old", "b")
        fresh_group_ids(copies, counter())
        assert [c.group_id for c in copies] == [None, None]

    def test_two_groups_stay_two(self) -> None:
        copies = menu_of("a:g1", "b:g2", "c:g1", "d:g2")
        fresh_group_ids(copies, counter())
        assert [c.group_id for c in copies] == ["new1", "new2", "new1", "new2"]

    def test_ungrouped_copies_are_left_alone(self) -> None:
        copies = menu_of("a", "b:g", "c:g", "d")
        fresh_group_ids(copies, counter())
        assert [c.group_id for c in copies] == [None, "new1", "new1", None]

    def test_a_group_with_three_copies_of_a_larger_one_is_a_group(self) -> None:
        copies = menu_of("a:g", "b:g", "c:g")  # of a group of five, say
        fresh_group_ids(copies, counter())
        assert {c.group_id for c in copies} == {"new1"}

    def test_it_is_not_asked_for_an_id_it_does_not_use(self) -> None:
        asked: list[str] = []

        def spy() -> str:
            asked.append("asked")
            return "x"

        fresh_group_ids(menu_of("a:g", "b", "c:h"), spy)
        assert asked == []

    def test_no_copy_at_all(self) -> None:
        fresh_group_ids([])

    def test_two_calls_give_different_ids(self) -> None:
        first, second = menu_of("a:g", "b:g"), menu_of("a:g", "b:g")
        fresh_group_ids(first)
        fresh_group_ids(second)
        assert first[0].group_id != second[0].group_id

    def test_new_group_ids_are_opaque_and_distinct(self) -> None:
        ids = {new_group_id() for _ in range(50)}
        assert len(ids) == 50 and all(len(i) == 32 for i in ids)


# --------------------------------------------------------------------------- #
# Gathering the members of a group
# --------------------------------------------------------------------------- #
class TestGathered:
    def test_members_come_together_at_the_place_of_the_topmost(self) -> None:
        assert gathered(["a", "x", "b", "y", "c"], {"a", "b", "c"}) == ["x", "y", "a", "b", "c"]
        assert gathered(["a", "x", "b", "y", "c", "z"], {"a", "b"}) == [
            "x",
            "a",
            "b",
            "y",
            "c",
            "z",
        ]

    def test_the_relative_order_of_everything_is_kept(self) -> None:
        order = list("abcdefg")
        result = gathered(order, {"b", "f", "d"})
        assert [i for i in result if i in "bdf"] == ["b", "d", "f"]
        assert [i for i in result if i not in "bdf"] == ["a", "c", "e", "g"]
        assert result == ["a", "c", "e", "b", "d", "f", "g"]

    def test_members_already_together_do_not_move(self) -> None:
        assert gathered(["a", "b", "c", "d"], {"b", "c"}) == ["a", "b", "c", "d"]

    def test_fewer_than_two_members_changes_nothing(self) -> None:
        assert gathered(["a", "b", "c"], {"b"}) == ["a", "b", "c"]
        assert gathered(["a", "b", "c"], set()) == ["a", "b", "c"]
        assert gathered(["a", "b", "c"], {"b", "zzz"}) == ["a", "b", "c"]  # one is not in it

    def test_an_unknown_member_is_ignored(self) -> None:
        assert gathered(["a", "x", "b"], {"a", "b", "zzz"}) == ["x", "a", "b"]

    def test_it_returns_a_new_list(self) -> None:
        order = ["a", "b"]
        assert gathered(order, {"a", "b"}) is not order


# --------------------------------------------------------------------------- #
# The stacking order
# --------------------------------------------------------------------------- #
def oracle(order: Sequence[str], selected: Collection[str], mode: ReorderMode) -> list[str]:
    """What the stacking commands always did, written another way (runs of selected elements)."""
    if mode == "front":
        return [i for i in order if i not in selected] + [i for i in order if i in selected]
    if mode == "back":
        return [i for i in order if i in selected] + [i for i in order if i not in selected]
    if mode == "backward":  # the mirror of "forward"
        return oracle(list(reversed(order)), selected, "forward")[::-1]
    # forward: each run of selected elements passes the first unselected element above it
    runs = [
        (chosen, list(run)) for chosen, run in itertools.groupby(order, lambda i: i in selected)
    ]
    result: list[str] = []
    index = 0
    while index < len(runs):
        chosen, run = runs[index]
        if chosen and index + 1 < len(runs):
            above = runs[index + 1][1]
            result += [above[0], *run]
            runs[index + 1] = (False, above[1:])
        else:
            result += run
        index += 1
    return result


def every_subset(items: Sequence[str]) -> list[set[str]]:
    return [
        set(chosen)
        for size in range(1, len(items) + 1)
        for chosen in itertools.combinations(items, size)
    ]


class TestReorderedWithoutGroups:
    """The non-regression property: with no group, the stacking commands are what they were."""

    ORDER = ["a", "b", "c", "d", "e"]

    @pytest.mark.parametrize("mode", MODES)
    def test_every_selection_of_five_elements_gives_what_it_always_gave(
        self, mode: ReorderMode
    ) -> None:
        for selected in every_subset(self.ORDER):
            expected = oracle(self.ORDER, selected, mode)
            assert reordered(self.ORDER, selected, mode, {}) == expected, (mode, selected)

    def test_the_oracle_is_the_documented_behaviour(self) -> None:
        order = list("abcde")
        assert oracle(order, {"b", "d"}, "front") == list("acebd")
        assert oracle(order, {"b", "d"}, "back") == list("bdace")
        assert oracle(order, {"b", "d"}, "forward") == list("acbed")
        assert oracle(order, {"b", "d"}, "backward") == list("badce")
        assert oracle(order, {"a", "b"}, "forward") == list("cabde")
        assert oracle(order, {"d", "e"}, "forward") == order  # already in front
        assert oracle(order, {"a", "b"}, "backward") == order

    @pytest.mark.parametrize("mode", MODES)
    def test_random_orders_too(self, mode: ReorderMode) -> None:
        generator = random.Random(2020)
        for _ in range(200):
            order = [f"e{n}" for n in range(generator.randint(0, 9))]
            generator.shuffle(order)
            selected = {i for i in order if generator.random() < 0.4}
            assert reordered(order, selected, mode, {}) == oracle(order, selected, mode)

    @pytest.mark.parametrize("mode", MODES)
    def test_nothing_selected_or_nothing_known_moves_nothing(self, mode: ReorderMode) -> None:
        assert reordered(self.ORDER, set(), mode, {}) == self.ORDER
        assert reordered(self.ORDER, {"zzz"}, mode, {}) == self.ORDER
        assert reordered([], {"a"}, mode, {}) == []

    @pytest.mark.parametrize(("mode", "selected"), [("front", "e"), ("forward", "e")])
    def test_the_foremost_cannot_go_further(self, mode: ReorderMode, selected: str) -> None:
        assert reordered(self.ORDER, {selected}, mode, {}) == self.ORDER

    @pytest.mark.parametrize(("mode", "selected"), [("back", "a"), ("backward", "a")])
    def test_the_backmost_cannot_go_further(self, mode: ReorderMode, selected: str) -> None:
        assert reordered(self.ORDER, {selected}, mode, {}) == self.ORDER

    def test_the_order_given_is_never_modified(self) -> None:
        order = list(self.ORDER)
        result = reordered(order, {"b"}, "front", {})
        assert order == self.ORDER and result is not order


class TestReorderedWithGroups:
    #: ``g`` is a group of three, in the middle of five elements.
    ORDER = ["a", "b", "g1", "g2", "g3", "c"]
    GROUPS = {"g1": "g", "g2": "g", "g3": "g"}

    @pytest.mark.parametrize("member", ["g1", "g2", "g3"])
    def test_picking_one_member_front_moves_the_whole_group_in_the_same_order(
        self, member: str
    ) -> None:
        assert reordered(self.ORDER, {member}, "front", self.GROUPS) == [
            "a",
            "b",
            "c",
            "g1",
            "g2",
            "g3",
        ]

    def test_back_sends_the_group_behind_everything(self) -> None:
        assert reordered(self.ORDER, {"g2"}, "back", self.GROUPS) == [
            "g1",
            "g2",
            "g3",
            "a",
            "b",
            "c",
        ]

    def test_forward_passes_one_unit_only(self) -> None:
        assert reordered(self.ORDER, {"g1"}, "forward", self.GROUPS) == [
            "a",
            "b",
            "c",
            "g1",
            "g2",
            "g3",
        ]
        order = ["g1", "g2", "x", "y", "z"]
        assert reordered(order, {"g2"}, "forward", {"g1": "g", "g2": "g"}) == [
            "x",
            "g1",
            "g2",
            "y",
            "z",
        ]

    def test_backward_passes_one_unit_only(self) -> None:
        assert reordered(self.ORDER, {"g3"}, "backward", self.GROUPS) == [
            "a",
            "g1",
            "g2",
            "g3",
            "b",
            "c",
        ]

    def test_a_group_passes_another_group_as_one_unit(self) -> None:
        order = ["p1", "p2", "q1", "q2", "q3"]
        groups = {"p1": "p", "p2": "p", "q1": "q", "q2": "q", "q3": "q"}
        assert reordered(order, {"p1"}, "forward", groups) == ["q1", "q2", "q3", "p1", "p2"]
        assert reordered(order, {"q3"}, "backward", groups) == ["q1", "q2", "q3", "p1", "p2"]

    def test_a_group_and_a_loose_element_selected_together(self) -> None:
        assert reordered(self.ORDER, {"a", "g2"}, "forward", self.GROUPS) == [
            "b",
            "a",
            "c",
            "g1",
            "g2",
            "g3",
        ]

    def test_two_members_of_the_same_group_are_one_selection(self) -> None:
        once = reordered(self.ORDER, {"g1"}, "forward", self.GROUPS)
        assert reordered(self.ORDER, {"g1", "g3"}, "forward", self.GROUPS) == once

    def test_a_group_that_cannot_go_further_leaves_the_order_alone(self) -> None:
        order = ["a", "g1", "g2"]
        groups = {"g1": "g", "g2": "g"}
        for mode in ("front", "forward"):
            assert reordered(order, {"g1"}, mode, groups) == order  # type: ignore[arg-type]

    def test_members_apart_are_gathered_at_the_topmost_when_something_moves(self) -> None:
        order = ["g1", "x", "g2", "y"]
        groups = {"g1": "g", "g2": "g"}
        assert reordered(order, {"x"}, "front", groups) == ["g1", "g2", "y", "x"]
        assert reordered(order, {"y"}, "back", groups) == ["y", "x", "g1", "g2"]

    def test_but_an_order_that_does_not_move_is_not_rearranged(self) -> None:
        order = ["g1", "x", "g2", "y"]
        assert reordered(order, {"y"}, "front", {"g1": "g", "g2": "g"}) == order

    def test_membership_of_elements_that_are_not_in_the_order_is_ignored(self) -> None:
        groups = {**self.GROUPS, "ghost": "g", "ghost2": "h"}
        assert reordered(self.ORDER, {"g1"}, "front", groups) == [
            "a",
            "b",
            "c",
            "g1",
            "g2",
            "g3",
        ]

    def test_random_orders_keep_every_group_whole(self) -> None:
        generator = random.Random(7)
        for _ in range(300):
            ids = [f"e{n}" for n in range(generator.randint(2, 10))]
            generator.shuffle(ids)
            groups = {i: generator.choice("ghk") for i in ids if generator.random() < 0.6}
            membership = group_of([element(i, groups.get(i)) for i in ids])  # two or more
            selected = {i for i in ids if generator.random() < 0.3}
            mode = generator.choice(MODES)
            result = reordered(ids, selected, mode, membership)
            assert sorted(result) == sorted(ids)
            if result == ids:
                continue
            for group in set(membership.values()):
                places = [n for n, i in enumerate(result) if membership.get(i) == group]
                assert places == list(range(places[0], places[0] + len(places))), (ids, mode)
                before = [i for i in ids if membership.get(i) == group]
                assert [result[n] for n in places] == before  # their order is theirs
            # the units that hold a selected element went the way asked
            touched = {membership[i] for i in selected if i in membership}
            wanted = {i for i in ids if i in selected or membership.get(i) in touched}
            if mode == "front":
                assert set(result[len(result) - len(wanted) :]) == wanted
            if mode == "back":
                assert set(result[: len(wanted)]) == wanted


# --------------------------------------------------------------------------- #
# What follows a group that moves
# --------------------------------------------------------------------------- #
class TestFollowers:
    def test_a_hidden_member_follows_when_its_group_moves_whole(self) -> None:
        elements = [
            element("a", "g"),
            element("h", "g", visible=False),
            element("b", "g"),
            element("x"),
        ]
        assert followers(elements, {"a", "b"}) == ["h"]

    def test_only_the_hidden_and_unlocked_ones_follow(self) -> None:
        elements = [
            element("a", "g"),
            element("hidden", "g", visible=False),
            element("both", "g", visible=False, locked=True),
            element("fixed", "g", locked=True),
            element("seen", "g"),
        ]
        assert followers(elements, {"a", "seen"}) == ["hidden"]

    def test_a_member_picked_out_leaves_the_hidden_one_where_it_is(self) -> None:
        elements = [element("a", "g"), element("b", "g"), element("h", "g", visible=False)]
        assert followers(elements, {"a"}) == []  # b, visible, stays: the group is not moving
        assert followers(elements, {"a", "b"}) == ["h"]

    def test_a_locked_visible_member_does_not_stop_the_others(self) -> None:
        elements = [
            element("a", "g"),
            element("fixed", "g", locked=True),
            element("h", "g", visible=False),
        ]
        assert followers(elements, {"a"}) == ["h"]

    def test_a_group_that_nothing_in_it_moves_does_not_follow(self) -> None:
        elements = [element("a", "g"), element("b", "g"), element("h", "g", visible=False)]
        assert followers(elements, {"zzz"}) == [] and followers(elements, set()) == []

    def test_groups_are_independent(self) -> None:
        elements = [
            element("a", "g"),
            element("b", "g"),
            element("h", "g", visible=False),
            element("c", "k"),
            element("d", "k"),
            element("i", "k", visible=False),
        ]
        assert followers(elements, {"a", "b", "c"}) == ["h"]
        assert followers(elements, {"a", "b", "c", "d"}) == ["h", "i"]  # stacking order

    def test_ungrouped_and_lone_group_ids_have_no_followers(self) -> None:
        elements = [element("a"), element("h", visible=False), element("b", "lone")]
        assert followers(elements, {"a", "b"}) == []
        assert followers([], {"a"}) == []

    def test_a_hidden_member_that_is_itself_moved_is_not_a_follower(self) -> None:
        elements = [element("a", "g"), element("h", "g", visible=False)]
        assert followers(elements, {"a", "h"}) == []

    def test_a_group_of_hidden_members_follows_its_moved_one(self) -> None:
        elements = [element("a", "g", visible=False), element("h", "g", visible=False)]
        assert followers(elements, {"a"}) == ["h"]

    def test_it_never_changes_the_elements(self) -> None:
        elements = [element("a", "g"), element("h", "g", visible=False)]
        before = [(e.id, e.group_id, e.visible, e.rect) for e in elements]
        followers(elements, {"a"})
        assert before == [(e.id, e.group_id, e.visible, e.rect) for e in elements]


# --------------------------------------------------------------------------- #
# The selection, in whole groups
# --------------------------------------------------------------------------- #
class TestSelectionWithGroups:
    ELEMENTS = menu_of("a:g", "b:g", "c:g", "x", "y", "p:k", "q:k", "lone:z")

    def chosen(self, previous: set[str], current: set[str], *, toggling: bool = False) -> set[str]:
        return selection_with_groups(self.ELEMENTS, previous, current, toggling=toggling)

    def test_a_member_that_joins_brings_its_group(self) -> None:
        assert self.chosen(set(), {"b"}) == {"a", "b", "c"}

    def test_a_loose_element_joins_alone(self) -> None:
        assert self.chosen(set(), {"x"}) == {"x"}
        assert self.chosen({"x"}, {"x", "y"}) == {"x", "y"}

    def test_a_lone_group_id_is_no_group(self) -> None:
        assert self.chosen(set(), {"lone"}) == {"lone"}

    def test_a_group_that_joins_next_to_another_selection_keeps_it(self) -> None:
        assert self.chosen({"x"}, {"x", "p"}) == {"x", "p", "q"}
        assert self.chosen({"a", "b", "c"}, {"a", "b", "c", "q"}) == {"a", "b", "c", "p", "q"}

    def test_a_click_elsewhere_replaces_the_selection(self) -> None:
        assert self.chosen({"a", "b", "c"}, {"x"}) == {"x"}
        assert self.chosen({"a", "b", "c"}, {"p"}) == {"p", "q"}

    def test_nothing_selected_is_nothing_selected(self) -> None:
        assert self.chosen({"a", "b", "c"}, set()) == set()
        assert self.chosen(set(), set()) == set()

    def test_a_ctrl_click_on_a_selected_member_takes_the_whole_group_out(self) -> None:
        assert self.chosen({"a", "b", "c"}, {"b", "c"}, toggling=True) == set()
        assert self.chosen({"a", "b", "c", "x"}, {"b", "c", "x"}, toggling=True) == {"x"}

    def test_a_ctrl_click_on_a_loose_selected_element_takes_it_out_alone(self) -> None:
        assert self.chosen({"x", "y"}, {"y"}, toggling=True) == {"y"}

    def test_a_click_that_narrows_the_selection_to_a_member_keeps_its_group(self) -> None:
        assert self.chosen({"a", "b", "c"}, {"a"}) == {"a", "b", "c"}
        assert self.chosen({"a", "b", "c", "x"}, {"a"}) == {"a", "b", "c"}

    def test_a_member_that_cannot_be_selected_any_more_leaves_the_others_alone(self) -> None:
        assert self.chosen({"a", "b", "c"}, {"b", "c"}) == {"a", "b", "c"}  # "a" is hidden

    def test_a_selection_narrowed_on_purpose_stays_narrowed(self) -> None:
        assert self.chosen({"a"}, {"a"}) == {"a"}
        assert self.chosen({"a"}, {"a", "x"}) == {"a", "x"}
        assert self.chosen({"a", "b"}, {"a"}) == {"a", "b"}  # a click on "a" does not drop "b"

    def test_a_group_mate_added_to_a_narrowed_selection_brings_the_whole_group(self) -> None:
        assert self.chosen({"a"}, {"a", "b"}) == {"a", "b", "c"}

    def test_it_never_changes_what_it_is_given(self) -> None:
        previous, current = {"a", "b", "c"}, {"b", "c"}
        selection_with_groups(self.ELEMENTS, previous, current, toggling=True)
        assert previous == {"a", "b", "c"} and current == {"b", "c"}


# --------------------------------------------------------------------------- #
# The rectangles of what moves, with those of its followers
# --------------------------------------------------------------------------- #
FRAME = Rect(0, 0, 1920, 1080)


def placed(element_id: str, group: str | None, x: int, y: int, **fields: Any) -> ShapeElement:
    return element(element_id, group, rect=Rect(x, y, 100, 50), **fields)


class TestWithFollowers:
    def three(self) -> list[ShapeElement]:
        return [
            placed("a", "g", 100, 100),
            placed("h", "g", 400, 300, visible=False),
            placed("b", "g", 200, 100),
        ]

    def test_a_hidden_member_moves_by_the_shift_of_its_group(self) -> None:
        elements = self.three()
        moved = {"a": Rect(110, 120, 100, 50), "b": Rect(210, 120, 100, 50)}
        result = with_followers(elements, moved, FRAME)
        assert result == {**moved, "h": Rect(410, 320, 100, 50)}

    def test_the_rectangles_given_are_not_changed(self) -> None:
        moved = {"a": Rect(110, 120, 100, 50), "b": Rect(210, 120, 100, 50)}
        before = dict(moved)
        with_followers(self.three(), moved, FRAME)
        assert moved == before

    def test_a_resize_drags_nobody(self) -> None:
        moved = {"a": Rect(100, 100, 150, 50), "b": Rect(200, 100, 100, 50)}
        assert with_followers(self.three(), moved, FRAME) == moved

    def test_a_resize_that_moves_the_origin_drags_nobody(self) -> None:
        """The west and north edges change the size and the origin together: the origin shifts
        by -50 here, and still only a translation drags the hidden member."""
        elements = [
            element("a", "g", rect=Rect(300, 300, 200, 100)),
            placed("h", "g", 900, 600, visible=False),
        ]
        west = {"a": Rect(250, 300, 250, 100)}
        north_west = {"a": Rect(250, 250, 250, 150)}
        assert with_followers(elements, west, FRAME) == west
        assert with_followers(elements, north_west, FRAME) == north_west
        translated = {"a": Rect(250, 300, 200, 100)}  # the same shift as a translation
        assert with_followers(elements, translated, FRAME)["h"] == Rect(850, 600, 100, 50)

    def test_one_member_picked_out_leaves_the_hidden_one_in_place(self) -> None:
        moved = {"a": Rect(110, 120, 100, 50)}
        assert with_followers(self.three(), moved, FRAME) == moved

    def test_a_follower_is_kept_inside_the_frame(self) -> None:
        elements = [placed("a", "g", 100, 100), placed("h", "g", 1800, 1000, visible=False)]
        elements.append(placed("b", "g", 200, 100))
        moved = {"a": Rect(600, 100, 100, 50), "b": Rect(700, 100, 100, 50)}
        assert with_followers(elements, moved, FRAME)["h"] == Rect(1820, 1000, 100, 50)

    @pytest.mark.parametrize(
        ("edge", "shift"),
        [
            (Rect(-999_990, 300, 100, 50), (-30, 0)),
            (Rect(999_900, 300, 100, 50), (150, 0)),
            (Rect(400, -999_990, 100, 50), (0, -30)),
            (Rect(400, 999_900, 100, 50), (0, 150)),
            (Rect(-1_000_000, 999_900, 100, 50), (-1, 150)),
        ],
        ids=["left", "right", "top", "bottom", "corner"],
    )
    def test_a_follower_that_the_shift_takes_beyond_the_limits_stays_where_it_is(
        self, edge: Rect, shift: tuple[int, int]
    ) -> None:
        """A project file made by hand may put a hidden member at the very limit of the
        coordinates: the shift of its group gives it no rectangle there, and it is left out of
        the result, so it stays where it is. The others carry on: the visible members are as they
        were given, and the other hidden member follows.
        """
        at_the_limit = element("edge", "g", rect=edge, visible=False)
        elements = [
            placed("a", "g", 100, 100),
            at_the_limit,
            placed("h", "g", 400, 300, visible=False),
            placed("b", "g", 200, 100),
        ]
        moved = {
            "a": Rect(100 + shift[0], 100 + shift[1], 100, 50),
            "b": Rect(200 + shift[0], 100 + shift[1], 100, 50),
        }
        result = with_followers(elements, moved, FRAME)
        assert result == {**moved, "h": Rect(400 + shift[0], 300 + shift[1], 100, 50)}
        assert at_the_limit.rect == edge  # asked, not done

    def followed(self, hidden: ShapeElement, dx: int, dy: int) -> Rect:
        """Where ``hidden`` goes when the two visible members of its group move by that much."""
        elements = [placed("a", "g", 100, 600), hidden, placed("b", "g", 200, 600)]
        moved = {"a": Rect(100 + dx, 600 + dy, 100, 50), "b": Rect(200 + dx, 600 + dy, 100, 50)}
        return with_followers(elements, moved, FRAME)[hidden.id]

    @pytest.mark.parametrize(
        ("lying", "against_the_right", "against_the_top"),
        [
            (Rect(1500, 500, 300, 100), Rect(1720, 500, 300, 100), Rect(1500, 100, 300, 100)),
            (Rect(1500, 500, 301, 100), Rect(1720, 500, 301, 100), Rect(1500, 101, 301, 100)),
        ],
    )
    @pytest.mark.parametrize("rotation", [90, 270])
    def test_a_follower_turned_a_quarter_turn_is_kept_inside_by_the_box_it_fills(
        self, rotation: int, lying: Rect, against_the_right: Rect, against_the_top: Rect
    ) -> None:
        """A hidden arrow made lying stands, 100 pixels wide: it goes on to the right until what
        stands touches the edge, its box already across it, and stops on its way up well before
        its box reaches the top.
        """
        arrow = element(
            "h", "g", rect=lying, shape=ShapeKind.ARROW, rotation=rotation, visible=False
        )
        assert self.followed(arrow, 20, -30) == lying.moved(20, -30)
        right, top = self.followed(arrow, 500, 0), self.followed(arrow, 0, -500)
        assert (right, top) == (against_the_right, against_the_top)
        assert arrow.extent_of(right).right == FRAME.right and right.right > FRAME.right
        assert arrow.extent_of(top).y == 0 and top.y > 0
        assert arrow.rect == lying  # asked, not done

    @pytest.mark.parametrize("rotation", [0, 30, 180])
    @pytest.mark.parametrize("lying", [Rect(1500, 500, 300, 100), Rect(1500, 500, 301, 100)])
    def test_a_follower_turned_by_another_angle_is_kept_inside_by_its_own_box(
        self, lying: Rect, rotation: int
    ) -> None:
        arrow = element(
            "h", "g", rect=lying, shape=ShapeKind.ARROW, rotation=rotation, visible=False
        )
        assert self.followed(arrow, 500, 0) == Rect(1920 - lying.width, 500, lying.width, 100)
        assert self.followed(arrow, 0, -500) == Rect(1500, 0, lying.width, 100)

    def test_a_turned_member_is_moved_or_resized_as_its_rectangle_says(self) -> None:
        """The size that tells a resize from a move is that of the rectangle, turned or not."""
        elements = [
            element("a", "g", rect=Rect(300, 300, 300, 100), shape=ShapeKind.ARROW, rotation=90),
            placed("h", "g", 900, 600, visible=False),
        ]
        translated = {"a": Rect(330, 280, 300, 100)}
        assert with_followers(elements, translated, FRAME)["h"] == Rect(930, 580, 100, 50)
        swapped = {"a": Rect(400, 200, 100, 300)}  # the box it fills: another size, a resize
        assert with_followers(elements, swapped, FRAME) == swapped

    def test_the_shift_is_that_of_the_first_member_that_really_moved(self) -> None:
        elements = self.three()
        # "a" is held against the edge (its rectangle does not change), "b" moves by 30
        moved = {"a": Rect(100, 100, 100, 50), "b": Rect(230, 100, 100, 50)}
        assert with_followers(elements, moved, FRAME)["h"] == Rect(430, 300, 100, 50)

    def test_nothing_moved_nothing_follows(self) -> None:
        moved = {"a": Rect(100, 100, 100, 50), "b": Rect(200, 100, 100, 50)}
        assert with_followers(self.three(), moved, FRAME) == moved

    def test_each_group_has_its_own_shift(self) -> None:
        elements = [
            placed("a", "g", 100, 100),
            placed("b", "g", 200, 100),
            placed("h", "g", 400, 300, visible=False),
            placed("c", "k", 100, 500),
            placed("d", "k", 200, 500),
            placed("i", "k", 400, 700, visible=False),
        ]
        moved = {
            "a": Rect(110, 100, 100, 50),
            "b": Rect(210, 100, 100, 50),
            "c": Rect(100, 530, 100, 50),
            "d": Rect(200, 530, 100, 50),
        }
        result = with_followers(elements, moved, FRAME)
        assert result["h"] == Rect(410, 300, 100, 50)
        assert result["i"] == Rect(400, 730, 100, 50)

    def test_a_locked_member_is_neither_a_mover_nor_in_the_way(self) -> None:
        elements = [
            placed("a", "g", 100, 100),
            placed("fixed", "g", 300, 100, locked=True),
            placed("h", "g", 400, 300, visible=False),
        ]
        result = with_followers(elements, {"a": Rect(150, 100, 100, 50)}, FRAME)
        assert result["h"] == Rect(450, 300, 100, 50) and "fixed" not in result

    def test_an_unknown_identifier_and_ungrouped_elements_are_left_alone(self) -> None:
        elements = [placed("a", None, 100, 100), placed("h", None, 400, 300, visible=False)]
        moved = {"a": Rect(150, 100, 100, 50), "zzz": Rect(0, 0, 10, 10)}
        assert with_followers(elements, moved, FRAME) == moved
        assert with_followers([], {}, FRAME) == {}


def test_the_module_needs_no_qt() -> None:
    """Android bundles ``core/`` without Qt: importing groups must not load it."""
    import subprocess
    import sys

    code = (
        "import sys, bdstyler.core.groups, bdstyler.core.snapping;"
        "assert not any(name.startswith(('PySide6', 'shiboken6')) for name in sys.modules)"
    )
    done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
