"""The pop-up menu of a movie as a disc carries it: is it where a player looks for it, and whole?

A PlayList names it twice: a sub-path of type 3 plays its clip, and an entry of the stream table of
each play item points to the IG stream of that clip. The clip has nothing but the menu, which the
player reads before the movie starts: its composition says so ("out of the multiplex"), and that it
waits for the pop-up key.

A pop-up menu has no picture behind it but the movie. What is drawn around its buttons (a panel, a
caption) is carried by buttons too, that no key reaches and that do nothing: the *parts*. The
buttons of the menu are the others.

A set-top player runs nothing of a button after the command that goes to a chapter, nor after the
one that closes the menu. A button that does both therefore has a *relay*: a second button in its
group, which it enables before it jumps, and which runs by itself once the jump is made. The relay
puts its button back, then closes the menu.

Written from the format, not from the writer (:mod:`bdstyler.bdmv.popup_clip`,
:mod:`bdstyler.bdmv.popup_stream`), so that a mistake of the writer is not repeated here. What the
buttons do is judged with the rest of the disc (:mod:`.semantics`).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from itertools import combinations
from typing import Any

from bdstyler.diagnostics.bdparse import Command, immediate_operands

__all__ = [
    "MENU_CLIP",
    "check_carried",
    "check_page",
    "forbids_the_key",
    "menu_buttons",
    "menu_clip_of",
    "relays_of",
]

#: Application type of a clip that a sub-path plays for a menu: such a clip has no video.
MENU_CLIP = 5
_SUBPATH = 3  # type of the sub-path of a menu
_BY_SUBPATH = 2  # type of the entry of a stream carried by the clip of a sub-path
_IG_PID = 0x1400
_IG_CODING = "0x91"
#: In a mask of user operations (64 bits, the first one is the highest): the pop-up key does not
#: show the menu (bit 24), or does not close it (25).
_POPUP_KEY = 3 << (63 - 25)
#: The same mask, for a page: the keys that a menu needs, the arrows, the digits and OK (14 to 20).
_MENU_KEYS = 0x7F << (63 - 20) | _POPUP_KEY
_NO_NUMBER = 0xFFFF  # numeric value of a button that the number keys do not select
_STATES = ("normal", "selected", "activated")


def menu_clip_of(playlist: Mapping[str, Any]) -> str | None:
    """The clip of the pop-up menu of a PlayList (:func:`.bdparse.parse_mpls`); ``None``: none."""
    for path in playlist.get("subpaths", ()):
        if path["type"] == _SUBPATH and path["items"]:
            clip: str = path["items"][0]["clip"]
            return clip
    return None


def forbids_the_key(playlist: Mapping[str, Any]) -> bool:
    """Whether a PlayList, or one of its items, tells the player to ignore the pop-up key."""
    masks = [playlist["uo_mask"], *(item["uo_mask"] for item in playlist["items"])]
    return any(int(mask, 16) & _POPUP_KEY for mask in masks)


def check_carried(
    name: str, playlist: Mapping[str, Any], disc: Mapping[str, Any]
) -> Iterator[tuple[bool, str]]:
    """Whether the PlayList ``name`` gives a player its pop-up menu, and the clip has it whole."""
    paths = playlist["subpaths"]
    streams = [
        [stream for stream in item["streams"] if stream["kind"] == "ig"]
        for item in playlist["items"]
    ]
    named = (
        len(paths) == 1
        and paths[0]["type"] == _SUBPATH
        and not paths[0]["repeat"]
        and paths[0]["length_consistent"]
        and len(paths[0]["items"]) == 1
        and _alone(paths[0]["items"][0])
        and all(
            len(found) == 1
            and found[0]["entry_type"] == _BY_SUBPATH
            and (found[0]["subpath"], found[0]["subclip"], found[0]["pid"]) == (0, 0, _IG_PID)
            for found in streams
        )
    )
    clip = menu_clip_of(playlist)
    yield named, f"PlayList {name}: its pop-up menu is the IG stream of a sub-path (clip {clip})"
    if not named or clip is None:
        return
    yield not forbids_the_key(playlist), f"PlayList {name}: lets the pop-up key work"
    info, stream = disc["clips"].get(clip), disc["streams"].get(clip)
    if info is None or stream is None or "ics" not in (stream.get("ig") or {}):
        yield False, f"PlayList {name}: clip {clip} has the pop-up menu"
        return
    declared = [each for program in info["programs"] for each in program["streams"]]
    listed = (stream.get("pmt") or {}).get("streams", [])
    menu = [(_IG_CODING, _IG_PID)]
    alone = [(each["coding"], int(each["pid"], 16)) for each in declared] == menu
    alone = alone and [(each["type"], int(each["pid"], 16)) for each in listed] == menu
    yield alone, f"clip {clip}: its tables name the IG stream of the menu, and nothing else"
    ics = stream["ig"]["ics"]
    segments = stream["ig"]["segments"]
    model = (ics["stream_model"], ics["user_interface_model"], ics["composition_state"])
    whole = (
        ics["fully_consumed"]
        and ics["data_length_consistent"]
        and ics["first_in_seq"]
        and ics["last_in_seq"]
        and len(ics["pages"]) == 1
        and not any(segment["truncated"] for segment in segments)
        and [segment["name"] for segment in segments].count("ICS") == 1
        and segments[-1]["name"] == "END"
    )
    yield (
        model == ("out_of_mux", "popup", "epoch_start") and whole,
        f"clip {clip}: one whole pop-up menu, read before the movie starts ({', '.join(model)})",
    )
    waits = not ics["user_timeout_duration"] and not any(
        int(page["uo_mask"], 16) & _MENU_KEYS
        or any(button["auto_action"] for button in menu_buttons(page))
        for page in ics["pages"]
    )
    yield waits, f"clip {clip}: the menu stays on the screen until a key closes it"
    item = paths[0]["items"][0]
    start, end = item["in_time"], item["out_time"]
    clocks = [stc for sequence in info["sequences"] for stc in sequence["stc"]]
    shown = next((segment["pts"] for segment in segments if segment["name"] == "ICS"), None)
    yield (
        len(clocks) == 1
        and (clocks[0]["start_45k"], clocks[0]["end_45k"]) == (start, end)
        and shown is not None
        and start * 2 <= shown < end * 2,
        f"PlayList {name}: plays clip {clip} from {start} to {end}, where its menu is",
    )
    # Its clock is its own, but no disc is known where it is not a time of the movie: on the one
    # of the trade whose times were read, the menu starts with it.
    yield (
        any(each["in_time"] <= start < each["out_time"] for each in playlist["items"]),
        f"PlayList {name}: the menu of clip {clip} is there at a time of the movie",
    )


def _alone(item: Mapping[str, Any]) -> bool:
    """Whether an item of the sub-path plays one clip that nothing ties to the movie."""
    return (
        item["codec"] == "M2TS"
        and item["connection_condition"] == 1
        and not item["several_clips"]
        and (item["stc_id"], item["sync_item"], item["sync_pts"]) == (0, 0, 0)
    )


def menu_buttons(page: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The buttons of a page that a key reaches: all but the parts of what is drawn around, and the
    relays.
    """
    buttons = [button for group in page["bogs"] for button in group["buttons"]]
    return [button for button in buttons if button["numeric"] != _NO_NUMBER]


def relays_of(page: Mapping[str, Any], number: int) -> dict[int, list[Command]]:
    """What the relays of the button ``number`` run, by their own numbers: the buttons of its group
    that run by themselves. One of another group would not be selected as it is enabled.
    """
    for group in page["bogs"]:
        others = [button for button in group["buttons"] if button["id"] != number]
        if len(others) < len(group["buttons"]):
            return {other["id"]: other["commands"] for other in others if other["auto_action"]}
    return {}


def check_page(
    clip: str, stream: Mapping[str, Any], size: tuple[int, int]
) -> Iterator[tuple[bool, str]]:
    """Whether everything of the page of a pop-up menu can be on the screen at the same time, in a
    picture of ``size``, no button can be taken for another, its arrows lead where the format lets
    them, its parts are only there to be seen, and its relays to close it.
    """
    page, objects = stream["ig"]["ics"]["pages"][0], stream["ig"]["objects"]
    # a player shows one button of each group: the first, the others being its relays
    buttons = [group["buttons"][0] for group in page["bogs"] if group["buttons"]]
    behind = [
        (group["buttons"][0], other) for group in page["bogs"] for other in group["buttons"][1:]
    ]
    relays = [(button, other) for button, other in behind if other["auto_action"]]
    shown = [group["default_valid_button"] for group in page["bogs"]]
    alone = [button["id"] for button in buttons] == shown and len(relays) == len(behind)
    rects = [_rect(button, objects) for button in buttons]
    placed = [rect for rect in rects if rect is not None]
    inside = all(right <= size[0] and bottom <= size[1] for _, _, right, bottom in placed)
    apart = not any(_overlap(one, other) for one, other in combinations(placed, 2))
    yield (
        alone and len(placed) == len(buttons) and inside and apart,
        f"clip {clip}: {len(buttons)} pictures on the screen, one button each, none on another",
    )
    # a command names a button by its number, over the whole page: the relays and the parts count
    numbers = [button["id"] for group in page["bogs"] for button in group["buttons"]]
    keys = [button["numeric"] for button in menu_buttons(page)]
    yield (
        len(set(numbers)) == len(numbers) and len(set(keys)) == len(keys),
        f"clip {clip}: {len(numbers)} buttons, no number and no number key given twice",
    )
    homes = {
        button["id"]: place
        for place, group in enumerate(page["bogs"])
        for button in group["buttons"]
    }
    yield (
        all(
            to == button["id"] or homes.get(to, place) != place
            for place, group in enumerate(page["bogs"])
            for button in group["buttons"]
            for to in _targets(button)
        ),
        f"clip {clip}: each arrow leads to a button of another group, or nowhere",
    )
    reached = {button["id"] for button in menu_buttons(page)}
    parts = [button for button in buttons if button["id"] not in reached]
    led = {to for button in buttons if button["id"] in reached for to in _targets(button)}
    hidden = {relay["id"] for _, relay in relays}
    idle = all(
        not part["commands"]
        and not part["auto_action"]
        and len({part[state]["start"] for state in _STATES}) == 1
        for part in parts
    )
    seen_only = {part["id"] for part in parts}
    yield (
        idle and not led & seen_only and page["default_selected"] in reached,
        f"clip {clip}: {len(parts)} parts around the buttons, that no key reaches",
    )
    unseen = all(
        relay["numeric"] == _NO_NUMBER
        and button["id"] in reached
        and all(relay[look] == button[look] for look in ("x", "y", *_STATES))
        for button, relay in relays
    )
    close = all(
        [immediate_operands(command)[:2] for command in relay["commands"]]
        == [("ENABLE_BUTTON", button["id"]), ("POPUP_OFF", None)]
        for button, relay in relays
    )
    alone = len({button["id"] for button, _ in relays}) == len(relays)  # one for each at most
    yield (
        unseen and close and alone and not led & hidden,
        f"clip {clip}: {len(relays)} relays, each behind its button, that no key reaches",
    )


def _targets(button: Mapping[str, Any]) -> Sequence[int]:
    return tuple(button["neighbors"].values())


def _rect(
    button: Mapping[str, Any], objects: Mapping[int, Mapping[str, Any]]
) -> tuple[int, int, int, int] | None:
    """Left, top, right and bottom of a button on the screen; ``None`` if a state has no picture
    that can be decoded, or not the size of the others.
    """
    found = [objects.get(button[state]["start"]) for state in _STATES]
    sizes = {(each["w"], each["h"]) for each in found if each is not None and each["rle"]["ok"]}
    if None in found or len(sizes) != 1:
        return None
    ((width, height),) = sizes
    x, y = button["x"], button["y"]
    return x, y, x + width, y + height


def _overlap(one: tuple[int, int, int, int], other: tuple[int, int, int, int]) -> bool:
    return one[0] < other[2] and other[0] < one[2] and one[1] < other[3] and other[1] < one[3]
