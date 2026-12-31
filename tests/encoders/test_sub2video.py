"""Reading picture subtitles with ffmpeg (``encoders/sub2video.py``): the command, the facts of the
file, the PNG pictures it makes, and the run around them, without ffmpeg (a fake one stands in).
"""

from __future__ import annotations

import json
import struct
import tracemalloc
import zlib
from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.subtitle_geometry import Rect
from bdstyler.encoders import sub2video
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.ffprobe import ProbeError
from bdstyler.encoders.sub2video import (
    BitmapTrack,
    CanvasGroup,
    SourceFacts,
    bitmap_command,
    canvas_groups,
    canvas_override,
    decode_png,
    drop_dts_noise,
    extract_bitmap_frames,
    frame_files,
    parse_source_facts,
    probe_source,
    read_png,
)
from bdstyler.subtitles import SubtitleError
from bdstyler.tasks import OperationCancelled

from .png_support import chunk, png

FRAME = (1920, 1080)
WHOLE = Rect(0, 0, 1920, 1080)
CHAIN = (
    "format=gbrap,premultiply=inplace=1,scale={w}:{h}:flags=bicubic,unpremultiply=inplace=1,"
    "format=rgba,{pad}settb=1/1000,settb=1/16000,"
    "setpts='if(eq(PTS,PREV_INPTS),PREV_OUTPTS+1,PTS)'"
)


def chain(rect: Rect = WHOLE) -> str:
    pad = "" if rect == WHOLE else f"pad=1920:1080:{rect.x}:{rect.y}:color=0x00000000,"
    return CHAIN.format(w=rect.width, h=rect.height, pad=pad)


def output(folder: str, label: str) -> list[str]:
    return [
        "-map", f"[{label}]", "-fps_mode", "passthrough", "-c:v", "png", "-pred", "0",
        "-compression_level", "6", "-f", "image2", "-frame_pts", "1", f"{folder}/%d.png",
    ]  # fmt: skip


HEADER = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-copyts"]


class TestTheCommand:
    def test_one_track_of_a_source(self) -> None:
        command = bitmap_command(
            "ffmpeg",
            Path("/films/a.mkv"),
            [CanvasGroup(None, [BitmapTrack(3, "t0")])],
            FRAME,
            WHOLE,
        )
        assert command == [
            *HEADER, "-i", str(Path("/films/a.mkv")),
            "-filter_complex", f"[0:3]{chain()}[s0]", *output("t0", "s0"),
        ]  # fmt: skip

    def test_the_canvas_is_scaled_onto_the_rectangle_and_padded_with_transparent(self) -> None:
        rect = Rect(240, 0, 1440, 1080)
        command = bitmap_command(
            "ffmpeg", Path("a.mkv"), [CanvasGroup(None, [BitmapTrack(3, "t0")])], FRAME, rect
        )
        graph = command[command.index("-filter_complex") + 1]
        assert graph == f"[0:3]{chain(rect)}[s0]"
        assert "scale=1440:1080:flags=bicubic" in graph
        assert "pad=1920:1080:240:0:color=0x00000000" in graph

    def test_a_rectangle_of_the_whole_frame_needs_no_padding(self) -> None:
        command = bitmap_command(
            "ffmpeg", Path("a.mkv"), [CanvasGroup(None, [BitmapTrack(3, "t0")])], FRAME, WHOLE
        )
        assert "pad=" not in " ".join(command)

    def test_a_rectangle_that_is_not_the_whole_frame_is_padded_even_from_the_origin(self) -> None:
        command = bitmap_command(
            "ffmpeg",
            Path("a.mkv"),
            [CanvasGroup(None, [BitmapTrack(3, "t0")])],
            FRAME,
            Rect(0, 0, 1919, 1080),
        )
        assert "pad=1920:1080:0:0:color=0x00000000" in " ".join(command)

    def test_the_frame_is_the_one_asked_for_a_720_disc_included(self) -> None:
        command = bitmap_command(
            "ffmpeg",
            Path("a.mkv"),
            [CanvasGroup(None, [BitmapTrack(3, "t0")])],
            (1280, 720),
            Rect(160, 0, 960, 720),
        )
        graph = command[command.index("-filter_complex") + 1]
        assert "scale=960:720:flags=bicubic" in graph
        assert "pad=1280:720:160:0:color=0x00000000" in graph

    def test_the_colors_are_scaled_premultiplied_and_come_back_straight(self) -> None:
        command = bitmap_command(
            "ffmpeg", Path("a.mkv"), [CanvasGroup(None, [BitmapTrack(3, "t0")])], FRAME, WHOLE
        )
        graph = command[command.index("-filter_complex") + 1]
        order = ["premultiply=inplace=1", "scale=", "unpremultiply=inplace=1", "format=rgba"]
        assert [graph.index(name) for name in order] == sorted(graph.index(name) for name in order)
        # the name of a file is its time in sixteenths of a millisecond, a picture that comes at
        # the time of the one before it taking the next sixteenth (so that it does not overwrite it)
        assert graph.endswith(
            ",settb=1/1000,settb=1/16000,setpts='if(eq(PTS,PREV_INPTS),PREV_OUTPTS+1,PTS)'[s0]"
        )

    def test_two_tracks_of_a_source_are_read_by_one_input(self) -> None:
        groups = [CanvasGroup(None, [BitmapTrack(3, "t0"), BitmapTrack(5, "t1")])]
        command = bitmap_command("ffmpeg", Path("a.mkv"), groups, FRAME, WHOLE)
        assert command.count("-i") == 1
        assert command == [
            *HEADER, "-i", "a.mkv",
            "-filter_complex", f"[0:3]{chain()}[s0];[0:5]{chain()}[s1]",
            *output("t0", "s0"), *output("t1", "s1"),
        ]  # fmt: skip

    def test_two_canvases_are_two_inputs_and_the_size_goes_before_its_input(self) -> None:
        groups = [
            CanvasGroup(None, [BitmapTrack(3, "t0")]),
            CanvasGroup((720, 480), [BitmapTrack(5, "t1"), BitmapTrack(6, "t2")]),
        ]
        command = bitmap_command("ffmpeg", Path("a.vob"), groups, FRAME, WHOLE)
        assert command == [
            *HEADER, "-i", "a.vob", "-canvas_size", "720x480", "-i", "a.vob",
            "-filter_complex",
            f"[0:3]{chain()}[s0];[1:5]{chain()}[s1];[1:6]{chain()}[s2]",
            *output("t0", "s0"), *output("t1", "s1"), *output("t2", "s2"),
        ]  # fmt: skip

    def test_a_path_with_spaces_or_a_drive_is_one_argument(self) -> None:
        source = Path("C:\\Mes films\\été 2024\\film.mkv")
        command = bitmap_command(
            "ffmpeg", source, [CanvasGroup(None, [BitmapTrack(3, "piste 1")])], FRAME, WHOLE
        )
        assert command[command.index("-i") + 1] == str(source)
        assert command[-1] == "piste 1/%d.png"

    def test_the_stream_is_named_by_its_index_in_the_file(self) -> None:
        for index in (0, 7, 31):
            command = bitmap_command(
                "ffmpeg",
                Path("a.mkv"),
                [CanvasGroup(None, [BitmapTrack(index, "t")])],
                FRAME,
                WHOLE,
            )
            assert f"[0:{index}]format=gbrap" in command[command.index("-filter_complex") + 1]


def streams_json(
    *,
    video: Mapping[str, Any] | None = None,
    audio: Sequence[Mapping[str, Any]] = (),
    subtitles: Sequence[Mapping[str, Any]] = (),
    extra: Sequence[Mapping[str, Any]] = (),
) -> str:
    """What ffprobe says of a file: index, type and the fields that are given."""
    streams: list[Mapping[str, Any]] = []
    if video is not None:
        streams.append({"codec_type": "video", "codec_name": "mpeg2video", **video})
    streams += [{"codec_type": "audio", "codec_name": "ac3", **stream} for stream in audio]
    streams += [{"codec_type": "subtitle", **stream} for stream in subtitles]
    streams += extra
    numbered = [{**stream, "index": number} for number, stream in enumerate(streams)]
    return json.dumps({"streams": numbered, "format": {}})


def facts(data: str, audio: Sequence[int] = ()) -> SourceFacts:
    return parse_source_facts(data, Path("film.vob"), audio)


class TestTheFactsOfTheFile:
    def test_a_dvd_vob(self) -> None:
        data = streams_json(
            video={
                "width": 720, "height": 480, "sample_aspect_ratio": "32:27",
                "start_time": "0.533367",
            },
            audio=[{"start_time": "0.533367"}],
            subtitles=[
                {
                    "codec_name": "dvd_subtitle", "width": "N/A", "height": "N/A",
                    "start_time": "1.533367",
                },
            ],
        )  # fmt: skip
        assert facts(data, audio=[1]) == SourceFacts(
            video_size=(720, 480),
            sar=Fraction(32, 27),
            origin_s=0.533367,
            declared={},
            codecs={2: "dvd_subtitle"},
        )

    def test_a_matroska_with_a_declared_canvas(self) -> None:
        data = streams_json(
            video={"width": 1920, "height": 1080, "start_time": "0.000000"},
            subtitles=[
                {"codec_name": "dvd_subtitle", "width": 720, "height": 480},
                {"codec_name": "dvb_subtitle", "width": "N/A", "height": "N/A"},
                {"codec_name": "subrip"},
            ],
        )
        found = facts(data)
        assert found.declared == {1: (720, 480)}
        assert found.codecs == {1: "dvd_subtitle", 2: "dvb_subtitle", 3: "subrip"}
        assert found.sar == Fraction(1)

    @pytest.mark.parametrize(
        ("said", "expected"),
        [
            ("32:27", Fraction(32, 27)),
            ("1:1", Fraction(1)),
            ("0:1", Fraction(1)),
            ("N/A", Fraction(1)),
            ("1:0", Fraction(1)),
            ("nonsense", Fraction(1)),
            (None, Fraction(1)),
            (4, Fraction(1)),
        ],
    )
    def test_the_shape_of_the_pixels(self, said: object, expected: Fraction) -> None:
        video: dict[str, Any] = {"width": 720, "height": 480}
        if said is not None:
            video["sample_aspect_ratio"] = said
        assert facts(streams_json(video=video)).sar == expected

    def test_the_cover_picture_is_not_the_video(self) -> None:
        data = streams_json(
            video={"width": 600, "height": 600, "disposition": {"attached_pic": 1}},
            extra=[
                {
                    "codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080,
                    "sample_aspect_ratio": "1:1", "start_time": "0.042000",
                }
            ],
        )  # fmt: skip
        found = facts(data)
        assert found.video_size == (1920, 1080)
        assert found.origin_s == 0.042

    def test_no_video_leaves_the_size_unknown(self) -> None:
        data = streams_json(subtitles=[{"codec_name": "dvb_subtitle"}])
        found = facts(data)
        assert found.video_size is None
        assert found.sar == Fraction(1)
        assert found.origin_s == 0.0

    def test_the_clip_counts_from_the_earliest_start_of_what_it_uses(self) -> None:
        data = streams_json(
            video={"width": 720, "height": 480, "start_time": "1.500000"},
            audio=[
                {"start_time": "1.200000"},  # used: the clip begins with it
                {"start_time": "0.200000"},  # not used: starts earlier, does not count
            ],
            subtitles=[{"codec_name": "dvd_subtitle", "start_time": "0.100000"}],  # never counts
        )
        assert facts(data, audio=[1]).origin_s == 1.2
        assert facts(data, audio=[1, 2]).origin_s == 0.2
        assert facts(data, audio=[]).origin_s == 1.5
        assert (
            facts(data, audio=[3]).origin_s == 1.5
        )  # a stream that is no sound counts for nothing

    @pytest.mark.parametrize(
        ("start", "padding"),
        [("-0.021000", 1024), ("-0.005000", 256), ("-0.021333", 1024), ("-0.012500", 600)],
    )
    def test_the_delay_of_the_encoder_of_a_sound_is_not_a_lead_of_the_sound(
        self, start: str, padding: int
    ) -> None:
        """An AAC or AC-3 track of a file starts a little before 0 (``initial_padding`` samples:
        1024 of 48 kHz are 21 ms) and the decoder drops that delay: the sound is heard, and the clip
        begins, with the picture (measured on a clip made from such a file)."""
        video = {"width": 1920, "height": 1080, "start_time": "0.000000"}
        sound = {"start_time": start, "initial_padding": padding, "sample_rate": "48000"}
        data = streams_json(video=video, audio=[sound])
        assert facts(data, audio=[1]).origin_s == 0.0
        assert facts(data, audio=[]).origin_s == 0.0

    def test_a_sound_that_leads_the_picture_by_more_than_its_delay_moves_the_origin_by_the_rest(
        self,
    ) -> None:
        video = {"width": 1920, "height": 1080, "start_time": "0.000000"}
        sound = {"start_time": "-0.300000", "initial_padding": 1024, "sample_rate": "48000"}
        found = facts(streams_json(video=video, audio=[sound]), audio=[1])
        assert found.origin_s == pytest.approx(-0.3 + 1024 / 48000)

    def test_the_delay_is_taken_at_the_rate_of_the_sound(self) -> None:
        video = {"width": 720, "height": 480, "start_time": "0.000000"}
        sound = {"start_time": "-0.040000", "initial_padding": 1536, "sample_rate": "96000"}
        found = facts(streams_json(video=video, audio=[sound]), audio=[1])
        assert found.origin_s == pytest.approx(-0.04 + 1536 / 96000)

    @pytest.mark.parametrize(
        "delay",
        [
            {},  # nothing said
            {"initial_padding": 0, "sample_rate": "48000"},
            {"initial_padding": -1024, "sample_rate": "48000"},  # not a delay
            {"initial_padding": "N/A", "sample_rate": "48000"},
            {"initial_padding": 1024},  # no rate to count it at
            {"initial_padding": 1024, "sample_rate": "N/A"},
            {"initial_padding": 1024, "sample_rate": "0"},
            {"initial_padding": 1024, "sample_rate": "-48000"},
            {"initial_padding": 1024, "sample_rate": "abc"},
        ],
    )
    def test_a_delay_that_is_not_one_leaves_the_start_as_it_is(self, delay: dict[str, Any]) -> None:
        video = {"width": 720, "height": 480, "start_time": "0.000000"}
        sound = {"start_time": "-0.021000", **delay}
        assert facts(streams_json(video=video, audio=[sound]), audio=[1]).origin_s == -0.021

    def test_only_the_delay_of_a_sound_counts(self) -> None:
        """A video (or anything else) with a field of the same name is not a sound."""
        video = {"width": 720, "height": 480, "start_time": "-0.021000", "initial_padding": 1024}
        video |= {"sample_rate": "48000"}
        assert facts(streams_json(video=video)).origin_s == -0.021

    @pytest.mark.parametrize("said", ["N/A", "", "nan", "inf", "-inf", "abc", None])
    def test_a_start_that_is_not_a_time_is_left_out(self, said: object) -> None:
        video: dict[str, Any] = {"width": 720, "height": 480}
        if said is not None:
            video["start_time"] = said
        data = streams_json(video=video, audio=[{"start_time": "0.250000"}])
        assert facts(data, audio=[1]).origin_s == 0.25
        assert facts(streams_json(video=video)).origin_s == 0.0

    def test_a_start_before_zero_counts(self) -> None:
        data = streams_json(video={"width": 720, "height": 480, "start_time": "-0.012000"})
        assert facts(data).origin_s == -0.012

    @pytest.mark.parametrize("size", [(0, 480), (720, 0), ("N/A", 480), (720, None), (-1, -1)])
    def test_a_size_that_is_not_one_is_not_declared(self, size: tuple[object, object]) -> None:
        data = streams_json(
            video={"width": size[0], "height": size[1]},
            subtitles=[{"codec_name": "dvd_subtitle", "width": size[0], "height": size[1]}],
        )
        found = facts(data)
        assert found.video_size is None
        assert found.declared == {}

    def test_an_answer_that_is_not_json_is_a_probe_error(self) -> None:
        with pytest.raises(ProbeError, match=r"film\.vob"):
            facts("this is not json")
        with pytest.raises(ProbeError, match=r"film\.vob"):
            facts("[1, 2]")

    def test_a_dictionary_is_read_as_it_is(self) -> None:
        found = parse_source_facts(
            {"streams": [{"index": 0, "codec_type": "video", "width": 720, "height": 576}]},
            Path("film.vob"),
        )
        assert found.video_size == (720, 576)

    def test_nothing_in_the_answer_is_not_a_failure(self) -> None:
        assert facts("{}") == SourceFacts(None, Fraction(1), 0.0, {}, {})

    def test_the_answer_of_ffprobe_is_what_the_probe_reads(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[Any] = []

        def run(path: Path, **options: Any) -> str:
            seen.append((path, options))
            return streams_json(video={"width": 720, "height": 576, "start_time": "0.2"})

        monkeypatch.setattr(sub2video, "probe_answer", run)
        found = probe_source(Path("film.vob"), [1, 2], ffprobe="probe", timeout=5.0)
        assert found.video_size == (720, 576)
        assert found.origin_s == 0.2
        assert seen == [(Path("film.vob"), {"ffprobe": "probe", "timeout": 5.0})]


class TestTheCanvasOfAVobSubWithoutOne:
    @pytest.mark.parametrize(
        ("video", "expected"),
        [
            ((720, 480), (720, 480)),  # NTSC
            ((720, 576), (720, 576)),  # PAL
            ((1920, 1080), (720, 576)),  # an HD encode of a DVD: ffmpeg's guess would be 1920 wide
            ((640, 480), (720, 480)),
            (None, (720, 576)),
        ],
    )
    def test_a_vobsub_that_declares_none_gets_the_dvd_canvas_of_its_video(
        self, video: tuple[int, int] | None, expected: tuple[int, int]
    ) -> None:
        assert canvas_override("dvd_subtitle", None, video) == expected

    def test_a_size_that_the_stream_declares_is_left_alone(self) -> None:
        assert canvas_override("dvd_subtitle", (720, 480), (1920, 1080)) is None
        assert canvas_override("dvd_subtitle", (720, 576), None) is None

    def test_dvb_is_left_to_ffmpeg_whatever_is_known(self) -> None:
        assert canvas_override("dvb_subtitle", None, (720, 480)) is None
        assert canvas_override("dvb_subtitle", (720, 576), (1920, 1080)) is None

    def test_no_other_codec_gets_a_canvas(self) -> None:
        for codec in ("xsub", "subrip", "hdmv_pgs_subtitle", ""):
            assert canvas_override(codec, None, (720, 480)) is None


class TestGroupingTheTracksByCanvas:
    FACTS = SourceFacts(
        video_size=(720, 480),
        sar=Fraction(32, 27),
        origin_s=0.0,
        declared={4: (720, 480)},
        codecs={2: "dvd_subtitle", 3: "dvd_subtitle", 4: "dvd_subtitle", 5: "dvb_subtitle"},
    )

    def test_one_group_for_the_tracks_that_share_a_canvas(self) -> None:
        tracks = [BitmapTrack(4, "a"), BitmapTrack(5, "b")]
        assert canvas_groups(tracks, self.FACTS) == [CanvasGroup(None, tracks)]

    def test_a_vobsub_without_a_size_goes_with_the_canvas_it_is_given(self) -> None:
        tracks = [BitmapTrack(2, "a"), BitmapTrack(3, "b")]
        assert canvas_groups(tracks, self.FACTS) == [CanvasGroup((720, 480), tracks)]

    def test_each_canvas_has_its_group_in_the_order_of_its_first_track(self) -> None:
        tracks = [
            BitmapTrack(5, "a"),
            BitmapTrack(2, "b"),
            BitmapTrack(4, "c"),
            BitmapTrack(3, "d"),
        ]
        assert canvas_groups(tracks, self.FACTS) == [
            CanvasGroup(None, [tracks[0], tracks[2]]),
            CanvasGroup((720, 480), [tracks[1], tracks[3]]),
        ]

    def test_the_canvas_follows_the_video_of_the_file(self) -> None:
        pal = SourceFacts((720, 576), Fraction(64, 45), 0.0, {}, {2: "dvd_subtitle"})
        hd = SourceFacts((1920, 1080), Fraction(1), 0.0, {}, {2: "dvd_subtitle"})
        assert canvas_groups([BitmapTrack(2, "a")], pal)[0].canvas == (720, 576)
        assert canvas_groups([BitmapTrack(2, "a")], hd)[0].canvas == (720, 576)

    def test_a_stream_the_file_does_not_know_is_left_to_ffmpeg(self) -> None:
        assert canvas_groups([BitmapTrack(9, "a")], self.FACTS) == [
            CanvasGroup(None, [BitmapTrack(9, "a")])
        ]

    def test_no_track_no_group(self) -> None:
        assert canvas_groups([], self.FACTS) == []


# --------------------------------------------------------------------------- #
# The pictures
# --------------------------------------------------------------------------- #
class TestReadingAPng:
    def test_the_pixels_come_back_as_they_were_written(self) -> None:
        pixels = bytes((7 * n) % 251 for n in range(5 * 3 * 4))
        assert decode_png(png(5, 3, pixels), (5, 3)) == pixels

    def test_data_in_many_chunks_is_read_whole(self) -> None:
        pixels = bytes((13 * n + n // 7) % 256 for n in range(64 * 48 * 4))
        data = png(64, 48, pixels, pieces=100)  # many IDAT chunks, as ffmpeg's 4096 bytes make
        assert data.count(b"IDAT") > 5
        assert decode_png(data, (64, 48)) == pixels

    def test_a_whole_frame_of_nothing(self) -> None:
        pixels = bytes(1920 * 1080 * 4)
        assert decode_png(png(1920, 1080, pixels), FRAME) == pixels

    def test_the_file_is_read_from_its_path(self, tmp_path: Path) -> None:
        pixels = bytes(range(4 * 2 * 4))
        (tmp_path / "7.png").write_bytes(png(4, 2, pixels))
        assert read_png(tmp_path / "7.png", (4, 2)) == pixels

    @pytest.mark.parametrize(
        ("data", "reason"),
        [
            (png(4, 2, ihdr_size=(5, 2)), "5 × 2"),  # a size that is not the frame's
            (png(4, 2, ihdr_size=(4, 3)), "4 × 3"),
            (png(4, 2, depth=16), "RGBA"),
            (png(4, 2, color=2), "RGBA"),
            (png(4, 2, interlace=1), "RGBA"),
            (png(4, 2, filters={1: 1}), "filtrées"),  # a row that is not stored as it is
            (png(4, 2, filters={0: 4}), "filtrées"),
            (b"", "PNG"),
            (b"GIF89a" + bytes(40), "PNG"),
            (b"\x89PNG\r\n\x1a\n", "incomplète"),  # the signature and nothing else
        ],
    )
    def test_what_is_not_the_expected_picture_is_refused(self, data: bytes, reason: str) -> None:
        with pytest.raises(SubtitleError, match=reason):
            decode_png(data, (4, 2))

    def test_a_file_that_is_cut_short_is_refused(self) -> None:
        data = png(40, 20)
        # (without its end marker a picture is whole: all its data is there)
        for length in (len(data) - 20, len(data) // 2, 60, 40, 8):
            with pytest.raises(SubtitleError):
                decode_png(data[:length], (40, 20))

    def test_a_corrupt_stream_is_refused(self) -> None:
        data = bytearray(png(40, 20, bytes(range(256)) * 12))
        start = data.index(b"IDAT") + 8
        data[start + 2 : start + 12] = b"\xff" * 10
        with pytest.raises(SubtitleError, match="abîmée"):
            decode_png(bytes(data), (40, 20))

    def test_a_stream_that_is_too_long_or_too_short_is_refused(self) -> None:
        base = png(4, 2)
        for rows in (b"\x00" * 10, b"\x00" * 100):
            body = zlib.compress(rows)
            data = base[: base.index(b"IDAT") - 4] + chunk(b"IDAT", body) + chunk(b"IEND", b"")
            with pytest.raises(SubtitleError, match="abîmée"):
                decode_png(data, (4, 2))

    def test_a_stream_that_inflates_to_far_more_than_a_picture_is_not_inflated(self) -> None:
        """A damaged file must not take the memory of its largest possible content."""
        packer = zlib.compressobj()
        bomb = b"".join(packer.compress(bytes(1 << 20)) for _ in range(120)) + packer.flush()
        data = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 2, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", bomb)
            + chunk(b"IEND", b"")
        )
        tracemalloc.start()
        try:
            with pytest.raises(SubtitleError, match="abîmée"):
                decode_png(data, (4, 2))
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert peak < 20 << 20  # 120 MiB of zeros were in there

    def test_the_message_names_the_file(self, tmp_path: Path) -> None:
        (tmp_path / "12.png").write_bytes(b"nothing")
        with pytest.raises(SubtitleError, match=r"12\.png"):
            read_png(tmp_path / "12.png", (4, 2))
        with pytest.raises(SubtitleError, match=r"13\.png"):
            read_png(tmp_path / "13.png", (4, 2))

    def test_a_error_of_a_file_that_is_empty_is_not_a_crash(self, tmp_path: Path) -> None:
        (tmp_path / "1.png").write_bytes(b"")
        with pytest.raises(SubtitleError):
            read_png(tmp_path / "1.png", FRAME)


class TestTheFilesOfAFolder:
    """A file is named by the time of its picture in sixteenths of a millisecond (see the
    module)."""

    def test_they_come_by_time_not_by_name(self, tmp_path: Path) -> None:
        for name in ("1600", "144", "160", "16000", "1584", "32"):
            (tmp_path / f"{name}.png").write_bytes(b"")
        assert [ms for ms, _ in frame_files(tmp_path)] == [2, 9, 10, 99, 100, 1000]
        assert [path.name for _, path in frame_files(tmp_path)][:2] == ["32.png", "144.png"]

    def test_the_pictures_of_one_millisecond_come_in_the_order_they_were_made(
        self, tmp_path: Path
    ) -> None:
        for name in ("16002", "15984", "16000", "16001", "16016"):
            (tmp_path / f"{name}.png").write_bytes(b"")
        found = frame_files(tmp_path)
        assert [ms for ms, _ in found] == [999, 1000, 1000, 1000, 1001]
        assert [path.name for _, path in found][1:4] == ["16000.png", "16001.png", "16002.png"]

    def test_what_is_not_a_picture_of_a_time_is_left_out(self, tmp_path: Path) -> None:
        names = ("5.png", "x.png", "thumbs.db", "12.txt", "1.5.png", ".png", "7.PNG", "a7.png")
        for name in (*names, "8.png.tmp", "9.pngx", "10.png~"):
            (tmp_path / name).write_bytes(b"")
        assert [path.name for _, path in frame_files(tmp_path)] == ["5.png"]

    def test_a_time_before_zero_is_a_time(self, tmp_path: Path) -> None:
        """Rounded down, so that the pictures of one millisecond stay together before zero too."""
        for name in ("-640", "0", "-81", "-80", "480"):
            (tmp_path / f"{name}.png").write_bytes(b"")
        assert [ms for ms, _ in frame_files(tmp_path)] == [-40, -6, -5, 0, 30]

    def test_an_empty_folder(self, tmp_path: Path) -> None:
        assert frame_files(tmp_path) == []


class TestTheNoiseOfAPictureThatDoesNotComeAfterTheOneBefore:
    def test_only_that_line_is_swallowed(self) -> None:
        noise = (
            "[image2 @ 0x55a2eb0bd500] Application provided invalid, non monotonically "
            "increasing dts to muxer in stream 0: 1000 >= 1000"
        )
        assert drop_dts_noise(noise) is True
        assert drop_dts_noise("") is False
        assert drop_dts_noise("[dvdsub @ 0x1] Invalid data found when processing input") is False
        assert drop_dts_noise("Error opening input file film.mkv.") is False
        assert drop_dts_noise("Unrecognized option 'fps_mode'.") is False


# --------------------------------------------------------------------------- #
# The run
# --------------------------------------------------------------------------- #
class FakeRun:
    """Stands for ``run_ffmpeg``: keeps what it is given, may report progress, may fail."""

    def __init__(self, fail: Exception | None = None, fractions: Sequence[float] = ()) -> None:
        self.calls: list[tuple[list[str], dict[str, Any]]] = []
        self._fail, self._fractions = fail, fractions

    def __call__(self, command: Sequence[str | Path], **options: Any) -> None:
        self.calls.append(([str(part) for part in command], options))
        for fraction in self._fractions:
            options["on_fraction"](fraction)
        if self._fail is not None:
            raise self._fail


@pytest.fixture
def run(monkeypatch: pytest.MonkeyPatch) -> Callable[..., FakeRun]:
    def install(**options: Any) -> FakeRun:
        fake = FakeRun(**options)
        monkeypatch.setattr(sub2video, "run_ffmpeg", fake)
        return fake

    return install


GROUPS = [CanvasGroup(None, [BitmapTrack(3, "t0"), BitmapTrack(4, "t1")])]


class TestExtracting:
    def test_one_run_in_the_folder_with_a_sink_for_the_noise(
        self, tmp_path: Path, run: Callable[..., FakeRun]
    ) -> None:
        fake = run()
        extract_bitmap_frames(
            Path("/films/a.mkv"),
            GROUPS,
            FRAME,
            WHOLE,
            duration_s=600.0,
            folder=tmp_path,
            ffmpeg="ff",
        )
        ((command, options),) = fake.calls
        # The command names the file by its absolute path (on Windows "/films" is "D:\\films").
        assert command == bitmap_command(
            "ff", Path("/films/a.mkv").absolute(), GROUPS, FRAME, WHOLE
        )
        assert options["cwd"] == tmp_path
        assert options["stderr_sink"] is drop_dts_noise
        assert options["duration_s"] == 600.0
        assert (tmp_path / "t0").is_dir() and (tmp_path / "t1").is_dir()

    def test_a_relative_source_is_made_absolute_for_it_runs_elsewhere(
        self, tmp_path: Path, run: Callable[..., FakeRun], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(tmp_path)
        fake = run()
        folder = tmp_path / "frames"
        extract_bitmap_frames(
            Path("film.mkv"), GROUPS, FRAME, WHOLE, duration_s=1.0, folder=folder, ffmpeg="ff"
        )
        command = fake.calls[0][0]
        assert command[command.index("-i") + 1] == str(Path.cwd() / "film.mkv")

    def test_what_an_earlier_run_left_is_removed(
        self, tmp_path: Path, run: Callable[..., FakeRun]
    ) -> None:
        (tmp_path / "t0").mkdir()
        (tmp_path / "t0" / "1500.png").write_bytes(b"old")
        (tmp_path / "t0" / "notes.txt").write_text("mine")
        run()
        extract_bitmap_frames(
            Path("/a.mkv"), GROUPS, FRAME, WHOLE, duration_s=1.0, folder=tmp_path, ffmpeg="ff"
        )
        assert [path.name for path in (tmp_path / "t0").iterdir()] == ["notes.txt"]

    def test_the_progress_is_that_of_the_video_not_of_the_clock_of_the_file(
        self, tmp_path: Path, run: Callable[..., FakeRun]
    ) -> None:
        """A recording whose clock starts at 3600 s: ffmpeg reports (3600 + done) / (3600 + 60)."""
        fake = run(fractions=[3600 / 3660, 3630 / 3660, 1.0, 3500 / 3660])
        seen: list[float] = []
        extract_bitmap_frames(
            Path("/a.ts"), GROUPS, FRAME, WHOLE,
            duration_s=60.0, folder=tmp_path, ffmpeg="ff", start_s=3600.0, on_fraction=seen.append,
        )  # fmt: skip
        assert fake.calls[0][1]["duration_s"] == 3660.0
        assert seen == pytest.approx([0.0, 0.5, 1.0, 0.0])

    def test_without_a_start_the_progress_is_passed_as_it_is(
        self, tmp_path: Path, run: Callable[..., FakeRun]
    ) -> None:
        fake = run(fractions=[0.25, 1.0])
        seen: list[float] = []
        extract_bitmap_frames(
            Path("/a.mkv"), GROUPS, FRAME, WHOLE,
            duration_s=60.0, folder=tmp_path, ffmpeg="ff", on_fraction=seen.append,
        )  # fmt: skip
        assert seen == [0.25, 1.0]
        assert fake.calls[0][1]["on_fraction"] == seen.append

    def test_a_cancellation_is_passed_to_ffmpeg_and_comes_back(
        self, tmp_path: Path, run: Callable[..., FakeRun]
    ) -> None:
        run(fail=OperationCancelled())
        cancel = lambda: True  # noqa: E731
        with pytest.raises(OperationCancelled):
            extract_bitmap_frames(
                Path("/a.mkv"), GROUPS, FRAME, WHOLE,
                duration_s=60.0, folder=tmp_path, ffmpeg="ff", cancel=cancel,
            )  # fmt: skip

    def test_the_cancel_check_reaches_ffmpeg(
        self, tmp_path: Path, run: Callable[..., FakeRun]
    ) -> None:
        fake = run()
        cancel = lambda: False  # noqa: E731
        extract_bitmap_frames(
            Path("/a.mkv"), GROUPS, FRAME, WHOLE,
            duration_s=60.0, folder=tmp_path, ffmpeg="ff", cancel=cancel,
        )  # fmt: skip
        assert fake.calls[0][1]["cancel"] is cancel

    def test_an_ffmpeg_older_than_5_1_says_so(
        self, tmp_path: Path, run: Callable[..., FakeRun]
    ) -> None:
        run(
            fail=FfmpegError(
                "ffmpeg s'est arrêté en erreur (code 1) : Unrecognized option 'fps_mode'. | "
                "Error splitting the argument list: Option not found"
            )
        )
        with pytest.raises(FfmpegError, match=r"5\.1") as caught:
            extract_bitmap_frames(
                Path("/a.mkv"), GROUPS, FRAME, WHOLE, duration_s=1.0, folder=tmp_path, ffmpeg="ff"
            )
        assert "fps_mode" not in str(caught.value)

    def test_any_other_failure_is_passed_on_as_it_is(
        self, tmp_path: Path, run: Callable[..., FakeRun]
    ) -> None:
        failure = FfmpegError("ffmpeg s'est arrêté en erreur (code 254) : No such file")
        run(fail=failure)
        with pytest.raises(FfmpegError) as caught:
            extract_bitmap_frames(
                Path("/a.mkv"), GROUPS, FRAME, WHOLE, duration_s=1.0, folder=tmp_path, ffmpeg="ff"
            )
        assert caught.value is failure

    def test_nothing_to_read_runs_nothing(
        self, tmp_path: Path, run: Callable[..., FakeRun]
    ) -> None:
        fake = run()
        extract_bitmap_frames(
            Path("/a.mkv"), [], FRAME, WHOLE, duration_s=1.0, folder=tmp_path / "x", ffmpeg="ff"
        )
        extract_bitmap_frames(
            Path("/a.mkv"), [CanvasGroup(None, [])], FRAME, WHOLE,
            duration_s=1.0, folder=tmp_path / "x", ffmpeg="ff",
        )  # fmt: skip
        assert fake.calls == []
        assert not (tmp_path / "x").exists()

    def test_without_ffmpeg_nothing_starts(
        self, tmp_path: Path, run: Callable[..., FakeRun], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from bdstyler.encoders import ffmpeg
        from bdstyler.tasks import BackendUnavailableError

        fake = run()
        monkeypatch.setattr(ffmpeg.shutil, "which", lambda *a, **k: None)
        with pytest.raises(BackendUnavailableError, match="ffmpeg"):
            extract_bitmap_frames(
                Path("/a.mkv"), GROUPS, FRAME, WHOLE, duration_s=1.0, folder=tmp_path
            )
        assert fake.calls == []
