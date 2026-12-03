"""PGS subtitle stream ("Presentation Graphics", ``.sup`` file) from images of text.

The PGS stream is the Blu-ray subtitle format: a sequence of "display sets", each made of
timestamped segments (90 kHz) — composition (PCS), window (WDS), palette (PDS), run-length
encoded image object (ODS), end (END). ffmpeg copies it as is into the clip (``-c:s copy``).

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
* **opening**: an empty composition at 0 s opens the stream — ffmpeg brings each input back to
  0: without it, all the subtitles would be shifted earlier by the time of the first one —;
  the PCS "frame rate" field is ``0x10``, the value common tools write whatever the frame rate.

Pixel-by-pixel computations go through ``bytes.translate`` and big integers: C speed, without
any dependency.
"""

from __future__ import annotations

import re
import struct
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from bdstyler.i18n import tr
from bdstyler.subtitles import Picture

__all__ = [
    "MIN_GAP_S",
    "Display",
    "PgsError",
    "PgsStats",
    "palette",
    "quantize",
    "rle",
    "write_pgs",
]

#: Minimum gap (s) between two compositions: a player's decoder needs about five frames to
#: prepare the next one.
MIN_GAP_S = 0.2
_PCS, _WDS, _PDS, _ODS, _END = 0x16, 0x17, 0x14, 0x15, 0x80
_EPOCH_START, _NORMAL = 0x80, 0x00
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


def quantize(picture: Picture) -> tuple[bytes, int, int, int, int] | None:
    """RGBA image (white outlined with black) → (palette indexes, w, h, x, y), cropped to what
    is visible and placed in the image; ``None`` if nothing is visible.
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
    size: tuple[int, int], number: int, state: int, position: tuple[int, int] | None
) -> bytes:
    width, height = size
    objects = [position] if position is not None else []
    data = struct.pack(
        ">HHBHBBBB", width, height, _FRAME_RATE, number & 0xFFFF, state, 0, 0, len(objects)
    )
    for x, y in objects:
        data += struct.pack(">HBBHH", 0, 0, 0, x, y)  # object 0, window 0, not cropped/forced
    return data


def _show(
    pts: int,
    size: tuple[int, int],
    number: int,
    obj: tuple[bytes, int, int, int, int],
    entries: Sequence[tuple[int, int, int, int, int]],
) -> list[_Segment]:
    """Screen presented at ``pts`` (epoch start): decoded from ``start`` — clearing of the plane,
    or decoding of the object if that takes longer, then transfer of the window —, object ready
    (ODS, end) after its decoding, window presented one transfer before the composition.
    """
    indices, width, height, x, y = obj
    plane = _duration(size[0] * size[1], _COMPOSITION_RATE)
    transfer = _duration(width * height, _COMPOSITION_RATE)
    decode = _duration(width * height, _DECODING_RATE)
    start = pts - max(plane, decode) - transfer
    ready = start + decode
    segments: list[_Segment] = [
        (_PCS, pts, start, _composition(size, number, _EPOCH_START, (x, y))),
        (_WDS, pts - transfer, start, _window(x, y, width, height)),
        (_PDS, start, start, bytes([0, 0]) + b"".join(bytes(entry) for entry in entries)),
    ]
    coded = rle(indices, width, height)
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
) -> PgsStats:
    """Writes the ``.sup`` stream of the screens ``displays`` (in order, without overlap)."""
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
        segments += _show(_pts(display.start), size, number, placed, entries)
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
