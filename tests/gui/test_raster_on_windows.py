"""On Qt's real Windows platform, the text burned on the disc is antialiased in gray.

Under Windows, Qt draws text with ClearType on its usual image formats: letters with blue and
orange edges, made for a computer screen, that a television shows as they are. It does so only
on its "windows" platform, and the tests run in "offscreen": a menu and a subtitle are drawn in
a separate process, on the real platform, then read back here from the files a disc gets. That
process shows nothing and leaves the clipboard alone.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Qt's Windows platform only")

#: Run with a folder as argument: writes there a control drawing, the PNGs of a menu in white
#: and gray (as for a disc) and the bytes of a subtitle; prints what it drew, as JSON.
DRAW = """
import json, sys
from pathlib import Path

from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter

from bdstyler.bdmv.plan import compile_project
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import Action, ActionKind, Button, Project, Rect, TextElement, Title
from bdstyler.subtitles import Block, Span, SubtitleStyle

folder = Path(sys.argv[1])
app = QGuiApplication([])

# White text on gray in Qt's usual format: colored edges if the system uses ClearType.
control = QImage(400, 80, QImage.Format.Format_ARGB32_Premultiplied)
control.fill(QColor("#808080"))
painter = QPainter(control)
font = QFont("Arial")
font.setPixelSize(48)
painter.setFont(font)
painter.setPen(QColor("white"))
painter.drawText(QPointF(10, 60), "Bonjour")
painter.end()
control.save(str(folder / "control.png"), "PNG")

project = Project.new("Gris")
film = Title(name="Film", source_path=Path("film.mkv"))
project.add_title(film)
menu = project.menus[0]
menu.background.color = "#808080FF"
menu.elements.append(
    TextElement(rect=Rect(100, 100, 1200, 200), text="Texte blanc sur gris", color="#FFFFFFFF")
)
button = Button(
    label="Lire le film",
    rect=Rect(100, 600, 480, 110),
    actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)],
)
for style in (button.style.normal, button.style.selected, button.style.activated):
    style.fill, style.border_color, style.text_color = "#606060FF", "#C0C0C0FF", "#FFFFFFFF"
menu.elements.append(button)
written = render_menu_assets(project, compile_project(project), folder)

lines = ((Span("Bonjour, ceci est un essai"),), (Span("sur deux lignes"),))
picture = render_screen([Block(2, lines)], SubtitleStyle())
(folder / "subtitle.rgba").write_bytes(picture.rgba)

print(json.dumps({
    "platform": QGuiApplication.platformName(),
    "menu": [str(path) for path in written],
    "subtitle": [picture.width, picture.height],
}))
"""


def colored_pixels(rgba: bytes) -> int:
    """Pixels whose red, green and blue differ: there are none in white, black or gray."""
    red, green, blue = rgba[0::4], rgba[1::4], rgba[2::4]
    if red == green == blue:  # the quick answer, for a picture in gray only
        return 0
    return sum(1 for r, g, b in zip(red, green, blue, strict=True) if not r == g == b)


def pixels(path: Path) -> bytes:
    """The pixels of a PNG file, in straight RGBA, 4 bytes each."""
    image = QImage(str(path)).convertToFormat(QImage.Format.Format_RGBA8888)
    assert not image.isNull(), path
    return bytes(image.constBits())[: 4 * image.width() * image.height()]


@pytest.fixture(scope="module")
def drawn(qapp: QApplication, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """What the separate process drew on the "windows" platform (its JSON report)."""
    folder = tmp_path_factory.mktemp("windows")
    done = subprocess.run(
        [sys.executable, "-c", DRAW, str(folder)],
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "QT_QPA_PLATFORM": "windows"},
    )
    assert done.returncode == 0, done.stderr
    if colored_pixels(pixels(folder / "control.png")) == 0:
        pytest.skip("Qt draws no ClearType on this system (turned off?): nothing to prove")
    report: dict[str, Any] = json.loads(done.stdout.splitlines()[-1])
    report["folder"] = folder
    return report


def test_the_drawing_is_made_on_the_windows_platform(drawn: dict[str, Any]) -> None:
    assert drawn["platform"] == "windows"


def test_a_subtitle_is_white_black_and_gray_only(drawn: dict[str, Any]) -> None:
    width, height = drawn["subtitle"]
    rgba = (drawn["folder"] / "subtitle.rgba").read_bytes()
    assert len(rgba) == 4 * width * height
    assert max(rgba[0::4]) == 255  # the white letters are there
    assert colored_pixels(rgba) == 0


def test_white_text_on_gray_menus_stays_gray_in_every_file_of_the_disc(
    drawn: dict[str, Any],
) -> None:
    files = {Path(path).name: pixels(Path(path)) for path in drawn["menu"]}
    assert len(files) == 4  # the background, then the button in its three states
    assert all(max(rgba[0::4]) == 255 for rgba in files.values())  # the white text is there
    colored = {name: colored_pixels(rgba) for name, rgba in files.items()}
    assert colored == dict.fromkeys(files, 0)
