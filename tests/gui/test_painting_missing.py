"""The marker of a missing picture is drawn with the font of the system.

It is burned on the disc where a picture is missing (the compilation rasterizes a menu with the
painter of the editor): the font that the interface gives the whole application must not change
what a disc holds, as it did not in 1.x, which never gave the application a font.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QFont, QFontDatabase, QImage, QPainter
from PySide6.QtWidgets import QApplication

from bdstyler.gui.painting import paint_missing


def test_the_marker_takes_the_font_of_the_system_not_that_of_the_application(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    system = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()
    usual = qapp.font()
    qapp.setFont(QFont("A family that no system has"))
    families: list[str] = []
    try:
        image = QImage(240, 140, QImage.Format.Format_ARGB32)
        painter = QPainter(image)
        try:
            set_font = painter.setFont

            def record(font: QFont) -> None:
                families.append(font.family())
                set_font(font)

            monkeypatch.setattr(painter, "setFont", record)
            paint_missing(painter, QRectF(0, 0, 240, 140), "Image introuvable\nphoto.jpg")
        finally:
            painter.end()
    finally:
        qapp.setFont(usual)
    assert families == [system]
