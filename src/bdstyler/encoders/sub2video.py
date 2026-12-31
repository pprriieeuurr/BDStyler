"""Reading the picture subtitles of a movie (DVD, DVB) with ffmpeg: what shows, when (since 1.5.0).

ffmpeg can use a subtitle stream of pictures as the input of a filter graph (the "sub2video" of
its filters): each time the subtitle changes, it makes a picture of the whole canvas of the stream,
transparent where nothing is drawn, and an empty one when the subtitle goes away. That is the
decoder of the DVD (VobSub) and of the DVB subtitles, and it is also what scales them: this module
puts the canvas on the rectangle where the video picture is (:mod:`bdstyler.bdmv.subtitle_geometry`)
and writes each picture as a PNG file named by its time (``<folder>/<time>.png``, see below; the
frame of the disc in size, RGBA). The tracks of a movie come out of
**one** run of ffmpeg (one read of the source), one folder each. What to do with the pictures
(find the displays and their ends, quantize them) is the caller's
(:mod:`bdstyler.core.bitmap_subtitles`).

What was measured with ffmpeg 6.1.1 and 9.0.3 on streams made by ffmpeg's own ``dvdsub`` and
``dvbsub`` encoders (and decided here):

* the first picture of a track is an empty one at the time of its first subtitle; then a picture
  per subtitle at its start and an empty one at its end when the decoder knows it (VobSub: the
  stop time of the subpicture; DVB: the page time-out or the clearing of the page), and, before
  each change, a copy of the old canvas (one tick before it, or at the same time). Several
  pictures can come at one time, and their order is what counts, the last of them being the
  state: a subpicture that has no stop command at all, or a stop after no time, is shown for no
  time, its picture and the empty one that takes it away coming together. Each file is therefore
  named by the time of its picture in sixteenths of a millisecond: the millisecond of the picture
  times 16, plus its rank among the pictures of that millisecond (0, 1, 2...), which ffmpeg's own
  file names, taken from the time of the picture, would lose (the later picture overwrites the
  earlier one). Not finer: ffmpeg writes the name from a 32-bit number, which a time in
  microseconds would overflow after 36 minutes (a film, or a recording whose clock starts at an
  hour, would be named wrong), and which sixteenths of a millisecond hold up to 2^31 / 16 ms =
  37 hours. :func:`frame_files` lists the files by time and rank.
* a run with several tracks has the decoder of each push a copy of its canvas at the time of the
  pictures of the others: measured with 200 subtitles a track, 400 files for one track, 515 for
  each of three, 560 for each of eight, about a third of them byte for byte the file before them.
  The caller can skip those without decoding them (compare the bytes, then :func:`decode_png`).
* the times are those of the container, not of the clip: **without** ``-copyts`` a stream
  of only subtitles starts at its first subtitle on an MPEG program or transport stream, one second
  early for a subtitle that comes a second after the video (a VOB of a DVD is that). With it the
  times are the container's, and :func:`parse_source_facts` says what the clip of the disc
  takes off them (:attr:`SourceFacts.origin_s`). A source whose times jump (the cells of a VOB
  put end to end) is not put right.
* the canvas: ffmpeg uses the size that the decoder knows (VobSub declares it), else the largest
  video of the file, else 720 × 576. The size of the canvas never matters to where the picture
  lands (it is stretched over the rectangle), but a canvas smaller than the stream's own moves or
  clips the picture without a word: :func:`canvas_override` gives one only to a VobSub that
  declares none. The display definition segments of DVB (an HD recording) are not read.
* the scaling is done on premultiplied colors, then undone: the colors of a letter without an
  outline would otherwise darken at its edge (transparent is black), and ffmpeg 8 tags what comes
  out of ``premultiply`` as premultiplied, which would give the bytes another meaning there.
* ``-pred 0`` makes each row of the PNG stored without a filter, which the reader here depends on.

ffmpeg 5.1 or newer is needed (``-fps_mode``). Nothing of this has been tried on real DVD
rips or broadcasts.
"""

from __future__ import annotations

import json
import math
import re
import struct
import zlib
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any, NamedTuple

from bdstyler.encoders.ffmpeg import FfmpegError, find_ffmpeg, run_ffmpeg
from bdstyler.encoders.ffprobe import PictureDelay, ProbeError, parse_delay, probe_answer
from bdstyler.i18n import tr
from bdstyler.subtitles import SubtitleError
from bdstyler.tasks import CancelCheck

__all__ = [
    "BitmapTrack",
    "CanvasGroup",
    "Rect",
    "SourceFacts",
    "bitmap_command",
    "canvas_groups",
    "canvas_override",
    "decode_png",
    "drop_dts_noise",
    "extract_bitmap_frames",
    "frame_files",
    "parse_source_facts",
    "probe_source",
    "read_png",
]

#: The coordinates of a DVD subpicture are those of the picture of its video: 720 pixels wide,
#: 480 high for NTSC, 576 for PAL.
_DVD_NTSC = (720, 480)
_DVD_PAL = (720, 576)
#: Height of the video of an NTSC DVD (the others of the DVD standard are 576 high).
_NTSC_HEIGHT = 480
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
#: The PNG chunk header: length and type (4 bytes each, big-endian); its end: a 4-byte checksum.
_CHUNK_HEADER = struct.Struct(">I4s")
#: IHDR: width, height, bit depth, color type, compression, filter, interlace.
_IHDR = struct.Struct(">IIBBBBB")
_RGBA_8_BITS = (8, 6)
#: ffmpeg's message for an option it does not know (``-fps_mode`` before 5.1).
_NO_FPS_MODE = "Unrecognized option 'fps_mode'"
#: What ffmpeg prints (at the error level) for a picture whose time is not after the one before
#: it (a source whose times go back): the picture is written all the same.
_SAME_TIME = "Application provided invalid, non monotonically increasing dts"
#: Sixteenths of a millisecond: the name of a picture is its time in them, so that up to 16
#: pictures of one millisecond (their ranks) keep a name of their own.
_PER_MS = 16
#: The times of the pictures in milliseconds (what the decoders give, or the nearest, for a
#: source whose clock is finer), then in sixteenths of them; a picture that comes at the time of
#: the one before it gets the next sixteenth (the previous picture's output time, plus one).
_UNIQUE_TIMES = "settb=1/1000,settb=1/16000,setpts='if(eq(PTS,PREV_INPTS),PREV_OUTPTS+1,PTS)'"
_FRAME_NAME = re.compile(r"(-?[0-9]+)\.png")
_SAR = re.compile(r"\s*(\d+)\s*:\s*(\d+)\s*")


class Rect(NamedTuple):
    """A rectangle of the frame, in pixels: its top left corner and its size."""

    x: int
    y: int
    width: int
    height: int


class BitmapTrack(NamedTuple):
    """A picture subtitle stream to extract: its index in the source and the folder (relative to
    the one ffmpeg runs in, see :func:`extract_bitmap_frames`) that receives its pictures."""

    stream: int
    folder: str


class CanvasGroup(NamedTuple):
    """Streams that are read through one input of ffmpeg, with the size that the decoder is
    given for their canvas (``None``: ffmpeg's own choice)."""

    canvas: tuple[int, int] | None
    tracks: Sequence[BitmapTrack]


@dataclass(frozen=True, slots=True)
class SourceFacts:
    """What the file says about the way its subtitles and its picture fit together."""

    #: Width and height of the video as stored (the first one that is not a cover), if it has one.
    video_size: tuple[int, int] | None
    #: Shape of the pixels of that video, width for height (1: square, or not said).
    sar: Fraction
    #: The time that the clip of the disc counts from, on the clock of the file: the earliest start
    #: of the video and of the sound that the clip uses, less the delay of the encoder of a sound
    #: (0 when none says).
    origin_s: float
    #: Subtitle stream index → the canvas size that the stream declares (VobSub does).
    declared: Mapping[int, tuple[int, int]]
    #: Subtitle stream index → codec name.
    codecs: Mapping[int, str]
    #: How late the picture comes in a clip that takes the video and that sound
    #: (:class:`~bdstyler.encoders.ffprobe.PictureDelay`): the clip then lasts longer than the
    #: picture does.
    delay: PictureDelay = field(default_factory=PictureDelay)


# --------------------------------------------------------------------------- #
# The file's facts
# --------------------------------------------------------------------------- #
def probe_source(
    path: Path,
    audio_streams: Collection[int] = (),
    *,
    ffprobe: str | None = None,
    timeout: float = 60.0,
) -> SourceFacts:
    """Reads the facts of ``path`` with ffprobe (:func:`parse_source_facts`);
    ``audio_streams``: the indexes of the sound streams that the clip uses.
    """
    return parse_source_facts(
        probe_answer(path, ffprobe=ffprobe, timeout=timeout), path, audio_streams
    )


def parse_source_facts(
    data: str | Mapping[str, Any], path: Path, audio_streams: Collection[int] = ()
) -> SourceFacts:
    """ffprobe's JSON answer → :class:`SourceFacts`; ``audio_streams``: the indexes of the sound
    streams that the clip uses. What ffprobe does not say ("N/A") is left out.

    The start of a stream that the clip does not use does not count: ffmpeg counts the clip from
    the earliest start of the streams it takes (measured: a transport stream whose sound begins
    0.3 s before its picture gives a clip that begins with the picture at 0.3 s when that sound
    is taken, at 0 when it is not). The delay of the encoder of a sound is not a lead
    (:func:`_start`).
    """
    if isinstance(data, str):
        try:
            payload: Any = json.loads(data)
        except (ValueError, RecursionError) as exc:
            raise ProbeError(
                tr("Réponse de ffprobe illisible pour « {name} ».").format(name=path.name)
            ) from exc
    else:
        payload = data
    if not isinstance(payload, Mapping):
        raise ProbeError(
            tr("Réponse de ffprobe inattendue pour « {name} ».").format(name=path.name)
        )
    streams = [stream for stream in payload.get("streams") or [] if isinstance(stream, Mapping)]
    video = next(
        (
            stream
            for stream in streams
            if stream.get("codec_type") == "video" and not _is_cover(stream)
        ),
        None,
    )
    used = [video] if video is not None else []
    used += [
        stream
        for stream in streams
        if stream.get("codec_type") == "audio" and stream.get("index") in audio_streams
    ]
    starts = [start for start in (_start(stream) for stream in used) if start is not None]
    declared: dict[int, tuple[int, int]] = {}
    codecs: dict[int, str] = {}
    for stream in streams:
        index = stream.get("index")
        if stream.get("codec_type") != "subtitle" or not isinstance(index, int):
            continue
        codecs[index] = str(stream.get("codec_name") or "")
        width, height = _size(stream)
        if width > 0 and height > 0:
            declared[index] = (width, height)
    width, height = _size(video) if video is not None else (0, 0)
    return SourceFacts(
        video_size=(width, height) if width > 0 and height > 0 else None,
        sar=_sar(video.get("sample_aspect_ratio")) if video is not None else Fraction(1),
        origin_s=min(starts, default=0.0),
        declared=declared,
        codecs=codecs,
        delay=parse_delay(payload, path, audio_streams),
    )


def canvas_override(
    codec: str, declared: tuple[int, int] | None, video_size: tuple[int, int] | None
) -> tuple[int, int] | None:
    """The canvas to give ffmpeg for a subtitle stream of ``codec``, or ``None`` to leave the
    choice to ffmpeg: only a VobSub that declares no size (a VOB, a copy made without the header
    of the stream) gets one, 720 × 480 when its video is 480 lines high and 720 × 576 for any other
    (including no video). ``declared``: the size the stream declares, if it does.
    """
    if codec != "dvd_subtitle" or declared:
        return None
    return _DVD_NTSC if video_size is not None and video_size[1] == _NTSC_HEIGHT else _DVD_PAL


def canvas_groups(tracks: Sequence[BitmapTrack], facts: SourceFacts) -> list[CanvasGroup]:
    """``tracks`` grouped by the canvas that each is given (:func:`canvas_override`): one group,
    so one input of ffmpeg, for each canvas, in the order of the first track that has it. Almost
    always one group: a file whose subtitles are all of a kind that declares or does not need a
    canvas.
    """
    grouped: dict[tuple[int, int] | None, list[BitmapTrack]] = {}
    for track in tracks:
        canvas = canvas_override(
            facts.codecs.get(track.stream, ""), facts.declared.get(track.stream), facts.video_size
        )
        grouped.setdefault(canvas, []).append(track)
    return [CanvasGroup(canvas, members) for canvas, members in grouped.items()]


def _is_cover(stream: Mapping[str, Any]) -> bool:
    disposition = stream.get("disposition")
    return isinstance(disposition, Mapping) and disposition.get("attached_pic") == 1


def _start(stream: Mapping[str, Any]) -> float | None:
    """When a stream starts, in seconds, as the clip counts it, or ``None`` if it does not say.

    A file whose sound is AAC or AC-3 starts that sound a little before 0: ``initial_padding``
    samples (1024 of 48 kHz are 21 ms), the delay of the encoder, which the decoder drops. The
    sound is heard, and the clip made from it begins, with the picture (measured: the picture and
    the sound of such a clip start together, to the delay of the AC-3 encoder), so that delay is
    taken off: a lead of the sound over the picture is only what is left of it.
    """
    start = _number(stream.get("start_time"))
    if start is None or stream.get("codec_type") != "audio":
        return start
    padding, rate = stream.get("initial_padding"), _number(stream.get("sample_rate"))
    if isinstance(padding, int) and padding > 0 and rate is not None and rate > 0:
        start += padding / rate
    return start


def _number(value: Any) -> float | None:
    """A time of the answer in seconds (a string, as ffprobe writes it), or ``None``: "N/A", a
    text that is no number, nan, infinity."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _size(stream: Mapping[str, Any]) -> tuple[int, int]:
    """The ``width`` and ``height`` of a stream (0 when not a whole number: "N/A", missing)."""
    width, height = stream.get("width"), stream.get("height")
    if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
        return width, height
    return 0, 0


def _sar(value: Any) -> Fraction:
    """``"32:27"`` → 32/27; not said (``N/A``, ``0:1``, nonsense) → 1."""
    match = _SAR.fullmatch(value) if isinstance(value, str) else None
    if match is None or int(match.group(1)) == 0 or int(match.group(2)) == 0:
        return Fraction(1)
    return Fraction(int(match.group(1)), int(match.group(2)))


# --------------------------------------------------------------------------- #
# The command
# --------------------------------------------------------------------------- #
def _chain(frame: tuple[int, int], rect: Rect) -> str:
    """The filters that turn a subtitle canvas into pictures of ``frame``, with the canvas on
    ``rect`` (see the module's docstring for the reasons of each one)."""
    filters = [
        "format=gbrap",
        "premultiply=inplace=1",
        f"scale={rect.width}:{rect.height}:flags=bicubic",
        "unpremultiply=inplace=1",
        "format=rgba",
    ]
    if rect != Rect(0, 0, *frame):
        filters.append(f"pad={frame[0]}:{frame[1]}:{rect.x}:{rect.y}:color=0x00000000")
    filters.append(_UNIQUE_TIMES)  # the name of a file is its time, in sixteenths of a ms
    return ",".join(filters)


def bitmap_command(
    ffmpeg: str,
    source: Path,
    groups: Sequence[CanvasGroup],
    frame: tuple[int, int],
    rect: Rect,
) -> list[str]:
    """The command that writes the pictures of every track of ``groups`` as PNG files in the
    folder of the track (``<folder>/%d.png``, relative to the folder ffmpeg runs in): an input of
    ``source`` for each group (with its ``-canvas_size``), one output for each track.

    ``frame``: size of the pictures (the frame of the disc); ``rect``: where the canvas goes in
    it. ``-copyts`` keeps the times of the file (see the module's docstring).
    """
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-copyts"]
    graph: list[str] = []
    outputs: list[str] = []
    for number, group in enumerate(groups):
        if group.canvas is not None:
            command += ["-canvas_size", f"{group.canvas[0]}x{group.canvas[1]}"]
        command += ["-i", str(source)]
        for track in group.tracks:
            label = f"s{len(graph)}"
            graph.append(f"[{number}:{track.stream}]{_chain(frame, rect)}[{label}]")
            outputs += [
                "-map", f"[{label}]", "-fps_mode", "passthrough",
                "-c:v", "png", "-pred", "0", "-compression_level", "6",
                "-f", "image2", "-frame_pts", "1", f"{track.folder}/%d.png",
            ]  # fmt: skip
    return [*command, "-filter_complex", ";".join(graph), *outputs]


def _from_start(
    on_fraction: Callable[[float], None] | None, start_s: float, duration_s: float
) -> Callable[[float], None] | None:
    """``on_fraction`` for a run that ffmpeg reports on the clock of the file: it is told how far
    the video of ``duration_s`` that begins at ``start_s`` has come, when what it is given is how
    far ``start_s + duration_s`` has come."""
    if on_fraction is None or start_s <= 0 or duration_s <= 0:
        return on_fraction
    whole = start_s + duration_s

    def report(fraction: float) -> None:
        on_fraction(min(1.0, max(0.0, (fraction * whole - start_s) / duration_s)))

    return report


def drop_dts_noise(line: str) -> bool:
    """Keeps a line of ffmpeg's log out of the tail of a failure when it only says that a picture
    does not come after the one before it, which this extraction lives with (the sink of
    :func:`~bdstyler.encoders.ffmpeg.run_ffmpeg`)."""
    return _SAME_TIME in line


def extract_bitmap_frames(
    source: Path,
    groups: Sequence[CanvasGroup],
    frame: tuple[int, int],
    rect: Rect,
    *,
    duration_s: float,
    folder: Path,
    ffmpeg: str | None = None,
    start_s: float = 0.0,
    on_fraction: Callable[[float], None] | None = None,
    cancel: CancelCheck | None = None,
) -> None:
    """Writes the pictures of every track of ``groups`` in the folder of the track, under
    ``folder`` (made if it is not there; what a folder held of an earlier run is removed), in one
    run of ffmpeg (:func:`bitmap_command`); no track, no run. ``duration_s``: length of the video,
    to report the progress; ``start_s``: where it begins on the clock of the file
    (:attr:`SourceFacts.origin_s`), for ffmpeg reports the times of the file.

    Raises :class:`~bdstyler.encoders.ffmpeg.FfmpegError` (ffmpeg failed, or is older than 5.1)
    and :class:`~bdstyler.tasks.OperationCancelled`, which stops ffmpeg.
    """
    executable = find_ffmpeg(ffmpeg)
    if not any(group.tracks for group in groups):
        return  # nothing to read: ffmpeg would be asked for a graph of nothing
    for group in groups:
        for track in group.tracks:
            made = folder / track.folder
            made.mkdir(parents=True, exist_ok=True)
            for _, stale in frame_files(made):
                stale.unlink()
    whole = start_s + duration_s if start_s > 0 and duration_s > 0 else duration_s
    try:
        run_ffmpeg(
            # ffmpeg runs in ``folder``: a relative path of the source would not lead there
            bitmap_command(executable, source.absolute(), groups, frame, rect),
            duration_s=whole,
            on_fraction=_from_start(on_fraction, start_s, duration_s),
            cancel=cancel,
            cwd=folder,
            stderr_sink=drop_dts_noise,
        )
    except FfmpegError as exc:
        if _NO_FPS_MODE in str(exc):
            raise FfmpegError(
                tr(
                    "Cette version de ffmpeg est trop ancienne pour convertir les sous-titres "
                    "image : il faut la 5.1 ou une plus récente."
                )
            ) from exc
        raise


# --------------------------------------------------------------------------- #
# The pictures
# --------------------------------------------------------------------------- #
def frame_files(folder: Path) -> list[tuple[int, Path]]:
    """The pictures of ``folder`` as (time in ms, file), by time and, at one time, by rank (the
    order of the name, numerically: 9 before 10); what is not named ``<whole number>.png`` is
    left out. The name is the time in sixteenths of a millisecond (see the module's docstring)."""
    found = []
    for path in folder.iterdir():
        match = _FRAME_NAME.fullmatch(path.name)
        if match is not None:
            found.append((int(match.group(1)), path))
    found.sort()
    return [(name // _PER_MS, path) for name, path in found]


def read_png(path: Path, size: tuple[int, int]) -> bytes:
    """The pixels of the PNG file ``path`` as written by :func:`bitmap_command`: see
    :func:`decode_png`. Raises :class:`~bdstyler.subtitles.SubtitleError` if the file cannot be
    read."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise _unreadable(path.name, tr("le fichier ne peut pas être lu")) from exc
    return decode_png(data, size, path.name)


def decode_png(data: bytes, size: tuple[int, int], name: str = "") -> bytes:
    """The pixels (RGBA, 8 bits, ``size[0] * size[1] * 4`` bytes, row after row, straight alpha)
    of a PNG file made by ffmpeg with ``-pred 0``: 8 bits, color type 6, not interlaced, every row
    stored without a filter. Only the standard library: the IDAT chunks are joined and
    inflated, the filter byte that starts each row is taken off.

    Raises :class:`~bdstyler.subtitles.SubtitleError` (``name``: the file, in the message) for
    anything else, a file that is cut short or damaged included.
    """
    width, height = size
    if not data.startswith(_PNG_SIGNATURE):
        raise _unreadable(name, tr("ce n'est pas une image PNG"))
    header: bytes | None = None
    pieces: list[bytes] = []
    position = len(_PNG_SIGNATURE)
    while position + _CHUNK_HEADER.size <= len(data):
        length, kind = _CHUNK_HEADER.unpack_from(data, position)
        body = data[position + 8 : position + 8 + length]
        if len(body) < length:
            break  # cut short: found below
        if kind == b"IHDR":
            header = body
        elif kind == b"IDAT":
            pieces.append(body)
        elif kind == b"IEND":
            break
        position += 12 + length
    if header is None or len(header) != _IHDR.size or not pieces:
        raise _unreadable(name, tr("l'image est incomplète ou abîmée"))
    found_width, found_height, depth, color, _, _, interlace = _IHDR.unpack(header)
    if (found_width, found_height) != (width, height):
        raise _unreadable(
            name,
            tr("sa taille est {found_width} × {found_height} et non {width} × {height}").format(
                found_width=found_width, found_height=found_height, width=width, height=height
            ),
        )
    if (depth, color) != _RGBA_8_BITS or interlace != 0:
        raise _unreadable(name, tr("ce n'est pas une image RGBA de 8 bits non entrelacée"))
    stride = 1 + 4 * width
    expected = stride * height
    try:
        inflater = zlib.decompressobj()
        rows = inflater.decompress(b"".join(pieces), expected + 1)  # bounded: no bomb
    except zlib.error as exc:
        raise _unreadable(name, tr("l'image est incomplète ou abîmée")) from exc
    if len(rows) != expected:
        raise _unreadable(name, tr("l'image est incomplète ou abîmée"))
    if rows[::stride].count(0) != height:  # a row with a filter: not made with -pred 0
        raise _unreadable(name, tr("ses lignes sont filtrées, ce que cette lecture ne gère pas"))
    view = memoryview(rows)
    return b"".join(view[row * stride + 1 : (row + 1) * stride] for row in range(height))


def _unreadable(name: str, detail: str) -> SubtitleError:
    return SubtitleError(
        tr("L'image de sous-titre « {name} » est illisible : {detail}.").format(
            name=name, detail=detail
        )
    )
