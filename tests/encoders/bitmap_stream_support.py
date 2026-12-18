"""Picture subtitle streams for the tests: DVD (``dvd_subtitle``, VobSub) and DVB
(``dvb_subtitle``) tracks made by **ffmpeg's own encoders**, from cues that this repository draws.

Real DVD rips and broadcasts were not available: what the decoder side (``encoders/sub2video.py``,
``core/bitmap_subtitles.py``) is tested on is the output of ``ffmpeg -c:s dvdsub`` and
``-c:s dvbsub``. The encoders of ffmpeg keep four colors of a fixed palette (DVD) and write the
displays and their ends as the formats do, which is what the decoders read back. The cues are
drawn by the renderer without Qt (white text, black outline), recolored to the fill of the cue,
at the size of the canvas of the format (the DVD encoder refuses a picture larger than its
canvas), written as a PGS stream by :func:`~bdstyler.bdmv.pgs_bitmap.write_bitmap_pgs` and
encoded by ffmpeg, optionally with a video of the sizes and times of a DVD or a recording.

The ``bitmap_stream`` fixture of ``tests/conftest.py`` is a :class:`BitmapStreams`: each stream is
made once per session. It skips the test when ffmpeg or the encoder is missing.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Final, NamedTuple

import pytest

from bdstyler.bdmv.pgs import visible_box
from bdstyler.bdmv.pgs_bitmap import BitmapDisplay, quantize_bitmap, write_bitmap_pgs
from bdstyler.raster import subtitles as raster
from bdstyler.subtitles import Picture, SubtitleStyle, parse_srt, screens

__all__ = [
    "CANVASES",
    "CUES",
    "BitmapStreams",
    "Cue",
    "Shown",
    "shown_frames",
]

#: A cue: start (s), end (s), text (SubRip, ``{\an8}`` for the top of the picture), fill color.
Cue = tuple[float, float, str, tuple[int, int, int]]
#: The canvas of each format: a DVD subpicture is 720 wide and 480 (NTSC) or 576 (PAL) high; the
#: DVB encoder of ffmpeg and its decoder use 720 × 576 unless told otherwise.
CANVASES: Final = {"dvd": (720, 480), "dvb": (720, 576)}
_ENCODERS: Final = {"dvd": "dvdsub", "dvb": "dvbsub"}
_CONTAINERS: Final = {"dvd": ("mkv", "vob"), "dvb": ("mkv", "ts")}
#: Four cues of four colors, one near the top of the picture, the last one longest.
CUES: Final[tuple[Cue, ...]] = (
    (1.0, 3.0, "Bonjour à tous", (255, 255, 0)),
    (4.0, 5.5, "Un deuxième", (0, 255, 255)),
    (6.0, 8.0, "{\\an8}En haut", (255, 0, 0)),
    (9.0, 12.0, "Le dernier", (255, 255, 255)),
)
#: Seconds of video made after the last cue.
_TAIL_S: Final = 2.0


class BitmapStreams:
    """Makes the streams (``tmp_path_factory`` folder, ``fonts``: the renderer's fonts)."""

    def __init__(self, folder: Path, fonts: Path) -> None:
        self._folder = folder
        self._fonts = fonts
        self._made: dict[tuple[object, ...], Path] = {}
        self._count = 0
        self._encoders: str | None = None

    def __call__(
        self,
        kind: str = "dvd",
        container: str = "mkv",
        cues: Sequence[Cue] = CUES,
        *,
        canvas: tuple[int, int] | None = None,
        video: tuple[int, int] | None = None,
        aspect: str | None = None,
        offset: float | None = None,
        audio_lead: float | None = None,
        ends: bool = True,
        outline: bool = True,
    ) -> Path:
        """A stream of ``kind`` (``"dvd"`` or ``"dvb"``) in ``container`` (``"mkv"``, ``"vob"``
        for a DVD, ``"ts"`` for DVB), made of ``cues``.

        ``canvas``: the size the cues are drawn at (the format's by default); ``video``: the
        (width, height) of a video of the file (gray, MPEG-2, as long as the cues; a ``vob`` of 480
        or 576 lines takes the rate and the coding of the DVD standard, the muxer starts it at
        0.533 s and the first cue comes a second after it) shown ``aspect`` wide (``"16:9"``:
        what makes the pixels of a DVD 32:27 wide); ``audio_lead``: seconds that its
        sound (a tone, in a ``ts``) begins before the picture; ``offset``: seconds added to every
        time of a ``ts`` (a recording that does not begin at 0); ``ends``: the encoder is told
        the length of each cue (without it, the encoder writes a stop command of 0xFFFF for a
        subtitle, which the decoder takes for an end a long time after it; a subpicture with no
        stop command at all is not made here, see ``vobsub_support.py``); ``outline``: the black
        edge of the letters (without it, the fill alone over a transparent surround).
        """
        if container not in _CONTAINERS[kind]:
            raise ValueError(f"{kind} subtitles go in {_CONTAINERS[kind]}, not {container}")
        size = canvas or CANVASES[kind]
        key = (kind, container, tuple(cues), size, video, aspect, offset, audio_lead, ends, outline)
        if key not in self._made:
            self._made[key] = self._make(
                kind, container, cues, size, video, aspect, offset, audio_lead, ends, outline
            )
        return self._made[key]

    def join(self, *streams: Path) -> Path:
        """One Matroska file with every stream of ``streams`` (each a file of one stream)."""
        key = ("join", *streams)
        if key not in self._made:
            out = self._next("mkv")
            command = [self._ffmpeg(), "-hide_banner", "-nostdin", "-v", "error", "-y"]
            for stream in streams:
                command += ["-i", str(stream)]
            for number in range(len(streams)):
                command += ["-map", str(number)]
            subprocess.run([*command, "-c", "copy", str(out)], check=True, timeout=120)
            self._made[key] = out
        return self._made[key]

    # ----------------------------------------------------------------------- #
    def _make(
        self,
        kind: str,
        container: str,
        cues: Sequence[Cue],
        size: tuple[int, int],
        video: tuple[int, int] | None,
        aspect: str | None,
        offset: float | None,
        audio_lead: float | None,
        ends: bool,
        outline: bool,
    ) -> Path:
        ffmpeg = self._ffmpeg()
        self._need_encoder(ffmpeg, _ENCODERS[kind])
        seconds = max(end for _, end, _, _ in cues) + _TAIL_S
        sup = self._next("sup")
        displays = [
            BitmapDisplay(start, end, quantize_bitmap(self._picture(text, fill, size, outline)))
            for start, end, text, fill in cues
        ]
        write_bitmap_pgs(sup, displays, size=size)
        command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y"]
        maps: list[str] = []
        codecs: list[str] = []
        inputs = 0
        if video is not None:
            width, height = video
            rate = "30000/1001" if (container == "vob" and height == 480) else "25"
            if audio_lead:  # the picture comes later than the sound: its input is delayed
                command += ["-itsoffset", str(audio_lead)]
            source = f"color=c=gray:size={width}x{height}:rate={rate}:duration={seconds}"
            command += ["-f", "lavfi", "-i", source]
            maps += ["-map", f"{inputs}:v"]
            inputs += 1
            codecs += ["-c:v", "mpeg2video", "-b:v", "300k", "-minrate", "300k"]
            codecs += ["-maxrate", "300k", "-bufsize", "1835008"]
            if aspect:  # the shape of the picture as shown: 16:9 makes the pixels of a DVD wide
                codecs += ["-aspect", aspect]
            if audio_lead:
                command += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}"]
                maps += ["-map", f"{inputs}:a"]
                inputs += 1
                codecs += ["-c:a", "mp2"]
        if ends:  # an input option: the encoder is given the length of each cue
            command += ["-fix_sub_duration"]
        command += ["-i", str(sup)]
        maps += ["-map", f"{inputs}:s"]
        codecs += ["-c:s", _ENCODERS[kind]]
        out = self._next(container)
        output: list[str] = []
        if container == "vob":
            sizes = {480: "ntsc-dvd", 576: "pal-dvd"}
            output = ["-target", sizes[video[1]]] if video and video[1] in sizes else ["-f", "vob"]
        elif container == "ts":
            output = ["-f", "mpegts"]
            if offset:
                output += ["-output_ts_offset", str(offset)]
        subprocess.run([*command, *maps, *codecs, *output, str(out)], check=True, timeout=120)
        sup.unlink()
        return out

    def _picture(
        self, text: str, fill: tuple[int, int, int], size: tuple[int, int], outline: bool
    ) -> Picture:
        """The text drawn at ``size`` (the sizes of 1080 lines, scaled), the white of the
        renderer made the ``fill`` and its black outline kept."""
        width, height = size
        scale = height / 1080
        style = SubtitleStyle(
            size_px=round(54 * scale),
            outline_px=3 * scale if outline else 0.0,
            margin_bottom=round(72 * scale),
            margin_top=round(72 * scale),
            margin_side=round(96 * scale),
            frame_width=width,
            frame_height=height,
        )
        cue = parse_srt(f"1\n00:00:00,000 --> 00:00:02,000\n{text}\n").cues
        picture = raster.render_screen(screens(cue)[0].blocks, style, self._fonts)
        assert picture is not None
        rgba = bytearray(picture.rgba)
        white = bytes(picture.rgba[0::4])  # the renderer draws grey levels: red = green = blue
        for channel, value in enumerate(fill):
            rgba[channel::4] = white.translate(bytes(value * level // 255 for level in range(256)))
        return Picture(bytes(rgba), picture.width, picture.height, picture.x, picture.y)

    def _next(self, extension: str) -> Path:
        self._folder.mkdir(parents=True, exist_ok=True)
        self._count += 1
        return self._folder / f"stream{self._count}.{extension}"

    def _ffmpeg(self) -> str:
        executable = shutil.which("ffmpeg")
        if executable is None:
            pytest.skip("ffmpeg not in the PATH")
        return executable

    def _need_encoder(self, ffmpeg: str, name: str) -> None:
        if self._encoders is None:
            done = subprocess.run(
                [ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=60
            )
            self._encoders = done.stdout
        if f" {name} " not in self._encoders:
            pytest.skip(f"this ffmpeg has no {name} encoder")


class Shown(NamedTuple):
    """A picture of an extraction: its time (ms) and where it draws, ``None`` when it is empty."""

    ms: int
    box: tuple[int, int, int, int] | None  # left, top, right, bottom (the last two excluded)


def shown_frames(folder: Path, size: tuple[int, int]) -> list[Shown]:
    """What ``folder`` holds, by time: each picture and the box of its visible pixels."""
    from bdstyler.encoders.sub2video import frame_files, read_png

    shown = []
    for ms, path in frame_files(folder):
        found = visible_box(Picture(read_png(path, size), size[0], size[1], 0, 0))
        box = None if found is None else (found.left, found.top, found.right + 1, found.bottom + 1)
        shown.append(Shown(ms, box))
    return shown
