"""Rewrites the ATS of a ``.m2ts`` clip from its PCRs (pure Python, no dependency).

A Blu-ray clip is a sequence of 192-byte *source packets*: a 4-byte header — 2 bits of
``copy_permission_indicator`` then a 30-bit ``arrival_time_stamp`` (ATS) on the 27 MHz clock —
followed by a 188-byte MPEG-2 transport packet. A set-top player relies on the ATS to pace its
buffers; a software player ignores it.

Finding (docs/SPIKE_BDMVKIT.md §5.5): ``ffmpeg -f mpegts -mpegts_m2ts_mode 1`` writes an ATS
equal to ``(position × constant) mod 2³⁰``, unrelated to time. The PCRs of the stream, however,
follow the real bitrate: so we set ``ATS = PCR (mod 2³⁰)`` on the packets that carry a PCR and
interpolate linearly, by packet number, between two consecutive PCRs (extrapolation at both
ends). Only the 30 ATS bits change; the 2 bits of ``copy_permission_indicator`` are kept.

Accepted limitation: the interpolation assumes a uniform bitrate between two PCRs (≈ 80 ms). A
real disc multiplexer schedules the ATS packet by packet from the buffer model.

The processing is *streamed* (two passes, constant memory): a clip of several tens of GiB is
never loaded into memory. The rewrite is **idempotent**: the ATS depends only on the PCRs, so
running the operation again on a half-rewritten file (cancellation, crash) fixes it.
"""

from __future__ import annotations

import os
import struct
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from itertools import islice, pairwise
from pathlib import Path

from bdstyler.i18n import tr
from bdstyler.tasks import TaskContext

__all__ = [
    "ATS_MODULO",
    "PACKET_SIZE",
    "AtsError",
    "AtsReport",
    "PcrPoint",
    "ats_regressions",
    "ats_values",
    "rewrite_ats",
    "scan_pcr",
]

PACKET_SIZE = 192  # source packet = 4-byte header + 188-byte transport packet
ATS_MODULO = 1 << 30  # the ATS fits in 30 bits
_ATS_MASK = ATS_MODULO - 1
_SYNC_BYTE = 0x47
#: Packets read at once (≈ 3 MiB): trade-off between system calls and memory.
_CHUNK_PACKETS = 16_384


class AtsError(ValueError):
    """The file is not a usable BDAV stream (size, sync, PCR)."""


@dataclass(frozen=True, slots=True)
class PcrPoint:
    """A PCR found in the stream."""

    packet: int  # number of the source packet carrying it (SPN)
    pcr: int  # value in 27 MHz ticks


@dataclass(frozen=True, slots=True)
class AtsReport:
    packets: int
    pcr_points: int
    first_ats: int
    last_ats: int


# --------------------------------------------------------------------------- #
# Pass 1: collect the PCRs
# --------------------------------------------------------------------------- #
def _packet_count(path: Path) -> int:
    size = path.stat().st_size
    if size == 0 or size % PACKET_SIZE:
        raise AtsError(
            tr("{name} n'est pas un flux BDAV (taille non multiple de {packet_size})").format(
                name=path.name, packet_size=PACKET_SIZE
            )
        )
    return size // PACKET_SIZE


def scan_pcr(
    path: Path, report: Callable[[float], None] | None = None
) -> tuple[int, list[PcrPoint]]:
    """Number of packets of the clip and list of its PCRs, in order; checks the sync."""
    total = _packet_count(path)
    points: list[PcrPoint] = []
    index = 0
    with path.open("rb") as stream:
        while chunk := stream.read(_CHUNK_PACKETS * PACKET_SIZE):
            if len(chunk) % PACKET_SIZE:
                raise AtsError(
                    tr("{name} a changé de taille pendant la lecture").format(name=path.name)
                )
            for offset in range(0, len(chunk), PACKET_SIZE):
                packet = index + offset // PACKET_SIZE
                if chunk[offset + 4] != _SYNC_BYTE:
                    raise AtsError(
                        tr("{name} : synchronisation perdue au paquet {packet}").format(
                            name=path.name, packet=packet
                        )
                    )
                # adaptation field present (0x20), long enough for a PCR, PCR flag (0x10)
                if chunk[offset + 7] & 0x20 and chunk[offset + 8] >= 7 and chunk[offset + 9] & 0x10:
                    b = chunk[offset + 10 : offset + 16]
                    base = (b[0] << 25) | (b[1] << 17) | (b[2] << 9) | (b[3] << 1) | (b[4] >> 7)
                    extension = ((b[4] & 1) << 8) | b[5]
                    points.append(PcrPoint(packet, base * 300 + extension))
            index += len(chunk) // PACKET_SIZE
            if report is not None:
                report(index / total)
    return total, points


# --------------------------------------------------------------------------- #
# ATS computation
# --------------------------------------------------------------------------- #
def _check_points(points: Sequence[PcrPoint]) -> None:
    if len(points) < 2:
        raise AtsError(tr("il faut au moins deux PCR pour interpoler les ATS"))
    for earlier, later in pairwise(points):
        if later.pcr <= earlier.pcr:
            raise AtsError(
                tr(
                    "PCR non strictement croissants (paquets {first} et {second}) : le "
                    "clip contient une discontinuité, l'interpolation est impossible"
                ).format(first=earlier.packet, second=later.packet)
            )


def ats_values(points: Sequence[PcrPoint], total: int) -> Iterator[int]:
    """ATS (30 bits) of packets ``0 .. total - 1``, in order, without keeping anything in memory."""
    _check_points(points)
    first, second = points[0], points[1]
    span, delta = second.packet - first.packet, second.pcr - first.pcr
    for packet in range(first.packet):  # before the first PCR: backward extrapolation
        yield (first.pcr - (first.packet - packet) * delta // span) & _ATS_MASK
    for earlier, later in pairwise(points):  # between two PCRs: linear interpolation
        span, delta = later.packet - earlier.packet, later.pcr - earlier.pcr
        for packet in range(earlier.packet, later.packet):
            yield (earlier.pcr + (packet - earlier.packet) * delta // span) & _ATS_MASK
    before, last = points[-2], points[-1]  # from the last PCR on: forward extrapolation
    span, delta = last.packet - before.packet, last.pcr - before.pcr
    for packet in range(last.packet, total):
        yield (last.pcr + (packet - last.packet) * delta // span) & _ATS_MASK


# --------------------------------------------------------------------------- #
# Pass 2: rewrite the headers
# --------------------------------------------------------------------------- #
def rewrite_ats(
    source: Path,
    destination: Path | None = None,
    *,
    context: TaskContext | None = None,
    patch: Callable[[bytearray], None] | None = None,
) -> AtsReport:
    """Rewrites the ATS of ``source`` (in place if ``destination`` is omitted or identical).

    ``patch``: another change made in the same pass, to the packets as they are read, which keeps
    their number (:mod:`bdstyler.bdmv.early_sound`).

    A cancellation (``context.cancel``) leaves a partially rewritten file. Running the operation
    again fixes its arrival times, since that part is idempotent, but does not complete a
    ``patch``: a clip whose writing was stopped is made again, as the pipeline does.
    """
    ctx = context or TaskContext()
    scan = ctx.window(0.0, 0.5, tr("Analyse des PCR : {name}").format(name=source.name))
    total, points = scan_pcr(source, scan)
    _check_points(points)
    in_place = destination is None or destination.resolve() == source.resolve()
    values = ats_values(points, total)
    first_ats = last_ats = 0
    done = 0
    write = ctx.window(0.5, 1.0, tr("Réécriture des ATS : {name}").format(name=source.name))
    reader = source.open("r+b" if in_place else "rb")
    writer = None if in_place or destination is None else destination.open("wb")
    try:
        while done < total:
            count = min(_CHUNK_PACKETS, total - done)
            buffer = bytearray(reader.read(count * PACKET_SIZE))
            if len(buffer) != count * PACKET_SIZE:
                raise AtsError(
                    tr("{name} a changé de taille pendant la lecture").format(name=source.name)
                )
            if patch is not None:
                patch(buffer)
            for slot, ats in enumerate(islice(values, count)):
                offset = slot * PACKET_SIZE
                # keep the 2 copy_permission_indicator bits (high bits of the 1st byte)
                struct.pack_into(">I", buffer, offset, ((buffer[offset] & 0xC0) << 24) | ats)
                if done + slot == 0:
                    first_ats = ats
                last_ats = ats
            if writer is None:
                reader.seek(-len(buffer), os.SEEK_CUR)
                reader.write(buffer)
            else:
                writer.write(buffer)
            done += count
            write(done / total)
    finally:
        reader.close()
        if writer is not None:
            writer.close()
    return AtsReport(packets=total, pcr_points=len(points), first_ats=first_ats, last_ats=last_ats)


# --------------------------------------------------------------------------- #
# Check
# --------------------------------------------------------------------------- #
def ats_regressions(path: Path) -> int:
    """Number of packets whose ATS "goes back" relative to the previous one (modulo 2³⁰).

    A step back is a gap (mod 2³⁰) larger than half the range: a correct clip has none; the raw
    ffmpeg output (constant increment of 879,552,550) has almost one per packet.
    """
    _packet_count(path)  # validates the size
    regressions = 0
    previous: int | None = None
    with path.open("rb") as stream:
        while chunk := stream.read(_CHUNK_PACKETS * PACKET_SIZE):
            for offset in range(0, len(chunk), PACKET_SIZE):
                ats = struct.unpack_from(">I", chunk, offset)[0] & _ATS_MASK
                if previous is not None and (ats - previous) % ATS_MODULO > ATS_MODULO // 2:
                    regressions += 1
                previous = ats
    return regressions
