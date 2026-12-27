"""Judge of a ``.m2ts`` clip's PES packets: lengths and timestamps (pure Python, streamed).

In an MPEG-2 transport stream, the header of each PES packet announces its length on 16 bits
(``PES_packet_length``). The value 0 — length "neither specified nor bounded" — is only allowed
for **video** (ISO/IEC 13818-1, § 2.4.3.7). Yet ffmpeg writes it for *any* packet too long for
16 bits, whatever the stream: a PGS subtitle segment of more than 64 KiB becomes one. A
software player sees nothing (it delimits packets by the start of the next one); a set-top
player refused such a packet and, with it, the following subtitles (docs/QUALIFICATION.md, C9).

:func:`unbounded_pes` collects these non-video packets with their real size; :func:`pes_stamps`
collects the PTS and DTS of each packet of a stream — to check, in the finished disc, that the
subtitles carry the timestamps of the decoder model. These are judges, for the qualification
tool and the tests; ``bdmv/pgs.py`` does the work at the source.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from bdstyler.i18n import tr

__all__ = [
    "PesCheckError",
    "PesStamp",
    "UnboundedPes",
    "pes_stamps",
    "read_timestamp",
    "unbounded_pes",
]

_PACKET = 192  # source packet: 4 bytes of ATS, then 188 bytes of transport
_SYNC = 0x47
_CHUNK_PACKETS = 16_384  # ≈ 3 MiB read at once
_START_CODE = b"\x00\x00\x01"
_PRIMARY_VIDEO_PID = 0x1011
_SECONDARY_VIDEO_PIDS = range(0x1B00, 0x1B20)


class PesCheckError(ValueError):
    """The file is not a readable BDAV stream (size, sync)."""


@dataclass(frozen=True, slots=True)
class UnboundedPes:
    """A non-video PES packet whose header announces a length of 0."""

    pid: int
    packet: int  # number of the source packet that opens it (0 = first of the file)
    stream_id: int
    size: int  # bytes actually carried after the length field


@dataclass(frozen=True, slots=True)
class PesStamp:
    """Start of a PES packet: timestamps (90 kHz) and first carried byte."""

    packet: int  # number of the source packet that opens it
    pts: int | None  # None: absent
    dts: int | None  # None: absent, i.e. equal to the PTS
    first: int | None  # first byte after the header (PG stream: segment type)


def _packets(path: Path) -> Iterator[tuple[int, bytes, int]]:
    """(number, block read, position in the block) of each source packet; constant memory."""
    if path.stat().st_size % _PACKET:
        raise PesCheckError(
            tr("« {name} » : taille qui n'est pas un multiple de {packet}.").format(
                name=path.name, packet=_PACKET
            )
        )
    first_of_chunk = 0
    with path.open("rb") as stream:
        while chunk := stream.read(_PACKET * _CHUNK_PACKETS):
            for number, base in enumerate(range(0, len(chunk), _PACKET), first_of_chunk):
                if chunk[base + 4] != _SYNC:
                    raise PesCheckError(
                        tr("« {name} » : paquet {number} non synchronisé.").format(
                            name=path.name, number=number
                        )
                    )
                yield number, chunk, base
            first_of_chunk += len(chunk) // _PACKET


def _is_video(pid: int, stream_id: int) -> bool:
    return 0xE0 <= stream_id <= 0xEF or pid == _PRIMARY_VIDEO_PID or pid in _SECONDARY_VIDEO_PIDS


def unbounded_pes(path: Path) -> list[UnboundedPes]:
    """The non-video PES packets with an announced length of 0 in clip ``path``, in file order.

    A single read, constant memory. Raises :class:`PesCheckError` if the file is not a sequence of
    synchronized 192-byte source packets.
    """
    found: list[UnboundedPes] = []
    following: dict[int, tuple[int, int, int]] = {}  # PID → (packet, stream_id, bytes seen)
    for number, chunk, base in _packets(path):
        flags = chunk[base + 5]
        pid, starts = (flags & 0x1F) << 8 | chunk[base + 6], bool(flags & 0x40)
        if not starts and pid not in following:
            continue  # the common case: continuation of a bounded packet, video…
        control = chunk[base + 7] >> 4 & 3
        payload = base + 8 + (1 + chunk[base + 8] if control & 2 else 0)
        carried = max(0, base + _PACKET - payload) if control & 1 else 0
        if not starts:
            first, stream_id, size = following[pid]
            following[pid] = (first, stream_id, size + carried)
            continue
        if pid in following:  # the previous unbounded packet ends here
            found.append(UnboundedPes(pid, *following.pop(pid)))
        header = chunk[payload : payload + 6] if carried >= 6 else b""
        if (
            header[:3] == _START_CODE
            and header[4:6] == b"\x00\x00"
            and not _is_video(pid, header[3])
        ):
            following[pid] = (number, header[3], carried - 6)
    found += [UnboundedPes(pid, *state) for pid, state in following.items()]
    return sorted(found, key=lambda item: item.packet)


def pes_stamps(path: Path, pid: int) -> list[PesStamp]:
    """PTS, DTS and first carried byte of each PES packet of stream ``pid`` in clip ``path``.

    For streams whose PES packets have the full header (audio, video, subtitles, menus); the
    header and the first byte must fit in the transport packet that opens the PES — which all
    multiplexers do. Same reading as :func:`unbounded_pes`.
    """
    found: list[PesStamp] = []
    for number, chunk, base in _packets(path):
        flags = chunk[base + 5]
        if not flags & 0x40 or ((flags & 0x1F) << 8 | chunk[base + 6]) != pid:
            continue
        control = chunk[base + 7] >> 4 & 3
        if not control & 1:
            continue
        start = base + 8 + (1 + chunk[base + 8] if control & 2 else 0)
        pes = chunk[start : base + _PACKET]
        if pes[:3] != _START_CODE or len(pes) < 9 or (pes[6] & 0xC0) != 0x80:
            continue
        indicators, length = pes[7], pes[8]
        pts = read_timestamp(pes[9:14]) if indicators & 0x80 and len(pes) >= 14 else None
        dts = read_timestamp(pes[14:19]) if (indicators & 0xC0) == 0xC0 and len(pes) >= 19 else None
        first = pes[9 + length] if len(pes) > 9 + length else None
        found.append(PesStamp(number, pts, dts, first))
    return found


def read_timestamp(field: bytes) -> int:
    """PTS or DTS: 33 bits spread over 5 bytes, between marker bits."""
    high, middle, low = (
        field[0] >> 1 & 7,
        field[1] << 7 | field[2] >> 1,
        field[3] << 7 | field[4] >> 1,
    )
    return high << 30 | middle << 15 | low
