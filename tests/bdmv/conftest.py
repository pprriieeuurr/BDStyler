"""Fixtures of the disc format tests: synthetic ``.m2ts`` streams."""

from __future__ import annotations

import struct
from collections.abc import Callable
from pathlib import Path

import pytest

PACKET = 192
#: Constant ATS increment found in the output of ``ffmpeg -mpegts_m2ts_mode 1``
#: (docs/SPIKE_BDMVKIT.md §5.5): unrelated to time, it "goes back" at each packet.
FFMPEG_ATS_STEP = 879_552_550


def pcr_bytes(pcr: int) -> bytes:
    """27 MHz PCR → 6 bytes of the adaptation field (33-bit base, reserved, 9-bit extension)."""
    base, extension = divmod(pcr, 300)
    return bytes(
        [
            (base >> 25) & 0xFF,
            (base >> 17) & 0xFF,
            (base >> 9) & 0xFF,
            (base >> 1) & 0xFF,
            ((base & 1) << 7) | 0x7E | (extension >> 8),
            extension & 0xFF,
        ]
    )


def source_packet(index: int, *, pcr: int | None, ats: int, copy_bits: int = 0) -> bytes:
    """A 192-byte source packet, with or without PCR."""
    header = struct.pack(">I", ((copy_bits & 3) << 30) | (ats & 0x3FFFFFFF))
    if pcr is None:  # payload only
        ts = bytes([0x47, 0x10, 0x11, 0x10 | (index & 0x0F)]) + bytes([0xFF]) * 184
    else:  # 7-byte adaptation field (flags + PCR), then stuffing
        ts = (
            bytes([0x47, 0x10, 0x11, 0x30 | (index & 0x0F), 7, 0x10])
            + pcr_bytes(pcr)
            + bytes([0xFF]) * 176
        )
    assert len(ts) == 188
    return header + ts


@pytest.fixture
def build_m2ts(tmp_path: Path) -> Callable[..., Path]:
    """Makes a synthetic clip: one PCR every ``pcr_every`` packets, ATS "the ffmpeg way"."""

    def build(
        name: str = "clip.m2ts",
        *,
        packets: int = 300,
        first_pcr_packet: int = 3,
        pcr_every: int = 25,
        start_pcr: int = 27_000_000,
        pcr_step: int = 2_252_400,
        bad_ats: bool = True,
    ) -> Path:
        out = bytearray()
        count = 0
        for index in range(packets):
            is_pcr = index >= first_pcr_packet and (index - first_pcr_packet) % pcr_every == 0
            pcr = start_pcr + count * pcr_step if is_pcr else None
            count += is_pcr
            ats = (index * FFMPEG_ATS_STEP) % (1 << 30) if bad_ats else 0
            out += source_packet(index, pcr=pcr, ats=ats, copy_bits=index % 4)
        path = tmp_path / name
        path.write_bytes(bytes(out))
        return path

    return build
