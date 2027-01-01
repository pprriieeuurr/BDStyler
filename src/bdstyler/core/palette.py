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

The pop-up menu of a title has colors as any menu, but no template draws it: a change of variant
only gives it the new color of the selected buttons (:func:`popup_accent`).

Everything here works on the model alone (no Qt): ``gui/operations.py`` turns the changes into
undoable commands.
"""

from __future__ import annotations

import copy
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import KW_ONLY, dataclass
from operator import attrgetter

from bdstyler.models import (
    RGBA,
    Button,
    Coloring,
    ColorSlot,
    Menu,
    Project,
    ShapeElement,
    TextElement,
    with_alpha,
)

__all__ = [
    "DARK_TEXT",
    "Change",
    "ColorUse",
    "PaletteColor",
    "apply_changes",
    "color_uses",
    "coloring_of_variants",
    "disc_color_uses",
    "palette_of",
    "popup_accent",
    "replace_colors",
    "replaced_coloring",
    "rgb_of",
    "text_on",
    "use_variant",
]

_STATES = ("normal", "selected", "activated")

#: The selected button of a pop-up menu where the menus of the disc give it no color, and the
#: fields that have this color.
_ACCENT = "#2563EBFF"
_ACCENTED = ("style.selected.fill", "style.activated.border_color")
#: The text of a button of a light color.
DARK_TEXT = "#0B1220FF"
#: A color would be lost on the bar of a pop-up menu if it was less opaque than the first (of 255),
#: or contrasted less than the second with the bar, which has the color of the dark text.
_SEEN, _STANDS_OUT = 0x99, 2.0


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


def _menu_uses(menu: Menu, *, popup: bool = False) -> Iterable[ColorUse]:
    def use(element_id: str, field: str, kind: str, color: str, shown: bool) -> ColorUse:
        return ColorUse(menu.id, element_id, field, kind, color, shown)

    def effect(
        element: TextElement | ShapeElement | Button,
        field: str,
        kind: str,
        on: bool,
        drawn: bool = True,
    ) -> ColorUse:
        """The color of an effect of ``element``, which counts only while the effect is ``on``;
        ``drawn``: whether the element draws what has the effect.
        """
        color: str = attrgetter(field)(element)
        shown = element.visible and drawn and on
        return ColorUse(menu.id, element.id, field, kind, color, shown, idle=not on)

    if not popup:  # behind a pop-up menu is the movie: its background is not drawn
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
            look, worded = element.style, bool(element.label)  # the three states share these
            outlined = look.text_outline_width > 0
            outline, shadow = "style.text_outline_color", "style.text_shadow_color"
            yield effect(element, outline, "button.text.outline", outlined, worded)
            yield effect(element, shadow, "button.text.shadow", look.text_shadow, worded)


def color_uses(project: Project) -> list[ColorUse]:
    """Every field of the menus that holds a color: transparent ones and those of effects that
    are switched off included. The pop-up menus of the titles come last, without a background.
    """
    return [use for menu, popup in _all_menus(project) for use in _menu_uses(menu, popup=popup)]


def disc_color_uses(project: Project) -> list[ColorUse]:
    """Those of the menus of the disc, which a template draws: it draws no pop-up menu."""
    return [use for menu in project.menus for use in _menu_uses(menu)]


def _all_menus(project: Project) -> list[tuple[Menu, bool]]:
    """The menus of the disc, then the pop-up menus of the titles (``True``)."""
    own = [(menu, False) for menu in project.menus]
    return own + [(title.popup, True) for title in project.titles if title.popup is not None]


def palette_of(project: Project) -> list[PaletteColor]:
    """The colors that the menus show, without their opacities: in the order in which they first
    appear, the background of the main menu first, the pop-up menus last.
    """
    main = project.main_menu()
    menus = sorted(_all_menus(project), key=lambda each: each[0] is not main)  # the others stay
    kinds: dict[str, dict[str, None]] = {}
    counts: dict[str, int] = {}
    for menu, popup in menus:
        for use in _menu_uses(menu, popup=popup):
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
    slot records it. The pop-up menus of the titles follow with the color of their selected
    buttons only (:func:`_follow_the_accent`).
    """
    if variant not in coloring.variants:
        raise KeyError(variant)
    index = coloring.variants.index(variant)
    recorded = {key: slot for slot in coloring.slots for key in slot.uses}
    changes: list[Change] = []
    for use in disc_color_uses(project):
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
    return changes + _follow_the_accent(project, changes), result


# --------------------------------------------------------------------------- #
# The accent of the pop-up menus
# --------------------------------------------------------------------------- #
def popup_accent(project: Project) -> str:
    """The color of the button selected in a pop-up menu: that of the main menu, if it stands out
    of the dark bar that such a menu is drawn on; opaque.
    """
    main = project.main_menu()
    button = main.default_button() if main is not None else None
    if button is not None:
        selected = button.style.selected
        borders = [selected.border_color] if selected.border_width else []
        for color in [selected.fill, *borders]:
            solid = with_alpha(color, 255)
            if RGBA.from_hex(color).a >= _SEEN and _contrast(solid, DARK_TEXT) >= _STANDS_OUT:
                return solid
    return _ACCENT


def text_on(color: str) -> str:
    """The color of a text that is read on ``color``, opaque: dark or white, the one that contrasts
    more with it (4.3 to 1 at the least, whatever the color).
    """
    return max("#FFFFFFFF", DARK_TEXT, key=lambda text: _contrast(text, color))


def _contrast(first: str, second: str) -> float:
    """Contrast ratio of two opaque colors (WCAG 2): 1 for the same one, 21 for black on white."""
    darker, lighter = sorted((_luminance(first), _luminance(second)))
    return (lighter + 0.05) / (darker + 0.05)


def _luminance(color: str) -> float:
    """Relative luminance of a color (WCAG 2): the light that it gives, from 0 to 1."""
    red, green, blue = (
        share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4
        for share in (value / 255 for value in RGBA.from_hex(color)[:3])
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _follow_the_accent(project: Project, changes: Sequence[Change]) -> list[Change]:
    """What ``changes``, made to the menus of the disc, change of the pop-up menus.

    No template draws a pop-up menu: its texts are read on a bar of its own, whatever the colors
    of the other menus. What it takes from them is the color of its selected buttons
    (:func:`popup_accent`): a button that still has it takes the new one, and its text goes from
    white to dark, or back, where the new color asks for it.
    """
    popups = [title.popup for title in project.titles if title.popup is not None]
    if not popups:
        return []
    after = copy.deepcopy(project)
    apply_changes(after, changes)
    old, new = popup_accent(project), popup_accent(after)
    if old == new:
        return []
    found: list[Change] = []
    for popup in popups:
        for use in _menu_uses(popup, popup=True):
            button = popup.get_button(use.element_id)
            if button is None or rgb_of(button.style.selected.fill) != rgb_of(old):
                continue
            color = use.color
            if use.field == "style.selected.text_color" and color == text_on(old):
                color = text_on(new)
            elif use.field in _ACCENTED and rgb_of(color) == rgb_of(old):
                color = _with_alpha_of(new, color)
            if color != use.color:
                found.append((use, color))
    return found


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
    columns = [disc_color_uses(project) for project in builds]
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
        menu = project.find_menu(use.menu_id)
        assert menu is not None
        target: object = menu
        if use.element_id:
            target = menu.get_element(use.element_id)
        *parents, last = use.field.split(".")
        for part in parents:
            target = getattr(target, part)
        setattr(target, last, color)
