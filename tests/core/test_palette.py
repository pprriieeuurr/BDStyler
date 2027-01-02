"""The colors of the menus, and changing them afterwards: one for another, or those of another
variant of the template."""

from __future__ import annotations

import copy
import itertools
import re
from collections.abc import Callable
from typing import Any

import pytest

from bdstyler.core.palette import (
    DARK_TEXT,
    Change,
    apply_changes,
    color_uses,
    coloring_of_variants,
    disc_color_uses,
    palette_of,
    popup_accent,
    replace_colors,
    replaced_coloring,
    text_on,
    use_variant,
)
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.core.templates import (
    BLANK,
    Template,
    _Look,
    _Theme,
    build_template,
    get_template,
    infer_coloring,
    templates,
)
from bdstyler.models import (
    Background,
    Button,
    ButtonStyle,
    Chapter,
    Coloring,
    ColorSlot,
    ImageElement,
    Menu,
    Project,
    Rect,
    ShapeElement,
    StateStyle,
    TextElement,
    Title,
    to_jsonable,
)

from .popup_support import WHITE_TEXT, contrast, popup_on

TEMPLATES = [template for template in templates() if template.key != BLANK]
COLOR = re.compile(r"#[0-9A-F]{8}")
#: The fields that hold the color of an effect, which may be switched off.
EFFECT_COLORS = (
    "outline_color",
    "shadow_color",
    "gradient_color",
    "style.text_outline_color",
    "style.text_shadow_color",
)
#: A color that no template has, without its opacity.
OWN = "#12FE56"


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
            TextElement(color="#010101", outline_color="#040404", shadow_color="#050505"),
            ImageElement(),
            ShapeElement(
                fill="#020202",
                stroke_color="#030303",
                stroke_width=2,
                gradient_color="#060606",
                shadow_color="#070707",
            ),
            Button(),
        ]
    )


def left_off(project: Project) -> list[tuple[str, str]]:
    """The colors of the effects that are switched off, each with its field."""
    return [(use.key, use.color) for use in color_uses(project) if use.idle]


def recorded_before_the_effects(coloring: Coloring) -> Coloring:
    """``coloring`` as a version that knew no effect saved it: no slot names their colors."""
    result = copy.deepcopy(coloring)
    for slot in result.slots:
        slot.uses = [key for key in slot.uses if key.partition(":")[2] not in EFFECT_COLORS]
    result.slots = [slot for slot in result.slots if slot.uses]
    return result


def glowing(background: str, accent: str) -> Project:
    """A project as a template with effects would build it: an outlined text whose shadow is
    off, a shape with a gradient whose shadow is off, all in ``accent``.
    """
    text = TextElement(outline_color=accent, outline_width=2, shadow_color=accent)
    shape = ShapeElement(gradient_color=accent, gradient=True, shadow_color=accent)
    return Project(menus=[Menu(background=Background(color=background), elements=[text, shape])])


def made_up(key: str, builder: Callable[[str, str], Project]) -> Template:
    """A template that the catalog does not have, in two variants: what ``builder`` makes of a
    background and of an accent.
    """

    def look(name: str, background: str, accent: str) -> _Look:
        theme = _Theme(background, "Arial", "Arial", "#FFFFFF", "#808080", accent, ButtonStyle())
        return _Look(name, name, theme)

    looks = (look("red", "#101010", "#AA0000"), look("green", "#F0F0F0", "#00BB00"))
    return Template(key, "", "", lambda theme: builder(theme.background, theme.accent), looks)


def test_every_color_field_of_a_menu_is_found() -> None:
    project = Project(menus=[menu_of_everything()])
    written = found_colors(to_jsonable(project.menus[0]))
    assert sorted(use.color for use in color_uses(project)) == sorted(written)


def test_the_colors_of_the_effects_come_after_the_others_of_their_element() -> None:
    project = Project(menus=[menu_of_everything()])
    assert [(use.field, use.kind, use.color[:7]) for use in color_uses(project)][1:8] == [
        ("color", "text", "#010101"),
        ("outline_color", "text.outline", "#040404"),
        ("shadow_color", "text.shadow", "#050505"),
        ("fill", "shape.fill", "#020202"),
        ("stroke_color", "shape.stroke", "#030303"),
        ("gradient_color", "shape.gradient", "#060606"),
        ("shadow_color", "shape.shadow", "#070707"),
    ]


def test_a_change_is_written_in_the_field_it_names() -> None:
    project = Project(menus=[menu_of_everything()])
    uses = color_uses(project)
    colors = [f"#{number:06X}FF" for number in range(0x800000, 0x800000 + len(uses))]
    apply_changes(project, list(zip(uses, colors, strict=True)))
    after = color_uses(project)
    assert [use.color for use in after] == colors
    assert [use.key for use in after] == [use.key for use in uses]
    assert sorted(found_colors(to_jsonable(project.menus[0]))) == colors


def test_the_colors_of_the_effects_of_a_label_count_as_those_of_a_text() -> None:
    def flags(button: Button) -> dict[str, tuple[bool, bool]]:
        """Whether each color of the label effects is shown, and whether it is idle, by kind."""
        uses = color_uses(Project(menus=[Menu(elements=[button])]))
        return {u.kind: (u.shown, u.idle) for u in uses if u.kind.startswith("button.text.")}

    effects = ("button.text.outline", "button.text.shadow")
    on = ButtonStyle(text_outline_width=2, text_shadow=True)
    assert flags(Button(style=on)) == dict.fromkeys(effects, (True, False))
    assert flags(Button()) == dict.fromkeys(effects, (False, True))
    # without a label, or hidden with its button, an effect that is on is not idle
    assert flags(Button(style=on, label="")) == dict.fromkeys(effects, (False, False))
    assert flags(Button(style=on, visible=False)) == dict.fromkeys(effects, (False, False))


def test_the_color_of_an_effect_counts_only_while_the_effect_is_on() -> None:
    effects = {"text.outline", "text.shadow", "shape.gradient", "shape.shadow"}

    def flags(text: TextElement, shape: ShapeElement) -> dict[str, tuple[bool, bool]]:
        """Whether each color of the two elements is shown, and whether it is idle, by kind."""
        uses = color_uses(Project(menus=[Menu(elements=[text, shape])]))
        return {use.kind: (use.shown, use.idle) for use in uses if use.element_id}

    on = flags(TextElement(outline_width=1, shadow=True), ShapeElement(gradient=True, shadow=True))
    assert set(on) > effects and {on[kind] for kind in effects} == {(True, False)}
    off = flags(TextElement(), ShapeElement())
    assert {off[kind] for kind in effects} == {(False, True)}
    # hidden with its element, an effect that is on is still a color of the menus, like a fill
    hidden = flags(
        TextElement(outline_width=1, shadow=True, visible=False),
        ShapeElement(gradient=True, shadow=True, visible=False),
    )
    assert set(hidden.values()) == {(False, False)}
    # no other color is ever idle: not even a border of 0 px, which is replaced as it always was
    assert off["shape.stroke"] == (False, False)
    assert {kind for kind, (_shown, idle) in off.items() if idle} == effects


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


def test_the_palette_shows_the_colors_of_the_effects_that_are_on() -> None:
    menu = Menu(
        background=Background(color="#101010"),
        elements=[
            TextElement(
                color="#AA0000",
                outline_color="#00BB00",
                outline_width=3,
                shadow_color="#0000CC",
                shadow=True,
            ),
            ShapeElement(
                fill="#AA0000",
                gradient_color="#00BB0080",
                gradient=True,
                shadow_color="#DD00DD",
                shadow=True,
            ),
            # switched off: an outline of 0 px, shadows and a gradient that are unchecked
            TextElement(color="#AA0000", outline_color="#111111", shadow_color="#222222"),
            ShapeElement(fill="#AA0000", gradient_color="#333333", shadow_color="#444444"),
            ShapeElement(fill="#AA0000", shadow_color="#555555", shadow=True, visible=False),
        ],
    )
    colors = palette_of(Project(menus=[menu]))
    assert [(color.rgb, color.count) for color in colors] == [
        ("#101010", 1),
        ("#AA0000", 4),
        ("#00BB00", 2),
        ("#0000CC", 1),
        ("#DD00DD", 1),
    ]
    assert [color.kinds for color in colors[2:]] == [
        ("text.outline", "shape.gradient"),
        ("text.shadow",),
        ("shape.shadow",),
    ]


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


def test_a_color_replaced_is_replaced_in_the_effects_that_are_on() -> None:
    text = TextElement(
        outline_color="#00000080", outline_width=2, shadow_color="#00000040", shadow=True
    )
    shape = ShapeElement(
        gradient_color="#000000C0", gradient=True, shadow_color="#00000020", shadow=True
    )
    hidden = ShapeElement(shadow_color="#000000", shadow=True, visible=False)
    plain_text, plain_shape = TextElement(), ShapeElement(gradient_color="#000000CC")
    menu = Menu(
        background=Background(color="#000000"),
        elements=[text, shape, hidden, plain_text, plain_shape],
    )
    project = Project(menus=[menu])
    apply_changes(project, replace_colors(project, {"#000000": "#FFFFFF"}))
    assert menu.background.color == "#FFFFFFFF"
    assert (text.outline_color, text.shadow_color) == ("#FFFFFF80", "#FFFFFF40")
    assert (shape.gradient_color, shape.shadow_color) == ("#FFFFFFC0", "#FFFFFF20")
    assert hidden.shadow_color == "#FFFFFFFF"
    # switched off, they are the colors that the effects would start with: nobody chose them,
    # and a white shadow on a white background would show nothing once it is switched on
    assert (plain_text.outline_color, plain_text.shadow_color) == ("#000000FF", "#00000099")
    assert (plain_shape.gradient_color, plain_shape.shadow_color) == ("#000000CC", "#00000099")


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


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda template: template.key)
def test_a_shadow_switched_on_in_a_color_of_the_palette_follows_it(template: Template) -> None:
    first, *_others, last = [variant.key for variant in template.variants]
    project = template.build(first)
    assert project.coloring is not None
    background = project.menus[0].background.color
    shaded = [e for e in project.menus[0].elements if isinstance(e, TextElement | ShapeElement)]
    assert {type(element) for element in shaded} == {TextElement, ShapeElement}
    for element in shaded:
        element.shadow, element.shadow_color = True, background
    changes, _ = use_variant(project, project.coloring, last)
    apply_changes(project, changes)
    expected = template.build(last).menus[0].background.color
    assert expected != background
    assert {element.shadow_color for element in shaded} == {expected}


def test_an_effect_switched_on_in_a_color_of_the_palette_keeps_its_opacity() -> None:
    template = templates()[3]
    project = template.build("teal")
    assert project.coloring is not None
    accent = next(
        e for e in project.menus[0].elements if isinstance(e, ShapeElement) and e.fill[7:] == "FF"
    )
    text = next(e for e in project.menus[0].elements if isinstance(e, TextElement))
    teal = accent.fill
    text.outline_width, text.outline_color = 3, teal[:7] + "80"
    accent.gradient, accent.gradient_color = True, teal[:7] + "40"
    changes, _ = use_variant(project, project.coloring, "amber")
    apply_changes(project, changes)
    assert accent.fill != teal
    assert text.outline_color == accent.fill[:7] + "80"
    assert accent.gradient_color == accent.fill[:7] + "40"


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda template: template.key)
def test_the_colors_of_effects_left_off_follow_no_variant(template: Template) -> None:
    keys = [variant.key for variant in template.variants]
    for start, target in itertools.permutations(keys, 2):
        fresh = template.build(start)
        assert fresh.coloring is not None
        # as the project records it, and as a version that knew no effect saved it
        for coloring in (fresh.coloring, recorded_before_the_effects(fresh.coloring)):
            project = copy.deepcopy(fresh)
            untouched = left_off(project)
            assert untouched
            changes, _ = use_variant(project, coloring, target)
            apply_changes(project, changes)
            assert left_off(project) == untouched, (start, target)
            assert painted(project) == painted(template.build(target)), (start, target)


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda template: template.key)
def test_the_coloring_of_a_template_records_no_effect_that_is_off(template: Template) -> None:
    for variant in template.variants:
        project = template.build(variant.key)
        assert project.coloring is not None
        off = {use.key for use in color_uses(project) if use.idle}
        recorded = {key for slot in project.coloring.slots for key in slot.uses}
        assert off and not off & recorded


def test_an_effect_that_is_on_has_its_slot_and_follows_the_variants() -> None:
    builds = [glowing("#101010", "#AA0000"), glowing("#F0F0F0", "#00BB00")]
    coloring = coloring_of_variants("made-up", ["red", "green"], builds, 0)
    assert coloring is not None
    project = builds[0]
    text, shape = project.menus[0].elements
    assert isinstance(text, TextElement) and isinstance(shape, ShapeElement)
    accent = next(slot for slot in coloring.slots if slot.current == "#AA0000FF")
    assert accent.uses == [f"{text.id}:outline_color", f"{shape.id}:gradient_color"]
    recorded = {key for slot in coloring.slots for key in slot.uses}
    assert not {f"{text.id}:shadow_color", f"{shape.id}:shadow_color"} & recorded
    changes, _ = use_variant(project, coloring, "green")
    apply_changes(project, changes)
    assert (text.outline_color, shape.gradient_color) == ("#00BB00FF", "#00BB00FF")
    # the shadows are off: that they have the color of a slot means nothing
    assert (text.shadow_color, shape.shadow_color) == ("#AA0000FF", "#AA0000FF")


def test_an_effect_switched_on_since_the_template_built_it_gets_no_slot() -> None:
    builds = [glowing("#101010", "#AA0000"), glowing("#F0F0F0", "#00BB00")]
    recorded = coloring_of_variants("made-up", ["red", "green"], builds, 0)
    text, shape = builds[0].menus[0].elements
    assert isinstance(text, TextElement) and isinstance(shape, ShapeElement)
    text.shadow = shape.shadow = True
    # found again from the project as it is now, as for one that an earlier version made: the
    # template gives these shadows no color, they follow the variants as they do once recorded
    assert coloring_of_variants("made-up", ["red", "green"], builds, 0) == recorded


def test_an_effect_switched_off_afterwards_still_follows_the_slot_that_records_it() -> None:
    builds = [glowing("#101010", "#AA0000"), glowing("#F0F0F0", "#00BB00")]
    coloring = coloring_of_variants("made-up", ["red", "green"], builds, 0)
    assert coloring is not None
    project = builds[0]
    text, shape = project.menus[0].elements
    assert isinstance(text, TextElement) and isinstance(shape, ShapeElement)
    text.outline_width = 0
    # given, while it is off, the color of another slot: it is not the one of its own any more
    shape.gradient, shape.gradient_color = False, "#101010FF"
    changes, _ = use_variant(project, coloring, "green")
    apply_changes(project, changes)
    assert text.outline_color == "#00BB00FF"  # what switching it on again shows
    assert shape.gradient_color == "#101010FF"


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


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda template: template.key)
def test_the_coloring_is_found_whatever_the_colors_of_the_effects_that_the_template_leaves_off(
    template: Template,
) -> None:
    """A project made before its coloring was recorded, and decorated since: an outline color
    chosen before any thickness, the end of a gradient that is unchecked, a shadow switched on in
    a color of the user's. The template gives these fields no color: the menus still have its own.
    """
    for variant in template.variants:
        project = template.build(variant.key)
        recorded, project.coloring = project.coloring, None
        assert recorded is not None
        assert not any(OWN in color for slot in recorded.slots for color in slot.colors)
        elements = [e for menu in project.menus for e in menu.elements]
        text = next(
            e
            for e in elements
            if isinstance(e, TextElement) and not e.shadow and not e.outline_width
        )
        shape = next(e for e in elements if isinstance(e, ShapeElement) and not e.gradient)
        text.outline_color = shape.gradient_color = OWN + "FF"  # both still switched off
        text.shadow, text.shadow_color = True, OWN + "80"  # switched on, in a color of no slot
        assert infer_coloring(project) == recorded, variant.key
        text.color = OWN + "FF"  # painted by hand: a color of the menus, and not the template's
        assert infer_coloring(project) is None, variant.key


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda template: template.key)
def test_no_coloring_is_found_once_a_color_of_the_menus_is_not_that_of_the_template(
    template: Template,
) -> None:
    """Only the color of an effect that is off counts for nothing. A fill counts, and so does the
    border of 0 px of a shape: it shows no more than the effect does, and is a color like any
    other.
    """
    project = template.build()
    project.coloring = None
    uses = color_uses(project)
    fill = next(use for use in uses if use.kind == "shape.fill" and use.shown)
    border = next(use for use in uses if use.kind == "shape.stroke" and not use.shown)
    assert not fill.idle and not border.idle
    for use in (fill, border):
        apply_changes(project, [(use, OWN + "FF")])
        assert infer_coloring(project) is None, use.kind
        apply_changes(project, [(use, use.color)])
    assert infer_coloring(project) is not None  # as the template built it again


@pytest.mark.parametrize("key", ["movie", "concert", "show"])
def test_the_coloring_of_a_project_made_before_a_template_switched_effects_on(key: str) -> None:
    """Versions before 2.4.0 built these templates without effects: a project of theirs that its
    user decorated since is still found."""
    project = build_template(key)
    for menu in project.menus:
        for element in menu.elements:
            if isinstance(element, TextElement):
                element.shadow, element.outline_width = False, 0
            elif isinstance(element, ShapeElement):
                element.shadow = element.gradient = False
    recorded, project.coloring = project.coloring, None
    assert recorded is not None
    # decorated where the template switches an effect on now, in a color of its own
    decorated = 0
    for mine_menu, now_menu in zip(project.menus, build_template(key).menus, strict=True):
        for mine, now in zip(mine_menu.elements, now_menu.elements, strict=True):
            if isinstance(now, TextElement) and (now.shadow or now.outline_width):
                assert isinstance(mine, TextElement)
                mine.shadow, mine.shadow_color = True, OWN + "80"
                mine.outline_width, mine.outline_color = 4, OWN + "FF"
                decorated += 1
            elif isinstance(now, ShapeElement) and (now.shadow or now.gradient):
                assert isinstance(mine, ShapeElement)
                mine.gradient, mine.gradient_color = True, OWN + "FF"
                decorated += 1
    assert decorated
    found = infer_coloring(project)
    assert found is not None and (found.template, found.variants) == (key, recorded.variants)
    assert not [slot for slot in found.slots if slot.current == OWN]  # the user's own stays


def test_an_effect_that_a_template_switches_on_is_compared_while_the_project_has_it_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A made-up template that switches effects on, as some of the catalog do."""
    template = made_up("made-up", glowing)
    monkeypatch.setattr("bdstyler.core.templates.templates", lambda: [template])
    project = template.build("red")
    recorded, project.coloring = project.coloring, None
    assert recorded is not None and infer_coloring(project) == recorded
    text, shape = project.menus[0].elements
    assert isinstance(text, TextElement) and isinstance(shape, ShapeElement)
    # switched off since, then given another color: the project shows no color there
    text.outline_width, text.outline_color = 0, OWN + "FF"
    found = infer_coloring(project)
    assert found is not None and (found.template, found.variants) == ("made-up", ["red", "green"])
    # still on, in another color than the one of the template: a color of the menus
    shape.gradient_color = OWN + "FF"
    assert infer_coloring(project) is None


def test_a_template_with_the_same_colors_in_other_fields_does_not_hide_the_right_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The colors are compared field after field: as many fields, of the same kinds."""

    def plain(background: str, accent: str, more: int = 0, order: int = 1) -> Project:
        elements = [TextElement(color=accent), ShapeElement(fill=accent, stroke_color=accent)]
        elements += [TextElement(color=accent) for _ in range(more)]
        menu = Menu(background=Background(color=background), elements=elements[::order])
        return Project(menus=[menu])

    longer = made_up("longer", lambda background, accent: plain(background, accent, more=1))
    swapped = made_up("swapped", lambda background, accent: plain(background, accent, order=-1))
    right = made_up("right", plain)
    monkeypatch.setattr("bdstyler.core.templates.templates", lambda: [longer, swapped, right])
    project = right.build("green")
    recorded, project.coloring = project.coloring, None
    assert recorded is not None and recorded.template == "right"
    assert infer_coloring(project) == recorded


def test_no_coloring_is_found_for_a_template_with_an_element_fewer_or_one_more() -> None:
    project = templates()[1].build()
    project.coloring = None
    count = len(color_uses(project))
    last = project.menus[-1].elements.pop()  # the last colors of the project
    assert len(color_uses(project)) < count
    assert infer_coloring(project) is None
    project.menus[-1].elements += [last, TextElement()]
    assert infer_coloring(project) is None
    project.menus[-1].elements.pop()
    assert infer_coloring(project) is not None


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


# --------------------------------------------------------------------------- #
# The pop-up menus of the titles
# --------------------------------------------------------------------------- #
def with_popups(project: Project) -> Project:
    """``project``, each of its titles with three chapters and the standard pop-up menu."""
    for title in project.titles:
        title.chapters = [Chapter(time_ms=60_000 * number) for number in range(3)]
        popup_on(project, title)
    return project


def popup_buttons(project: Project) -> list[Button]:
    """The buttons of every pop-up menu."""
    popups = [title.popup for title in project.titles if title.popup is not None]
    return [button for popup in popups for button in popup.buttons()]


def change_variant(project: Project, variant: str) -> list[Change]:
    """Gives ``project`` the colors of ``variant``, as the editor does."""
    assert project.coloring is not None
    changes, project.coloring = use_variant(project, project.coloring, variant)
    apply_changes(project, changes)
    return changes


def test_the_colors_of_a_popup_are_listed_last_and_its_background_never() -> None:
    menus = [Menu(background=Background(color=color)) for color in ("#0A0A0A", "#0B0B0B")]
    popup = menu_of_everything()
    popup.background = Background(color="#ABCDEF")  # behind this menu is the movie
    project = Project(menus=menus, titles=[Title(), Title(popup=popup)])
    uses = color_uses(project)
    assert [use.menu_id for use in uses[:2]] == [menu.id for menu in menus]
    assert {use.menu_id for use in uses[2:]} == {popup.id}
    assert disc_color_uses(project) == uses[:2]
    assert sorted([use.color for use in uses[2:]] + ["#ABCDEFFF"]) == sorted(
        found_colors(to_jsonable(popup))
    )
    # what the dialog of the colors lists: the main menu first, wherever it is, the pop-up last
    project.top_menu_id = menus[1].id
    colors = [color.rgb for color in palette_of(project)]
    assert colors[:4] == ["#0B0B0B", "#0A0A0A", "#010101", "#020202"]
    assert "#ABCDEF" not in colors


def test_a_color_replaced_is_replaced_in_the_popups_too() -> None:
    accent = StateStyle(fill="#AA0000", border_color="#AA000080", border_width=2)
    popup = Menu(
        background=Background(color="#AA0000"),
        elements=[
            ShapeElement(fill="#AA0000D9"),
            TextElement(color="#AA0000", shadow_color="#AA0000"),
            Button(label="Fermer", style=ButtonStyle(selected=accent)),
        ],
    )
    menu = Menu(elements=[TextElement(color="#AA0000")])
    project = Project(menus=[menu], titles=[Title(popup=popup)])
    assert next(each for each in palette_of(project) if each.rgb == "#AA0000").count == 5
    before = copy.deepcopy(project)
    changes = replace_colors(project, {"#AA0000": "#00FF00"})
    apply_changes(project, changes)
    text, (bar, label, button) = menu.elements[0], popup.elements
    assert isinstance(text, TextElement) and text.color == "#00FF00FF"
    assert isinstance(bar, ShapeElement) and bar.fill == "#00FF00D9"
    assert isinstance(label, TextElement) and label.color == "#00FF00FF"
    assert label.shadow_color == "#AA0000FF"  # switched off: no color of the menu
    assert isinstance(button, Button) and button.style.selected.fill == "#00FF00FF"
    assert button.style.selected.border_color == "#00FF0080"
    assert popup.background.color == "#AA0000FF"  # drawn nowhere, left as it is
    apply_changes(project, [(use, use.color) for use, _ in changes])
    assert project == before


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda template: template.key)
def test_a_popup_follows_the_variant_as_if_it_was_made_after(template: Template) -> None:
    """The accent of the selected buttons, and the text that is read on it: a white text on a dark
    red has to turn dark on a gold.
    """
    keys = [variant.key for variant in template.variants]
    for start, target in itertools.permutations(keys, 2):
        project = with_popups(template.build(start))
        before = copy.deepcopy(project)
        changes = change_variant(project, target)
        assert painted(project) == painted(with_popups(template.build(target))), (start, target)
        accent = popup_accent(project)
        for button in popup_buttons(project):
            selected = button.style.selected
            assert selected.fill == button.style.activated.border_color == accent
            assert contrast(selected.text_color, accent) >= 4.45, (start, target)
        # undone: each change holds the color that it replaces
        undone = copy.deepcopy(project)
        apply_changes(undone, [(use, use.color) for use, _ in changes])
        undone.coloring = before.coloring
        assert undone == before, (start, target)
        # and back again, as a change like the other
        change_variant(project, start)
        assert painted(project) == painted(before), (target, start)


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda template: template.key)
def test_a_popup_does_not_hide_the_template_that_a_project_comes_from(template: Template) -> None:
    """No template draws one: that its colors are not those of the template means nothing."""
    for variant in template.variants:
        project = template.build(variant.key)
        with_popups(project).titles[-1].popup = menu_of_everything()
        recorded, project.coloring = project.coloring, None
        assert recorded is not None and infer_coloring(project) == recorded
        used = {key.partition(":")[0] for slot in recorded.slots for key in slot.uses}
        assert not used & {each.id for title in project.titles for each in title.popup.elements}  # type: ignore[union-attr]


class TestWhatAPopupKeepsWhenTheVariantChanges:
    """« Film », from its red to its gold: the text of the selected buttons goes from white to
    dark with their color.
    """

    @pytest.fixture
    def project(self) -> Project:
        project = with_popups(get_template("movie").build("red"))
        red, gold = popup_accent(project), popup_accent(get_template("movie").build("gold"))
        assert (text_on(red), text_on(gold)) == (WHITE_TEXT, DARK_TEXT)
        return project

    def test_a_button_painted_by_hand_is_left_alone(self, project: Project) -> None:
        mine, *others = popup_buttons(project)
        mine.style.selected.fill = OWN + "FF"  # and still the red on its border once pressed
        before = copy.deepcopy(mine)
        change_variant(project, "gold")
        assert mine == before
        assert {button.style.selected.fill for button in others} == {popup_accent(project)}

    def test_a_text_painted_by_hand_is_left_alone(self, project: Project) -> None:
        mine = popup_buttons(project)[0]
        mine.style.selected.text_color = OWN + "FF"
        change_variant(project, "gold")
        assert mine.style.selected.fill == popup_accent(project)
        assert mine.style.selected.text_color == OWN + "FF"

    def test_the_rest_of_the_menu_never_changes(self, project: Project) -> None:
        """Its bar and its texts are its own, even one that has the very color of the disc."""
        popup = project.titles[0].popup
        assert popup is not None
        title = TextElement(color=popup_accent(project))
        popup.elements.append(title)
        others = [each for each in popup.elements if not isinstance(each, Button)]
        normal = [copy.deepcopy(each.style.normal) for each in popup.buttons()]
        before = copy.deepcopy(others)
        change_variant(project, "gold")
        assert others == before
        assert [each.style.normal for each in popup.buttons()] == normal

    def test_each_button_keeps_its_opacity(self, project: Project) -> None:
        mine = popup_buttons(project)[0]
        mine.style.selected.fill = mine.style.selected.fill[:7] + "C0"
        mine.style.activated.border_color = mine.style.activated.border_color[:7] + "40"
        change_variant(project, "gold")
        accent = popup_accent(project)[:7]
        assert mine.style.selected.fill == accent + "C0"
        assert mine.style.activated.border_color == accent + "40"

    def test_a_hidden_button_follows_too(self, project: Project) -> None:
        """It may be shown again, next to the others."""
        popup_buttons(project)[0].visible = False
        change_variant(project, "gold")
        assert {each.style.selected.fill for each in popup_buttons(project)} == {
            popup_accent(project)
        }

    def test_a_main_menu_painted_by_hand_keeps_its_color_and_so_do_the_popups(
        self, project: Project
    ) -> None:
        main = project.main_menu()
        assert main is not None
        for button in main.buttons():
            button.style.selected.fill = OWN + "FF"
        with_popups(project)  # made again: they have the color painted
        before = [copy.deepcopy(title.popup) for title in project.titles]
        assert popup_accent(project) == OWN + "FF"
        assert change_variant(project, "gold")  # the rest of the menus did change
        assert [title.popup for title in project.titles] == before


@pytest.mark.parametrize(
    ("selected", "expected"),
    [
        (StateStyle(fill="#E50914"), "#E50914FF"),
        (StateStyle(fill="#FF0000"), "#FF0000FF"),  # as bright as a red can be
        # made opaque: it is on the bar of the pop-up, not on the picture of the main menu
        (StateStyle(fill="#E5091499"), "#E50914FF"),
        (StateStyle(fill="#E5091498", border_color="#FFCC00", border_width=2), "#FFCC00FF"),
        # a button that is only outlined, or as dark as the bar: its border says where it is
        (StateStyle(fill="#00000000", border_color="#FFCC00CC", border_width=2), "#FFCC00FF"),
        (StateStyle(fill="#101820", border_color="#FFCC00", border_width=2), "#FFCC00FF"),
        (StateStyle(fill="#4A3F35", border_color="#B8935A", border_width=4), "#B8935AFF"),
        # a border of 0 px is not drawn, one as dark as the bar would not be seen
        (StateStyle(fill="#101820", border_color="#FFCC00", border_width=0), "#2563EBFF"),
        (StateStyle(fill="#101820", border_color="#201810", border_width=4), "#2563EBFF"),
        (StateStyle(fill="#00000000", border_color="#FFFFFF10", border_width=4), "#2563EBFF"),
    ],
)
def test_the_accent_is_the_color_that_the_main_menu_selects_with(
    selected: StateStyle, expected: str
) -> None:
    other = Button(style=ButtonStyle(selected=StateStyle(fill="#00FF00")))
    first = Button(style=ButtonStyle(selected=selected))
    menu = Menu(elements=[other, first], default_button_id=first.id)
    project = Project(menus=[menu, Menu(elements=[copy.deepcopy(other)])])
    assert popup_accent(project) == expected


def test_the_accent_of_a_disc_without_a_button() -> None:
    assert popup_accent(Project()) == popup_accent(Project(menus=[Menu()])) == "#2563EBFF"


def test_a_text_has_the_color_that_is_read_best() -> None:
    assert (text_on("#000000FF"), text_on("#FFFFFFFF")) == (WHITE_TEXT, DARK_TEXT)
    for red, green, blue in itertools.product(range(0, 256, 15), repeat=3):
        color = f"#{red:02X}{green:02X}{blue:02X}FF"
        read = {text: contrast(text, color) for text in (WHITE_TEXT, DARK_TEXT)}
        assert read[text_on(color)] == max(read.values()) >= 4.3, color
