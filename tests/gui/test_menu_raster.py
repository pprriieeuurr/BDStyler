"""Rasterisation des menus : fond, trois états de bouton, fichiers nommés par le plan."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.plan import compile_project
from bdstyler.gui.menu_raster import (
    RasterError,
    render_background,
    render_button,
    render_menu_assets,
)
from bdstyler.models import ButtonState, Project, Rect

# Couleur de fond par défaut d'un menu : #0B1220FF
MENU_BACKGROUND = (0x0B, 0x12, 0x20)


def rgb(image: QImage, x: int, y: int) -> tuple[int, int, int]:
    color = QColor(image.pixel(x, y))
    return color.red(), color.green(), color.blue()


class TestBackground:
    def test_size_and_opacity(self, qapp: QApplication, sample_project: Project) -> None:
        image = render_background(sample_project.menus[0])
        assert (image.width(), image.height()) == (1920, 1080)
        assert not image.hasAlphaChannel()

    def test_empty_area_has_the_background_color_and_the_banner_covers_the_top(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        image = render_background(sample_project.menus[0])
        assert rgb(image, 1000, 900) == MENU_BACKGROUND  # rien à cet endroit
        assert rgb(image, 10, 10) != MENU_BACKGROUND  # le « bandeau » de l'exemple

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
        # un bouton couvre (160, 400)-(640, 490) : son emplacement reste vide dans le fond
        assert rgb(render_background(sample_project.menus[0]), 400, 445) == MENU_BACKGROUND

    def test_translucent_background_color_is_composited_on_black(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        menu = sample_project.menus[1]
        menu.background.color = "#FFFFFF80"
        red, green, blue = rgb(render_background(menu), 1000, 900)
        assert red == green == blue and 120 <= red <= 136  # blanc à 50 % sur noir


class TestButtons:
    def test_size_format_and_transparent_corners(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        button = sample_project.menus[0].buttons()[0]
        image = render_button(button, ButtonState.NORMAL)
        assert (image.width(), image.height()) == (button.rect.width, button.rect.height)
        assert image.format() == QImage.Format.Format_ARGB32
        assert image.pixelColor(0, 0).alpha() == 0  # coin arrondi : transparent
        assert image.pixelColor(30, 20).alpha() > 0  # corps du bouton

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

    def test_hidden_buttons_get_no_image(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path
    ) -> None:
        scenes = sample_project.menus[0].get_button("btn-scenes")
        assert scenes is not None
        scenes.visible = False
        plan = compile_project(sample_project)
        written = render_menu_assets(sample_project, plan, tmp_path)
        assert len(written) == 2 + 3 * 4  # un bouton de moins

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
