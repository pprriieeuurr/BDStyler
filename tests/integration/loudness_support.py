"""What the tests of the loudness of a written disc share: movies whose sound is at a level that
is known, and the meter that reads it back from the clips of the disc.

The meter is a judge: it makes its own ffmpeg call (``ebur128``, the meter of EBU R128) and reads
the summary with a pattern of its own, so that it shares no code with the writer's
(``bdstyler.encoders.loudness``). A level is in LUFS, a peak in dBFS (true peak), a range in LU.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from .audio_keep_support import distinct_channels
from .qualification_tools_support import run_ffmpeg

#: One number of the summary that ``ebur128`` prints when the stream ends (``I:  -23.0 LUFS``,
#: ``LRA:  4.1 LU``, ``Peak:  -9.8 dBFS``), "-inf" for what is silent.
_NUMBER = r"(-?\d+(?:\.\d+)?|-?inf)"
_INTEGRATED = re.compile(rf"^\s*I:\s+{_NUMBER} LUFS", re.MULTILINE)
_RANGE = re.compile(rf"^\s*LRA:\s+{_NUMBER} LU", re.MULTILINE)
_PEAK = re.compile(rf"^\s*Peak:\s+{_NUMBER} dBFS", re.MULTILINE)
#: A sound that is silent or shorter than 400 ms reads as this: the floor of the meter's gate.
FLOOR = -70.0
#: The level (LUFS) that a disc with the loudness set brings every sound it encodes to, written out
#: here and not read from the writer, and how far a written clip may be from it (the AC-3 encoder
#: adds a few tenths of a LU, the meter's own reading is about 0.1 LU).
TARGET = -23.0
TOLERANCE = 1.0
#: The three tones (Hz) that make each channel of a stereo track, left then right, and their share
#: of full scale.
_TONES = (("220", "555", "1500"), ("277", "700", "1900"))
_AMPLITUDES = ("0.4", "0.3", "0.2")


class Reading(NamedTuple):
    """What the meter reads in a sound."""

    integrated: float
    lra: float
    peak: float


def meter(path: Path, stream: str = "0:a:0", window: tuple[float, float] | None = None) -> Reading:
    """The loudness of ``stream`` of ``path`` (an ffmpeg stream specifier: ``0:a:1``, or
    ``0:#0x1100`` for the sound on that PID of a clip of the disc), as it is decoded, all channels
    counted as EBU R128 counts them; ``window``: only the seconds from ``start`` for ``length``.
    """
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    cut = [] if window is None else ["-ss", str(window[0]), "-t", str(window[1])]
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "info", *cut, "-i", str(path), "-map", stream,
        "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, timeout=600, check=False)
    assert done.returncode == 0, done.stderr[-1500:]
    summary = done.stderr.rpartition("Summary:")[2]
    assert summary, done.stderr[-1500:]
    found = [pattern.search(summary) for pattern in (_INTEGRATED, _RANGE, _PEAK)]
    assert all(found), summary
    return Reading(*(float(match.group(1)) for match in found if match))


def level(path: Path, stream: str = "0:a:0") -> float:
    """The integrated loudness (LUFS) of ``stream`` of ``path``."""
    return meter(path, stream).integrated


def at_the_level(reading: Reading) -> bool:
    """Within the tolerance of the target, the true peak well below the clipping."""
    return abs(reading.integrated - TARGET) <= TOLERANCE and reading.peak < -1.0


class Track(NamedTuple):
    """A sound track of a movie made by :func:`make_movie`: its level (``None``: digital
    silence), arrangement of channels, coding, rate (as ffmpeg's ``-b:a`` says it; ``None``: the
    encoder's own), and how long it lasts (``None``: as long as the movie, else the start of its
    sound is cut to that length). ``options``: more arguments for its encoder (``{n}``: its number).
    ``bursts``: a stereo sound of one quiet tone for each channel, and a burst of 3 ms (a 1 kHz tone
    of that share of full scale) each second: its peaks stand far above its level.
    """

    lufs: float | None
    layout: str = "stereo"  # "stereo" or "5.1"
    codec: str = "ac3"
    bit_rate: str | None = "384k"
    language: str = "fra"
    seconds: float | None = None
    options: tuple[str, ...] = ()
    bursts: float | None = None


def _signal(path: Path, track: Track, seconds: float) -> Path:
    """Its sound, 32-bit float at 48 kHz, at the level that ``ffmpeg`` gives the tones (not yet the
    one asked for): three tones for each channel of a stereo track, one tone for each of a 5.1.
    """
    if track.lufs is None:
        source = ["-f", "lavfi", "-i", f"anullsrc=r=48000:cl={track.layout}:d={seconds}"]
    elif track.layout == "5.1":
        source = distinct_channels(seconds)
    else:
        burst = (
            "" if track.bursts is None else f"+{track.bursts}*lt(mod(t,1),0.003)*sin(2*PI*1000*t)"
        )
        amplitudes = _AMPLITUDES if track.bursts is None else ("0.02",)
        waves = "|".join(
            "+".join(f"{a}*sin(2*PI*{hz}*t)" for a, hz in zip(amplitudes, tones, strict=False))
            + burst
            for tones in _TONES
        )
        source = ["-f", "lavfi", "-i", f"aevalsrc='{waves}':s=48000:d={seconds}:c=stereo"]
    run_ffmpeg(*source, "-c:a", "pcm_f32le", path)
    return path


def make_movie(path: Path, tracks: list[Track], *, seconds: int = 10) -> Path:
    """A movie of ``seconds`` seconds (a flat picture, 640×360, 23.976 a second) in Matroska with
    one sound track for each of ``tracks``, written at its level: the sound is made, read by the
    meter, and scaled by what is missing, before it is coded. The level of what is in the file is
    a few tenths of a LU away (the coding), so the tests read it back with :func:`meter`.
    """
    scaled: list[str] = []
    inputs: list[str | Path] = []
    for number, track in enumerate(tracks):
        wave = _signal(path.with_name(f"{path.stem}-{number}.wav"), track, seconds)
        inputs += ["-i", wave]
        gain = 0.0 if track.lufs is None else track.lufs - level(wave)
        cut = "" if track.seconds is None else f",atrim=end={track.seconds}"
        scaled += [f"-filter:a:{number}", f"volume={gain:.3f}dB{cut}"]
    coding: list[str] = []
    for number, track in enumerate(tracks):
        rate = [] if track.bit_rate is None else [f"-b:a:{number}", track.bit_rate]
        coding += [
            f"-c:a:{number}", track.codec, *rate, *(o.format(n=number) for o in track.options),
            f"-metadata:s:a:{number}", f"language={track.language}",
        ]  # fmt: skip
    maps = [item for number in range(len(tracks)) for item in ("-map", f"{number + 1}:a")]
    run_ffmpeg(
        "-f", "lavfi", "-i", f"color=c=0x203040:size=640x360:rate=24000/1001:duration={seconds}",
        *inputs, "-map", "0:v", *maps, "-c:v", "libx264", "-preset", "ultrafast",
        *scaled, *coding, path,
    )  # fmt: skip
    for number in range(len(tracks)):
        path.with_name(f"{path.stem}-{number}.wav").unlink()
    return path


def make_music(path: Path, lufs: float, *, seconds: int = 20) -> Path:
    """A sound file (16-bit WAV) of ``seconds`` seconds at ``lufs``: the music of a menu."""
    wave = _signal(path.with_name(f"{path.stem}-float.wav"), Track(lufs), seconds)
    run_ffmpeg("-i", wave, "-af", f"volume={lufs - level(wave):.3f}dB", "-c:a", "pcm_s16le", path)
    wave.unlink()
    return path


def silences(path: Path, stream: str = "0:a:0") -> list[float]:
    """When each silence of ``stream`` of ``path`` begins (s): a level under -60 dBFS for 0.5 s."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "info", "-i", str(path), "-map", stream,
        "-af", "silencedetect=noise=-60dB:d=0.5", "-f", "null", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, timeout=600, check=False)
    assert done.returncode == 0, done.stderr[-1500:]
    return [float(start) for start in re.findall(r"silence_start: (-?\d+(?:\.\d+)?)", done.stderr)]


@dataclass(frozen=True)
class Clip:
    """A clip of a written disc: ``stream`` says the sound on the track ``number`` (from 0)."""

    path: Path

    @staticmethod
    def stream(number: int) -> str:
        return f"0:#0x{0x1100 + number:04x}"

    def level(self, number: int = 0, window: tuple[float, float] | None = None) -> Reading:
        """What the meter reads in sound ``number`` of the clip (all of it, or ``window``)."""
        return meter(self.path, self.stream(number), window)


def written_clips(disc: Path) -> list[Clip]:
    """The clips of the disc in ``disc``, in the order of their numbers."""
    return [Clip(path) for path in sorted((disc / "BDMV" / "STREAM").glob("*.m2ts"))]
