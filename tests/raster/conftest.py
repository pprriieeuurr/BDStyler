"""Fixtures of the drawing without Qt."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from bdstyler.gui import painting, subtitle_raster

PYTHON = Path(__file__).resolve().parents[2] / "android" / "app" / "src" / "main" / "python"
FONTS = PYTHON / "bdstyler_android" / "fonts"


class UnhintedFont(QFont):
    """Letters as wide as their file says, as on a Windows desktop: "offscreen" rounds them."""

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.setHintingPreference(QFont.HintingPreference.PreferNoHinting)


@pytest.fixture
def fonts(qapp: QApplication, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """The fonts of the Android application, loaded in Qt too: both draw the same letters."""
    for module in (painting, subtitle_raster):
        monkeypatch.setattr(module, "QFont", UnhintedFont)
    loaded = [QFontDatabase.addApplicationFont(str(path)) for path in FONTS.glob("*.ttf")]
    yield FONTS
    for font in loaded:
        QFontDatabase.removeApplicationFont(font)
