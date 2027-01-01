"""The pop-up menus of a disc: their pictures, what their buttons run and their files.

EXPERIMENTAL: read again by software players, tried on one set-top player (issue #13,
docs/QUALIFICATION.md §5).

A movie with a pop-up menu (:attr:`~bdstyler.bdmv.plan.TitlePlan.popup`) keeps the clip and the
PlayLists that it would have without one. The menu comes beside them, in four steps of the writing:

1. its pictures are read and coded before anything is encoded (:func:`read_popups`): a menu that
   the format does not allow is refused while nothing has been done yet;
2. its buttons are declared to the navigation of the disc (:func:`declare_buttons`), which then
   counts them as those of the menus: the chapters of other movies that they start from, the tracks
   that they choose and that every movie keeps (:mod:`bdstyler.bdmv.stream_memory`);
3. their commands are made with that navigation (:func:`popup_files`), for every PlayList of the
   movie: the copies of it that list a chosen track first need the menu too, and each its own,
   since a button asks for a track by its place in the PlayList that plays;
4. the files are added to the folder of the disc (:func:`write_popups`).

What a button runs, in this order:

* its **settings**: a SET_STREAM, then the registers that keep the choice for the movies to come.
  A command that only asks for a sound track also says whether the subtitles are shown, and hides
  them when it says nothing (so libbluray understands it): on a movie that has subtitles, the
  button looks at what the player shows (its register 2) and asks for the same. A button that
  chooses a language asks for the track of its own movie that the language designates, and the
  registers keep the language (:mod:`bdstyler.bdmv.language_choices`);
* its **jump**. Within the movie, it is a "link to the mark" of the chapter: the movie goes on from
  there, its tracks as they are. Anywhere else, it is the jump of a menu; the movie ends there, and
  its menu with it. Another movie that it starts shows its own subtitles, or those kept, even when
  the button asked for a sound alone;
* **the end of the menu** (POPUP_OFF), when the movie goes on: the menu closes whatever the button
  does, even nothing.

A set-top player leaves the commands of a button at the link as at the end of the menu: it runs only
the first of the two. Written after the end of the menu, the link was not run by a Panasonic
DP-UB150 (2026-12-23: the menu closed, and the movie stayed in its chapter), though it is by
libbluray, hence by VLC. The button of a chapter therefore has the link first, and leaves the end of
the menu to its relay (:class:`~bdstyler.bdmv.popup_stream.Program`).
"""

from __future__ import annotations

import importlib
import math
import struct
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from bdstyler.bdmv.language_choices import DiscLanguages
from bdstyler.bdmv.off_standard import VIDEO_CODES
from bdstyler.bdmv.plan import ButtonPlan, Destination, DestinationKind, DiscPlan, TitlePlan
from bdstyler.bdmv.popup_clip import clip_information, clip_of, movie_start, with_popup
from bdstyler.bdmv.popup_stream import (
    PopupButton,
    PopupError,
    PopupPage,
    PopupPictures,
    Program,
    Segment,
    page_of,
    parts_around,
    segments,
)
from bdstyler.bdmv.stream_memory import Relisted
from bdstyler.bdmv.title_sequences import starting
from bdstyler.i18n import tr
from bdstyler.tasks import BackendError

__all__ = [
    "PopupFiles",
    "clip_bytes",
    "declare_buttons",
    "popup_files",
    "read_popups",
    "write_popups",
]

#: Reads a picture file at a size: RGBA, straight alpha (``bdmvkit.encode.picture`` runs ffmpeg).
Reader = Callable[[Path, tuple[int, int]], bytes]
#: Runs of ffmpeg at once to read the pictures: each takes a few hundredths of a second.
_READERS = 4
#: The register of the player that holds the subtitle track, its highest bit set when it is shown,
#: as the operand of a command names it.
_SUBTITLE_STATE = 0x80000000 | 2
_SHOWN = 0x80000000
#: In a SET_STREAM: the subtitles are shown.
_SHOW = 0x4000
#: In a comparison, where bdmvkit writes which one it is; "less than", which it has no function for.
_COMPARISON, _LESS_THAN = 2, 0x07
#: "Link to mark": 1 operand, a branch of the play group (0x22), immediate, option 5 (0x85).
_LINK_MARK = 0x22850000
#: What the packets of a clip add to what they carry, and what a clip holds besides pictures.
_MUX_OVERHEAD = 1.05
_CLIP_BYTES = 64 * 1024


@dataclass(frozen=True, slots=True)
class PopupFiles:
    """The menu of a movie as some of its PlayLists play it: those whose buttons run the same."""

    playlists: tuple[int, ...]
    segments: tuple[Segment, ...]


# --------------------------------------------------------------------------- #
# The pictures
# --------------------------------------------------------------------------- #
def read_popups(plan: DiscPlan, assets_dir: Path, read: Reader) -> dict[int, PopupPage]:
    """The page of the pop-up menu of each movie that has one, by the number of the movie. Raises
    :class:`~bdstyler.tasks.BackendError` when the format does not allow a menu.
    """
    pages: dict[int, PopupPage] = {}
    for title in plan.titles:
        popup = title.popup
        if popup is None:
            continue
        size = (popup.width, popup.height)
        wanted = [(popup.background, size)]
        for button in popup.buttons:
            shape = (button.rect.width, button.rect.height)
            images = button.images
            wanted += [(name, shape) for name in (images.normal, images.selected, images.activated)]
        with ThreadPoolExecutor(_READERS) as pool:
            files = [(assets_dir / name, shape) for name, shape in wanted]
            panel, *states = pool.map(lambda file: read(*file), files)
        buttons = [
            PopupButton(
                id=button.id,
                rect=button.rect,
                normal=states[3 * position],
                selected=states[3 * position + 1],
                activated=states[3 * position + 2],
                neighbors=(
                    button.neighbors.up,
                    button.neighbors.down,
                    button.neighbors.left,
                    button.neighbors.right,
                ),
            )
            for position, button in enumerate(popup.buttons)
        ]
        parts = parts_around(panel, size, [button.rect for button in buttons])
        pictures = PopupPictures(size, popup.default_button, tuple(buttons), tuple(parts))
        try:
            pages[title.number] = page_of(pictures)
        except PopupError as exc:
            raise BackendError(
                tr("{popup} : {error}.").format(popup=popup.name, error=exc)
            ) from exc
    return pages


# --------------------------------------------------------------------------- #
# What the buttons run
# --------------------------------------------------------------------------- #
def _own_chapter(title: TitlePlan, jump: Destination | None) -> int | None:
    """The chapter of ``title`` that a jump goes to, when it stays in this movie."""
    if jump is None or jump.number != title.number:
        return None
    if jump.kind is DestinationKind.TITLE:
        return 1
    return jump.chapter if jump.kind is DestinationKind.CHAPTER else None


def declare_buttons(
    disc: Any,
    titles: Sequence[TitlePlan],
    action: Callable[[Destination], str],
    languages: DiscLanguages | None = None,
) -> None:
    """Gives the program of ``disc`` (a ``bdmvkit.Disc``) the buttons of the pop-up menus, each time
    it is asked for; ``action``: the action string of a destination; ``languages``: those of the
    disc, when a button chooses one. A jump within the movie of the menu is not declared: it needs
    neither an object nor another start of the movie. One that starts a list of titles with that
    movie is declared: it starts the movie again.

    Only the program knows of them: the clips and the PlayLists that ``bdmvkit`` writes are those of
    movies without a menu. A disc without a pop-up menu is left as it is.
    """
    if all(title.popup is None for title in titles):
        return
    button_of: Any = importlib.import_module("bdmvkit.program").Button
    languages = languages if languages is not None else DiscLanguages()

    def declare(title: TitlePlan, button: ButtonPlan) -> Any:
        leaves = _elsewhere(title, button, action)
        chosen = languages.choosing(leaves, button.audio_language, button.subtitle_language)
        return button_of(button.id, chosen, button.audio, button.subtitle)

    declared = {
        str(title.number): [declare(title, button) for button in title.popup.buttons]
        for title in titles
        if title.popup is not None
    }
    made = disc.program

    def program(*arguments: Any, **options: Any) -> Any:
        found = made(*arguments, **options)
        for title in found.titles:
            title.popup_buttons = declared.get(title.id, [])
        return found

    disc.program = program


def _elsewhere(
    title: TitlePlan, button: ButtonPlan, action: Callable[[Destination], str]
) -> str | None:
    """The action of a button that leaves the movie; ``None`` when it does not. A button that
    plays several titles in turn leaves it, even to start with it, from its beginning.
    """
    jump = button.jump
    if jump is None or jump.kind is DestinationKind.STOP:
        return None
    if button.sequence is None and _own_chapter(title, jump) is not None:
        return None
    return starting(action(jump), button.sequence)


def _program_of(
    navigation: Any,
    title: TitlePlan,
    button: ButtonPlan,
    declared: Any,
    sound: Sequence[int],
    subtitle: Sequence[int],
) -> Program:
    """What ``button`` runs over a PlayList of ``title`` that lists its tracks in the orders
    ``sound`` and ``subtitle`` (empty: in their own); ``declared``: the button of the program.
    """
    hdmv: Any = importlib.import_module("bdmvkit.hdmv")
    # as a button of a menu: the settings, the registers that keep them, then the jump
    commands: list[bytes] = navigation.link(
        declared.action, None, declared.audio, declared.subtitle
    )
    if button.audio is not None or button.subtitle is not None:
        shown = button.subtitle and _place(button.subtitle, subtitle)
        voice = None if button.audio is None else _place(button.audio, sound)
        commands[:1] = _streams(hdmv, voice, shown, has_subtitles=bool(title.subtitles))
    # what it leads to takes its tracks from the registers ("stop": it chooses a language and
    # stays in the movie)
    if declared.action not in (None, "stop"):
        if button.subtitle is None:
            # not "the button chose the tracks": a movie would then leave its own subtitles hidden
            chose = hdmv.move(importlib.import_module("bdmvkit.nav").STREAMS_REG, 1)
            commands = [command for command in commands if command != chose]
        return Program(tuple(commands))
    closing: bytes = hdmv.popup_off()
    chapter = _own_chapter(title, button.jump)
    if chapter is None:
        return Program((*commands, closing))
    link = struct.pack(">III", _LINK_MARK, chapter - 1, 0)
    return Program((*commands, link), after=(closing,))


def _place(track: int, order: Sequence[int]) -> int:
    """The place of a track in a PlayList that lists them in ``order`` (empty: by their number)."""
    return order.index(track) + 1 if order else track


def _streams(
    hdmv: Any, audio: int | None, subtitle: int | None, *, has_subtitles: bool
) -> list[bytes]:
    """The commands that choose a sound track, and subtitles (0: none); without subtitles to choose,
    those that the player shows stay as they are.
    """
    asked: bytes = hdmv.set_streams(audio, subtitle)
    if subtitle is not None or not has_subtitles:
        return [asked]
    head, streams, last = struct.unpack(">III", asked)
    # a comparison only lets the next command run when it holds: one of the two SET_STREAM runs
    if_shown: bytes = hdmv.if_at_least(_SUBTITLE_STATE, _SHOWN)
    if_hidden = bytearray(if_shown)
    if_hidden[_COMPARISON] = _LESS_THAN
    return [if_shown, struct.pack(">III", head, streams | _SHOW, last), bytes(if_hidden), asked]


def popup_files(
    navigation: Any,
    plan: DiscPlan,
    pages: Mapping[int, PopupPage],
    relisted: Relisted,
    frame_rate: int,
) -> list[PopupFiles]:
    """The menus of the disc, for each movie and each of its PlayLists, in the order of the movies.

    ``navigation``: a ``bdmvkit.nav.Navigation`` of the program that :func:`declare_buttons` has
    completed, within the contexts that complete its commands; ``relisted``: the copies of PlayLists
    (:func:`~bdstyler.bdmv.stream_memory.remembered_streams`), once the disc is written;
    ``frame_rate``: the code of the rate of the disc, which the menu of a movie that is declared at
    a rate of its own (``TitlePlan.video_rate``, a copy beyond the standard) replaces with its own.
    """
    found: list[PopupFiles] = []
    for title in plan.titles:
        popup, page = title.popup, pages.get(title.number)
        if popup is None or page is None:
            continue
        code = frame_rate if title.video_rate is None else VIDEO_CODES[title.video_rate][1]
        declared = navigation.program.title(str(title.number)).popup_buttons
        # a movie of the disc has the PlayList of its number; then those that copy it
        lists: dict[int, tuple[Sequence[int], Sequence[int]]] = {title.number: ((), ())}
        for number, (source, sound, subtitle) in sorted(relisted.items()):
            if source == title.number:
                lists[number] = (sound, subtitle)
        alike: dict[tuple[Program, ...], list[int]] = {}
        for number, orders in lists.items():
            runs = tuple(
                _program_of(navigation, title, button, of_program, *orders)
                for button, of_program in zip(popup.buttons, declared, strict=True)
            )
            alike.setdefault(runs, []).append(number)
        for runs, numbers in alike.items():
            programs = {button.id: run for button, run in zip(popup.buttons, runs, strict=True)}
            try:
                stream = tuple(segments(page, programs, code))
            except PopupError as exc:
                raise BackendError(
                    tr("{popup} : {error}.").format(popup=popup.name, error=exc)
                ) from exc
            found.append(PopupFiles(tuple(numbers), stream))
    return found


# --------------------------------------------------------------------------- #
# The files
# --------------------------------------------------------------------------- #
def write_popups(
    disc_dir: Path, popups: Sequence[PopupFiles], step: int | None = None
) -> list[Path]:
    """Adds the menus to the folder of the disc, once all its other files are there: their clips
    take the numbers that follow, and the PlayLists that play them name them. ``step``: ticks
    from a packet to the next of their clips (see :func:`~bdstyler.bdmv.popup_clip.clip_of`,
    ``None``: a Blu-ray's). Returns the clips.
    """
    folder = disc_dir / "BDMV"
    clips: list[Path] = []
    first = max((int(path.stem) for path in (folder / "STREAM").glob("*.m2ts")), default=0) + 1
    for number, popup in enumerate(popups, first):
        name = f"{number:05d}"
        lists = [f"{playlist:05d}.mpls" for playlist in popup.playlists]
        # they play the same clip, from the same time
        start = movie_start((folder / "PLAYLIST" / lists[0]).read_bytes())
        clip = (
            clip_of(popup.segments, start) if step is None else clip_of(popup.segments, start, step)
        )
        path = folder / "STREAM" / f"{name}.m2ts"
        path.write_bytes(clip.data)
        clips.append(path)
        information = clip_information(clip)
        for copy in (folder, folder / "BACKUP"):
            (copy / "CLIPINF" / f"{name}.clpi").write_bytes(information)
            for each in lists:
                file = copy / "PLAYLIST" / each
                file.write_bytes(with_popup(file.read_bytes(), name, clip))
    return clips


def clip_bytes(plan: DiscPlan) -> int:
    """Room to allow for the clips of the pop-up menus of ``plan``, before their pictures are drawn:
    a byte for each pixel of the frame and of the states of the buttons (a picture of flat areas
    takes a fraction of that), once for each PlayList that the movie may have, one for each sound
    track with each subtitle track that a button of the disc chooses.
    """
    menus = [*plan.menus, *(title.popup for title in plan.titles if title.popup is not None)]
    buttons = [button for menu in menus for button in menu.buttons]
    voices = {button.audio for button in buttons if button.audio and not button.audio_language}
    texts = {b.subtitle for b in buttons if b.subtitle and not b.subtitle_language}
    spoken = {button.audio_language for button in buttons if button.audio_language}
    written = {button.subtitle_language for button in buttons if button.subtitle_language}
    total = 0
    for title in plan.titles:
        popup = title.popup
        if popup is None:
            continue
        heard = voices | {track for each in spoken if (track := title.audio_track(each))}
        read = texts | {track for each in written if (track := title.subtitle_track(each))}
        sounds = sum(1 < number <= len(title.audio) for number in heard)
        shown = sum(number <= len(title.subtitles) for number in read)
        pixels = popup.width * popup.height
        pixels += sum(3 * b.rect.width * b.rect.height for b in popup.buttons)
        clip = math.ceil(pixels * _MUX_OVERHEAD) + _CLIP_BYTES
        total += clip * (1 + sounds) * (2 + shown)
    return total
