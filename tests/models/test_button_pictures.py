"""The pictures of a button (release 2.1.0): the one that its three states share, the one of each
state, how it fills the button, and which picture a state shows.
"""

from __future__ import annotations

import copy
import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest

from bdstyler.models import (
    Button,
    ButtonState,
    ButtonStyle,
    FitMode,
    SerializationError,
    StateStyle,
    from_jsonable,
    to_jsonable,
)

STATES = list(ButtonState)


def reloaded(style: ButtonStyle) -> ButtonStyle:
    """``style`` written as JSON text, then read back."""
    return from_jsonable(ButtonStyle, json.loads(json.dumps(to_jsonable(style))))


class TestDefaults:
    def test_a_button_has_no_picture(self) -> None:
        style = ButtonStyle()
        assert style.image_path is None
        assert [style.for_state(state).image_path for state in STATES] == [None] * 3
        assert [style.image_for(state) for state in STATES] == [None] * 3

    def test_a_picture_fills_the_button_unless_told_otherwise(self) -> None:
        """The same mode as the picture of a background, so that the two look alike."""
        assert ButtonStyle().image_fit is FitMode.COVER
        assert Button().style.image_fit is FitMode.COVER

    def test_a_state_style_alone_has_no_picture(self) -> None:
        assert StateStyle().image_path is None

    def test_two_buttons_do_not_share_their_states(self) -> None:
        """A picture set on one button must not appear on another one."""
        first, second = Button(), Button()
        first.style.normal.image_path = Path("a.png")
        first.style.image_path = Path("b.png")
        assert second.style.normal.image_path is None and second.style.image_path is None
        assert all(first.style.for_state(s) is not second.style.for_state(s) for s in STATES)

    def test_the_other_defaults_are_those_of_before(self) -> None:
        """The look of a button that has no picture is what it always was."""
        style = ButtonStyle()
        assert (style.normal.fill, style.selected.fill, style.activated.fill) == (
            "#1F2937CC",
            "#2563EBE6",
            "#F59E0BF2",
        )
        assert (style.normal.border_width, style.selected.border_width) == (2, 4)
        assert style.corner_radius == 12


class TestWhichPictureAStateShows:
    @pytest.mark.parametrize("state", STATES)
    def test_none_without_any_picture(self, state: ButtonState) -> None:
        assert ButtonStyle().image_for(state) is None

    @pytest.mark.parametrize("state", STATES)
    def test_the_shared_one_for_every_state(self, state: ButtonState) -> None:
        style = ButtonStyle(image_path=Path("shared.png"))
        assert style.image_for(state) == Path("shared.png")

    @pytest.mark.parametrize("state", STATES)
    def test_a_picture_of_a_state_only_is_shown_by_that_state(self, state: ButtonState) -> None:
        style = ButtonStyle()
        style.for_state(state).image_path = Path("own.png")
        shown = {other: style.image_for(other) for other in STATES}
        assert shown == {other: Path("own.png") if other is state else None for other in STATES}

    @pytest.mark.parametrize("state", STATES)
    def test_the_own_picture_wins_over_the_shared_one_for_its_state_only(
        self, state: ButtonState
    ) -> None:
        style = ButtonStyle(image_path=Path("shared.png"))
        style.for_state(state).image_path = Path("own.png")
        shown = {other: style.image_for(other) for other in STATES}
        assert shown == {
            other: Path("own.png") if other is state else Path("shared.png") for other in STATES
        }

    def test_three_pictures_of_their_own(self) -> None:
        style = ButtonStyle(
            normal=StateStyle(image_path=Path("n.png")),
            selected=StateStyle(image_path=Path("s.png")),
            activated=StateStyle(image_path=Path("a.png")),
            image_path=Path("shared.png"),
        )
        assert [style.image_for(state) for state in STATES] == [
            Path("n.png"),
            Path("s.png"),
            Path("a.png"),
        ]

    def test_a_path_that_looks_empty_is_still_a_picture(self) -> None:
        """``Path("")`` is the folder ".": a hand-edited file may hold it, and it is not "no
        picture" (that is ``None``): the file that is missing is announced, not forgotten.
        """
        style = ButtonStyle(image_path=Path("shared.png"))
        style.normal.image_path = Path("")
        assert style.image_for(ButtonState.NORMAL) == Path("")
        assert style.image_for(ButtonState.SELECTED) == Path("shared.png")

    def test_the_answer_follows_a_copy(self) -> None:
        style = ButtonStyle(image_path=Path("shared.png"))
        style.selected.image_path = Path("own.png")
        for copied in (
            copy.deepcopy(style),
            dataclasses.replace(style),
            copy.deepcopy(Button(style=style)).style,
        ):
            assert [copied.image_for(state) for state in STATES] == [
                Path("shared.png"),
                Path("own.png"),
                Path("shared.png"),
            ]
            assert copied.image_fit is FitMode.COVER

    def test_a_copy_of_a_style_does_not_share_its_states(self) -> None:
        """A picture given to the copy leaves the first button as it was: the style travels with
        the pictures when it is copied from a button to another.
        """
        style = ButtonStyle(image_path=Path("shared.png"))
        copied = copy.deepcopy(style)
        copied.normal.image_path = Path("own.png")
        copied.image_path = Path("other.png")
        assert style.image_for(ButtonState.NORMAL) == Path("shared.png")


class TestTheCarriers:
    def test_the_style_and_the_three_states_in_that_order(self) -> None:
        style = ButtonStyle()
        carriers = style.image_carriers()
        assert isinstance(carriers, tuple) and len(carriers) == 4
        assert carriers[0] is style
        assert [
            carrier is style.for_state(state)
            for carrier, state in zip(carriers[1:], STATES, strict=True)
        ] == [True] * 3

    def test_each_carrier_holds_a_path_that_can_be_replaced_in_place(self) -> None:
        style = ButtonStyle()
        for number, carrier in enumerate(style.image_carriers()):
            assert carrier.image_path is None
            carrier.image_path = Path(f"{number}.png")
        assert style.image_path == Path("0.png")
        assert [style.for_state(state).image_path for state in STATES] == [
            Path("1.png"),
            Path("2.png"),
            Path("3.png"),
        ]

    def test_they_follow_the_states_that_were_given(self) -> None:
        """A style built with states of its own lists those, not fresh ones."""
        normal, selected, activated = StateStyle(), StateStyle(), StateStyle()
        style = ButtonStyle(normal=normal, selected=selected, activated=activated)
        carriers = style.image_carriers()
        assert [id(carrier) for carrier in carriers] == [
            id(own) for own in (style, normal, selected, activated)
        ]

    def test_every_picture_field_of_the_style_is_listed(self) -> None:
        """A path field added to a style or to a state is to be taught to the carriers."""
        paths = {
            (cls.__name__, field.name)
            for cls in (ButtonStyle, StateStyle)
            for field in dataclasses.fields(cls)
            if "Path" in str(field.type)
        }
        assert paths == {("ButtonStyle", "image_path"), ("StateStyle", "image_path")}


class TestPathsAreKeptAsGiven:
    @pytest.mark.parametrize(
        "name", ["img/logo.png", "a picture with spaces.png", "été/ça va ✓.jpg", "../up/x.png"]
    )
    def test_spaces_and_accents_survive_a_round_trip(self, name: str) -> None:
        style = ButtonStyle(image_path=Path(name), image_fit=FitMode.CONTAIN)
        style.selected.image_path = Path("sub folder") / name
        copied = reloaded(style)
        assert copied == style
        assert copied.image_path == Path(name) and isinstance(copied.image_path, Path)
        assert isinstance(copied.selected.image_path, Path)
        assert copied.image_fit is FitMode.CONTAIN

    def test_a_path_is_written_with_forward_slashes_and_none_as_null(self) -> None:
        style = ButtonStyle(image_path=Path("sub") / "a.png")
        saved = to_jsonable(style)
        assert saved["image_path"] == "sub/a.png"
        assert saved["image_fit"] == "cover"
        assert saved["normal"]["image_path"] is None


class TestTheFile:
    @pytest.mark.parametrize("fit", list(FitMode))
    def test_every_fit_mode_is_kept(self, fit: FitMode) -> None:
        style = ButtonStyle(image_fit=fit)
        assert reloaded(style).image_fit is fit
        assert to_jsonable(style)["image_fit"] == fit.value

    def test_a_style_without_the_keys_is_the_usual_one(self) -> None:
        """What a project of schema 7 or before holds for a button: no key of a picture."""
        saved = to_jsonable(ButtonStyle())
        for key in ("image_path", "image_fit"):
            del saved[key]
        for state in ("normal", "selected", "activated"):
            del saved[state]["image_path"]
        assert from_jsonable(ButtonStyle, saved) == ButtonStyle()

    @pytest.mark.parametrize("value", ["wrong", "", "Cover", None, 1, True, ["cover"]])
    def test_a_wrong_fit_is_refused_with_its_place(self, value: object) -> None:
        saved = to_jsonable(ButtonStyle())
        saved["image_fit"] = value
        with pytest.raises(SerializationError, match="image_fit"):
            from_jsonable(ButtonStyle, saved)

    @pytest.mark.parametrize("value", [3, 1.5, True, ["a.png"], {"a": 1}])
    def test_a_path_that_is_not_a_text_is_refused_with_its_place(self, value: object) -> None:
        for where in (None, "normal", "selected", "activated"):
            saved: dict[str, Any] = to_jsonable(ButtonStyle())
            (saved if where is None else saved[where])["image_path"] = value
            with pytest.raises(SerializationError, match="image_path"):
                from_jsonable(ButtonStyle, saved)
