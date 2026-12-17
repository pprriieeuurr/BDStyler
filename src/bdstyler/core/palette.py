"""The colors of the menus of a project, and changing them: one color for another everywhere it
is used, or the colors of a variant of the template it was made from
(:class:`~bdstyler.models.coloring.Coloring`).

A color is compared without its opacity: replacing it keeps the opacity of each field, so that a
faded decoration stays faded. Fully transparent fields paint nothing and are never changed.

The color of an effect that is switched off (an outline of 0 px, a shadow or a gradient that is
unchecked) is no color of the menus: nobody chose it, it is the one the effect would start with.
It stays out of the palette, a replacement leaves it alone, and it follows the variants only if
the template built the effect switched on: a black shadow never turns white with a background
before it is even switched on. Once the effect is on, its color is one like any other.

Everything here works on the model alone (no Qt): ``gui/operations.py`` turns the changes into
undoable commands.
"""

from __future__ import annotations

import copy
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import KW_ONLY, dataclass

from bdstyler.models import (
    Button,
    Coloring,
    ColorSlot,
    Menu,
    Project,
    ShapeElement,
    TextElement,
)

__all__ = [
    "Change",
    "ColorUse",
    "PaletteColor",
    "apply_changes",
    "color_uses",
    "coloring_of_variants",
    "palette_of",
    "replace_colors",
    "replaced_coloring",
    "rgb_of",
    "use_variant",
]

_STATES = ("normal", "selected", "activated")


@dataclass(frozen=True, slots=True)
class ColorUse:
    """A field of a menu that holds a color."""

    menu_id: str
    element_id: str  # "": the background of the menu
    field: str  # "background.color", "color", "fill", "style.selected.fill"…
    kind: str  # "background", "text", "shape.fill", "button.normal.border"…
    color: str  # "#RRGGBBAA"
    shown: bool  # False: drawn nowhere (hidden element, border of 0 px, effect switched off…)
    _: KW_ONLY
    #: The color of an effect that is switched off, whether its element is hidden or not: it is
    #: no color of the menus, and only changes with a slot that records it.
    idle: bool = False

    @property
    def key(self) -> str:
        """As the slots of a :class:`~bdstyler.models.coloring.Coloring` name it."""
        return f"{self.element_id or self.menu_id}:{self.field}"


@dataclass(frozen=True, slots=True)
class PaletteColor:
    """A color of the menus: without opacity, the kinds of fields it paints, and how many."""

    rgb: str  # "#RRGGBB"
    kinds: tuple[str, ...]
    count: int


#: A field and the color it gets.
Change = tuple[ColorUse, str]


def rgb_of(color: str) -> str:
    """``color`` ("#RRGGBBAA") without its opacity."""
    return color[:7]


def _with_alpha_of(color: str, other: str) -> str:
    return color[:7] + other[7:9]


def _transparent(color: str) -> bool:
    return color.endswith("00")


def _menu_uses(menu: Menu) -> Iterable[ColorUse]:
    def use(element_id: str, field: str, kind: str, color: str, shown: bool) -> ColorUse:
        return ColorUse(menu.id, element_id, field, kind, color, shown)

    def effect(element: TextElement | ShapeElement, field: str, kind: str, on: bool) -> ColorUse:
        """The color of an effect of ``element``, which counts only while the effect is ``on``."""
        color: str = getattr(element, field)
        shown = element.visible and on
        return ColorUse(menu.id, element.id, field, kind, color, shown, idle=not on)

    yield use("", "background.color", "background", menu.background.color, True)
    for element in menu.elements:
        visible = element.visible
        if isinstance(element, TextElement):
            yield use(element.id, "color", "text", element.color, visible)
            yield effect(element, "outline_color", "text.outline", element.outline_width > 0)
            yield effect(element, "shadow_color", "text.shadow", element.shadow)
        elif isinstance(element, ShapeElement):
            stroked = visible and element.stroke_width > 0
            yield use(element.id, "fill", "shape.fill", element.fill, visible)
            yield use(element.id, "stroke_color", "shape.stroke", element.stroke_color, stroked)
            yield effect(element, "gradient_color", "shape.gradient", element.gradient)
            yield effect(element, "shadow_color", "shape.shadow", element.shadow)
        elif isinstance(element, Button):
            for state in _STATES:
                style = getattr(element.style, state)
                prefix, kind = f"style.{state}", f"button.{state}"
                bordered = visible and style.border_width > 0
                labelled = visible and bool(element.label)
                yield use(element.id, f"{prefix}.fill", f"{kind}.fill", style.fill, visible)
                yield use(
                    element.id,
                    f"{prefix}.border_color",
                    f"{kind}.border",
                    style.border_color,
                    bordered,
                )
                yield use(
                    element.id, f"{prefix}.text_color", f"{kind}.text", style.text_color, labelled
                )


def color_uses(project: Project) -> list[ColorUse]:
    """Every field of the menus that holds a color: transparent ones and those of effects that
    are switched off included.
    """
    return [use for menu in project.menus for use in _menu_uses(menu)]


def palette_of(project: Project) -> list[PaletteColor]:
    """The colors that the menus show, without their opacities: in the order in which they first
    appear, the background of the main menu first.
    """
    main = project.main_menu()
    menus = ([main] if main is not None else []) + [m for m in project.menus if m is not main]
    kinds: dict[str, dict[str, None]] = {}
    counts: dict[str, int] = {}
    for menu in menus:
        for use in _menu_uses(menu):
            if not use.shown or _transparent(use.color):
                continue
            rgb = rgb_of(use.color)
            kinds.setdefault(rgb, {})[use.kind] = None
            counts[rgb] = counts.get(rgb, 0) + 1
    return [PaletteColor(rgb, tuple(found), counts[rgb]) for rgb, found in kinds.items()]


def replace_colors(project: Project, replacements: Mapping[str, str]) -> list[Change]:
    """What replacing colors changes: ``replacements`` maps a "#RRGGBB" to the one that takes
    its place wherever it is used, hidden fields included; each field keeps its opacity. An
    effect that is switched off uses no color: its own is left alone.
    """
    changes: list[Change] = []
    for use in color_uses(project):
        new = replacements.get(rgb_of(use.color))
        if new is not None and not use.idle and not _transparent(use.color):
            color = _with_alpha_of(new, use.color)
            if color != use.color:
                changes.append((use, color))
    return changes


def replaced_coloring(coloring: Coloring, replacements: Mapping[str, str]) -> Coloring:
    """``coloring`` after :func:`replace_colors`: its slots take the new colors."""
    result = copy.deepcopy(coloring)
    for slot in result.slots:
        new = replacements.get(rgb_of(slot.current))
        if new is not None and not _transparent(slot.current):
            slot.current = _with_alpha_of(new, slot.current)
    return result


def _slot_of(
    use: ColorUse, recorded: Mapping[str, ColorSlot], slots: Sequence[ColorSlot]
) -> tuple[ColorSlot, bool] | None:
    """The slot that ``use`` follows, and whether it has its very color (opacity included): the
    slot that records it if it still has its color, else one that has the same color, preferably
    one that paints the same kind of field. The color of an effect that is switched off follows
    the slot that records it and no other: that it looks like a color of the menus means nothing.
    """
    own = recorded.get(use.key)
    if own is not None and own.current == use.color:
        return own, True
    if use.idle:
        return None
    for exact in (True, False):
        found = [
            slot
            for slot in slots
            if (slot.current if exact else rgb_of(slot.current))
            == (use.color if exact else rgb_of(use.color))
        ]
        if found:
            alike = [slot for slot in found if _paints(slot, use.field)]
            return (alike or found)[0], exact
    return None


def _paints(slot: ColorSlot, field: str) -> bool:
    return any(key.partition(":")[2] == field for key in slot.uses)


def use_variant(
    project: Project, coloring: Coloring, variant: str
) -> tuple[list[Change], Coloring]:
    """What giving the menus the colors of ``variant`` changes, and the coloring after it;
    ``KeyError`` if the coloring has no such variant. Fields that follow no slot, painted by hand
    in other colors, keep them; so does the color of an effect that is switched off, unless a
    slot records it.
    """
    if variant not in coloring.variants:
        raise KeyError(variant)
    index = coloring.variants.index(variant)
    recorded = {key: slot for slot in coloring.slots for key in slot.uses}
    changes: list[Change] = []
    for use in color_uses(project):
        if _transparent(use.color) and use.key not in recorded:
            continue
        found = _slot_of(use, recorded, coloring.slots)
        if found is None:
            continue
        slot, exact = found
        color = slot.colors[index] if exact else _with_alpha_of(slot.colors[index], use.color)
        if color != use.color:
            changes.append((use, color))
    result = copy.deepcopy(coloring)
    for slot in result.slots:
        slot.current = slot.colors[index]
    return changes, result


def coloring_of_variants(
    template: str, variants: Sequence[str], builds: Sequence[Project], chosen: int
) -> Coloring | None:
    """The coloring of the project ``builds[chosen]``, one of the same project built in each of
    ``variants``: two fields share a slot if they have the same color in every variant; the
    color of an effect that is switched off in one of the builds is in no slot. ``None`` if
    there is nothing to follow (one variant, or builds that differ in more than their colors).
    """
    if len(variants) < 2:
        return None
    columns = [color_uses(project) for project in builds]
    shape = [(use.kind, use.field) for use in columns[0]]
    if any([(use.kind, use.field) for use in column] != shape for column in columns[1:]):
        return None
    slots: dict[tuple[str, ...], ColorSlot] = {}
    for position, use in enumerate(columns[chosen]):
        across = [column[position] for column in columns]
        colors = tuple(found.color for found in across)
        if any(found.idle for found in across) or all(_transparent(color) for color in colors):
            continue
        slot = slots.get(colors)
        if slot is None:
            slot = slots[colors] = ColorSlot(colors=list(colors), current=colors[chosen])
        slot.uses.append(use.key)
    return Coloring(template=template, variants=list(variants), slots=list(slots.values()))


def apply_changes(project: Project, changes: Sequence[Change]) -> None:
    """Makes ``changes`` in ``project`` itself (previews, tests)."""
    for use, color in changes:
        menu = project.get_menu(use.menu_id)
        assert menu is not None
        target: object = menu
        if use.element_id:
            target = menu.get_element(use.element_id)
        *parents, last = use.field.split(".")
        for part in parents:
            target = getattr(target, part)
        setattr(target, last, color)
