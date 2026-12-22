"""Fixtures of the drawing without Qt."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from bdstyler.gui import painting, subtitle_raster

if TYPE_CHECKING:
    from .picture_support import FakeFfmpeg


class UnhintedFont(QFont):
    """Letters as wide as their file says, as on a Windows desktop: "offscreen" rounds them."""

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.setHintingPreference(QFont.HintingPreference.PreferNoHinting)


@pytest.fixture
def fonts(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch, bundled_fonts: Path
) -> Iterator[Path]:
    """The fonts of the Android application, loaded in Qt too: both draw the same letters."""
    for module in (painting, subtitle_raster):
        monkeypatch.setattr(module, "QFont", UnhintedFont)
    loaded = [QFontDatabase.addApplicationFont(str(path)) for path in bundled_fonts.glob("*.ttf")]
    yield bundled_fonts
    for font in loaded:
        QFontDatabase.removeApplicationFont(font)


@pytest.fixture
def fake_ffmpeg(monkeypatch: pytest.MonkeyPatch) -> FakeFfmpeg:
    """ffmpeg is the stand-in of ``picture_support``: it reads the pictures with Qt, and counts
    those that it is asked for (``runs``). Works where there is no ffmpeg.
    """
    from .picture_support import install_fake_ffmpeg

    return install_fake_ffmpeg(monkeypatch)
