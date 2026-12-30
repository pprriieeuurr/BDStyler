"""One picture of a video, as RGBA bytes: the command, the reading of its result, and the real
thing (against a decode of the whole clip) on mkv, mp4, MPEG-TS and M2TS.
"""

from __future__ import annotations

import math
import shutil
import subprocess
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from bdstyler.encoders import ffmpeg
from bdstyler.encoders.ffmpeg import (
    FRAME_TIMEOUT_S,
    SEEK_MARGIN_S,
    FfmpegError,
    Frame,
    FrameFit,
    NoFrameError,
    extract_frame,
    frame_command,
    picture_times,
    times_command,
)
from bdstyler.encoders.runner import CaptureResult, ProcessTimeout
from bdstyler.encoders.tools import TOOL_HINT
from bdstyler.tasks import BackendUnavailableError, OperationCancelled

FILM = Path("film.mkv")
#: The chain of a 640-wide preview at 12.5 s: the instant minus half a millisecond (see
#: ``frame_command``), the display aspect, the width.
PREVIEW_CHAIN = (
    "select=gte(t\\,12.4995),showinfo@shown,scale=trunc(iw*sar/2)*2:ih,setsar=1,scale=640:-2"
)
#: The graph around a chain: a branch that reports the first picture, the one that gives the
#: picture, reported too.
REPORT_BRANCH = "[first]select=eq(n\\,0),showinfo@first,nullsink"


def graph_of(chain: str, stream: str = "v:0") -> str:
    return f"[0:{stream}]split=2[first][main];{REPORT_BRANCH};[main]{chain}[picture]"


def command(time_s: float = 12.5, **options: Any) -> list[str]:
    options = {"width": 640} | options
    return frame_command("ffmpeg", FILM, time_s, **options)


def graph(*args: Any, **kwargs: Any) -> str:
    arguments = command(*args, **kwargs)
    return arguments[arguments.index("-filter_complex") + 1]


def chain(*args: Any, **kwargs: Any) -> str:
    """The filters that make the picture, out of the graph."""
    text = graph(*args, **kwargs)
    return text[text.rindex("[main]") + len("[main]") : text.index("[picture]")]


class TestFrameCommand:
    def test_the_command_of_a_preview(self) -> None:
        assert command(stream=1) == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "info", "-nostats",
            "-copyts", "-start_at_zero", "-ss", "7.5", "-i", "film.mkv",
            "-filter_complex", graph_of(PREVIEW_CHAIN, stream="1"), "-map", "[picture]",
            "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-",
        ]  # fmt: skip

    def test_the_video_behind_a_menu_is_read_as_the_disc_reads_it(self) -> None:
        options = ("-format_whitelist", "mov")
        arguments = command(
            stream="V:0", deinterlace=True, flagged_only=True, input_options=options
        )
        assert arguments[arguments.index("-i") - 2 : arguments.index("-i")] == list(options)
        assert graph(stream="V:0").startswith("[0:V:0]split=2")
        assert "bwdif=mode=send_frame:parity=auto:deint=interlaced," in graph(
            deinterlace=True, flagged_only=True
        )
        assert "bwdif" not in graph(flagged_only=True)  # no deinterlacing was asked

    def test_the_first_video_stream_is_the_default(self) -> None:
        assert graph().startswith("[0:v:0]split=2")
        assert graph(stream=3).startswith("[0:3]split=2")

    def test_the_first_picture_that_came_is_reported_on_a_branch_of_its_own(self) -> None:
        # the log level that shows ``showinfo``, without the statistics of the encoder; the
        # branch keeps only picture 0 (so one line) and ends in a sink
        arguments = command()
        assert arguments[arguments.index("-v") + 1] == "info" and "-nostats" in arguments
        assert f";{REPORT_BRANCH};" in graph()
        assert chain().count("showinfo") == 1  # that of the picture asked, after the choice

    def test_close_to_the_start_there_is_nothing_to_skip(self) -> None:
        assert "-ss" not in command(3.0)
        assert "-ss" not in command(SEEK_MARGIN_S)  # exactly the margin: skipping 0 s
        assert "-ss" in command(SEEK_MARGIN_S + 0.001)

    def test_instant_zero_selects_from_zero(self) -> None:
        assert "-ss" not in command(0)
        assert chain(0).startswith("select=gte(t\\,0),")
        assert chain(0.0003).startswith("select=gte(t\\,0),")  # the tolerance never goes negative

    def test_the_margin_is_a_parameter(self) -> None:
        arguments = command(12.5, seek_margin_s=0)
        assert arguments[arguments.index("-ss") + 1] == "12.5"
        assert "-ss" not in command(0, seek_margin_s=0)
        arguments = command(12.5, seek_margin_s=2.25)
        assert arguments[arguments.index("-ss") + 1] == "10.25"

    @pytest.mark.parametrize(
        ("time_s", "seek", "select"),
        [
            (10.051, "5.051", "10.0505"),  # no binary noise (10.0505 is not exact in a double)
            (10 + 1 / 3, "5.333333", "10.332833"),  # at most 6 decimals
            (3600.5, "3595.5", "3600.4995"),
            (0.5, None, "0.4995"),
        ],
    )
    def test_times_are_written_plainly(self, time_s: float, seek: str | None, select: str) -> None:
        arguments = command(time_s)
        assert (arguments[arguments.index("-ss") + 1] if "-ss" in arguments else None) == seek
        assert chain(time_s).startswith(f"select=gte(t\\,{select}),")

    def test_the_comma_of_the_test_is_escaped_for_the_filter_parser(self) -> None:
        # unescaped, the comma would end the filter: "select=gte(t" then a filter "12.4995)"
        assert "gte(t\\,12.4995)" in chain()
        assert chain().count(",") - chain().count("\\,") == 4  # the four separators of the chain

    def test_a_path_with_spaces_and_accents_is_one_argument(self) -> None:
        source = Path("Mes films") / "Été 2024 – la plage.mkv"
        arguments = frame_command("ffmpeg", source, 1.0, width=320)
        assert arguments[arguments.index("-i") + 1] == str(source)

    def test_deinterlacing_comes_after_the_selection_and_before_the_scaling(self) -> None:
        assert chain(deinterlace=True) == (
            "select=gte(t\\,12.4995),showinfo@shown,bwdif=mode=send_frame:parity=auto:deint=all,"
            "scale=trunc(iw*sar/2)*2:ih,setsar=1,scale=640:-2"
        )
        assert "bwdif" not in chain()

    def test_cover_asks_for_a_whole_rectangle(self) -> None:
        assert chain(fit=FrameFit.COVER, width=240, height=135) == (
            "select=gte(t\\,12.4995),showinfo@shown,scale=trunc(iw*sar/2)*2:ih,setsar=1,"
            "scale=240:135:force_original_aspect_ratio=increase,crop=240:135"
        )
        assert (
            chain(fit=FrameFit.COVER, deinterlace=True, width=240, height=135).count("bwdif") == 1
        )

    @pytest.mark.parametrize(
        "options",
        [
            {"fit": FrameFit.COVER},  # a cover needs the height
            {"fit": FrameFit.COVER, "height": 0},
            {"height": 360},  # a width fit follows the aspect: no height
            {"width": 1},
            {"width": 0},
            {"seek_margin_s": -1},
            {"seek_margin_s": math.inf},
            {"seek_margin_s": math.nan},
        ],
    )
    def test_impossible_requests_are_refused(self, options: dict[str, Any]) -> None:
        with pytest.raises(ValueError):
            command(**options)

    @pytest.mark.parametrize("time_s", [-0.001, -5, math.inf, math.nan])
    def test_an_instant_is_finite_and_not_negative(self, time_s: float) -> None:
        with pytest.raises(ValueError):
            command(time_s)


class TestFrame:
    def test_a_picture_has_four_bytes_per_pixel(self) -> None:
        assert Frame(2, 3, bytes(24)).height == 3

    @pytest.mark.parametrize(
        ("width", "height", "size"), [(2, 3, 23), (2, 3, 25), (0, 0, 0), (4, 0, 0)]
    )
    def test_other_sizes_are_refused(self, width: int, height: int, size: int) -> None:
        with pytest.raises(ValueError):
            Frame(width, height, bytes(size))

    def test_a_picture_is_immutable(self) -> None:
        with pytest.raises(AttributeError):
            Frame(1, 1, bytes(4)).width = 2  # type: ignore[misc]


class FakeCapture:
    """Stands in for ``run_capture``: gives its outcomes in turn (the last one again and again),
    raises the ones that are exceptions, and keeps its calls."""

    def __init__(
        self, monkeypatch: pytest.MonkeyPatch, *outcomes: CaptureResult | Exception
    ) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []
        monkeypatch.setattr(ffmpeg, "run_capture", self)

    def __call__(self, command: list[str], **options: Any) -> CaptureResult:
        self.calls.append({"command": command, **options})
        outcome = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def seeks(self) -> list[str | None]:
        """The ``-ss`` of each run (``None``: the run started at the beginning of the file)."""
        return [
            call["command"][call["command"].index("-ss") + 1] if "-ss" in call["command"] else None
            for call in self.calls
        ]


def showinfo(first_s: float, base: tuple[int, int] = (1, 90000)) -> str:
    """What ffmpeg writes about the first picture that came, after the lines of its banner."""
    pts = round(first_s * base[1] / base[0])
    return (
        "Stream mapping:\n  Stream #0:0 -> #0:0 (h264 (native) -> rawvideo (native))\n"
        f"[showinfo@first @ 0x55] config in time_base: {base[0]}/{base[1]}, frame_rate: 25/1\n"
        f"[showinfo@first @ 0x55] n:   0 pts: {pts} pts_time:{first_s:g}      duration:   3600"
        " duration_time:0.04    fmt:yuv420p cl:left sar:1/1 s:64x36 i:P iskey:1 type:I"
    )


def picture(width: int = 640, height: int = 360, first_s: float = 0.0) -> CaptureResult:
    """A picture, and the report of a run that began (``first_s``) before every instant."""
    return CaptureResult(0, bytes(width * height * 4), showinfo(first_s))


def marked(mark: int, first_s: float, width: int = 64, height: int = 36) -> CaptureResult:
    """A picture of one colour (to tell two of them apart), seen after a run that began at
    ``first_s``."""
    return CaptureResult(0, bytes([mark]) * (width * height * 4), showinfo(first_s))


def reports(first: int, *shown: int) -> CaptureResult:
    """The run of :func:`times_command` on a Matroska file (a millisecond time base): the pts of
    the first picture that came, and those of the pictures of the instant.
    """

    def lines(instance: str, *pts: int) -> list[str]:
        start = f"[showinfo@{instance} @ 0x55]"
        found = [f"{start} config in time_base: 1/1000, frame_rate: 30000/1001"]
        for number, stamp in enumerate(pts):
            found.append(f"{start} n: {number:3d} pts: {stamp:6d} pts_time:{stamp / 1000:g}")
            found.append(f"{start}   side data - H.26[45] User Data Unregistered SEI message")
        return found

    # a tag of the file, indented as ffmpeg prints it, is not a line of the filter
    banner = "      comment         : [showinfo@shown @ 0x1] n: 0 pts: 1 pts_time:0.001"
    report = [banner, *lines("first", first), *lines("shown", *shown)]
    return CaptureResult(0, b"", "\n".join(report))


class TestPictureTimes:
    def test_the_command_reads_the_same_pictures_as_a_preview_without_writing_them(self) -> None:
        arguments = times_command("ffmpeg", FILM, 12.5, stream="V:0", count=2)
        assert arguments == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "info", "-nostats",
            "-copyts", "-start_at_zero", "-ss", "7.5", "-i", "film.mkv",
            "-filter_complex",
            "[0:V:0]split=2[first][main];[first]select=eq(n\\,0),showinfo@first,nullsink;"
            "[main]select=gte(t\\,12.4995),showinfo@shown[picture]",
            "-map", "[picture]", "-map_metadata", "-1", "-map_chapters", "-1",
            "-frames:v", "2", "-f", "null", "-",
        ]  # fmt: skip

    def test_exact_times_from_the_timestamps(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeCapture(monkeypatch, reports(7501, 12513, 12546, 12580))
        found = picture_times(FILM, 12.5, count=2, ffmpeg="f")
        assert found.first == Fraction(7501, 1000)
        assert found.shown == (Fraction(12513, 1000), Fraction(12546, 1000))

    def test_a_skip_that_missed_is_repeated_from_further_back(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        capture = FakeCapture(monkeypatch, reports(13000, 13000), reports(0, 12513))
        assert picture_times(FILM, 12.5, ffmpeg="f").shown == (Fraction(12513, 1000),)
        assert capture.seeks() == ["7.5", None]

    def test_no_picture_past_the_end(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeCapture(monkeypatch, reports(94_000))
        assert picture_times(FILM, 100, ffmpeg="f").shown == ()


class TestExtractFrame:
    def test_the_bytes_become_a_picture_of_the_height_that_follows(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        capture = FakeCapture(monkeypatch, picture(first_s=7.5))
        frame = extract_frame(FILM, 12.5, stream=1, width=640, ffmpeg="mon-ffmpeg")
        assert (frame.width, frame.height, len(frame.rgba)) == (640, 360, 640 * 360 * 4)
        (call,) = capture.calls
        assert call["command"] == frame_command("mon-ffmpeg", FILM, 12.5, stream=1, width=640)
        assert FRAME_TIMEOUT_S - 1 < call["timeout"] <= FRAME_TIMEOUT_S and call["cancel"] is None

    def test_the_other_options_are_passed_on(self, monkeypatch: pytest.MonkeyPatch) -> None:
        capture = FakeCapture(monkeypatch, picture(40, 20, first_s=89))

        def cancel() -> bool:
            return False

        frame = extract_frame(
            FILM, 90, width=40, height=20, fit=FrameFit.COVER, deinterlace=True, ffmpeg="f",
            timeout=4.5, cancel=cancel, seek_margin_s=1,
        )  # fmt: skip
        assert (frame.width, frame.height) == (40, 20)
        (call,) = capture.calls
        assert call["command"] == frame_command(
            "f",
            FILM,
            90,
            width=40,
            height=20,
            fit=FrameFit.COVER,
            deinterlace=True,
            seek_margin_s=1,
        )
        assert 3.5 < call["timeout"] <= 4.5 and call["cancel"] is cancel

    def test_a_cover_is_exactly_the_size_asked(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeCapture(monkeypatch, picture(40, 20))
        frame = extract_frame(FILM, 1, width=40, height=20, fit=FrameFit.COVER, ffmpeg="f")
        assert (frame.width, frame.height) == (40, 20)

    def test_a_cover_of_another_height_is_an_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeCapture(monkeypatch, picture(40, 21))
        with pytest.raises(FfmpegError, match=r"taille inattendue \(3360 octets\)"):
            extract_frame(FILM, 1, width=40, height=20, fit=FrameFit.COVER, ffmpeg="f")

    def test_a_failure_quotes_the_end_of_the_error_output(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeCapture(monkeypatch, CaptureResult(1, b"", "avertissement\nfilm.mkv: Invalid data"))
        with pytest.raises(FfmpegError) as error:
            extract_frame(FILM, 1, width=64, ffmpeg="f")
        assert not isinstance(error.value, NoFrameError)
        assert str(error.value) == (
            "ffmpeg s'est arrêté en erreur (code 1) : avertissement | film.mkv: Invalid data"
        )

    def test_a_failure_wins_over_the_output(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeCapture(monkeypatch, CaptureResult(1, bytes(64 * 4), ""))  # half a picture, then died
        with pytest.raises(FfmpegError, match=r"code 1\) : aucun message"):
            extract_frame(FILM, 1, width=64, ffmpeg="f")

    def test_nothing_written_is_no_picture(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # what ffmpeg does past the end of an MPEG-TS: exit code 0 and nothing
        FakeCapture(monkeypatch, CaptureResult(0, b"", ""))
        with pytest.raises(NoFrameError, match=r"aucune image à l'instant 90\.000 s") as error:
            extract_frame(FILM, 90, width=64, ffmpeg="f")
        assert isinstance(error.value, FfmpegError)

    def test_a_partial_row_is_an_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeCapture(monkeypatch, CaptureResult(0, bytes(64 * 4 * 3 + 4), ""))
        with pytest.raises(FfmpegError, match=r"taille inattendue \(772 octets\)"):
            extract_frame(FILM, 1, width=64, ffmpeg="f")

    def test_a_missing_ffmpeg_says_where_to_find_one(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(ffmpeg.shutil, "which", lambda *a, **k: None)
        capture = FakeCapture(monkeypatch, picture())
        with pytest.raises(BackendUnavailableError, match="ffmpeg") as error:
            extract_frame(FILM, 1, width=640)
        assert TOOL_HINT in str(error.value) and not capture.calls

    def test_the_executable_is_found_on_the_path_unless_given(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        searched: list[str] = []

        def which(name: str, *args: Any, **kwargs: Any) -> str:
            searched.append(name)
            return "/chemin/ffmpeg"

        monkeypatch.setattr(ffmpeg.shutil, "which", which)
        capture = FakeCapture(monkeypatch, picture())
        extract_frame(FILM, 1, width=640)
        extract_frame(FILM, 1, width=640, ffmpeg="/autre/ffmpeg")
        assert searched == ["ffmpeg"]
        assert [call["command"][0] for call in capture.calls] == ["/chemin/ffmpeg", "/autre/ffmpeg"]

    def test_a_stop_goes_through_unchanged(self, monkeypatch: pytest.MonkeyPatch) -> None:
        stop = OperationCancelled()
        FakeCapture(monkeypatch, stop)
        with pytest.raises(OperationCancelled) as raised:
            extract_frame(FILM, 1, width=640, ffmpeg="f")
        assert raised.value is stop

    def test_a_bad_request_never_starts_ffmpeg(self, monkeypatch: pytest.MonkeyPatch) -> None:
        capture = FakeCapture(monkeypatch, picture())
        with pytest.raises(ValueError):
            extract_frame(FILM, -1, width=640, ffmpeg="f")
        assert not capture.calls


class TestFirstPictureReport:
    @pytest.mark.parametrize(
        ("report", "expected"),
        [
            (showinfo(10.0), 10.0),
            (showinfo(3.0, base=(1, 1000)), 3.0),
            (showinfo(0.0), 0.0),
            (showinfo(7200.04, base=(1, 90000)), pytest.approx(7200.04)),  # ffmpeg prints 7200.04
            (showinfo(-0.5, base=(1, 1000)), -0.5),  # a stream that starts before the others
            ("", None),
            ("Stream mapping:\n  Stream #0:0 -> #0:0", None),
            # the time base line missing: the time that ffmpeg prints is used
            ("[Parsed_showinfo_2 @ 0x1] n:   0 pts: 900000 pts_time:10 duration: 1", 10.0),
            # no timestamp at all
            ("[Parsed_showinfo_2 @ 0x1] n:   0 pts:NOPTS pts_time:NOPTS duration: 1", None),
            # a time base of zero: the time that ffmpeg prints is used
            ("config in time_base: 0/0, frame_rate: 25/1\n n:   0 pts: 5 pts_time:2.5 x", 2.5),
            # the line of another picture is not the first
            ("[Parsed_showinfo_2 @ 0x1] n:   1 pts: 900000 pts_time:10 duration: 1", None),
            ("[Parsed_showinfo_2 @ 0x1] n:  10 pts: 900000 pts_time:10 duration: 1", None),
        ],
    )
    def test_the_time_of_the_first_picture(self, report: str, expected: float | None) -> None:
        assert ffmpeg._first_picture_time(report) == expected


class TestMissedSeek:
    """``-ss`` lands anywhere on a container without an index: when the first picture that came
    is after the instant, the pictures in between were never seen, and the run is done again
    from further back."""

    def test_a_first_picture_before_the_instant_is_sure(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        capture = FakeCapture(monkeypatch, marked(1, first_s=35.2))
        frame = extract_frame(FILM, 40, width=64, ffmpeg="f")
        assert frame.rgba == bytes([1]) * (64 * 36 * 4) and capture.seeks() == ["35"]

    def test_a_picture_that_came_after_the_instant_is_looked_for_from_further_back(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # 40 s: the skip to 35 s lands before a key frame at 50 s; from 20 s the decoder sees
        # the pictures up to 40 s; the picture of the first run (at 50 s) is not the one
        capture = FakeCapture(monkeypatch, marked(1, first_s=50), marked(2, first_s=20.04))
        frame = extract_frame(FILM, 40, width=64, ffmpeg="f")
        assert frame.rgba == bytes([2]) * (64 * 36 * 4)
        assert capture.seeks() == ["35", "20"]

    def test_the_margin_grows_by_four_up_to_the_whole_file(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        capture = FakeCapture(
            monkeypatch,
            marked(1, first_s=310),  # skip to 295 s: the next key frame is at 310 s
            marked(2, first_s=305),  # skip to 280 s
            marked(3, first_s=302),  # skip to 220 s
            marked(4, first_s=0),  # 80 s more than the instant: from the start, sure
        )
        frame = extract_frame(FILM, 300, width=64, ffmpeg="f")
        assert frame.rgba[0] == 4
        assert capture.seeks() == ["295", "280", "220", None]

    def test_nothing_is_trusted_from_the_start_of_the_file_on(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the margin passes the instant: no skip, ffmpeg decoded from the beginning, so the
        # picture is the one whatever the report says (a run that gives none is the end)
        capture = FakeCapture(monkeypatch, CaptureResult(0, bytes(64 * 36 * 4), ""))
        extract_frame(FILM, 3, width=64, ffmpeg="f")
        assert capture.seeks() == [None]

    @pytest.mark.parametrize(("late", "runs"), [(0.0, 1), (0.0019, 1), (0.0021, 2), (1.0, 2)])
    def test_a_picture_at_the_instant_is_sure(
        self, monkeypatch: pytest.MonkeyPatch, late: float, runs: int
    ) -> None:
        # the first picture is the one asked (the key frame is exactly there) unless it is
        # more than 2 ms after the instant: a picture may have been skipped before it
        capture = FakeCapture(monkeypatch, marked(1, first_s=20 + late), marked(2, first_s=2))
        extract_frame(FILM, 20, width=64, ffmpeg="f")
        assert len(capture.calls) == runs

    def test_a_picture_seen_just_before_the_instant_makes_the_choice_sure(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the choice is made after a picture that was seen before the instant (0.04 s earlier)
        capture = FakeCapture(monkeypatch, marked(1, first_s=19.96), marked(2, first_s=2))
        assert extract_frame(FILM, 20, width=64, ffmpeg="f").rgba[0] == 1
        assert len(capture.calls) == 1

    def test_a_run_without_a_report_is_not_trusted(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # the log lost (a decoder that complains for pages, a newer ffmpeg): slower, never wrong
        capture = FakeCapture(
            monkeypatch,
            CaptureResult(0, bytes([1]) * (64 * 36 * 4), "Stream mapping:"),
            marked(2, first_s=20.0),
        )
        assert extract_frame(FILM, 40, width=64, ffmpeg="f").rgba[0] == 2
        assert capture.seeks() == ["35", "20"]

    def test_no_picture_after_a_sure_seek_is_the_end_of_the_video(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # pictures came (the first at 94 s) and none after 100 s: nothing to look for further back
        capture = FakeCapture(monkeypatch, CaptureResult(0, b"", showinfo(94.0)))
        with pytest.raises(NoFrameError, match=r"à l'instant 100\.000 s"):
            extract_frame(FILM, 100, width=64, ffmpeg="f")
        assert capture.seeks() == ["95"]

    def test_no_picture_at_all_is_looked_for_from_further_back(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the skip landed after the last key frame: nothing came, which says nothing yet
        capture = FakeCapture(
            monkeypatch,
            CaptureResult(0, b"", "Stream mapping:"),
            CaptureResult(0, b"", "Stream mapping:"),
            CaptureResult(0, b"", showinfo(0.0)),  # from the beginning: the end of the video
        )
        with pytest.raises(NoFrameError):
            extract_frame(FILM, 40, width=64, ffmpeg="f")
        assert capture.seeks() == ["35", "20", None]

    def test_a_zero_margin_grows_to_the_default_one(self, monkeypatch: pytest.MonkeyPatch) -> None:
        capture = FakeCapture(monkeypatch, marked(1, first_s=60), marked(2, first_s=30))
        extract_frame(FILM, 40, width=64, ffmpeg="f", seek_margin_s=0)
        assert capture.seeks() == ["40", "35"]

    def test_a_failure_of_a_later_run_is_the_failure(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeCapture(monkeypatch, marked(1, first_s=60), CaptureResult(1, b"", "Disque plein"))
        with pytest.raises(FfmpegError, match=r"code 1\) : Disque plein"):
            extract_frame(FILM, 40, width=64, ffmpeg="f")

    def test_a_picture_of_the_wrong_size_that_is_not_kept_is_not_an_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # the first run's picture is thrown away: its size is nobody's business
        FakeCapture(
            monkeypatch,
            CaptureResult(0, bytes(65 * 4), showinfo(60.0)),
            marked(2, first_s=30.0),
        )
        assert extract_frame(FILM, 40, width=64, ffmpeg="f").rgba[0] == 2

    def test_every_run_can_be_stopped(self, monkeypatch: pytest.MonkeyPatch) -> None:
        capture = FakeCapture(monkeypatch, marked(1, first_s=60), marked(2, first_s=30))

        def cancel() -> bool:
            return False

        extract_frame(FILM, 40, width=64, ffmpeg="f", cancel=cancel)
        assert [call["cancel"] for call in capture.calls] == [cancel, cancel]


class TestTimeOfAllTheRuns:
    @pytest.fixture
    def clock(self, monkeypatch: pytest.MonkeyPatch) -> list[float]:
        """A clock that only the fake runs move (``clock[0]``, in seconds)."""
        now = [1000.0]
        monkeypatch.setattr(ffmpeg.time, "monotonic", lambda: now[0])
        return now

    def test_the_time_limit_is_for_all_the_runs(
        self, monkeypatch: pytest.MonkeyPatch, clock: list[float]
    ) -> None:
        capture = FakeCapture(monkeypatch, marked(1, first_s=4100))

        def slow_run(command: list[str], **options: Any) -> CaptureResult:
            capture.calls.append({"command": command, **options})
            clock[0] += 12
            return marked(1, first_s=4100)  # a run that always misses

        monkeypatch.setattr(ffmpeg, "run_capture", slow_run)
        with pytest.raises(ProcessTimeout, match=r"« f » n'a pas terminé en 30 s"):
            extract_frame(FILM, 4000, width=64, ffmpeg="/bin/f")
        # 12 s each: 30 s left, then 18, then 6: the next one has no time left
        assert [round(call["timeout"]) for call in capture.calls] == [30, 18, 6]

    def test_a_run_that_runs_out_of_time_says_the_time_of_all_of_them(
        self, monkeypatch: pytest.MonkeyPatch, clock: list[float]
    ) -> None:
        FakeCapture(monkeypatch, marked(1, first_s=60), ProcessTimeout("« f » ... en 18 s"))
        with pytest.raises(ProcessTimeout, match=r"en 30 s") as error:
            extract_frame(FILM, 40, width=64, ffmpeg="f")
        assert "18" not in str(error.value)

    def test_a_given_time_limit_counts_too(
        self, monkeypatch: pytest.MonkeyPatch, clock: list[float]
    ) -> None:
        def slow_run(command: list[str], **options: Any) -> CaptureResult:
            clock[0] += 1.5
            return marked(1, first_s=4100)

        monkeypatch.setattr(ffmpeg, "run_capture", slow_run)
        with pytest.raises(ProcessTimeout, match=r"en 2\.5 s"):
            extract_frame(FILM, 4000, width=64, ffmpeg="f", timeout=2.5)


# --------------------------------------------------------------------------- #
# With the real ffmpeg: the picture of the clip that the instant names
# --------------------------------------------------------------------------- #
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not in the PATH")
WIDTH = 64  # that of the clips: the pictures are compared as they are decoded

#: Clip → options of ``numbered_clip``: the containers, and a transport stream that does not
#: start at zero (a capture).
CLIPS = {
    "mkv": {"container": "mkv"},
    "mp4": {"container": "mp4"},
    "ts": {"container": "ts"},
    "m2ts": {"container": "m2ts"},
    "ts+10s": {"container": "ts", "output_ts_offset": 10},
}


def first_picture_from(rate: Fraction, time_ms: int) -> int:
    """Index of the first picture whose time (``k / rate``) is at least ``time_ms``."""
    return math.ceil(Fraction(time_ms, 1000) * rate)


@needs_ffmpeg
class TestRealFrames:
    @pytest.mark.parametrize("name", CLIPS)
    def test_an_instant_gives_the_first_picture_at_or_after_it(
        self,
        name: str,
        numbered_clip: Callable[..., Path],
        reference_frames: Callable[[Path, int], list[bytes]],
    ) -> None:
        clip = numbered_clip(**CLIPS[name], seconds=6, fps=25)
        frames = reference_frames(clip, WIDTH)
        assert len(frames) == 150
        # between two pictures (2.52 s: picture 63, 3.3 s: 83), on one, at the start and the end
        for time_ms in (0, 40, 1000, 2520, 3300, 5000, 5960):
            frame = extract_frame(clip, time_ms / 1000, width=WIDTH)
            assert (frame.width, frame.height) == (WIDTH, 36)
            assert frame.rgba == frames[first_picture_from(Fraction(25), time_ms)], time_ms

    @pytest.mark.parametrize("container", ["mkv", "mp4", "ts", "m2ts"])
    def test_every_picture_is_found_on_its_own_time_at_23_976_pictures_a_second(
        self,
        container: str,
        numbered_clip: Callable[..., Path],
        reference_frames: Callable[[Path, int], list[bytes]],
    ) -> None:
        # 24000/1001: a picture lasts 41.708 ms, a whole millisecond is only reached every
        # 24 pictures, where the instant is exactly the time of the picture (the pitfall of the
        # comparison in floating point; in mp4 at picture 360). The user's frame stepping and
        # "chapter here" ask exactly these instants (floor of the time to the millisecond).
        rate = Fraction(24000, 1001)
        clip = numbered_clip(container, seconds=16, fps=rate)
        frames = reference_frames(clip, WIDTH)
        wanted = {k + around for k in range(0, len(frames), 24) for around in (-1, 0, 1)}
        wanted &= set(range(len(frames)))
        assert {359, 360, 361} <= wanted
        wrong = []
        for k in sorted(wanted):
            time_ms = k * 1000 * rate.denominator // rate.numerator
            if extract_frame(clip, time_ms / 1000, width=WIDTH).rgba != frames[k]:
                wrong.append(k)
        assert not wrong, f"pictures that were not the one asked: {wrong}"

    @pytest.mark.parametrize("container", ["mkv", "mp4", "ts", "m2ts"])
    def test_key_frames_further_apart_than_the_margin_change_nothing(
        self,
        container: str,
        numbered_clip: Callable[..., Path],
        reference_frames: Callable[[Path, int], list[bytes]],
    ) -> None:
        # a key frame every 10 s (libx264's default at 25 pictures a second is 250). A transport
        # stream has no index: the skip to 3 s before 8 s lands before the key frame at 10 s,
        # which the decoder then gives first, and 38 s has no key frame after the skip at all
        clip = numbered_clip(container, seconds=40, fps=25, gop=250)
        frames = reference_frames(clip, WIDTH)
        assert len(frames) == 1000
        for seconds in (3, 8, 12, 17, 23, 31, 38, 39.96):
            index = round(seconds * 25)
            frame = extract_frame(clip, index / 25, width=WIDTH)
            assert frame.rgba == frames[index], f"{seconds} s: picture {index}"
        with pytest.raises(NoFrameError):
            extract_frame(clip, 45, width=WIDTH)

    @pytest.mark.parametrize("container", ["ts", "m2ts"])
    def test_a_single_key_frame_serves_every_instant(
        self,
        container: str,
        numbered_clip: Callable[..., Path],
        reference_frames: Callable[[Path, int], list[bytes]],
    ) -> None:
        clip = numbered_clip(container, seconds=8, fps=25, gop=1000)
        frames = reference_frames(clip, WIDTH)
        for index in (130, 150, 199):  # 5.2 s, 6 s, 7.96 s: skips to 0.2 s, 1 s, 2.96 s
            assert extract_frame(clip, index / 25, width=WIDTH).rgba == frames[index], index

    def test_half_a_millisecond_of_tolerance(
        self,
        numbered_clip: Callable[..., Path],
        reference_frames: Callable[[Path, int], list[bytes]],
    ) -> None:
        # picture 1 is at 40 ms: 0.1 ms after it is still that picture, 0.6 ms after it the next
        clip = numbered_clip("mkv", seconds=2, fps=25)
        frames = reference_frames(clip, WIDTH)
        assert extract_frame(clip, 0.0401, width=WIDTH).rgba == frames[1]
        assert extract_frame(clip, 0.0406, width=WIDTH).rgba == frames[2]

    def test_an_instant_past_the_end_is_no_picture(
        self, numbered_clip: Callable[..., Path]
    ) -> None:
        for container in CLIPS.values():
            clip = numbered_clip(**container, seconds=6, fps=25)
            with pytest.raises(NoFrameError):
                extract_frame(clip, 100, width=WIDTH)

    def test_the_width_gives_the_height_by_the_aspect(
        self, numbered_clip: Callable[..., Path]
    ) -> None:
        clip = numbered_clip("mkv", seconds=2)
        sizes = [(w, extract_frame(clip, 1, width=w)) for w in (32, 128, 640)]
        assert [(w, f.width, f.height) for w, f in sizes] == [
            (32, 32, 18),
            (128, 128, 72),
            (640, 640, 360),
        ]

    def test_a_stream_is_chosen_by_its_index_in_the_file(
        self, numbered_clip: Callable[..., Path]
    ) -> None:
        clip = numbered_clip("mkv", seconds=2)
        assert extract_frame(clip, 1, stream=0, width=WIDTH).width == WIDTH
        with pytest.raises(FfmpegError, match="0:3"):  # ffmpeg's own words
            extract_frame(clip, 1, stream=3, width=WIDTH)

    def test_a_missing_file_is_an_error_that_names_it(self, tmp_path: Path) -> None:
        with pytest.raises(FfmpegError, match=r"absent\.mkv"):
            extract_frame(tmp_path / "absent.mkv", 1, width=WIDTH)

    def test_deinterlacing_keeps_the_size_asked(self, numbered_clip: Callable[..., Path]) -> None:
        clip = numbered_clip("mkv", seconds=2)
        flat = extract_frame(clip, 1, width=WIDTH)
        deinterlaced = extract_frame(clip, 1, width=WIDTH, deinterlace=True)
        assert (deinterlaced.width, deinterlaced.height) == (flat.width, flat.height)

    def test_a_cover_is_exactly_the_rectangle(self, numbered_clip: Callable[..., Path]) -> None:
        clip = numbered_clip("mkv", seconds=2)  # 64x36: wider than 2:1 below, taller than 1:1 above
        for width, height in ((100, 20), (40, 40), (30, 90)):
            frame = extract_frame(clip, 1, width=width, height=height, fit=FrameFit.COVER)
            assert (frame.width, frame.height) == (width, height)

    def test_the_pixels_are_not_square_the_display_aspect_wins(
        self, numbered_clip: Callable[..., Path], tmp_path: Path
    ) -> None:
        # 64x36 stored, pixel aspect 4:3 → displayed 64 * 4/3 = 85.3, rounded to an even 84
        # wide, so a picture 168 wide is 168 * 36 / 84 = 72 high (94 if the aspect were ignored)
        clip = tmp_path / "anamorphe.mkv"
        executable = shutil.which("ffmpeg")
        assert executable is not None
        subprocess.run(
            [executable, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i",
             str(numbered_clip("mkv", seconds=2)), "-vf", "setsar=4/3", "-c:v", "libx264",
             "-preset", "ultrafast", str(clip)],
            check=True, timeout=60,
        )  # fmt: skip
        displayed = math.trunc(64 * 4 / 3 / 2) * 2
        frame = extract_frame(clip, 1, width=168)
        assert (frame.width, frame.height) == (168, 168 * 36 // displayed) == (168, 72)
