"""Application icon: each size is painted, background and hole transparent; .ico file."""

from __future__ import annotations

import struct
from pathlib import Path

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage, QImageReader
from PySide6.QtWidgets import QApplication

from bdstyler.gui.icon import ICNS_IMAGES, ICON_SIZES, app_icon, icns_bytes, ico_bytes, render_icon


@pytest.mark.parametrize("size", ICON_SIZES)
def test_each_size_is_a_disc_with_a_hole(qapp: QApplication, size: int) -> None:
    image = render_icon(size)
    assert (image.width(), image.height()) == (size, size)
    middle = size // 2
    assert image.pixelColor(0, 0).alpha() == 0  # corner: outside the disc
    assert image.pixelColor(middle, middle).alpha() == 0  # central hole
    assert image.pixelColor(size // 5, middle).alpha() == 255  # surface of the disc
    badge = image.pixelColor(size - size // 5, size - size // 8)
    assert badge.red() > 200 and badge.blue() < 120  # orange dot


def test_the_icon_offers_every_size(qapp: QApplication) -> None:
    sizes = app_icon().availableSizes()
    assert sizes == [QSize(size, size) for size in ICON_SIZES]


class TestIcoFile:
    """The .ico file of the Windows executable: one PNG image per size, read back by Qt."""

    def test_header_and_entries_describe_one_png_per_size(self, qapp: QApplication) -> None:
        data = ico_bytes()
        assert struct.unpack_from("<HHH", data) == (0, 1, len(ICON_SIZES))
        position = 6 + 16 * len(ICON_SIZES)
        for index, size in enumerate(ICON_SIZES):
            entry = struct.unpack_from("<BBBBHHII", data, 6 + 16 * index)
            width, height, colors, reserved, planes, bits, length, offset = entry
            assert (width, height) == (size % 256, size % 256)  # 256 px is written 0
            assert (colors, reserved, planes, bits) == (0, 0, 1, 32)
            assert offset == position  # images one after the other, without a gap
            png = data[offset : offset + length]
            assert png.startswith(b"\x89PNG")
            image = QImage.fromData(png, "PNG")
            assert (image.width(), image.height()) == (size, size) and image.hasAlphaChannel()
            position += length
        assert position == len(data)

    def test_qt_reads_every_size_back(self, qapp: QApplication, tmp_path: Path) -> None:
        path = tmp_path / "BDStyler.ico"
        path.write_bytes(ico_bytes())
        reader = QImageReader(str(path))
        assert reader.imageCount() == len(ICON_SIZES)
        sizes = []
        for index in range(reader.imageCount()):
            reader.jumpToImage(index)
            sizes.append(reader.read().width())
        assert sizes == list(ICON_SIZES)

    @pytest.mark.parametrize("sizes", [(), (0,), (16, 512)])
    def test_sizes_outside_1_to_256_are_refused(
        self, qapp: QApplication, sizes: tuple[int, ...]
    ) -> None:
        with pytest.raises(ValueError, match="entre 1 et 256"):
            ico_bytes(sizes)


class TestIcnsFile:
    """The .icns file of the macOS application: one PNG image per type, 16 to 1024 px."""

    def test_each_type_holds_a_png_of_its_size(self, qapp: QApplication) -> None:
        data = icns_bytes()
        assert data[:4] == b"icns" and struct.unpack_from(">I", data, 4)[0] == len(data)
        found = []
        position = 8
        while position < len(data):
            kind, length = struct.unpack_from(">4sI", data, position)
            png = data[position + 8 : position + length]
            image = QImage.fromData(png, "PNG")
            found.append((kind, image.width(), image.height()))
            assert png.startswith(b"\x89PNG") and image.hasAlphaChannel()
            position += length
        assert position == len(data)  # elements one after the other, up to the end
        assert found == [(kind, size, size) for kind, size in ICNS_IMAGES]

    def test_retina_types_double_their_base_size(self) -> None:
        sizes = dict(ICNS_IMAGES)
        retina = {b"ic11": b"icp4", b"ic12": b"icp5", b"ic13": b"ic07", b"ic14": b"ic08"}
        for double, base in retina.items():
            assert sizes[double] == 2 * sizes[base]
        assert sizes[b"ic10"] == 2 * sizes[b"ic09"] == 1024
