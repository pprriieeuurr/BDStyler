"""The files of a menu whose buttons show a video (experimental, since 2.2.0): the picture is in
the background of the menu and the three pictures of its button are transparent where it is, the
same by both renderers; a button that has no picture keeps its sign and gets no hole.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtGui import QImage

from bdstyler.bdmv.menu_palette import MAX_COLORS, color_count
from bdstyler.bdmv.plan import compile_project
from bdstyler.gui.menu_raster import render_button
from bdstyler.models import ButtonState, Rect
from bdstyler.raster import RasterError, menus
from bdstyler.raster.canvas import Canvas

from .test_menus import Pair, difference, draw
from .thumbnail_support import (
    MENU_RGB,
    box_of,
    frame_for,
    gradient,
    holes,
    laid,
    made_by,
    menu_project,
    photograph,
    pixel_of,
    places,
    region,
    scene,
    thick,
    twin_menu,
    video_button,
    visible_colors,
    without_alpha,
)

PLACE = Rect(100, 80, 620, 110)


def pixels_of(path: Path) -> tuple[int, bytes]:
    """The width of a picture on the disc and its pixels as they are in the file (4 bytes each,
    the colours not multiplied by the opacity).
    """
    image = QImage(str(path)).convertToFormat(QImage.Format.Format_RGBA8888)
    return image.width(), bytes(image.constBits())[: 4 * image.width() * image.height()]


class TestTheFiles:
    """What ``menus.render_menu_assets`` writes."""

    def test_the_picture_is_in_the_background_and_a_hole_in_each_picture(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        shown = scene()
        plan = compile_project(shown.project)
        frames = shown.frames(shown.framed, shown.hidden)
        written = menus.render_menu_assets(
            shown.project, plan, tmp_path, bundled_fonts, frames=frames
        )
        # the background, then the three pictures of each button that is burned (not the hidden)
        assert len(written) == 1 + 3 * 2
        width, background = pixels_of(written[0])
        frame = frames[(shown.menu.id, shown.framed.id)]
        assert without_alpha(background) == laid(shown.menu.size, frame, 58, 54)
        for path in written[1:4]:
            _, pixels = pixels_of(path)
            assert region(pixels, 620, box_of(shown.framed))[3::4] == bytes(604 * 63)
        for path in written[4:7]:  # the button that has none keeps its sign and no hole
            _, pixels = pixels_of(path)
            assert min(region(pixels, 620, box_of(shown.unframed))[3::4]) > 0
        assert width == shown.menu.size[0]

    def test_the_hole_is_where_the_frame_is_and_nowhere_else(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        shown = scene()
        plan = compile_project(shown.project)
        bare = menus.render_menu_assets(shown.project, plan, tmp_path / "bare", bundled_fonts)
        framed = menus.render_menu_assets(
            shown.project,
            plan,
            tmp_path / "framed",
            bundled_fonts,
            frames=shown.frames(shown.framed),
        )
        for before, after in zip(bare[1:4], framed[1:4], strict=True):
            width, was = pixels_of(before)
            _, now = pixels_of(after)
            assert made_by(now, was, width) == places(box_of(shown.framed))
        for before, after in zip(bare[4:], framed[4:], strict=True):  # the other button
            assert before.read_bytes() == after.read_bytes()

    def test_without_frames_every_file_is_what_it_always_was(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        shown = scene()
        plan = compile_project(shown.project)
        before = menus.render_menu_assets(shown.project, plan, tmp_path / "a", bundled_fonts)
        for name, frames in (("none", None), ("empty", {})):
            after = menus.render_menu_assets(
                shown.project, plan, tmp_path / name, bundled_fonts, frames=frames
            )
            assert [p.name for p in after] == [p.name for p in before]
            assert [p.read_bytes() for p in after] == [p.read_bytes() for p in before]

    def test_a_frame_that_is_not_the_size_of_the_box_changes_no_file(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        # the button was resized since the picture was extracted: neither paste nor hole
        shown = scene()
        plan = compile_project(shown.project)
        wrong = {(shown.menu.id, shown.framed.id): gradient(603, 63)}
        a = menus.render_menu_assets(
            shown.project, plan, tmp_path / "wrong", bundled_fonts, frames=wrong
        )
        b = menus.render_menu_assets(shown.project, plan, tmp_path / "none", bundled_fonts)
        assert [p.read_bytes() for p in a] == [p.read_bytes() for p in b]

    def test_two_menus_may_have_a_button_of_the_same_id(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        button = video_button(Rect(50, 50, 620, 110), style=thick(2))
        project = menu_project(button)
        second = twin_menu(project)
        plan = compile_project(project)
        frame = frame_for(button)
        written = menus.render_menu_assets(
            project, plan, tmp_path, bundled_fonts, frames={(second.id, button.id): frame}
        )
        assert len(written) == 2 * (1 + 3)
        first_menu, second_menu = pixels_of(written[0])[1], pixels_of(written[4])[1]
        assert without_alpha(first_menu) == MENU_RGB * (1920 * 1080)  # nothing on the first
        assert without_alpha(second_menu) == laid(second.size, frame, 58, 54)
        for path in written[1:4]:
            assert min(region(pixels_of(path)[1], 620, box_of(button))[3::4]) > 0  # a sign
        for path in written[5:8]:
            assert region(pixels_of(path)[1], 620, box_of(button))[3::4] == bytes(604 * 63)

    def test_a_menu_that_changed_still_asks_to_recompile(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        shown = scene()
        plan = compile_project(shown.project)
        shown.framed.rect = Rect(60, 50, 620, 110)
        with pytest.raises(RasterError):
            menus.render_menu_assets(
                shown.project,
                plan,
                tmp_path,
                bundled_fonts,
                frames=shown.frames(shown.framed),
            )

    def test_photographs_take_nothing_of_the_palette_of_the_buttons(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        buttons = [
            video_button(Rect(40 + 450 * k, 60, 420, 90), style=thick(2), radius=20 + k)
            for k in range(4)
        ]
        project = menu_project(*buttons)
        menu = project.menus[0]
        frames = {(menu.id, b.id): frame_for(b, photograph) for b in buttons}
        plan = compile_project(project)
        framed = menus.render_menu_assets(
            project, plan, tmp_path / "f", bundled_fonts, frames=frames
        )
        pictures = [pixels_of(path)[1] for path in framed]
        # the colours of the photographs are in the background, which has a colour for each pixel
        # it wants; none of them is in the pictures of the buttons, which share the 254 entries of
        # the palette
        assert color_count(pictures[:1]) > 5 * MAX_COLORS
        assert color_count(pictures[1:]) <= MAX_COLORS
        seen = {
            frame.rgba[i : i + 4] for frame in frames.values() for i in range(0, len(frame.rgba), 4)
        }
        assert not visible_colors(pictures[1:]) & seen


def qt_pair(button_picture: Canvas, qt: QImage) -> Pair:
    """A picture of the drawing without Qt next to the one of Qt, to be compared."""
    rgba = button_picture.rgba()
    ours = QImage(
        rgba,
        button_picture.width,
        button_picture.height,
        4 * button_picture.width,
        QImage.Format.Format_RGBA8888,
    ).copy()
    return qt, ours


class TestBothRenderersAgree:
    @pytest.mark.parametrize("radius", [0, 12, 20, 45, 60])
    def test_the_menu_and_the_pictures_of_the_buttons(
        self, tmp_path: Path, fonts: Path, radius: int
    ) -> None:
        button = video_button(PLACE, radius=radius, style=thick(2))
        project = menu_project(button)
        frames = {(project.menus[0].id, button.id): frame_for(button, photograph)}
        background, *states = draw(project, tmp_path, fonts, frames=frames)
        assert len(states) == 3
        # the pictures of the video: the same but for the edge of a rounded corner
        assert difference(background, 1) < 0.0001
        for pair in states:
            assert difference(pair, 1) < 0.02
            for image in pair:
                rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
                pixels = bytes(rgba.constBits())[: 4 * rgba.width() * rgba.height()]
                # the hole, but for what a round corner leaves of the border in the box
                assert places((60, 4, 560, 67)) <= holes(pixels, rgba.width())

    def test_a_square_menu_is_laid_to_the_last_bit(self, tmp_path: Path, fonts: Path) -> None:
        button = video_button(PLACE, radius=0, style=thick(2))
        project = menu_project(button)
        frames = {(project.menus[0].id, button.id): frame_for(button, photograph)}
        background = draw(project, tmp_path, fonts, frames=frames)[0]
        assert difference(background, 0) == 0

    @pytest.mark.parametrize("radius", [0, 12, 45])
    def test_the_frame_in_the_button(self, fonts: Path, radius: int) -> None:
        button = video_button(radius=radius, style=thick(2))
        frame = frame_for(button, photograph)
        for state in ButtonState:
            ours = menus.draw_button(button, state, fonts, frame=frame)
            pair = qt_pair(ours, render_button(button, state, frame=frame))
            assert difference(pair, 1) < 0.02

    def test_the_corner_of_a_round_button_is_cut_alike(self, tmp_path: Path, fonts: Path) -> None:
        pill = video_button(PLACE, radius=55, style=thick(2))
        project = menu_project(pill)
        frame = frame_for(pill, photograph)
        background, *_ = draw(
            project, tmp_path, fonts, frames={(project.menus[0].id, pill.id): frame}
        )
        for image in background:
            corner, side = image.pixelColor(108, 84), image.pixelColor(108, 84 + 31)
            assert (corner.red(), corner.green(), corner.blue()) == tuple(MENU_RGB)
            assert (side.red(), side.green(), side.blue()) == pixel_of(frame, 0, 31)[:3]
