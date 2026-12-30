"""The semantic judge on a disc described by hand: everything passes, then each fault is named.

The disc is the dictionary that ``bdparse.read_disc`` would return for a small disc: one movie of
two chapters with subtitles, one menu of two buttons. Each test spoils one detail and checks that
the judge names it, and only it.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from typing import Any

import pytest

from bdstyler.diagnostics.audio_types import ExpectedSound
from bdstyler.diagnostics.bdparse import Command
from bdstyler.diagnostics.semantics import (
    ExpectedButton,
    ExpectedDisc,
    ExpectedMenu,
    ExpectedTitle,
    _Judge,
    check_disc,
    check_files,
    failures,
)

from .audio_types_support import stream_entries
from .popup_support import HEIGHT, LEFT, STEP, TOP, WIDTH, forbidding, menu_clip, play_popup


# HDMV commands, written from hdmv_insn.h (see test_bdparse.py)
def jump_title(number: int) -> Command:
    return (0x21810000, number, 0)


def jump_object(number: int) -> Command:
    return (0x21800000, number, 0)


def goto(command: int) -> Command:
    return (0x20810000, command, 0)


def play_pl(number: int) -> Command:
    return (0x22800000, number, 0)


def play_pl_mark(playlist: int, mark: int) -> Command:
    return (0x42C20000, playlist, mark)


def link_mark(mark: int) -> Command:
    return (0x22850000, mark, 0)


def set_stream(
    *, audio: int | None = None, subtitle: int | None = None, shown: bool = False
) -> Command:
    dst = 0x80000000 | audio << 16 if audio else 0
    if subtitle:
        dst |= 0xC000 | subtitle
    if shown:  # whatever they are
        dst |= 0x4000
    return (0x51C00001, dst, 0)


def move(register: int, value: int) -> Command:
    return (0x50400001, register, value)


def set_button(number: int) -> Command:
    return (0x51C00003, 0x80000000 | number, 0)


def enable_button(number: int) -> Command:
    return (0x31800004, number, 0)


def disable_button(number: int) -> Command:
    return (0x31800005, number, 0)


def if_equal(register: int, value: int) -> Command:
    return (0x48400200, register, value)


def if_at_least(register: int, value: int) -> Command:
    return (0x48400400, register, value)


#: Closes the pop-up menu.
POPUP_OFF: Command = (0x11000007, 0, 0)
#: Ends the commands that it is one of.
BREAK: Command = (0x00020000, 0, 0)
#: Go to the first play item of the PlayList that plays, and to the title 2, to come back after it.
LINK_ITEM: Command = (0x22840000, 0, 0)
CALL_TITLE: Command = (0x21830000, 2, 0)
#: Whether the player shows the subtitles: the highest bit of its register 2.
IF_SHOWN: Command = (0x48400400, 0x80000002, 0x80000000)
IF_HIDDEN: Command = (0x48400700, 0x80000002, 0x80000000)


#: The registers a disc of BDStyler uses: whether the button chose the tracks, and the subtitles
#: kept (``OFF`` for none). The judge does not know them.
CHOSE, KEPT, OFF = 5, 100, 0xFFFF
#: The register that holds the chapter to start a movie at (``bdmv.chapter_jumps``).
CHAPTER = 103
#: The register that keeps the sound chosen (``bdmv.stream_memory``).
SOUND = 102


def start(default: Command, *kept: tuple[int, Command]) -> list[Command]:
    """The commands a movie starts with: its own subtitles, unless the button chose the tracks,
    then those kept, one per choice that a button of the disc makes.
    """
    commands = [if_equal(CHOSE, 0), default, move(CHOSE, 0)]
    for value, setting in kept:
        commands += [if_equal(KEPT, value), setting]
    return commands


START = start(set_stream(subtitle=0), (1, set_stream(subtitle=1)))


def branched(own: Command, chosen: Command, *, track: int = 2) -> list[Command]:
    """An object whose ``chosen`` command plays the copy that lists the kept track ``track``
    first, and ``own`` its PlayList, then goes on at its end.
    """
    return [
        if_equal(KEPT, track), goto(6),
        set_stream(subtitle=0), move(CHOSE, 0), own, goto(8),
        set_stream(subtitle=1), chosen,
    ]  # fmt: skip


EXPECTED = ExpectedDisc(
    titles=(
        ExpectedTitle(
            name="Film", chapters=2, audio=1, subtitles=1, default_subtitle=None, end="menu:m1"
        ),
    ),
    menus=(
        ExpectedMenu(
            id="m1",
            name="Main",
            default="play",
            buttons=(
                ExpectedButton(
                    id="play", label="Play", x=100, y=200, width=400, height=80,
                    jump="title:1", subtitle=1, neighbors={"down": "scene"},
                ),
                ExpectedButton(
                    id="scene", label="Scene 2", x=100, y=320, width=400, height=80,
                    jump="chapter:1:2", audio=1, neighbors={"up": "play"},
                ),
            ),
        ),
    ),
    first_play="menu:m1",
    top_menu="menu:m1",
)  # fmt: skip


def button(
    number: int, y: int, neighbors: dict[str, int], commands: list[Command]
) -> dict[str, Any]:
    return {
        "id": number,
        "x": 100,
        "y": y,
        "normal": {"start": 3 * number},
        "selected": {"start": 3 * number + 1},
        "activated": {"start": 3 * number + 2},
        "neighbors": {"up": number, "down": number, "left": number, "right": number} | neighbors,
        "commands": commands,
    }


def clip(keyframes: list[tuple[int, int]], packets: int, **extra: Any) -> dict[str, Any]:
    return {
        "keyframes": list(keyframes),  # a test that spoils them spoils only its own disc
        "source_packets": packets,
        "aligned": True,
        "sync_errors": 0,
        "pat_crc_ok": True,
        "pmt": {"crc_ok": True},
        "ats_regressions": 0,
        **extra,
    }


def clip_info(keyframes: list[tuple[int, int]], packets: int) -> dict[str, Any]:
    # "fine" entries: 11 bits of the PTS (from bit 9), then 17 bits of the packet number
    fine = [((pts >> 9) & 0x7FF) << 17 | spn & 0x1FFFF for pts, spn in keyframes]
    return {"ep_map": [{"fine": fine}], "clip_info": {"source_packets": packets}}


#: PID of the first sound and subtitle tracks of a movie, as BDStyler multiplexes them.
PIDS = {"audio": 0x1100, "pg": 0x1200}


def playlist(clip_name: str, kinds: list[str], marks: int, still_mode: int = 0) -> dict[str, Any]:
    return {
        "playlist_length_consistent": True,
        "marks_length_consistent": True,
        "items": [
            {
                "clip": clip_name,
                "still_mode": still_mode,
                "stn_length_consistent": True,
                "streams": [
                    {"kind": kind, "pid": PIDS[kind] + kinds[:k].count(kind)}
                    if kind in PIDS
                    else {"kind": kind}
                    for k, kind in enumerate(kinds)
                ],
            }
        ],
        "marks": [{"time": 0}] * marks,
    }


FILM_KEYS = [(126_000, 0), (346_000, 1_400)]
MENU_KEYS = [(126_000, 0)]
#: The check of the palette of the menu's buttons, whose entries end at ``last``.
PALETTE = (
    "clip 00002: palette 0 of the buttons defines entries up to {last} "
    "(expected: 254 at most, 255 stays transparent)"
)


def coherent_disc() -> dict[str, Any]:
    menu_buttons = [
        button(
            0,
            200,
            {"down": 1},
            [set_stream(subtitle=1), move(KEPT, 1), move(CHOSE, 1), jump_title(1)],
        ),
        button(1, 320, {"up": 0}, [set_stream(audio=1), jump_object(4)]),
    ]
    return {
        "index": {
            "length_field_consistent": True,
            "first_playback": {"movie_object": 2},
            "top_menu": {"movie_object": 3},
            "titles": [
                {"playback": "movie", "movie_object": 0},
                {"playback": "interactive", "movie_object": 1},
            ],
        },
        "mobj": {
            "length_field_consistent": True,
            "objects": [
                {"commands": [*START, play_pl(1), jump_title(2)]},
                {"commands": [play_pl(2)]},
                {"commands": [jump_title(2)]},
                {"commands": [jump_title(2)]},
                {"commands": [*START, play_pl_mark(1, 1), jump_title(2)]},
            ],
        },
        "playlists": {
            "00001": playlist("00001", ["video", "audio", "pg"], marks=2),
            "00002": playlist("00002", ["video", "ig"], marks=1, still_mode=2),
        },
        "clips": {"00001": clip_info(FILM_KEYS, 2_000), "00002": clip_info(MENU_KEYS, 300)},
        "streams": {
            "00001": clip(FILM_KEYS, 2_000),
            "00002": clip(
                MENU_KEYS,
                300,
                ig_pid="0x1400",
                ig={
                    "ics": {
                        "width": 1920,
                        "height": 1080,
                        "fully_consumed": True,
                        "pages": [{"default_selected": 0, "bogs": [{"buttons": menu_buttons}]}],
                    },
                    "objects": {
                        number: {"w": 400, "h": 80, "rle": {"ok": True}} for number in range(6)
                    },
                    "palettes": [{"id": 0, "version": 0, "entries": 255, "max_index": 254}],
                },
            ),
        },
        "backup_identical": {"index.bdmv": True, "MovieObject.bdmv": True},
    }


def judged(disc: dict[str, Any], expected: ExpectedDisc = EXPECTED) -> list[str]:
    return failures(check_disc(expected, disc))


def menu_button(disc: dict[str, Any], number: int) -> dict[str, Any]:
    page = disc["streams"]["00002"]["ig"]["ics"]["pages"][0]
    found: dict[str, Any] = page["bogs"][0]["buttons"][number]
    return found


def test_a_coherent_disc_passes_every_check() -> None:
    checks = check_disc(EXPECTED, coherent_disc())
    assert failures(checks) == []
    assert len(checks) > 50  # each check is named, the list tells what was verified
    texts = [check.text for check in checks]
    assert "menu Main / 'Scene 2': chapter 2 of title 1 -> PLAY_PL_PM (1, 2) (expected (1, 2))" in (
        texts
    )
    assert "title 1: starts with the subtitles off" in texts
    assert "menu Main / 'Play': subtitle track 1 kept by the movies" in texts


@pytest.mark.parametrize(
    ("spoil", "failure"),
    [
        (
            lambda disc: menu_button(disc, 0)["commands"].__setitem__(3, jump_title(2)),
            "menu Main / 'Play': -> title 2 (expected 1)",
        ),
        (
            lambda disc: menu_button(disc, 0)["neighbors"].__setitem__("down", 0),
            "menu Main / 'Play': neighbors {'up': 0, 'down': 0, 'left': 0, 'right': 0}",
        ),
        (
            lambda disc: menu_button(disc, 1).__setitem__("y", 330),
            "menu Main / 'Scene 2': position (100, 330)",
        ),
        (
            lambda disc: disc["mobj"]["objects"][4]["commands"].__setitem__(5, play_pl_mark(1, 0)),
            "menu Main / 'Scene 2': chapter 2 of title 1 -> PLAY_PL_PM (1, 1) (expected (1, 2))",
        ),
        (
            lambda disc: menu_button(disc, 1)["commands"].__setitem__(0, set_stream(audio=2)),
            "menu Main / 'Scene 2': audio setting 2 (expected 1)",
        ),
        (
            lambda disc: menu_button(disc, 0)["commands"].__setitem__(0, set_stream(subtitle=0)),
            "menu Main / 'Play': subtitle setting None (expected 1)",
        ),
        (
            lambda disc: disc["streams"]["00002"]["ig"]["objects"][4].__setitem__("w", 399),
            "menu Main / 'Scene 2': selected object 4 of (399, 80), decodable",
        ),
        (
            lambda disc: disc["streams"]["00002"]["ig"]["ics"]["pages"][0].__setitem__(
                "default_selected", 1
            ),
            "menu Main: default button 1 (expected 0)",
        ),
        (
            lambda disc: disc["playlists"]["00002"]["items"][0].__setitem__("still_mode", 0),
            "menu Main: picture held forever (still_mode=2)",
        ),
        (
            lambda disc: disc["playlists"]["00001"]["marks"].pop(),
            "title 1: 1 chapter marks (expected 2)",
        ),
        (
            lambda disc: disc["mobj"]["objects"][0]["commands"].pop(),
            "title 1: end: -> title None (expected 2)",
        ),
        (
            lambda disc: disc["mobj"]["objects"][0]["commands"].pop(1),  # its own subtitles
            "title 1: starts with the subtitles off",
        ),
        (
            lambda disc: menu_button(disc, 0)["commands"].__setitem__(1, move(101, 1)),
            "menu Main / 'Play': subtitle track 1 kept by the movies (wrong in title 1)",
        ),
        (
            lambda disc: disc["mobj"]["objects"][0]["commands"].__delitem__(slice(3, 5)),
            "menu Main / 'Play': subtitle track 1 kept by the movies (wrong in title 1)",
        ),
        (
            lambda disc: disc["mobj"]["objects"][2]["commands"].__setitem__(0, jump_title(1)),
            "First Playback: -> title 1 (expected 2)",
        ),
        (
            lambda disc: disc["index"]["titles"][1].__setitem__("playback", "movie"),
            "title 2 (menu Main): 'interactive' playback",
        ),
        (
            lambda disc: disc["streams"]["00001"]["keyframes"].pop(),
            "clip 00001: EP table (2 entries) == real keyframes (1)",
        ),
        (
            lambda disc: disc["streams"]["00001"].__setitem__("ats_regressions", 3),
            "clip 00001: arrival times never go back",
        ),
        (
            lambda disc: disc["backup_identical"].__setitem__("MovieObject.bdmv", False),
            "BACKUP/MovieObject.bdmv identical to MovieObject.bdmv",
        ),
    ],
)
def test_each_fault_is_named(spoil: Any, failure: str) -> None:
    disc = coherent_disc()
    spoil(disc)
    assert judged(disc) == [failure]


def test_subtitles_turned_off_and_a_title_that_starts_with_its_own() -> None:
    disc = coherent_disc()
    menu_button(disc, 0)["commands"][:2] = [set_stream(), move(KEPT, OFF)]  # no subtitle: off
    own = start(set_stream(subtitle=1), (OFF, set_stream()))
    disc["mobj"]["objects"][0]["commands"][:-2] = own
    expected = ExpectedDisc(
        titles=(
            ExpectedTitle(
                name="Film", chapters=2, audio=1, subtitles=1, default_subtitle=1, end="menu:m1"
            ),
        ),
        menus=(
            ExpectedMenu(id="m1", name="Main", default="play", buttons=(
                ExpectedButton(
                    id="play", label="Play", x=100, y=200, width=400, height=80,
                    jump="title:1", subtitle=0, neighbors={"down": "scene"},
                ),
                EXPECTED.menus[0].buttons[1],
            )),
        ),
        first_play="menu:m1",
        top_menu="menu:m1",
    )  # fmt: skip
    checks = check_disc(expected, disc)
    assert failures(checks) == []
    assert "menu Main / 'Play': subtitles off kept by the movies" in [c.text for c in checks]


def declare_video(disc: dict[str, Any], video_format: int, rate: int) -> dict[str, Any]:
    """``disc`` with the video format said where a disc of a format other than 1080 says it:
    the application info of the index, the clips, the PlayLists and the menu.
    """
    attribute = f"{video_format << 4 | rate:02x}30"
    disc["index"]["app_info"] = {"video_format": video_format, "frame_rate": rate}
    for found in disc["clips"].values():
        found["programs"] = [{"streams": [{"pid": "0x1011", "coding": "0x1B", "attr": attribute}]}]
    for found in disc["playlists"].values():
        for stream in found["items"][0]["streams"]:
            if stream["kind"] == "video":
                stream.update(coding="0x1B", attr=attribute + "0000")
    disc["streams"]["00002"]["ig"]["ics"]["frame_rate_code"] = rate
    return disc


class TestVideoFormat:
    """The format of the picture is judged for a disc whose plan says one (720, EXPERIMENTAL),
    and not for the others: the checks of a 1080 disc are the ones they have always been.
    """

    EXPECTED = dataclasses.replace(EXPECTED, video=(5, 6))

    def test_a_disc_that_says_its_format_passes_and_each_place_is_checked(self) -> None:
        before = check_disc(EXPECTED, coherent_disc())
        checks = check_disc(self.EXPECTED, declare_video(coherent_disc(), 5, 6))
        assert failures(checks) == []
        added = [check.text for check in checks if check.text not in [c.text for c in before]]
        assert [text.split(":")[0] for text in added] == [
            "index.bdmv",
            "clip 00001",
            "clip 00002",
            "00001.mpls",
            "00002.mpls",
            "clip 00002",
        ]
        assert "index.bdmv: video format 5 rate 6 (expected format 5 rate 6)" in added
        assert "clip 00002: menu frame rate code 6 (expected 6)" in added

    def test_the_checks_come_after_those_of_the_index_and_before_those_of_the_titles(self) -> None:
        texts = [c.text for c in check_disc(self.EXPECTED, declare_video(coherent_disc(), 5, 6))]
        video = texts.index("index.bdmv: video format 5 rate 6 (expected format 5 rate 6)")
        index, titles = "Top Menu: -> title 2 (expected 2)", "title 1: object 0 plays a PlayList"
        assert texts.index(index) < video < texts.index(titles)

    @pytest.mark.parametrize(
        ("spoil", "failure"),
        [
            (
                lambda disc: disc["index"]["app_info"].update(video_format=6),
                "index.bdmv: video format 6 rate 6 (expected format 5 rate 6)",
            ),
            (
                lambda disc: disc["clips"]["00001"]["programs"][0]["streams"][0].update(
                    attr="5130"
                ),
                "clip 00001: video attributes format 5 rate 1 (expected format 5 rate 6)",
            ),
            (
                lambda disc: disc["playlists"]["00002"]["items"][0]["streams"][0].update(
                    attr="4600"
                ),
                "00002.mpls: video attributes format 4 rate 6 (expected format 5 rate 6)",
            ),
            (
                lambda disc: disc["streams"]["00002"]["ig"]["ics"].update(frame_rate_code=3),
                "clip 00002: menu frame rate code 3 (expected 6)",
            ),
        ],
        ids=["index", "clip", "playlist", "menu"],
    )
    def test_each_place_that_says_another_format_is_named(self, spoil: Any, failure: str) -> None:
        disc = declare_video(coherent_disc(), 5, 6)
        spoil(disc)
        assert judged(disc, self.EXPECTED) == [failure]

    def test_a_disc_that_says_nothing_fails_everywhere_it_should_say_it(self) -> None:
        assert [text.split(":")[0] for text in judged(coherent_disc(), self.EXPECTED)] == [
            "index.bdmv",
            "clip 00001",
            "clip 00002",
            "00001.mpls",
            "00002.mpls",
            "clip 00002",  # the frame rate code of the menu
        ]

    def test_a_rate_without_a_code_fails_in_one_check(self) -> None:
        expected = dataclasses.replace(self.EXPECTED, video=(5, None))
        assert judged(declare_video(coherent_disc(), 5, 6), expected) == [
            "video format: the frame rate of the project is not one of the 720 format's"
        ]

    def test_a_disc_whose_plan_says_no_format_has_the_checks_it_always_had(self) -> None:
        plain = [check.text for check in check_disc(EXPECTED, coherent_disc())]
        declared = declare_video(coherent_disc(), 5, 6)
        assert EXPECTED.video is None
        assert [check.text for check in check_disc(EXPECTED, declared)] == plain
        assert not any("video" in text for text in plain)


def declare_sounds(disc: dict[str, Any], tracks: list[tuple[int, int]]) -> dict[str, Any]:
    """``disc`` whose movie declares the sound ``tracks`` in the PlayList, the clip information and
    the PMT of its clip, as a movie that keeps a DTS track or writes LPCM does.
    """
    mpls, clpi, pmt = stream_entries(tracks)
    streams = disc["playlists"]["00001"]["items"][0]["streams"]
    first = next(k for k, stream in enumerate(streams) if stream["kind"] == "audio")
    streams[first : first + 1] = mpls
    disc["clips"]["00001"]["programs"] = [{"streams": clpi}]
    disc["streams"]["00001"]["pmt"] = {"crc_ok": True, "streams": pmt}
    return disc


class TestSoundTypes:
    """The coding types of the sound tracks are judged for a movie whose plan keeps a DTS track or
    writes LPCM (EXPERIMENTAL), and for no other: the checks of an AC-3 disc are the ones they
    have always been.
    """

    TRACKS = [(0x82, 0x61)]
    SOUNDS = (ExpectedSound(coding=0x82, audio_format=6, rate_code=1),)
    FILM = dataclasses.replace(EXPECTED.titles[0], audio=1, sounds=SOUNDS)
    EXPECTED = dataclasses.replace(EXPECTED, titles=(FILM,))

    def test_a_movie_that_declares_its_sound_passes_with_three_more_checks_of_its_own(self) -> None:
        before = [c.text for c in check_disc(EXPECTED, coherent_disc())]
        checks = check_disc(self.EXPECTED, declare_sounds(coherent_disc(), self.TRACKS))
        assert failures(checks) == []
        added = [check.text for check in checks if check.text not in before]
        assert [text.split(": sound tracks")[0] for text in added] == [
            "title 1: MPLS",
            "title 1: clip 00001 CLPI",
            "title 1: clip 00001 PMT",
        ]

    def test_they_come_after_the_counts_of_the_tracks_of_the_same_movie(self) -> None:
        checks = check_disc(self.EXPECTED, declare_sounds(coherent_disc(), self.TRACKS))
        texts = [check.text for check in checks]
        subtitles = texts.index("title 1: 1 subtitle track(s) in the MPLS (expected 1)")
        sound = next(k for k, text in enumerate(texts) if "title 1: MPLS: sound" in text)
        assert sound == subtitles + 1 and "clip 00001 PMT: sound" in texts[sound + 2]

    @pytest.mark.parametrize(
        ("spoil", "place"),
        [
            (lambda d: d["streams"]["00001"]["pmt"]["streams"][0].update(type="0x86"), "PMT"),
            (
                lambda d: d["clips"]["00001"]["programs"][0]["streams"][0].update(coding="0x80"),
                "CLPI",
            ),
            (lambda d: d["playlists"]["00001"]["items"][0]["streams"][1].update(attr="31"), "MPLS"),
        ],
        ids=["pmt", "clpi", "mpls"],
    )
    def test_each_place_that_declares_another_sound_is_named(self, spoil: Any, place: str) -> None:
        disc = declare_sounds(coherent_disc(), self.TRACKS)
        spoil(disc)
        [text] = judged(disc, self.EXPECTED)
        assert f" {place}: sound tracks" in text

    def test_a_movie_that_is_not_judged_has_the_checks_it_always_had(self) -> None:
        plain = [check.text for check in check_disc(EXPECTED, coherent_disc())]
        declared = declare_sounds(coherent_disc(), self.TRACKS)
        assert EXPECTED.titles[0].sounds == ()
        assert [check.text for check in check_disc(EXPECTED, declared)] == plain
        assert not any("sound tracks" in text for text in plain)

    def test_only_a_movie_is_judged_never_a_menu(self) -> None:
        checks = check_disc(self.EXPECTED, declare_sounds(coherent_disc(), self.TRACKS))
        assert sum("sound tracks" in check.text for check in checks) == 3


class TestMemory:
    """The subtitles a button chooses are shown by the movies started afterwards."""

    def expected(self, *, tracks: int, jump: str | None) -> ExpectedDisc:
        """The disc of ``EXPECTED``, a movie of ``tracks`` subtitle tracks, whose first button
        chooses the second one.
        """
        play, scene = EXPECTED.menus[0].buttons
        play = dataclasses.replace(play, jump=jump, subtitle=2)
        return dataclasses.replace(
            EXPECTED,
            titles=(dataclasses.replace(EXPECTED.titles[0], subtitles=tracks),),
            menus=(dataclasses.replace(EXPECTED.menus[0], buttons=(play, scene)),),
        )

    def disc(self, *, tracks: int, commands: list[Command]) -> dict[str, Any]:
        """With two tracks, the second one kept plays a copy of the PlayList that lists it first,
        as track 1; with one, the number alone does.
        """
        disc = coherent_disc()
        menu_button(disc, 0)["commands"][:] = commands
        kinds = ["video", "audio"] + ["pg"] * tracks
        disc["playlists"]["00001"] = playlist("00001", kinds, 2)
        if tracks >= 2:
            copy = playlist("00001", kinds, 2)
            streams = copy["items"][0]["streams"]
            streams[2], streams[3] = streams[3], streams[2]
            disc["playlists"]["00003"] = copy
        for number, play in ((0, play_pl), (4, lambda pl: play_pl_mark(pl, 1))):
            found = disc["mobj"]["objects"][number]["commands"]
            if tracks >= 2:
                found[:-1] = branched(play(1), play(3))
            else:
                found[:-2] = start(set_stream(subtitle=0))
        return disc

    @pytest.mark.parametrize(
        ("jump", "after"),
        [
            (None, []),
            ("menu:m1", [jump_title(2)]),
            ("chapter:1:2", [move(CHOSE, 1), jump_object(4)]),
        ],
        ids=["the menu stays", "to a menu", "to a chapter"],
    )
    def test_wherever_the_button_leads(self, jump: str | None, after: list[Command]) -> None:
        commands = [set_stream(subtitle=2), move(KEPT, 2), *after]
        disc = self.disc(tracks=2, commands=commands)
        expected = self.expected(tracks=2, jump=jump)
        assert judged(disc, expected) == []
        commands[1] = move(101, 2)  # not where the movies read it
        menu_button(disc, 0)["commands"][:] = commands
        assert judged(disc, expected) == [
            "menu Main / 'Play': subtitle track 2 kept by the movies (wrong in title 1)"
        ]

    def test_a_movie_without_the_track_keeps_its_own(self) -> None:
        disc = self.disc(tracks=1, commands=[set_stream(subtitle=2), move(KEPT, 2)])
        assert judged(disc, self.expected(tracks=1, jump=None)) == []
        found = disc["mobj"]["objects"][0]["commands"]
        found[3:3] = [if_equal(KEPT, 2), set_stream(subtitle=2)]  # a track it does not have
        assert judged(disc, self.expected(tracks=1, jump=None)) == [
            "menu Main / 'Play': subtitle track 2 kept by the movies (wrong in title 1)"
        ]


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(BREAK, id="the end of the commands"),
        pytest.param(link_mark(0), id="a chapter"),
        pytest.param(LINK_ITEM, id="the start of the movie"),
        pytest.param(set_button(0), id="another button"),
        pytest.param(POPUP_OFF, id="the end of a pop-up menu"),
    ],
)
def test_a_jump_that_comes_where_the_button_is_left(command: Command) -> None:
    """A player never comes to it."""
    disc = coherent_disc()
    menu_button(disc, 0)["commands"].insert(-1, command)
    assert judged(disc) == ["menu Main / 'Play': -> title None (expected 1)"]


def test_a_playlist_that_lists_no_subtitle_track() -> None:
    disc = coherent_disc()
    disc["playlists"]["00001"]["items"][0]["streams"].pop()
    assert judged(disc) == [
        "title 1: 0 subtitle track(s) in the MPLS (expected 1)",
        "menu Main / 'Play': subtitle track 1 kept by the movies (wrong in title 1)",
    ]


class TestListedFirst:
    """What a set-top player shows: the first track listed, whatever the number asked for."""

    def test_a_number_alone_is_not_enough(self) -> None:
        """As BDStyler 0.16.0 wrote it: libbluray shows track 2, such a player track 1."""
        memory = TestMemory()
        disc = memory.disc(tracks=2, commands=[set_stream(subtitle=2), move(KEPT, 2)])
        del disc["playlists"]["00003"]
        for number, play in ((0, play_pl(1)), (4, play_pl_mark(1, 1))):
            found = disc["mobj"]["objects"][number]["commands"]
            found[:-1] = [*start(set_stream(subtitle=0), (2, set_stream(subtitle=2))), play]
        assert judged(disc, memory.expected(tracks=2, jump=None)) == [
            "menu Main / 'Play': subtitle track 2 listed first by what plays (wrong in title 1)"
        ]

    def test_a_title_that_starts_with_its_second_track(self) -> None:
        memory = TestMemory()
        expected = memory.expected(tracks=2, jump=None)
        expected = dataclasses.replace(
            expected,
            titles=(dataclasses.replace(expected.titles[0], default_subtitle=2),),
        )
        disc = memory.disc(tracks=2, commands=[set_stream(subtitle=2), move(KEPT, 2)])
        for number in (0, 4):  # its own track too is the copy's first
            found = disc["mobj"]["objects"][number]["commands"]
            found[2], found[4] = set_stream(subtitle=1), found[7]
        assert judged(disc, expected) == []
        for number, play in ((0, play_pl(1)), (4, play_pl_mark(1, 1))):  # the number alone
            found = disc["mobj"]["objects"][number]["commands"]
            found[2], found[4] = set_stream(subtitle=2), play
        assert judged(disc, expected) == ["title 1: starts with subtitle track 2 listed first"]

    def test_a_copy_that_is_not_the_playlist_but_for_the_order(self) -> None:
        memory = TestMemory()
        expected = memory.expected(tracks=2, jump=None)
        disc = memory.disc(tracks=2, commands=[set_stream(subtitle=2), move(KEPT, 2)])
        texts = [check.text for check in check_disc(expected, disc)]
        assert "title 1: PlayList 00003 as 00001 but for the order of the tracks" in texts
        disc["playlists"]["00003"]["marks"].pop()
        assert judged(disc, expected) == [
            "title 1: PlayList 00003 as 00001 but for the order of the tracks"
        ]


class TestSoundKept:
    """The sound track a button chooses is played by the movies started afterwards: by the number
    asked for, and by the first track listed by what plays.
    """

    SOUND = 102  # the register a disc of BDStyler keeps it in: the judge does not know it

    def expected(self) -> ExpectedDisc:
        """The disc of ``EXPECTED``, a movie of two sound tracks, whose first button chooses the
        second one.
        """
        play, scene = EXPECTED.menus[0].buttons
        play = dataclasses.replace(play, audio=2, subtitle=None)
        scene = dataclasses.replace(scene, audio=None)
        return dataclasses.replace(
            EXPECTED,
            titles=(dataclasses.replace(EXPECTED.titles[0], audio=2, subtitles=0),),
            menus=(dataclasses.replace(EXPECTED.menus[0], buttons=(play, scene)),),
        )

    def disc(self) -> dict[str, Any]:
        """The track kept plays a copy of the PlayList that lists it first, as track 1."""
        disc = coherent_disc()
        kept = move(self.SOUND, 2)
        menu_button(disc, 0)["commands"][:] = [set_stream(audio=2), kept, jump_title(1)]
        menu_button(disc, 1)["commands"][:] = [jump_object(4)]
        kinds = ["video", "audio", "audio"]
        disc["playlists"]["00001"] = playlist("00001", kinds, 2)
        copy = playlist("00001", kinds, 2)
        streams = copy["items"][0]["streams"]
        streams[1], streams[2] = streams[2], streams[1]
        disc["playlists"]["00003"] = copy
        for number, play in ((0, play_pl), (4, lambda pl: play_pl_mark(pl, 1))):
            disc["mobj"]["objects"][number]["commands"][:-1] = [
                if_equal(self.SOUND, 2), goto(4), play(1), goto(6),
                set_stream(audio=1), play(3),
            ]  # fmt: skip
        return disc

    def test_a_disc_that_keeps_it_passes(self) -> None:
        checks = check_disc(self.expected(), self.disc())
        assert failures(checks) == []
        texts = [check.text for check in checks]
        assert "title 1: starts with its first sound track" in texts
        assert "title 1: PlayList 00003 as 00001 but for the order of the tracks" in texts
        assert "menu Main / 'Play': sound track 2 kept by the movies" in texts
        assert "menu Main / 'Play': sound track 2 listed first by what plays" in texts

    def test_a_number_alone_is_not_enough(self) -> None:
        """As BDStyler 0.17.0 wrote it: libbluray plays track 2, such a player track 1."""
        disc = self.disc()
        del disc["playlists"]["00003"]
        for number, play in ((0, play_pl(1)), (4, play_pl_mark(1, 1))):
            disc["mobj"]["objects"][number]["commands"][:-1] = [play]
        assert judged(disc, self.expected()) == [
            "menu Main / 'Play': sound track 2 listed first by what plays (wrong in title 1)"
        ]

    def test_a_movie_that_asks_for_its_first_track_again(self) -> None:
        disc = self.disc()
        for number in (0, 4):
            commands = disc["mobj"]["objects"][number]["commands"]
            commands[4:6] = [set_stream(audio=1), commands[2]]
        assert judged(disc, self.expected()) == [
            "menu Main / 'Play': sound track 2 kept by the movies (wrong in title 1)"
        ]

    def test_a_movie_that_starts_with_its_second_track(self) -> None:
        disc = self.disc()
        for number in (0, 4):
            commands = disc["mobj"]["objects"][number]["commands"]
            commands[:-1] = [set_stream(audio=1), commands[5]]
        assert judged(disc, self.expected()) == ["title 1: starts with its first sound track"]


def test_a_destination_that_is_not_there_fails_without_a_crash() -> None:
    disc = coherent_disc()
    disc["mobj"]["objects"] = disc["mobj"]["objects"][:1]  # objects 1 to 4 lost
    found = judged(disc)
    assert "title 2: object 1 plays a PlayList" in found
    assert "First Playback: -> title None (expected 2)" in found
    assert "menu Main: picture held forever (still_mode=2)" not in found  # PlayList unknown
    assert "title 2: PlayList None present" in found


class TestDamagedFiles:
    """What the reader makes of a damaged file that it can still read is a fault that the judge
    names, not one that stops it.
    """

    def test_a_title_of_a_type_that_the_index_does_not_know(self) -> None:
        """A zeroed entry of the index: neither HDMV nor BD-J, with no playback type nor
        object.
        """
        disc = coherent_disc()
        disc["index"]["titles"][1] = {"object_type": "?0", "access_type": 0}
        assert judged(disc) == [
            "title 2 (menu Main): 'interactive' playback",
            "title 2: object -1 plays a PlayList",
            "title 2: PlayList None present",
        ]
        disc = coherent_disc()
        disc["index"]["titles"][0] = {"object_type": "?0", "access_type": 0}
        assert "title 1 (Film): 'movie' playback" in judged(disc)

    def test_a_movie_whose_playlist_has_no_item(self) -> None:
        disc = coherent_disc()
        disc["playlists"]["00001"]["items"] = []
        assert judged(disc) == [
            "title 1: PlayList 1 has no item",  # and no track for the subtitles that are kept
            "menu Main / 'Play': subtitle track 1 kept by the movies (wrong in title 1)",
        ]

    def test_a_menu_whose_playlist_has_no_item(self) -> None:
        disc = coherent_disc()
        disc["playlists"]["00002"]["items"] = []
        assert judged(disc) == ["title 2: PlayList 2 has no item"]

    def test_a_menu_whose_composition_has_no_page(self) -> None:
        disc = coherent_disc()
        disc["streams"]["00002"]["ig"]["ics"]["pages"] = []
        assert judged(disc) == ["menu Main: no page in its composition"]


def test_a_disc_without_a_menu_whose_top_menu_key_plays_its_first_movie() -> None:
    """What BDStyler writes for a project without a menu, and what its plan is read as."""
    film = dataclasses.replace(EXPECTED.titles[0], end="stop")
    expected = ExpectedDisc(titles=(film,), menus=(), first_play="title:1", top_menu="title:1")
    disc = coherent_disc()
    disc["index"]["titles"].pop()
    disc["mobj"]["objects"] = [
        {"commands": [*START, play_pl(1)]},
        {"commands": [jump_title(1)]},
        {"commands": [jump_title(1)]},
    ]
    disc["index"]["first_playback"]["movie_object"] = 1
    disc["index"]["top_menu"]["movie_object"] = 2
    for part in ("playlists", "clips", "streams"):
        del disc[part]["00002"]
    assert judged(disc, expected) == []
    assert judged(disc, dataclasses.replace(expected, top_menu=None)) == ["Top Menu: no jump"]


class TestFiles:
    """The checks that need no expectation: a disc made elsewhere can have them too."""

    def test_they_are_those_of_the_whole_judge_that_need_nothing_but_the_disc(self) -> None:
        files = [check.text for check in check_files(coherent_disc())]
        whole = [check.text for check in check_disc(EXPECTED, coherent_disc())]
        assert failures(check_files(coherent_disc())) == []
        assert files == [text for text in whole if text in files]  # same order
        assert files[0] == "index.bdmv: consistent lengths"
        assert "clip 00001: EP table (2 entries) == real keyframes (2)" in files
        assert PALETTE.format(last=254) in files
        assert files[-1] == "BACKUP/MovieObject.bdmv identical to MovieObject.bdmv"
        assert not any(text.startswith(("title", "menu", "First Playback")) for text in files)

    @pytest.mark.parametrize(
        ("spoil", "failure"),
        [
            (
                lambda disc: disc["playlists"]["00002"].__setitem__(
                    "marks_length_consistent", False
                ),
                "00002.mpls: consistent lengths",
            ),
            (
                lambda disc: disc["streams"]["00001"]["keyframes"].pop(),
                "clip 00001: EP table (2 entries) == real keyframes (1)",
            ),
            (
                lambda disc: disc["streams"]["00001"].__setitem__("sync_errors", 1),
                "clip 00001: stream aligned on 192 bytes, without loss of sync",
            ),
            (
                lambda disc: disc["streams"].pop("00002"),
                "clip 00002: no 00002.m2ts",
            ),
            (
                lambda disc: disc["backup_identical"].__setitem__("index.bdmv", False),
                "BACKUP/index.bdmv identical to index.bdmv",
            ),
            (
                # 255 colors after the transparent entry 0: the last one takes the entry that
                # the format keeps transparent, and a set-top player drew no button at all
                lambda disc: disc["streams"]["00002"]["ig"]["palettes"][0].update(
                    entries=256, max_index=255
                ),
                PALETTE.format(last=255),
            ),
        ],
    )
    def test_each_fault_of_the_files_is_named(self, spoil: Any, failure: str) -> None:
        disc = coherent_disc()
        spoil(disc)
        assert failures(check_files(disc)) == [failure]

    def test_a_menu_read_without_its_palettes_is_not_blamed_for_them(self) -> None:
        disc = coherent_disc()
        del disc["streams"]["00002"]["ig"]["palettes"]  # a disc read by an earlier reader
        assert failures(check_files(disc)) == []
        disc["streams"]["00002"]["ig"]["palettes"] = [{"id": 0, "entries": 0, "max_index": None}]
        assert failures(check_files(disc)) == []  # an empty palette defines nothing

    @pytest.mark.parametrize("application", [0, 1, 2, 3, 4, 5, 6, 7])
    def test_only_the_clip_of_a_pop_up_menu_needs_no_entry_point(self, application: int) -> None:
        """The discs of other tools have such menus, alone in a clip that is read whole."""
        disc = coherent_disc()
        disc["streams"]["00003"] = clip([], 160, video_pid=None)
        information = {"application_type": application, "source_packets": 160}
        disc["clips"]["00003"] = {"clip_info": information, "cpi_type": 0}
        failure = [] if application == 5 else ["clip 00003: no EP table"]
        assert failures(check_files(disc)) == failure

    def test_what_the_disc_does_is_not_their_business(self) -> None:
        disc = coherent_disc()
        menu_button(disc, 0)["commands"][3] = jump_title(2)  # a wrong destination
        assert failures(check_files(disc)) == []
        assert judged(disc) == ["menu Main / 'Play': -> title 2 (expected 1)"]


class TestMenuMusic:
    """A menu with music is not a held picture: its clip has a sound track and is played again,
    and the button chosen stays chosen when it is.
    """

    EXPECTED = dataclasses.replace(
        EXPECTED, menus=(dataclasses.replace(EXPECTED.menus[0], music=True),)
    )

    @staticmethod
    def disc() -> dict[str, Any]:
        """The coherent disc, its menu as BDStyler writes one with music: its page names no
        default button, its object selects that button, then plays its PlayList again and again.
        """
        disc = coherent_disc()
        disc["playlists"]["00002"] = playlist("00002", ["video", "audio", "ig"], marks=1)
        disc["mobj"]["objects"][1]["commands"] = [
            set_button(0), play_pl(2), play_pl_mark(2, 0), goto(2)
        ]  # fmt: skip
        disc["streams"]["00002"]["ig"]["ics"]["pages"][0]["default_selected"] = 0xFFFF
        return disc

    def test_a_menu_with_a_video_moves_without_sound(self) -> None:
        """A video behind a menu (since 2.8.0) gives no sound: the menu moves all the same."""
        expected = dataclasses.replace(
            EXPECTED, menus=(dataclasses.replace(EXPECTED.menus[0], video=True),)
        )
        disc = self.disc()
        disc["playlists"]["00002"] = playlist("00002", ["video", "ig"], marks=1)
        checks = check_disc(expected, disc)
        assert failures(checks) == []
        texts = [check.text for check in checks]
        assert "menu Main: played to the end of its video (still_mode=0)" in texts
        assert "menu Main: 0 audio track(s) in the MPLS (no music: 0)" in texts
        disc["playlists"]["00002"]["items"][0]["still_mode"] = 2
        assert judged(disc, expected) == [
            "menu Main: played to the end of its video (still_mode=2)"
        ]

    def test_a_menu_with_music_passes_every_check(self) -> None:
        checks = check_disc(self.EXPECTED, self.disc())
        assert failures(checks) == []
        texts = [check.text for check in checks]
        assert "menu Main: played to the end of its music (still_mode=0)" in texts
        assert "menu Main: 1 audio track(s) in the MPLS (its music: 1)" in texts
        assert "menu Main: its object plays PlayList 2 again without end" in texts
        assert "menu Main: picture held forever (still_mode=2)" not in texts
        assert (
            "menu Main: default button 65535 (expected 65535: the player keeps the button chosen)"
            in texts
        )
        assert "menu Main: its object selects button 0 before it plays (expected 0)" in texts
        assert "menu Main: its object selects no button as it plays again (0)" in texts

    @pytest.mark.parametrize(
        ("spoil", "failure"),
        [
            (
                lambda disc: disc["playlists"]["00002"]["items"][0].__setitem__("still_mode", 2),
                "menu Main: played to the end of its music (still_mode=2)",
            ),
            (
                lambda disc: disc["playlists"]["00002"]["items"][0]["streams"].pop(1),
                "menu Main: 0 audio track(s) in the MPLS (its music: 1)",
            ),
            (
                lambda disc: disc["mobj"]["objects"][1]["commands"].pop(),
                "menu Main: its object plays PlayList 2 again without end",
            ),
            (
                lambda disc: disc["mobj"]["objects"][1]["commands"].__setitem__(3, goto(4)),
                "menu Main: its object plays PlayList 2 again without end",
            ),
            (
                lambda disc: disc["streams"]["00002"]["ig"]["ics"]["pages"][0].__setitem__(
                    "default_selected", 0
                ),
                "menu Main: default button 0 (expected 65535: the player keeps the button chosen)",
            ),
            (
                lambda disc: disc["mobj"]["objects"][1]["commands"].__setitem__(0, move(101, 0)),
                "menu Main: its object selects button None before it plays (expected 0)",
            ),
            (
                lambda disc: disc["mobj"]["objects"][1]["commands"].__setitem__(0, set_button(1)),
                "menu Main: its object selects button 1 before it plays (expected 0)",
            ),
            (
                lambda disc: disc["mobj"]["objects"][1]["commands"].__setitem__(3, goto(0)),
                "menu Main: its object selects no button as it plays again (1)",
            ),
        ],
        ids=[
            "held picture",
            "no sound track",
            "played twice only",
            "a jump forward",
            "a default button",
            "nothing selected",
            "another button",
            "selected at each play",
        ],
    )
    def test_each_fault_of_the_music_is_named(self, spoil: Any, failure: str) -> None:
        disc = self.disc()
        spoil(disc)
        assert judged(disc, self.EXPECTED) == [failure]

    def test_a_single_play_with_a_jump_back_is_a_loop_too(self) -> None:
        disc = self.disc()
        disc["mobj"]["objects"][1]["commands"] = [set_button(0), play_pl(2), goto(1)]
        assert judged(disc, self.EXPECTED) == []

    def test_a_silent_menu_was_expected(self) -> None:
        assert judged(self.disc()) == [
            "menu Main: picture held forever (still_mode=2)",
            "menu Main: default button 65535 (expected 0)",
        ]

    def test_music_was_expected_of_a_silent_menu(self) -> None:
        assert judged(coherent_disc(), self.EXPECTED) == [
            "menu Main: played to the end of its music (still_mode=2)",
            "menu Main: 0 audio track(s) in the MPLS (its music: 1)",
            "menu Main: its object plays PlayList 2 again without end",
            "menu Main: default button 0 (expected 65535: the player keeps the button chosen)",
            "menu Main: its object selects button None before it plays (expected 0)",
        ]


class TestPopup:
    """The pop-up menu of a movie, in each of the four PlayLists that play it: the one of its title,
    then those that list its second sound, its second subtitle track, or both, first.
    """

    SOUND = 102  # the register that keeps the sound; the judge does not know it
    #: What each PlayList of the movie lists first to last, sounds then subtitles, and its menu.
    ORDERS = {1: ((1, 2), (1, 2)), 3: ((2, 1), (1, 2)), 4: ((1, 2), (2, 1)), 5: ((2, 1), (2, 1))}
    CLIPS = {1: "00011", 3: "00013", 4: "00014", 5: "00015"}
    #: The buttons, from left to right, and what is asked of each.
    ASKED: dict[str, dict[str, Any]] = {
        "Start": {"jump": "title:1"},
        "Scene 3": {"jump": "chapter:1:3"},
        "Sound 1": {"audio": 1},
        "Sound 2": {"audio": 2},
        "Subtitles 2": {"subtitle": 2},
        "No subtitles": {"subtitle": 0},
        "Close": {},
        "Menu": {"jump": "menu:m1"},
        "Bonus": {"jump": "title:2", "audio": 2},
    }
    #: A set-top player leaves those that go to a chapter there, and their relays close the menu;
    #: libbluray goes on, and they close it themselves. The numbers of the relays come after those
    #: of the nine buttons and of the two parts of the panel.
    RELAYS = {"Start": 11, "Scene 3": 12}
    OTHERS = "the tracks that it does not choose stay as they are in the next movies"

    @classmethod
    def expected(cls) -> ExpectedDisc:
        """Two movies, « Film » with its menu and « Bonus », which has none, and a menu of the disc
        that chooses no track.
        """
        labels = list(cls.ASKED)
        buttons = []
        for place, (label, asked) in enumerate(cls.ASKED.items()):
            near = {"left": labels[max(place - 1, 0)], "right": labels[min(place + 1, 8)]}
            found = ExpectedButton(
                id=label, label=label, x=LEFT + STEP * place, y=TOP, width=WIDTH, height=HEIGHT,
                neighbors=near, **asked,
            )  # fmt: skip
            buttons.append(found)
        popup = ExpectedMenu(id="p1", name="Pop-up", default="Start", buttons=tuple(buttons))
        film = dataclasses.replace(
            EXPECTED.titles[0], chapters=3, audio=2, subtitles=2, popup=popup
        )
        bonus = ExpectedTitle(name="Bonus", chapters=1, audio=1, end="menu:m1")
        play, scene = EXPECTED.menus[0].buttons
        shown = (
            dataclasses.replace(play, subtitle=None),
            dataclasses.replace(scene, audio=None),
        )
        main = dataclasses.replace(EXPECTED.menus[0], buttons=shown)
        return dataclasses.replace(EXPECTED, titles=(film, bonus), menus=(main,))

    @classmethod
    def starts(cls, play: Callable[[int], Command]) -> list[Command]:
        """What plays « Film »: the PlayList that lists the tracks kept first, then the menu."""
        return [
            if_equal(cls.SOUND, 2), goto(10),
            if_equal(KEPT, 2), goto(7),
            set_stream(audio=1), play(1), goto(17),
            set_stream(audio=1, subtitle=1), play(4), goto(17),
            if_equal(KEPT, 2), goto(15),
            set_stream(audio=1), play(3), goto(17),
            set_stream(audio=1, subtitle=1), play(5),
            jump_title(3),
        ]  # fmt: skip

    @classmethod
    def commands(cls, played: int) -> list[list[Command]]:
        """What the buttons run while the PlayList ``played`` plays: a track is asked for by its
        place in that one, and kept by its number.
        """
        sounds, subtitles = cls.ORDERS[played]

        def sound(track: int) -> list[Command]:
            # a command that asks for a sound also shows or hides the subtitles: as they were
            place = sounds.index(track) + 1
            return [
                IF_SHOWN, set_stream(audio=place, shown=True),
                IF_HIDDEN, set_stream(audio=place), move(cls.SOUND, track),
            ]  # fmt: skip

        start, scene = cls.RELAYS.values()
        return [
            [enable_button(start), link_mark(0), enable_button(0), POPUP_OFF],
            [enable_button(scene), link_mark(2), enable_button(1), POPUP_OFF],
            [*sound(1), POPUP_OFF],
            [*sound(2), POPUP_OFF],
            [set_stream(subtitle=subtitles.index(2) + 1), move(KEPT, 2), POPUP_OFF],
            [set_stream(), move(KEPT, OFF), POPUP_OFF],
            [POPUP_OFF],
            [jump_title(3)],
            [*sound(2), jump_title(2)],
        ]

    @classmethod
    def disc(cls) -> dict[str, Any]:
        disc = coherent_disc()
        disc["index"]["titles"].insert(1, {"playback": "movie", "movie_object": 5})
        disc["mobj"]["objects"] = [
            {"commands": cls.starts(play_pl)},
            {"commands": [play_pl(2)]},
            {"commands": [jump_title(3)]},
            {"commands": [jump_title(3)]},
            {"commands": cls.starts(lambda number: play_pl_mark(number, 1))},
            {"commands": [play_pl(6), jump_title(3)]},
        ]
        menu_button(disc, 0)["commands"] = [jump_title(1)]
        menu_button(disc, 1)["commands"] = [jump_object(4)]
        for number, (sounds, subtitles) in cls.ORDERS.items():
            found = playlist("00001", ["video", "audio", "audio", "pg", "pg"], marks=3)
            video, *tracks = found["items"][0]["streams"]
            order = [track - 1 for track in sounds] + [track + 1 for track in subtitles]
            found["items"][0]["streams"] = [video, *(tracks[place] for place in order)]
            name = cls.CLIPS[number]
            disc["playlists"][f"{number:05d}"] = play_popup(found, name)
            relays = {place: [enable_button(place), POPUP_OFF] for place in range(2)}
            disc["clips"][name], disc["streams"][name] = menu_clip(cls.commands(number), relays)
        disc["playlists"]["00006"] = playlist("00006", ["video", "audio"], marks=1)
        disc["clips"]["00006"] = clip_info(FILM_KEYS, 2_000)
        disc["streams"]["00006"] = clip(FILM_KEYS, 2_000)
        return disc

    @classmethod
    def composition(cls, disc: dict[str, Any], played: int) -> dict[str, Any]:
        found: dict[str, Any] = disc["streams"][cls.CLIPS[played]]["ig"]["ics"]
        return found

    @classmethod
    def button(cls, disc: dict[str, Any], played: int, label: str) -> dict[str, Any]:
        groups = cls.composition(disc, played)["pages"][0]["bogs"]
        found: dict[str, Any] = groups[list(cls.ASKED).index(label)]["buttons"][0]
        return found

    @classmethod
    def at_ten_minutes(cls, disc: dict[str, Any], played: int) -> None:
        """The clip of a menu at ten minutes, where some tools start theirs, and the movie with it:
        this one lasts eight seconds, and has no such time.
        """
        start, end = 45_000 * 600, 45_000 * 601
        (path,) = disc["playlists"][f"{played:05d}"]["subpaths"]
        path["items"][0].update(in_time=start, out_time=end)
        clock = disc["clips"][cls.CLIPS[played]]["sequences"][0]["stc"][0]
        clock.update(start_45k=start, end_45k=end)
        disc["streams"][cls.CLIPS[played]]["ig"]["segments"][0]["pts"] = 2 * start

    def test_a_disc_with_a_popup_passes_every_check(self) -> None:
        checks = check_disc(self.expected(), self.disc())
        assert failures(checks) == []
        texts = [check.text for check in checks]
        assert len(texts) == len(set(texts))  # each says what it is about
        popup = "pop-up menu of title 1"
        for wanted in (
            "title 1: PlayList 00003, 00004, 00005 as 00001 but for the order of the tracks",
            "title 1: PlayList 00004: its pop-up menu is the IG stream of a sub-path (clip 00014)",
            "title 1: PlayList 00004: the menu of clip 00014 is there at a time of the movie",
            "title 1: clip 00014: 11 pictures on the screen, one button each, none on another",
            "title 1: clip 00014: 13 buttons, no number and no number key given twice",
            "title 1: clip 00014: each arrow leads to a button of another group, or nowhere",
            "title 1: clip 00014: 2 parts around the buttons, that no key reaches",
            "title 1: clip 00014: 2 relays, each behind its button, that no key reaches",
            "title 1: the menu of clip 00014 looks like that of clip 00011",
            "title 2: no pop-up menu",
            "clip 00014: a menu alone, read whole (no EP table)",
            f"{popup}: 9 buttons (expected 9)",
            f"{popup}: graphics plane 1920x1080",
            f"{popup}: default button 0 (expected 0)",
            f"{popup} / 'Start': goes to chapter 1, the movie not started again",
            f"{popup} / 'Scene 3': leaves the tracks as they are",
            f"{popup} / 'Scene 3': goes to chapter 3, the movie not started again",
            f"{popup} / 'Scene 3': the same in the 4 PlayLists of the movie",
            f"{popup} / 'Sound 2': plays sound track 2, leaves the subtitles as they are",
            f"{popup} / 'Sound 2': the menu closes",
            f"{popup} / 'Sound 2': sound track 2 kept by the movies",
            f"{popup} / 'Sound 2': sound track 2 listed first by what plays",
            f"{popup} / 'Sound 2': {self.OTHERS}",
            f"{popup} / 'Subtitles 2': shows subtitle track 2",
            f"{popup} / 'Subtitles 2': subtitle track 2 listed first by what plays",
            f"{popup} / 'No subtitles': hides the subtitles",
            f"{popup} / 'No subtitles': subtitles off kept by the movies",
            f"{popup} / 'Close': the menu closes",
            f"{popup} / 'Close': {self.OTHERS}",
            f"{popup} / 'Menu': -> title 3 (expected 3)",
            f"{popup} / 'Bonus': -> title 2 (expected 2)",
        ):
            assert wanted in texts, wanted

    @pytest.mark.parametrize(
        ("played", "label", "commands", "failure"),
        [
            pytest.param(
                (3,), "Sound 2",
                [IF_SHOWN, set_stream(audio=2, shown=True), IF_HIDDEN, set_stream(audio=2),
                 move(SOUND, 2), POPUP_OFF],
                "plays sound track 2, leaves the subtitles as they are (wrong in PlayList 00003)",
                id="the number of a sound, not its place, in one PlayList",
            ),
            pytest.param(
                (4, 5), "Subtitles 2", [set_stream(subtitle=2), move(KEPT, 2), POPUP_OFF],
                "shows subtitle track 2 (wrong in PlayList 00004, 00005)",
                id="the number of subtitles, not their place, in two PlayLists",
            ),
            pytest.param(
                (1,), "Sound 1", [set_stream(audio=1), move(SOUND, 1), POPUP_OFF],
                "plays sound track 1, leaves the subtitles as they are (wrong in PlayList 00001)",
                id="a sound that hides the subtitles",
            ),
            pytest.param(
                (1,), "Sound 1", [set_stream(audio=1, shown=True), move(SOUND, 1), POPUP_OFF],
                "plays sound track 1, leaves the subtitles as they are (wrong in PlayList 00001)",
                id="a sound that shows the subtitles",
            ),
            pytest.param(
                (1,), "Sound 1", [set_stream(audio=1, subtitle=1), move(SOUND, 1), POPUP_OFF],
                "plays sound track 1, leaves the subtitles as they are (wrong in PlayList 00001)",
                id="a sound that chooses subtitles",
            ),
            pytest.param(
                (1,), "Sound 1",
                [set_stream(audio=1, shown=True), IF_HIDDEN, set_stream(audio=1),
                 move(SOUND, 1), POPUP_OFF],
                "plays sound track 1, leaves the subtitles as they are (wrong in PlayList 00001)",
                id="a sound that shows the subtitles before it looks at them",
            ),
            pytest.param(
                (1,), "No subtitles", [move(KEPT, OFF), POPUP_OFF],
                "hides the subtitles (wrong in PlayList 00001)",
                id="a choice that is only for the next movie",
            ),
            pytest.param(
                (1,), "Close", [set_stream(audio=2, shown=True), POPUP_OFF],
                "leaves the tracks as they are (wrong in PlayList 00001)",
                id="a sound that was not asked for",
            ),
            pytest.param(
                (5,), "Close", [],
                "the menu closes (wrong in PlayList 00005)",
                id="a menu that stays",
            ),
            pytest.param(
                (1,), "No subtitles", [set_stream(), move(KEPT, OFF)],
                "the menu closes (wrong in PlayList 00001)",
                id="a choice that leaves the menu there",
            ),
            pytest.param(
                (1, 3, 4, 5), "Close", [link_mark(1), POPUP_OFF],
                "the menu closes (wrong in PlayList 00001, 00003, 00004, 00005)",
                id="a movie that jumps",
            ),
            pytest.param(  # in libbluray only
                (1, 3, 4, 5), "Close", [POPUP_OFF, link_mark(1)],
                "the menu closes (wrong in PlayList 00001, 00003, 00004, 00005)",
                id="a movie that jumps once the menu is closed",
            ),
            pytest.param(
                (1,), "Close", [jump_object(5)],
                "the menu closes (wrong in PlayList 00001)",
                id="another movie, by its object",
            ),
            pytest.param(
                (4,), "Scene 3", [link_mark(2)],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00004)",
                id="a chapter under the menu",
            ),
            pytest.param(
                (3,), "Scene 3",
                [enable_button(12), link_mark(3), enable_button(1), POPUP_OFF],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00003)",
                id="another chapter",
            ),
            pytest.param(  # a key can select another button before libbluray comes to the relay
                (3,), "Scene 3", [enable_button(12), link_mark(2)],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00003)",
                id="a chapter that only its relay follows",
            ),
            pytest.param(
                (3,), "Scene 3", [enable_button(12), link_mark(2), POPUP_OFF],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00003)",
                id="a relay that libbluray leaves in the place of its button",
            ),
            pytest.param(
                (3,), "Scene 3",
                [enable_button(12), link_mark(2), enable_button(1), POPUP_OFF, link_mark(0)],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00003)",
                id="another chapter after it, in libbluray",
            ),
            pytest.param(
                (3,), "Scene 3",
                [enable_button(12), link_mark(2), set_stream(audio=2, shown=True),
                 enable_button(1), POPUP_OFF],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00003)",
                id="a sound after it, in libbluray",
            ),
            pytest.param(
                (3,), "Scene 3",
                [enable_button(12), link_mark(2), move(SOUND, 2), enable_button(1), POPUP_OFF],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00003)",
                id="a sound kept after it, in libbluray",
            ),
            pytest.param(
                (3,), "Scene 3",
                [enable_button(12), link_mark(2), enable_button(1), POPUP_OFF, jump_title(2)],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00003)",
                id="another movie after it, in libbluray",
            ),
            pytest.param(
                (3,), "Scene 3", [enable_button(12), link_mark(2), enable_button(1)],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00003)",
                id="a menu that stays, in libbluray",
            ),
            pytest.param(  # libbluray goes to the chapter, a Panasonic DP-UB150 does not
                (3,), "Scene 3", [POPUP_OFF, link_mark(2)],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00003)",
                id="a chapter once the menu is closed",
            ),
            pytest.param(  # libbluray closes the menu
                (1,), "Scene 3", [link_mark(2), POPUP_OFF],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00001)",
                id="the end of the menu where the button is left already",
            ),
            pytest.param(
                (1,), "Scene 3",
                [link_mark(2), enable_button(12), enable_button(1), POPUP_OFF],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00001)",
                id="a relay enabled too late",
            ),
            pytest.param(
                (1,), "Scene 3",
                [enable_button(11), link_mark(2), enable_button(1), POPUP_OFF],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00001)",
                id="the relay of another button",
            ),
            pytest.param(
                (1,), "Scene 3", [enable_button(12), enable_button(1), POPUP_OFF],
                "goes to chapter 3, the movie not started again (wrong in PlayList 00001)",
                id="the end of the menu alone",
            ),
            pytest.param(
                (1, 3, 4, 5), "Scene 3", [enable_button(12), jump_title(1)],
                "goes to chapter 3, the movie not started again "
                "(wrong in PlayList 00001, 00003, 00004, 00005)",
                id="a relay that a movie started again never runs",
            ),
            pytest.param(
                (1, 3, 4, 5), "Scene 3", [play_pl_mark(1, 2), POPUP_OFF],
                "goes to chapter 3, the movie not started again "
                "(wrong in PlayList 00001, 00003, 00004, 00005)",
                id="a movie started again at a chapter",
            ),
            pytest.param(
                (1, 3, 4, 5), "Start", [jump_title(1)],
                "goes to chapter 1, the movie not started again "
                "(wrong in PlayList 00001, 00003, 00004, 00005)",
                id="a movie started again",
            ),
            pytest.param(
                (1, 3, 4, 5), "Menu", [jump_title(2)],
                "-> title 2 (expected 3)",
                id="another destination",
            ),
            pytest.param(
                (1, 3, 4, 5), "Menu", [POPUP_OFF, jump_title(3)],
                "-> title None (expected 3)",
                id="a destination once the menu is closed",
            ),
            pytest.param(
                (1, 3, 4, 5), "Menu", [link_mark(0), jump_title(3)],
                "-> title None (expected 3)",
                id="a destination once the button is left at a chapter",
            ),
            pytest.param(
                (4,), "Menu", [jump_title(2)],
                "the same in the 4 PlayLists of the movie",
                id="another destination in one PlayList",
            ),
            pytest.param(
                (1, 3, 4, 5), "Menu", [goto(2), jump_title(3)],
                "-> title None (expected 3)",
                id="a destination that is jumped over",
            ),
            pytest.param(
                (1, 3, 4, 5), "Menu", [(0x21010000, 7, 0)],
                "-> title 0 (expected 3)",
                id="a destination that a register holds",
            ),
        ],
    )  # fmt: skip
    def test_each_fault_of_a_button_is_named(
        self, played: tuple[int, ...], label: str, commands: list[Command], failure: str
    ) -> None:
        disc = self.disc()
        for number in played:
            self.button(disc, number, label)["commands"] = commands
        assert judged(disc, self.expected()) == [f"pop-up menu of title 1 / '{label}': {failure}"]

    SCENE = "goes to chapter 3, the movie not started again"
    #: Commands that a button of a pop-up menu has no reason to run: a player leaves it there, or
    #: what they do is not what the button is asked for.
    NO_REASON = (
        pytest.param([set_button(0)], id="another button selected, on the same page"),
        pytest.param([LINK_ITEM], id="the start of the movie"),
        pytest.param([BREAK], id="the end of the commands"),
        pytest.param([CALL_TITLE], id="another movie, to come back from it"),
        pytest.param([play_pl(6)], id="another PlayList"),
        pytest.param([enable_button(9)], id="a part of the panel put there"),
        pytest.param([disable_button(9)], id="a part of the panel taken away"),
        pytest.param([disable_button(6)], id="a button of the menu taken away"),
        pytest.param([if_equal(5, 0), enable_button(6)], id="what depends on an unknown register"),
        pytest.param([(0x31000004, 7, 0)], id="a button whose number a register holds"),
    )

    @pytest.mark.parametrize("before", NO_REASON)
    @pytest.mark.parametrize(
        ("label", "place", "failure"),
        [
            pytest.param("Scene 3", 1, SCENE, id="before the chapter"),
            pytest.param("Scene 3", 3, SCENE, id="after it, where only libbluray comes"),
            pytest.param("Subtitles 2", 2, "the menu closes", id="after subtitles"),
            pytest.param("Close", 0, "the menu closes", id="before the end of the menu"),
            pytest.param("Menu", 0, "-> title None (expected 3)", id="before the main menu"),
        ],
    )
    def test_a_command_too_many_before_what_the_button_does(
        self, before: list[Command], label: str, place: int, failure: str
    ) -> None:
        """It is a fault wherever a player goes on after it too."""
        disc = self.disc()
        for number in self.ORDERS:
            self.button(disc, number, label)["commands"][place:place] = before
        if not failure.startswith("->"):
            failure += " (wrong in PlayList 00001, 00003, 00004, 00005)"
        assert judged(disc, self.expected()) == [f"pop-up menu of title 1 / '{label}': {failure}"]

    @pytest.mark.parametrize(
        "commands",
        [
            pytest.param([enable_button(12), (0x02850000, 2, 0)], id="the chapter"),
            pytest.param([(0x11800004, 12, 0), link_mark(2)], id="the relay"),
        ],
    )
    def test_a_number_that_the_command_does_not_say_it_has(self, commands: list[Command]) -> None:
        """A player does not read it, and takes 0 for it."""
        disc = self.disc()
        for number in self.ORDERS:
            self.button(disc, number, "Scene 3")["commands"][:2] = commands
        assert judged(disc, self.expected()) == [
            f"pop-up menu of title 1 / 'Scene 3': {self.SCENE} "
            "(wrong in PlayList 00001, 00003, 00004, 00005)"
        ]

    def test_a_register_that_the_button_has_just_set(self) -> None:
        """Its chapter is known: another way to write the same button."""
        disc = self.disc()
        for number in self.ORDERS:
            commands = [move(7, 2), enable_button(12), (0x22050000, 7, 0)]
            self.button(disc, number, "Scene 3")["commands"][:2] = commands
        assert judged(disc, self.expected()) == []

    @pytest.mark.parametrize(
        ("label", "written"),
        [
            pytest.param("Close", move(SOUND, 2), id="a sound, by a button that chooses nothing"),
            pytest.param("Close", move(KEPT, 2), id="subtitles, by a button that chooses nothing"),
            pytest.param("Close", move(KEPT, 0), id="the subtitles of another button forgotten"),
            pytest.param("Close", move(SOUND, 0), id="the sound of another button forgotten"),
            pytest.param("Scene 3", move(KEPT, 2), id="subtitles, by a chapter"),
            pytest.param("Menu", move(KEPT, 2), id="subtitles, by a jump"),
            pytest.param("Sound 1", move(KEPT, 2), id="subtitles, by a choice of sound"),
            pytest.param("Subtitles 2", move(SOUND, 2), id="a sound, by a choice of subtitles"),
        ],
    )
    def test_what_the_next_movies_keep_without_being_asked(
        self, label: str, written: Command
    ) -> None:
        """Nothing changes in the movie that plays: the next one starts with another track, or
        without the one that another button chose.
        """
        disc = self.disc()
        for number in self.ORDERS:
            self.button(disc, number, label)["commands"].insert(0, written)
        assert judged(disc, self.expected()) == [
            f"pop-up menu of title 1 / '{label}': {self.OTHERS} (wrong in title 1)"
        ]

    def test_a_register_that_changes_none_of_the_other_tracks(self) -> None:
        """One that no movie reads, and the note that a button chose what shows, when it did."""
        for label, register in (("Close", 7), ("Subtitles 2", CHOSE)):
            disc = self.disc()
            for number in self.ORDERS:
                self.button(disc, number, label)["commands"].insert(0, move(register, 1))
            assert judged(disc, self.expected()) == []

    def test_movies_without_a_track_to_leave(self) -> None:
        """One sound and no subtitles in each: there is nothing to say of them."""
        titles = tuple(
            dataclasses.replace(title, audio=1, subtitles=0, default_subtitle=None, popup=None)
            for title in self.expected().titles
        )
        close = ExpectedButton(id="close", label="Close", x=0, y=0, width=WIDTH, height=HEIGHT)
        judge = _Judge(dataclasses.replace(self.expected(), titles=titles), self.disc())
        judge.check_others("the button", close, [{self.SOUND: 2, KEPT: 2}])
        assert judge.checks == []

    def test_a_choice_that_is_moved_into_a_number(self) -> None:
        """A command that moves a value into another one stores nothing: no movie keeps it."""
        disc = self.disc()
        for number in self.ORDERS:
            commands = self.button(disc, number, "Subtitles 2")["commands"]
            commands[1] = (0x50C00001, KEPT, 2)
        assert judged(disc, self.expected()) == [
            "pop-up menu of title 1 / 'Subtitles 2': subtitle track 2 kept by the movies "
            "(wrong in title 1)"
        ]

    def test_relays_that_have_the_same_number(self) -> None:
        """Each is in the group of its own button, and a command names it by its number alone."""
        disc = self.disc()
        for number in self.ORDERS:
            relay = self.composition(disc, number)["pages"][0]["bogs"][1]["buttons"][1]
            relay["id"] = relay["neighbors"]["up"] = relay["neighbors"]["down"] = 11
            self.button(disc, number, "Scene 3")["commands"][0] = enable_button(11)
        assert judged(disc, self.expected()) == [
            f"title 1: clip {name}: 13 buttons, no number and no number key given twice"
            for name in self.CLIPS.values()
        ]

    def test_another_number_kept_in_one_playlist(self) -> None:
        """The track is the right one, and the next movie shows another: every PlayList counts."""
        disc = self.disc()
        commands = [set_stream(subtitle=1), move(KEPT, 1), POPUP_OFF]
        self.button(disc, 4, "Subtitles 2")["commands"] = commands
        tag = "pop-up menu of title 1 / 'Subtitles 2'"
        assert judged(disc, self.expected()) == [
            f"{tag}: the same in the 4 PlayLists of the movie",
            f"{tag}: subtitle track 2 kept by the movies (wrong in title 1)",
        ]

    @pytest.mark.parametrize(
        ("label", "what"),
        [
            ("Sound 2", "sound track 2 kept by the movies"),
            ("Subtitles 2", "subtitle track 2 kept by the movies"),
        ],
    )
    def test_a_choice_that_no_movie_keeps_is_named(self, label: str, what: str) -> None:
        """It takes effect at once, and the movie played again has forgotten it."""
        disc = self.disc()
        for number in self.ORDERS:
            found = self.button(disc, number, label)
            found["commands"] = [each for each in found["commands"] if each[0] != move(0, 0)[0]]
        assert judged(disc, self.expected()) == [
            f"pop-up menu of title 1 / '{label}': {what} (wrong in title 1)"
        ]

    @classmethod
    def with_subtitled_bonus(cls) -> tuple[ExpectedDisc, dict[str, Any]]:
        """« Bonus » shows subtitles, unless none were asked for, or the button that starts it says
        that it chose the tracks; the button of the menu plays it from its second chapter.
        """
        expected, disc = cls.expected(), cls.disc()
        film, bonus = expected.titles
        assert film.popup is not None
        buttons = tuple(
            dataclasses.replace(button, jump="chapter:2:2") if button.label == "Bonus" else button
            for button in film.popup.buttons
        )
        film = dataclasses.replace(film, popup=dataclasses.replace(film.popup, buttons=buttons))
        bonus = dataclasses.replace(bonus, chapters=2, subtitles=1, default_subtitle=1)
        expected = dataclasses.replace(expected, titles=(film, bonus))
        disc["playlists"]["00006"] = playlist("00006", ["video", "audio", "pg"], marks=2)
        shown = start(set_stream(subtitle=1), (OFF, set_stream()))
        objects = disc["mobj"]["objects"]
        objects[5]["commands"] = [*shown, play_pl(6), jump_title(3)]
        objects.append({"commands": [*shown, play_pl_mark(6, 1), jump_title(3)]})
        for number in cls.ORDERS:
            commands = cls.button(disc, number, "Bonus")["commands"]
            assert commands.pop() == jump_title(2)
            commands.append(jump_object(6))
        return expected, disc

    def test_a_chapter_of_another_movie_that_has_subtitles(self) -> None:
        """The button leads to the object of that chapter, which shows the subtitles of its own
        movie: this is not what the button does to the tracks of the one that plays.
        """
        checks = check_disc(*self.with_subtitled_bonus())
        assert failures(checks) == []
        texts = [check.text for check in checks]
        tag = "pop-up menu of title 1 / 'Bonus'"
        assert f"{tag}: plays sound track 2, leaves the subtitles as they are" in texts
        assert f"{tag}: chapter 2 of title 2 -> PLAY_PL_PM (6, 2) (expected (6, 2))" in texts
        assert f"{tag}: title 2 starts with its own subtitles" in texts

    @classmethod
    def through_its_title(cls) -> tuple[ExpectedDisc, dict[str, Any]]:
        """The same, as BDStyler writes it now: the button goes to the chapter of « Bonus » through
        its title, whose object goes on to that of the chapter (``bdmv.chapter_jumps``).
        """
        expected, disc = cls.with_subtitled_bonus()
        objects = disc["mobj"]["objects"]
        objects[5]["commands"][:0] = [if_equal(CHAPTER, 2), jump_object(6)]
        objects[6]["commands"][:0] = [move(CHAPTER, 0)]
        for number in cls.ORDERS:
            commands = cls.button(disc, number, "Bonus")["commands"]
            assert commands.pop() == jump_object(6)
            commands += [move(CHAPTER, 2), jump_title(2)]
        return expected, disc

    def test_a_chapter_of_another_movie_through_its_title(self) -> None:
        checks = check_disc(*self.through_its_title())
        assert failures(checks) == []
        texts = [check.text for check in checks]
        tag = "pop-up menu of title 1 / 'Bonus'"
        assert f"{tag}: chapter 2 of title 2 -> PLAY_PL_PM (6, 2) (expected (6, 2))" in texts
        assert f"{tag}: title 2 starts with its own subtitles" in texts

    def test_a_button_of_a_popup_leaves_a_chapter_asked_for(self) -> None:
        expected, disc = self.through_its_title()
        for number in self.ORDERS:
            self.button(disc, number, "Close")["commands"].insert(0, move(CHAPTER, 2))
        assert judged(disc, expected) == [
            "pop-up menu of title 1 / 'Close': the movies start at their beginning afterwards"
        ]

    def test_a_chapter_of_another_movie_that_stays_asked_for(self) -> None:
        """Its object does not empty the register: the movie would start there again."""
        expected, disc = self.through_its_title()
        del disc["mobj"]["objects"][6]["commands"][0]
        assert judged(disc, expected) == [
            "pop-up menu of title 1 / 'Bonus': the movie starts at its beginning the next time"
        ]

    def test_a_sound_that_leaves_another_movie_without_its_subtitles(self) -> None:
        """Asking for it hides them, and the movie thinks that the button chose what shows."""
        expected, disc = self.with_subtitled_bonus()
        for number in self.ORDERS:
            self.button(disc, number, "Bonus")["commands"].insert(-1, move(CHOSE, 1))
        assert judged(disc, expected) == [
            "pop-up menu of title 1 / 'Bonus': title 2 starts with its own subtitles",
            f"pop-up menu of title 1 / 'Bonus': {self.OTHERS} (wrong in title 2)",
        ]

    @pytest.mark.parametrize("label", ["Close", "Scene 3", "Menu", "Sound 1"])
    def test_another_movie_that_thinks_that_the_button_chose(self, label: str) -> None:
        """It would leave its own subtitles out, whichever button it was."""
        expected, disc = self.with_subtitled_bonus()
        for number in self.ORDERS:
            self.button(disc, number, label)["commands"].insert(0, move(CHOSE, 1))
        assert judged(disc, expected) == [
            f"pop-up menu of title 1 / '{label}': {self.OTHERS} (wrong in title 2)"
        ]

    @pytest.mark.parametrize("asked", [True, False], ids=["asked for", "left to the player"])
    def test_a_sound_that_the_next_movie_does_not_have(self, asked: bool) -> None:
        """« Film » has a third sound, « Bonus » two: the checks say that it then plays its first
        one, and the player has the number 3 left from the movie before.
        """
        expected, disc = self.expected(), self.disc()
        film, bonus = expected.titles
        assert film.popup is not None
        third = dataclasses.replace(film.popup.buttons[-1], label="Sound 3", audio=3, jump=None)
        popup = dataclasses.replace(film.popup, buttons=(third,), default="Sound 3")
        film = dataclasses.replace(film, audio=3, subtitles=0, popup=popup)
        expected = dataclasses.replace(
            expected, titles=(film, dataclasses.replace(bonus, audio=2)), menus=()
        )
        first = [if_at_least(self.SOUND, 1), set_stream(audio=1)] if asked else []
        disc["playlists"]["00006"] = playlist("00006", ["video", "audio", "audio"], marks=1)
        disc["mobj"]["objects"][0]["commands"] = [set_stream(audio=3), play_pl(1), jump_title(3)]
        disc["mobj"]["objects"][5]["commands"] = [*first, play_pl(6), jump_title(3)]
        disc["playlists"]["00001"] = playlist("00001", ["video", *["audio"] * 3], marks=3)
        judge = _Judge(expected, disc)
        pressed = [set_stream(audio=3, shown=True), move(self.SOUND, 3), POPUP_OFF]
        judge.check_sound("the button", 3, pressed)
        wrong = [] if asked else ["the button: sound track 3 kept by the movies (wrong in title 2)"]
        assert [text for text in failures(judge.checks) if "kept" in text] == wrong

    @pytest.mark.parametrize("asked", [True, False], ids=["asked for", "not asked for"])
    def test_the_first_sound_chosen_where_it_is_not_the_first_listed(self, asked: bool) -> None:
        """Over a PlayList that lists the second sound first, the first one is number 2 for the
        player, which keeps that number: the next movie has to ask for its own first sound.
        """
        expected, disc = self.expected(), self.disc()
        film, bonus = expected.titles
        bonus = dataclasses.replace(bonus, audio=2)
        expected = dataclasses.replace(expected, titles=(film, bonus))
        for number, order in ((6, (0, 1)), (7, (1, 0))):
            found = playlist("00006", ["video", "audio", "audio"], marks=1)
            video, *sounds = found["items"][0]["streams"]
            found["items"][0]["streams"] = [video, *(sounds[place] for place in order)]
            disc["playlists"][f"{number:05d}"] = found
        first = set_stream(audio=1) if asked else move(CHOSE, 0)
        disc["mobj"]["objects"][5]["commands"] = [
            if_equal(self.SOUND, 1), first,
            if_equal(self.SOUND, 2), goto(6), play_pl(6), goto(8),
            set_stream(audio=1), play_pl(7),
            jump_title(3),
        ]  # fmt: skip
        fault = "pop-up menu of title 1 / 'Sound 1': sound track 1 kept by the movies"
        wrong = [] if asked else [f"{fault} (wrong in title 2)"]
        assert judged(disc, expected) == wrong

    @pytest.mark.parametrize(
        ("spoil", "failure"),
        [
            pytest.param(
                lambda disc: disc["playlists"]["00004"]["subpaths"].clear(),
                "title 1: PlayList 00004: its pop-up menu is the IG stream of a sub-path "
                "(clip None)",
                id="missing from one copy",
            ),
            pytest.param(
                lambda disc: disc["playlists"]["00004"].update(uo_mask=forbidding(24)),
                "title 1: PlayList 00004: lets the pop-up key work",
                id="key forbidden",
            ),
            pytest.param(
                lambda disc: disc["clips"]["00013"]["clip_info"].update(application_type=1),
                "clip 00013: no EP table",
                id="type of a movie",
            ),
            pytest.param(
                lambda disc: disc["clips"]["00013"]["clip_info"].update(application_type=6),
                "clip 00013: no EP table",
                id="type of text subtitles",
            ),
            pytest.param(
                lambda disc: disc["streams"]["00013"].update(video_pid="0x1011"),
                "clip 00013: no EP table",
                id="a video in the clip",
            ),
            pytest.param(
                lambda disc: disc["clips"]["00013"].update(cpi_type=1),
                "clip 00013: a menu alone, read whole (no EP table)",
                id="an EP table announced",
            ),
            pytest.param(
                lambda disc: TestPopup.composition(disc, 5).update(stream_model="multiplexed"),
                "title 1: clip 00015: one whole pop-up menu, read before the movie starts "
                "(multiplexed, popup, epoch_start)",
                id="multiplexed",
            ),
            pytest.param(
                lambda disc: TestPopup.composition(disc, 1).update(
                    user_interface_model="always_on"
                ),
                "title 1: clip 00011: one whole pop-up menu, read before the movie starts "
                "(out_of_mux, always_on, epoch_start)",
                id="always on",
            ),
            pytest.param(
                lambda disc: TestPopup.composition(disc, 1).update(user_timeout_duration=1),
                "title 1: clip 00011: the menu stays on the screen until a key closes it",
                id="time-out",
            ),
            pytest.param(
                lambda disc: disc["streams"]["00011"]["pmt"]["streams"][0].update(type="0x90"),
                "title 1: clip 00011: its tables name the IG stream of the menu, and nothing else",
                id="tables that name subtitles",
            ),
            pytest.param(
                lambda disc: TestPopup.at_ten_minutes(disc, 3),
                "title 1: PlayList 00003: the menu of clip 00013 is there at a time of the movie",
                id="times outside the movie",
            ),
            pytest.param(
                lambda disc: disc["playlists"]["00003"]["subpaths"][0]["items"][0].update(
                    in_time=27_001
                ),
                "title 1: PlayList 00003: plays clip 00013 from 27001 to 72000, where its menu is",
                id="times that are not those of the clip",
            ),
            pytest.param(
                lambda disc: disc["streams"]["00014"]["ig"]["objects"][3].update(w=WIDTH + 30),
                "title 1: clip 00014: 11 pictures on the screen, one button each, none on another",
                id="states of two sizes in one copy",
            ),
            pytest.param(
                lambda disc: disc["playlists"]["00003"]["marks"].pop(),
                "title 1: PlayList 00003, 00004, 00005 as 00001 but for the order of the tracks",
                id="a chapter missing from one copy",
            ),
            pytest.param(
                lambda disc: play_popup(disc["playlists"]["00006"], "00011"),
                "title 2: no pop-up menu",
                id="a menu that nobody asked for",
            ),
        ],
    )
    def test_each_fault_of_what_carries_it_is_named(self, spoil: Any, failure: str) -> None:
        disc = self.disc()
        spoil(disc)
        found = judged(disc, self.expected())
        # the pictures of a copy that are wrong are not those of the others either
        assert [text for text in found if "looks like" not in text] == [failure]

    @pytest.mark.parametrize(
        ("spoil", "failure"),
        [
            pytest.param(
                lambda ics: ics.update(width=1280, height=720),
                "graphics plane 1280x720",
                id="another size",
            ),
            pytest.param(
                lambda ics: ics["pages"][0].update(default_selected=6),
                "default button 6 (expected 0)",
                id="another default button",
            ),
            pytest.param(
                lambda ics: ics["pages"][0]["bogs"][6]["buttons"][0].update(y=TOP - 200),
                f"position ({LEFT + 6 * STEP}, {TOP - 200})",
                id="a button that has moved",
            ),
            pytest.param(
                lambda ics: ics["pages"][0]["bogs"][6]["buttons"][0]["neighbors"].update(up=0),
                "neighbors {'up': 0, 'down': 6, 'left': 5, 'right': 7}",
                id="a key that leads elsewhere",
            ),
        ],
    )
    def test_a_menu_that_is_not_the_one_asked_for(self, spoil: Any, failure: str) -> None:
        """In all the clips, what is wrong is named; in one of them, the menu is not the same from
        one PlayList of the movie to another.
        """
        disc = self.disc()
        for number in self.ORDERS:
            spoil(self.composition(disc, number))
        (found,) = judged(disc, self.expected())
        assert found.startswith("pop-up menu of title 1") and found.endswith(f": {failure}")
        disc = self.disc()
        spoil(self.composition(disc, 4))
        assert judged(disc, self.expected()) == [
            "title 1: the menu of clip 00014 looks like that of clip 00011"
        ]

    def test_buttons_in_one_group(self) -> None:
        disc = self.disc()
        for number in self.ORDERS:
            groups = self.composition(disc, number)["pages"][0]["bogs"]
            groups[2]["buttons"] += groups.pop(3)["buttons"]
        faults = (
            "10 pictures on the screen, one button each, none on another",
            "each arrow leads to a button of another group, or nowhere",
        )
        assert judged(disc, self.expected()) == [
            f"title 1: clip {name}: {fault}" for name in self.CLIPS.values() for fault in faults
        ]

    @pytest.mark.parametrize(
        "commands",
        [
            pytest.param([POPUP_OFF], id="the button is not put back"),
            pytest.param([enable_button(1)], id="the menu stays"),
            pytest.param([POPUP_OFF, enable_button(1)], id="put back once the menu is closed"),
            pytest.param([enable_button(0), POPUP_OFF], id="another button put back"),
            pytest.param([], id="nothing"),
        ],
    )
    def test_a_relay_that_does_not_do_its_part(self, commands: list[Command]) -> None:
        """The chapter is the right one: what is wrong is the menu, now or as it opens next."""
        disc = self.disc()
        groups = self.composition(disc, 4)["pages"][0]["bogs"]
        groups[1]["buttons"][1]["commands"] = commands
        assert judged(disc, self.expected()) == [
            "title 1: clip 00014: 2 relays, each behind its button, that no key reaches",
            "pop-up menu of title 1 / 'Scene 3': goes to chapter 3, the movie not started again "
            "(wrong in PlayList 00004)",
        ]

    @pytest.mark.parametrize(
        ("commands", "right"),
        [
            pytest.param([POPUP_OFF], True, id="never run"),
            pytest.param(
                [enable_button(13), link_mark(1), enable_button(6), POPUP_OFF], False,
                id="the movie jumps",
            ),
            pytest.param(
                [enable_button(13), link_mark(0), enable_button(6), POPUP_OFF], False,
                id="it starts again",
            ),
            pytest.param([enable_button(13), POPUP_OFF], False, id="left in the place of it"),
            pytest.param(
                [enable_button(13), POPUP_OFF, enable_button(6)], False,
                id="its button put back where only libbluray comes",
            ),
            pytest.param([enable_button(13)], False, id="a key can keep it from running"),
        ],
    )  # fmt: skip
    def test_a_relay_of_a_button_that_only_closes_the_menu(
        self, commands: list[Command], right: bool
    ) -> None:
        """The menu closes each time, and this one does its part. What is wrong is that the movie
        has jumped, that the button is not there as the menu opens next, or that all depends on the
        relay in libbluray too.
        """
        disc = self.disc()
        for number in self.ORDERS:
            group = self.composition(disc, number)["pages"][0]["bogs"][6]["buttons"]
            (close,) = group
            ways = {**close["neighbors"], "up": 13, "down": 13}
            relay = {**close, "id": 13, "numeric": 0xFFFF, "auto_action": True, "neighbors": ways}
            group.append({**relay, "commands": [enable_button(6), POPUP_OFF]})
            close["commands"] = commands
        wrong = "the menu closes (wrong in PlayList 00001, 00003, 00004, 00005)"
        assert judged(disc, self.expected()) == (
            [] if right else [f"pop-up menu of title 1 / 'Close': {wrong}"]
        )

    def test_a_relay_that_waits_for_a_key(self) -> None:
        """Enabled, it is not run by itself: it is one more button of the group."""
        disc = self.disc()
        groups = self.composition(disc, 4)["pages"][0]["bogs"]
        groups[1]["buttons"][1].update(auto_action=False)
        assert judged(disc, self.expected()) == [
            "title 1: clip 00014: 11 pictures on the screen, one button each, none on another",
            "title 1: the menu of clip 00014 looks like that of clip 00011",
            "pop-up menu of title 1 / 'Scene 3': goes to chapter 3, the movie not started again "
            "(wrong in PlayList 00004)",
        ]

    def test_a_button_that_is_missing(self) -> None:
        disc = self.disc()
        for number in self.ORDERS:
            groups = self.composition(disc, number)["pages"][0]["bogs"]
            del groups[8]
            groups[7]["buttons"][0]["neighbors"]["right"] = 7  # nothing leads to it
        assert judged(disc, self.expected()) == ["pop-up menu of title 1: 8 buttons (expected 9)"]

    def test_a_menu_that_was_asked_for_and_is_not_there(self) -> None:
        disc = self.disc()
        for number in self.ORDERS:
            found = disc["playlists"][f"{number:05d}"]
            found["subpaths"], found["items"][0]["streams"][-1:] = [], []
        assert judged(disc, self.expected()) == [
            f"title 1: PlayList {number:05d}: its pop-up menu is the IG stream of a sub-path "
            "(clip None)"
            for number in self.ORDERS
        ]

    def test_a_movie_without_subtitles_only_asks_for_its_sound(self) -> None:
        """There is nothing to show or hide: the lone command is right on such a movie."""
        expected, disc = self.expected(), self.disc()
        film, bonus = expected.titles
        assert film.popup is not None
        texts = ("Subtitles 2", "No subtitles")
        kept = tuple(button for button in film.popup.buttons if button.label not in texts)
        popup = dataclasses.replace(film.popup, buttons=kept)
        film = dataclasses.replace(film, subtitles=0, popup=popup)
        expected = dataclasses.replace(expected, titles=(film, bonus))
        del disc["playlists"]["00004"], disc["playlists"]["00005"]
        for number in (0, 4):
            play = play_pl if number == 0 else (lambda played: play_pl_mark(played, 1))
            disc["mobj"]["objects"][number]["commands"] = [
                if_equal(self.SOUND, 2), goto(5), set_stream(audio=1), play(1), goto(7),
                set_stream(audio=1), play(3), jump_title(3),
            ]  # fmt: skip
        for number in (1, 3):
            del disc["playlists"][f"{number:05d}"]["items"][0]["streams"][3:5]
            sounds, _ = self.ORDERS[number]
            for label, track in (("Sound 1", 1), ("Sound 2", 2)):
                asked = set_stream(audio=sounds.index(track) + 1)
                commands = [asked, move(self.SOUND, track), POPUP_OFF]
                self.button(disc, number, label)["commands"] = commands
            groups = self.composition(disc, number)["pages"][0]["bogs"]
            del groups[4:6]
            groups[3]["buttons"][0]["neighbors"]["right"] = 6
            groups[4]["buttons"][0]["neighbors"]["left"] = 3
        names = {"Sound 2": {"right": "Close"}, "Close": {"left": "Sound 2"}}
        near = tuple(
            dataclasses.replace(button, neighbors={**button.neighbors, **names.get(button.id, {})})
            for button in popup.buttons
        )
        film = dataclasses.replace(film, popup=dataclasses.replace(popup, buttons=near))
        expected = dataclasses.replace(expected, titles=(film, bonus))
        checks = check_disc(expected, disc)
        assert failures(checks) == []
        assert "pop-up menu of title 1 / 'Sound 2': the same in the 2 PlayLists of the movie" in [
            check.text for check in checks
        ]


class TestNoPopup:
    """A disc without a pop-up menu: nothing is said of what nobody thinks of, unless the disc has
    what was not asked for.
    """

    def test_the_checks_are_those_that_they_always_were(self) -> None:
        texts = [check.text for check in check_disc(EXPECTED, coherent_disc())]
        assert not any("pop-up" in text for text in texts)

    @pytest.mark.parametrize("multiplexed", [False, True], ids=["in a sub-path", "in the movie"])
    def test_a_popup_that_nobody_asked_for_is_named(self, multiplexed: bool) -> None:
        disc = coherent_disc()
        play_popup(disc["playlists"]["00001"], "00011")
        if multiplexed:
            disc["playlists"]["00001"]["subpaths"].clear()
            disc["playlists"]["00001"]["items"][0]["streams"][-1].update(entry_type=1)
        else:
            disc["clips"]["00011"], disc["streams"]["00011"] = menu_clip([[POPUP_OFF]])
        assert judged(disc) == ["title 1: no pop-up menu"]

    @pytest.mark.parametrize(
        ("stream", "interface", "fault"),
        [
            ("multiplexed", "always_on", None),
            ("multiplexed", "popup", "('multiplexed', 'popup')"),
            ("out_of_mux", "always_on", "('out_of_mux', 'always_on')"),
            ("out_of_mux", "popup", "('out_of_mux', 'popup')"),
        ],
    )
    def test_a_menu_of_the_disc_that_waits_for_the_key_is_named(
        self, stream: str, interface: str, fault: str | None
    ) -> None:
        """It would show its picture and no button until the pop-up key is pressed."""
        disc = coherent_disc()
        disc["streams"]["00002"]["ig"]["ics"].update(
            stream_model=stream, user_interface_model=interface
        )
        named = [f"menu Main: always on, in the clip of its picture {fault}"] if fault else []
        assert judged(disc) == named


# --------------------------------------------------------------------------- #
# A chapter reached through the title of its movie
# --------------------------------------------------------------------------- #
def through_titles(disc: dict[str, Any]) -> dict[str, Any]:
    """The coherent disc as BDStyler writes it now: « Scene 2 » goes to its chapter through the
    title of the movie, whose object goes on to that of the chapter (``bdmv.chapter_jumps``).
    """
    objects = disc["mobj"]["objects"]
    menu_button(disc, 1)["commands"][1:] = [move(CHAPTER, 2), jump_title(1)]
    objects[4]["commands"][:0] = [move(CHAPTER, 0)]
    objects[0]["commands"][:0] = [if_equal(CHAPTER, 2), jump_object(4)]
    return disc


def shifted(commands: list[Command], moved: int) -> list[Command]:
    """``commands``, their jumps within their object moved by ``moved`` commands."""
    return [
        goto(command[1] + moved) if command[0] == goto(0)[0] else command for command in commands
    ]


def copied(*, relocated: bool) -> dict[str, Any]:
    """A disc where the movie plays the copy that lists the kept subtitle track first, its chapter
    too (``relocated``: the jumps of the chapter's object moved with what was put before them).
    """
    disc = coherent_disc()
    disc["playlists"]["00003"] = playlist("00001", ["video", "audio", "pg"], marks=2)
    title = branched(play_pl(1), play_pl(3), track=1)
    chapter = branched(play_pl_mark(1, 1), play_pl_mark(3, 1), track=1)
    objects = disc["mobj"]["objects"]
    objects[0]["commands"] = [
        if_equal(CHAPTER, 2), jump_object(4), *shifted(title, 2), jump_title(2)
    ]  # fmt: skip
    objects[4]["commands"] = [
        move(CHAPTER, 0), *shifted(chapter, 1 if relocated else 0), jump_title(2)
    ]  # fmt: skip
    menu_button(disc, 1)["commands"][1:] = [move(CHAPTER, 2), jump_title(1)]
    return disc


class TestThroughTitles:
    OTHERWISE = (
        "menu Main / 'Scene 2': the chapter starts with the PlayList and the tracks of the movie"
    )

    def test_the_disc_passes_every_check(self) -> None:
        checks = check_disc(EXPECTED, through_titles(coherent_disc()))
        assert failures(checks) == []
        texts = [check.text for check in checks]
        chapter = (
            "menu Main / 'Scene 2': chapter 2 of title 1 -> PLAY_PL_PM (1, 2) (expected (1, 2))"
        )
        assert chapter in texts
        assert "menu Main / 'Scene 2': audio setting 1 (expected 1)" in texts

    def test_a_title_that_does_not_go_on_to_the_chapter(self) -> None:
        disc = through_titles(coherent_disc())
        del disc["mobj"]["objects"][0]["commands"][:2]
        assert judged(disc) == [
            "menu Main / 'Scene 2': chapter 2 of title 1 -> PLAY_PL_PM None (expected (1, 2))"
        ]

    def test_a_chapter_object_that_leaves_the_chapter_asked_for(self) -> None:
        disc = through_titles(coherent_disc())
        del disc["mobj"]["objects"][4]["commands"][0]
        assert judged(disc) == [
            "menu Main / 'Scene 2': the movie starts at its beginning the next time"
        ]

    def test_the_way_to_a_chapter_is_not_where_the_movie_ends(self) -> None:
        """The jump of the title to the object of a chapter only runs when that chapter is asked
        for: a movie that leads nowhere when it ends stays so.
        """
        disc = through_titles(coherent_disc())
        for number in (0, 4):
            assert disc["mobj"]["objects"][number]["commands"].pop() == jump_title(2)
        film = dataclasses.replace(EXPECTED.titles[0], end=None)
        assert judged(disc, dataclasses.replace(EXPECTED, titles=(film,))) == []

    def test_a_title_button_that_asks_for_a_chapter(self) -> None:
        disc = through_titles(coherent_disc())
        menu_button(disc, 0)["commands"].insert(-1, move(CHAPTER, 2))
        assert judged(disc) == [
            "menu Main / 'Play': -> title 1 at PLAY_PL_PM (1, 2) (expected 1)"
        ]  # fmt: skip

    def test_the_top_menu_leaves_a_chapter_asked_for(self) -> None:
        disc = through_titles(coherent_disc())
        disc["mobj"]["objects"][3]["commands"].insert(0, move(CHAPTER, 2))
        assert judged(disc) == ["Top Menu: the movies start at their beginning afterwards"]

    def test_a_button_that_stays_leaves_a_chapter_asked_for(self) -> None:
        disc = through_titles(coherent_disc())
        menu_button(disc, 1)["commands"] = [set_stream(audio=1), move(CHAPTER, 2)]
        play, scene = EXPECTED.menus[0].buttons
        stays = (play, dataclasses.replace(scene, jump=None))
        menu = dataclasses.replace(EXPECTED.menus[0], buttons=stays)
        assert judged(disc, dataclasses.replace(EXPECTED, menus=(menu,))) == [
            "menu Main / 'Scene 2': the movies start at their beginning afterwards"
        ]

    def test_a_chapter_that_plays_another_copy_of_the_movie(self) -> None:
        disc = through_titles(coherent_disc())
        disc["playlists"]["00003"] = playlist("00001", ["video", "audio", "pg"], marks=2)
        commands = disc["mobj"]["objects"][4]["commands"]
        commands[commands.index(play_pl_mark(1, 1))] = play_pl_mark(3, 1)
        assert judged(disc) == [self.OTHERWISE]

    def test_a_chapter_that_keeps_the_choice_of_a_button(self) -> None:
        assert judged(copied(relocated=True)) == []

    def test_a_chapter_that_loses_the_choice_of_another_button(self) -> None:
        """The jumps of its object did not move with what was put before them: only a chapter
        chosen after subtitles shows it, which plays the movie again from the chapter.
        """
        assert judged(copied(relocated=False)) == [
            "menu Main / 'Scene 2': started at a chapter, the movie ends and leaves the "
            "registers as usual"
        ]

    def test_a_jump_behind_a_comparison_in_a_button_is_a_jump(self) -> None:
        disc = through_titles(coherent_disc())
        menu_button(disc, 0)["commands"][-1:-1] = [if_equal(KEPT, 1), jump_object(4)]
        assert judged(disc) == [
            "menu Main / 'Play': -> title 1 at PLAY_PL_PM (1, 2) (expected 1)"
        ]  # fmt: skip

    def test_a_title_that_goes_on_to_each_chapter_of_a_long_movie(self) -> None:
        """A comparison for each, and the chapter asked for is the last one looked at."""
        disc = through_titles(coherent_disc())
        others = [
            command
            for chapter in range(3, 1000)
            for command in (if_equal(CHAPTER, chapter), jump_object(4))
        ]
        disc["mobj"]["objects"][0]["commands"][:0] = others
        assert judged(disc) == []

    def test_a_title_that_reaches_a_chapter_through_a_goto(self) -> None:
        """The way to a chapter, wherever its jump is, is not where the movie ends."""
        disc = through_titles(coherent_disc())
        commands = disc["mobj"]["objects"][0]["commands"]
        commands[1:2] = [goto(3), goto(4), jump_object(4)]
        assert judged(disc) == []

    def test_what_follows_the_jump_of_a_button_is_not_run(self) -> None:
        disc = through_titles(coherent_disc())
        menu_button(disc, 0)["commands"].append(jump_object(4))
        assert judged(disc) == []

    def test_a_chapter_that_loses_choices_made_together(self) -> None:
        """Its object turns the subtitles off once a sound and subtitles were both chosen."""
        disc = through_titles(coherent_disc())
        menu_button(disc, 0)["commands"].insert(0, move(SOUND, 2))
        commands = disc["mobj"]["objects"][4]["commands"]
        play = commands.index(play_pl_mark(1, 1))
        commands[play:play] = [
            if_equal(SOUND, 2), goto(play + 3), goto(play + 5),
            if_equal(KEPT, 1), set_stream(subtitle=0),
        ]  # fmt: skip
        assert judged(disc) == [self.OTHERWISE]

    @pytest.mark.parametrize(
        "ending", ["plays again", "plays twice", "goes to the movie", "keeps the choice"]
    )
    def test_a_chapter_that_ends_unlike_the_movie(self, ending: str) -> None:
        disc = through_titles(coherent_disc())
        commands = disc["mobj"]["objects"][4]["commands"]
        if ending == "plays again":
            commands[-1] = goto(commands.index(play_pl_mark(1, 1)))
        elif ending == "plays twice":  # and then goes where the movie goes
            commands.insert(-1, play_pl_mark(1, 1))
        elif ending == "goes to the movie":
            commands[-1] = jump_title(1)
        else:  # the register that says that the button chose the tracks
            del commands[commands.index(move(CHOSE, 0))]
        assert judged(disc) == [
            "menu Main / 'Scene 2': started at a chapter, the movie ends and leaves the "
            "registers as usual"
        ]

    def test_a_chapter_button_that_enters_another_title(self) -> None:
        disc = through_titles(coherent_disc())
        disc["index"]["titles"].insert(1, {"playback": "movie", "movie_object": 5})
        objects = disc["mobj"]["objects"]
        objects.append({"commands": list(objects[0]["commands"])})  # the same movie again
        for item in objects:
            item["commands"][:] = [
                jump_title(3) if command == jump_title(2) else command
                for command in item["commands"]
            ]
        menu_button(disc, 1)["commands"][-1] = jump_title(2)
        film = EXPECTED.titles[0]
        again = dataclasses.replace(film, name="Film 2")
        assert judged(disc, dataclasses.replace(EXPECTED, titles=(film, again))) == [
            "menu Main / 'Scene 2': chapter 2 of title 1 -> PLAY_PL_PM (1, 2) through title 2 "
            "(expected (1, 2))"
        ]

    def test_a_button_for_chapter_1_that_asks_for_another(self) -> None:
        disc = through_titles(coherent_disc())
        play, scene = EXPECTED.menus[0].buttons
        buttons = (play, dataclasses.replace(scene, jump="chapter:1:1"))
        menu = dataclasses.replace(EXPECTED.menus[0], buttons=buttons)
        assert judged(disc, dataclasses.replace(EXPECTED, menus=(menu,))) == [
            "menu Main / 'Scene 2': chapter 1 -> title 1 at PLAY_PL_PM (1, 2) (expected 1)"
        ]

    def test_a_chapter_that_goes_to_another_mark_once_a_track_is_chosen(self) -> None:
        disc = copied(relocated=True)
        commands = disc["mobj"]["objects"][4]["commands"]
        commands[commands.index(play_pl_mark(3, 1))] = play_pl_mark(3, 2)
        assert judged(disc) == [self.OTHERWISE]
