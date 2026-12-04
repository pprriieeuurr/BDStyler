"""The button pictures of a menu as a player shows them, decoded from the IG stream of its clip.

Each object (ODS) is decoded from its run-length encoding, each palette (PDS) from YCrCb
(BT.709, studio range), with code of this package only: not with the library that encoded them.
:func:`compare` then lays a decoded picture and its original over the same background color, to
judge what a viewer would really see (a difference hidden by transparency does not count).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from bdstyler.diagnostics.bdparse import ParseError, rle_runs

#: A palette: color index → (red, green, blue, alpha), alpha not premultiplied.
Palette = dict[int, tuple[int, int, int, int]]

PDS, ODS = 0x14, 0x15


@dataclass(frozen=True, slots=True)
class Picture:
    """An RGBA picture: 4 bytes per pixel, alpha not premultiplied, rows from the top."""

    width: int
    height: int
    rgba: bytes

    def __post_init__(self) -> None:
        if len(self.rgba) != 4 * self.width * self.height:
            raise ValueError(
                f"{len(self.rgba)} bytes for a picture of {self.width}x{self.height} pixels"
            )


@dataclass(frozen=True, slots=True)
class Difference:
    """Differences between two pictures laid over a background, per color channel (0 to 255)."""

    mean: float  # mean of the absolute differences, over every channel of every pixel
    maximum: int
    over_8: float  # share of the pixels where a channel differs by more than 8


def ycrcb_to_rgb(y: int, cr: int, cb: int) -> tuple[int, int, int]:
    """A palette color (BT.709, studio range: Y from 16 to 235, Cr and Cb from 16 to 240)."""
    luma, blue_diff, red_diff = (y - 16) / 219, (cb - 128) / 224, (cr - 128) / 224
    red = luma + 1.5748 * red_diff
    blue = luma + 1.8556 * blue_diff
    green = (luma - 0.2126 * red - 0.0722 * blue) / 0.7152
    return _byte(red), _byte(green), _byte(blue)


def _byte(value: float) -> int:
    return max(0, min(255, round(value * 255)))


def palettes(segments: Sequence[Mapping[str, Any]]) -> dict[int, Palette]:
    """The palettes of an IG stream (segments of :func:`.bdparse.read_m2ts`) by identifier.

    A later version of a palette updates its entries.
    """
    found: dict[int, Palette] = {}
    for segment in segments:
        if segment["type"] != PDS:
            continue
        payload: bytes = segment["payload"]
        palette = found.setdefault(payload[0], {})
        for start in range(2, len(payload) - 4, 5):
            index, y, cr, cb, alpha = payload[start : start + 5]
            palette[index] = (*ycrcb_to_rgb(y, cr, cb), alpha)
    return found


def objects(segments: Sequence[Mapping[str, Any]]) -> dict[int, tuple[int, int, bytes]]:
    """The objects of an IG stream by identifier: width, height and run-length encoded data."""
    found: dict[int, tuple[int, int, bytearray]] = {}
    for segment in segments:
        if segment["type"] != ODS:
            continue
        payload: bytes = segment["payload"]
        identifier, flags, body = int.from_bytes(payload[:2], "big"), payload[3], payload[4:]
        if flags & 0x80:  # first fragment: length of the data, then the size
            width, height = int.from_bytes(body[3:5], "big"), int.from_bytes(body[5:7], "big")
            found[identifier] = (width, height, bytearray(body[7:]))
        elif identifier in found:
            found[identifier][2].extend(body)
        else:
            raise ParseError(f"object {identifier}: continued before it starts")
    return {key: (width, height, bytes(data)) for key, (width, height, data) in found.items()}


def decode(width: int, height: int, data: bytes, palette: Palette) -> Picture:
    """An object decoded with ``palette``; raises :class:`.ParseError` if it is inconsistent."""
    rows: list[bytes] = []
    row = bytearray()
    for run in rle_runs(data):
        if run is None:
            if len(row) != 4 * width:
                raise ParseError(f"line {len(rows)}: {len(row) // 4} pixels instead of {width}")
            rows.append(bytes(row))
            row = bytearray()
            continue
        length, index = run
        color = palette.get(index)
        if color is None:
            raise ParseError(f"color {index} missing from the palette")
        row.extend(bytes(color) * length)
    if row or len(rows) != height:
        raise ParseError(f"{len(rows)} complete lines instead of {height}")
    return Picture(width, height, b"".join(rows))


def pictures(segments: Sequence[Mapping[str, Any]], palette_id: int) -> dict[int, Picture]:
    """Every object of an IG stream decoded with the palette ``palette_id`` (the page's one)."""
    palette = palettes(segments).get(palette_id)
    if palette is None:
        raise ParseError(f"palette {palette_id} missing from the stream")
    return {
        identifier: decode(width, height, data, palette)
        for identifier, (width, height, data) in objects(segments).items()
    }


def compare(shown: Picture, original: Picture, background: tuple[int, int, int]) -> Difference:
    """Differences once both pictures are laid over ``background`` (red, green, blue)."""
    if (shown.width, shown.height) != (original.width, original.height):
        raise ValueError(
            f"{shown.width}x{shown.height} compared with {original.width}x{original.height}"
        )
    total = maximum = over = 0
    for start in range(0, len(shown.rgba), 4):
        first = _over(shown.rgba[start : start + 4], background)
        second = _over(original.rgba[start : start + 4], background)
        gaps = [abs(a - b) for a, b in zip(first, second, strict=True)]
        total += sum(gaps)
        maximum = max(maximum, *gaps)
        over += max(gaps) > 8
    pixels = shown.width * shown.height
    return Difference(
        mean=total / (3 * pixels) if pixels else 0.0,
        maximum=maximum,
        over_8=over / pixels if pixels else 0.0,
    )


def _over(pixel: bytes, background: tuple[int, int, int]) -> tuple[int, int, int]:
    alpha = pixel[3]
    red, green, blue = (
        round((back * (255 - alpha) + front * alpha) / 255)
        for front, back in zip(pixel[:3], background, strict=True)
    )
    return red, green, blue
