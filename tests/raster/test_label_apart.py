"""A label apart from the video picture of its button, drawn by Qt and without it (issue #47):
the pictures of its three states are those of its footprint, transparent beside the picture and
the plate of the label, which holds the text; the video is in the box of the picture only.
"""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QFontMetricsF, QImage

from bdstyler.bdmv.plan import compile_project
from bdstyler.core import thumbnail_area
from bdstyler.core.thumbnail_area import label_plate, layout_of
from bdstyler.gui import menu_raster, painting
from bdstyler.models import (
    RGBA,
    Button,
    ButtonState,
    ButtonStyle,
    FontStyle,
    Project,
    Rect,
    StateStyle,
)
from bdstyler.raster import RasterError, menus

from .test_menus import difference, project_with
from .thumbnail_support import gradient

#: A video button of 320 × 180, in the middle of the menu.
PICTURE = Rect(800, 450, 320, 180)
#: Its label, from its corner, on each side of the picture, and one away from it at an angle.
SIDES = {
    "below": Rect(0, 188, 320, 60),
    "above": Rect(0, -68, 320, 60),
    "right": Rect(328, 0, 200, 180),
    "left": Rect(-208, 0, 200, 180),
    "corner": Rect(200, 190, 240, 70),
}
#: Each state its own fill, border and text color, opaque: what is where is told by the color.
STYLE = ButtonStyle(
    corner_radius=0,
    normal=StateStyle(
        fill="#102030FF", border_color="#405060FF", border_width=4, text_color="#F0F0F0FF"
    ),
    selected=StateStyle(
        fill="#203040FF", border_color="#FFCC00FF", border_width=4, text_color="#00FF00FF"
    ),
    activated=StateStyle(
        fill="#304050FF", border_color="#FF0000FF", border_width=4, text_color="#00FFFFFF"
    ),
)


def apart(side: str, label: str = "Le grand départ") -> Button:
    """A video button with its label at ``side``, in the letters that both renderers have."""
    font = FontStyle(family="Liberation Sans", size=36)
    button = Button(label=label, rect=PICTURE, style=STYLE, font=font, label_rect=SIDES[side])
    button.thumbnail_title_id = "film"
    return button


def project_of(button: Button) -> Project:
    project = project_with(button)
    button.thumbnail_title_id = project.titles[0].id
    return project


def qt_picture(button: Button, state: ButtonState, hole: bool = True) -> QImage:
    return menu_raster.render_button(button, state, hole=hole)


def our_picture(button: Button, state: ButtonState, fonts: Path, hole: bool = True) -> QImage:
    canvas = menus.draw_button(button, state, fonts, hole=hole)
    pixels = canvas.rgba()
    image = QImage(pixels, canvas.width, canvas.height, QImage.Format.Format_RGBA8888)
    return image.copy().convertToFormat(QImage.Format.Format_ARGB32)


def at(button: Button, image: QImage, x: int, y: int) -> tuple[int, int, int, int]:
    """The pixel of ``image``, a picture of ``button``, at (``x``, ``y``) on the menu."""
    whole = button.footprint()
    color = image.pixelColor(x - whole.x, y - whole.y)
    return (color.red(), color.green(), color.blue(), color.alpha())


def plate_on_menu(button: Button) -> Rect:
    plate = label_plate(button)
    assert plate is not None
    left, top, right, bottom = plate.box
    return Rect(button.rect.x + left, button.rect.y + top, right - left, bottom - top)


def outside(button: Button) -> list[tuple[int, int]]:
    """Points of the footprint that are neither in the picture box nor on the plate."""
    whole, plate = button.footprint(), plate_on_menu(button)
    corners = [
        (whole.x, whole.y),
        (whole.right - 1, whole.y),
        (whole.x, whole.bottom - 1),
        (whole.right - 1, whole.bottom - 1),
    ]
    return [
        (x, y)
        for x, y in corners
        if not any(r.x <= x < r.right and r.y <= y < r.bottom for r in (button.rect, plate))
    ]


@pytest.mark.parametrize("side", SIDES)
def test_each_picture_is_of_the_footprint(fonts: Path, side: str) -> None:
    button = apart(side)
    whole = button.footprint()
    for state in ButtonState:
        assert qt_picture(button, state).size().toTuple() == (whole.width, whole.height)
        canvas = menus.draw_button(button, state, fonts)
        assert (canvas.width, canvas.height) == (whole.width, whole.height)
        assert (canvas.left, canvas.top) == (whole.x - PICTURE.x, whole.y - PICTURE.y)


@pytest.mark.parametrize("side", SIDES)
def test_the_plate_and_the_picture_are_where_they_say(fonts: Path, side: str) -> None:
    button = apart(side)
    plate = plate_on_menu(button)
    label = button.active_label()
    assert plate == label  # inside the menu: the plate is the label
    for state in ButtonState:
        style = STYLE.for_state(state)
        for image in (qt_picture(button, state), our_picture(button, state, fonts)):
            fill, edge = RGBA.from_hex(style.fill), RGBA.from_hex(style.border_color)
            # inside the border of the plate, at its corners, then on its border
            assert at(button, image, plate.x + 6, plate.y + 6) == tuple(fill)
            assert at(button, image, plate.x + 1, plate.y + plate.height // 2) == tuple(edge)
            # the video is elsewhere: a hole in the picture box
            middle = (PICTURE.x + PICTURE.width // 2, PICTURE.y + PICTURE.height // 2)
            assert at(button, image, *middle)[3] == 0
            for x, y in outside(button):
                assert at(button, image, x, y)[3] == 0, (x, y)
            text = QColor(*RGBA.from_hex(style.text_color)).rgba()
            written = {
                image.pixel(x - button.footprint().x, y - button.footprint().y)
                for x in range(plate.x + 8, plate.right - 8)
                for y in range(plate.y + 8, plate.bottom - 8)
            }
            assert text in written


def test_outside_is_not_empty_for_a_label_at_an_angle() -> None:
    assert outside(apart("corner"))  # so that the test above tests what is between them


@pytest.mark.parametrize("side", SIDES)
def test_both_draw_the_same(fonts: Path, side: str) -> None:
    button = apart(side, "Un nom de chapitre assez long pour tenir sur deux lignes")
    for state in ButtonState:
        pair = (qt_picture(button, state), our_picture(button, state, fonts))
        assert difference(pair, 1) < 0.03, state
        assert difference(pair, 96) == 0, state


def test_a_font_with_taller_lines_than_counted_is_not_cut(
    qapp: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Segoe UI takes 1.33 times its size a line, more than the 1.2 that a plate is fitted by;
    # here the count is made smaller than the line of whatever font the machine has, instead
    font = FontStyle(family="Liberation Sans", size=36)
    line = QFontMetricsF(painting.make_font(font)).lineSpacing() / font.size
    counted = 0.75 * line
    for module in (thumbnail_area, painting):
        monkeypatch.setattr(module, "LINE_HEIGHT", counted)
    words = "HHHHHHH HHHHHHH HHHHHHH"  # a line each
    padding = 8  # of a border of 4 pixels
    just = Rect(0, 188, 240, math.ceil(3 * counted * font.size) + padding)
    button = apart("below", words)
    button.font = font
    ink = []
    for label_rect in (just, replace(just, height=4 * just.height)):
        button.label_rect = label_rect
        image = qt_picture(button, ButtonState.NORMAL)
        plate = plate_on_menu(button)
        ink.append(
            sum(
                at(button, image, x, y)[0] > 128  # white letters on a dark fill
                for x in range(plate.x, plate.right)
                for y in range(plate.y, plate.bottom)
            )
        )
    assert ink[1] > 0 and ink[0] >= 0.95 * ink[1]


def drawn_outside(image: QImage, reference: QImage) -> int:
    """How many pixels of ``image`` are drawn where ``reference``, of the same size, has none."""
    return sum(
        image.pixelColor(x, y).alpha() > 0 and reference.pixelColor(x, y).alpha() == 0
        for x in range(image.width())
        for y in range(image.height())
    )


def test_lines_past_a_plate_are_cut_when_a_font_is_taller_than_counted(
    qapp: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    font = FontStyle(family="Liberation Sans", size=36)
    counted = 0.75 * QFontMetricsF(painting.make_font(font)).lineSpacing() / font.size
    for module in (thumbnail_area, painting):
        monkeypatch.setattr(module, "LINE_HEIGHT", counted)
    monkeypatch.setattr(thumbnail_area, "_SMALLEST_PLATE_LETTERS", font.size)  # never smaller
    button = apart("right", ".")
    button.font = font
    # beside the picture and less high than it: there is room under the plate to be drawn on
    button.label_rect = Rect(328, 0, 240, math.ceil(3 * counted * font.size) + 8)
    reference = qt_picture(button, ButtonState.NORMAL)
    button.label = " ".join(["HHHHHHH"] * 8)  # a line each, the last ones below the plate
    assert drawn_outside(qt_picture(button, ButtonState.NORMAL), reference) == 0


@pytest.mark.parametrize("renderer", ["qt", "ours"])
def test_the_letters_of_a_round_plate_stay_inside_it(fonts: Path, renderer: str) -> None:
    def render(button: Button) -> QImage:
        if renderer == "qt":
            return qt_picture(button, ButtonState.NORMAL)
        return our_picture(button, ButtonState.NORMAL, fonts)

    button = apart("right", ".")
    button.style = replace(STYLE, corner_radius=90)  # rounder than the pill of any template
    reference = render(button)
    button.label = " ".join(["HH"] * 40)  # fills the plate, in smaller letters
    assert drawn_outside(render(button), reference) == 0


@pytest.mark.parametrize("side", ["below", "right"])
def test_the_assets_of_a_disc(tmp_path: Path, fonts: Path, side: str) -> None:
    button = apart(side)
    project = project_of(button)
    plan = compile_project(project)
    (planned,) = plan.menus[0].buttons
    whole = button.footprint()
    assert planned.rect == whole
    layout = layout_of(button)
    assert layout is not None and layout.box is not None
    left, top, right, bottom = layout.box
    frames = {(project.menus[0].id, button.id): gradient(right - left, bottom - top)}
    theirs = menu_raster.render_menu_assets(project, plan, tmp_path / "qt", frames=frames)
    ours = menus.render_menu_assets(project, plan, tmp_path / "ours", fonts, frames=frames)
    for written in (theirs, ours):
        background, *states = [QImage(str(path)) for path in written]
        assert all(state.size().toTuple() == (whole.width, whole.height) for state in states)
        # the video in the box of the picture, not under the plate
        corner = background.pixelColor(PICTURE.x + left, PICTURE.y + top)
        assert (corner.red(), corner.green()) == (0, 0)
        plate = plate_on_menu(button)
        beside = background.pixelColor(plate.x + plate.width // 2, plate.y + plate.height // 2)
        assert beside == QColor("#203040")


def test_a_label_moved_since_the_plan_is_refused(tmp_path: Path, fonts: Path) -> None:
    button = apart("below")
    project = project_of(button)
    plan = compile_project(project)
    button.label_rect = SIDES["right"]
    with pytest.raises(menu_raster.RasterError):
        menu_raster.render_menu_assets(project, plan, tmp_path / "qt")
    with pytest.raises(RasterError):
        menus.render_menu_assets(project, plan, tmp_path / "ours", fonts)


@pytest.mark.parametrize("side", SIDES)
def test_the_preview_draws_it_where_it_is(qapp: object, side: str) -> None:
    button = apart(side)
    project = project_of(button)
    image = menu_raster.render_menu_preview(project.menus[0])
    plate = plate_on_menu(button)
    fill = RGBA.from_hex(STYLE.selected.fill)  # the only button, the default one
    pixel = image.pixelColor(plate.x + 6, plate.y + 6)
    assert (pixel.red(), pixel.green(), pixel.blue()) == tuple(fill)[:3]
