"""The sound file of the clip of a menu with a chosen length or fades (since 2.8.0, issue #45),
made by the real ffmpeg: its length to the sample, and the level of its first and last 100 ms.
"""

from __future__ import annotations

import math
import shutil
import subprocess
import sys
from array import array
from pathlib import Path

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import MenuPlan
from bdstyler.tasks import TaskContext

FFMPEG = shutil.which("ffmpeg")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and shutil.which("ffprobe")), reason="ffmpeg required"),
]


def tone(path: Path, seconds: float = 3.0, channels: int = 2) -> Path:
    assert FFMPEG is not None
    source = f"sine=frequency=660:sample_rate=48000:duration={seconds}"
    command = [FFMPEG, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", source]
    done = subprocess.run(
        [*command, "-ac", str(channels), str(path)], capture_output=True, timeout=60
    )
    if done.returncode != 0:
        pytest.skip(f"this ffmpeg writes no {path.suffix}")
    return path


def decoded(path: Path) -> array[float]:
    """The sound of ``path``, 48 kHz, its first channel."""
    assert FFMPEG is not None
    command = [FFMPEG, "-hide_banner", "-v", "error", "-i", str(path), "-map", "0:a:0"]
    command += ["-af", "pan=mono|c0=c0", "-ar", "48000", "-f", "f32le", "-"]
    done = subprocess.run(command, capture_output=True, check=True, timeout=60)
    samples = array("f")
    samples.frombytes(done.stdout)
    if sys.byteorder == "big":
        samples.byteswap()
    return samples


def level(samples: array[float]) -> float:
    return math.sqrt(sum(sample * sample for sample in samples) / len(samples))


def sound_file(tmp_path: Path, music: Path, **menu: float | None) -> Path:
    plan = MenuPlan(
        number=1,
        slug="m1",
        source_id="m",
        name="Menu",
        width=1920,
        height=1080,
        background="bg.png",
        default_button="b",
        buttons=(),
        music=music,
        **{"music_s": 3.0, **menu},  # type: ignore[arg-type]
    )
    work = tmp_path / "work"
    work.mkdir()
    assert FFMPEG is not None
    return BdmvkitWriter()._looped_music(FFMPEG, plan, music, work, TaskContext())


@pytest.mark.parametrize(
    ("fade_in", "fade_out"),
    [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)],
    ids=["no fade", "fade-in only", "fade-out only"],
)
@pytest.mark.parametrize("chosen", [True, False], ids=["chosen length", "automatic length"])
def test_the_fades_are_heard_once_at_the_ends_of_the_clip(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    chosen: bool,
    fade_in: float,
    fade_out: float,
) -> None:
    monkeypatch.setattr(bdmvkit_writer, "MUSIC_AT_LEAST_S", 7.0)  # 3 plays, not 100
    music = tone(tmp_path / "theme.wav")
    length = 8.0 if chosen else None
    seconds = 8.0 if chosen else 9.0
    full = level(decoded(music))
    made = sound_file(tmp_path, music, length_s=length, fade_in_s=fade_in, fade_out_s=fade_out)
    samples = decoded(made)
    assert len(samples) == round(seconds * 48000)
    first, last = level(samples[:4800]) / full, level(samples[-4800:]) / full
    # a fade of 1 s, linear: the first 100 ms of a fade-in have a tenth of the gain at most
    assert first < 0.1 if fade_in else first == pytest.approx(1, abs=0.05), first
    assert last < 0.1 if fade_out else last == pytest.approx(1, abs=0.05), last
    # at each repetition of the file and in the middle, the music as it is
    for start in (1.0, 2.95, 5.95, seconds - 1.5):
        middle = samples[round(start * 48000) : round(start * 48000) + 4800]
        assert level(middle) / full == pytest.approx(1, abs=0.05), start


def test_a_format_changed_in_the_middle_keeps_one_fade_at_each_end(tmp_path: Path) -> None:
    """Raw AAC, stereo then mono: ffmpeg starts its filters again at each change, which made the
    fade-in play again there and no fade-out."""
    stereo = tone(tmp_path / "stereo.aac")
    mono = tone(tmp_path / "mono.aac", channels=1)
    music = tmp_path / "theme.aac"
    music.write_bytes(stereo.read_bytes() + mono.read_bytes())
    full = level(decoded(stereo)[4800:-4800])
    made = sound_file(tmp_path, music, music_s=6.0, length_s=20.0, fade_in_s=1.0, fade_out_s=1.0)
    samples = decoded(made)
    assert len(samples) == 20 * 48000
    assert level(samples[:4800]) / full < 0.1 and level(samples[-4800:]) / full < 0.1
    for start in (1.5, 3.2, 6.3, 12.4, 18.4):  # just after the changes of format
        middle = samples[round(start * 48000) : round(start * 48000) + 4800]
        assert level(middle) / full == pytest.approx(1, abs=0.1), start


@pytest.mark.parametrize("extension", ["wma", "aac", "mp3", "opus"])
def test_a_chosen_length_is_reached_to_the_sample_whatever_the_format(
    tmp_path: Path, extension: str
) -> None:
    """Looped, a WMA file leaves a gap of 92 ms between its times at each repetition: without the
    times counted again from the samples, ``-t`` cut a 20 s clip short of 450 ms."""
    music = tone(tmp_path / f"theme.{extension}", seconds=4.0)
    made = sound_file(tmp_path, music, music_s=4.0, length_s=20.0)
    assert len(decoded(made)) == 20 * 48000
