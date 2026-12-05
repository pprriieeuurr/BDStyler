"""Qt utilities: whether a picture of the menus can be read, as it will be to draw them."""

from __future__ import annotations

import random
from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from bdstyler.gui.qt_utils import load_pixmap, picture_readable


def save_picture(path: Path, image_format: str) -> bytes:
    """A picture of noise, so that its data is not tiny: returns the bytes written."""
    noise = random.Random(7)
    image = QImage(64, 48, QImage.Format.Format_RGB32)
    for y in range(image.height()):
        for x in range(image.width()):
            image.setPixelColor(x, y, QColor.fromRgb(noise.randrange(0x1000000)))
    assert image.save(str(path), image_format)
    return path.read_bytes()


@pytest.mark.parametrize(("name", "image_format"), [("fond.png", "PNG"), ("fond.jpg", "JPG")])
def test_a_picture_can_be_read(tmp_path: Path, name: str, image_format: str) -> None:
    path = tmp_path / name
    save_picture(path, image_format)
    assert picture_readable(path)


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param(lambda png: png[: len(png) // 2], id="cut in half"),
        pytest.param(lambda png: b"factice", id="not a picture"),
        pytest.param(lambda png: b"", id="empty"),
    ],
)
def test_a_damaged_file_cannot(tmp_path: Path, damage: Callable[[bytes], bytes]) -> None:
    path = tmp_path / "fond.png"
    png = save_picture(path, "PNG")
    path.write_bytes(damage(png))
    assert not picture_readable(path)


def test_nor_a_missing_one(tmp_path: Path) -> None:
    assert not picture_readable(tmp_path / "absente.png")


def test_the_answer_follows_the_file(tmp_path: Path) -> None:
    path = tmp_path / "fond.png"
    path.write_bytes(b"factice")
    assert not picture_readable(path)
    png = save_picture(path, "PNG")  # replaced by a picture: read again
    assert picture_readable(path)
    path.write_bytes(png[: len(png) // 2])
    assert not picture_readable(path)


def test_as_the_menus_draw_it(qapp: QApplication, tmp_path: Path) -> None:
    """What ``picture_readable`` announces is what ``load_pixmap`` will get."""
    good = tmp_path / "bonne.png"
    png = save_picture(good, "PNG")
    cut = tmp_path / "coupee.png"
    cut.write_bytes(png[: len(png) // 2])
    fake = tmp_path / "fausse.png"
    fake.write_bytes(b"factice")
    for path in (good, cut, fake, tmp_path / "absente.png"):
        assert picture_readable(path) == (load_pixmap(path) is not None), path.name
