"""The length of the music of a menu (since 2.8.0): the one it decodes to, not the one the header
of its file says, which can be off by minutes (a raw AAC file, an MP3 of variable rate without a
Xing header, a video used as a music).

ffmpeg and ``bdmvkit`` are simulated (``fake_kit``); the real ffmpeg and ffprobe measure real
files (skipped if missing).
"""

from __future__ import annotations

import dataclasses
import math
import shutil
import subprocess
from array import array
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan, MenuPlan
from bdstyler.encoders.ffmpeg import FfmpegError
from bdstyler.encoders.ffprobe import probe_sound
from bdstyler.tasks import BackendError, TaskContext

from .test_writer_loudness import calls, levelled
from .writer_support import FakeDisc, FakeLoudness, Prepared, media, option


def with_music(plan: DiscPlan, music: Path, **changes: Any) -> DiscPlan:
    """``plan`` whose first menu has ``music``, its other ``changes`` made."""
    first, *others = plan.menus
    return dataclasses.replace(
        plan, menus=(dataclasses.replace(first, music=music, **changes), *others)
    )


@pytest.fixture(autouse=True)
def _pgs_of_bdmvkit() -> None:
    """The writer cuts the pictures of the menus with the real ``bdmvkit.pgs``: imported before
    ``fake_kit`` takes the place of ``bdmvkit``, or a test run alone does not find it."""
    pytest.importorskip("bdmvkit.pgs")


@pytest.fixture
def music(tmp_path: Path) -> Path:
    path = tmp_path / "theme.mp3"
    path.write_bytes(b"mp3")
    return path


def heard(fake_kit: SimpleNamespace, path: Path, header: float, decoded: float) -> None:
    """``path`` is said to last ``header`` seconds by its header and decodes to ``decoded``."""
    fake_kit.media[path.name] = media(path, seconds=header, audio=(0,), video=None)
    fake_kit.decoded[path.name] = decoded


def written(plan: DiscPlan, prepared: Prepared, work: Path) -> dict[str, Any]:
    """What ``bdmvkit`` is given for the first menu of ``plan``, written into ``work``."""
    BdmvkitWriter().write(plan, prepared.assets, prepared.out, options=WriteOptions(work_dir=work))
    return FakeDisc.instances[-1].menus[0]


def repeats(fake_kit: SimpleNamespace) -> list[dict[str, Any]]:
    return [job for job in fake_kit.encodes if "-stream_loop" in job["command"]]


@pytest.mark.parametrize(
    ("header", "decoded", "loops", "plays"),
    [
        (718.0, 180.0, 1, 360.0),  # a header far longer than the sound: two plays make 5 minutes
        (87.0, 180.0, 1, 360.0),  # far shorter: not the four plays it would have asked
        (0.0, 95.0, 3, 380.0),  # a header without a length
        (150.0, 149.999, 1, 300.0),  # the same to the rounding: as the header says
        (300.6, 300.0, 0, 300.0),  # off by more than half a second: not the file as it is
    ],
)
def test_the_music_is_repeated_by_the_length_it_decodes_to(
    fake_kit: SimpleNamespace,
    prepared: Prepared,
    music: Path,
    tmp_path: Path,
    header: float,
    decoded: float,
    loops: int,
    plays: float,
) -> None:
    heard(fake_kit, music, header, decoded)
    work = tmp_path / "work"
    main = written(with_music(prepared.plan, music), prepared, work)
    looped = work / "menu01-music.flac"
    assert main["music"] == str(looped)
    (repeat,) = repeats(fake_kit)
    assert repeat["out"] == looped
    assert option(repeat["command"], "-stream_loop") == str(loops)
    assert repeat["duration_s"] == pytest.approx(plays)


def test_a_header_off_by_less_than_half_a_second_keeps_the_file_as_it_is(
    fake_kit: SimpleNamespace, prepared: Prepared, music: Path, tmp_path: Path
) -> None:
    heard(fake_kit, music, 400.0, 400.4)
    main = written(with_music(prepared.plan, music), prepared, tmp_path / "w")
    assert main["music"] == str(music)
    assert not repeats(fake_kit)


def test_a_chosen_length_is_filled_by_the_length_it_decodes_to(
    fake_kit: SimpleNamespace, prepared: Prepared, music: Path, tmp_path: Path
) -> None:
    heard(fake_kit, music, 718.0, 180.0)
    main = written(with_music(prepared.plan, music, length_s=600.0), prepared, tmp_path / "w")
    assert main["seconds"] == 600.0
    (repeat,) = repeats(fake_kit)
    assert option(repeat["command"], "-stream_loop") == str(math.ceil(600 / 180) + 1)
    (cut,) = [job for job in fake_kit.encodes if job["out"].name == "menu01-music.flac"]
    assert option(cut["command"], "-t") == "600.000"


def test_the_loudness_is_measured_over_the_length_it_decodes_to(
    fake_kit: SimpleNamespace,
    fake_loudness: FakeLoudness,
    prepared: Prepared,
    music: Path,
    tmp_path: Path,
) -> None:
    heard(fake_kit, music, 718.0, 180.0)
    written(levelled(with_music(prepared.plan, music)), prepared, tmp_path / "w")
    assert calls(fake_loudness)[-1] == ("theme.mp3", None, 2, 180.0)


def test_a_music_that_decodes_to_nothing_is_refused_before_any_encoding(
    fake_kit: SimpleNamespace, prepared: Prepared, music: Path
) -> None:
    heard(fake_kit, music, 180.0, 0.0)
    with pytest.raises(BackendError, match=r"durée de theme\.mp3 inconnue"):
        BdmvkitWriter().write(with_music(prepared.plan, music), prepared.assets, prepared.out)
    assert fake_kit.encodes == []


def test_a_music_that_cannot_be_decoded_is_refused_with_the_reason(
    fake_kit: SimpleNamespace,
    prepared: Prepared,
    music: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args: object) -> float:
        raise FfmpegError("Invalid data found when processing input")

    monkeypatch.setattr(BdmvkitWriter, "_decoded_length", fail)
    with pytest.raises(BackendError, match=r"durée de theme\.mp3 inconnue\. Invalid data"):
        BdmvkitWriter().write(with_music(prepared.plan, music), prepared.assets, prepared.out)
    assert fake_kit.encodes == []


def test_the_measure_of_the_musics_takes_the_first_percent_of_the_bar(
    fake_kit: SimpleNamespace,
    prepared: Prepared,
    music: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def decoded(self: BdmvkitWriter, path: Path, header_s: float, context: TaskContext) -> float:
        context.report("Analyse des sources", 0.5)
        return header_s

    monkeypatch.setattr(BdmvkitWriter, "_decoded_length", decoded)
    seen: list[tuple[str, float]] = []
    BdmvkitWriter().write(
        with_music(prepared.plan, music),
        prepared.assets,
        prepared.out,
        progress=lambda message, fraction: seen.append((message, fraction)),
    )
    assert ("Analyse des sources", pytest.approx(0.005)) in seen
    fractions = [fraction for _, fraction in seen]
    assert fractions == sorted(fractions) and fractions[-1] == 1.0


def test_the_measure_reports_its_progress_and_hears_a_cancel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: dict[str, Any] = {}

    def sound_length(source: Path, **kwargs: Any) -> float:
        asked.update(source=source, **kwargs)
        kwargs["on_fraction"](0.25)
        return 12.5

    monkeypatch.setattr(bdmvkit_writer, "sound_length", sound_length)
    seen: list[tuple[str, float]] = []
    context = TaskContext(lambda message, fraction: seen.append((message, fraction)), lambda: False)
    length = BdmvkitWriter()._decoded_length(Path("theme.mp3"), 180.0, context)
    assert length == 12.5 and seen == [("Analyse des sources", 0.25)]
    assert asked["source"] == Path("theme.mp3") and asked["duration_s"] == 180.0
    assert asked["cancel"] is context.cancel


# --------------------------------------------------------------------------- #
# The real ffmpeg and ffprobe
# --------------------------------------------------------------------------- #
FFMPEG = shutil.which("ffmpeg")

integration = pytest.mark.integration
needs_ffmpeg = pytest.mark.skipif(
    FFMPEG is None or shutil.which("ffprobe") is None, reason="ffmpeg and ffprobe required"
)


def _ffmpeg(*arguments: str) -> None:
    assert FFMPEG is not None
    command = [FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", *arguments]
    subprocess.run(command, check=True, capture_output=True, timeout=120)


def _quiet_start(path: Path) -> Path:
    """10 s of a raw AAC file, silent for 2 s then noise: its header says minutes."""
    _ffmpeg(
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=2",
        "-f", "lavfi", "-i", "anoisesrc=r=48000:d=8:amplitude=0.5",
        "-filter_complex",
        "[1:a]aformat=channel_layouts=stereo[n];[0:a][n]concat=n=2:v=0:a=1[a]",
        "-map", "[a]", "-c:a", "aac", "-f", "adts", str(path),
    )  # fmt: skip
    return path


def _video_longer_than_its_sound(path: Path) -> Path:
    _ffmpeg(
        "-f", "lavfi", "-i", "color=c=black:s=64x64:r=25:d=10",
        "-f", "lavfi", "-i", "sine=duration=8", "-c:v", "mpeg4", "-c:a", "aac", str(path),
    )  # fmt: skip
    return path


@integration
@needs_ffmpeg
def test_real_files_are_as_long_as_they_decode(prepared: Prepared, tmp_path: Path) -> None:
    raw = _quiet_start(tmp_path / "quiet.aac")
    video = _video_longer_than_its_sound(tmp_path / "video.mp4")
    wave = tmp_path / "sound.wav"
    _ffmpeg("-f", "lavfi", "-i", "sine=sample_rate=44100:duration=3.001", str(wave))
    first, second = prepared.plan.menus
    third = dataclasses.replace(second, number=3, slug="m3")
    menus: tuple[MenuPlan, ...] = tuple(
        dataclasses.replace(menu, music=path)
        for menu, path in zip((first, second, third), (raw, video, wave), strict=True)
    )
    plan = dataclasses.replace(prepared.plan, menus=menus)
    aac, mp4, wav = BdmvkitWriter()._measured_music(plan, TaskContext()).menus
    assert aac.music_header_s > 60 and aac.music_s == pytest.approx(10.0, abs=0.1)
    assert mp4.music_header_s == pytest.approx(10.0, abs=0.1)
    assert mp4.music_s == pytest.approx(8.0, abs=0.1)
    assert wav.music_s == wav.music_header_s == probe_sound(wave).duration_ms / 1000


@integration
@needs_ffmpeg
def test_a_chosen_length_is_filled_when_the_header_says_too_much(
    prepared: Prepared, tmp_path: Path
) -> None:
    raw = _quiet_start(tmp_path / "quiet.aac")
    plan = with_music(prepared.plan, raw, length_s=60.0)
    menu = BdmvkitWriter()._measured_music(plan, TaskContext()).menus[0]
    assert FFMPEG is not None
    sound = BdmvkitWriter()._looped_music(FFMPEG, menu, raw, tmp_path, TaskContext())
    assert probe_sound(sound).duration_ms == 60_000


def _looped(prepared: Prepared, work: Path, music: Path, **changes: Any) -> Path:
    """The sound file of the clip of a menu with ``music``, made by the real ffmpeg."""
    plan = with_music(prepared.plan, music, **changes)
    menu = BdmvkitWriter()._measured_music(plan, TaskContext()).menus[0]
    assert FFMPEG is not None
    return BdmvkitWriter()._looped_music(FFMPEG, menu, music, work, TaskContext())


def _samples(path: Path) -> array:
    """The sound of ``path``, in 16 bits mono at 48 kHz."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-v", "error", "-nostdin", "-i", str(path),
        "-ac", "1", "-ar", "48000", "-f", "s16le", "-",
    ]  # fmt: skip
    done = subprocess.run(command, check=True, capture_output=True, timeout=120)
    return array("h", done.stdout)


def _peak(samples: array) -> int:
    return max(map(abs, samples), default=0)


@integration
@needs_ffmpeg
def test_a_sound_that_starts_late_is_heard(prepared: Prepared, tmp_path: Path) -> None:
    """A video used as a music, whose sound starts 6 s after its picture."""
    late = tmp_path / "late.mkv"
    _ffmpeg(
        "-f", "lavfi", "-i", "color=c=black:s=64x64:r=25:d=10",
        "-itsoffset", "6", "-f", "lavfi", "-i", "sine=duration=4",
        "-c:v", "mpeg4", "-c:a", "flac", str(late),
    )  # fmt: skip
    sound = _looped(prepared, tmp_path, late, length_s=3.0)
    assert probe_sound(sound).duration_ms == 3_000
    assert _peak(_samples(sound)[-4_800:]) > 1_000


@integration
@needs_ffmpeg
def test_a_short_sound_fills_a_long_length(prepared: Prepared, tmp_path: Path) -> None:
    """A sound of 99.5 ms, played thousands of times: the length is reached and faded out."""
    click = tmp_path / "click.wav"
    _ffmpeg(
        "-f", "lavfi", "-i", "sine=sample_rate=44100", "-af", "atrim=end_sample=4388", str(click)
    )
    sound = _looped(prepared, tmp_path, click, length_s=600.0, fade_out_s=2.0)
    assert probe_sound(sound).duration_ms == 600_000
    samples = _samples(sound)
    assert _peak(samples[-480:]) < _peak(samples[:48_000]) // 20


@integration
@needs_ffmpeg
def test_a_rate_that_flac_cannot_take_is_resampled(prepared: Prepared, tmp_path: Path) -> None:
    """705 600 Hz, what a DSD128 file decodes to."""
    fast = tmp_path / "fast.wav"
    _ffmpeg("-f", "lavfi", "-i", "sine=sample_rate=705600:duration=2", str(fast))
    sound = _looped(prepared, tmp_path, fast, length_s=5.0, fade_in_s=1.0)
    assert probe_sound(sound).duration_ms == 5_000
