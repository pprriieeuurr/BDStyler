"""Spike: rewrites the ATS of a .m2ts from its PCRs (pure Python, no dependency).

    python -I fix_ats.py <input.m2ts> [output.m2ts]        (without output: rewritten in place)

Problem found: ``ffmpeg -f mpegts -mpegts_m2ts_mode 1`` writes in the TP_extra_header an ATS equal to
``(position × constant) mod 2^30``: unrelated to an arrival time, not monotonic. A software player
ignores it; a set-top player uses it to pace its buffers (T-STD model).

Fix: the PCRs of the stream do follow the real bit rate. We set ATS = PCR (mod 2^30) on the packets that carry
a PCR and interpolate linearly by packet number between two PCRs (extrapolation at the ends). Only the
30 ATS bits are modified; the 2 bits of copy_permission_indicator are kept.

Accepted limit: the interpolation assumes a uniform bit rate between two PCRs (here ~80 ms). A real disc
multiplexer schedules the ATS packet by packet according to the buffer model.
"""

from __future__ import annotations

import sys
from itertools import pairwise
from pathlib import Path

MASK30 = (1 << 30) - 1
PACKET = 192


def pcr_points(data: bytes | bytearray) -> list[tuple[int, int]]:
    """(packet number, PCR in 27 MHz ticks) for each packet carrying a PCR, in order."""
    points: list[tuple[int, int]] = []
    for i in range(len(data) // PACKET):
        o = i * PACKET
        if data[o + 4] != 0x47:
            raise ValueError(f"sync lost at packet {i}")
        if (data[o + 7] >> 4) & 2 and data[o + 8] >= 7 and data[o + 9] & 0x10:
            b = data[o + 10 : o + 16]
            base = (b[0] << 25) | (b[1] << 17) | (b[2] << 9) | (b[3] << 1) | (b[4] >> 7)
            points.append((i, base * 300 + (((b[4] & 1) << 8) | b[5])))
    return points


def new_ats(n_packets: int, pcrs: list[tuple[int, int]]) -> list[int]:
    if len(pcrs) < 2:
        raise ValueError("at least two PCRs are needed to interpolate")
    if any(b[1] <= a[1] for a, b in pairwise(pcrs)):
        raise ValueError("PCR non strictement croissants : interpolation impossible")
    ats = [0] * n_packets
    for (i0, p0), (i1, p1) in pairwise(pcrs):
        span, delta = i1 - i0, p1 - p0
        for j in range(i0, i1):
            ats[j] = p0 + (j - i0) * delta // span
    (i0, p0), (i1, p1) = pcrs[0], pcrs[1]
    for j in range(i0):  # before the first PCR: backward extrapolation
        ats[j] = p0 - (i0 - j) * (p1 - p0) // (i1 - i0)
    (ia, pa), (ib, pb) = pcrs[-2], pcrs[-1]
    for j in range(ib, n_packets):  # from the last PCR on: forward extrapolation
        ats[j] = pb + (j - ib) * (pb - pa) // (ib - ia)
    return [a & MASK30 for a in ats]


def fix(src: Path, dst: Path) -> dict[str, int]:
    data = bytearray(src.read_bytes())
    if len(data) % PACKET:
        raise ValueError(f"{src} is not a BDAV stream (size not a multiple of 192)")
    n = len(data) // PACKET
    pcrs = pcr_points(data)
    ats = new_ats(n, pcrs)
    for j in range(n):
        o = j * PACKET
        top = data[o] & 0xC0  # copy_permission_indicator kept
        data[o : o + 4] = ((top << 24) | ats[j]).to_bytes(4, "big")
    dst.write_bytes(data)
    return {"packets": n, "pcr_points": len(pcrs)}


if __name__ == "__main__":
    source = Path(sys.argv[1])
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else source
    print(source.name, fix(source, target))
