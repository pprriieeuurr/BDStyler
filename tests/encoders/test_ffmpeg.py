"""ffmpeg monitoring: reading of ``-progress``, errors, and real encodings (if ffmpeg is there)."""

from __future__ import annotations

import shutil
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from bdstyler.encoders import ffmpeg
from bdstyler.encoders.ffmpeg import (
    PROGRESS_ARGUMENTS,
    FfmpegError,
    ProgressReader,
    find_ffmpeg,
    run_ffmpeg,
)
from bdstyler.encoders.runner import ProcessResult
from bdstyler.encoders.tools import SOUND_INPUT, TOOL_HINT
from bdstyler.tasks import BackendUnavailableError, OperationCancelled

#: A progress block as ffmpeg writes it (real fields, ffmpeg 7–9).
BLOCK = """frame=240
fps=48.00
stream_0_0_q=28.0
bitrate=2048.0kbits/s
total_size=2560000
out_time_us=10000000
out_time_ms=10000000
out_time=00:00:10.000000
dup_frames=0
drop_frames=0
speed=2.00x
progress=continue"""
SUCCESS = ProcessResult(returncode=0, stderr_tail="")


def read(lines: Sequence[str], duration_s: float = 40.0) -> tuple[ProgressReader, list[float]]:
    fractions: list[float] = []
    reader = ProgressReader(duration_s, fractions.append)
    for line in lines:
        reader.feed(line)
    return reader, fractions


class TestProgressReader:
    def test_one_fraction_per_block(self) -> None:
        reader, fractions = read(BLOCK.splitlines())
        assert fractions == [0.25] and reader.position_s == 10.0 and not reader.finished

    def test_the_end_is_one_whatever_the_position(self) -> None:
        reader, fractions = read(["out_time_us=39000000", "progress=end"])
        assert fractions == [1.0] and reader.finished

    def test_missing_values_at_start_are_ignored(self) -> None:
        _, fractions = read(["out_time_us=N/A", "out_time=N/A", "progress=continue"])
        assert fractions == [0.0]

    @pytest.mark.parametrize(
        "line",
        ["out_time_ms=20000000", "out_time=00:00:20.000000", "out_time=0:00:20.000000"],
    )
    def test_older_fields_are_understood(self, line: str) -> None:
        # "out_time_ms" is in microseconds, despite its name (a historical oddity of ffmpeg)
        _, fractions = read([line, "progress=continue"])
        assert fractions == [0.5]

    def test_negative_times_are_ignored(self) -> None:
        _, fractions = read(
            ["out_time_us=-23220", "out_time=-00:00:00.023220", "progress=continue"]
        )
        assert fractions == [0.0]

    def test_the_fraction_never_goes_back_nor_beyond_one(self) -> None:
        lines = ["out_time_us=30000000", "progress=continue"]
        lines += ["out_time_us=20000000", "progress=continue"]  # late value: ignored
        lines += ["out_time_us=50000000", "progress=continue"]  # beyond the planned duration
        _, fractions = read(lines)
        assert fractions == [0.75, 0.75, 1.0]

    def test_an_unknown_duration_reports_zero_until_the_end(self) -> None:
        _, fractions = read(["out_time_us=5000000", "progress=continue", "progress=end"], 0.0)
        assert fractions == [0.0, 1.0]

    def test_lines_that_are_not_key_values_are_ignored(self) -> None:
        _, fractions = read(["", "bavardage", "out_time_us=un peu", "progress=continue"])
        assert fractions == [0.0]


class TestRun:
    def fake_process(
        self,
        monkeypatch: pytest.MonkeyPatch,
        lines: Sequence[str],
        result: ProcessResult = SUCCESS,
    ) -> list[dict[str, Any]]:
        calls: list[dict[str, Any]] = []

        def run_process(
            command: list[str], *, on_line: Callable[[str], None], **kwargs: Any
        ) -> ProcessResult:
            calls.append({"command": command, **kwargs})
            for line in lines:
                on_line(line)
            return result

        monkeypatch.setattr(ffmpeg, "run_process", run_process)
        return calls

    def test_progress_options_follow_the_executable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls = self.fake_process(monkeypatch, [])
        run_ffmpeg(["ffmpeg", "-i", "in.mkv", "out.m2ts"], duration_s=1.0)
        (call,) = calls
        assert call["command"] == ["ffmpeg", *PROGRESS_ARGUMENTS, "-i", "in.mkv", "out.m2ts"]
        assert call["check"] is False

    def test_fractions_reach_the_callback(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.fake_process(monkeypatch, [*BLOCK.splitlines(), "progress=end"])
        fractions: list[float] = []
        run_ffmpeg(["ffmpeg"], duration_s=20.0, on_fraction=fractions.append)
        assert fractions == [0.5, 1.0]

    def test_cancel_is_passed_on(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls = self.fake_process(monkeypatch, [])

        def cancel() -> bool:
            return False

        run_ffmpeg(["ffmpeg"], duration_s=1.0, cancel=cancel)
        assert calls[0]["cancel"] is cancel

    def test_the_working_folder_is_passed_on_and_none_by_default(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        calls = self.fake_process(monkeypatch, [])
        run_ffmpeg(["ffmpeg"], duration_s=1.0)
        run_ffmpeg(["ffmpeg"], duration_s=1.0, cwd=tmp_path)
        assert [call["cwd"] for call in calls] == [None, tmp_path]

    def test_the_log_sink_is_passed_on_and_none_by_default(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls = self.fake_process(monkeypatch, [])

        def sink(line: str) -> bool:
            return line.startswith("[")

        run_ffmpeg(["ffmpeg"], duration_s=1.0)
        run_ffmpeg(["ffmpeg"], duration_s=1.0, stderr_sink=sink)
        assert [call["stderr_sink"] for call in calls] == [None, sink]

    def test_a_failure_quotes_the_end_of_the_error_output(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        tail = "\n".join(f"ligne {n}" for n in range(1, 9))
        self.fake_process(monkeypatch, [], ProcessResult(1, tail))
        with pytest.raises(FfmpegError) as error:
            run_ffmpeg(["ffmpeg"], duration_s=1.0)
        message = str(error.value)
        assert message.startswith("ffmpeg s'est arrêté en erreur (code 1) : ligne 3 | ligne 4")
        assert message.endswith("ligne 8") and "ligne 2 " not in message

    def test_a_silent_failure_still_explains_itself(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.fake_process(monkeypatch, [], ProcessResult(-9, ""))
        with pytest.raises(FfmpegError, match=r"code -9\) : aucun message"):
            run_ffmpeg(["ffmpeg"], duration_s=1.0)


class TestFindFfmpeg:
    def test_the_executable_given_is_used_and_not_looked_up(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(ffmpeg.shutil, "which", lambda *a, **k: pytest.fail("looked up"))
        assert find_ffmpeg("/opt/ffmpeg/bin/ffmpeg") == "/opt/ffmpeg/bin/ffmpeg"

    def test_the_first_ffmpeg_of_the_path_is_the_default(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        searched: list[str] = []

        def which(name: str, *args: Any, **kwargs: Any) -> str:
            searched.append(name)
            return "/usr/bin/ffmpeg"

        monkeypatch.setattr(ffmpeg.shutil, "which", which)
        assert find_ffmpeg() == "/usr/bin/ffmpeg"
        assert searched == ["ffmpeg"]

    def test_a_missing_ffmpeg_says_where_to_find_one(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(ffmpeg.shutil, "which", lambda *a, **k: None)
        with pytest.raises(BackendUnavailableError, match="ffmpeg") as error:
            find_ffmpeg()
        assert TOOL_HINT in str(error.value)


# --------------------------------------------------------------------------- #
# The length of a sound as it decodes
# --------------------------------------------------------------------------- #
class TestSoundLength:
    @pytest.mark.parametrize(
        ("lines", "seconds"),
        [
            (["[Parsed_astats_1 @ 0x55] Number of samples: 96000"], 2.0),
            (["[astats @ 0x55] Number of samples: 24000"], 0.5),
            # a sound whose format changes in the middle: one count for each part
            (["[Parsed_astats_1 @ 0x55] Number of samples: 48000"] * 3, 3.0),
            (["    title           : Number of samples: 96000"], 0.0),  # the file's words
            (  # AV_LOG_FORCE_COLOR
                ["\x1b[48;5;0m[Parsed_astats_1 @ 0x55] \x1b[0mNumber of samples: 96000"],
                2.0,
            ),
            ([], 0.0),
        ],
    )
    def test_it_counts_the_samples_that_astats_reports(
        self, monkeypatch: pytest.MonkeyPatch, lines: list[str], seconds: float
    ) -> None:
        ran: list[list[str]] = []

        def fake(command: list[str], **kwargs: Any) -> None:
            ran.append(command)
            for line in lines:
                kwargs["stderr_sink"](line)

        monkeypatch.setattr(ffmpeg, "run_ffmpeg", fake)
        length = ffmpeg.sound_length(Path("theme.mp3"), duration_s=2.0, ffmpeg="ffmpeg")
        assert length == seconds
        (command,) = ran
        at = command.index("-i")
        assert command[at - len(SOUND_INPUT) : at + 2] == [*SOUND_INPUT, "-i", "theme.mp3"]
        assert command[command.index("-map") + 1] == "0:a:0"


# --------------------------------------------------------------------------- #
# With the real ffmpeg
# --------------------------------------------------------------------------- #
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not in the PATH")


def lavfi_command(seconds: float, out: Path, *, size: str = "320x180") -> list[str]:
    executable = shutil.which("ffmpeg")
    assert executable is not None
    return [
        executable, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=25:duration={seconds}",
        "-c:v", "libx264", "-preset", "ultrafast", str(out),
    ]  # fmt: skip


@needs_ffmpeg
def test_a_real_encode_reports_increasing_progress_up_to_one(tmp_path: Path) -> None:
    fractions: list[float] = []
    out = tmp_path / "essai.mkv"
    run_ffmpeg(lavfi_command(4, out), duration_s=4.0, on_fraction=fractions.append)
    assert out.stat().st_size > 0
    assert fractions == sorted(fractions) and fractions[-1] == 1.0


@needs_ffmpeg
def test_a_real_encode_stops_at_once_when_cancelled(tmp_path: Path) -> None:
    # one hour of 1080p picture: without cancellation, several minutes of encoding
    out = tmp_path / "long.mkv"
    started: list[float] = []
    begun = time.monotonic()
    with pytest.raises(OperationCancelled):
        run_ffmpeg(
            lavfi_command(3600, out, size="1920x1080"),
            duration_s=3600.0,
            on_fraction=started.append,
            cancel=lambda: bool(started) and started[-1] > 0,
        )
    assert time.monotonic() - begun < 30
    assert started and started[-1] < 0.5  # stopped well before the end


@needs_ffmpeg
def test_a_real_failure_explains_why(tmp_path: Path) -> None:
    executable = shutil.which("ffmpeg")
    assert executable is not None
    with pytest.raises(FfmpegError, match=r"absent\.mkv"):  # ffmpeg's message is quoted
        run_ffmpeg(
            [executable, "-nostdin", "-v", "error", "-i", str(tmp_path / "absent.mkv"),
             str(tmp_path / "sortie.mkv")],
            duration_s=1.0,
        )  # fmt: skip


@needs_ffmpeg
def test_a_real_run_happens_in_the_working_folder_given(tmp_path: Path) -> None:
    # the file of a filter is named without a path: it lands in the folder ffmpeg runs in
    executable = shutil.which("ffmpeg")
    assert executable is not None
    run_ffmpeg(
        [executable, "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=c=black:d=0.2",
         "-vf", "metadata=mode=print:file=rapport.txt", "-f", "null", "-"],
        duration_s=0.2,
        cwd=tmp_path,
    )  # fmt: skip
    assert (tmp_path / "rapport.txt").is_file()


@needs_ffmpeg
def test_a_real_run_hands_the_findings_of_a_detector_to_the_sink(tmp_path: Path) -> None:
    # what a detector finds is logged, not part of the failure that a run quotes. (The filter is
    # named ``[blackdetect @ …]`` up to ffmpeg 8.0 and ``[Parsed_blackdetect_0 @ …]`` from 8.1:
    # the line is told by what it says.)
    executable = shutil.which("ffmpeg")
    assert executable is not None
    findings: list[str] = []

    def sink(line: str) -> bool:
        if line.startswith("[") and "black_start:" in line:
            findings.append(line)
            return True
        return False

    run_ffmpeg(
        [executable, "-nostdin", "-v", "repeat+info", "-f", "lavfi", "-i", "color=c=black:d=1",
         "-vf", "blackdetect=d=0.5", "-f", "null", "-"],
        duration_s=1.0,
        stderr_sink=sink,
    )  # fmt: skip
    assert len(findings) == 1
    assert "black_start:0" in findings[0] and "black_duration:" in findings[0]
