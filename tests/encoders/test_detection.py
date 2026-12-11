"""Black pictures, silences and scene changes found by one pass of ffmpeg: the command, the
reading of its log, the run (ffmpeg replaced), and the real pass on clips of four containers and
on clips whose filters ffmpeg has to rebuild.
"""

from __future__ import annotations

import dataclasses
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path, PureWindowsPath
from typing import TYPE_CHECKING, Any, NamedTuple

import pytest

from bdstyler import i18n
from bdstyler.encoders import detection, ffmpeg
from bdstyler.encoders.detection import (
    Detection,
    Detector,
    Interval,
    detection_command,
    parse_log,
    parse_start,
    run_detection,
    start_command,
)
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.tools import TOOL_HINT
from bdstyler.tasks import BackendError, BackendUnavailableError, OperationCancelled

if TYPE_CHECKING:
    from conftest import BreaksClip, RebuiltClip

#: The default sensitivity, on the streams of a clip of ``breaks_clip``: picture 0, sound 1.
BLACK = Detection(Detector.BLACK, 0, 0.10, 0.5)
SILENCE = Detection(Detector.SILENCE, 1, -35, 1.5)
SCENES = Detection(Detector.SCENES, 0, 10)
FILM = Path("film.mkv")

# --------------------------------------------------------------------------- #
# What the detectors write to the log of ffmpeg 6.1 (``-v info``), as it wrote it
# --------------------------------------------------------------------------- #
#: The address of a filter (``%p``) as the log prints it. ffmpeg builds new filters one after the
#: other when it rebuilds its graph; their addresses are not a way to tell them apart (a freed
#: address may be given again: see ``REUSED_LOG``), so the parser must not depend on them, and the
#: tests give the lines of one interval the same address or different ones, as they came.
OLD, NEW, NEWER = "0x55eacf598000", "0x55eacf5750c0", "0x55eacf5a9d40"


def black_said(start: float, end: float, filter: str = OLD) -> str:
    """The line of ``blackdetect`` for a black picture (it writes it when the picture ends)."""
    return (
        f"[blackdetect @ {filter}] black_start:{start:g} black_end:{end:g} "
        f"black_duration:{end - start:g}\n"
    )


def silence_said(start: float, end: float | None = None, filter: str = OLD) -> str:
    """The lines of ``silencedetect``: one when the silence has lasted long enough to count, with
    its start, and one when it ends (none if the file ends in it, in some versions)."""
    text = f"[silencedetect @ {filter}] silence_start: {start:g}\n"
    if end is not None:
        text += (
            f"[silencedetect @ {filter}] silence_end: {end:g} | silence_duration: {end - start:g}\n"
        )
    return text


def cut_said(time: float, filter: str = OLD) -> str:
    """The line of ``scdet`` for a cut."""
    return f"[scdet @ {filter}] lavfi.scd.score: 22.945, lavfi.scd.time: {time:g}\n"


BLACK_LOG = black_said(5.005, 6.045) + black_said(12.005, 13.525)
#: The last silence has a start and no end (what a file that ends in a silence gives in a version
#: of ffmpeg that does not flush its filters at the end).
SILENCE_LOG = (
    silence_said(5.00533, 6.00535) + silence_said(14.0053, 15.5054) + silence_said(22.0053)
)
SCENES_LOG = "".join(cut_said(time) for time in (5.005, 6.045, 12.005, 13.525))
#: A pass over the clip whose sound goes from 5.1 to stereo at 10 s, recorded on a loaded machine
#: (``-v repeat+info``, the lines of the detectors only): ffmpeg freed the first ``blackdetect``
#: and gave the new one its address, so the two halves of the black picture of 8 to 12 s (where the
#: change is) look like the work of one filter. The silence has another address in each half.
REUSED_LOG = """\
[silencedetect @ 0x5617cda3c700] silence_start: 2.00819
[blackdetect @ 0x5617cda3c400] black_start:2 black_end:3.04 black_duration:1.04
[silencedetect @ 0x5617cda3c700] silence_end: 4.00417 | silence_duration: 1.99598
[silencedetect @ 0x5617cda3c700] silence_start: 8.00819
[silencedetect @ 0x5617cda3c700] silence_end: 10.016 | silence_duration: 2.00781
[blackdetect @ 0x5617cda3c400] black_start:8 black_end:9.84 black_duration:1.84
[silencedetect @ 0x5617cda6fac0] silence_start: 10.016
[silencedetect @ 0x5617cda6fac0] silence_end: 12.0214 | silence_duration: 2.00535
[blackdetect @ 0x5617cda3c400] black_start:9.88 black_end:12.04 black_duration:2.16
[blackdetect @ 0x5617cda3c400] black_start:14 black_end:15.04 black_duration:1.04
[silencedetect @ 0x5617cda6fac0] silence_start: 16.0213
[silencedetect @ 0x5617cda6fac0] silence_end: 18.0214 | silence_duration: 2.00002
"""
#: The whole log of a pass for a black picture and a silence on a transport stream (``-v
#: info``, recorded): the lines of the detectors are among the others, and the sound goes from
#: 5.1 to stereo at 10 s, which makes ffmpeg build new filters (the second address).
FULL_LOG = """\
Input #0, mpegts, from 'film.ts':
  Duration: 00:00:20.00, start: 1.400000, bitrate: 279 kb/s
  Program 1
    Metadata:
      service_name    : Service01
      service_provider: FFmpeg
  Stream #0:0[0x100]: Video: h264 (Constrained Baseline), yuv420p(progressive), 64x36, 25 fps
  Stream #0:1[0x101]: Audio: ac3 (AC-3 / 0x332D4341), 48000 Hz, 5.1(side), fltp, 192 kb/s
Stream mapping:
  Stream #0:0 (h264) -> scale:default
  Stream #0:1 (ac3) -> silencedetect:default
  blackdetect:default -> Stream #0:0 (wrapped_avframe)
  silencedetect:default -> Stream #0:1 (pcm_s16le)
Output #0, null, to 'pipe:':
  Metadata:
    encoder         : Lavf60.16.100
[silencedetect @ 0x55eacf598000] silence_start: 3.00921
[silencedetect @ 0x55eacf598000] silence_end: 5.0026 | silence_duration: 1.9934
[silencedetect @ 0x55eacf598000] silence_start: 8.00819
[silencedetect @ 0x55eacf598000] silence_end: 10.016 | silence_duration: 2.00781
[silencedetect @ 0x55eacf5750c0] silence_start: 16.0213
[silencedetect @ 0x55eacf5750c0] silence_end: 18.0214 | silence_duration: 2.00002
[out#0/null @ 0x55eacf511140] video:234kB audio:11232kB subtitle:0kB other streams:0kB
frame=  500 fps=0.0 q=-0.0 Lsize=N/A time=00:00:20.00 bitrate=N/A speed= 103x
"""


#: How the line of a detector names the filter that wrote it. Up to ffmpeg 8.0 it is the name of the
#: filter (``[blackdetect @ 0x…]``); from 8.1 the filter writes through its filter context, which a
#: ``-filter_complex`` names ``Parsed_<filter>_<place in the graph>``, and a filter that the graph
#: names itself is ``<filter>@<name>``. ``{}`` stands for the name of the filter.
SPELLINGS = [
    pytest.param("{}", id="filter"),
    pytest.param("Parsed_{}_1", id="graph"),
    pytest.param("Parsed_{}_12", id="graph-12"),
    pytest.param("{}@mine", id="named"),
]
#: The lines of a detector, wherever a log has them.
DETECTOR_LINE = re.compile(r"^\[(blackdetect|silencedetect|scdet) @", re.MULTILINE)


def spelled(log: str, name: str) -> str:
    """``log`` (in the form of ffmpeg 6.1) as an ffmpeg that names its detectors ``name`` (one of
    ``SPELLINGS``) writes it: only what is between the bracket and the address changes."""
    return DETECTOR_LINE.sub(lambda found: f"[{name.format(found[1])} @", log)


def framecrc(ticks: int | str, *, time_base: str = "1/90000", dts: int | str | None = None) -> str:
    """What ``-f framecrc`` writes (ffmpeg 6.1) for one video packet at ``ticks`` (its
    presentation time; ``dts`` is its decoding time, the same by default)."""
    return (
        "#extradata 0:       33, 0x8dab08f2\n"
        "#software: Lavf60.16.100\n"
        f"#tb 0: {time_base}\n"
        "#media_type 0: video\n"
        "#codec_id 0: h264\n"
        "#dimensions 0: 64x36\n"
        "#sar 0: 1/1\n"
        f"0, {ticks if dts is None else dts:>10}, {ticks:>10}, 3600, 1784, 0x84c9ab96, S=1\n"
    )


# --------------------------------------------------------------------------- #
# What is asked
# --------------------------------------------------------------------------- #
class TestDetection:
    def test_a_detector_is_its_name(self) -> None:
        assert [str(detector) for detector in Detector] == ["black", "silence", "scenes"]

    @pytest.mark.parametrize(
        "arguments",
        [
            (Detector.BLACK, -1, 0.1, 0.5),  # a stream that is not one
            (Detector.BLACK, 0, math.nan, 0.5),
            (Detector.BLACK, 0, 0.1, math.inf),
            (Detector.SILENCE, 0, -math.inf, 1.5),
            (Detector.BLACK, 0, 1.5, 0.5),  # beyond the luma that exists
            (Detector.BLACK, 0, -0.1, 0.5),
            (Detector.BLACK, 0, 0.1, 0),  # nothing is shorter than "no duration"
            (Detector.BLACK, 0, 0.1, -1),
            (Detector.SILENCE, 0, 0, 1.5),  # 0 dB is full scale, not silence
            (Detector.SILENCE, 0, 3, 1.5),
            (Detector.SILENCE, 0, -35, 0),
            (Detector.SCENES, 0, 101, 0),
            (Detector.SCENES, 0, -1, 0),
            (Detector.SCENES, 0, 10, 1.5),  # a cut has no duration
        ],
    )
    def test_what_cannot_be_asked_is_refused(self, arguments: tuple[Any, ...]) -> None:
        with pytest.raises(ValueError):
            Detection(*arguments)

    @pytest.mark.parametrize(
        "arguments",
        [
            (Detector.BLACK, 0, 0, 0.001),
            (Detector.BLACK, 3, 1, 600),
            (Detector.SILENCE, 1, -0.001, 0.5),
            (Detector.SILENCE, 1, -90, 5),
            (Detector.SCENES, 0, 0, 0),
            (Detector.SCENES, 0, 100, 0),
            (Detector.SCENES, 2, 10, -0.0),
        ],
    )
    def test_the_limits_are_allowed(self, arguments: tuple[Any, ...]) -> None:
        assert Detection(*arguments).detector is arguments[0]

    def test_a_detection_and_an_interval_cannot_be_changed(self) -> None:
        with pytest.raises(dataclasses.FrozenInstanceError):
            BLACK.stream = 2  # type: ignore[misc]
        with pytest.raises(dataclasses.FrozenInstanceError):
            Interval(1.0, 2.0).start_s = 0.0  # type: ignore[misc]


def graph_of(detections: list[Detection]) -> str:
    """The filter graph that the command of ``detections`` holds."""
    command = detection_command("f", FILM, detections)
    return command[command.index("-filter_complex") + 1]


class TestCommand:
    def test_black_alone(self) -> None:
        assert detection_command("ffmpeg", FILM, [BLACK]) == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "repeat+info", "-i", "film.mkv",
            "-filter_complex", "[0:0]scale=320:-2:flags=area,blackdetect=d=0.5:pix_th=0.1[o0]",
            "-map", "[o0]", "-f", "null", "-",
        ]  # fmt: skip

    def test_silence_alone_is_not_scaled(self) -> None:
        assert detection_command("ffmpeg", FILM, [SILENCE]) == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "repeat+info", "-i", "film.mkv",
            "-filter_complex", "[0:1]silencedetect=noise=-35dB:d=1.5[o0]",
            "-map", "[o0]", "-f", "null", "-",
        ]  # fmt: skip

    def test_scenes_alone(self) -> None:
        assert detection_command("ffmpeg", FILM, [SCENES]) == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "repeat+info", "-i", "film.mkv",
            "-filter_complex", "[0:0]scale=320:-2:flags=area,scdet=threshold=10[o0]",
            "-map", "[o0]", "-f", "null", "-",
        ]  # fmt: skip

    def test_black_and_silence_are_one_pass(self) -> None:
        command = detection_command("ffmpeg", FILM, [BLACK, SILENCE])
        graph = (
            "[0:0]scale=320:-2:flags=area,blackdetect=d=0.5:pix_th=0.1[o0];"
            "[0:1]silencedetect=noise=-35dB:d=1.5[o1]"
        )
        assert command[command.index("-filter_complex") :] == [
            "-filter_complex", graph, "-map", "[o0]", "-map", "[o1]", "-f", "null", "-",
        ]  # fmt: skip
        assert command.count("-i") == 1  # the file is read once

    def test_the_log_is_at_the_level_where_the_detectors_speak(self) -> None:
        # ``info`` is where they write what they find, and ``repeat`` keeps ffmpeg from folding two
        # equal lines into "Last message repeated"; at ``error`` they would say nothing
        for detections in ([BLACK], [SILENCE], [SCENES], [BLACK, SILENCE]):
            command = detection_command("ffmpeg", FILM, detections)
            assert command[command.index("-v") + 1] == "repeat+info"

    def test_nothing_is_written_to_a_file_by_the_graph(self) -> None:
        # the findings are read from the log: a file would be opened again, and emptied, each time
        # ffmpeg rebuilds the graph (see the real tests of ``rebuilt_clip``)
        graph = graph_of([BLACK, SILENCE])
        assert "metadata" not in graph and "file=" not in graph
        assert graph_of([SCENES]) == "[0:0]scale=320:-2:flags=area,scdet=threshold=10[o0]"

    def test_the_index_of_the_stream_is_the_one_of_the_file(self) -> None:
        graph = graph_of([Detection(Detector.SILENCE, 7, -30, 1)])
        assert graph.startswith("[0:7]silencedetect=noise=-30dB:d=1[")

    def test_numbers_are_written_plainly(self) -> None:
        assert "blackdetect=d=0.8:pix_th=0.06[" in graph_of(
            [Detection(Detector.BLACK, 0, 0.06, 0.8)]
        )
        assert "pix_th=0.1[" in graph_of([BLACK]) and "d=0.5:" in graph_of([BLACK])
        assert "noise=-35dB:d=1.5[" in graph_of([SILENCE])
        assert "silencedetect=noise=-30dB:d=1[" in graph_of(
            [Detection(Detector.SILENCE, 1, -30, 1)]
        )
        assert "threshold=10[" in graph_of([SCENES])
        assert "threshold=5[" in graph_of([Detection(Detector.SCENES, 0, 5)])

    def test_a_whole_number_has_no_decimals_whatever_its_type(self) -> None:
        # the tables of sensitivity hold floats: ``-35.0`` is ``-35``, as ffmpeg's own examples
        assert "noise=-35dB:d=2[" in graph_of([Detection(Detector.SILENCE, 1, -35.0, 2.0)])
        assert "threshold=25[" in graph_of([Detection(Detector.SCENES, 0, 25.0)])
        assert "d=1:pix_th=0[" in graph_of([Detection(Detector.BLACK, 0, 0.0, 1.0)])

    def test_the_file_is_in_the_command_and_no_path_goes_into_the_graph(self) -> None:
        # a Windows file, with what a graph would have to escape: it is given to ``-i`` as it is
        source = PureWindowsPath("C:/Users/Léa O'Brien/Vidéos/film, [1];2.mkv")
        command = detection_command("C:/ffmpeg/bin/ffmpeg.exe", source, [BLACK, SILENCE])  # type: ignore[arg-type]
        graph = command[command.index("-filter_complex") + 1]
        assert command[0] == "C:/ffmpeg/bin/ffmpeg.exe"
        assert command[command.index("-i") + 1] == "C:\\Users\\Léa O'Brien\\Vidéos\\film, [1];2.mkv"
        assert not any(text in graph for text in ("Users", "C:", "\\", "film", "'", "txt"))

    def test_nothing_to_detect_is_an_error(self) -> None:
        with pytest.raises(ValueError, match="looks for something"):
            detection_command("ffmpeg", FILM, [])

    def test_a_stream_feeds_one_detection_only(self) -> None:
        # one chain reads a stream: black and scenes would both need the picture
        with pytest.raises(ValueError, match="one detection only"):
            detection_command("ffmpeg", FILM, [BLACK, SCENES])
        detection_command("ffmpeg", FILM, [BLACK, SILENCE, Detection(Detector.SCENES, 2, 10)])

    def test_a_kind_of_detection_is_made_once(self) -> None:
        # a line of the log says which filter wrote it, not which of two of a kind
        other = Detection(Detector.SILENCE, 2, -30, 1)
        with pytest.raises(ValueError, match="once per pass"):
            detection_command("ffmpeg", FILM, [SILENCE, other])
        with pytest.raises(ValueError, match="once per pass"):
            detection_command(
                "ffmpeg", FILM, [BLACK, SILENCE, Detection(Detector.BLACK, 3, 0.1, 1)]
            )

    def test_the_first_picture_is_a_second_output_when_the_clock_of_the_picture_is_asked(
        self,
    ) -> None:
        plain = detection_command("ffmpeg", FILM, [SILENCE])
        with_clock = detection_command("ffmpeg", FILM, [SILENCE], picture_stream=3)
        # what the pass does is not changed: the same input, graph and output come first
        assert with_clock[: len(plain)] == plain
        assert with_clock[len(plain) :] == [
            "-map", "0:3", "-c:v", "copy", "-copyinkf", "-frames:v", "1",
            "-f", "framecrc", "start.txt",
        ]  # fmt: skip
        assert with_clock.count("-i") == 1  # the file is still read once

    def test_the_first_picture_is_copied_not_decoded_and_not_waited_for_a_key_frame(self) -> None:
        # a copy costs nothing, and ``-copyinkf`` keeps the very first packet (the clock of an
        # MPEG-TS starts there, not at the first key frame that ffmpeg waits for by default)
        command = detection_command("ffmpeg", FILM, [BLACK, SILENCE], picture_stream=0)
        output = command[command.index("-map", command.index("null")) :]
        assert output[output.index("-c:v") + 1] == "copy" and "-copyinkf" in output
        assert output[output.index("-frames:v") + 1] == "1"

    def test_a_pass_without_a_picture_stream_writes_no_start(self) -> None:
        for detections in ([BLACK], [SILENCE], [SCENES], [BLACK, SILENCE]):
            command = detection_command("ffmpeg", FILM, detections)
            assert "framecrc" not in command and "copy" not in command

    def test_the_picture_stream_does_not_disturb_the_one_detection_per_stream_rule(self) -> None:
        # the picture is copied through its own output: the black chain reads it as before
        command = detection_command("ffmpeg", FILM, [BLACK, SILENCE], picture_stream=0)
        assert command[command.index("-filter_complex") + 1] == graph_of([BLACK, SILENCE])

    def test_the_run_that_reads_the_picture_alone(self) -> None:
        assert start_command("ffmpeg", FILM, 2) == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-i", "film.mkv",
            "-map", "0:2", "-c:v", "copy", "-copyinkf", "-frames:v", "1",
            "-f", "framecrc", "alone.txt",
        ]  # fmt: skip

    def test_the_file_of_the_run_alone_is_given_as_it_is(self) -> None:
        source = PureWindowsPath("C:/Users/Léa O'Brien/Vidéos/film, [1];2.mkv")
        command = start_command("ffmpeg", source, 0)  # type: ignore[arg-type]
        assert command[command.index("-i") + 1] == "C:\\Users\\Léa O'Brien\\Vidéos\\film, [1];2.mkv"


# --------------------------------------------------------------------------- #
# What the log says
# --------------------------------------------------------------------------- #
class TestParseLog:
    def test_black_intervals(self) -> None:
        assert parse_log(BLACK, BLACK_LOG) == [Interval(5.005, 6.045), Interval(12.005, 13.525)]

    def test_silences_are_a_start_and_an_end(self) -> None:
        assert parse_log(SILENCE, SILENCE_LOG) == [
            Interval(5.00533, 6.00535),
            Interval(14.0053, 15.5054),
            Interval(22.0053, None),  # lasts to the end of the file: no end said
        ]

    def test_scene_cuts_are_instants(self) -> None:
        assert parse_log(SCENES, SCENES_LOG) == [
            Interval(5.005, 5.005),
            Interval(6.045, 6.045),
            Interval(12.005, 12.005),
            Interval(13.525, 13.525),
        ]

    def test_the_log_of_a_whole_pass_is_read_for_each_detector(self) -> None:
        # the detectors' lines are among the stream and file lines of ffmpeg, in the order they were
        # written; the sound changed layout at 10 s, which made ffmpeg build a second filter
        # (the second address): what the first one found is there
        assert parse_log(SILENCE, FULL_LOG) == [
            Interval(3.00921, 5.0026),
            Interval(8.00819, 10.016),
            Interval(16.0213, 18.0214),
        ]
        assert parse_log(BLACK, FULL_LOG) == []
        assert parse_log(SCENES, FULL_LOG) == []

    @pytest.mark.parametrize("name", SPELLINGS)
    def test_the_name_that_ffmpeg_gives_the_filter_in_front_of_a_finding_does_not_matter(
        self, name: str
    ) -> None:
        # ffmpeg 8.1 and later: ``[Parsed_blackdetect_1 @ 0x…] black_start:…``, the same words
        assert parse_log(BLACK, spelled(BLACK_LOG, name)) == parse_log(BLACK, BLACK_LOG) != []
        assert parse_log(SILENCE, spelled(SILENCE_LOG, name)) == parse_log(SILENCE, SILENCE_LOG)
        assert parse_log(SCENES, spelled(SCENES_LOG, name)) == parse_log(SCENES, SCENES_LOG)
        assert parse_log(SILENCE, spelled(FULL_LOG, name)) == parse_log(SILENCE, FULL_LOG) != []
        assert parse_log(BLACK, spelled(REUSED_LOG, name)) == parse_log(BLACK, REUSED_LOG) != []
        assert parse_log(SILENCE, spelled(REUSED_LOG, name)) == parse_log(SILENCE, REUSED_LOG)

    @pytest.mark.parametrize("name", SPELLINGS)
    def test_only_the_lines_of_the_filter_of_the_detector_count_whatever_its_name(
        self, name: str
    ) -> None:
        text = spelled(BLACK_LOG + SILENCE_LOG + SCENES_LOG, name)
        assert parse_log(BLACK, text) == parse_log(BLACK, BLACK_LOG)
        assert parse_log(SILENCE, text) == parse_log(SILENCE, SILENCE_LOG)
        assert parse_log(SCENES, text) == parse_log(SCENES, SCENES_LOG)
        # the words of another filter's line do not count in this one's
        other = spelled("[scdet @ 0x1] black_start:1 black_end:2 black_duration:1\n", name)
        assert parse_log(BLACK, other) == []
        other = spelled("[blackdetect @ 0x1] lavfi.scd.score: 1, lavfi.scd.time: 2\n", name)
        assert parse_log(SCENES, other) == []

    def test_the_names_are_mixed_in_one_log(self) -> None:
        # a log may hold both (ffmpeg names the filters of each graph it builds the same way, but
        # nothing here depends on it)
        text = (
            "[blackdetect @ 0x1] black_start:2 black_end:3 black_duration:1\n"
            "[Parsed_blackdetect_1 @ 0x2] black_start:20 black_end:21 black_duration:1\n"
            "[blackdetect@mine @ 0x3] black_start:40 black_end:41 black_duration:1\n"
        )
        assert parse_log(BLACK, text) == [Interval(2, 3), Interval(20, 21), Interval(40, 41)]

    @pytest.mark.parametrize(
        "named",
        [
            "Parsed_blackdetect",  # no place in the graph
            "Parsed_blackdetect_",
            "Parsed_blackdetect_x",
            "Parsed_blackdetect_1x",
            "Parsed_blackdetect_-1",
            "Parsed_ablackdetect_1",
            "Parsed_blackdetect@mine_1",
            "Parsed_blackdetect@mine",
            "blackdetect_1",  # the place is only for a filter that the graph named by its number
            "blackdetect@",  # an instance has a name
            "ablackdetect",
            "blackdetect2",
            "Blackdetect",
            "Parsed_Blackdetect_1",
            "",
        ],
    )
    def test_a_name_that_ffmpeg_does_not_write_is_not_a_detector(self, named: str) -> None:
        text = f"[{named} @ 0x1] black_start:5 black_end:6 black_duration:1\n"
        assert parse_log(BLACK, text) == []
        assert parse_log(BLACK, text + black_said(2, 4)) == [Interval(2, 4)]

    def test_the_detectors_minimum_is_theirs_nothing_is_filtered_here(self) -> None:
        # blackdetect and silencedetect only write what lasts as long as they were told
        assert parse_log(BLACK, black_said(5, 5.24)) == [Interval(5, 5.24)]
        assert parse_log(SILENCE, silence_said(3, 3.2)) == [Interval(3, 3.2)]

    def test_only_the_lines_of_the_filter_of_the_detector_count(self) -> None:
        text = BLACK_LOG + SILENCE_LOG + SCENES_LOG
        assert parse_log(BLACK, text) == parse_log(BLACK, BLACK_LOG)
        assert parse_log(SILENCE, text) == parse_log(SILENCE, SILENCE_LOG)
        assert parse_log(SCENES, text) == parse_log(SCENES, SCENES_LOG)
        # the words of another filter's line do not count in this one's
        assert parse_log(BLACK, "[scdet @ 0x1] black_start:1 black_end:2 black_duration:1\n") == []
        assert (
            parse_log(SCENES, "[blackdetect @ 0x1] lavfi.scd.score: 1, lavfi.scd.time: 2\n") == []
        )

    def test_an_interval_that_starts_right_after_another_continues_it(self) -> None:
        # (nothing in the log says whether a rebuilt graph cut them: see the next class)
        assert parse_log(BLACK, black_said(1, 2) + black_said(2, 3)) == [Interval(1, 3)]
        assert parse_log(SILENCE, silence_said(1, 2) + silence_said(3)) == [Interval(1, None)]

    def test_a_second_start_inside_a_silence_is_ignored(self) -> None:
        text = silence_said(1) + silence_said(4, 6)
        assert parse_log(SILENCE, text) == [Interval(1, 6)]
        assert parse_log(SILENCE, silence_said(1) + silence_said(4)) == [Interval(1, None)]

    def test_an_end_with_no_start_is_ignored(self) -> None:
        text = (
            "[silencedetect @ 0x1] silence_end: 3 | silence_duration: 3\n"
            + silence_said(5, 7)
            + "[silencedetect @ 0x1] silence_end: 9 | silence_duration: 2\n"
        )
        assert parse_log(SILENCE, text) == [Interval(5, 7)]

    def test_an_end_before_its_start_is_ignored(self) -> None:
        end_2 = "[silencedetect @ 0x1] silence_end: 2 | silence_duration: 1\n"
        end_11 = "[silencedetect @ 0x1] silence_end: 11 | silence_duration: 3\n"
        assert parse_log(SILENCE, silence_said(8) + end_2) == [Interval(8, None)]
        assert parse_log(SILENCE, silence_said(8) + end_2 + end_11) == [Interval(8, 11)]
        text = "[blackdetect @ 0x1] black_start:5 black_end:2 black_duration:-3\n"
        assert parse_log(BLACK, text + black_said(8, 9)) == [Interval(8, 9)]

    @pytest.mark.parametrize("bad", ["nan", "inf", "-inf", "abc", "5s", "0x10", "--3", "1.5.2"])
    def test_a_value_that_is_not_a_finite_number_is_ignored(self, bad: str) -> None:
        text = f"[blackdetect @ 0x1] black_start:{bad} black_end:3 black_duration:1\n"
        text += f"[blackdetect @ 0x1] black_start:1 black_end:{bad} black_duration:1\n"
        assert parse_log(BLACK, text + black_said(2, 4)) == [Interval(2, 4)]
        text = f"[silencedetect @ 0x1] silence_start: {bad}\n" + silence_said(2, 4)
        assert parse_log(SILENCE, text) == [Interval(2, 4)]
        text = f"[scdet @ 0x1] lavfi.scd.score: 20, lavfi.scd.time: {bad}\n" + cut_said(3)
        assert parse_log(SCENES, text) == [Interval(3, 3)]

    def test_lines_that_are_not_in_the_form_of_the_detector_are_skipped(self) -> None:
        text = (
            "\n=\nbavardage\n   \n"
            "[blackdetect @ 0x1] \n"
            "[blackdetect @ 0x1] black_start:5\n"  # cut by a crash
            "[blackdetect @ 0x1] black_start:5 black_end:\n"
            "[blackdetect @ 0x1] a message of another kind\n"
            "[blackdetect @ ] black_start:5 black_end:6 black_duration:1\n"  # no address
            "blackdetect @ 0x1] black_start:5 black_end:6 black_duration:1\n"
        )
        assert parse_log(BLACK, text + black_said(2, 4)) == [Interval(2, 4)]

    def test_what_a_file_writes_in_its_tags_is_not_a_line_of_a_detector(self) -> None:
        # the log shows the tags of the input, indented, and a title may hold anything
        text = (
            "  Metadata:\n"
            "    title           : [blackdetect @ 0x1] black_start:1 black_end:9 black_duration:8\n"
            "                    : [silencedetect @ 0x1] silence_start: 1\n"
            "Input #0, matroska,webm, from '[scdet @ 0x1] lavfi.scd.score: 1, lavfi.scd.time: 5':\n"
            "    comment         : [Parsed_blackdetect_1 @ 0x1] black_start:1 black_end:9 "
            "black_duration:8\n"
            "                    : [Parsed_silencedetect_2 @ 0x1] silence_start: 1\n"
            "Input #0, mpegts, from '[Parsed_scdet_1 @ 0x1] lavfi.scd.score: 1, lavfi.scd.time: 5':"
            "\n"
        )
        for detection_asked in (BLACK, SILENCE, SCENES):
            assert parse_log(detection_asked, text) == []

    @pytest.mark.parametrize("address", ["0x5594d95f78c0", "000001C2A3B4D5E0", "0XABCDEF", "7F"])
    def test_the_address_of_a_filter_is_written_the_way_the_system_prints_a_pointer(
        self, address: str
    ) -> None:
        assert parse_log(BLACK, black_said(1, 2, address)) == [Interval(1, 2)]
        assert parse_log(SILENCE, silence_said(1, 2, address)) == [Interval(1, 2)]
        assert parse_log(SCENES, cut_said(1, address)) == [Interval(1, 1)]

    def test_the_line_breaks_of_windows_are_understood(self) -> None:
        assert parse_log(BLACK, BLACK_LOG.replace("\n", "\r\n")) == parse_log(BLACK, BLACK_LOG)
        assert parse_log(SCENES, SCENES_LOG.replace("\n", "\r\r\n")) == parse_log(
            SCENES, SCENES_LOG
        )
        assert parse_log(BLACK, BLACK_LOG.rstrip()) == parse_log(BLACK, BLACK_LOG)

    def test_a_negative_start_is_the_start_of_the_file(self) -> None:
        assert parse_log(BLACK, black_said(-0.04, 1.2)) == [Interval(0, 1.2)]
        assert parse_log(SILENCE, silence_said(-0.5)) == [Interval(0, None)]
        assert parse_log(SCENES, cut_said(-0.02)) == [Interval(0, 0)]
        assert parse_log(BLACK, black_said(-0.5, -0.1)) == []  # all before the file

    def test_a_log_with_nothing_in_it(self) -> None:
        for detection_asked in (BLACK, SILENCE, SCENES):
            assert parse_log(detection_asked, "") == []
            assert parse_log(detection_asked, "\n\n") == []


class TestParseLogAcrossARebuild:
    """ffmpeg builds new filters when the size of the picture or the layout of the sound changes
    (the old ones are flushed first): what was found before is in the log, and an interval that
    goes across the change is two lines, the second by another filter. Nothing in a line tells
    the filters apart (an address can be given again), so the times decide."""

    def test_what_the_old_filter_found_is_kept(self) -> None:
        text = black_said(2, 3.04, OLD) + black_said(8, 8.04, OLD) + black_said(14, 15.04, NEW)
        assert parse_log(BLACK, text) == [Interval(2, 3.04), Interval(8, 8.04), Interval(14, 15.04)]
        text = silence_said(3, 5, OLD) + silence_said(16, 18, NEW)
        assert parse_log(SILENCE, text) == [Interval(3, 5), Interval(16, 18)]
        assert parse_log(SCENES, cut_said(2, OLD) + cut_said(14, NEW)) == [
            Interval(2, 2),
            Interval(14, 14),
        ]

    @pytest.mark.parametrize(("old", "new"), [(OLD, NEW), (OLD, OLD)], ids=["other", "same"])
    def test_a_black_picture_that_goes_across_the_change_is_one(self, old: str, new: str) -> None:
        # the old filter ends it at its last picture, the new one starts at the next
        text = black_said(19.0053, 21.9653, old) + black_said(22, 25.04, new)
        assert parse_log(BLACK, text) == [Interval(19.0053, 25.04)]

    @pytest.mark.parametrize(("old", "new"), [(OLD, NEW), (OLD, OLD)], ids=["other", "same"])
    def test_a_silence_that_goes_across_the_change_is_one(self, old: str, new: str) -> None:
        text = silence_said(18.0053, 22.1867, old) + silence_said(22.1867, 25, new)
        assert parse_log(SILENCE, text) == [Interval(18.0053, 25)]

    def test_the_new_filter_may_start_a_little_before_the_old_one_ended(self) -> None:
        # (a frame of sound that the old graph had, 0.02 s: measured on a 5.1 to stereo change)
        text = silence_said(8.008, 22.016, OLD) + silence_said(21.9947, 24.9972, NEW)
        assert parse_log(SILENCE, text) == [Interval(8.008, 24.9972)]

    def test_the_new_filter_may_start_later_than_a_picture(self) -> None:
        # the picture and the sound of a capture are not read together: 0.16 s measured
        text = black_said(9, 9.84, OLD) + black_said(10, 11.04, NEW)
        assert parse_log(BLACK, text) == [Interval(9, 11.04)]

    def test_a_silence_that_the_old_filter_did_not_end_is_ended_by_the_new_one(self) -> None:
        # (a version of ffmpeg that does not flush)
        assert parse_log(SILENCE, silence_said(18, None, OLD) + silence_said(22.2, 25, NEW)) == [
            Interval(18, 25)
        ]

    def test_the_end_may_be_the_end_of_the_file(self) -> None:
        text = silence_said(18, 22.1, OLD) + silence_said(22.1, None, NEW)
        assert parse_log(SILENCE, text) == [Interval(18, None)]

    def test_a_change_cuts_the_interval_into_as_many_as_there_are_filters(self) -> None:
        text = black_said(5, 7, OLD) + black_said(7.04, 9, NEW) + black_said(9.04, 12, NEWER)
        assert parse_log(BLACK, text) == [Interval(5, 12)]

    def test_a_filter_that_got_the_address_of_the_one_before_it_is_no_different(self) -> None:
        # recorded: the log of a loaded machine, ffmpeg gave the new ``blackdetect`` the address of
        # the old one, and a join that wanted two addresses left a chapter in the middle of a break
        assert parse_log(BLACK, REUSED_LOG) == [
            Interval(2, 3.04),
            Interval(8, 12.04),
            Interval(14, 15.04),
        ]
        assert parse_log(SILENCE, REUSED_LOG) == [
            Interval(2.00819, 4.00417),
            Interval(8.00819, 12.0214),
            Interval(16.0213, 18.0214),
        ]

    @pytest.mark.parametrize(("first", "second"), [(OLD, OLD), (OLD, NEW)], ids=["same", "other"])
    def test_what_is_a_second_apart_or_more_stays_apart(self, first: str, second: str) -> None:
        assert parse_log(BLACK, black_said(1, 2, first) + black_said(14, 15, second)) == [
            Interval(1, 2),
            Interval(14, 15),
        ]
        assert parse_log(SILENCE, silence_said(3, 5, first) + silence_said(16, 18, second)) == [
            Interval(3, 5),
            Interval(16, 18),
        ]

    @pytest.mark.parametrize(("first", "second"), [(OLD, OLD), (OLD, NEW)], ids=["same", "other"])
    def test_the_limit_is_a_second(self, first: str, second: str) -> None:
        assert parse_log(BLACK, black_said(1, 2, first) + black_said(3, 4, second)) == [
            Interval(1, 4)
        ]
        assert parse_log(BLACK, black_said(1, 2, first) + black_said(3.01, 4, second)) == [
            Interval(1, 2),
            Interval(3.01, 4),
        ]

    def test_two_that_are_less_than_a_second_apart_are_one_whoever_wrote_them(self) -> None:
        # the cost of not knowing the filters: a break that is cut by a short flash of picture or
        # a click of sound is one break, which ends where the second part does
        assert parse_log(BLACK, black_said(1, 2, OLD) + black_said(2.5, 4, OLD)) == [Interval(1, 4)]
        assert parse_log(SILENCE, silence_said(18, 22, OLD) + silence_said(22.5, 25, OLD)) == [
            Interval(18, 25)
        ]

    def test_a_chain_of_close_intervals_is_one(self) -> None:
        text = black_said(5, 6, OLD) + black_said(6.5, 7, NEW) + black_said(7.5, 9, NEWER)
        assert parse_log(BLACK, text) == [Interval(5, 9)]

    def test_the_end_of_the_joined_interval_is_the_later_of_the_two(self) -> None:
        text = black_said(5, 12, OLD) + black_said(6, 8, NEW)
        assert parse_log(BLACK, text) == [Interval(5, 12)]

    def test_cuts_are_not_joined(self) -> None:
        text = cut_said(5, OLD) + cut_said(5.04, NEW)
        assert parse_log(SCENES, text) == [Interval(5, 5), Interval(5.04, 5.04)]


class TestParseStart:
    def test_the_time_of_the_first_packet_in_seconds(self) -> None:
        assert parse_start(framecrc(45000)) == 0.5
        assert parse_start(framecrc(0)) == 0.0
        assert parse_start(framecrc(900000)) == 10.0

    def test_the_time_base_of_the_stream_is_used(self) -> None:
        assert parse_start(framecrc(461, time_base="1/1000")) == pytest.approx(0.461)
        assert parse_start(framecrc(30000, time_base="1001/30000")) == pytest.approx(1001.0)
        assert parse_start(framecrc(12288, time_base="1/12288")) == 1.0

    def test_a_packet_before_the_start_is_negative(self) -> None:
        assert parse_start(framecrc(-45000)) == -0.5

    def test_the_presentation_time_comes_before_the_decoding_time(self) -> None:
        # a picture that waits for the ones that follow it (B frames) is decoded before it is shown
        assert parse_start(framecrc(0, dts=-7200)) == 0.0
        assert parse_start(framecrc(45000, dts=41400)) == 0.5

    def test_a_packet_without_a_presentation_time_has_its_decoding_time(self) -> None:
        assert parse_start(framecrc("NOPTS", dts=45000)) == 0.5

    @pytest.mark.parametrize(
        "text",
        [
            "",
            "\n\n",
            "#tb 0: 1/90000\n#media_type 0: video\n",  # no packet: nothing was copied
            framecrc("NOPTS", dts="NOPTS"),
            "0, 45000, 45000, 3600, 1784, 0x84c9ab96\n",  # no time base
            framecrc(45000, time_base="1/0"),
            framecrc(45000, time_base="0/90000"),
            framecrc(45000, time_base="-1/90000"),
            framecrc(45000, time_base="x/y"),
            "#tb 0: 1/90000\n1, 45000, 45000, 3600, 1784, 0x84c9ab96\n",  # not the stream 0
            "#tb 0: 1/90000\n0, 45000\n",  # a line cut by a crash
            "#tb 0: 1/90000\nnot a packet\n",
        ],
    )
    def test_what_has_no_time_is_none(self, text: str) -> None:
        assert parse_start(text) is None

    def test_only_the_first_packet_counts(self) -> None:
        text = framecrc(45000) + "0, 49000, 49000, 3600, 1784, 0x84c9ab96\n"
        assert parse_start(text) == 0.5

    def test_the_line_breaks_of_windows_and_blank_lines_are_understood(self) -> None:
        assert parse_start(framecrc(45000).replace("\n", "\r\n\r\n")) == 0.5


# --------------------------------------------------------------------------- #
# The run, with ffmpeg replaced
# --------------------------------------------------------------------------- #
class FakeFfmpeg:
    """Stands for ``run_ffmpeg`` in the detection module: records each call, gives the first one's
    ``stderr_sink`` the lines of ``log`` (as ``run_process`` does with the error output of ffmpeg),
    writes ``files`` (name → text or bytes) into the working folder it is given, and may raise.
    """

    def __init__(
        self,
        monkeypatch: pytest.MonkeyPatch,
        log: str = "",
        files: Mapping[str, str | bytes] | None = None,
        raises: BaseException | None = None,
        raises_on_call: int = 1,
    ) -> None:
        self.log = log
        self.files = files or {}
        self.raises = raises
        #: Which call (1 is the first) raises: the others run.
        self.raises_on_call = raises_on_call
        self.calls: list[dict[str, Any]] = []
        #: Was the working folder of each call a folder at that moment (``None``: it had none)?
        self.folder_existed: list[bool | None] = []
        #: The lines of the log that the sink did NOT take: what a failure would quote.
        self.left: list[str] = []
        monkeypatch.setattr(detection, "run_ffmpeg", self)

    def __call__(self, command: list[str], **options: Any) -> None:
        self.calls.append({"command": command, **options})
        folder: Path | None = options.get("cwd")
        self.folder_existed.append(None if folder is None else folder.is_dir())
        sink = options.get("stderr_sink")
        if sink is not None:
            self.left += [line for line in self.log.splitlines() if not sink(line)]
        if folder is not None:
            for name, content in self.files.items():
                data = content.encode("utf-8") if isinstance(content, str) else content
                (folder / name).write_bytes(data)
        if self.raises is not None and len(self.calls) == self.raises_on_call:
            raise self.raises


@pytest.fixture
def folders(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Path, dict[str, Any]]]:
    """The temporary folders that the detections make, with how they were asked for."""
    real = tempfile.TemporaryDirectory
    made: list[tuple[Path, dict[str, Any]]] = []

    def spy(*args: Any, **kwargs: Any) -> Any:
        folder = real(*args, **kwargs)
        made.append((Path(folder.name), kwargs))
        return folder

    monkeypatch.setattr(tempfile, "TemporaryDirectory", spy)
    return made


NO_SUCH_FILTER = (
    "ffmpeg s'est arrêté en erreur (code 8) : [AVFilterGraph @ 0x55d0c8a8] No such filter: "
    "'scdet' | Failed to set value 'scale=320:-2,scdet=threshold=10' for option "
    "'filter_complex': Filter not found | Error parsing global options: Filter not found"
)


class TestRunDetection:
    def test_the_results_come_back_in_the_order_of_the_detections(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeFfmpeg(monkeypatch, BLACK_LOG + SILENCE_LOG)
        black, silence = run_detection(FILM, [BLACK, SILENCE], duration_s=24.0, ffmpeg="f")
        assert black == parse_log(BLACK, BLACK_LOG)
        assert silence == parse_log(SILENCE, SILENCE_LOG)
        swapped = run_detection(FILM, [SILENCE, BLACK], duration_s=24.0, ffmpeg="f")
        assert swapped == [silence, black]

    @pytest.mark.parametrize("name", SPELLINGS)
    def test_the_lines_of_the_detectors_are_taken_and_the_others_are_left_to_the_failure(
        self, monkeypatch: pytest.MonkeyPatch, name: str
    ) -> None:
        # what a detector says is news, not an error: the 30 lines that explain a failure are
        # those of the decoder, not the findings (however ffmpeg names the filter in front of them)
        decoder = "[h264 @ 0x55] error while decoding MB 3 5, bytestream -4"
        fake = FakeFfmpeg(monkeypatch, spelled(FULL_LOG, name) + decoder + "\n")
        (silence,) = run_detection(FILM, [SILENCE], duration_s=24.0, ffmpeg="f")
        assert len(silence) == 3
        assert decoder in fake.left and "Stream mapping:" in fake.left
        assert not any(" silence_" in line and line.startswith("[") for line in fake.left)

    @pytest.mark.parametrize("name", SPELLINGS)
    def test_the_findings_come_back_whatever_the_name_of_the_filter(
        self, monkeypatch: pytest.MonkeyPatch, name: str
    ) -> None:
        # the report of the three detectors, as ffmpeg 8.1 writes it and as ffmpeg 6.1 does
        log = spelled(BLACK_LOG + SILENCE_LOG + SCENES_LOG, name)
        FakeFfmpeg(monkeypatch, log)
        black, silence = run_detection(FILM, [BLACK, SILENCE], duration_s=24.0, ffmpeg="f")
        (scenes,) = run_detection(FILM, [SCENES], duration_s=24.0, ffmpeg="f")
        assert black == parse_log(BLACK, BLACK_LOG) != []
        assert silence == parse_log(SILENCE, SILENCE_LOG) != []
        assert scenes == parse_log(SCENES, SCENES_LOG) != []

    def test_a_log_without_a_finding_gives_nothing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeFfmpeg(monkeypatch, "Input #0, matroska, from 'film.mkv':\n")
        assert run_detection(FILM, [BLACK, SILENCE], duration_s=24.0, ffmpeg="f") == [[], []]

    def test_a_pass_that_writes_no_file_runs_in_no_folder_of_its_own(
        self, monkeypatch: pytest.MonkeyPatch, folders: list[tuple[Path, dict[str, Any]]]
    ) -> None:
        fake = FakeFfmpeg(monkeypatch, BLACK_LOG + SILENCE_LOG + SCENES_LOG)
        for detections in ([BLACK], [SILENCE], [SCENES], [BLACK, SILENCE]):
            run_detection(FILM, detections, duration_s=24.0, ffmpeg="f")
        # (the picture stream of a pass that reads no sound asks for nothing either)
        run_detection(FILM, [BLACK], duration_s=24.0, picture_stream=0, ffmpeg="f")
        assert [call.get("cwd") for call in fake.calls] == [None] * 5 and not folders

    def test_the_progress_the_stop_and_the_duration_reach_ffmpeg(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeFfmpeg(monkeypatch)

        def cancel() -> bool:
            return False

        def on_fraction(fraction: float) -> None:
            del fraction

        run_detection(
            FILM, [BLACK], duration_s=24.5, ffmpeg="f", on_fraction=on_fraction, cancel=cancel
        )
        (call,) = fake.calls
        assert call["duration_s"] == 24.5
        assert call["on_fraction"] is on_fraction and call["cancel"] is cancel

    def test_the_file_is_named_by_an_absolute_path(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # ffmpeg may run in a temporary folder: "film.mkv" would be looked for there
        fake = FakeFfmpeg(monkeypatch)
        run_detection(Path("dossier/film.mkv"), [BLACK], duration_s=1.0, ffmpeg="f")
        run_detection(Path("/films/film.mkv").absolute(), [BLACK], duration_s=1.0, ffmpeg="f")
        sources = [call["command"][call["command"].index("-i") + 1] for call in fake.calls]
        assert sources == [
            str(Path("dossier/film.mkv").absolute()),
            str(Path("/films/film.mkv").absolute()),
        ]
        assert all(os.path.isabs(source) for source in sources)

    def test_a_relative_executable_is_made_absolute_for_the_same_reason(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeFfmpeg(monkeypatch)
        for executable in ("bin/ffmpeg", "./ffmpeg", "ffmpeg"):
            run_detection(FILM, [BLACK], duration_s=1.0, ffmpeg=executable)
        run_detection(FILM, [BLACK], duration_s=1.0, ffmpeg=str(Path("/opt/ffmpeg").absolute()))
        used = [call["command"][0] for call in fake.calls]
        assert used == [
            os.path.abspath("bin/ffmpeg"),
            os.path.abspath("./ffmpeg"),
            "ffmpeg",  # no folder: found on the PATH, as before
            os.path.abspath("/opt/ffmpeg"),
        ]

    def test_the_ffmpeg_of_the_path_is_the_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(ffmpeg.shutil, "which", lambda *a, **k: "ffmpeg-7")
        fake = FakeFfmpeg(monkeypatch)
        run_detection(FILM, [BLACK], duration_s=1.0)
        assert fake.calls[0]["command"][0] == "ffmpeg-7"

    def test_a_missing_ffmpeg_is_said_before_anything_is_made(
        self, monkeypatch: pytest.MonkeyPatch, folders: list[tuple[Path, dict[str, Any]]]
    ) -> None:
        monkeypatch.setattr(ffmpeg.shutil, "which", lambda *a, **k: None)
        fake = FakeFfmpeg(monkeypatch)
        with pytest.raises(BackendUnavailableError, match="ffmpeg") as error:
            run_detection(FILM, [SILENCE], duration_s=1.0, picture_stream=0)
        assert TOOL_HINT in str(error.value)
        assert not folders and not fake.calls

    def test_a_request_that_cannot_be_built_makes_nothing(
        self, monkeypatch: pytest.MonkeyPatch, folders: list[tuple[Path, dict[str, Any]]]
    ) -> None:
        fake = FakeFfmpeg(monkeypatch)
        with pytest.raises(ValueError, match="looks for something"):
            run_detection(FILM, [], duration_s=1.0, ffmpeg="f", picture_stream=0)
        with pytest.raises(ValueError, match="one detection only"):
            run_detection(FILM, [BLACK, SCENES], duration_s=1.0, ffmpeg="f", picture_stream=0)
        with pytest.raises(ValueError, match="once per pass"):
            run_detection(
                FILM,
                [SILENCE, Detection(Detector.SILENCE, 2, -30, 1)],
                duration_s=1.0,
                ffmpeg="f",
                picture_stream=0,
            )
        assert not folders and not fake.calls

    def test_a_filter_that_the_build_lacks_is_said_in_plain_words(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        error = FfmpegError(NO_SUCH_FILTER)
        FakeFfmpeg(monkeypatch, raises=error)
        with pytest.raises(BackendUnavailableError) as raised:
            run_detection(FILM, [SCENES], duration_s=1.0, ffmpeg="f")
        assert str(raised.value) == (
            "Ce « ffmpeg » ne sait pas faire cette détection : le filtre « scdet » lui manque."
        )
        assert raised.value.__cause__ is error

    @pytest.mark.usefixtures("language")
    def test_the_messages_are_in_the_language_of_the_interface(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        i18n.install("en")
        FakeFfmpeg(monkeypatch, raises=FfmpegError(NO_SUCH_FILTER))
        with pytest.raises(BackendUnavailableError) as raised:
            run_detection(FILM, [SCENES], duration_s=1.0, ffmpeg="f")
        assert str(raised.value) == (
            "This “ffmpeg” cannot do that detection: it lacks the filter “scdet”."
        )

    def test_any_other_failure_of_ffmpeg_is_left_as_it_is(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        error = FfmpegError("ffmpeg s'est arrêté en erreur (code 234) : Stream map '0:5'")
        FakeFfmpeg(monkeypatch, raises=error)
        with pytest.raises(FfmpegError) as raised:
            run_detection(FILM, [BLACK], duration_s=1.0, ffmpeg="f")
        assert raised.value is error and not isinstance(raised.value, BackendUnavailableError)


def clocks(*, in_the_pass: float, alone: float = 0.0) -> dict[str, str]:
    """The two files that tell where the first picture is: on the clock of the pass, and on the
    clock of the picture read alone (seconds, at 90 kHz)."""
    return {
        "start.txt": framecrc(round(in_the_pass * 90000)),
        "alone.txt": framecrc(round(alone * 90000)),
    }


class TestTheFolderOfAPassOnTheClockOfThePicture:
    def test_ffmpeg_runs_in_a_folder_of_its_own_that_is_gone_afterwards(
        self,
        monkeypatch: pytest.MonkeyPatch,
        folders: list[tuple[Path, dict[str, Any]]],
    ) -> None:
        fake = FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=0.5))
        run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=0, ffmpeg="f")
        ((folder, asked),) = folders
        assert [call["cwd"] for call in fake.calls] == [folder, folder]
        assert fake.folder_existed == [True, True]
        assert folder.name.startswith("bdstyler-detect-") and not folder.exists()
        # a file that a killed ffmpeg still holds (Windows) must not turn a stop into an error
        assert asked["ignore_cleanup_errors"] is True

    @pytest.mark.parametrize(
        "raised", [FfmpegError("ffmpeg est tombé"), OperationCancelled(), KeyboardInterrupt()]
    )
    def test_the_folder_is_removed_when_the_run_does_not_end(
        self,
        monkeypatch: pytest.MonkeyPatch,
        folders: list[tuple[Path, dict[str, Any]]],
        raised: BaseException,
    ) -> None:
        FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=0.5), raises=raised)
        with pytest.raises(type(raised)) as error:
            run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=0, ffmpeg="f")
        assert error.value is raised
        ((folder, _),) = folders
        assert not folder.exists()

    def test_a_temporary_folder_that_cannot_be_made_is_an_error_of_the_tool(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(*args: Any, **kwargs: Any) -> Any:
            raise PermissionError(13, "Permission denied", "/tmp")

        monkeypatch.setattr(tempfile, "TemporaryDirectory", refuse)
        fake = FakeFfmpeg(monkeypatch)
        with pytest.raises(BackendError, match=r"dossier temporaire.*Permission denied") as error:
            run_detection(FILM, [SILENCE], duration_s=1.0, picture_stream=0, ffmpeg="f")
        assert isinstance(error.value.__cause__, PermissionError) and not fake.calls

    def test_a_pass_that_needs_no_folder_does_not_mind_that_none_can_be_made(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(*args: Any, **kwargs: Any) -> Any:
            raise PermissionError(13, "Permission denied", "/tmp")

        monkeypatch.setattr(tempfile, "TemporaryDirectory", refuse)
        FakeFfmpeg(monkeypatch, BLACK_LOG)
        assert run_detection(FILM, [BLACK], duration_s=1.0, ffmpeg="f") == [
            parse_log(BLACK, BLACK_LOG)
        ]

    def test_a_start_that_cannot_be_read_is_an_error_of_the_tool(
        self,
        monkeypatch: pytest.MonkeyPatch,
        folders: list[tuple[Path, dict[str, Any]]],
    ) -> None:
        # a folder where the file should be: reading it is refused (PermissionError on Windows)
        def run(command: list[str], **options: Any) -> None:
            (options["cwd"] / "start.txt").mkdir(exist_ok=True)

        monkeypatch.setattr(detection, "run_ffmpeg", run)
        with pytest.raises(BackendError, match="dossier temporaire") as error:
            run_detection(FILM, [SILENCE], duration_s=1.0, picture_stream=0, ffmpeg="f")
        assert isinstance(error.value.__cause__, OSError)
        ((folder, _),) = folders
        assert not folder.exists()


class TestRunOnTheClockOfThePicture:
    """The marks of a pass that listens are put on the clock of the picture: what ffmpeg counts
    from the first time stamp of the streams that the pass reads (see ``run_detection``)."""

    def test_a_pass_that_listens_asks_for_the_first_picture_then_reads_the_picture_alone(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=0.5))
        run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=2, ffmpeg="f")
        absolute = FILM.absolute()
        assert [call["command"] for call in fake.calls] == [
            detection_command("f", absolute, [SILENCE], picture_stream=2),
            start_command("f", absolute, 2),
        ]
        assert fake.calls[0]["cwd"] == fake.calls[1]["cwd"]  # the one folder, which is then removed

    def test_only_the_pass_has_the_log_to_read(self, monkeypatch: pytest.MonkeyPatch) -> None:
        fake = FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=0.5))
        run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=2, ffmpeg="f")
        first, second = fake.calls
        assert first["stderr_sink"] is not None and second.get("stderr_sink") is None

    def test_the_time_the_picture_starts_at_is_taken_off_the_marks(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the picture starts 0.5 s after the clock of the pass: a silence that ends at 6.00535 on
        # that clock ends 0.5 s earlier in the picture
        FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=0.5))
        (silence,) = run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=0, ffmpeg="f")
        assert silence == [
            Interval(pytest.approx(4.50533), pytest.approx(5.50535)),  # type: ignore[arg-type]
            Interval(pytest.approx(13.5053), pytest.approx(15.0054)),  # type: ignore[arg-type]
            Interval(pytest.approx(21.5053), None),  # type: ignore[arg-type]
        ]

    def test_a_picture_that_starts_where_the_pass_does_moves_nothing(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=0.0))
        (silence,) = run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=0, ffmpeg="f")
        assert silence == parse_log(SILENCE, SILENCE_LOG)

    def test_it_is_the_difference_of_the_two_clocks_that_counts(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the picture is at 10.5 s on the clock of the pass and at 10 s alone: 0.5 s apart,
        # whatever the time stamps of the file (a capture that starts at 10 s)
        FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=10.5, alone=10.0))
        (silence,) = run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=0, ffmpeg="f")
        assert silence[0].end_s == pytest.approx(5.50535)

    def test_a_pass_that_starts_after_the_picture_moves_the_marks_later(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the picture is 0.5 s before the clock of the pass (the sound starts after it)
        FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=-0.5))
        (silence,) = run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=0, ffmpeg="f")
        assert [(i.start_s, i.end_s) for i in silence[:2]] == [
            (pytest.approx(5.50533), pytest.approx(6.50535)),
            (pytest.approx(14.5053), pytest.approx(16.0054)),
        ]
        assert silence[2].end_s is None

    def test_what_ends_before_the_first_picture_is_gone_and_what_starts_before_is_cut(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        log = (
            silence_said(0, 0.2)  # all before the picture
            + silence_said(1.25, 2)  # across the start of the picture
            + silence_said(3.25, 4)
            + silence_said(5.5)  # lasts to the end
        )  # (more than a second apart: nearer ones would be one)
        FakeFfmpeg(monkeypatch, log, clocks(in_the_pass=1.5))
        (silence,) = run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=0, ffmpeg="f")
        assert silence == [Interval(0.0, 0.5), Interval(1.75, 2.5), Interval(4.0, None)]

    def test_an_interval_that_ends_exactly_where_the_picture_starts_is_kept_at_zero(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeFfmpeg(monkeypatch, silence_said(0, 1.5), clocks(in_the_pass=1.5))
        (silence,) = run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=0, ffmpeg="f")
        assert silence == [Interval(0.0, 0.0)]

    def test_the_black_pictures_of_the_same_pass_are_moved_with_the_silences(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the two share the clock of the pass: moving one only would put them apart
        FakeFfmpeg(monkeypatch, BLACK_LOG + SILENCE_LOG, clocks(in_the_pass=0.5))
        black, silence = run_detection(
            FILM, [BLACK, SILENCE], duration_s=24.0, picture_stream=0, ffmpeg="f"
        )
        assert [(i.start_s, i.end_s) for i in black] == [
            (pytest.approx(4.505), pytest.approx(5.545)),
            (pytest.approx(11.505), pytest.approx(13.025)),
        ]
        assert silence[0].end_s == pytest.approx(5.50535)

    @pytest.mark.parametrize("detections", [[BLACK], [SCENES]], ids=["black", "scenes"])
    def test_a_pass_that_reads_the_picture_alone_is_on_its_clock_already(
        self, monkeypatch: pytest.MonkeyPatch, detections: list[Detection]
    ) -> None:
        log = BLACK_LOG + SCENES_LOG
        fake = FakeFfmpeg(monkeypatch, log, clocks(in_the_pass=0.5))
        (found,) = run_detection(FILM, detections, duration_s=24.0, picture_stream=0, ffmpeg="f")
        assert len(fake.calls) == 1 and "framecrc" not in fake.calls[0]["command"]
        assert found == parse_log(detections[0], log)

    def test_without_the_picture_stream_the_pass_is_what_it_was(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=0.5))
        (silence,) = run_detection(FILM, [SILENCE], duration_s=24.0, ffmpeg="f")
        assert len(fake.calls) == 1 and "framecrc" not in fake.calls[0]["command"]
        assert silence == parse_log(SILENCE, SILENCE_LOG)

    @pytest.mark.parametrize(
        "written",
        [
            {},
            {"start.txt": framecrc(45000)},
            {"alone.txt": framecrc(0)},
            {"start.txt": "", "alone.txt": ""},
            {"start.txt": framecrc("NOPTS", dts="NOPTS"), "alone.txt": framecrc(0)},
            {"start.txt": framecrc(45000), "alone.txt": "#tb 0: 1/90000\n"},
            {"start.txt": b"\xff\xfe\x00", "alone.txt": framecrc(0)},
        ],
        ids=[
            "none",
            "no clock alone",
            "no clock of the pass",
            "empty",
            "no time",
            "no packet",
            "bytes",
        ],
    )
    def test_a_start_that_cannot_be_read_leaves_the_marks_as_the_pass_gave_them(
        self, monkeypatch: pytest.MonkeyPatch, written: dict[str, str | bytes]
    ) -> None:
        FakeFfmpeg(monkeypatch, SILENCE_LOG, written)
        (silence,) = run_detection(FILM, [SILENCE], duration_s=24.0, picture_stream=0, ffmpeg="f")
        assert silence == parse_log(SILENCE, SILENCE_LOG)

    def test_the_stop_and_the_duration_reach_the_run_of_the_picture_too(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=0.5))

        def cancel() -> bool:
            return False

        run_detection(FILM, [SILENCE], duration_s=24.5, picture_stream=0, ffmpeg="f", cancel=cancel)
        first, second = fake.calls
        assert second["duration_s"] == 24.5 and second["cancel"] is cancel
        # its progress is not the user's: the pass has said it all, the picture alone is a blink
        assert second.get("on_fraction") is None and first["on_fraction"] is None

    def test_the_progress_belongs_to_the_pass_alone(self, monkeypatch: pytest.MonkeyPatch) -> None:
        fake = FakeFfmpeg(monkeypatch, SILENCE_LOG, clocks(in_the_pass=0.5))

        def on_fraction(fraction: float) -> None:
            del fraction

        run_detection(
            FILM, [SILENCE], duration_s=24.5, picture_stream=0, ffmpeg="f", on_fraction=on_fraction
        )
        first, second = fake.calls
        assert first["on_fraction"] is on_fraction and second.get("on_fraction") is None

    def test_a_failed_pass_does_not_go_on_to_the_picture(
        self, monkeypatch: pytest.MonkeyPatch, folders: list[tuple[Path, dict[str, Any]]]
    ) -> None:
        error = FfmpegError("ffmpeg s'est arrêté en erreur (code 234) : Stream map '0:5'")
        fake = FakeFfmpeg(monkeypatch, raises=error)
        with pytest.raises(FfmpegError) as raised:
            run_detection(FILM, [SILENCE], duration_s=1.0, picture_stream=0, ffmpeg="f")
        assert raised.value is error and len(fake.calls) == 1
        ((folder, _),) = folders
        assert not folder.exists()

    @pytest.mark.parametrize("raised", [FfmpegError("ffmpeg est tombé"), OperationCancelled()])
    def test_the_run_of_the_picture_that_fails_or_is_stopped_goes_up_and_leaves_no_folder(
        self,
        monkeypatch: pytest.MonkeyPatch,
        folders: list[tuple[Path, dict[str, Any]]],
        raised: BaseException,
    ) -> None:
        fake = FakeFfmpeg(monkeypatch, "", clocks(in_the_pass=0.5), raises=raised, raises_on_call=2)
        with pytest.raises(type(raised)) as error:
            run_detection(FILM, [SILENCE], duration_s=1.0, picture_stream=0, ffmpeg="f")
        assert error.value is raised and len(fake.calls) == 2
        ((folder, _),) = folders
        assert not folder.exists()

    def test_a_stop_during_the_pass_is_not_followed_by_another_run(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeFfmpeg(monkeypatch, raises=OperationCancelled())
        with pytest.raises(OperationCancelled):
            run_detection(FILM, [SILENCE], duration_s=1.0, picture_stream=0, ffmpeg="f")
        assert len(fake.calls) == 1

    def test_the_stream_of_the_picture_is_the_one_that_is_copied_whatever_the_streams_read(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake = FakeFfmpeg(monkeypatch, "", clocks(in_the_pass=0.0))
        listened = Detection(Detector.SILENCE, 7, -35, 1.5)
        run_detection(FILM, [listened], duration_s=1.0, picture_stream=4, ffmpeg="f")
        first, second = (call["command"] for call in fake.calls)
        assert first[first.index("-filter_complex") + 1].startswith("[0:7]silencedetect=")
        assert first.count("0:4") == 1 and second.count("0:4") == 1
        assert "0:7" not in first and "0:7" not in second


# --------------------------------------------------------------------------- #
# With the real ffmpeg
# --------------------------------------------------------------------------- #
#: The clips of a recording or a rip: container, shift of the time stamps, and the seconds by
#: which the sound and the picture start after the other (a capture whose streams do not start
#: together: ffmpeg counts the time of a transport stream from the earliest stream it reads).
CONTAINERS = [
    pytest.param("mkv", None, 0, 0, id="mkv"),
    pytest.param("mp4", None, 0, 0, id="mp4"),
    pytest.param("ts", None, 0, 0, id="ts"),
    pytest.param("m2ts", None, 0, 0, id="m2ts"),
    pytest.param("ts", 10.0, 0, 0, id="ts-from-10s"),
    pytest.param("ts", None, 0.5, 0, id="ts-sound-late"),
    pytest.param("ts", None, 0, 0.5, id="ts-picture-late"),
    pytest.param("m2ts", None, 0, 0.5, id="m2ts-picture-late"),
    pytest.param("ts", 10.0, 0.5, 0, id="ts-from-10s-sound-late"),
    pytest.param("mkv", None, 0.5, 0, id="mkv-sound-late"),
    pytest.param("mkv", None, 0, 0.5, id="mkv-picture-late"),
    pytest.param("mp4", None, 0, 0.5, id="mp4-picture-late"),
]
#: The transport streams whose sound and picture start apart.
APART = [
    pytest.param("ts", None, 0.5, 0, id="ts-sound-late"),
    pytest.param("ts", None, 0, 0.5, id="ts-picture-late"),
    pytest.param("m2ts", None, 0, 0.5, id="m2ts-picture-late"),
    pytest.param("ts", 10.0, 0.5, 0, id="ts-from-10s-sound-late"),
]


class Found(NamedTuple):
    black: list[Interval]
    silence: list[Interval]
    scenes: list[Interval]


@pytest.fixture(scope="module")
def found(breaks_clip: Callable[..., BreaksClip]) -> Callable[..., Found]:
    """``found(container, offset, audio_delay=0, video_delay=0)``: what the detectors of the
    default sensitivity find in a clip, in two passes (black with silence, then the scenes: a
    stream feeds one detection), as the application runs them (the picture stream is 0). Each
    clip once per module."""
    results: dict[tuple[str, float | None, float, float], Found] = {}

    def look(
        container: str,
        offset: float | None,
        audio_delay: float = 0.0,
        video_delay: float = 0.0,
    ) -> Found:
        key = (container, offset, audio_delay, video_delay)
        if key not in results:
            path = breaks_clip(
                container, offset, audio_delay=audio_delay, video_delay=video_delay
            ).path
            black, silence = run_detection(
                path, [BLACK, SILENCE], duration_s=22.0, picture_stream=0
            )
            (scenes,) = run_detection(path, [SCENES], duration_s=22.0, picture_stream=0)
            results[key] = Found(black, silence, scenes)
        return results[key]

    return look


def ends(intervals: list[Interval]) -> list[float | None]:
    return [interval.end_s for interval in intervals]


@pytest.mark.usefixtures("real_ffmpeg")
@pytest.mark.parametrize(("container", "offset", "sound_delay", "picture_delay"), CONTAINERS)
class TestRealPass:
    """The times are on the clock of the picture: the same instant whichever stream starts first."""

    def test_blacks_end_where_the_picture_comes_back(
        self,
        breaks_clip: Callable[..., BreaksClip],
        found: Callable[..., Found],
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
    ) -> None:
        clip = breaks_clip(container, offset, audio_delay=sound_delay, video_delay=picture_delay)
        black = found(container, offset, sound_delay, picture_delay).black
        # the 0.3 s black is below the minimum duration; the last one lasts to the end of the clip,
        # where ffmpeg ends it
        assert len(black) == 3
        assert [interval.end_s for interval in black[:2]] == pytest.approx(
            list(clip.black_ends), abs=0.1
        )
        tail = black[2]
        assert tail.start_s == pytest.approx(clip.black_tail, abs=0.1)
        assert tail.end_s == pytest.approx(tail.start_s + clip.duration_s - 20.5, abs=0.1)

    def test_silences_end_where_the_sound_comes_back(
        self,
        breaks_clip: Callable[..., BreaksClip],
        found: Callable[..., Found],
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
    ) -> None:
        clip = breaks_clip(container, offset, audio_delay=sound_delay, video_delay=picture_delay)
        silence = found(container, offset, sound_delay, picture_delay).silence
        assert len(silence) == 3
        assert [interval.end_s for interval in silence[:2]] == pytest.approx(
            list(clip.silence_ends), abs=0.1
        )
        tail = silence[2]
        assert tail.start_s == pytest.approx(clip.silence_tail, abs=0.1)
        assert tail.end_s == pytest.approx(tail.start_s + clip.duration_s - 20.0, abs=0.1)

    def test_the_cuts_of_the_picture_are_found(
        self,
        breaks_clip: Callable[..., BreaksClip],
        found: Callable[..., Found],
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
    ) -> None:
        clip = breaks_clip(container, offset, audio_delay=sound_delay, video_delay=picture_delay)
        cuts = [
            interval.start_s
            for interval in found(container, offset, sound_delay, picture_delay).scenes
        ]
        for expected in clip.scene_cuts:
            assert any(abs(cut - expected) <= 0.1 for cut in cuts), (expected, cuts)
        assert all(0 <= cut <= clip.duration_s + picture_delay for cut in cuts)

    def test_the_passes_that_listen_and_the_one_that_looks_agree(
        self,
        breaks_clip: Callable[..., BreaksClip],
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
    ) -> None:
        # the same black picture, the same silence: at the same instant (a few milliseconds
        # apart: the filters print six digits) in the pass of one detector and in the pass of two
        path = breaks_clip(
            container, offset, audio_delay=sound_delay, video_delay=picture_delay
        ).path
        kwargs: dict[str, Any] = {"duration_s": 22.0, "picture_stream": 0}
        (silence_alone,) = run_detection(path, [SILENCE], **kwargs)
        (black_alone,) = run_detection(path, [BLACK], **kwargs)
        black, silence = run_detection(path, [BLACK, SILENCE], **kwargs)
        assert [i.start_s for i in silence_alone] == pytest.approx(
            [i.start_s for i in silence], abs=0.005
        )
        assert ends(silence_alone[:2]) == pytest.approx(ends(silence[:2]), abs=0.005)
        assert [i.start_s for i in black_alone] == pytest.approx(
            [i.start_s for i in black], abs=0.005
        )
        assert ends(black_alone[:2]) == pytest.approx(ends(black[:2]), abs=0.005)


@pytest.mark.usefixtures("real_ffmpeg")
class TestRealClockOfThePicture:
    @pytest.mark.parametrize(("container", "offset", "sound_delay", "picture_delay"), APART)
    def test_without_the_picture_stream_a_pass_counts_from_its_own_first_time_stamp(
        self,
        breaks_clip: Callable[..., BreaksClip],
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
    ) -> None:
        # what the picture stream is for: a pass that reads the sound alone starts its clock at
        # the sound, the picture is 0.5 s away from it
        path = breaks_clip(
            container, offset, audio_delay=sound_delay, video_delay=picture_delay
        ).path
        (alone,) = run_detection(path, [SILENCE], duration_s=22.0)
        (aligned,) = run_detection(path, [SILENCE], duration_s=22.0, picture_stream=0)
        gaps = [one - other for one, other in zip(ends(aligned[:2]), ends(alone[:2]), strict=True)]  # type: ignore[operator]
        assert gaps == pytest.approx([sound_delay - picture_delay] * 2, abs=0.05)

    @pytest.mark.parametrize(("container", "offset", "sound_delay", "picture_delay"), APART)
    def test_a_pass_that_looks_is_not_moved_by_the_picture_stream(
        self,
        breaks_clip: Callable[..., BreaksClip],
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
    ) -> None:
        path = breaks_clip(
            container, offset, audio_delay=sound_delay, video_delay=picture_delay
        ).path
        for asked in (BLACK, SCENES):
            assert run_detection(path, [asked], duration_s=22.0) == run_detection(
                path, [asked], duration_s=22.0, picture_stream=0
            )

    def test_what_precedes_the_first_picture_is_cut_off(
        self, breaks_clip: Callable[..., BreaksClip]
    ) -> None:
        # the sound starts 0.5 s before the picture: a silence from the very start of the sound
        # is a silence of the picture from 0 (no negative time)
        clip = breaks_clip("ts", None, video_delay=0.5)
        (silence,) = run_detection(
            clip.path,
            [Detection(Detector.SILENCE, 1, -35, 0.1)],
            duration_s=22.0,
            picture_stream=0,
        )
        assert all(interval.start_s >= 0 for interval in silence)
        assert all(interval.end_s is None or interval.end_s >= 0 for interval in silence)


@pytest.mark.usefixtures("real_ffmpeg")
class TestRealPassWithTheNamesOfFfmpeg8_1:
    """ffmpeg 8.1 and later write ``[Parsed_blackdetect_1 @ 0x…] black_start:…`` where ffmpeg up to
    8.0 writes ``[blackdetect @ 0x…] black_start:…``. The findings were found by the name of the
    filter alone, and an ffmpeg of 8.1 gave a pass that found nothing and no error. The ffmpeg
    of the tests is older: ``ffmpeg_8_1_log`` renames the lines of the detectors on their way to
    the parser, whatever else the real ffmpeg does."""

    def test_the_lines_reach_the_parser_under_the_new_names(
        self, breaks_clip: Callable[..., BreaksClip], ffmpeg_8_1_log: list[str]
    ) -> None:
        # the premise of the tests below: nothing is left under the name of the filter
        run_detection(breaks_clip("mkv").path, [BLACK, SILENCE], duration_s=22.0)
        findings = [
            line for line in ffmpeg_8_1_log if line.startswith(("[Parsed_black", "[Parsed_sil"))
        ]
        assert len(findings) >= 3
        assert not any(DETECTOR_LINE.match(line) for line in ffmpeg_8_1_log)

    @pytest.mark.parametrize(
        ("container", "offset", "sound_delay", "picture_delay"),
        [
            pytest.param("mkv", None, 0, 0, id="mkv"),
            pytest.param("ts", None, 0.5, 0, id="ts-sound-late"),
        ],
    )
    def test_each_detector_finds_what_is_in_the_clip(
        self,
        breaks_clip: Callable[..., BreaksClip],
        ffmpeg_8_1_log: list[str],
        container: str,
        offset: float | None,
        sound_delay: float,
        picture_delay: float,
    ) -> None:
        # (the second, aligned case also runs the second ffmpeg of a pass that listens)
        clip = breaks_clip(container, offset, audio_delay=sound_delay, video_delay=picture_delay)
        kwargs: dict[str, Any] = {"duration_s": 22.0, "picture_stream": 0}
        black, silence = run_detection(clip.path, [BLACK, SILENCE], **kwargs)
        (scenes,) = run_detection(clip.path, [SCENES], **kwargs)
        assert len(black) == 3
        assert [interval.end_s for interval in black[:2]] == pytest.approx(
            list(clip.black_ends), abs=0.1
        )
        assert len(silence) == 3
        assert [interval.end_s for interval in silence[:2]] == pytest.approx(
            list(clip.silence_ends), abs=0.1
        )
        cuts = [interval.start_s for interval in scenes]
        for expected in clip.scene_cuts:
            assert any(abs(cut - expected) <= 0.1 for cut in cuts), (expected, cuts)
        assert ffmpeg_8_1_log

    @pytest.mark.parametrize("change", ["size", "layout"])
    def test_what_ffmpeg_found_before_it_rebuilt_its_filters_is_found_too(
        self,
        rebuilt_clip: Callable[[str], RebuiltClip],
        ffmpeg_8_1_log: list[str],
        change: str,
    ) -> None:
        # the filters of the new graph are named like those of the old one: the times join them
        clip = rebuilt_clip(change)
        kwargs: dict[str, Any] = {"duration_s": clip.duration_s, "picture_stream": 0}
        black, silence = run_detection(clip.path, [BLACK, SILENCE], **kwargs)
        assert [i.end_s for i in black] == pytest.approx(list(clip.black_ends), abs=0.1)
        assert [i.end_s for i in silence] == pytest.approx(list(clip.silence_ends), abs=0.1)
        assert ffmpeg_8_1_log


@pytest.mark.usefixtures("real_ffmpeg")
def test_a_transport_stream_that_starts_at_ten_seconds_gives_elapsed_time(
    found: Callable[..., Found],
) -> None:
    # the marks are those of a file that starts at 0, not of its timestamps
    plain, shifted = found("ts", None), found("ts", 10.0)
    for before, after in zip(plain, shifted, strict=True):
        assert len(before) == len(after)
        for one, other in zip(before, after, strict=True):
            assert one.start_s == pytest.approx(other.start_s, abs=0.001)
            assert (one.end_s is None) == (other.end_s is None)
            if one.end_s is not None and other.end_s is not None:
                assert one.end_s == pytest.approx(other.end_s, abs=0.001)


@pytest.fixture(scope="module")
def found_in_rebuilt(rebuilt_clip: Callable[[str], RebuiltClip]) -> Callable[[str], Found]:
    """``found_in_rebuilt("size" or "layout")``: what the detectors of the default sensitivity find
    in the clip that changes there, in two passes (black with silence, then the scenes), as the
    application runs them. Each clip once per module."""
    results: dict[str, Found] = {}

    def look(change: str) -> Found:
        if change not in results:
            clip = rebuilt_clip(change)
            kwargs: dict[str, Any] = {"duration_s": clip.duration_s, "picture_stream": 0}
            black, silence = run_detection(clip.path, [BLACK, SILENCE], **kwargs)
            (scenes,) = run_detection(clip.path, [SCENES], **kwargs)
            results[change] = Found(black, silence, scenes)
        return results[change]

    return look


@pytest.mark.usefixtures("real_ffmpeg")
@pytest.mark.parametrize("change", ["size", "layout"])
class TestRealRebuild:
    """ffmpeg builds new filters where the picture changes size or the sound changes layout (a
    programme and its adverts). A report written by a filter would be emptied there, and what was
    found before lost, with no error: the log has it all, and what goes across is one."""

    def test_the_black_pictures_before_the_change_are_found(
        self,
        rebuilt_clip: Callable[[str], RebuiltClip],
        found_in_rebuilt: Callable[[str], Found],
        change: str,
    ) -> None:
        clip = rebuilt_clip(change)
        black = found_in_rebuilt(change).black
        # 2-3 s (before the change), 8-12 s (across it: one) and 14-15 s (after it)
        assert [interval.end_s for interval in black] == pytest.approx(
            list(clip.black_ends), abs=0.1
        )
        assert [interval.start_s for interval in black] == pytest.approx([2.0, 8.0, 14.0], abs=0.1)

    def test_the_silences_before_the_change_are_found(
        self,
        rebuilt_clip: Callable[[str], RebuiltClip],
        found_in_rebuilt: Callable[[str], Found],
        change: str,
    ) -> None:
        clip = rebuilt_clip(change)
        silence = found_in_rebuilt(change).silence
        assert [interval.end_s for interval in silence] == pytest.approx(
            list(clip.silence_ends), abs=0.1
        )
        assert [interval.start_s for interval in silence] == pytest.approx(
            [2.0, 8.0, 16.0], abs=0.1
        )

    def test_the_cuts_of_the_picture_are_found_on_both_sides_of_the_change(
        self,
        rebuilt_clip: Callable[[str], RebuiltClip],
        found_in_rebuilt: Callable[[str], Found],
        change: str,
    ) -> None:
        clip = rebuilt_clip(change)
        cuts = [interval.start_s for interval in found_in_rebuilt(change).scenes]
        for expected in clip.scene_cuts:
            assert any(abs(cut - expected) <= 0.1 for cut in cuts), (expected, cuts)

    def test_a_pass_for_one_detector_loses_nothing_either(
        self, rebuilt_clip: Callable[[str], RebuiltClip], change: str
    ) -> None:
        # the sound that changes layout is read alone, the picture that changes size alone: each
        # was lost on its own, whatever else the pass read
        clip = rebuilt_clip(change)
        kwargs: dict[str, Any] = {"duration_s": clip.duration_s}
        if change == "size":
            (black,) = run_detection(clip.path, [BLACK], **kwargs)
            assert [i.end_s for i in black] == pytest.approx(list(clip.black_ends), abs=0.1)
        else:
            (silence,) = run_detection(clip.path, [SILENCE], picture_stream=0, **kwargs)
            assert [i.end_s for i in silence] == pytest.approx(list(clip.silence_ends), abs=0.1)

    def test_ffmpeg_did_configure_its_filters_twice(
        self, rebuilt_clip: Callable[[str], RebuiltClip], change: str
    ) -> None:
        # the premise of the tests above, said by ffmpeg itself (the ``verbose`` level names each
        # graph it configures): a clip that did not make it rebuild would prove nothing
        clip = rebuilt_clip(change)
        command = detection_command("ffmpeg", clip.path, [BLACK, SILENCE])
        command[command.index("-v") + 1] = "repeat+verbose"
        done = subprocess.run(
            command, capture_output=True, text=True, check=True, encoding="utf-8", timeout=60
        )
        # one line per graph gives the picture it was configured for; ffmpeg 9 adds a second one
        # under the same name ("video frame properties congruent with link…"), not counted
        configured = [
            line
            for line in done.stderr.splitlines()
            if line.startswith("[graph 0 input from") and " pixfmt:" in line
        ]
        assert len(configured) == 2, configured


def assert_no_process_left(spawned: list[subprocess.Popen[str]], *, at_least: int = 1) -> None:
    """Every process that was started has ended (``poll`` gives its exit code): a stop or a
    failure leaves no ffmpeg behind."""
    assert len(spawned) >= at_least
    assert all(process.poll() is not None for process in spawned), [p.args for p in spawned]


@pytest.mark.usefixtures("real_ffmpeg")
class TestRealRun:
    def test_the_progress_goes_up_to_one(self, breaks_clip: Callable[..., BreaksClip]) -> None:
        fractions: list[float] = []
        run_detection(
            breaks_clip("mkv").path,
            [BLACK, SILENCE],
            duration_s=22.0,
            on_fraction=fractions.append,
        )
        assert fractions and fractions == sorted(fractions) and fractions[-1] == 1.0

    def test_the_progress_of_a_pass_that_is_put_on_the_clock_of_the_picture_goes_up_to_one(
        self, breaks_clip: Callable[..., BreaksClip]
    ) -> None:
        fractions: list[float] = []
        run_detection(
            breaks_clip("ts", None, video_delay=0.5).path,
            [BLACK, SILENCE],
            duration_s=22.0,
            picture_stream=0,
            on_fraction=fractions.append,
        )
        assert fractions and fractions == sorted(fractions) and fractions[-1] == 1.0

    def test_a_stream_that_is_not_there_is_an_error_that_says_so(
        self,
        breaks_clip: Callable[..., BreaksClip],
        folders: list[tuple[Path, dict[str, Any]]],
        spawned: list[subprocess.Popen[str]],
    ) -> None:
        with pytest.raises(FfmpegError, match=r"0:5") as error:
            run_detection(
                breaks_clip("mkv").path, [Detection(Detector.BLACK, 5, 0.1, 0.5)], duration_s=22.0
            )
        assert not isinstance(error.value, BackendUnavailableError)
        assert not folders  # a pass that writes no file makes no folder
        assert_no_process_left(spawned)

    def test_a_picture_that_is_not_there_is_an_error_that_says_so_and_ends_there(
        self,
        breaks_clip: Callable[..., BreaksClip],
        folders: list[tuple[Path, dict[str, Any]]],
        spawned: list[subprocess.Popen[str]],
    ) -> None:
        with pytest.raises(FfmpegError, match=r"0:7"):
            run_detection(breaks_clip("mkv").path, [SILENCE], duration_s=22.0, picture_stream=7)
        ((folder, _),) = folders
        assert not folder.exists()
        assert_no_process_left(spawned)
        assert len(spawned) == 1  # the pass failed: the second run was not made

    def test_a_file_that_is_not_there_is_an_error_that_names_it(
        self, tmp_path: Path, spawned: list[subprocess.Popen[str]]
    ) -> None:
        with pytest.raises(FfmpegError, match=r"absent\.mkv"):
            run_detection(tmp_path / "absent.mkv", [BLACK], duration_s=1.0)
        assert_no_process_left(spawned)

    @pytest.mark.parametrize(
        "picture_stream", [None, 0], ids=["plain", "on the clock of the picture"]
    )
    def test_a_stop_ends_the_pass_and_removes_the_folder(
        self,
        breaks_clip: Callable[..., BreaksClip],
        folders: list[tuple[Path, dict[str, Any]]],
        spawned: list[subprocess.Popen[str]],
        picture_stream: int | None,
    ) -> None:
        with pytest.raises(OperationCancelled):
            run_detection(
                breaks_clip("mkv").path,
                [BLACK, SILENCE],
                duration_s=22.0,
                picture_stream=picture_stream,
                cancel=lambda: True,
            )
        assert len(folders) == (picture_stream is not None)
        assert all(not folder.exists() for folder, _ in folders)
        assert_no_process_left(spawned)

    def test_a_stop_that_comes_with_the_second_run_ends_it_too(
        self,
        breaks_clip: Callable[..., BreaksClip],
        folders: list[tuple[Path, dict[str, Any]]],
        spawned: list[subprocess.Popen[str]],
    ) -> None:
        # asked once the pass has started a second process: the stop is for the one that lives
        def stop_the_second() -> bool:
            return len(spawned) >= 2

        with pytest.raises(OperationCancelled):
            run_detection(
                breaks_clip("ts", None, video_delay=0.5).path,
                [BLACK, SILENCE],
                duration_s=22.0,
                picture_stream=0,
                cancel=stop_the_second,
            )
        ((folder, _),) = folders
        assert not folder.exists()
        assert_no_process_left(spawned)

    def test_a_build_without_a_filter_is_told_apart(
        self, monkeypatch: pytest.MonkeyPatch, breaks_clip: Callable[..., BreaksClip]
    ) -> None:
        # what ffmpeg says of a filter it does not have, through the real runner
        real = detection.detection_command

        def without_scdet(*args: Any, **kwargs: Any) -> list[str]:
            return [part.replace("scdet", "nosuchdetect") for part in real(*args, **kwargs)]

        monkeypatch.setattr(detection, "detection_command", without_scdet)
        with pytest.raises(BackendUnavailableError, match="« nosuchdetect » lui manque"):
            run_detection(breaks_clip("mkv").path, [SCENES], duration_s=22.0)

    def test_a_pass_that_writes_no_file_needs_no_temporary_folder(
        self,
        monkeypatch: pytest.MonkeyPatch,
        breaks_clip: Callable[..., BreaksClip],
        tmp_path: Path,
    ) -> None:
        # the findings are read from the log: with no folder to make, one that cannot be made
        # (a full disk, a profile without rights) is no obstacle
        monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "does" / "not" / "exist"))
        path = breaks_clip("mkv").path
        (black,) = run_detection(path, [BLACK], duration_s=22.0)
        (scenes,) = run_detection(path, [SCENES], duration_s=22.0, picture_stream=0)
        assert len(black) == 3 and scenes
        with pytest.raises(BackendError, match="dossier temporaire"):
            run_detection(path, [SILENCE], duration_s=22.0, picture_stream=0)

    def test_the_folder_of_the_first_picture_may_be_called_anything(
        self,
        monkeypatch: pytest.MonkeyPatch,
        breaks_clip: Callable[..., BreaksClip],
        tmp_path: Path,
    ) -> None:
        # ffmpeg writes the first packet to a bare name in that folder: the user name of a Windows
        # account (the temporary folder is in it) is not escaped, there is nothing to escape
        odd = tmp_path / "Léa O'Brien, [1];2=3%4 é 日本"
        odd.mkdir()
        monkeypatch.setattr(tempfile, "tempdir", str(odd))
        (silence,) = run_detection(
            breaks_clip("ts", None, video_delay=0.5).path,
            [SILENCE],
            duration_s=22.0,
            picture_stream=0,
        )
        assert silence[0].end_s == pytest.approx(5.5, abs=0.1)
        assert list(odd.iterdir()) == []

    def test_a_file_in_a_folder_with_an_odd_name_is_read(
        self, breaks_clip: Callable[..., BreaksClip], tmp_path: Path
    ) -> None:
        odd = tmp_path / "Mes films, [1];2='3' é 日本"
        odd.mkdir()
        copy = odd / "un film, [1].mkv"
        shutil.copy(breaks_clip("mkv").path, copy)
        (black,) = run_detection(copy, [BLACK], duration_s=22.0)
        assert len(black) == 3


def test_the_detection_imports_without_qt_the_project_or_the_disc_writer() -> None:
    # the Android application bundles it (everything but gui/), and it has neither Qt nor the
    # disc writer; and ``encoders`` do not depend on ``core`` or ``models``
    code = (
        "import sys\n"
        "import bdstyler.encoders.detection\n"
        "bad = ('PySide6', 'shiboken6', 'bdmvkit', 'udfkit', 'bdstyler.core', 'bdstyler.models',\n"
        "       'bdstyler.bdmv', 'bdstyler.gui')\n"
        "print(','.join(m for m in bad if m in sys.modules))\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == ""
