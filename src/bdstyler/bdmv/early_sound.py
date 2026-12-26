"""No sound before the first picture of a clip.

A PlayList starts a clip at its first picture (the IN time that ``bdmvkit`` writes). libbluray,
which Kodi reads discs with, takes a packet of sound that starts before that for none of the
clip: it gives it the PID of the padding, 0x1FFF, and keeps its payload. ffmpeg's AC-3 encoder
writes its first packet 256 samples early (its priming), 5 ms before the picture, so that the
first packet of every clip with such a sound, three frames of 32 ms, was lost. FFmpeg, in Kodi,
then took the renamed packets for a stream of their own, and read up to 5 MB ahead to know it:
on a menu with music, whose clip is slow (a few hundred kbit/s), that is about 100 seconds, and
a button acted only once the player had caught up.

A sound that starts at most :data:`MAX_EARLY` before the first picture is delayed to start with
it, which no ear hears. :data:`MAX_EARLY` covers that priming and hardly more: a sound that starts
earlier keeps its times, those of its source (the lead of a camera's sound, or the pictures that
a copy cut in an open GOP leaves out), for delaying it would move the whole track against the
pictures.

Only the time stamps of the PES headers change, in place: the clip keeps its size and its packets.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from bdstyler.bdmv.ats import PACKET_SIZE

__all__ = ["MAX_EARLY", "delay_sound", "early_sound"]

#: The most that a sound is delayed, in ticks of 90 kHz: the priming of an AC-3 encoder, 480, and
#: a margin (under 7 ms in all).
MAX_EARLY = 600
#: The PIDs of the pictures and of the sounds of the clips that BDStyler writes.
_PICTURES = 0x1011
_SOUNDS = range(0x1100, 0x1120)
#: Of the second byte of a transport packet: whether a PES may start in it (payload_unit_start)
#: with a PID of 0x11xx, that of the sounds.
_SOUND_STARTS = bytes(int(byte & 0x5F == 0x51) for byte in range(256))
#: Where the first packet of each stream is looked for: the start of the clip (32 MiB).
_START = 32 * 1024 * 1024 // PACKET_SIZE * PACKET_SIZE
_STAMPS = 1 << 33  # PTS and DTS count modulo this


def _pid(data: bytes | bytearray, at: int) -> int:
    """The PID of the source packet at ``at``."""
    return (data[at + 5] & 0x1F) << 8 | data[at + 6]


def _header(data: bytes | bytearray, at: int) -> int | None:
    """Where the PES header that starts in the source packet at ``at`` is, if it holds a PTS."""
    packet = at + 4
    if data[packet] != 0x47 or not data[packet + 1] & 0x40 or not data[packet + 3] & 0x10:
        return None
    start = packet + 4
    if data[packet + 3] & 0x20:  # an adaptation field comes first
        start += 1 + data[start]
    if start + 14 > at + PACKET_SIZE or data[start : start + 3] != b"\x00\x00\x01":
        return None
    return start if data[start + 7] & 0x80 else None


def _stamp(data: bytes | bytearray, at: int) -> int:
    """The PTS or DTS of the five bytes at ``at``."""
    return (
        ((data[at] >> 1) & 7) << 30
        | data[at + 1] << 22
        | (data[at + 2] >> 1) << 15
        | data[at + 3] << 7
        | data[at + 4] >> 1
    )


def _write_stamp(data: bytearray, at: int, value: int) -> None:
    """Writes ``value`` in the five bytes of a PTS or DTS at ``at``, its first four bits kept."""
    value %= _STAMPS
    data[at : at + 5] = (
        (data[at] & 0xF0) | (value >> 30) << 1 | 1,
        (value >> 22) & 0xFF,
        ((value >> 15) & 0x7F) << 1 | 1,
        (value >> 7) & 0xFF,
        (value & 0x7F) << 1 | 1,
    )


def early_sound(clip: Path) -> dict[int, int]:
    """By PID, how long (90 kHz) each sound of ``clip`` starts before its first picture, for those
    that start at most :data:`MAX_EARLY` before it: what :func:`delay_sound` gives back to them.
    """
    with clip.open("rb") as stream:
        data = stream.read(_START)
    sounds: dict[int, int] = {}
    picture: int | None = None  # the first one shown: not always the first one of the file
    for at in range(0, len(data) - PACKET_SIZE + 1, PACKET_SIZE):
        pid = _pid(data, at)
        if pid != _PICTURES and pid not in _SOUNDS:
            continue
        if (header := _header(data, at)) is None:
            continue
        pts = _stamp(data, header + 9)
        if pid != _PICTURES:
            sounds.setdefault(pid, pts)
        elif picture is None or pts < picture:
            picture = pts
    if picture is None:
        return {}
    return {pid: picture - pts for pid, pts in sounds.items() if 0 < picture - pts <= MAX_EARLY}


def delay_sound(data: bytearray, delays: Mapping[int, int]) -> None:
    """Delays, in place, the PTS and DTS of the PES headers of the streams of ``delays`` (PIDs of
    sounds) in the source packets of ``data``.
    """
    # a whole movie goes through here: only the packets where a PES of a sound may start are read
    starts = bytes(data[5::PACKET_SIZE]).translate(_SOUND_STARTS)
    index = starts.find(1)
    while index >= 0:
        at = index * PACKET_SIZE
        if at + PACKET_SIZE > len(data):
            break
        delay = delays.get(_pid(data, at))
        if delay is not None and (header := _header(data, at)) is not None:
            _write_stamp(data, header + 9, _stamp(data, header + 9) + delay)
            if data[header + 7] & 0x40 and header + 19 <= at + PACKET_SIZE:
                _write_stamp(data, header + 14, _stamp(data, header + 14) + delay)
        index = starts.find(1, index + 1)
