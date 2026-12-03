"""Fixtures des tests du format disque : flux ``.m2ts`` synthétiques."""

from __future__ import annotations

import struct
from collections.abc import Callable
from pathlib import Path

import pytest

PACKET = 192
#: Incrément d'ATS constant relevé dans la sortie de ``ffmpeg -mpegts_m2ts_mode 1``
#: (docs/SPIKE_BDMVKIT.md §5.5) : sans rapport avec le temps, « recule » à chaque paquet.
FFMPEG_ATS_STEP = 879_552_550


def pcr_bytes(pcr: int) -> bytes:
    """PCR de 27 MHz → 6 octets du champ d'adaptation (base 33 bits, réservé, extension 9 bits)."""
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
    """Un paquet source de 192 octets, avec ou sans PCR."""
    header = struct.pack(">I", ((copy_bits & 3) << 30) | (ats & 0x3FFFFFFF))
    if pcr is None:  # charge utile seule
        ts = bytes([0x47, 0x10, 0x11, 0x10 | (index & 0x0F)]) + bytes([0xFF]) * 184
    else:  # champ d'adaptation de 7 octets (drapeaux + PCR), puis bourrage
        ts = (
            bytes([0x47, 0x10, 0x11, 0x30 | (index & 0x0F), 7, 0x10])
            + pcr_bytes(pcr)
            + bytes([0xFF]) * 176
        )
    assert len(ts) == 188
    return header + ts


@pytest.fixture
def build_m2ts(tmp_path: Path) -> Callable[..., Path]:
    """Fabrique un clip synthétique : un PCR tous les ``pcr_every`` paquets, ATS « à la ffmpeg »."""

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
