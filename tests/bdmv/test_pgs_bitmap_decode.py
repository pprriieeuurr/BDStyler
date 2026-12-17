"""What two decoders that are not ours make of a stream written by ``bdmv/pgs_bitmap.py``.

``bdmvkit.pgs`` gives back exactly what is in the stream (palette, objects, places, times) and
ffmpeg's ``pgssub`` decoder shows it: each screen appears at its start, as large as its picture
and where it was, with its colors (ffmpeg converts them with BT.601, so they are close, not
equal: that they are the right ones is checked on the exact entries by ``bdmvkit``) and goes at
its end. A set-top player is another matter, and has not been tried (docs/QUALIFICATION.md).
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv.pgs_bitmap import BitmapDisplay, BitmapObject, quantize_bitmap, write_bitmap_pgs

from .pgs_bitmap_support import (
    GREY,
    errors,
    gradient,
    lettering,
    over_grey,
    read,
    source_over_grey,
    vobsub_like,
)

kit = pytest.importorskip("bdmvkit.pgs")

FRAME = (1920, 1080)
#: The screens: (start, end, picture). The second one comes 0.1 s after the end of the first and
#: replaces it; the third one comes after a pause.
PICTURES = [lettering(), vobsub_like(700, 400), gradient()]
TIMES = [(1.0, 2.0), (2.1, 3.0), (5.0, 6.0)]
#: The mean error (levels of 255, over grey) that ffmpeg's picture may have against the source,
#: measured at 0.41, 0.16 and 3.9: the lettering and the DVD colors are nearly exact, the gradient
#: (a different color in every pixel, 254 entries) is the worst case.
MEAN_ERROR = [1.5, 1.0, 6.0]


@pytest.fixture(scope="module")
def objects() -> list[BitmapObject]:
    found = [quantize_bitmap(picture) for picture in PICTURES]
    assert all(obj is not None for obj in found)
    return found  # type: ignore[return-value]


@pytest.fixture(scope="module")
def stream(objects: list[BitmapObject], tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("decode") / "trois.sup"
    write_bitmap_pgs(
        path, [BitmapDisplay(a, b, obj) for (a, b), obj in zip(TIMES, objects, strict=True)]
    )
    return path


class TestBdmvkitReadsItBack:
    def test_the_compositions_are_where_and_when_they_were_written(
        self, stream: Path, objects: list[BitmapObject]
    ) -> None:
        compositions = read(stream)
        assert [time for time, _, _ in compositions] == pytest.approx(
            [0.0, 1.0, 2.1, 3.0, 5.0, 6.0]
        )
        shown = [(time, found) for time, found, _ in compositions if found]
        assert len(shown) == 3
        for (time, found), (start, _), obj in zip(shown, TIMES, objects, strict=True):
            assert time == pytest.approx(start)
            ((x, y, width, height, _),) = found
            assert (x, y, width, height) == (obj.x, obj.y, obj.width, obj.height)

    def test_each_screen_has_its_own_palette_and_its_own_pixels(
        self, stream: Path, objects: list[BitmapObject]
    ) -> None:
        shown = [(found, colours) for _, found, colours in read(stream) if found]
        for (found, colours), obj in zip(shown, objects, strict=True):
            assert colours == {entry[0]: entry[1:] for entry in obj.entries}
            ((_, _, width, height, indices),) = found
            assert indices == kit.unrle(obj.coded, width, height)
        assert shown[0][1] != shown[1][1] != shown[2][1]


FFMPEG = shutil.which("ffmpeg")


def ffmpeg_frames(path: Path) -> list[tuple[float, bytes]]:
    """What ffmpeg's decoder makes of the stream, as the pictures that a subtitle filter input
    gives (RGBA, the whole frame) with their times, in the order of the times (the decoder
    sometimes gives two pictures of the same instant, the last one is the state).
    """
    assert FFMPEG is not None
    done = subprocess.run(
        [
            FFMPEG, "-hide_banner", "-nostdin", "-v", "info", "-f", "sup", "-i", str(path),
            "-filter_complex", "[0:s:0]format=rgba,showinfo[s]", "-map", "[s]",
            "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgba", "-",
        ],
        capture_output=True, timeout=300, check=True,
    )  # fmt: skip
    times = [
        float(each)
        for each in re.findall(r"pts_time:(\S+)", done.stderr.decode("utf-8", "replace"))
    ]
    size = FRAME[0] * FRAME[1] * 4
    assert len(done.stdout) == size * len(times)
    frames = [done.stdout[k * size : (k + 1) * size] for k in range(len(times))]
    return sorted(zip(times, frames, strict=True), key=lambda each: each[0])


def state_at(frames: list[tuple[float, bytes]], time: float) -> bytes:
    """The picture on show at ``time``: the last one that came at or before it."""
    return [frame for each, frame in frames if each <= time + 1e-6][-1]


_NOT_TRANSPARENT = bytes([0]) + bytes([1]) * 255


def box_of(frame: bytes) -> tuple[int, int, int, int] | None:
    """(x, y, width, height) of the pixels that are not transparent."""
    shown = frame[3::4].translate(_NOT_TRANSPARENT)
    first, last = shown.find(1), shown.rfind(1)
    if first < 0:
        return None
    top, bottom = first // FRAME[0], last // FRAME[0]
    left, right = FRAME[0], -1
    for row in range(top, bottom + 1):
        line = shown[row * FRAME[0] : (row + 1) * FRAME[0]]
        if line.find(1) >= 0:
            left, right = min(left, line.find(1)), max(right, line.rfind(1))
    return left, top, right - left + 1, bottom - top + 1


@pytest.mark.usefixtures("real_ffmpeg")
class TestFfmpegShowsIt:
    def test_the_decoder_has_nothing_to_say_about_the_stream(self, stream: Path) -> None:
        assert FFMPEG is not None
        done = subprocess.run(
            [
                FFMPEG, "-hide_banner", "-nostdin", "-v", "warning", "-f", "sup", "-i", str(stream),
                "-filter_complex", "[0:s:0]format=rgba[s]", "-map", "[s]", "-fps_mode",
                "passthrough", "-f", "null", "-",
            ],
            capture_output=True, text=True, timeout=300, check=True,
        )  # fmt: skip
        # (the null muxer finds the times of a PGS stream not increasing: not a fault of ours)
        warnings = [line for line in done.stderr.splitlines() if "non monotonically" not in line]
        assert [line for line in warnings if line.strip()] == []

    def test_each_screen_appears_at_its_start_where_it_is_and_goes_at_its_end(
        self, stream: Path, objects: list[BitmapObject]
    ) -> None:
        frames = ffmpeg_frames(stream)
        assert box_of(state_at(frames, 0.5)) is None  # nothing before the first screen
        for (start, end), obj in zip(TIMES, objects, strict=True):
            width, height = obj.visible
            shown = [
                each
                for each, frame in frames
                if box_of(frame) is not None and abs(each - start) <= 0.001
            ]
            assert shown, f"no picture at {start} s"
            assert box_of(state_at(frames, start - 0.001)) != (obj.x, obj.y, width, height)
            assert box_of(state_at(frames, (start + end) / 2)) == (obj.x, obj.y, width, height)
        assert box_of(state_at(frames, 2.05)) == (objects[0].x, objects[0].y, *objects[0].visible)
        assert box_of(state_at(frames, 3.5)) is None  # cleared at 3.0, at the end of the second
        assert box_of(state_at(frames, 6.5)) is None

    def test_the_pictures_are_the_ones_that_were_written(
        self, stream: Path, objects: list[BitmapObject]
    ) -> None:
        frames = ffmpeg_frames(stream)
        for ((start, end), obj), picture, bound in zip(
            zip(TIMES, objects, strict=True), PICTURES, MEAN_ERROR, strict=True
        ):
            width, height = obj.visible
            frame = state_at(frames, (start + end) / 2)
            found = []
            for row in range(obj.y, obj.y + height):
                for column in range(obj.x, obj.x + width):
                    offset = (row * FRAME[0] + column) * 4
                    red, green, blue, alpha = frame[offset : offset + 4]
                    found.append(
                        over_grey((red, green, blue), alpha) if alpha else (float(GREY),) * 3
                    )
            expected = source_over_grey(
                picture, obj.x - picture.x, obj.y - picture.y, width, height
            )
            # ffmpeg reads BT.709 colors as BT.601 ones: it shows colors near the entries, not
            # the entries (bdmvkit's read above is the exact one)
            assert errors(expected, found)[0] <= bound, start
