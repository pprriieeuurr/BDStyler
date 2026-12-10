"""The guides of a menu and the group of an element: defaults, JSON round trip, validation."""

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest

from bdstyler.models import (
    Button,
    Guide,
    GuideOrientation,
    ImageElement,
    Menu,
    Project,
    Rect,
    SerializationError,
    ShapeElement,
    TextElement,
    from_jsonable,
    to_jsonable,
)

VERTICAL, HORIZONTAL = GuideOrientation.VERTICAL, GuideOrientation.HORIZONTAL


def reloaded(value: Any, cls: type) -> Any:
    """``value`` written as JSON text, then read back."""
    return from_jsonable(cls, json.loads(json.dumps(to_jsonable(value))))


class TestDefaults:
    def test_a_menu_has_no_guide(self) -> None:
        assert Menu().guides == []
        assert Menu().guides is not Menu().guides  # not one list shared by every menu

    @pytest.mark.parametrize("kind", [Button, TextElement, ImageElement, ShapeElement])
    def test_no_element_is_grouped_at_first(self, kind: type) -> None:
        assert kind().group_id is None

    def test_both_are_written_in_the_file(self) -> None:
        menu = Menu(elements=[Button(), TextElement()])
        data = to_jsonable(menu)
        assert data["guides"] == []
        assert [element["group_id"] for element in data["elements"]] == [None, None]

    def test_a_file_without_them_loads_with_the_defaults(self) -> None:
        data = to_jsonable(Menu(elements=[Button(), TextElement()]))
        del data["guides"]
        for element in data["elements"]:
            del element["group_id"]
        loaded = from_jsonable(Menu, data)
        assert loaded.guides == [] and [e.group_id for e in loaded.elements] == [None, None]


class TestRoundTrip:
    def test_guides_keep_their_order_and_their_orientation(self) -> None:
        guides = [Guide(HORIZONTAL, 540), Guide(VERTICAL, 960), Guide(VERTICAL, 100)]
        data = to_jsonable(Menu(guides=guides))
        assert data["guides"] == [
            {"orientation": "horizontal", "position": 540},
            {"orientation": "vertical", "position": 960},
            {"orientation": "vertical", "position": 100},
        ]
        assert reloaded(Menu(guides=guides), Menu).guides == guides

    def test_a_guide_outside_the_frame_and_a_negative_one_are_kept(self) -> None:
        guides = [Guide(VERTICAL, 5000), Guide(HORIZONTAL, -20), Guide(VERTICAL, 0)]
        assert reloaded(Menu(guides=guides), Menu).guides == guides

    def test_groups_survive(self) -> None:
        menu = Menu(
            elements=[
                Button(id="a", group_id="g1"),
                TextElement(id="b", group_id="g1"),
                ShapeElement(id="c"),
                ImageElement(id="d", group_id="g2"),
            ]
        )
        loaded = reloaded(menu, Menu)
        assert loaded == menu
        assert [e.group_id for e in loaded.elements] == ["g1", "g1", None, "g2"]

    def test_a_whole_project_is_equal_after_the_round_trip(self, sample_project: Project) -> None:
        main = sample_project.menus[0]
        main.guides = [Guide(VERTICAL, 960), Guide(HORIZONTAL, 540)]
        main.elements[3].group_id = main.elements[4].group_id = "g"
        assert reloaded(sample_project, Project) == sample_project

    def test_a_guide_is_immutable_and_hashable(self) -> None:
        guide = Guide(VERTICAL, 10)
        with pytest.raises(dataclasses.FrozenInstanceError):
            guide.position = 11  # type: ignore[misc]
        assert hash(guide) == hash(Guide(VERTICAL, 10))
        assert {guide, Guide(VERTICAL, 10), Guide(HORIZONTAL, 10)} == {guide, Guide(HORIZONTAL, 10)}
        assert guide == Guide(VERTICAL, 10) and guide != Guide(HORIZONTAL, 10)


class TestValidation:
    """A guide holds an integer in ±1,000,000: the limit of a coordinate (:class:`Rect`)."""

    @pytest.mark.parametrize("position", [1_000_001, -1_000_001])
    def test_a_position_beyond_the_limit_is_refused(self, position: int) -> None:
        with pytest.raises(ValueError, match=r"Guide\.position"):
            Guide(VERTICAL, position)
        with pytest.raises(ValueError, match=r"Rect\.x"):  # the same limit as a rectangle's
            Rect(position, 0, 10, 10)
        data = {"orientation": "vertical", "position": position}
        with pytest.raises(SerializationError, match=r"Guide\.position"):
            from_jsonable(Guide, data)
        with pytest.raises(SerializationError, match=r"guides\[1\]"):
            from_jsonable(Menu, {"guides": [{"orientation": "vertical", "position": 5}, data]})

    @pytest.mark.parametrize("position", [1_000_000, -1_000_000, 0])
    def test_the_limits_themselves_are_allowed(self, position: int) -> None:
        assert reloaded(Menu(guides=[Guide(HORIZONTAL, position)]), Menu).guides[0].position == (
            position
        )

    @pytest.mark.parametrize("position", [3.5, True, "12", None, [1]])
    def test_a_file_with_a_position_that_is_not_an_integer_is_refused(
        self, position: object
    ) -> None:
        data = {"guides": [{"orientation": "vertical", "position": position}]}
        with pytest.raises(SerializationError, match=r"guides\[0\]\.position"):
            from_jsonable(Menu, data)

    def test_a_whole_number_written_with_a_decimal_point_is_read(self) -> None:
        loaded = from_jsonable(Menu, {"guides": [{"orientation": "vertical", "position": 12.0}]})
        assert loaded.guides == [Guide(VERTICAL, 12)]
        assert type(loaded.guides[0].position) is int

    def test_an_unknown_orientation_is_refused_and_says_what_is_allowed(self) -> None:
        data = {"guides": [{"orientation": "diagonal", "position": 10}]}
        with pytest.raises(SerializationError, match=r"guides\[0\]\.orientation.*vertical"):
            from_jsonable(Menu, data)

    @pytest.mark.parametrize("missing", ["orientation", "position"])
    def test_a_guide_without_a_field_is_refused(self, missing: str) -> None:
        data = {"orientation": "vertical", "position": 10}
        del data[missing]
        with pytest.raises(SerializationError, match=rf"guides\[0\]\.{missing}"):
            from_jsonable(Menu, {"guides": [data]})

    @pytest.mark.parametrize("guides", [{"orientation": "vertical"}, "vertical", 3])
    def test_guides_must_be_a_list(self, guides: object) -> None:
        with pytest.raises(SerializationError, match="liste attendue"):
            from_jsonable(Menu, {"guides": guides})

    @pytest.mark.parametrize("group_id", [3, True, ["g"], {"id": "g"}])
    def test_a_group_must_be_a_text_or_nothing(self, group_id: object) -> None:
        data = to_jsonable(Menu(elements=[Button()]))
        data["elements"][0]["group_id"] = group_id
        with pytest.raises(SerializationError, match=r"elements\[0\]\.group_id"):
            from_jsonable(Menu, data)
