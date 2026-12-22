"""A player made of the libbluray of the machine, without a picture nor a sound: what the tests
press keys on (``test_popup_libbluray.py``).

The library runs in a process of its own: a mistake in its interface, which is written by hand
below, or a crash of its code ends that process, and the test says what came out of it. This file
is both sides. Run as a program, it plays a disc folder::

    python libbluray_player.py <library> <disc folder> <folder for its files>

and answers each line that it reads (what to do) with a line (what the library did), in JSON.
Imported, it gives :func:`playing`, which starts that program and talks to it.

Only the standard library here. The interface is the public one of libbluray 1.x: ``bluray.h`` (the
functions, the events), ``keys.h`` (the keys), ``overlay.h`` (what the library draws). Its numbers
and its structures were compared with what the code of version 1.3.4 does, that of Ubuntu 24.04.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import json
import os
import subprocess
import sys
import threading
import time
import traceback
import zlib
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = ["Answer", "LibblurayPlayer", "find_libbluray", "playing"]

#: The events (``bd_event_e``), in the order of their numbers.
EVENTS = (
    # 0 to 10: what goes wrong, then where the player is
    "NONE", "ERROR", "READ_ERROR", "ENCRYPTED", "ANGLE", "TITLE", "PLAYLIST", "PLAYITEM",
    "CHAPTER", "PLAYMARK", "END_OF_TITLE",
    # 11 to 21: the tracks, by their places in the PlayList, and whether they are shown
    "AUDIO_STREAM", "IG_STREAM", "PG_TEXTST_STREAM", "PIP_PG_TEXTST_STREAM",
    "SECONDARY_AUDIO_STREAM", "SECONDARY_VIDEO_STREAM", "PG_TEXTST", "PIP_PG_TEXTST",
    "SECONDARY_AUDIO", "SECONDARY_VIDEO", "SECONDARY_VIDEO_SIZE",
    # 22 to 28: what the player has to do
    "PLAYLIST_STOP", "DISCONTINUITY", "SEEK", "STILL", "STILL_TIME", "SOUND_EFFECT", "IDLE",
    # 29 to 33: there is a pop-up menu to show, a menu shows…
    "POPUP", "MENU", "STEREOSCOPIC_STATUS", "KEY_INTEREST_TABLE", "UO_MASK_CHANGED",
)  # fmt: skip
#: Those that say that the disc cannot be played.
FAULTS = ("ERROR", "READ_ERROR", "ENCRYPTED")
#: The keys of the remote (``bd_vk_key_e``).
KEYS = {"root_menu": 10, "popup": 11, "up": 12, "down": 13, "left": 14, "right": 15, "enter": 16}

_UNIT = 6144  # what is read at a time: 32 packets
_QUEUE = 1000  # far more events than the library keeps waiting
_SECONDS = 120  # the longest that a player may live
#: What the library writes in its trace: the player, the files, the errors, the commands that it
#: runs, the graphics (``log_control.h``).
_TRACED = "0x19940"


# --------------------------------------------------------------------------- #
# The interface of the library
# --------------------------------------------------------------------------- #
class Event(ctypes.Structure):
    """``BD_EVENT``."""

    _fields_ = (("event", ctypes.c_uint32), ("param", ctypes.c_uint32))


class Run(ctypes.Structure):
    """``BD_PG_RLE_ELEM``: a run of pixels of the same color."""

    _fields_ = (("len", ctypes.c_uint16), ("color", ctypes.c_uint16))


class Overlay(ctypes.Structure):
    """``BD_OVERLAY``: something to do on the plane of the subtitles or on that of the menus."""

    _fields_ = (
        ("pts", ctypes.c_int64),
        ("plane", ctypes.c_uint8),
        ("cmd", ctypes.c_uint8),
        ("palette_update_flag", ctypes.c_uint8),
        ("x", ctypes.c_uint16),
        ("y", ctypes.c_uint16),
        ("w", ctypes.c_uint16),
        ("h", ctypes.c_uint16),
        ("palette", ctypes.c_void_p),  # 256 entries: Y, Cr, Cb, opacity
        ("img", ctypes.POINTER(Run)),
    )


OverlayProc = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.POINTER(Overlay))
_EVENT, _PLAYER = ctypes.POINTER(Event), ctypes.c_void_p
#: The functions: what they return, what they take. Without this, ctypes would cut the addresses.
FUNCTIONS: dict[str, tuple[Any, list[Any]]] = {
    "bd_get_version": (None, [ctypes.POINTER(ctypes.c_int)] * 3),
    "bd_open": (_PLAYER, [ctypes.c_char_p, ctypes.c_char_p]),
    "bd_close": (None, [_PLAYER]),
    "bd_get_event": (ctypes.c_int, [_PLAYER, _EVENT]),
    "bd_register_overlay_proc": (None, [_PLAYER, ctypes.c_void_p, OverlayProc]),
    "bd_play": (ctypes.c_int, [_PLAYER]),
    "bd_read_ext": (
        ctypes.c_int,
        [_PLAYER, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int, _EVENT],
    ),
    "bd_user_input": (ctypes.c_int, [_PLAYER, ctypes.c_int64, ctypes.c_uint32]),
    "bd_tell_time": (ctypes.c_uint64, [_PLAYER]),
}


def find_libbluray() -> str | None:
    """The libbluray of the machine, as :class:`ctypes.CDLL` takes it; ``None`` if it has none."""
    for name in (ctypes.util.find_library("bluray"), "libbluray.so.2", "libbluray.so.3"):
        if name is None or sys.platform == "win32":  # a player's own copy there, never on the path
            continue
        try:
            ctypes.CDLL(name)
        except OSError:
            continue
        return name
    return None


def load(name: str) -> Any:
    """The library ``name``, its functions ready to be called."""
    library = ctypes.CDLL(name)
    for function, (result, arguments) in FUNCTIONS.items():
        entry = getattr(library, function)
        entry.restype, entry.argtypes = result, arguments
    return library


class Plane:
    """The plane of the menus, as the library draws it: four bytes a pixel (Y, Cr, Cb, opacity),
    all of them zero where nothing is seen.
    """

    #: The commands (``bd_overlay_cmd_e``), in the order of their numbers.
    INIT, CLOSE, CLEAR, DRAW, WIPE, HIDE, FLUSH = range(7)
    MENUS = 1  # ``BD_OVERLAY_IG``; the other plane is that of the subtitles

    def __init__(self) -> None:
        self.size = (0, 0)
        self.pixels = bytearray()
        self.drawn: list[tuple[int, int, int, int]] = []
        self.problem: str | None = None
        self._saved: str | None = None
        self._changed = False

    def take(self, _handle: int | None, overlay: Any) -> None:
        """What the library calls. An exception cannot go through it: it is kept for the answer."""
        try:
            self._take(overlay.contents if overlay else None)
        except Exception:
            self.problem = traceback.format_exc()

    def _take(self, overlay: Overlay | None) -> None:
        if overlay is not None and overlay.plane != self.MENUS:
            return
        self._changed = True
        if overlay is None or overlay.cmd in (self.CLOSE, self.CLEAR, self.HIDE):
            self.pixels = bytearray(len(self.pixels))  # no overlay at all: both planes go
        elif overlay.cmd == self.INIT:
            self.size = (overlay.w, overlay.h)
            self.pixels = bytearray(4 * overlay.w * overlay.h)
        elif overlay.cmd == self.WIPE:
            self._put(overlay, [bytes(4 * overlay.w)] * overlay.h)
        elif overlay.cmd == self.DRAW:
            self.drawn.append((overlay.x, overlay.y, overlay.w, overlay.h))
            self._put(overlay, _lines(overlay))
        elif overlay.cmd != self.FLUSH:
            raise ValueError(f"command {overlay.cmd} of an overlay is not known")

    def _put(self, overlay: Overlay, lines: list[bytes]) -> None:
        width, height = self.size
        if overlay.x + overlay.w > width or overlay.y + overlay.h > height:
            place = (overlay.x, overlay.y, overlay.w, overlay.h)
            raise ValueError(f"{place} is not on a plane of {width}x{height}")
        for row, line in enumerate(lines, start=overlay.y):
            at = 4 * (row * width + overlay.x)
            self.pixels[at : at + len(line)] = line

    def save(self, path: Path) -> str | None:
        """Writes the plane to ``path``, compressed, and returns the name of the file that has it:
        an older one if nothing was drawn since; ``None`` if there is nothing to see on it.
        """
        if self._changed:
            self._changed, self._saved = False, None
            if self.pixels.count(0) < len(self.pixels):
                path.write_bytes(zlib.compress(self.pixels, 1))
                self._saved = path.name
        return self._saved


def _lines(overlay: Overlay) -> list[bytes]:
    """The lines of a picture that the library draws, their runs undone."""
    entries = ctypes.string_at(overlay.palette, 1024)
    colors = [entries[at : at + 4] for at in range(0, 1024, 4)]
    colors = [color if color[3] else bytes(4) for color in colors]
    lines, at = [], 0
    for _ in range(overlay.h):
        line = bytearray()
        while len(line) < 4 * overlay.w:
            if at > (overlay.w + 1) * overlay.h:
                raise ValueError("the runs of a picture never fill it")
            run = overlay.img[at]
            line += colors[run.color] * run.len  # of no length: the end of the line before
            at += 1
        if len(line) != 4 * overlay.w:
            raise ValueError(f"a line of {len(line) // 4} pixels in a picture of {overlay.w}")
        lines.append(bytes(line))
    return lines


# --------------------------------------------------------------------------- #
# The program
# --------------------------------------------------------------------------- #
def _say(answer: dict[str, Any]) -> None:
    print(json.dumps(answer), flush=True)


def _step(library: Any, player: int, plane: Plane, asked: dict[str, Any]) -> dict[str, Any]:
    """Presses a key, if one is asked, then reads the disc a number of times: the events that came,
    how much of the movie was read, what was drawn. It stops at the event that is waited for
    (``until``: its number and what it says), and in front of a still picture.
    """
    event, buffer = Event(), (ctypes.c_ubyte * _UNIT)()
    events: list[tuple[int, int]] = []

    def note() -> None:
        """The event that a call gave, then those that wait in the queue."""
        if event.event:
            events.append((event.event, event.param))
        for _ in range(_QUEUE):
            if not library.bd_get_event(player, ctypes.byref(event)):
                return
            events.append((event.event, event.param))
        raise RuntimeError(f"the queue of the events never ends: {events[-5:]}")

    plane.drawn = []
    result, size = None, 0
    if asked["key"] is not None:
        # -1: no clock is given with the key, the library keeps its own
        result = library.bd_user_input(player, -1, KEYS[asked["key"]])
        note()
    for _ in range(asked["reads"]):
        if asked["until"] is not None and tuple(asked["until"]) in events:
            break
        if events.count((EVENTS.index("STILL_TIME"), 0)) > 1:
            break  # a still picture that no time ends: reading goes no further
        event.event = 0
        count = library.bd_read_ext(player, buffer, _UNIT, ctypes.byref(event))
        if count < 0:
            raise RuntimeError(f"bd_read_ext() returned {count} after the events {events}")
        size += count
        note()
    if plane.problem:
        raise RuntimeError(plane.problem)
    ticks = library.bd_tell_time(player)
    return {"result": result, "events": events, "size": size, "time": ticks, "drawn": plane.drawn}


def main(name: str, disc: str, folder: str) -> int:
    """Plays ``disc`` as long as lines come in, each one answered. Whatever goes wrong is said in
    an answer too.
    """
    try:
        library = load(name)
        numbers = [ctypes.c_int() for _ in range(3)]
        library.bd_get_version(*(ctypes.byref(number) for number in numbers))
        player = library.bd_open(os.fsencode(disc), None)
        if not player:
            raise RuntimeError("bd_open() does not open the disc")
        plane = Plane()
        # kept until the disc is closed: bd_close() may call it too
        callback = OverlayProc(plane.take)
        library.bd_get_event(player, None)  # makes the queue: no event from here on is lost
        library.bd_register_overlay_proc(player, None, callback)  # makes the menus work
        started = library.bd_play(player)
        if started <= 0:
            raise RuntimeError(f"bd_play() returned {started}")
        _say({"version": ".".join(str(number.value) for number in numbers)})
        for position, line in enumerate(sys.stdin):
            answer = _step(library, player, plane, json.loads(line))
            answer["screen"] = plane.save(Path(folder) / f"{position:04d}.z")
            _say(answer | {"plane": plane.size})
        library.bd_close(player)
    except Exception:
        _say({"error": traceback.format_exc()})
        return 1
    return 0


# --------------------------------------------------------------------------- #
# The other side: what the tests hold
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Answer:
    """What the library did of what was asked."""

    #: Whether it took the key; ``None`` if there was none.
    taken: bool | None
    events: tuple[tuple[str, int], ...]
    size: int  # bytes of the movie (or of the clip of the menu) read
    time: float  # seconds from the start of the PlayList to the key picture that was read last
    drawn: tuple[tuple[int, int, int, int], ...]  # places: left, top, width, height

    def values(self, name: str) -> list[int]:
        """What each event ``name`` said, in the order they came."""
        return [value for event, value in self.events if event == name]


class LibblurayPlayer:
    """The remote of a player: see :func:`playing`."""

    def __init__(self, process: subprocess.Popen[str], folder: Path) -> None:
        self._process, self._folder, self._started = process, folder, time.monotonic()
        self.state: dict[str, int] = {}  #: the last value of each event that came
        self.size = (0, 0)  #: that of the plane of the menus
        self.screen: bytes | None = None  #: its pixels, four bytes each; ``None``: nothing shows
        self.version: str = self._answer()["version"]
        print(f"libbluray {self.version}")

    def press(self, key: str, *, reads: int = 6, until: tuple[str, int] | None = None) -> Answer:
        """Presses ``key``, then does as :meth:`read`."""
        return self._ask(key, reads, until)

    def read(self, reads: int, *, until: tuple[str, int] | None = None) -> Answer:
        """Reads the disc ``reads`` times; or, at most as many times, until an event comes: its name
        and what it says.
        """
        return self._ask(None, reads, until)

    def _ask(self, key: str | None, reads: int, until: tuple[str, int] | None) -> Answer:
        stop = None if until is None else (EVENTS.index(until[0]), until[1])
        assert self._process.stdin is not None
        with suppress(OSError):  # it has ended: reading its answer says how
            print(
                json.dumps({"key": key, "reads": reads, "until": stop}),
                file=self._process.stdin,
                flush=True,
            )
        said = self._answer()
        events = tuple((_event(number), value) for number, value in said["events"])
        answer = Answer(
            taken=None if said["result"] is None else said["result"] >= 0,
            events=events,
            size=said["size"],
            time=said["time"] / 90_000,
            drawn=tuple(tuple(place) for place in said["drawn"]),
        )
        self.state.update(events)
        self.size, screen = tuple(said["plane"]), said["screen"]
        self.screen = zlib.decompress((self._folder / screen).read_bytes()) if screen else None
        shown = f"{len(answer.drawn)} drawn, " + ("a menu shows" if screen else "nothing shows")
        read = f"{answer.size} bytes, at {answer.time:.3f} s"
        print(f"{key or 'read'}: result {said['result']}, {read}, {shown}, {events}")
        faults = [event for event in events if event[0] in FAULTS]
        assert not faults, f"libbluray cannot play the disc: {faults}"
        assert until is None or until in events, f"{until} did not come in {reads} reads"
        return answer

    def _answer(self) -> dict[str, Any]:
        assert self._process.stdout is not None
        line = self._process.stdout.readline()
        if not line:
            code = self._process.wait(timeout=30)
            lived = time.monotonic() - self._started
            why = f"stopped, it lived {_SECONDS} s" if lived >= _SECONDS else f"exit code {code}"
            raise AssertionError(f"the player with libbluray ended: {why}")
        answer: dict[str, Any] = json.loads(line)
        assert "error" not in answer, answer["error"]
        return answer


def _event(number: int) -> str:
    return EVENTS[number] if number < len(EVENTS) else f"EVENT_{number}"


@contextmanager
def playing(library: str, disc: Path, folder: Path) -> Iterator[LibblurayPlayer]:
    """A player that has just been given ``disc`` (the folder that holds BDMV), on its first call
    of ``bd_play``; its files go to ``folder``. At the end it prints what the program said of an
    error, then the end of the trace of the library: pytest shows them if the test fails.
    """
    folder.mkdir(parents=True, exist_ok=True)
    trace, said = folder / "bluray.log", folder / "stderr.txt"
    environment = os.environ | {"BD_DEBUG_FILE": str(trace), "BD_DEBUG_MASK": _TRACED}
    # isolated (-I): this file only needs the standard library
    command = [sys.executable, "-I", "-X", "faulthandler", __file__, library, str(disc)]
    with said.open("w", encoding="utf-8") as errors:
        process = subprocess.Popen(
            [*command, str(folder)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=errors,
            env=environment,
            text=True,
            encoding="utf-8",
        )
        # a library that never answers must not stop the tests
        watchdog = threading.Timer(_SECONDS, process.kill)
        watchdog.daemon = True
        watchdog.start()
        try:
            yield LibblurayPlayer(process, folder)
            assert process.stdin is not None
            process.stdin.close()  # nothing more to do: it closes the disc
            code = process.wait(timeout=30)
            assert code == 0, f"the player with libbluray ended badly: exit code {code}"
        finally:
            watchdog.cancel()
            process.kill()
            process.wait()
            for pipe in (process.stdin, process.stdout):
                assert pipe is not None
                with suppress(OSError):  # what it did not have the time to read
                    pipe.close()
            _print_end(said)
            _print_end(trace)


def _print_end(path: Path) -> None:
    """The last lines of ``path``, without those that a menu repeats for each button it draws."""
    if not path.is_file():
        print(f"{path.name}: no such file")
        return
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    repeated = ("render button", "clearing background", "already rendered")
    told = [line for line in lines if not any(words in line for words in repeated)]
    print(f"--- {path.name}, last lines")
    print("\n".join(told[-100:]))


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
