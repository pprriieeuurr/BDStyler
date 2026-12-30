"""A picture that comes after the start of its clip (a sound that leads it): what ffprobe's
answer says of it, and what the writer makes of the clip and of the chapters. The disc itself is
written in ``tests/integration/test_late_picture.py``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.bdmvkit_writer import _ClipJob, _late_picture, _on_clip_clock
from bdstyler.bdmv.plan import STOP, TitlePlan
from bdstyler.encoders.ffprobe import PictureDelay, parse_delay

FPS = (25, 1)


def answer(
    container: str,
    video: dict[str, Any],
    *sounds: tuple[int, str],
    start: str | None = None,
    duration: str | None = None,
) -> dict[str, Any]:
    streams = [{"index": 0, "codec_type": "video", **video}]
    streams += [{"index": index, "codec_type": "audio", "start_time": at} for index, at in sounds]
    fmt = {"format_name": container, "start_time": start, "duration": duration}
    return {"format": fmt, "streams": streams}


def delay(data: dict[str, Any], *taken: int) -> PictureDelay:
    return parse_delay(data, Path("film"), taken)


class TestParseDelay:
    def test_a_transport_stream_counts_from_the_streams_that_the_clip_takes(self) -> None:
        data = answer(
            "mpegts",
            {"start_time": "2.400", "duration": "12.000"},
            (1, "1.400"),
            (2, "0.400"),
            start="0.400",
        )
        found = delay(data, 1)
        assert (found.picture_s, found.editor_s, found.end_s) == pytest.approx((1.0, 1.0, 13.0))
        assert delay(data).picture_s == 0  # no sound taken: the clip starts with the picture

    def test_a_sound_that_starts_later_delays_nothing(self) -> None:
        data = answer("mpegts", {"start_time": "1.4", "duration": "12"}, (1, "2.4"), start="1.4")
        assert delay(data, 1) == PictureDelay(0.0, 0.0, 12.0)

    def test_mp4_counts_from_the_start_of_the_file_as_its_editor_does(self) -> None:
        data = answer(
            "mov,mp4,m4a,3gp,3g2,mj2",
            {"start_time": "1.0", "duration": "12.0"},
            (1, "0.0"),
            start="0.0",
        )
        assert delay(data, 1) == PictureDelay(1.0, 0.0, 13.0)

    @pytest.mark.parametrize(
        ("tags", "end"),
        [
            # ffmpeg: the DURATION of a stream is the time at which it ends
            ({"DURATION": "00:00:13.000000000"}, 13.0),
            # mkvmerge: its length, with the tags of its statistics
            ({"DURATION": "00:00:12.000000000", "_STATISTICS_TAGS": "BPS DURATION"}, 13.0),
            # a file of mkvmerge copied by ffmpeg: the statistics stay, the DURATION is an end
            ({"DURATION": "00:00:13.000000000", "_STATISTICS_TAGS-eng": "BPS"}, 13.01),
        ],
    )
    def test_the_end_of_a_matroska_picture(self, tags: dict[str, str], end: float) -> None:
        data = answer(
            "matroska,webm",
            {"start_time": "1.0", "tags": tags},
            (1, "0.0"),
            start="0.0",
            duration="13.010",
        )
        assert delay(data, 1).end_s == pytest.approx(end)

    def test_a_file_that_says_no_start_has_no_delay(self) -> None:
        assert delay(answer("h264", {}), 1) == PictureDelay()


def job(
    *chapters: float, duration_s: float = 12.0, copy: bool = False, fields_built: bool = False
) -> _ClipJob:
    title = TitlePlan(
        number=1,
        source_id="film",
        name="Film",
        source=Path("film.ts"),
        duration_s=duration_s,
        chapters=chapters,
        audio=(),
        subtitles=(),
        default_subtitle=None,
        end=STOP,
        fields_built=fields_built,
    )
    return _ClipJob(title=title, video_stream=0, tracks=(), duration_s=duration_s, copy=copy)


class TestLatePicture:
    def test_the_clip_of_a_capture_is_longer_and_its_chapters_later(self) -> None:
        late = _late_picture(job(0.0, 0.5, 2.0), PictureDelay(1.005, 1.005, 13.005), FPS)
        assert late.clip_s == pytest.approx(13.005)
        assert late.duration_s == 12.0
        # by the 25 pictures that the encoding delays the picture by, not by 1.005 s
        assert _on_clip_clock(late).title.chapters == pytest.approx((0.0, 1.5, 3.0))

    def test_a_copy_of_it_starts_on_its_first_picture(self) -> None:
        late = _late_picture(job(0.0, 2.0, copy=True), PictureDelay(1.005, 1.005, 13.005), FPS)
        assert _on_clip_clock(late).title.chapters == (0.0, 2.0)
        assert late.clip_s == pytest.approx(13.005)

    def test_an_editor_on_the_clock_of_the_file_keeps_the_times_of_an_encoding(self) -> None:
        late = _late_picture(job(0.0, 0.5, 4.0), PictureDelay(1.0, 0.0, 13.0), FPS)
        assert _on_clip_clock(late).title.chapters == (0.0, 0.5, 4.0)
        copied = _late_picture(job(0.0, 0.5, 4.0, copy=True), PictureDelay(1.0, 0.0, 13.0), FPS)
        assert _on_clip_clock(copied).title.chapters == (0.0, 0.0, 3.0)

    def test_less_than_half_a_picture_changes_nothing_on_the_clock_of_the_picture(self) -> None:
        before = job(0.0, 2.0)
        assert _late_picture(before, PictureDelay(0.019, 0.019, 12.019), FPS) is before

    @pytest.mark.parametrize("copy", [False, True])
    def test_less_than_half_a_picture_holds_nothing_and_moves_the_chapters_of_the_file(
        self, copy: bool
    ) -> None:
        # an MKV whose picture comes 10 ms late: the editor shows picture 50 at 2.01 s
        late = _late_picture(job(0.0, 2.01, copy=copy), PictureDelay(0.01, 0.0, 12.01), FPS)
        assert late.clip_s == late.duration_s
        assert _on_clip_clock(late).title.chapters == pytest.approx((0.0, 2.0))

    @pytest.mark.parametrize(
        ("late_s", "held"),
        [
            (0.019999, 0),
            (0.02, 1),
            (0.58, 15),  # summed in floating point, a hair short of half a picture
            # half a picture as ffprobe's times give it: the float difference is a hair short
            (0.12 - 0.1, 1),
            (600.02 - 600.0, 1),
        ],
    )
    def test_half_a_picture_counts_as_one(self, late_s: float, held: int) -> None:
        assert PictureDelay(picture_s=late_s).pictures(25.0) == held

    # the fit of built fields is at twice the rate of the disc (25 here): half a picture of the
    # fit is enough to hold one picture of the disc, and each two pictures of the fit make one
    @pytest.mark.parametrize(
        ("late_s", "held"),
        [(0.009, 0), (0.01, 1), (0.03, 1), (0.045, 1), (0.05, 2), (0.07, 2), (0.09, 3)],
    )
    def test_built_fields_hold_half_the_pictures_of_their_fit(
        self, late_s: float, held: int
    ) -> None:
        picture = PictureDelay(late_s, late_s, 12.0 + late_s)
        late = _late_picture(job(0.0, 2.0, fields_built=True), picture, FPS)
        assert _on_clip_clock(late).title.chapters == pytest.approx((0.0, 2.0 + held / 25))
        assert late.clip_s == pytest.approx(12.0 + (late_s if held else 0.0))

    def test_the_end_is_never_moved_by_more_than_the_delay(self) -> None:
        late = _late_picture(job(0.0), PictureDelay(1.0, 0.0, 30.0), FPS)
        assert late.clip_s == 13.0


def test_a_moved_chapter_is_never_rounded_past_its_picture() -> None:
    # picture 90 of a 29.97 capture whose picture comes one picture late: picture 91 of the clip,
    # at 91 * 1001 / 30000 = 3.0363666... s, which six decimals round up to 3.036367
    late = _late_picture(job(0.0, 3.003), PictureDelay(0.0222, 0.0222, 12.0222), (30000, 1001))
    moved = _on_clip_clock(late).title.chapters[1]
    assert float(f"{moved:.6f}") <= 91 * 1001 / 30000
    assert moved > 90 * 1001 / 30000
