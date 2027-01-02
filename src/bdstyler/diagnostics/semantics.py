"""Does a disc do what was asked of it? Checks of a disc read back by :mod:`.bdparse`.

The expectations (:class:`ExpectedDisc`) describe the disc in its own terms: movies, menus,
buttons and destinations. :mod:`.expectations` derives them from BDStyler's plan, with code of its
own; they could as well be written by hand.

Each check is named (:class:`Check`): the list tells what was verified, not only what failed.
The layout expected is the one BDStyler promises: the movies are the first titles of the index,
the menus come after them, each menu is a PlayList held on its picture with an IG stream. The
jumps are replayed statically, conditions aside: what a command does is read from its immediate
operands, as libbluray would execute it. The sound and subtitle tracks a movie starts with are
found by running the commands (:class:`_Machine`), registers and conditions included: before any
choice, and after each button that chooses some, which the disc keeps. A track is judged twice:
by the number asked for, as libbluray takes it, and by the first track listed by the PlayList that
plays, which a set-top player plays or shows whatever the number (docs/QUALIFICATION.md §5). The
track number ``N`` of a title is its ``N``-th one as BDStyler multiplexes them, from
:data:`AUDIO_PID` on for the sound and :data:`PG_PID` on for the subtitles.

A button may play several movies one after the other (:attr:`ExpectedButton.sequence`): its
commands and those of the movies, registers included, are then run from the button to the end of
the last movie. On such a disc, each movie is also run past its end when it starts alone, after a
button of one movie pressed while the disc still holds a list, and at the start of the disc.

The pop-up menu of a movie (:mod:`.popup`) is judged in every PlayList that plays the movie: its
buttons choose a track by its place in the PlayList that plays, which is not the same in all. A
button is run twice there. First as a set-top player should, by the guide of an authoring program:
it is left at the command that goes to a chapter, after which its relay runs, and at the one that
closes the menu, after which nothing does (docs/QUALIFICATION.md §5: seen on a player for the second
only). Then to its end, as libbluray does, without its relay. One that stays in the movie has to end
alike both times. The next movies then start with the tracks that it chose, and with their others as
if nobody had pressed it.

On a disc with a button that resumes (EXPERIMENTAL, ``"resume"``), the menus are reached without
leaving the title, which keeps the movie suspended (JUMP_OBJECT, CALL_OBJECT and CALL_TITLE 0 are
then read as jumps to a menu), and the movie that a player holds is followed: it is left by the Top
Menu key or a pop-up menu, the menus are browsed and their tracks chosen, then the button must go
back to it with the sound and the subtitles that it had, and do nothing when there is none.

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
from bdstyler.diagnostics.bdparse import (
    Command,
    Instruction,
    StreamSetting,
    immediate_operands,
    stream_setting,
)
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
#: The registers that say which sound plays and which subtitles are shown, as a command names
#: them, and the bit of the second that says whether they are.
_PSR = 0x80000000
_PSR_SOUND = 0x80000001
_PSR_SUBTITLES = 0x80000002
_SHOWN = 0x80000000
_TRACK = 0xFFF  # in that register: the number of the track


@dataclass(frozen=True, slots=True, kw_only=True)
class ExpectedButton:
    """A button: position and size, then what it does once activated.

    ``jump``: ``"title:N"``, ``"chapter:N:C"`` (movie ``N``, chapter ``C`` from 1),
    ``"menu:ID"``, ``"resume"`` (a button of a menu that goes back to the movie left for the
    menus, EXPERIMENTAL), or ``None`` when the button stays in its menu. ``audio`` and
    ``subtitle`` are the streams set before the jump (``subtitle`` 0: subtitles off), ``None``
    when unchanged;
    the disc keeps them for the movies started afterwards.
    ``neighbors``: the button reached by each arrow key; a missing direction keeps the selection
    on the button itself.
    ``sequence``: the movies (by number) that the button plays one after the other, ``jump``
    leading to the first; empty for a button that plays one movie at most.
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
    sequence: tuple[int, ...] = ()
    #: The languages that the button chooses by language (ISO 639-2); ``audio`` and ``subtitle``
    #: are then ``None``, but for a button of a pop-up menu, which also asks for the track of its
    #: own movie.
    audio_language: str | None = None
    subtitle_language: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ExpectedMenu:
    """A menu. It holds a picture, unless it moves (:attr:`moves`): ``music``, it plays a sound
    track; ``video`` (since 2.8.0), a video behind it. Its clip then plays again and again.

    With an ``end`` (EXPERIMENTAL), it is shown for a time only: a still menu holds its picture
    for ``hold`` seconds, a menu that moves plays its clip once; then the disc goes there.
    """

    id: str
    name: str
    default: str  # button selected when the menu opens
    buttons: tuple[ExpectedButton, ...]
    width: int = 1920
    height: int = 1080
    music: bool = False
    video: bool = False
    #: Where the disc goes once the menu has been shown, as ``ExpectedButton.jump``, or
    #: ``"stop"``; ``None``: nowhere.
    end: str | None = None
    #: How long a still menu that has an ``end`` is shown (s); ``None`` for the others.
    hold: float | None = None

    @property
    def moves(self) -> bool:
        return self.music or self.video


@dataclass(frozen=True, slots=True, kw_only=True)
class ExpectedTitle:
    """A movie: its chapters, audio and subtitle tracks, and where its end leads.

    ``end``: a destination as for :class:`ExpectedButton`, or ``"stop"``. ``default_subtitle``:
    the subtitle track shown when the movie starts (``None``: subtitles off). ``audio`` is the
    number of sound tracks; ``sounds`` says what each one is, as the PMT, the clip information
    and the PlayList must declare it (:mod:`.audio_types`), for a movie that keeps a DTS or a
    TrueHD track or writes LPCM (EXPERIMENTAL) and for no other: empty, its sound is not judged
    further.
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
    #: The language of each sound and subtitle track, in their order (``None``: none given).
    sound_languages: tuple[str | None, ...] = ()
    text_languages: tuple[str | None, ...] = ()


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
_STEPS = 1000  # more than any object of a disc: a loop without end stops here
#: The bits of the UO mask of next (4), search (1 to 3) and fast forward (11), counted from the
#: most significant: off while a menu that ends is shown.
_END_KEYS = sum(1 << (63 - bit) for bit in (1, 2, 3, 4, 11))
#: Where commands lead: the number of a title, and the (PlayList, chapter from 1) of an object.
_Jump = tuple[int | None, tuple[int, int] | None]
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
    #: The commands that played the last PlayList, and where the one that played it is.
    playing: tuple[Sequence[Command], int] | None = None
    # Of a disc with a button that resumes, ``False`` and empty otherwise.
    resumes: bool = False
    menus: Mapping[int, int] = field(default_factory=dict)  # BD title of each menu, by its object
    top: Sequence[Command] = ()  # the commands of the Top Menu object
    top_title: int | None = None  # the title that they go to
    #: The commands of the movie that is suspended, and where the one that played it is.
    suspended: tuple[Sequence[Command], int] | None = None
    #: The general registers that hold a copy of a player register (PSR), which is its own.
    copied: set[int] = field(default_factory=set)

    def copy(self) -> _Machine:
        return replace(self, registers=dict(self.registers), copied=set(self.copied))

    def as_libbluray(self) -> _Machine:
        """The same before a button of a pop-up menu, going on where a set-top player leaves it.
        Its relay may never run there: a key or the mouse can select another button in between.
        """
        return replace(self.copy(), goes_on=True, group=dict.fromkeys(self.group or {}, ()))

    def top_key(self) -> tuple[str, int, int] | None:
        """The viewer presses "Top Menu": as libbluray does it, the object that waits for the end
        of its PlayList is suspended if it asks to be, then the Top Menu object runs.
        """
        if self.playing is not None:
            commands = self.playing[0]
            if any(o["commands"] is commands and o.get("resume_intention") for o in self.objects):
                self.suspended = self.playing
        self.playing = None
        return self.run(self.top)

    def left(self) -> tuple[Any, ...]:
        """All that a button of a pop-up menu has changed."""
        tracks = (self.registers, self.audio, self.subtitle, self.shown)
        return (*tracks, self.mark, self.button, self.closed)

    def after_play(self) -> tuple[str, int, int] | None:
        """Once the PlayList that commands played has played, runs those that follow, as
        :meth:`run` does; ``None`` if none played.
        """
        if self.playing is None:
            return None
        commands, position = self.playing
        return self.run(commands, position + 1)

    def run(self, commands: Sequence[Command], start: int = 0) -> tuple[str, int, int] | None:
        """Runs ``commands`` (and the objects they jump to) until they play a PlayList, jump to a
        title or to an object that the machine does not have, or break off: the name of that command
        and its operands; ``None`` if they end without. Those of a button of a pop-up menu end where
        it closes the menu, or sends the movie to a mark: its relay then runs if it was enabled.
        libbluray goes on past both (:attr:`goes_on`).

        A button of a pop-up menu stops as well at what it has no reason to run, and at what this
        machine does not follow, rather than being said to do what comes after: a command that has
        a player leave it, that changes the button of another group, that reads a register of which
        the disc does not say what it holds.

        ``start``: the command that runs first.
        """
        position, before, self.playing = start, self.playing, None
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
            if name in ("PLAY_PL", "PLAY_PL_PM", "JUMP_TITLE", "BREAK"):
                if name.startswith("PLAY"):
                    self.playing = commands, position
                elif name == "JUMP_TITLE":
                    self.suspended = None  # a title forgets what was suspended
                return name, first, second
            if self.resumes and name in ("CALL_OBJECT", "CALL_TITLE"):
                self.suspended = before  # what plays is suspended, whatever it asks
                if name == "CALL_TITLE" and first == 0:
                    if self.group is not None:
                        return "JUMP_TITLE", self.top_title or 0, 0
                    commands, position = self.top, 0
                    continue
            if name == "JUMP_OBJECT" or (self.resumes and name == "CALL_OBJECT"):
                if first in self.menus:  # a menu, without leaving the title
                    return "JUMP_TITLE", self.menus[first], 0
                if not 0 <= first < len(self.objects):
                    return name, first, second
                commands, position = self.objects[first]["commands"], 0
                continue
            if self.resumes and name == "RESUME":
                if self.suspended is None:
                    return name, -1, 0  # nothing to go back to: a player may do anything
                self.playing, self.suspended = self.suspended, None
                resumed, at = self.playing
                return name, immediate_operands(resumed[at])[1] or 0, 0
            if name == "GOTO":
                position = first
                continue
            if self.group is not None and name not in _OVER_A_MOVIE:
                return name, first, second
            if name == "MOVE" and not instruction.immediate_dst:
                register, source = commands[position][1], commands[position][2]
                self.registers[register] = second
                if not instruction.immediate_src and source & _PSR:
                    self.copied.add(register)
                else:
                    self.copied.discard(register)
            if self.resumes and name == "AND" and not instruction.immediate_dst:
                self.registers[commands[position][1]] = first & second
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
            if setting is None and name == "SET_STREAM":
                setting = self.from_registers(commands[position][1])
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

    def from_registers(self, named: int) -> StreamSetting:
        """What a ``SET_STREAM`` sets when general registers hold the numbers, as libbluray reads
        it: its first operand names them.
        """

        def held(register: int) -> int:
            return self.registers.get(register, 0) & _TRACK

        return StreamSetting(
            audio=held((named >> 16) & _TRACK) if named & 0x80000000 else None,
            subtitle=held(named & _TRACK) if named & 0x8000 else None,
            subtitle_shown=bool(named & 0x4000),
        )

    def player_register(self, register: int) -> int:
        """What PSR1 or PSR2 holds, on a player that plays and shows the first track of each kind
        when no command chose one.
        """
        if register == _PSR_SOUND:
            return self.audio or 1
        return (self.subtitle or 1) | (_SHOWN if self.shown else 0)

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
                held = operand in self.registers
                if self.resumes and not held and operand in (_PSR_SOUND, _PSR_SUBTITLES):
                    values[place], held = self.player_register(operand), True
                written = place == 0 and instruction.name == "MOVE"
                known = known and (written or held)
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


def _sound_choice(wanted: ExpectedButton) -> int | str | None:
    """The sound that a button keeps for the movies to come: a language, a track number or
    ``None``.
    """
    return wanted.audio_language or wanted.audio


def _text_choice(wanted: ExpectedButton) -> int | str | None:
    """The same for the subtitles (0: none shown)."""
    return wanted.subtitle_language or wanted.subtitle


def _track_in(language: str, languages: Sequence[str | None]) -> int | None:
    """The first track (from 1) of those of these ``languages`` in ``language``; ``None``: none."""
    return languages.index(language) + 1 if language in languages else None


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
        # whether buttons play several movies one after the other, and what the disc then holds
        popups = [title.popup for title in expected.titles if title.popup is not None]
        self.in_turn = any(
            button.sequence for menu in [*expected.menus, *popups] for button in menu.buttons
        )
        self.held: list[dict[int, int]] = []  # the registers after each of those buttons
        self.movie_buttons: list[tuple[str, list[Command]]] = []  # those of one movie
        # whether a button resumes, which changes how the menus are reached: the BD title of
        # each menu by its object, the Top Menu object and the title that it goes to
        self.resumes = any(
            button.jump == "resume" for menu in expected.menus for button in menu.buttons
        )
        self.menu_objects: dict[int, int] = {}
        self.top_commands: list[Command] = []
        self.top_title: int | None = None
        if self.resumes:
            self.menu_objects = {
                self.titles[number - 1].get("movie_object", -1): number
                for number in self.menu_title.values()
                if number <= len(self.titles)
            }
            self.top_commands = self.commands_of(disc["index"]["top_menu"].get("movie_object", -1))
            self.top_title = self.jumps(self.top_commands)[0]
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
        self.check_alone()
        if self.resumes:
            self.check_resume()
        self.check_clips()
        self.check_backup()
        return self.checks

    def player(self, registers: dict[int, int] | None = None) -> _Machine:
        """A player that has just loaded the disc, or with these ``registers``."""
        return _Machine(
            self.objects,
            {} if registers is None else registers,
            resumes=self.resumes,
            menus=self.menu_objects,
            top=self.top_commands,
            top_title=self.top_title,
        )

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

    def jumps(self, commands: Sequence[Command]) -> _Jump:
        """Where ``commands`` lead: the title of their ``JUMP_TITLE``, and what the object of their
        ``JUMP_OBJECT`` plays (:meth:`chapter_of`). A jump that comes where a button is left already
        leads nowhere.
        """
        title: int | None = None
        chapter: tuple[int, int] | None = None
        for command in commands:
            name, dst, _ = immediate_operands(command)
            if name in _LEAVES:
                break
            if self.resumes:  # a menu reached without leaving the title, or left suspended
                if name in ("JUMP_OBJECT", "CALL_OBJECT") and dst in self.menu_objects:
                    name, dst = "JUMP_TITLE", self.menu_objects[dst]
                elif name == "CALL_TITLE" and dst == 0:
                    name, dst = "JUMP_TITLE", self.top_title
            if name == "JUMP_TITLE" and title is None:
                title = dst
            elif name == "JUMP_OBJECT" and dst is not None and chapter is None:
                chapter = self.chapter_of(dst)
        return title, chapter

    def chapter_of(self, number: int) -> tuple[int, int] | None:
        """The (PlayList, chapter from 1) that the object ``number`` plays with ``PLAY_PL_PM``."""
        playlist, mark = self.first(self.commands_of(number), "PLAY_PL_PM")
        return None if playlist is None or mark is None else (playlist, mark + 1)

    def ended(self, outcome: tuple[str, int, int] | None) -> _Jump:
        """Where commands lead, as :meth:`jumps` says it, from what :meth:`_Machine.run` returned:
        it followed them, and knows of a jump that they never come to.
        """
        name, number, _ = outcome or ("", 0, 0)
        title = number if name == "JUMP_TITLE" else None
        return title, self.chapter_of(number) if name == "JUMP_OBJECT" else None

    def bd_title(self, destination: str | None) -> int | None:
        """BD title that a destination starts with a JUMP_TITLE; ``None`` for anything else."""
        kind, _, rest = (destination or "").partition(":")
        if kind == "title":
            return int(rest)
        if kind == "menu":
            return self.menu_title.get(rest)
        return None

    def check_destination(self, tag: str, wanted: str | None, commands: list[Command]) -> None:
        self.check_jump(tag, wanted, self.jumps(commands))

    def check_jump(self, tag: str, wanted: str | None, jump: _Jump) -> None:
        title, chapter = jump
        kind, _, rest = (wanted or "").partition(":")
        if kind == "chapter":
            number, mark = (int(part) for part in rest.split(":"))
            if mark == 1:  # chapter 1: the start of the movie
                self.check(
                    title == number, f"{tag}: chapter 1 -> title {title} (expected {number})"
                )
            else:
                target = (self.playlist_of_title.get(number), mark)
                self.check(
                    chapter == target,
                    f"{tag}: chapter {mark} of title {number} -> PLAY_PL_PM {chapter} "
                    f"(expected {target})",
                )
        elif kind in ("title", "menu"):
            target_title = self.bd_title(wanted)
            self.check(title == target_title, f"{tag}: -> title {title} (expected {target_title})")
        elif kind == "resume":  # see check_resume
            self.check(
                title is None and chapter is None, f"{tag}: no jump but the one that resumes"
            )
        else:
            self.check(title is None and chapter is None, f"{tag}: no jump")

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
            if self.in_turn:
                self.check_end(number, title)
            else:
                commands = self.title_commands(number)
                self.check_destination(f"title {number}: end", title.end, commands)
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
        machine = self.player()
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
        machine = self.player()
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
        # a button that plays several movies starts its own movie again
        own = bool(target) and target[0] == number and not wanted.sequence
        mark = target[1] - 1 if own and kind == "chapter" else 0
        tracks: set[int] = set()  # the PlayLists where it does not choose the tracks asked for
        ends: set[int] = set()  # those where it does not close the menu, or go where it should
        kept: list[dict[int, int]] = []  # what the registers of the disc hold after it
        copies: set[int] = set()  # those that hold what the player had, which differs by nature
        jumps: list[_Jump] = []  # where it leads
        commands = {played: button["commands"] for played, button in pressed.items()}
        for played, button in pressed.items():
            itself = button["id"]
            group = {itself: (), **relays_of(pages[played], itself)}
            for shown in (True, False) if title.subtitles else (False,):
                # its own commands only: a movie that it starts chooses its tracks itself
                state = {_PSR_SUBTITLES: _SHOWN | 1 if shown else 1}
                machine = _Machine(
                    (),
                    state,
                    group=group,
                    button=itself,
                    resumes=self.resumes,
                    menus=self.menu_objects,
                    top_title=self.top_title,
                )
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
                copies.update(machine.copied)
                jumps.append(self.ended(outcome))
        self.check(not tracks, f"{tag}: {_choice(wanted)}{_in_playlists(tracks)}")
        main = next(iter(commands.values()))
        if own or wanted.jump is None:
            what = (
                f"goes to chapter {mark + 1}, the movie not started again"
                if own
                else "the menu closes"
            )
            self.check(not ends, f"{tag}: {what}{_in_playlists(ends)}")
        else:
            self.check_jump(tag, wanted.jump, jumps[0])
            if wanted.audio is not None and _text_choice(wanted) is None:
                self.check_own_subtitles(tag, main)
            self.check_movies_of(tag, wanted, main)
        if len(commands) > 1:

            def own_of(registers: Mapping[int, int]) -> dict[int, int]:
                return {key: value for key, value in registers.items() if key not in copies}

            same = all(own_of(registers) == own_of(kept[0]) for registers in kept)
            same = same and all(jump == jumps[0] for jump in jumps)
            self.check(same, f"{tag}: the same in the {len(commands)} PlayLists of the movie")
        # what the movies to come play may not depend on the number that the track had here
        if (text := _text_choice(wanted)) is not None:
            self.check_memory(tag, text, *commands.values())
        if (sound := _sound_choice(wanted)) is not None:
            self.check_sound(tag, sound, *commands.values())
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
    def after_button(
        self, commands: list[Command], machine: _Machine | None = None
    ) -> tuple[_Machine, int | None, int | None]:
        """A player once the commands of a button have run (on ``machine``, else on one that has
        just loaded the disc): the movie they start, if any, and the PlayList that then plays.
        """
        machine = self.player() if machine is None else machine
        outcome = machine.run(commands)
        launched: int | None = None
        played: int | None = None
        if outcome is not None and outcome[0] == "JUMP_TITLE":
            if 1 <= outcome[1] <= len(self.expected.titles):  # a movie, not a menu
                launched = outcome[1]
                played = _played(machine.run(self.title_commands(launched)))
        elif outcome is not None and outcome[0] == "PLAY_PL_PM":  # a chapter's object
            played = outcome[1]
            launched = self.movie_of(played)
        return machine, launched, played

    def movie_of(self, playlist: int) -> int | None:
        """The movie that ``playlist`` plays, by its number; ``None`` for none."""
        clip = self.clip_of(playlist)
        numbers = range(1, len(self.expected.titles) + 1)
        return next(
            (n for n in numbers if self.clip_of(self.playlist_of_title.get(n)) == clip), None
        )

    # --- movies played one after the other ------------------------------------
    def leads(self, destination: str | None) -> str:
        """``destination`` as :meth:`arrived` says it: chapter 1 is the start of the movie."""
        kind, _, rest = (destination or "stop").partition(":")
        if kind == "chapter" and rest.endswith(":1"):
            return f"title:{rest.removesuffix(':1')}"
        return destination or "stop"

    def arrived(self, outcome: tuple[str, int, int] | None) -> tuple[str, int | None]:
        """Where commands lead, from what :meth:`_Machine.run` returned, said as the destinations
        expected are, and the movie that starts, if one does.
        """
        if outcome is None:
            return "stop", None
        name, number, mark = outcome
        if name == "JUMP_TITLE":
            if 1 <= number <= len(self.expected.titles):
                return f"title:{number}", number
            menu = next((key for key, title in self.menu_title.items() if title == number), None)
            return (f"menu:{menu}" if menu is not None else f"BD title {number}"), None
        if name == "PLAY_PL_PM":
            movie = self.movie_of(number)
            return f"chapter:{movie}:{mark + 1}", movie
        if name == "BREAK":  # the object ends: nothing follows
            return "stop", None
        return name, None

    def follow(self, machine: _Machine) -> tuple[str, int | None]:
        """Once the movie that plays on ``machine`` has played: where it leads, and the movie
        that then starts, if one does, run up to its PlayList.
        """
        outcome = machine.after_play()
        destination, movie = self.arrived(outcome)
        if outcome is not None and outcome[0] == "JUMP_TITLE" and movie is not None:
            machine.run(self.title_commands(movie))
        return destination, movie

    def check_end(self, number: int, title: ExpectedTitle) -> None:
        """Where a movie started alone leads once it has played: on a disc whose buttons play
        several movies, its object holds more than the jump of its end.
        """
        machine = self.player()
        machine.run(self.title_commands(number))
        found, _ = self.follow(machine)
        wanted = self.leads(title.end)
        self.check(found == wanted, f"title {number}: end: -> {found} (expected {wanted})")

    def check_movies_of(self, tag: str, wanted: ExpectedButton, commands: list[Command]) -> None:
        """A button that starts a movie on a disc whose buttons may play several: those of one
        movie are judged once all have been (:meth:`check_alone`); the others play their movies
        one after the other, the last one then leading where its end says, and a movie that this
        starts ends as it does alone.
        """
        if not self.in_turn or not (wanted.jump or "").startswith(("title:", "chapter:")):
            return
        if not wanted.sequence:
            self.movie_buttons.append((tag, commands))
            return
        movies = len(self.expected.titles)
        if not all(1 <= number <= movies for number in wanted.sequence):
            self.check(False, f"{tag}: plays movies {wanted.sequence} of {movies}")
            return
        machine, launched, _ = self.after_button(commands)
        self.held.append(dict(machine.registers))
        movie, found = launched, [f"title:{launched}"]
        for _ in wanted.sequence:
            if movie is None:
                break
            destination, movie = self.follow(machine)
            found.append(destination)
        last = self.expected.titles[wanted.sequence[-1] - 1]
        expected = [f"title:{number}" for number in wanted.sequence] + [self.leads(last.end)]
        self.check(found == expected, f"{tag}: plays {', '.join(found)} (expected {expected})")
        if movie is not None:
            then, _ = self.follow(machine)
            own = self.leads(self.expected.titles[movie - 1].end)
            self.check(then == own, f"{tag}: title {movie} then ends as alone, -> {then}")

    def check_alone(self) -> None:
        """A movie started by a button of one movie, with the disc, by "Top Menu" or by the end
        of a menu, ends as its end action says, even once a button that plays several has been
        pressed.
        """
        if not self.held:
            return
        self.check_menu_ends_alone()
        starts = [
            (label, self.commands_of(self.disc["index"][key].get("movie_object", -1)))
            for key, label in (("first_playback", "First Playback"), ("top_menu", "Top Menu"))
        ]
        for tag, commands in [*self.movie_buttons, *starts]:
            wrong: set[int] = set()
            judged = False
            for registers in self.held:
                machine, launched, _ = self.after_button(commands, self.player(dict(registers)))
                if launched is None:  # a menu: what starts from there is judged as a button
                    continue
                judged = True
                destination, _ = self.follow(machine)
                if destination != self.leads(self.expected.titles[launched - 1].end):
                    wrong.add(launched)
            if judged:
                where = f" (wrong in title {', '.join(map(str, sorted(wrong)))})" if wrong else ""
                self.check(not wrong, f"{tag}: the movie ends as alone, after a list{where}")

    def check_menu_ends_alone(self) -> None:
        """The movie that the end of a menu starts, once a button that plays several has been
        pressed and the menus were called, ends as it does alone.
        """
        for menu in self.expected.menus:
            if not (menu.end or "").startswith(("title:", "chapter:")):
                continue
            wrong: set[int] = set()
            judged = False
            for registers in self.held:
                machine = self.player(dict(registers))
                machine.run(self.title_commands(self.menu_title[menu.id]))
                _, launched = self.follow(machine)
                if launched is None:  # judged by check_end_of_menu
                    continue
                judged = True
                destination, _ = self.follow(machine)
                if destination != self.leads(self.expected.titles[launched - 1].end):
                    wrong.add(launched)
            if judged:
                where = f" (wrong in title {', '.join(map(str, sorted(wrong)))})" if wrong else ""
                tag = f"menu {menu.name}: once it has ended"
                self.check(not wrong, f"{tag}, the movie ends as alone, after a list{where}")

    # --- "Resume" (EXPERIMENTAL) -------------------------------------------------
    def check_resume(self) -> None:
        """A button that resumes goes back to the movie left for the menus, where it was, with the
        sound and the subtitles that it had, and does nothing with no movie left. Its jumps keep the
        movie suspended, and only the objects that play a movie ask to be.
        """
        wrong = [
            number
            for number, each in enumerate(self.objects)
            if bool(each.get("resume_intention")) != self.plays_a_movie(each["commands"])
        ]
        found = f" (wrong in object {', '.join(map(str, wrong))})" if wrong else ""
        self.check(
            not wrong,
            f"resume: the objects that play a movie ask to be suspended, and no other{found}",
        )
        buttons = {menu.id: self.menu_commands(menu) for menu in self.expected.menus}
        self.check_menu_jumps_keep(buttons)
        resumers = [
            (menu, place, button)
            for menu in self.expected.menus
            for place, button in enumerate(menu.buttons)
            if button.jump == "resume" and place < len(buttons[menu.id])
        ]
        for menu, place, button in resumers:
            numbers = (button.audio, button.subtitle)
            languages = (button.audio_language, button.subtitle_language)
            chooses = any(choice is not None for choice in (*numbers, *languages))
            tag = f"menu {menu.name} / '{button.label}'"
            self.check_idle(tag, buttons[menu.id][place], chooses=chooses)
        self.check_goes_back(resumers, buttons)

    def popup_on_disc(self, playlist: int | None) -> list[dict[str, Any]]:
        """The buttons of the pop-up menu that ``playlist`` carries, as the disc has them."""
        file = self.playlist_file(playlist)
        clip = menu_clip_of(file) if file else None
        ig = (self.disc["streams"].get(clip) or {}).get("ig") if clip else None
        pages = ((ig or {}).get("ics") or {}).get("pages")
        return menu_buttons(pages[0]) if pages else []

    def plays_a_movie(self, commands: Sequence[Command]) -> bool:
        return any(
            name in ("PLAY_PL", "PLAY_PL_PM") and dst is not None and self.movie_of(dst) is not None
            for name, dst, _ in map(immediate_operands, commands)
        )

    def menu_commands(self, menu: ExpectedMenu) -> list[list[Command]]:
        """The commands of the buttons of a menu, in their order; none if its stream is missing."""
        playlist = self.playlist_file(self.playlist_of_title.get(self.menu_title[menu.id]))
        clip = playlist["items"][0]["clip"] if playlist and playlist["items"] else None
        ig = (self.disc["streams"].get(clip) or {}).get("ig") or {}
        pages = (ig.get("ics") or {}).get("pages") or []
        if not pages:
            return []
        return [button["commands"] for group in pages[0]["bogs"] for button in group["buttons"]]

    def check_menu_jumps_keep(self, buttons: Mapping[str, list[list[Command]]]) -> None:
        """No jump to a menu forgets the movie that is left (JUMP_TITLE does): those of the menus,
        of their objects, of the pop-up menus and of the Top Menu object.
        """
        menu_titles = set(self.menu_title.values())

        def forgets(commands: Sequence[Command]) -> bool:
            return any(
                name == "JUMP_TITLE" and dst in menu_titles
                for name, dst, _ in map(immediate_operands, commands)
            )

        wrong = [
            f"menu {menu.name}"
            for menu in self.expected.menus
            if forgets(self.title_commands(self.menu_title[menu.id]))
            or any(map(forgets, buttons[menu.id]))
        ]
        if forgets(self.top_commands):
            wrong.append("Top Menu")
        movies = range(1, len(self.expected.titles) + 1)
        if any(
            forgets(button["commands"])
            for number in movies
            for playlist in self.plays(number)
            for button in self.popup_on_disc(playlist)
        ):
            wrong.append("a pop-up menu")
        where = f" (wrong in {', '.join(wrong)})" if wrong else ""
        self.check(not wrong, f"resume: the jumps to a menu keep the movie that is left{where}")

    def check_idle(self, tag: str, commands: list[Command], *, chooses: bool) -> None:
        """With no movie left, at the start of the disc or once a movie has ended, the button goes
        nowhere, "Top Menu" pressed or not; unless it ``chooses`` tracks, it changes nothing at all.
        """
        players = [self.player()]
        for number in range(1, len(self.expected.titles) + 1):
            machine = self.player()
            machine.run(self.title_commands(number))
            outcome = machine.after_play()
            if self.arrived(outcome)[1] is None:  # it led to a menu, where the button can be
                self.enter(machine, outcome)
                players.append(machine)
        for machine in list(players):
            again = machine.copy()
            self.enter(again, again.top_key())
            players.append(again)
        idle = True
        for machine in players:
            before = machine.copy().left()
            idle = idle and machine.run(commands) is None
            idle = idle and (chooses or machine.left() == before)
        self.check(idle, f"resume: {tag} does nothing with no movie left")

    def check_goes_back(
        self,
        resumers: Sequence[tuple[ExpectedMenu, int, ExpectedButton]],
        buttons: Mapping[str, list[list[Command]]],
    ) -> None:
        """Each movie, however it was started, is left by "Top Menu" or by a pop-up menu; the menus
        are browsed and their tracks chosen; then the button goes back to it, with the tracks that
        it had when it was left: those that a button of its pop-up menu chose on the way included.
        """
        starts: list[tuple[_Machine, int, int | None]] = []  # player, movie, PlayList
        for number in range(1, len(self.expected.titles) + 1):
            machine = self.player()
            starts.append((machine, number, _played(machine.run(self.title_commands(number)))))
        for menu in self.expected.menus:
            for place, button in enumerate(menu.buttons):
                if (button.jump or "").startswith(("title:", "chapter:")):
                    if place >= len(buttons[menu.id]):
                        continue
                    machine, launched, played = self.after_button(buttons[menu.id][place])
                    if launched is not None:
                        starts.append((machine, launched, played))
        paths = self.menu_paths()
        choosers = [
            commands
            for menu in self.expected.menus
            for place, commands in enumerate(buttons[menu.id])
            if place < len(menu.buttons) and menu.buttons[place].jump is None
        ]
        wrong: dict[tuple[str, int], set[str]] = {}  # (menu, place of the button) -> the cases
        for machine, number, playlist in starts:
            tracks = self.tracks(machine, playlist)
            goes_on = self.follow(machine.copy())[0]
            for how, left in self.leavings(machine, number, playlist):
                # a button of the pop-up menu may choose tracks before it leaves the movie
                had = tracks if how == "Top Menu" else self.tracks(left, playlist)
                for menu, place, _ in resumers:
                    for away in (False, True):
                        player = left.copy()
                        if away:  # "Top Menu" again, through the menus, the tracks changed
                            self.enter(player, player.top_key())
                            if menu.id not in paths:
                                continue
                            for name, step in paths[menu.id]:
                                self.enter(player, player.run(buttons[name][step]))
                            for commands in choosers:
                                player.run(commands)
                        elif how == "Top Menu" and self.menu_title[menu.id] != self.top_title:
                            continue
                        outcome = player.run(buttons[menu.id][place])
                        good = outcome is not None and outcome[:2] == ("RESUME", playlist)
                        good = good and self.tracks(player, playlist) == had
                        good = good and self.follow(player)[0] == goes_on
                        if not good:
                            wrong.setdefault((menu.id, place), set()).add(
                                f"title {number} left by {how}"
                            )
        for menu, place, button in resumers:
            cases = sorted(wrong.get((menu.id, place), ()))
            where = f" (wrong: {', '.join(cases[:4])})" if cases else ""
            self.check(
                not cases,
                f"resume: menu {menu.name} / '{button.label}' goes back to the movie left, with "
                f"its tracks{where}",
            )

    def leavings(
        self, machine: _Machine, number: int, playlist: int | None
    ) -> list[tuple[str, _Machine]]:
        """The ways to leave the movie that plays on ``machine`` for the menus, each with the
        player once it is in the menus.
        """
        left = machine.copy()
        self.enter(left, left.top_key())
        found = [("Top Menu", left)]
        title = self.expected.titles[number - 1]
        if title.popup is None:
            return found
        pressed = self.popup_on_disc(playlist)
        for button, on_disc in zip(title.popup.buttons, pressed, strict=False):
            if (button.jump or "").startswith("menu:"):
                left = machine.copy()
                self.enter(left, left.run(on_disc["commands"]))
                found.append((f"'{button.label}' of its pop-up menu", left))
        return found

    def enter(self, machine: _Machine, outcome: tuple[str, int, int] | None) -> None:
        """Runs the object of the menu that ``outcome`` jumps to, up to its picture."""
        if outcome is not None and outcome[0] == "JUMP_TITLE":
            machine.run(self.title_commands(outcome[1]))

    def menu_paths(self) -> dict[str, list[tuple[str, int]]]:
        """The buttons to press to reach each menu from that of "Top Menu", by menu and place."""
        menus = {menu.id: menu for menu in self.expected.menus}
        top = (self.expected.top_menu or "").removeprefix("menu:")
        found: dict[str, list[tuple[str, int]]] = {top: []} if top in menus else {}
        queue = list(found)
        for name in queue:
            for place, button in enumerate(menus[name].buttons):
                kind, _, target = (button.jump or "").partition(":")
                if kind == "menu" and target in menus and target not in found:
                    found[target] = [*found[name], (name, place)]
                    queue.append(target)
        return found

    def tracks(self, machine: _Machine, playlist: int | None) -> tuple[Any, ...]:
        """The sound that ``machine`` plays in ``playlist`` and the subtitles that it shows, by
        their PIDs.
        """
        sounds, texts = self.listed(playlist, "audio"), self.listed(playlist, "pg")
        heard = sounds[(machine.audio or 1) - 1 :][:1]
        seen = texts[(machine.subtitle or 1) - 1 :][:1] if machine.shown else []
        return tuple(heard), bool(machine.shown), *seen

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

    def check_memory(self, tag: str, chosen: int | str, *commands: list[Command]) -> None:
        """The subtitles a button chooses (a track number, 0: off, or a language) are kept: the
        movie it starts shows them, and so does every movie started afterwards that has them; the
        others show their own. ``commands``: as :meth:`check_kept` takes them.
        """
        titles = {n: title for n, title in enumerate(self.expected.titles, 1) if title.subtitles}
        if not titles:
            return

        def shown_of(title: ExpectedTitle) -> int | None:
            if isinstance(chosen, str):
                return _track_in(chosen, title.text_languages) or title.default_subtitle
            return (chosen or None) if chosen <= title.subtitles else title.default_subtitle

        def judge(movie: int, state: _Machine, playlist: int | None) -> tuple[bool, bool]:
            return self.shows(state, playlist, shown_of(titles[movie]))

        if isinstance(chosen, str):
            what = f"subtitles in {chosen}"
            has_it = list(titles)  # its track of the language, else its own
            placed = True
        else:
            what = f"subtitle track {chosen}" if chosen else "subtitles off"
            # a movie without the track, started by the button itself, shows nothing of it
            has_it = [n for n, title in titles.items() if chosen <= title.subtitles]
            placed = chosen > 0
        self.check_kept(tag, what, commands, list(titles), judge, at_launch=has_it, placed=placed)

    def check_sound(self, tag: str, chosen: int | str, *commands: list[Command]) -> None:
        """The sound a button chooses (a track number or a language) is kept: the movie it
        starts plays it, and so does every movie started afterwards that has it; the others play
        their first one, which they have to ask for on a disc whose pop-up menus choose sounds,
        or whose buttons choose languages. ``commands``: as :meth:`check_kept` takes them.
        """
        titles = {n: title for n, title in enumerate(self.expected.titles, 1) if title.audio > 1}
        if not titles:
            return

        most = max(title.audio for title in titles.values())

        def judge(movie: int, state: _Machine, playlist: int | None) -> tuple[bool, bool]:
            title = titles[movie]
            if isinstance(chosen, str):
                track = _track_in(chosen, title.sound_languages) or 1
                # asked for by number, whatever the player had chosen before
                asked, first = self.hears(state, playlist, track, left=False)
                return asked and state.audio is not None, first
            left = chosen > most or not self.sounds_over_a_movie
            track = chosen if chosen <= title.audio else 1
            return self.hears(state, playlist, track, left=left)

        what = f"sound in {chosen}" if isinstance(chosen, str) else f"sound track {chosen}"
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
            sound = _sound_choice(wanted) is None and title.audio > 1
            subtitles = _text_choice(wanted) is None and title.subtitles > 0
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
            machine = self.player({register: value})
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
        if menu.end is not None:
            self.check_end_of_menu(menu, number, playlist)
        elif menu.moves:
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
        if menu.moves and menu.end is None:
            self.check_kept_selection(menu, number, page["default_selected"], default)
        else:
            self.check(
                page["default_selected"] == default,
                f"menu {name}: default button {page['default_selected']} (expected {default})",
            )
        objects = stream["ig"]["objects"]
        for wanted, found in zip(menu.buttons, buttons, strict=False):
            self.check_button(name, wanted, found, objects, disc_ids, wanted_ids)

    def check_sounds_of_menu(self, menu: ExpectedMenu, item: Mapping[str, Any]) -> None:
        """A menu that moves: its clip is played to its end, with one sound track with a music
        and none without (a video behind it gives no sound).
        """
        name = menu.name
        of = "music" if menu.music else "video"
        self.check(
            item["still_mode"] == 0,
            f"menu {name}: played to the end of its {of} (still_mode={item['still_mode']})",
        )
        sound = [stream["kind"] for stream in item["streams"]].count("audio")
        wanted, expected = (1, "its music: 1") if menu.music else (0, "no music: 0")
        self.check(sound == wanted, f"menu {name}: {sound} audio track(s) in the MPLS ({expected})")

    def check_end_of_menu(
        self, menu: ExpectedMenu, number: int, playlist: Mapping[str, Any]
    ) -> None:
        """A menu that ends (EXPERIMENTAL): a still one holds its picture for its time, one that
        moves plays its clip once, the keys that would go to its end at once are off, and its
        object then leads where its end says.
        """
        name, item = menu.name, playlist["items"][0]
        if menu.moves:
            self.check_sounds_of_menu(menu, item)
        else:
            held = max(1, int((menu.hold or 0) + 0.5) - 1)
            self.check(
                (item["still_mode"], item["still_time"]) == (1, held),
                f"menu {name}: picture held {item['still_time']} s after its clip "
                f"(still_mode={item['still_mode']}, expected {held} s)",
            )
        masks = (playlist.get("uo_mask"), item.get("uo_mask"))
        off = all(int(mask or "0", 16) & _END_KEYS == _END_KEYS for mask in masks)
        self.check(off, f"menu {name}: next, fast forward and search are off")
        machine = self.player()
        played = _played(machine.run(self.title_commands(number)))
        wanted_clip = self.playlist_of_title.get(number)
        self.check(played == wanted_clip, f"menu {name}: plays PlayList {played}")
        found, _ = self.arrived(machine.after_play())
        wanted = self.leads(menu.end)
        self.check(
            found == wanted, f"menu {name}: once it has played -> {found} (expected {wanted})"
        )

    def check_motion(self, menu: ExpectedMenu, number: int, item: Mapping[str, Any]) -> None:
        """A menu that moves and does not end: see :meth:`check_sounds_of_menu`, and the object
        of the menu plays its clip again without end.
        """
        name = menu.name
        self.check_sounds_of_menu(menu, item)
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
        self.check_movies_of(tag, wanted, found["commands"])
        if (text := _text_choice(wanted)) is not None:
            self.check_memory(tag, text, found["commands"])
        if (sound := _sound_choice(wanted)) is not None:
            self.check_sound(tag, sound, found["commands"])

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
