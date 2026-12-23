"""Rasterization of the menus: background, three button states, files named by the plan."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.menu_palette import MAX_COLORS, color_count
from bdstyler.bdmv.plan import compile_project
from bdstyler.core.templates import build_template
from bdstyler.gui.menu_raster import (
    RasterError,
    render_background,
    render_button,
    render_menu_assets,
)
from bdstyler.models import (
    Background,
    BackgroundKind,
    ButtonState,
    ImageElement,
    Project,
    Rect,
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

    def test_a_picture_name_that_cannot_be_one_does_not_stop_the_drawing(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        """A project file edited by hand can hold a null character in a path: it names no file."""
        menu = sample_project.menus[0]
        bad = Path("ab\0sente.png")
        menu.background = Background(kind=BackgroundKind.IMAGE, image_path=bad)
        menu.elements.append(ImageElement(rect=Rect(900, 800, 200, 200), path=bad))
        image = render_background(menu)
        assert rgb(image, 100, 700) == MENU_BACKGROUND  # the background stays of its color
        marker = {rgb(image, x, 900) for x in range(900, 1100)}  # across the missing picture
        assert marker != {MENU_BACKGROUND}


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
