"""The thumbnail buttons of the qualification disc made with ``--thumbnails`` (since 2.2.0), and the
judge of what the written menus hold of them.

A disc whose buttons show a picture of a video, as release 2.2.0 lets the project choose
(``Button.thumbnail_title_id``): **none of it was tried on a player yet**. The disc is the plain
one, and five of its buttons show a video instead of the play sign:

1. the four buttons of the "Chapitres" menu show **the movie one second after the start of their
   chapter**. The picture of the movie is the test pattern with the title, the chapter and the time
   burned in, and, in this variant, a **band across the middle** whose color is the chapter's
   (:data:`BAND_COLOURS`): a button is only a strip of the picture (604 × 63 pixels of a 1920 × 1080
   picture, the middle of it, covered), and the strips of two instants of the plain test pattern
   look alike;
2. the "Bonus" button of the main menu shows **the bonus five seconds in**: the color bars.

The picture is burned in the *background* of the menu (a picture encoded as video: its colors are
not those of the movie, :data:`TOLERANCE`) and the same area of the three pictures of the button is
transparent, so that it shows through (a hole); the border of each state stays around it. The
"Retour au menu" button of the "Chapitres" menu and the five other buttons of the main menu show
none: they are plain boxes, to tell them from the others. A button that shows a video and has no
frame keeps the play sign, which a disc of this tool cannot show: the compilation refuses a button
whose video cannot be read, a frame that ffmpeg cannot cut cannot be provoked on purpose on files
that it reads, and a button too small to hold a frame (under 18 × 9 pixels in the default look)
has no room for a sign that a person could judge. Such a button has, as before 2.2.0, opaque
pictures, the play sign and no hole (its label may be drawn smaller), and the unit tests have that
case (``core.thumbnails``, ``core.thumbnail_area``, and the disc whose frames all failed, byte for
byte the disc compiled without pictures).

The judge reads **the first picture of the clip of each of the two menus** and **the pictures that
the stream of the page holds** (``bdstyler.diagnostics``: code of its own, sharing nothing with
the writer), and compares them with what the formulas below say: the box of each button, in the
background, with the picture of its video at its instant (cut by the tool straight from the video
with ffmpeg, not with the code of the application), and the three pictures of each button, which
must be transparent over the box and nowhere else. Its thresholds sit beside it with the numbers
they were set from, written out here and not read from the writer or the renderers (a test pins
the box to the geometry of the application). A disc made without the option fails it, and a test
says so.

Pure data and arithmetic on bytes: neither Qt, nor a process, nor ``bdmvkit``.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from typing import Final, NamedTuple

from bdstyler.core.qualification_buttons import (
    BORDER_MAX,
    DEFAULT_BORDERS,
    DEFAULT_FILLS,
    MAX_ENTRIES,
    MAX_ID,
    Picture,
    gap,
)
from bdstyler.core.qualification_subtitles import Verdict
from bdstyler.models import (
    FPS_23_976,
    AudioMode,
    Button,
    EncodingMode,
    Project,
    VideoFormat,
)

__all__ = [
    "BAND_COLOURS",
    "BOX",
    "BOX_SIZE",
    "SIZE",
    "SPOTS",
    "Page",
    "Picture",
    "Pictures",
    "Placed",
    "Reading",
    "Spot",
    "Verdict",
    "configure",
    "instant_s",
    "judge",
]

#: The size of every button of the two menus (px).
SIZE: Final = (620, 110)
#: Where the picture of a button goes in it: left, top, right, bottom (the right and the bottom edge
#: are outside), the top 62 % of the content of a button of the default look, whose padding is 8
#: pixels, rounded as Qt does. Written out here, not read from ``core.thumbnail_area`` (a test pins
#: it to its ``thumbnail_layout``). A picture of that size is extracted and covers it.
BOX: Final = (8, 4, 612, 67)
BOX_SIZE: Final = (BOX[2] - BOX[0], BOX[3] - BOX[1])

#: The two videos of the disc, as :class:`Spot` names them.
FILM, BONUS = "film", "bonus"
#: The menus that hold the buttons, by their position in the project: the main menu (it has six
#: buttons, and the third, from 0, shows the bonus) and the "Chapitres" menu (five buttons).
MAIN, CHAPTERS = 0, 1
BUTTONS = {MAIN: 6, CHAPTERS: 5}
#: The seconds after the start of its chapter at which a button shows the movie (an instant inside
#: the chapter, whatever picture a player or ffmpeg takes), and the second of the bonus it shows.
AFTER_START_S, BONUS_S = 1, 5
#: The size of the text of the buttons that show a picture: they keep the room under it, 35 pixels.
LABEL_SIZE: Final = 28

#: The band across the middle of the picture of the movie, by chapter (red, green, blue, yellow):
#: ``BAND_ROWS`` of the 1080 rows, which hold the strip that a button shows (rows 440 to 640) with
#: room to spare. MEASURED between the strips of the four instants (a mean of 60 to 150 levels of
#: a channel); the plain test pattern gives 1.4 to 3.9.
BAND_COLOURS: Final = ((200, 50, 50), (50, 180, 70), (60, 90, 220), (230, 200, 50))
BAND_ROWS: Final = (400, 280)


class Spot(NamedTuple):
    """A button that shows a video: its menu, its place among the buttons of that menu (from 0), the
    video, and the chapter of the movie (from 1) whose start it follows."""

    menu: int
    button: int
    video: str
    chapter: int | None


SPOTS: Final = (
    *(Spot(CHAPTERS, number, FILM, number + 1) for number in range(4)),
    Spot(MAIN, 3, BONUS, None),
)


def instant_s(spot: Spot, film_chapters: Sequence[int]) -> int:
    """The second of its video that ``spot`` shows, the starts of the chapters of the movie
    (seconds) being ``film_chapters``."""
    if spot.chapter is None:
        return BONUS_S
    return film_chapters[spot.chapter - 1] + AFTER_START_S


def configure(project: Project) -> None:
    """Makes the five buttons of :data:`SPOTS` show their video and gives them the label that
    leaves the picture its room. ``ValueError`` if the project is not the plain disc of the tool
    (two titles, six buttons in the main menu, five in the "Chapitres" menu, each of the size of
    the picture's box), which these pictures are tried on alone.
    """
    disc = project.disc
    if (
        len(project.titles) != 2
        or len(project.menus) < 2
        or project.menus[MAIN].music is not None
        or disc.video_format is not VideoFormat.HD_1080
        or disc.frame_rate != FPS_23_976
        or disc.normalize_loudness
        or disc.subtitle_box
        or len(project.titles[0].subtitle_tracks) != 3
        or any(title.encoding is EncodingMode.REMUX for title in project.titles)
        or any(track.audio_mode is AudioMode.KEEP for track in project.titles[0].audio_tracks)
    ):
        raise ValueError(
            "a disc whose buttons show a video does not go with music, an interlaced source, a"
            " copy, a cadence, a kept sound, a loudness setting, a look of the subtitles, picture"
            " tracks, subtitle files or another video format: it is tried alone"
        )
    menus = {number: project.menus[number].buttons() for number in BUTTONS}
    if any(len(menus[number]) != count for number, count in BUTTONS.items()) or any(
        (button.rect.width, button.rect.height) != SIZE
        for found in menus.values()
        for button in found
    ):
        raise ValueError(
            f"a disc whose buttons show a video needs menus of {BUTTONS[MAIN]} and "
            f"{BUTTONS[CHAPTERS]} buttons of {SIZE[0]} × {SIZE[1]}"
        )
    film, bonus = project.titles
    starts = [chapter.time_ms // 1000 for chapter in film.chapters]
    if len(starts) < 4:
        raise ValueError("the movie needs the four chapters of the tool")
    for spot in SPOTS:
        button: Button = menus[spot.menu][spot.button]
        button.thumbnail_title_id = (film if spot.video == FILM else bonus).id
        button.thumbnail_time_ms = 1000 * instant_s(spot, starts)
        button.font = replace(button.font, size=LABEL_SIZE)


# --------------------------------------------------------------------------- #
# What is read of the menus
# --------------------------------------------------------------------------- #
Pictures = tuple[Picture, Picture, Picture]


class Placed(NamedTuple):
    """A button as the page of its menu says it: where its top left corner stands on the screen,
    and the pictures of its three states (normal, selected, activated)."""

    x: int
    y: int
    pictures: Pictures


@dataclass(frozen=True, slots=True)
class Page:
    """The first page of a menu: the first picture of its clip (``background``, 4 bytes a pixel,
    all opaque), its buttons in the order of the page, the most entries that a palette of the page
    defines and the highest entry that one defines."""

    background: Picture
    buttons: tuple[Placed, ...]
    entries: int
    highest: int


@dataclass(frozen=True, slots=True)
class Reading:
    """What the clips hold: the page of the main menu and the one of the "Chapitres" menu (as
    :data:`MAIN` and :data:`CHAPTERS` number them), and the picture that each of :data:`SPOTS`
    must show, cut from its video at its instant, of the size of :data:`BOX_SIZE`."""

    pages: tuple[Page, Page]
    expected: tuple[Picture, ...]


# --------------------------------------------------------------------------- #
# What the judge asks
# --------------------------------------------------------------------------- #
#: A picture is compared with another on a grid of cells, each one by the mean of its color: the
#: edges of a picture and of its text move with the encoding and with the fonts, the middle of a
#: cell does not.
GRID: Final = (16, 3)
#: How far (levels of a channel, the mean of the cells) the box of a button may be from its
#: picture. The background of the menu is encoded as video, and its colors are converted with a
#: matrix that the stream does not tell (``bdmvkit`` converts with BT.601 and tags BT.709), which
#: moves a saturated color by up to 25 levels. MEASURED on the quick disc of the tool: the five
#: boxes are 8.3 levels off at most (4.8 on average) from their own picture. A box that holds
#: another picture is 43 levels off at least (the nearest two pictures are 43.1 apart).
TOLERANCE: Final = 25.0
#: How much nearer to its own picture than to that of any other button the box of a button must
#: be (MEASURED: 32.5 levels at least, 42.6 on average), and how far apart two of the pictures
#: must be for that to mean anything (MEASURED: 43.1 levels between the two nearest, the red band
#: and the yellow one, 106.6 between the two farthest; the plain test pattern gives 1.4 to 3.9).
MARGIN: Final = 20.0
APART: Final = 30.0
#: The corner of the box, where the rounded border of a state that has a thick one comes in
#: (a border of 4 pixels and a radius of 12 leave the box its corners square, 8 pixels at most).
CORNER: Final = 8
#: The least opacity of a pixel that is not in a hole: the fill of the state at its most
#: transparent is 204 (``#1F2937CC``), the text and the border are more opaque.
OPAQUE_MIN: Final = 200
#: Where the left edge is read: the rows of a button, away from the corners and from the text.
EDGE_ROWS: Final = (20, 50)

Box = tuple[int, int, int, int]


def _placed(reading: Reading, spot: Spot) -> Placed:
    return reading.pages[spot.menu].buttons[spot.button]


def _box_at(button: Placed) -> Box:
    return (
        button.x + BOX[0],
        button.y + BOX[1],
        button.x + BOX[2],
        button.y + BOX[3],
    )


def _plain_buttons(reading: Reading) -> Iterator[tuple[Spot, Placed]]:
    shown = {(spot.menu, spot.button) for spot in SPOTS}
    for menu, count in BUTTONS.items():
        for number in range(count):
            if (menu, number) not in shown:
                yield Spot(menu, number, "", None), reading.pages[menu].buttons[number]


def means(picture: Picture, box: Box) -> list[tuple[float, float, float]]:
    """The mean color of each cell of the grid laid over ``box`` of ``picture``."""
    left, top, right, bottom = box
    columns, rows = GRID
    cells = []
    for row, column in itertools.product(range(rows), range(columns)):
        x0, x1 = (
            left + (right - left) * column // columns,
            left + (right - left) * (column + 1) // columns,
        )
        y0, y1 = top + (bottom - top) * row // rows, top + (bottom - top) * (row + 1) // rows
        sums = [0, 0, 0]
        for y in range(y0, y1):
            line = picture.rgba[(y * picture.width + x0) * 4 : (y * picture.width + x1) * 4]
            for channel in range(3):
                sums[channel] += sum(line[channel::4])
        pixels = (x1 - x0) * (y1 - y0)
        cells.append((sums[0] / pixels, sums[1] / pixels, sums[2] / pixels))
    return cells


def distance(
    first: Sequence[tuple[float, float, float]], second: Sequence[tuple[float, float, float]]
) -> float:
    """The mean difference of a channel between two lists of cells."""
    total = sum(
        abs(a - b)
        for one, other in zip(first, second, strict=True)
        for a, b in zip(one, other, strict=True)
    )
    return total / (3 * len(first))


def _counted(reading: Reading) -> Verdict:
    sizes = {
        (picture.width, picture.height)
        for page in reading.pages
        for button in page.buttons
        for picture in button.pictures
    }
    counts = {menu: len(reading.pages[menu].buttons) for menu in BUTTONS}
    whole = {(page.background.width, page.background.height) for page in reading.pages}
    wanted = {(picture.width, picture.height) for picture in reading.expected}
    return Verdict(
        f"menus: {BUTTONS[MAIN]} and {BUTTONS[CHAPTERS]} buttons of three pictures of "
        f"{SIZE[0]} × {SIZE[1]}, {len(SPOTS)} pictures of video of {BOX_SIZE[0]} × {BOX_SIZE[1]}",
        counts == BUTTONS
        and sizes == {SIZE}
        and wanted == {BOX_SIZE}
        and len(reading.expected) == len(SPOTS)
        and len(whole) == 1,
        f"{counts[MAIN]} and {counts[CHAPTERS]} buttons, sizes {sorted(sizes)}, "
        f"{len(reading.expected)} pictures {sorted(wanted)}, backgrounds {sorted(whole)}",
    )


def _distances(reading: Reading) -> list[list[float]]:
    """Row ``i``: how far the box of the button of spot ``i`` is from the picture of each spot."""
    wanted = [means(picture, (0, 0, *BOX_SIZE)) for picture in reading.expected]
    rows = []
    for spot in SPOTS:
        found = means(reading.pages[spot.menu].background, _box_at(_placed(reading, spot)))
        rows.append([distance(found, other) for other in wanted])
    return rows


def _apart(reading: Reading) -> Verdict:
    cells = [means(picture, (0, 0, *BOX_SIZE)) for picture in reading.expected]
    pairs = [distance(a, b) for a, b in itertools.combinations(cells, 2)]
    return Verdict(
        f"the {len(SPOTS)} pictures of video are told apart: at least {APART:g} levels between "
        "any two",
        min(pairs) >= APART,
        f"{min(pairs):.1f} levels between the two nearest, {max(pairs):.1f} between the two "
        "farthest",
    )


def _shown(near: list[list[float]]) -> Verdict:
    own = [row[number] for number, row in enumerate(near)]
    return Verdict(
        f"menus: the box of each button holds the picture of its video at its instant, within "
        f"{TOLERANCE:g} levels",
        max(own) <= TOLERANCE,
        f"up to {max(own):.1f} levels off, {sum(own) / len(own):.1f} on average",
    )


def _not_another(near: list[list[float]]) -> Verdict:
    margins = [
        min(far - row[number] for other, far in enumerate(row) if other != number)
        for number, row in enumerate(near)
    ]
    return Verdict(
        f"menus: and not the picture of another button, {MARGIN:g} levels nearer to its own",
        min(margins) >= MARGIN,
        f"{min(margins):.1f} levels nearer at least, {sum(margins) / len(margins):.1f} on average",
    )


Span = tuple[int, int, int]


def _alphas(picture: Picture, span: Span) -> bytes:
    """The opacity of the pixels of the span ``(y, x0, x1)`` of ``picture``."""
    y, x0, x1 = span
    return picture.rgba[(y * picture.width + x0) * 4 + 3 : (y * picture.width + x1) * 4 : 4]


def _inside(box: Box) -> Iterator[Span]:
    """The rows of ``box`` but its four corners, as spans ``(y, x0, x1)``."""
    left, top, right, bottom = box
    for y in range(top, bottom):
        near_edge = y < top + CORNER or y >= bottom - CORNER
        yield (y, left + CORNER, right - CORNER) if near_edge else (y, left, right)


def _around(box: Box) -> Iterator[Span]:
    """The pixels that touch ``box`` from outside, but its corners: what is not part of the hole."""
    left, top, right, bottom = box
    yield top - 1, left + CORNER, right - CORNER
    yield bottom, left + CORNER, right - CORNER
    for y in range(top + CORNER, bottom - CORNER):
        yield y, left - 1, left
        yield y, right, right + 1


def _not_opaque(shown: bytes) -> int:
    return sum(opacity < OPAQUE_MIN for opacity in shown) if min(shown) < OPAQUE_MIN else 0


def _holes(reading: Reading) -> Verdict:
    """The three pictures of each button of a spot: clear over its box, opaque round it."""
    opaque = leaks = 0
    for spot in SPOTS:
        for picture in _placed(reading, spot).pictures:
            for span in _inside(BOX):
                shown = _alphas(picture, span)
                opaque += len(shown) - shown.count(0)
            leaks += sum(_not_opaque(_alphas(picture, span)) for span in _around(BOX))
    return Verdict(
        "menus: the three pictures of each button are clear over the box of its video, and "
        "opaque all round it (the hole is the box)",
        opaque == 0 and leaks == 0,
        f"{opaque} pixels not clear in the boxes, {leaks} not opaque next to them",
    )


def _borders(reading: Reading) -> Verdict:
    """The left edge of each picture of a spot: the border's color over its width, then the fill."""
    gaps, thick = [], 0
    for spot in SPOTS:
        for state, picture in enumerate(_placed(reading, spot).pictures):
            color, width = DEFAULT_BORDERS[state]
            ring, fill = _rgba(color), _rgba(DEFAULT_FILLS[state])
            rows = range(*EDGE_ROWS)
            for y in rows:
                gaps.append(gap((_pixel(picture, x, y), ring) for x in range(width)))
                thick += gap([(_pixel(picture, width, y), fill)]).maximum > BORDER_MAX
    worst = max(found.maximum for found in gaps)
    return Verdict(
        f"menus: the border of each state is round the video, of its color (within {BORDER_MAX} "
        "levels) and of its width",
        worst <= BORDER_MAX and not thick,
        f"up to {worst} levels off, {thick} rows where the fill does not follow it",
    )


def _plain(reading: Reading) -> Verdict:
    """The buttons that show nothing have no hole: their pictures are opaque over the box."""
    holes = 0
    for _, button in _plain_buttons(reading):
        for picture in button.pictures:
            holes += sum(
                _not_opaque(_alphas(picture, (y, BOX[0], BOX[2]))) for y in range(BOX[1], BOX[3])
            )
    return Verdict(
        "menus: the buttons that show no video are plain boxes, with no hole",
        holes == 0,
        f"{holes} pixels not opaque in the places of the boxes",
    )


def _palette(reading: Reading) -> Verdict:
    entries = max(page.entries for page in reading.pages)
    highest = max(page.highest for page in reading.pages)
    return Verdict(
        f"menus: palettes of at most {MAX_ENTRIES} entries, the entry 255 left alone (the video "
        "is in the background, not in the palette)",
        entries <= MAX_ENTRIES and highest <= MAX_ID,
        f"up to {entries} entries, the highest being {highest}",
    )


def _rgba(text: str) -> tuple[int, int, int, int]:
    return int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16), int(text[7:9], 16)


def _pixel(picture: Picture, x: int, y: int) -> bytes:
    start = (y * picture.width + x) * 4
    return picture.rgba[start : start + 4]


def judge(reading: Reading) -> list[Verdict]:
    """Every check of the thumbnails of the two menus. ``reading`` is what the clips hold; the
    batch of the tool and the warnings of the compilation are the tool's to check.
    """
    counted = _counted(reading)
    if not counted.ok:
        return [counted]
    near = _distances(reading)
    return [
        counted,
        _apart(reading),
        _shown(near),
        _not_another(near),
        _holes(reading),
        _borders(reading),
        _plain(reading),
        _palette(reading),
    ]
