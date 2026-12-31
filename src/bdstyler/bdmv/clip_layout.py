"""The clips of the movies laid out as the clips of a disc, EXPERIMENTAL (issue #41).

ffmpeg makes a clip as a broadcast stream rather than as a clip of a disc: the clock (PCR) is in
the packets of the video, the PAT names no SIT, the PMT says nothing of the video, there is an
SDT, the video PES packets do not say their length, a PES packet of sound holds several frames,
and the times start near 1.4 s. An Xbox One played the video of such a clip, copied from a 1080i
recording, at twice its speed, and the same video in a clip of tsMuxeR at its speed (issue #41).
Which of these differences matters is not known: no Xbox has been tried here, and the variants of
the clip that changed some of them did not help. So a movie clip now has them all as tsMuxeR
writes them: :data:`MUX_OPTIONS` asks ffmpeg for the times, for the PCR often enough and for the
packets of the sounds, and :func:`lay_out`, after every other pass on the clip and before
``bdmvkit`` reads it, rewrites its transport packets:

* the PCR in packets of its own, on PID 0x1001, which the PMT names (and the CLIPINF:
  :func:`declare_clock`);
* the video declared in the PMT (the HDMV video registration descriptor: format, frame rate,
  16:9), the AC-3 and LPCM sounds described as tsMuxeR describes them (DTS and PGS have no
  descriptor), and no language: the players of discs take them from the CLIPINF and the
  playlists;
* program 0 in the PAT, which names a SIT (PID 0x001F) in place of the SDT, the first one after
  the first PMT, and the transport stream 0;
* the length of each video PES packet, where its field can hold it (65535 bytes at most);
* the alignment flag (data_alignment_indicator) of each PES packet of video and of sound: each
  starts with a picture or with a frame;
* no random access indicator on the packets of the sounds and of the subtitles (the video keeps
  its own, from which ``bdmvkit`` makes the entry map of the CLIPINF).

The pictures and the sounds are not touched, nor their times, nor those of the PCR; the arrival
times are set from the PCR afterwards (:mod:`bdstyler.bdmv.ats`). The clips of the menus are left
as they are. The clip is rewritten in place: it grows (the PCR packets, about 3 kB a second, and
a PMT packet here and there), and what is not yet written is held in memory, so that a disc needs
the room of one copy of each clip and no more. Running it again changes nothing. No Qt here.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import BinaryIO

from bdstyler.bdmv.ats import PACKET_SIZE
from bdstyler.bdmv.psi import sit_section, with_crc
from bdstyler.i18n import tr
from bdstyler.tasks import TaskContext

__all__ = ["MUX_OPTIONS", "SERVICE_NAME", "LayoutError", "declare_clock", "lay_out"]

#: A service name of its own for the clips that ffmpeg writes: else their SDT takes the title of
#: the source, which can be long (two packets; past 255 bytes ffmpeg refuses to write the clip).
SERVICE_NAME = ("-metadata", "service_name=BDStyler")

#: What ffmpeg is asked for the clip of a movie: the PCR 0.5 s ahead of the decoding (tsMuxeR's
#: 500 ms), and asked again every 60 ms (else, with these times, a 23.976 copy from Matroska could
#: get it only every 125 ms, past the 100 ms of a transport stream), one frame of sound in each
#: PES packet, times that start at 600 s, as tsMuxeR's (599 s, and twice the mux delay, which
#: ffmpeg adds), and the service name (which the layout does not keep: it replaces the SDT).
MUX_OPTIONS = (
    "-muxdelay", "0.5", "-pcr_period", "60", "-pes_payload_size", "0", "-output_ts_offset", "599",
    *SERVICE_NAME,
)  # fmt: skip

_PAT_PID, _SDT_PID, _SIT_PID, _PMT_PID = 0x0000, 0x0011, 0x001F, 0x0100
_PCR_PID, _VIDEO_PID = 0x1001, 0x1011
_SOUND_PIDS = range(0x1100, 0x1120)
_PG_PIDS = range(0x1200, 0x1220)
_H264, _LPCM, _AC3 = 0x1B, 0x80, 0x81  # stream types of a PMT
_SYNC = 0x47
_TS = PACKET_SIZE - 4  # a transport packet, after the 4 bytes of its arrival time
#: Packets read at once (≈ 3 MiB).
_CHUNK = 16_384 * PACKET_SIZE
_LANGUAGE = 0x0A  # the tag of the ISO 639 language descriptor

#: Of the second byte of a transport packet: a PES or a section may start in it, or its PID is
#: below 0x200 (PAT, SDT, SIT, PMT).
_STARTS_OR_TABLES = bytes(bool(byte & 0x40 or byte & 0x1F <= 1) for byte in range(256))
#: Of the fourth byte: there is an adaptation field, which may hold a PCR.
_ADAPTATION = bytes(bool(byte & 0x20) for byte in range(256))
#: Of the second and third bytes: the PID of the video.
_VIDEO_HIGH = bytes(byte & 0x1F == _VIDEO_PID >> 8 for byte in range(256))
_VIDEO_LOW = bytes(byte == _VIDEO_PID & 0xFF for byte in range(256))


class LayoutError(ValueError):
    """The clip is not one that ffmpeg multiplexes, as the layout expects it."""


def lay_out(
    clip: Path, *, video: tuple[int, int], peak_bps: int, context: TaskContext | None = None
) -> None:
    """Lays the clip ``clip`` of a movie out as a disc has it, in place (see the module).

    ``video``: the (video format, frame rate) codes of its CLIPINF; ``peak_bps``: what the disc
    carries at most, which its SIT says. A cancellation leaves a clip that is of no use.
    """
    context = context or TaskContext()
    size = clip.stat().st_size
    if not size or size % PACKET_SIZE:
        raise _broken(clip.name, 0)
    layout = _Layout(clip.name, video, peak_bps, _first_sounds(clip, context))
    with clip.open("r+b") as stream:
        read = 0
        while read < size:
            context.check()
            stream.seek(read)
            data = stream.read(min(_CHUNK, size - read))
            if not data or len(data) % PACKET_SIZE:
                raise _broken(clip.name, read // PACKET_SIZE)
            read += len(data)
            layout.apply(stream, layout.chunk(data))
            layout.flush(stream, read)
        layout.close(stream)


def declare_clock(clip: Path) -> None:
    """Gives the CLIPINF of ``clip``, a file of ``BDMV/STREAM``, and its backup the PCR PID that
    its PMT names, where :func:`lay_out` has given the clock a PID of its own: ``bdmvkit`` looks
    for the clock in the packets of the video, and names the video for want of it.
    """
    if _clock_pid(clip) != _PCR_PID:
        return
    bdmv = clip.parents[1]
    for folder in (bdmv / "CLIPINF", bdmv / "BACKUP" / "CLIPINF"):
        path = folder / f"{clip.stem}.clpi"
        if not path.is_file():
            continue
        data = bytearray(path.read_bytes())
        # SequenceInfo: its length and a byte kept in reserve; one arrival clock sequence (its
        # first packet, its number of system clock sequences); one system clock sequence, with
        # the PCR PID at its head
        at = int.from_bytes(data[8:12], "big")
        if data[at + 5 : at + 6] != b"\x01" or data[at + 10 : at + 11] != b"\x01":
            raise LayoutError(
                tr("{name} : information de clip (CLPI) inattendue").format(name=path.name)
            )
        data[at + 12 : at + 14] = _PCR_PID.to_bytes(2, "big")
        path.write_bytes(data)


def _broken(name: str, packet: int) -> LayoutError:
    message = tr("{name} : le clip ne peut pas être mis en forme comme sur un disque (paquet {at})")
    return LayoutError(message.format(name=name, at=packet))


def _pid(data: bytes | bytearray, at: int) -> int:
    return (data[at + 5] & 0x1F) << 8 | data[at + 6]


def _payload_at(data: bytes | bytearray, at: int) -> int:
    """Where the payload of the source packet at ``at`` starts: after its adaptation field."""
    return at + 8 + (1 + data[at + 8] if data[at + 7] & 0x20 else 0)


def _or(one: bytes, other: bytes) -> bytes:
    both = int.from_bytes(one, "big") | int.from_bytes(other, "big")
    return both.to_bytes(len(one), "big")


def _and(one: bytes, other: bytes) -> bytes:
    both = int.from_bytes(one, "big") & int.from_bytes(other, "big")
    return both.to_bytes(len(one), "big")


def _first_sounds(clip: Path, context: TaskContext) -> dict[int, bytes]:
    """The first bytes of the first PES packet of each AC-3 and LPCM sound of ``clip``, from which
    its descriptor is made. A sound may start late: the clip is read as far as all those that its
    first PMT names have started.
    """
    found: dict[int, bytes] = {}
    table = b""
    with clip.open("rb") as stream:
        while data := stream.read(_CHUNK):
            context.check()
            table = table or _first_table(data)
            for at in range(0, len(data) - PACKET_SIZE + 1, PACKET_SIZE):
                pid = _pid(data, at)
                if pid in _SOUND_PIDS and pid not in found and data[at + 5] & 0x40:
                    start = _payload_at(data, at)
                    if start + 9 <= at + PACKET_SIZE and data[start : start + 3] == b"\x00\x00\x01":
                        payload = start + 9 + data[start + 8]  # after the header of the PES
                        found[pid] = data[payload : min(payload + 8, at + PACKET_SIZE)]
            if table and _described_sounds(table) <= found.keys():
                break
    return found


def _described_sounds(table: bytes) -> set[int]:
    """The PIDs of the sounds of the PMT ``table`` that get a descriptor made from their frames."""
    return {
        (stream[1] & 0x1F) << 8 | stream[2]
        for stream, _ in _streams(table, len(table) - 4)
        if stream[0] in (_AC3, _LPCM)
    }


def _clock_pid(clip: Path) -> int | None:
    """The PCR PID that the first PMT of ``clip`` names; ``None`` without one at its start."""
    with clip.open("rb") as stream:
        table = _first_table(stream.read(_CHUNK))
    return (table[8] & 0x1F) << 8 | table[9] if table else None


# --------------------------------------------------------------------------- #
# The tables
# --------------------------------------------------------------------------- #
def _first_table(data: bytes) -> bytes:
    """The first PMT section of the source packets of ``data``, whole; ``b""`` without one."""
    section = bytearray()
    for at in range(0, len(data) - PACKET_SIZE + 1, PACKET_SIZE):
        if _pid(data, at) != _PMT_PID:
            continue
        start = _payload_at(data, at)
        if data[at + 5] & 0x40:
            section = bytearray()
            start += 1 + data[start]  # the pointer field
        elif not section:
            continue
        section += data[start : at + PACKET_SIZE]
        if len(section) >= 3:
            whole = 3 + ((section[1] & 0x0F) << 8 | section[2])
            if len(section) >= whole:
                return bytes(section[:whole])
    return b""


def _streams(section: bytes, end: int) -> Iterator[tuple[bytes, bytes]]:
    """Each stream of the PMT ``section``, whose list of them ends at ``end``: its type and PID as
    written (3 bytes), and its descriptors.
    """
    at = 12 + ((section[10] & 0x0F) << 8 | section[11])
    while at + 5 <= end:
        size = (section[at + 3] & 0x0F) << 8 | section[at + 4]
        yield section[at : at + 3], section[at + 5 : at + 5 + size]
        at += 5 + size


def _descriptors(data: bytes) -> Iterator[bytes]:
    at = 0
    while at + 2 <= len(data):
        end = at + 2 + data[at + 1]
        yield data[at:end]
        at = end


def _has(descriptors: list[bytes], added: bytes) -> bool:
    """Whether ``descriptors`` hold one of the kind of ``added``: the same tag, and for a
    registration the same format.
    """
    return any(
        one[0] == added[0] and (one[0] != 0x05 or one[2:6] == added[2:6]) for one in descriptors
    )


def _descriptor(kind: int, pid: int, video: tuple[int, int], first: bytes) -> bytes:
    """The descriptor that tsMuxeR gives a stream of this type and PID, whose first PES packet of
    sound starts with ``first``; nothing for a stream that it does not describe.
    """
    if pid == _VIDEO_PID and kind == _H264:  # "HDMV": the codes of the video, 16:9
        return b"\x05\x08HDMV\xff\x1b" + bytes([video[0] << 4 | video[1], 0x3F])
    if kind == _AC3 and len(first) >= 7 and first[:2] == b"\x0b\x77":
        # the AC-3 audio stream descriptor (ATSC A/52), from the first frame: sample rate and
        # version; rate and surround mode; service and channels
        rate, version = first[4] >> 6, first[5] >> 3
        frame_size, service, mode = first[4] & 0x3F, first[5] & 7, first[6] >> 5
        surround = first[6] >> 3 & 3 if mode == 2 else 0
        coded = [rate << 5 | version, frame_size >> 1 << 2 | surround, service << 5 | mode << 1]
        return bytes([0x81, 4, *coded, 0])
    if kind == _LPCM and len(first) >= 4:  # "HDMV": channels, sample rate and depth
        channels, rate, depth = first[2] >> 4, first[2] & 0x0F, first[3] >> 6
        presentation = channels if channels in (1, 3) else 6  # mono, stereo, more
        return b"\x05\x08HDMV\xff\x80" + bytes([presentation << 4 | rate, depth << 6 | 0x3F])
    return b""


def _laid_out_table(section: bytes, video: tuple[int, int], sounds: Mapping[int, bytes]) -> bytes:
    """The PMT ``section`` as a disc has it: the PCR on a PID of its own, the video declared, the
    sounds described, no language descriptor (tsMuxeR writes none in the clips of a disc). Without
    them the table of a disc of 32 sounds and 32 subtitles stays well within what a PMT holds.
    """
    body = section[:-4]  # without its CRC
    made = bytearray(body[: 12 + ((body[10] & 0x0F) << 8 | body[11])])
    made[8:10] = (0xE000 | _PCR_PID).to_bytes(2, "big")
    for stream, descriptors in _streams(body, len(body)):
        pid = (stream[1] & 0x1F) << 8 | stream[2]
        described = [one for one in _descriptors(descriptors) if one[0] != _LANGUAGE]
        added = _descriptor(stream[0], pid, video, sounds.get(pid, b""))
        if added and not _has(described, added):
            described.append(added)
        data = b"".join(described)
        made += stream + (0xF000 | len(data)).to_bytes(2, "big") + data
    length = len(made) + 4 - 3  # what follows the length, CRC included
    made[1], made[2] = made[1] & 0xF0 | length >> 8, length & 0xFF
    return with_crc(bytes(made))


# --------------------------------------------------------------------------- #
# The pass
# --------------------------------------------------------------------------- #
class _Layout:
    """The pass of :func:`lay_out`: the chunks of the clip laid out one after the other into
    :attr:`out`, which is written to the file as the reading goes ahead of it.
    """

    def __init__(
        self, name: str, video: tuple[int, int], peak_bps: int, sounds: Mapping[int, bytes]
    ) -> None:
        self.name = name
        self.video = video
        self.sounds = sounds
        self.sit = sit_section(peak_bps // 400)
        self.out = bytearray()  # laid out, not yet in the file
        self.written = 0  # bytes of the layout already in the file
        self.seen = 0  # packets of the clip read before the chunk
        self._sit_counter = 0
        self._first_sit = b""  # the SIT that comes before the first PMT, held until after it
        self._mapped = False  # a PMT has been written
        self._pmt: bytearray | None = None  # the PMT section being gathered
        self._pmt_next = 0  # the packet that its next part must be in
        self._pmt_counter: int | None = None  # that of the PMT packets written
        self._tables: dict[bytes, bytes] = {}  # each PMT section met, as laid out
        self._length_at: int | None = None  # where the length of the open video PES goes
        self._length = 0  # the bytes of its payload so far

    def chunk(self, data: bytes) -> list[tuple[int, bytes]]:
        """Lays out the source packets of ``data``, the ones that follow those already given, at
        the end of :attr:`out`; returns the bytes to write over the layout, at their offset in it
        (the length of a video PES packet, which is known at its end).
        """
        packets = bytearray(data)
        count = len(data) // PACKET_SIZE
        if data[4::PACKET_SIZE].count(_SYNC) != count:
            raise _broken(self.name, self.seen)
        high = data[5::PACKET_SIZE]
        marked = _or(high.translate(_STARTS_OR_TABLES), data[7::PACKET_SIZE].translate(_ADAPTATION))
        video = _and(high.translate(_VIDEO_HIGH), data[6::PACKET_SIZE].translate(_VIDEO_LOW))
        base = self.written + len(self.out)  # where the chunk goes in the layout
        grown = 0  # what the changes before the packet have added to the chunk
        changes: list[tuple[int, int, bytes]] = []  # (from, to, what takes their place)
        patches: list[tuple[int, bytes]] = []
        counted = stuffed = 0  # video packets counted for the open PES from there, their stuffing
        index = marked.find(1)
        while index >= 0:
            at = index * PACKET_SIZE
            pid = _pid(packets, at)
            starts = packets[at + 5] & 0x40
            made: bytes | None = None  # what takes the place of the packet, if anything does
            if pid == _VIDEO_PID:
                if starts:
                    if self._length_at is not None:
                        self._length += video.count(1, counted, index) * (_TS - 4) - stuffed
                        patches.append(self._closed())
                    counted, stuffed = index, 0
                if packets[at + 7] & 0x20:
                    stuffed += 1 + packets[at + 8]
                    if packets[at + 8] >= 7 and packets[at + 9] & 0x10:
                        clock = self._take_clock(packets, at)
                        changes.append((at, at, clock))
                        grown += len(clock)
                if starts:
                    header = self._align(packets, at, self.seen + index)
                    self._length_at, self._length = base + header + 4 + grown, 0
            elif pid in _SOUND_PIDS:
                if starts:
                    self._align(packets, at, self.seen + index)
                    self._clear_random_access(packets, at)
            elif pid in _PG_PIDS:
                if starts:
                    self._clear_random_access(packets, at)
            elif pid == _PAT_PID:
                self._name_sit(packets, at, self.seen + index)
            elif pid == _SDT_PID:  # every packet of it goes, one SIT in place of each table
                made = b""
                if starts:
                    made = self._sit_packet(bytes(packets[at : at + 4]))
                    if not self._mapped:  # tsMuxeR starts with PAT, PMT, then SIT
                        self._first_sit, made = self._first_sit + made, b""
            elif pid == _PMT_PID:
                section = self._pmt_part(packets, at, self.seen + index)
                made = b""
                if section is not None:
                    made = self._pmt_packets(bytes(packets[at : at + 4]), section)
                    made += self._first_sit
                    self._first_sit = b""
            if made is not None:
                changes.append((at, at + PACKET_SIZE, made))
                grown += len(made) - PACKET_SIZE
            index = marked.find(1, index + 1)
        if self._length_at is not None:
            self._length += video.count(1, counted, count) * (_TS - 4) - stuffed
        view = memoryview(packets)
        done = 0
        for start, end, new in changes:
            self.out += view[done:start]
            self.out += new
            done = end
        self.out += view[done:]
        self.seen += count
        return patches

    def apply(self, stream: BinaryIO, patches: list[tuple[int, bytes]]) -> None:
        """Writes the ``patches`` over the layout, in :attr:`out`, in the file or across both."""
        for offset, value in patches:
            filed = max(0, min(len(value), self.written - offset))  # already in the file
            if filed:
                stream.seek(offset)
                stream.write(value[:filed])
            if filed < len(value):
                at = offset + filed - self.written
                self.out[at : at + len(value) - filed] = value[filed:]

    def flush(self, stream: BinaryIO, limit: int) -> None:
        """Writes what :attr:`out` holds up to ``limit``, the end of what has been read."""
        size = min(len(self.out), limit - self.written)
        if size > 0:
            stream.seek(self.written)
            stream.write(self.out[:size])
            del self.out[:size]
            self.written += size

    def close(self, stream: BinaryIO) -> None:
        """Ends the layout: the length of the last video PES packet, what is left to write, and
        the null packets that fill the last unit of the clip.
        """
        if self._pmt is not None or not self._mapped:  # cut in a PMT, or without one
            raise _broken(self.name, self.seen)
        if self._length_at is not None:
            self.apply(stream, [self._closed()])
        stream.seek(self.written)
        stream.write(self.out)
        self.written += len(self.out)
        self.out.clear()
        _fill_unit(stream, self.written)

    # ------------------------------------------------------------------ packets
    def _closed(self) -> tuple[int, bytes]:
        """The length of the video PES packet that ends here, at its offset; 0 ("not said")
        where the field cannot hold it.
        """
        assert self._length_at is not None
        length = self._length - 6  # without the start code, the stream id and the field itself
        at, self._length_at = self._length_at, None
        return at, (length if length <= 0xFFFF else 0).to_bytes(2, "big")

    @staticmethod
    def _take_clock(packets: bytearray, at: int) -> bytes:
        """Takes the PCR out of the adaptation field of the video packet at ``at`` (what follows
        it in the field moves up, stuffing fills its end) and returns a packet of its own for it.
        """
        pcr = bytes(packets[at + 10 : at + 16])
        end = at + 9 + packets[at + 8]
        packets[at + 10 : end] = packets[at + 16 : end] + b"\xff" * 6
        packets[at + 9] &= 0xEF  # the flag of the PCR
        head = bytes([_SYNC, _PCR_PID >> 8, _PCR_PID & 0xFF, 0x20, _TS - 5, 0x10])
        return bytes(packets[at : at + 4]) + head + pcr + b"\xff" * (_TS - 12)

    def _align(self, packets: bytearray, at: int, number: int) -> int:
        """Sets the alignment flag of the PES header that starts in the packet at ``at``, the
        ``number``th of the clip, and returns where that header starts.
        """
        start = _payload_at(packets, at)
        if start + 9 > at + PACKET_SIZE or packets[start : start + 3] != b"\x00\x00\x01":
            raise _broken(self.name, number)
        packets[start + 6] |= 0x04
        return start

    @staticmethod
    def _clear_random_access(packets: bytearray, at: int) -> None:
        """Clears the random access indicator of the packet at ``at``: ffmpeg sets it on each PES
        packet of a sound or of a subtitle, tsMuxeR on none.
        """
        if packets[at + 7] & 0x20 and packets[at + 8]:  # an adaptation field, with its flags
            packets[at + 9] &= 0xBF

    def _name_sit(self, packets: bytearray, at: int, number: int) -> None:
        """Adds program 0, the SIT, to the PAT that starts in the packet at ``at``, and names the
        transport stream 0, as tsMuxeR does.
        """
        start = _payload_at(packets, at)
        start += 1 + packets[start]  # the pointer field
        end = start + 3 + ((packets[start + 1] & 0x0F) << 8 | packets[start + 2])
        if not packets[at + 5] & 0x40 or packets[start] != 0 or end > at + PACKET_SIZE:
            raise _broken(self.name, number)
        programs = bytes(packets[start + 8 : end - 4])
        if any(programs[i : i + 2] == b"\x00\x00" for i in range(0, len(programs), 4)):
            return  # named already
        sit = bytes([0, 0, 0xE0 | _SIT_PID >> 8, _SIT_PID & 0xFF])  # program 0: its PID
        body = b"\x00\x00" + bytes(packets[start + 5 : start + 8]) + sit + programs
        section = with_crc(b"\x00" + (0xB000 | len(body) + 4).to_bytes(2, "big") + body)
        if start + len(section) > at + PACKET_SIZE:
            raise _broken(self.name, number)
        packets[start : at + PACKET_SIZE] = section.ljust(at + PACKET_SIZE - start, b"\xff")

    def _sit_packet(self, arrival: bytes) -> bytes:
        head = bytes([_SYNC, 0x40 | _SIT_PID >> 8, _SIT_PID & 0xFF, 0x10 | self._sit_counter])
        self._sit_counter = (self._sit_counter + 1) & 15
        return arrival + head + (b"\x00" + self.sit).ljust(_TS - 4, b"\xff")

    def _pmt_part(self, packets: bytearray, at: int, number: int) -> bytes | None:
        """Takes in the part of a PMT section that the packet at ``at``, the ``number``th of the
        clip, carries; once the section is whole, returns it as laid out. ffmpeg writes the parts
        of a section one after the other.
        """
        start = _payload_at(packets, at)
        if packets[at + 5] & 0x40:
            if self._pmt is not None:
                raise _broken(self.name, number)
            start += 1 + packets[start]  # the pointer field
            self._pmt = bytearray()
            if self._pmt_counter is None:
                self._pmt_counter = packets[at + 7] & 0x0F
        elif self._pmt is None or number != self._pmt_next:
            raise _broken(self.name, number)
        self._pmt += packets[start : at + PACKET_SIZE]
        self._pmt_next = number + 1
        if len(self._pmt) < 3:
            return None
        whole = 3 + ((self._pmt[1] & 0x0F) << 8 | self._pmt[2])
        if len(self._pmt) < whole:
            return None
        section = bytes(self._pmt[:whole])
        self._pmt = None
        self._mapped = True
        laid = self._tables.get(section)
        if laid is None:
            if len(section) < 16 or section[0] != 2:
                raise _broken(self.name, number)
            laid = self._tables[section] = _laid_out_table(section, self.video, self.sounds)
        return laid

    def _pmt_packets(self, arrival: bytes, section: bytes) -> bytes:
        """The packets that carry ``section``, the pointer field first."""
        assert self._pmt_counter is not None
        payload = b"\x00" + section
        made = bytearray()
        for start in range(0, len(payload), _TS - 4):
            first = 0x40 if start == 0 else 0
            made += arrival + bytes(
                [_SYNC, first | _PMT_PID >> 8, _PMT_PID & 0xFF, 0x10 | self._pmt_counter]
            )
            made += payload[start : start + _TS - 4].ljust(_TS - 4, b"\xff")
            self._pmt_counter = (self._pmt_counter + 1) & 15
        return bytes(made)


def _fill_unit(stream: BinaryIO, end: int) -> None:
    """Cuts the null packets that end the clip of ``stream``, of ``end`` bytes, and fills its
    last aligned unit of 32 packets with such packets anew.
    """
    arrival = bytes(4)
    while end >= PACKET_SIZE:
        stream.seek(end - PACKET_SIZE)
        packet = stream.read(PACKET_SIZE)
        arrival = packet[:4]
        if _pid(packet, 0) != 0x1FFF:
            break
        end -= PACKET_SIZE
    count = -(end // PACKET_SIZE) % 32
    stream.seek(end)
    stream.write((arrival + bytes([_SYNC, 0x1F, 0xFF, 0x10]) + b"\xff" * (_TS - 4)) * count)
    stream.truncate(end + count * PACKET_SIZE)
