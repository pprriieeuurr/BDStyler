"""The picture of a title at an instant, without Qt: which titles can show one, which picture sits
at which instant, and the pictures kept.
"""

from __future__ import annotations

import math
import os
import random
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.core import frames
from bdstyler.core.frames import (
    BACKGROUND_WIDTH,
    DEFAULT_BUDGET,
    FrameCache,
    FrameFit,
    FrameKey,
    FrameSource,
    Unavailable,
    availability,
    background_key,
    extract_for_preview,
    frame_index,
    frame_key,
    frame_source,
    frame_time_ms,
    keep_offset,
    last_frame_index,
    last_frame_ms,
    snap,
    step_frames,
    step_seconds,
    unavailable_text,
)
from bdstyler.encoders.ffmpeg import Frame, NoFrameError, extract_frame
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.encoders.tools import VIDEO_INPUT
from bdstyler.models import Deinterlace, EncodingMode, FrameRate, ScanType, Title
from bdstyler.tasks import OperationCancelled

TitleFactory = Callable[..., Title]

FPS_23_976 = Fraction(24000, 1001)
#: The rates of the discs, and the frame rates that the analysis snaps to.
RATES = [
    Fraction(24),
    FPS_23_976,
    Fraction(25),
    Fraction(30000, 1001),
    Fraction(50),
    Fraction(60000, 1001),
]


def source_at(fps: Fraction = FPS_23_976, duration_ms: int = 600_000) -> FrameSource:
    return FrameSource(
        path=Path("film.mkv"),
        stream=0,
        duration_ms=duration_ms,
        fps=fps,
        interlaced=False,
        stamp=(1, 2),
    )


# --------------------------------------------------------------------------- #
# availability / frame_source
# --------------------------------------------------------------------------- #
def test_a_slot_shows_no_picture(analysed_title: TitleFactory) -> None:
    title = analysed_title()
    title.source_path = None  # a template's slot waiting for its video
    assert availability(title) is Unavailable.SLOT
    assert frame_source(title) is Unavailable.SLOT
    assert availability(Title()) is Unavailable.SLOT


def test_a_video_that_was_not_analysed_shows_no_picture(analysed_title: TitleFactory) -> None:
    title = analysed_title()
    title.media = None
    assert availability(title) is Unavailable.NOT_ANALYSED
    assert availability(Title(source_path=Path("film.mkv"))) is Unavailable.NOT_ANALYSED


@pytest.mark.parametrize("duration_ms", [0, -1])
def test_a_video_without_duration_is_not_analysed(
    analysed_title: TitleFactory, duration_ms: int
) -> None:
    assert availability(analysed_title(duration_ms)) is Unavailable.NOT_ANALYSED


def test_a_file_without_video_shows_no_picture(analysed_title: TitleFactory) -> None:
    title = analysed_title()
    assert title.media is not None
    title.media.video = None
    assert availability(title) is Unavailable.NO_VIDEO
    assert frame_source(title) is Unavailable.NO_VIDEO


def test_an_analysed_title_can_show_a_picture(analysed_title: TitleFactory) -> None:
    assert availability(analysed_title(write=False)) is None


def test_availability_touches_no_file(
    analysed_title: TitleFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    # asked after every edit of the project: the model alone answers
    titles = [analysed_title(), analysed_title(write=False), Title()]

    def refuse(*args: object, **kwargs: object) -> None:
        pytest.fail("a file was looked at")

    monkeypatch.setattr(os, "stat", refuse)
    monkeypatch.setattr(Path, "stat", refuse)
    assert [availability(title) for title in titles] == [None, None, Unavailable.SLOT]


def test_the_reason_comes_before_the_file(analysed_title: TitleFactory) -> None:
    # a title that cannot show a picture is not told "missing" for lack of a file
    title = analysed_title(0, write=False)
    assert frame_source(title) is Unavailable.NOT_ANALYSED


def test_the_source_of_an_existing_file(analysed_title: TitleFactory) -> None:
    title = analysed_title(5_400_000, index=2, scan_type=ScanType.INTERLACED)
    path = title.source_path
    assert path is not None
    info = path.stat()
    assert frame_source(title) == FrameSource(
        path=path,
        stream=2,
        duration_ms=5_400_000,
        fps=FPS_23_976,
        interlaced=True,
        stamp=(info.st_mtime_ns, info.st_size),
    )


def test_a_progressive_video_is_not_deinterlaced(analysed_title: TitleFactory) -> None:
    found = frame_source(analysed_title())
    assert isinstance(found, FrameSource)
    assert not found.interlaced


@pytest.mark.parametrize(
    ("scan_type", "choice", "deinterlaced"),
    [
        (ScanType.INTERLACED, Deinterlace.AUTO, True),
        (ScanType.INTERLACED, Deinterlace.OFF, False),
        (ScanType.INTERLACED, Deinterlace.ON, True),
        (ScanType.INTERLACED, Deinterlace.FIELDS, True),  # kept on the disc, shown whole
        (ScanType.PROGRESSIVE, Deinterlace.AUTO, False),
        (ScanType.PROGRESSIVE, Deinterlace.OFF, False),
        (ScanType.PROGRESSIVE, Deinterlace.ON, True),  # a file wrongly flagged: what ON is for
    ],
)
def test_the_picture_is_deinterlaced_as_the_encoding_will_deinterlace_the_video(
    analysed_title: TitleFactory, scan_type: ScanType, choice: Deinterlace, deinterlaced: bool
) -> None:
    title = analysed_title(scan_type=scan_type)
    title.deinterlace = choice
    found = frame_source(title)
    assert isinstance(found, FrameSource)
    assert found.interlaced is deinterlaced
    assert frame_key(found, 1_000, 640).deinterlace is deinterlaced


@pytest.mark.parametrize("choice", [Deinterlace.AUTO, Deinterlace.OFF])
def test_a_title_that_is_copied_is_shown_as_the_encoding_that_replaces_the_copy_would(
    analysed_title: TitleFactory, choice: Deinterlace
) -> None:
    # a copy keeps the fields of an interlaced source, as the native 1080i of the title does and
    # as a player or a TV shows them: whole pictures. The picture of the preview is a still that
    # follows the choice of the title, not what the copy codes
    title = analysed_title(scan_type=ScanType.INTERLACED)
    title.encoding = EncodingMode.REMUX
    title.deinterlace = choice
    found = frame_source(title)
    assert isinstance(found, FrameSource)
    assert found.interlaced is (choice is Deinterlace.AUTO)


@pytest.mark.parametrize(
    ("own", "expected"),
    [(89_000, 89_000), (None, 90_000), (0, 90_000), (-5, 90_000)],
)
def test_the_duration_is_that_of_the_video_stream_when_it_is_known(
    analysed_title: TitleFactory, own: int | None, expected: int
) -> None:
    found = frame_source(analysed_title(90_000, duration_ms=own))
    assert isinstance(found, FrameSource)
    assert found.duration_ms == expected


def test_a_picture_that_comes_late_is_reached_to_its_end(analysed_title: TitleFactory) -> None:
    title = analysed_title(91_000, duration_ms=90_000)  # an MP4 whose picture starts 1 s late
    assert title.media is not None and title.media.video is not None
    title.media.video.end_ms = 91_000

    found = frame_source(title)

    assert isinstance(found, FrameSource)
    assert found.duration_ms == 91_000
    assert found.late


@pytest.mark.parametrize(
    ("video", "irregular"),
    [
        ({}, False),  # the average rate is unknown
        ({"average_frame_rate": FrameRate(24_000, 1001)}, False),
        ({"average_frame_rate": FrameRate(12)}, True),  # a screen recording
        ({"frame_rate": None}, True),
        ({"frame_rate": FrameRate(90_000)}, True),  # a rate that no millisecond can tell
    ],
)
def test_the_pictures_of_a_variable_rate_are_not_on_the_grid(
    analysed_title: TitleFactory, video: dict[str, object], irregular: bool
) -> None:
    found = frame_source(analysed_title(**video))
    assert isinstance(found, FrameSource)
    assert found.irregular is irregular
    assert not found.late


def test_a_replaced_file_has_another_stamp(analysed_title: TitleFactory) -> None:
    title = analysed_title()
    first = frame_source(title)
    assert title.source_path is not None
    title.source_path.write_bytes(b"another, longer, video")
    second = frame_source(title)
    assert isinstance(first, FrameSource)
    assert isinstance(second, FrameSource)
    assert first.stamp != second.stamp
    assert frame_source(title) == second  # the same file twice: the same stamp


def test_a_file_that_is_not_there_is_missing(analysed_title: TitleFactory, tmp_path: Path) -> None:
    assert frame_source(analysed_title(write=False)) is Unavailable.MISSING
    title = analysed_title()
    title.source_path = tmp_path  # a folder is not a video
    assert frame_source(title) is Unavailable.MISSING


def test_a_path_that_cannot_exist_is_missing(analysed_title: TitleFactory) -> None:
    title = analysed_title()
    title.source_path = Path("film\0.mkv")  # a hand-edited project file
    assert frame_source(title) is Unavailable.MISSING


def test_a_video_without_rate_is_stepped_at_25_a_second(analysed_title: TitleFactory) -> None:
    found = frame_source(analysed_title(frame_rate=None))
    assert isinstance(found, FrameSource)
    assert found.fps == 25


@pytest.mark.parametrize(("rate", "kept"), [(500, True), (501, False), (90_000, False)])
def test_a_rate_that_milliseconds_cannot_tell_is_not_used(
    analysed_title: TitleFactory, rate: int, kept: bool
) -> None:
    found = frame_source(analysed_title(frame_rate=FrameRate(rate)))
    assert isinstance(found, FrameSource)
    assert found.fps == (rate if kept else 25)


# --------------------------------------------------------------------------- #
# unavailable_text
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("reason", "text"),
    [
        (Unavailable.SLOT, "Ce titre attend encore sa vidéo."),
        (Unavailable.NOT_ANALYSED, "La vidéo n'est pas encore analysée."),
        (Unavailable.NO_VIDEO, "Ce fichier ne contient pas de vidéo."),
        (Unavailable.MISSING, "Le fichier vidéo est introuvable."),
    ],
)
def test_the_words_for_a_title_that_cannot_show_a_picture(
    reason: Unavailable, text: str, language: None
) -> None:
    assert unavailable_text(reason) == text
    i18n.install("en")
    assert unavailable_text(reason) != text


def test_every_reason_has_its_own_words() -> None:
    assert len({unavailable_text(reason) for reason in Unavailable}) == len(Unavailable)


# --------------------------------------------------------------------------- #
# Arithmetic of the pictures
# --------------------------------------------------------------------------- #
def times(fps: Fraction, count: int = 6) -> list[int]:
    return [frame_time_ms(source_at(fps), index) for index in range(count)]


def test_the_instants_of_the_first_pictures() -> None:
    assert times(FPS_23_976) == [0, 41, 83, 125, 166, 208]
    assert times(Fraction(25)) == [0, 40, 80, 120, 160, 200]
    assert times(Fraction(30000, 1001)) == [0, 33, 66, 100, 133, 166]
    assert times(Fraction(60000, 1001)) == [0, 16, 33, 50, 66, 83]


@pytest.mark.parametrize("fps", RATES, ids=str)
def test_a_picture_is_found_again_from_its_instant(fps: Fraction) -> None:
    source = source_at(fps)
    wrong = [
        index
        for index in range(200_001)
        if frame_index(source, frame_time_ms(source, index)) != index
    ]
    assert wrong == []


@pytest.mark.parametrize("fps", RATES, ids=str)
def test_an_instant_gives_the_first_picture_at_or_after_it(fps: Fraction) -> None:
    source = source_at(fps)
    for time_ms in range(20_000):
        index = frame_index(source, time_ms)
        assert frame_time_ms(source, index) >= time_ms
        assert index == 0 or frame_time_ms(source, index - 1) < time_ms


def test_a_typed_instant_is_the_picture_at_or_after_it() -> None:
    source = source_at()
    assert frame_index(source, 10_000) == 240  # 240 shows at 10010 ms
    assert frame_time_ms(source, 240) == 10_010
    assert snap(source, 10_000) == 10_010
    assert step_frames(source, 10_000, 1) == 10_051
    assert frame_index(source, 0) == 0
    assert snap(source, 0) == 0


def test_the_last_picture_of_a_video() -> None:
    source = source_at(duration_ms=89_964)  # 2157 pictures at 23.976
    assert last_frame_index(source) == 2156
    assert last_frame_ms(source) == frame_time_ms(source, 2156) == 89_923
    assert frame_index(source, last_frame_ms(source)) == 2156


@pytest.mark.parametrize("fps", RATES, ids=str)
def test_the_last_picture_does_not_depend_on_how_the_duration_was_rounded(fps: Fraction) -> None:
    # N pictures last N / fps seconds, which the analysis gives as a whole number of ms
    for count in range(1, 3001):
        exact = Fraction(count * 1000) / fps
        for duration_ms in (math.floor(exact), round(exact), math.ceil(exact)):
            source = source_at(fps, duration_ms)
            assert last_frame_index(source) == count - 1, (count, duration_ms)
            # no picture ends after the video, to within the rounding of its duration
            end = Fraction(last_frame_ms(source)) + Fraction(1000) / fps
            assert end <= duration_ms + 1


@pytest.mark.parametrize("duration_ms", [0, 1, 20])
def test_a_video_shorter_than_a_picture_has_one(duration_ms: int) -> None:
    source = source_at(Fraction(25), duration_ms)
    assert last_frame_index(source) == 0
    assert last_frame_ms(source) == 0


def test_an_instant_is_kept_within_the_video() -> None:
    source = source_at(duration_ms=89_964)
    assert snap(source, -5) == 0
    assert snap(source, 10**12) == last_frame_ms(source)
    assert snap(source, last_frame_ms(source)) == last_frame_ms(source)
    assert snap(source, last_frame_ms(source) + 1) == last_frame_ms(source)


@pytest.mark.parametrize("fps", RATES, ids=str)
def test_snapping_twice_changes_nothing(fps: Fraction) -> None:
    source = source_at(fps, 10_000)
    for time_ms in range(-50, 10_100, 3):
        snapped = snap(source, time_ms)
        assert 0 <= snapped <= last_frame_ms(source)
        assert snap(source, snapped) == snapped


# --------------------------------------------------------------------------- #
# Steps
# --------------------------------------------------------------------------- #
def test_stepping_by_pictures() -> None:
    source = source_at()
    assert [step_frames(source, 0, count) for count in (0, 1, 2, 3)] == [0, 41, 83, 125]
    at = 0
    for expected in (41, 83, 125):
        at = step_frames(source, at, 1)
        assert at == expected
    assert step_frames(source, 125, -3) == 0


def test_a_step_from_an_instant_between_two_pictures_keeps_its_offset() -> None:
    source = source_at()
    # 20 000 ms is between pictures 479 and 480: a step moves by as many pictures' time
    assert keep_offset(source, 20_000, step_frames(source, 20_000, 1)) == 20_041
    assert keep_offset(source, 20_000, step_frames(source, 20_000, -1)) == 19_958
    there = keep_offset(source, 20_000, step_seconds(source, 20_000, 10))
    assert there == 30_010  # 240 pictures later
    # on the grid, the grid as it is
    assert keep_offset(source, 41, step_frames(source, 41, 1)) == 83
    # within the video
    assert keep_offset(source, 10, step_frames(source, 10, -1)) == 0
    last = last_frame_ms(source)
    assert keep_offset(source, last - 1, step_frames(source, last - 1, 10)) == last - 1  # there


def picture_shown(pictures: list[Fraction], time_ms: int) -> int:
    """The picture that shows at ``time_ms``: the first at or after it, within half a
    millisecond (``frame_command``).
    """
    return next(n for n, time in enumerate(pictures) if time * 1000 >= time_ms - Fraction(1, 2))


@pytest.mark.parametrize("rate", [Fraction(24_000, 1001), Fraction(30_000, 1001), Fraction(50)])
# 10 ms and half a second: a picture that starts after its sound, the grid then not being that of
# the pictures
@pytest.mark.parametrize("late_ms", [0, 10, 500])
@pytest.mark.parametrize("rounded", [False, True], ids=["exact times", "milliseconds"])
def test_a_step_from_the_picture_that_shows_goes_to_each_picture_once(
    rate: Fraction, late_ms: int, rounded: bool
) -> None:
    source = source_at(rate, duration_ms=30_000)
    pictures = [Fraction(late_ms, 1000) + n / rate for n in range(int(30 * rate))]
    if rounded:  # a Matroska file keeps its times in whole milliseconds
        pictures = [Fraction(math.floor(time * 1000 + Fraction(1, 2)), 1000) for time in pictures]
    for picture in (25, 100, 101, 143, 250):
        # an instant at its picture, just after it (the next one then shows), between two
        at = math.floor(pictures[picture] * 1000)
        for offset in (-20, -1, 0, 1, 2, 10):
            here = at + offset
            start = picture_shown(pictures, here)
            for step in (1, -1, 24, -24):
                target = step_frames(source, here, step)
                there = keep_offset(source, here, target, pictures[start])
                assert picture_shown(pictures, there) == start + step, (picture, offset, step)
            # one picture after another, forward then back
            instant, shown = here, start
            for step in (1, 1, 1, 1, 1, -1, -1, -1, -1, -1, -1):
                target = step_frames(source, instant, step)
                instant = keep_offset(source, instant, target, pictures[shown])
                shown += step
                assert picture_shown(pictures, instant) == shown, (picture, offset)


def held(source: FrameSource, pictures: list[Fraction], start_ms: int, step: int) -> list[int]:
    """The pictures that an arrow held from ``start_ms`` shows, press after press, until the
    cursor stops.
    """
    instant, shown = start_ms, [picture_shown(pictures, start_ms)]
    while True:
        target = step_frames(source, instant, step)
        there = keep_offset(source, instant, target, pictures[shown[-1]])
        if there == instant:
            return shown
        instant = there
        shown.append(picture_shown(pictures, instant))
        assert len(shown) < 10 * len(pictures), "the arrow never stops"


@pytest.mark.parametrize(
    "rate", [FPS_23_976, Fraction(25), Fraction(30_000, 1001), Fraction(60_000, 1001)]
)
@pytest.mark.parametrize("late_ms", [1, 39, 500, 1213, 2251])
def test_the_arrows_go_through_a_late_video_to_both_its_ends(rate: Fraction, late_ms: int) -> None:
    count = 100
    pictures = [Fraction(late_ms, 1000) + n / rate for n in range(count)]
    end = math.floor(late_ms + count * 1000 / rate + Fraction(1, 2))  # as the analysis reads it
    source = replace(source_at(rate, duration_ms=end), late=True)

    assert picture_shown(pictures, last_frame_ms(source)) == count - 1  # the slider's end
    assert snap(source, end) == last_frame_ms(source)
    assert held(source, pictures, 0, 1) == list(range(count))
    back = held(source, pictures, last_frame_ms(source), -1)
    assert back[:count] == list(reversed(range(count)))
    assert set(back[count:]) <= {0}  # through the time before the first picture, to 0


def test_a_step_of_a_picture_goes_to_the_next_one_of_a_variable_rate() -> None:
    # a screen recording: the base rate is 30000/1001, the pictures come now and then
    rate = Fraction(30_000, 1001)
    pictures = [n / rate for n in (0, 1, 2, 5, 6, 12, 13, 14, 20)]
    source = replace(source_at(rate, duration_ms=701), irregular=True)  # 21 periods

    seen = held(source, pictures, 0, 1)

    assert seen[: len(pictures)] == list(range(len(pictures)))
    assert set(seen[len(pictures) :]) <= {len(pictures) - 1}  # then to the slider's end


def test_a_step_before_the_first_picture_goes_back_in_time() -> None:
    source = source_at()
    first = Fraction(1)  # the picture starts one second after the sound
    assert keep_offset(source, 200, step_frames(source, 200, -1), first) == 158
    assert keep_offset(source, 200, step_frames(source, 200, 1), first) == 1040


def test_a_step_starts_from_the_picture_that_is_shown() -> None:
    source = source_at()
    assert step_frames(source, 10_000, 0) == 10_010  # 10 000 ms shows picture 240
    assert step_frames(source, 10_000, 1) == 10_051
    assert step_frames(source, 10_000, -1) == 9_968
    assert step_seconds(source, 10_000, 0) == 10_010


def test_steps_stop_at_the_ends_of_the_video() -> None:
    source = source_at(duration_ms=89_964)
    last = last_frame_ms(source)
    assert step_frames(source, 0, -1) == 0
    assert step_frames(source, 0, -(10**9)) == 0
    assert step_frames(source, last, 1) == last
    assert step_frames(source, 0, 10**9) == last
    assert step_seconds(source, 0, -1) == 0
    assert step_seconds(source, 0, -600) == 0
    assert step_seconds(source, last, 1) == last
    assert step_seconds(source, last - 100, 10) == last
    assert step_seconds(source, 0, 10**6) == last


@pytest.mark.parametrize(
    ("fps", "second", "ten_seconds"),
    [
        (Fraction(24), 1000, 10_000),
        (FPS_23_976, 1001, 10_010),  # 24 pictures
        (Fraction(25), 1000, 10_000),
        (Fraction(30000, 1001), 1001, 10_010),  # 30 pictures
        (Fraction(50), 1000, 10_000),
        (Fraction(60000, 1001), 1001, 9_993),  # 60 pictures, then 599 (599.4 make 10 s)
    ],
    ids=str,
)
def test_a_second_is_the_pictures_that_make_one(
    fps: Fraction, second: int, ten_seconds: int
) -> None:
    source = source_at(fps)
    assert step_seconds(source, 0, 1) == second
    assert step_seconds(source, 0, 10) == ten_seconds
    assert step_seconds(source, ten_seconds, -10) == 0


@pytest.mark.parametrize("fps", RATES, ids=str)
@pytest.mark.parametrize("seconds", [1, 10, 60])
def test_a_step_back_returns_to_the_picture_of_a_step_forward(fps: Fraction, seconds: int) -> None:
    source = source_at(fps, 600_000)
    for start in range(0, 20_000, 7):  # unaligned starts too
        there = step_seconds(source, start, seconds)
        assert there > start or seconds == 0
        assert step_seconds(source, there, -seconds) == snap(source, start)


def test_a_step_is_at_least_one_picture() -> None:
    # a still image every 10 s: a second rounds to no picture, the step still moves
    source = source_at(Fraction(1, 10), 600_000)
    assert step_seconds(source, 0, 1) == 10_000
    assert step_seconds(source, 10_000, -1) == 0


def test_steps_never_leave_the_video() -> None:
    source = source_at(Fraction(30000, 1001), 61_000)
    last = last_frame_ms(source)
    chance = random.Random(22)
    at = 0
    for _ in range(2_000):
        if chance.random() < 0.5:
            at = step_frames(source, at, chance.choice([-240, -24, -1, 1, 24, 240]))
        else:
            at = step_seconds(source, at, chance.choice([-60, -10, -1, 1, 10, 60]))
        assert 0 <= at <= last
        assert snap(source, at) == at


# --------------------------------------------------------------------------- #
# Against real clips: what the arithmetic calls a picture is one
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg and ffprobe not in the PATH",
)
@pytest.mark.parametrize("container", ["mkv", "mp4", "ts", "m2ts"])
@pytest.mark.parametrize("rate", ["24000/1001", "60000/1001"])
def test_the_pictures_of_a_real_clip_are_where_the_arithmetic_says(
    container: str,
    rate: str,
    numbered_clip: Callable[..., Path],
    reference_frames: Callable[[Path, int], list[bytes]],
) -> None:
    # 7.3 s: the analysis gives 7307 or 7308 ms according to the container (the rounding that
    # the last picture has to bear), and the instants are those the interface asks for
    clip = numbered_clip(container, seconds=7.3, fps=rate)
    pictures = reference_frames(clip, 64)
    source = frame_source(Title(source_path=clip, media=probe_media(clip)))
    assert isinstance(source, FrameSource)
    assert source.fps == Fraction(rate)
    assert last_frame_index(source) == len(pictures) - 1
    for typed_ms in (0, 2500, 5555, last_frame_ms(source)):
        index = frame_index(source, typed_ms)
        for time_ms in (typed_ms, snap(source, typed_ms)):  # what was typed, what is shown
            assert extract_frame(clip, time_ms / 1000, width=64).rgba == pictures[index], time_ms
    # the one after the last picture is not there
    with pytest.raises(NoFrameError):
        extract_frame(clip, frame_time_ms(source, last_frame_index(source) + 1) / 1000, width=64)


# --------------------------------------------------------------------------- #
# FrameKey
# --------------------------------------------------------------------------- #
def test_the_key_of_a_picture(analysed_title: TitleFactory) -> None:
    found = frame_source(analysed_title(scan_type=ScanType.INTERLACED, index=1))
    assert isinstance(found, FrameSource)
    key = frame_key(found, 10_010, 640)
    assert key == FrameKey(
        path=found.path,
        stamp=found.stamp,
        stream=1,
        time_ms=10_010,
        width=640,
        deinterlace=True,
    )
    assert frame_key(found, 10_010, 640) == key
    assert hash(frame_key(found, 10_010, 640)) == hash(key)


def test_the_first_picture_of_the_video_behind_a_menu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    video = tmp_path / "loop.mp4"
    assert background_key(video) is None
    assert background_key(tmp_path) is None  # not a file
    video.write_bytes(b"x")
    status = video.stat()
    key = background_key(video)
    assert key == FrameKey(
        video,
        (status.st_mtime_ns, status.st_size),
        0,
        0,
        BACKGROUND_WIDTH,
        True,
        background=True,
    )
    asked: list[tuple[Path, float, dict[str, object]]] = []

    def extract(path: Path, time_s: float, **options: object) -> Frame:
        asked.append((path, time_s, options))
        return Frame(1, 1, bytes(4))

    monkeypatch.setattr(frames, "extract_frame", extract)
    extract_for_preview(key, lambda: False)
    ((path, time_s, options),) = asked
    assert (path, time_s, options["stream"], options["width"]) == (video, 0.0, "V:0", 1280)
    assert options["flagged_only"] and options["input_options"] == VIDEO_INPUT


def test_a_key_of_the_first_six_fields_is_a_preview() -> None:
    # the fields that came with the thumbnails (2.2.0) have a default: older callers still work
    key = FrameKey(Path("film.mkv"), (1, 2), 0, 1000, 640, False)
    assert (key.height, key.fit) == (None, FrameFit.WIDTH)
    assert key == FrameKey(Path("film.mkv"), (1, 2), 0, 1000, 640, False, None, FrameFit.WIDTH)
    assert key == frame_key(source_at(), 1000, 640)
    assert (frame_key(source_at(), 1000, 640).height, frame_key(source_at(), 1000, 640).fit) == (
        None,
        FrameFit.WIDTH,
    )


def test_the_key_of_a_thumbnail_holds_its_height_and_its_fit() -> None:
    key = frame_key(source_at(), 1000, 300, 150, FrameFit.COVER)
    assert key == FrameKey(Path("film.mkv"), (1, 2), 0, 1000, 300, False, 150, FrameFit.COVER)
    assert (key.width, key.height, key.fit) == (300, 150, FrameFit.COVER)
    assert frame_key(source_at(), 1000, 300, 150, FrameFit.COVER) == key
    assert hash(frame_key(source_at(), 1000, 300, 150, FrameFit.COVER)) == hash(key)


def test_a_thumbnail_never_meets_a_preview_of_the_same_width_and_instant() -> None:
    # one cache, one dictionary of failed keys: the size and the fit tell the pictures apart
    source = source_at()
    preview = frame_key(source, 1000, 300)
    thumbnail = frame_key(source, 1000, 300, 150, FrameFit.COVER)
    others = [
        frame_key(source, 1000, 300, 151, FrameFit.COVER),  # another height
        frame_key(source, 1000, 300, 150, FrameFit.WIDTH),  # another fit, same height
        frame_key(source, 1000, 300, None, FrameFit.COVER),  # another fit, no height
    ]
    assert len({preview, thumbnail, *others}) == 2 + len(others)
    cache = FrameCache()
    cache.put(thumbnail, picture())
    assert cache.get(preview) is None and cache.get(thumbnail) is not None


def test_pictures_that_differ_have_keys_that_differ() -> None:
    source = source_at()
    key = frame_key(source, 1000, 640)
    others = [
        frame_key(source, 1001, 640),
        frame_key(source, 1000, 320),
        frame_key(source, 1000, 640, 360, FrameFit.COVER),
        *(
            frame_key(replace(source, **change), 1000, 640)
            for change in (
                {"path": Path("other.mkv")},
                {"stamp": (1, 3)},
                {"stamp": (2, 2)},
                {"stream": 1},
                {"interlaced": True},
            )
        ),
    ]
    assert len({key, *others}) == len(others) + 1


def test_the_key_does_not_depend_on_the_length_or_the_rate() -> None:
    # what makes a picture is the file and the instant, not how the preview counts pictures
    assert frame_key(source_at(Fraction(25), 5), 1000, 640) == frame_key(source_at(), 1000, 640)


# --------------------------------------------------------------------------- #
# The picture of a key
# --------------------------------------------------------------------------- #
def test_the_picture_of_a_key_is_extracted_with_what_the_key_says(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[tuple[object, ...]] = []
    picture = Frame(1, 1, bytes(4))

    def extract(source: Path, time_s: float, **options: object) -> Frame:
        asked.append((source, time_s, options))
        return picture

    monkeypatch.setattr(frames, "extract_frame", extract)
    key = FrameKey(Path("film.mkv"), (1, 2), 2, 1234, 640, True)

    def never() -> bool:
        return False

    assert extract_for_preview(key, never) is picture
    assert asked == [
        (
            Path("film.mkv"),
            1.234,
            {
                "stream": 2,
                "width": 640,
                "height": None,
                "fit": FrameFit.WIDTH,
                "deinterlace": True,
                "cancel": never,
            },
        )
    ]


def test_the_picture_of_a_thumbnail_key_is_asked_at_its_size_and_covers_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[dict[str, object]] = []

    def extract(source: Path, time_s: float, **options: object) -> Frame:
        asked.append({"source": source, "time_s": time_s, **options})
        return Frame(1, 1, bytes(4))

    monkeypatch.setattr(frames, "extract_frame", extract)
    key = frame_key(source_at(), 2500, 300, 150, FrameFit.COVER)

    def never() -> bool:
        return False

    extract_for_preview(key, never)
    assert asked == [
        {
            "source": Path("film.mkv"),
            "time_s": 2.5,
            "stream": 0,
            "width": 300,
            "height": 150,
            "fit": FrameFit.COVER,
            "deinterlace": False,
            "cancel": never,
        }
    ]


def test_a_stop_reaches_the_extraction(monkeypatch: pytest.MonkeyPatch) -> None:
    def extract(source: Path, time_s: float, *, cancel: Callable[[], bool], **_: object) -> Frame:
        if cancel():
            raise OperationCancelled
        return Frame(1, 1, bytes(4))

    monkeypatch.setattr(frames, "extract_frame", extract)
    with pytest.raises(OperationCancelled):
        extract_for_preview(FrameKey(Path("film.mkv"), (1, 2), 0, 0, 640, False), lambda: True)


def test_the_picture_of_a_key_on_a_real_clip(
    numbered_clip: Callable[..., Path],
    reference_frames: Callable[[Path, int], list[bytes]],
) -> None:
    clip = numbered_clip("mkv", fps=25)
    status = clip.stat()
    key = FrameKey(clip, (status.st_mtime_ns, status.st_size), 0, 2000, 64, False)
    picture = extract_for_preview(key, lambda: False)
    assert (picture.width, picture.height) == (64, 36)
    assert picture.rgba == reference_frames(clip, 64)[50]  # 2.000 s at 25 a second


def cropped(rgba: bytes, width: int, rows: range, columns: range) -> bytes:
    """The part of a picture of ``width`` pixels that ``rows`` and ``columns`` hold."""
    stride = width * 4
    return b"".join(
        rgba[row * stride + columns.start * 4 : row * stride + columns.stop * 4] for row in rows
    )


@pytest.mark.parametrize(
    ("size", "columns", "rows"),
    [
        ((64, 36), range(64), range(36)),  # the size of the picture: nothing is cropped
        ((40, 36), range(12, 52), range(36)),  # narrower: the sides are cropped, centred
        ((64, 20), range(64), range(8, 28)),  # lower: the top and the bottom are cropped
    ],
)
def test_the_picture_of_a_thumbnail_key_on_a_real_clip_is_the_size_of_the_box(
    numbered_clip: Callable[..., Path],
    reference_frames: Callable[[Path, int], list[bytes]],
    size: tuple[int, int],
    columns: range,
    rows: range,
) -> None:
    clip = numbered_clip("mkv", fps=25)
    status = clip.stat()
    key = FrameKey(
        clip, (status.st_mtime_ns, status.st_size), 0, 2000, size[0], False, size[1], FrameFit.COVER
    )
    picture = extract_for_preview(key, lambda: False)
    assert (picture.width, picture.height) == size
    # the 50th picture (2.000 s at 25 a second), the part that covers the box and no other
    expected = cropped(reference_frames(clip, 64)[50], 64, rows, columns)
    assert picture.rgba == expected


# --------------------------------------------------------------------------- #
# FrameCache
# --------------------------------------------------------------------------- #
def key_at(time_ms: int = 0, **changes: object) -> FrameKey:
    fields: dict[str, object] = {
        "path": Path("film.mkv"),
        "stamp": (1, 2),
        "stream": 0,
        "time_ms": time_ms,
        "width": 640,
        "deinterlace": False,
    }
    return FrameKey(**{**fields, **changes})  # type: ignore[arg-type]


def picture(size: int = 8) -> Frame:
    """A picture of ``size`` bytes (a multiple of 4)."""
    return Frame(1, size // 4, bytes(size))


def test_a_picture_is_given_back() -> None:
    cache = FrameCache()
    frame = picture()
    assert cache.get(key_at()) is None
    cache.put(key_at(), frame)
    assert cache.get(key_at()) is frame
    assert len(cache) == 1
    assert cache.nbytes == 8


def test_the_budget_of_the_cache_is_48_mib() -> None:
    assert DEFAULT_BUDGET == 48 * 1024 * 1024
    cache = FrameCache()
    frame = Frame(640, 360, bytes(640 * 360 * 4))
    for time_ms in range(60):
        cache.put(key_at(time_ms), frame)
    assert len(cache) == 54  # 54 pictures of 921,600 bytes, not 55
    assert cache.nbytes == 54 * 640 * 360 * 4 <= DEFAULT_BUDGET
    assert cache.get(key_at(5)) is None
    assert cache.get(key_at(6)) is frame


def test_the_oldest_picture_goes_first() -> None:
    cache = FrameCache(24)
    for time_ms in range(3):
        cache.put(key_at(time_ms), picture())
    cache.put(key_at(3), picture())
    assert [cache.get(key_at(time_ms)) is None for time_ms in range(4)] == [
        True,
        False,
        False,
        False,
    ]


def test_reading_a_picture_keeps_it_longer() -> None:
    cache = FrameCache(24)
    for time_ms in range(3):
        cache.put(key_at(time_ms), picture())
    assert cache.get(key_at(0)) is not None  # the oldest becomes the newest
    cache.put(key_at(3), picture())
    assert [cache.get(key_at(time_ms)) is None for time_ms in range(4)] == [
        False,
        True,
        False,
        False,
    ]


def test_a_big_picture_drops_as_many_as_it_needs() -> None:
    cache = FrameCache(24)
    for time_ms in range(3):
        cache.put(key_at(time_ms), picture())
    cache.put(key_at(3), picture(16))
    assert len(cache) == 2
    assert cache.nbytes == 24
    assert cache.get(key_at(0)) is None
    assert cache.get(key_at(1)) is None
    assert cache.get(key_at(2)) is not None
    assert cache.get(key_at(3)) is not None


def test_a_picture_put_twice_weighs_once() -> None:
    cache = FrameCache(24)
    cache.put(key_at(), picture())
    cache.put(key_at(), picture())
    assert (len(cache), cache.nbytes) == (1, 8)
    newer = picture(16)
    cache.put(key_at(), newer)  # replaced: the bytes follow
    assert (len(cache), cache.nbytes) == (1, 16)
    assert cache.get(key_at()) is newer


def test_putting_a_picture_again_makes_it_the_newest() -> None:
    cache = FrameCache(16)
    cache.put(key_at(0), picture())
    cache.put(key_at(1), picture())
    cache.put(key_at(0), picture())
    cache.put(key_at(2), picture())
    assert [cache.get(key_at(time_ms)) is None for time_ms in range(3)] == [False, True, False]


def test_a_picture_bigger_than_the_budget_is_not_kept() -> None:
    cache = FrameCache(16)
    cache.put(key_at(0), picture())
    cache.put(key_at(1), picture(24))
    assert cache.get(key_at(1)) is None
    assert cache.get(key_at(0)) is not None  # and nothing was dropped for it
    assert cache.nbytes == 8
    cache.put(key_at(2), picture(16))  # as big as the budget: kept
    assert cache.get(key_at(2)) is not None
    assert cache.get(key_at(0)) is None


def test_a_cache_without_budget_keeps_nothing() -> None:
    cache = FrameCache(0)
    cache.put(key_at(), picture())
    assert (cache.get(key_at()), len(cache), cache.nbytes) == (None, 0, 0)
    with pytest.raises(ValueError, match="budget"):
        FrameCache(-1)


@pytest.mark.parametrize(
    "changes",
    [
        {"path": Path("other.mkv")},
        {"stamp": (1, 3)},
        {"stamp": (2, 2)},
        {"stream": 1},
        {"time_ms": 1},
        {"width": 320},
        {"deinterlace": True},
    ],
    ids=lambda changes: next(iter(changes)),
)
def test_another_file_instant_size_or_filter_is_another_picture(changes: dict[str, object]) -> None:
    cache = FrameCache()
    cache.put(key_at(), picture())
    assert cache.get(key_at(**changes)) is None
    assert cache.get(key_at()) is not None


def test_a_cache_can_be_emptied() -> None:
    cache = FrameCache()
    for time_ms in range(3):
        cache.put(key_at(time_ms), picture())
    cache.clear()
    assert (len(cache), cache.nbytes, cache.get(key_at(0))) == (0, 0, None)
    cache.put(key_at(), picture())  # and used again
    assert cache.nbytes == 8


# --------------------------------------------------------------------------- #
# No Qt
# --------------------------------------------------------------------------- #
def test_the_rules_and_the_extraction_import_without_qt() -> None:
    # the Android application bundles them (everything but gui/), and it has neither Qt nor the
    # disc writer
    code = (
        "import sys\n"
        "import bdstyler.core.frames, bdstyler.encoders.ffmpeg, bdstyler.encoders.runner\n"
        "print(','.join(m for m in ('PySide6', 'shiboken6', 'bdmvkit', 'udfkit') "
        "if m in sys.modules))\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == ""


def test_the_picture_behind_a_menu_of_a_real_video(
    numbered_clip: Callable[..., Path],
) -> None:
    key = background_key(numbered_clip("mkv", fps=25))
    assert key is not None
    picture = extract_for_preview(key, lambda: False)
    assert (picture.width, picture.height) == (BACKGROUND_WIDTH, 720)
