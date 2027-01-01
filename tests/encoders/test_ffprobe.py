"""ffprobe analysis: JSON answer, errors, and a real file (if ffmpeg is installed)."""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.compliance import Verdict, check_media
from bdstyler.encoders.ffprobe import (
    DEEP_PROBE,
    FileStarts,
    MenuVideo,
    PictureDelay,
    ProbeError,
    file_starts,
    find_ffprobe,
    has_own_clock,
    header_command,
    late_sound_probing,
    parse_field_coding,
    parse_probe,
    parse_rotation,
    probe_command,
    probe_delay,
    probe_media,
    probe_menu_video,
    probe_rotation,
    probe_sound,
    run_probe,
    sounds_of_unknown_rate,
    truehd_cores,
)
from bdstyler.encoders.tools import SOUND_INPUT, VIDEO_INPUT
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FieldOrder,
    FrameRate,
    MediaInfo,
    ScanType,
    from_jsonable,
    to_jsonable,
)
from bdstyler.tasks import BackendUnavailableError

#: Typical ffprobe answer for an MKV made from a Blu-ray (abridged, real fields).
MKV: dict[str, Any] = {
    "streams": [
        {
            "index": 0,
            "codec_name": "h264",
            "profile": "High",
            "codec_type": "video",
            "width": 1920,
            "height": 1080,
            "pix_fmt": "yuv420p",
            "level": 41,
            "field_order": "progressive",
            "r_frame_rate": "24000/1001",
            "avg_frame_rate": "24000/1001",
            "display_aspect_ratio": "16:9",
            "disposition": {"default": 1, "attached_pic": 0},
            "tags": {"BPS": "25000000", "DURATION": "01:58:12.000000000"},
        },
        {
            "index": 1,
            "codec_name": "ac3",
            "codec_type": "audio",
            "sample_rate": "48000",
            "channels": 6,
            "bit_rate": "448000",
            "tags": {"language": "fre", "title": "VF 5.1"},
        },
        {
            "index": 2,
            "codec_name": "truehd",
            "codec_type": "audio",
            "sample_rate": "48000",
            "channels": 8,
            "tags": {"language": "eng", "BPS-eng": "3500000"},
        },
        {
            "index": 3,
            "codec_name": "dts",
            "profile": "DTS-HD MA",
            "codec_type": "audio",
            "sample_rate": "48000",
            "channels": 8,
            "tags": {"LANGUAGE": "ENG"},
        },
        {
            "index": 4,
            "codec_name": "hdmv_pgs_subtitle",
            "codec_type": "subtitle",
            "disposition": {"forced": 1},
            "tags": {"language": "fre"},
        },
        {"index": 5, "codec_name": "subrip", "codec_type": "subtitle", "tags": {"language": "eng"}},
        {
            "index": 6,
            "codec_name": "mjpeg",
            "codec_type": "video",
            "width": 600,
            "height": 900,
            "disposition": {"attached_pic": 1},
            "tags": {"filename": "cover.jpg"},
        },
    ],
    "chapters": [
        {"id": 2, "start_time": "600.500000", "tags": {"title": "Milieu"}},
        {"id": 1, "start_time": "0.000000", "tags": {"title": "Début"}},
    ],
    "format": {
        "format_name": "matroska,webm",
        "duration": "7092.000000",
        "size": "12345678901",
        "bit_rate": "13926000",
    },
}


class TestParse:
    def test_container_and_duration(self) -> None:
        info = parse_probe(json.dumps(MKV), Path("film.mkv"))
        assert info.path == Path("film.mkv")
        assert (info.container, info.duration_ms, info.size_bytes) == (
            "matroska,webm",
            7_092_000,
            12_345_678_901,
        )

    def test_video_skips_the_cover_picture(self) -> None:
        video = parse_probe(MKV, Path("film.mkv")).video
        assert video is not None
        assert (video.index, video.codec, video.profile, video.level) == (0, "h264", "High", "4.1")
        assert (video.width, video.height, video.frame_rate) == (1920, 1080, FPS_23_976)
        assert video.scan_type is ScanType.PROGRESSIVE
        assert (video.pixel_format, video.display_aspect_ratio) == ("yuv420p", "16:9")
        assert video.bit_rate == 25_000_000  # Matroska "BPS" statistic

    def test_the_video_stream_has_its_own_length(self) -> None:
        mkv = parse_probe(MKV, Path("film.mkv")).video
        assert mkv is not None and mkv.duration_ms == 7_092_000  # DURATION tag (Matroska)
        field = {"streams": [{"codec_type": "video", "codec_name": "h264", "duration": "59.5"}]}
        video = parse_probe(field, Path("x")).video
        assert video is not None and video.duration_ms == 59_500
        unknown = {
            "streams": [
                {"codec_type": "video", "duration": "N/A", "tags": {"DURATION": "bientôt"}},
            ]
        }
        video = parse_probe(unknown, Path("x")).video
        assert video is not None and video.duration_ms is None

    def test_audio_streams(self) -> None:
        audio = parse_probe(MKV, Path("film.mkv")).audio
        assert [(a.index, a.codec, a.channels, a.language) for a in audio] == [
            (1, "ac3", 6, "fre"),
            (2, "truehd", 8, "eng"),
            (3, "dts", 8, "eng"),  # upper-case tag: key and value normalized
        ]
        assert (audio[0].bit_rate, audio[0].title, audio[0].sample_rate) == (
            448_000,
            "VF 5.1",
            48_000,
        )
        assert audio[1].bit_rate == 3_500_000  # "BPS-eng"
        assert audio[2].profile == "DTS-HD MA"

    @pytest.mark.parametrize(
        ("fields", "depth", "layout"),
        [
            # What ffprobe 6.1 answers for a file of each kind (the fields it gives, as it gives
            # them: numbers and strings mixed, 0 for what it does not know).
            ({"codec_name": "pcm_s16le", "sample_fmt": "s16", "bits_per_sample": 16}, 16, None),
            (
                {
                    "codec_name": "pcm_s24le",
                    "sample_fmt": "s32",
                    "bits_per_sample": 24,
                    "bits_per_raw_sample": "24",
                },
                24,
                None,
            ),
            (
                {
                    "codec_name": "pcm_s32le",
                    "sample_fmt": "s32",
                    "bits_per_sample": 32,
                    "bits_per_raw_sample": "32",
                },
                32,
                None,
            ),
            (
                {
                    "codec_name": "flac",
                    "sample_fmt": "s16",
                    "bits_per_sample": 0,
                    "bits_per_raw_sample": "16",
                    "channel_layout": "stereo",
                },
                16,
                "stereo",
            ),
            (
                {
                    "codec_name": "flac",
                    "sample_fmt": "s32",
                    "bits_per_sample": 0,
                    "bits_per_raw_sample": "24",
                    "channel_layout": "5.1",
                },
                24,
                "5.1",
            ),
            (
                {
                    "codec_name": "alac",
                    "sample_fmt": "s16p",
                    "bits_per_sample": 0,
                    "bits_per_raw_sample": "16",
                    "channel_layout": "stereo",
                },
                16,
                "stereo",
            ),
            (
                {
                    "codec_name": "truehd",
                    "sample_fmt": "s32",
                    "bits_per_sample": 0,
                    "bits_per_raw_sample": "24",
                    "channel_layout": "5.1(side)",
                },
                24,
                "5.1(side)",
            ),
            (
                {
                    "codec_name": "mlp",
                    "sample_fmt": "s16",
                    "bits_per_sample": 0,
                    "bits_per_raw_sample": "16",
                    "channel_layout": "5.1",
                },
                16,
                "5.1",
            ),
            # no depth: a compressed sound has none, a 16-bit format says it by its samples
            (
                {"codec_name": "dts", "sample_fmt": "fltp", "channel_layout": "5.1(side)"},
                None,
                "5.1(side)",
            ),
            ({"codec_name": "ac3", "sample_fmt": "fltp", "bits_per_sample": 0}, None, None),
            ({"codec_name": "flac", "sample_fmt": "s16p", "bits_per_sample": 0}, 16, None),
            ({"codec_name": "flac", "sample_fmt": "s32", "bits_per_raw_sample": "N/A"}, None, None),
            ({"codec_name": "dts", "channel_layout": "unknown"}, None, None),
            ({"codec_name": "dts", "channel_layout": "N/A"}, None, None),
        ],
    )
    def test_the_depth_and_the_layout_of_a_sound(
        self, fields: dict[str, Any], depth: int | None, layout: str | None
    ) -> None:
        answer = {"streams": [{"index": 1, "codec_type": "audio", "channels": 2, **fields}]}
        (audio,) = parse_probe(answer, Path("son.mka")).audio
        assert (audio.bit_depth, audio.channel_layout) == (depth, layout)

    def test_an_analysis_that_says_neither_gives_none_of_them(self) -> None:
        for audio in parse_probe(MKV, Path("film.mkv")).audio:
            assert audio.bit_depth is None and audio.channel_layout is None

    def test_subtitles_and_chapters(self) -> None:
        info = parse_probe(MKV, Path("film.mkv"))
        assert [(s.index, s.codec, s.language, s.forced) for s in info.subtitles] == [
            (4, "hdmv_pgs_subtitle", "fre", True),
            (5, "subrip", "eng", False),
        ]
        assert [(c.time_ms, c.title) for c in info.chapters] == [(0, "Début"), (600_500, "Milieu")]

    @pytest.mark.parametrize(
        ("codec", "level", "expected"),
        [
            ("h264", 41, "4.1"),
            ("h264", 40, "4.0"),
            ("h264", 51, "5.1"),
            ("hevc", 123, "4.1"),
            ("hevc", 150, "5.0"),
            ("mpeg2video", 4, "High"),
            ("mpeg2video", 8, "Main"),
            ("vc1", 3, "3"),
            ("h264", -99, None),
        ],
    )
    def test_levels_are_readable(self, codec: str, level: int, expected: str | None) -> None:
        data = {"streams": [{"codec_type": "video", "codec_name": codec, "level": level}]}
        video = parse_probe(data, Path("x"))
        assert video.video is not None and video.video.level == expected

    def test_interlaced_and_fallback_frame_rate(self) -> None:
        data = {
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "h264",
                    "field_order": "tt",
                    "r_frame_rate": "0/0",
                    "avg_frame_rate": "25/1",
                }
            ]
        }
        video = parse_probe(data, Path("x")).video
        assert video is not None
        assert video.scan_type is ScanType.INTERLACED and video.frame_rate == FPS_25

    @pytest.mark.parametrize(
        ("field_order", "base", "average", "expected"),
        [
            # hand-written, not taken from a real PAFF file: ffprobe is said to count the fields
            # of an interlaced broadcast stream in its base rate (50) and the pictures in the
            # average (25); a stream that does so is a 25 pictures a second video
            ("tt", "50/1", "25/1", FPS_25),
            ("bb", "60000/1001", "30000/1001", FrameRate(30000, 1001)),
            # a progressive video keeps its base rate, whatever the average says
            ("progressive", "50/1", "25/1", FrameRate(50)),
            (None, "50/1", "25/1", FrameRate(50)),
            # an interlaced one whose average is not half of the base keeps the base rate
            ("tt", "25/1", "25/1", FPS_25),
            ("tt", "50/1", "24/1", FrameRate(50)),
            ("tt", "50/1", "0/0", FrameRate(50)),
            ("tt", "50/1", "N/A", FrameRate(50)),
            ("tt", "0/0", "25/1", FPS_25),
        ],
    )
    def test_the_rate_of_an_interlaced_video_counts_its_pictures_not_its_fields(
        self, field_order: Any, base: str, average: str, expected: FrameRate
    ) -> None:
        stream = {
            "codec_type": "video",
            "codec_name": "h264",
            "field_order": field_order,
            "r_frame_rate": base,
            "avg_frame_rate": average,
        }
        video = parse_probe({"streams": [stream]}, Path("x")).video
        assert video is not None and video.frame_rate == expected

    @pytest.mark.parametrize(
        ("field_order", "scan", "first"),
        [
            # the field that comes first is the first letter, whichever way the fields are stored
            # (measured on x264 and MPEG-2 sources: ``idet`` agrees, and a stream that x264 codes
            # top field first without a flag in each picture is read as ``tb``)
            ("tt", ScanType.INTERLACED, FieldOrder.TFF),
            ("tb", ScanType.INTERLACED, FieldOrder.TFF),
            ("bb", ScanType.INTERLACED, FieldOrder.BFF),
            ("bt", ScanType.INTERLACED, FieldOrder.BFF),
            ("progressive", ScanType.PROGRESSIVE, None),
            ("unknown", ScanType.PROGRESSIVE, None),
            ("TT", ScanType.PROGRESSIVE, None),
            ("", ScanType.PROGRESSIVE, None),
            (None, ScanType.PROGRESSIVE, None),
            (["tt"], ScanType.PROGRESSIVE, None),  # not a text: no answer, no crash
        ],
    )
    def test_the_order_of_the_fields_is_the_first_letter_of_ffprobes(
        self, field_order: Any, scan: ScanType, first: FieldOrder | None
    ) -> None:
        stream = {"codec_type": "video", "codec_name": "h264", "field_order": field_order}
        video = parse_probe({"streams": [stream]}, Path("x")).video
        assert video is not None
        assert (video.scan_type, video.field_order) == (scan, first)

    def test_a_stream_that_says_nothing_of_its_fields_is_progressive(self) -> None:
        video = parse_probe({"streams": [{"codec_type": "video"}]}, Path("x")).video
        assert video is not None
        assert video.scan_type is ScanType.PROGRESSIVE and video.field_order is None

    def test_missing_and_na_fields_do_not_break_the_analysis(self) -> None:
        data = {
            "format": {"duration": "N/A", "size": "N/A", "format_name": "N/A"},
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "duration": "12.5"},
                {"codec_type": "audio", "codec_name": "aac", "tags": {"language": "French"}},
                {"codec_type": "data", "codec_name": "bin_data"},
                "pas un objet",
            ],
        }
        info = parse_probe(data, Path("x"))
        assert info.container is None and info.size_bytes is None
        assert info.duration_ms == 12_500  # falls back on the duration of the video stream
        assert info.video is not None and info.video.frame_rate is None
        assert info.audio[0].language == "und"  # "French" is not an ISO 639 code
        assert info.audio[0].channels == 2 and info.audio[0].sample_rate == 48_000

    @pytest.mark.parametrize("value", ["nan", "-nan", "inf", "-inf", "1e999", "Infinity"])
    def test_values_that_are_no_quantity_count_as_missing(self, value: str) -> None:
        """A damaged file can make ffprobe write them: the analysis goes on without them."""
        data = {
            "format": {"duration": value, "size": value, "bit_rate": value},
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "duration": value, "level": value},
                {"codec_type": "audio", "codec_name": "ac3", "channels": value, "bit_rate": value},
            ],
            "chapters": [{"start_time": value}, {"start_time": "60.5"}],
        }
        info = parse_probe(data, Path("x"))
        assert (info.duration_ms, info.size_bytes) == (0, None)
        assert info.video is not None and info.video.duration_ms is None
        assert (info.audio[0].channels, info.audio[0].bit_rate) == (2, None)
        assert [chapter.time_ms for chapter in info.chapters] == [60_500]

    def test_the_bare_numbers_that_json_lets_through_too(self) -> None:
        answer = (
            '{"format": {"duration": NaN, "size": Infinity}, "chapters": [{"start_time": NaN}]}'
        )
        info = parse_probe(answer, Path("x"))
        assert (info.duration_ms, info.size_bytes, info.chapters) == (0, None, [])
        huge = '{"format": {"duration": %s}}' % ("9" * 400)  # an integer too large for a float
        assert parse_probe(huge, Path("x")).duration_ms == 0

    def test_chapters_at_instants_that_no_video_reaches_are_left_out(self) -> None:
        """A damaged file: the largest 64-bit number of microseconds, 100 hours, a negative
        instant. The last instant kept is the last one a timecode names, 99:59:59.999.
        """
        starts = ["9223372036854.775807", "360000.000000", "-5", "359999.999", "1e12", "60.5"]
        info = parse_probe({"chapters": [{"start_time": start} for start in starts]}, Path("x"))
        assert [chapter.time_ms for chapter in info.chapters] == [60_500, 359_999_999]
        assert from_jsonable(MediaInfo, to_jsonable(info)) == info

    @pytest.mark.parametrize(
        "value",
        ["9223372036854.775807", "99999999999999999999", 99999999999999999999, 2**53, -(2**63)],
    )
    def test_numbers_that_a_project_file_cannot_hold_count_as_missing(
        self, value: str | int
    ) -> None:
        """Kept, they were saved with the project, which could not be opened again."""
        video = {"codec_type": "video", "codec_name": "h264", "r_frame_rate": "25/1"}
        audio = {"codec_type": "audio", "codec_name": "ac3"}
        numbers = ("index", "duration", "bit_rate", "width", "height", "level")
        data = {
            "format": {"duration": value, "size": value},
            "streams": [
                video | dict.fromkeys(numbers, value),
                audio | dict.fromkeys(("index", "channels", "sample_rate", "bit_rate"), value),
                audio | {"tags": {"BPS": str(value)}},
                {"codec_type": "subtitle", "codec_name": "subrip", "index": value},
            ],
            "chapters": [{"start_time": value}],
        }
        info = parse_probe(data, Path("x"))
        assert (info.duration_ms, info.size_bytes, info.chapters) == (0, None, [])
        assert info.video is not None
        assert (info.video.index, info.video.width, info.video.height) == (0, 0, 0)
        assert (info.video.duration_ms, info.video.bit_rate, info.video.level) == (None,) * 3
        assert [(a.index, a.channels, a.sample_rate, a.bit_rate) for a in info.audio] == [
            (0, 2, 48_000, None)
        ] * 2
        assert info.subtitles[0].index == 0
        assert from_jsonable(MediaInfo, to_jsonable(info)) == info

    def test_a_duration_tag_without_end_counts_as_missing(self) -> None:
        for hours in ("99999999999999999", "9" * 400):
            stream = {"codec_type": "video", "tags": {"DURATION": f"{hours}:00:00.000000000"}}
            info = parse_probe({"streams": [stream]}, Path("x"))
            assert info.video is not None and info.video.duration_ms is None
        stream = {"codec_type": "video", "tags": {"DURATION": "00:01:00.041000000"}}
        info = parse_probe({"streams": [stream]}, Path("x"))
        assert info.video is not None and info.video.duration_ms == 60_041

    def test_a_file_without_video_has_none(self) -> None:
        info = parse_probe({"streams": [{"codec_type": "audio", "codec_name": "flac"}]}, Path("x"))
        assert info.video is None and len(info.audio) == 1

    def test_bad_answers_are_probe_errors(self) -> None:
        with pytest.raises(ProbeError, match="illisible"):
            parse_probe("{pas du json", Path("x.mkv"))
        with pytest.raises(ProbeError, match="inattendue"):
            parse_probe("[1, 2]", Path("x.mkv"))
        with pytest.raises(ProbeError, match="illisible"):  # an integer that Python will not read
            parse_probe('{"format": {"size": ' + "9" * 5000 + "}}", Path("x.mkv"))
        with pytest.raises(ProbeError, match="illisible"):
            parse_probe("[" * 200_000, Path("x.mkv"))


class TestPictureEnd:
    """Where the picture ends on the clock of the chapter editor, when it is later than its
    duration: the picture comes after the start of the file.
    """

    MP4 = "mov,mp4,m4a,3gp,3g2,mj2"
    MKV = "matroska,webm"

    @staticmethod
    def end(
        container: str,
        video: dict[str, object],
        start: str | None = "0.000000",
        muxer: str | None = None,
    ) -> int | None:
        fmt: dict[str, object] = {"format_name": container, "duration": "11.000000"}
        if start is not None:
            fmt["start_time"] = start
        if muxer is not None:
            fmt["tags"] = {"ENCODER": muxer}
        streams = [{"codec_type": "video", **video}]
        info = parse_probe({"format": fmt, "streams": streams}, Path("x"))
        assert info.video is not None
        return info.video.end_ms

    def test_a_picture_that_starts_after_its_sound_ends_that_much_later(self) -> None:
        late = {"start_time": "1.000000", "duration": "10.000000"}
        assert self.end(self.MP4, late) == 11_000
        # as mkvmerge writes it: the DURATION tag is the length of the stream
        tags = {"DURATION": "00:00:10.000000000", "_STATISTICS_WRITING_APP": "mkvmerge"}
        video = {"start_time": "1.000000", "tags": tags}
        assert self.end(self.MKV, video) == 11_000
        assert self.end(self.MKV, video, muxer="libebml v1.4.5 + libmatroska v1.7.1") == 11_000

    def test_statistics_copied_by_ffmpeg_do_not_make_its_duration_a_length(self) -> None:
        # a remux keeps the tags of mkvmerge but writes its own DURATION: where the stream ends
        tags = {"DURATION": "00:00:11.000000000", "_STATISTICS_WRITING_APP": "mkvmerge"}
        video = {"start_time": "1.000000", "tags": tags}
        assert self.end(self.MKV, video, muxer="Lavf61.7.100") is None

    def test_a_start_of_the_file_below_zero_counts(self) -> None:
        # the priming of a sound: the picture at 0 comes after the start of the file
        video = {"start_time": "0.000000", "duration": "10.000000"}
        assert self.end(self.MP4, video, "-0.023220") == 10_023

    @pytest.mark.parametrize(
        ("container", "video"),
        [
            (MP4, {"start_time": "0.000000", "duration": "10.000000"}),
            # the length that ffmpeg writes in Matroska is the end of the stream
            (MKV, {"start_time": "1.000000", "tags": {"DURATION": "00:00:11.000000000"}}),
            # the editor starts the clock of a transport stream at its first picture
            ("mpegts", {"start_time": "2.400000", "duration": "10.000000"}),
            # ASF says when the stream ends, not how long it lasts
            ("asf", {"start_time": "1.000000", "duration": "11.000000"}),
            ("avi", {"start_time": "1.000000", "duration": "10.000000"}),
            (MP4, {"duration": "10.000000"}),  # it does not say where it starts
            (MP4, {"start_time": "1.000000"}),  # nor how long it lasts
        ],
    )
    def test_no_end_is_told_where_the_duration_says_it(
        self, container: str, video: dict[str, object]
    ) -> None:
        assert self.end(container, video) is None


class TestRotation:
    """What a phone writes in a video recorded upright or upside down."""

    @staticmethod
    def answer(**video: object) -> str:
        streams = [
            {"index": 0, "codec_type": "video", **video},
            {"index": 1, "codec_type": "audio", "side_data_list": [{"rotation": 45}]},
        ]
        return json.dumps({"streams": streams})

    @pytest.mark.parametrize(
        ("video", "degrees"),
        [
            ({}, 0),
            ({"side_data_list": [{"side_data_type": "Display Matrix", "rotation": -90}]}, -90),
            ({"side_data_list": [{"side_data_type": "Display Matrix", "rotation": 90}]}, 90),
            ({"side_data_list": [{"rotation": 180}]}, -180),
            ({"side_data_list": [{"rotation": -180}]}, -180),
            ({"side_data_list": [{"rotation": 360}]}, 0),
            ({"side_data_list": [{"rotation": 270}]}, -90),
            ({"side_data_list": [{"side_data_type": "Content light level"}]}, 0),
            ({"side_data_list": [None, {"rotation": "N/A"}]}, 0),
            ({"tags": {"rotate": "90"}}, 90),  # as older FFmpeg wrote it
            ({"tags": {"ROTATE": "270"}}, -90),
            ({"side_data_list": [{"rotation": 0}], "tags": {"rotate": "90"}}, 0),
        ],
    )
    def test_the_rotation_of_the_stream(self, video: dict[str, Any], degrees: int) -> None:
        assert parse_rotation(self.answer(**video), 0, Path("a.mp4")) == degrees

    def test_a_stream_that_is_not_there_is_not_turned(self) -> None:
        assert parse_rotation(self.answer(), 7, Path("a.mp4")) == 0
        assert parse_rotation({}, 0, Path("a.mp4")) == 0

    def test_an_answer_that_is_not_one_is_a_probe_error(self) -> None:
        with pytest.raises(ProbeError):
            parse_rotation("not json", 0, Path("a.mp4"))

    def test_the_file_is_asked(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        source = tmp_path / "a.mp4"
        source.write_bytes(b"x")
        turned = self.answer(side_data_list=[{"rotation": 90}])

        def run(command: list[str], **options: Any) -> subprocess.CompletedProcess[str]:
            assert command[-1] == str(source)
            return subprocess.CompletedProcess(command, 0, turned, "")

        monkeypatch.setattr(subprocess, "run", run)
        assert probe_rotation(source, 0, ffprobe="ffprobe") == 90


class TestRun:
    def test_command_is_an_argument_list_ending_with_the_file(self) -> None:
        command = probe_command(Path("dossier avec espaces/film.mkv"), "/opt/ffprobe")
        assert command[0] == "/opt/ffprobe" and command[-1].endswith("film.mkv")
        assert {"-show_format", "-show_streams", "-show_chapters"} <= set(command)

    def test_a_sound_is_read_in_the_formats_of_sounds_only(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        source = tmp_path / "theme.mp3"
        source.write_bytes(b"x")
        seen: list[list[str]] = []

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            seen.append(command)
            return subprocess.CompletedProcess(command, 0, json.dumps(MKV), "")

        monkeypatch.setattr(subprocess, "run", run)
        probe_sound(source, ffprobe="ffprobe")
        (command,) = seen  # no second pass on the timing of its pictures
        assert command[-len(SOUND_INPUT) - 1 : -1] == list(SOUND_INPUT)
        assert "-format_whitelist" not in probe_command(source)

    def test_missing_ffprobe(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setattr(shutil, "which", lambda *a, **k: None)
        with pytest.raises(BackendUnavailableError, match="ffprobe"):
            probe_media(tmp_path / "x.mkv")

    def test_missing_file(self, tmp_path: Path) -> None:
        with pytest.raises(ProbeError, match="introuvable"):
            probe_media(tmp_path / "absent.mkv", ffprobe="ffprobe")

    def test_success_decodes_utf8(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        source = tmp_path / "film.mkv"
        source.write_bytes(b"x")
        seen: dict[str, Any] = {}

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            seen.update(kwargs, command=command)
            return subprocess.CompletedProcess(command, 0, json.dumps(MKV), "")

        monkeypatch.setattr(subprocess, "run", run)
        info = probe_media(source, ffprobe="ffprobe", timeout=5)
        assert info.video is not None and len(info.audio) == 3
        assert seen["encoding"] == "utf-8" and seen["timeout"] == 5 and "shell" not in seen

    def test_failure_reports_the_last_line_of_ffprobe(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        source = tmp_path / "abime.mkv"
        source.write_bytes(b"x")
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda command, **kw: subprocess.CompletedProcess(
                command, 1, "", "ligne 1\nInvalid data found when processing input\n"
            ),
        )
        with pytest.raises(ProbeError, match=r"« abime\.mkv » : Invalid data found"):
            probe_media(source, ffprobe="ffprobe")

    def test_the_executable_that_is_given_is_not_looked_up(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(shutil, "which", lambda *a, **k: pytest.fail("looked up"))
        assert find_ffprobe("/opt/ffprobe") == "/opt/ffprobe"

    def test_the_executable_is_the_first_on_the_path(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(shutil, "which", lambda name, *a, **k: f"/usr/bin/{name}")
        assert find_ffprobe() == "/usr/bin/ffprobe"
        monkeypatch.setattr(shutil, "which", lambda *a, **k: None)
        with pytest.raises(BackendUnavailableError, match="ffprobe"):
            find_ffprobe()

    def test_the_answer_is_given_unread(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """What a reader other than ``probe_media`` takes from ffprobe: the text, as it came."""
        source = tmp_path / "film.vob"
        source.write_bytes(b"x")
        seen: dict[str, Any] = {}

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            seen.update(kwargs, command=command)
            return subprocess.CompletedProcess(command, 0, "  not json at all\n", "")

        monkeypatch.setattr(subprocess, "run", run)
        assert run_probe(source, ffprobe="probe", timeout=7) == "  not json at all\n"
        assert seen["command"] == probe_command(source, "probe") and seen["timeout"] == 7

    def test_the_errors_of_the_run_are_those_of_the_analysis(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        with pytest.raises(ProbeError, match="introuvable"):
            run_probe(tmp_path / "absent.vob", ffprobe="probe")
        source = tmp_path / "film.vob"
        source.write_bytes(b"x")
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda command, **kw: subprocess.CompletedProcess(command, 1, "", "Invalid data\n"),
        )
        with pytest.raises(ProbeError, match="Invalid data"):
            run_probe(source, ffprobe="probe")

    def test_timeout_and_launch_errors(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        source = tmp_path / "lent.mkv"
        source.write_bytes(b"x")

        def too_slow(command: list[str], **kwargs: Any) -> Any:
            raise subprocess.TimeoutExpired(command, 1)

        monkeypatch.setattr(subprocess, "run", too_slow)
        with pytest.raises(ProbeError, match="n'a pas répondu"):
            probe_media(source, ffprobe="ffprobe", timeout=1)

        def cannot_start(command: list[str], **kwargs: Any) -> Any:
            raise OSError("accès refusé")

        monkeypatch.setattr(subprocess, "run", cannot_start)
        with pytest.raises(BackendUnavailableError, match="accès refusé"):
            probe_media(source, ffprobe="ffprobe")


#: ffprobe's hex dumps (``-show_data``) of the headers of two H.264 streams of 1920×1080 at 25
#: pictures a second made by x264 for a Blu-ray disc: progressive pictures coded as interlaced
#: (``fake-interlaced``) and progressive ones coded in frames; each as a transport stream carries
#: it (annex B) and as Matroska keeps it (avcC).
_FIELDS_ANNEXB = (
    "\n00000000: 0000 0001 6764 0029 acd9 0078 0447 de02  ....gd.)...x.G..\n"
    "00000010: 2000 0003 0020 0000 064c 9000 0262 5a00   .... ...L...bZ.\n"
    "00000020: 0131 2d49 2601 f183 1960 0000 0000 0168  .1-I&....`.....h\n"
    "00000030: ef8f cb                                  ...\n"
)
_FIELDS_AVCC = (
    "\n00000000: 0164 0029 ffe1 0026 6764 0029 acd9 0078  .d.)...&gd.)...x\n"
    "00000010: 0447 de02 2000 0003 0020 0000 064c 9000  .G.. .... ...L..\n"
    "00000020: 0262 5a00 0131 2d49 2601 f183 1960 0100  .bZ..1-I&....`..\n"
    "00000030: 0468 ef8f cbfd f8f8 00                   .h.......\n"
)
_FRAMES_ANNEXB = (
    "\n00000000: 0000 0001 6764 0029 acd9 4078 0227 e5c0  ....gd.)..@x.'..\n"
    "00000010: 4400 0003 0004 0000 0300 c83c 60c6 5800  D..........<`.X.\n"
    "00000020: 0000 0001 68ef bcb0                      ....h...\n"
)
_FRAMES_AVCC = (
    "\n00000000: 0164 0029 ffe1 001b 6764 0029 acd9 4078  .d.)....gd.)..@x\n"
    "00000010: 0227 e5c0 4400 0003 0004 0000 0300 c83c  .'..D..........<\n"
    "00000020: 60c6 5801 0004 68ef bcb0 fdf8 f800       `.X...h.......\n"
)


def header(dump: str) -> str:
    """ffprobe's answer to :func:`header_command`."""
    return json.dumps({"programs": [], "streams": [{"extradata": dump}]})


def dump_of(hexadecimal: str) -> str:
    """The lines of ffprobe's ``-show_data`` of these bytes: the hexadecimal column, padded to
    its full width, then the text.
    """
    data = bytes.fromhex(hexadecimal)
    lines = []
    for offset in range(0, len(data), 16):
        row = data[offset : offset + 16]
        column = " ".join(row[start : start + 2].hex() for start in range(0, len(row), 2))
        text = "".join(chr(byte) if 32 <= byte < 127 else "." for byte in row)
        lines.append(f"{offset:08x}: {column:<39}  {text}\n")
    return "\n" + "".join(lines)


class TestFieldCoding:
    """Whether a 1080p video at 25 or 29.97 is coded as interlaced all the same (PsF)."""

    @pytest.mark.parametrize(
        "dump, fields",
        [
            (_FIELDS_ANNEXB, True),
            (_FIELDS_AVCC, True),
            (_FRAMES_ANNEXB, False),
            (_FRAMES_AVCC, False),
        ],
        ids=["fields-annexb", "fields-avcc", "frames-annexb", "frames-avcc"],
    )
    def test_the_header_of_the_stream_says_it(self, dump: str, fields: bool) -> None:
        assert parse_field_coding(header(dump), Path("film.m2ts")) is fields

    def test_the_dumps_of_the_tests_are_those_of_ffprobe(self) -> None:
        line = "\n00000000: 0000 0001 6764 0029 acd9 0078 0447 de02  ....gd.)...x.G..\n"
        assert dump_of("0000000167640029acd900780447de02") == line
        assert dump_of("ef8fcb") == "\n00000000: ef8f cb                                  ...\n"

    @pytest.mark.parametrize(
        "answer",
        [
            {"streams": []},
            {"streams": [{}]},  # a stream without a header
            {"streams": [{"extradata": ""}]},
            {"streams": [{"extradata": dump_of("00000001 68efbcb0")}]},  # no SPS
            {"streams": [{"extradata": dump_of("00000001 6764")}]},  # cut short
            {"streams": [{"extradata": dump_of("01640029ffe00100 0468efbcb0")}]},  # avcC, no SPS
            {"streams": [{"extradata": dump_of("01640029ffe10026 6764")}]},  # avcC, cut short
            {"streams": [{"extradata": "\n00000000: zz  .\n"}]},  # no byte at all
        ],
        ids=str,
    )
    def test_a_header_that_cannot_be_read_says_nothing(self, answer: dict[str, Any]) -> None:
        assert parse_field_coding(answer, Path("film.m2ts")) is None

    def test_an_answer_that_is_none_is_refused(self) -> None:
        with pytest.raises(ProbeError, match="illisible"):
            parse_field_coding("not json", Path("film.m2ts"))

    @pytest.mark.parametrize("rate", ["25/1", "30000/1001"])
    def test_a_progressive_1080_video_at_25_or_29_97_is_asked(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, rate: str
    ) -> None:
        source = tmp_path / "film.m2ts"
        source.write_bytes(b"x")
        asked: list[list[str]] = []

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            if "-show_data" in command:
                asked.append(command)
                return subprocess.CompletedProcess(command, 0, header(_FIELDS_ANNEXB), "")
            stream = {**MKV["streams"][0], "r_frame_rate": rate, "avg_frame_rate": rate}
            return subprocess.CompletedProcess(command, 0, json.dumps({"streams": [stream]}), "")

        monkeypatch.setattr(subprocess, "run", run)
        video = probe_media(source, ffprobe="ffprobe").video
        assert video is not None
        assert video.scan_type is ScanType.PROGRESSIVE and video.interlaced_coding is True
        assert video.disc_scan is ScanType.INTERLACED
        assert asked == [header_command(source, 0, "ffprobe")]

    @pytest.mark.parametrize(
        "changes",
        [
            {},  # 23.976: a disc takes it progressive
            {"r_frame_rate": "50/1", "avg_frame_rate": "50/1"},
            {"r_frame_rate": "25/1", "avg_frame_rate": "25/1", "field_order": "tt"},
            {"r_frame_rate": "25/1", "avg_frame_rate": "25/1", "height": 720, "width": 1280},
            {"r_frame_rate": "25/1", "avg_frame_rate": "25/1", "width": 1440},
            {"r_frame_rate": "25/1", "avg_frame_rate": "25/1", "codec_name": "hevc"},
        ],
        ids=str,
    )
    def test_the_others_are_not(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, changes: dict[str, Any]
    ) -> None:
        source = tmp_path / "film.m2ts"
        source.write_bytes(b"x")

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            assert "-show_data" not in command
            if "-read_intervals" in command:  # the timing of a video at 50
                return subprocess.CompletedProcess(command, 0, "", "")
            stream = {**MKV["streams"][0], **changes}
            return subprocess.CompletedProcess(command, 0, json.dumps({"streams": [stream]}), "")

        monkeypatch.setattr(subprocess, "run", run)
        video = probe_media(source, ffprobe="ffprobe").video
        assert video is not None and video.interlaced_coding is None
        assert video.disc_scan is video.scan_type

    @pytest.mark.parametrize("failure", ["code", "timeout", "not json"])
    def test_an_analysis_does_not_fail_for_it(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, failure: str
    ) -> None:
        source = tmp_path / "film.m2ts"
        source.write_bytes(b"x")

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            if "-show_data" not in command:
                stream = {**MKV["streams"][0], "r_frame_rate": "25/1", "avg_frame_rate": "25/1"}
                reply = json.dumps({"streams": [stream]})
                return subprocess.CompletedProcess(command, 0, reply, "")
            if failure == "timeout":
                raise subprocess.TimeoutExpired(command, 1)
            code = 1 if failure == "code" else 0
            return subprocess.CompletedProcess(command, code, "nothing", "error")

        monkeypatch.setattr(subprocess, "run", run)
        video = probe_media(source, ffprobe="ffprobe").video
        assert video is not None and video.interlaced_coding is None


FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


@pytest.mark.integration
@pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required")
@pytest.mark.parametrize(
    "extension",
    ["mp3", "m4a", "aac", "flac", "ogg", "opus", "wav", "w64", "ac3", "eac3", "wma", "mka",
     "aiff", "caf", "au", "mp4", "mkv", "avi", "ts", "mpg", "flv"],
)  # fmt: skip
def test_a_sound_that_ffmpeg_writes_is_read_as_a_sound(extension: str, tmp_path: Path) -> None:
    """Every usual sound, and video files with sound, stay usable as the music of a menu."""
    assert FFMPEG is not None
    file = tmp_path / f"tone.{extension}"
    done = subprocess.run(
        [FFMPEG, "-v", "error", "-f", "lavfi", "-i", "sine=duration=0.5", str(file)],
        capture_output=True,
        check=False,
    )
    if done.returncode != 0:
        pytest.skip(f"this ffmpeg writes no {extension}")
    assert probe_sound(file).audio


@pytest.mark.integration
@pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required")
def test_a_real_file_is_analyzed_and_judged(tmp_path: Path) -> None:
    """An MKV made here: H.264 1080p23.976, AC-3 5.1, AAC stereo, SRT, two chapters."""
    assert FFMPEG is not None
    metadata = tmp_path / "chapitres.txt"
    metadata.write_text(
        ";FFMETADATA1\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=500\ntitle=Début\n"
        "[CHAPTER]\nTIMEBASE=1/1000\nSTART=500\nEND=1000\ntitle=Fin\n",
        encoding="utf-8",
    )
    subtitles = tmp_path / "st.srt"
    subtitles.write_text("1\n00:00:00,000 --> 00:00:00,800\nBonjour\n", encoding="utf-8")
    source = tmp_path / "essai.mkv"
    command = [
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=24000/1001:duration=1",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
        "-i", str(subtitles), "-i", str(metadata),
        "-map", "0:v", "-map", "1:a", "-map", "1:a", "-map", "2:s", "-map_chapters", "3",
        # "ultrafast" would give up the High tools (CABAC…): x264 would declare Baseline
        "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-ar", "48000",  # "sine" produces 44.1 kHz, which Blu-ray does not accept in AC-3
        "-c:a:0", "ac3", "-ac:a:0", "6", "-b:a:0", "448k",
        "-c:a:1", "aac", "-ac:a:1", "2",
        "-c:s", "srt",
        "-metadata:s:a:0", "language=fre", "-metadata:s:a:1", "language=eng",
        str(source),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)

    info = probe_media(source)
    assert info.container is not None and "matroska" in info.container
    assert info.video is not None
    assert (info.video.codec, info.video.profile) == ("h264", "High")
    assert (info.video.width, info.video.height, info.video.frame_rate) == (1920, 1080, FPS_23_976)
    assert [(a.codec, a.channels, a.language) for a in info.audio] == [
        ("ac3", 6, "fre"),
        ("aac", 2, "eng"),
    ]
    assert [s.codec for s in info.subtitles] == ["subrip"]
    assert [(c.time_ms, c.title) for c in info.chapters] == [(0, "Début"), (500, "Fin")]

    report = check_media(info)
    assert report.video is not None and report.video.verdict is Verdict.KEEP
    assert [check.verdict for check in report.audio] == [Verdict.KEEP, Verdict.CONVERT]
    assert report.subtitles[0].verdict is Verdict.CONVERT


class TestProbeMenuVideo:
    """The video behind a menu (since 2.8.0): read as a video only, its first picture stream,
    and the length of that stream."""

    @staticmethod
    def answers(monkeypatch: pytest.MonkeyPatch, *answers: tuple[int, str, str]) -> list[list[str]]:
        """ffprobe answering in turn (return code, output, error); the commands run."""
        seen: list[list[str]] = []
        waiting = iter(answers)

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            seen.append(command)
            code, out, err = next(waiting)
            return subprocess.CompletedProcess(command, code, out, err)

        monkeypatch.setattr(subprocess, "run", run)
        return seen

    @staticmethod
    def described(*streams: dict[str, Any], **file: Any) -> str:
        return json.dumps({"streams": list(streams), "format": file})

    @pytest.fixture
    def video(self, tmp_path: Path) -> Path:
        path = tmp_path / "loop.mp4"
        path.write_bytes(b"x")
        return path

    def test_the_first_video_that_is_not_a_cover(
        self, monkeypatch: pytest.MonkeyPatch, video: Path
    ) -> None:
        cover = {"index": 0, "codec_type": "video", "disposition": {"attached_pic": 1}}
        sound = {"index": 1, "codec_type": "audio", "duration": "99.0"}
        picture = {"index": 2, "codec_type": "video", "duration": "12.5"}
        seen = self.answers(
            monkeypatch, (0, self.described(cover, sound, picture, duration="99.0"), "")
        )
        assert probe_menu_video(video, ffprobe="ffprobe") == MenuVideo(2, 12.5)
        (command,) = seen
        assert command[-len(VIDEO_INPUT) - 1 : -1] == list(VIDEO_INPUT)

    def test_the_duration_of_matroska_is_in_a_tag(
        self, monkeypatch: pytest.MonkeyPatch, video: Path
    ) -> None:
        picture = {"index": 0, "codec_type": "video", "tags": {"DURATION": "00:01:02.500000000"}}
        self.answers(monkeypatch, (0, self.described(picture, duration="70.0"), ""))
        assert probe_menu_video(video, ffprobe="ffprobe").duration_s == 62.5

    def test_without_a_length_its_pictures_are_counted(
        self, monkeypatch: pytest.MonkeyPatch, video: Path
    ) -> None:
        picture = {"index": 3, "codec_type": "video"}
        counted = {"nb_read_packets": "150", "avg_frame_rate": "30000/1001"}
        seen = self.answers(
            monkeypatch,
            (0, self.described(picture, duration="70.0"), ""),
            (0, json.dumps({"streams": [counted]}), ""),
        )
        assert probe_menu_video(video, ffprobe="ffprobe") == MenuVideo(3, pytest.approx(5.005))
        _, count = seen
        assert "-count_packets" in count and count[count.index("-select_streams") + 1] == "3"
        assert count[-len(VIDEO_INPUT) - 1 : -1] == list(VIDEO_INPUT)

    def test_else_the_duration_of_the_file(
        self, monkeypatch: pytest.MonkeyPatch, video: Path
    ) -> None:
        picture = {"index": 0, "codec_type": "video"}
        self.answers(
            monkeypatch, (0, self.described(picture, duration="7.25"), ""), (1, "", "broken")
        )
        assert probe_menu_video(video, ffprobe="ffprobe").duration_s == 7.25

    @pytest.mark.parametrize(
        ("answer", "message"),
        [
            ({"streams": [{"codec_type": "audio"}]}, "ne contient aucune image vidéo"),
            ({"streams": [{"index": 0, "codec_type": "video"}]}, "Durée de la vidéo"),
        ],
    )
    def test_a_file_that_cannot_play_behind_a_menu(
        self,
        answer: dict[str, Any],
        message: str,
        monkeypatch: pytest.MonkeyPatch,
        video: Path,
    ) -> None:
        self.answers(monkeypatch, (0, json.dumps(answer), ""), (1, "", ""))
        with pytest.raises(ProbeError, match=message):
            probe_menu_video(video, ffprobe="ffprobe")

    def test_a_format_that_is_not_one_of_videos(
        self, monkeypatch: pytest.MonkeyPatch, video: Path
    ) -> None:
        self.answers(monkeypatch, (1, "", "[concat @ 0x1] Format not on whitelist 'a,b'"))
        with pytest.raises(ProbeError, match=r"« loop\.mp4 » n'est pas une vidéo"):
            probe_menu_video(video, ffprobe="ffprobe")


@pytest.mark.integration
@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="ffprobe required")
def test_a_manifest_named_like_a_video_is_not_read_behind_a_menu(tmp_path: Path) -> None:
    playlist = tmp_path / "loop.mp4"
    playlist.write_text("ffconcat version 1.0\nfile private.mp4\n", encoding="utf-8")
    with pytest.raises(ProbeError, match=r"n'est pas une vidéo que BDStyler puisse lire"):
        probe_menu_video(playlist)


@pytest.mark.integration
@pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required")
@pytest.mark.parametrize("extension", ["m2ts", "mkv", "mp4"])
@pytest.mark.parametrize("fields", [True, False], ids=["fields", "frames"])
def test_the_field_coding_of_a_real_1080p25_is_read(
    extension: str, fields: bool, tmp_path: Path
) -> None:
    """A second of 1080p25 that x264 makes, its progressive pictures coded as fields or not."""
    assert FFMPEG is not None
    source = tmp_path / f"film.{extension}"
    params = ["-x264-params", "fake-interlaced=1:pic-struct=1"] if fields else []
    command = [
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=25:duration=1",
        "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-pix_fmt", "yuv420p",
        *params, str(source),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)

    video = probe_media(source).video
    assert video is not None
    assert (video.frame_rate, video.scan_type) == (FPS_25, ScanType.PROGRESSIVE)
    assert video.interlaced_coding is fields


#: What ffprobe says of a transport stream whose second sound starts after what it reads of it.
LATE_TS: dict[str, Any] = {
    "format": {"format_name": "mpegts", "duration": "60.0"},
    "streams": [
        {
            "index": 0,
            "id": "0x100",
            "codec_type": "video",
            "codec_name": "h264",
            "width": 1920,
            "height": 1080,
        },
        {
            "index": 1,
            "id": "0x101",
            "codec_type": "audio",
            "codec_name": "ac3",
            "sample_rate": "48000",
            "channels": 2,
        },
        {
            "index": 2,
            "id": "0x102",
            "codec_type": "audio",
            "codec_name": "ac3",
            "sample_rate": "0",
            "channels": 0,
        },
    ],
}


class TestASoundThatStartsLate:
    """A sound of a transport stream that starts after what ffprobe reads to analyze the file."""

    @staticmethod
    def found(channels: int = 6, rate: str = "48000") -> dict[str, Any]:
        """The same answer with the late sound found (by a deeper analysis, or nowhere)."""
        answer = copy.deepcopy(LATE_TS)
        answer["streams"][2].update(channels=channels, sample_rate=rate)
        answer["streams"][1]["channels"] = 1  # what the deeper reading says of the others
        return answer

    @staticmethod
    def analyzed(
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        first: dict[str, Any],
        deep: dict[str, Any] | None,
    ) -> tuple[MediaInfo, list[list[str]]]:
        """:func:`probe_media` with ``first`` as the answer of the analysis and ``deep`` as that
        of the deeper one (``None``: it fails); also the commands that were run.
        """
        source = tmp_path / "film.ts"
        source.write_bytes(b"x")
        seen: list[list[str]] = []

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            seen.append(command)
            if "-probesize" not in command:
                return subprocess.CompletedProcess(command, 0, json.dumps(first), "")
            if deep is None:
                return subprocess.CompletedProcess(command, 1, "", "erreur")
            return subprocess.CompletedProcess(command, 0, json.dumps(deep), "")

        monkeypatch.setattr(subprocess, "run", run)
        return probe_media(source, ffprobe="ffprobe"), seen

    def test_it_is_read_again_with_more_of_the_file(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        info, seen = self.analyzed(monkeypatch, tmp_path, LATE_TS, self.found())
        # the other sounds are as the first analysis says them
        assert [(s.channels, s.sample_rate) for s in info.audio] == [(2, 48000), (6, 48000)]
        assert len(seen) == 2 and "-probesize" not in seen[0]
        assert seen[1] == probe_command(tmp_path / "film.ts", "ffprobe", deep=True)

    @pytest.mark.parametrize("name", ["matroska,webm", "mov,mp4,m4a,3gp,3g2,mj2", "mpeg"])
    def test_other_files_are_read_once(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
    ) -> None:
        answer = {**LATE_TS, "format": {"format_name": name}}
        _, seen = self.analyzed(monkeypatch, tmp_path, answer, self.found())
        assert len(seen) == 1

    def test_a_transport_stream_whose_sounds_are_all_read_is_read_once(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        _, seen = self.analyzed(monkeypatch, tmp_path, self.found(), None)
        assert len(seen) == 1

    @pytest.mark.parametrize("deep", ["fails", "finds nothing", "is another stream"])
    def test_what_the_deeper_reading_does_not_find_stays_as_it_was(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, deep: str
    ) -> None:
        answer: dict[str, Any] | None = None
        if deep == "finds nothing":
            answer = self.found(channels=0, rate="0")
        elif deep == "is another stream":
            answer = self.found()
            answer["streams"][2]["id"] = "0x103"
        info, seen = self.analyzed(monkeypatch, tmp_path, LATE_TS, answer)
        assert len(seen) == 2
        assert [(s.channels, s.sample_rate) for s in info.audio] == [(2, 48000), (2, 48000)]

    def test_the_starts_of_the_streams_are_those_of_what_ffmpeg_sees(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        source = tmp_path / "film.ts"
        source.write_bytes(b"x")
        shallow, deep = copy.deepcopy(LATE_TS), self.found()
        for answer, video, late in ((shallow, "1.5", "1.5"), (deep, "1.4", "13.4")):
            answer["format"]["start_time"] = video
            for stream, start in zip(answer["streams"], (video, "N/A", late), strict=True):
                stream["start_time"] = start

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            answer = deep if "-probesize" in command else shallow
            return subprocess.CompletedProcess(command, 0, json.dumps(answer), "")

        monkeypatch.setattr(subprocess, "run", run)
        assert file_starts(source, ffprobe="ffprobe") == FileStarts(1.4, {0: 1.4, 2: 13.4})
        assert probe_delay(source, [2], ffprobe="ffprobe") == PictureDelay()

    @pytest.mark.parametrize(
        ("read", "zero"),
        [
            ([0, 1], 4.4),  # the picture and the sound of the clip
            ([0, 1, 2], 4.4),  # a track that starts 2.5 s before them is left aside: not earlier
            ([2], 4.4),
            ([3], 8.9),  # a track read alone counts from its own start
            ([0, 3], 4.41),
            ([7], 4.4),  # a stream that the file does not have
            ([], 4.4),
        ],
    )
    def test_ffmpeg_counts_from_the_earliest_stream_it_reads_never_before_the_file(
        self, read: list[int], zero: float
    ) -> None:
        starts = FileStarts(4.4, {0: 4.41, 1: 4.4, 2: 1.9, 3: 8.9})
        assert starts.zero_s(read) == zero

    def test_a_subtitle_that_starts_just_before_the_pictures_starts_the_file(self) -> None:
        starts = FileStarts(3.4, {0: 4.41, 1: 4.4, 2: 3.4})
        assert starts.zero_s([0, 1]) == 4.4
        assert starts.zero_s([0, 1, 2]) == starts.zero_s([2]) == 3.4

    def test_without_a_start_of_the_file_the_streams_say(self) -> None:
        assert FileStarts().zero_s([0]) is None
        assert FileStarts(None, {0: 1.4, 1: 2.0}).zero_s([1, 0]) == 1.4

    @pytest.mark.parametrize(
        ("container", "own"),
        [("mpegts", True), ("mpeg", True), ("ogg", True), ("matroska,webm", False), (None, False)],
    )
    def test_which_containers_have_their_own_clock(self, container: str | None, own: bool) -> None:
        assert has_own_clock(container) is own

    def test_the_deeper_reading_is_of_the_whole_command(self) -> None:
        command = probe_command(Path("film.ts"), "ffprobe", deep=True)
        assert command[command.index("-probesize") :][:4] == list(DEEP_PROBE)
        assert command[-1] == "film.ts" and "-probesize" not in probe_command(Path("film.ts"))

    def test_what_ffmpeg_is_told_before_such_a_file(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        source = tmp_path / "film.ts"
        source.write_bytes(b"x")

        def answering(answer: dict[str, Any]) -> None:
            monkeypatch.setattr(
                subprocess,
                "run",
                lambda command, **kw: subprocess.CompletedProcess(
                    command, 0, json.dumps(answer), ""
                ),
            )

        answering(LATE_TS)
        assert late_sound_probing(source, ffprobe="ffprobe") == DEEP_PROBE
        answering(self.found())
        assert late_sound_probing(source, ffprobe="ffprobe") == ()
        assert late_sound_probing(tmp_path / "absent.ts", ffprobe="ffprobe") == ()


def ts_sound(index: int, codec: str, pid: str, rate: str, channels: int) -> dict[str, Any]:
    return {
        "index": index,
        "id": pid,
        "codec_name": codec,
        "codec_type": "audio",
        "sample_rate": rate,
        "channels": channels,
    }


def blu_ray(*sounds: dict[str, Any]) -> dict[str, Any]:
    """The answer of ffprobe about a ``.m2ts``: ffmpeg announces an AC-3 sub-stream on the PID of
    every TrueHD, whether or not there is a core in it.
    """
    video = {**MKV["streams"][0], "index": 0, "id": "0x1011"}
    fmt = {**MKV["format"], "format_name": "mpegts"}
    return {"streams": [video, *sounds], "format": fmt}


THD = ts_sound(1, "truehd", "0x1100", "48000", 8)
CORE = ts_sound(2, "ac3", "0x1100", "48000", 6)
EMPTY_CORE = ts_sound(2, "ac3", "0x1100", "0", 0)
AC3_ALONE = ts_sound(3, "ac3", "0x1101", "48000", 2)


class TestTrueHdOfABluRay:
    def answering(self, monkeypatch: pytest.MonkeyPatch, answer: dict[str, Any]) -> list[list[str]]:
        commands: list[list[str]] = []

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            commands.append(command)
            return subprocess.CompletedProcess(command, 0, json.dumps(answer), "")

        monkeypatch.setattr(subprocess, "run", run)
        return commands

    def test_a_core_without_sound_is_no_track(self) -> None:
        info = parse_probe(blu_ray(THD, EMPTY_CORE, AC3_ALONE), Path("disc.m2ts"))
        assert [(a.index, a.codec, a.channels) for a in info.audio] == [
            (1, "truehd", 8),
            (3, "ac3", 2),
        ]

    def test_a_core_with_its_sound_is_a_track(self) -> None:
        info = parse_probe(blu_ray(THD, CORE), Path("disc.m2ts"))
        assert [(a.codec, a.channels) for a in info.audio] == [("truehd", 8), ("ac3", 6)]
        # a sound without a rate on another PID stays one: it starts late, or is broken
        late = ts_sound(2, "ac3", "0x1101", "0", 0)
        assert [a.codec for a in parse_probe(blu_ray(THD, late), Path("disc.m2ts")).audio] == [
            "truehd",
            "ac3",
        ]

    def test_an_empty_core_does_not_ask_for_a_deeper_analysis(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        source = tmp_path / "disc.m2ts"
        source.write_bytes(b"x")
        commands = self.answering(monkeypatch, blu_ray(THD, EMPTY_CORE))
        assert [a.codec for a in probe_media(source, ffprobe="ffprobe").audio] == ["truehd"]
        assert len(commands) == 1
        assert sounds_of_unknown_rate(source, ffprobe="ffprobe") == frozenset()

    def test_the_cores_are_found_with_their_truehd(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        source = tmp_path / "disc.m2ts"
        source.write_bytes(b"x")
        answer = blu_ray(THD, CORE, AC3_ALONE)
        self.answering(monkeypatch, answer)
        info = parse_probe(answer, source)
        assert truehd_cores(source, info, ffprobe="ffprobe") == {2: 1}

    @pytest.mark.parametrize(
        ("answer", "container"),
        [
            (blu_ray(THD, CORE), "matroska,webm"),  # a Matroska file keeps the core apart
            (blu_ray(AC3_ALONE), "mpegts"),  # no TrueHD: nothing is read
        ],
    )
    def test_nothing_else_is_asked_of_the_file(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        answer: dict[str, Any],
        container: str,
    ) -> None:
        commands = self.answering(monkeypatch, answer)
        info = parse_probe(answer, tmp_path / "film")
        info.container = container
        assert truehd_cores(tmp_path / "film", info, ffprobe="ffprobe") == {}
        assert commands == []
