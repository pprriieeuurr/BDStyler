"""The standard pop-up menu of a title: a bar at the bottom of the picture, with a button for each
of its sound tracks, of its subtitles, of its chapters and of the other videos of the disc.

A pop-up menu (:attr:`~bdstyler.models.title.Title.popup`) can be drawn like any menu, button by
button; what nearly everyone wants of one is always the same, and is made here from the title:

* a row for the **sound**, when the title has more than one track to choose from;
* a row for the **subtitles**, "none" first, when it has any;
* a row for the **chapters**, by their numbers, when it has more than one;
* a row for the **other videos** of the disc, by their names, when it has any;
* a last row with **"main menu"**, when the disc has one, **"from the start"** and **"close"**.
  The first is not a luxury: many remotes have one key for both menus, and it opens the pop-up
  menu during a movie.

The tracks are those of the disc, by their numbers on it: one that is not checked, or that the disc
cannot take, has no button. The names of the videos are those of the titles, cut where they are
too long.

The bar has the colors of a player, dark and translucent, over any movie; the button selected has
the color that the main menu of the disc gives to its own. A row too long for the picture goes on
with a second line. The picture and the format have room for a dozen lines of them: a title that
would need more has no button for its last chapters or videos (the longest of the two rows gives
first), then for the last tracks of its longest row — the keys of the remote go through all of the
chapters and tracks. The arrows follow the rows: left and right go
through one row, up and down go to the nearest button of the line above or below, and from the
first line to the last one ("main menu" is one key away from the button selected first). The result
is a menu as any other: every button can be edited afterwards, and making it again starts from the
title as it is then. A menu that was not edited is made again by itself when what it is made of
changes, the tracks of its title, the names of the others, the format of the disc or whether it has
a main menu (:func:`popups_follow`); its colors, and the outline and shadow of its labels, may
have been changed, which it keeps, as it keeps its guides and the identifiers of its elements: a
view of the menu goes on with the same buttons.

No Qt here: the Android application makes the same.
"""

from __future__ import annotations

import copy
import dataclasses
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from typing import Any

from bdstyler.bdmv.audio_chain import Refusal, lpcm_decision
from bdstyler.bdmv.plan import (
    MAX_AUDIO_TRACKS,
    MAX_SUBTITLE_TRACKS,
    SubtitleSource,
    audio_plan_for,
    subtitle_source_for,
)
from bdstyler.bdmv.popup_stream import MAX_GROUPS
from bdstyler.core.languages import UNDETERMINED, language_label
from bdstyler.core.menu_scaling import apply_menu_changes, scaling_changes
from bdstyler.core.palette import DARK_TEXT, popup_accent, text_on
from bdstyler.core.thumbnail_area import estimated_width
from bdstyler.i18n import available_languages, current_language, in_language, tr
from bdstyler.models import (
    Action,
    ActionKind,
    AudioMode,
    Button,
    ButtonStyle,
    FontStyle,
    Menu,
    MenuResolution,
    Navigation,
    Project,
    Rect,
    ShapeElement,
    StateStyle,
    SubtitleTrack,
    TextElement,
    Title,
    TrackSelection,
)

__all__ = [
    "MAX_CHAPTERS",
    "keep_label_effects",
    "popups_follow",
    "remade_popups",
    "standard_popup",
    "standard_titles",
]

#: Chapters that have a button: four lines of them. A title rarely has more, and the menu would
#: hide the picture; the keys of the remote go through all of them.
MAX_CHAPTERS = 60

#: The bar, in 1920 × 1080 whatever the disc (the menu is then taken to its size): it stays in the
#: part of the picture that every television shows.
_LEFT, _WIDTH, _TOP, _BOTTOM = 96, 1728, 54, 1026
_PADDING = 28
_CAPTION = 250  # the captions of the rows, at the left of their buttons
_LINE, _GAP = 60, 14
#: The lines that this part of the picture has room for: 12.
_MOST_LINES = (_BOTTOM - _TOP - 2 * _PADDING + _GAP) // (_LINE + _GAP)
#: The buttons that a page of the format has room for, on that many lines: 115. The bar is cut
#: around them, and its pieces count as they do: one before each button, one at the end of each
#: line, one above each line and one below the last (:mod:`bdstyler.bdmv.popup_stream`).
_MOST_BUTTONS = (MAX_GROUPS - 1) // 2 - _MOST_LINES
_FONT, _CAPTION_FONT = 30, 28
#: A letter of a label takes about this much of the size of the font, wide ones included.
_LETTER = 0.62
_SIDES = 52  # around a label
_NUMBER = 74  # a button that only has a number
_VIDEO_WIDEST = 480  # the button of a video: its name is cut to fit

_FAMILY = "Arial"
#: The fields of a menu that hold a color: they are not what tells whether it is the standard one.
_COLORS = frozenset(
    {
        "color",
        "fill",
        "border_color",
        "text_color",
        "gradient_color",
        "stroke_color",
        "outline_color",
        "shadow_color",
        "text_outline_color",
        "text_shadow_color",
    }
)
#: The outline and the shadow of the label of a button: a taste, as the colors are, which a menu
#: made again keeps. Skipped too, as a file of before them has them as a button made now does, in
#: the 1920 × 1080 menu, whatever the size of the disc.
_LABEL_EFFECTS = (
    "text_outline_color",
    "text_outline_width",
    "text_shadow",
    "text_shadow_color",
    "text_shadow_dx",
    "text_shadow_dy",
    "text_shadow_blur",
)
#: Above and below the foot of its letters, a line of that font takes this much of its size.
_ASCENT, _DESCENT = 0.905, 0.212
_PANEL = "#0B1220D9"
_MUTED = "#B8C4D6FF"
#: What of a menu does not tell how it was made.
_SKIPPED = _COLORS | {"id", "guides", *_LABEL_EFFECTS}


@dataclass(frozen=True, slots=True)
class _Entry:
    label: str
    actions: tuple[Action, ...]


@dataclass(frozen=True, slots=True)
class _Row:
    caption: str
    entries: tuple[_Entry, ...]
    #: In a menu that would be too high, its lines are the first to go (one stays).
    spare: bool = False
    #: Whether its buttons start other videos.
    videos: bool = False


def standard_popup(project: Project, title: Title) -> Menu:
    """The standard pop-up menu of ``title``, a title of ``project``, at the size of its disc.
    Neither is changed.
    """
    rows = _rows(project, title)
    style = _style(project)
    lines = _laid_out(rows)
    count = max(line for _, line, _ in lines) + 1
    height = 2 * _PADDING + count * _LINE + (count - 1) * _GAP
    bar = Rect(_LEFT, _BOTTOM - height, _WIDTH, height)
    menu = Menu(name=tr("Menu pop-up"))
    menu.elements.append(
        ShapeElement(name=tr("Décor"), rect=bar, fill=_PANEL, corner_radius=24, locked=True)
    )
    top = bar.y + _PADDING
    captioned: set[str] = set()
    for (row, entry), line, (x, width) in lines:
        y = top + line * (_LINE + _GAP)
        if row.caption and row.caption not in captioned:
            captioned.add(row.caption)
            menu.elements.append(_caption(row.caption, y))
        menu.elements.append(
            Button(  # without a name: the lists call it by its label, which may be changed
                rect=Rect(x, y, width, _LINE),
                label=entry.label,
                font=FontStyle(family=_FAMILY, size=_FONT, bold=False),
                style=ButtonStyle(
                    normal=_copy(style.normal),
                    selected=_copy(style.selected),
                    activated=_copy(style.activated),
                    corner_radius=style.corner_radius,
                ),
                actions=[_same(action) for action in entry.actions],
            )
        )
    _navigate([(id(row), line) for (row, _), line, _ in lines], menu.buttons())
    menu.default_button_id = _opening(rows, menu.buttons()).id
    apply_menu_changes(menu, scaling_changes(menu, project.disc.video_format.menu_resolution))
    return menu


# --------------------------------------------------------------------------- #
# What it offers
# --------------------------------------------------------------------------- #
def _rows(project: Project, title: Title) -> list[_Row]:
    rows: list[_Row] = []
    sounds = [track for track in title.audio_tracks if track.enabled][:MAX_AUDIO_TRACKS]
    if len(sounds) > 1:
        rows.append(
            _Row(
                tr("Son"),
                tuple(
                    _Entry(name, (Action(kind=ActionKind.SET_AUDIO, stream_number=number),))
                    for number, name in enumerate(_names(sounds, project, title), 1)
                ),
            )
        )
    texts = _subtitles_on_disc(project, title)
    if texts:
        off = _Entry(tr("Aucun"), (Action(kind=ActionKind.SET_SUBTITLE, stream_number=None),))
        shown = tuple(
            _Entry(name, (Action(kind=ActionKind.SET_SUBTITLE, stream_number=number),))
            for number, name in enumerate(_names(texts, project, title), 1)
        )
        rows.append(_Row(tr("Sous-titres"), (off, *shown)))
    chapters = min(len(title.chapters), MAX_CHAPTERS)
    if chapters > 1:
        rows.append(
            _Row(
                tr("Chapitres"),
                tuple(
                    _Entry(
                        str(number),
                        (
                            Action(
                                kind=ActionKind.PLAY_CHAPTER,
                                title_id=title.id,
                                chapter_number=number,
                            ),
                        ),
                    )
                    for number in range(1, chapters + 1)
                ),
                spare=True,
            )
        )
    others = [(n, each) for n, each in enumerate(project.titles, 1) if each.id != title.id]
    if others:
        rows.append(_Row(tr("Vidéos"), _videos(others), spare=True, videos=True))
    last = [
        _Entry(tr("Depuis le début"), (Action(kind=ActionKind.JUMP_TITLE, title_id=title.id),)),
        _Entry(tr("Fermer"), ()),
    ]
    if project.main_menu() is not None:
        last.insert(0, _Entry(tr("Menu principal"), (Action(kind=ActionKind.JUMP_MENU),)))
    rows.append(_Row("", tuple(last)))
    return rows


def _videos(titles: Sequence[tuple[int, Title]]) -> tuple[_Entry, ...]:
    """A button for each of ``titles``, by its name, cut to fit, told apart by a number; with
    each, its place among the titles of the disc, which a video without a name is called by.
    """
    names: list[str] = []
    for number, title in titles:
        name = " ".join(title.name.split()) or tr("Vidéo {number}").format(number=number)
        if estimated_width(name, _FONT) + _SIDES > _VIDEO_WIDEST:
            while name and estimated_width(name + "\u2026", _FONT) + _SIDES > _VIDEO_WIDEST:
                name = name[:-1].rstrip()
            name += "\u2026"
        names.append(name)
    alike = Counter(names)
    seen: Counter[str] = Counter()
    for position, name in enumerate(names):
        seen[name] += 1
        if alike[name] > 1:
            names[position] = f"{name} ({seen[name]})"
    return tuple(
        _Entry(name, (Action(kind=ActionKind.JUMP_TITLE, title_id=title.id),))
        for name, (_, title) in zip(names, titles, strict=True)
    )


def _opening(rows: Sequence[_Row], buttons: Sequence[Button]) -> Button:
    """The button selected when the menu opens: the first one of the tracks or of the chapters;
    without any, "main menu", or else "close": nothing that a key pressed too soon would start.
    """
    if rows[0].caption and not rows[0].videos:
        return buttons[0]
    return next(
        button
        for button in buttons
        if not button.actions or button.actions[0].kind is ActionKind.JUMP_MENU
    )


def _subtitles_on_disc(project: Project, title: Title) -> list[SubtitleTrack]:
    """The subtitle tracks of ``title`` that the disc has, in the order of their numbers: the plan
    leaves out, without a number, a checked one that it cannot burn (pictures made for a video of
    another size, a format that is not converted).
    """
    frame = project.disc.video_format.size
    burned = [
        track
        for track in title.subtitle_tracks
        if track.enabled and subtitle_source_for(track, title.media, frame) is not None
    ]
    return burned[:MAX_SUBTITLE_TRACKS]


def _names(
    tracks: Sequence[TrackSelection | SubtitleTrack], project: Project, title: Title
) -> list[str]:
    """What the buttons of the tracks say: the language, with what tells apart the tracks of the
    same one — forced subtitles, the channels of a sound — or else their numbers.
    """
    names: list[str] = []
    for number, track in enumerate(tracks, 1):
        name = language_label(track.language or UNDETERMINED)
        names.append(name or tr("Piste {number}").format(number=number))
    alike = Counter(names)
    detailed: list[str] = []
    for name, track in zip(names, tracks, strict=True):
        if alike[name] > 1:
            if isinstance(track, SubtitleTrack):
                forced = _forced(track, project, title)
                name = tr("{language} (forcés)").format(language=name) if forced else name
            elif count := _channels(track, project, title):
                name = f"{name} {_layout(count)}"
        detailed.append(name)
    seen: Counter[str] = Counter()
    alike = Counter(detailed)
    for position, name in enumerate(detailed):
        seen[name] += 1
        if alike[name] > 1:
            detailed[position] = f"{name} ({seen[name]})"
    return detailed


def _forced(track: SubtitleTrack, project: Project, title: Title) -> bool:
    """Whether the disc has forced subtitles there: as the project says, but for a track that is
    copied, which keeps the flags of its own pictures, as the file says.
    """
    source = subtitle_source_for(track, title.media, project.disc.video_format.size)
    if source is not SubtitleSource.PGS or title.media is None:
        return track.forced
    return any(s.forced for s in title.media.subtitles if s.index == track.stream_index)


def _channels(track: TrackSelection, project: Project, title: Title) -> int | None:
    """The channels of a sound on the disc, which are not always those of its file: a sound that is
    converted has 6 at the most. ``None`` for a file that is not analyzed.
    """
    streams = title.media.audio if title.media is not None else []
    stream = next((each for each in streams if each.index == track.stream_index), None)
    if stream is None:
        return None
    plan = audio_plan_for(
        stream,
        track.language,
        stream.index,
        mode=track.audio_mode,
        normalize=project.disc.normalize_loudness,
        avchd=project.disc.disc_type.avchd,
    )
    return plan.channels


def _layout(channels: int) -> str:
    """The channels of a sound as its box says them: 6 is "5.1", 2 is "2.0"."""
    return f"{channels - 1}.1" if channels >= 6 else f"{channels}.0"


# --------------------------------------------------------------------------- #
# How it looks
# --------------------------------------------------------------------------- #
def _laid_out(rows: Sequence[_Row]) -> list[tuple[tuple[_Row, _Entry], int, tuple[int, int]]]:
    """Each entry with its line, from the top, and its place on it (left, width); without those of
    the lines that there is no room for.
    """
    broken = [(row, _lines_of(row)) for row in rows]
    while (
        sum(len(lines) for _, lines in broken) > _MOST_LINES
        or sum(len(line) for _, lines in broken for line in lines) > _MOST_BUTTONS
    ):
        # the chapters give theirs first, but for one; then the longest row, whatever it is
        _, longest = max(
            broken, key=lambda each: (each[0].spare and len(each[1]) > 1, len(each[1]))
        )
        longest.pop()
    placed: list[tuple[tuple[_Row, _Entry], int, tuple[int, int]]] = []
    number = 0
    for row, lines in broken:
        for line in lines:
            placed += [((row, entry), number, place) for entry, place in line]
            number += 1
    return placed


def _lines_of(row: _Row) -> list[list[tuple[_Entry, tuple[int, int]]]]:
    """The entries of a row, line by line, each with its place on its line (left, width)."""
    left = _LEFT + _PADDING + _CAPTION
    right = _LEFT + _WIDTH - _PADDING
    lines: list[list[tuple[_Entry, tuple[int, int]]]] = [[]]
    x = left
    for entry in row.entries:
        if row.videos:
            wide = round(estimated_width(entry.label, _FONT)) + _SIDES
        else:
            wide = round(len(entry.label) * _FONT * _LETTER) + _SIDES
        number = entry.label.isdecimal() and not row.videos
        width = _NUMBER if number else min(wide, right - left)
        if x > left and x + width > right:
            lines.append([])
            x = left
        lines[-1].append((entry, (x, width)))
        x += width + _GAP
    return lines


def _navigate(places: Sequence[tuple[int, int]], buttons: Sequence[Button]) -> None:
    """The arrows of ``buttons``, whose rows and lines (from 0) are in ``places``."""
    lines: dict[int, list[Button]] = {}
    for (_, line), button in zip(places, buttons, strict=True):
        lines.setdefault(line, []).append(button)
    for position, (button, (row, line)) in enumerate(zip(buttons, places, strict=True)):
        around = Navigation()
        if position and places[position - 1][0] == row:
            around.left = buttons[position - 1].id
        if position + 1 < len(buttons) and places[position + 1][0] == row:
            around.right = buttons[position + 1].id
        if len(lines) > 1:
            around.up = _nearest(button, lines[(line - 1) % len(lines)])
            around.down = _nearest(button, lines[(line + 1) % len(lines)])
        button.navigation = around


def _nearest(button: Button, others: Sequence[Button]) -> str:
    center = button.rect.center[0]
    return min(others, key=lambda other: abs(other.rect.center[0] - center)).id


def _caption(text: str, y: int) -> TextElement:
    """What a row is about, on the same line as the labels of its buttons: a text is drawn from
    the top of its box, a label in the middle of its button.
    """
    foot = y + _LINE / 2 + _FONT * (_ASCENT - _DESCENT) / 2
    return TextElement(
        name=text,
        rect=Rect(
            _LEFT + _PADDING,
            round(foot - _CAPTION_FONT * _ASCENT),
            _CAPTION - _GAP,
            round(_CAPTION_FONT * 1.4),
        ),
        text=text,
        font=FontStyle(family=_FAMILY, size=_CAPTION_FONT),
        color=_MUTED,
        locked=True,
    )


def _style(project: Project) -> ButtonStyle:
    accent = popup_accent(project)
    return ButtonStyle(
        normal=StateStyle(fill="#FFFFFF1F", border_color="#FFFFFF00", text_color="#FFFFFFFF"),
        selected=StateStyle(
            fill=accent, border_color="#FFFFFFFF", border_width=3, text_color=text_on(accent)
        ),
        activated=StateStyle(
            fill="#FFFFFFFF", border_color=accent, border_width=3, text_color=DARK_TEXT
        ),
        corner_radius=10,
    )


def _copy(style: StateStyle) -> StateStyle:
    return StateStyle(
        fill=style.fill,
        border_color=style.border_color,
        border_width=style.border_width,
        text_color=style.text_color,
    )


# --------------------------------------------------------------------------- #
# Kept up to date
# --------------------------------------------------------------------------- #
def standard_titles(project: Project) -> dict[str, str]:
    """The titles whose pop-up menu is the standard one, as made from them now: nothing of it was
    edited, its colors and the outline and shadow of its labels aside. With each, the language of
    its texts, in which it was made: that of the interface, or another one (a project made in
    French and opened in English).
    """
    languages: dict[str, list[str]] = {}  # by the name that a menu made in each of them has
    for language in dict.fromkeys((current_language(), *available_languages())):
        with in_language(language):
            languages.setdefault(tr("Menu pop-up"), []).append(language)
    found: dict[str, str] = {}
    for title in project.titles:
        if title.popup is None:
            continue
        made = _made(title.popup)
        seen = [title]
        if (before := _before_truehd(project, title)) is not None:
            seen.append(before)
        for language in languages.get(title.popup.name, ()):
            with in_language(language):
                if any(made == form for each in seen for form in _forms(project, each)):
                    found[title.id] = language
                    break
    return found


def _before_truehd(project: Project, title: Title) -> Title | None:
    """``title`` as BDStyler 2.13.0 and earlier saw it, when that differs, so that a standard
    menu made then is still known as one: a TrueHD set to Original sound that they could not
    write as LPCM (7.1 at 24 bits above all) was converted to AC-3, and its button said 5.1,
    not the channels of the copy made now. ``None`` if no sound of the title is concerned, and
    on a DVD, which still converts it.
    """
    if project.disc.disc_type.avchd or title.media is None:
        return None
    converted = {
        stream.index
        for stream in title.media.audio
        if stream.codec == "truehd" and isinstance(lpcm_decision(stream), Refusal)
    }
    tracks = [
        dataclasses.replace(track, audio_mode=AudioMode.AUTO)
        if track.stream_index in converted and track.audio_mode is AudioMode.KEEP
        else track
        for track in title.audio_tracks
    ]
    if tracks == title.audio_tracks:
        return None
    return dataclasses.replace(title, audio_tracks=tracks)


def _forms(project: Project, title: Title) -> Iterator[object]:
    """What :func:`_made` says of the standard menu of ``title``: as made at the size of the disc,
    and as it is once the disc has had the other format, which moves some edges by a pixel
    (:mod:`bdstyler.core.menu_scaling`).
    """
    menu = standard_popup(project, title)
    yield _made(menu)
    size = project.disc.video_format.menu_resolution
    for other in MenuResolution:
        if other is not size:
            apply_menu_changes(menu, scaling_changes(menu, other))
            apply_menu_changes(menu, scaling_changes(menu, size))
            yield _made(menu)


def remade_popups(project: Project, standard: Mapping[str, str]) -> dict[str, Menu]:
    """For those of ``standard`` (:func:`standard_titles`) that still have a pop-up menu, the
    standard one as made from them now, in the same language, in place of the one that they have
    (:func:`_take_over`); only those that differ. ``project`` is not changed.
    """
    remade: dict[str, Menu] = {}
    for title in project.titles:
        if title.id not in standard or title.popup is None:
            continue
        with in_language(standard[title.id]):
            menu = standard_popup(project, title)
        if not _made_alike(menu, title.popup):
            _take_over(menu, title.popup)
            remade[title.id] = menu
    return remade


@contextmanager
def popups_follow(project: Project, before: Project | None = None) -> Iterator[None]:
    """Around a change of the titles of ``project`` (their videos, tracks, chapters, names, their
    number), of the format of its disc or of whether it has a main menu: the pop-up menus that were
    the standard ones before it are made again after it (:func:`remade_popups`). A menu that was
    edited is left as it is.

    ``before``: a copy of ``project`` as it is now, when the caller has one. The standard menus
    are then looked for in it, and only once a change is known to concern them.
    """
    ingredients = _ingredients(project)
    standard = standard_titles(project) if before is None else None
    yield
    if _ingredients(project) != ingredients:
        if standard is None:
            assert before is not None
            standard = standard_titles(before)
        for title_id, menu in remade_popups(project, standard).items():
            title = project.get_title(title_id)
            assert title is not None
            title.popup = menu


def _ingredients(project: Project) -> str:
    """What the standard pop-up menus are made of, to see whether it changed."""
    titles = [
        (t.id, t.name, t.source_path, t.media, t.audio_tracks, t.subtitle_tracks, t.chapters)
        for t in project.titles
    ]
    settings = project.disc  # a DVD converts some sounds: their buttons name what is heard
    disc = (settings.video_format, settings.normalize_loudness, settings.disc_type.avchd)
    return repr((disc, project.main_menu() is not None, titles))


def _made(menu: Menu) -> object:
    """``menu`` without what does not tell how it was made: identifiers (replaced by the places),
    colors and guides.
    """
    places = {element.id: f"element {at}" for at, element in enumerate(menu.elements)}

    def plain(value: Any) -> object:
        if value is None or isinstance(value, int | float):  # the most frequent values first
            return value
        if isinstance(value, str):
            return places.get(value, value)
        if isinstance(value, list | tuple):
            return [plain(each) for each in value]
        if isinstance(value, dict):
            return {key: plain(each) for key, each in value.items() if key not in _SKIPPED}
        names = _field_names(value.__class__)
        return value if names is None else {name: plain(getattr(value, name)) for name in names}

    return plain(menu)


def _made_alike(one: Menu, other: Menu) -> bool:
    """Whether :func:`_made` says the same of both, stopping at the first difference: this runs as
    a name is typed, for every video of the disc.
    """
    here = {element.id: f"element {at}" for at, element in enumerate(one.elements)}
    there = {element.id: f"element {at}" for at, element in enumerate(other.elements)}

    def alike(a: Any, b: Any) -> bool:
        if a is None or isinstance(a, int | float):
            return bool(a == b)
        if isinstance(a, str):
            return isinstance(b, str) and here.get(a, a) == there.get(b, b)
        if isinstance(a, list | tuple):
            return isinstance(b, list | tuple) and len(a) == len(b) and all(map(alike, a, b))
        if isinstance(a, dict):
            if not isinstance(b, dict):
                return False
            keys = a.keys() - _SKIPPED
            return keys == b.keys() - _SKIPPED and all(alike(a[key], b[key]) for key in keys)
        names = _field_names(a.__class__)
        if names is None:
            return bool(a == b)
        return a.__class__ is b.__class__ and all(
            alike(getattr(a, name), getattr(b, name)) for name in names
        )

    return alike(one, other)


@cache
def _field_names(cls: type[Any]) -> tuple[str, ...] | None:
    """The fields of a dataclass of the model that tell how a menu was made, ``None`` for a class
    that is not one (``dataclasses.asdict`` would copy every value: this runs as a name is typed).
    """
    if not dataclasses.is_dataclass(cls):
        return None
    return tuple(each.name for each in dataclasses.fields(cls) if each.name not in _SKIPPED)


def _asks(button: Button) -> tuple[object, ...]:
    return tuple(
        (
            each.kind,
            each.title_id,
            each.chapter_number,
            each.stream_number,
            each.language,
            tuple(each.title_ids),
        )
        for each in button.actions
    )


def _take_over(menu: Menu, old: Menu) -> None:
    """Gives ``menu``, made again in place of ``old``, what is not made from the title: its
    identifier, its guides, its colors, and to each element the identifier of the one of ``old``
    that it stands for.
    """
    menu.id = old.id
    menu.guides = copy.deepcopy(old.guides)
    _keep_colors(menu, old)
    _keep_identities(menu, old)


def _keep_identities(menu: Menu, old: Menu) -> None:
    """Gives the elements of ``menu`` the identifiers of those of ``old`` that stand for the same:
    a button that asks the same, the caption of the same row, the bar.
    """
    free: dict[object, list[str]] = {}
    for element in old.elements:
        free.setdefault(_role(element), []).append(element.id)
    renamed: dict[str, str] = {}
    for element in menu.elements:
        ids = free.get(_role(element))
        if ids:
            renamed[element.id] = ids.pop(0)
    for element in menu.elements:
        element.id = renamed.get(element.id, element.id)
        if isinstance(element, Button):
            around = element.navigation
            for direction in ("up", "down", "left", "right"):
                target = getattr(around, direction)
                setattr(around, direction, renamed.get(target, target))
    if menu.default_button_id is not None:
        menu.default_button_id = renamed.get(menu.default_button_id, menu.default_button_id)


def _role(element: object) -> object:
    """What an element of a standard menu stands for, to find it again in one made later."""
    if isinstance(element, Button):
        return ("button", _asks(element))
    if isinstance(element, TextElement):
        return ("caption", element.text)
    return ("decoration", type(element).__name__)


def _keep_colors(menu: Menu, old: Menu) -> None:
    """Gives ``menu`` the colors of ``old``: of its bar, of its captions (that of the same row, else
    of its first one) and of its buttons, that of a button that asks the same, else of its first
    one, with the outline and the shadow of its label (:func:`keep_label_effects`).
    """
    bars = [each for each in old.elements if isinstance(each, ShapeElement)]
    captions = [each for each in old.elements if isinstance(each, TextElement)]
    colors = {caption.text: caption.color for caption in reversed(captions)}
    buttons = old.buttons()
    styles = {_asks(button): button.style for button in reversed(buttons)}
    for element in menu.elements:
        if isinstance(element, ShapeElement) and bars:
            element.fill = bars[0].fill
        elif isinstance(element, TextElement) and captions:
            element.color = colors.get(element.text, captions[0].color)
        elif isinstance(element, Button) and buttons:
            style = styles.get(_asks(element), buttons[0].style)
            for state, kept in (
                (element.style.normal, style.normal),
                (element.style.selected, style.selected),
                (element.style.activated, style.activated),
            ):
                state.fill, state.border_color = kept.fill, kept.border_color
                state.text_color = kept.text_color
            # the colors of effects that are off too, not their lengths, which are those of a
            # menu made now, not what a change of the format and back would leave of them
            element.style.text_outline_color = style.text_outline_color
            element.style.text_shadow_color = style.text_shadow_color
    keep_label_effects(menu, old)


def keep_label_effects(menu: Menu, old: Menu) -> None:
    """Gives each button of ``menu`` the outline and the shadow that the label of ``old`` has on:
    that of a button that asks the same, else of its first one. A label without one in ``old``
    keeps what ``menu`` gives it.
    """
    buttons = old.buttons()
    if not buttons:
        return
    styles = {_asks(button): button.style for button in reversed(buttons)}
    for button in menu.buttons():
        style = styles.get(_asks(button), buttons[0].style)
        if style.text_outline_width or style.text_shadow:
            for name in _LABEL_EFFECTS:
                setattr(button.style, name, getattr(style, name))


def _same(action: Action) -> Action:
    return Action(
        kind=action.kind,
        title_id=action.title_id,
        menu_id=action.menu_id,
        chapter_number=action.chapter_number,
        stream_number=action.stream_number,
        title_ids=list(action.title_ids),
        language=action.language,
    )
