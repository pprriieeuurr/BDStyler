"""PGS subtitle stream ("Presentation Graphics", ``.sup`` file) from images of text.

The PGS stream is the Blu-ray subtitle format: a sequence of "display sets", each made of
timestamped segments (90 kHz) — composition (PCS), window (WDS), palette (PDS), run-length
encoded image object (ODS), end (END). ffmpeg copies it as is into the clip (``-c:s copy``), each
segment of the ``.sup`` in its own PES packet, with the timestamps the ``.sup`` gives it.

Our writer, independent of ``bdmvkit``'s (which the tests use as a judge, along with ffmpeg's
decoder):

* **one screen = one epoch**: at its start, an "epoch start" composition defines window,
  palette and object; at its end, an empty composition clears the window — unless the next
  screen starts less than :data:`MIN_GAP_S` later: it then directly replaces the previous one,
  without flicker and without two compositions too close together for a player's decoder;
* **palette**: 16 blends between the outline color and the text color × 15 opacities, plus
  transparent (241 entries out of 256), derived from the red channel (light = text, dark =
  outline) and from the opacity of the image rendered in white outlined with black; colors in
  "studio" BT.709 YCbCr;
* **object** cropped to its visible pixels, at least 8 × 8 pixels (the minimum of some
  decoders); object split into segments short enough for each to fit in a **bounded** PES
  packet (see :data:`_MAX_SEGMENT`);
* **timestamps** following the Blu-ray decoder model, like tsMuxeR and BDSup2Sub: each segment
  carries the instant it must be decoded at (DTS) and the instant its effect must be ready
  (PTS). A screen is decoded from ``PTS − (plane clearing + window transfer)`` — 64.8 ms to
  clear a 1920 × 1080 plane at 256 Mb/s, more if the object, decoded at 128 Mb/s, takes
  longer —; palette at this DTS, object ready after its decoding, window one transfer before
  the composition (PCS), presented at the planned instant; a clearing is decoded one transfer
  (+ 1 ms) before its own. The DTS strictly increase, as ffmpeg requires, and are 0 only at
  the opening (ffmpeg reads 0 as "not set"). Without DTS — all segments at the display
  instant, disc 2 —, a set-top player showed the French subtitles from no. 4 on only as a
  flash; this is the presumed cause (docs/QUALIFICATION.md, C9);
* **forced**: a track marked as forced has the forced flag (0x40 of the flags byte, the one that
  also says "cropped" with 0x80) on the object of every composition that shows a picture, and
  only there; without it, the byte is 0 as it has always been (``write_pgs(..., forced=True)``,
  EXPERIMENTAL: no player was tried);
* **opening**: an empty composition at 0 s opens the stream — ffmpeg brings each input back to
  0: without it, all the subtitles would be shifted earlier by the time of the first one —;
  the PCS "frame rate" field is ``0x10``, the value common tools write whatever the frame rate.

A PGS track that comes from a video is not drawn here, but it is written the same way:
:func:`rewrite_pgs` reads its ``.sup`` (extracted by ffmpeg), keeps every composition, palette and
object as they are, and gives each segment the timestamps of the decoder model, the objects split
into bounded segments. Copied straight from a Matroska file, such a track reached the disc with a
whole display set in each PES packet and no DTS: a set-top player showed nothing of it
(docs/QUALIFICATION.md, C11 on a Panasonic DP-UB150).

Pixel-by-pixel computations go through ``bytes.translate`` and big integers: C speed, without
any dependency.

A picture that has colors of its own (the subtitles of a DVD or a TV recording, converted at
compile time) is not made of white letters: ``bdmv/pgs_bitmap.py`` quantizes it to a palette of
its own and writes it with the segments, the timestamps and the run-length coding of this module
(the names listed under "Used by pgs_bitmap" below); nothing in this module depends on it.
"""

from __future__ import annotations

import re
import struct
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from bdstyler.bdmv.pgs_offset import TICKS_PER_MS, is_opening, screens_shown, shift_sets
from bdstyler.i18n import tr
from bdstyler.subtitles import Picture

__all__ = [
    "MIN_GAP_S",
    "VISIBLE_FROM",
    "Display",
    "PgsError",
    "PgsStats",
    "Segment",
    "VisibleBox",
    "clear_window",
    "first_time",
    "opening",
    "padded",
    "palette",
    "quantize",
    "rle",
    "show_coded",
    "stamp",
    "ticks",
    "visible_box",
    "write_pgs",
    "ycrcb",
]

#: Minimum gap (s) between two compositions: a player's decoder needs about five frames to
#: prepare the next one.
MIN_GAP_S = 0.2
_PCS, _WDS, _PDS, _ODS, _END = 0x16, 0x17, 0x14, 0x15, 0x80
_EPOCH_START, _NORMAL = 0x80, 0x00
#: The flag of a composition object that says the picture is a "forced" subtitle (``forced_on_flag``
#: of the standard, 0x80 of the same byte being the cropping): only the objects of a track the user
#: marked as forced carry it (since 1.5.0, EXPERIMENTAL: never tried on a player).
_FORCED = 0x40
_FRAME_RATE = 0x10
_MIX = 16  # outline → text blends
_OPACITY = 15  # opacity levels
_MIN_SIZE = 8
#: Maximum payload of a segment (bytes after its type and length). ffmpeg puts each segment of a
#: ``.sup`` in its own PES packet, whose length (16 bits) counts 3 header bytes, 10 of PTS and
#: DTS, then the segment (3 + payload): 65,535 − 16 = 0xFFEF, the limit of BDSup2Sub. Beyond
#: that, ffmpeg writes a length of 0 ("unbounded"), which MPEG-2 reserves for video: this is how
#: a set-top player lost a 72 KiB subtitle, then the following ones (docs/QUALIFICATION.md, C9).
_MAX_SEGMENT = 0xFFEF
#: Rates of the PG decoder model, in (8-bit) pixels per second, those of tsMuxeR and BDSup2Sub:
#: composition — clearing of the plane at the start of an epoch, transfer of a window — at
#: 256 Mb/s, decoding of an object at 128 Mb/s.
_COMPOSITION_RATE = 32_000_000
_DECODING_RATE = 16_000_000
_MARGIN = 90  # 1 ms at 90 kHz: extra decoding lead for a clearing (tsMuxeR)
_VISIBLE_FROM = 8  # opacity (0–255) from which a pixel counts

_MIX_TABLE = bytes(min(_MIX - 1, value * _MIX // 256) for value in range(256))
_OPACITY_TABLE = bytes(min(_OPACITY - 1, value * _OPACITY // 256) for value in range(256))
_VISIBLE_TABLE = bytes(1 if value >= _VISIBLE_FROM else 0 for value in range(256))
_RUN = re.compile(rb"(.)\1*", re.S)


class PgsError(ValueError):
    """Data that cannot be written as PGS (image outside the frame, misordered screens…)."""


@dataclass(frozen=True, slots=True)
class Display:
    """A screen to display from ``start`` to ``end`` (seconds)."""

    start: float
    end: float
    picture: Picture


@dataclass(frozen=True, slots=True)
class PgsStats:
    displays: int  # screens written
    compositions: int  # compositions (displays and clearings, opening included)
    size_bytes: int
    #: Screens of a rewritten stream that its time offset took out of the video (0 without one).
    lost: int = 0


# --------------------------------------------------------------------------- #
# Colors and pixels
# --------------------------------------------------------------------------- #
def _rgb(color: str) -> tuple[int, int, int]:
    text = color.lstrip("#")
    if len(text) != 6:
        raise PgsError(tr("Couleur « {color} » : #RRGGBB attendu.").format(color=color))
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def _ycrcb(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """8-bit RGB → BT.709 (Y, Cr, Cb), "studio" range (16–235 / 16–240)."""
    red, green, blue = (channel / 255 for channel in rgb)
    luma = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    cb = (blue - luma) / 1.8556
    cr = (red - luma) / 1.5748
    return round(16 + 219 * luma), round(128 + 224 * cr), round(128 + 224 * cb)


def palette(fill: str, outline: str) -> list[tuple[int, int, int, int, int]]:
    """Entries (index, Y, Cr, Cb, opacity): 0 transparent, then ``1 + blend × 15 + opacity``."""
    text, edge = _rgb(fill), _rgb(outline)
    entries = [(0, 16, 128, 128, 0)]
    for mix in range(_MIX):
        t = mix / (_MIX - 1)
        rgb = (
            round(edge[0] + (text[0] - edge[0]) * t),
            round(edge[1] + (text[1] - edge[1]) * t),
            round(edge[2] + (text[2] - edge[2]) * t),
        )
        y, cr, cb = _ycrcb(rgb)
        for level in range(_OPACITY):
            alpha = round((level + 1) * 255 / _OPACITY)
            entries.append((1 + mix * _OPACITY + level, y, cr, cb, alpha))
    return entries


class VisibleBox(NamedTuple):
    """Where the visible pixels of a picture are: the opacity and the visibility (1 or 0) of
    every pixel, row-major, then the first and last row and column that hold a visible pixel.
    """

    alpha: bytes
    visible: bytes
    top: int
    bottom: int
    left: int
    right: int


def visible_box(picture: Picture) -> VisibleBox | None:
    """The box of the pixels of ``picture`` that count (opacity of at least ``_VISIBLE_FROM``),
    or ``None`` if there is none. Raises :class:`PgsError` if the pixels do not fit the size.
    """
    width, height = picture.width, picture.height
    if len(picture.rgba) != width * height * 4:
        raise PgsError(
            tr("Image incohérente : la taille des pixels ne correspond pas aux dimensions.")
        )
    alpha = picture.rgba[3::4]
    visible = alpha.translate(_VISIBLE_TABLE)
    first, last = visible.find(1), visible.rfind(1)
    if first < 0:
        return None
    top, bottom = first // width, last // width
    left, right = width, -1
    for row in range(top, bottom + 1):
        line = visible[row * width : (row + 1) * width]
        start, end = line.find(1), line.rfind(1)
        if start >= 0:
            left, right = min(left, start), max(right, end)
    return VisibleBox(alpha, visible, top, bottom, left, right)


def quantize(picture: Picture) -> tuple[bytes, int, int, int, int] | None:
    """RGBA image (white outlined with black) → (palette indexes, w, h, x, y), cropped to what
    is visible and placed in the image; ``None`` if nothing is visible.
    """
    box = visible_box(picture)
    if box is None:
        return None
    alpha, visible, top, bottom, left, right = box
    width = picture.width
    crop_w, crop_h = right - left + 1, bottom - top + 1
    red = picture.rgba[0::4]
    rows_mix, rows_opacity, rows_mask = [], [], []
    for row in range(top, bottom + 1):
        cut = slice(row * width + left, row * width + right + 1)
        rows_mix.append(red[cut].translate(_MIX_TABLE))
        rows_opacity.append(alpha[cut].translate(_OPACITY_TABLE))
        rows_mask.append(visible[cut])
    count = crop_w * crop_h
    # Per byte: 1 + blend × 15 + opacity ≤ 240 < 256, so no carry from one byte to the
    # next; the mask (0x00 or 0xFF per byte) resets to 0 (transparent) what is not visible.
    mix = int.from_bytes(b"".join(rows_mix), "big")
    opacity = int.from_bytes(b"".join(rows_opacity), "big")
    mask_bytes = b"".join(rows_mask)
    ones = int.from_bytes(mask_bytes, "big")  # 1 per visible pixel
    mask = int.from_bytes(mask_bytes.translate(bytes([0x00, 0xFF]) + bytes(254)), "big")
    indices = ((mix * _OPACITY + opacity + ones) & mask).to_bytes(count, "big")
    return _padded(indices, crop_w, crop_h, picture.x + left, picture.y + top)


def _padded(
    indices: bytes, width: int, height: int, x: int, y: int
) -> tuple[bytes, int, int, int, int]:
    """Pads an object that is too small with transparent pixels (right and bottom)."""
    if width >= _MIN_SIZE and height >= _MIN_SIZE:
        return indices, width, height, x, y
    new_w, new_h = max(width, _MIN_SIZE), max(height, _MIN_SIZE)
    rows = [
        indices[row * width : (row + 1) * width] + bytes(new_w - width) for row in range(height)
    ]
    rows += [bytes(new_w)] * (new_h - height)
    return b"".join(rows), new_w, new_h, x, y


def rle(indices: bytes, width: int, height: int) -> bytes:
    """PGS run-length encoding, line by line (0 = transparent, ``00 00`` at the end of a line)."""
    out = bytearray()
    for row in range(height):
        for match in _RUN.finditer(indices[row * width : (row + 1) * width]):
            color, length = match.group()[0], match.end() - match.start()
            while length:
                n = min(length, 0x3FFF)
                if color == 0:
                    out += bytes([0, n]) if n < 64 else bytes([0, 0x40 | n >> 8, n & 0xFF])
                elif n < 3:
                    out += bytes([color]) * n
                elif n < 64:
                    out += bytes([0, 0x80 | n, color])
                else:
                    out += bytes([0, 0xC0 | n >> 8, n & 0xFF, color])
                length -= n
        out += b"\x00\x00"
    return bytes(out)


# --------------------------------------------------------------------------- #
# Segments and timestamps
# --------------------------------------------------------------------------- #
_Segment = tuple[int, int, int, bytes]  # type, intended PTS and DTS (90 kHz), payload


def _duration(pixels: int, rate: int) -> int:
    """Duration (90 kHz ticks, rounded up) of processing ``pixels`` at rate ``rate``."""
    return -(-90_000 * pixels // rate)


def _segment(kind: int, pts: int, dts: int, payload: bytes) -> bytes:
    if len(payload) > _MAX_SEGMENT:
        raise PgsError(tr("Segment PGS trop long."))
    header = struct.pack(">IIBH", pts & 0xFFFFFFFF, dts & 0xFFFFFFFF, kind, len(payload))
    return b"PG" + header + payload


def _stamp(segments: Sequence[_Segment]) -> bytes:
    """Writes the segments with strictly increasing DTS — ffmpeg shifts by one tick, with a
    warning, a DTS that does not advance —: only the first one may be 0; a PTS is never earlier
    than its DTS. The segments of the same set, decoded at the same instant, are thus one tick
    (11 µs) apart; apart from the very first milliseconds, nothing else moves.
    """
    out, previous = bytearray(), -1
    for kind, pts, dts, payload in segments:
        previous = max(dts, previous + 1)
        out += _segment(kind, max(pts, previous), previous, payload)
    return bytes(out)


def _window(x: int, y: int, width: int, height: int) -> bytes:
    return struct.pack(">BBHHHH", 1, 0, x, y, width, height)  # one window, no. 0


def _composition(
    size: tuple[int, int],
    number: int,
    state: int,
    position: tuple[int, int] | None,
    forced: bool = False,
) -> bytes:
    """A composition: its objects (none for a clearing or the opening), each at ``position`` and
    flagged forced if ``forced``.
    """
    width, height = size
    objects = [position] if position is not None else []
    data = struct.pack(
        ">HHBHBBBB", width, height, _FRAME_RATE, number & 0xFFFF, state, 0, 0, len(objects)
    )
    flags = _FORCED if forced else 0  # never cropped
    for x, y in objects:
        data += struct.pack(">HBBHH", 0, 0, flags, x, y)  # object 0, window 0
    return data


def _show(
    pts: int,
    size: tuple[int, int],
    number: int,
    obj: tuple[bytes, int, int, int, int],
    entries: Sequence[tuple[int, int, int, int, int]],
    forced: bool = False,
) -> list[_Segment]:
    """Screen presented at ``pts`` (epoch start): decoded from ``start`` — clearing of the plane,
    or decoding of the object if that takes longer, then transfer of the window —, object ready
    (ODS, end) after its decoding, window presented one transfer before the composition.
    """
    indices, width, height, x, y = obj
    return _show_coded(
        pts, size, number, rle(indices, width, height), width, height, x, y, entries, forced
    )


def _show_coded(
    pts: int,
    size: tuple[int, int],
    number: int,
    coded: bytes,
    width: int,
    height: int,
    x: int,
    y: int,
    entries: Sequence[tuple[int, int, int, int, int]],
    forced: bool = False,
) -> list[_Segment]:
    """:func:`_show` for an object already run-length coded (``coded``, ``width`` × ``height``
    pixels at (``x``, ``y``)): the timing, the segments and the palette are the same.
    """
    plane = _duration(size[0] * size[1], _COMPOSITION_RATE)
    transfer = _duration(width * height, _COMPOSITION_RATE)
    decode = _duration(width * height, _DECODING_RATE)
    start = pts - max(plane, decode) - transfer
    ready = start + decode
    segments: list[_Segment] = [
        (_PCS, pts, start, _composition(size, number, _EPOCH_START, (x, y), forced)),
        (_WDS, pts - transfer, start, _window(x, y, width, height)),
        (_PDS, start, start, bytes([0, 0]) + b"".join(bytes(entry) for entry in entries)),
    ]
    data = (len(coded) + 4).to_bytes(3, "big") + struct.pack(">HH", width, height) + coded
    step = _MAX_SEGMENT - 4  # room left for the identifier, the version and the flag
    chunks = [data[offset : offset + step] for offset in range(0, len(data), step)]
    for k, chunk in enumerate(chunks):
        flags = (0x80 if k == 0 else 0) | (0x40 if k == len(chunks) - 1 else 0)
        segments.append((_ODS, ready, start, struct.pack(">HBB", 0, 0, flags) + chunk))
    segments.append((_END, ready, ready, b""))
    return segments


def _clear(
    pts: int, size: tuple[int, int], number: int, window: tuple[int, int, int, int]
) -> list[_Segment]:
    """Empty composition presented at ``pts``: clears ``window``, transferred just before."""
    transfer = _duration(window[2] * window[3], _COMPOSITION_RATE)
    start = pts - transfer - _MARGIN
    return [
        (_PCS, pts, start, _composition(size, number, _NORMAL, None)),
        (_WDS, pts - transfer, start, _window(*window)),
        (_END, pts - _MARGIN, pts - _MARGIN, b""),
    ]


def _opening(size: tuple[int, int]) -> list[_Segment]:
    """Empty composition at 0 s, epoch start without a window: opens the stream."""
    return [
        (_PCS, 0, 0, _composition(size, 0, _EPOCH_START, None)),
        (_WDS, 0, 0, b"\x00"),  # no window
        (_END, 0, 0, b""),
    ]


# --------------------------------------------------------------------------- #
# Writing
# --------------------------------------------------------------------------- #
def write_pgs(
    path: Path,
    displays: Sequence[Display],
    *,
    size: tuple[int, int] = (1920, 1080),
    fill: str = "#FFFFFF",
    outline: str = "#000000",
    forced: bool = False,
) -> PgsStats:
    """Writes the ``.sup`` stream of the screens ``displays`` (in order, without overlap).
    ``forced``: the object of every screen is flagged forced (the clearings have none); without
    it, not one byte differs from what this function has always written.
    """
    entries = palette(fill, outline)
    segments = _opening(size)
    number, compositions, written = 1, 1, 0
    previous_start: float | None = None
    for position, display in enumerate(displays):
        picture = display.picture
        if (
            picture.x < 0
            or picture.y < 0
            or (picture.x + picture.width > size[0] or picture.y + picture.height > size[1])
        ):
            raise PgsError(
                tr("Image hors du cadre {width}×{height} à {start:.3f} s.").format(
                    width=size[0], height=size[1], start=display.start
                )
            )
        if display.end <= display.start:
            raise PgsError(tr("Écran sans durée à {start:.3f} s.").format(start=display.start))
        if previous_start is not None and display.start < previous_start + MIN_GAP_S - 1e-9:
            raise PgsError(
                tr("Écrans trop rapprochés à {start:.3f} s.").format(start=display.start)
            )
        obj = quantize(picture)
        if obj is None:
            continue
        indices, width, height, x, y = obj
        x, y = min(x, size[0] - width), min(y, size[1] - height)  # padded object: within the frame
        placed = (indices, width, height, x, y)
        segments += _show(_pts(display.start), size, number, placed, entries, forced)
        number, compositions, written = number + 1, compositions + 1, written + 1
        previous_start = display.start
        following = displays[position + 1] if position + 1 < len(displays) else None
        if following is not None and following.start < display.end:
            raise PgsError(
                tr("Écrans qui se chevauchent à {start:.3f} s.").format(start=following.start)
            )
        if following is None or following.start - display.end >= MIN_GAP_S:
            segments += _clear(_pts(display.end), size, number, (x, y, width, height))
            number, compositions = number + 1, compositions + 1
    data = _stamp(segments)
    path.write_bytes(data)
    return PgsStats(displays=written, compositions=compositions, size_bytes=len(data))


def _pts(seconds: float) -> int:
    return round(seconds * 90_000)


# --------------------------------------------------------------------------- #
# Used by pgs_bitmap
# --------------------------------------------------------------------------- #
# The writer of pictures with colors of their own (``bdmv/pgs_bitmap.py``) assembles its stream
# from these: the same segments, timestamps and padding as the text path, not copies of them.
Segment = _Segment
VISIBLE_FROM = _VISIBLE_FROM
show_coded = _show_coded
clear_window = _clear
opening = _opening
stamp = _stamp
ticks = _pts
padded = _padded
ycrcb = _ycrcb


# --------------------------------------------------------------------------- #
# Rewriting an existing stream
# --------------------------------------------------------------------------- #
_HEADER = struct.Struct(">2sIIBH")  # "PG", PTS, DTS, type, length of the payload
_COMPOSITION_HEAD = 11  # bytes of a composition before its objects
_OBJECT_HEAD = 4  # identifier, version and flags of an ODS, before its data
_FIRST, _LAST = 0x80, 0x40  # flags of an ODS: first and last segment of its object
#: From there on, a time of a ``.sup`` is one before 0, which ffmpeg writes as 2**32 ticks minus
#: itself (:func:`~bdstyler.encoders.ffmpeg.pgs_extraction_command`): no disc plays 12 hours.
_BEFORE_ZERO = (1 << 32) - 3600 * 90_000


def _read(data: bytes) -> list[list[tuple[int, int, bytes]]]:
    """The display sets of a ``.sup``: (type, PTS, payload) of each segment, a set opened by its
    composition. What comes before the first composition belongs to no set and is dropped.
    """
    sets: list[list[tuple[int, int, bytes]]] = []
    position = 0
    while position < len(data):
        if position + _HEADER.size > len(data):
            raise PgsError(tr("Flux PGS tronqué."))
        magic, pts, _dts, kind, length = _HEADER.unpack_from(data, position)
        position += _HEADER.size
        payload = data[position : position + length]
        if magic != b"PG":
            raise PgsError(tr("Ce n'est pas un flux PGS."))
        if len(payload) != length:
            raise PgsError(tr("Flux PGS tronqué."))
        position += length
        if kind == _PCS:
            if len(payload) < _COMPOSITION_HEAD:
                raise PgsError(tr("Composition PGS illisible."))
            sets.append([])
        if sets:
            sets[-1].append((kind, pts, payload))
    return sets


def _signed_time(pts: int) -> int:
    """A time of a ``.sup`` with one before 0 as such (:data:`_BEFORE_ZERO`)."""
    return pts - (1 << 32) if pts >= _BEFORE_ZERO else pts


def _signed(segments: Sequence[tuple[int, int, bytes]]) -> list[tuple[int, int, bytes]]:
    """A display set of :func:`_read` with its times before 0 as such (:data:`_BEFORE_ZERO`)."""
    return [(kind, _signed_time(pts), payload) for kind, pts, payload in segments]


def first_time(source: Path) -> int | None:
    """The time (90 kHz ticks) of the first segment of the ``.sup`` file ``source``, below 0 for
    one before the zero of the command that extracted it: that of the first packet of the track.
    ``None``: the file holds none.
    """
    with source.open("rb") as stream:
        head = stream.read(_HEADER.size)
    if len(head) < _HEADER.size or not head.startswith(b"PG"):
        return None
    return _signed_time(_HEADER.unpack(head)[1])


def _objects(segments: Sequence[tuple[int, int, bytes]]) -> list[tuple[bytes, bytes]]:
    """(identifier and version, data) of each object of a display set, its segments joined."""
    found: list[tuple[bytes, bytearray]] = []
    for kind, _pts, payload in segments:
        if kind != _ODS:
            continue
        if len(payload) < _OBJECT_HEAD:
            raise PgsError(tr("Objet PGS illisible."))
        if payload[3] & _FIRST:
            found.append((payload[:3], bytearray()))
        elif not found:
            raise PgsError(tr("Objet PGS illisible."))
        found[-1][1].extend(payload[_OBJECT_HEAD:])
    if any(len(data) < 7 for _head, data in found):  # length, width and height
        raise PgsError(tr("Objet PGS illisible."))
    return [(head, bytes(data)) for head, data in found]


def _retimed(segments: Sequence[tuple[int, int, bytes]]) -> list[_Segment]:
    """A display set as it was read, with the timestamps of the decoder model: those of
    :func:`_show` if it brings objects, of :func:`_clear` otherwise. A set that starts an epoch,
    or from which a decoder may start (acquisition point), waits for the whole plane to be
    cleared; another one for its windows only. Each object is split again into bounded segments.
    """
    _kind, pts, composition = segments[0]
    width, height = struct.unpack_from(">HH", composition)
    state = composition[7]
    area = 0
    for kind, _pts, payload in segments:
        if kind == _WDS and payload:
            if len(payload) < 1 + 9 * payload[0]:
                raise PgsError(tr("Fenêtre PGS illisible."))
            for number in range(payload[0]):
                window_w, window_h = struct.unpack_from(">HH", payload, 6 + 9 * number)
                area += window_w * window_h
    transfer = _duration(area, _COMPOSITION_RATE)
    objects = _objects(segments)
    if objects:
        pixels = sum(
            int.from_bytes(data[3:5], "big") * int.from_bytes(data[5:7], "big")
            for _head, data in objects
        )
        decode = _duration(pixels, _DECODING_RATE)
        clearing = transfer if state == _NORMAL else _duration(width * height, _COMPOSITION_RATE)
        start = pts - max(clearing, decode) - transfer
        end = start + decode
    else:
        start = pts - transfer - _MARGIN
        end = pts - _MARGIN
    out: list[_Segment] = []
    waiting = iter(objects)
    for kind, _pts, payload in segments:
        if kind == _PCS:
            out.append((kind, pts, start, payload))
        elif kind == _WDS:
            out.append((kind, pts - transfer, start, payload))
        elif kind == _PDS:
            out.append((kind, start, start, payload))
        elif kind == _ODS:
            if not payload[3] & _FIRST:
                continue  # written with the first segment of its object
            head, data = next(waiting)
            step = _MAX_SEGMENT - _OBJECT_HEAD
            chunks = [data[offset : offset + step] for offset in range(0, len(data), step)]
            for k, chunk in enumerate(chunks):
                flags = (_FIRST if k == 0 else 0) | (_LAST if k == len(chunks) - 1 else 0)
                out.append((kind, end, start, head + bytes([flags]) + chunk))
        elif kind == _END:
            out.append((kind, end, end, payload))
        else:
            out.append((kind, pts, start, payload))
    if out[-1][0] != _END:  # a set cut short: closed all the same
        out.append((_END, end, end, b""))
    return out


def rewrite_pgs(
    source: Path,
    out: Path,
    size: tuple[int, int] = (1920, 1080),
    *,
    offset_ms: int = 0,
    end_s: float | None = None,
    base_ms: int = 0,
    first_s: float = 0.0,
    carried_ms: int = 0,
) -> PgsStats:
    """Writes into ``out`` the PGS stream of the ``.sup`` file ``source`` the way
    :func:`write_pgs` writes its own: every composition, window, palette and object kept as it
    is and shown at the same instant, each segment with the PTS and DTS of the decoder model,
    each object in segments short enough for a bounded PES packet, and an empty composition at
    0 s if the stream starts later (see the module). ``source`` and ``out`` may be the same file.

    The picture size of a composition is the one it has (the plan only keeps a stream made for the
    picture of the disc); ``size``, that of the disc, is the one of the empty composition that
    opens a stream with no composition at all.

    ``offset_ms``: every screen is shown that many milliseconds later (earlier, if negative) than
    it was. The sets that this takes out of the video are left out (:mod:`~bdstyler.bdmv.
    pgs_offset` says which) and the screens among them counted in :attr:`PgsStats.lost`;
    ``end_s``, the end of the video, is what a set pushed past it is judged by. A stream shifted
    by 0 is written exactly as it was before the offset existed. A shifted stream is opened by an
    empty composition at 0 s unless it starts with one: its first screen may be at 0 itself, and a
    time of 0 is read as "not set" by ffmpeg.

    ``base_ms``: the times of ``source`` are moved by this much first, onto the clock of the
    clip. A time before 0 in ``source`` (an extraction writes one for a track that starts before
    the picture) is read as such. What falls before 0 once moved is left out, but for the screen
    still on at 0, shown from 0 (:func:`~bdstyler.bdmv.pgs_offset.shift_sets`), and only the
    screens that ``offset_ms`` takes out are counted as lost.

    ``first_s``: where the first picture of the video comes on the clock of the clip, more than
    0 for a video copied with its picture after the start of the clip: its playlist starts there,
    and a player drops what comes before. What falls before it is then before the video, and no
    segment of a set is timed before it (the empty composition that opens the stream stays at 0,
    which ffmpeg needs).

    ``carried_ms``: the offset that the times of ``source`` already have, for a stream that
    BDStyler drew with it. A negative one, with ``first_s``, takes before the first picture screens
    that would show on the copy without it: they are counted in :attr:`PgsStats.lost` too.

    Sets too close for the model (a composition less than its decoding time after the previous
    one) keep their order: their DTS follow one another, one tick apart. Raises
    :class:`PgsError` if ``source`` is not a readable PGS stream.
    """
    sets = [_signed(each) for each in _read(source.read_bytes())]
    start = max(round(first_s * 90_000), 0)  # the first picture, on the clock of the clip
    # nothing is timed before it, nor on it but a tick after: the playlist, whose start the muxer
    # takes from the picture, may round it up past what would then be lost
    first = start + 1 if start else 0
    lost = 0
    base = base_ms * TICKS_PER_MS - start  # onto the clock of the video, 0 at its first picture
    changed = bool(base or offset_ms) or any(each[0][1] < 0 for each in sets)
    read = sets
    if changed:
        end = None if end_s is None else round(end_s * 90_000) - start
        sets, lost = shift_sets(read, offset_ms * TICKS_PER_MS, end, base_ticks=base)
    if start and carried_ms < 0:  # what the track would show without the offset of its times
        unshifted, _ = shift_sets(read, 0, base_ticks=base - carried_ms * TICKS_PER_MS)
        lost += screens_shown(unshifted) - screens_shown(sets)
    if start:  # back to the clock of the clip
        sets = [[(kind, pts + start, body) for kind, pts, body in each] for each in sets]
    segments: list[_Segment] = []
    if not sets:
        opened = True
        segments += _opening(size)
    else:
        opened = not is_opening(sets[0]) if changed else sets[0][0][1] > 0
        if opened:
            width, height = struct.unpack_from(">HH", sets[0][0][2])
            segments += _opening((width, height))
    displays = 0
    for display_set in sets:
        retimed = _retimed(display_set)
        if first:  # a player drops a segment before the first picture, whenever it is decoded
            retimed = [
                (kind, max(pts, first), max(dts, first), body) for kind, pts, dts, body in retimed
            ]
        displays += any(kind == _ODS for kind, _pts, _dts, _payload in retimed)
        segments += retimed
    data = _stamp(segments)
    out.write_bytes(data)
    compositions = len(sets) + (1 if opened else 0)
    return PgsStats(displays=displays, compositions=compositions, size_bytes=len(data), lost=lost)
