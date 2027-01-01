"""A program map table (PMT) that runs over its transport packet, read and retyped whole: a
complement to ``bdmvkit``.

The PMT of a clip lists its streams, 5 bytes and their descriptors each. The table of a movie with
many sound and subtitle tracks does not fit in one transport packet, and ffmpeg writes it over as
many as it needs: 357 bytes in two packets with 12 AC-3 tracks and 24 subtitles, 737 bytes in five
with the 32 sounds and 32 subtitles that a Blu-ray title holds at most (ffmpeg keeps up to about
1 kB of table, which holds them all).

``bdmvkit`` 0.8.0 reads the first packet of a table only. ``m2ts.stream_pids``, with which
``Disc.write`` and :mod:`bdstyler.bdmv.disc_720` check the tracks of each clip, failed after all
the encoding, with an ``IndexError`` or by not seeing the last tracks, and
``m2ts.set_stream_types``, which declares a DTS-HD track as such in the table, refuses one that
runs over its packet. ``bdmvkit`` has no option for this, and its pinned version is left as it
is: while a disc is written, both functions are replaced, in ``bdmvkit.m2ts`` and in the modules
that import them by name (:func:`whole_program_maps`).

No Qt here.
"""

from __future__ import annotations

import importlib
import os
import threading
from collections.abc import Callable, Collection, Iterator, Mapping
from contextlib import contextmanager
from typing import Any, BinaryIO, NamedTuple

__all__ = ["remove_streams", "set_stream_types", "stream_pids", "whole_program_maps"]

#: Two discs written at once must not restore each other's functions.
_LOCK = threading.Lock()

#: The PID of the PMT of the clips of a disc (``bdmvkit.formats.PMT_PID``).
_PMT_PID = 0x0100
#: A packet of a clip: 4 bytes of arrival time, then 188 of transport stream, that starts with 0x47.
_PACKET = 192
_SYNC = 0x47


class _Section(NamedTuple):
    """A section of a PSI table, from its table id to its CRC, and where its bytes are."""

    data: bytearray
    #: (offset in the file, length) of each part of it, one per packet, in order.
    pieces: list[tuple[int, int]]


def _payload(packet: bytes, pid: int) -> tuple[int, bool] | None:
    """Where the payload of a packet of ``pid`` starts, and whether a section starts in it;
    ``None`` for a packet of another PID, without a payload, or out of synchronization.
    """
    if packet[4] != _SYNC or (packet[5] & 0x1F) << 8 | packet[6] != pid or not packet[7] & 0x10:
        return None
    start = 8 + (1 + packet[8] if packet[7] & 0x20 else 0)
    return start, bool(packet[5] & 0x40)


def _section_at(stream: BinaryIO, offset: int, pid: int) -> _Section | None:
    """The section of ``pid`` that starts in the packet at ``offset`` of the clip, gathered from
    that packet and those of the same PID that follow it; ``None`` when it is cut short. The
    position of the file is left unspecified.
    """
    stream.seek(offset)
    data = bytearray()
    pieces: list[tuple[int, int]] = []
    at = offset
    while len(packet := stream.read(_PACKET)) == _PACKET:
        if found := _payload(packet, pid):
            start, begins = found
            if at == offset:
                start += 1 + packet[start]  # the pointer field
            elif begins:
                return None  # the next section starts before this one has ended
            part = packet[start:]
            data += part
            pieces.append((at + start, len(part)))
            if len(data) >= 3:
                whole = 3 + ((data[1] & 0x0F) << 8 | data[2])
                if len(data) >= whole:
                    return _Section(data[:whole], pieces)
        at += _PACKET
    return None


def _entries(section: bytearray) -> Iterator[int]:
    """Where each stream of a PMT section is described: its stream type, its PID and the length of
    its descriptors, which follow.
    """
    end = len(section) - 4  # the CRC follows the streams
    at = 12 + ((section[10] & 0x0F) << 8 | section[11])
    while at + 5 <= end:
        yield at
        at += 5 + ((section[at + 3] & 0x0F) << 8 | section[at + 4])


def stream_pids(path: str, pmt_pid: int = _PMT_PID) -> dict[int, int]:
    """``bdmvkit.m2ts.stream_pids``: ``{PID: stream type}`` of the streams that the first program
    map table of the clip names, all the packets of the table read.
    """
    with open(path, "rb") as stream:
        offset = 0
        while len(packet := stream.read(_PACKET)) == _PACKET:
            found = _payload(packet, pmt_pid)
            if found is not None and found[1]:
                section = _section_at(stream, offset, pmt_pid)
                if section is None or len(section.data) < 16:
                    break
                data = section.data
                return {
                    (data[at + 1] & 0x1F) << 8 | data[at + 2]: data[at] for at in _entries(data)
                }
            offset += _PACKET
    raise _error(f"{path}: no program map table (PID {pmt_pid:#06x})")


def set_stream_types(
    path: str, types: Mapping[int, int], pmt_pid: int = _PMT_PID, chunk: int = 1 << 22
) -> None:
    """``bdmvkit.m2ts.set_stream_types``: gives the streams of ``types`` (``{PID: stream type}``)
    their types in every program map table of the clip, in place, its CRC made again, whatever
    number of packets a table runs over. The clip is read a piece at a time and only the packets
    of its tables are written.
    """
    crc32: Callable[[bytes], int] = importlib.import_module("bdmvkit.igs").crc32
    head = bytes([_SYNC, 0x40 | pmt_pid >> 8, pmt_pid & 0xFF])  # (a section starts in it)
    chunk -= chunk % _PACKET
    made: dict[bytes, bytes] = {}  # a table comes again all along a clip: retyped once
    with open(path, "r+b") as stream:
        position = 0
        while data := stream.read(chunk):
            found = data.find(head)
            while found >= 0:
                start = found - 4  # the arrival time comes first
                if start >= 0 and start % _PACKET == 0:
                    _retype(stream, position + start, types, pmt_pid, crc32, made)
                found = data.find(head, found + 1)
            position += len(data)
            stream.seek(position)


def remove_streams(
    path: str,
    pids: Collection[int],
    pmt_pid: int = _PMT_PID,
    on_fraction: Callable[[float], None] | None = None,
) -> None:
    """Takes the streams of ``pids`` out of every program map table of the clip, in place, its CRC
    made again: what a table no longer holds is stuffing. For the packets of a stream that has
    been folded into another (:mod:`bdstyler.bdmv.truehd`). ``on_fraction`` gets the fraction of
    the clip read (0 to 1), and may raise to stop the work.
    """
    crc32: Callable[[bytes], int] = importlib.import_module("bdmvkit.igs").crc32
    head = bytes([_SYNC, 0x40 | pmt_pid >> 8, pmt_pid & 0xFF])  # (a section starts in it)
    made: dict[bytes, bytes] = {}
    size = os.path.getsize(path)
    with open(path, "r+b") as stream:
        position = 0
        while data := stream.read(1 << 22):
            data = data[: len(data) - len(data) % _PACKET]
            found = data.find(head)
            while found >= 0:
                start = found - 4  # the arrival time comes first
                if start >= 0 and start % _PACKET == 0:
                    _without(stream, position + start, pids, pmt_pid, crc32, made)
                found = data.find(head, found + 1)
            position += len(data)
            stream.seek(position)
            if on_fraction is not None and size:
                on_fraction(position / size)
            if not data:
                break


def _without(
    stream: BinaryIO,
    offset: int,
    pids: Collection[int],
    pmt_pid: int,
    crc32: Callable[[bytes], int],
    made: dict[bytes, bytes],
) -> None:
    """Takes the streams of ``pids`` out of the program map that starts in the packet at
    ``offset``; ``made`` keeps what each table already met becomes.
    """
    section = _section_at(stream, offset, pmt_pid)
    if section is None:
        raise _error("a program map table is cut short")
    before = bytes(section.data)
    after = made.get(before)
    if after is None:
        shorter = _shortened(before, pids, crc32)
        after = made[before] = shorter + b"\xff" * (len(before) - len(shorter))
    if after == before:
        return
    written = 0
    for where, length in section.pieces:
        stream.seek(where)
        stream.write(after[written : written + length])
        written += length


def _shortened(data: bytes, pids: Collection[int], crc32: Callable[[bytes], int]) -> bytes:
    """A program map section without the streams of ``pids``, its length and CRC made again;
    ``data`` itself when it is no program map or names none of them.
    """
    if len(data) < 16 or data[0] != 2:  # not a program map table
        return data
    if crc32(data[:-4]).to_bytes(4, "big") != data[-4:]:
        raise _error("a program map table does not match its checksum")
    section = bytearray(data)
    kept = bytearray(data[: 12 + ((data[10] & 0x0F) << 8 | data[11])])
    for at in _entries(section):
        if (section[at + 1] & 0x1F) << 8 | section[at + 2] not in pids:
            kept += data[at : at + 5 + ((data[at + 3] & 0x0F) << 8 | data[at + 4])]
    if len(kept) + 4 == len(data):
        return data
    length = len(kept) + 4 - 3  # what follows the length field, the CRC included
    kept[1] = kept[1] & 0xF0 | length >> 8
    kept[2] = length & 0xFF
    return bytes(kept) + crc32(bytes(kept)).to_bytes(4, "big")


def _retype(
    stream: BinaryIO,
    offset: int,
    types: Mapping[int, int],
    pmt_pid: int,
    crc32: Callable[[bytes], int],
    made: dict[bytes, bytes],
) -> None:
    """Sets the stream types of the program map that starts in the packet at ``offset``;
    ``made`` keeps what each table already met becomes.
    """
    section = _section_at(stream, offset, pmt_pid)
    if section is None:
        raise _error("a program map table is cut short")
    before = bytes(section.data)
    after = made.get(before)
    if after is None:
        after = made[before] = _retyped(before, types, crc32)
    if after == before:
        return
    written = 0
    for where, length in section.pieces:
        stream.seek(where)
        stream.write(after[written : written + length])
        written += length


def _retyped(data: bytes, types: Mapping[int, int], crc32: Callable[[bytes], int]) -> bytes:
    """A program map section with the stream types of ``types``, its CRC made again; ``data``
    itself when it is no program map or nothing changes.
    """
    if len(data) < 16 or data[0] != 2:  # not a program map table
        return data
    # a table that does not match its checksum was not gathered or written whole: rewriting it
    # would give it a right checksum over wrong streams
    if crc32(data[:-4]).to_bytes(4, "big") != data[-4:]:
        raise _error("a program map table does not match its checksum")
    new = bytearray(data)
    for at in _entries(new):
        pid = (new[at + 1] & 0x1F) << 8 | new[at + 2]
        if pid in types:
            new[at] = types[pid]
    if new == data:
        return data
    new[-4:] = crc32(bytes(new[:-4])).to_bytes(4, "big")
    return bytes(new)


def _error(message: str) -> Exception:
    """``bdmvkit``'s own error, which the writer turns into its message."""
    error: Exception = importlib.import_module("bdmvkit.errors").BdmvError(message)
    return error


@contextmanager
def whole_program_maps() -> Iterator[None]:
    """Within this context, ``bdmvkit`` reads and retypes the program map tables of the clips
    whole, whatever number of packets they run over (see the module).
    """
    m2ts: Any = importlib.import_module("bdmvkit.m2ts")
    disc: Any = importlib.import_module("bdmvkit.disc")
    nav: Any = importlib.import_module("bdmvkit.nav")
    replaced = (
        (m2ts, "stream_pids", stream_pids),
        (m2ts, "set_stream_types", set_stream_types),
        (disc, "stream_pids", stream_pids),
        (nav, "stream_pids", stream_pids),
        (nav, "set_stream_types", set_stream_types),
    )
    with _LOCK:
        originals = [(module, name, getattr(module, name)) for module, name, _ in replaced]
        for module, name, function in replaced:
            setattr(module, name, function)
        try:
            yield
        finally:
            for module, name, function in originals:
                setattr(module, name, function)
