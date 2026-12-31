"""What the integration tests of the copy of a video share: real streams of every format that the
table of the copy (``bdmv/copy_rules.py``) admits, and of the ways to miss one, made by x264 with
bdmvkit's own Blu-ray settings; the clip that the writer makes of a stream by copying it; a disc
written with the video of a source copied (or forced to be, so that the examination of the clip is
what refuses it); and the md5 of the pictures that tells a copy from an encoding.

ffmpeg and ffprobe, with libx264, must be in the PATH.
"""

from __future__ import annotations

import importlib
import json
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from bdstyler.bdmv import bdmvkit_writer, disc_720
from bdstyler.bdmv.backend import WriteOptions, WriteResult
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.copy_rules import CopyRule
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Deinterlace,
    EncodingMode,
    FrameRate,
    Project,
    ScanType,
    VideoFormat,
)
from bdstyler.tasks import CancelCheck

from .interlace_support import Written, disc_of, project_of

FFMPEG = shutil.which("ffmpeg")
FPS = (24000, 1001)
#: What the writer gives ffmpeg to copy a clip a second time, with the parameter sets of the stream
#: ahead of every key picture. What ffmpeg writes by itself, from a Matroska or MP4 file, depends
#: on its version: a recent one puts the sets ahead of every key picture, the one of Ubuntu 24.04
#: (6.1) ahead of the IDR pictures only, so that the first picture of a film that is cut in an open
#: GOP has none in front of it. A test that needs the sets there (the module that makes the first
#: picture an IDR picture refuses a picture without them) asks for them, as the writer does.
REPEAT_HEADERS: str = bdmvkit_writer._REPEAT_HEADERS
#: What bdmvkit adds to the options of the x264 of a 1080i rate: whole pictures flagged interlaced.
_FAKE_INTERLACED = ":fake-interlaced=1:pic-struct=1"
#: The video format (1080p 6, 1080i 4, 720p 5) and the rate code (1: 23.976, 3: 25, 4: 29.97,
#: 6: 50, 7: 59.94) that a disc of each format and rate declares in its index, its clip information
#: and its playlists: the codes of the BD-ROM as bdmvkit writes them, spelled out here so that a
#: table that is wrong in the library or in the writer is caught.
DECLARED: dict[tuple[VideoFormat, FrameRate], tuple[int, int]] = {
    (VideoFormat.HD_1080, FPS_23_976): (6, 1),
    (VideoFormat.HD_1080, FPS_25): (4, 3),
    (VideoFormat.HD_1080, FPS_29_97): (4, 4),
    (VideoFormat.HD_720, FPS_23_976): (5, 1),
    (VideoFormat.HD_720, FPS_50): (5, 6),
    (VideoFormat.HD_720, FPS_59_94): (5, 7),
}


def has_libx264() -> bool:
    if FFMPEG is None:
        return False
    done = subprocess.run(
        [FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=60
    )
    return "libx264" in done.stdout


def encode(
    out: Path,
    video: list[str],
    *,
    frames: int,
    muxer: str,
    rate: tuple[int, int] = FPS,
    size: tuple[int, int] = (1920, 1080),
) -> Path:
    """``frames`` pictures of a test pattern of ``size`` (1920×1080 unless it is given) at ``rate``
    (23.976 fps unless it is given), encoded with ``video``.
    """
    assert FFMPEG is not None
    source = f"testsrc2=size={size[0]}x{size[1]}:rate={rate[0]}/{rate[1]}"
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", source,
        *video, "-frames:v", str(frames), "-f", muxer, str(out),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return out


def video_options(rate: tuple[int, int], *, fast: bool = False) -> list[str]:
    """The video options of bdmvkit at ``rate`` (x264 "bluray-compat", a key picture every
    second…), or of ``bdstyler.bdmv.disc_720`` for the rates of a 720 disc; ``fast``: a faster
    preset of x264 that stays in the High profile (not "ultrafast", whose stream is Baseline),
    every Blu-ray setting kept.
    """
    formats = importlib.import_module("bdmvkit.formats")
    if rate in formats.FORMATS:
        options = importlib.import_module("bdmvkit.encode").video_args(rate)
    else:
        options = disc_720.video_args(formats, rate, formats.MAX_VIDEO_BPS, False, ())
    if fast:
        options[options.index("-preset") + 1] = "superfast"
    return options


def bluray_options(*, fast: bool = False, rate: tuple[int, int] = FPS) -> list[str]:
    """bdmvkit's picture and video options at ``rate``. At 25 and 29.97 fps bdmvkit flags the
    pictures interlaced (1080i, ``fake-interlaced``).
    """
    encoding = importlib.import_module("bdmvkit.encode")
    return ["-vf", encoding.fit_filter(rate), *video_options(rate, fast=fast)]


def bluray_source(
    out: Path,
    *,
    size: tuple[int, int] = (1920, 1080),
    rate: tuple[int, int] = FPS,
    scan: ScanType = ScanType.PROGRESSIVE,
    order: str = "tff",
    sar: tuple[int, int] = (1, 1),
    frames: int = 96,
    container: str = "matroska",
    slices: int = 4,
    plain: bool = False,
) -> Path:
    """A real stream of ``size`` pictures (the test pattern of ffmpeg) at ``rate``, coded as
    bdmvkit's settings ask of the Blu-ray format of its rate, in ``container`` (Matroska: the
    stream of a clip is taken from it, as the writer takes it from a file; a raw stream cannot be
    copied into a clip), the pixels of the shape ``sar``.

    ``scan`` interlaced: the pattern moves between the two fields of each picture, which x264
    codes as ``order`` ("tff" or "bff") first, in MBAFF pictures that say which fields they hold
    (``-flags +ildct+ilme``, ``pic-struct``): what ffprobe calls interlaced. This is not what
    bdmvkit writes at 25 and 29.97 (whole pictures flagged interlaced), which ffprobe calls
    progressive. ``slices`` and ``plain`` (x264's own settings, High profile but none of the
    Blu-ray ones: what a movie made for another use is) make the streams that a copy refuses.
    """
    interlaced = scan is ScanType.INTERLACED
    chain = [f"setsar={sar[0]}/{sar[1]}"]
    params = ""  # the settings of x264 itself
    if plain:
        options = ["-c:v", "libx264", "-preset", "superfast", "-pix_fmt", "yuv420p"]
    else:
        options = video_options(rate, fast=True)
        at = options.index("-x264-params") + 1
        params = options[at].replace(_FAKE_INTERLACED, "").replace("slices=4", f"slices={slices}")
        del options[at - 1 : at + 1]
        del options[options.index("-aspect") : options.index("-aspect") + 2]  # setsar decides
    if interlaced:
        # the pattern at twice the rate, two of its pictures woven into each picture of the clip
        chain.insert(0, f"interlace=scan={order}")
        options += ["-flags", "+ildct+ilme"]
        params = ":".join(filter(None, [params, f"{order}=1", "" if plain else "pic-struct=1"]))
        rate = (rate[0] * 2, rate[1])
    if params:
        options += ["-x264-params", params]
    return encode(
        out, ["-vf", ",".join(chain), *options], frames=frames, muxer=container, rate=rate,
        size=size,
    )  # fmt: skip


def label(rule: CopyRule) -> str:
    """The row of the table as the qualification discs name it: 1080p23.976, 1440x1080p23.976,
    1080i25, 720p59.94…
    """
    width, height = rule.size
    wide = "" if width * 9 == height * 16 else f"{width}x"
    return f"{wide}{height}{'i' if rule.scan is ScanType.INTERLACED else 'p'}{rule.rate.label}"


def source_of(rule: CopyRule, out: Path, **changes: object) -> Path:
    """A real stream that holds to ``rule``, four seconds of it (a key picture every second);
    ``changes``: what of it to make otherwise (the arguments of :func:`bluray_source`).
    """
    options: dict[str, object] = {
        "size": rule.size,
        "rate": (rule.rate.numerator, rule.rate.denominator),
        "scan": rule.scan,
        "sar": rule.sar,
        "frames": 4 * rule.key_pictures,
    }
    return bluray_source(out, **(options | changes))  # type: ignore[arg-type]


def remux(source: Path, out: Path, *, bsf: str | None = None) -> Path:
    """The video of ``source`` copied into a BDAV clip, on the PID the playlists give it; ``bsf``:
    a bitstream filter that rewrites its parameter sets on the way (the shape of its pixels).
    """
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source),
        "-map", "0:v", "-c:v", "copy", *(["-bsf:v", bsf] if bsf else []), "-streamid", "0:4113",
        "-f", "mpegts", "-mpegts_m2ts_mode", "1", "-mpegts_pmt_start_pid", "256", str(out),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return out


def remux_with_sound(source: Path, out: Path, *, bsf: str | None = None) -> Path:
    """The video and the sound of ``source`` copied into a BDAV clip: the video on the PID the
    playlists give it (0x1011), the sound on theirs (0x1100); ``bsf``: a bitstream filter for the
    video, as in :func:`remux`.
    """
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source),
        "-map", "0:v", "-map", "0:a", "-c", "copy", *(["-bsf:v", bsf] if bsf else []),
        "-streamid", "0:4113", "-streamid", "1:4352",
        "-f", "mpegts", "-mpegts_m2ts_mode", "1", "-mpegts_pmt_start_pid", "256", str(out),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return out


def open_gop_source(
    out: Path,
    *,
    size: tuple[int, int] = (1920, 1080),
    rate: tuple[int, int] = FPS,
    frames: int = 84,
    settings: str = "",
    idr_at: int | None = None,
) -> Path:
    """A real stream as :func:`bluray_source` codes it, in *open* GOPs (x264's ``open-gop``): every
    key picture after the first is an I picture that is not an IDR picture, and the B pictures
    that follow it in the stream precede it on the screen (``b-adapt=0``: with a fixed number of
    B pictures, x264 does not leave them out where the content lets it). ``settings``: more
    settings of x264 (``cabac=0``, ``b-pyramid=none``, ``ref=4``…), which win over those;
    ``idr_at``: the number of a picture that is forced to be an IDR picture.
    """
    options = video_options(rate, fast=True)
    at = options.index("-x264-params") + 1
    options[at] = ":".join(filter(None, [options[at], "open-gop=1:b-adapt=0", settings]))
    del options[options.index("-aspect") : options.index("-aspect") + 2]  # setsar decides
    if idr_at is not None:
        options += ["-force_key_frames", f"expr:eq(n,{idr_at})"]
    return encode(
        out, ["-vf", "setsar=1", *options], frames=frames, muxer="matroska", rate=rate, size=size
    )


def cut_at_non_idr(source: Path, out: Path, *, key: int = 1) -> Path:
    """The streams of ``source`` (Matroska) from its ``key``-th key picture on (the key picture 0
    is the IDR picture that it starts with), nothing coded again: what a film cut in an open GOP
    is, an I picture that is not an IDR picture, then the pictures that lead it.
    """
    ffprobe = shutil.which("ffprobe")
    assert FFMPEG is not None and ffprobe is not None
    command = [
        ffprobe, "-v", "error", "-select_streams", "v:0",
        "-show_entries", "packet=dts_time,flags", "-of", "json", str(source),
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, check=True, timeout=120)
    keys = [packet for packet in json.loads(done.stdout)["packets"] if "K" in packet["flags"]]
    # ffmpeg starts at the first key packet that its decoding time stamp does not precede (and
    # keeps the pictures that lead it, whatever their own time stamps are): a little before the
    # one of the packet that is wanted
    start = float(keys[key]["dts_time"]) - 0.0005
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source),
        "-ss", f"{start:.4f}", "-map", "0", "-c", "copy", "-f", "matroska", str(out),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return out


def framemd5(path: Path) -> list[str]:
    """The md5 of each picture of the first video stream of ``path``, once decoded, in order
    (ffmpeg's ``framemd5``; the clock of the pictures is left out, a clip does not start where its
    source does). Two files whose pictures are the same list are one video; a video that was
    encoded again is not. The pictures are taken as they come: a stream whose SPS announces another
    rate than its clock has some of them dropped or doubled by the conversion of the rate that
    ffmpeg makes by default.
    """
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-i", str(path),
        "-map", "0:v:0", "-fps_mode", "passthrough", "-f", "framemd5", "-",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, check=True, timeout=300)
    return [
        line.rsplit(",", 1)[-1].strip()
        for line in done.stdout.splitlines()
        if line and not line.startswith("#")
    ]


def with_sound(video: Path, movie: Path, out: Path) -> Path:
    """The video of ``video`` and every sound of ``movie`` in one Matroska file, nothing coded
    again: a source with a sound, whose picture is the stream of a format of the table.
    """
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(video), "-i", str(movie),
        "-map", "0:v", "-map", "1:a", "-c", "copy", "-f", "matroska", str(out),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return out


@dataclass(frozen=True)
class Copied(Written):
    """A disc written with the video of a source copied: the plan and the folder (``Written``),
    what the writer says of it, and the messages of its progress, each once, in order.
    """

    result: WriteResult
    messages: tuple[str, ...]

    def codes(self) -> list[str]:
        """The code of each warning of the plan."""
        return [issue.code for issue in self.plan.warnings]

    def notes(self, code: str) -> list[str]:
        """The texts of the plan's warnings of kind ``code``."""
        return [issue.message for issue in self.plan.warnings if issue.code == code]

    def encoded(self) -> bool:
        """The writer encoded a video (a progress message says so), instead of copying it."""
        return any(message.startswith("Encodage") for message in self.messages)


def planned(
    source: Path,
    rate: FrameRate,
    video_format: VideoFormat = VideoFormat.HD_1080,
    *,
    deinterlace: Deinterlace = Deinterlace.AUTO,
    configure: Callable[[Project], None] | None = None,
) -> DiscPlan:
    """The plan of a disc at ``rate`` and ``video_format`` with one movie, ``source`` asked to be
    copied (``EncodingMode.REMUX``), analysed by the real ffprobe, the movie alone (no menu).
    ``configure`` changes the project before it is compiled (the sound, the loudness…).
    """
    project = project_of(
        {"Film": (source, deinterlace)}, rate, video_format=video_format,
        encoding=EncodingMode.REMUX,
    )  # fmt: skip
    if configure is not None:
        configure(project)
    return disc_of(project)


def write_copy(
    root: Path,
    source: Path,
    rate: FrameRate,
    video_format: VideoFormat = VideoFormat.HD_1080,
    *,
    force: bool = False,
    deinterlace: Deinterlace = Deinterlace.AUTO,
    configure: Callable[[Project], None] | None = None,
    cancel: CancelCheck | None = None,
    options: WriteOptions | None = None,
) -> Copied:
    """Writes the disc of :func:`planned` (the preset of the real discs: what an encoding of the
    movie, if the copy is refused, is made with).

    ``force``: the plan says the video is copied even where the analysis refuses it, so that what
    refuses it is the examination of the clip that the writer makes, the last word on a copy.
    ``cancel``: the cancel check of the task that writes the disc; ``options``: those of the
    writer (a work folder of its own that stays, to see what is left in it).
    """
    plan = planned(source, rate, video_format, deinterlace=deinterlace, configure=configure)
    if force:
        plan = replace(plan, titles=tuple(replace(title, copy_video=True) for title in plan.titles))
    disc = root / "disc"
    seen: list[str] = []
    result = BdmvkitWriter().write(
        plan,
        root / "images",
        disc,
        progress=lambda text, _: seen.append(text),
        cancel=cancel,
        options=options,
    )
    return Copied(plan, disc, result, tuple(dict.fromkeys(seen)))
