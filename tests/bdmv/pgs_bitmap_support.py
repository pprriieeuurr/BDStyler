"""Pictures with colors of their own, and the means to read a PGS stream back, for the tests of
``bdmv/pgs_bitmap.py`` (the decoder side uses ``bdmvkit.pgs``, an implementation independent of
ours, and the colors converted back by the inverse of BT.709 "studio", written here).
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

from bdstyler.subtitles import Picture

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
YELLOW = (255, 255, 0)
RED = (255, 0, 0)
CYAN = (0, 255, 255)
GREY = 128  # what the pictures are laid over


class Canvas:
    """A transparent RGBA image that rectangles and single pixels are painted on."""

    def __init__(self, width: int, height: int) -> None:
        self.width, self.height = width, height
        self.rgba = bytearray(width * height * 4)

    def set(self, x: int, y: int, rgb: tuple[int, int, int], alpha: int = 255) -> None:
        offset = (y * self.width + x) * 4
        self.rgba[offset : offset + 4] = bytes((*rgb, alpha))

    def rect(
        self, x: int, y: int, width: int, height: int, rgb: tuple[int, int, int], alpha: int = 255
    ) -> None:
        row = bytes((*rgb, alpha)) * width
        for line in range(y, y + height):
            offset = (line * self.width + x) * 4
            self.rgba[offset : offset + 4 * width] = row

    def pixel(self, x: int, y: int) -> tuple[int, int, int, int]:
        offset = (y * self.width + x) * 4
        red, green, blue, alpha = self.rgba[offset : offset + 4]
        return red, green, blue, alpha

    def bands(self, colors: tuple[tuple[int, int, int], ...]) -> Canvas:
        """The whole image in horizontal bands of the ``colors``, one after the other: a big
        object whose run-length coding is short (a run per band and row)."""
        for row in range(self.height):
            self.rect(0, row, self.width, 1, colors[row % len(colors)])
        return self

    def picture(self, x: int = 100, y: int = 900) -> Picture:
        return Picture(bytes(self.rgba), self.width, self.height, x, y)


def vobsub_like(x: int = 100, y: int = 900) -> Picture:
    """What a DVD subpicture is: four colors, each at four opacities (sixteen distinct visible
    values), on a transparent surround whose pixels have colors too (but opacity 0 to 7).
    """
    canvas = Canvas(60, 40)
    for row in range(40):
        for column in range(60):
            canvas.set(column, row, (column * 4, row * 6, 200), alpha=(row + column) % 8)
    colors, opacities = (WHITE, YELLOW, RED, CYAN), (85, 128, 170, 255)
    for line, color in enumerate(colors):
        for step, alpha in enumerate(opacities):
            canvas.rect(10 + step * 10, 6 + line * 8, 10, 8, color, alpha)
    return canvas.picture(x, y)


def lettering(zoom: float = 2.37) -> Picture:
    """Strokes of yellow letters with a black outline over a ramp of opacity, enlarged ``zoom``
    times with a smooth scaler (bilinear, in premultiplied space), as ffmpeg enlarges a
    subpicture: hundreds of distinct colors and opacities from a few colors. (A scale that is
    not a simple fraction, so that no value repeats every few pixels.)
    """
    small = Canvas(110, 24)
    for column in range(110):
        small.rect(column, 21, 1, 3, (255, 255, 128 + column), 20 + 2 * column)
    for column in range(6, 104, 9):  # letters: a tall stroke and a short one each
        small.rect(column - 1, 3, 5, 17, BLACK)
        small.rect(column, 4, 3, 15, YELLOW)
        small.rect(column + 3, 9, 4, 3, BLACK)
        small.rect(column + 3, 10, 3, 1, WHITE)
    width, height = round(small.width * zoom), round(small.height * zoom)
    big = Canvas(width, height)
    for row in range(height):
        for column in range(width):
            source_x = min(small.width - 1.001, max(0.0, (column + 0.5) / zoom - 0.5))
            source_y = min(small.height - 1.001, max(0.0, (row + 0.5) / zoom - 0.5))
            x0, y0 = int(source_x), int(source_y)
            fx, fy = source_x - x0, source_y - y0
            premultiplied, alpha = [0.0, 0.0, 0.0], 0.0
            for dx, dy, weight in (
                (0, 0, (1 - fx) * (1 - fy)),
                (1, 0, fx * (1 - fy)),
                (0, 1, (1 - fx) * fy),
                (1, 1, fx * fy),
            ):
                red, green, blue, opacity = small.pixel(x0 + dx, y0 + dy)
                alpha += weight * opacity
                for channel, value in enumerate((red, green, blue)):
                    premultiplied[channel] += weight * value * opacity / 255
            if alpha > 0.5:
                rgb = tuple(min(255, round(value * 255 / alpha)) for value in premultiplied)
                big.set(column, row, (rgb[0], rgb[1], rgb[2]), round(alpha))
    return big.picture()


def gradient(width: int = 120, height: int = 40) -> Picture:
    """Every pixel a different color, opaque in the middle and fading at the edges: the worst
    case for a palette of 254 entries.
    """
    canvas = Canvas(width, height)
    for row in range(height):
        for column in range(width):
            edge = min(column, row, width - 1 - column, height - 1 - row)
            red = column * 255 // (width - 1)
            green = row * 255 // (height - 1)
            canvas.set(column, row, (red, green, 255 - (red + green) // 2), min(255, 40 * edge))
    return canvas.picture()


def noisy(width: int, height: int, seed: int = 1, *, x: int = 60, y: int = 300) -> Picture:
    """Random opaque colors: about one coded byte per pixel."""
    generator = random.Random(seed)
    rgba = bytearray()
    for _ in range(width * height):
        rgba += bytes(
            (generator.randrange(256), generator.randrange(256), generator.randrange(256), 255)
        )
    return Picture(bytes(rgba), width, height, x, y)


# --------------------------------------------------------------------------- #
# Reading back
# --------------------------------------------------------------------------- #
def to_rgb(y: int, cr: int, cb: int) -> tuple[float, float, float]:
    """A palette color (BT.709, "studio" range) as red, green and blue in 0..255, not rounded."""
    luma, blue_diff, red_diff = (y - 16) / 219, (cb - 128) / 224, (cr - 128) / 224
    red = luma + 1.5748 * red_diff
    blue = luma + 1.8556 * blue_diff
    green = (luma - 0.2126 * red - 0.0722 * blue) / 0.7152
    return tuple(max(0.0, min(255.0, 255 * value)) for value in (red, green, blue))  # type: ignore[return-value]


def over_grey(rgb: tuple[float, float, float], alpha: int) -> tuple[float, float, float]:
    """A color of opacity ``alpha`` laid over a plain grey."""
    weight = alpha / 255
    return tuple(weight * value + (1 - weight) * GREY for value in rgb)  # type: ignore[return-value]


def decoded_over_grey(
    pixels: bytes, palette: dict[int, tuple[int, ...]]
) -> list[tuple[float, float, float]]:
    """The pixels of a decoded object (palette indexes) as colors laid over grey."""
    lookup = {
        index: over_grey(to_rgb(entry[0], entry[1], entry[2]), entry[3])
        for index, entry in palette.items()
    }
    return [lookup.get(index, (float(GREY),) * 3) for index in pixels]


def source_over_grey(
    picture: Picture, left: int, top: int, width: int, height: int
) -> list[tuple[float, float, float]]:
    """The rectangle (``left``, ``top``, ``width`` × ``height``) of ``picture`` laid over grey;
    what is not visible (opacity under 8) is left out, as the stream leaves it.
    """
    out = []
    for row in range(top, top + height):
        for column in range(left, left + width):
            offset = (row * picture.width + column) * 4
            red, green, blue, alpha = picture.rgba[offset : offset + 4]
            out.append(over_grey((red, green, blue), alpha) if alpha >= 8 else (float(GREY),) * 3)
    return out


def psnr(
    expected: list[tuple[float, float, float]], found: list[tuple[float, float, float]]
) -> float:
    """Peak signal to noise ratio (dB) of two lists of colors."""
    assert len(expected) == len(found)
    error = sum(
        (a - b) ** 2
        for e, f in zip(expected, found, strict=True)
        for a, b in zip(e, f, strict=True)
    )
    mean = error / (3 * len(expected))
    return math.inf if mean == 0 else 10 * math.log10(255**2 / mean)


def pixel_at(picture: Picture, x: int, y: int) -> tuple[int, int, int, int]:
    """The (red, green, blue, opacity) of the pixel (``x``, ``y``) of ``picture``."""
    offset = (y * picture.width + x) * 4
    red, green, blue, alpha = picture.rgba[offset : offset + 4]
    return red, green, blue, alpha


def distinct_visible(picture: Picture) -> int:
    """How many different pixel values of ``picture`` count (opacity of 8 or more)."""
    return sum(
        1
        for key in set(memoryview(picture.rgba).cast("I"))
        if key.to_bytes(4, sys.byteorder)[3] >= 8
    )


def errors(
    expected: list[tuple[float, float, float]], found: list[tuple[float, float, float]]
) -> tuple[float, float]:
    """Mean and largest absolute difference of a channel between two lists of colors."""
    gaps = [
        abs(a - b) for e, f in zip(expected, found, strict=True) for a, b in zip(e, f, strict=True)
    ]
    return sum(gaps) / len(gaps), max(gaps)


def read(
    path: Path,
) -> list[tuple[float, list[tuple[int, int, int, int, bytes]], dict[int, tuple[int, ...]]]]:
    """``bdmvkit.pgs.decode`` of a ``.sup``: (seconds, objects (x, y, w, h, indexes), palette)."""
    import bdmvkit.pgs as kit

    return [(pts / 90_000, shown, colours) for pts, shown, colours in kit.decode(path.read_bytes())]
