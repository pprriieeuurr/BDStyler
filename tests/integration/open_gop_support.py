"""What the tests of a copied video whose key pictures are not all IDR pictures (an open GOP, as
x264 writes one with ``open-gop``) have in common, with the real x264, ffmpeg and ``bdmvkit``: the
films that are made for them, the writer that is spied on, and what is read of the disc it writes.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.h264 import NalType, nal_units
from bdstyler.bdmv.video_copy import scan_video
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.models import FPS_50, Chapter, Project, VideoFormat
from bdstyler.tasks import CancelCheck

from .copy_support import FFMPEG, Copied, bluray_options, encode, write_copy

HD_720 = VideoFormat.HD_720
#: What the examination of the clip finds against a stream that x264 made with its own settings.
PLAIN_REASONS = ("aucun débit de crête ni tampon annoncé (HRD)", "en moins de 4 tranches")
#: x264 with an open GOP and a key picture a second (50 pictures) apart: an IDR picture first, I
#: pictures that are not IDR pictures after it.
OPEN_GOP = "open-gop=1:keyint=50:min-keyint=25:scenecut=0"


def run_ffmpeg(*arguments: str) -> None:
    assert FFMPEG is not None
    command = [FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", *arguments]
    subprocess.run(command, check=True, timeout=600)


def _x264_options(x264: str, *, idr_every_2_s: bool = False) -> list[str]:
    video = ["-c:v", "libx264", "-preset", "superfast", "-pix_fmt", "yuv420p"]
    if x264:
        video += ["-x264-params", x264]
    if idr_every_2_s:
        video += ["-force_key_frames", "expr:gte(t,n_forced*2)", "-forced-idr", "1"]
    return video


def open_gop_transport_stream(out: Path, *, x264: str = OPEN_GOP) -> Path:
    """The film of :func:`open_gop_film` coded straight into a transport stream: with no header to
    put them in, x264 writes its parameter sets ahead of every key picture itself (a stream made
    for a disc, unlike a Matroska file copied into one, which gets them ahead of its IDR pictures
    only)."""
    return encode(
        out, _x264_options(x264), frames=300, muxer="mpegts", rate=(50, 1), size=(1280, 720)
    )


def open_gop_film(
    out: Path, *, x264: str = OPEN_GOP, container: str = "matroska", idr_every_2_s: bool = False
) -> Path:
    """Six seconds of 720p50 as x264 codes them with its own settings (High, one slice a picture,
    no HRD) and ``x264`` for the rest, in ``container`` (``mpegts``: a Matroska file, copied).
    ``idr_every_2_s``: an IDR picture is forced every two seconds (the I pictures of the open GOPs
    are the key pictures between them)."""
    video = _x264_options(x264, idr_every_2_s=idr_every_2_s)
    muxer = "matroska" if container == "mpegts" else container
    film = encode(
        out.with_suffix(".mkv") if container == "mpegts" else out,
        video, frames=300, muxer=muxer, rate=(50, 1), size=(1280, 720),
    )  # fmt: skip
    if container != "mpegts":
        return film
    run_ffmpeg("-i", str(film), "-map", "0:v", "-c", "copy", "-f", "mpegts", str(out))
    return out


def open_gop_for_the_disc(out: Path, *, muxer: str = "matroska") -> Path:
    """What BDStyler itself writes (bdmvkit's Blu-ray settings) with an open GOP: HRD (and so a
    buffering period message ahead of each key picture), four slices, a key picture every 24
    pictures. In a transport stream (``muxer="mpegts"``) x264 writes the parameter sets ahead of
    every key picture itself. In a Matroska file they are in the header only, and what ffmpeg puts
    ahead of the key pictures when it copies the film depends on its version: the IDR pictures
    always, the pictures that carry a buffering period message since 7.1."""
    options = bluray_options(fast=True)
    options[options.index("-x264-params") + 1] += ":open-gop=1"
    return encode(out, options, frames=96, muxer=muxer)


def option(command: list[str], name: str) -> str:
    return command[command.index(name) + 1]


def chapters_at(*seconds: float, force: bool = False) -> Callable[[Project], None]:
    """A project whose film has a chapter at each of ``seconds``, its copy forced or not."""

    def configure(project: Project) -> None:
        project.titles[0].chapters = [Chapter(time_ms=round(s * 1000)) for s in seconds]
        if force:
            for title in project.titles:
                title.copy_unchecked = True

    return configure


def judged(copied: Copied) -> list[str]:
    """What the judges of the disc (which share no code with the writer) find to say."""
    checks = semantics.check_disc(
        expectations_from_plan(copied.plan), bdparse.read_disc(copied.disc)
    )
    return [str(check) for check in semantics.failures(checks)]


def playlist_marks(copied: Copied) -> list[int]:
    """The chapter marks (45 kHz) of the playlist of the disc: one title, one playlist."""
    (playlist,) = (copied.disc / "BDMV" / "PLAYLIST").glob("*.mpls")
    found = bdparse.parse_mpls(playlist.read_bytes())
    return [mark["time"] for mark in found["marks"] if mark["type"] == 1]


def key_pictures(clip: Path) -> list[int]:
    """The PTS of the key pictures where a chapter can go, by time."""
    return sorted(scan_video(clip).chapter_entries)


def copies(commands: list[list[str]]) -> list[list[str]]:
    """The commands of ffmpeg that copied a video."""
    return [command for command in commands if option(command, "-c:v") == "copy"]


def pictures_of(clip: Path) -> list[bytes]:
    """The pictures of the video of a BDAV clip, one per PES packet as ffmpeg writes them: read
    here by the test, apart from the code that judges a clip."""
    data = clip.read_bytes()
    pictures: list[bytearray] = []
    for base in range(0, len(data), 192):
        packet = data[base + 4 : base + 192]
        control = packet[3] >> 4 & 3  # the adaptation field and the payload are or are not there
        if (packet[1] & 0x1F) << 8 | packet[2] != 0x1011 or not control & 1:
            continue
        payload = packet[4 + (1 + packet[4] if control & 2 else 0) :]
        if packet[1] & 0x40:  # the start of a PES packet: its header is not the picture
            pictures.append(bytearray(payload[9 + payload[8] :]))
        else:
            pictures[-1] += payload
    return [bytes(picture) for picture in pictures]


def types_ahead_of_the_slices(picture: bytes) -> list[int]:
    """The ``nal_unit_type`` of the NAL units that stand ahead of the first slice of a picture."""
    types = []
    for start, _ in nal_units(picture):
        kind = picture[start] & 0x1F
        if kind in (NalType.SLICE, NalType.IDR):
            break
        types.append(kind)
    return types


def parameter_sets_of(clip: Path) -> list[tuple[int, int]]:
    """How many SPS and PPS each picture of the clip carries ahead of its first slice."""
    heads = [types_ahead_of_the_slices(picture) for picture in pictures_of(clip)]
    return [(head.count(NalType.SPS), head.count(NalType.PPS)) for head in heads]


@contextmanager
def spying() -> Iterator[list[list[str]]]:
    """Within, the commands that the writer runs, in order."""
    seen: list[list[str]] = []
    real = bdmvkit_writer.run_ffmpeg

    def run(command: list[str], **kwargs: object) -> None:
        seen.append(list(command))
        real(command, **kwargs)  # type: ignore[arg-type]

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(bdmvkit_writer, "run_ffmpeg", run)
        yield seen


def written(
    root: Path,
    source: Path,
    configure: Callable[[Project], None],
    cancel: CancelCheck | None = None,
    options: WriteOptions | None = None,
) -> tuple[Copied, list[list[str]]]:
    """The disc of a movie of ``source`` at 720p50, and the commands of ffmpeg that made it."""
    with spying() as commands:
        copied = write_copy(
            root, source, FPS_50, HD_720, configure=configure, cancel=cancel, options=options
        )
    return copied, commands
