"""A button that shows a picture, drawn by Qt and drawn without it: the same picture, within the
tolerance of the other pictures of the menus (8 levels, 1 % of the channels), before the colors of
the buttons of a menu are brought to the 254 of their palette (the two palettes are not alike
where a photograph has thousands of colors) and after it for art that has fewer.

Each case is run with the stand-in for ffmpeg, which reads the picture with Qt, where there is no
ffmpeg, and with the real one.
"""

from __future__ import annotations

import math
import random
import shutil
from pathlib import Path

import pytest
from PySide6.QtGui import QImage

from bdstyler.bdmv.menu_palette import MAX_COLORS, color_count
from bdstyler.gui.menu_raster import render_button
from bdstyler.models import Background, BackgroundKind, Button, ButtonState, FitMode, Rect
from bdstyler.raster import menus
from bdstyler.raster.canvas import Canvas

from .picture_support import BLUE, CLEAR, button_of, halves, save_picture, style_of
from .test_menus import Pair, difference, draw, project_with

NEEDS_FFMPEG = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required")
STATES = list(ButtonState)


@pytest.fixture(
    params=["stand-in", pytest.param("ffmpeg", marks=[pytest.mark.integration, NEEDS_FFMPEG])]
)
def reads(request: pytest.FixtureRequest) -> str:
    """What reads the pictures for the drawing without Qt: the stand-in, or the real ffmpeg."""
    if request.param == "stand-in":
        request.getfixturevalue("fake_ffmpeg")
    return str(request.param)


@pytest.fixture(scope="module")
def photograph(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """What a photograph is for a scaler: slow waves of color with a grain, in thousands of
    colors (the scalers of Qt and of ffmpeg do not agree on a grain of more than a few levels).
    """
    width, height = 640, 160
    noise = random.Random(7)
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            grain = noise.randrange(-3, 4)
            red = 128 + 90 * math.sin(x / 53 + y / 62) + 30 * math.sin(x / 101) * math.cos(y / 62)
            green = 120 + 80 * math.cos(x / 62 - y / 53) + 35 * math.sin((x + y) / 101)
            blue = 110 + 70 * math.sin((x - y) / 53) + 40 * math.cos(x / 62 + y / 101)
            pixels += bytes(min(255, max(0, round(v) + grain)) for v in (red, green, blue))
            pixels.append(255)
    image = QImage(bytes(pixels), width, height, 4 * width, QImage.Format.Format_RGBA8888)
    return save_picture(tmp_path_factory.mktemp("photograph") / "photograph.png", image.copy())


@pytest.fixture(scope="module")
def with_holes(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Art with transparent parts: a soft ring of color, clear inside and outside it (the edges
    that a scaler cuts sharply are where Qt and ffmpeg differ most, and the other pictures of the
    menus are not compared on those).
    """
    width, height = 300, 200
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            distance = ((x - 150) ** 2 + (y - 100) ** 2) ** 0.5
            opacity = round(255 * max(0.0, 1 - abs(distance - 80) / 30))
            pixels += bytes((255, 100 + x // 3, 40 + y // 2, opacity))
    image = QImage(bytes(pixels), width, height, 4 * width, QImage.Format.Format_RGBA8888)
    return save_picture(tmp_path_factory.mktemp("holes") / "holes.png", image.copy())


def as_image(canvas: Canvas) -> QImage:
    width, height = canvas.width, canvas.height
    return QImage(canvas.rgba(), width, height, 4 * width, QImage.Format.Format_RGBA8888).copy()


def both(button: Button, state: ButtonState, fonts: Path) -> Pair:
    """The button drawn by Qt, then without it."""
    return render_button(button, state), as_image(menus.draw_button(button, state, fonts))


@pytest.mark.usefixtures("reads")
class TestTheSameButton:
    @pytest.mark.parametrize("fit", list(FitMode))
    @pytest.mark.parametrize("radius", [0, 12, 36])
    @pytest.mark.parametrize("border", [0, 4, 8])
    def test_a_photograph(
        self, fit: FitMode, radius: int, border: int, photograph: Path, fonts: Path
    ) -> None:
        style = style_of(
            fill="#1F2937CC",
            border=border,
            corner_radius=radius,
            image_path=photograph,
            image_fit=fit,
        )
        for state in STATES:
            assert difference(both(button_of(style), state, fonts), 8) < 0.01

    @pytest.mark.parametrize("fit", list(FitMode))
    @pytest.mark.parametrize("radius", [0, 12, 36])
    def test_art_with_transparent_parts_over_a_plate(
        self, fit: FitMode, radius: int, with_holes: Path, fonts: Path
    ) -> None:
        style = style_of(
            fill="#7F1D1DE0", border=4, corner_radius=radius, image_path=with_holes, image_fit=fit
        )
        for state in STATES:
            assert difference(both(button_of(style, (400, 100)), state, fonts), 8) < 0.01

    def test_a_picture_for_each_state(
        self, photograph: Path, with_holes: Path, fonts: Path
    ) -> None:
        style = style_of(border=4, corner_radius=36)
        style.normal.image_path = photograph
        style.selected.image_path = with_holes
        style.activated.image_path = photograph
        for state in STATES:
            assert difference(both(button_of(style), state, fonts), 8) < 0.01

    def test_the_states_do_not_show_the_same_picture(
        self, photograph: Path, with_holes: Path, fonts: Path
    ) -> None:
        style = style_of(corner_radius=12, image_path=photograph)
        style.selected.image_path = with_holes
        shown = [as_image(menus.draw_button(button_of(style), state, fonts)) for state in STATES]
        assert difference((shown[0], shown[2]), 0) == 0
        assert difference((shown[0], shown[1]), 8) > 0.05

    @pytest.mark.parametrize("fit", list(FitMode))
    def test_a_missing_file_is_the_same_plain_box(
        self, fit: FitMode, tmp_path: Path, fonts: Path
    ) -> None:
        """Each of the two draws the button whose file is missing as it draws the same button with
        no picture at all, label included: to the last level. They are not compared with each
        other here, as the other tests of this module do without a label: Qt and the drawing
        without it do not write a text alike on every system (on Windows, 1.2 % of the channels
        are 8 levels apart on the word of this button).
        """
        plain = style_of(fill="#1F2937CC", border=4)
        missing = style_of(
            fill="#1F2937CC", border=4, image_path=tmp_path / "nowhere.png", image_fit=fit
        )
        for state in STATES:
            drawn = both(button_of(missing, label="Lire"), state, fonts)
            expected = both(button_of(plain, label="Lire"), state, fonts)
            assert difference((drawn[0], expected[0]), 0) == 0, "Qt"
            assert difference((drawn[1], expected[1]), 0) == 0, "without Qt"


@pytest.mark.usefixtures("reads")
class TestAFileNamedLikeASequence:
    """ffmpeg takes ``a%d.png`` for the first of numbered files: the picture is still drawn, by the
    two, as is one in a folder with that kind of name.
    """

    @pytest.mark.parametrize("name", ["a%d.png", "a%03d.png", "50%.png"])
    def test_the_picture_is_drawn_by_both(self, name: str, tmp_path: Path, fonts: Path) -> None:
        picture = halves(tmp_path / name, 200, 100, "#FF0000", "#0000FF")
        style = style_of(corner_radius=0, image_path=picture, image_fit=FitMode.STRETCH)
        for state in STATES:
            qt, ours = both(button_of(style, (200, 100)), state, fonts)
            assert difference((qt, ours), 8) < 0.01
            assert difference((ours, QImage(str(picture))), 8) < 0.01

    def test_the_picture_in_a_folder_with_such_a_name_is_drawn_by_both(
        self, tmp_path: Path, fonts: Path
    ) -> None:
        folder = tmp_path / "shots%d"
        folder.mkdir()
        picture = halves(folder / "picture.png", 200, 100, "#FF0000", "#0000FF")
        style = style_of(corner_radius=0, image_path=picture, image_fit=FitMode.STRETCH)
        qt, ours = both(button_of(style, (200, 100)), ButtonState.NORMAL, fonts)
        assert difference((ours, QImage(str(picture))), 8) < 0.01
        assert difference((qt, ours), 8) < 0.01


@pytest.mark.usefixtures("reads")
class TestAPictureOfTheSizeOfTheButton:
    @pytest.fixture
    def stripes(self, tmp_path: Path) -> Path:
        """Eight colors, in bands the width of the button: the picture is not changed."""
        colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)] * 2
        image = QImage(620, 110, QImage.Format.Format_ARGB32)
        for x in range(620):
            red, green, blue = colors[x * 8 // 620]
            for y in range(110):
                image.setPixel(x, y, 0xFF000000 | red << 16 | green << 8 | blue)
        return save_picture(tmp_path / "stripes.png", image)

    @pytest.mark.parametrize("fit", list(FitMode))
    def test_nothing_of_it_is_changed_whatever_the_fit(
        self, fit: FitMode, stripes: Path, fonts: Path
    ) -> None:
        style = style_of(corner_radius=0, image_path=stripes, image_fit=fit)
        source = QImage(str(stripes))
        qt, ours = both(button_of(style), ButtonState.NORMAL, fonts)
        for image in (qt, ours):
            assert difference((image, source), 0) == 0

    @pytest.mark.parametrize("fit", list(FitMode))
    def test_nor_by_the_colors_of_a_palette_that_it_fits_in(
        self, fit: FitMode, stripes: Path, tmp_path: Path, fonts: Path
    ) -> None:
        """Eight colors are far from the 254 that the buttons of a menu share: the three states
        come out of the palette as the picture is.
        """
        style = style_of(corner_radius=0, image_path=stripes, image_fit=fit)
        project = project_with(Button(label="", rect=Rect(0, 0, 620, 110), style=style))
        source = QImage(str(stripes))
        _background, *states = draw(project, tmp_path, fonts)
        assert len(states) == 3
        for pair in states:
            for image in pair:
                assert difference((image, source), 0) == 0


@pytest.mark.usefixtures("reads")
def test_the_picture_of_a_button_after_the_palette_of_the_menu(tmp_path: Path, fonts: Path) -> None:
    """The pictures that the disc is made of, once the colors of the buttons of the menu are
    brought to their palette, are the same with and without Qt: this art has few enough colors for
    the palette to leave it as it is.
    """
    picture = halves(tmp_path / "two.png", 200, 100, "#FF0000", "#0000FF")
    style = style_of(
        fill="#7F1D1DE0", border=4, corner_radius=12, image_path=picture, image_fit=FitMode.CONTAIN
    )
    project = project_with(
        Button(label="", rect=Rect(100, 100, 400, 100), style=style),
        background=Background(kind=BackgroundKind.COLOR, color=BLUE),
    )
    background, *states = draw(project, tmp_path, fonts)
    assert difference(background, 1) == 0
    for pair in states:
        for image in pair:
            rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
            assert color_count([bytes(rgba.constBits())]) < MAX_COLORS
        assert difference(pair, 8) < 0.01


@pytest.mark.usefixtures("reads")
def test_the_plate_of_a_translucent_picture_is_the_fill_of_the_state(
    tmp_path: Path, fonts: Path
) -> None:
    """A picture that is half there over a fill that is clear shows what is under the button:
    nothing, so that the menu behind it shows through the burned button.
    """
    picture = halves(tmp_path / "half.png", 200, 100, "#FF000080", "#0000FF80")
    style = style_of(fill=CLEAR, corner_radius=0, image_path=picture, image_fit=FitMode.STRETCH)
    qt, ours = both(button_of(style, (200, 100)), ButtonState.NORMAL, fonts)
    for image in (qt, ours):
        assert image.pixelColor(50, 50).alpha() == pytest.approx(128, abs=1)
    assert difference((qt, ours), 1) < 0.01
