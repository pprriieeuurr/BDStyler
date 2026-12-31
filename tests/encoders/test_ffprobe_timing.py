"""The times of the packets of a fast video: its real rate, whatever its file claims.

``probe_media`` reads them at three places of the file (a Matroska stream says the rate it was
made for, and a variable-rate video can begin at the grid of its times and slow down), and
``parse_timing`` leaves out the last times, where the pictures still to be decoded leave holes
(B-frames).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.rate_conversion import Timing, timing_of
from bdstyler.encoders.ffprobe import (
    key_command,
    parse_key_lead,
    parse_probe,
    parse_timing,
    probe_media,
    timing_command,
)
from bdstyler.models import FPS_23_976, FPS_25, FrameRate


def fast_stream(base: str, average: str, **fields: Any) -> dict[str, Any]:
    return {
        "codec_type": "video", "codec_name": "h264", "index": 0,
        "r_frame_rate": base, "avg_frame_rate": average, **fields,
    }  # fmt: skip


class TestTheAverageRate:
    """``VideoStreamInfo.average_frame_rate``: what the file says its pictures a second are."""

    @pytest.mark.parametrize(
        ("base", "average", "expected"),
        [
            ("24000/1001", "24000/1001", FPS_23_976),
            ("600/1", "271800/7199", FrameRate(271800, 7199)),  # a phone video
            ("60/1", "0/0", None),
            ("60/1", "N/A", None),
            ("60/1", "0/1", None),
            ("60/1", "garbage", None),
        ],
    )
    def test_it_is_the_average_of_ffprobe(
        self, base: str, average: str, expected: FrameRate | None
    ) -> None:
        video = parse_probe({"streams": [fast_stream(base, average)]}, Path("x")).video
        assert video is not None and video.average_frame_rate == expected

    def test_a_stream_that_says_nothing_has_none(self) -> None:
        video = parse_probe({"streams": [{"codec_type": "video"}]}, Path("x")).video
        assert video is not None
        assert (video.frame_rate, video.average_frame_rate) == (None, None)

    def test_the_base_rate_stays_the_rate_of_the_video(self) -> None:
        video = parse_probe({"streams": [fast_stream("2000/1", "30/1")]}, Path("x")).video
        assert video is not None and video.frame_rate == FrameRate(2000)
        assert timing_of(video) is Timing.IRREGULAR

    def test_an_interlaced_video_counts_at_the_rate_of_its_pictures(self) -> None:
        # the average of the PAFF stream of the test above: the rate of its pictures is the one
        # that counts, and it says the same
        stream = fast_stream("50/1", "25/1", field_order="tt")
        video = parse_probe({"streams": [stream]}, Path("x")).video
        assert video is not None and video.frame_rate == FPS_25
        assert timing_of(video) is Timing.STEADY


def times(count: int, step: float, first: float = 0.0) -> str:
    """The answer of :func:`timing_command` for ``count`` packets ``step`` seconds apart."""
    return "".join(f"{first + n * step:.6f}\n" for n in range(count))


class TestTheTimesOfThePackets:
    """A file can claim a rate its pictures do not have; the times of its packets cannot."""

    @pytest.mark.parametrize(
        ("step", "expected"),
        [(1 / 60, FrameRate(60)), (1001 / 60000, FrameRate(60000, 1001)), (1 / 25, FPS_25)],
    )
    def test_the_rate_is_the_one_of_the_packets_from_the_first_to_the_last(
        self, step: float, expected: FrameRate
    ) -> None:
        assert parse_timing(times(240, step)) == expected

    def test_milliseconds_are_enough(self) -> None:
        # Matroska rounds the times of 59.94 pictures a second to the millisecond
        rounded = "".join(f"{round(n * 1001 / 60) / 1000:.3f}\n" for n in range(240))
        assert parse_timing(rounded) == FrameRate(60000, 1001)

    def test_the_packets_come_in_decoding_order_not_in_presentation_order(self) -> None:
        # B-frames: 0, 3, 1, 2, 6, 4, 5 ...
        order = [3 * (n // 3) + (0, 2, 1)[n % 3] for n in range(240)]
        text = "".join(f"{n / 30:.6f}\n" for n in order)
        assert parse_timing(text) == FrameRate(30)

    def test_an_irregular_video_has_fewer_pictures_than_its_grid(self) -> None:
        grid = 1 / 120
        steps = [4, 5, 4, 3, 9, 4, 4, 12, 4, 4] * 24  # on average 5.3 grid steps
        at, text = 0.0, ""
        for step in steps:
            text += f"{at:.6f}\n"
            at += step * grid
        found = parse_timing(text)
        assert found is not None and 22 < found.value < 23

    @pytest.mark.parametrize(
        "text",
        ["", "N/A\nN/A\n", times(29, 1 / 60), "garbage\n" * 100, times(100, 0.0), "inf\n" * 40],
        ids=["empty", "no time", "too few", "garbage", "does not advance", "not a number"],
    )
    def test_what_says_nothing_is_none(self, text: str) -> None:
        assert parse_timing(text) is None

    def test_lines_that_are_no_time_are_skipped(self) -> None:
        assert parse_timing(times(120, 1 / 50) + "N/A\n\n") == FrameRate(50)

    @pytest.mark.parametrize("reverse", [False, True], ids=["pictures ahead", "reversed groups"])
    @pytest.mark.parametrize("depth", [1, 2, 4, 8, 16])
    def test_the_holes_of_a_reordering_are_not_a_slower_rate(
        self, depth: int, reverse: bool
    ) -> None:
        # groups of `depth` + 1 pictures that are decoded out of order: the P-frame first, then
        # the B-frames that come before it in time (or, at the worst, from the last to the
        # first). However many packets are read, the pictures still to be decoded leave holes
        # among the times and the last ones are far ahead (a deep pyramid of B-frames: libx265
        # "slower" made 60 a second read as 58.8, libx264 with 16 B-frames as 57.6)
        order = [0]
        for group in range(260):
            pictures = list(range(group * (depth + 1) + 1, (group + 1) * (depth + 1) + 1))
            order += pictures[::-1] if reverse else [pictures[-1], *pictures[:-1]]
        for packets in range(240, 240 + depth + 1):
            text = "".join(f"{n / 60:.6f}\n" for n in order[:packets])
            assert parse_timing(text) == FrameRate(60), packets

    def test_a_short_answer_is_counted_over_thirty_times_at_least(self) -> None:
        # 32 times, 16 at 60 a second then 16 at 10: leaving out the 16 last (the reordering)
        # would count the fast part only; the 30 first are counted
        fast = [n / 60 for n in range(16)]
        slow = [fast[-1] + (n + 1) / 10 for n in range(16)]
        found = parse_timing("".join(f"{time:.6f}\n" for time in fast + slow))
        assert found is not None and 17 < found.value < 18.5

    def test_the_command_reads_a_few_packets_of_the_stream_and_nothing_else(self) -> None:
        command = timing_command(Path("dossier avec espaces/film.mkv"), 2, "/opt/ffprobe")
        assert command[0] == "/opt/ffprobe" and command[-1].endswith("film.mkv")
        assert command[command.index("-select_streams") + 1] == "2"
        assert command[command.index("-read_intervals") + 1] == "%+#240"
        assert command[command.index("-show_entries") + 1] == "packet=pts_time"
        assert not {"-show_streams", "-show_format", "-count_frames"} & set(command)

    @pytest.mark.parametrize(
        ("start", "interval"),
        [(0.0, "%+#240"), (21.5, "21.500%+#240"), (3600 / 3, "1200.000%+#240")],
    )
    def test_the_command_can_start_further_into_the_file(self, start: float, interval: str) -> None:
        command = timing_command(Path("film.mkv"), 0, start=start)
        assert command[command.index("-read_intervals") + 1] == interval


class TestTheFirstKeyPacket:
    """``key_lead_s``: what a copy of a video leaves out, ffmpeg copying from its first key
    packet on."""

    @pytest.mark.parametrize(
        ("answer", "expected"),
        [
            ("pts_time=1.5|flags=K__\nstart_time=1.5\nstart_time=1.5\n", 0.0),
            # a stream that starts between two key pictures, as a cut recording does
            (
                "pts_time=3.156|flags=___\npts_time=3.907|flags=K__|\npts_time=4.9|flags=K__\n"
                "start_time=3.156\n",
                0.751,
            ),
            # the pictures shown before a key one and coded after it are not what starts it
            ("pts_time=2.0|flags=K__\npts_time=1.9|flags=___\nstart_time=1.9\n", 0.1),
            ("pts_time=1.0|flags=K__\nstart_time=1.0000001\n", 0.0),  # never negative
            ("pts_time=N/A|flags=K__\npts_time=2.0|flags=K__\nstart_time=1.0\n", None),
            ("pts_time=1.4|flags=___\nstart_time=1.4\n", None),
            ("pts_time=1.4|flags=K__\n", None),
            ("", None),
        ],
    )
    def test_it_is_how_long_after_the_start_the_first_key_packet_comes(
        self, answer: str, expected: float | None
    ) -> None:
        found = parse_key_lead(answer)
        assert found == (None if expected is None else pytest.approx(expected))

    def test_the_command_reads_the_packets_of_the_stream_and_nothing_else(self) -> None:
        command = key_command(Path("dossier avec espaces/film.ts"), 0, "/opt/ffprobe")
        assert command[0] == "/opt/ffprobe" and command[-1].endswith("film.ts")
        assert command[command.index("-select_streams") + 1] == "0"
        entries = command[command.index("-show_entries") + 1]
        assert entries == "stream=start_time:packet=pts_time,flags"
        assert not {"-show_streams", "-show_format", "-count_frames"} & set(command)


class TestMeasuringWhileAnalyzing:
    """``probe_media`` reads the packets only for a progressive video of 40 pictures or more."""

    def run_with(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        stream: dict[str, Any],
        packets: str | Exception | list[str | Exception] = "",
        code: int = 0,
        duration: str | None = None,
        timeout: float = 60.0,
    ) -> tuple[Any, list[list[str]]]:
        """Analyses a file whose video is ``stream``: each reading of packets gets the next of
        ``packets`` if it is a list (the last one for the others), else the same answer;
        ``duration``: that of the file, as ffprobe writes it.
        """
        source = tmp_path / "essai.mkv"
        source.write_bytes(b"x")
        commands: list[list[str]] = []
        answers = packets if isinstance(packets, list) else [packets]
        self.timeouts: list[float] = []
        payload: dict[str, Any] = {"streams": [stream]}
        if duration is not None:
            payload["format"] = {"duration": duration}

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            commands.append(command)
            if "-read_intervals" not in command:
                return subprocess.CompletedProcess(command, 0, json.dumps(payload), "")
            self.timeouts.append(kwargs["timeout"])
            answer = answers[min(len(self.timeouts), len(answers)) - 1]
            if isinstance(answer, Exception):
                raise answer
            return subprocess.CompletedProcess(command, code, answer, "")

        monkeypatch.setattr(subprocess, "run", run)
        return probe_media(source, ffprobe="ffprobe", timeout=timeout).video, commands

    def test_a_file_that_claims_its_rate_is_caught_by_its_packets(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        # Matroska says the rate it was made for, 120 a second, for 32 pictures a second
        video, commands = self.run_with(
            monkeypatch, tmp_path, fast_stream("120/1", "120/1", index=3), times(240, 1 / 32)
        )
        assert video.frame_rate == FrameRate(120)
        assert video.average_frame_rate is not None and 31.9 < video.average_frame_rate.value < 32.1
        assert timing_of(video) is Timing.IRREGULAR
        assert len(commands) == 2 and commands[1][commands[1].index("-select_streams") + 1] == "3"

    def test_a_file_of_unknown_length_is_read_at_its_start(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        for duration in (None, "N/A", "0.000000", "-5"):
            _, commands = self.run_with(
                monkeypatch,
                tmp_path,
                fast_stream("60/1", "60/1"),
                times(240, 1 / 60),
                duration=duration,
            )
            assert [c[c.index("-read_intervals") + 1] for c in commands[1:]] == ["%+#240"]

    def test_the_length_of_the_video_serves_when_the_format_has_none(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        # Matroska keeps the length of a stream in a tag, and some files give none for the file
        stream = fast_stream("60/1", "60/1", tags={"DURATION": "00:01:30.000000000"})
        _, commands = self.run_with(monkeypatch, tmp_path, stream, times(240, 1 / 60))
        assert [c[c.index("-read_intervals") + 1] for c in commands[1:]] == [
            "%+#240",
            "30.000%+#240",
            "60.000%+#240",
        ]

    def test_the_packets_are_read_at_three_places_of_the_file(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        _, commands = self.run_with(
            monkeypatch,
            tmp_path,
            fast_stream("60/1", "60/1", index=2),
            times(240, 1 / 60),
            duration="90.000000",
        )
        assert [c[c.index("-read_intervals") + 1] for c in commands[1:]] == [
            "%+#240",
            "30.000%+#240",
            "60.000%+#240",
        ]
        assert {c[c.index("-select_streams") + 1] for c in commands[1:]} == {"2"}

    def test_a_video_that_begins_at_its_grid_and_slows_down_is_caught(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        # Matroska says 60 a second for the whole file, and its first packets are at 60 (a
        # screen recording begins with a burst of activity), but a third of the way in it has
        # 5 pictures a second: the average of what was read says so
        video, _ = self.run_with(
            monkeypatch,
            tmp_path,
            fast_stream("60/1", "60/1"),
            [times(240, 1 / 60), times(240, 1 / 5), times(240, 1 / 5)],
            duration="90.000000",
        )
        assert video.average_frame_rate is not None
        assert 23 < video.average_frame_rate.value < 24  # (60 + 5 + 5) / 3
        assert timing_of(video) is Timing.IRREGULAR

    def test_a_steady_video_is_steady_at_every_place(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        video, _ = self.run_with(
            monkeypatch,
            tmp_path,
            fast_stream("50/1", "50/1"),
            [times(240, 1 / 50), times(240, 1 / 49.8), times(240, 1 / 50.1)],
            duration="90.000000",
        )
        assert timing_of(video) is Timing.STEADY

    def test_a_place_that_cannot_be_read_is_left_out(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        # a seek that finds nothing (a file without an index), then a place that is read
        video, commands = self.run_with(
            monkeypatch,
            tmp_path,
            fast_stream("60/1", "60/1"),
            [times(240, 1 / 60), "", times(240, 1 / 10)],
            duration="90.000000",
        )
        assert len(commands) == 4
        assert video.average_frame_rate is not None
        assert 34 < video.average_frame_rate.value < 36  # (60 + 10) / 2
        assert timing_of(video) is Timing.IRREGULAR

    def test_a_place_that_is_too_slow_ends_the_reading(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        video, commands = self.run_with(
            monkeypatch,
            tmp_path,
            fast_stream("60/1", "60/1"),
            [times(240, 1 / 30), subprocess.TimeoutExpired("ffprobe", 10), times(240, 1 / 5)],
            duration="90.000000",
        )
        assert len(commands) == 3  # the analysis and two places: the third is not tried
        assert video.average_frame_rate == FrameRate(30)

    @pytest.mark.parametrize(("timeout", "expected"), [(60.0, 10.0), (3.0, 3.0)])
    def test_a_place_never_takes_more_than_a_few_seconds(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, timeout: float, expected: float
    ) -> None:
        self.run_with(
            monkeypatch,
            tmp_path,
            fast_stream("60/1", "60/1"),
            times(240, 1 / 60),
            duration="90.000000",
            timeout=timeout,
        )
        assert self.timeouts == [expected] * 3

    def test_the_lower_of_the_two_averages_counts(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        # the file counts 32 on average, its first packets are regular at 60
        video, _ = self.run_with(
            monkeypatch, tmp_path, fast_stream("60/1", "32/1"), times(240, 1 / 60)
        )
        assert video.average_frame_rate == FrameRate(32)
        # the other way round: what the packets say is lower
        video, _ = self.run_with(
            monkeypatch, tmp_path, fast_stream("60/1", "60/1"), times(240, 1 / 30)
        )
        assert video.average_frame_rate == FrameRate(30)

    def test_a_steady_video_stays_steady(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        video, _ = self.run_with(
            monkeypatch, tmp_path, fast_stream("60000/1001", "60000/1001"), times(240, 1001 / 60000)
        )
        assert timing_of(video) is Timing.STEADY

    def test_a_file_without_an_average_gets_the_one_of_its_packets(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        video, _ = self.run_with(
            monkeypatch, tmp_path, fast_stream("50/1", "0/0"), times(240, 1 / 50)
        )
        assert video.average_frame_rate == FrameRate(50)

    @pytest.mark.parametrize(
        "packets",
        [subprocess.TimeoutExpired("ffprobe", 5), OSError("accès refusé"), "", "N/A\n" * 50],
        ids=["timeout", "cannot start", "no answer", "no time"],
    )
    def test_the_analysis_does_not_fail_when_the_packets_cannot_be_read(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, packets: str | Exception
    ) -> None:
        video, _ = self.run_with(monkeypatch, tmp_path, fast_stream("60/1", "60/1"), packets)
        assert video.frame_rate == FrameRate(60) and video.average_frame_rate == FrameRate(60)
        video, _ = self.run_with(monkeypatch, tmp_path, fast_stream("60/1", "0/0"), packets)
        assert video.average_frame_rate is None

    def test_a_failing_second_call_is_ignored(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        video, _ = self.run_with(
            monkeypatch, tmp_path, fast_stream("60/1", "60/1"), times(240, 1 / 10), code=1
        )
        assert video.average_frame_rate == FrameRate(60)

    @pytest.mark.parametrize(
        "stream",
        [
            fast_stream("25/1", "25/1"),
            fast_stream("24000/1001", "24000/1001"),
            fast_stream("39.9/1", "39.9/1"),
            fast_stream("60/1", "30/1", field_order="tt"),  # interlaced: its pictures are 30
            {"codec_type": "video"},
        ],
        ids=["25", "23.976", "just below 40", "interlaced", "no rate"],
    )
    def test_a_video_that_cannot_be_chosen_by_its_count_is_not_read_twice(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, stream: dict[str, Any]
    ) -> None:
        _, commands = self.run_with(monkeypatch, tmp_path, stream, times(240, 1 / 99))
        assert len(commands) == 1

    def test_a_file_without_a_video_is_read_once(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        source = tmp_path / "son.mka"
        source.write_bytes(b"x")
        calls: list[list[str]] = []

        def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
            calls.append(command)
            return subprocess.CompletedProcess(command, 0, '{"streams": []}', "")

        monkeypatch.setattr(subprocess, "run", run)
        assert probe_media(source, ffprobe="ffprobe").video is None
        assert len(calls) == 1


#: The pictures of a 120 a second clip that are kept: irregular, 40 a second on average.
_IRREGULAR_PICTURES = "select='eq(mod(n\\,4)\\,0)+eq(mod(n\\,9)\\,5)'"


@pytest.mark.integration
@pytest.mark.usefixtures("real_tools")
class TestRealFilesWhoseRateIsNotTheirPictures:
    """Containers differ in what they say: MP4 counts its pictures, Matroska says the rate that
    the file was made for, so only the times of the packets tell a variable-rate Matroska.
    """

    def make(
        self,
        tmp_path: Path,
        name: str,
        graph: str,
        rate: str,
        *,
        seconds: int = 12,
        x264: str = "",
    ) -> Path:
        ffmpeg = shutil.which("ffmpeg")
        assert ffmpeg is not None
        source = tmp_path / name
        command = [
            ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
            "-f", "lavfi", "-i", f"testsrc2=size=320x180:rate={rate}:duration={seconds}",
            "-vf", graph, "-fps_mode", "passthrough",
            "-c:v", "libx264", "-preset", "ultrafast", "-x264-params", x264,
            "-pix_fmt", "yuv420p", str(source),
        ]  # fmt: skip
        subprocess.run(command, check=True, timeout=120)
        return source

    @pytest.mark.parametrize("extension", ["mkv", "mp4"])
    def test_a_variable_rate_video_is_irregular(self, tmp_path: Path, extension: str) -> None:
        source = self.make(tmp_path, f"vfr.{extension}", _IRREGULAR_PICTURES, "120")
        video = probe_media(source).video
        assert video is not None and video.frame_rate == FrameRate(120)
        assert video.average_frame_rate is not None
        assert 38 < video.average_frame_rate.value < 42  # 40 on average
        assert timing_of(video) is Timing.IRREGULAR

    @pytest.mark.parametrize(
        ("extension", "rate", "expected"),
        [("mkv", "60000/1001", FrameRate(60000, 1001)), ("mp4", "60", FrameRate(60)),
         ("mkv", "50", FrameRate(50))],
    )  # fmt: skip
    def test_a_constant_rate_video_is_steady(
        self, tmp_path: Path, extension: str, rate: str, expected: FrameRate
    ) -> None:
        source = self.make(tmp_path, f"cfr.{extension}", "null", rate)
        video = probe_media(source).video
        assert video is not None and video.frame_rate == expected
        assert timing_of(video) is Timing.STEADY

    def test_a_deep_pyramid_of_b_frames_does_not_make_a_constant_rate_variable(
        self, tmp_path: Path
    ) -> None:
        # 16 B-frames in a row: the 240 first packets (in decoding order) leave holes in the
        # times, which made 60 a second read as 57.6, so as a variable rate
        source = self.make(tmp_path, "pyramid.mkv", "null", "60", x264="bframes=16:b-adapt=0")
        video = probe_media(source).video
        assert video is not None and video.frame_rate == FrameRate(60)
        assert video.average_frame_rate is not None
        assert 59.9 < video.average_frame_rate.value < 60.1
        assert timing_of(video) is Timing.STEADY

    def test_a_video_that_begins_at_its_grid_and_slows_down_is_irregular(
        self, tmp_path: Path
    ) -> None:
        # 5 seconds at 60 a second, then 5 a second for 30 seconds, a keyframe every 60 pictures
        # (so the places where the packets are read start inside the slow part)
        picked = "select='lt(t\\,5)+not(mod(n\\,12))'"
        source = self.make(
            tmp_path, "slows.mkv", picked, "60", seconds=35, x264="keyint=60:scenecut=0"
        )
        video = probe_media(source).video
        assert video is not None and video.frame_rate == FrameRate(60)
        assert video.average_frame_rate is not None
        assert video.average_frame_rate.value < 30  # 8.3 in all, a few more in what was sampled
        assert timing_of(video) is Timing.IRREGULAR
