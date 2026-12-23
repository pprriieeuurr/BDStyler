"""A pop-up menu as ``bdparse.read_disc`` returns it, described by hand from the format: what the
tests of its judge (``test_popup.py``) and those of the whole disc (``test_semantics.py``) share.

The movie plays from 0.6 s to 8.6 s on the clock of its clip. Its menu is alone in a clip of its
own, which shows it from the time at which the movie starts: a row of buttons in a panel, and the
two parts of that panel above and below them.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from typing import Any

from bdstyler.diagnostics.bdparse import Command

#: From when to when, each on the clock of its clip (45 kHz): the movie, then its menu.
MOVIE = (27_000, 387_000)
MENU = (27_000, 72_000)
#: A mask of user operations that forbids nothing.
ALLOWED = "0" * 16
#: Buttons of the row: where the first one is, how large they are, from one to the next.
LEFT, TOP, WIDTH, HEIGHT, STEP = 60, 900, 180, 60, 200


def forbidding(*operations: int) -> str:
    """A mask that forbids some operations, numbered from the highest of its 64 bits."""
    return f"{sum(1 << (63 - number) for number in operations):016x}"


def play_popup(playlist: dict[str, Any], clip: str) -> dict[str, Any]:
    """``playlist``, which plays a movie, with the menu of ``clip`` as its pop-up menu."""
    playlist["uo_mask"] = ALLOWED
    for item in playlist["items"]:
        item.update(uo_mask=ALLOWED, in_time=MOVIE[0], out_time=MOVIE[1])
        menu = {"kind": "ig", "entry_type": 2, "subpath": 0, "subclip": 0, "pid": 0x1400}
        item["streams"].append({**menu, "coding": "0x91", "attr": "756e6400"})
    played = {
        "clip": clip,
        "codec": "M2TS",
        "connection_condition": 1,
        "several_clips": False,
        "stc_id": 0,
        "in_time": MENU[0],
        "out_time": MENU[1],
        "sync_item": 0,
        "sync_pts": 0,
    }
    path = {"type": 3, "repeat": False, "length_consistent": True, "items": [played]}
    playlist["subpaths"] = [path]
    return playlist


def _entry(number: int, numeric: int, x: int, y: int, pictures: Sequence[int]) -> dict[str, Any]:
    normal, selected, activated = pictures
    return {
        "id": number,
        "numeric": numeric,
        "auto_action": False,
        "x": x,
        "y": y,
        "neighbors": dict.fromkeys(("up", "down", "left", "right"), number),
        "normal": {"start": normal, "end": normal},
        "selected": {"start": selected, "end": selected},
        "activated": {"start": activated, "end": activated},
        "commands": [],
    }


def menu_clip(
    commands: Sequence[list[Command]], relays: Mapping[int, list[Command]] | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The information and the stream of the clip of a menu whose buttons run ``commands``: each
    has three pictures and the next digit of the remote, and the left and right keys go from one
    to the next. ``relays``: what the relay of a button runs, by the number of the button; the
    relays are numbered after everything else, the two parts of the panel included, and a key that
    does nothing leads each of them to itself.
    """
    count = len(commands)
    buttons = []
    for number, run in enumerate(commands):
        pictures = (3 * number, 3 * number + 1, 3 * number + 2)
        found = _entry(number, number + 1, LEFT + STEP * number, TOP, pictures)
        found["neighbors"].update(left=max(number - 1, 0), right=min(number + 1, count - 1))
        found["commands"] = run
        buttons.append(found)
    sizes: dict[int, tuple[int, int]] = dict.fromkeys(range(3 * count), (WIDTH, HEIGHT))
    for y in (TOP - 40, TOP + HEIGHT):  # the panel, above and below the buttons
        picture = len(sizes)
        sizes[picture] = (STEP * count, 40)
        part = _entry(len(buttons), 0xFFFF, LEFT, y, (picture,) * 3)
        part["neighbors"] = dict.fromkeys(part["neighbors"], 0)
        buttons.append(part)
    groups = [[button] for button in buttons]
    for number, (place, run) in enumerate((relays or {}).items(), len(buttons)):
        relay = copy.deepcopy(buttons[place])
        relay.update(id=number, numeric=0xFFFF, auto_action=True, commands=run)
        ways = relay["neighbors"].items()
        relay["neighbors"] = {way: number if to == place else to for way, to in ways}
        groups[place].append(relay)
    return _information(), _stream(groups, sizes)


def _information() -> dict[str, Any]:
    clock = {"pcr_pid": "0x1001", "start_45k": MENU[0], "end_45k": MENU[1]}
    menu = {"pid": "0x1400", "coding": "0x91", "attr": "756e6400"}
    return {
        "clip_info": {"application_type": 5, "source_packets": 320},
        "sequences": [{"stc": [clock]}],
        "programs": [{"streams": [menu]}],
        "cpi_type": 0,
    }


def _stream(
    groups: Sequence[list[dict[str, Any]]], sizes: Mapping[int, tuple[int, int]]
) -> dict[str, Any]:
    times = [
        ("ICS", 2 * MENU[0]),
        ("PDS", 50_000),
        *[("ODS", 51_000)] * len(sizes),
        ("END", 53_000),
    ]
    page = {
        "uo_mask": ALLOWED,
        "default_selected": 0,
        "bogs": [{"default_valid_button": group[0]["id"], "buttons": group} for group in groups],
    }
    return {
        "source_packets": 320,
        "aligned": True,
        "sync_errors": 0,
        "ats_regressions": 0,
        "pat_crc_ok": True,
        "pmt": {"crc_ok": True, "streams": [{"type": "0x91", "pid": "0x1400"}]},
        "video_pid": None,
        "keyframes": [],
        "ig_pid": "0x1400",
        "ig": {
            "segments": [{"name": name, "pts": pts, "truncated": False} for name, pts in times],
            "ics": {
                "width": 1920,
                "height": 1080,
                "frame_rate_code": 1,
                "composition_state": "epoch_start",
                "first_in_seq": True,
                "last_in_seq": True,
                "data_length_consistent": True,
                "fully_consumed": True,
                "stream_model": "out_of_mux",
                "user_interface_model": "popup",
                "user_timeout_duration": 0,
                "pages": [page],
            },
            "objects": {
                number: {"w": width, "h": height, "rle": {"ok": True}}
                for number, (width, height) in sizes.items()
            },
            "palettes": [{"id": 0, "version": 0, "entries": 9, "max_index": 8}],
        },
    }
