"""Reading real picture subtitles with ffmpeg (``encoders/sub2video.py``, real ffmpeg and ffprobe).

The streams are the output of ffmpeg's own ``dvdsub`` and ``dvbsub`` encoders (``bitmap_stream``,
``bitmap_stream_support.py``), in Matroska, a VOB and a transport stream: **no real DVD rip and
no broadcast** was read. They skip without ffmpeg, ffprobe or the encoders.

What they pin: when each picture comes (the clock of the clip, not of the file), where it lands,
what colors it keeps, and what the decoder gives for a subtitle without an end.
"""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from collections.abc import Callable, Sequence
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.subtitle_geometry import Rect, placement
from bdstyler.encoders import sub2video
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.sub2video import (
    BitmapTrack,
    CanvasGroup,
    SourceFacts,
    bitmap_command,
    canvas_groups,
    canvas_override,
    extract_bitmap_frames,
    frame_files,
    probe_source,
    read_png,
)
from bdstyler.tasks import OperationCancelled

from .bitmap_stream_support import CUES, BitmapStreams, Cue, Shown, shown_frames
from .vobsub_support import Subpicture, vobsub_mkv

pytestmark = pytest.mark.usefixtures("real_tools")

FRAME = (1920, 1080)
#: What the DVD's own clock allows (its stop times come in units of 11.4 ms) and a little more.
TOLERANCE_MS = 15
YELLOW, CYAN, RED, WHITE = (255, 255, 0), (0, 255, 255), (255, 0, 0), (255, 255, 255)


class Extracted:
    """What one extraction of a file gave: its facts, the rectangle used and the pictures."""

    def __init__(
        self, facts: SourceFacts, rect: Rect, frames: dict[int, list[Shown]], folder: Path
    ) -> None:
        self.facts, self.rect, self.frames, self.folder = facts, rect, frames, folder

    @property
    def only(self) -> list[Shown]:
        """The pictures of the track, when there is just one."""
        (frames,) = self.frames.values()
        return frames


def extract(
    source: Path,
    folder: Path,
    *,
    streams: Sequence[int] | None = None,
    audio: Sequence[int] = (),
    copy: bool = False,
    on_fraction: Callable[[float], None] | None = None,
) -> Extracted:
    """The way the conversion does it: facts, then the rectangle, the canvases, one run."""
    facts = probe_source(source, audio)
    rect = placement(facts.video_size, facts.sar, FRAME, copy=copy)
    wanted = list(facts.codecs) if streams is None else list(streams)
    tracks = [BitmapTrack(index, f"t{number}") for number, index in enumerate(wanted)]
    extract_bitmap_frames(
        source,
        canvas_groups(tracks, facts),
        FRAME,
        rect,
        duration_s=20.0,
        folder=folder,
        start_s=max(0.0, facts.origin_s),
        on_fraction=on_fraction,
    )
    frames = {
        index: shown_frames(folder / f"t{number}", FRAME) for number, index in enumerate(wanted)
    }
    return Extracted(facts, rect, frames, folder)


class Display:
    """A display as the converter reads the pictures: its start, its end (``None``: nothing ended
    it) and the box that it draws (the same box says the same picture here)."""

    def __init__(self, start: int, end: int | None, box: tuple[int, int, int, int]) -> None:
        self.start, self.end, self.box = start, end, box

    def __repr__(self) -> str:
        return f"Display({self.start}, {self.end}, {self.box})"


def displays(frames: list[Shown]) -> list[Display]:
    """The displays of a list of pictures: an empty one ends the display that is on, a picture
    that draws the box of the one that is on is a repeat of it, any other starts a display (and
    ends the one that was on)."""
    found: list[Display] = []
    for frame in frames:
        current = found[-1] if found and found[-1].end is None else None
        if frame.box is None:
            if current is not None:
                current.end = frame.ms
        elif current is None or current.box != frame.box:
            if current is not None:
                current.end = frame.ms
            found.append(Display(frame.ms, None, frame.box))
    return found


def times_of(cues: Sequence[Cue], shift_ms: float = 0.0) -> list[tuple[float, float]]:
    return [(start * 1000 + shift_ms, end * 1000 + shift_ms) for start, end, _, _ in cues]


def assert_at_the_cues(found: list[Display], cues: Sequence[Cue], shift_ms: float = 0.0) -> None:
    wanted = times_of(cues, shift_ms)
    assert len(found) == len(wanted), found
    for display, (start, end) in zip(found, wanted, strict=True):
        assert display.end is not None, found
        assert display.start == pytest.approx(start, abs=TOLERANCE_MS), found
        assert display.end == pytest.approx(end, abs=TOLERANCE_MS), found


def picture_at(folder: Path, ms: int) -> Path:
    """The last picture made at ``ms``: what is shown from then on."""
    return [path for time, path in frame_files(folder) if time == ms][-1]


def opaque_colors(folder: Path, ms: int) -> Counter[tuple[int, int, int]]:
    """The colors of the pixels of the picture at ``ms`` that are fully opaque."""
    pixels = read_png(picture_at(folder, ms), FRAME)
    keys = memoryview(pixels).cast("I")
    colors: Counter[tuple[int, int, int]] = Counter()
    for key, number in Counter(keys).items():
        red, green, blue, alpha = key.to_bytes(4, "little" if _little() else "big")
        if alpha == 255:
            colors[(red, green, blue)] += number
    return colors


def _little() -> bool:
    import sys

    return sys.byteorder == "little"


def near(color: tuple[int, int, int], wanted: tuple[int, int, int], by: int = 40) -> bool:
    return all(abs(a - b) <= by for a, b in zip(color, wanted, strict=True))


def the_fill(colors: Counter[tuple[int, int, int]]) -> tuple[int, int, int]:
    """The color of the letters: the most frequent one that is not the black of the outline."""
    return max((color for color in colors if max(color) > 128), key=lambda c: colors[c])


class TestADvdSubtitleInMatroska:
    def test_each_cue_comes_and_goes_at_its_time(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        got = extract(bitmap_stream("dvd", "mkv"), tmp_path)
        assert got.facts.codecs == {0: "dvd_subtitle"}
        assert got.facts.declared == {0: (720, 480)}
        assert got.facts.origin_s == 0.0
        assert got.rect == Rect(0, 0, 1920, 1080)  # no video: the whole frame
        assert_at_the_cues(displays(got.frames[0]), CUES)

    def test_the_pictures_are_the_size_of_the_frame_and_inside_it(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        got = extract(bitmap_stream("dvd", "mkv"), tmp_path)
        boxes = [frame.box for frame in got.frames[0] if frame.box is not None]
        assert boxes
        for left, top, right, bottom in boxes:
            assert 0 <= left < right <= 1920 and 0 <= top < bottom <= 1080
        shown = displays(got.frames[0])
        assert shown[0].box[3] > 900  # the bottom of the picture, where subtitles sit
        assert shown[2].box[1] < 200  # the cue "{\an8}" is at the top
        assert abs((shown[0].box[0] + shown[0].box[2]) / 2 - 960) < 40  # centered

    def test_the_letters_keep_the_color_of_the_cue(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        got = extract(bitmap_stream("dvd", "mkv"), tmp_path)
        for display, (_, _, _, fill) in zip(displays(got.frames[0]), CUES, strict=True):
            colors = opaque_colors(tmp_path / "t0", display.start)
            assert near(the_fill(colors), fill), (display, fill, colors.most_common(3))
            assert colors[(0, 0, 0)] > 100  # and the outline stays black

    def test_the_edge_of_letters_without_an_outline_keeps_their_color(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """Scaled on straight colors, the edge of a yellow letter over a transparent surround
        would darken (transparent is black): every visible pixel is yellow, only less opaque."""
        cues: list[Cue] = [(1.0, 3.0, "Jaune sans bord", YELLOW)]
        got = extract(bitmap_stream("dvd", "mkv", cues, outline=False), tmp_path)
        (shown,) = displays(got.frames[0])
        pixels = read_png(picture_at(tmp_path / "t0", shown.start), FRAME)
        visible = [
            pixels[offset : offset + 4]
            for offset in range(0, len(pixels), 4)
            if pixels[offset + 3] >= 8
        ]
        partial = [pixel for pixel in visible if pixel[3] < 255]
        assert len(visible) > 500 and len(partial) > 100  # an edge scaled up is soft
        for red, green, blue, alpha in visible:
            assert blue <= 25
            # (measured: 239 at an opacity of 32 and 191 at 8, where the 8 bits that a value
            # is rounded to are too few; scaled on straight colors, 23 and 1)
            assert red >= (225 if alpha >= 32 else 150), (red, green, blue, alpha)
            assert green >= (225 if alpha >= 32 else 150), (red, green, blue, alpha)

    def test_the_stream_holds_what_a_vobsub_holds(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """Four colors, each at four opacities, before any scaling: read at the size of its own
        canvas (the picture then goes through the same filters, nothing is enlarged)."""
        source = bitmap_stream("dvd", "mkv", CUES[:1])
        group = [CanvasGroup(None, [BitmapTrack(0, "t0")])]
        extract_bitmap_frames(
            source, group, (720, 480), Rect(0, 0, 720, 480), duration_s=5.0, folder=tmp_path
        )
        (shown,) = [ms for ms, _ in frame_files(tmp_path / "t0")][:1]
        pixels = read_png(picture_at(tmp_path / "t0", shown), (720, 480))
        values = Counter(
            tuple(pixels[offset : offset + 4])
            for offset in range(0, len(pixels), 4)
            if pixels[offset + 3] >= 8
        )
        assert 2 <= len({value[:3] for value in values}) <= 4  # the fill, the outline, ...
        assert len({value[3] for value in values}) <= 4  # and four opacities at most

    def test_the_scaler_makes_the_colors_between_the_four_of_the_stream(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """Enlarged 2.25 times, the four colors become hundreds of values: the soft edges."""
        got = extract(bitmap_stream("dvd", "mkv", CUES[:1]), tmp_path)
        (shown,) = displays(got.frames[0])
        colors = opaque_colors(tmp_path / "t0", shown.start)
        assert (255, 255, 0) in colors and (0, 0, 0) in colors  # the letters, the outline
        assert len(colors) > 20

    def test_a_cue_without_an_end_is_ended_by_the_decoder_a_long_time_after_it(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """What the conversion has to cope with: a subtitle whose stop command says 0xFFFF (what
        ffmpeg's encoder writes for a cue it is not told the length of). Each display is replaced
        by the next, and the last one is ended 0xFFFF × 1024 / 90000 s = 745.64 s after its start
        by the decoder (measured with ffmpeg 6.1.1 and 9.0.3)."""
        got = extract(bitmap_stream("dvd", "mkv", ends=False), tmp_path)
        found = displays(got.frames[0])
        assert [display.start for display in found] == pytest.approx(
            [start * 1000 for start, *_ in CUES], abs=TOLERANCE_MS
        )
        for earlier, later in pairwise(found):
            assert earlier.end == later.start  # replaced, never blanked
        last = found[-1]
        assert last.end is not None
        assert (last.end - last.start) / 1000 == pytest.approx(745.64, abs=0.1)
        blanks = [frame.ms for frame in got.frames[0] if frame.box is None]
        # the empty picture that opens the track, at the time of its first subtitle, then the end
        assert blanks == [found[0].start, last.end]


class TestASubpictureThatNothingEnds:
    """A VobSub with no stop command, made by hand (``vobsub_support.py``): the decoder shows it
    for no time. Its picture and the empty one that takes it away come at one moment, and the
    file of one must not overwrite the other (the encoder of ffmpeg, always giving a stop command,
    cannot make such a stream)."""

    def test_the_picture_survives_the_empty_one_that_comes_at_its_time(
        self, tmp_path: Path
    ) -> None:
        cues = [Subpicture(1000), Subpicture(4000, 300), Subpicture(9000, 200)]
        got = extract(vobsub_mkv(tmp_path / "nostop.mkv", cues), tmp_path / "out")
        for subpicture in cues:
            at_that_time = [f.box is not None for f in got.only if f.ms == subpicture.time_ms]
            assert any(at_that_time), got.only  # a file for the picture, whatever comes after

    def test_the_files_of_one_millisecond_are_in_the_order_the_decoder_made_them(
        self, tmp_path: Path
    ) -> None:
        source = vobsub_mkv(tmp_path / "nostop.mkv", [Subpicture(1000)])
        extract(source, tmp_path / "out")
        names = [path.name for ms, path in frame_files(tmp_path / "out" / "t0") if ms == 1000]
        assert len(names) >= 2  # the picture and the empty one that takes it away
        assert names == [f"{16_000 + rank}.png" for rank in range(len(names))]

    def test_a_stop_after_no_time_is_the_same_thing(self, tmp_path: Path) -> None:
        cues = [Subpicture(1000, stop_after=0), Subpicture(4000, stop_after=150)]
        got = extract(vobsub_mkv(tmp_path / "zero.mkv", cues), tmp_path / "out")
        shown = [f for f in got.only if f.ms in (1000, 4000)]
        assert any(f.box is not None for f in shown if f.ms == 1000)
        assert any(f.box is not None for f in shown if f.ms == 4000)


class TestADvbSubtitle:
    def test_in_a_transport_stream_with_a_video_each_cue_comes_at_its_time(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """The recording's clock starts at 1.4 s (the muxer's delay): the clip's clock starts at
        its picture. A 20 second picture, a 12 second subtitle."""
        source = bitmap_stream("dvb", "ts", video=(720, 576))
        got = extract(source, tmp_path)
        assert got.facts.video_size == (720, 576)
        assert got.facts.origin_s == pytest.approx(1.4, abs=0.1)
        found = displays(got.only)
        assert_at_the_cues(found, CUES, shift_ms=got.facts.origin_s * 1000)

    def test_the_copies_of_the_old_canvas_do_not_make_displays(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """Before each change the old canvas is sent again, a tick before it: more pictures
        than displays, and no extra display."""
        got = extract(bitmap_stream("dvb", "mkv"), tmp_path)
        frames = got.frames[0]
        assert len(frames) > 2 * len(CUES) + 2  # the repeats are there
        assert_at_the_cues(displays(frames), CUES)

    def test_a_recording_that_does_not_start_at_zero(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """A broadcast capture counts from an hour or so: the times are the picture's, and the
        progress is of the video, not of a clock that begins an hour before it."""
        fractions: list[float] = []
        source = bitmap_stream("dvb", "ts", video=(720, 576), offset=3600.0)
        got = extract(source, tmp_path, on_fraction=fractions.append)
        assert got.facts.origin_s == pytest.approx(3601.4, abs=0.1)
        assert_at_the_cues(displays(got.only), CUES, shift_ms=got.facts.origin_s * 1000)
        assert fractions == sorted(fractions)
        assert fractions[-1] == 1.0
        assert all(0.0 <= fraction <= 1.0 for fraction in fractions)

    def test_a_subtitle_alone_has_no_picture_to_count_from(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        got = extract(bitmap_stream("dvb", "ts"), tmp_path)
        assert got.facts.video_size is None
        assert got.facts.origin_s == 0.0
        assert got.facts.declared == {}  # DVB does not say its canvas


class TestADvdVob:
    def test_the_subtitle_comes_a_second_after_the_picture_on_the_clock_of_the_clip(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """A VOB: the picture starts at 0.533 s and the first subtitle at 1.533 s. Without
        ``-copyts`` the extraction counts from the first subtitle (0, 3, 5, 8 s: a second
        early); and the clip counts from the picture."""
        source = bitmap_stream("dvd", "vob", video=(720, 480))
        got = extract(source, tmp_path)
        assert got.facts.codecs == {2: "dvd_subtitle"}
        assert got.facts.origin_s == pytest.approx(0.533, abs=0.01)
        found = displays(got.only)
        # the times of the files are those of the VOB ...
        assert found[0].start / 1000 == pytest.approx(1.0 + got.facts.origin_s, abs=0.02)
        # ... and the clip's are a second after the picture, the times of the cues
        shift = got.facts.origin_s * 1000
        assert_at_the_cues(found, CUES, shift_ms=shift)
        assert [(d.start - shift) / 1000 for d in found] == pytest.approx(
            [1.0, 4.0, 6.0, 9.0], abs=0.02
        )

    def test_a_vobsub_of_ntsc_without_a_size_lands_where_the_same_stream_with_one_does(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """The VOB says nothing of the canvas, the Matroska says 720 × 480: the same cues, drawn
        for 480 lines, are in the same place of the picture (not in the place that 576 lines
        would give them)."""
        vob = extract(bitmap_stream("dvd", "vob", video=(720, 480)), tmp_path / "vob")
        declared = extract(bitmap_stream("dvd", "mkv", video=(720, 480)), tmp_path / "mkv")
        for here, there in zip(displays(vob.only), displays(declared.only), strict=True):
            assert here.box == pytest.approx(there.box, abs=4)

    def test_a_vobsub_that_declares_no_size_is_given_the_dvd_canvas(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """In a VOB the stream says nothing of its canvas; ffmpeg would take the size of the
        picture. A 576-line subpicture over a 720p picture: without the canvas of the DVD the
        text, centered in a 720 wide canvas, would sit left of the middle of a 1280 wide one."""
        cues: list[Cue] = [(1.0, 3.0, "Au milieu", WHITE)]
        source = bitmap_stream("dvd", "vob", cues, canvas=(720, 576), video=(1280, 720))
        facts = probe_source(source)
        assert facts.video_size == (1280, 720) and facts.declared == {}
        index = next(iter(facts.codecs))
        assert canvas_override("dvd_subtitle", None, facts.video_size) == (720, 576)

        centers: dict[bool, float] = {}
        for given in (True, False):
            folder = tmp_path / str(given)
            groups = [CanvasGroup((720, 576) if given else None, [BitmapTrack(index, "t")])]
            rect = placement(facts.video_size, facts.sar, FRAME, copy=False)
            extract_bitmap_frames(
                source, groups, FRAME, rect, duration_s=5.0, folder=folder, start_s=facts.origin_s
            )
            (shown,) = displays(shown_frames(folder / "t", FRAME))
            centers[given] = (shown.box[0] + shown.box[2]) / 2
        assert centers[True] == pytest.approx(960, abs=30)
        assert centers[False] < 700  # what ffmpeg's own guess does to it

    def test_an_anamorphic_picture_takes_the_subtitle_with_it(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """A 4:3 DVD (720 × 480, pixels 8:9) fills 1440 of the 1920 columns of the frame, and
        so does its subtitle: nothing is drawn in the bars."""
        source = bitmap_stream("dvd", "vob", video=(720, 480), aspect="4:3")
        got = extract(source, tmp_path)
        assert got.facts.sar.numerator * 9 == got.facts.sar.denominator * 8
        assert got.rect == Rect(240, 0, 1440, 1080)
        for frame in got.only:
            if frame.box is not None:
                assert frame.box[0] >= 240 - 2 and frame.box[2] <= 1680 + 2
        first = displays(got.only)[0]
        assert abs((first.box[0] + first.box[2]) / 2 - 960) < 40

    def test_a_widescreen_picture_has_the_whole_frame(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        source = bitmap_stream("dvd", "vob", video=(720, 480), aspect="16:9")
        got = extract(source, tmp_path)
        assert got.rect == Rect(0, 0, 1920, 1080)


class TestTheClockOfTheClip:
    def test_a_sound_that_starts_before_the_picture_moves_the_origin_when_it_is_used(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        """The clip counts from the earliest start of the streams it takes, which ffmpeg does:
        the file below has a sound 0.33 s before its picture."""
        source = bitmap_stream("dvb", "ts", video=(320, 240), audio_lead=0.3)
        picture = probe_source(source).origin_s
        with_sound = probe_source(source, [1]).origin_s
        assert picture - with_sound == pytest.approx(0.33, abs=0.02)
        assert probe_source(source, [5]).origin_s == picture  # no such sound: no change
        starts = {}
        for name, mapped in (
            ("picture", ["-map", "0:v"]),
            ("both", ["-map", "0:v", "-map", "0:a"]),
        ):
            clip = tmp_path / f"{name}.ts"
            command = [
                "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source),
                *mapped, "-c", "copy", "-f", "mpegts", str(clip),
            ]  # fmt: skip
            subprocess.run(command, check=True, timeout=60)
            starts[name] = _start_times(clip)
        # taking the sound, the picture begins that long after the clip's zero ...
        assert starts["both"]["video"] - starts["both"]["audio"] == pytest.approx(
            picture - with_sound, abs=0.02
        )
        # ... and taking the picture alone, at zero (the clip's zero is the muxer's own delay)
        assert starts["picture"]["video"] - starts["both"]["audio"] == pytest.approx(0.0, abs=0.06)

    def test_the_delay_of_the_encoder_of_a_sound_is_not_a_lead(self, tmp_path: Path) -> None:
        """A Matroska file whose sound is AAC starts that sound at -21 ms (the 1024 samples that
        its encoder adds): the clip made from it begins with the picture (the disc built from such
        a file is checked in ``tests/integration/test_bitmap_subtitles.py``), so the subtitles are
        counted from the picture, not from 21 ms before it."""
        source = tmp_path / "film.mkv"
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y",
                "-f", "lavfi", "-i", "color=c=gray:size=320x240:rate=24000/1001:duration=2",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
                "-map", "0:v", "-map", "1:a", "-c:v", "mpeg2video", "-c:a", "aac", str(source),
            ],
            check=True, timeout=120,
        )  # fmt: skip
        assert _start_times(source)["audio"] == pytest.approx(
            -0.021, abs=0.002
        )  # what the file says
        assert probe_source(source, [1]).origin_s == 0.0
        # the same movie copied into another file: the muxer puts every start after 0, the picture
        # at 21 ms and the delay of the sound at 0, and the sound is heard with the picture
        copied = tmp_path / "copied.mkv"
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source),
             "-map", "0", "-c", "copy", str(copied)],
            check=True, timeout=120,
        )  # fmt: skip
        starts = _start_times(copied)
        assert (starts["video"], starts["audio"]) == pytest.approx((0.021, 0.0), abs=0.002)
        assert probe_source(copied, [1]).origin_s == pytest.approx(0.021, abs=0.002)


def _start_times(clip: Path) -> dict[str, float]:
    done = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,start_time",
         "-of", "csv=p=0", str(clip)],
        capture_output=True, text=True, check=True, timeout=60,
    )  # fmt: skip
    found = {}
    for line in done.stdout.split():
        kind, _, start = line.partition(",")
        if kind in ("video", "audio") and start:
            found[kind] = float(start.strip(","))
    return found


class TestSeveralTracksAndTheRunsAroundThem:
    def test_two_tracks_of_a_file_are_read_by_one_process(
        self, bitmap_stream: BitmapStreams, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        first: list[Cue] = [(1.0, 3.0, "Piste un", YELLOW), (5.0, 7.0, "Encore", YELLOW)]
        second: list[Cue] = [(2.0, 4.0, "Piste deux", CYAN), (4.5, 5.5, "Fin", CYAN)]
        both = bitmap_stream.join(
            bitmap_stream("dvd", "mkv", first), bitmap_stream("dvd", "mkv", second)
        )
        runs: list[list[str]] = []
        real = sub2video.run_ffmpeg

        def spy(command: Sequence[str | Path], **options: Any) -> None:
            runs.append([str(part) for part in command])
            real(command, **options)

        monkeypatch.setattr(sub2video, "run_ffmpeg", spy)
        got = extract(both, tmp_path)
        assert len(runs) == 1
        assert runs[0].count("-i") == 1  # one read of the source
        assert sorted(got.frames) == [0, 1]
        assert_at_the_cues(displays(got.frames[0]), first)
        assert_at_the_cues(displays(got.frames[1]), second)
        assert near(
            the_fill(opaque_colors(tmp_path / "t0", displays(got.frames[0])[0].start)), YELLOW
        )
        assert near(
            the_fill(opaque_colors(tmp_path / "t1", displays(got.frames[1])[0].start)), CYAN
        )

    def test_a_relative_path_leads_to_the_source_though_ffmpeg_runs_elsewhere(
        self, bitmap_stream: BitmapStreams, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source = bitmap_stream("dvd", "mkv")
        (tmp_path / "here").mkdir()
        (tmp_path / "here" / "film.mkv").write_bytes(source.read_bytes())
        monkeypatch.chdir(tmp_path / "here")
        got = extract(Path("film.mkv"), tmp_path / "frames")
        assert_at_the_cues(displays(got.frames[0]), CUES)

    def test_a_cancellation_stops_ffmpeg_and_leaves_no_process(
        self,
        bitmap_stream: BitmapStreams,
        tmp_path: Path,
        spawned: list[subprocess.Popen[str]],
    ) -> None:
        source = bitmap_stream("dvd", "mkv")
        group = [CanvasGroup(None, [BitmapTrack(0, "t0")])]
        with pytest.raises(OperationCancelled):
            extract_bitmap_frames(
                source, group, FRAME, Rect(0, 0, *FRAME),
                duration_s=12.0, folder=tmp_path, cancel=lambda: True,
            )  # fmt: skip
        assert spawned
        assert all(process.poll() is not None for process in spawned)

    def test_a_file_that_is_not_a_video_is_an_ffmpeg_error_not_a_crash(
        self, tmp_path: Path
    ) -> None:
        source = tmp_path / "film.mkv"
        source.write_text("this is not a video", encoding="utf-8")
        group = [CanvasGroup(None, [BitmapTrack(0, "t0")])]
        with pytest.raises(FfmpegError, match=r"film\.mkv"):
            extract_bitmap_frames(
                source, group, FRAME, Rect(0, 0, *FRAME), duration_s=1.0, folder=tmp_path / "out"
            )

    def test_the_folders_hold_only_the_pictures_of_the_run(
        self, bitmap_stream: BitmapStreams, tmp_path: Path
    ) -> None:
        got = extract(bitmap_stream("dvd", "mkv"), tmp_path)
        names = [path.name for _, path in frame_files(got.folder / "t0")]
        assert len(names) == len(list((got.folder / "t0").iterdir()))  # nothing else is there
        assert all(re.fullmatch(r"-?[0-9]+\.png", name) for name in names)


def test_the_command_that_ran_is_the_one_that_is_built(
    bitmap_stream: BitmapStreams, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[list[str]] = []
    real = sub2video.run_ffmpeg

    def spy(command: Sequence[str | Path], **options: Any) -> None:
        seen.append([str(part) for part in command])
        real(command, **options)

    monkeypatch.setattr(sub2video, "run_ffmpeg", spy)
    source = bitmap_stream("dvd", "mkv")
    extract(source, tmp_path)
    groups = [CanvasGroup(None, [BitmapTrack(0, "t0")])]
    assert seen[0] == bitmap_command(
        seen[0][0], source.absolute(), groups, FRAME, Rect(0, 0, *FRAME)
    )
