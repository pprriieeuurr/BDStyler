"""Commands on several elements of a menu, for the editor of the computer and that of Android:
moving a selection as one block, copying and pasting it, aligning, distributing and nudging it.

Each function says where the elements go or makes the elements to add; only :func:`apply_rects`
changes a menu. The callers record the undo step (``bdstyler.gui.operations`` on the computer,
``bdstyler_android.editor`` on Android), so a selection behaves the same in both. Nothing here
knows Qt or the interface.
"""

from __future__ import annotations

import copy
from collections.abc import Collection, Mapping, Sequence

from ..models import (
    Button,
    Menu,
    MenuElement,
    Navigation,
    Project,
    Rect,
    label_after_resize,
    new_id,
)
from .alignment import AlignMode, Axis, aligned, distributed, enclosing
from .groups import fresh_group_ids, with_followers
from .title_names import show_current_names

#: Shift of a paste that would land exactly on elements already in place (a paste into the
#: menu that was copied from, several pastes in a row): one more step for each layer.
PASTE_STEP = 24


def selected(menu: Menu, element_ids: Collection[str]) -> list[MenuElement]:
    """The elements of ``menu`` designated by ``element_ids``, in stacking order."""
    wanted = set(element_ids)
    return [element for element in menu.elements if element.id in wanted]


def moved_together(
    elements: Sequence[MenuElement], offset: tuple[int, int], bounds: Rect
) -> list[Rect]:
    """The rectangles of ``elements`` once moved by ``offset`` as one block that stays inside
    ``bounds``.

    The box that holds them all is what the frame stops, as when the mouse drags a selection
    (``gui.menu_editor.drag.DragSession``): they all move by the same distance and keep their
    layout. Kept inside one by one, those that reach the edge would stop while the others go on,
    and the block would be crushed against the edge for good. Only an element that was outside
    the frame, or a block larger than the frame, is then brought back in on its own.

    An element is where its extent is: its rectangle, but the box it fills for a shape turned a
    quarter turn; a button whose label is apart from its picture covers that label too (its
    ``footprint``). The block is the box of what the elements cover, and an element brought back
    in on its own is kept inside by what it covers.
    """
    if not elements:
        return []
    box = enclosing(element.footprint() for element in elements)
    target = box.moved(*offset).clamped_into(bounds)
    shift = (target.x - box.x, target.y - box.y)
    return [element.kept_inside(element.rect.moved(*shift), bounds) for element in elements]


def copies_of(
    sources: Sequence[MenuElement], offset: tuple[int, int], bounds: Rect
) -> list[MenuElement]:
    """Copies of ``sources`` with new identifiers, moved by ``offset`` and kept in ``bounds``.

    The navigation of the copied buttons is remapped between copies; the links to buttons that
    are *not* copied are cleared so as not to create surprising cross links. The copies of the
    members of a group form a group of their own (:func:`fresh_group_ids`): a copy never joins
    the group of its original.
    """
    id_map = {source.id: new_id() for source in sources}
    rects = moved_together(sources, offset, bounds)
    copies: list[MenuElement] = []
    for source, rect in zip(sources, rects, strict=True):
        clone = copy.deepcopy(source)
        clone.id = id_map[source.id]
        clone.rect = rect
        if isinstance(clone, Button):
            old = clone.navigation
            clone.navigation = Navigation(
                up=id_map.get(old.up or ""),
                down=id_map.get(old.down or ""),
                left=id_map.get(old.left or ""),
                right=id_map.get(old.right or ""),
            )
        copies.append(clone)
    fresh_group_ids(copies)
    return copies


def pasted(
    project: Project,
    menu: Menu,
    elements: Sequence[MenuElement],
    named: Collection[str] = (),
) -> list[MenuElement]:
    """Copies of ``elements``, taken from any menu of any project, to add in the foreground of
    ``menu`` of ``project``.

    The pasted block keeps its layout and its place, unless one of its elements would land
    exactly on an element already there (the extent of one on that of the other): the block then
    moves by :data:`PASTE_STEP` pixels as many times as needed, without leaving the frame
    (against its edge, it stops where it can go no further). As for a duplication, the
    navigation between pasted buttons is kept and the links to other buttons are cleared. The
    actions keep their targets: a title or a menu that this project lacks is shown as not found.
    ``named``: those of ``elements`` that showed the name of their video, given its name of now.
    """
    if not elements:
        return []
    taken = {element.extent for element in menu.elements}

    def placed(shift: int) -> list[Rect]:
        return moved_together(elements, (shift, shift), menu.bounds)

    def on_another(rects: Sequence[Rect]) -> bool:
        pairs = zip(elements, rects, strict=True)
        return any(element.extent_of(rect) in taken for element, rect in pairs)

    shift, rects = 0, placed(0)
    while on_another(rects):
        further = placed(shift + PASTE_STEP)
        if further == rects:  # against the edge of the frame: no other place
            break
        shift, rects = shift + PASTE_STEP, further
    made = copies_of(elements, (shift, shift), menu.bounds)
    show_current_names(
        project,
        [clone for source, clone in zip(elements, made, strict=True) if source.id in named],
    )
    return made


def nudged_rects(menu: Menu, element_ids: Sequence[str], dx: int, dy: int) -> Mapping[str, Rect]:
    """The new rectangles of a move of ``element_ids`` by ``(dx, dy)``, as one block that does not
    leave the frame (:func:`moved_together`). The locked elements stay; the hidden members of the
    groups that move whole move with them (:func:`~bdstyler.core.groups.with_followers`).
    """
    moving: dict[str, MenuElement] = {}
    for element_id in element_ids:
        element = menu.get_element(element_id)
        if element is not None and not element.locked:
            moving[element_id] = element
    moved = moved_together(list(moving.values()), (dx, dy), menu.bounds)
    rects = dict(zip(moving, moved, strict=True))
    return with_followers(menu.elements, rects, menu.bounds)


def aligned_rects(menu: Menu, element_ids: Sequence[str], mode: AlignMode) -> dict[str, Rect]:
    """The new rectangles of the elements of ``element_ids`` that an alignment moves.

    Several elements align on the rectangle that encloses them all, a single one on the menu.
    Locked elements do not move but count in the enclosing rectangle: the others can be
    aligned on them. What is aligned is the extent of each element: for a shape turned a quarter
    turn, the box it fills.
    """
    elements = selected(menu, element_ids)
    if not elements:
        return {}
    reference = menu.bounds if len(elements) == 1 else enclosing(e.extent for e in elements)
    movable = {element.id: element for element in elements if not element.locked}
    extents = {element_id: element.extent for element_id, element in movable.items()}
    targets: Mapping[str, Rect] = aligned(extents, mode, reference)
    if targets:
        across = mode in ("left", "hcenter", "right")
        targets = _block_inside(movable, targets, across, menu.bounds)
    return {
        element_id: _put(movable[element_id], extent, menu.bounds)
        for element_id, extent in targets.items()
    }


def distributed_rects(menu: Menu, element_ids: Sequence[str], axis: Axis) -> dict[str, Rect]:
    """The new rectangles that leave equal gaps between at least three elements (none with fewer).

    The two outermost ones stay in place, locked ones do not move. The gaps are those between
    the extents of the elements, as for an alignment.
    """
    elements = selected(menu, element_ids)
    if len(elements) < 3:
        return {}
    placed = distributed({element.id: element.extent for element in elements}, axis)
    movable = {element.id: element for element in elements if not element.locked}
    targets: Mapping[str, Rect] = {key: placed[key] for key in movable}
    if targets:
        targets = _block_inside(movable, targets, axis == "horizontal", menu.bounds)
    return {
        element_id: _put(element, targets[element_id], menu.bounds)
        for element_id, element in movable.items()
    }


def apply_rects(menu: Menu, rects: Mapping[str, Rect]) -> None:
    """Gives the elements of ``menu`` the rectangles ``rects`` (KeyError for an unknown one). The
    label that a button has apart from its picture follows the size of its new rectangle
    (:func:`~bdstyler.models.button.label_after_resize`).
    """
    elements = {element.id: element for element in menu.elements}
    for element_id, rect in rects.items():
        element = elements[element_id]
        if element.rect == rect:
            continue
        if isinstance(element, Button) and element.label_rect is not None:
            element.label_rect = label_after_resize(element.rect, rect, element.label_rect)
        element.rect = rect


def _put(element: MenuElement, extent: Rect, bounds: Rect) -> Rect:
    """The rectangle of ``element`` once the box that places it has gone where ``extent`` is,
    kept inside ``bounds``: what an alignment, which works on extents, gives each element.
    """
    now = element.extent
    return element.kept_inside(element.rect.moved(extent.x - now.x, extent.y - now.y), bounds)


def _block_inside(
    elements: Mapping[str, MenuElement],
    targets: Mapping[str, Rect],
    across: bool,
    bounds: Rect,
) -> Mapping[str, Rect]:
    """``targets``, the new extents of some ``elements`` after an alignment or a distribution
    (``across``: along x, else along y), moved together along that axis as far as needed for what
    they cover to stay inside ``bounds``: a label apart from its picture goes beyond the extent
    of its button, and the elements stay aligned, or keep their gaps. Without such a label,
    ``targets`` as they are.
    """
    if not any(element.footprint() != element.extent for element in elements.values()):
        return targets
    covered = enclosing(
        elements[key].footprint(elements[key].rect_of(target)) for key, target in targets.items()
    )
    inside = covered.clamped_into(bounds)
    dx, dy = (inside.x - covered.x, 0) if across else (0, inside.y - covered.y)
    return {key: target.moved(dx, dy) for key, target in targets.items()}
