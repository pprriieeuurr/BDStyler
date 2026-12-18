"""What the tests of the clip command share: the command of a movie, built from the real
functions of the pinned ``bdmvkit`` (no ffmpeg run), and the graph of its video; and the clips
that the tests of the first picture of a copy (``bdmv/idr_start.py``) write packet by packet from
pictures whose stamps they choose, and read again.
"""

from __future__ import annotations

import importlib
import struct
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.bdmvkit_writer import _clip_command, _ClipJob, _ClipTrack
from bdstyler.bdmv.plan import TitlePlan
from bdstyler.models import FieldOrder, VideoFormat

from .conftest import VIDEO_PID, pcr_bytes

FPS = {"23.976": (24000, 1001), "25": (25, 1), "29.97": (30000, 1001)}
#: The filter that gives a picture whose pixels are not square the shape it is shown with, put
#: before the fit (release 1.2.1), in the frame of a 1080 disc and in the one of a 720 disc. Spelled
#: out here, not made by ``bdstyler.bdmv.video_chain.square_pixels``, which it checks.
SQUARE_1080 = (
    "scale=w='if(eq(sar,1),iw,min(1920,max(2,2*round(1080*dar/2))))'"
    ":h='if(eq(sar,1),ih,min(1080,max(2,2*round(1920/dar/2))))',setsar=1"
)
SQUARE_720 = (
    "scale=w='if(eq(sar,1),iw,min(1280,max(2,2*round(720*dar/2))))'"
    ":h='if(eq(sar,1),ih,min(720,max(2,2*round(1280/dar/2))))',setsar=1"
)
#: The rates of a 720 disc: 25 and 29.97 are written at twice their rate there.
FPS_720 = {"23.976": (24000, 1001), "50": (50, 1), "59.94": (60000, 1001)}


def command_for(
    *,
    deinterlace: bool = False,
    field_coding: FieldOrder | None = None,
    fields_built: bool = False,
    frame_pick: int = 1,
    fps: tuple[int, int] = (24000, 1001),
    video_stream: int = 0,
    copy: bool = False,
    tracks: tuple[_ClipTrack, ...] = (_ClipTrack(1, "ac3", 2),),
    draft: bool = False,
    video_bps: int | None = None,
    video_format: VideoFormat = VideoFormat.HD_1080,
    high: bool = False,
    title: TitlePlan | None = None,
) -> list[str]:
    """The ffmpeg command of the clip of a movie at ``fps``, as the writer builds it. ``title``:
    the plan of the movie as the plan layer made it (what ``deinterlace``, ``field_coding``,
    ``fields_built`` and ``frame_pick`` say is then ignored).
    """
    encode: Any = pytest.importorskip("bdmvkit.encode")
    formats = importlib.import_module("bdmvkit.formats")
    if title is None:
        title = TitlePlan(
            number=1,
            source_id="t",
            name="Film",
            source=Path("film.mkv"),
            chapters=(0.0, 600.0),
            audio=(),
            deinterlace=deinterlace,
            field_coding=field_coding,
            fields_built=fields_built,
            frame_pick=frame_pick,
        )
    job = _ClipJob(
        title=title,
        video_stream=video_stream,
        tracks=tracks,
        duration_s=59.5,
        copy=copy,
        video_bps=video_bps,
    )
    return _clip_command(
        encode,
        formats,
        "ffmpeg",
        job,
        Path("out.m2ts"),
        fps=fps,
        draft=draft,
        high=high,
        video_format=video_format,
    )


def graph_of(command: list[str]) -> str:
    return command[command.index("-filter_complex") + 1]


def fit_filter(fps: tuple[int, int]) -> str:
    """What a 1080 clip puts after the filters of the plan: the square pixels, then the fit of
    ``bdmvkit.encode``."""
    encode: Any = pytest.importorskip("bdmvkit.encode")
    return f"{SQUARE_1080},{encode.fit_filter(fps)}"


def x264_params(command: list[str]) -> str:
    """The ``-x264-params`` of a command."""
    return command[command.index("-x264-params") + 1]


# --------------------------------------------------------------------------- #
# BDAV clips written packet by packet, and read again
# --------------------------------------------------------------------------- #
#: The PIDs of the other streams of a clip: the low byte of the first is the video's, the high
#: byte of the second is: a copy that looks at one byte of a PID alone mistakes them for the video.
OTHER_PIDS = (0x1111, 0x1012)
NULL_PID = 0x1FFF
PACKET = 192
UNIT = 32 * PACKET  # a clip is a whole number of these (6144 bytes)


@dataclass(frozen=True)
class ClipPicture:
    """A picture of the video of a clip, in the PES packet that carries it, and what the first
    packet of that PES packet says: its PCR (27 MHz) and its random access flag.
    """

    payload: bytes
    pts: int
    dts: int | None = None
    pcr: int | None = None
    rai: bool = False


def _stamp(marker: int, value: int) -> bytes:
    """A 33-bit time stamp in the five bytes of a PES header (the marker bits around it)."""
    return bytes(
        [
            marker << 4 | (value >> 29) & 0x0E | 1,
            (value >> 22) & 0xFF,
            (value >> 14) & 0xFE | 1,
            (value >> 7) & 0xFF,
            (value << 1) & 0xFE | 1,
        ]
    )


def pes_of(picture: ClipPicture, *, bounded: bool = False) -> bytes:
    """The PES packet of a picture of the video: its PTS (and DTS), its length left at 0 as
    ffmpeg writes it for video, or said when it is ``bounded`` and fits 16 bits.
    """
    stamps = _stamp(3 if picture.dts is not None else 2, picture.pts)
    if picture.dts is not None:
        stamps += _stamp(1, picture.dts)
    body = bytes([0x80, 0xC0 if picture.dts is not None else 0x80, len(stamps)])
    body += stamps + picture.payload
    length = len(body) if bounded and len(body) <= 0xFFFF else 0
    return b"\x00\x00\x01\xe0" + length.to_bytes(2, "big") + body


def bdav_packets(
    pictures: Sequence[ClipPicture],
    *,
    audio_every: int = 0,
    audio_first: int = 0,
    audio_last: int = 0,
    bounded: bool = False,
    first_counter: int = 0,
    pid: int = VIDEO_PID,
) -> list[bytes]:
    """The source packets of the video ``pictures``, one PES packet each, packed as ffmpeg packs
    them: the PCR and the random access flag in an adaptation field of the first packet, the
    stuffing in one of the last. The packets of the sound (another PID) come ``audio_first``
    before the first video packet, one after every ``audio_every`` video packets, and
    ``audio_last`` after the last. Each packet has an ATS of its own and a continuity counter of
    its PID; the one of the video starts at ``first_counter``; the video is on the PID ``pid``.
    """
    packets: list[bytes] = []
    counters = {pid: first_counter, **dict.fromkeys(OTHER_PIDS, 0)}

    def add(pid: int, body: bytes, *, start: bool = False, field: bytes = b"") -> None:
        length = 183 - len(body)  # the length of the adaptation field that fills the packet
        if len(body) == 184:
            assert not field
            control, adaptation = 0x10, b""
        else:
            assert length >= len(field), (length, len(field))
            content = field or (b"\x00" if length else b"")
            control = 0x30
            adaptation = bytes([length]) + content + b"\xff" * (length - len(content))
        index = len(packets)
        ats = struct.pack(">I", (index % 4) << 30 | (1000 * index) % (1 << 30))
        header = bytes([0x47, (0x40 if start else 0) | pid >> 8, pid & 0xFF])
        packets.append(ats + header + bytes([control | counters[pid]]) + adaptation + body)
        counters[pid] = (counters[pid] + 1) & 15

    def sound() -> None:
        add(OTHER_PIDS[len(packets) % 2], len(packets).to_bytes(4, "big") * 46)

    for _ in range(audio_first):
        sound()
    video_packets = 0
    for picture in pictures:
        pes = pes_of(picture, bounded=bounded)
        flags = (0x40 if picture.rai else 0) | (0x10 if picture.pcr is not None else 0)
        field = bytes([flags]) if flags else b""
        if picture.pcr is not None:
            field += pcr_bytes(picture.pcr)
        position = 0
        while position < len(pes):
            body = pes[position : position + 184 - (1 + len(field) if field else 0)]
            add(pid, body, start=not position, field=field)
            position, field = position + len(body), b""
            video_packets += 1
            if audio_every and video_packets % audio_every == 0:
                sound()
    for _ in range(audio_last):
        sound()
    return packets


def bdav_clip(
    path: Path, pictures: Sequence[ClipPicture], *, align: bool = True, **kwargs: Any
) -> Path:
    """A clip of these video pictures (``bdav_packets`` takes the other arguments); ``align``:
    null packets fill the last 6144-byte unit, as the writer of the disc leaves a clip.
    """
    packets = bdav_packets(pictures, **kwargs)
    if align:
        packets += [bytes(4) + bytes([0x47, 0x1F, 0xFF, 0x10]) + b"\xff" * 184] * (
            -len(packets) % 32
        )
    path.write_bytes(b"".join(packets))
    return path


@dataclass(frozen=True)
class Packet:
    """A source packet, read by the book: the 4 bytes of ATS, then the 188 of the transport
    packet (ISO/IEC 13818-1, 2.4.3).
    """

    raw: bytes

    @property
    def ats(self) -> bytes:
        return self.raw[:4]

    @property
    def pid(self) -> int:
        return (self.raw[5] & 0x1F) << 8 | self.raw[6]

    @property
    def start(self) -> bool:
        return bool(self.raw[5] & 0x40)

    @property
    def counter(self) -> int:
        return self.raw[7] & 0x0F

    @property
    def adaptation(self) -> bytes:
        """The adaptation field, without its length byte (``b""`` if there is none)."""
        return self.raw[9 : 9 + self.raw[8]] if self.raw[7] & 0x20 else b""

    @property
    def payload(self) -> bytes:
        if not self.raw[7] & 0x10:
            return b""
        return self.raw[9 + self.raw[8] :] if self.raw[7] & 0x20 else self.raw[8:]


def packets_of(path: Path) -> list[Packet]:
    data = path.read_bytes()
    assert len(data) % PACKET == 0
    return [Packet(data[at : at + PACKET]) for at in range(0, len(data), PACKET)]


def _time(stamp: bytes) -> int:
    return (
        (stamp[0] >> 1 & 7) << 30
        | (stamp[1] << 7 | stamp[2] >> 1) << 15
        | (stamp[3] << 7 | stamp[4] >> 1)
    )


@dataclass(frozen=True)
class VideoUnit:
    """A PES packet of the video of a clip, and the packets that carry it."""

    packets: tuple[Packet, ...]

    @property
    def first(self) -> Packet:
        return self.packets[0]

    @property
    def pes(self) -> bytes:
        return b"".join(packet.payload for packet in self.packets)

    @property
    def pts(self) -> int:
        return _time(self.pes[9:14])

    @property
    def dts(self) -> int | None:
        return _time(self.pes[14:19]) if self.pes[7] & 0x40 else None

    @property
    def picture(self) -> bytes:
        """The bytes of the picture, behind the header of the PES packet."""
        return self.pes[9 + self.pes[8] :]

    @property
    def rai(self) -> bool:
        field = self.first.adaptation
        return bool(field and field[0] & 0x40)

    @property
    def pcr(self) -> bytes | None:
        """The 6 bytes of the PCR of the first packet, if it has one."""
        field = self.first.adaptation
        return field[1:7] if field and field[0] & 0x10 else None


def video_units(packets: Sequence[Packet], pid: int = VIDEO_PID) -> list[VideoUnit]:
    """The PES packets of the video of a clip, in order."""
    groups: list[list[Packet]] = []
    for packet in packets:
        if packet.pid != pid:
            continue
        if packet.start:
            groups.append([])
        groups[-1].append(packet)
    return [VideoUnit(tuple(group)) for group in groups]


def others_of(packets: Sequence[Packet], pid: int = VIDEO_PID) -> list[bytes]:
    """The packets that are neither of the video nor null, as they are."""
    return [packet.raw for packet in packets if packet.pid not in (pid, NULL_PID)]
