"""A "Resume" button, which goes back to the movie that was left for the menus: a complement to the
navigation of ``bdmvkit``.

HDMV holds one suspended movie object, with the position of the playback (PSR4 to 8 and 10 to 12),
and gives it back with RESUME. The navigation that ``bdmvkit`` writes never uses it: the Top Menu
object and the links between the menus go to another title (JUMP_TITLE), which discards what is
suspended, and every movie object asks to be resumed (``resume_intention_flag``), menus included.
On a disc with a button that resumes (action ``resume``), BDStyler completes the commands that
``bdmvkit`` writes:

* only the objects that play a movie ask to be suspended when a menu is called;
* the menus are reached without leaving the title (JUMP_OBJECT), which keeps the suspended movie;
* a button of a pop-up menu that opens a menu suspends the movie: CALL_TITLE 0 for the Top Menu,
  CALL_OBJECT for another menu;
* what suspends a movie first keeps the numbers of its sound and subtitle tracks (PSR1 and PSR2,
  which the player does not back up and a menu may change), and the button that resumes gives them
  back before RESUME; the tracks chosen in the menus meanwhile are for the movies started later
  (:mod:`bdstyler.bdmv.stream_memory`);
* a register says whether there is a movie to resume (:data:`STATE_REGISTER`), so that the button
  does nothing when there is none: at the start of the disc, or after the end of a movie.

The button does not jump to RESUME itself: it compares the register, then jumps to an object added
after all the others, which restores the tracks and resumes.

A register is zero when a disc is loaded. A disc without a button that resumes is written as
before, byte for byte.

``bdmvkit`` has no option for this, and its pinned version is left as it is: while a disc that
resumes is written, two methods of ``bdmvkit.nav.Navigation`` and the function that writes
MovieObject.bdmv are completed (:func:`resumable`, which the writer enters for such a disc only).
To be entered after :mod:`bdstyler.bdmv.title_sequences` and
:mod:`bdstyler.bdmv.stream_memory`, so that it completes what they write.
"""

from __future__ import annotations

import importlib
import struct
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

__all__ = [
    "SAVED_SOUND_REGISTER",
    "SAVED_SUBTITLE_REGISTER",
    "STATE_REGISTER",
    "disc_resumes",
    "over_a_movie",
    "resumable",
]

#: General register that says whether there is a movie to resume: 0 none (the start of the disc,
#: the end of a movie), 1 a movie plays, 2 the movie was left for a menu, and is suspended.
#: ``bdmvkit`` keeps its own state in the first registers (``bdmvkit.nav.*_REG``),
#: :mod:`bdstyler.bdmv.stream_memory` uses 100 to 102 and :mod:`bdstyler.bdmv.title_sequences`
#: 103.
STATE_REGISTER = 104
#: General registers that keep the sound and the subtitles of the suspended movie: what PSR1 and
#: PSR2 held when it was left.
SAVED_SOUND_REGISTER = 105
SAVED_SUBTITLE_REGISTER = 106
_PLAYING, _SUSPENDED = 1, 2
#: A player status register, as a command reads it, and those of the two kinds of tracks.
_PSR = 0x80000000
_SOUND_PSR, _SUBTITLE_PSR = 1, 2
#: PSR2: the number of the subtitle stream in its low 12 bits; bit 31: it is shown.
_STREAM_NUMBER, _SHOWN = 0x0FFF, 0x80000000
#: The ``resume_intention_flag`` of a movie object, and where the objects start in
#: MovieObject.bdmv: after its header (magic, version, extension address, reserved), the length and
#: the two fields that precede them.
_SUSPENDABLE = 0x8000
_FIRST_OBJECT = 50

#: Two discs written at once must not restore each other's methods.
_LOCK = threading.Lock()


def disc_resumes(program: Any) -> bool:
    """Whether a button of the disc of ``program`` (``bdmvkit``'s) resumes the movie."""
    parse = importlib.import_module("bdmvkit.program").parse_action
    return any(parse(button.action or "stop")[0] == "resume" for button in program.buttons())


def over_a_movie(navigation: Any) -> Any:
    """``navigation``, to write the buttons of the pop-up menus: they run over a movie, which a
    jump to a menu suspends.
    """
    navigation.over_a_movie = True
    return navigation


class _Objects(list[list[bytes]]):
    """The movie objects of a disc that resumes, with the indexes of those that play a movie."""

    movies: frozenset[int] = frozenset()


@contextmanager
def resumable() -> Iterator[None]:
    """Within this context, the navigation that ``bdmvkit`` writes for a disc with a button that
    resumes (:func:`disc_resumes`) keeps the movie suspended while the menus are shown (see the
    module). A disc without such a button is written as ``bdmvkit`` and the other complements
    write it.
    """
    hdmv: Any = importlib.import_module("bdmvkit.hdmv")
    program: Any = importlib.import_module("bdmvkit.program")
    kit_nav: Any = importlib.import_module("bdmvkit.nav")
    navigation: Any = kit_nav.Navigation

    with _LOCK:
        link, objects, movie_objects = navigation.link, navigation.objects, kit_nav.movie_objects

        def linking(
            self: Any,
            action: str | None,
            override: str | None = None,
            audio: int | None = None,
            subtitle: int | None = None,
        ) -> list[bytes]:
            commands: list[bytes] = link(self, action, override, audio, subtitle)
            if not disc_resumes(self.program):
                return commands
            if program.parse_action(action or "stop")[0] == "resume":
                # bdmvkit writes RESUME alone: with no movie suspended, a player may do anything
                at = commands.index(hdmv.resume())
                commands[at : at + 1] = [
                    hdmv.if_equal(STATE_REGISTER, _SUSPENDED),
                    hdmv.jump_object(_resume_object_number(self)),
                ]
                return commands
            menus = _menu_jumps(hdmv, self)
            if getattr(self, "over_a_movie", False):
                return _suspending(hdmv, commands, menus, _top_menu_title(program, self))
            return _within_the_title(hdmv, commands, menus)

        def suspendable(self: Any, menus: Any = None) -> list[list[bytes]]:
            written: list[list[bytes]] = objects(self, menus)
            if not disc_resumes(self.program):
                return written
            films = ("title", "playlist", "playall")
            movies = frozenset(
                {index for index, (kind, _, _) in enumerate(self.titles) if kind in films}
                | set(self.chapter_objects.values())
            )
            menu_jumps = _menu_jumps(hdmv, self)
            for index, commands in enumerate(written):
                if index in movies:
                    written[index] = _around_plays(hdmv, commands)
                elif index < len(self.titles):  # a menu, or a transition to one
                    written[index] = _within_the_title(hdmv, commands, menu_jumps)
            written[self.first_play] = [hdmv.move(STATE_REGISTER, 0), *written[self.first_play]]
            # Top Menu: a movie that plays is suspended, its tracks kept first
            leaving = _leaving(hdmv)
            written[self.top_menu] = [
                hdmv.if_not_equal(STATE_REGISTER, _PLAYING),
                hdmv.goto(2 + len(leaving)),
                *leaving,
                *_within_the_title(hdmv, written[self.top_menu], menu_jumps),
            ]
            # after every object of bdmvkit: the buttons that resume jump to this one
            if len(written) != _resume_object_number(self):
                raise ValueError("the movie objects are not as many as expected")
            written.append(_resume_object(hdmv, kit_nav.LAST_MENU_REG))
            result = _Objects(written)
            result.movies = movies
            return result

        def flagged(written: list[list[bytes]]) -> bytes:
            data: bytes = movie_objects(written)
            if not isinstance(written, _Objects):
                return data
            return _with_flags(data, written)

        navigation.link, navigation.objects = linking, suspendable
        kit_nav.movie_objects = flagged
        try:
            yield
        finally:
            navigation.link, navigation.objects = link, objects
            kit_nav.movie_objects = movie_objects


def _resume_object_number(navigation: Any) -> int:
    """The number of the object that resumes: it follows those of ``bdmvkit``, which are one per
    title, First Playback, Top Menu, the chapter objects, then the overrides.
    """
    return (
        len(navigation.titles)
        + 2
        + len(navigation.chapter_objects)
        + len(navigation.program.overrides)
    )


def _menu_jumps(hdmv: Any, navigation: Any) -> dict[bytes, int]:
    """The JUMP_TITLE of each menu of ``navigation`` (and of each transition to one), with the
    number of its title: the object of a title comes at its number less one.
    """
    return {
        hdmv.jump_title(number): number
        for number, (kind, _, _) in enumerate(navigation.titles, 1)
        if kind in ("menu", "transition")
    }


def _top_menu_title(program: Any, navigation: Any) -> int | None:
    """The number of the title of the menu that the Top Menu object goes to."""
    menus = navigation.program.menus
    key = navigation.program.title_key or (f"menu:{menus[0].id}" if menus else None)
    kind, ident, _ = program.parse_action(key or "stop")
    return navigation.numbers.get(f"menu:{ident}") if kind == "menu" else None


def _within_the_title(hdmv: Any, commands: list[bytes], menus: Mapping[bytes, int]) -> list[bytes]:
    """``commands``, the jumps to a menu made without leaving the title, which keeps the suspended
    movie (the same number of commands: their GOTOs stay right).
    """
    return [hdmv.jump_object(menus[c] - 1) if c in menus else c for c in commands]


def _suspending(
    hdmv: Any, commands: list[bytes], menus: Mapping[bytes, int], top: int | None
) -> list[bytes]:
    """``commands`` of a button over a movie, its jump to a menu made so that it suspends the movie.
    The Top Menu object (title 0) keeps the tracks itself.
    """
    found: list[bytes] = []
    for command in commands:
        number = menus.get(command)
        if number is None:
            found.append(command)
        elif number == top:
            found.append(_call_title(0))
        else:
            found += [*_leaving(hdmv), _call_object(number - 1)]
    return found


def _leaving(hdmv: Any) -> list[bytes]:
    """The commands that keep the tracks of the movie that is suspended, and say that it is."""
    return [
        _move_psr(SAVED_SOUND_REGISTER, _SOUND_PSR),
        _move_psr(SAVED_SUBTITLE_REGISTER, _SUBTITLE_PSR),
        hdmv.move(STATE_REGISTER, _SUSPENDED),
    ]


def _resume_object(hdmv: Any, last_menu_register: int) -> list[bytes]:
    """The object that gives the suspended movie its tracks back, then resumes it. The subtitles
    are shown or not as PSR2 said; if nothing is suspended (which the button checks), the menu
    shown last comes back.
    """

    def restored(shown: bool) -> list[bytes]:
        return [
            _and(SAVED_SUBTITLE_REGISTER, _STREAM_NUMBER),
            _set_streams_from(SAVED_SOUND_REGISTER, SAVED_SUBTITLE_REGISTER, shown=shown),
        ]

    return [
        hdmv.if_at_least(SAVED_SUBTITLE_REGISTER, _SHOWN),  # 0
        hdmv.goto(5),  # 1
        *restored(shown=False),  # 2, 3
        hdmv.goto(7),  # 4
        *restored(shown=True),  # 5, 6
        hdmv.move(STATE_REGISTER, _PLAYING),  # 7
        hdmv.resume(),
        hdmv.move(STATE_REGISTER, 0),
        hdmv.jump_title_reg(last_menu_register),
    ]


def _around_plays(hdmv: Any, commands: list[bytes]) -> list[bytes]:
    """``commands`` of an object that plays a movie: before each play, the register says that a
    movie plays; after it, that none does. The GOTOs follow the commands that moved.
    """
    starts: list[int] = []  # where each command of ``commands`` starts in what is written
    woven: list[bytes] = []
    for position, command in enumerate(commands):
        starts.append(len(woven))
        if not _plays(command):
            woven.append(command)
            continue
        if position and _compares(commands[position - 1]):
            raise ValueError("a PlayList played under a comparison cannot be completed")
        woven += [hdmv.move(STATE_REGISTER, _PLAYING), command, hdmv.move(STATE_REGISTER, 0)]
    starts.append(len(woven))
    return [
        command if (target := _goto_target(command)) is None else hdmv.goto(starts[target])
        for command in woven
    ]


def _plays(command: bytes) -> bool:
    """A PLAY_PL, PLAY_PL_PI or PLAY_PL_PM: the branch group, its play sub-group, options 0 to 2."""
    return command[0] & 0x1F == 0x02 and command[1] & 0x0F <= 2


def _compares(command: bytes) -> bool:
    """A comparison, which lets the command after it run or not."""
    return command[0] & 0x18 == 0x08


def _goto_target(command: bytes) -> int | None:
    """Where an immediate GOTO goes."""
    return int.from_bytes(command[4:8], "big") if command[:4] == b"\x20\x81\x00\x00" else None


def _with_flags(data: bytes, written: _Objects) -> bytes:
    """MovieObject.bdmv, only the objects that play a movie asking to be resumed."""
    flagged = bytearray(data)
    at = _FIRST_OBJECT
    for index, commands in enumerate(written):
        if flagged[at + 2 : at + 4] != len(commands).to_bytes(2, "big"):
            raise ValueError("MovieObject.bdmv is not laid out as expected")
        flags = _SUSPENDABLE if index in written.movies else 0
        flagged[at : at + 2] = flags.to_bytes(2, "big")
        at += 4 + 12 * len(commands)
    return bytes(flagged)


# --------------------------------------------------------------------------- #
# The commands that bdmvkit.hdmv does not have (12 bytes: operation, operands)
# --------------------------------------------------------------------------- #
def _command(operation: bytes, destination: int, source: int = 0) -> bytes:
    return operation + struct.pack(">II", destination, source)


def _call_title(title: int) -> bytes:
    return _command(b"\x21\x83\x00\x00", title)


def _call_object(number: int) -> bytes:
    return _command(b"\x21\x82\x00\x00", number)


def _move_psr(register: int, psr: int) -> bytes:
    """Move PSR ``psr`` into general register ``register``."""
    return _command(b"\x50\x00\x00\x01", register, _PSR | psr)


def _and(register: int, value: int) -> bytes:
    """Bitwise AND of general register ``register`` with ``value``."""
    return _command(b"\x50\x40\x00\x09", register, value)


def _set_streams_from(sound: int, subtitle: int, *, shown: bool) -> bytes:
    """Set Stream: the sound and subtitle tracks whose numbers the general registers ``sound`` and
    ``subtitle`` hold, the subtitles shown or not. The first operand names the registers, and says
    that both numbers are given (bits 31 and 15) and whether the subtitles are shown (bit 14).
    """
    named = 0x80000000 | sound << 16 | 0x8000 | (0x4000 if shown else 0) | subtitle
    return _command(b"\x51\x40\x00\x01", named)
