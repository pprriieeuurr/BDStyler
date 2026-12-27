"""What the layers panel lists, as plain data: the rows, their names, and where a drop lands.

The panel (:mod:`bdstyler.gui.layers_panel`) shows the elements of a menu from the foreground to
the background, the members of a group under a row of their own. Everything it has to decide is
here, without a widget: the rows and their labels, the state of the eye and of the lock of a row
that stands for several elements, and the stacking order that a drop asks for.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from enum import Enum

from bdstyler.core.groups import group_of, groups_of
from bdstyler.i18n import tr
from bdstyler.models import (
    Button,
    ElementKind,
    ImageElement,
    Menu,
    MenuElement,
    ShapeElement,
    TextElement,
)

from .operations import SHAPE_LABELS

__all__ = [
    "LayerRow",
    "RowRef",
    "Toggle",
    "drop_order",
    "element_label",
    "element_row",
    "group_row",
    "kind_name",
    "layer_rows",
    "signature",
]


class Toggle(Enum):
    """The state of an eye or of a lock: of one element, or of a group whose members differ."""

    OFF = "off"
    ON = "on"
    MIXED = "mixed"

    @classmethod
    def of(cls, values: Sequence[bool]) -> Toggle:
        """``ON`` if all the values are true, ``OFF`` if none is, ``MIXED`` otherwise."""
        if all(values):
            return cls.ON
        return cls.MIXED if any(values) else cls.OFF


@dataclass(frozen=True, slots=True)
class RowRef:
    """Designates a row: an element, or the group of the elements that share ``id``."""

    id: str
    group: bool = False


@dataclass(frozen=True, slots=True)
class LayerRow:
    """A row of the panel. A group row has no ``kind`` and holds its members as ``children``."""

    ref: RowRef
    kind: ElementKind | None
    label: str
    #: Whether the element is shown, and locked (of a group: of its members).
    shown: Toggle
    locked: Toggle
    #: The group of a member row.
    group: str | None = None
    children: tuple[LayerRow, ...] = ()


def kind_name(kind: ElementKind) -> str:
    """ "Bouton", "Texte", "Image" or "Forme", in the language of the interface."""
    if kind is ElementKind.BUTTON:
        return tr("Bouton")
    if kind is ElementKind.TEXT:
        return tr("Texte")
    if kind is ElementKind.IMAGE:
        return tr("Image")
    return tr("Forme")


def _content(element: MenuElement) -> str:
    """What the element shows, which names it when it has no name of its own."""
    if isinstance(element, Button):
        text = element.label
    elif isinstance(element, TextElement):
        text = next((line for line in element.text.splitlines() if line.strip()), "")
    elif isinstance(element, ImageElement):
        text = element.path.name if element.path is not None else ""
    else:
        assert isinstance(element, ShapeElement)
        text = tr(SHAPE_LABELS[element.shape])
    return text.strip()


def element_label(element: MenuElement) -> str:
    """The name of the element; without one, :func:`unnamed_label`."""
    return element.name or unnamed_label(element)


def unnamed_label(element: MenuElement) -> str:
    """What an element without a name is called: what it shows (the text of a button, the file
    of an image, the kind of a shape), and as a last resort its kind.
    """
    return _content(element) or kind_name(element.KIND)


def element_row(element: MenuElement, group: str | None = None) -> LayerRow:
    """The row of one element (``group``: that of the group it is a member of)."""
    return LayerRow(
        RowRef(element.id),
        element.KIND,
        element_label(element),
        Toggle.ON if element.visible else Toggle.OFF,
        Toggle.ON if element.locked else Toggle.OFF,
        group,
    )


def group_row(group: str, members: Sequence[MenuElement]) -> LayerRow:
    """The row of a group over the rows of its ``members``, the foreground first."""
    children = tuple(element_row(member, group) for member in members)
    return LayerRow(
        RowRef(group, True),
        None,
        tr("Groupe ({count})").format(count=len(children)),
        Toggle.of([child.shown is Toggle.ON for child in children]),
        Toggle.of([child.locked is Toggle.ON for child in children]),
        children=children,
    )


def layer_rows(menu: Menu) -> list[LayerRow]:
    """The rows of the panel for ``menu``, the foreground first.

    A group (two members or more, :func:`bdstyler.core.groups.groups_of`) is one row, at the place
    of its topmost member, over the rows of all its members, the foreground first as well.
    """
    members = groups_of(menu.elements)
    membership = group_of(menu.elements)
    by_id = {element.id: element for element in menu.elements}
    rows: list[LayerRow] = []
    done: set[str] = set()
    for element in reversed(menu.elements):
        group = membership.get(element.id)
        if group is None:
            rows.append(element_row(element))
        elif group not in done:
            done.add(group)
            rows.append(group_row(group, [by_id[member] for member in reversed(members[group])]))
    return rows


def signature(rows: Sequence[LayerRow]) -> tuple[tuple[RowRef, tuple[RowRef, ...]], ...]:
    """The structure of the rows, without what they say: two lists with the same signature differ
    at most by labels and toggles, which the panel can update where they are.
    """
    return tuple((row.ref, tuple(child.ref for child in row.children)) for row in rows)


def drop_order(
    menu: Menu, moved: Sequence[RowRef], target: RowRef | None, below: bool
) -> list[str] | None:
    """The stacking order (the background first, as in ``menu.elements``) after dropping the rows
    ``moved`` above ``target`` in the panel, or below it when ``below``; ``None`` if the drop is
    refused. ``target`` ``None`` is the empty space under the last row: the background.

    A drop only reorders. The rows of loose elements and of whole groups go among themselves, the
    rows of the members of a group stay in it; a drop that would take an element out of its group
    or into another is refused, and so is one that mixes the two kinds of rows. The rows dropped
    keep their order. A group moves as one, whatever the rows chosen under it.
    """
    rows = layer_rows(menu)
    top = [row.ref for row in rows]
    children = {row.ref: [child.ref for child in row.children] for row in rows}
    parent = {child: row.ref for row in rows for child in children[row.ref]}
    if not moved or any(ref not in children and ref not in parent for ref in moved):
        return None
    lifted = {ref for ref in moved if ref not in parent}
    chosen = {ref for ref in moved if ref in parent and parent[ref] not in lifted}
    if lifted and chosen:
        return None  # a loose row and a member row: nothing that both could mean
    if lifted:
        anchor = _unit_target(target, below, parent, children)
        if anchor is None and target is not None:
            return None
        placed = _placed(top, lifted, anchor)
        if placed is None:
            return None
        front_first = [member for unit in placed for member in children[unit] or [unit]]
    else:
        owners = {parent[ref] for ref in chosen}
        if len(owners) != 1 or target is None or parent.get(target) not in owners:
            return None
        owner = next(iter(owners))
        placed = _placed(children[owner], chosen, (target, below))
        if placed is None:
            return None
        front_first = [
            member
            for unit in top
            for member in (placed if unit == owner else children[unit] or [unit])
        ]
    return [ref.id for ref in reversed(front_first)]


def _unit_target(
    target: RowRef | None,
    below: bool,
    parent: dict[RowRef, RowRef],
    children: dict[RowRef, list[RowRef]],
) -> tuple[RowRef, bool] | None:
    """Where a loose row or a group dropped lands among the rows of the first level, from the row
    it is dropped on: a row of the first level is that place; the row under the last member of a
    group is the place below the group; any other member row is no place.
    """
    if target is None:
        return None
    owner = parent.get(target)
    if owner is None:
        return target, below
    if below and children[owner][-1] == target:
        return owner, True
    return None


def _placed(
    units: Sequence[RowRef], wanted: Collection[RowRef], anchor: tuple[RowRef, bool] | None
) -> list[RowRef] | None:
    """``units`` with ``wanted`` (in their order) put above or below the unit of ``anchor``, at
    the end when it is ``None``; ``None`` if the anchor is one of them.
    """
    rest = [unit for unit in units if unit not in wanted]
    carried = [unit for unit in units if unit in wanted]
    if anchor is None:
        return [*rest, *carried]
    reference, below = anchor
    if reference not in rest:
        return None
    place = rest.index(reference) + (1 if below else 0)
    return [*rest[:place], *carried, *rest[place:]]
