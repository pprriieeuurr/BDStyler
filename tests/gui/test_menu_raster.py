"""Rasterization of the menus: background, three button states, files named by the plan."""

from __future__ import annotations

import math
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPaintEvent, QPixmap, QTransform
from PySide6.QtWidgets import QApplication, QWidget

from bdstyler.bdmv.menu_palette import COARSE_ABOVE, MAX_COLORS, color_count
from bdstyler.bdmv.plan import compile_project, plan_to_json
from bdstyler.core import effects
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.templates import build_template, get_template, templates
from bdstyler.core.thumbnail_area import layout_of
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.gui import menu_raster, painting
from bdstyler.gui.menu_raster import (
    RasterError,
    render_background,
    render_button,
    render_menu_assets,
    render_menu_preview,
    render_panel,
)
from bdstyler.gui.qt_utils import RASTER_FORMAT
from bdstyler.models import (
    ButtonState,
    Chapter,
    FitMode,
    FontStyle,
    ImageElement,
    Menu,
    MenuElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
)

# Default background color of a menu: #0B1220FF
MENU_BACKGROUND = (0x0B, 0x12, 0x20)


def rgb(image: QImage, x: int, y: int) -> tuple[int, int, int]:
    color = QColor(image.pixel(x, y))
    return color.red(), color.green(), color.blue()


def rgba_bytes(image: QImage) -> bytes:
    """Pixels in straight RGBA, 4 bytes each (lines of an RGBA8888 image are never padded)."""
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
    return bytes(rgba.constBits())[: 4 * rgba.width() * rgba.height()]


class TestBackground:
    def test_size_and_opacity(self, qapp: QApplication, sample_project: Project) -> None:
        image = render_background(sample_project.menus[0])
        assert (image.width(), image.height()) == (1920, 1080)
        assert not image.hasAlphaChannel()

    def test_empty_area_has_the_background_color_and_the_banner_covers_the_top(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        image = render_background(sample_project.menus[0])
        assert rgb(image, 1000, 900) == MENU_BACKGROUND  # nothing at this place
        assert rgb(image, 10, 10) != MENU_BACKGROUND  # the "banner" of the example

    def test_hidden_elements_are_not_drawn(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        menu = sample_project.menus[0]
        banner = next(e for e in menu.elements if e.name == "bandeau")
        banner.visible = False
        assert rgb(render_background(menu), 10, 10) == MENU_BACKGROUND

    def test_buttons_are_not_part_of_the_background(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        # a button covers (160, 400)-(640, 490): its place stays empty in the background
        assert rgb(render_background(sample_project.menus[0]), 400, 445) == MENU_BACKGROUND

    def test_translucent_background_color_is_composited_on_black(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        menu = sample_project.menus[1]
        menu.background.color = "#FFFFFF80"
        red, green, blue = rgb(render_background(menu), 1000, 900)
        assert red == green == blue and 120 <= red <= 136  # 50 % white on black


def menu_of(*elements: MenuElement, color: str = "#000000") -> Menu:
    """A menu of one color, made of these elements."""
    menu = Menu(name="Effets", elements=list(elements))
    menu.background.color = color
    return menu


def shadowed(place: Rect, color: str = "#FFFFFF", **shadow: int | str) -> ShapeElement:
    """A rectangle over a sharp red shadow, unless ``shadow`` says otherwise."""
    fields = {"shadow_color": "#FF0000", "shadow_blur": 0, **shadow}
    return ShapeElement(rect=place, fill=color, shadow=True, **fields)


@pytest.fixture
def kept(monkeypatch: pytest.MonkeyPatch) -> list[MenuElement]:
    """The pictures of the effects kept from one drawing to the next: none at first, and the
    elements for which some are made from then on.
    """
    monkeypatch.setattr(painting, "_RECENT", painting._Recent())
    made: list[MenuElement] = []
    make = effects.underlays

    def counted(
        element: MenuElement, silhouette: Callable[[int, int, int, int], bytes]
    ) -> list[effects.Layer]:
        made.append(element)
        return make(element, silhouette)

    monkeypatch.setattr(effects, "underlays", counted)
    return made


@pytest.fixture
def textured(monkeypatch: pytest.MonkeyPatch) -> list[effects.Gradient]:
    """The gradients of which a texture is made from now on, one for each time."""
    made: list[effects.Gradient] = []
    make = effects.Gradient.texture

    def counted(colors: effects.Gradient, left: int, top: int, width: int, height: int) -> bytes:
        made.append(colors)
        return make(colors, left, top, width, height)

    monkeypatch.setattr(effects.Gradient, "texture", counted)
    return made


#: What the view of the editor asks of the painter of a menu.
SMOOTH = QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
YELLOW, BLUE = (255, 238, 0), (0, 0, 255)


def yellow_to_blue(angle: int, width: int = 300, height: int = 200) -> ShapeElement:
    """A rectangle filled from yellow to blue."""
    return ShapeElement(
        rect=Rect(0, 0, width, height), fill="#FFEE00", gradient=True, gradient_color="#0000FF",
        gradient_angle=angle,
    )  # fmt: skip


def seen_in_a_view(
    element: ShapeElement, scale: float, shift: float, over: tuple[int, int, int], ratio: float
) -> QImage:
    """The picture of an element as a view shows it: ``scale`` times its size by a painter that
    smooths, its corner ``shift`` after the pixel (20, 20), over one color, on a screen that has
    ``ratio`` pixels for one.
    """
    width = round((element.rect.width * scale + 40) * ratio)
    height = round((element.rect.height * scale + 40) * ratio)
    image = QImage(width, height, RASTER_FORMAT)
    image.setDevicePixelRatio(ratio)
    image.fill(QColor(*over))
    painter = QPainter(image)
    painter.setRenderHints(SMOOTH, True)
    painter.translate(20 + shift, 20 + shift)
    painter.scale(scale, scale)
    painting.paint_element(painter, element)
    painter.end()
    return image


def furthest(image: QImage, part: QRect, color: tuple[int, int, int]) -> int:
    """How far from a color, in levels, a part of an opaque picture goes."""
    pixels = rgba_bytes(image.copy(part))
    return max(
        max(abs(level - wanted) for level in (min(pixels[channel::4]), max(pixels[channel::4])))
        for channel, wanted in enumerate(color)
    )


class Shown(QWidget):
    """A widget that shows a part of one shape, far from the corner of the shape, at half its
    size.
    """

    #: The point of the shape that is at the corner of the widget.
    CORNER = (1600, 900)

    def __init__(self, element: ShapeElement, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.element = element

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.scale(0.5, 0.5)
        painter.translate(-self.CORNER[0], -self.CORNER[1])
        painting.paint_element(painter, self.element)
        painter.end()


class TestEffects:
    def test_a_shadow_falls_outside_the_box_of_its_element(self, qapp: QApplication) -> None:
        shape = shadowed(Rect(400, 300, 200, 100), shadow_dx=40, shadow_dy=30)
        image = render_background(menu_of(shape))
        assert rgb(image, 500, 350) == rgb(image, 599, 399) == (255, 255, 255)  # over its shadow
        assert rgb(image, 620, 415) == rgb(image, 639, 429) == (255, 0, 0)  # as far as it is moved
        assert rgb(image, 641, 431) == rgb(image, 620, 320) == rgb(image, 420, 420) == (0, 0, 0)
        assert rgb(image, 380, 350) == rgb(image, 500, 280) == (0, 0, 0)  # none on the other sides

    def test_a_blurred_shadow_fades_evenly_around_the_shape(self, qapp: QApplication) -> None:
        shape = shadowed(Rect(400, 300, 200, 100), "#0000FF", shadow_dx=0, shadow_dy=0)
        shape.shadow_blur = 10
        image = render_background(menu_of(shape))
        levels = [rgb(image, 599 + far, 350)[0] for far in (1, 4, 7, 10, 13)]
        assert levels == sorted(levels, reverse=True) and len(set(levels)) == 5
        assert levels[0] < 255 and levels[-1] == 0
        for far in (1, 4, 7, 10):
            there = rgb(image, 599 + far, 350)
            assert rgb(image, 400 - far, 350) == there  # at the left as at the right
            assert rgb(image, 500, 300 - far) == rgb(image, 500, 399 + far) == there

    def test_a_shadow_is_cut_by_the_edges_of_the_menu(self, qapp: QApplication) -> None:
        corner = shadowed(Rect(20, 20, 100, 60), shadow_dx=-60, shadow_dy=-60)
        opposite = shadowed(Rect(1800, 1000, 100, 60), shadow_dx=60, shadow_dy=60)
        soft = shadowed(Rect(900, 1000, 100, 60), shadow_dx=0, shadow_dy=300, shadow_blur=40)
        image = render_background(menu_of(corner, opposite, soft))
        assert (image.width(), image.height()) == (1920, 1080)
        assert rgb(image, 0, 0) == rgb(image, 1919, 1079) == (255, 0, 0)
        assert rgb(image, 950, 1079) == (0, 0, 0)  # the third one is wholly below the menu

    @pytest.mark.parametrize(
        ("rotation", "filled", "empty"),
        [
            (0, [(810, 510), (1090, 590)], [(950, 420), (950, 680)]),
            (90, [(950, 420), (950, 680), (910, 410), (990, 690)], [(810, 510), (1090, 590)]),
            (45, [(950, 550), (860, 460), (1040, 640)], [(810, 510), (1090, 590), (1040, 460)]),
        ],
    )
    def test_a_shape_turns_about_the_centre_of_its_box(
        self,
        qapp: QApplication,
        rotation: int,
        filled: list[tuple[int, int]],
        empty: list[tuple[int, int]],
    ) -> None:
        shape = ShapeElement(rect=Rect(800, 500, 300, 100), fill="#FFFFFF", rotation=rotation)
        image = render_background(menu_of(shape))
        assert [rgb(image, *point) for point in filled] == [(255, 255, 255)] * len(filled)
        assert [rgb(image, *point) for point in empty] == [(0, 0, 0)] * len(empty)

    @pytest.mark.parametrize(
        ("angle", "rotation", "points"),
        [
            (0, 0, [(101, 120), (165, 120), (229, 149), (356, 101)]),  # 1, 65, 129 and 256 across
            (90, 0, [(110, 101), (300, 165), (355, 229), (230, 356)]),
            (0, 180, [(356, 120), (292, 300), (228, 349), (101, 110)]),  # it turns with the shape
            (270, 0, [(110, 356), (300, 292), (355, 228), (230, 101)]),
        ],
    )
    def test_a_gradient_goes_from_the_color_to_the_other_across_the_shape(
        self, qapp: QApplication, angle: int, rotation: int, points: list[tuple[int, int]]
    ) -> None:
        """256 pixels from black to white: every pixel of the way has its level."""
        shape = ShapeElement(rect=Rect(101, 101, 256, 256), fill="#000000", rotation=rotation)
        shape.gradient, shape.gradient_color, shape.gradient_angle = True, "#FFFFFF", angle
        image = render_background(menu_of(shape, color="#FF0000"))
        levels = [rgb(image, *point) for point in points]
        assert levels == [(0, 0, 0), (64, 64, 64), (128, 128, 128), (255, 255, 255)]
        assert rgb(image, 100, 229) == rgb(image, 357, 229) == (255, 0, 0)  # and none outside

    def test_the_gradient_of_a_shape_far_larger_than_the_menu(self, qapp: QApplication) -> None:
        """Its colors are only worked out for what the picture shows of it."""
        shape = ShapeElement(rect=Rect(-1000, -1000, 4000, 3000), fill="#000000", gradient=True)
        shape.gradient_color, shape.gradient_angle = "#FFFFFF", 0
        image = render_background(menu_of(shape, color="#FF0000"))
        # 256 bands across 4000 pixels, of which the menu shows those from 1000 to 2920
        levels = [rgb(image, x, y)[0] for x, y in ((0, 0), (1000, 500), (1919, 1079))]
        assert levels == [64, 128, 186]

    @pytest.mark.parametrize("angle", [0, 90])
    @pytest.mark.parametrize(("ratio", "alone"), [(1, False), (2, False), (2, True), (1.5, True)])
    def test_the_gradient_of_a_huge_shape_shown_by_a_widget(
        self, qapp: QApplication, angle: int, ratio: float, alone: bool
    ) -> None:
        """Its colors are worked out for all that the widget shows of it: wherever the widget is
        in its window, and on a screen that has several pixels for one.
        """
        shape = ShapeElement(rect=Rect(0, 0, 4000, 2400), fill="#FF0000", gradient=True)
        shape.gradient_color, shape.gradient_angle = "#0000FF", angle
        window = QWidget()
        window.resize(800, 600)
        view = Shown(shape, window)
        view.setGeometry(300, 200, 400, 240)
        drawn = view if alone else window
        pixmap = QPixmap(drawn.size() * ratio)
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.black)
        drawn.render(pixmap)
        image = pixmap.toImage()
        left, top = (0, 0) if alone else (300, 200)
        for x in (1650, 2000, 2350):
            for y in (950, 1150, 1350):
                band = x * 256 // 4000 if angle == 0 else y * 256 // 2400
                across = round((left + (x - Shown.CORNER[0]) / 2) * ratio)
                down = round((top + (y - Shown.CORNER[1]) / 2) * ratio)
                assert rgb(image, across, down) == pytest.approx((255 - band, 0, band), abs=2)

    def test_the_gradient_of_a_huge_shape_on_a_picture_with_a_pixel_ratio(
        self, qapp: QApplication
    ) -> None:
        shape = ShapeElement(rect=Rect(0, 0, 4000, 2400), fill="#FF0000", gradient=True)
        shape.gradient_color, shape.gradient_angle = "#0000FF", 0
        image = QImage(800, 480, RASTER_FORMAT)
        image.setDevicePixelRatio(2)
        painter = QPainter(image)
        painter.scale(0.1, 0.1)
        painting.paint_element(painter, shape)
        painter.end()
        for x in (100, 1000, 2000, 3000, 3900):
            band = x * 256 // 4000
            for y in (100, 1200, 2300):
                there = rgb(image, round(x * 0.2), round(y * 0.2))
                assert there == pytest.approx((255 - band, 0, band), abs=2)

    @pytest.mark.parametrize("angle", [0, 90])
    @pytest.mark.parametrize(
        ("scale", "shift", "ratio"),
        [
            (2, 0, 1), (3, 0.5, 1), (1.5, 0.25, 1), (1, 0.5, 1), (1, 0, 2),  # at its size or larger
            (0.5, 0.9, 1), (0.3, 0.77, 1), (0.2, 0.77, 1),  # smaller: a menu fitted in its view
        ],
    )  # fmt: skip
    def test_an_end_of_a_gradient_takes_nothing_of_the_color_of_the_other(
        self, qapp: QApplication, angle: int, scale: float, shift: float, ratio: float
    ) -> None:
        """A painter that smooths gives a pixel some of the color of those around it, beyond the
        edge of the shape too. Over the color of an end of the gradient, the edge of the shape at
        that end does not show.
        """
        shape = yellow_to_blue(angle)
        long = shape.rect.width if angle == 0 else shape.rect.height
        for over, edge in ((YELLOW, 20 + shift), (BLUE, 20 + shift + long * scale)):
            image = seen_in_a_view(shape, scale, shift, over, ratio)
            size = image.width() if angle == 0 else image.height()
            # All of the picture on that side of the shape, and the pixels that its edge goes
            # through (the first that it fills, when it goes between two).
            if over == YELLOW:
                first, last = 0, math.floor(edge * ratio)
            else:
                first, last = math.ceil(edge * ratio) - 1, size - 1
            part = QRect(first, 0, last - first + 1, image.height())
            if angle == 90:
                part = QRect(0, first, image.width(), last - first + 1)
            assert furthest(image, part, over) <= 3

    @pytest.mark.parametrize(
        ("scale", "ratio", "around"),
        [
            (1, 1, 1), (8, 1, 1), (1, 2, 1), (0.5, 2, 1), (0.999999999, 1, 1),
            (0.5, 1, 2), (0.2, 1, 3), (0.05, 1, 11), (0.001, 1, 16),
        ],
    )  # fmt: skip
    def test_the_texture_of_a_gradient_has_around_it_the_pixels_that_the_painter_takes(
        self, qapp: QApplication, scale: float, ratio: float, around: int
    ) -> None:
        """One pixel of the menu around the shape when the menu is shown at its size or larger,
        more when it is shown smaller, and never many.
        """
        shape = yellow_to_blue(90, 30, 20)
        image = QImage(64, 64, RASTER_FORMAT)
        image.setDevicePixelRatio(ratio)
        painter = QPainter(image)
        painter.setWorldTransform(QTransform.fromScale(scale, scale))
        left, top, texture = painting._texture(painter, shape, (0, 0, 30, 20))
        painter.end()
        assert (left, top) == (-around, -around)
        assert (texture.width(), texture.height()) == (30 + 2 * around, 20 + 2 * around)
        pixels = rgba_bytes(texture)
        count = around * texture.width()  # the rows above and below: in the color of each end
        assert pixels[: 4 * count] == bytes((*YELLOW, 255)) * count
        assert pixels[-4 * count :] == bytes((*BLUE, 255)) * count

    @pytest.mark.parametrize("angle", [0, 90, 30, 225])
    def test_a_gradient_at_its_size_is_its_bands_to_the_byte(
        self, qapp: QApplication, angle: int
    ) -> None:
        """On the disc, and in a view that shows the menu at its size: what the texture has around
        the shape for the other views changes no pixel.
        """
        shape = yellow_to_blue(angle, 300, 141)
        texture = effects.gradient_of(shape).texture(0, 0, 300, 141)
        bands = rgba_bytes(painting._picture(texture, 300, 141))
        assert len({bands[at : at + 4] for at in range(0, len(bands), 4)}) > 100  # many colors
        view = seen_in_a_view(shape, 1, 0, (255, 0, 0), 1)
        assert rgba_bytes(view.copy(20, 20, 300, 141)) == bands
        shape.rect = Rect(100, 60, 300, 141)
        disc = render_background(menu_of(shape, color="#FF0000"))
        assert rgba_bytes(disc.copy(100, 60, 300, 141)) == bands
        for image, left, top in ((view, 20, 20), (disc, 100, 60)):
            above, below = QRect(left - 1, top - 1, 302, 1), QRect(left - 1, top + 141, 302, 1)
            before, after = QRect(left - 1, top - 1, 1, 143), QRect(left + 300, top - 1, 1, 143)
            for side in (above, below, before, after):  # all round the shape: the menu
                assert furthest(image, side, (255, 0, 0)) == 0

    @pytest.mark.parametrize(
        ("opacity", "shown"),
        [(100, (200, 100, 0)), (50, (100, 50, 128)), (20, (40, 20, 204)), (0, (0, 0, 255))],
    )
    def test_a_picture_is_as_opaque_as_asked(
        self, qapp: QApplication, tmp_path: Path, opacity: int, shown: tuple[int, int, int]
    ) -> None:
        picture = QImage(40, 20, QImage.Format.Format_RGB32)
        picture.fill(QColor(200, 100, 0))
        assert picture.save(str(tmp_path / "orange.png"))
        element = ImageElement(
            rect=Rect(100, 100, 80, 40),
            path=tmp_path / "orange.png",
            fit=FitMode.STRETCH,
            opacity=opacity,
        )
        image = render_background(menu_of(element, color="#0000FF"))
        # Qt blends as its platform does: the macOS runner (Arm) is two off at 20 %.
        close = 2 if sys.platform == "darwin" else 1
        assert rgb(image, 140, 120) == pytest.approx(shown, abs=close)
        assert rgb(image, 101, 101) == pytest.approx(shown, abs=close)
        assert rgb(image, 99, 120) == rgb(image, 140, 141) == (0, 0, 255)

    def test_the_marker_of_a_missing_picture_is_never_dimmed(
        self, qapp: QApplication, tmp_path: Path
    ) -> None:
        pictures = []
        for opacity in (100, 30, 0):
            element = ImageElement(
                rect=Rect(100, 100, 400, 200), path=tmp_path / "absente.png", opacity=opacity
            )
            pictures.append(render_background(menu_of(element)))
        assert pictures[0] == pictures[1] == pictures[2] != render_background(menu_of())

    @pytest.mark.parametrize(
        "element",
        [
            shadowed(Rect(0, 0, 200, 100), shadow_dx=-35, shadow_dy=20, shadow_blur=12),
            ShapeElement(shape=ShapeKind.STAR, rect=Rect(0, 0, 201, 100), rotation=90),
            ShapeElement(rect=Rect(0, 0, 200, 100), rotation=33, stroke_width=9, gradient=True),
            ShapeElement(
                shape=ShapeKind.ELLIPSE, rect=Rect(0, 0, 200, 100), rotation=300, shadow=True
            ),
            TextElement(rect=Rect(0, 0, 300, 90), text="Titre", outline_width=12),
            TextElement(
                rect=Rect(0, 0, 300, 90), text="Titre", outline_width=3, shadow=True, shadow_dx=-40
            ),
            ShapeElement(
                shape=ShapeKind.ELLIPSE, rect=Rect(0, 0, 41, 20), stroke_color="#FF0000",
                stroke_width=30,
            ),
            ShapeElement(
                rect=Rect(0, 0, 400, 4), stroke_color="#FF0000", stroke_width=10, rotation=180
            ),
            ShapeElement(
                rect=Rect(0, 0, 41, 20), stroke_color="#FF000080", stroke_width=60, rotation=90
            ),
        ],
        ids=[
            "shadow", "quarter turn", "turned", "turned, shadow", "outline", "outline, shadow",
            "stroke wider than the box", "wide stroke, upside down", "wide stroke, quarter turn",
        ],
    )  # fmt: skip
    def test_nothing_is_drawn_beyond_the_reach_of_an_element(
        self, qapp: QApplication, element: ShapeElement | TextElement
    ) -> None:
        """The editor repaints no more of the scene than that."""
        left, top, right, bottom = effects.reach(element)
        width, height = left + element.rect.width + right, top + element.rect.height + bottom
        image = QImage(width + 100, height + 100, RASTER_FORMAT)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.translate(50 + left, 50 + top)
        painting.paint_element(painter, element)
        painter.resetTransform()
        drawn = image.copy(50, 50, width, height)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        painter.fillRect(50, 50, width, height, Qt.GlobalColor.black)
        painter.end()
        assert any(bytes(drawn.constBits()))
        assert not any(bytes(image.constBits()))

    @pytest.mark.parametrize("kind", [ShapeKind.RECTANGLE, ShapeKind.ELLIPSE])
    def test_a_stroke_wider_than_its_box_is_drawn_as_far_as_its_reach(
        self, qapp: QApplication, kind: ShapeKind
    ) -> None:
        """The pen is as wide as asked, from each side of the box inwards: 30 pixels from the top
        of a box 20 pixels high end 10 below it, and as many above it from its bottom.
        """
        shape = ShapeElement(shape=kind, rect=Rect(100, 100, 41, 20), fill="#FFFFFF")
        shape.stroke_color, shape.stroke_width = "#FF0000", 30
        assert effects.reach(shape) == (0, 10, 0, 10)
        image = render_background(menu_of(shape))
        for y in (90, 95, 124, 129):  # the first and the last of its rows have its smooth edge
            assert rgb(image, 120, y) == pytest.approx((255, 0, 0), abs=8)
        assert rgb(image, 120, 89) == rgb(image, 120, 130) == (0, 0, 0)
        assert rgb(image, 99, 110) == rgb(image, 141, 110) == (0, 0, 0)

    def test_the_layers_of_an_element_are_made_once(
        self, qapp: QApplication, kept: list[MenuElement]
    ) -> None:
        shape = shadowed(Rect(400, 300, 200, 100), shadow_dx=40, shadow_dy=30)
        menu = menu_of(shape)
        first = render_background(menu)
        assert render_background(menu) == first
        assert kept == [shape]
        shape.rect = Rect(1000, 700, 200, 100)  # elsewhere, in other colors: the same shadow
        shape.fill = "#00FF00"
        moved = render_background(menu)
        assert kept == [shape]
        assert rgb(moved, 1220, 815) == (255, 0, 0) and rgb(moved, 620, 415) == (0, 0, 0)

    def test_they_are_made_again_when_what_they_show_changes(
        self, qapp: QApplication, kept: list[MenuElement]
    ) -> None:
        shape = shadowed(Rect(400, 300, 200, 100), shadow_dx=40, shadow_dy=30)
        menu = menu_of(shape)
        first = render_background(menu)
        shape.shadow_dx = 80
        further = render_background(menu)
        assert kept == [shape, shape]
        assert rgb(first, 670, 415) == (0, 0, 0) and rgb(further, 670, 415) == (255, 0, 0)
        shape.shadow_color = "#00FF00FF"
        assert rgb(render_background(menu), 670, 415) == (0, 255, 0)
        shape.rect = Rect(400, 300, 200, 150)
        assert rgb(render_background(menu), 670, 470) == (0, 255, 0)
        assert len(kept) == 4
        shape.shadow_dx, shape.shadow_color, shape.rect = 40, "#FF0000FF", Rect(400, 300, 200, 100)
        assert render_background(menu) == first
        assert len(kept) == 4  # as at first: still kept

    def test_two_elements_that_look_the_same_share_their_layers(
        self, qapp: QApplication, kept: list[MenuElement]
    ) -> None:
        shapes = [shadowed(Rect(100 + 300 * n, 300, 200, 100), shadow_dx=40) for n in range(4)]
        image = render_background(menu_of(*shapes))
        assert kept == shapes[:1]
        assert [rgb(image, 320 + 300 * n, 350) for n in range(4)] == [(255, 0, 0)] * 4

    def test_a_layer_of_a_color_that_does_not_show_is_not_made(
        self, qapp: QApplication, kept: list[MenuElement]
    ) -> None:
        text = TextElement(rect=Rect(100, 100, 600, 120), text="Titre", outline_width=8)
        text.outline_color = "#FF000000"
        shape = shadowed(Rect(400, 500, 200, 100), shadow_color="#00000000", shadow_blur=30)
        image = render_background(menu_of(text, shape))
        assert kept == []
        text.outline_width, shape.shadow = 0, False
        assert render_background(menu_of(text, shape)) == image

    def test_a_menu_of_many_decorated_elements_is_painted_again_without_making_their_layers_again(
        self, qapp: QApplication, kept: list[MenuElement], textured: list[effects.Gradient]
    ) -> None:
        """A hundred shapes of a hundred sizes, each over its shadow and filled with a gradient:
        two hundred pictures to keep. A menu is painted in the same order every time: a store
        that kept fewer would find none of them again.
        """
        shapes = [
            ShapeElement(
                rect=Rect(10 + 190 * (n % 10), 10 + 100 * (n // 10), 20 + n, 30),
                gradient=True,
                shadow=True,
            )
            for n in range(100)
        ]
        menu = menu_of(*shapes, color="#FFFFFF")
        first = render_background(menu)
        assert kept == shapes and len(textured) == 100
        assert render_background(menu) == first
        assert kept == shapes
        assert len(textured) == 100

    def test_a_menu_of_a_hundred_shadowed_texts_makes_no_layer_again_when_it_is_painted_again(
        self, qapp: QApplication, kept: list[MenuElement]
    ) -> None:
        texts = [
            TextElement(
                rect=Rect(10 + 190 * (n % 10), 10 + 100 * (n // 10), 180, 40),
                text=f"Mot {n}",
                font=FontStyle(size=24),
                shadow=True,
            )
            for n in range(100)
        ]
        menu = menu_of(*texts, color="#FFFFFF")
        first = render_background(menu)
        assert render_background(menu) == first
        made = len(kept)
        assert render_background(menu) == first
        assert len(kept) == made  # none during the third painting
        assert kept == texts  # nor during the second one

    def test_the_pictures_kept_are_few_the_ones_used_last(self, qapp: QApplication) -> None:
        recent = painting._Recent(count=2)
        made: list[str] = []

        def pictures(name: str) -> list[tuple[int, int, QImage]]:
            def make() -> list[tuple[int, int, QImage]]:
                made.append(name)
                return [(0, 0, QImage(4, 4, RASTER_FORMAT))]

            return recent.of(name, make)

        first = pictures("a")
        assert pictures("a") is first
        pictures("b")
        pictures("a")  # used again: "b" is now the one used least recently
        pictures("c")
        assert pictures("a") is first
        pictures("b")
        assert made == ["a", "b", "c", "b"]

    def test_the_pictures_kept_do_not_outgrow_their_room(self, qapp: QApplication) -> None:
        recent = painting._Recent(room=3 * 64)  # each picture below is 64 bytes
        made: list[int] = []

        def pictures(number: int, count: int = 1) -> None:
            def make() -> list[tuple[int, int, QImage]]:
                made.append(number)
                return [(0, 0, QImage(4, 4, RASTER_FORMAT)) for _ in range(count)]

            recent.of(number, make)

        for number in (1, 2, 3, 1, 2, 3):
            pictures(number)
        assert made == [1, 2, 3]
        pictures(4)  # the fourth takes the place of the first
        pictures(2)
        pictures(1)
        assert made == [1, 2, 3, 4, 1]
        pictures(5, count=9)  # larger than the room by itself: kept alone, to be drawn
        pictures(5, count=9)
        pictures(1)
        assert made == [1, 2, 3, 4, 1, 5, 1]


class TestButtons:
    def test_size_format_and_transparent_corners(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        button = sample_project.menus[0].buttons()[0]
        image = render_button(button, ButtonState.NORMAL)
        assert (image.width(), image.height()) == (button.rect.width, button.rect.height)
        assert image.format() == QImage.Format.Format_ARGB32
        assert image.pixelColor(0, 0).alpha() == 0  # rounded corner: transparent
        assert image.pixelColor(30, 20).alpha() > 0  # body of the button

    def test_the_three_states_differ(self, qapp: QApplication, sample_project: Project) -> None:
        button = sample_project.menus[0].buttons()[0]
        pixels = {
            state: render_button(button, state).pixelColor(30, 20).name(QColor.NameFormat.HexArgb)
            for state in ButtonState
        }
        assert len(set(pixels.values())) == 3


class TestPopupMenus:
    """The pop-up menu of a title has the movie behind it: its pictures are transparent there, and
    a preview shows what stands for the movie."""

    BAR = 0xD9  # the opacity of the bar of the standard one

    @pytest.fixture
    def popup(self, qapp: QApplication, sample_project: Project) -> Menu:
        """The standard one of the film, whose background is not used."""
        film = sample_project.titles[0]
        film.popup = standard_popup(sample_project, film)
        film.popup.background.color = "#FF0000"
        return film.popup

    def test_the_panel_is_all_that_is_not_a_button_on_nothing(self, popup: Menu) -> None:
        panel = render_panel(popup)
        assert (panel.width(), panel.height()) == popup.size
        assert panel.pixelColor(4, 4).alpha() == 0  # the movie, and no background
        bar, first = popup.elements[0].rect, popup.buttons()[0].rect
        above = panel.pixelColor(bar.x + bar.width // 2, bar.y + 6)
        assert above.alpha() == self.BAR and above.blue() > above.red()  # its own dark blue
        x, y = first.x + 6, first.y + 6
        assert panel.pixelColor(x, y) == above  # behind the buttons too: they are not in it
        popup.elements[0].visible = False
        assert render_panel(popup).pixelColor(x, y).alpha() == 0

    def test_a_button_holds_what_the_panel_shows_in_its_place(self, popup: Menu) -> None:
        """The disc shows one picture at a time there: that of the button, whose rounded corners
        and translucent colors are drawn on the panel."""
        button, panel = popup.buttons()[0], render_panel(popup)
        before = panel.copy()
        for state in ButtonState:
            alone, over = render_button(button, state), render_button(button, state, panel)
            assert over.size() == alone.size() and over.format() == QImage.Format.Format_ARGB32
            assert alone.pixelColor(0, 0).alpha() == 0  # its rounded corner
            assert over.pixelColor(0, 0).alpha() == self.BAR
        faint = render_button(button, ButtonState.NORMAL)
        x, y = 8, button.rect.height // 2  # its fill, beside its label
        assert faint.pixelColor(x, y).alpha() < self.BAR
        assert render_button(button, ButtonState.NORMAL, panel).pixelColor(x, y).alpha() > self.BAR
        assert panel == before  # the panel serves every button

    def test_the_pictures_of_the_disc_have_a_hole_at_each_button(
        self, sample_project: Project, popup: Menu, tmp_path: Path
    ) -> None:
        plan = compile_project(sample_project)
        written = render_menu_assets(sample_project, plan, tmp_path)
        menu_plan = plan.titles[0].popup
        assert menu_plan is not None and plan.titles[1].popup is None
        assert len(written) == 2 + 3 * 5 + 1 + 3 * len(popup.buttons())
        panel = QImage(str(tmp_path / menu_plan.background))
        assert (panel.width(), panel.height()) == popup.size
        assert panel.pixelColor(4, 4).alpha() == 0
        for button in menu_plan.buttons:
            place = button.rect
            middle = place.y + place.height // 2
            assert panel.pixelColor(place.x, middle).alpha() == 0
            assert panel.pixelColor(place.x - 1, middle).alpha() == self.BAR  # beside it, the bar
            image = QImage(str(tmp_path / button.images.selected))
            assert (image.width(), image.height()) == (place.width, place.height)
            assert image.pixelColor(place.width // 2, 6).alpha() == 255

    def test_a_preview_has_the_place_of_the_movie_behind_it(self, popup: Menu) -> None:
        image = render_menu_preview(popup, popup=True)
        assert (image.width(), image.height()) == popup.size and not image.hasAlphaChannel()
        place = QColor(painting._MOVIE_PLACE)
        assert rgb(image, 4, 4) == (place.red(), place.green(), place.blue())
        assert rgb(render_menu_preview(popup), 4, 4) == (255, 0, 0)  # as a menu of the disc
        first, last = popup.buttons()[0], popup.buttons()[-1]
        assert popup.default_button() is first
        fills = [rgb(image, each.rect.x + 8, each.rect.y + 30) for each in (first, last)]
        accent = QColor(first.style.selected.fill[:7])
        assert fills[0] == (accent.red(), accent.green(), accent.blue()) != fills[1]
        reduced = render_menu_preview(popup, 480, popup=True)
        assert (reduced.width(), reduced.height()) == (480, 270)

    def test_its_preview_draws_no_picture_of_a_video(self, popup: Menu) -> None:
        """The disc has none: a pop-up menu has no background to hold it."""
        button = popup.buttons()[0]
        button.thumbnail_title_id = "film"
        layout = layout_of(button)
        assert layout is not None and layout.size is not None
        width, height = layout.size
        frames = {button.id: Frame(width, height, bytes((0, 255, 0, 255)) * (width * height))}
        sign = render_menu_preview(popup, popup=True)
        assert render_menu_preview(popup, popup=True, frames=frames) == sign
        # a menu of the disc would show it
        assert render_menu_preview(popup, frames=frames) != render_menu_preview(popup)


class TestMenuAssets:
    def test_every_file_named_by_the_plan_is_written_with_the_right_size(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path
    ) -> None:
        plan = compile_project(sample_project)
        written = render_menu_assets(sample_project, plan, tmp_path / "assets")
        expected = {tmp_path / "assets" / menu.background for menu in plan.menus} | {
            tmp_path / "assets" / button.images.for_state(state)
            for menu in plan.menus
            for button in menu.buttons
            for state in ButtonState
        }
        assert set(written) == expected and len(written) == 2 + 3 * 5
        for menu in plan.menus:
            background = QImage(str(tmp_path / "assets" / menu.background))
            assert (background.width(), background.height()) == (menu.width, menu.height)
            for button in menu.buttons:
                image = QImage(str(tmp_path / "assets" / button.images.selected))
                assert (image.width(), image.height()) == (button.rect.width, button.rect.height)

    def test_a_button_with_a_picture_is_written_in_its_three_states_at_its_size(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path
    ) -> None:
        picture = tmp_path / "picture.png"
        art = QImage(40, 20, QImage.Format.Format_ARGB32)
        art.fill(QColor("red"))
        assert art.save(str(picture))
        button = sample_project.menus[0].get_button("btn-play")
        assert button is not None
        before = compile_project(sample_project)
        button.style.image_path = picture
        plan = compile_project(sample_project)
        assert plan_to_json(plan) == plan_to_json(before)  # the plan does not know of pictures
        written = render_menu_assets(sample_project, plan, tmp_path / "assets")
        assert len(written) == 2 + 3 * 5
        (button_plan,) = (b for b in plan.menus[0].buttons if b.id == "btn-play")
        for state in ButtonState:
            image = QImage(str(tmp_path / "assets" / button_plan.images.for_state(state)))
            assert (image.width(), image.height()) == (button.rect.width, button.rect.height)
            assert image.pixelColor(image.width() // 2, 5).name() == "#ff0000"

    def test_the_buttons_of_a_menu_share_one_palette_their_flat_areas_exact(
        self, qapp: QApplication, tmp_path: Path
    ) -> None:
        project = build_template("series")  # two button styles, seven buttons: many shades
        for number, title in enumerate(project.titles, 1):
            title.source_path = Path(f"episode{number}.mkv")
        plan = compile_project(project)
        render_menu_assets(project, plan, tmp_path)
        (menu_plan,) = plan.menus
        written, rendered, middles = [], [], []
        for button_plan in menu_plan.buttons:
            button = project.menus[0].get_button(button_plan.id)
            assert button is not None
            for state in ButtonState:
                image = QImage(str(tmp_path / button_plan.images.for_state(state)))
                original = render_button(button, state)
                written.append(rgba_bytes(image))
                rendered.append(rgba_bytes(original))
                point = (20, button.rect.height // 2)  # inside the fill, left of the text
                middles.append((image.pixelColor(*point), original.pixelColor(*point)))
        assert color_count(written) <= MAX_COLORS < color_count(rendered)
        assert all(shared == drawn for shared, drawn in middles)

    def test_the_menus_of_every_template_are_far_below_the_colors_that_are_gathered(
        self, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Their palette is chosen among all their colors (500 to 1,500 measured), as it always
        was: only the colors of photographs are gathered into buckets (``COARSE_ABOVE``)."""
        counted: list[int] = []
        share = menu_raster.share_palette

        def counting(pictures: list[bytes]) -> list[bytes]:
            counted.append(color_count(pictures))
            return share(pictures)

        monkeypatch.setattr(menu_raster, "share_palette", counting)
        for template in templates():
            project = get_template(template.key).build()
            if not project.titles:
                continue  # the empty project: nothing to burn
            for number, title in enumerate(project.titles, 1):
                title.source_path = Path(f"video{number}.mkv")
                title.chapters = [Chapter(time_ms=60_000 * n) for n in range(12)]
            render_menu_assets(project, compile_project(project), tmp_path)
        assert len(counted) >= 8 and max(counted) > MAX_COLORS  # many menus, some really chosen
        assert max(counted) < COARSE_ABOVE // 4

    def test_hidden_buttons_get_no_image(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path
    ) -> None:
        scenes = sample_project.menus[0].get_button("btn-scenes")
        assert scenes is not None
        scenes.visible = False
        plan = compile_project(sample_project)
        written = render_menu_assets(sample_project, plan, tmp_path)
        assert len(written) == 2 + 3 * 4  # one button fewer

    def test_a_menu_changed_after_compilation_is_refused(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path
    ) -> None:
        plan = compile_project(sample_project)
        sample_project.remove_menu(sample_project.menus[1].id)
        with pytest.raises(RasterError, match="a changé depuis la compilation"):
            render_menu_assets(sample_project, plan, tmp_path)

    def test_a_button_moved_or_resized_after_compilation_is_refused(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path
    ) -> None:
        plan = compile_project(sample_project)
        button = sample_project.menus[0].get_button("btn-play")
        assert button is not None
        button.rect = Rect(0, 0, 100, 100)
        with pytest.raises(RasterError, match="recompilez"):
            render_menu_assets(sample_project, plan, tmp_path)

    def test_an_unwritable_target_is_reported(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path
    ) -> None:
        plan = compile_project(sample_project)
        blocker = tmp_path / "assets"
        blocker.write_text("un fichier là où il faudrait un dossier")
        with pytest.raises(OSError):
            render_menu_assets(sample_project, plan, blocker)
