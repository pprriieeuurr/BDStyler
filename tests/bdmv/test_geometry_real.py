"""The rectangle of ``bdmv/subtitle_geometry.py`` against what ffmpeg really does (real ffmpeg).

A white mark is drawn on a picture; the picture goes through the video chain of the writer
(``video_chain.square_pixels`` then ``bdmvkit``'s fit filter, the one of ``disc_720`` on a 720
disc) and the mark is looked for in the picture that comes out. The same mark, at the same place,
is drawn on a transparent canvas, and the canvas goes through the chain that the extraction of the
subtitles uses (``encoders/sub2video.py``) into the same frame: the marks must land together.
Then an opaque canvas shows where the subtitle frame is drawn at all, and that what is around the
rectangle is transparent.
"""

from __future__ import annotations

import importlib
import subprocess
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler.bdmv import disc_720
from bdstyler.bdmv.subtitle_geometry import Rect, video_rect
from bdstyler.bdmv.video_chain import square_pixels
from bdstyler.encoders.sub2video import BitmapTrack, CanvasGroup, bitmap_command

from .test_subtitle_geometry import CASES, FRAME_720, FRAME_1080

pytestmark = pytest.mark.usefixtures("real_ffmpeg")

#: What the antialiasing of a scaler and its threshold may move an edge by.
TOLERANCE = 2
#: Cases beside the table: a canvas that is not of the size of the video (a DVD subpicture of a
#: video that was encoded again), and a size whose rounding of the first scale is a half way.
EXTRA = [
    ("half way rounding", (600, 800), Fraction(1, 2)),
    ("half way fit", (3833, 2160), Fraction(1)),
    ("HD video, PAL canvas", (1920, 1080), Fraction(1)),
    ("4:3 DVD, 16:9 HD canvas", (720, 480), Fraction(8, 9)),
]
CANVAS_OF = {"HD video, PAL canvas": (720, 576), "4:3 DVD, 16:9 HD canvas": (1280, 720)}
FPS = (24000, 1001)


def _library() -> tuple[ModuleType, ModuleType]:
    return (
        pytest.importorskip("bdmvkit.encode"),
        importlib.import_module("bdmvkit.formats"),
    )


def _fit(frame: tuple[int, int]) -> str:
    """The fit filter of the writer for a disc of that frame."""
    encode, formats = _library()
    if frame == FRAME_720:
        return disc_720.fit_filter(formats, FPS)
    return str(encode.fit_filter(FPS))


def _ffmpeg(arguments: Sequence[str]) -> bytes:
    done = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", *arguments],
        capture_output=True,
        check=True,
        timeout=60,
    )
    return done.stdout


def _box(plane: bytes, size: tuple[int, int], *, above: int) -> Rect | None:
    """The rectangle of the pixels of ``plane`` (a byte each, ``size`` of them) above ``above``."""
    width = size[0]
    mask = plane.translate(bytes(1 if value > above else 0 for value in range(256)))
    first, last = mask.find(1), mask.rfind(1)
    if first < 0:
        return None
    top, bottom = first // width, last // width
    left, right = width, -1
    for row in range(top, bottom + 1):
        line = mask[row * width : (row + 1) * width]
        start = line.find(1)
        if start >= 0:
            left, right = min(left, start), max(right, line.rfind(1))
    return Rect(left, top, right - left + 1, bottom - top + 1)


def _mark(size: tuple[int, int]) -> Rect:
    """A mark inside a picture of ``size``, at the same relative place whatever the size is."""
    width, height = size
    return Rect(width // 5, height // 2, width * 2 // 5, height // 4)


def _video_mark(stored: tuple[int, int], sar: Fraction, frame: tuple[int, int]) -> Rect:
    """Where the mark of a picture of ``stored`` size ends up after the video chain."""
    width, height = stored
    mark = _mark(stored)
    source = (
        f"color=c=black:s={width}x{height}:r=1:d=1,"
        f"drawbox=x={mark.x}:y={mark.y}:w={mark.width}:h={mark.height}:color=white:t=fill,"
        f"setsar={sar.numerator}/{sar.denominator},format=yuv444p"
    )
    options = [
        "-f", "lavfi", "-i", source,
        "-vf", f"{square_pixels(frame)},{_fit(frame)},format=yuv420p",
        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]  # fmt: skip
    pixels = _ffmpeg(options)
    found = _box(pixels[0::3], frame, above=128)
    assert found is not None
    return found


def _video_fills(stored: tuple[int, int], sar: Fraction, frame: tuple[int, int]) -> Rect:
    """The rectangle that a picture of ``stored`` size, all white, fills after the video chain."""
    width, height = stored
    source = (
        f"color=c=white:s={width}x{height}:r=1:d=1,"
        f"setsar={sar.numerator}/{sar.denominator},format=yuv444p"
    )
    options = [
        "-f", "lavfi", "-i", source,
        "-vf", f"{square_pixels(frame)},{_fit(frame)},format=yuv420p",
        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]  # fmt: skip
    found = _box(_ffmpeg(options)[0::3], frame, above=128)
    assert found is not None
    return found


def _subtitle_frame(
    canvas: tuple[int, int], frame: tuple[int, int], rect: Rect, drawing: str
) -> bytes:
    """The RGBA frame that the chain of the extraction makes of ``canvas`` filled as ``drawing``
    says (a lavfi filter chain that starts from a transparent picture)."""
    command = bitmap_command(
        "ffmpeg", Path("film.mkv"), [CanvasGroup(None, [BitmapTrack(0, "t0")])], frame, rect
    )
    graph = command[command.index("-filter_complex") + 1]
    chain = graph.removeprefix("[0:0]").removesuffix("[s0]")  # what the stream goes through
    source = f"color=c=black@0:s={canvas[0]}x{canvas[1]}:r=1:d=1,format=rgba,{drawing}"
    options = [
        "-f", "lavfi", "-i", source, "-vf", chain,
        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-",
    ]  # fmt: skip
    pixels = _ffmpeg(options)
    assert len(pixels) == frame[0] * frame[1] * 4
    return pixels


def _all_cases() -> list[tuple[str, tuple[int, int], tuple[int, int], Fraction, tuple[int, int]]]:
    cases = [(name, stored, stored, sar) for name, stored, sar, _, _ in CASES]
    cases += [(name, stored, CANVAS_OF.get(name, stored), sar) for name, stored, sar in EXTRA]
    return [
        (f"{name} on {frame[0]}x{frame[1]}", stored, canvas, sar, frame)
        for name, stored, canvas, sar in cases
        for frame in (FRAME_1080, FRAME_720)
    ]


@pytest.mark.parametrize(
    ("name", "stored", "canvas", "sar", "frame"),
    _all_cases(),
    ids=[case[0] for case in _all_cases()],
)
class TestAgainstTheRealVideoChain:
    def test_the_mark_of_the_subtitle_lands_where_the_mark_of_the_video_does(
        self,
        name: str,
        stored: tuple[int, int],
        canvas: tuple[int, int],
        sar: Fraction,
        frame: tuple[int, int],
    ) -> None:
        rect = video_rect(stored, sar, frame)
        mark = _mark(canvas)
        drawing = (
            f"drawbox=x={mark.x}:y={mark.y}:w={mark.width}:h={mark.height}"
            ":color=white@1:t=fill:replace=1"
        )
        pixels = _subtitle_frame(canvas, frame, rect, drawing)
        found = _box(pixels[3::4], frame, above=127)
        wanted = _video_mark(stored, sar, frame)
        assert found is not None
        for ours, theirs in zip(found, wanted, strict=True):
            assert abs(ours - theirs) <= TOLERANCE, (name, found, wanted)

    def test_the_rectangle_is_the_one_that_the_picture_of_the_video_fills(
        self,
        name: str,
        stored: tuple[int, int],
        canvas: tuple[int, int],
        sar: Fraction,
        frame: tuple[int, int],
    ) -> None:
        """To the pixel: this is what pins the rounding of the sizes and of the offsets."""
        assert video_rect(stored, sar, frame) == _video_fills(stored, sar, frame), name

    def test_the_canvas_fills_the_rectangle_and_the_rest_of_the_frame_is_transparent(
        self,
        name: str,
        stored: tuple[int, int],
        canvas: tuple[int, int],
        sar: Fraction,
        frame: tuple[int, int],
    ) -> None:
        rect = video_rect(stored, sar, frame)
        pixels = _subtitle_frame(
            canvas, frame, rect, "drawbox=w=iw:h=ih:color=white@1:t=fill:replace=1"
        )
        alpha = pixels[3::4]
        assert _box(alpha, frame, above=127) == rect, name
        width = frame[0]
        for row in range(frame[1]):  # nothing at all, not even a trace, outside the rectangle
            line = alpha[row * width : (row + 1) * width]
            outside = line if not rect.y <= row < rect.y + rect.height else line[: rect.x]
            assert not any(outside), (name, row)
            if rect.y <= row < rect.y + rect.height:
                assert not any(line[rect.x + rect.width :]), (name, row)
