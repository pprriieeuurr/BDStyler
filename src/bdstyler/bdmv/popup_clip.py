"""The files of a pop-up menu on the disc: its clip, and the place that a PlayList gives it.

A pop-up menu is not multiplexed with its movie. Its IG stream
(:mod:`bdstyler.bdmv.popup_stream`) is alone in a small clip of its own, which the PlayList of the
movie names in a *sub-path*; the player reads that clip whole before the movie starts, then shows
the menu when the pop-up key is pressed. This is how the format means a preloaded menu to be
carried, and it suits BDStyler twice: the movie is not touched — no second copy of it to write, and
its packets stay where they are —, and the menu is there from the first picture, from any chapter
and after any jump, where a menu multiplexed at the start of the movie would only be met there.

Three files, or parts of files:

* the **clip** (:func:`clip_of`): a transport stream of 192-byte packets — the tables that a clip
  of a disc has (PAT, PMT, SIT), the clock (PCR) on a stream of its own, and the segments of the
  menu, each in a PES packet of a bounded length. Its menu is there at the very time at which the
  movie starts, as on the discs of the studios: their clocks have nothing in common, but a time
  outside the movie is said to be refused by some players;
* its **information** (:func:`clip_information`): "sub-TS for a sub-path of an interactive graphics
  menu" (application type 5), its times and its only stream;
* in the **PlayList** (:func:`with_popup`): a sub-path of type 3 that plays that clip, and an entry
  of the stream table of each play item that points to it (stream type 2: "a stream of a clip used
  by a sub-path").

Everything here is computed from bytes; nothing is encoded, nothing is probed.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence
from dataclasses import dataclass

from bdstyler.bdmv.popup_stream import Segment
from bdstyler.bdmv.psi import with_crc

__all__ = ["IG_PID", "PopupClip", "clip_information", "clip_of", "movie_start", "with_popup"]

#: PID of the stream of the menu, in its own clip as in a clip of a menu of the disc.
IG_PID = 0x1400
_PMT_PID, _SIT_PID, _PCR_PID, _NULL_PID = 0x0100, 0x001F, 0x1001, 0x1FFF
_IG = 0x91  # stream type, and coding type
_LANGUAGE = b"und"
#: The clock of the arrival times and of the PCR, in Hz; the PTS count in 90 kHz.
_ARRIVAL = 27_000_000
_PER_TICK = 300
#: The packets arrive at 40.6 Mbit/s, under the 48 that a disc may give: one every 1000 ticks
#: (a DVD takes fewer, :data:`bdstyler.bdmv.avchd.POPUP_STEP`).
_STEP = 1000
#: A PCR at least every that many packets, and the tables: 3.7 and 74 ms. The format asks for
#: 100 ms at most; a segment, which nothing interrupts, may add 13 ms to that. Fewer packets
#: between the tables where they arrive slower (:func:`_tables_every`).
_PCR_EVERY, _TABLES_EVERY = 100, 2000
#: From the arrival of the last packet to the decoding of the first segment (90 kHz): 0.1 s.
_LEAD = 9_000
#: How long the clip says that the menu lasts (45 kHz): a second, as the clip of a still menu.
_LASTING = 45_000
#: The clips of a disc are made of aligned units of 32 packets.
_UNIT = 32
_PACKET = 188
#: ``TS_recording_rate``: the 48 Mbit/s of a disc, in bytes a second.
_RECORDING_RATE = 6_000_000


@dataclass(frozen=True, slots=True)
class PopupClip:
    """The transport stream of a menu, and when it is shown on its own clock (45 kHz)."""

    data: bytes
    start: int
    end: int

    @property
    def packets(self) -> int:
        return len(self.data) // (_PACKET + 4)


# --------------------------------------------------------------------------- #
# The transport stream
# --------------------------------------------------------------------------- #
def _tables(step: int = _STEP) -> tuple[tuple[int, bytes], ...]:
    """The PID and the section of each table, as the clips of the discs have them; ``step``: the
    ticks between two packets, which the peak rate that they announce comes from.
    """
    # program 0: the SIT; program 1: the PMT
    programs = struct.pack(">HHHH", 0, 0xE000 | _SIT_PID, 1, 0xE000 | _PMT_PID)
    pat = b"\x00\xb0" + bytes([5 + len(programs) + 4]) + b"\x00\x01\xc1\x00\x00" + programs
    # "HDMV" registration, then the copy control descriptor (copying is not restricted)
    described = b"\x05\x04HDMV" + b"\x88\x04\x0f\xff\xfc\xfc"
    streams = struct.pack(">BHH", _IG, 0xE000 | IG_PID, 0xF000)
    inner = b"\x00\x01\xc1\x00\x00" + struct.pack(">HH", 0xE000 | _PCR_PID, 0xF000 | len(described))
    inner += described + streams
    pmt = b"\x02\xb0" + bytes([len(inner) + 4]) + inner
    # a partial transport stream descriptor (its peak rate, in units of 400 bit/s; nothing is
    # said of the least rate nor of the buffer), then service 1, "running"
    peak = _PACKET * 8 * _ARRIVAL // step // 400
    partial = b"\x63\x08" + (0xC00000 | peak).to_bytes(3, "big") + b"\xff" * 5
    inner = b"\xff\xff\xc1\x00\x00\xf0" + bytes([len(partial)]) + partial + b"\x00\x01\x80\x00"
    sit = b"\x7f\xf0" + bytes([len(inner) + 4]) + inner
    return (0, with_crc(pat)), (_PMT_PID, with_crc(pmt)), (_SIT_PID, with_crc(sit))


class _Mux:
    """Transport packets one after the other, each with the time at which it arrives."""

    def __init__(self, start: int, step: int = _STEP) -> None:
        self.packets: list[bytes] = []
        self._start = start  # when the first one arrives (27 MHz)
        self._step = step  # ticks from a packet to the next
        self._counters: dict[int, int] = {}

    @property
    def clock(self) -> int:
        """When the next packet arrives (27 MHz)."""
        return self._start + self._step * len(self.packets)

    def _put(self, pid: int, rest: bytes, *, starts: bool = False, control: int = 1) -> None:
        """A packet of ``pid``: ``control`` 1, a payload; 2, an adaptation field; 3, both."""
        counter = self._counters.get(pid, 0)
        if control & 1:
            self._counters[pid] = (counter + 1) & 15
        head = bytes([0x47, (0x40 if starts else 0) | pid >> 8, pid & 0xFF, control << 4 | counter])
        packet = head + rest
        assert len(packet) == _PACKET
        self.packets.append(struct.pack(">I", self.clock & 0x3FFFFFFF) + packet)

    def tables(self) -> None:
        for pid, section in _tables(self._step):
            payload = b"\x00" + section  # the section starts right away
            self._put(pid, payload.ljust(_PACKET - 4, b"\xff"), starts=True)

    def pcr(self) -> None:
        """A packet that only carries the clock: it is that of its own arrival."""
        base, extension = divmod(self.clock, _PER_TICK)
        value = (base << 15 | 0x3F << 9 | extension).to_bytes(6, "big")
        field = b"\x10" + value  # the flag of the PCR
        self._put(_PCR_PID, bytes([_PACKET - 5]) + field.ljust(_PACKET - 5, b"\xff"), control=2)

    def pes(self, data: bytes) -> None:
        room = _PACKET - 4
        for at in range(0, len(data), room):
            chunk = data[at : at + room]
            missing = room - len(chunk)
            if not missing:
                self._put(IG_PID, chunk, starts=at == 0)
            else:  # an adaptation field of the size of what is missing
                field = bytes([missing - 1])
                if missing > 1:
                    field += b"\x00" + b"\xff" * (missing - 2)
                self._put(IG_PID, field + chunk, starts=at == 0, control=3)

    def null(self) -> None:
        self._put(_NULL_PID, b"\xff" * (_PACKET - 4))


def _stamp(mark: int, time: int) -> bytes:
    """A PTS or a DTS as a PES header writes it, after its four bits of ``mark``."""
    return bytes(
        [
            mark << 4 | (time >> 30 & 7) << 1 | 1,
            time >> 22 & 0xFF,
            (time >> 15 & 0x7F) << 1 | 1,
            time >> 7 & 0xFF,
            (time & 0x7F) << 1 | 1,
        ]
    )


def _pes(segment: Segment, origin: int) -> bytes:
    """The PES packet of a segment, its times counted from ``origin``."""
    pts, dts = origin + segment.pts, origin + segment.dts
    if pts == dts:
        flags, times = 0x80, _stamp(2, pts)
    else:
        flags, times = 0xC0, _stamp(3, pts) + _stamp(1, dts)
    header = bytes([0x84, flags, len(times)]) + times  # the segment starts with the packet
    payload = bytes([segment.kind]) + struct.pack(">H", len(segment.payload)) + segment.payload
    return b"\x00\x00\x01\xbd" + struct.pack(">H", len(header) + len(payload)) + header + payload


def _tables_every(step: int) -> int:
    """How many packets at most from the tables to the next, at ``step`` ticks a packet: 2000 on a
    Blu-ray, 74 ms; on a DVD 600, 56 ms, so that a segment, longer to arrive there too, cannot
    push them past 100 ms.
    """
    return _TABLES_EVERY if step <= _STEP else _TABLES_EVERY * _STEP * 3 // (step * 4)


def clip_of(segments: Sequence[Segment], movie_start: int, step: int = _STEP) -> PopupClip:
    """The transport stream that carries ``segments``, whose menu is shown at ``movie_start``
    (45 kHz, see :func:`movie_start`), or later if its decoding needs it. Every packet has arrived
    before the first segment is decoded: a player reads the whole clip before it plays the movie.
    ``step``: ticks of 27 MHz from a packet to the next, which sets the rate of arrival.
    """
    size = sum(len(segment.payload) for segment in segments)
    # the packets that it takes, counted wide: a header and a last packet not full per segment
    count = size // (_PACKET - 4) + 3 * len(segments) + 2 * _UNIT
    every = _tables_every(step)
    count += count // _PCR_EVERY + 4 * (count // every)
    arriving = step * count + _PER_TICK * _LEAD  # from the first packet to the first decoding
    # the composition is decoded first and shown last; it is shown on a tick of the 45 kHz clock
    lead = segments[0].pts + segments[0].pts % 2
    origin = max(2 * movie_start - lead, -(-arriving // (2 * _PER_TICK)) * 2)
    mux = _Mux(origin * _PER_TICK - arriving, step)
    mux.tables()
    mux.pcr()
    clocked = tabled = len(mux.packets)
    for segment in segments:
        if len(mux.packets) - tabled >= every:
            mux.tables()
            tabled = len(mux.packets)
        if len(mux.packets) - clocked >= _PCR_EVERY:
            mux.pcr()
            clocked = len(mux.packets)
        mux.pes(_pes(segment, origin + lead - segments[0].pts))
    mux.tables()
    mux.pcr()
    while len(mux.packets) % _UNIT:
        mux.null()
    assert len(mux.packets) <= count
    start = (origin + lead) // 2
    return PopupClip(b"".join(mux.packets), start, start + _LASTING)


# --------------------------------------------------------------------------- #
# The files that describe it
# --------------------------------------------------------------------------- #
def clip_information(clip: PopupClip) -> bytes:
    """The clip information file (``.clpi``) of the menu."""
    kind = b"\x80HDMV" + bytes(25)
    info = struct.pack(">HBBIII", 0, 1, 5, 0, _RECORDING_RATE, clip.packets)
    info += bytes(128) + struct.pack(">H", len(kind)) + kind
    # one arrival clock sequence from packet 0, one system clock sequence in it
    sequence = struct.pack(">BBIBBHIII", 0, 1, 0, 1, 0, _PCR_PID, 0, clip.start, clip.end)
    coding = bytes([_IG]) + _LANGUAGE + b"\x00" + b"0" * 12 + bytes(4)
    program = struct.pack(">BBIHBBHB", 0, 1, 0, _PMT_PID, 1, 0, IG_PID, len(coding)) + coding
    # no entry point map (the clip is read from its start to its end), no clip mark
    parts = [struct.pack(">I", len(part)) + part for part in (info, sequence, program)]
    parts += [bytes(4), bytes(4)]
    offsets, body = [], b""
    for part in parts:
        offsets.append(40 + len(body))
        body += part + bytes(-len(part) % 4)
    addresses = struct.pack(">5I", *offsets[1:], 0)
    return b"HDMV0200" + addresses + bytes(12) + body


def movie_start(playlist: bytes) -> int:
    """The time at which a PlayList starts its movie, on the clock of its first clip (45 kHz)."""
    first = int.from_bytes(playlist[8:12], "big") + 10  # the length of the first play item
    return int.from_bytes(playlist[first + 14 : first + 18], "big")


def with_popup(playlist: bytes, name: str, clip: PopupClip) -> bytes:
    """The PlayList file ``playlist`` with the menu of the clip ``name`` ("00012") as the pop-up
    menu of all its play items.

    ``playlist`` is a file that ``bdmvkit`` has written: no sub-path, no other angle, no IG stream.
    """
    start, marks = struct.unpack(">II", playlist[8:16])
    if playlist[16:20] != bytes(4):
        raise ValueError("a PlayList with an extension is not expected here")
    items, paths = struct.unpack(">HH", playlist[start + 6 : start + 10])
    if paths:
        raise ValueError("the PlayList already has a sub-path")
    position = start + 10
    body = b""
    for _ in range(items):
        length = int.from_bytes(playlist[position : position + 2], "big")
        item = playlist[position + 2 : position + 2 + length]
        position += 2 + length
        body += _with_stream(item)
    single = name.encode("ascii") + b"M2TS"
    single += struct.pack(">IBIIHI", 1 << 1, 0, clip.start, clip.end, 0, 0)
    path = struct.pack(">BBHBB", 0, 3, 0, 0, 1) + struct.pack(">H", len(single)) + single
    content = struct.pack(">HHH", 0, items, 1) + body + struct.pack(">I", len(path)) + path
    made = struct.pack(">I", len(content)) + content
    head = playlist[:8] + struct.pack(">II", start, start + len(made)) + playlist[16:start]
    return head + made + playlist[marks:]


def _with_stream(item: bytes) -> bytes:
    """A play item, its length included, with one more entry in its stream table: the IG stream of
    the clip of the sub-path 0.
    """
    fixed, table = item[:32], item[34:]
    counts = bytearray(table[2:10])
    if counts[3]:
        raise ValueError("the play item already has an IG stream")
    # the entries of the video, of the sound and of the subtitles come before it
    at = 14
    for _ in range(sum(counts[:3])):
        at += 1 + table[at]  # the entry
        at += 1 + table[at]  # its attributes
    counts[3] = 1
    entry = struct.pack(">BBBH4s", 2, 0, 0, IG_PID, b"")  # a stream of a clip of a sub-path
    attributes = bytes([_IG]) + _LANGUAGE + b"\x00"
    added = bytes([len(entry)]) + entry + bytes([len(attributes)]) + attributes
    table = table[:2] + bytes(counts) + table[10:at] + added + table[at:]
    made = fixed + struct.pack(">H", len(table)) + table
    return struct.pack(">H", len(made)) + made
