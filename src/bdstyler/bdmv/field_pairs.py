"""The two fields of a frame put back in one PES packet in a copied video (issue 41).

A video coded as field pictures (PAFF, as some 1080i recordings are) that ffmpeg copies from a
transport stream keeps each field in a PES packet of its own, with its own time stamp, half a frame
after the other: ffmpeg's parser splits a pair even when the source carried both fields in one
packet (a Matroska or MP4 file that holds a pair in one block is copied as one packet, and needs no
join). A disc has one PES packet a frame, both fields in it — what tsMuxeR writes — and a player may
play a clip of one field a packet at twice its speed, its sound at the right one: most likely what
an Xbox One was reported to do (issue 41).

:func:`join_field_pairs` rewrites such a clip in place: the second field of each frame goes on in
the PES packet of the first one. No transport packet is added, removed or moved, so the arrival
times and the bit rate stay as they were: the header of the second field's PES packet becomes
stuffing of the adaptation field (the PCR that it may carry is kept), and the packet no longer
starts a PES packet. Two fields are a frame when they have the same ``frame_num`` and opposite
parities, and the second is not an IDR picture (H.264, § 7.4.1.2.4). A clip whose pictures do
not then go from one frame to a later one by their time stamps is refused: no rewriting would
make its pictures shown in their time.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import BinaryIO

from bdstyler.bdmv.h264 import (
    FieldSlice,
    H264Error,
    NalType,
    Sps,
    complementary_fields,
    nal_units,
    parse_field,
    parse_sps,
)
from bdstyler.bdmv.pes_check import read_timestamp
from bdstyler.bdmv.video_copy import VIDEO_PID, VideoCopyError
from bdstyler.core.chapters import format_timecode
from bdstyler.i18n import tr
from bdstyler.models import FrameRate
from bdstyler.tasks import TaskContext

__all__ = ["field_pairs_problem", "join_field_pairs"]

_PACKET = 192  # source packet: 4 bytes of ATS, then 188 bytes of transport
_CHUNK_PACKETS = 16_384  # ≈ 3 MiB read at once
_START_CODE = b"\x00\x00\x01"
_TICKS = 90_000  # PTS clock
_WRAP = 1 << 33  # the time stamps are 33 bits long
#: How far from a whole number of frames a step between two time stamps may be: a source whose
#: times are in milliseconds (Matroska) rounds them by less than 1 ms.
_SLACK = _TICKS // 1000


@dataclass(slots=True)
class _Pes:
    """A video PES packet as it is read: where it starts, its header and the stream it carries."""

    at: int  # offset in the file of the source packet that opens it
    header: int  # bytes of the PES header
    length: int  # PES_packet_length; 0: not said
    time: int | None  # its DTS, else its PTS, at 90 kHz
    stream: bytearray


@dataclass(frozen=True, slots=True)
class _Join:
    """A second field to put in the PES packet of the first one."""

    first: int  # offset of the source packet that opens the PES packet of the first field
    second: int  # the same, of the second field
    header: int  # bytes of the PES header of the second field
    added: int  # bytes of stream that the first PES packet takes


def join_field_pairs(
    clip: Path, frame_rate: FrameRate, *, pid: int = VIDEO_PID, context: TaskContext | None = None
) -> int:
    """Puts the two fields of each frame of the video stream ``pid`` of ``clip`` in one PES
    packet, rewriting the clip in place, and returns how many frames were so joined (0: none was
    split). ``frame_rate``: the rate of the frames of the clip; ``context``: progress and
    cancellation. Raises :class:`~bdstyler.bdmv.video_copy.VideoCopyError` if the clip cannot be
    rewritten so, or if the time stamps of its pictures then do not go from one frame to a later
    one (a clip that the rewriting leaves unfit: it is to be deleted).
    """
    step = (context or TaskContext()).window(
        0.0, 1.0, tr("Réunion des trames de chaque image : {name}").format(name=clip.name)
    )
    joins = _second_fields(clip, pid, _period(frame_rate), step)
    with clip.open("r+b") as stream:
        for number, join in enumerate(joins):
            _rewrite(stream, join)
            if not number % 1024:
                step(0.8 + 0.2 * number / len(joins))
    step(1.0)
    return len(joins)


def field_pairs_problem(
    clip: Path, frame_rate: FrameRate, *, pid: int = VIDEO_PID, context: TaskContext | None = None
) -> str | None:
    """Why :func:`join_field_pairs` would refuse ``clip``, in words; ``None`` if it would not. The
    clip is only read; ``context``: cancellation.
    """
    check = (context or TaskContext()).check
    try:
        _second_fields(clip, pid, _period(frame_rate), lambda _done: check())
    except VideoCopyError as exc:
        return str(exc)
    return None


def _period(frame_rate: FrameRate) -> Fraction:
    """The length of a frame, in ticks of the PTS clock."""
    return Fraction(_TICKS * frame_rate.denominator, frame_rate.numerator)


def _video_packets(
    clip: Path, pid: int, step: Callable[[float], None]
) -> Iterator[tuple[int, bytes]]:
    """(offset in the file, source packet) of each packet of stream ``pid`` with a payload."""
    size = clip.stat().st_size
    high, low = pid >> 8, pid & 0xFF
    done = 0
    with clip.open("rb") as stream:
        while chunk := stream.read(_PACKET * _CHUNK_PACKETS):
            for base in range(0, len(chunk) - _PACKET + 1, _PACKET):
                ours = chunk[base + 5] & 0x1F == high and chunk[base + 6] == low
                if ours and chunk[base + 7] & 0x10:  # with a payload
                    yield done + base, chunk[base : base + _PACKET]
            done += len(chunk)
            step(done / size * 0.8 if size else 0.8)


def _payload(packet: bytes | bytearray) -> int:
    """Where the payload of a source packet starts, behind the adaptation field if it has one."""
    return 8 + (1 + packet[8] if packet[7] & 0x20 else 0)


def _video_pes(clip: Path, pid: int, step: Callable[[float], None]) -> Iterator[_Pes]:
    """The PES packets of stream ``pid``, one at a time."""
    pes: _Pes | None = None
    for at, packet in _video_packets(clip, pid, step):
        start = _payload(packet)
        if not packet[5] & 0x40:  # the continuation of a PES packet
            if pes is not None:
                pes.stream += packet[start:]
            continue
        if pes is not None:
            yield pes
        head = packet[start:]
        if len(head) < 9 or head[:3] != _START_CODE or len(head) < 9 + head[8]:
            pes = None  # no PES header to rewrite: left as it is
            continue
        header = 9 + head[8]
        time = None
        if head[7] & 0xC0 == 0xC0 and header >= 19:  # a DTS behind the PTS
            time = read_timestamp(head[14:19])
        elif head[7] & 0x80 and header >= 14:
            time = read_timestamp(head[9:14])
        pes = _Pes(at, header, head[4] << 8 | head[5], time, bytearray(head[header:]))
    if pes is not None:
        yield pes


def _fields(stream: bytearray, sps: Sps | None) -> tuple[list[FieldSlice | None], Sps | None]:
    """For each picture that starts in ``stream``, the field that it is (``None``: a frame, or a
    header that does not say), read with the SPS in force: a stream may change its SPS as it goes
    (two recordings one after the other). ``sps``: the one in force where ``stream`` starts.
    Returns the fields, and the SPS in force where ``stream`` ends. A picture ahead of the first
    SPS is not counted.
    """
    fields: list[FieldSlice | None] = []
    for start, end in nal_units(stream):
        kind = stream[start] & 0x1F
        if kind == NalType.SPS:
            with suppress(H264Error):  # the one before stays in force
                sps = parse_sps(bytes(stream[start:end]))
        elif (
            kind in (NalType.SLICE, NalType.IDR)
            and sps is not None
            and end - start > 1
            and stream[start + 1] & 0x80  # first_mb_in_slice = 0: it opens a picture
        ):
            fields.append(parse_field(bytes(stream[start : min(end, start + 64)]), sps))
    return fields, sps


def _second_fields(
    clip: Path, pid: int, period: Fraction, step: Callable[[float], None]
) -> list[_Join]:
    """The second fields that are in a PES packet of their own, behind their first field, in
    file order. Raises :class:`VideoCopyError` if the times of the pictures that are left (the
    PES packets of the joined clip) do not each go a whole number of frames, of ``period`` ticks
    each, further.
    """
    sps: Sps | None = None
    open_field: tuple[FieldSlice, int] | None = None  # a first field alone, and its packet
    origin: int | None = None  # the time of the first picture
    previous: int | None = None  # the time of the last picture
    joins: list[_Join] = []
    for pes in _video_pes(clip, pid, step):
        fields, sps = _fields(pes.stream, sps)
        if len(fields) != 1 or fields[0] is None:  # a frame, or both fields already
            open_field = None
        elif open_field is not None and complementary_fields(open_field[0], fields[0]):
            joins.append(_Join(open_field[1], pes.at, pes.header, len(pes.stream)))
            open_field = None
            continue  # its time goes with the first field
        else:
            open_field = (fields[0], pes.at)
        if pes.time is None:
            continue
        if previous is not None:
            gap = (pes.time - previous) % _WRAP
            frames = round(gap / period)
            if gap >= _WRAP // 2 or frames < 1 or abs(gap - frames * period) > _SLACK:
                assert origin is not None
                elapsed = (previous - origin) % _WRAP
                raise VideoCopyError(
                    tr(
                        "les deux trames de chaque image ne peuvent pas être réunies : les "
                        "horodatages ne vont pas d'une image à la suivante (vers {time})"
                    ).format(time=format_timecode(elapsed * 1000 // _TICKS))
                )
        else:
            origin = pes.time
        previous = pes.time
    return joins


def _rewrite(stream: BinaryIO, join: _Join) -> None:
    """Puts the second field of ``join`` in the PES packet of the first one, in the file."""
    stream.seek(join.second)
    packet = bytearray(stream.read(_PACKET))
    start = _payload(packet)
    payload = bytes(packet[start + join.header :])
    if not payload:  # the packet held the PES header alone: no multiplexer does that
        raise VideoCopyError(
            tr(
                "les deux trames de ses images ne peuvent pas être réunies dans un même paquet : "
                "l'en-tête d'un paquet occupe à lui seul un paquet de transport"
            )
        )
    field = bytearray(packet[9:start]) if packet[7] & 0x20 else bytearray()
    room = _PACKET - 9 - len(payload)  # bytes of the adaptation field behind its length byte
    if field:
        field[0] &= ~0x40 & 0xFF  # no place to start decoding in the middle of a picture
    elif room:
        field = bytearray(1)  # its flags: none
    field += b"\xff" * (room - len(field))
    packet[5] &= ~0x40 & 0xFF  # no PES packet starts here any more
    packet[7] |= 0x30  # an adaptation field, then the payload
    packet[8] = room
    packet[9:] = field + payload
    stream.seek(join.second)
    stream.write(packet)

    stream.seek(join.first)
    packet = bytearray(stream.read(_PACKET))
    start = _payload(packet)
    length = packet[start + 4] << 8 | packet[start + 5]
    if length:  # a length that is said counts the second field too, if it fits its 16 bits
        total = length + join.added
        packet[start + 4 : start + 6] = (total if total <= 0xFFFF else 0).to_bytes(2, "big")
        stream.seek(join.first)
        stream.write(packet)
