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
from bdstyler.bdmv.video_copy import scan_video
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.models import FPS_50, Chapter, Project, VideoFormat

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


def open_gop_film(out: Path, *, x264: str = OPEN_GOP, container: str = "matroska") -> Path:
    """Six seconds of 720p50 as x264 codes them with its own settings (High, one slice a picture,
    no HRD) and ``x264`` for the rest, in ``container`` (``mpegts``: a Matroska file, copied)."""
    video = ["-c:v", "libx264", "-preset", "superfast", "-pix_fmt", "yuv420p"]
    if x264:
        video += ["-x264-params", x264]
    muxer = "matroska" if container == "mpegts" else container
    film = encode(
        out.with_suffix(".mkv") if container == "mpegts" else out,
        video, frames=300, muxer=muxer, rate=(50, 1), size=(1280, 720),
    )  # fmt: skip
    if container != "mpegts":
        return film
    run_ffmpeg("-i", str(film), "-map", "0:v", "-c", "copy", "-f", "mpegts", str(out))
    return out


def open_gop_for_the_disc(out: Path) -> Path:
    """What BDStyler itself writes (bdmvkit's Blu-ray settings) with an open GOP: HRD, four slices,
    a key picture every 24 pictures, the parameter sets that ``bluray-compat`` makes x264 repeat."""
    options = bluray_options(fast=True)
    options[options.index("-x264-params") + 1] += ":open-gop=1"
    return encode(out, options, frames=96, muxer="matroska")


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
    root: Path, source: Path, configure: Callable[[Project], None]
) -> tuple[Copied, list[list[str]]]:
    """The disc of a movie of ``source`` at 720p50, and the commands of ffmpeg that made it."""
    with spying() as commands:
        copied = write_copy(root, source, FPS_50, HD_720, configure=configure)
    return copied, commands
