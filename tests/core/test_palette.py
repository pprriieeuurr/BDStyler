"""The colors of the menus, and changing them afterwards: one for another, or those of another
variant of the template."""

from __future__ import annotations

import itertools
import re
from typing import Any

import pytest

from bdstyler.core.palette import (
    apply_changes,
    color_uses,
    palette_of,
    replace_colors,
    replaced_coloring,
    use_variant,
)
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.core.templates import BLANK, Template, infer_coloring, templates
from bdstyler.models import (
    Background,
    Button,
    Coloring,
    ColorSlot,
    ImageElement,
    Menu,
    Project,
    Rect,
    ShapeElement,
    TextElement,
    to_jsonable,
)

TEMPLATES = [template for template in templates() if template.key != BLANK]
COLOR = re.compile(r"#[0-9A-F]{8}")


def painted(project: Project) -> list[tuple[str, str]]:
    return [(use.kind, use.color) for use in color_uses(project)]


def found_colors(data: Any) -> list[str]:
    """Every color written anywhere in the JSON of a model."""
    if isinstance(data, dict):
        return [color for value in data.values() for color in found_colors(value)]
    if isinstance(data, list):
        return [color for value in data for color in found_colors(value)]
    return [data] if isinstance(data, str) and COLOR.fullmatch(data) else []


def menu_of_everything() -> Menu:
    return Menu(
        elements=[
            TextElement(color="#010101"),
            ImageElement(),
            ShapeElement(fill="#020202", stroke_color="#030303", stroke_width=2),
            Button(),
        ]
    )


def test_every_color_field_of_a_menu_is_found() -> None:
    project = Project(menus=[menu_of_everything()])
    written = found_colors(to_jsonable(project.menus[0]))
    assert sorted(use.color for use in color_uses(project)) == sorted(written)


def test_the_palette_is_what_the_menus_show() -> None:
    menu = Menu(
        background=Background(color="#101010"),
        elements=[
            TextElement(color="#AA0000"),
            ShapeElement(fill="#AA000080", stroke_color="#00BB00", stroke_width=0),
            ShapeElement(fill="#0000CC", visible=False),
        ],
    )
    colors = palette_of(Project(menus=[menu]))
    # the border of 0 px and the hidden shape show nothing; the faded red is the same red
    assert [(color.rgb, color.count) for color in colors] == [
        ("#101010", 1),
        ("#AA0000", 2),
    ]
    assert colors[1].kinds == ("text", "shape.fill")


def test_a_color_replaced_keeps_each_opacity() -> None:
    menu = Menu(
        elements=[
            TextElement(color="#AA0000"),
            ShapeElement(fill="#AA000040", stroke_color="#AA000000", stroke_width=3),
            ShapeElement(fill="#AA0000", visible=False),
        ]
    )
    project = Project(menus=[menu])
    apply_changes(project, replace_colors(project, {"#AA0000": "#00FF00"}))
    text, shape, hidden = menu.elements
    assert isinstance(text, TextElement) and text.color == "#00FF00FF"
    assert isinstance(shape, ShapeElement) and shape.fill == "#00FF0040"
    assert shape.stroke_color == "#AA000000"  # transparent: nothing to paint
    assert isinstance(hidden, ShapeElement) and hidden.fill == "#00FF00FF"


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda template: template.key)
def test_a_variant_applied_afterwards_gives_what_creating_it_gives(template: Template) -> None:
    keys = [variant.key for variant in template.variants]
    for start, target in itertools.permutations(keys, 2):
        project = template.build(start)
        assert project.coloring is not None
        changes, coloring = use_variant(project, project.coloring, target)
        apply_changes(project, changes)
        assert painted(project) == painted(template.build(target)), (start, target)
        # and back again, from the coloring that the change left
        changes, _ = use_variant(project, coloring, start)
        apply_changes(project, changes)
        assert painted(project) == painted(template.build(start)), (target, start)


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda template: template.key)
def test_colors_replaced_by_hand_still_follow_the_variants(template: Template) -> None:
    first, *_others, last = [variant.key for variant in template.variants]
    project = template.build(first)
    assert project.coloring is not None
    background = palette_of(project)[0].rgb
    replacements = {background: "#123456"}
    apply_changes(project, replace_colors(project, replacements))
    coloring = replaced_coloring(project.coloring, replacements)
    assert palette_of(project)[0].rgb == "#123456"

    changes, _ = use_variant(project, coloring, last)
    apply_changes(project, changes)
    assert painted(project) == painted(template.build(last))


def test_a_field_painted_by_hand_keeps_its_color() -> None:
    project = templates()[3].build()  # series
    assert project.coloring is not None
    text = next(e for e in project.menus[0].elements if isinstance(e, TextElement))
    text.color = "#FF00FFFF"
    changes, _ = use_variant(project, project.coloring, "amber")
    apply_changes(project, changes)
    assert text.color == "#FF00FFFF"


def test_an_element_added_in_a_color_of_the_palette_follows_it() -> None:
    template = templates()[3]
    project = template.build("teal")
    assert project.coloring is not None
    accent = next(
        e for e in project.menus[0].elements if isinstance(e, ShapeElement) and e.fill[7:] == "FF"
    )
    added = ShapeElement(fill=accent.fill[:7] + "80", rect=Rect(0, 0, 50, 50))
    project.menus[0].elements.append(added)
    changes, _ = use_variant(project, project.coloring, "amber")
    apply_changes(project, changes)
    assert added.fill == accent.fill[:7] + "80"  # the new accent, its own opacity


def test_an_unknown_variant_is_refused() -> None:
    project = templates()[1].build()
    assert project.coloring is not None
    with pytest.raises(KeyError):
        use_variant(project, project.coloring, "tartan")


def test_the_empty_project_has_no_coloring() -> None:
    assert templates()[0].build().coloring is None


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda template: template.key)
def test_the_coloring_of_a_project_made_before_it_was_recorded_is_found(
    template: Template,
) -> None:
    for variant in template.variants:
        project = template.build(variant.key)
        project.coloring = None
        found = infer_coloring(project)
        assert found is not None and found.template == template.key
        assert {slot.current for slot in found.slots} <= {use.color for use in color_uses(project)}
        other = next(key for key in found.variants if key != variant.key)
        changes, _ = use_variant(project, found, other)
        apply_changes(project, changes)
        assert painted(project) == painted(template.build(other))


def test_no_coloring_is_guessed_for_other_colors() -> None:
    project = templates()[1].build()
    project.coloring = None
    apply_changes(project, replace_colors(project, {palette_of(project)[0].rgb: "#123456"}))
    assert infer_coloring(project) is None
    assert infer_coloring(Project.new("vide")) is None


def test_the_coloring_is_saved_with_the_project() -> None:
    project = templates()[1].build()
    loaded = project_from_dict(project_to_dict(project))
    assert loaded.coloring == project.coloring
    data = project_to_dict(project)
    del data["project"]["coloring"]  # written by an earlier version
    assert project_from_dict(data).coloring is None


def test_a_slot_has_a_color_per_variant() -> None:
    with pytest.raises(ValueError, match="variante"):
        Coloring(
            template="movie",
            variants=["a", "b"],
            slots=[ColorSlot(colors=["#000000"], current="#000000")],
        )
