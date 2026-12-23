"""The interactive graphics (IG) stream of a pop-up menu: its buttons and what lies around them.

A menu of the disc is a clip of its own: its background is a video, and its IG stream only carries
its buttons. A pop-up menu has no background but the movie, so that everything it shows goes into
its IG stream — and a player only draws buttons:

* a **button** has its three pictures, drawn over what is behind it in the menu (a panel, say),
  the neighbors that the arrows lead to and the commands that it runs;
* **what lies around the buttons** — the panel, the captions — is cut into **parts**
  (:func:`parts_around`): buttons that show one picture, run nothing and that no arrow leads to.
  The pictures of two buttons may not overlap (each is a "button overlap group" of its own), hence
  the cut: a part never goes under a button;
* a button that has more to do once it has sent the movie elsewhere has a **relay**. A set-top
  player leaves the commands of a button at the one that goes to a chapter, as at the one that
  closes the menu: what follows either is not run (:class:`Program`). The relay is a second button
  of the same group, in the same place and with the same pictures, that runs by itself as soon as it
  is selected. The first one enables it, which selects it and leaves the commands going on, then
  jumps; the relay does the rest once the movie is there. It enables the first one again before, for
  the group to be as it was when the menu opens next.

  This is how the guide of an authoring program for studios closes a menu after a jump (Scenarist BD
  User Guide, 2009, appendices C and E); a patent application of Sony gives the same, first button
  enabled again included (US 2008/0134097, figures 28 to 31).

  libbluray, hence VLC, goes on after the jump. It would come to the relay too, unless a key or the
  mouse had selected another button in between, which is easy while the movie is paused: the menu
  then stayed on the screen, without its button. So the first button also does the rest, after its
  jump, where a set-top player never comes.

The stream is **preloaded**: the player reads it whole, from a clip of its own, before the movie
starts (:mod:`bdstyler.bdmv.popup_clip`), so that the menu is there wherever the movie is played
from and whatever jumps are made in it. Its composition says so (``stream_model`` 1), and says that
it waits for the pop-up key of the remote (``user_interface_model`` 1). Both make its layout differ
from that of a menu, which ``bdmvkit.igs`` writes: a preloaded composition does not have the two
time-outs of a multiplexed one.

All the pictures share the palette of the page, 254 colors at most, as those of a menu do
(:mod:`bdstyler.bdmv.menu_palette`). The segments carry the times of the decoder model, as the
subtitles that BDStyler writes do (:mod:`bdstyler.bdmv.pgs`), at the rates of the decoder of the
menus, half those of the subtitles: the composition and the palette are decoded first, then the
objects one after the other, and the menu can be shown once they are all there and the plane is
drawn.

Everything here is computed from bytes: no file, no Qt.
"""

from __future__ import annotations

import struct
import sys
from array import array
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from bdstyler.bdmv.menu_palette import MAX_COLORS, share_palette
from bdstyler.bdmv.pgs import rle, ycrcb
from bdstyler.i18n import tr
from bdstyler.models import Rect

__all__ = [
    "MAX_GROUPS",
    "MIN_SIZE",
    "Part",
    "PopupButton",
    "PopupError",
    "PopupPage",
    "PopupPictures",
    "Program",
    "Segment",
    "page_of",
    "parts_around",
    "places_left_empty",
    "segments",
]

#: Types of the segments: composition, palette, object, end.
ICS, PDS, ODS, END = 0x18, 0x14, 0x15, 0x80
#: What a page may hold: its number of button overlap groups is one byte.
MAX_GROUPS = 255
#: The decoded objects of a page all stay in the memory of the player: 16 MiB, as far as is known
#: (the figure that those who read discs give; the specification is not public).
MAX_DECODED = 16 * 1024 * 1024
#: The largest payload of a segment: with its 3 bytes and the 13 of the times and of the header of
#: its PES packet, the length of that packet still fits in 16 bits (as for the subtitles).
_MAX_SEGMENT = 0xFFEF
#: The least width and height of an object, the minimum of some decoders (as for the subtitles).
MIN_SIZE = 8
#: What is lost where nothing can be cut.
_NOWHERE = sys.maxsize
#: Rows without anything visible that cut a part in two: they would only take memory.
_EMPTY_ROWS = 16
#: The rates of the decoder model of the menus, in pixels (bytes) per second: an object is decoded
#: at 64 Mb/s, the plane is drawn at 128 Mb/s.
_DECODING_RATE = 8_000_000
_DRAWING_RATE = 16_000_000
_CLOCK = 90_000
_NO_NUMBER = 0xFFFF
_NO_SOUND = 0xFF
#: In the byte that follows the number key of a button: it runs by itself once it is selected.
_BY_ITSELF = 0x80
#: "Enable button": 1 operand, a command of the player (0x31), immediate (0x80), option 4.
_ENABLE_BUTTON = 0x31800004


class PopupError(ValueError):
    """A pop-up menu that cannot be written; the message is for the user."""


@dataclass(frozen=True, slots=True, kw_only=True)
class PopupButton:
    """A button of the menu. The pictures are RGBA (straight alpha), of the size of ``rect``;
    ``neighbors``: the buttons that the up, down, left and right keys lead to, by their identifier
    (``None``: the key does nothing).
    """

    id: str
    rect: Rect
    normal: bytes
    selected: bytes
    activated: bytes
    neighbors: tuple[str | None, str | None, str | None, str | None] = (None, None, None, None)


@dataclass(frozen=True, slots=True)
class Part:
    """A piece of what the menu shows around its buttons: where, and its RGBA picture."""

    rect: Rect
    picture: bytes


@dataclass(frozen=True, slots=True)
class PopupPictures:
    """What the menu shows: its frame, its buttons and the parts around them."""

    size: tuple[int, int]
    default: str  # identifier of the button selected as the menu opens
    buttons: tuple[PopupButton, ...]
    parts: tuple[Part, ...] = ()


@dataclass(frozen=True, slots=True)
class Program:
    """What a button runs, as navigation commands of 12 bytes: ``commands`` when it is pressed, then
    ``after``, once the last one of them has sent the movie elsewhere in its PlayList.

    They are apart because a set-top player leaves the commands of a button at such a jump: what is
    written after it in the same button is not run. It is given to its relay as well.
    """

    commands: tuple[bytes, ...] = ()
    after: tuple[bytes, ...] = ()


@dataclass(frozen=True, slots=True)
class Segment:
    """A segment of the stream: its type, its payload and the times at which it is decoded and
    takes effect (90 kHz, from the start of the decoding).
    """

    kind: int
    payload: bytes
    pts: int
    dts: int


@dataclass(frozen=True, slots=True)
class PopupPage:
    """A menu ready to be written, but for the commands of its buttons: they change from one
    PlayList to another (:mod:`bdstyler.bdmv.popup`), its pictures do not.
    """

    pictures: PopupPictures
    palette: bytes  # payload of the segment
    objects: tuple[bytes, ...]  # coded, in the order of their numbers
    sizes: tuple[tuple[int, int], ...]  # width and height of each object


# --------------------------------------------------------------------------- #
# What lies around the buttons
# --------------------------------------------------------------------------- #
def parts_around(panel: bytes, size: tuple[int, int], buttons: Sequence[Rect]) -> list[Part]:
    """``panel`` — an RGBA picture as large as the frame, transparent where the movie is seen — cut
    into parts that never go under ``buttons``, each cropped to what is visible in it.

    A place less than 8 pixels wide or high (:func:`places_left_empty`) stays empty: no decoder is
    asked for an object that small.
    """
    width, height = size
    if len(panel) != width * height * 4:
        raise ValueError(f"the panel is not a picture of {width} x {height}")
    opacity = panel[3::4]
    places = _joined(_free_places(Rect(0, 0, width, height), buttons))
    found = [part for place in places for part in _visible_parts(opacity, width, place)]
    found.sort(key=lambda rect: (rect.y, rect.x))
    return [Part(rect, _cropped(panel, width, rect)) for rect in found]


def places_left_empty(size: tuple[int, int], buttons: Sequence[Rect]) -> list[Rect]:
    """The places around ``buttons`` where :func:`parts_around` cuts nothing, less than 8 pixels
    wide or high: whatever a menu shows there, the disc shows the movie. They are between two
    buttons that nearly touch, beside those of two rows that are close and not aligned, or between
    a button and the edge of the picture.
    """
    places = _joined(_free_places(Rect(0, 0, *size), buttons))
    return [place for place in places if min(place.width, place.height) < MIN_SIZE]


def _free_places(frame: Rect, buttons: Sequence[Rect]) -> list[Rect]:
    """``frame`` cut into the places that no button takes: it is cut in two, from side to side or
    else from top to bottom, wherever the least is lost, then each half is, until nothing but
    buttons is left.
    """
    places: list[Rect] = []
    areas = [frame]
    while areas:
        area = areas.pop()
        inside = [rect for rect in buttons if rect.intersects(area)]
        if not inside:
            places.append(area)
            continue
        across, y = _cut(area.y, area.bottom, [(r.y, r.bottom, r.width) for r in inside])
        down, x = _NOWHERE, 0
        if across:
            down, x = _cut(area.x, area.right, [(r.x, r.right, r.height) for r in inside])
        if across == down == _NOWHERE:
            places += _bands(area, inside)
        elif across <= down:
            areas.append(Rect(area.x, area.y, area.width, y - area.y))
            areas.append(Rect(area.x, y, area.width, area.bottom - y))
        else:
            areas.append(Rect(area.x, area.y, x - area.x, area.height))
            areas.append(Rect(x, area.y, area.right - x, area.height))
    return places


def _cut(start: int, end: int, taken: Sequence[tuple[int, int, int]]) -> tuple[int, int]:
    """Where to cut an area that goes from ``start`` to ``end`` without crossing any of its
    buttons, each given by where it starts, where it ends and how long its side along the cut is:
    the pixels that are lost there (``_NOWHERE``: there is no such cut), and the place.

    Nothing is lost along the edges of the buttons, nor 8 pixels away from them. Between a button
    and a cut that is nearer, nothing could be drawn, and the movie would show through the panel:
    two buttons side by side of which one is 3 pixels lower are not cut along the higher one. A
    cut that loses something is only made to part some buttons from the others: around them, there
    will be others that lose nothing.
    """
    best = (_NOWHERE, 0)
    edges = {edge for first, last, _ in taken for edge in (first, last)}
    for step in (0, -MIN_SIZE, MIN_SIZE):
        for line in sorted(edge + step for edge in edges):
            if not start + MIN_SIZE <= line <= end - MIN_SIZE:
                continue
            gaps = [(max(first - line, line - last), length) for first, last, length in taken]
            if min(gaps)[0] < 0:
                continue  # it would cross a button
            lost = sum(gap * length for gap, length in gaps if gap < MIN_SIZE)
            if not lost:
                return 0, line
            before = sum(last <= line for _, last, _ in taken)
            if lost < best[0] and 0 < before < len(taken):
                best = (lost, line)
    return best


def _bands(area: Rect, buttons: Sequence[Rect]) -> list[Rect]:
    """The places of an area that cannot be cut from one side to the other (buttons laid like the
    sails of a windmill): it is cut into bands at the top and at the bottom of every button and, in
    each band, between the buttons.
    """
    edges = {y for rect in buttons for y in (rect.y, rect.bottom) if area.y < y < area.bottom}
    places: list[Rect] = []
    for top, bottom in pairwise(sorted({area.y, area.bottom, *edges})):
        left = area.x
        for rect in sorted(buttons, key=lambda rect: rect.x):
            if rect.y < bottom and rect.bottom > top:
                if rect.x > left:
                    places.append(Rect(left, top, rect.x - left, bottom - top))
                left = max(left, rect.right)
        if left < area.right:
            places.append(Rect(left, top, area.right - left, bottom - top))
    return places


def _joined(places: Sequence[Rect]) -> list[Rect]:
    """``places``, those that follow each other in the same columns made one."""
    joined: list[Rect] = []
    for place in sorted(places, key=lambda rect: (rect.x, rect.width, rect.y)):
        above = joined[-1] if joined else None
        if above and (above.x, above.width, above.bottom) == (place.x, place.width, place.y):
            joined[-1] = Rect(place.x, above.y, place.width, above.height + place.height)
        else:
            joined.append(place)
    return joined


def _visible_parts(opacity: bytes, width: int, place: Rect) -> list[Rect]:
    """What is visible in ``place``: boxes one below the other, cut where enough rows are empty."""
    if place.width < MIN_SIZE or place.height < MIN_SIZE:
        return []
    boxes: list[Rect] = []
    first = last = -1  # the rows of the box being made
    left = right = 0
    for y in range(place.y, place.bottom + 1):
        row = opacity[y * width + place.x : y * width + place.right] if y < place.bottom else b""
        visible = row.lstrip(b"\0")
        if visible:
            start = len(row) - len(visible)
            end = len(row.rstrip(b"\0"))
            if first < 0:
                first, left, right = y, start, end
            last, left, right = y, min(left, start), max(right, end)
        elif first >= 0 and (y - last > _EMPTY_ROWS or y == place.bottom):
            box = Rect(place.x + left, first, right - left, last + 1 - first)
            boxes.append(_grown(box, place))
            first = -1
    return boxes


def _grown(box: Rect, place: Rect) -> Rect:
    """``box`` made at least 8 pixels wide and high, inside ``place``."""
    width, height = max(box.width, MIN_SIZE), max(box.height, MIN_SIZE)
    x = min(box.x, place.right - width)
    y = min(box.y, place.bottom - height)
    return Rect(x, y, width, height)


def _cropped(picture: bytes, width: int, rect: Rect) -> bytes:
    """The pixels of ``rect`` in an RGBA picture ``width`` pixels wide."""
    line = rect.width * 4
    starts = range((rect.y * width + rect.x) * 4, (rect.bottom * width + rect.x) * 4, width * 4)
    return b"".join(picture[start : start + line] for start in starts)


# --------------------------------------------------------------------------- #
# The objects and their palette
# --------------------------------------------------------------------------- #
def page_of(pictures: PopupPictures) -> PopupPage:
    """The pictures of the menu coded as the objects of a page: three for each button (normal,
    selected, activated), then one for each part. Raises :class:`PopupError` when the format does
    not allow the menu.
    """
    if not pictures.buttons:
        raise PopupError(tr("un menu pop-up a besoin d'au moins un bouton"))
    groups = len(pictures.buttons) + len(pictures.parts)
    if groups > MAX_GROUPS:
        raise PopupError(
            tr(
                "trop de boutons et d'éléments : {count} morceaux à afficher, {most} au plus "
                "(rapprochez les éléments, ou retirez-en)"
            ).format(count=groups, most=MAX_GROUPS)
        )
    frame = Rect(0, 0, *pictures.size)
    drawn: list[tuple[Rect, bytes]] = []
    for button in pictures.buttons:
        drawn += [(button.rect, p) for p in (button.normal, button.selected, button.activated)]
    drawn += [(part.rect, part.picture) for part in pictures.parts]
    for rect, picture in drawn:
        if not frame.contains(rect):
            raise ValueError(f"{rect} is not inside the frame of {frame.width} x {frame.height}")
        if len(picture) != rect.width * rect.height * 4:
            raise ValueError(f"a picture of the menu is not {rect.width} x {rect.height}")
    if sum(rect.width * rect.height for rect, _ in drawn) > MAX_DECODED:
        raise PopupError(
            tr(
                "ses images sont trop grandes pour la mémoire d'une platine : {most} millions de "
                "pixels au plus, en comptant les trois états de chaque bouton"
            ).format(most=MAX_DECODED // 1_000_000)
        )
    palette, indexed = _indexed([picture for _, picture in drawn])
    sizes = tuple((rect.width, rect.height) for rect, _ in drawn)
    objects = tuple(rle(pixels, *size) for pixels, size in zip(indexed, sizes, strict=True))
    return PopupPage(pictures, palette, objects, sizes)


def _indexed(pictures: Sequence[bytes]) -> tuple[bytes, list[bytes]]:
    """The payload of the palette that the pictures share, and the pictures in its entries: the
    entry 0 is what is transparent, the colors are numbered from 1, the most frequent first.
    """
    counts: Counter[int] = Counter()
    shared = share_palette(pictures, MAX_COLORS)
    pixels = [memoryview(picture).cast("I") for picture in shared]
    for each in pixels:
        counts.update(each)
    colors = {color: color.to_bytes(4, sys.byteorder) for color in counts}
    visible = [color for color in counts if colors[color][3]]
    visible.sort(key=lambda color: (-counts[color], colors[color]))
    entries = dict.fromkeys(counts, 0) | {color: k for k, color in enumerate(visible, 1)}
    table = bytes([0, 0, 0, 16, 128, 128, 0])  # palette 0, version 0; the transparent entry
    for entry, color in enumerate(visible, 1):
        red, green, blue, alpha = colors[color]
        table += bytes([entry, *ycrcb((red, green, blue)), alpha])
    return table, [array("B", map(entries.__getitem__, each)).tobytes() for each in pixels]


# --------------------------------------------------------------------------- #
# The segments
# --------------------------------------------------------------------------- #
def segments(page: PopupPage, programs: Mapping[str, Program], frame_rate: int) -> list[Segment]:
    """The stream of the menu, its buttons running ``programs`` (by the identifier of the button);
    ``frame_rate``: the code of the rate of the movie that it is shown over.
    """
    composition = _composition(page, programs, frame_rate)
    if len(composition) > _MAX_SEGMENT:
        raise PopupError(tr("trop de boutons pour un menu pop-up"))
    clock = 0
    coded: list[Segment] = []
    for number, (data, (width, height)) in enumerate(zip(page.objects, page.sizes, strict=True)):
        decoded = clock + -(-_CLOCK * width * height // _DECODING_RATE)
        content = (len(data) + 4).to_bytes(3, "big") + struct.pack(">HH", width, height) + data
        room = _MAX_SEGMENT - 4
        chunks = [content[at : at + room] for at in range(0, len(content), room)]
        for position, chunk in enumerate(chunks):
            last = position == len(chunks) - 1
            flags = (0x80 if position == 0 else 0) | (0x40 if last else 0)
            head = struct.pack(">HBB", number, 0, flags)  # its number, version 0
            coded.append(Segment(ODS, head + chunk, decoded if last else clock, clock))
        clock = decoded
    drawn = sum(width * height for width, height in page.sizes)
    plane = page.pictures.size[0] * page.pictures.size[1]
    shown = clock + -(-_CLOCK * (plane + min(drawn, plane)) // _DRAWING_RATE)
    return [
        Segment(ICS, composition, shown, 0),
        Segment(PDS, page.palette, 0, 0),
        *coded,
        Segment(END, b"", clock, clock),
    ]


def _composition(page: PopupPage, programs: Mapping[str, Program], frame_rate: int) -> bytes:
    """The payload of the interactive composition segment: one page, a group for each button (with
    its relay, if it needs one) and each part, preloaded, waiting for the pop-up key, without any
    time-out.
    """
    pictures = page.pictures
    numbers = {button.id: number for number, button in enumerate(pictures.buttons)}
    default = numbers[pictures.default]
    groups = b""
    relay = len(pictures.buttons) + len(pictures.parts)  # they are numbered after all the others
    for number, button in enumerate(pictures.buttons):
        moves = [numbers[to] if to is not None else number for to in button.neighbors]
        states = (3 * number, 3 * number + 1, 3 * number + 2)
        program = programs[button.id]
        run, others = list(program.commands), []
        if program.after:
            rest = [_enable(number), *program.after]
            # a set-top player leaves the button at its jump, libbluray goes on with the rest
            run[-1:] = [_enable(relay), run[-1], *rest]
            # an arrow that leads nowhere names the button that it leaves, never one of its group
            own = [relay if to == number else to for to in moves]
            others = [_button(relay, _NO_NUMBER, button.rect, own, states, rest, by_itself=True)]
            relay += 1
        # the number keys of the remote choose the buttons, in their order, from 1
        groups += _group(
            number, _button(number, number + 1, button.rect, moves, states, run), *others
        )
    first_part = 3 * len(pictures.buttons)
    for position, part in enumerate(pictures.parts):
        # No key leads to a part. A software player may still select it with the mouse: every
        # arrow then goes back to the default button.
        states = (first_part + position,) * 3
        number = len(pictures.buttons) + position
        alone = _button(number, _NO_NUMBER, part.rect, [default] * 4, states, [])
        groups += _group(number, alone)
    body = struct.pack(">BB8s2s2sB", 0, 0, b"", b"", b"", 0)  # page 0, no mask, no effect
    body += struct.pack(">HH", default, _NO_NUMBER)  # selected first; none activated
    body += struct.pack(">BB", 0, len(pictures.buttons) + len(pictures.parts)) + groups
    # stream model 1 (preloaded) and interface model 1 (pop-up); no user time-out; one page
    interactive = b"\xc0" + bytes(3) + b"\x01" + body
    width, height = pictures.size
    head = struct.pack(">HHB", width, height, frame_rate << 4)
    head += struct.pack(">HB", 0, 0x80)  # composition 0, which starts an epoch
    return head + b"\xc0" + len(interactive).to_bytes(3, "big") + interactive


def _group(number: int, *buttons: bytes) -> bytes:
    """A button overlap group: a player shows one of its buttons at a time, first ``number``."""
    return struct.pack(">HB", number, len(buttons)) + b"".join(buttons)


def _button(
    number: int,
    digit: int,
    rect: Rect,
    moves: Sequence[int],
    states: Sequence[int],
    commands: Sequence[bytes],
    *,
    by_itself: bool = False,
) -> bytes:
    """A button of a group; ``by_itself``: it runs its commands as soon as it is selected."""
    if any(len(command) != 12 for command in commands):
        raise ValueError("a navigation command is 12 bytes")
    normal, selected, activated = states
    flags = _BY_ITSELF if by_itself else 0
    button = struct.pack(">HHBHH4H", number, digit, flags, rect.x, rect.y, *moves)
    button += struct.pack(">HHB", normal, normal, 0)
    button += struct.pack(">BHHB", _NO_SOUND, selected, selected, 0)
    button += struct.pack(">BHH", _NO_SOUND, activated, activated)
    return button + struct.pack(">H", len(commands)) + b"".join(commands)


def _enable(number: int) -> bytes:
    """The command that shows and selects the button ``number`` of a group in place of the one that
    runs it: this one goes on with its commands, unlike what a jump or the end of the menu does.
    """
    return struct.pack(">III", _ENABLE_BUTTON, number, 0)
