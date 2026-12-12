"""The effects of the menu elements on a 720 disc (EXPERIMENTAL format): a menu made at 1920 × 1080
and taken to 1280 × 720 keeps every effect in proportion, both renderers draw it alike, and the
disc is planned from it.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import pytest
from PySide6.QtCore import QSize

from bdstyler.bdmv.plan import compile_project
from bdstyler.core.menu_scaling import LENGTHS
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    ImageElement,
    MenuElement,
    Project,
    Rect,
    Severity,
    ShapeElement,
    ShapeKind,
    TextElement,
    VideoFormat,
    validate_project,
)

from .test_menu_effects import NOT_ON_MACOS, same_shapes, text
from .test_menus import box, draw, project_with

TWO_THIRDS = Fraction(2, 3)
#: The color of the shadow of the band, which nothing else of the menu has.
GREEN = "#00FF00"
#: What the effects are given to: the shapes, the text, the picture.
SHAPES, TEXTS, EFFECTS = ("band", "star"), ("title",), ("band", "star", "title", "logo")


def decorated(*kept: str) -> Project:
    """A menu of 1920 × 1080 with every effect, or with the elements ``kept`` alone: a band with a
    gradient over a sharp shadow, a star turned by an angle that is no quarter turn over a blurred
    shadow, an outlined text with a shadow up and to the left, a faded picture.
    """
    elements = [
        ShapeElement(
            id="band", rect=Rect(300, 300, 600, 300), fill="#FF8800", gradient=True,
            gradient_color="#0044FF", gradient_angle=30, shadow=True, shadow_color=GREEN,
            shadow_dx=30, shadow_dy=-24, shadow_blur=0,
        ),
        ShapeElement(
            id="star", shape=ShapeKind.STAR, rect=Rect(1200, 240, 420, 420), fill="#FFEE00",
            rotation=33, stroke_width=9, stroke_color="#FFFFFF80", shadow=True,
            shadow_color="#000000CC", shadow_dx=-18, shadow_dy=27, shadow_blur=12,
        ),
        text(
            "#FFFFFF", Rect(240, 780, 1200, 150), "Effets", 96, id="title",
            outline_color="#C2410C", outline_width=6, shadow=True, shadow_color="#008080",
            shadow_dx=-9, shadow_dy=120, shadow_blur=0,  # clear of the letters
        ),
        ImageElement(id="logo", rect=Rect(1500, 780, 300, 180), opacity=40),
    ]  # fmt: skip
    return project_with(*(each for each in elements if not kept or each.id in kept))


def at_720(*kept: str) -> Project:
    project = decorated(*kept)
    apply_video_format(project, VideoFormat.HD_720)
    return project


def element(project: Project, element_id: str) -> MenuElement:
    found = project.menus[0].get_element(element_id)
    assert found is not None
    return found


def read(target: object, path: str) -> int:
    for part in path.split("."):
        target = getattr(target, part)
    assert isinstance(target, int)
    return target


def test_every_effect_is_scaled_in_proportion() -> None:
    """Each length of an effect is the nearest pixel to two thirds of what it was, with its sign;
    the angles, the opacity and the colors are kept.
    """
    before, after = decorated(), at_720()
    assert after.menus[0].size == (1280, 720)
    for name in EFFECTS:
        old, new = element(before, name), element(after, name)
        for path, _high in LENGTHS.get(type(old), ()):
            was, now = read(old, path), read(new, path)
            assert abs(now - was * TWO_THIRDS) <= Fraction(1, 2), (name, path)
            assert (now > 0, now < 0) == (was > 0, was < 0), (name, path)
    band, star, title, logo = (element(after, name) for name in EFFECTS)
    assert isinstance(band, ShapeElement) and isinstance(star, ShapeElement)
    assert isinstance(title, TextElement) and isinstance(logo, ImageElement)
    assert (band.shadow_dx, band.shadow_dy, band.shadow_blur) == (20, -16, 0)
    assert (star.shadow_dx, star.shadow_dy, star.shadow_blur, star.stroke_width) == (-12, 18, 8, 6)
    assert (title.font.size, title.outline_width) == (64, 4)
    assert (title.shadow_dx, title.shadow_dy, title.shadow_blur) == (-6, 80, 0)
    assert (band.gradient, band.gradient_angle, band.gradient_color) == (True, 30, "#0044FFFF")
    assert (star.rotation, star.shadow_color, title.outline_color) == (33, "#000000CC", "#C2410CFF")
    assert logo.opacity == 40


def test_there_and_back_every_effect_is_within_a_pixel() -> None:
    project = at_720()
    apply_video_format(project, VideoFormat.HD_1080)
    for name in EFFECTS:
        old, new = element(decorated(), name), element(project, name)
        for path, _high in LENGTHS.get(type(old), ()):
            assert abs(read(new, path) - read(old, path)) <= 1, (name, path)


def test_a_720_menu_with_effects_is_checked_and_planned() -> None:
    project = at_720()
    issues = validate_project(project)
    assert [issue.code for issue in issues if issue.severity is Severity.ERROR] == []
    plan = compile_project(project)
    assert plan.frame_size == (1280, 720)
    assert (plan.menus[0].width, plan.menus[0].height) == (1280, 720)


def test_both_renderers_draw_the_shapes_alike_at_1280x720(tmp_path: Path, fonts: Path) -> None:
    background, *_states = draw(at_720(*SHAPES), tmp_path, fonts)
    for image in background:  # by Qt, then without it
        assert image.size() == QSize(1280, 720)
    same_shapes(background)


@NOT_ON_MACOS
def test_both_renderers_draw_the_text_alike_at_1280x720(tmp_path: Path, fonts: Path) -> None:
    """Its letters, its outline and its shadow are at the same place, as at 1920 × 1080."""
    qt, our = draw(at_720(*TEXTS), tmp_path, fonts)[0]
    for color in ("#FFFFFF", "#C2410C", "#008080"):
        assert box(our, color) == pytest.approx(box(qt, color), abs=2), color


def test_a_shadow_is_drawn_where_two_thirds_of_it_was(tmp_path: Path, fonts: Path) -> None:
    """The sharp shadow of the band, by both renderers: its box at 720 is that of 1080 times two
    thirds, edge for edge.
    """
    large = draw(decorated(*SHAPES), tmp_path / "1080", fonts)[0]
    small = draw(at_720(*SHAPES), tmp_path / "720", fonts)[0]
    for wide, narrow in zip(large, small, strict=True):  # by Qt, then without it
        left, top, right, bottom = box(wide, GREEN)
        assert (left, top, right, bottom) == (330, 276, 929, 575)  # moved by 30 and -24
        expected = tuple(round(edge * TWO_THIRDS) for edge in (left, top, right + 1, bottom + 1))
        left, top, right, bottom = box(narrow, GREEN)
        assert (left, top, right + 1, bottom + 1) == expected == (220, 184, 620, 384)


@NOT_ON_MACOS
def test_the_outline_and_the_shadow_of_a_text_keep_their_proportions(
    tmp_path: Path, fonts: Path
) -> None:
    """Around letters two thirds as large, an outline two thirds as wide, and a shadow moved two
    thirds as far, by both renderers.
    """
    large = draw(decorated(*TEXTS), tmp_path / "1080", fonts)[0]
    small = draw(at_720(*TEXTS), tmp_path / "720", fonts)[0]
    for wide, narrow in zip(large, small, strict=True):  # by Qt, then without it
        for image, outline, (dx, dy) in ((wide, 6, (-9, 120)), (narrow, 4, (-6, 80))):
            left, top, right, bottom = box(image, "#FFFFFF")
            around = (left - outline, top - outline, right + outline, bottom + outline)
            assert box(image, "#C2410C") == pytest.approx(around, abs=2)
            shadow = (around[0] + dx, around[1] + dy, around[2] + dx, around[3] + dy)
            assert box(image, "#008080") == pytest.approx(shadow, abs=2)
        letters = [box(image, "#FFFFFF") for image in (wide, narrow)]
        scaled = tuple(float(edge * TWO_THIRDS) for edge in letters[0])
        assert letters[1] == pytest.approx(scaled, abs=3)
