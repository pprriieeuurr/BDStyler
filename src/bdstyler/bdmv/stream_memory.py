"""The sound and subtitle tracks chosen in the menus, kept by the disc: a complement to the
navigation of ``bdmvkit``.

``bdmvkit`` starts every title with that title's own "at start" subtitles, or none: a track chosen
in a menu is lost as soon as a title starts, unless the very button that starts it chose it, and
then for that title only. BDStyler completes the commands that ``bdmvkit`` writes:

* a button that chooses subtitles also writes the choice into a general register of the player
  (:data:`SUBTITLE_REGISTER`);
* every title, as it starts (from a button, an end action or a chapter), shows what the register
  holds in place of its own "at start" subtitles: nothing for "subtitles off", the track of that
  number if the title has it, else its own setting as before;
* the sound track chosen is kept the same way (:data:`AUDIO_REGISTER`) on a disc where a button
  chooses one after the first that a title has, or where a button resumes the video left for the
  menus (:mod:`bdstyler.bdmv.resume`, which gives it the track it had back): every title with that
  track plays it.

The registers are zero when a disc is loaded: until a button chooses, a title starts with its own
subtitles and the sound track of the player.

A button may choose a language instead of a track number (:mod:`bdstyler.bdmv.language_choices`):
the registers then hold the value of the language, and each title plays its own first sound track
of it, else its first one; it shows its own first subtitles of it, else its own "at start" ones.
A choice by number made later replaces it, and the other way round.

A track number is not enough for every player: a set-top player (an LG BD350, see
docs/QUALIFICATION.md §5) turned the subtitles on or off as asked, but kept showing the first
track that the PlayList lists, whatever number the commands asked for; it played the first sound
track listed in the same way. So for a track after the first one, chosen in a menu or shown "at
start", the movie plays a copy of its PlayList that lists that track first, and the commands ask
for track 1: the number and the place then agree. A copy is the same PlayList but for the order of
its sound and subtitle tracks (same clip and chapters), and the sound and subtitle keys of the
player still go through all the tracks, the chosen ones first.

In libbluray, a command that only asks for a sound track also hides the subtitles: a title asks
for its sound track before it sets its subtitles.

``bdmvkit`` has no option for this, and its pinned version is left as it is: while a disc is
written, two methods of ``bdmvkit.nav.Navigation`` are completed, then the copies are added to the
disc (:func:`remembered_streams`).
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from bdstyler.bdmv.language_choices import LANGUAGE_BASE, DiscLanguages
from bdstyler.bdmv.resume import disc_resumes

__all__ = [
    "AUDIO_REGISTER",
    "SUBTITLES_OFF",
    "SUBTITLE_REGISTER",
    "Relisted",
    "remembered_streams",
]

#: General register that holds the subtitle choice: 0 while none is made, a track number,
#: :data:`SUBTITLES_OFF` or the value of a language. ``bdmvkit`` keeps its own state in the first
#: ones (``bdmvkit.nav.*_REG``).
SUBTITLE_REGISTER = 100
#: General register that holds the sound track chosen: 0 while none is made, else its number or the
#: value of a language.
AUDIO_REGISTER = 102
#: Value of the subtitle register for "subtitles off": above any track number, and without a byte
#: 0xFF. The buttons carry it in the IG stream of their menu, which ffmpeg does not know: with
#: 0xFFFF it took the stream for MPEG audio, and listed a sound track that the disc does not have.
SUBTITLES_OFF = 0x1000
#: Register and value of a MOVE that changes nothing a disc reads: the jumps of a title object
#: need a command to reach when the title ends without one.
_NOTHING = (101, 0)

#: Two discs written at once must not restore each other's methods.
_LOCK = threading.Lock()

#: Order in which a PlayList lists its tracks of one kind: their numbers in the PlayList it
#: copies; empty when it lists them as that one does.
_Order = tuple[int, ...]

#: The copies of PlayLists of a disc: the number of each, then the number of the PlayList that it
#: copies and the orders in which it lists its sound and subtitle tracks.
Relisted = Mapping[int, tuple[int, _Order, _Order]]


@dataclass(frozen=True, slots=True)
class _Forward:
    """A GOTO past the ``skip`` commands that follow it, made absolute by :func:`_assembled`:
    blocks of commands can then be put one inside another.
    """

    skip: int


_Code = list[bytes | _Forward]


@contextmanager
def remembered_streams(
    disc_dir: Path, languages: DiscLanguages | None = None
) -> Iterator[Relisted]:
    """Within this context, the navigation that ``bdmvkit`` writes keeps the tracks chosen (see
    the module). On leaving it without an error, the copies of PlayLists that this navigation plays
    are added to ``disc_dir``, the folder that ``bdmvkit`` has written its disc into.
    ``languages``: those that the buttons choose, and the tracks of each title in them.

    ``bdmvkit`` makes the commands of the menu buttons (``Disc.write``) and the movie objects
    (``nav.write_program``) from two instances of one class: completing the class covers both.

    What it yields says which copies there will be: empty at first, it is complete once the movie
    objects are written (a pop-up menu asks for a track by its place in the PlayList that plays).
    """
    hdmv: Any = importlib.import_module("bdmvkit.hdmv")
    program: Any = importlib.import_module("bdmvkit.program")
    kit_nav: Any = importlib.import_module("bdmvkit.nav")
    navigation: Any = kit_nav.Navigation
    languages = languages if languages is not None else DiscLanguages()
    copies: dict[int, tuple[int, _Order, _Order]] = {}

    def chosen_by(action: str | None, kind: str, argument: int | None) -> int | None:
        """Track of ``kind`` ("audio" or "subtitle") that a button chooses (0: no subtitles),
        ``None`` when it chooses none.
        """
        found, _, number = program.parse_action(action or "stop")
        chosen: int | None = number if found == kind else argument
        return chosen

    def numbered(button: Any, kind: str, argument: int | None) -> int | None:
        """:func:`chosen_by`, ``None`` for a button that chooses that kind by its language."""
        if getattr(button.action, f"{kind}_value", None) is not None:
            return None
        return chosen_by(button.action, kind, argument)

    def sounds_kept(nav: Any) -> list[int]:
        """Sound tracks that the buttons of the disc choose by number, when the disc keeps the
        choice: when a title has one of them after its first, or when some button chooses a
        language, that a number chosen later has to replace; else none.
        """
        buttons = nav.program.buttons()
        chosen = {numbered(button, "audio", button.audio) for button in buttons}
        numbers = sorted(number for number in chosen if number)
        # a button that resumes gives the video it resumes its own track back: the choice made in
        # the menus has to be kept for the titles started later, whatever its number
        if languages.audio or disc_resumes(nav.program):
            return numbers
        most = max((len(title.audio) for title in nav.program.titles), default=0)
        return numbers if any(2 <= number <= most for number in numbers) else []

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
            kept: list[bytes] = []
            shown = chosen_by(action, "subtitle", subtitle)
            if (value := getattr(action, "subtitle_value", None)) is not None:
                kept.append(hdmv.move(SUBTITLE_REGISTER, value))
            elif shown is not None:
                kept.append(hdmv.move(SUBTITLE_REGISTER, shown or SUBTITLES_OFF))
            sound = chosen_by(action, "audio", audio)
            if (value := getattr(action, "audio_value", None)) is not None:
                kept.append(hdmv.move(AUDIO_REGISTER, value))
            elif sound and sounds_kept(self):
                kept.append(hdmv.move(AUDIO_REGISTER, sound))
            # right after the SET_STREAM, if the button has one: before any jump, which would
            # leave the commands
            at = 1 if sound or shown is not None else 0
            commands[at:at] = kept
            return commands

        def with_memory(self: Any, menus: Any = None) -> list[list[bytes]]:
            written: list[list[bytes]] = objects(self, menus)
            buttons = self.program.buttons()
            chosen = {numbered(button, "subtitle", button.subtitle) for button in buttons}
            subtitles = sorted(number for number in chosen if number is not None)
            sounds = sounds_kept(self)
            # A pop-up menu asks for a sound track by its place in the PlayList that plays, and the
            # player keeps that number: in a copy that lists another one first, the first track of
            # the movie is not number 1, and the movies to come have to ask for theirs. So does a
            # movie that lacks the track chosen, as the checks of the project promise: the menu
            # that BDStyler makes offers every sound of its movie, the others may have fewer.
            over_a_movie = any(
                chosen_by(button.action, "audio", button.audio)
                for title in self.program.titles
                for button in title.popup_buttons
            )
            # the copies take the numbers that follow the PlayLists of bdmvkit
            free = len(self.titles) + sum(map(len, self.item_playlists.values())) + 1
            numbers: dict[tuple[int, _Order, _Order], int] = {}

            def copy_of(playlist: int, sound: _Order, subtitle: _Order) -> int:
                """The PlayList that lists the tracks of ``playlist`` in these orders."""
                sound = () if list(sound) == sorted(sound) else sound
                subtitle = () if list(subtitle) == sorted(subtitle) else subtitle
                if not sound and not subtitle:
                    return playlist
                key = (playlist, sound, subtitle)
                number = numbers.setdefault(key, free + len(numbers))
                copies[number] = key
                return number

            for index, title, playlist, play in _starts(hdmv, self):
                count = len(title.audio)
                # the values of the sound register that need another track than the first one
                voices = [(number, number) for number in sounds if 2 <= number <= count]
                own_voices = languages.audio_tracks.get(title.id, {})
                voices += [(value, track) for value, track in own_voices.items() if track >= 2]
                first_again: bytes | None = None
                if count > 1 and languages.audio:
                    # any choice: the movie may lack the language, or have it first
                    first_again = hdmv.if_at_least(AUDIO_REGISTER, 1)
                elif over_a_movie and count > 1 and set(sounds) - {value for value, _ in voices}:
                    first_again = hdmv.if_at_least(AUDIO_REGISTER, 1)
                elif 1 in sounds and (voices or (count > 1 and disc_resumes(self.program))):
                    first_again = hdmv.if_equal(AUDIO_REGISTER, 1)
                if not title.subtitles and not voices and first_again is None:
                    continue
                texts = languages.subtitle_tracks.get(title.id, {})
                commands = written[index]
                at = commands.index(play(playlist))  # after the title's own settings
                written[index] = _completed(
                    hdmv,
                    title,
                    commands[:at],
                    commands[at + 1 :],
                    subtitles,
                    voices,
                    first_again,
                    playlist,
                    play,
                    copy_of,
                    texts=sorted(texts.items()),
                    lacking=len(languages.subtitle) > len(texts),
                    links_reset=[hdmv.move(kit_nav.STREAMS_REG, 0)] if self.stream_links else [],
                    links_chose=(
                        hdmv.if_equal(kit_nav.STREAMS_REG, 1) if self.stream_links else None
                    ),
                )
            return written

        navigation.link, navigation.objects = linking, with_memory
        try:
            yield copies
        finally:
            navigation.link, navigation.objects = link, objects
    for number, (source, sound, subtitle) in sorted(copies.items()):
        _write_copy(disc_dir, number, source, sound, subtitle)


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


def _listed(track: int, count: int) -> _Order:
    """Order in which a PlayList lists ``count`` tracks of a kind to play or show track ``track``:
    that one first, then the others.
    """
    return (track, *(other for other in range(1, count + 1) if other != track))


def _completed(
    hdmv: Any,
    title: Any,
    start: list[bytes],
    ends: list[bytes],
    choices: Sequence[int],
    voices: Sequence[tuple[int, int]],
    first_again: bytes | None,
    playlist: int,
    play: Callable[[int], bytes],
    copy_of: Callable[[int, _Order, _Order], int],
    *,
    texts: Sequence[tuple[int, int]],
    lacking: bool,
    links_reset: list[bytes],
    links_chose: bytes | None,
) -> list[bytes]:
    """The object of a title whose tracks the menus may choose.

    ``start`` and ``ends`` are what ``bdmvkit`` writes before and after playing its PlayList
    (``playlist``, with ``play``); ``choices`` the subtitle tracks that the buttons of the disc
    choose by number (0: off), ``texts`` the values of the languages that they choose with the
    track that the title has of each, ``lacking`` when it lacks one of them; ``voices`` the values
    of the sound register that need a track after the first one, each with that track,
    ``first_again`` the condition of asking for its first one before any of them (``None``:
    never). ``links_reset`` and ``links_chose``: how ``bdmvkit`` notes that a link chose the streams
    (``None``: no link of the disc does).
    """
    count = len(title.subtitles)
    own = next((k for k, sub in enumerate(title.subtitles, 1) if sub.default), 0)
    # the values of the subtitle register that show a track of the title, each with that track
    tracks = [(k, k) for k in choices if 1 <= k <= count] + list(texts)
    # a subtitle track after the first one is shown by listing it first
    relisted = max((own, *(track for _, track in tracks))) > 1

    def subtitled(sound: _Order) -> _Code:
        """The subtitles set, then the movie played, its sound tracks listed in ``sound`` order."""

        def playing(order: _Order) -> bytes:
            return play(copy_of(playlist, sound, order))

        if not relisted:
            # the first track only: its number is enough, set after the title's own setting
            kept: list[bytes] = []
            if lacking and links_chose is not None and count:
                # a language that the title lacks: its own subtitles, even where the start did
                # not set them (a link chose the streams)
                kept += [
                    hdmv.if_at_least(SUBTITLE_REGISTER, LANGUAGE_BASE),
                    hdmv.set_subtitles(own),
                ]
            off = [(SUBTITLES_OFF, 0)] if 0 in choices and count else []
            for value, number in off + tracks:
                kept += [hdmv.if_equal(SUBTITLE_REGISTER, value), hdmv.set_subtitles(number)]
            return [*start, *kept, playing(())]

        def showing(track: int) -> _Code:
            """Shows subtitle track ``track`` (0: none), then plays: track 1 of the PlayList that
            lists it first.
            """
            order = _listed(track, count) if track else ()
            return [hdmv.set_subtitles(1 if track else 0), *links_reset, playing(order)]

        branches = [(hdmv.if_equal(SUBTITLE_REGISTER, v), showing(k)) for v, k in tracks]
        if 0 in choices:
            branches.append((hdmv.if_equal(SUBTITLE_REGISTER, SUBTITLES_OFF), showing(0)))
        if links_chose is not None:  # nothing kept, but the link that started the title chose
            if lacking:  # a language that the title lacks: its own subtitles all the same
                condition = hdmv.if_at_least(SUBTITLE_REGISTER, LANGUAGE_BASE)
                branches.append((condition, showing(own)))
            branches.append((links_chose, [*links_reset, playing(())]))
        return _one_of(branches, showing(own))  # without any of these, the title's own subtitles

    if not voices:
        code = subtitled(())
    else:
        # the sound track first: asking for it hides the subtitles, which are set after it
        sounds = len(title.audio)
        code = _one_of(
            [
                (
                    hdmv.if_equal(AUDIO_REGISTER, value),
                    [hdmv.set_streams(audio=1), *subtitled(_listed(k, sounds))],
                )
                for value, k in voices
            ],
            subtitled(()),
        )
    if first_again is not None:  # chosen after another one, or after the sound key of the player
        code = [first_again, hdmv.set_streams(audio=1), *code]
    if (relisted or voices) and not ends:  # the jumps of the object need a command to reach
        ends = [hdmv.move(*_NOTHING)]
    return _assembled(hdmv, code) + ends


def _one_of(branches: Sequence[tuple[bytes, _Code]], otherwise: _Code) -> _Code:
    """Commands that run one block of them: that of the first branch whose condition holds, else
    ``otherwise``; each then goes on after the last block.
    """
    blocks = [otherwise, *(block for _, block in branches)]
    at: list[int] = []  # where each block starts
    position = 2 * len(branches)  # a condition and its jump for each
    for block in blocks:
        at.append(position)
        position += len(block) + 1  # and a jump over the blocks after it
    end = position - 1  # the last block goes on without one
    code: _Code = []
    for (condition, _), start in zip(branches, at[1:], strict=True):
        code += [condition, _Forward(start - len(code) - 2)]
    for block in blocks[:-1]:
        code += block
        code.append(_Forward(end - len(code) - 1))
    return code + blocks[-1]


def _assembled(hdmv: Any, code: _Code) -> list[bytes]:
    """The commands of ``code``, which starts an object: its jumps made absolute."""
    return [
        hdmv.goto(at + 1 + part.skip) if isinstance(part, _Forward) else part
        for at, part in enumerate(code)
    ]


def _write_copy(disc_dir: Path, number: int, source: int, sound: _Order, subtitle: _Order) -> None:
    """Writes PlayList ``number``, a copy of PlayList ``source`` that lists its sound and subtitle
    tracks in these orders, in ``BDMV`` and in its ``BACKUP``.
    """
    for folder in (disc_dir / "BDMV" / "PLAYLIST", disc_dir / "BDMV" / "BACKUP" / "PLAYLIST"):
        data = (folder / f"{source:05d}.mpls").read_bytes()
        (folder / f"{number:05d}.mpls").write_bytes(_relisted(data, sound, subtitle))


def _relisted(data: bytes, sound: _Order, subtitle: _Order) -> bytes:
    """The PlayList file ``data`` with the sound and subtitle tracks of its items listed in these
    orders: the same records, in another order (the stream tables keep their size, and so does the
    file).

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
        entry = table + 16
        for _ in range(videos):
            entry = _after(playlist, entry)
        entry = _reordered(playlist, entry, audios, sound, "sound")
        _reordered(playlist, entry, subtitles, subtitle, "subtitle")
    return bytes(playlist)


def _reordered(table: bytearray, first: int, count: int, order: _Order, kind: str) -> int:
    """Lists in ``order`` (empty: as they are) the ``count`` records of tracks of a kind that start
    at ``first``; returns where they end.
    """
    records: list[bytes] = []
    entry = first
    for _ in range(count):
        following = _after(table, entry)
        records.append(bytes(table[entry:following]))
        entry = following
    if order:
        if sorted(order) != list(range(1, count + 1)):
            raise ValueError(f"cannot list {count} {kind} tracks in the order {order}")
        table[first:entry] = b"".join(records[number - 1] for number in order)
    return entry


def _after(table: bytearray, entry: int) -> int:
    """Where the record after the one at ``entry`` starts: a stream entry, then its attributes,
    each after its length.
    """
    attributes = entry + 1 + table[entry]
    return attributes + 1 + table[attributes]
