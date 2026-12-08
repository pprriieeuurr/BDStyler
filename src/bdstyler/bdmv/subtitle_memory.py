"""The subtitle choice of the menus, kept by the disc: a complement to the navigation of
``bdmvkit``.

``bdmvkit`` starts every title with that title's own "at start" subtitles, or none: a track chosen
in a menu is lost as soon as a title starts, unless the very button that starts it chose it, and
then for that title only. BDStyler completes the commands that ``bdmvkit`` writes:

* a button that chooses subtitles also writes the choice into a general register of the player
  (:data:`SUBTITLE_REGISTER`);
* every title, as it starts (from a button, an end action or a chapter), shows what the register
  holds in place of its own "at start" subtitles: nothing for "subtitles off", the track of that
  number if the title has it, else its own setting as before.

The registers are zero when a disc is loaded: until a button chooses, a title starts with its own
subtitles. Only the subtitles are kept, not the audio track.

A track number is not enough for every player: a set-top player (an LG BD350, see
docs/QUALIFICATION.md §5) turned the subtitles on or off as asked, but kept showing the first
track that the PlayList lists, whatever number the commands asked for. So for a track other than
the first one, chosen in a menu or shown "at start", the movie plays a copy of its PlayList that
lists that track first, and the commands ask for track 1: the number and the place then agree. The
copy is the same PlayList but for that order (same clip, chapters and sound), and the player's
subtitle key still goes through all the tracks, the chosen one first.

``bdmvkit`` has no option for this, and its pinned version is left as it is: while a disc is
written, two methods of ``bdmvkit.nav.Navigation`` are completed, then the copies are added to the
disc (:func:`remembered_subtitles`).
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

__all__ = ["SUBTITLES_OFF", "SUBTITLE_REGISTER", "remembered_subtitles"]

#: General register that holds the choice: 0 while none is made, a track number, or
#: :data:`SUBTITLES_OFF`. ``bdmvkit`` keeps its own state in the first ones (``bdmvkit.nav.*_REG``).
SUBTITLE_REGISTER = 100
#: Value of the register for "subtitles off": above any track number, and without a byte 0xFF.
#: The buttons carry it in the IG stream of their menu, which ffmpeg does not know: with 0xFFFF it
#: took the stream for MPEG audio, and listed a sound track that the disc does not have.
SUBTITLES_OFF = 0x1000
#: Register and value of a MOVE that changes nothing a disc reads: the jumps of a title object
#: need a command to reach when the title ends without one.
_NOTHING = (SUBTITLE_REGISTER + 1, 0)

#: Two discs written at once must not restore each other's methods.
_LOCK = threading.Lock()


@contextmanager
def remembered_subtitles(disc_dir: Path) -> Iterator[None]:
    """Within this context, the navigation that ``bdmvkit`` writes keeps the subtitle choice (see
    the module). On leaving it without an error, the copies of PlayLists that this navigation plays
    are added to ``disc_dir``, the folder that ``bdmvkit`` has written its disc into.

    ``bdmvkit`` makes the commands of the menu buttons (``Disc.write``) and the movie objects
    (``nav.write_program``) from two instances of one class: completing the class covers both.
    """
    hdmv: Any = importlib.import_module("bdmvkit.hdmv")
    program: Any = importlib.import_module("bdmvkit.program")
    kit_nav: Any = importlib.import_module("bdmvkit.nav")
    navigation: Any = kit_nav.Navigation
    #: Number of each copy: the PlayList it copies, and the order of its subtitle tracks.
    copies: dict[int, tuple[int, tuple[int, ...]]] = {}

    def chosen_by(action: str | None, subtitle: int | None) -> int | None:
        """Subtitle track that a button chooses (0: off), ``None`` when it chooses none."""
        kind, _, number = program.parse_action(action or "stop")
        chosen: int | None = number if kind == "subtitle" else subtitle
        return chosen

    with _LOCK:
        link, objects = navigation.link, navigation.objects

        def linking(
            self: Any,
            action: str | None,
            override: str | None = None,
            audio: int | None = None,
            subtitle: int | None = None,
        ) -> list[bytes]:
            commands: list[bytes] = link(self, action, override, audio, subtitle)
            chosen = chosen_by(action, subtitle)
            if chosen is not None:
                # right after the SET_STREAM: before any jump, which would leave the commands
                commands.insert(1, hdmv.move(SUBTITLE_REGISTER, chosen or SUBTITLES_OFF))
            return commands

        def with_memory(self: Any, menus: Any = None) -> list[list[bytes]]:
            written: list[list[bytes]] = objects(self, menus)
            buttons = (chosen_by(b.action, b.subtitle) for b in self.program.buttons())
            choices = sorted({choice for choice in buttons if choice is not None})
            # the copies take the numbers that follow the PlayLists of bdmvkit
            free = len(self.titles) + sum(map(len, self.item_playlists.values())) + 1
            numbers: dict[tuple[int, tuple[int, ...]], int] = {}

            def copy_of(playlist: int, order: tuple[int, ...]) -> int:
                """The PlayList that lists the subtitle tracks of ``playlist`` in ``order``."""
                if list(order) == sorted(order):
                    return playlist
                number = numbers.setdefault((playlist, order), free + len(numbers))
                copies[number] = (playlist, order)
                return number

            for index, title, playlist, play in _starts(hdmv, self):
                if title.subtitles:
                    commands = written[index]
                    at = commands.index(play(playlist))  # after the title's own settings
                    written[index] = _completed(
                        hdmv,
                        title,
                        commands[:at],
                        commands[at + 1 :],
                        choices,
                        playlist,
                        play,
                        copy_of,
                        links_reset=(
                            [hdmv.move(kit_nav.STREAMS_REG, 0)] if self.stream_links else []
                        ),
                        links_chose=(
                            hdmv.if_equal(kit_nav.STREAMS_REG, 1) if self.stream_links else None
                        ),
                    )
            return written

        navigation.link, navigation.objects = linking, with_memory
        try:
            yield
        finally:
            navigation.link, navigation.objects = link, objects
    for number, (source, order) in sorted(copies.items()):
        _write_copy(disc_dir, number, source, order)


def _starts(hdmv: Any, nav: Any) -> Iterator[tuple[int, Any, int, Callable[[int], bytes]]]:
    """The movie objects that start a title: their index, the title, its PlayList and the command
    that plays a PlayList there (from the start, or from the chapter of the object).
    """
    for number, (kind, ident, _) in enumerate(nav.titles, 1):
        if kind == "title":
            yield number - 1, nav.program.title(ident), number, hdmv.play_pl
    for (ident, chapter), index in nav.chapter_objects.items():

        def play(playlist: int, mark: int = chapter - 1) -> bytes:
            command: bytes = hdmv.play_pl_mark(playlist, mark)
            return command

        yield index, nav.program.title(ident), nav.numbers[f"title:{ident}"], play


def _listed(track: int, count: int) -> tuple[int, ...]:
    """Order in which a PlayList lists the ``count`` subtitle tracks to show track ``track``: that
    one first, then the others.
    """
    return (track, *(other for other in range(1, count + 1) if other != track))


def _completed(
    hdmv: Any,
    title: Any,
    start: list[bytes],
    ends: list[bytes],
    choices: Sequence[int],
    playlist: int,
    play: Callable[[int], bytes],
    copy_of: Callable[[int, tuple[int, ...]], int],
    *,
    links_reset: list[bytes],
    links_chose: bytes | None,
) -> list[bytes]:
    """The object of a title with subtitles. ``start`` and ``ends`` are what ``bdmvkit`` writes
    before and after playing its PlayList (``playlist``, with ``play``); ``choices`` the tracks
    that the buttons of the disc choose (0: off). ``links_reset`` and ``links_chose``: how
    ``bdmvkit`` notes that a link chose the streams (``None``: no link of the disc does).
    """
    count = len(title.subtitles)
    own = next((k for k, sub in enumerate(title.subtitles, 1) if sub.default), 0)
    tracks = [k for k in choices if 1 <= k <= count]
    if max((own, *tracks)) <= 1:
        # the first track only: its number is enough, set after the title's own setting
        kept: list[bytes] = []
        for number in ([0] if 0 in choices else []) + tracks:
            kept += [
                hdmv.if_equal(SUBTITLE_REGISTER, number or SUBTITLES_OFF),
                hdmv.set_subtitles(number),
            ]
        return start + kept + [play(playlist)] + ends

    def showing(track: int) -> list[bytes]:
        """Shows subtitle track ``track`` (0: none), then plays: track 1 of the PlayList that
        lists it first.
        """
        shown = copy_of(playlist, _listed(track, count)) if track else playlist
        return [hdmv.set_subtitles(1 if track else 0), *links_reset, play(shown)]

    branches = [(hdmv.if_equal(SUBTITLE_REGISTER, k), showing(k)) for k in tracks]
    if 0 in choices:
        branches.append((hdmv.if_equal(SUBTITLE_REGISTER, SUBTITLES_OFF), showing(0)))
    if links_chose is not None:  # nothing kept, but the link that started the title chose
        branches.append((links_chose, [*links_reset, play(playlist)]))
    # without any of these, the title's own subtitles; the object ends where bdmvkit ends it
    return _one_of(hdmv, branches, showing(own), ends or [hdmv.move(*_NOTHING)])


def _one_of(
    hdmv: Any,
    branches: Sequence[tuple[bytes, list[bytes]]],
    otherwise: list[bytes],
    after: list[bytes],
) -> list[bytes]:
    """Commands (from the start of an object) that run one block of them, then ``after``: the block
    of the first branch whose condition holds, else ``otherwise``.
    """
    blocks = [otherwise, *(block for _, block in branches)]
    at: list[int] = []  # where each block starts
    position = 2 * len(branches)  # a condition and its jump for each
    for block in blocks:
        at.append(position)
        position += len(block) + 1  # and a jump over the blocks after it
    end = position - 1  # the last block goes on without one
    commands: list[bytes] = []
    for (condition, _), start in zip(branches, at[1:], strict=True):
        commands += [condition, hdmv.goto(start)]
    for block in blocks[:-1]:
        commands += [*block, hdmv.goto(end)]
    commands += blocks[-1]
    return commands + after


def _write_copy(disc_dir: Path, number: int, source: int, order: Sequence[int]) -> None:
    """Writes PlayList ``number``, a copy of PlayList ``source`` that lists its subtitle tracks in
    ``order`` (their numbers in ``source``), in ``BDMV`` and in its ``BACKUP``.
    """
    for folder in (disc_dir / "BDMV" / "PLAYLIST", disc_dir / "BDMV" / "BACKUP" / "PLAYLIST"):
        data = (folder / f"{source:05d}.mpls").read_bytes()
        (folder / f"{number:05d}.mpls").write_bytes(_relisted(data, order))


def _relisted(data: bytes, order: Sequence[int]) -> bytes:
    """The PlayList file ``data`` with the subtitle tracks of its items listed in ``order``: the
    same records, in another order (the stream tables keep their size, and so does the file).

    ``data`` is a file that ``bdmvkit`` has written: its items have one angle each.
    """
    playlist = bytearray(data)
    start = int.from_bytes(playlist[8:12], "big")  # the PlayList() of the file
    items = int.from_bytes(playlist[start + 6 : start + 8], "big")
    position = start + 10  # length, reserved, numbers of items and of sub paths
    for _ in range(items):
        item = position + 2
        position = item + int.from_bytes(playlist[position:item], "big")
        table = item + 32  # its stream table: length, reserved, 8 counts, reserved
        videos, audios, subtitles = playlist[table + 4 : table + 7]
        if sorted(order) != list(range(1, subtitles + 1)):
            raise ValueError(f"cannot list {subtitles} subtitle tracks in the order {order}")
        entry = table + 16
        for _ in range(videos + audios):
            entry = _after(playlist, entry)
        first, records = entry, []
        for _ in range(subtitles):
            following = _after(playlist, entry)
            records.append(bytes(playlist[entry:following]))
            entry = following
        playlist[first:entry] = b"".join(records[number - 1] for number in order)
    return bytes(playlist)


def _after(table: bytearray, entry: int) -> int:
    """Where the record after the one at ``entry`` starts: a stream entry, then its attributes,
    each after its length.
    """
    attributes = entry + 1 + table[entry]
    return attributes + 1 + table[attributes]
