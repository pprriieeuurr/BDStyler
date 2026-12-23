"""The picture of a video in a button, as Qt draws it (experimental, since 2.1.0).

In the background of the menu on the disc, with a transparent hole in the three pictures of the
button; inside the button in the editor and the previews; and nothing of this for a button that
has no picture, which keeps its play sign. Every picture is held to what it must be, worked out
pixel by pixel in ``tests/raster/thumbnail_support.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.menu_palette import MAX_COLORS, color_count
from bdstyler.bdmv.plan import compile_project
from bdstyler.core.thumbnail_area import layout_of
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.gui import painting
from bdstyler.gui.menu_raster import (
    RasterError,
    render_background,
    render_button,
    render_menu_assets,
    render_menu_preview,
)
from bdstyler.gui.qt_utils import RASTER_FORMAT
from bdstyler.models import Button, ButtonState, Menu, Rect, ShapeElement

from ..raster.thumbnail_support import (
    BOX_AT,
    GREEN,
    MENU_RGB,
    PLACE,
    box_of,
    check_the_cut,
    erased,
    faint,
    frame_for,
    gradient,
    laid,
    made_by,
    menu_project,
    photograph,
    pixel_of,
    places,
    region,
    rgb_pixel,
    scene,
    solid,
    thick,
    twin_menu,
    video_button,
    visible_colors,
    without_alpha,
    without_video,
)

NOT_THE_SIZE = [(603, 63), (605, 63), (604, 62), (604, 64), (63, 604)]


def premultiplied(image: QImage) -> bytes:
    """The pixels of a picture, 4 bytes each, the colours multiplied by the opacity (the alpha is
    the fourth byte)."""
    converted = image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    return bytes(converted.constBits())[: 4 * converted.width() * converted.height()]


def straight(image: QImage) -> bytes:
    converted = image.convertToFormat(QImage.Format.Format_RGBA8888)
    return bytes(converted.constBits())[: 4 * converted.width() * converted.height()]


def rgb_of(image: QImage) -> bytes:
    return without_alpha(straight(image))


def frame_in_button(frame: Frame) -> bytes:
    """What a frame is, as the premultiplied pixels of a picture (it has no opacity of its own)."""
    image = QImage(
        frame.rgba, frame.width, frame.height, 4 * frame.width, QImage.Format.Format_RGBX8888
    )
    return premultiplied(image)


@pytest.fixture(autouse=True)
def application(qapp: QApplication) -> QApplication:
    return qapp


class TestTheFrameInTheBackground:
    def test_it_is_laid_pixel_for_pixel_in_its_box_and_nothing_else_is_touched(self) -> None:
        menu = menu_project(video_button(PLACE)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button)
        picture = render_background(menu, frames={button.id: frame})
        assert rgb_of(picture) == laid(menu.size, frame, *BOX_AT)

    def test_a_frame_has_no_opacity_to_give(self) -> None:
        menu = menu_project(video_button(PLACE)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button)
        assert rgb_of(render_background(menu, frames={button.id: faint(frame)})) == laid(
            menu.size, frame, *BOX_AT
        )

    @pytest.mark.parametrize("given", [None, {}, {"another": gradient(604, 63)}])
    def test_no_frame_for_the_button_leaves_the_menu_as_it_was(
        self, given: dict[str, Frame] | None
    ) -> None:
        menu = menu_project(video_button(PLACE)).menus[0]
        assert rgb_of(render_background(menu, frames=given)) == MENU_RGB * (1920 * 1080)
        assert render_background(menu) == render_background(menu, frames=given)

    @pytest.mark.parametrize(("width", "height"), NOT_THE_SIZE)
    def test_a_frame_that_is_not_the_size_of_the_box_is_not_laid(
        self, width: int, height: int
    ) -> None:
        menu = menu_project(video_button(PLACE)).menus[0]
        button = menu.buttons()[0]
        picture = render_background(menu, frames={button.id: gradient(width, height)})
        assert rgb_of(picture) == MENU_RGB * (1920 * 1080)

    def test_a_button_that_shows_no_video_or_has_no_box_takes_no_frame(self) -> None:
        plain = without_video(video_button(PLACE))
        small = video_button(Rect(300, 300, 14, 14))
        menu = menu_project(plain, small).menus[0]
        frames = {plain.id: gradient(604, 63), small.id: gradient(2, 1)}
        assert rgb_of(render_background(menu, frames=frames)) == MENU_RGB * (1920 * 1080)

    def test_the_smallest_box_that_there_is(self) -> None:
        tiny = video_button(Rect(300, 300, 18, 9))
        menu = menu_project(tiny).menus[0]
        frame = Frame(2, 1, bytes((9, 8, 7, 255, 6, 5, 4, 255)))
        assert rgb_of(render_background(menu, frames={tiny.id: frame})) == laid(
            menu.size, frame, 308, 304
        )

    def test_a_button_beyond_an_edge_of_the_menu_is_cut_there(self) -> None:
        edge = video_button(Rect(-100, -20, 620, 110))
        menu = menu_project(edge).menus[0]
        frame = frame_for(edge)
        picture = render_background(menu, frames={edge.id: frame})
        rgb = rgb_of(picture)
        assert (picture.width(), picture.height()) == menu.size
        assert rgb_pixel(rgb, 1920, 0, 0) == bytes(pixel_of(frame, 92, 16)[:3])
        assert rgb_pixel(rgb, 1920, 511, 46) == bytes(pixel_of(frame, 603, 62)[:3])
        assert rgb_pixel(rgb, 1920, 512, 46) == MENU_RGB

    @pytest.mark.parametrize("radius", [0, 12, 36])
    def test_a_corner_of_the_box_that_the_button_leaves_out_is_not_laid(self, radius: int) -> None:
        menu = menu_project(video_button(PLACE, radius=radius)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button)
        rgb = rgb_of(render_background(menu, frames={button.id: frame}))
        corner = rgb_pixel(rgb, 1920, *BOX_AT)
        assert corner == (MENU_RGB if radius == 36 else bytes(pixel_of(frame, 0, 0)[:3]))
        middle = rgb_pixel(rgb, 1920, BOX_AT[0] + 300, BOX_AT[1] + 30)
        assert middle == bytes(pixel_of(frame, 300, 30)[:3])

    def test_what_is_over_the_button_stays_over_its_picture(self) -> None:
        button = video_button(PLACE)
        under = ShapeElement(rect=Rect(80, 70, 400, 200), fill="#FF0000")
        over = ShapeElement(rect=Rect(300, 100, 100, 100), fill="#00FF00")
        menu = menu_project(under, button, over).menus[0]
        frame = frame_for(button)
        rgb = rgb_of(render_background(menu, frames={button.id: frame}))
        assert rgb_pixel(rgb, 1920, 150, 90) == bytes(pixel_of(frame, 150 - 108, 90 - 84)[:3])
        assert rgb_pixel(rgb, 1920, 85, 75) == bytes((255, 0, 0))
        # inside the box of the frame (y 84 to 146) and under the green shape (y 100 to 199)
        assert rgb_pixel(rgb, 1920, 350, 120) == bytes((0, 255, 0))
        # and it is the frame that shows there once the shape is gone
        alone = menu_project(under, button).menus[0]
        bare = rgb_of(render_background(alone, frames={button.id: frame}))
        assert rgb_pixel(bare, 1920, 350, 120) == bytes(pixel_of(frame, 350 - 108, 120 - 84)[:3])

    def test_a_hidden_button_is_not_laid(self) -> None:
        hidden = video_button(PLACE, visible=False)
        menu = menu_project(hidden).menus[0]
        picture = render_background(menu, frames={hidden.id: frame_for(hidden)})
        assert rgb_of(picture) == MENU_RGB * (1920 * 1080)

    def test_the_picture_stays_opaque_and_without_alpha(self) -> None:
        menu = menu_project(video_button(PLACE)).menus[0]
        button = menu.buttons()[0]
        picture = render_background(menu, frames={button.id: frame_for(button)})
        assert not picture.hasAlphaChannel()


class TestTheHoleInTheButton:
    @pytest.mark.parametrize("state", list(ButtonState))
    @pytest.mark.parametrize("radius", [0, 12])
    def test_the_box_is_exactly_nothing_in_every_state_and_only_the_box(
        self, state: ButtonState, radius: int
    ) -> None:
        button = video_button(style=thick(2), radius=radius)
        picture = render_button(button, state, hole=True)
        plain = render_button(without_video(button), state)
        assert region(premultiplied(picture), 620, box_of(button)) == bytes(4 * 604 * 63)
        assert made_by(premultiplied(picture), premultiplied(plain), picture.width()) == places(
            box_of(button)
        )

    @pytest.mark.parametrize("state", list(ButtonState))
    @pytest.mark.parametrize(("radius", "border"), [(0, 0), (12, 2), (36, 4), (1000, 3)])
    def test_the_rest_is_that_of_a_button_that_shows_no_video_and_the_border_is_over_it(
        self, state: ButtonState, radius: int, border: int
    ) -> None:
        video = video_button(style=thick(border), radius=radius)
        holed = premultiplied(render_button(video, state, hole=True))
        drawn = premultiplied(render_button(without_video(video), state))
        ring = premultiplied(
            render_button(
                without_video(video_button(style=thick(border, fill="#00000000"), radius=radius)),
                state,
            )
        )
        box = box_of(video)
        expected = bytearray(drawn)
        for row in range(box[1], box[3]):
            start = 4 * (row * 620 + box[0])
            expected[start : start + 4 * (box[2] - box[0])] = region(
                ring, 620, (box[0], row, box[2], row + 1)
            )
        assert holed == bytes(expected)

    def test_a_border_that_reaches_into_the_box_is_not_erased(self) -> None:
        pill = video_button(style=thick(4), radius=55)
        inside = region(
            premultiplied(render_button(pill, ButtonState.NORMAL, hole=True)), 620, box_of(pill)
        )
        assert inside != bytes(len(inside))

    def test_the_box_is_the_same_in_the_three_states_of_a_new_button(self) -> None:
        button = video_button(style=thick(2, 4, 4), radius=0)
        for state in ButtonState:
            picture = render_button(button, state, hole=True)
            plain = render_button(without_video(button), state)
            assert made_by(premultiplied(picture), premultiplied(plain), picture.width()) == places(
                (8, 4, 612, 67)
            ), state

    def test_without_a_hole_the_box_has_its_fill_and_the_play_sign(self) -> None:
        button = video_button(style=thick(2))
        box = box_of(button)
        picture = render_button(button, ButtonState.NORMAL)
        flat = render_button(without_video(button), ButtonState.NORMAL)
        assert made_by(premultiplied(picture), premultiplied(flat), picture.width()) == set()
        assert region(premultiplied(picture), 620, box) != region(premultiplied(flat), 620, box)
        assert render_button(button, ButtonState.NORMAL, frame=None, hole=False) == picture

    @pytest.mark.parametrize("state", list(ButtonState))
    def test_the_sign_is_over_the_border_as_it_always_was(self, state: ButtonState) -> None:
        # the button without a video, then the sign drawn over all of it: a border of 4 pixels
        # with round corners reaches into the corner of the area of the sign
        button = video_button()
        layout = layout_of(button)
        assert layout is not None
        image = QImage(620, 110, RASTER_FORMAT)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painting.paint_button(painter, without_video(button), state)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        sign = layout.sign
        painting._paint_thumbnail_placeholder(
            painter, QRectF(sign.left, sign.top, sign.width, sign.height)
        )
        painter.end()
        expected = image.convertToFormat(QImage.Format.Format_ARGB32)
        assert render_button(button, state) == expected

    def test_a_button_without_a_box_or_without_a_video_has_no_hole_even_if_asked(self) -> None:
        for button in (
            without_video(video_button(style=thick(2))),
            video_button(Rect(0, 0, 14, 14), style=thick(2)),
        ):
            asked = render_button(button, ButtonState.NORMAL, hole=True)
            assert asked == render_button(button, ButtonState.NORMAL)

    def test_the_smallest_box_that_there_is(self) -> None:
        tiny = video_button(Rect(0, 0, 18, 9), style=thick(2))
        picture = render_button(tiny, ButtonState.NORMAL, hole=True)
        plain = render_button(without_video(tiny), ButtonState.NORMAL)
        assert made_by(premultiplied(picture), premultiplied(plain), picture.width()) == {
            (8, 4),
            (9, 4),
        }

    def test_what_is_drawn_after_the_hole_is_drawn_as_usual(self) -> None:
        button = video_button(style=thick(2))
        image = QImage(620, 110, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painting.paint_button(painter, button, ButtonState.NORMAL, hole=True)
        assert painter.compositionMode() == QPainter.CompositionMode.CompositionMode_SourceOver
        painter.fillRect(QRect(100, 20, 10, 10), QColor(10, 20, 30))
        painter.end()
        assert image.pixelColor(105, 25) == QColor(10, 20, 30)


class TestTheFrameInTheButton:
    @pytest.mark.parametrize("state", list(ButtonState))
    def test_it_is_laid_in_the_box_instead_of_the_sign(self, state: ButtonState) -> None:
        button = video_button(style=thick(2))
        frame = frame_for(button)
        picture = render_button(button, state, frame=frame)
        assert region(premultiplied(picture), 620, box_of(button)) == frame_in_button(frame)

    def test_the_rest_is_that_of_a_button_that_shows_no_video(self) -> None:
        button = video_button(style=thick(2, 4, 4))
        box = box_of(button)
        for state in ButtonState:
            framed = premultiplied(render_button(button, state, frame=frame_for(button)))
            drawn = premultiplied(render_button(without_video(button), state))
            assert erased(framed, 620, box) == erased(drawn, 620, box)

    def test_a_frame_has_no_opacity_to_give(self) -> None:
        button = video_button(style=thick(2))
        frame = frame_for(button)
        picture = render_button(button, ButtonState.NORMAL, frame=faint(frame))
        assert region(premultiplied(picture), 620, box_of(button)) == frame_in_button(frame)

    def test_it_is_cut_to_the_outline_of_the_button(self) -> None:
        pill = video_button(style=thick(2), radius=55)
        frame = frame_for(pill)
        pixels = premultiplied(render_button(pill, ButtonState.NORMAL, frame=frame))
        left, top, _, _ = box_of(pill)

        def at(x: int, y: int) -> bytes:
            return pixels[4 * ((top + y) * 620 + left + x) :][:4]

        assert at(0, 0) != frame_in_button(frame)[:4]  # outside the half circle
        assert at(0, 31) == frame_in_button(frame)[4 * (31 * 604) :][:4]
        assert at(300, 30) == frame_in_button(frame)[4 * (30 * 604 + 300) :][:4]

    @pytest.mark.parametrize(("width", "height"), NOT_THE_SIZE[:4])
    def test_a_frame_that_is_not_the_size_of_the_box_leaves_the_play_sign(
        self, width: int, height: int
    ) -> None:
        button = video_button(style=thick(2))
        shown = render_button(button, ButtonState.NORMAL, frame=gradient(width, height))
        assert shown == render_button(button, ButtonState.NORMAL)

    def test_a_button_that_shows_no_video_takes_no_frame(self) -> None:
        plain = without_video(video_button(style=thick(2)))
        shown = render_button(plain, ButtonState.NORMAL, frame=gradient(604, 63))
        assert shown == render_button(plain, ButtonState.NORMAL)

    def test_a_picture_and_a_hole_are_not_asked_for_together(self) -> None:
        button = video_button()
        with pytest.raises(ValueError, match="not both"):
            render_button(button, ButtonState.NORMAL, frame=frame_for(button), hole=True)

    def test_it_stays_inside_the_clip_that_the_painter_already_has(self) -> None:
        # the editor and the sidebar draw a button within a clip of their own
        button = video_button(style=thick(2), radius=0)
        image = QImage(620, 110, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setClipRect(QRect(0, 0, 100, 110))
        painting.paint_button(painter, button, ButtonState.NORMAL, frame=frame_for(button))
        painter.end()
        pixels = premultiplied(image)
        assert region(pixels, 620, (100, 4, 612, 67)) == bytes(4 * 512 * 63)
        assert region(pixels, 620, (8, 4, 100, 67)) != bytes(4 * 92 * 63)


class TestThePreview:
    def test_a_button_with_a_frame_shows_it_in_its_box(self) -> None:
        menu = menu_project(video_button(PLACE, style=thick(2))).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button)
        picture = render_menu_preview(menu, frames={button.id: frame})
        box = (BOX_AT[0], BOX_AT[1], BOX_AT[0] + 604, BOX_AT[1] + 63)
        assert region(premultiplied(picture), 1920, box) == frame_in_button(frame)

    def test_the_rest_is_the_preview_of_a_button_that_shows_no_video(self) -> None:
        video = video_button(PLACE, style=thick(2))
        menu = menu_project(video).menus[0]
        plain = menu_project(without_video(video)).menus[0]
        framed = premultiplied(render_menu_preview(menu, frames={video.id: frame_for(video)}))
        box = (BOX_AT[0], BOX_AT[1], BOX_AT[0] + 604, BOX_AT[1] + 63)
        assert erased(framed, 1920, box) == erased(
            premultiplied(render_menu_preview(plain)), 1920, box
        )

    @pytest.mark.parametrize("given", [None, {}, {"another": gradient(604, 63)}])
    def test_without_a_frame_for_a_button_the_preview_is_what_it_was(
        self, given: dict[str, Frame] | None
    ) -> None:
        menu = menu_project(video_button(PLACE, style=thick(2))).menus[0]
        assert render_menu_preview(menu, frames=given) == render_menu_preview(menu)

    def test_a_preview_scaled_down_still_takes_the_frames(self) -> None:
        menu = menu_project(video_button(PLACE, style=thick(2))).menus[0]
        button = menu.buttons()[0]
        small = render_menu_preview(menu, 480, frames={button.id: frame_for(button, photograph)})
        assert small.width() == 480
        assert small != render_menu_preview(menu, 480)


class TestTheFiles:
    """What ``render_menu_assets`` writes."""

    @staticmethod
    def load(path: Path) -> QImage:
        return QImage(str(path))

    def test_the_picture_is_in_the_background_and_a_hole_in_each_picture(
        self, tmp_path: Path
    ) -> None:
        shown = scene()
        frames = shown.frames(shown.framed, shown.hidden)
        written = render_menu_assets(
            shown.project, compile_project(shown.project), tmp_path, frames=frames
        )
        assert len(written) == 1 + 3 * 2
        frame = frames[(shown.menu.id, shown.framed.id)]
        assert rgb_of(self.load(written[0])) == laid(shown.menu.size, frame, 58, 54)
        for path in written[1:4]:
            assert region(straight(self.load(path)), 620, box_of(shown.framed))[3::4] == bytes(
                604 * 63
            )
        for path in written[4:7]:
            assert min(region(straight(self.load(path)), 620, box_of(shown.unframed))[3::4]) > 0

    def test_the_hole_is_where_the_frame_is_and_nowhere_else(self, tmp_path: Path) -> None:
        shown = scene()
        plan = compile_project(shown.project)
        bare = render_menu_assets(shown.project, plan, tmp_path / "bare")
        framed = render_menu_assets(
            shown.project, plan, tmp_path / "framed", frames=shown.frames(shown.framed)
        )
        for before, after in zip(bare[1:4], framed[1:4], strict=True):
            now, was = self.load(after), self.load(before)
            assert made_by(premultiplied(now), premultiplied(was), now.width()) == places(
                box_of(shown.framed)
            )
        for before, after in zip(bare[4:], framed[4:], strict=True):
            assert before.read_bytes() == after.read_bytes()

    def test_without_frames_every_file_is_what_it_always_was(self, tmp_path: Path) -> None:
        shown = scene()
        plan = compile_project(shown.project)
        before = render_menu_assets(shown.project, plan, tmp_path / "a")
        for name, frames in (("none", None), ("empty", {})):
            after = render_menu_assets(shown.project, plan, tmp_path / name, frames=frames)
            assert [p.read_bytes() for p in after] == [p.read_bytes() for p in before]

    def test_a_frame_that_is_not_the_size_of_the_box_changes_no_file(self, tmp_path: Path) -> None:
        shown = scene()
        plan = compile_project(shown.project)
        wrong = {(shown.menu.id, shown.framed.id): gradient(603, 63)}
        a = render_menu_assets(shown.project, plan, tmp_path / "wrong", frames=wrong)
        b = render_menu_assets(shown.project, plan, tmp_path / "none")
        assert [p.read_bytes() for p in a] == [p.read_bytes() for p in b]

    def test_two_menus_may_have_a_button_of_the_same_id(self, tmp_path: Path) -> None:
        button = video_button(Rect(50, 50, 620, 110), style=thick(2))
        project = menu_project(button)
        second: Menu = twin_menu(project)
        frame = frame_for(button)
        written = render_menu_assets(
            project, compile_project(project), tmp_path, frames={(second.id, button.id): frame}
        )
        assert len(written) == 2 * (1 + 3)
        assert rgb_of(self.load(written[0])) == MENU_RGB * (1920 * 1080)
        assert rgb_of(self.load(written[4])) == laid(second.size, frame, 58, 54)
        for path in written[1:4]:
            assert min(region(straight(self.load(path)), 620, box_of(button))[3::4]) > 0
        for path in written[5:8]:
            assert region(straight(self.load(path)), 620, box_of(button))[3::4] == bytes(604 * 63)

    def test_a_menu_that_changed_still_asks_to_recompile(self, tmp_path: Path) -> None:
        shown = scene()
        plan = compile_project(shown.project)
        shown.framed.rect = Rect(60, 50, 620, 110)
        with pytest.raises(RasterError):
            render_menu_assets(shown.project, plan, tmp_path, frames=shown.frames(shown.framed))

    def test_photographs_take_nothing_of_the_palette_of_the_buttons(self, tmp_path: Path) -> None:
        buttons = [
            video_button(Rect(40 + 450 * k, 60, 420, 90), style=thick(2), radius=20 + k)
            for k in range(4)
        ]
        project = menu_project(*buttons)
        menu = project.menus[0]
        frames = {(menu.id, b.id): frame_for(b, photograph) for b in buttons}
        plan = compile_project(project)
        framed = render_menu_assets(project, plan, tmp_path / "f", frames=frames)
        pictures = [straight(self.load(path)) for path in framed]
        assert color_count(pictures[:1]) > 5 * MAX_COLORS
        assert color_count(pictures[1:]) <= MAX_COLORS
        seen = {
            frame.rgba[i : i + 4] for frame in frames.values() for i in range(0, len(frame.rgba), 4)
        }
        assert not visible_colors(pictures[1:]) & seen


#: A radius, the borders of the three states, and whether the outline then cuts a corner of the box.
OUTLINES = [
    (60, (12,), True),
    (60, (2, 4, 12), True),
    (40, (10, 2, 4), True),
    (90, (8,), True),
    (30, (6,), True),
    (100, (4,), True),
    (12, (4,), False),
    (0, (9,), False),
]


def round_video_button(radius: int, borders: tuple[int, ...]) -> Button:
    """A button of 500 x 230 with big corners and thick borders, which shows a video."""
    return video_button(Rect(100, 80, 500, 230), style=thick(*borders), radius=radius)


class TestTheFrameIsCutToTheOutline:
    """The outline is that of the fill with the widest border of the three states, in every state,
    so that the picture of the background, which they share, never shows a corner beyond the
    border of any of them, however round the corners and however thick the borders.
    """

    @pytest.mark.parametrize(("radius", "borders", "cut"), OUTLINES)
    def test_the_background_has_the_frame_inside_the_outline_and_nothing_outside_it(
        self, radius: int, borders: tuple[int, ...], cut: bool
    ) -> None:
        menu = menu_project(round_video_button(radius, borders)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button, solid(*GREEN))
        rgb = rgb_of(render_background(menu, frames={button.id: frame}))
        assert (check_the_cut(rgb, 1920, button, GREEN) > 0) is cut

    @pytest.mark.parametrize(("radius", "borders", "cut"), OUTLINES)
    def test_no_pixel_of_it_shows_beyond_the_button_in_any_state(
        self, radius: int, borders: tuple[int, ...], cut: bool
    ) -> None:
        menu = menu_project(round_video_button(radius, borders)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button, solid(*GREEN))
        rgb = rgb_of(render_background(menu, frames={button.id: frame}))
        left, top, right, bottom = box_of(button)
        width = button.rect.width
        for state in ButtonState:
            # where the button, drawn with no video, has no opacity at all, it is not there
            plain = straight(render_button(without_video(button), state))
            for y in range(top, bottom):
                for x in range(left, right):
                    if plain[4 * (y * width + x) + 3] == 0:
                        place = (button.rect.x + x, button.rect.y + y)
                        assert rgb_pixel(rgb, 1920, *place) == MENU_RGB, (state, x, y)

    @pytest.mark.parametrize(("radius", "borders", "cut"), OUTLINES)
    def test_drawn_in_the_button_it_does_not_show_beyond_it_either(
        self, radius: int, borders: tuple[int, ...], cut: bool
    ) -> None:
        button = round_video_button(radius, borders)
        frame = frame_for(button, solid(*GREEN))
        left, top, right, bottom = box_of(button)
        width = button.rect.width
        for state in ButtonState:
            plain = straight(render_button(without_video(button), state))
            shown = straight(render_button(button, state, frame=frame))
            for y in range(top, bottom):
                for x in range(left, right):
                    if plain[4 * (y * width + x) + 3] == 0:
                        assert shown[4 * (y * width + x) + 3] == 0, (state, x, y)

    def test_the_outline_is_the_same_whichever_state_has_the_widest_border(self) -> None:
        pictures = []
        for borders in [(12, 2, 4), (2, 12, 4), (4, 2, 12)]:
            menu = menu_project(round_video_button(60, borders)).menus[0]
            button = menu.buttons()[0]
            frame = frame_for(button, solid(*GREEN))
            pictures.append(rgb_of(render_background(menu, frames={button.id: frame})))
        assert pictures[0] == pictures[1] == pictures[2]

    def test_a_thin_border_does_not_move_the_outline_of_a_picture_that_the_border_does_not_reach(
        self,
    ) -> None:
        # the corner of the box of this button is inside its outline: nothing is cut, the picture
        # is the whole box, as it was when the outline was that of the button without a border
        menu = menu_project(video_button(PLACE, style=thick(2), radius=12)).menus[0]
        button = menu.buttons()[0]
        frame = frame_for(button, solid(*GREEN))
        rgb = rgb_of(render_background(menu, frames={button.id: frame}))
        assert rgb == laid(menu.size, frame, *BOX_AT)
