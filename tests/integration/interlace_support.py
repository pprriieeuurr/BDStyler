"""What the tests of interlaced video share: a source whose fields differ in time, the count of
what ``idet`` makes of a clip (comb or not) and its distance to the source (PSNR) — ffmpeg and
ffprobe must be in the PATH.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

from bdstyler.bdmv import WriteOptions, compile_project
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import STOP, Destination, DiscPlan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Deinterlace,
    FrameRate,
    Project,
    Rect,
    Title,
    VideoQuality,
)

#: One line of the report of ``idet``; ffmpeg 6.1 writes two reports for a clip, the first one
#: (the graph set up while the streams are probed) all zeros: the counts of all are added.
_IDET = re.compile(r"Multi frame detection:\s+TFF:\s*(\d+)\s+BFF:\s*(\d+)\s+Progressive:\s*(\d+)")
#: The summary line of the ``psnr`` filter: the average over the three planes of every picture.
_PSNR = re.compile(r"PSNR y:\S+ u:\S+ v:\S+ average:(\S+)")


class FieldCount(NamedTuple):
    """What ``idet`` finds in the pictures of a clip."""

    tff: int  # two fields of different times, the top one first: a comb on a moving picture
    bff: int  # the same, the bottom one first
    progressive: int

    @property
    def total(self) -> int:
        return self.tff + self.bff + self.progressive

    def mostly_progressive(self) -> bool:
        """The pictures are whole pictures (a few the filter cannot tell are tolerated)."""
        return self.progressive > 4 * (self.tff + self.bff)

    def mostly_combed(self, order: str) -> bool:
        """The pictures have two fields of different times, ``order`` ("tff" or "bff") first."""
        combed = self.tff if order == "tff" else self.bff
        return combed > 4 * self.progressive


def interlaced_source(
    path: Path,
    *,
    order: str = "tff",
    seconds: int = 2,
    fields: str = "50",
    flagged: bool = True,
) -> Path:
    """A 1920×1080 movie made of fields 20 ms apart (a test pattern that moves, at ``fields`` a
    second, through ``interlace``: 25 pictures a second for "50", 29.97 for "60000/1001"), coded
    interlaced by x264, ``order`` first.

    ffprobe calls it ``tb`` (top field first) or ``bt``. It has no sound. With ``flagged`` false
    the comb is in the pictures but nothing in the file says so (what a badly made file is):
    ffprobe calls it progressive.
    """
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None and order in ("tff", "bff")
    video = f"interlace=scan={order}," + ("" if flagged else "setfield=prog,") + "format=yuv420p"
    flags = ["-x264-params", f"{order}=1"] if flagged else []
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size=1920x1080:rate={fields}:duration={seconds}",
        "-vf", video, "-c:v", "libx264", "-preset", "ultrafast", *flags, str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)
    return path


def psf_source(path: Path, *, seconds: int = 2) -> Path:
    """A 1920×1080 movie of whole pictures, 25 a second, that x264 codes as top field first
    interlaced ("PsF": what some cameras and broadcast files do): ffprobe calls it interlaced,
    ``idet`` finds no comb in it.
    """
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size=1920x1080:rate=25:duration={seconds}",
        "-vf", "setfield=tff,format=yuv420p",
        "-c:v", "libx264", "-preset", "ultrafast", "-x264-params", "tff=1", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)
    return path


def field_count(clip: Path) -> FieldCount:
    """The pictures of ``clip`` as ``idet`` classes them (the whole clip is read)."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    command = [ffmpeg, "-hide_banner", "-nostdin", "-i", str(clip), "-vf", "idet", "-an"]
    done = subprocess.run(
        [*command, "-f", "null", "-"], capture_output=True, text=True, timeout=300, check=True
    )
    found = [tuple(map(int, report)) for report in _IDET.findall(done.stderr)]
    assert found, done.stderr[-500:]
    return FieldCount(*(sum(report[k] for report in found) for k in range(3)))


def psnr(clip: Path, source: Path) -> float:
    """How close the pictures of ``clip`` are to those of ``source``, in dB (higher is closer;
    ffmpeg's ``psnr`` over the whole of both, matched picture by picture from their first one).
    """
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    graph = (
        "[0:v:0]setpts=PTS-STARTPTS,format=yuv420p[clip];"
        "[1:v:0]setpts=PTS-STARTPTS,format=yuv420p[source];[clip][source]psnr"
    )
    command = [ffmpeg, "-hide_banner", "-nostdin", "-i", str(clip), "-i", str(source)]
    done = subprocess.run(
        [*command, "-filter_complex", graph, "-an", "-f", "null", "-"],
        capture_output=True,
        text=True,
        timeout=300,
        check=True,
    )
    found = _PSNR.findall(done.stderr)
    assert found, done.stderr[-500:]
    return float(found[-1])


def disc_of(project: Project) -> DiscPlan:
    """The plan of ``project`` without its menus: the movies alone, each one ending the disc.

    The menu is there only to make the project compile (a menu needs a button).
    """
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=project.titles[0].id)
    project.menus[0].elements.append(
        Button(id="play", label="Lire", rect=Rect(160, 300, 480, 90), actions=[play])
    )
    plan = compile_project(project)
    titles = tuple(replace(title, end=STOP) for title in plan.titles)
    return replace(plan, first_play=Destination.to_title(1), top_menu=None, titles=titles, menus=())


def write_disc(
    root: Path,
    sources: dict[str, tuple[Path, Deinterlace]],
    rate: FrameRate,
    *,
    draft: bool = True,
    quality: VideoQuality = VideoQuality.STANDARD,
) -> tuple[DiscPlan, Path]:
    """Writes a disc at ``rate`` with a movie for each source (a name, the file, the choice of
    its deinterlacing), in the draft preset by default; returns its plan and its folder. The
    clip of the n-th movie is ``BDMV/STREAM/0000n.m2ts``.
    """
    project = Project.new("Désentrelacement")
    project.disc.frame_rate = rate
    project.disc.video_quality = quality
    for name, (source, mode) in sources.items():
        project.add_title(
            Title(name=name, source_path=source, media=probe_media(source), deinterlace=mode)
        )
    plan = disc_of(project)
    disc = root / "disc"
    BdmvkitWriter().write(plan, root / "images", disc, options=WriteOptions(draft=draft))
    return plan, disc
