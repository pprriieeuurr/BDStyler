"""A TrueHD kept, written for real (real ffmpeg, x264 and ``bdmvkit``, the draft preset): copied bit
for bit with the AC-3 core that BDStyler makes from it on its PID, declared by the three files of
the disc; and read again from that disc, whose TrueHD and core are on one PID as on a Blu-ray.

The disc was not compared with one of a studio, and no player has been tried: a kept TrueHD is
EXPERIMENTAL.
"""

from __future__ import annotations

import array
import json
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.pes_check import unbounded_pes
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core.tracks import with_audio_mode
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media, truehd_cores
from bdstyler.encoders.loudness import measure_loudness
from bdstyler.models import AudioMode, Project, Title, TrackSelection

from .audio_keep_support import ffmpeg_with
from .interlace_support import disc_of

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

#: A click of 1 ms at 1.0 s.
CLICK = "if(between(t,1.0,1.001),0.8,0)"
CLICK_SAMPLE = 48_000


@pytest.fixture(scope="module")
def ffmpeg() -> str:
    return ffmpeg_with("truehd")


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("truehd")


def run(*command: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(command, check=True, capture_output=True, timeout=180)


@pytest.fixture(scope="module")
def film(ffmpeg: str, folder: Path) -> Path:
    """A 3 s movie: an AC-3 5.1, a TrueHD 5.1 whose channels click at 1 s, a TrueHD stereo at
    96 kHz.
    """
    path = folder / "film.mkv"
    clicks = f"aevalsrc='{'|'.join([CLICK] * 6)}':s=48000:d=3:c=5.1(side)"
    run(
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=24000/1001:duration=3",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=3",
        "-f", "lavfi", "-i", clicks,
        "-f", "lavfi", "-i", "sine=frequency=800:sample_rate=96000:duration=3",
        "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:a",
        "-c:v", "libx264", "-preset", "ultrafast",
        "-filter:a:0", "pan=5.1|c0=c0|c1=c0|c2=c0|c3=c0|c4=c0|c5=c0", "-c:a:0", "ac3",
        "-b:a:0", "448k", "-c:a:1", "truehd", "-strict", "-2",
        "-filter:a:2", "pan=stereo|c0=c0|c1=c0", "-c:a:2", "truehd",
        "-metadata:s:a:0", "language=fre", "-metadata:s:a:1", "language=eng",
        "-metadata:s:a:2", "language=ger", str(path),
    )  # fmt: skip
    return path


def written(root: Path, source: Path, kept: str, only: int | None = None) -> DiscPlan:
    """The disc of ``source``, its tracks of the codec ``kept`` kept, and its track ``only``
    alone if it is said (by position).
    """
    media = probe_media(source)
    tracks = [
        TrackSelection(stream_index=a.index, language=a.language, enabled=only in (None, number))
        for number, a in enumerate(media.audio)
    ]
    for audio in media.audio:
        if audio.codec == kept:
            tracks = with_audio_mode(tracks, audio.index, AudioMode.KEEP)
    project = Project.new("TrueHD")
    project.add_title(Title(name="Film", source_path=source, media=media, audio_tracks=tracks))
    plan = disc_of(project)
    BdmvkitWriter().write(plan, root / "images", root / "disc", options=WriteOptions(draft=True))
    return plan


def clip_of(root: Path) -> Path:
    return root / "disc" / "BDMV" / "STREAM" / "00001.m2ts"


@pytest.fixture(scope="module")
def first(folder: Path, film: Path) -> tuple[DiscPlan, Path]:
    root = folder / "first"
    return written(root, film, "truehd"), root


@pytest.fixture(scope="module")
def second(folder: Path, first: tuple[DiscPlan, Path]) -> tuple[DiscPlan, Path]:
    """The disc made from the clip of the first one: its TrueHD have their cores on their PIDs."""
    root = folder / "second"
    return written(root, clip_of(first[1]), "truehd"), root


@pytest.fixture(scope="module")
def alone(ffmpeg: str, folder: Path) -> Path:
    """The clip of the disc of a movie whose only sound is a TrueHD: its core, read alone, comes
    out empty with ffmpeg 9.0.2.
    """
    film = folder / "alone.mkv"
    clicks = f"aevalsrc='{'|'.join([CLICK] * 6)}':s=48000:d=3:c=5.1(side)"
    run(
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24000/1001:duration=3",
        "-f", "lavfi", "-i", clicks, "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "truehd", "-strict", "-2", str(film),
    )  # fmt: skip
    root = folder / "alone"
    written(root, film, "truehd")
    return clip_of(root)


def streams(clip: Path) -> list[tuple[str, int | None, str]]:
    """(codec, channels, PID) of each stream of a clip, as ffprobe reads them."""
    found = run("ffprobe", "-v", "error", "-show_streams", "-of", "json", str(clip)).stdout
    return [(s["codec_name"], s.get("channels"), s["id"]) for s in json.loads(found)["streams"]]


def headers(clip: Path, pid: int) -> set[tuple[int, int]]:
    """The (stream_id, stream_id_extension) of the PES of ``pid``, by a reader that shares nothing
    with ffmpeg's.
    """
    data = clip.read_bytes()
    assert len(data) % 6144 == 0  # aligned units: libbluray drops what follows the last one
    found = set()
    for at in range(0, len(data), 192):
        packet = data[at + 4 : at + 192]
        assert packet[0] == 0x47
        if (packet[1] & 0x1F) << 8 | packet[2] != pid or not packet[1] & 0x40:
            continue
        pes = packet[4 + (1 + packet[4] if packet[3] & 0x20 else 0) :]
        assert pes[:3] == b"\x00\x00\x01" and pes[7] & 0x01, pes[:16].hex()
        found.add((pes[3], pes[9 + pes[8] - 1]))
    return found


def samples(clip: Path, track: int, beside: int | None = None) -> array.array[int]:
    """The first channel of the sound track number ``track`` of ``clip``, decoded to 16 bits;
    ``beside``: the TrueHD that ffmpeg must read to get the core.
    """
    command = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip)]
    if beside is not None:
        command += ["-map", f"0:a:{beside}", "-c", "copy", "-f", "null", "-"]
    command += ["-map", f"0:a:{track}", "-ac", "2", "-f", "s16le", "-"]
    return array.array("h", run(*command).stdout)[0::2]


def click_at(sound: array.array[int]) -> int:
    return next(number for number, value in enumerate(sound) if abs(value) > 3000)


def sounds_ok(plan: DiscPlan, root: Path) -> list[semantics.Check]:
    judged = semantics.check_disc(expectations_from_plan(plan), bdparse.read_disc(root / "disc"))
    assert semantics.failures(judged) == []
    return [check for check in judged if ": sound tracks (" in check.text]


class TestADiscThatKeepsTrueHd:
    def test_the_plan_copies_the_truehd(self, first: tuple[DiscPlan, Path]) -> None:
        plan, _ = first
        assert [(a.codec, a.copy, a.channels, a.sample_rate) for a in plan.titles[0].audio] == [
            ("ac3", True, 6, 48_000),
            ("truehd", True, 6, 48_000),
            ("truehd", True, 2, 96_000),
        ]

    def test_each_truehd_has_its_core_on_its_pid(self, first: tuple[DiscPlan, Path]) -> None:
        clip = clip_of(first[1])
        assert streams(clip)[1:] == [
            ("ac3", 6, "0x1100"),
            ("truehd", 6, "0x1101"),
            ("ac3", 6, "0x1101"),
            ("truehd", 2, "0x1102"),
            ("ac3", 2, "0x1102"),
        ]
        # stream_id 0xFD, extension 0x72 for the TrueHD and 0x76 for its core
        assert headers(clip, 0x1101) == headers(clip, 0x1102) == {(0xFD, 0x72), (0xFD, 0x76)}
        assert unbounded_pes(clip) == []

    def test_the_truehd_is_copied_bit_for_bit(
        self, film: Path, first: tuple[DiscPlan, Path], tmp_path: Path
    ) -> None:
        for number in (1, 2):
            sources = []
            for source in (film, clip_of(first[1])):
                out = tmp_path / f"{source.stem}{number}.thd"
                index = (
                    probe_media(source).audio[number if source == film else 2 * number - 1].index
                )
                run("ffmpeg", "-v", "error", "-y", "-i", str(source), "-map", f"0:{index}",
                    "-c", "copy", "-f", "truehd", str(out))  # fmt: skip
                sources.append(out.read_bytes())
            assert sources[1] and sources[0].startswith(sources[1])
            assert len(sources[1]) > len(sources[0]) * 0.95

    def test_the_core_starts_with_its_truehd(self, first: tuple[DiscPlan, Path]) -> None:
        clip = clip_of(first[1])
        truehd, core = samples(clip, 1), samples(clip, 2, beside=1)
        assert click_at(truehd) == click_at(core) == CLICK_SAMPLE

    def test_the_three_files_declare_it_and_the_size_announced_holds_it(
        self, first: tuple[DiscPlan, Path]
    ) -> None:
        plan, root = first
        assert len(sounds_ok(plan, root)) == 3  # MPLS, CLPI, PMT
        real = sum(f.stat().st_size for f in (root / "disc").rglob("*") if f.is_file())
        bound = BdmvkitWriter().size_bound(plan)
        assert bound is not None and bound >= real


class TestFromABluRay:
    """A TrueHD and its core on one PID, as on a Blu-ray: here, those of the first disc."""

    def test_the_cores_are_known_to_their_truehd(self, first: tuple[DiscPlan, Path]) -> None:
        clip = clip_of(first[1])
        media = probe_media(clip)
        assert [a.codec for a in media.audio] == ["ac3", "truehd", "ac3", "truehd", "ac3"]
        cores = truehd_cores(clip, media)
        assert cores == {media.audio[2].index: media.audio[1].index,
                         media.audio[4].index: media.audio[3].index}  # fmt: skip

    def test_it_is_written_again_as_it_is(self, second: tuple[DiscPlan, Path]) -> None:
        plan, root = second
        clip = clip_of(root)
        assert [codec for codec, _, _ in streams(clip)[1:]] == [
            "ac3",
            "truehd",
            "ac3",
            "ac3",  # the cores of the source, as tracks of their own
            "truehd",
            "ac3",
            "ac3",
        ]
        assert headers(clip, 0x1101) == headers(clip, 0x1103) == {(0xFD, 0x72), (0xFD, 0x76)}
        sounds_ok(plan, root)
        # each core taken as a track is the one of the source, not a silence
        assert click_at(samples(clip, 3)) == CLICK_SAMPLE

    def test_the_loudness_of_a_core_is_measured(self, alone: Path) -> None:
        """Read alone, this core gives nothing, which measures as silence (-70 LUFS)."""
        media = probe_media(alone)
        core, truehd = next(iter(truehd_cores(alone, media).items()))
        measured = measure_loudness(
            alone, stream=core, channels=6, duration_s=None, companion=truehd
        )
        assert measured.integrated > -60

    def test_a_core_taken_alone_has_its_sound(
        self, folder: Path, first: tuple[DiscPlan, Path]
    ) -> None:
        """The core of a Blu-ray stream taken as the only track of a title has its sound."""
        root = folder / "core-alone"
        plan = written(root, clip_of(first[1]), "none", only=2)
        assert [(a.codec, a.copy) for a in plan.titles[0].audio] == [("ac3", True)]
        clip = clip_of(root)
        assert streams(clip)[1:] == [("ac3", 6, "0x1100")]
        assert click_at(samples(clip, 0)) == CLICK_SAMPLE
