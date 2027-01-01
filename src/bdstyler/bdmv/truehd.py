"""Dolby TrueHD on a Blu-ray: what ffmpeg and ``bdmvkit`` cannot write of it (EXPERIMENTAL).

A TrueHD track of a Blu-ray carries an AC-3 "core" on its PID as well: the same sound in AC-3, which
the players and the receivers that do not decode TrueHD play. The PES headers tell the two apart by
their ``stream_id_extension``: 0x76 for the core (what FFmpeg looks for, and so what Kodi reads),
0x72 for the TrueHD itself (as tsMuxeR writes it). ffmpeg writes neither: it refuses two streams on
one PID, and gives TrueHD the ``stream_id`` 0xBD and no extension. So the writer has it multiplex
the core on a PID of its own (:data:`CORE_PID`), and :func:`interleave` folds it into the PID of the
TrueHD, packet by packet, before anything else reads the clip.

``bdmvkit`` 0.8.0 does not know TrueHD either: within :func:`truehd_tracks` it takes a sound track
``"truehd"``, with the stream type 0x83 and the frequency codes of a track with a 48 kHz core.

Neither was compared with a disc of a studio, and no player has been tried with them.

No Qt here.
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any, BinaryIO

from bdstyler.bdmv.program_map import remove_streams

__all__ = [
    "CODING_TRUEHD",
    "CORE_PID",
    "RATE_CODES",
    "TrueHdError",
    "interleave",
    "truehd_tracks",
]

#: The coding type of a TrueHD track, and its stream type in the program map table.
CODING_TRUEHD = 0x83
#: The sampling frequency codes of a TrueHD track, which has its 48 kHz core: 48 kHz alone, then
#: 96 and 192 kHz beside 48.
RATE_CODES = {48_000: 1, 96_000: 14, 192_000: 12}
#: Where ffmpeg writes the core of the first sound track before it is folded in; that of sound
#: track ``k`` (from 0) is at ``CORE_PID + k``. Nothing of a Blu-ray uses these PIDs.
CORE_PID = 0x1F00

#: The stream_id_extension of the TrueHD, of its core, and of the AC-3 that ffmpeg writes.
_EXTENSION_TRUEHD = 0x72
_EXTENSION_CORE = 0x76
_EXTENSION_AC3 = 0x71

#: A packet of a clip: 4 bytes of arrival time, then 188 of transport stream, that starts with 0x47.
_PACKET = 192
_SYNC = 0x47
#: A null packet, without its arrival time (the writer gives every packet one afterwards).
_NULL = bytes([_SYNC, 0x1F, 0xFF, 0x10]) + b"\xff" * 184
#: Packets of a clip come in aligned units of 6144 bytes: libbluray drops what follows the last one.
_ALIGNED_PACKETS = 32
#: Bytes read at once.
_CHUNK = 16_384 * _PACKET
#: The part of the folding, on the progress, that writes the packets: the rest reads the clip again
#: for its program map tables.
_WRITING_SHARE = 0.7

#: Two discs written at once must not restore each other's functions.
_LOCK = threading.Lock()
_users = 0
_originals: list[tuple[Any, Any]] = []


class TrueHdError(ValueError):
    """The clip is not as ffmpeg writes it: the core cannot be folded into the TrueHD."""


# --------------------------------------------------------------------------- #
# bdmvkit
# --------------------------------------------------------------------------- #
@contextmanager
def truehd_tracks() -> Iterator[None]:
    """Within this context, ``bdmvkit`` takes a sound track ``"truehd"`` (see the module)."""
    global _users
    names = ("formats", "disc", "playlist", "program")
    modules: list[Any] = [importlib.import_module(f"bdmvkit.{name}") for name in names]
    formats = modules[0]
    with _LOCK:
        if not _users:
            original: Callable[..., int] = formats.rate_code

            def rate_code(coding: int, rate: int = 48_000) -> int:
                if coding != CODING_TRUEHD:
                    return original(coding, rate)
                if rate not in RATE_CODES:
                    error: Any = importlib.import_module("bdmvkit.errors").BdmvError
                    raise error(f"{rate} Hz: a TrueHD track runs at 48, 96 or 192 kHz")
                return RATE_CODES[rate]

            # the modules that import it by name have their own reference
            for module in modules:
                _originals.append((module, module.rate_code))
                module.rate_code = rate_code
            formats.CODECS["truehd"] = CODING_TRUEHD  # a dictionary that the others share
        _users += 1
    try:
        yield
    finally:
        with _LOCK:
            _users -= 1
            if not _users:
                for module, function in _originals:
                    module.rate_code = function
                _originals.clear()
                del formats.CODECS["truehd"]


# --------------------------------------------------------------------------- #
# The clip
# --------------------------------------------------------------------------- #
def interleave(
    clip: Path, cores: Mapping[int, int], on_fraction: Callable[[float], None] | None = None
) -> None:
    """Folds into each TrueHD track of ``clip`` the AC-3 core that ffmpeg wrote on a PID of its
    own: ``cores`` gives, by that PID, the PID of the track. The clip is written again beside
    itself, then takes its place; its program map tables no longer name the cores.

    ``on_fraction`` gets the fraction done (0 to 1), and may raise to stop the work, which then
    leaves the clip as it was. Raises
    :class:`TrueHdError` for a clip that is not as ffmpeg writes it, and :class:`OSError`.
    """
    total = clip.stat().st_size
    if total == 0 or total % _PACKET:
        raise TrueHdError(f"{clip.name}: not a clip of 192-byte packets")
    target = clip.with_name(clip.name + ".truehd")
    folding = _Folding(cores)

    def advance(fraction: float) -> None:
        if on_fraction is not None:
            on_fraction(fraction)

    try:
        with clip.open("rb") as source, target.open("wb") as out:
            done = 0
            rest = b""
            while data := source.read(_CHUNK):
                done += len(data)
                rest = folding.fold(rest + data, out)
                advance(_WRITING_SHARE * done / total)
            if rest:
                raise TrueHdError(f"{clip.name}: a TrueHD PES is cut short at the end")
            while out.tell() % (_ALIGNED_PACKETS * _PACKET):
                out.write(b"\x00\x00\x00\x00" + _NULL)
        damaged: type[Exception] = importlib.import_module("bdmvkit.errors").BdmvError
        try:
            remove_streams(
                str(target),
                set(cores),
                on_fraction=lambda done: advance(_WRITING_SHARE + (1.0 - _WRITING_SHARE) * done),
            )
        except damaged as exc:  # a program map table that cannot be read or made again
            raise TrueHdError(f"{clip.name}: {exc}") from exc
        target.replace(clip)
    finally:
        target.unlink(missing_ok=True)


class _Folding:
    """The folding of the cores into their TrueHD tracks, a piece of the clip after the other."""

    def __init__(self, cores: Mapping[int, int]) -> None:
        self._cores = dict(cores)  # PID of a core → PID of its track
        self._pids = frozenset(cores) | frozenset(cores.values())
        # the continuity counter of the last packet of each track: the next is 0
        self._counters = dict.fromkeys(cores.values(), 15)
        # of the low byte of a PID: whether a packet may be one of these (a quick look)
        lows = {pid & 0xFF for pid in self._pids}
        self._low = bytes(int(byte in lows) for byte in range(256))

    def fold(self, data: bytes, out: BinaryIO) -> bytes:
        """Writes to ``out`` the packets of ``data`` (whole ones) with the cores folded in, and
        returns those that are left: a PES of TrueHD whose end is not in ``data``.
        """
        buffer = bytearray(data)
        marks = bytes(buffer[6::_PACKET]).translate(self._low)
        replaced: dict[int, bytes] = {}  # position of a packet → what takes its place
        pes: list[int] = []  # positions of the packets of the TrueHD PES being gathered
        track = size = gathered = 0
        index = marks.find(1)
        while index >= 0:
            at = index * _PACKET
            pid = (buffer[at + 5] & 0x1F) << 8 | buffer[at + 6]
            if pid in self._pids:
                if buffer[at + 4] != _SYNC:
                    raise TrueHdError("the clip has lost its synchronization")
                if pes and pid != track:
                    raise TrueHdError("a PES of TrueHD is interleaved with another stream")
                if pid in self._cores:
                    self._core(buffer, at, self._cores[pid])
                else:
                    payload = _payload(buffer, at)
                    if buffer[at + 5] & 0x40:  # a PES starts
                        if pes or len(payload) < 6:
                            raise TrueHdError("a PES of TrueHD is cut short")
                        track, gathered = pid, 0
                        size = 6 + int.from_bytes(payload[4:6], "big")
                    elif not pes:
                        raise TrueHdError("a packet of TrueHD comes outside of a PES")
                    pes.append(at)
                    gathered += len(payload)
                    if gathered >= size:
                        replaced.update(self._repacked(buffer, pes, pid, size))
                        pes = []
            index = marks.find(1, index + 1)
        cut = pes[0] if pes else len(buffer)
        written = 0
        for at in sorted(replaced):
            out.write(buffer[written:at])
            out.write(replaced[at])
            written = at + _PACKET
        out.write(buffer[written:cut])
        return data[cut:]  # as read: only the packets before were changed

    def _core(self, buffer: bytearray, at: int, track: int) -> None:
        """Moves, in place, the packet of a core at ``at`` to the PID of its track, and marks the
        PES that starts in it as a core.
        """
        if buffer[at + 5] & 0x40:
            extension = _extension_at(buffer, at)
            if extension is None or buffer[extension] != _EXTENSION_AC3:
                raise TrueHdError("the PES of a core is not that of an AC-3 of a Blu-ray")
            buffer[extension] = _EXTENSION_CORE
        buffer[at + 5] = buffer[at + 5] & 0xE0 | track >> 8
        buffer[at + 6] = track & 0xFF
        if buffer[at + 7] & 0x10:  # only a packet with a payload counts
            self._counters[track] = (self._counters[track] + 1) % 16
        buffer[at + 7] = buffer[at + 7] & 0xF0 | self._counters[track]

    def _repacked(
        self, buffer: bytearray, positions: list[int], pid: int, size: int
    ) -> dict[int, bytes]:
        """The packets of the PES of TrueHD that those at ``positions`` hold, its header made that
        of a Blu-ray: by position, what takes the place of each (more packets where the header
        does not fit any longer).
        """
        pes = b"".join(_payload(buffer, at) for at in positions)[:size]
        new = _extended(pes, _EXTENSION_TRUEHD)
        packets: list[bytes] = []
        offset = 0
        for number, at in enumerate(positions):
            fields = _fields(buffer, at)
            chunk = new[offset : offset + _room(fields)]
            offset += len(chunk)
            packets.append(
                self._packet(buffer[at : at + 8], fields, chunk, number == 0, pid) if chunk else b""
            )
        header = buffer[positions[-1] : positions[-1] + 8]
        while offset < len(new):
            chunk = new[offset : offset + 184]
            offset += len(chunk)
            packets[-1] += self._packet(header, b"", chunk, False, pid)
        return dict(zip(positions, packets, strict=True))

    def _packet(
        self, header: bytearray, fields: bytes, chunk: bytes, start: bool, pid: int
    ) -> bytes:
        """A packet of ``pid`` that carries ``chunk``, made from the ``header`` of one of its own
        (arrival time, priority), with the adaptation ``fields`` that it had, and stuffing.
        """
        stuffing = _room(fields) - len(chunk)
        if fields:
            adaptation = bytes([len(fields) + stuffing]) + fields + b"\xff" * stuffing
        elif stuffing == 1:
            adaptation = b"\x00"
        elif stuffing:
            adaptation = bytes([stuffing - 1, 0x00]) + b"\xff" * (stuffing - 2)
        else:
            adaptation = b""
        self._counters[pid] = (self._counters[pid] + 1) % 16
        flags = (0x40 if start else 0) | header[5] & 0x20 | pid >> 8
        control = (0x30 if adaptation else 0x10) | self._counters[pid]
        packet = bytes(header[:4]) + bytes([_SYNC, flags, pid & 0xFF, control])
        return packet + adaptation + chunk


def _room(fields: bytes) -> int:
    """The bytes of payload that a packet with the adaptation ``fields`` holds."""
    return 184 - (1 + len(fields)) if fields else 184


def _payload_start(buffer: bytearray, at: int) -> int | None:
    """Where the payload of the packet at ``at`` starts; ``None``: it has none."""
    if not buffer[at + 7] & 0x10:
        return None
    return at + 8 + (1 + buffer[at + 8] if buffer[at + 7] & 0x20 else 0)


def _payload(buffer: bytearray, at: int) -> bytes:
    start = _payload_start(buffer, at)
    return b"" if start is None else bytes(buffer[start : at + _PACKET])


def _fields(buffer: bytearray, at: int) -> bytes:
    """The flags and the fields of the adaptation field of the packet at ``at``, without its
    stuffing (empty: it says nothing).
    """
    if not buffer[at + 7] & 0x20 or not buffer[at + 8]:
        return b""
    adaptation = bytes(buffer[at + 9 : at + 9 + buffer[at + 8]])
    flags = adaptation[0]
    if not flags:
        return b""
    length = 1
    length += 6 if flags & 0x10 else 0  # PCR
    length += 6 if flags & 0x08 else 0  # OPCR
    length += 1 if flags & 0x04 else 0  # splice countdown
    if flags & 0x02:  # private data
        length += 1 + adaptation[length]
    if flags & 0x01:  # extension
        length += 1 + adaptation[length]
    return adaptation[:length]


def _optional_size(flags: int) -> int:
    """The bytes that the fields that the second flags byte of a PES header announces take,
    its extension apart.
    """
    size = {0x80: 5, 0xC0: 10}.get(flags & 0xC0, 0)  # PTS, PTS and DTS
    size += 6 if flags & 0x20 else 0  # ESCR
    size += 3 if flags & 0x10 else 0  # ES rate
    size += 1 if flags & 0x08 else 0  # trick mode
    size += 1 if flags & 0x04 else 0  # copy information
    size += 2 if flags & 0x02 else 0  # CRC
    return size


def _extended(pes: bytes, extension: int) -> bytes:
    """The PES of TrueHD ``pes`` as ffmpeg writes it (stream_id 0xBD, no extension), with the
    stream_id 0xFD and the ``extension`` of a Blu-ray: 3 bytes more in its header.
    """
    if len(pes) < 9 or pes[:4] != b"\x00\x00\x01\xbd":
        raise TrueHdError("a PES of TrueHD is not as ffmpeg writes it")
    length = int.from_bytes(pes[4:6], "big")
    first, second, header = pes[6], pes[7], pes[8]
    used = _optional_size(second)
    if not length or second & 0x01 or used > header:
        raise TrueHdError("a PES of TrueHD is not as ffmpeg writes it")
    return (
        b"\x00\x00\x01\xfd"
        + (length + 3).to_bytes(2, "big")
        + bytes([first, second | 0x01, header + 3])
        + pes[9 : 9 + used]
        + bytes([0x01, 0x81, extension])  # PES_extension_flag_2, its length (1), the extension
        + pes[9 + used :]  # stuffing of the header, then the sound
    )


def _extension_at(buffer: bytearray, at: int) -> int | None:
    """Where the stream_id_extension of the PES that starts in the packet at ``at`` is; ``None``:
    it has none.
    """
    start = _payload_start(buffer, at)
    end = at + _PACKET
    if start is None or start + 9 > end or buffer[start : start + 4] != b"\x00\x00\x01\xfd":
        return None
    if not buffer[start + 7] & 0x01:
        return None
    position = start + 9 + _optional_size(buffer[start + 7])
    if position + 3 > end or buffer[position] & 0xF0 or not buffer[position] & 0x01:
        return None  # only PES_extension_flag_2, as ffmpeg writes it
    return position + 2 if buffer[position + 1] & 0x7F else None
