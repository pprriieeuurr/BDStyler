"""The picture buttons of the qualification disc made with ``--image-buttons`` (since 2.1.0), and
the judge of what the written menu holds of them.

A disc whose main menu shows pictures on its buttons, as release 2.1.0 lets the project choose
(``ButtonStyle.image_path``, ``StateStyle.image_path``): **none of it was tried on a player yet**.
The six buttons of the main menu keep their text and their actions (the checklist A to F applies
as it is) and get a look each, the pictures being made by the tool with the formulas below (no file
is shipped):

1. **a picture for each state**: three flat checkerboards of other colours, one at rest, one when
   the remote selects the button, one while it is pressed;
2. **one picture for the three states**: diagonal stripes, which only the border of each state
   (another colour and another width) tells apart: the highlight of a shared picture;
3. **a picture with transparent parts on a plate**: bars of a logo, in front of the fill of the
   state, which is opaque here and shows through;
4. **a smooth picture of many colours**: about 64,000 colours that no 254 can hold, shared by
   the three states (the palette of the page is shared by every picture of it, without dithering:
   bands are expected);
5. **a picture that is not there**: the file does not exist, the button is burned as a plain box
   (its fill, its border, its text) and the compilation says so;
6. a button with **no picture**, as every button was: the plain box, to tell it from the fifth.

The judge reads **the pictures that the written stream holds**, laid over black and over white as
a viewer would see them: ``bdstyler.diagnostics.ig_pictures`` (code of its own, sharing nothing
with the writer) decodes each state of each button, and this module compares two bands of every
picture with what the formulas below say they must show. The text of a button stands in the middle
of it and the fonts differ from one machine to the next: only the bands above and below it are
judged, away from the border and from the rounded corners (:data:`ROWS`, :data:`COLUMNS`). Its
thresholds sit beside it with the numbers they were set from, written out here and not read from
the writer or the renderers (a test pins the fills and the borders to those of the default look).
A disc made without the pictures fails it, and a test says so.

Pure data and arithmetic on bytes: neither Qt, nor a process, nor ``bdmvkit``.
"""

from __future__ import annotations

import itertools
import math
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import Final, NamedTuple

from bdstyler.core.qualification_subtitles import Verdict
from bdstyler.models import (
    FPS_23_976,
    AudioMode,
    ButtonState,
    ButtonStyle,
    EncodingMode,
    Project,
    VideoFormat,
)

__all__ = [
    "ABSENT",
    "LOOKS",
    "PICTURES",
    "SIZE",
    "Look",
    "Picture",
    "Reading",
    "Verdict",
    "art",
    "configure",
    "judge",
    "render",
    "style",
]

#: The size of the buttons of the main menu (px) and of every picture made for them: a picture of
#: the size of its button is not scaled, cropped or padded, whatever the fit.
SIZE: Final = (620, 110)
WIDTH, HEIGHT = SIZE
RGBA = tuple[int, int, int, int]

# --------------------------------------------------------------------------- #
# The pictures
# --------------------------------------------------------------------------- #
NORMAL, SELECTED, ACTIVATED = "image-normal.png", "image-selected.png", "image-activated.png"
SHARED, LOGO, SMOOTH = "image-shared.png", "image-logo.png", "image-smooth.png"
#: The picture of the fifth button: a name that the tool never writes.
ABSENT: Final = "image-absent.png"
#: The files that the tool writes, in this order.
PICTURES: Final = (NORMAL, SELECTED, ACTIVATED, SHARED, LOGO, SMOOTH)

#: The colors of the checkerboard of each state, in order of cells: cool, green, warm.
CELLS: Final = {
    NORMAL: ((30, 64, 175), (100, 116, 139), (14, 116, 144), (30, 41, 59)),
    SELECTED: ((21, 128, 61), (132, 204, 22), (13, 148, 136), (4, 120, 87)),
    ACTIVATED: ((194, 65, 12), (249, 115, 22), (220, 38, 38), (253, 186, 116)),
}
#: Side of a cell of the checkerboards, and of the stripes of the shared picture (px).
CELL = 20
STRIPES: Final = ((124, 58, 237), (236, 72, 153), (14, 165, 233), (16, 185, 129))
#: The bars of the logo: 40 px of color, 40 px of nothing, the colors changing every 80 px.
BARS: Final = ((254, 240, 138), (125, 211, 252))
BAR = 40


def _checkerboard(name: str) -> Callable[[int, int], RGBA]:
    colours = CELLS[name]

    def pixel(x: int, y: int) -> RGBA:
        red, green, blue = colours[(x // CELL + y // CELL) % len(colours)]
        return red, green, blue, 255

    return pixel


def _stripes(x: int, y: int) -> RGBA:
    red, green, blue = STRIPES[((x + y) // CELL) % len(STRIPES)]
    return red, green, blue, 255


def _logo(x: int, y: int) -> RGBA:
    if (x // BAR) % 2:
        return 0, 0, 0, 0
    red, green, blue = BARS[(x // (2 * BAR)) % len(BARS)]
    return red, green, blue, 255


def _smooth(x: int, y: int) -> RGBA:
    """Colors that change slowly, as the sky of a photograph does: three waves, none of them a
    straight gradient, about 64,000 different colors on 620 × 110 pixels."""
    return (
        round(128 + 120 * math.sin(x / 70 + 1)),
        round(128 + 120 * math.sin(y / 30 + x / 210 + 2)),
        round(128 + 120 * math.sin((x + 2 * y) / 90 - 1)),
        255,
    )


_ARTS: Final[dict[str, Callable[[int, int], RGBA]]] = {
    NORMAL: _checkerboard(NORMAL),
    SELECTED: _checkerboard(SELECTED),
    ACTIVATED: _checkerboard(ACTIVATED),
    SHARED: _stripes,
    LOGO: _logo,
    SMOOTH: _smooth,
}


def art(name: str, x: int, y: int) -> RGBA:
    """The pixel (red, green, blue, opacity) of the picture ``name`` at (``x``, ``y``). ``KeyError``
    for a name that is not one of :data:`PICTURES`."""
    return _ARTS[name](x, y)


def render(name: str) -> bytes:
    """The whole picture ``name``: 4 bytes a pixel, the opacity last, rows from the top."""
    pixel = _ARTS[name]
    return b"".join(bytes(pixel(x, y)) for y in range(HEIGHT) for x in range(WIDTH))


# --------------------------------------------------------------------------- #
# The six looks
# --------------------------------------------------------------------------- #
#: The fill and the border (color, width) of the three states of a button, as ``ButtonStyle()``
#: has them (a test pins them), and the opaque plates of the third button.
DEFAULT_FILLS: Final = ("#1F2937CC", "#2563EBE6", "#F59E0BF2")
DEFAULT_BORDERS: Final = (("#4B5563FF", 2), ("#FBBF24FF", 4), ("#FFFFFFFF", 4))
PLATES: Final = ("#334155FF", "#0F766EFF", "#B45309FF")
#: The border of the second button: another color and another width in each state.
HIGHLIGHT: Final = (("#E2E8F0FF", 3), ("#FACC15FF", 8), ("#F43F5EFF", 8))
Pictured = tuple[str | None, str | None, str | None]


@dataclass(frozen=True, slots=True)
class Look:
    """How one button of the main menu is made: the picture that its three states share and the
    one of each state (``None``: none), the fill and the border of each state.
    """

    kind: str
    label: str
    shared: str | None = None
    own: Pictured = (None, None, None)
    fills: tuple[str, str, str] = DEFAULT_FILLS
    borders: tuple[tuple[str, int], ...] = DEFAULT_BORDERS

    def picture(self, state: int) -> str | None:
        """The file that state ``state`` (0 normal, 1 selected, 2 activated) names."""
        return self.own[state] or self.shared

    def drawn(self, state: int) -> str | None:
        """The picture that state ``state`` shows: the one it names, if the tool makes it."""
        name = self.picture(state)
        return name if name in _ARTS else None


#: The numbers (0-based) of the buttons in the menu, by the look they are given.
PER_STATE_BUTTON, SHARED_BUTTON, PLATE_BUTTON, SMOOTH_BUTTON, MISSING_BUTTON, PLAIN_BUTTON = range(
    6
)

LOOKS: Final = (
    Look("a picture for each state", "Lire le film", own=(NORMAL, SELECTED, ACTIVATED)),
    Look(
        "one picture for the three states",
        "Film en VO sous-titrée",
        shared=SHARED,
        borders=HIGHLIGHT,
    ),
    Look("a picture with transparent parts on a plate", "Chapitres", shared=LOGO, fills=PLATES),
    Look("a smooth picture of many colors", "Bonus", shared=SMOOTH),
    Look("a picture that is not there", "Bonus sans sous-titres", shared=ABSENT),
    Look("no picture", "Langues (essais)"),
)


def style(look: Look, folder: Path) -> ButtonStyle:
    """The style of a button of ``look``, its pictures in ``folder``."""
    made = ButtonStyle()
    for number, state in enumerate(ButtonState):
        current = made.for_state(state)
        color, width = look.borders[number]
        name = look.own[number]
        replaced = replace(
            current,
            fill=look.fills[number],
            border_color=color,
            border_width=width,
            image_path=folder / name if name else None,
        )
        setattr(made, state.value, replaced)
    made.image_path = folder / look.shared if look.shared else None
    return made


def configure(project: Project, folder: Path | None) -> None:
    """Gives the six buttons of the main menu their look, the pictures being in ``folder``.
    ``ValueError`` if there is no folder, if the main menu is not the plain one of the tool (six
    buttons of the size of the pictures, with the texts of :data:`LOOKS`), or if the project is
    not the plain disc, which these pictures are tried on alone.
    """
    if folder is None:
        raise ValueError("image_buttons needs the folder of the pictures that the tool makes")
    disc = project.disc
    film = project.titles[0]
    if (
        len(project.titles) != 2
        or project.menus[0].music is not None
        or disc.video_format is not VideoFormat.HD_1080
        or disc.frame_rate != FPS_23_976
        or disc.normalize_loudness
        or disc.subtitle_box
        or len(film.subtitle_tracks) != 3
        or any(title.encoding is EncodingMode.REMUX for title in project.titles)
        or any(track.audio_mode is AudioMode.KEEP for track in film.audio_tracks)
    ):
        raise ValueError(
            "a disc with pictures on its buttons does not go with music, an interlaced source, a"
            " copy, a cadence, a kept sound, a loudness setting, a look of the subtitles, picture"
            " tracks, subtitle files or another video format: it is tried alone"
        )
    buttons = project.menus[0].buttons()
    if [button.label for button in buttons] != [look.label for look in LOOKS] or any(
        (button.rect.width, button.rect.height) != SIZE for button in buttons
    ):
        raise ValueError(
            "the pictures need a main menu of six buttons of "
            f"{WIDTH} × {HEIGHT} that say " + ", ".join(look.label for look in LOOKS)
        )
    for button, look in zip(buttons, LOOKS, strict=True):
        button.style = style(look, folder)


# --------------------------------------------------------------------------- #
# What is read of the page
# --------------------------------------------------------------------------- #
class Picture(NamedTuple):
    """One decoded picture: its size and its pixels (4 bytes each, not premultiplied)."""

    width: int
    height: int
    rgba: bytes


@dataclass(frozen=True, slots=True)
class Reading:
    """What is read of the main menu: the pictures of each button in its three states, in the
    order of the buttons; the most entries that a palette of the page defines and the highest
    entry that one defines.
    """

    buttons: tuple[tuple[Picture, Picture, Picture], ...]
    entries: int
    highest: int


# --------------------------------------------------------------------------- #
# What the judge asks
# --------------------------------------------------------------------------- #
#: The text of a button stands in its middle: MEASURED on the disc of the tool with the fonts of the
#: machine that made it and with DejaVu alone (those of the CI), its pixels are in the rows 40 to
#: 75 of the 110 of a button, and it is as long as the font makes it. Only a band above it and a
#: band below it are judged (rows 8 to 23 and 86 to 101), away from the border (8 px at most) and
#: from the rounded corners (12 px): columns 24 to 595.
ROWS: Final = (*range(8, 24), *range(86, 102))
COLUMNS: Final = (24, 596)
BACKGROUNDS: Final = ((0, 0, 0), (255, 255, 255))
#: How far (levels of a channel, over black and over white) a flat picture may be from what it
#: must show. MEASURED on the disc of the tool (the whole run, and the draft run with the fonts of
#: the CI): 1 level at most, 0.25 to 0.67 on average, the rounding of the colors to the YCbCr of
#: the palette. A picture one pixel off, a swapped state or a plain box are far beyond 4 (the tests
#: of the judge move each of them).
FLAT_MAX: Final = 4
#: The same for the colors of a border, which are few pixels of the page and which the palette
#: sharing may merge into an entry near them: MEASURED 5 levels on the border of the second button
#: in its normal state (``#E2E8F0`` became the ``#E5E7EB`` of the text).
BORDER_MAX: Final = 8
#: The smooth picture, which no 254 entries hold: the mean of the differences over every channel of
#: every pixel compared, and the worst of them. MEASURED on the disc of the tool: 6.96 and 36,
#: the same in the whole run and in the draft run with the fonts of the CI.
SMOOTH_MEAN, SMOOTH_MAX = 12.0, 64
#: The different colors that the smooth picture keeps in the page (the 254 entries are shared with
#: the flat pictures and the text): MEASURED 110 in the bands that are judged (the picture has about
#: 64,000); a picture reduced to a few flat bands, which a mean of 12 would accept, has far fewer.
MANY_COLOURS: Final = 32
#: The corner of a button lies outside its rounded outline: the opacity of its first pixel.
CORNER_OPACITY: Final = 8
#: A palette defines at most 255 entries, the highest being the 254th: the entry 255 is left alone
#: (MEASURED on the disc of the tool: 255 entries, the highest being 254).
MAX_ENTRIES, MAX_ID = 255, 254
#: Where the border is read: the left edge, from this row to this one, away from the corners.
EDGE_ROWS: Final = (40, 70)


def _rgba(text: str) -> RGBA:
    """The color of ``#RRGGBBAA``."""
    return int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16), int(text[7:9], 16)


def _over(front: Sequence[int], back: Sequence[int]) -> tuple[int, int, int]:
    """``front`` (red, green, blue, opacity) laid over the opaque ``back`` (red, green, blue)."""
    alpha = front[3]
    return (
        round((back[0] * (255 - alpha) + front[0] * alpha) / 255),
        round((back[1] * (255 - alpha) + front[1] * alpha) / 255),
        round((back[2] * (255 - alpha) + front[2] * alpha) / 255),
    )


def _stacked(front: RGBA, back: RGBA) -> RGBA:
    """``front`` laid over ``back`` (neither premultiplied)."""
    if front[3] == 255 or back[3] == 0:
        return front
    if front[3] == 0:
        return back
    alpha = front[3] + back[3] * (255 - front[3]) / 255
    red, green, blue = (
        round((f * front[3] + b * back[3] * (255 - front[3]) / 255) / alpha)
        for f, b in zip(front[:3], back[:3], strict=True)
    )
    return red, green, blue, round(alpha)


@cache
def _art_rows(name: str) -> tuple[tuple[RGBA, ...], ...]:
    """The judged rows of the picture ``name``: their pixels from :data:`COLUMNS`."""
    pixel = _ARTS[name]
    return tuple(tuple(pixel(x, y) for x in range(*COLUMNS)) for y in ROWS)


@cache
def expected(look: Look, state: int) -> tuple[tuple[RGBA, ...], ...]:
    """What the judged rows of a button of ``look`` in state ``state`` must show: its picture in
    front of its fill, or its fill alone when it shows no picture."""
    fill = _rgba(look.fills[state])
    name = look.drawn(state)
    if name is None:
        return tuple(tuple(fill for _ in range(*COLUMNS)) for _ in ROWS)
    return tuple(tuple(_stacked(top, fill) for top in row) for row in _art_rows(name))


class Gap(NamedTuple):
    """How far what is shown is from what it must be, over both backgrounds: the worst difference
    of a channel and the mean over the channels of every pixel."""

    maximum: int
    mean: float


def gap(pairs: Iterable[tuple[Sequence[int], Sequence[int]]]) -> Gap:
    """The :class:`Gap` of each shown pixel (red, green, blue, opacity) from the pixel it must be,
    both laid over black and over white. No pair: no gap."""
    counted = Counter((tuple(shown), tuple(wanted)) for shown, wanted in pairs)
    worst = total = 0
    for (shown, wanted), times in counted.items():
        if shown == wanted:
            continue
        for background in BACKGROUNDS:
            gaps = [
                abs(a - b)
                for a, b in zip(_over(shown, background), _over(wanted, background), strict=True)
            ]
            worst = max(worst, *gaps)
            total += times * sum(gaps)
    pixels = counted.total()
    return Gap(worst, total / (6 * pixels) if pixels else 0.0)


def _pixel(picture: Picture, x: int, y: int) -> bytes:
    start = (y * picture.width + x) * 4
    return picture.rgba[start : start + 4]


def _band(picture: Picture, wanted: tuple[tuple[RGBA, ...], ...]) -> Gap:
    """The gap of the judged rows of ``picture`` from ``wanted``."""
    pairs: list[tuple[bytes, Sequence[int]]] = []
    for row, line in zip(ROWS, wanted, strict=True):
        shown = [_pixel(picture, x, row) for x in range(*COLUMNS)]
        pairs += zip(shown, line, strict=True)
    return gap(pairs)


def _worst(gaps: Sequence[Gap]) -> Gap:
    return Gap(max(g.maximum for g in gaps), max(g.mean for g in gaps))


def _flat(reading: Reading, numbers: Sequence[int], what: str) -> Verdict:
    """The pictures of the buttons ``numbers`` (0-based, three states each), judged flat."""
    gaps = [
        _band(reading.buttons[number][state], expected(LOOKS[number], state))
        for number in numbers
        for state in range(3)
    ]
    worst = _worst(gaps)
    named = ", ".join(f"button {number + 1}" for number in numbers)
    return Verdict(
        f"main menu: {what} ({named}), within {FLAT_MAX} levels of what each state must show",
        worst.maximum <= FLAT_MAX,
        f"up to {worst.maximum} levels off, {worst.mean:.2f} on average",
    )


def _counted(reading: Reading) -> Verdict:
    sizes = {(picture.width, picture.height) for states in reading.buttons for picture in states}
    return Verdict(
        f"main menu: {len(LOOKS)} buttons of three pictures of {WIDTH} × {HEIGHT}, as the "
        "project asks",
        len(reading.buttons) == len(LOOKS) and sizes == {SIZE},
        f"{len(reading.buttons)} buttons, sizes {sorted(sizes)}",
    )


def _smooth_check(reading: Reading) -> Verdict:
    pictures = reading.buttons[SMOOTH_BUTTON]
    worst = _worst([_band(pictures[s], expected(LOOKS[SMOOTH_BUTTON], s)) for s in range(3)])
    colours = len(
        {_pixel(picture, x, y) for picture in pictures for y in ROWS for x in range(*COLUMNS)}
    )
    return Verdict(
        f"main menu: a smooth picture of many colors (button {SMOOTH_BUTTON + 1}) within "
        f"{SMOOTH_MEAN:g} levels on average and {SMOOTH_MAX} at most, more than {MANY_COLOURS} "
        "colors kept",
        worst.mean <= SMOOTH_MEAN and worst.maximum <= SMOOTH_MAX and colours > MANY_COLOURS,
        f"up to {worst.maximum} levels off, {worst.mean:.2f} on average, {colours} colors",
    )


def _borders(reading: Reading) -> Verdict:
    """The left edge of every picture: the border's color over its width, then not the border."""
    gaps, thick = [], 0
    for number, look in enumerate(LOOKS):
        for state in range(3):
            color, width = look.borders[state]
            wanted = _rgba(color)
            picture = reading.buttons[number][state]
            rows = range(*EDGE_ROWS)
            gaps.append(gap((_pixel(picture, x, y), wanted) for y in rows for x in range(width)))
            beyond = [_pixel(picture, width, y) for y in rows]
            # the pixel after the border is the picture's or the fill's, not one more of the border
            if (
                sum(gap([(shown, wanted)]).maximum <= BORDER_MAX for shown in beyond)
                > len(beyond) // 2
            ):
                thick += 1
    worst = _worst(gaps)
    return Verdict(
        "main menu: the border of each state is drawn over the picture, of its color (within "
        f"{BORDER_MAX} levels) and of its width (the six buttons)",
        worst.maximum <= BORDER_MAX and not thick,
        f"up to {worst.maximum} levels off, {worst.mean:.2f} on average, {thick} too thick",
    )


def _corners(reading: Reading) -> Verdict:
    opacities = [
        _pixel(picture, x, y)[3]
        for states in reading.buttons
        for picture in states
        for x, y in itertools.product((0, picture.width - 1), (0, picture.height - 1))
    ]
    return Verdict(
        "main menu: the four corners of every picture are clear (a picture does not stick out of "
        "the rounded corner of its button)",
        max(opacities) <= CORNER_OPACITY,
        f"the most opaque corner pixel: {max(opacities)}",
    )


def _palette(reading: Reading) -> Verdict:
    return Verdict(
        f"main menu: palettes of at most {MAX_ENTRIES} entries, the entry 255 left alone",
        reading.entries <= MAX_ENTRIES and reading.highest <= MAX_ID,
        f"up to {reading.entries} entries, the highest being {reading.highest}",
    )


def judge(reading: Reading) -> list[Verdict]:
    """Every check of the pictures of the six buttons of the main menu. ``reading`` is what the
    clip holds; the warning of the compilation about the missing picture is the tool's to check.
    """
    counted = _counted(reading)
    if not counted.ok:
        return [counted]
    return [
        counted,
        _flat(reading, [PER_STATE_BUTTON], LOOKS[PER_STATE_BUTTON].kind),
        _flat(reading, [SHARED_BUTTON], LOOKS[SHARED_BUTTON].kind),
        _flat(reading, [PLATE_BUTTON], LOOKS[PLATE_BUTTON].kind),
        _smooth_check(reading),
        _flat(
            reading, [MISSING_BUTTON, PLAIN_BUTTON], "the buttons with no picture are plain boxes"
        ),
        _borders(reading),
        _corners(reading),
        _palette(reading),
    ]
