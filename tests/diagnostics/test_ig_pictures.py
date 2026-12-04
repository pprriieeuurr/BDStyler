"""Button pictures decoded from an IG stream written here by hand: palettes, objects, comparison."""

from __future__ import annotations

from typing import Any

import pytest

from bdstyler.diagnostics import ig_pictures
from bdstyler.diagnostics.bdparse import ParseError
from bdstyler.diagnostics.ig_pictures import Difference, Picture

WHITE = (235, 128, 128, 255)  # Y, Cr, Cb (studio range), alpha
RED = (63, 240, 102, 128)  # BT.709 red, half transparent
CLEAR = (16, 128, 128, 0)


def pds(palette_id: int, entries: dict[int, tuple[int, int, int, int]]) -> dict[str, Any]:
    payload = bytes([palette_id, 0]) + b"".join(
        bytes([index, *entry]) for index, entry in entries.items()
    )
    return {"type": 0x14, "payload": payload}


def ods(identifier: int, rle: bytes, size: tuple[int, int] | None, flags: int) -> dict[str, Any]:
    """An object segment; ``size`` only in the first fragment (with the length of the data)."""
    head = identifier.to_bytes(2, "big") + bytes([0, flags])
    if size is None:
        return {"type": 0x15, "payload": head + rle}
    width, height = size
    data = (len(rle) + 4).to_bytes(3, "big") + width.to_bytes(2, "big") + height.to_bytes(2, "big")
    return {"type": 0x15, "payload": head + data + rle}


# 3 x 2 pixels: white, white, red / three transparent pixels
RLE = b"\x01\x01\x02\x00\x00" + b"\x00\x83\xff\x00\x00"
PALETTE = {1: WHITE, 2: RED, 0xFF: CLEAR}


def test_studio_range_colors() -> None:
    assert ig_pictures.ycrcb_to_rgb(16, 128, 128) == (0, 0, 0)
    assert ig_pictures.ycrcb_to_rgb(235, 128, 128) == (255, 255, 255)
    red = ig_pictures.ycrcb_to_rgb(*RED[:3])
    assert all(abs(got - wanted) <= 2 for got, wanted in zip(red, (255, 0, 0), strict=True))


def test_an_object_decoded_with_the_palette_of_the_page() -> None:
    segments = [pds(0, PALETTE), pds(1, dict.fromkeys(PALETTE, CLEAR)), ods(7, RLE, (3, 2), 0xC0)]
    (picture,) = ig_pictures.pictures(segments, palette_id=0).values()
    red = ig_pictures.ycrcb_to_rgb(*RED[:3])
    assert (picture.width, picture.height) == (3, 2)
    assert picture.rgba == bytes([255, 255, 255, 255] * 2 + [*red, 128] + [0, 0, 0, 0] * 3)
    assert ig_pictures.pictures(segments, palette_id=1)[7].rgba == bytes(4 * 6)  # all clear


def test_an_object_in_two_fragments_and_a_palette_updated() -> None:
    segments = [
        pds(0, {1: CLEAR, 2: RED, 0xFF: CLEAR}),
        pds(0, {1: WHITE}),  # a new version of palette 0 changes entry 1
        ods(7, RLE[:4], (3, 2), 0x80),
        ods(7, RLE[4:], None, 0x40),
    ]
    picture = ig_pictures.pictures(segments, palette_id=0)[7]
    assert picture.rgba[:4] == bytes([255, 255, 255, 255])


@pytest.mark.parametrize(
    ("segments", "palette_id", "message"),
    [
        ([pds(0, PALETTE), ods(7, RLE, (3, 2), 0xC0)], 3, "palette 3 missing"),
        ([pds(0, {1: WHITE}), ods(7, RLE, (3, 2), 0xC0)], 0, "color 2 missing"),
        ([pds(0, PALETTE), ods(7, RLE, (4, 2), 0xC0)], 0, "line 0: 3 pixels instead of 4"),
        ([pds(0, PALETTE), ods(7, RLE, (3, 3), 0xC0)], 0, "2 complete lines instead of 3"),
        ([pds(0, PALETTE), ods(7, RLE, None, 0x40)], 0, "continued before it starts"),
    ],
)
def test_an_inconsistent_stream_is_refused(
    segments: list[dict[str, Any]], palette_id: int, message: str
) -> None:
    with pytest.raises(ParseError, match=message):
        ig_pictures.pictures(segments, palette_id)


def picture(*pixels: tuple[int, int, int, int]) -> Picture:
    return Picture(len(pixels), 1, b"".join(bytes(pixel) for pixel in pixels))


def test_comparison_over_a_background() -> None:
    first = picture((10, 20, 30, 255), (0, 0, 0, 0), (200, 0, 0, 255), (50, 50, 50, 255))
    assert ig_pictures.compare(first, first, (0, 0, 0)) == Difference(0.0, 0, 0.0)
    # a transparent pixel hides its color; one channel off by 12 on one pixel out of four
    second = picture((10, 20, 30, 255), (90, 90, 90, 0), (212, 0, 0, 255), (50, 50, 50, 255))
    assert ig_pictures.compare(first, second, (0, 0, 0)) == Difference(1.0, 12, 0.25)


def test_transparency_counts_over_the_background() -> None:
    opaque, half = picture((255, 255, 255, 255)), picture((255, 255, 255, 128))
    assert ig_pictures.compare(opaque, half, (255, 255, 255)).maximum == 0
    assert ig_pictures.compare(opaque, half, (0, 0, 0)).maximum == 127


def test_sizes_are_checked() -> None:
    with pytest.raises(ValueError, match="for a picture of 2x1"):
        Picture(2, 1, bytes(4))
    with pytest.raises(ValueError, match="compared with"):
        ig_pictures.compare(picture((0, 0, 0, 0)), picture((0, 0, 0, 0), (0, 0, 0, 0)), (0, 0, 0))
