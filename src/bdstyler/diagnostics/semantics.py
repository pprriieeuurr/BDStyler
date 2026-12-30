"""Does a disc do what was asked of it? Checks of a disc read back by :mod:`.bdparse`.

The expectations (:class:`ExpectedDisc`) describe the disc in its own terms: movies, menus,
buttons and destinations. :mod:`.expectations` derives them from BDStyler's plan, with code of its
own; they could as well be written by hand.

Each check is named (:class:`Check`): the list tells what was verified, not only what failed.
The layout expected is the one BDStyler promises: the movies are the first titles of the index,
the menus come after them, each menu is a PlayList held on its picture with an IG stream. The
jumps are replayed statically, conditions aside: what a command does is read from its immediate
operands, as libbluray would execute it. A jump to a movie is followed into the object of its
title, with the numbers that the commands put in registers: it is there that a chapter is reached
(:mod:`bdstyler.bdmv.chapter_jumps`). The chapter has to start there as the movie starts but for
the chapter, and to be asked for once (:meth:`_Judge.arrived`). The sound and subtitle tracks a
movie starts with are found by running the commands (:class:`_Machine`), registers and conditions
included: before any choice, and after each button that chooses some, which the disc keeps. A
track is judged twice: by the number asked for, as libbluray takes it, and by the first track
listed by the PlayList that plays, which a set-top player plays or shows whatever the number
(docs/QUALIFICATION.md §5). The track number ``N`` of a title is its ``N``-th one as BDStyler
multiplexes them, from :data:`AUDIO_PID` on for the sound and :data:`PG_PID` on for the subtitles.

The pop-up menu of a movie (:mod:`.popup`) is judged in every PlayList that plays the movie: its
buttons choose a track by its place in the PlayList that plays, which is not the same in all. A
button is run twice there. First as a set-top player should, by the guide of an authoring program:
it is left at the command that goes to a chapter, after which its relay runs, and at the one that
closes the menu, after which nothing does (docs/QUALIFICATION.md §5: seen on a player for the second
only). Then to its end, as libbluray does, without its relay. One that stays in the movie has to end
alike both times. The next movies then start with the tracks that it chose, and with their others as
if nobody had pressed it.

Without expectations (a disc whose project is unknown), :func:`check_files` makes the checks that
need nothing but the disc: do its files agree with one another?
"""

from __future__ import annotations

import operator
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import Any

from bdstyler.diagnostics.audio_types import ExpectedSound, check_sounds
from bdstyler.diagnostics.bdparse import Command, Instruction, immediate_operands, stream_setting
from bdstyler.diagnostics.popup import (
    MENU_CLIP,
    check_carried,
    check_page,
    menu_buttons,
    menu_clip_of,
    relays_of,
)
from bdstyler.diagnostics.video_format import Video, check_video_format

DIRECTIONS = ("up", "down", "left", "right")
IG_PID = "0x1400"
AUDIO_PID = 0x1100  # of the first sound track of a movie: the next ones follow
PG_PID = 0x1200  # of the first subtitle track of a movie: the next ones follow
NO_OBJECT = 0xFFFF
#: Default button of a page that names none: the player keeps the button of its register PSR 10.
NO_BUTTON = 0xFFFF
#: The palette entry that the format keeps transparent: a palette does not define it. libbluray
#: takes it as it is written; a set-top player drew no button of the menus whose palette did
#: (docs/QUALIFICATION.md §5).
TRANSPARENT_ENTRY = 0xFF
#: The register that says which subtitles are shown, as a command names it, and the bit of it that
#: says whether they are.
_PSR_SUBTITLES = 0x80000002
_SHOWN = 0x80000000
_TRACK = 0xFFF  # in that register: the number of the track


@dataclass(frozen=True, slots=True, kw_only=True)
class ExpectedButton:
    """A button: position and size, then what it does once activated.

    ``jump``: ``"title:N"``, ``"chapter:N:C"`` (movie ``N``, chapter ``C`` from 1),
    ``"menu:ID"``, or ``None`` when the button stays in its menu. ``audio`` and ``subtitle`` are
    the streams set before the jump (``subtitle`` 0: subtitles off), ``None`` when unchanged;
    the disc keeps them for the movies started afterwards.
    ``neighbors``: the button reached by each arrow key; a missing direction keeps the selection
    on the button itself.
    """

    id: str
    label: str
    x: int
    y: int
    width: int
    height: int
    jump: str | None = None
    audio: int | None = None
    subtitle: int | None = None
    neighbors: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class ExpectedMenu:
    """A menu. It holds a picture, unless it moves (:attr:`moves`): ``music``, it plays a sound
    track; ``video`` (since 2.8.0), a video behind it. Its clip then plays again and again.
    """

    id: str
    name: str
    default: str  # button selected when the menu opens
    buttons: tuple[ExpectedButton, ...]
    width: int = 1920
    height: int = 1080
    music: bool = False
    video: bool = False

    @property
    def moves(self) -> bool:
        return self.music or self.video


@dataclass(frozen=True, slots=True, kw_only=True)
class ExpectedTitle:
    """A movie: its chapters, audio and subtitle tracks, and where its end leads.

    ``end``: a destination as for :class:`ExpectedButton`, or ``"stop"``. ``default_subtitle``:
    the subtitle track shown when the movie starts (``None``: subtitles off). ``audio`` is the
    number of sound tracks; ``sounds`` says what each one is, as the PMT, the clip information
    and the PlayList must declare it (:mod:`.audio_types`), for a movie that keeps a DTS track
    or writes LPCM (EXPERIMENTAL) and for no other: empty, its sound is not judged further.
    """

    name: str
    chapters: int
    audio: int
    subtitles: int = 0
    default_subtitle: int | None = None
    end: str | None = None
    sounds: tuple[ExpectedSound, ...] = ()
    #: The menu that the pop-up key shows over the movie (EXPERIMENTAL); ``None``: none. A jump of
    #: one of its buttons to this very movie changes the chapter without starting it again.
    popup: ExpectedMenu | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ExpectedDisc:
    titles: tuple[ExpectedTitle, ...]
    menus: tuple[ExpectedMenu, ...]
    first_play: str | None  # destination of the disc insertion
    top_menu: str | None  # destination of the remote's "Menu" key
    #: The video format code and the frame rate code that the index, the clips, the PlayLists and
    #: the menus must declare (:mod:`.video_format`); ``None``: the format is not judged, as for a
    #: 1920 x 1080 disc, and no check of it is made.
    video: Video | None = None


@dataclass(frozen=True, slots=True)
class Check:
    ok: bool
    text: str


def failures(checks: Sequence[Check]) -> list[str]:
    return [check.text for check in checks if not check.ok]


def check_files(disc: Mapping[str, Any]) -> list[Check]:
    """The checks of ``disc`` that need no expectation: do its files agree with one another?

    The lengths written in the navigation files, the EP tables against the real keyframes, the
    packets declared and found, the synchronization, the CRCs of the PAT and the PMT, the
    arrival times, the palettes of the buttons and the ``BACKUP`` copies: what any disc must
    satisfy, whatever it was asked to do. :func:`check_disc` makes them too, among the others.
    """
    return _Files(disc).run()


def check_disc(expected: ExpectedDisc, disc: Mapping[str, Any]) -> list[Check]:
    """All the checks of ``disc`` (a result of :func:`.bdparse.read_disc`) against ``expected``."""
    return _Judge(expected, disc).run()


_COMPARISONS: dict[int, Callable[[int, int], bool]] = {
    2: operator.eq,
    3: operator.ne,
    4: operator.ge,
    5: operator.gt,
    6: operator.le,
    7: operator.lt,
}
#: More commands than an object of a disc runs through: that of a title asks one comparison for
#: each chapter that the disc goes to from elsewhere, 998 at most. A loop without end stops here.
_STEPS = 4000


@dataclass(frozen=True, slots=True)
class _Start:
    """What the object of the title of a movie does (:meth:`_Judge.started`)."""

    outcome: tuple[str, int, int] | None  # where it stops first: the PlayList that it plays
    tracks: tuple[int | None, int | None, bool | None]  # asked for: sound, subtitles, shown
    left: Mapping[int, int]  # the registers that movie objects compare, when it stops there
    end: tuple[str, int, int] | None  # where it goes after its PlayList
    ends: Mapping[int, int]  # those registers then


@dataclass(frozen=True, slots=True)
class _Jump:
    """Where commands lead."""

    title: int | None = None  # of their JUMP_TITLE
    #: (PlayList, chapter from 1) where they start a movie, when not at its beginning
    chapter: tuple[int, int] | None = None
    wrong: tuple[str, ...] = ()  # what is wrong on the way, whatever was asked for


#: Where a set-top player leaves the commands of a button: it runs nothing of what follows.
_LEAVES = ("BREAK", "LINK_MK", "LINK_PI", "SET_BUTTON_PAGE", "POPUP_OFF")
#: What a button of a pop-up menu may run while its movie goes on.
_OVER_A_MOVIE = ("NOP", "MOVE", "SET_STREAM", "ENABLE_BUTTON", "LINK_MK", "POPUP_OFF")


@dataclass
class _Machine:
    """The part of a player that decides which sound track plays and which subtitles show: the
    general registers (zero when the disc is loaded) and the stream settings, under the commands
    of the disc.
    """

    objects: Sequence[Mapping[str, Any]]
    registers: dict[int, int] = field(default_factory=dict)
    subtitle: int | None = None  # number set by the last command that gave one
    shown: bool | None = None  # None until a command sets it
    audio: int | None = None  # sound track number set by the last command that gave one
    # Of the button of a pop-up menu, ``None`` for any other commands: what the buttons of its group
    # run by themselves, by number (nothing for itself, which waits for a key).
    group: Mapping[int, Sequence[Command]] | None = None
    goes_on: bool = False  # as libbluray, where a set-top player leaves the button
    button: int = -1  # the one that its group shows: itself, then the last one enabled
    mark: int | None = None  # of the PlayList that plays: the last one the movie was sent to
    closed: bool = False  # a command closed the menu
    #: Goes on past the first PlayList that it plays, to the end of its object or a second one.
    through: bool = False
    #: Going through: what had happened when it came to the first PlayList, as ``run`` says it,
    #: and the sound, the subtitles and the registers then.
    passed: tuple[Any, ...] | None = None

    def copy(self) -> _Machine:
        return replace(self, registers=dict(self.registers))

    def as_libbluray(self) -> _Machine:
        """The same before a button of a pop-up menu, going on where a set-top player leaves it.
        Its relay may never run there: a key or the mouse can select another button in between.
        """
        return replace(self.copy(), goes_on=True, group=dict.fromkeys(self.group or {}, ()))

    def left(self) -> tuple[Any, ...]:
        """All that a button of a pop-up menu has changed."""
        tracks = (self.registers, self.audio, self.subtitle, self.shown)
        return (*tracks, self.mark, self.button, self.closed)

    def run(self, commands: Sequence[Command]) -> tuple[str, int, int] | None:
        """Runs ``commands`` (and the objects they jump to) until they play a PlayList, jump to a
        title or to an object that the machine does not have, or break off: the name of that command
        and its operands; ``None`` if they end without. Those of a button of a pop-up menu end where
        it closes the menu, or sends the movie to a mark: its relay then runs if it was enabled.
        libbluray goes on past both (:attr:`goes_on`).

        A button of a pop-up menu stops as well at what it has no reason to run, and at what this
        machine does not follow, rather than being said to do what comes after: a command that has
        a player leave it, that changes the button of another group, that reads a register of which
        the disc does not say what it holds.
        """
        position = 0
        for _ in range(_STEPS):
            if not 0 <= position < len(commands):
                relay = (self.group or {}).get(self.button)
                if not relay:
                    return None
                commands, position = relay, 0
                continue
            instruction = Instruction.decode(commands[position][0])
            first, second, known = self.operands(commands[position])
            if self.group is not None and not known:
                return instruction.name, first, second
            if instruction.group == 1:  # a comparison: false, it skips the next command
                compare = _COMPARISONS.get(instruction.compare_option)
                if compare is None:
                    return None
                position += 1 if compare(first, second) else 2
                continue
            name = instruction.name
            if self.through and self.passed is None and name in ("PLAY_PL", "PLAY_PL_PM"):
                tracks = (self.audio, self.subtitle, self.shown)
                self.passed = (name, first, second), tracks, dict(self.registers)
                position += 1
                continue
            if name in ("PLAY_PL", "PLAY_PL_PM", "JUMP_TITLE", "BREAK"):
                return name, first, second
            if name == "JUMP_OBJECT":
                if not 0 <= first < len(self.objects):
                    return name, first, second
                commands, position = self.objects[first]["commands"], 0
                continue
            if name == "GOTO":
                position = first
                continue
            if self.group is not None and name not in _OVER_A_MOVIE:
                return name, first, second
            if name == "MOVE" and not instruction.immediate_dst:
                self.registers[commands[position][1]] = second
            if name == "ENABLE_BUTTON":
                if self.group is not None and first not in self.group:
                    return name, first, second
                self.button = first
            if name == "LINK_MK":
                self.mark = first
                if not self.goes_on:
                    position = len(commands)
                    continue
            if name == "POPUP_OFF":
                self.closed = True
                if not self.goes_on:
                    return None
            setting = stream_setting(commands[position])
            if setting is not None:
                self.audio = setting.audio if setting.audio is not None else self.audio
                self.subtitle = setting.subtitle if setting.subtitle is not None else self.subtitle
                self.shown = setting.subtitle_shown
                state = self.registers.get(_PSR_SUBTITLES)
                if state is not None:  # known: the next commands may look at it
                    number = state & _TRACK if setting.subtitle is None else setting.subtitle
                    self.registers[_PSR_SUBTITLES] = number | (_SHOWN if self.shown else 0)
            position += 1
        return None

    def operands(self, command: Command) -> tuple[int, int, bool]:
        """What the two operands of ``command`` are worth (0 for one that it does not say it has, as
        libbluray takes it), and whether the disc says so: a register that it reads was set before.
        """
        instruction = Instruction.decode(command[0])
        values, known = [0, 0], True
        immediate = (instruction.immediate_dst, instruction.immediate_src)
        for place in range(min(instruction.operand_count, 2)):
            values[place] = operand = command[1 + place]
            if not immediate[place]:
                values[place] = self.registers.get(operand, 0)
                written = place == 0 and instruction.name == "MOVE"
                known = known and (written or operand in self.registers)
        return values[0], values[1], known


def _played(outcome: tuple[str, int, int] | None) -> int | None:
    """PlayList that commands played, from what :meth:`_Machine.run` returned."""
    return outcome[1] if outcome and outcome[0] in ("PLAY_PL", "PLAY_PL_PM") else None


def _look(stream: Mapping[str, Any]) -> tuple[Any, ...]:
    """All that is seen of the menu of a clip: its plane, its page but for the commands, its
    pictures.
    """
    ig, ics = stream["ig"], stream["ig"]["ics"]
    page = ics["pages"][0]
    unseen = ("commands", "asm")
    buttons = [
        {key: value for key, value in button.items() if key not in unseen}
        for group in page["bogs"]
        for button in group["buttons"]
    ]
    opened = (ics["width"], ics["height"], page["default_selected"])
    return opened, buttons, ig["objects"], ig["palettes"]


def _choice(wanted: ExpectedButton) -> str:
    """The tracks that a button of a pop-up menu chooses, in words."""
    chosen = []
    if wanted.audio is not None:
        chosen.append(f"plays sound track {wanted.audio}")
    if wanted.subtitle is not None:
        number = wanted.subtitle
        chosen.append(f"shows subtitle track {number}" if number else "hides the subtitles")
    elif wanted.audio is not None:
        chosen.append("leaves the subtitles as they are")
    return ", ".join(chosen) or "leaves the tracks as they are"


def _in_playlists(wrong: set[int]) -> str:
    names = ", ".join(f"{number:05d}" for number in sorted(wrong))
    return f" (wrong in PlayList {names})" if wrong else ""


class _Files:
    """The checks that need nothing but the disc."""

    def __init__(self, disc: Mapping[str, Any]) -> None:
        self.disc = disc
        self.checks: list[Check] = []

    def check(self, ok: bool, text: str) -> None:
        self.checks.append(Check(bool(ok), text))

    def run(self) -> list[Check]:
        self.check_structure()
        self.check_clips()
        self.check_backup()
        return self.checks

    def check_structure(self) -> None:
        disc = self.disc
        self.check(disc["index"]["length_field_consistent"], "index.bdmv: consistent lengths")
        self.check(disc["mobj"]["length_field_consistent"], "MovieObject.bdmv: consistent lengths")
        for name, playlist in disc["playlists"].items():
            consistent = (
                playlist["playlist_length_consistent"]
                and playlist["marks_length_consistent"]
                and all(item["stn_length_consistent"] for item in playlist["items"])
            )
            self.check(consistent, f"{name}.mpls: consistent lengths")

    def check_clips(self) -> None:
        for name, clip in self.disc["clips"].items():
            stream = self.disc["streams"].get(name)
            if stream is None:
                self.check(False, f"clip {name}: no {name}.m2ts")
                continue
            maps = clip.get("ep_map") or []
            if maps:
                # the "fine" entries keep 17 bits of the packet number and 11 bits of the PTS
                found = sorted(
                    (spn & 0x1FFFF, (pts >> 9) & 0x7FF) for pts, spn in stream["keyframes"]
                )
                listed = sorted(
                    (value & 0x1FFFF, (value >> 17) & 0x7FF) for value in maps[0]["fine"]
                )
                self.check(
                    found == listed,
                    f"clip {name}: EP table ({len(listed)} entries) == real keyframes "
                    f"({len(found)})",
                )
            elif clip["clip_info"]["application_type"] == MENU_CLIP and not stream["video_pid"]:
                self.check(
                    not clip["cpi_type"], f"clip {name}: a menu alone, read whole (no EP table)"
                )
            else:
                self.check(False, f"clip {name}: no EP table")
            declared = clip["clip_info"]["source_packets"]
            self.check(
                declared == stream["source_packets"],
                f"clip {name}: {stream['source_packets']} source packets, {declared} declared",
            )
            self.check(
                stream["sync_errors"] == 0 and stream["aligned"],
                f"clip {name}: stream aligned on 192 bytes, without loss of sync",
            )
            pmt = stream.get("pmt") or {}
            self.check(
                bool(stream["pat_crc_ok"] and pmt.get("crc_ok")),
                f"clip {name}: valid CRCs of the PAT and the PMT",
            )
            self.check(stream["ats_regressions"] == 0, f"clip {name}: arrival times never go back")
            for palette in (stream.get("ig") or {}).get("palettes", ()):
                last = palette["max_index"]
                self.check(
                    last is None or last < TRANSPARENT_ENTRY,
                    f"clip {name}: palette {palette['id']} of the buttons defines entries up to "
                    f"{last} (expected: {TRANSPARENT_ENTRY - 1} at most, {TRANSPARENT_ENTRY} "
                    "stays transparent)",
                )

    def check_backup(self) -> None:
        for name, same in self.disc["backup_identical"].items():
            self.check(same, f"BACKUP/{name} identical to {name}")


class _Judge(_Files):
    def __init__(self, expected: ExpectedDisc, disc: Mapping[str, Any]) -> None:
        super().__init__(disc)
        self.expected = expected
        self.objects: list[dict[str, Any]] = disc["mobj"]["objects"]
        self.titles: list[dict[str, Any]] = disc["index"]["titles"]
        # BD title of each menu: the movies first, then the menus, in their order.
        self.menu_title = {
            menu.id: len(expected.titles) + number for number, menu in enumerate(expected.menus, 1)
        }
        self.sounds_over_a_movie = any(
            button.audio is not None
            for title in expected.titles
            if title.popup is not None
            for button in title.popup.buttons
        )
        self.starts: dict[tuple[int, int, int], tuple[Any, Any]] = {}  # found by starts_with
        # found by arrived, by title and registers; by started and by strays
        self.arrivals: dict[tuple[int | None, frozenset[tuple[int, int]]], _Jump] = {}
        self.runs: dict[tuple[int, frozenset[tuple[int, int]]], _Start] = {}
        self.strayed: dict[frozenset[tuple[int, int]], bool] = {}
        # PlayList that each BD title plays (the first PLAY_PL of its object)
        self.playlist_of_title = {
            number: self.first(self.title_commands(number), "PLAY_PL")[0]
            for number in range(1, len(self.titles) + 1)
        }

    def run(self) -> list[Check]:
        self.check_structure()
        self.check_index()
        self.check_video()
        self.check_titles()
        for menu in self.expected.menus:
            self.check_menu(menu)
        self.check_clips()
        self.check_backup()
        return self.checks

    # --- commands -----------------------------------------------------------
    def commands_of(self, number: int) -> list[Command]:
        if not 0 <= number < len(self.objects):
            return []
        commands: list[Command] = self.objects[number]["commands"]
        return commands

    def title_commands(self, number: int) -> list[Command]:
        """Commands of the object of BD title ``number`` (from 1)."""
        if not 1 <= number <= len(self.titles):
            return []
        return self.commands_of(self.titles[number - 1].get("movie_object", -1))

    def first(self, commands: Sequence[Command], name: str) -> tuple[int | None, int | None]:
        """Immediate operands of the first command called ``name``; ``(None, None)`` if none."""
        for command in commands:
            found, dst, src = immediate_operands(command)
            if found == name:
                return dst, src
        return None, None

    def jumps(self, commands: Sequence[Command], *, of_title: bool = False) -> _Jump:
        """Where ``commands`` lead: the title of their ``JUMP_TITLE``, and the chapter where the
        movie of that title then starts, with the numbers that they put in registers
        (:meth:`arrived`). A disc made before BDStyler went to a chapter through the title of its
        movie jumps to the object of the chapter instead (:meth:`chapter_of`). A jump that comes
        where a button is left already leads nowhere. ``of_title``: the commands are the object
        of a movie, whose jumps behind a comparison are those to its chapters, which its start
        does not take.
        """
        title: int | None = None
        chapter: tuple[int, int] | None = None
        wrong: tuple[str, ...] = ()
        registers: dict[int, int] = {}
        guarded = False
        # where the object of a movie plays it: its ways to its chapters come before
        played = -1
        if of_title:
            played = max(
                (
                    place
                    for place, command in enumerate(commands)
                    if immediate_operands(command)[0] in ("PLAY_PL", "PLAY_PL_PM")
                ),
                default=-1,
            )
        for place, command in enumerate(commands):
            name, dst, src = immediate_operands(command)
            if name in _LEAVES:
                break
            if name == "MOVE" and dst is None and src is not None:
                registers[command[1]] = src
            elif name in ("JUMP_TITLE", "JUMP_OBJECT") and place > played:
                if name == "JUMP_TITLE" and title is None:
                    title = dst
                    there = self.arrived(title, registers)
                    chapter, wrong = chapter or there.chapter, there.wrong
                elif (
                    name == "JUMP_OBJECT"
                    and dst is not None
                    and chapter is None
                    and not (of_title and guarded)
                ):
                    chapter = self.chapter_of(dst)
                if not guarded:
                    break  # a player goes there: it runs nothing of what follows
            guarded = Instruction.decode(command[0]).group == 1
        if title is None:
            wrong = self.arrived(None, registers).wrong
        return _Jump(title, chapter, wrong)

    def arrived(self, title: int | None, registers: Mapping[int, int]) -> _Jump:
        """Where a ``JUMP_TITLE`` to ``title`` (``None``: no jump) leads when the registers hold
        ``registers``. A chapter has to be asked for once: the movie, and every movie started
        afterwards, then start at their beginning.
        """
        key = (title, frozenset(registers.items()))
        if key not in self.arrivals:
            chapter: tuple[int, int] | None = None
            wrong: list[str] = []
            left = dict(registers)
            if title is not None and 1 <= title <= len(self.expected.titles):
                machine = _Machine(self.objects, left)  # which writes in ``left``
                commands = self.title_commands(title)
                chapter = self.chapter_start(title, machine.run(commands))
                if chapter is not None:
                    if self.chapter_start(title, machine.run(commands)) is not None:
                        wrong.append("the movie starts at its beginning the next time")
                    elif (unlike := self.unlike(title, registers)) is not None:
                        wrong.append(unlike)
            if not wrong and self.strays(left):
                wrong.append("the movies start at their beginning afterwards")
            self.arrivals[key] = _Jump(title, chapter, tuple(wrong))
        return self.arrivals[key]

    def strays(self, registers: Mapping[int, int]) -> bool:
        """Whether a movie started when the registers hold ``registers`` does not start at its
        beginning.
        """
        key = frozenset(registers.items())
        if key not in self.strayed:
            self.strayed[key] = bool(registers) and any(
                self.chapter_start(
                    number,
                    _Machine(self.objects, dict(registers)).run(self.title_commands(number)),
                )
                is not None
                for number in range(1, len(self.expected.titles) + 1)
            )
        return self.strayed[key]

    def started(self, title: int, registers: Mapping[int, int]) -> _Start:
        """What the object of BD title ``title`` does when the registers hold ``registers``."""
        key = (title, frozenset(registers.items()))
        if key not in self.runs:
            machine = _Machine(self.objects, dict(registers), through=True)
            end = machine.run(self.title_commands(title))
            tracks = (machine.audio, machine.subtitle, machine.shown)
            # one that comes to no PlayList stops where it ends
            outcome, tracks, held = machine.passed or (end, tracks, machine.registers)
            self.runs[key] = _Start(
                outcome, tracks, self.told(held), end, self.told(machine.registers)
            )
        return self.runs[key]

    def told(self, registers: Mapping[int, int]) -> dict[int, int]:
        """Those of ``registers`` that movie objects can tell from zero."""
        return {
            register: value
            for register, value in registers.items()
            if value and register in self.compared
        }

    @cached_property
    def compared(self) -> set[int]:
        """The registers that the commands of the movie objects compare."""
        found: set[int] = set()
        for item in self.objects:
            for command in item["commands"]:
                instruction = Instruction.decode(command[0])
                if instruction.group != 1:
                    continue
                immediate = (instruction.immediate_dst, instruction.immediate_src)
                found.update(
                    v for v, fixed in zip(command[1:3], immediate, strict=True) if not fixed
                )
        return found

    def unlike(self, title: int, registers: Mapping[int, int]) -> str | None:
        """What movie ``title``, started at the chapter that ``registers`` ask for, does unlike
        the movie started from its beginning, whatever the buttons of the disc chose before: the
        PlayList and the tracks that it starts with, or what it leaves at its end; ``None``: only
        the chapter differs.
        """

        def without(held: Mapping[int, int], dropped: set[int]) -> dict[int, int]:
            return {register: value for register, value in held.items() if register not in dropped}

        first = self.started(title, registers).outcome
        # what asks for the chapter: the movie starts at its beginning without it
        asking = {
            register
            for register in registers
            if self.chapter_start(
                title, self.started(title, without(registers, {register})).outcome
            )
            is None
        }
        if not asking or first is None:
            return None  # (nothing to compare with)
        # what the buttons may have chosen before, in any combination
        kept: list[dict[int, int]] = [{}]
        for register, values in self.written.items():
            if register in self.compared and register not in registers:
                kept += [{**held, register: value} for held in kept for value in sorted(values)]
        for choice in kept:
            held = {**choice, **registers}
            at = self.started(title, held)
            own = self.started(title, without(held, asking))
            if not (
                at.outcome is not None
                and at.outcome[2] == first[2]  # the mark of the chapter: a PLAY_PL_PM
                and own.outcome is not None
                and own.outcome[0] == "PLAY_PL"
                and (at.outcome[1], at.tracks) == (own.outcome[1], own.tracks)
            ):
                return "the chapter starts with the PlayList and the tracks of the movie"
            chaptered = (without(at.left, asking), at.end, at.ends)
            if chaptered != (own.left, own.end, own.ends):
                return "started at a chapter, the movie ends and leaves the registers as usual"
        return None

    def chapter_start(
        self, title: int, outcome: tuple[str, int, int] | None
    ) -> tuple[int, int] | None:
        """The (PlayList, chapter from 1) that the object of title ``title`` starts its movie at,
        from what :meth:`_Machine.run` returned; ``None`` at its beginning, or if it plays nothing.
        """
        if outcome is None or outcome[0] != "PLAY_PL_PM" or not outcome[2]:
            return None
        playlist = outcome[1]
        own = self.playlist_of_title.get(title)
        if own is not None and self.clip_of(playlist) == self.clip_of(own):
            playlist = own
        return playlist, outcome[2] + 1

    def chapter_of(self, number: int) -> tuple[int, int] | None:
        """The (PlayList, chapter from 1) that the object ``number`` plays with ``PLAY_PL_PM``."""
        playlist, mark = self.first(self.commands_of(number), "PLAY_PL_PM")
        return None if playlist is None or mark is None else (playlist, mark + 1)

    def ended(self, outcome: tuple[str, int, int] | None, registers: Mapping[int, int]) -> _Jump:
        """Where commands lead, as :meth:`jumps` says it, from what :meth:`_Machine.run` returned
        and left in the ``registers``: it followed them, and knows of a jump that they never come
        to.
        """
        name, number, _ = outcome or ("", 0, 0)
        if name == "JUMP_TITLE":
            return self.arrived(number, registers)
        left = self.arrived(None, registers).wrong
        return _Jump(None, self.chapter_of(number) if name == "JUMP_OBJECT" else None, left)

    def bd_title(self, destination: str | None) -> int | None:
        """BD title that a destination starts with a JUMP_TITLE; ``None`` for anything else."""
        kind, _, rest = (destination or "").partition(":")
        if kind == "title":
            return int(rest)
        if kind == "menu":
            return self.menu_title.get(rest)
        return None

    def check_destination(
        self, tag: str, wanted: str | None, commands: list[Command], *, of_title: bool = False
    ) -> None:
        self.check_jump(tag, wanted, self.jumps(commands, of_title=of_title))

    def check_jump(self, tag: str, wanted: str | None, jump: _Jump) -> None:
        title, chapter = jump.title, jump.chapter
        elsewhere = "" if chapter is None else f" at PLAY_PL_PM {chapter}"
        kind, _, rest = (wanted or "").partition(":")
        if kind == "chapter":
            number, mark = (int(part) for part in rest.split(":"))
            if mark == 1:  # chapter 1: the start of the movie
                self.check(
                    title == number and chapter is None,
                    f"{tag}: chapter 1 -> title {title}{elsewhere} (expected {number})",
                )
            else:
                target = (self.playlist_of_title.get(number), mark)
                entered = "" if title in (None, number) else f" through title {title}"
                self.check(
                    chapter == target and title in (None, number),
                    f"{tag}: chapter {mark} of title {number} -> PLAY_PL_PM {chapter}{entered} "
                    f"(expected {target})",
                )
        elif kind in ("title", "menu"):
            target_title = self.bd_title(wanted)
            self.check(
                title == target_title and chapter is None,
                f"{tag}: -> title {title}{elsewhere} (expected {target_title})",
            )
        else:
            self.check(title is None and chapter is None, f"{tag}: no jump")
        for wrong in jump.wrong:
            self.check(False, f"{tag}: {wrong}")

    # --- checks -------------------------------------------------------------
    def check_index(self) -> None:
        index, expected = self.disc["index"], self.expected
        movies, menus = len(expected.titles), len(expected.menus)
        self.check(
            len(self.titles) == movies + menus,
            f"index: {len(self.titles)} titles = {movies} movies + {menus} menus",
        )
        for number, title in enumerate(expected.titles, 1):
            self.check(
                self.playback(number) == "movie", f"title {number} ({title.name}): 'movie' playback"
            )
        for menu in expected.menus:
            number = self.menu_title[menu.id]
            self.check(
                self.playback(number) == "interactive",
                f"title {number} (menu {menu.name}): 'interactive' playback",
            )
        for key, label, destination in (
            ("first_playback", "First Playback", expected.first_play),
            ("top_menu", "Top Menu", expected.top_menu),
        ):
            commands = self.commands_of(index[key].get("movie_object", -1))
            self.check_destination(label, destination, commands)

    def check_video(self) -> None:
        if self.expected.video is not None:
            for ok, text in check_video_format(self.expected.video, self.disc):
                self.check(ok, text)

    def playback(self, number: int) -> str | None:
        """Playback type of BD title ``number`` (from 1); ``None`` if the index has no such
        title, or one of a type it does not know, which has none.
        """
        if not 1 <= number <= len(self.titles):
            return None
        found: str | None = self.titles[number - 1].get("playback")
        return found

    def check_titles(self) -> None:
        for number, played in self.playlist_of_title.items():
            reference = self.titles[number - 1].get("movie_object", -1)
            self.check(played is not None, f"title {number}: object {reference} plays a PlayList")
        for number, title in enumerate(self.expected.titles, 1):
            if number > len(self.titles):
                break
            commands = self.title_commands(number)
            self.check_destination(f"title {number}: end", title.end, commands, of_title=True)
            if title.subtitles:
                self.check_start(number, title)
            if title.audio > 1:
                self.check_first_sound(number)
            self.check_copies(number)
            if title.popup is not None:
                self.check_popup(number, title, title.popup)
            else:
                self.check_no_popup(number)
            playlist = self.playlist(number)
            if playlist is None:
                continue
            kinds = [stream["kind"] for stream in playlist["items"][0]["streams"]]
            marks = len(playlist["marks"])
            self.check(
                marks == title.chapters,
                f"title {number}: {marks} chapter marks (expected {title.chapters})",
            )
            self.check(
                kinds.count("audio") == title.audio,
                f"title {number}: {kinds.count('audio')} audio track(s) in the MPLS "
                f"(expected {title.audio})",
            )
            self.check(
                kinds.count("pg") == title.subtitles,
                f"title {number}: {kinds.count('pg')} subtitle track(s) in the MPLS "
                f"(expected {title.subtitles})",
            )
            if title.sounds:
                for ok, text in check_sounds(number, title.sounds, self.disc, playlist):
                    self.check(ok, text)

    def check_start(self, number: int, title: ExpectedTitle) -> None:
        """The subtitles a movie starts with before any choice: its object, run up to its
        PlayList.
        """
        machine = _Machine(self.objects)
        playlist = _played(machine.run(self.title_commands(number)))
        track = title.default_subtitle
        shown, first = self.shows(machine, playlist, track)
        if track is None:
            self.check(shown, f"title {number}: starts with the subtitles off")
        else:
            self.check(shown, f"title {number}: starts with subtitle track {track} shown")
            self.check(first, f"title {number}: starts with subtitle track {track} listed first")

    def check_first_sound(self, number: int) -> None:
        """A movie with several sound tracks starts with its first one before any choice."""
        machine = _Machine(self.objects)
        playlist = _played(machine.run(self.title_commands(number)))
        asked, listed = self.hears(machine, playlist, 1)
        self.check(asked and listed, f"title {number}: starts with its first sound track")

    def hears(
        self, machine: _Machine, playlist: int | None, track: int, *, left: bool = True
    ) -> tuple[bool, bool]:
        """Whether sound track ``track`` plays once ``machine`` has run its commands and
        ``playlist`` plays: first by the number asked for, then by the first track listed (true
        too when the number already failed). ``left``: a number that the PlayList does not have is
        left to the player.
        """
        listed = self.listed(playlist, "audio")
        wanted, number = AUDIO_PID + track - 1, machine.audio
        if number is not None and 1 <= number <= len(listed):
            asked = listed[number - 1] == wanted
        else:
            asked = bool(listed) and (number is None or left)
        return asked, not asked or listed[0] == wanted

    def shows(
        self, machine: _Machine, playlist: int | None, track: int | None
    ) -> tuple[bool, bool]:
        """Whether the subtitles shown are those of track ``track`` (``None``: none) once
        ``machine`` has run its commands and ``playlist`` plays: first by the number asked for,
        then by the first track listed (true too when the number already failed).
        """
        if track is None:
            return machine.shown is False, True
        listed = self.listed(playlist, "pg")
        wanted, number = PG_PID + track - 1, machine.subtitle
        shown = (
            machine.shown is True
            and number is not None
            and 1 <= number <= len(listed)
            and listed[number - 1] == wanted
        )
        return shown, not shown or listed[0] == wanted

    def listed(self, playlist: int | None, kind: str) -> list[int | None]:
        """PIDs of the tracks of a kind (``"audio"``, ``"pg"``) that a PlayList lists, in the
        order that numbers them.
        """
        found = self.playlist_file(playlist)
        if not found or not found["items"]:
            return []
        return [s.get("pid") for s in found["items"][0]["streams"] if s["kind"] == kind]

    def playlist_file(self, number: int | None) -> dict[str, Any] | None:
        found: dict[str, Any] | None = (
            self.disc["playlists"].get(f"{number:05d}") if number is not None else None
        )
        return found

    def clip_of(self, playlist: int | None) -> str | None:
        found = self.playlist_file(playlist)
        return found["items"][0]["clip"] if found and found["items"] else None

    def plays(self, number: int) -> list[int]:
        """The PlayLists that play a movie, from its start or a chapter: the one of its title,
        then the others.
        """
        main = self.playlist_of_title.get(number)
        clip = self.clip_of(main)
        if main is None or clip is None:
            return []
        played = {
            dst
            for movie_object in self.objects
            for name, dst, _ in map(immediate_operands, movie_object["commands"])
            if name in ("PLAY_PL", "PLAY_PL_PM") and dst is not None and self.clip_of(dst) == clip
        }
        return [main, *sorted(played - {main})]

    def check_copies(self, number: int) -> None:
        """The PlayLists that play a movie, from its start or a chapter, are one PlayList but for
        the order of its sound and subtitle tracks (and for the clip of its pop-up menu, whose
        buttons depend on that order).
        """
        plays = self.plays(number)
        if not plays:
            return
        main, *others = plays

        def content(playlist: int) -> tuple[list[tuple[Any, ...]], list[Any]]:
            found = self.playlist_file(playlist) or {"items": [], "marks": []}
            items = [
                (
                    {key: value for key, value in item.items() if key != "streams"},
                    sorted(item["streams"], key=repr),
                )
                for item in found["items"]
            ]
            return items, found["marks"]

        if others:
            names = ", ".join(f"{other:05d}" for other in others)
            self.check(
                all(content(other) == content(main) for other in others),
                f"title {number}: PlayList {names} as {main:05d} but for the order of the tracks",
            )

    # --- pop-up menus ---------------------------------------------------------
    def check_no_popup(self, number: int) -> None:
        """A movie without a pop-up menu: said of a disc that has some, or when it is wrong."""
        lists = [self.disc["playlists"][f"{played:05d}"] for played in self.plays(number)]
        found = any(
            menu_clip_of(playlist) is not None
            or any(each["kind"] == "ig" for item in playlist["items"] for each in item["streams"])
            for playlist in lists
        )
        if found or any(other.popup is not None for other in self.expected.titles):
            self.check(not found, f"title {number}: no pop-up menu")

    def check_popup(self, number: int, title: ExpectedTitle, menu: ExpectedMenu) -> None:
        """The pop-up menu of a movie: whole in each PlayList that plays the movie, the same in all
        but for the numbers of the tracks, with buttons that do what they were asked to.
        """
        pages: dict[int, dict[str, Any]] = {}  # PlayList -> its page
        looks: dict[str, Any] = {}  # clip -> all that is seen of its menu
        for played in self.plays(number):
            name = f"{played:05d}"
            playlist = self.disc["playlists"][name]
            made = list(check_carried(name, playlist, self.disc))
            for ok, text in made:
                self.check(ok, f"title {number}: {text}")
            clip = menu_clip_of(playlist)
            if clip is None or not all(ok for ok, _ in made):
                continue
            pages[played] = self.disc["streams"][clip]["ig"]["ics"]["pages"][0]
            if clip not in looks:
                looks[clip] = _look(self.disc["streams"][clip])
                size = (menu.width, menu.height)
                for ok, text in check_page(clip, self.disc["streams"][clip], size):
                    self.check(ok, f"title {number}: {text}")
        if len(pages) != len(self.plays(number)) or not pages:
            return
        first, *others = looks
        for other in others:
            self.check(
                looks[other] == looks[first],
                f"title {number}: the menu of clip {other} looks like that of clip {first}",
            )
        self.check_popup_page(number, menu, first, pages[self.plays(number)[0]])
        buttons = {played: menu_buttons(page) for played, page in pages.items()}
        if any(len(found) != len(menu.buttons) for found in buttons.values()):
            return  # said by the check of the page
        for place, wanted in enumerate(menu.buttons):
            pressed = {played: found[place] for played, found in buttons.items()}
            self.check_popup_button(number, title, wanted, pressed, pages)

    def check_popup_page(
        self, number: int, menu: ExpectedMenu, clip: str, page: Mapping[str, Any]
    ) -> None:
        """The buttons of a pop-up menu are those asked for, where they were asked for."""
        ics = self.disc["streams"][clip]["ig"]["ics"]
        tag = f"pop-up menu of title {number}"
        buttons = menu_buttons(page)
        self.check(
            len(buttons) == len(menu.buttons),
            f"{tag}: {len(buttons)} buttons (expected {len(menu.buttons)})",
        )
        self.check(
            (ics["width"], ics["height"]) == (menu.width, menu.height),
            f"{tag}: graphics plane {ics['width']}x{ics['height']}",
        )
        disc_ids = [button["id"] for button in buttons]
        wanted_ids = [button.id for button in menu.buttons]
        if len(disc_ids) != len(wanted_ids):
            return
        default = disc_ids[wanted_ids.index(menu.default)] if menu.default in wanted_ids else None
        self.check(
            page["default_selected"] == default,
            f"{tag}: default button {page['default_selected']} (expected {default})",
        )
        objects = self.disc["streams"][clip]["ig"]["objects"]
        for wanted, found in zip(menu.buttons, buttons, strict=True):
            self.check_look(
                f"{tag} / '{wanted.label}'", wanted, found, objects, disc_ids, wanted_ids
            )

    def check_popup_button(
        self,
        number: int,
        title: ExpectedTitle,
        wanted: ExpectedButton,
        pressed: Mapping[int, Mapping[str, Any]],
        pages: Mapping[int, Mapping[str, Any]],
    ) -> None:
        """What a button of a pop-up menu does in each PlayList of its movie (``pressed``: the
        button there, on its page of ``pages``), the subtitles being shown or not at that time. One
        that stays in the movie has to end alike in a set-top player and in libbluray.
        """
        tag = f"pop-up menu of title {number} / '{wanted.label}'"
        kind, _, rest = (wanted.jump or "").partition(":")
        target = [int(part) for part in rest.split(":")] if kind in ("title", "chapter") else []
        own = bool(target) and target[0] == number
        mark = target[1] - 1 if own and kind == "chapter" else 0
        tracks: set[int] = set()  # the PlayLists where it does not choose the tracks asked for
        ends: set[int] = set()  # those where it does not close the menu, or go where it should
        kept: list[dict[int, int]] = []  # what the registers of the disc hold after it
        jumps: list[_Jump] = []  # where it leads
        commands = {played: button["commands"] for played, button in pressed.items()}
        for played, button in pressed.items():
            itself = button["id"]
            group = {itself: (), **relays_of(pages[played], itself)}
            for shown in (True, False) if title.subtitles else (False,):
                # its own commands only: a movie that it starts chooses its tracks itself
                state = {_PSR_SUBTITLES: _SHOWN | 1 if shown else 1}
                machine = _Machine((), state, group=group, button=itself)
                libbluray = machine.as_libbluray()
                outcome = machine.run(button["commands"])
                if not self.chooses(machine, played, wanted, shown=shown):
                    tracks.add(played)
                if own or wanted.jump is None:  # the movie goes on, from there or as it was
                    good = machine.closed and outcome is None
                    good = good and machine.button == itself  # as the menu is to open next
                    good = good and machine.mark == (mark if own else None)
                    good = good and libbluray.run(button["commands"]) is None
                    if not good or libbluray.left() != machine.left():
                        ends.add(played)
                del machine.registers[_PSR_SUBTITLES]
                kept.append(machine.registers)
                jumps.append(self.ended(outcome, machine.registers))
        self.check(not tracks, f"{tag}: {_choice(wanted)}{_in_playlists(tracks)}")
        main = next(iter(commands.values()))
        if own or wanted.jump is None:
            what = (
                f"goes to chapter {mark + 1}, the movie not started again"
                if own
                else "the menu closes"
            )
            self.check(not ends, f"{tag}: {what}{_in_playlists(ends)}")
            for wrong in sorted({wrong for jump in jumps for wrong in jump.wrong}):
                self.check(False, f"{tag}: {wrong}")
        else:
            self.check_jump(tag, wanted.jump, jumps[0])
            if wanted.audio is not None and wanted.subtitle is None:
                self.check_own_subtitles(tag, main)
        if len(commands) > 1:
            same = all(registers == kept[0] for registers in kept)
            same = same and all(jump == jumps[0] for jump in jumps)
            self.check(same, f"{tag}: the same in the {len(commands)} PlayLists of the movie")
        # what the movies to come play may not depend on the number that the track had here
        if wanted.subtitle is not None:
            self.check_memory(tag, wanted.subtitle, *commands.values())
        if wanted.audio is not None:
            self.check_sound(tag, wanted.audio, *commands.values())
        self.check_others(tag, wanted, kept)

    def check_own_subtitles(self, tag: str, commands: list[Command]) -> None:
        """The movie that a button starts, having asked for a sound alone, shows its own subtitles:
        asking for a sound hides those that show.
        """
        machine, launched, played = self.after_button(commands)
        title = self.expected.titles[launched - 1] if launched is not None else None
        if title is not None and title.subtitles:
            asked, _ = self.shows(machine, played, title.default_subtitle)
            self.check(asked, f"{tag}: title {launched} starts with its own subtitles")

    def chooses(
        self, machine: _Machine, playlist: int, wanted: ExpectedButton, *, shown: bool
    ) -> bool:
        """Whether ``machine`` has just chosen the tracks of ``wanted`` in ``playlist`` and left the
        others alone; ``shown``: whether subtitles were shown before.
        """

        def track(kind: str, number: int | None, first: int) -> int | None:
            listed = self.listed(playlist, kind)
            if number is None or not 1 <= number <= len(listed):
                return number and -1
            pid = listed[number - 1]
            return None if pid is None else pid - first + 1

        if track("audio", machine.audio, AUDIO_PID) != wanted.audio:
            return False
        if wanted.subtitle is None:
            return machine.subtitle is None and machine.shown in (None, shown)
        if wanted.subtitle == 0:
            return machine.shown is False
        subtitle = track("pg", machine.subtitle, PG_PID)
        return machine.shown is True and subtitle == wanted.subtitle

    # --- what a button leaves behind it ---------------------------------------
    def after_button(self, commands: list[Command]) -> tuple[_Machine, int | None, int | None]:
        """A player once the commands of a button have run: the movie they start, if any, and the
        PlayList that then plays.
        """
        machine = _Machine(self.objects)
        outcome = machine.run(commands)
        launched: int | None = None
        played: int | None = None
        if outcome is not None and outcome[0] == "JUMP_TITLE":
            if 1 <= outcome[1] <= len(self.expected.titles):  # a movie, not a menu
                launched = outcome[1]
                played = _played(machine.run(self.title_commands(launched)))
        elif outcome is not None and outcome[0] == "PLAY_PL_PM":  # a chapter's object
            played = outcome[1]
            clip = self.clip_of(played)
            numbers = range(1, len(self.expected.titles) + 1)
            launched = next(
                (n for n in numbers if self.clip_of(self.playlist_of_title.get(n)) == clip), None
            )
        return machine, launched, played

    def check_kept(
        self,
        tag: str,
        what: str,
        commands: Iterable[list[Command]],
        movies: Sequence[int],
        judge: Callable[[int, _Machine, int | None], tuple[bool, bool]],
        *,
        at_launch: Sequence[int],
        placed: bool,
    ) -> None:
        """What a button chooses is kept: judged in the movie it starts if it is one of
        ``at_launch``, and in every movie of ``movies`` started afterwards, by number and
        (``placed``) by place (``judge``: movie, player, PlayList played). ``commands``: those of
        the button, one list for each PlayList where it has others.
        """
        wrong: set[int] = set()  # not by the number asked for
        unlisted: set[int] = set()  # not the first track listed

        def at(movie: int, state: _Machine, playlist: int | None) -> None:
            asked, first = judge(movie, state, playlist)
            if not asked:
                wrong.add(movie)
            if not first:
                unlisted.add(movie)

        judged: list[list[Command]] = []
        for each in commands:
            if each in judged:
                continue
            judged.append(each)
            machine, launched, played = self.after_button(each)
            if launched is not None and launched in at_launch:
                at(launched, machine, played)
            for number in movies:
                later = machine.copy()
                at(number, later, _played(later.run(self.title_commands(number))))

        def where(found: set[int]) -> str:
            return f" (wrong in title {', '.join(map(str, sorted(found)))})" if found else ""

        self.check(not wrong, f"{tag}: {what} kept by the movies{where(wrong)}")
        if placed:
            self.check(not unlisted, f"{tag}: {what} listed first by what plays{where(unlisted)}")

    def check_memory(self, tag: str, chosen: int, *commands: list[Command]) -> None:
        """The subtitles a button chooses (0: off) are kept: the movie it starts shows them, and
        so does every movie started afterwards that has them; the others show their own.
        ``commands``: as :meth:`check_kept` takes them.
        """
        titles = {n: title for n, title in enumerate(self.expected.titles, 1) if title.subtitles}
        if not titles:
            return

        def judge(movie: int, state: _Machine, playlist: int | None) -> tuple[bool, bool]:
            title = titles[movie]
            track = (chosen or None) if chosen <= title.subtitles else title.default_subtitle
            return self.shows(state, playlist, track)

        what = f"subtitle track {chosen}" if chosen else "subtitles off"
        # a movie without the track, started by the button itself, shows nothing of it
        has_it = [n for n, title in titles.items() if chosen <= title.subtitles]
        self.check_kept(
            tag, what, commands, list(titles), judge, at_launch=has_it, placed=chosen > 0
        )

    def check_sound(self, tag: str, chosen: int, *commands: list[Command]) -> None:
        """The sound track a button chooses is kept: the movie it starts plays it, and so does
        every movie started afterwards that has it; the others play their first one, which they
        have to ask for on a disc whose pop-up menus choose sounds. ``commands``: as
        :meth:`check_kept` takes them.
        """
        titles = {n: title for n, title in enumerate(self.expected.titles, 1) if title.audio > 1}
        if not titles:
            return

        most = max(title.audio for title in titles.values())
        left = chosen > most or not self.sounds_over_a_movie

        def judge(movie: int, state: _Machine, playlist: int | None) -> tuple[bool, bool]:
            track = chosen if chosen <= titles[movie].audio else 1
            return self.hears(state, playlist, track, left=left)

        what = f"sound track {chosen}"
        movies = list(titles)
        self.check_kept(tag, what, commands, movies, judge, at_launch=movies, placed=True)

    def check_others(
        self, tag: str, wanted: ExpectedButton, kept: Iterable[Mapping[int, int]]
    ) -> None:
        """A button of a pop-up menu leaves the next movies the tracks that it does not choose: none
        of them depends on a register that it writes (``kept``: what it leaves there), which would
        give them another one, or lose the one that another button chose.
        """
        held: dict[int, set[int]] = {}  # what they may hold as a movie starts: nothing, or a choice
        for registers in kept:
            for register, value in registers.items():
                held.setdefault(register, {0, *self.written.get(register, ())}).add(value)
        judged = False
        wrong: set[int] = set()
        for number, title in enumerate(self.expected.titles, 1):
            sound = wanted.audio is None and title.audio > 1
            subtitles = wanted.subtitle is None and title.subtitles > 0
            judged = judged or sound or subtitles
            for register, values in held.items():
                starts = [self.starts_with(number, register, value) for value in values]
                if sound and len({heard for heard, _ in starts}) > 1:
                    wrong.add(number)
                if subtitles and len({seen for _, seen in starts}) > 1:
                    wrong.add(number)
        if judged:
            where = f" (wrong in title {', '.join(map(str, sorted(wrong)))})" if wrong else ""
            what = "the tracks that it does not choose stay as they are in the next movies"
            self.check(not wrong, f"{tag}: {what}{where}")

    @cached_property
    def written(self) -> dict[int, set[int]]:
        """What the buttons of the disc write in each register, where the next movies find it."""
        found: dict[int, set[int]] = {}
        for stream in self.disc["streams"].values():
            for page in ((stream.get("ig") or {}).get("ics") or {}).get("pages", ()):
                for button in (button for group in page["bogs"] for button in group["buttons"]):
                    for command in button["commands"]:
                        name, number, value = immediate_operands(command)
                        if name == "MOVE" and number is None and value is not None:
                            found.setdefault(command[1], set()).add(value)
        return found

    def starts_with(self, number: int, register: int, value: int) -> tuple[Any, Any]:
        """The tracks that movie ``number`` starts with, by their PIDs, when ``register`` holds
        ``value`` and the others nothing: the sound, then the subtitles, shown or not and which.
        """
        key = (number, register, value)
        if key not in self.starts:
            machine = _Machine(self.objects, {register: value})
            playlist = _played(machine.run(self.title_commands(number)))
            sounds, subtitles = self.listed(playlist, "audio"), self.listed(playlist, "pg")
            # a movie that asks for no track in particular plays the first one listed
            heard = sounds[(machine.audio or 1) - 1 :][:1]
            seen = subtitles[(machine.subtitle or 1) - 1 :][:1] if machine.shown else []
            self.starts[key] = tuple(heard), (machine.shown, *seen)
        return self.starts[key]

    def playlist(self, title: int) -> dict[str, Any] | None:
        """The PlayList that BD title ``title`` plays; ``None``, and a check that fails, if the
        disc does not have it or if it has no item, which leaves nothing to judge it by.
        """
        number = self.playlist_of_title.get(title)
        playlist: dict[str, Any] | None = (
            self.disc["playlists"].get(f"{number:05d}") if number is not None else None
        )
        self.check(playlist is not None, f"title {title}: PlayList {number} present")
        if playlist is not None and not playlist["items"]:
            self.check(False, f"title {title}: PlayList {number} has no item")
            return None
        return playlist

    def check_menu(self, menu: ExpectedMenu) -> None:
        number = self.menu_title[menu.id]
        playlist = self.playlist(number)
        if playlist is None:
            return
        item = playlist["items"][0]
        stream = self.disc["streams"].get(item["clip"], {})
        name = menu.name
        if menu.moves:
            self.check_motion(menu, number, item)
        else:
            self.check(item["still_mode"] == 2, f"menu {name}: picture held forever (still_mode=2)")
        has_ig = stream.get("ig_pid") == IG_PID and "ig" in stream
        self.check(has_ig, f"menu {name}: clip {item['clip']} carries an IG stream")
        if not has_ig or "ics" not in stream["ig"]:
            return
        ics = stream["ig"]["ics"]
        self.check(ics["fully_consumed"], f"menu {name}: composition read to its end")
        model = (ics.get("stream_model"), ics.get("user_interface_model"))
        if model not in (("multiplexed", "always_on"), (None, None)):  # that of a pop-up menu
            self.check(False, f"menu {name}: always on, in the clip of its picture {model}")
        if not ics["pages"]:
            self.check(False, f"menu {name}: no page in its composition")
            return
        page = ics["pages"][0]
        buttons = [button for group in page["bogs"] for button in group["buttons"]]
        self.check(
            len(buttons) == len(menu.buttons),
            f"menu {name}: {len(buttons)} buttons (expected {len(menu.buttons)})",
        )
        self.check(
            (ics["width"], ics["height"]) == (menu.width, menu.height),
            f"menu {name}: graphics plane {ics['width']}x{ics['height']}",
        )
        disc_ids = [button["id"] for button in buttons]
        wanted_ids = [button.id for button in menu.buttons]
        default = (
            disc_ids[wanted_ids.index(menu.default)]
            if menu.default in wanted_ids and wanted_ids.index(menu.default) < len(disc_ids)
            else None
        )
        if menu.moves:
            self.check_kept_selection(menu, number, page["default_selected"], default)
        else:
            self.check(
                page["default_selected"] == default,
                f"menu {name}: default button {page['default_selected']} (expected {default})",
            )
        objects = stream["ig"]["objects"]
        for wanted, found in zip(menu.buttons, buttons, strict=False):
            self.check_button(name, wanted, found, objects, disc_ids, wanted_ids)

    def check_motion(self, menu: ExpectedMenu, number: int, item: Mapping[str, Any]) -> None:
        """A menu that moves: its clip is played to its end, with one sound track with a music
        and none without (a video behind it gives no sound), and the object of the menu plays it
        again without end."""
        name = menu.name
        of = "music" if menu.music else "video"
        self.check(
            item["still_mode"] == 0,
            f"menu {name}: played to the end of its {of} (still_mode={item['still_mode']})",
        )
        sound = [stream["kind"] for stream in item["streams"]].count("audio")
        wanted, expected = (1, "its music: 1") if menu.music else (0, "no music: 0")
        self.check(sound == wanted, f"menu {name}: {sound} audio track(s) in the MPLS ({expected})")
        played = self.playlist_of_title.get(number)
        commands = self.title_commands(number)
        plays = [
            index
            for index, command in enumerate(commands)
            if immediate_operands(command)[0] in ("PLAY_PL", "PLAY_PL_PM")
            and immediate_operands(command)[1] == played
        ]
        loops = False
        for index, command in enumerate(commands):
            found, target, _ = immediate_operands(command)
            if found == "GOTO" and target is not None:  # back to a play of the PlayList, or before
                earlier = [play for play in plays if play < index]
                if earlier and target <= max(earlier):
                    loops = True
        self.check(loops, f"menu {name}: its object plays PlayList {played} again without end")

    def check_kept_selection(
        self, menu: ExpectedMenu, number: int, page_default: int, default: int | None
    ) -> None:
        """A menu that moves plays its PlayList again and again, and the button chosen must stay
        chosen when it starts again (docs/QUALIFICATION.md §5, test H2): its page names no
        default button, which leaves the player the one of its register, and the object of the
        menu selects the default button once, before it plays, never after.
        """
        name = menu.name
        self.check(
            page_default == NO_BUTTON,
            f"menu {name}: default button {page_default} "
            f"(expected {NO_BUTTON}: the player keeps the button chosen)",
        )
        commands = self.title_commands(number)
        plays = [
            index
            for index, command in enumerate(commands)
            if immediate_operands(command)[0] in ("PLAY_PL", "PLAY_PL_PM")
        ]
        first = plays[0] if plays else len(commands)
        chosen: int | None = None
        for command in commands[:first]:
            found, button, _ = immediate_operands(command)
            if found == "SET_BUTTON_PAGE":
                chosen = button & 0xFFFF if button is not None and button & 0x80000000 else None
        self.check(
            chosen == default,
            f"menu {name}: its object selects button {chosen} before it plays (expected {default})",
        )
        # what runs again: from the first play, or from where a jump after it goes back
        back = [
            target
            for found, target, _ in map(immediate_operands, commands[first:])
            if found == "GOTO" and target is not None
        ]
        again = sum(
            immediate_operands(command)[0] == "SET_BUTTON_PAGE"
            for command in commands[min([first, *back]) :]
        )
        self.check(
            again == 0, f"menu {name}: its object selects no button as it plays again ({again})"
        )

    def check_button(
        self,
        menu: str,
        wanted: ExpectedButton,
        found: dict[str, Any],
        objects: Mapping[int, dict[str, Any]],
        disc_ids: list[int],
        wanted_ids: list[str],
    ) -> None:
        tag = f"menu {menu} / '{wanted.label}'"
        self.check_look(tag, wanted, found, objects, disc_ids, wanted_ids)
        self.check_streams(tag, wanted, found["commands"])
        self.check_destination(tag, wanted.jump, found["commands"])
        if wanted.subtitle is not None:
            self.check_memory(tag, wanted.subtitle, found["commands"])
        if wanted.audio is not None:
            self.check_sound(tag, wanted.audio, found["commands"])

    def check_look(
        self,
        tag: str,
        wanted: ExpectedButton,
        found: dict[str, Any],
        objects: Mapping[int, dict[str, Any]],
        disc_ids: list[int],
        wanted_ids: list[str],
    ) -> None:
        """A button where it was asked for, with its pictures and its neighbors."""
        position = (found["x"], found["y"])
        self.check(position == (wanted.x, wanted.y), f"{tag}: position {position}")
        for state in ("normal", "selected", "activated"):
            number = found[state]["start"]
            picture = objects.get(number) if number != NO_OBJECT else None
            size = (picture["w"], picture["h"]) if picture else None
            self.check(
                size == (wanted.width, wanted.height) and bool(picture and picture["rle"]["ok"]),
                f"{tag}: {state} object {number} of {size}, decodable",
            )
        neighbors = {
            direction: disc_ids[wanted_ids.index(target)]
            if (target := wanted.neighbors.get(direction, wanted.id)) in wanted_ids
            and wanted_ids.index(target) < len(disc_ids)
            else None
            for direction in DIRECTIONS
        }
        self.check(found["neighbors"] == neighbors, f"{tag}: neighbors {found['neighbors']}")

    def check_streams(self, tag: str, wanted: ExpectedButton, commands: list[Command]) -> None:
        """The audio and subtitle settings that a button's commands leave."""
        audio = subtitle = None
        shown: bool | None = None
        for command in commands:
            setting = stream_setting(command)
            if setting is not None:
                audio = setting.audio if setting.audio is not None else audio
                subtitle = setting.subtitle if setting.subtitle is not None else subtitle
                shown = setting.subtitle_shown
        self.check(audio == wanted.audio, f"{tag}: audio setting {audio} (expected {wanted.audio})")
        if wanted.subtitle is None:
            # (an audio setting alone hides the subtitles all the same: the plan warns of it)
            self.check(subtitle is None, f"{tag}: subtitle track unchanged")
        elif wanted.subtitle == 0:
            self.check(shown is False, f"{tag}: subtitles turned off")
        else:
            self.check(
                shown is True and subtitle == wanted.subtitle,
                f"{tag}: subtitle setting {subtitle} (expected {wanted.subtitle})",
            )
