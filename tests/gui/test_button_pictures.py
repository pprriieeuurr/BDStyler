"""A button that shows a picture, as Qt draws it: the fill, the picture over it, the border over
both, then the label; the picture fitted to the whole button and cut to its rounded outline; and
the plain box where the file cannot be read.

The pictures are made here (a PNG in a folder), the labels are empty but where a label is the
point: the fonts of a machine are not what is compared.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen

from bdstyler.gui import painting
from bdstyler.gui.menu_raster import render_button
from bdstyler.gui.qt_utils import RASTER_FORMAT, to_qcolor
from bdstyler.models import (
    Button,
    ButtonState,
    ButtonStyle,
    FitMode,
    FontStyle,
    Rect,
    StateStyle,
)

from ..raster.picture_support import (
    BLUE,
    CLEAR,
    GREEN,
    RED,
    YELLOW,
    Pixel,
    button_of,
    flat,
    halves,
    near,
    save_picture,
    style_of,
)


def at(image: QImage, x: int, y: int) -> Pixel:
    color = image.pixelColor(x, y)
    return color.red(), color.green(), color.blue(), color.alpha()


def drawn_before(button: Button, state: ButtonState) -> QImage:
    """The box as it was drawn before a button could show a picture: fill and border by ONE call
    of the painter, with the brush and the pen together.
    """
    style = button.style.for_state(state)
    width, height = button.rect.width, button.rect.height
    image = QImage(width, height, RASTER_FORMAT)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    half = style.border_width / 2
    body = QRectF(0, 0, width, height).adjusted(half, half, -half, -half)
    painter.setBrush(QBrush(to_qcolor(style.fill)))
    if style.border_width > 0:
        painter.setPen(QPen(to_qcolor(style.border_color), style.border_width))
    else:
        painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(body, button.style.corner_radius, button.style.corner_radius)
    painter.end()
    return image.convertToFormat(QImage.Format.Format_ARGB32)


def same_pixels(one: QImage, other: QImage) -> bool:
    return one.size() == other.size() and bytes(one.constBits()) == bytes(other.constBits())


@pytest.mark.usefixtures("qapp")
class TestTheOrderOfWhatIsDrawn:
    def test_the_fill_is_behind_the_picture_and_shows_through_it(self, tmp_path: Path) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, "#FF000080")
        image = render_button(
            button_of(style_of(fill=BLUE, image_path=picture)), ButtonState.NORMAL
        )
        assert near(at(image, 310, 55), (128, 0, 127, 255))  # the picture over the plate

    def test_an_opaque_picture_hides_the_fill(self, tmp_path: Path) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        image = render_button(
            button_of(style_of(fill=BLUE, image_path=picture)), ButtonState.NORMAL
        )
        assert at(image, 310, 55) == (255, 0, 0, 255)

    def test_a_picture_with_transparent_parts_shows_the_fill_there_only(
        self, tmp_path: Path
    ) -> None:
        picture = halves(tmp_path / "half.png", 620, 110, "#00000000", RED)
        style = style_of(fill=BLUE, image_path=picture, image_fit=FitMode.STRETCH)
        image = render_button(button_of(style), ButtonState.NORMAL)
        assert at(image, 150, 55) == (0, 0, 255, 255)
        assert at(image, 450, 55) == (255, 0, 0, 255)

    def test_the_border_is_drawn_over_the_picture(self, tmp_path: Path) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        image = render_button(
            button_of(style_of(fill=BLUE, border=8, corner_radius=0, image_path=picture)),
            ButtonState.NORMAL,
        )
        # The picture goes to the middle of the border, the border covers it: 6 is in the border.
        assert at(image, 6, 55) == (0, 255, 0, 255)
        assert at(image, 55, 6) == (0, 255, 0, 255)
        assert at(image, 20, 55) == (255, 0, 0, 255)

    @pytest.mark.parametrize("border", [1, 2])
    def test_a_thin_border_is_drawn_over_the_picture_too(self, border: int, tmp_path: Path) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        image = render_button(
            button_of(style_of(fill=BLUE, border=border, corner_radius=0, image_path=picture)),
            ButtonState.NORMAL,
        )
        assert at(image, 0, 55) == (0, 255, 0, 255)
        assert at(image, 55, 0) == (0, 255, 0, 255)
        assert at(image, 20, 55) == (255, 0, 0, 255)

    def test_a_translucent_border_lets_the_picture_show_through(self, tmp_path: Path) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        state = StateStyle(fill=CLEAR, border_width=8, border_color="#00FF0080")
        style = ButtonStyle(
            normal=state, selected=state, activated=state, corner_radius=0, image_path=picture
        )
        image = render_button(button_of(style), ButtonState.NORMAL)
        assert near(at(image, 6, 55), (127, 128, 0, 255), 2)  # the border over the picture
        assert at(image, 1, 55)[3] == 128  # beyond the middle of the border: the border alone

    def test_the_label_is_over_the_border_and_the_picture(self, tmp_path: Path) -> None:
        """Full of the color of the text where a letter is large and heavy: a few hundred pixels
        of an "M" 90 pixels high, whatever the font that stands for the one asked.
        """
        picture = flat(tmp_path / "blue.png", 300, 130, BLUE)
        text = StateStyle(fill=CLEAR, border_width=4, border_color=GREEN, text_color=YELLOW)
        style = ButtonStyle(normal=text, selected=text, activated=text, image_path=picture)
        font = FontStyle(size=90, bold=True)
        shown = Button(label="M", font=font, rect=Rect(0, 0, 300, 130), style=style)
        empty = Button(label="", font=font, rect=Rect(0, 0, 300, 130), style=style)

        def count(image: QImage) -> int:
            return sum(
                at(image, x, y) == (255, 255, 0, 255)
                for x in range(image.width())
                for y in range(image.height())
            )

        assert count(render_button(shown, ButtonState.NORMAL)) >= 20
        assert count(render_button(empty, ButtonState.NORMAL)) == 0


@pytest.mark.usefixtures("qapp")
class TestTheClipToTheRoundedOutline:
    def test_the_corners_of_a_picture_do_not_poke_out_of_a_round_button(
        self, tmp_path: Path
    ) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        round_ = render_button(
            button_of(style_of(corner_radius=36, image_path=picture)), ButtonState.NORMAL
        )
        square = render_button(
            button_of(style_of(corner_radius=0, image_path=picture)), ButtonState.NORMAL
        )
        assert at(round_, 0, 0)[3] == 0
        assert at(round_, 3, 3)[3] == 0
        assert at(square, 0, 0) == (255, 0, 0, 255)

    def test_the_edge_of_the_clip_is_smooth(self, tmp_path: Path) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        image = render_button(
            button_of(style_of(corner_radius=36, image_path=picture)), ButtonState.NORMAL
        )
        assert 0 < at(image, 10, 10)[3] < 255  # on the arc: covered in part
        assert at(image, 40, 40) == (255, 0, 0, 255)  # inside
        edge = [at(image, x, 10)[3] for x in range(5, 20)]
        assert edge == sorted(edge)  # more and more inside

    def test_the_picture_follows_the_outline_of_the_fill_within_a_border(
        self, tmp_path: Path
    ) -> None:
        """The picture and the fill have the same corners: no pixel of the picture is outside
        the fill, whatever the radius and the border.
        """
        picture = flat(tmp_path / "red.png", 300, 100, "#FF0000")
        for radius in (0, 12, 36):
            for border in (0, 4, 8):
                box = button_of(
                    style_of(fill=BLUE, border=border, corner_radius=radius), (300, 100)
                )
                with_picture = button_of(
                    style_of(fill=BLUE, border=border, corner_radius=radius, image_path=picture),
                    (300, 100),
                )
                plain = render_button(box, ButtonState.NORMAL)
                shown = render_button(with_picture, ButtonState.NORMAL)
                for x in range(300):
                    for y in (0, 1, 2, 3, 50, 97, 98, 99):
                        assert (at(plain, x, y)[3] == 0) == (at(shown, x, y)[3] == 0)

    def test_the_clip_of_the_painter_is_kept(self, tmp_path: Path) -> None:
        """The editor, the sidebar and the gallery paint in a clip of their own: the picture is
        cut by it as well, and the painter has it again once the button is drawn.
        """
        picture = flat(tmp_path / "red.png", 200, 100, RED)
        button = button_of(style_of(corner_radius=0, image_path=picture), (200, 100))
        image = QImage(200, 100, RASTER_FORMAT)
        image.fill(0)
        painter = QPainter(image)
        painter.setClipRect(QRect(0, 0, 80, 100))
        painting.paint_button(painter, button, ButtonState.NORMAL)
        assert painter.clipBoundingRect().toRect() == QRect(0, 0, 80, 100)
        painter.end()
        shown = image.convertToFormat(QImage.Format.Format_ARGB32)
        assert at(shown, 40, 50) == (255, 0, 0, 255)
        assert at(shown, 120, 50)[3] == 0  # outside the clip of the painter


@pytest.mark.usefixtures("qapp")
class TestTheFit:
    def two_colors(self, tmp_path: Path) -> Path:
        return halves(tmp_path / "halves.png", 200, 100, RED, BLUE)

    def test_contain_keeps_the_whole_picture_with_bands_at_the_sides(self, tmp_path: Path) -> None:
        style = style_of(
            corner_radius=0, image_path=self.two_colors(tmp_path), image_fit=FitMode.CONTAIN
        )
        image = render_button(button_of(style), ButtonState.NORMAL)  # 220 × 110 in the middle
        assert at(image, 100, 55)[3] == 0
        assert at(image, 500, 55)[3] == 0
        assert at(image, 250, 55) == (255, 0, 0, 255)
        assert at(image, 370, 55) == (0, 0, 255, 255)

    def test_cover_fills_the_button_and_crops_the_picture(self, tmp_path: Path) -> None:
        style = style_of(
            corner_radius=0, image_path=self.two_colors(tmp_path), image_fit=FitMode.COVER
        )
        image = render_button(button_of(style), ButtonState.NORMAL)
        assert all(
            at(image, x, y)[3] == 255 for x in (0, 100, 309, 310, 500, 619) for y in (0, 55, 109)
        )
        assert at(image, 100, 55) == (255, 0, 0, 255)
        assert at(image, 500, 55) == (0, 0, 255, 255)

    def test_stretch_shows_both_halves_over_the_whole_width(self, tmp_path: Path) -> None:
        style = style_of(
            corner_radius=0, image_path=self.two_colors(tmp_path), image_fit=FitMode.STRETCH
        )
        image = render_button(button_of(style), ButtonState.NORMAL)
        assert all(at(image, x, 55)[3] == 255 for x in (0, 100, 309, 310, 500, 619))
        assert at(image, 100, 55) == (255, 0, 0, 255)
        assert at(image, 500, 55) == (0, 0, 255, 255)

    def test_the_picture_is_fitted_to_the_whole_button_the_border_included(
        self, tmp_path: Path
    ) -> None:
        """A border of 40 pixels, of no color, leaves the picture to be seen where it covers it:
        the picture is stretched over the 300 × 100 of the button, not over what the border
        leaves of it (a left band of a quarter of the width, a top band of a quarter of the
        height: at 80 pixels from the left the first is past, at 30 from the top the second is).
        """
        source = QImage(100, 100, QImage.Format.Format_ARGB32)
        source.fill(QColor(0, 0, 255))
        for x in range(100):
            for y in range(100):
                if x < 25:
                    source.setPixelColor(x, y, QColor(255, 0, 0))
                elif y < 25:
                    source.setPixelColor(x, y, QColor(0, 255, 0))
        picture = save_picture(tmp_path / "bands.png", source)
        style = style_of(border=40, corner_radius=0, image_path=picture, image_fit=FitMode.STRETCH)
        style.normal.border_color = CLEAR
        image = render_button(button_of(style, (300, 100)), ButtonState.NORMAL)
        assert at(image, 80, 50) == (0, 0, 255, 255)
        assert at(image, 150, 30) == (0, 0, 255, 255)
        assert at(image, 40, 50) == (255, 0, 0, 255)  # still in the band
        assert at(image, 150, 22) == (0, 255, 0, 255)

    def test_cover_is_the_default(self, tmp_path: Path) -> None:
        style = style_of(corner_radius=0, image_path=self.two_colors(tmp_path))
        assert style.image_fit is FitMode.COVER

    @pytest.mark.parametrize("fit", list(FitMode))
    def test_a_picture_of_the_size_of_the_button_is_not_changed(
        self, fit: FitMode, tmp_path: Path
    ) -> None:
        source = QImage(620, 110, QImage.Format.Format_ARGB32)
        for x in range(620):
            for y in range(110):
                source.setPixelColor(
                    x, y, QColor((x * 7) % 256, (y * 13) % 256, (x + y) % 256, 255)
                )
        picture = save_picture(tmp_path / "exact.png", source)
        style = style_of(corner_radius=0, image_path=picture, image_fit=fit)
        image = render_button(button_of(style), ButtonState.NORMAL)
        assert same_pixels(image, source)


@pytest.mark.usefixtures("qapp")
class TestEachState:
    def style_with(self, tmp_path: Path) -> ButtonStyle:
        normal, selected, activated = (
            StateStyle(fill=CLEAR, image_path=flat(tmp_path / f"{name}.png", 620, 110, color))
            for name, color in (("n", RED), ("s", GREEN), ("a", BLUE))
        )
        return ButtonStyle(normal=normal, selected=selected, activated=activated)

    def test_each_state_shows_its_own_picture(self, tmp_path: Path) -> None:
        button = button_of(self.style_with(tmp_path))
        centers = [at(render_button(button, state), 310, 55) for state in ButtonState]
        assert centers == [(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)]

    def test_the_states_without_a_picture_show_the_shared_one(self, tmp_path: Path) -> None:
        style = style_of(image_path=flat(tmp_path / "shared.png", 620, 110, YELLOW))
        button = button_of(style)
        for state in ButtonState:
            assert at(render_button(button, state), 310, 55) == (255, 255, 0, 255)

    def test_a_picture_of_a_state_wins_for_that_state_only(self, tmp_path: Path) -> None:
        style = style_of(image_path=flat(tmp_path / "shared.png", 620, 110, YELLOW))
        style.selected.image_path = flat(tmp_path / "own.png", 620, 110, RED)
        button = button_of(style)
        centers = [at(render_button(button, state), 310, 55) for state in ButtonState]
        assert centers == [(255, 255, 0, 255), (255, 0, 0, 255), (255, 255, 0, 255)]

    def test_the_border_of_a_state_is_over_the_picture_that_the_states_share(
        self, tmp_path: Path
    ) -> None:
        """One picture, a highlight: the state that is selected differs by its border."""
        picture = flat(tmp_path / "shared.png", 620, 110, BLUE)
        quiet = StateStyle(fill=CLEAR, border_width=0)
        loud = StateStyle(fill=CLEAR, border_width=6, border_color=YELLOW)
        style = ButtonStyle(normal=quiet, selected=loud, activated=quiet, image_path=picture)
        button = button_of(style)
        assert at(render_button(button, ButtonState.NORMAL), 3, 55)[:3] == (0, 0, 255)
        assert at(render_button(button, ButtonState.SELECTED), 3, 55) == (255, 255, 0, 255)


@pytest.mark.usefixtures("qapp")
class TestAPictureThatCannotBeRead:
    @pytest.fixture(params=["missing", "not a picture", "a folder", "empty file"])
    def unreadable(self, request: pytest.FixtureRequest, tmp_path: Path) -> Path:
        path = tmp_path / "picture.png"
        if request.param == "not a picture":
            path.write_text("this is not a picture", encoding="utf-8")
        elif request.param == "a folder":
            path.mkdir()
        elif request.param == "empty file":
            path.write_bytes(b"")
        return path

    def test_the_plain_box_is_drawn_and_nothing_is_raised(self, unreadable: Path) -> None:
        fill = StateStyle(fill="#1F2937CC", border_width=4, border_color=GREEN)
        plain = ButtonStyle(normal=fill, selected=fill, activated=fill)
        with_picture = ButtonStyle(
            normal=fill, selected=fill, activated=fill, image_path=unreadable
        )
        for state in ButtonState:
            expected = render_button(button_of(plain, label="Lire"), state)
            drawn = render_button(button_of(with_picture, label="Lire"), state)
            assert same_pixels(drawn, expected)

    def test_a_state_that_cannot_read_its_own_picture_does_not_fall_back_to_the_shared_one(
        self, unreadable: Path, tmp_path: Path
    ) -> None:
        """The picture of a state is the one that was asked for: the box, not another picture."""
        style = style_of(fill=BLUE, image_path=flat(tmp_path / "shared.png", 620, 110, RED))
        style.selected.image_path = unreadable
        button = button_of(style)
        assert at(render_button(button, ButtonState.NORMAL), 310, 55) == (255, 0, 0, 255)
        assert at(render_button(button, ButtonState.SELECTED), 310, 55) == (0, 0, 255, 255)


@pytest.mark.usefixtures("qapp")
class TestWithoutAPicture:
    @pytest.mark.parametrize("radius", [0, 12, 36])
    def test_the_box_is_what_one_call_of_the_painter_draws(self, radius: int) -> None:
        """The split of the fill and the border changes no byte of what was drawn before."""
        for border in (0, 2, 4, 8):
            for size in ((620, 110), (360, 90), (47, 23)):
                states = [
                    StateStyle(fill="#1F2937CC", border_color="#4B5563", border_width=border),
                    StateStyle(fill="#2563EB80", border_color="#FBBF24", border_width=border + 2),
                    StateStyle(fill=CLEAR, border_color="#FFFFFF80", border_width=border),
                ]
                style = ButtonStyle(
                    normal=states[0], selected=states[1], activated=states[2], corner_radius=radius
                )
                button = button_of(style, size)
                for state in ButtonState:
                    assert same_pixels(render_button(button, state), drawn_before(button, state))
