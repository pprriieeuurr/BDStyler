"""The pictures that buttons show, in the tests: made in a folder, and read without ffmpeg.

``halves`` and ``flat`` write small PNG files. ``install_fake_ffmpeg`` puts, in the place of
ffmpeg, a stand-in that reads them with Qt and fits them as the filters of ffmpeg do, so that
what the drawing without Qt does with a picture is tested on the machines that have no ffmpeg;
the stand-in counts the pictures that it is asked for.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from bdstyler.models import RGBA, Button, ButtonStyle, FitMode, Rect, StateStyle

Pixel = tuple[int, int, int, int]
CLEAR = "#00000000"
RED, GREEN, BLUE, YELLOW = "#FF0000", "#00FF00", "#0000FF", "#FFFF00"
FFMPEG = "/fake/bin/ffmpeg"
#: The size that the fit filters of ffmpeg name: ``scale=620:110``.
SCALE = re.compile(r"scale=(\d+):(\d+)")
#: What ffmpeg takes in a file name for the pattern of a numbered sequence of files.
SEQUENCE = re.compile(r"(?<!%)(?:%%)*%\d*d")


def style_of(fill: str = CLEAR, border: int = 0, **fields: object) -> ButtonStyle:
    """A style whose three states each have this fill and border (green), and the fields given."""
    normal, selected, activated = (
        StateStyle(fill=fill, border_width=border, border_color=GREEN) for _ in range(3)
    )
    return ButtonStyle(normal=normal, selected=selected, activated=activated, **fields)  # type: ignore[arg-type]


def button_of(style: ButtonStyle, size: tuple[int, int] = (620, 110), label: str = "") -> Button:
    return Button(label=label, rect=Rect(0, 0, *size), style=style)


def near(found: Pixel, wanted: Pixel, levels: int = 2) -> bool:
    """The color of a pixel, as far as that from what it should be, in every channel."""
    return all(abs(a - b) <= levels for a, b in zip(found, wanted, strict=True))


def save_picture(path: Path, image: QImage) -> Path:
    assert image.save(str(path), "PNG")  # type: ignore[call-overload]
    return path


def later(path: Path) -> Path:
    """The file, last changed five seconds after it was: a file that is written again does not
    keep the date that it had, on a machine whose clock is too coarse to tell two writes apart.
    """
    status = path.stat()
    os.utime(path, ns=(status.st_atime_ns, status.st_mtime_ns + 5_000_000_000))
    return path


def flat(path: Path, width: int, height: int, color: str) -> Path:
    """A PNG of one color (translucent or not)."""
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor(*RGBA.from_hex(color)))
    return save_picture(path, image)


def halves(path: Path, width: int, height: int, left: str, right: str) -> Path:
    """A PNG whose left half has one color and its right half another."""
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    painter = QPainter(image)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    painter.fillRect(0, 0, width // 2, height, QColor(*RGBA.from_hex(left)))
    painter.fillRect(width // 2, 0, width - width // 2, height, QColor(*RGBA.from_hex(right)))
    painter.end()
    return save_picture(path, image)


def fitted(path: Path, width: int, height: int, fit: FitMode) -> bytes | None:
    """The picture in ``path`` fitted to ``width`` × ``height`` as the filters of ffmpeg fit it
    (four bytes a pixel, the colors multiplied by the opacity), or ``None`` if Qt cannot read it.
    """
    image = QImage(str(path))
    if image.isNull():
        return None
    smooth = Qt.TransformationMode.SmoothTransformation
    if fit is FitMode.STRETCH:
        made = image.scaled(width, height, Qt.AspectRatioMode.IgnoreAspectRatio, smooth)
    elif fit is FitMode.COVER:
        big = image.scaled(
            QSize(width, height), Qt.AspectRatioMode.KeepAspectRatioByExpanding, smooth
        )
        made = big.copy((big.width() - width) // 2, (big.height() - height) // 2, width, height)
    else:
        small = image.scaled(QSize(width, height), Qt.AspectRatioMode.KeepAspectRatio, smooth)
        made = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
        made.fill(Qt.GlobalColor.transparent)
        painter = QPainter(made)
        painter.drawImage((width - small.width()) // 2, (height - small.height()) // 2, small)
        painter.end()
    made = made.convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)
    return bytes(made.constBits())[: 4 * width * height]


class FakeFfmpeg:
    """What stands in for ffmpeg: it answers the command of
    :func:`bdstyler.raster.picture_decode.decode` with the picture fitted by :func:`fitted`, or,
    as ffmpeg does for a file that is no picture, with an error. A name that holds the pattern of a
    sequence (``a%d.png``) is a sequence of files that are not there, unless it is asked not to
    take it for one (``-pattern_type none``), as it is for ffmpeg.
    """

    def __init__(self) -> None:
        #: What each run was asked: the file, the fit filter, and the size of the frame.
        self.runs: list[tuple[Path, str, tuple[int, int]]] = []
        #: The options of each run (``subprocess.run``).
        self.options: list[dict[str, Any]] = []
        #: The command line of each run.
        self.commands: list[list[str]] = []
        #: The names of the files that make ffmpeg run out of time.
        self.hangs: set[str] = set()

    def __call__(self, command: list[str], **options: Any) -> subprocess.CompletedProcess[bytes]:
        path = Path(command[command.index("-i") + 1])
        filters = command[command.index("-vf") + 1]
        found = SCALE.search(filters)
        assert found is not None, filters
        width, height = int(found[1]), int(found[2])
        fit = (
            FitMode.COVER
            if "crop=" in filters
            else FitMode.CONTAIN
            if "pad=" in filters
            else FitMode.STRETCH
        )
        self.runs.append((path, fit.value, (width, height)))
        self.options.append(options)
        self.commands.append(list(command))
        if path.name in self.hangs:
            raise subprocess.TimeoutExpired(command, options.get("timeout") or 0)
        pixels = fitted(path, width, height, fit)
        if SEQUENCE.search(path.name) and "-pattern_type" not in command:
            pixels = None
        if pixels is None:
            return subprocess.CompletedProcess(command, 1, b"", b"Invalid data")
        return subprocess.CompletedProcess(command, 0, pixels, b"")

    def runs_for(self, name: str) -> int:
        return sum(path.name == name for path, *_ in self.runs)


def install_fake_ffmpeg(monkeypatch: pytest.MonkeyPatch) -> FakeFfmpeg:
    """ffmpeg is found, and is the stand-in; the other programs run as they do."""
    fake = FakeFfmpeg()
    real: Callable[..., Any] = subprocess.run

    def run(command: list[str], *args: Any, **options: Any) -> Any:
        if command and command[0] == FFMPEG:
            return fake(command, **options)
        return real(command, *args, **options)

    which = shutil.which
    monkeypatch.setattr(
        shutil, "which", lambda name, *a, **k: FFMPEG if name == "ffmpeg" else which(name, *a, **k)
    )
    monkeypatch.setattr(subprocess, "run", run)
    return fake
