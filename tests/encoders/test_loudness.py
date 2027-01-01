"""The loudness of a sound: the command of the pass, the summary of the meter that it is read
from (as ffmpeg writes it, and as it can be broken), and the pass itself with ffmpeg replaced;
then with the real one, on sounds made for it.
"""

from __future__ import annotations

import math
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler.encoders import loudness
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.loudness import (
    SILENCE_LUFS,
    Loudness,
    LoudnessError,
    loudness_command,
    measure_loudness,
    meter_layout,
    parse_summary,
)
from bdstyler.encoders.tools import SOUND_INPUT
from bdstyler.tasks import BackendUnavailableError, OperationCancelled

#: The log of ffmpeg 6.1.1 for the pass (``-v info``), as it was written: what it says of the
#: file and the output, then the summary of the meter, which has the address of the filter in front
#: of its first line only.
HEAD = """\
Input #0, wav, from 'quiet.wav':
  Metadata:
    encoder         : Lavf60.16.100
  Duration: 00:00:20.00, bitrate: 3072 kb/s
  Stream #0:0: Audio: pcm_f32le ([3][0][0][0] / 0x0003), 48000 Hz, stereo, flt, 3072 kb/s
Stream mapping:
  Stream #0:0 -> #0:0 (pcm_f32le (native) -> pcm_s16le (native))
Press [q] to stop, [?] for help
Output #0, null, to 'pipe:':
  Metadata:
    encoder         : Lavf60.16.100
  Stream #0:0: Audio: pcm_s16le, 48000 Hz, stereo, s16, 1536 kb/s
    Metadata:
      encoder         : Lavc60.31.102 pcm_s16le
"""
SUMMARY = """\
[Parsed_ebur128_1 @ 0x55cc5b6ea000] Summary:

  Integrated loudness:
    I:         {i:>5} LUFS
    Threshold: -45.2 LUFS

  Loudness range:
    LRA:         {lra:>3} LU
    Threshold: -55.2 LUFS
    LRA low:   -35.8 LUFS
    LRA high:  -34.8 LUFS

  True peak:
    Peak:      {peak:>5} dBFS
"""
TAIL = (
    "[out#0/null @ 0x55cc5b6a4a80] video:0kB audio:1875kB subtitle:0kB other streams:0kB "
    "global headers:0kB muxing overhead: unknown\n"
)


def summary(i: str = "-35.1", lra: str = "1.1", peak: str = "-21.7") -> str:
    return SUMMARY.format(i=i, lra=lra, peak=peak)


REAL_LOG = HEAD + summary() + TAIL


class FakeRun:
    """Stands for ``run_ffmpeg`` in the module: records each call, gives the ``stderr_sink`` the
    lines of ``log`` one by one (as ``run_process`` does with the error output), and may raise.
    """

    def __init__(
        self, monkeypatch: pytest.MonkeyPatch, log: str = "", raises: BaseException | None = None
    ) -> None:
        self.log = log
        self.raises = raises
        self.calls: list[dict[str, Any]] = []
        #: The lines that the sink did not take: what a failure would quote.
        self.left: list[str] = []
        monkeypatch.setattr(loudness, "run_ffmpeg", self)

    def __call__(self, command: list[str], **options: Any) -> None:
        self.calls.append({"command": command, **options})
        sink = options["stderr_sink"]
        self.left = [line for line in self.log.splitlines() if not sink(line)]
        if self.raises is not None:
            raise self.raises


def measure(**changes: Any) -> Loudness:
    arguments: dict[str, Any] = {
        "stream": 1,
        "channels": 2,
        "duration_s": 20.0,
        "ffmpeg": "ffmpeg",
        **changes,
    }
    return measure_loudness(Path("film.mkv"), **arguments)


class TestTheSummary:
    def test_the_summary_that_ffmpeg_wrote_is_read(self) -> None:
        assert parse_summary(REAL_LOG.splitlines()) == Loudness(-35.1, -21.7, 1.1)

    def test_a_log_with_a_line_break_in_the_windows_way_is_read_too(self) -> None:
        assert parse_summary(REAL_LOG.replace("\n", "\r\n").splitlines(keepends=True)) == Loudness(
            -35.1, -21.7, 1.1
        )

    def test_the_address_may_be_in_front_of_every_line(self) -> None:
        """What a log with its prefixes on (``-v level``, or another ffmpeg) looks like."""
        address = "[Parsed_ebur128_1 @ 0x1] "
        bare = [
            line.strip().removeprefix("[Parsed_ebur128_1 @ 0x55cc5b6ea000] ")
            for line in summary().splitlines()
        ]
        prefixed = "\n".join(address + line if line else line for line in bare)
        assert parse_summary(prefixed.splitlines()) == Loudness(-35.1, -21.7, 1.1)

    def test_a_log_without_a_summary_has_no_measure(self) -> None:
        assert parse_summary(HEAD.splitlines()) is None
        assert parse_summary([]) is None

    def test_a_summary_cut_in_two_by_other_lines_is_read(self) -> None:
        """A warning of the decoder between two lines of the summary, the way they are written
        by two threads: the summary is complete when its three readings are in.
        """
        lines = summary().splitlines()
        cut = [*lines[:5], "[aac @ 0x1] Error while decoding stream #0:1", *lines[5:]]
        assert parse_summary([*HEAD.splitlines(), *cut]) == Loudness(-35.1, -21.7, 1.1)

    def test_junk_around_the_summary_is_ignored(self) -> None:
        junk = ["I: 1.0 LUFS", "Peak: 0 dBFS", "LRA: 9 LU", "[x] frame= 12 fps=0.0"]
        assert parse_summary([*junk, *summary().splitlines(), *junk]) == Loudness(-35.1, -21.7, 1.1)

    def test_the_readings_of_a_summary_that_is_not_open_are_not_taken(self) -> None:
        """``I:`` and ``Peak:`` mean something only in the lines that follow ``Summary:``."""
        assert parse_summary(["    I:         -20.0 LUFS", "    Peak:      -3.0 dBFS"]) is None

    def test_an_unfinished_summary_gives_nothing_and_does_not_hide_the_next(self) -> None:
        lines = summary().splitlines()
        assert parse_summary(lines[:6]) is None  # the end of the log is missing
        again = [*lines[:6], *summary(i="-20.0").splitlines()]
        assert parse_summary(again) == Loudness(-20.0, -21.7, 1.1)

    def test_a_reading_that_comes_twice_in_a_summary_keeps_the_first(self) -> None:
        lines = summary().splitlines()
        assert parse_summary([*lines[:5], "    I:         -10.0 LUFS", *lines[5:]]) == Loudness(
            -35.1, -21.7, 1.1
        )

    def test_a_sound_that_changes_format_has_several_summaries_and_no_measure(self) -> None:
        """ffmpeg rebuilds its filters when the layout of the sound changes (a programme in 5.1
        and its adverts in stereo): each meter reports its part, none the whole.
        """
        log = HEAD + summary(i="-21.8") + summary(i="-10.6") + summary(i="-21.8") + TAIL
        with pytest.raises(LoudnessError, match="3 parties"):
            parse_summary(log.splitlines())

    @pytest.mark.parametrize(
        ("i", "lra", "peak", "measure"),
        [
            ("-70.0", "0.0", "-inf", Loudness(-70.0, -math.inf, 0.0)),
            ("-inf", "0.0", "-inf", Loudness(-math.inf, -math.inf, 0.0)),
            ("-12.3", "20.5", "-0.1", Loudness(-12.3, -0.1, 20.5)),
            ("+0.0", "0.0", "3.4", Loudness(0.0, 3.4, 0.0)),
        ],
    )
    def test_the_values_that_the_meter_gives_for_silence_are_numbers_too(
        self, i: str, lra: str, peak: str, measure: Loudness
    ) -> None:
        assert parse_summary(summary(i, lra, peak).splitlines()) == measure

    def test_a_long_log_is_read_as_it_comes(self) -> None:
        """Nothing is kept of the lines but the summary and the last few that are not it."""
        noise = [f"[aac @ 0x1] channel element {n}.0 is not allocated" for n in range(10_000)]
        assert parse_summary([*noise, *summary().splitlines()]) == Loudness(-35.1, -21.7, 1.1)


class TestWhatIsMeasurable:
    @pytest.mark.parametrize(
        "measure",
        [Loudness(-35.1, -21.7, 1.0), Loudness(-69.9, -60.0, 0.0), Loudness(0.0, 3.0, 0.0)],
    )
    def test_a_sound_that_passed_the_gate_can_be_set(self, measure: Loudness) -> None:
        assert measure.measurable

    @pytest.mark.parametrize(
        "measure",
        [
            Loudness(SILENCE_LUFS, -math.inf, 0.0),  # silence
            Loudness(SILENCE_LUFS, -20.0, 0.0),  # shorter than a block: a peak, no loudness
            Loudness(-math.inf, -math.inf, 0.0),
            Loudness(-30.0, -math.inf, 0.0),
            Loudness(-30.0, math.nan, 0.0),
            Loudness(math.nan, -20.0, 0.0),
            Loudness(math.inf, -20.0, 0.0),
            Loudness(-30.0, math.inf, 0.0),
            Loudness(-80.0, -70.0, 0.0),
        ],
    )
    def test_silence_and_what_the_meter_cannot_read_cannot(self, measure: Loudness) -> None:
        assert not measure.measurable

    def test_the_floor_is_the_gate_of_the_meter(self) -> None:
        assert SILENCE_LUFS == -70.0


class TestTheCommand:
    def test_it_measures_a_stream_through_the_meter_to_nowhere(self) -> None:
        assert loudness_command("ffmpeg", Path("film.mkv"), 3, 2, 120.5) == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "info", "-i", "film.mkv",
            "-map", "0:3", "-t", "120.500",
            "-af", "aformat=channel_layouts=stereo,ebur128=peak=true:framelog=quiet",
            "-f", "null", "-",
        ]  # fmt: skip

    def test_the_music_of_a_menu_is_read_in_the_formats_of_sounds_only(self) -> None:
        command = loudness_command("ffmpeg", Path("theme.flac"), None, 2, 10.0, sound=True)
        at = command.index("-i")
        assert command[at - len(SOUND_INPUT) : at] == list(SOUND_INPUT)
        assert "-format_whitelist" not in loudness_command("ffmpeg", Path("a.mkv"), 1, 2, 10.0)

    def test_the_music_of_a_menu_is_cut_by_its_samples(self) -> None:
        # -t on the timestamps would lose the sound of a file that starts late
        command = loudness_command("ffmpeg", Path("theme.mkv"), None, 2, 10.0, sound=True)
        assert command[command.index("-af") + 1].startswith("asetpts=N/SR/TB,aformat=")
        for command in (
            loudness_command("ffmpeg", Path("theme.mkv"), None, 2, None, sound=True),
            loudness_command("ffmpeg", Path("film.mkv"), 1, 2, 10.0),
        ):
            assert command[command.index("-af") + 1].startswith("aformat=")

    def test_the_first_audio_stream_is_asked_by_its_place(self) -> None:
        command = loudness_command("ffmpeg", Path("a.wav"), None, 2, 10.0)
        assert command[command.index("-map") + 1] == "0:a:0"

    def test_the_truehd_of_a_core_is_read_to_nothing_beside_it(self) -> None:
        """The AC-3 core of a Blu-ray is read with its TrueHD, which ffmpeg may need to give it."""
        command = loudness_command("ffmpeg", Path("disc.m2ts"), 3, 6, 10.0, companion=2)
        assert command[command.index("-i") + 2 :][:10] == [
            "-map", "0:2", "-c", "copy", "-t", "10.000", "-f", "null", "-", "-map",
        ]  # fmt: skip
        assert command[-3:] == ["-f", "null", "-"] and command.count("-t") == 2

    @pytest.mark.parametrize("duration_s", [None, 0, 0.0])
    def test_without_a_duration_the_whole_stream_is_read(self, duration_s: float | None) -> None:
        assert "-t" not in loudness_command("ffmpeg", Path("a.wav"), 1, 2, duration_s)

    @pytest.mark.parametrize(("channels", "layout"), [(1, "mono"), (2, "stereo"), (6, "5.1")])
    def test_the_layout_is_the_one_that_is_written(self, channels: int, layout: str) -> None:
        """``-ac`` comes after the filters: it cannot be what brings the sound to its layout."""
        command = loudness_command("ffmpeg", Path("a.wav"), 1, channels, 10.0)
        assert meter_layout(channels) == layout
        assert command[command.index("-af") + 1].startswith(f"aformat=channel_layouts={layout},")
        assert "-ac" not in command

    @pytest.mark.parametrize("channels", [0, 3, 4, 5, 7, 8])
    def test_no_other_count_of_channels_is_written(self, channels: int) -> None:
        with pytest.raises(ValueError, match=str(channels)):
            loudness_command("ffmpeg", Path("a.wav"), 1, channels, 10.0)

    def test_the_true_peak_is_asked_for_and_the_log_is_not_filled(self) -> None:
        command = loudness_command("ffmpeg", Path("a.wav"), 1, 2, 10.0)
        meter = command[command.index("-af") + 1].split(",")[-1]
        assert meter == "ebur128=peak=true:framelog=quiet"

    def test_a_path_with_spaces_and_accents_is_one_argument(self) -> None:
        command = loudness_command("ffmpeg", Path("Mes vidéos") / "été 2024.mkv", 1, 2, 5.0)
        assert command[command.index("-i") + 1] == str(Path("Mes vidéos") / "été 2024.mkv")


class TestMeasuring:
    def test_the_measure_of_the_summary_is_returned(self, monkeypatch: pytest.MonkeyPatch) -> None:
        run = FakeRun(monkeypatch, REAL_LOG)
        assert measure() == Loudness(-35.1, -21.7, 1.1)
        (call,) = run.calls
        assert call["command"] == loudness_command("ffmpeg", Path("film.mkv"), 1, 2, 20.0)

    def test_the_summary_is_the_sinks_and_what_it_left_is_what_a_failure_quotes(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A decoder that failed would have the summary pushed to the end of the log, in front of
        its messages: the lines of the summary must not take their place in the tail.
        """
        run = FakeRun(monkeypatch, REAL_LOG)
        measure()
        markers = ("Summary", "LUFS", "dBFS", "LRA", "Integrated loudness", "Loudness range")
        assert not [line for line in run.left if any(marker in line for marker in markers)]
        assert not [line for line in run.left if "True peak" in line or "Threshold" in line]
        assert any("Stream mapping" in line for line in run.left)

    def test_the_progress_and_the_cancellation_are_handed_over(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        run = FakeRun(monkeypatch, REAL_LOG)

        def seen(fraction: float) -> None:
            raise AssertionError(fraction)

        def stop() -> bool:
            return False

        measure(on_fraction=seen, cancel=stop)
        (call,) = run.calls
        assert call["on_fraction"] is seen and call["cancel"] is stop
        assert call["duration_s"] == 20.0

    @pytest.mark.parametrize("duration_s", [None, 0.0])
    def test_a_length_that_is_not_known_gives_no_fraction(
        self, monkeypatch: pytest.MonkeyPatch, duration_s: float | None
    ) -> None:
        run = FakeRun(monkeypatch, REAL_LOG)
        measure(duration_s=duration_s)
        assert run.calls[0]["duration_s"] == 0.0 and "-t" not in run.calls[0]["command"]

    def test_a_cancellation_goes_through(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeRun(monkeypatch, REAL_LOG, raises=OperationCancelled())
        with pytest.raises(OperationCancelled):
            measure()

    def test_silence_is_a_measure_that_cannot_be_used(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeRun(monkeypatch, HEAD + summary("-70.0", "0.0", "-inf") + TAIL)
        measured = measure()
        assert not measured.measurable and measured.true_peak == -math.inf

    def test_no_summary_is_an_error_that_quotes_the_end_of_the_log(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        log = "\n".join([*(f"decoder says {n}" for n in range(1000)), "the last line"])
        FakeRun(monkeypatch, log)
        with pytest.raises(LoudnessError, match="aucune mesure") as error:
            measure()
        text = str(error.value)
        assert "the last line" in text and "decoder says 995" in text
        assert "decoder says 994" not in text  # six lines, not the log

    def test_an_empty_log_says_it_had_no_message(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeRun(monkeypatch, "")
        with pytest.raises(LoudnessError, match="aucun message"):
            measure()

    def test_several_summaries_are_an_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        FakeRun(monkeypatch, HEAD + summary() + summary(i="-10.0") + TAIL)
        with pytest.raises(LoudnessError, match="change de format"):
            measure()

    def test_a_filter_that_ffmpeg_lacks_is_a_backend_that_is_missing(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        FakeRun(
            monkeypatch,
            raises=FfmpegError(
                "ffmpeg s'est arrêté en erreur (code 8) : [AVFilterGraph @ 0x55d0c8a8] "
                "No such filter: 'ebur128' | Error opening filters!"
            ),
        )
        with pytest.raises(BackendUnavailableError, match="ebur128"):
            measure()

    def test_a_stream_that_cannot_be_read_is_an_error_of_the_measure(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        failure = FfmpegError(
            "ffmpeg s'est arrêté en erreur (code 1) : Stream map '0:9' matches no streams."
        )
        FakeRun(monkeypatch, raises=failure)
        with pytest.raises(LoudnessError, match="matches no streams") as error:
            measure(stream=9)
        assert error.value.__cause__ is failure

    def test_the_ffmpeg_that_is_asked_for_is_the_one_that_runs(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        run = FakeRun(monkeypatch, REAL_LOG)
        measure(ffmpeg="/opt/ffmpeg/bin/ffmpeg")
        assert run.calls[0]["command"][0] == "/opt/ffmpeg/bin/ffmpeg"

    def test_without_ffmpeg_there_is_nothing_to_run(self, monkeypatch: pytest.MonkeyPatch) -> None:
        run = FakeRun(monkeypatch, REAL_LOG)
        monkeypatch.setattr("shutil.which", lambda name: None)
        with pytest.raises(BackendUnavailableError, match="ffmpeg"):
            measure(ffmpeg=None)
        assert run.calls == []


# --------------------------------------------------------------------------- #
# With the real ffmpeg
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def sounds(tmp_path_factory: pytest.TempPathFactory) -> Callable[..., Path]:
    """``sounds(name, seconds=3, volume_db=0, layout="stereo")``: a file of noise (made once per
    test session) whose level is the one of ``volume_db``: two of them differ by the difference.
    """
    folder = tmp_path_factory.mktemp("sounds")
    made: dict[tuple[str, float, float], Path] = {}

    def make(
        name: str, seconds: float = 3.0, volume_db: float = 0.0, layout: str = "stereo"
    ) -> Path:
        key = (f"{name}-{layout}", seconds, volume_db)
        if key not in made:
            path = folder / f"{len(made)}.wav"
            filters = f"volume={volume_db}dB"
            if layout == "5.1":
                filters = "pan=5.1|FL=c0|FR=c0|FC=c0|LFE=c0|BL=c0|BR=c0," + filters
            elif layout == "stereo":
                filters = "pan=stereo|FL=c0|FR=c0," + filters
            subprocess.run(
                [
                    "ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"anoisesrc=d={seconds}:c=pink:r=48000:a=0.5:seed=7",
                    "-af", filters, "-c:a", "pcm_f32le", str(path),
                ],
                check=True, timeout=60,
            )  # fmt: skip
            made[key] = path
        return made[key]

    return make


@pytest.mark.usefixtures("real_ffmpeg")
class TestWithTheRealFfmpeg:
    """Relative assertions only: what ffmpeg says of a level depends on its build."""

    def test_two_sounds_ten_decibels_apart_are_measured_ten_apart(
        self, sounds: Callable[..., Path]
    ) -> None:
        loud = measure_loudness(sounds("n", volume_db=-6), stream=0, channels=2, duration_s=3)
        quiet = measure_loudness(sounds("n", volume_db=-16), stream=0, channels=2, duration_s=3)
        assert loud.measurable and quiet.measurable
        assert loud.integrated - quiet.integrated == pytest.approx(10.0, abs=0.3)
        assert loud.true_peak - quiet.true_peak == pytest.approx(10.0, abs=0.3)
        assert loud.true_peak > loud.integrated  # the peak of a noise is above its average

    def test_the_first_stream_is_the_one_without_a_number(
        self, sounds: Callable[..., Path]
    ) -> None:
        path = sounds("n", volume_db=-10)
        named = measure_loudness(path, stream=0, channels=2, duration_s=3)
        assert measure_loudness(path, stream=None, channels=2, duration_s=3) == named

    def test_a_sound_is_measured_in_the_layout_it_will_be_written_in(
        self, sounds: Callable[..., Path]
    ) -> None:
        stereo = sounds("n", volume_db=-10)
        for channels in (1, 2, 6):
            assert measure_loudness(stereo, stream=0, channels=channels, duration_s=3).measurable
        surround = sounds("n", volume_db=-10, layout="5.1")
        as_5_1 = measure_loudness(surround, stream=0, channels=6, duration_s=3)
        as_stereo = measure_loudness(surround, stream=0, channels=2, duration_s=3)
        assert as_5_1.measurable and as_stereo.measurable
        assert as_5_1 != as_stereo  # not the same sound once the channels are mixed

    def test_a_sound_shorter_than_a_block_of_the_meter_is_not_measurable(
        self, sounds: Callable[..., Path]
    ) -> None:
        short = measure_loudness(sounds("short", seconds=0.3), stream=0, channels=2, duration_s=1)
        assert not short.measurable

    def test_silence_is_not_measurable(self, tmp_path: Path) -> None:
        silent = tmp_path / "silence.wav"
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "lavfi",
                "-i", "anullsrc=r=48000:cl=stereo", "-t", "3", str(silent),
            ],
            check=True, timeout=60,
        )  # fmt: skip
        assert not measure_loudness(silent, stream=0, channels=2, duration_s=3).measurable

    def test_a_stream_that_is_not_there_is_an_error_of_the_measure(
        self, sounds: Callable[..., Path]
    ) -> None:
        with pytest.raises(LoudnessError, match="matches no streams"):
            measure_loudness(sounds("n"), stream=7, channels=2, duration_s=3)

    def test_a_file_that_is_not_there_is_an_error_of_the_measure(self, tmp_path: Path) -> None:
        with pytest.raises(LoudnessError, match="No such file"):
            measure_loudness(tmp_path / "gone.wav", stream=0, channels=2, duration_s=3)

    def test_the_duration_bounds_what_is_measured(self, tmp_path: Path) -> None:
        """A first half that is quiet and a second that is loud: the first 2 s are the quiet one,
        and the whole is the loud one (the meter leaves out what is far below the rest).
        """
        path = tmp_path / "halves.wav"
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i",
                "anoisesrc=d=2:c=pink:r=48000:a=0.5:seed=3,volume=-20dB", "-f", "lavfi", "-i",
                "anoisesrc=d=2:c=pink:r=48000:a=0.5:seed=3",
                "-filter_complex", "[0][1]concat=n=2:v=0:a=1,pan=stereo|FL=c0|FR=c0",
                "-c:a", "pcm_f32le", str(path),
            ],
            check=True, timeout=60,
        )  # fmt: skip
        first = measure_loudness(path, stream=0, channels=2, duration_s=2)
        whole = measure_loudness(path, stream=0, channels=2, duration_s=0)
        assert whole.integrated > first.integrated + 10.0
