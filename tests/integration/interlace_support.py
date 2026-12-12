"""What the tests of interlaced video share: a source whose fields differ in time, the count of
what ``idet`` makes of a clip (comb or not) and its distance to the source (PSNR), a source that
is a moving bar and the position of the bar in each field of a clip, and what ffprobe and the
CLPI of a clip declare — ffmpeg and ffprobe must be in the PATH.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path
from typing import NamedTuple

from bdstyler.bdmv import WriteOptions, compile_project
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import STOP, Destination, DiscPlan
from bdstyler.core.video_format import apply_video_format
from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Deinterlace,
    EncodingMode,
    FrameRate,
    Project,
    Rect,
    Title,
    VideoFormat,
    VideoQuality,
)

#: One line of the report of ``idet``; ffmpeg 6.1 writes two reports for a clip, the first one
#: (the graph set up while the streams are probed) all zeros: the counts of all are added.
_IDET = re.compile(r"Multi frame detection:\s+TFF:\s*(\d+)\s+BFF:\s*(\d+)\s+Progressive:\s*(\d+)")
#: The summary line of the ``psnr`` filter: the average over the three planes of every picture.
_PSNR = re.compile(r"PSNR y:\S+ u:\S+ v:\S+ average:(\S+)")
#: The bar of ``moving_bar``: its width, and the white of it against the gray of the background.
_BAR = 60
_BAR_THRESHOLD = 128
#: The V of the red bar (about 240) against the V of the gray frame (128).
_CHROMA_THRESHOLD = 180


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


def project_of(
    sources: dict[str, tuple[Path, Deinterlace]],
    rate: FrameRate,
    *,
    quality: VideoQuality = VideoQuality.STANDARD,
    forget_average: bool = False,
    video_format: VideoFormat = VideoFormat.HD_1080,
    encoding: EncodingMode = EncodingMode.AUTO,
) -> Project:
    """The project of a disc at ``rate`` with a movie for each source (a name, the file, the choice
    of its deinterlacing), each one analysed by the real ffprobe and encoded as ``encoding`` says.
    ``forget_average``: the analysis of each video loses its average frame rate, as a project
    analysed by release 1.1 has it. ``video_format``: the format of the disc (EXPERIMENTAL for
    720), made as the application makes it, before the rate is set.
    """
    project = Project.new("Désentrelacement")
    if video_format is not VideoFormat.HD_1080:
        apply_video_format(project, video_format)
    project.disc.frame_rate = rate
    project.disc.video_quality = quality
    for name, (source, mode) in sources.items():
        media = probe_media(source)
        if forget_average:
            assert media.video is not None
            media.video.average_frame_rate = None
        project.add_title(
            Title(name=name, source_path=source, media=media, deinterlace=mode, encoding=encoding)
        )
    return project


def write_disc(
    root: Path,
    sources: dict[str, tuple[Path, Deinterlace]],
    rate: FrameRate,
    *,
    draft: bool = True,
    quality: VideoQuality = VideoQuality.STANDARD,
    forget_average: bool = False,
    video_format: VideoFormat = VideoFormat.HD_1080,
) -> tuple[DiscPlan, Path]:
    """Writes a disc at ``rate`` with a movie for each source (see :func:`project_of`), in the
    draft preset by default; returns its plan and its folder. The clip of the n-th movie is
    ``BDMV/STREAM/0000n.m2ts``.
    """
    project = project_of(
        sources, rate, quality=quality, forget_average=forget_average, video_format=video_format
    )
    plan = disc_of(project)
    disc = root / "disc"
    BdmvkitWriter().write(plan, root / "images", disc, options=WriteOptions(draft=draft))
    return plan, disc


def moving_bar(
    path: Path,
    rate: str,
    *,
    seconds: int = 4,
    size: tuple[int, int] = (1920, 1080),
    pix_fmt: str = "yuv420p",
    speed: int = 800,
    color: str = "white",
) -> Path:
    """A progressive movie at ``rate`` pictures a second ("50", "60000/1001"): a bar of 60 pixels
    (``color``: white, or red to be told by its chroma) that crosses a gray frame from left to
    right at ``speed`` pixels a second and then starts again (it needs ``(width - 60) / speed``
    seconds), coded by x264 in ``pix_fmt``, the container is the one the extension of ``path``
    says. Each picture is one position of the bar: ``bar_positions`` finds out which of them a
    clip has kept. It has no sound.
    """
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    width, height = size
    graph = (
        f"color=c=0x303030:size={width}x{height}:rate={rate}:duration={seconds}[bg];"
        f"color=c={color}:size={_BAR}x{height}:rate={rate}:duration={seconds}[bar];"
        f"[bg][bar]overlay=x='mod(t*{speed},{width - _BAR})':y=0,format={pix_fmt}"
    )
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-filter_complex", graph,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)
    return path


def bar_positions(clip: Path, fields: int = 100, *, chroma: bool = False) -> list[float]:
    """Where the bar of ``moving_bar`` is, in pixels of the frame, in each of the first ``fields``
    fields of ``clip``, in time order (the fields of each picture are told apart, the one that
    its flags say comes first leading; a picture of whole pictures declared interlaced gives its
    one position twice). The place is the middle of the pixels that are bright in a line of the
    field, seen at half the width: two pixels of the frame are the finest that it tells.
    ``chroma``: the red of a red bar, seen in the V plane (what the colors of each field are
    made of), instead of the white of a white one in the luma.
    """
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    plane = "extractplanes=v,crop=iw:1:0:oh/2" if chroma else "format=gray,crop=iw:1:0:ih/2"
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip), "-map", "0:v:0",
        "-vf", f"separatefields,{plane},scale=960:1:flags=area",
        "-frames:v", str(fields), "-fps_mode", "passthrough", "-f", "rawvideo", "-",
    ]  # fmt: skip
    raw = subprocess.run(command, capture_output=True, check=True, timeout=300).stdout
    assert len(raw) == 960 * fields, (len(raw), fields)
    threshold = _CHROMA_THRESHOLD if chroma else _BAR_THRESHOLD
    found = []
    for start in range(0, len(raw), 960):
        bright = [x for x, value in enumerate(raw[start : start + 960]) if value > threshold]
        assert bright, f"no bar in field {start // 960}"
        found.append(2 * sum(bright) / len(bright))
    return found


def stream_value(clip: Path, key: str) -> str:
    """What ffprobe says about ``key`` (``field_order``, ``r_frame_rate``, ``pix_fmt``, ``width``…)
    for the first video stream of ``clip``.
    """
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    command = [ffprobe, "-v", "error", "-select_streams", "v:0", "-print_format", "json"]
    done = subprocess.run(
        [*command, "-show_entries", f"stream={key}", str(clip)],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return str(json.loads(done.stdout)["streams"][0][key])


def field_order_of(clip: Path) -> str:
    """The ``field_order`` that ffprobe reads in the first video stream of ``clip``."""
    return stream_value(clip, "field_order")


@dataclass(frozen=True)
class Written:
    """A disc written by ``write_disc``: its plan and its folder."""

    plan: DiscPlan
    disc: Path

    def clip(self, number: int) -> Path:
        return self.disc / "BDMV" / "STREAM" / f"{number:05d}.m2ts"

    def declared(self, number: int) -> str:
        """The video format and frame rate (one byte, in hex) that the CLPI of a clip declares."""
        data = (self.disc / "BDMV" / "CLIPINF" / f"{number:05d}.clpi").read_bytes()
        (video,) = [
            s for s in bdparse.parse_clpi(data)["programs"][0]["streams"] if s["coding"] == "0x1B"
        ]
        return str(video["attr"][:2])
