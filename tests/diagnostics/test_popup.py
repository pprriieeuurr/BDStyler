"""The judge of the pop-up menus on one described by hand (``popup_support.py``): it passes, then
one fault at a time is named by the check that it concerns, and by that one only.

What the buttons do, and the menu as the project asks for it, are judged with the whole disc:
``test_semantics.py``. Real discs are read back in ``tests/integration``.
"""

from __future__ import annotations

from typing import Any

import pytest

from bdstyler.diagnostics.popup import (
    check_carried,
    check_page,
    forbids_the_key,
    menu_buttons,
    menu_clip_of,
    relays_of,
)

from .popup_support import HEIGHT, LEFT, STEP, TOP, WIDTH, forbidding, menu_clip, play_popup

JUMP = (0x21810000, 1, 0)
CLOSE = (0x11000007, 0, 0)


def enable(number: int) -> tuple[int, int, int]:
    return (0x31800004, number, 0)


def movie() -> dict[str, Any]:
    """The PlayList of a movie without a pop-up menu, which the player lets do anything."""
    video = {"kind": "video", "entry_type": 1, "pid": 0x1011, "coding": "0x1B"}
    sound = {"kind": "audio", "entry_type": 1, "pid": 0x1100, "coding": "0x81"}
    item = {"clip": "00001", "uo_mask": forbidding(), "streams": [video, sound]}
    return {"uo_mask": forbidding(), "items": [item], "subpaths": []}


class Carried:
    """A PlayList that plays a movie with the menu of the clip 00012, of three buttons; ``relays``:
    what the relays of some of them run, by the number of the button."""

    def __init__(self, relays: dict[int, list[tuple[int, int, int]]] | None = None) -> None:
        self.playlist = play_popup(movie(), "00012")
        self.information, self.stream = menu_clip([[], [], []], relays)
        self.disc = {"clips": {"00012": self.information}, "streams": {"00012": self.stream}}

    @property
    def path(self) -> dict[str, Any]:
        found: dict[str, Any] = self.playlist["subpaths"][0]
        return found

    @property
    def played(self) -> dict[str, Any]:
        """The clip of the menu, in its sub-path."""
        found: dict[str, Any] = self.path["items"][0]
        return found

    @property
    def entry(self) -> dict[str, Any]:
        """The stream of the menu, in the table of the item of the movie."""
        found: dict[str, Any] = self.playlist["items"][0]["streams"][-1]
        return found

    @property
    def ics(self) -> dict[str, Any]:
        found: dict[str, Any] = self.stream["ig"]["ics"]
        return found

    @property
    def page(self) -> dict[str, Any]:
        found: dict[str, Any] = self.ics["pages"][0]
        return found

    def button(self, number: int) -> dict[str, Any]:
        """A button of the page; the parts of its panel come after the three that keys reach."""
        found: dict[str, Any] = self.page["bogs"][number]["buttons"][0]
        return found

    def failed(self) -> list[str]:
        return [text for ok, text in check_carried("00001", self.playlist, self.disc) if not ok]


NAMED = "PlayList 00001: its pop-up menu is the IG stream of a sub-path (clip 00012)"
KEY = "PlayList 00001: lets the pop-up key work"
ALONE = "clip 00012: its tables name the IG stream of the menu, and nothing else"
WHOLE = (
    "clip 00012: one whole pop-up menu, read before the movie starts "
    "(out_of_mux, popup, epoch_start)"
)
STAYS = "clip 00012: the menu stays on the screen until a key closes it"
SPAN = "PlayList 00001: plays clip 00012 from 27000 to 72000, where its menu is"
DURING = "PlayList 00001: the menu of clip 00012 is there at a time of the movie"


#: Of the page of these three buttons, and of the two parts of their panel.
NUMBERS = "clip 00012: 5 buttons, no number and no number key given twice"
ARROWS = "clip 00012: each arrow leads to a button of another group, or nowhere"
#: Of a menu whose buttons all do what they do at once.
NO_RELAY = "clip 00012: 0 relays, each behind its button, that no key reaches"


def test_a_menu_that_a_player_finds_passes_every_check() -> None:
    checks = list(check_carried("00001", Carried().playlist, Carried().disc))
    assert checks == [(True, text) for text in (NAMED, KEY, ALONE, WHOLE, STAYS, SPAN, DURING)]


class TestWhereAPlayerLooksForIt:
    def test_the_clip_of_the_menu_is_that_of_the_first_sub_path_of_a_menu(self) -> None:
        playlist = Carried().playlist
        assert menu_clip_of(playlist) == "00012"
        slideshow = {"type": 2, "items": [{"clip": "00020"}]}
        assert menu_clip_of({"subpaths": [slideshow, *playlist["subpaths"]]}) == "00012"
        assert menu_clip_of({"subpaths": [slideshow]}) is None
        assert menu_clip_of({"subpaths": [{"type": 3, "items": []}]}) is None
        assert menu_clip_of({"subpaths": []}) is None
        assert menu_clip_of({}) is None  # a PlayList read by an earlier reader

    @pytest.mark.parametrize(
        ("spoil", "clip"),
        [
            pytest.param(lambda it: it.playlist["subpaths"].clear(), None, id="no sub-path"),
            pytest.param(lambda it: it.path.update(type=4), None, id="a sub-path of subtitles"),
            pytest.param(lambda it: it.path["items"].clear(), None, id="an empty sub-path"),
            pytest.param(lambda it: it.path.update(repeat=True), "00012", id="played again"),
            pytest.param(
                lambda it: it.path.update(length_consistent=False), "00012", id="a wrong length"
            ),
            pytest.param(
                lambda it: it.path["items"].append(dict(it.played)), "00012", id="two clips"
            ),
            pytest.param(
                lambda it: it.playlist["subpaths"].append(dict(it.path)), "00012", id="two menus"
            ),
            pytest.param(lambda it: it.played.update(codec="FMTS"), "00012", id="another file"),
            pytest.param(
                lambda it: it.played.update(connection_condition=5), "00012", id="tied to another"
            ),
            pytest.param(lambda it: it.played.update(several_clips=True), "00012", id="angles"),
            pytest.param(lambda it: it.played.update(stc_id=1), "00012", id="another clock"),
            pytest.param(lambda it: it.played.update(sync_item=1), "00012", id="tied to an item"),
            pytest.param(lambda it: it.played.update(sync_pts=9), "00012", id="tied to a time"),
            pytest.param(
                lambda it: it.playlist["items"][0]["streams"].pop(), "00012", id="not in the table"
            ),
            pytest.param(
                lambda it: it.playlist["items"][0]["streams"].append(dict(it.entry)),
                "00012",
                id="twice in the table",
            ),
            pytest.param(
                lambda it: it.playlist["items"].append(movie()["items"][0]),
                "00012",
                id="not in the table of the second item",
            ),
            pytest.param(lambda it: it.entry.update(entry_type=1), "00012", id="in the movie"),
            pytest.param(lambda it: it.entry.update(subpath=1), "00012", id="another sub-path"),
            pytest.param(lambda it: it.entry.update(subclip=1), "00012", id="another clip of it"),
            pytest.param(lambda it: it.entry.update(pid=0x1401), "00012", id="another stream"),
        ],
    )
    def test_each_fault_of_its_place_is_named(self, spoil: Any, clip: str | None) -> None:
        carried = Carried()
        spoil(carried)
        text = f"PlayList 00001: its pop-up menu is the IG stream of a sub-path (clip {clip})"
        # nothing more is said: a player that does not find the menu does not read it either
        assert list(check_carried("00001", carried.playlist, carried.disc)) == [(False, text)]


class TestTheKey:
    """The masks of user operations: 64 bits, of which the 24th (from the highest, counted from 0)
    forbids the pop-up key to show the menu, and the 25th to close it.
    """

    @pytest.mark.parametrize("place", ["the PlayList", "its item"])
    @pytest.mark.parametrize("operations", [(24,), (25,), (0, 24, 25)])
    def test_a_mask_that_forbids_the_key_is_named(
        self, place: str, operations: tuple[int, ...]
    ) -> None:
        carried = Carried()
        found = carried.playlist if place == "the PlayList" else carried.playlist["items"][0]
        found["uo_mask"] = forbidding(*operations)
        assert forbids_the_key(carried.playlist)
        assert carried.failed() == [KEY]

    def test_the_other_operations_are_not_those_of_the_menu(self) -> None:
        """A disc that forbids to skip a chapter, or to change the sound with the remote, has a
        pop-up menu all the same.
        """
        carried = Carried()
        others = forbidding(*(number for number in range(64) if number not in (24, 25)))
        carried.playlist["uo_mask"] = carried.playlist["items"][0]["uo_mask"] = others
        assert not forbids_the_key(carried.playlist)
        assert carried.failed() == []


class TestItsClip:
    @pytest.mark.parametrize("part", ["clips", "streams"])
    def test_a_clip_that_is_not_there(self, part: str) -> None:
        carried = Carried()
        del carried.disc[part]["00012"]
        assert carried.failed() == ["PlayList 00001: clip 00012 has the pop-up menu"]

    def test_a_clip_without_a_composition(self) -> None:
        carried = Carried()
        del carried.stream["ig"]["ics"]
        assert carried.failed() == ["PlayList 00001: clip 00012 has the pop-up menu"]
        del carried.stream["ig"]  # no segment at all
        assert carried.failed() == ["PlayList 00001: clip 00012 has the pop-up menu"]

    @pytest.mark.parametrize(
        "spoil",
        [
            pytest.param(
                lambda it: it.information["programs"][0]["streams"][0].update(coding="0x90"),
                id="the information: subtitles",
            ),
            pytest.param(
                lambda it: it.information["programs"][0]["streams"][0].update(pid="0x1401"),
                id="the information: another PID",
            ),
            pytest.param(
                lambda it: it.information["programs"][0]["streams"].append(
                    {"pid": "0x1100", "coding": "0x81"}
                ),
                id="the information: a sound too",
            ),
            pytest.param(
                lambda it: it.information["programs"][0]["streams"].clear(),
                id="the information: nothing",
            ),
            pytest.param(
                lambda it: it.stream["pmt"]["streams"][0].update(type="0x90"),
                id="the PMT: subtitles",
            ),
            pytest.param(
                lambda it: it.stream["pmt"]["streams"][0].update(pid="0x1401"),
                id="the PMT: another PID",
            ),
            pytest.param(
                lambda it: it.stream["pmt"]["streams"].insert(0, {"type": "0x1B", "pid": "0x1011"}),
                id="the PMT: a video too",
            ),
            pytest.param(lambda it: it.stream.update(pmt=None), id="no PMT"),
        ],
    )
    def test_tables_that_name_anything_else(self, spoil: Any) -> None:
        carried = Carried()
        spoil(carried)
        assert carried.failed() == [ALONE]

    @pytest.mark.parametrize(
        ("spoil", "model"),
        [
            pytest.param(
                lambda it: it.ics.update(stream_model="multiplexed"),
                "multiplexed, popup, epoch_start",
                id="in the multiplex of the movie",
            ),
            pytest.param(
                lambda it: it.ics.update(user_interface_model="always_on"),
                "out_of_mux, always_on, epoch_start",
                id="always on",
            ),
            pytest.param(
                lambda it: it.ics.update(composition_state="normal"),
                "out_of_mux, popup, normal",
                id="the rest of a menu",
            ),
        ],
    )
    def test_a_composition_that_is_not_that_of_a_pop_up_menu(self, spoil: Any, model: str) -> None:
        carried = Carried()
        spoil(carried)
        text = "clip 00012: one whole pop-up menu, read before the movie starts"
        assert carried.failed() == [f"{text} ({model})"]

    @pytest.mark.parametrize(
        "spoil",
        [
            pytest.param(lambda it: it.ics.update(fully_consumed=False), id="bytes left"),
            pytest.param(lambda it: it.ics.update(data_length_consistent=False), id="its length"),
            pytest.param(lambda it: it.ics.update(first_in_seq=False), id="without its start"),
            pytest.param(lambda it: it.ics.update(last_in_seq=False), id="without its end"),
            pytest.param(lambda it: it.ics["pages"].append(it.page), id="two pages"),
            pytest.param(
                lambda it: it.stream["ig"]["segments"][3].update(truncated=True), id="a cut segment"
            ),
            pytest.param(lambda it: it.stream["ig"]["segments"].pop(), id="no end segment"),
            pytest.param(
                lambda it: it.stream["ig"]["segments"].insert(1, it.stream["ig"]["segments"][0]),
                id="two compositions",
            ),
        ],
    )
    def test_a_menu_that_is_not_whole(self, spoil: Any) -> None:
        carried = Carried()
        spoil(carried)
        assert carried.failed() == [WHOLE]

    @pytest.mark.parametrize(
        "spoil",
        [
            pytest.param(lambda it: it.ics.update(user_timeout_duration=90_000 * 10), id="10 s"),
            pytest.param(lambda it: it.button(1).update(auto_action=True), id="acts by itself"),
            pytest.param(lambda it: it.page.update(uo_mask=forbidding(25)), id="no key closes it"),
            pytest.param(lambda it: it.page.update(uo_mask=forbidding(19)), id="no OK key"),
            pytest.param(lambda it: it.page.update(uo_mask=forbidding(16, 17)), id="no arrow"),
        ],
    )
    def test_a_menu_that_no_key_closes_or_that_closes_by_itself(self, spoil: Any) -> None:
        carried = Carried()
        spoil(carried)
        assert carried.failed() == [STAYS]

    def test_a_page_may_forbid_what_is_not_for_a_menu(self) -> None:
        carried = Carried()
        keys = {*range(14, 21), 24, 25}  # arrows, OK, digits, pop-up
        carried.page["uo_mask"] = forbidding(
            *(number for number in range(64) if number not in keys)
        )
        assert carried.failed() == []


class TestWhenItIsThere:
    @pytest.mark.parametrize(
        "spoil",
        [
            pytest.param(
                lambda it: it.information["sequences"][0]["stc"][0].update(start_45k=26_000),
                id="its clip starts sooner",
            ),
            pytest.param(
                lambda it: it.information["sequences"][0]["stc"][0].update(end_45k=80_000),
                id="its clip ends later",
            ),
            pytest.param(
                lambda it: it.information["sequences"][0]["stc"].append(
                    it.information["sequences"][0]["stc"][0]
                ),
                id="two clocks in its clip",
            ),
            pytest.param(
                lambda it: it.stream["ig"]["segments"][0].update(pts=2 * 27_000 - 1),
                id="shown before",
            ),
            pytest.param(
                lambda it: it.stream["ig"]["segments"][0].update(pts=2 * 72_000), id="shown after"
            ),
            pytest.param(
                lambda it: it.stream["ig"]["segments"][0].update(pts=None), id="never shown"
            ),
        ],
    )
    def test_times_that_are_not_those_of_the_menu(self, spoil: Any) -> None:
        carried = Carried()
        spoil(carried)
        assert carried.failed() == [SPAN]

    @pytest.mark.parametrize("start", [0, 26_999, 387_000, 27_000_000])
    def test_a_menu_at_a_time_that_the_movie_does_not_have(self, start: int) -> None:
        """The files agree with one another, and the menu is there before the movie starts, or
        once it has ended.
        """
        carried = Carried()
        end = start + 45_000
        carried.played.update(in_time=start, out_time=end)
        carried.information["sequences"][0]["stc"][0].update(start_45k=start, end_45k=end)
        carried.stream["ig"]["segments"][0]["pts"] = 2 * start
        assert carried.failed() == [DURING]

    @pytest.mark.parametrize("start", [27_000, 200_000, 386_999])
    def test_any_time_of_the_movie_will_do(self, start: int) -> None:
        carried = Carried()
        carried.played.update(in_time=start, out_time=start + 1)
        carried.information["sequences"][0]["stc"][0].update(start_45k=start, end_45k=start + 1)
        carried.stream["ig"]["segments"][0]["pts"] = 2 * start
        assert carried.failed() == []


class TestItsPage:
    PICTURES = "clip 00012: 5 pictures on the screen, one button each, none on another"
    PARTS = "clip 00012: 2 parts around the buttons, that no key reaches"

    @staticmethod
    def failed(carried: Carried, size: tuple[int, int] = (1920, 1080)) -> list[str]:
        return [text for ok, text in check_page("00012", carried.stream, size) if not ok]

    def test_three_buttons_and_two_parts(self) -> None:
        carried = Carried()
        checks = list(check_page("00012", carried.stream, (1920, 1080)))
        texts = (self.PICTURES, NUMBERS, ARROWS, self.PARTS, NO_RELAY)
        assert checks == [(True, text) for text in texts]
        assert [button["id"] for button in menu_buttons(carried.page)] == [0, 1, 2]

    def test_pictures_that_touch_are_not_one_on_another(self) -> None:
        carried = Carried()
        carried.button(1)["x"] = LEFT + WIDTH  # just at the right of the first one
        assert self.failed(carried) == []
        carried.button(1)["x"] -= 1
        assert self.failed(carried) == [self.PICTURES]

    @pytest.mark.parametrize(
        ("spoil", "size"),
        [
            pytest.param(
                lambda it: it.button(1).update(y=TOP + HEIGHT - 1),
                (1920, 1080),
                id="a button on a part",
            ),
            pytest.param(lambda it: None, (LEFT + 3 * STEP - 1, 1080), id="outside, at the right"),
            pytest.param(lambda it: None, (1920, TOP + HEIGHT + 39), id="outside, at the bottom"),
            pytest.param(
                lambda it: it.stream["ig"]["objects"].pop(4), (1920, 1080), id="no picture"
            ),
            pytest.param(
                lambda it: it.button(1)["activated"].update(start=0xFFFF),
                (1920, 1080),
                id="a state that shows nothing",
            ),
            pytest.param(
                lambda it: it.stream["ig"]["objects"][4].update(w=WIDTH - 1),
                (1920, 1080),
                id="states of two sizes",
            ),
            pytest.param(
                lambda it: it.stream["ig"]["objects"][9].update(rle={"ok": False}),
                (1920, 1080),
                id="a picture that cannot be decoded",
            ),
        ],
    )
    def test_a_page_that_cannot_be_seen_whole(self, spoil: Any, size: tuple[int, int]) -> None:
        carried = Carried()
        spoil(carried)
        assert self.failed(carried, size) == [self.PICTURES]

    def test_a_page_as_large_as_the_picture(self) -> None:
        size = (LEFT + 3 * STEP, TOP + HEIGHT + 40)  # to the last column and the last row
        assert self.failed(Carried(), size) == []

    def test_a_number_given_twice(self) -> None:
        """The commands and the arrows name a button by its number."""
        carried = Carried()
        group = carried.page["bogs"][4]
        group["buttons"][0]["id"] = group["default_valid_button"] = 3  # the part before it
        assert self.failed(carried) == [NUMBERS]

    def test_a_number_key_given_twice(self) -> None:
        carried = Carried()
        carried.button(2)["numeric"] = carried.button(0)["numeric"]
        assert self.failed(carried) == [NUMBERS]

    def test_buttons_in_one_group(self) -> None:
        """A player draws one button of a group at a time: only the menu of a whole group for each
        button shows them all. The arrows from one to the other do not name them any more either.
        """
        carried = Carried()
        second = carried.page["bogs"].pop(1)
        carried.page["bogs"][0]["buttons"] += second["buttons"]
        pictures = self.PICTURES.replace("5 pictures", "4 pictures")
        assert self.failed(carried) == [pictures, ARROWS]

    @pytest.mark.parametrize("number", [0, 3], ids=["of a button", "of a part"])
    def test_an_arrow_that_leads_to_no_button(self, number: int) -> None:
        carried = Carried()
        carried.button(number)["neighbors"].update(up=9)
        assert self.failed(carried) == [ARROWS]

    @pytest.mark.parametrize(
        "spoil",
        [
            pytest.param(lambda group: group.update(default_valid_button=0xFFFF), id="none"),
            pytest.param(lambda group: group.update(default_valid_button=2), id="another's"),
            pytest.param(lambda group: group["buttons"].clear(), id="no button"),
        ],
    )
    def test_a_group_that_shows_nothing(self, spoil: Any) -> None:
        """The button that a group shows as the menu opens is the one that it names."""
        carried = Carried()
        spoil(carried.page["bogs"][4])
        (picture,) = self.failed(carried)
        assert picture.endswith("pictures on the screen, one button each, none on another")

    @pytest.mark.parametrize(
        "spoil",
        [
            pytest.param(lambda it: it.button(3)["commands"].append(JUMP), id="a part that acts"),
            pytest.param(lambda it: it.button(3).update(auto_action=True), id="by itself"),
            pytest.param(
                lambda it: it.button(3)["selected"].update(start=10), id="a part that changes"
            ),
            pytest.param(lambda it: it.button(2)["neighbors"].update(down=4), id="a key leads to"),
            pytest.param(lambda it: it.page.update(default_selected=3), id="selected first"),
            pytest.param(lambda it: it.page.update(default_selected=0xFFFF), id="none selected"),
        ],
    )
    def test_parts_that_are_more_than_what_is_drawn(self, spoil: Any) -> None:
        carried = Carried()
        spoil(carried)
        assert self.failed(carried) == [self.PARTS]

    def test_a_menu_without_a_panel_has_no_part(self) -> None:
        carried = Carried()
        del carried.page["bogs"][3:]
        assert list(check_page("00012", carried.stream, (1920, 1080))) == [
            (True, "clip 00012: 3 pictures on the screen, one button each, none on another"),
            (True, NUMBERS.replace("5 buttons", "3 buttons")),
            (True, ARROWS),
            (True, "clip 00012: 0 parts around the buttons, that no key reaches"),
            (True, NO_RELAY),
        ]


class TestTheRelays:
    """A second button in the group of one that has more to do once it has jumped."""

    PICTURES, PARTS = TestItsPage.PICTURES, TestItsPage.PARTS
    NUMBERS = NUMBERS.replace("5 buttons", "7 buttons")
    RELAYS = "clip 00012: 2 relays, each behind its button, that no key reaches"

    @staticmethod
    def carried() -> Carried:
        """The first button and the last one have a relay each, numbered 5 and 6."""
        return Carried({0: [enable(0), CLOSE], 2: [enable(2), CLOSE]})

    def test_two_buttons_that_have_one(self) -> None:
        carried = self.carried()
        checks = [*check_carried("00001", carried.playlist, carried.disc)]
        checks += check_page("00012", carried.stream, (1920, 1080))
        assert all(ok for ok, _ in checks)
        texts = [self.PICTURES, self.NUMBERS, ARROWS, self.PARTS, self.RELAYS]
        assert [text for _, text in checks[-5:]] == texts
        assert [button["id"] for button in menu_buttons(carried.page)] == [0, 1, 2]

    def test_what_they_run_is_found_by_their_button(self) -> None:
        page = self.carried().page
        assert relays_of(page, 0) == {5: [enable(0), CLOSE]}
        assert relays_of(page, 1) == {}
        assert relays_of(page, 2) == {6: [enable(2), CLOSE]}
        assert relays_of(page, 9) == {}
        page["bogs"][2]["buttons"][1].update(auto_action=False)  # it would wait for a key
        assert relays_of(page, 2) == {}

    @pytest.mark.parametrize(
        "spoil",
        [
            pytest.param(lambda it, relay: relay.update(numeric=7), id="a digit selects it"),
            pytest.param(
                lambda it, relay: it.button(1)["neighbors"].update(right=6), id="an arrow does"
            ),
            pytest.param(lambda it, relay: relay.update(x=relay["x"] + 8), id="elsewhere"),
            pytest.param(lambda it, relay: relay.update(y=relay["y"] + 8), id="lower"),
            pytest.param(
                lambda it, relay: relay["activated"].update(start=0xFFFF, end=0xFFFF),
                id="a button that disappears",
            ),
            pytest.param(
                lambda it, relay: relay["normal"].update(start=1, end=1), id="another picture"
            ),
            pytest.param(
                lambda it, relay: relay["selected"].update(start=6, end=6),
                id="another picture once selected",
            ),
            pytest.param(lambda it, relay: relay["commands"].pop(0), id="its button not put back"),
            pytest.param(lambda it, relay: relay["commands"].pop(), id="a menu that stays"),
            pytest.param(lambda it, relay: relay["commands"].reverse(), id="closed first"),
            pytest.param(lambda it, relay: relay["commands"].insert(1, JUMP), id="more to do"),
        ],
    )
    def test_a_relay_that_is_more_than_that(self, spoil: Any) -> None:
        carried = self.carried()
        spoil(carried, carried.page["bogs"][2]["buttons"][1])
        assert TestItsPage.failed(carried) == [self.RELAYS]

    def test_two_for_the_same_button(self) -> None:
        carried = self.carried()
        group = carried.page["bogs"][2]["buttons"]
        group.append({**group[1], "id": 7, "neighbors": {"up": 1}})
        assert TestItsPage.failed(carried) == [self.RELAYS.replace("2 relays", "3 relays")]

    @pytest.mark.parametrize(
        "number",
        [
            pytest.param(4, id="that of a part"),
            pytest.param(5, id="that of the relay of another button"),
        ],
    )
    def test_one_that_has_the_number_of_another(self, number: int) -> None:
        """What enables it, by that number, may enable the other: nothing says which it is."""
        carried = self.carried()
        carried.page["bogs"][2]["buttons"][1].update(id=number)
        assert self.NUMBERS in TestItsPage.failed(carried)

    def test_an_arrow_that_names_its_button(self) -> None:
        """The format lets an arrow name a button of another group, or the one that it leaves."""
        carried = self.carried()
        carried.page["bogs"][2]["buttons"][1]["neighbors"].update(up=2)
        assert TestItsPage.failed(carried) == [ARROWS]

    def test_a_part_has_none(self) -> None:
        """It has nothing to do: no key selects it."""
        carried = Carried({3: [enable(3), CLOSE]})
        assert TestItsPage.failed(carried) == [self.RELAYS.replace("2 relays", "1 relays")]

    def test_a_button_that_does_not_run_by_itself_is_not_one(self) -> None:
        carried = self.carried()
        carried.page["bogs"][0]["buttons"][1].update(auto_action=False)
        assert TestItsPage.failed(carried) == [self.PICTURES]
