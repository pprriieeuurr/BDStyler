"""What a rewritable disc holds (``bdstyler.burn.volume``): nothing, or something that has a
name when it can be read."""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.burn.mmc import Mmc
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.burn.volume import Contents, contents

SECTOR = 2048


def held(data: bytes | bytearray = b"", **drive: object) -> Contents:
    """What a formatted BD-RE that holds ``data`` from its first sector is said to hold."""
    simulated = SimulatedDrive(profile=0x43, data=bytearray(data), **drive)  # type: ignore[arg-type]
    return contents(Mmc(simulated), simulated.formatted_blocks)


def disc(sectors: dict[int, bytes]) -> bytearray:
    """A disc of zeros with these sectors."""
    data = bytearray((max(sectors) + 1) * SECTOR)
    for lba, content in sectors.items():
        data[lba * SECTOR : lba * SECTOR + len(content)] = content
    return data


def tag(identifier: int) -> bytearray:
    """A sector that begins as a UDF descriptor of this tag."""
    sector = bytearray(SECTOR)
    sector[0:2] = identifier.to_bytes(2, "little")
    return sector


def dstring(text: str, size: int) -> bytes:
    """A UDF string of a field of ``size`` bytes, coded on 16 bits."""
    body = bytes([16]) + text.encode("utf-16-be")
    return body + bytes(size - 1 - len(body)) + bytes([len(body)])


def test_a_disc_of_zeros_holds_nothing() -> None:
    assert held() == Contents(empty=True)


def test_the_name_of_a_blu_ray_image(tmp_path: Path) -> None:
    bluray = pytest.importorskip("udfkit.bluray")
    folder = tmp_path / "disc"
    (folder / "BDMV").mkdir(parents=True)
    (folder / "BDMV" / "index.bdmv").write_bytes(b"INDX0200" + bytes(100))
    image = tmp_path / "image.iso"
    bluray.write_image(str(folder), str(image), "MES_VACANCES")
    assert held(image.read_bytes()) == Contents(empty=False, name="MES_VACANCES")


def test_a_name_with_accents_of_a_udf_disc() -> None:
    anchor = tag(2)
    anchor[16:24] = (2 * SECTOR).to_bytes(4, "little") + (257).to_bytes(4, "little")
    logical = tag(6)
    logical[84:212] = dstring("Été à la mer", 128)
    found = held(disc({256: anchor, 257: logical, 258: tag(8)}))
    assert found == Contents(empty=False, name="Été à la mer")


def test_the_name_of_an_iso_9660_disc() -> None:
    primary = bytearray(SECTOR)
    primary[0:7] = b"\x01CD001\x01"
    primary[40:72] = b"OLD DISC".ljust(32)
    assert held(disc({16: primary})) == Contents(empty=False, name="OLD DISC")


def test_data_without_a_name() -> None:
    assert held(disc({0: b"something"})) == Contents(empty=False)
    assert held(disc({256: tag(2)})) == Contents(empty=False)  # an anchor that points nowhere


def test_a_disc_that_cannot_be_read_holds_something() -> None:
    assert held(blank_reads_fail=True) == Contents(empty=False)
