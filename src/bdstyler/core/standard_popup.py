"""The standard pop-up menu of a title: a bar at the bottom of the picture, with a button for each
of its sound tracks, of its subtitles and of its chapters.

A pop-up menu (:attr:`~bdstyler.models.title.Title.popup`) can be drawn like any menu, button by
button; what nearly everyone wants of one is always the same, and is made here from the title:

* a row for the **sound**, when the title has more than one track to choose from;
* a row for the **subtitles**, "none" first, when it has any;
* a row for the **chapters**, by their numbers, when it has more than one;
* a last row with **"main menu"**, when the disc has one, and **"close"**. The first is not a
  luxury: many remotes have one key for both menus, and it opens the pop-up menu during a movie.

The tracks are those of the disc, by their numbers on it: one that is not checked, or that the disc
cannot take, has no button.

The bar has the colors of a player, dark and translucent, over any movie; the button selected has
the color that the main menu of the disc gives to its own. A row too long for the picture goes on
with a second line. The picture and the format have room for a dozen lines of them: a title that
would need more has no button for its last chapters, then for the last tracks of its longest row —
the keys of the remote go through all of them. The arrows follow the rows: left and right go
through one row, up and down go to the nearest button of the line above or below, and from the
first line to the last one ("main menu" is one key away from the button selected first). The result
is a menu as any other: every button can be edited afterwards, and making it again starts from the
title as it is then.

No Qt here: the Android application makes the same.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from bdstyler.bdmv.plan import (
    MAX_SUBTITLE_TRACKS,
    SubtitleSource,
    audio_plan_for,
    subtitle_source_for,
)
from bdstyler.bdmv.popup_stream import MAX_GROUPS
from bdstyler.core.languages import UNDETERMINED, language_label
from bdstyler.core.menu_scaling import apply_menu_changes, scaling_changes
from bdstyler.core.palette import DARK_TEXT, popup_accent, text_on
from bdstyler.i18n import tr
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    ButtonStyle,
    FontStyle,
    Menu,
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

__all__ = ["MAX_CHAPTERS", "standard_popup"]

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

_FAMILY = "Arial"
#: Above and below the foot of its letters, a line of that font takes this much of its size.
_ASCENT, _DESCENT = 0.905, 0.212
_PANEL = "#0B1220D9"
_MUTED = "#B8C4D6FF"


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
    menu.default_button_id = menu.buttons()[0].id
    apply_menu_changes(menu, scaling_changes(menu, project.disc.video_format.menu_resolution))
    return menu


# --------------------------------------------------------------------------- #
# What it offers
# --------------------------------------------------------------------------- #
def _rows(project: Project, title: Title) -> list[_Row]:
    rows: list[_Row] = []
    sounds = [track for track in title.audio_tracks if track.enabled]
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
    last = [_Entry(tr("Fermer"), ())]
    if project.main_menu() is not None:
        last.insert(0, _Entry(tr("Menu principal"), (Action(kind=ActionKind.JUMP_MENU),)))
    rows.append(_Row("", tuple(last)))
    return rows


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
        wide = round(len(entry.label) * _FONT * _LETTER) + _SIDES
        width = _NUMBER if entry.label.isdecimal() else min(wide, right - left)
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


def _same(action: Action) -> Action:
    return Action(
        kind=action.kind,
        title_id=action.title_id,
        menu_id=action.menu_id,
        chapter_number=action.chapter_number,
        stream_number=action.stream_number,
    )
