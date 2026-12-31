"""High-level editing operations.

Simple functions (document + identifiers → undoable effect) used by the main window, the
scene and the panels. They depend on no widget, hence are testable as they are.
"""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Collection, Hashable, Mapping, Sequence
from pathlib import Path
from typing import Any

from PySide6.QtGui import QUndoCommand

from bdstyler.core.alignment import AlignMode, Axis, aligned, distributed, enclosing
from bdstyler.core.chapter_series import SeriesRemoval, plan_series_removal
from bdstyler.core.chapters import (
    ChapterError,
    auto_chapters,
    edit_chapter,
    insert_chapter,
    next_chapter_time,
    remove_chapters,
    validate_chapters,
)
from bdstyler.core.disc_choices import frame_rate_name, setting
from bdstyler.core.disc_start import main_menu_start, starts_disc, title_start
from bdstyler.core.group_resize import changed_fields
from bdstyler.core.groups import ReorderMode, fresh_group_ids, group_of, reordered, with_followers
from bdstyler.core.label_placement import Placement
from bdstyler.core.media_import import Analysis, chapters_for, new_title, refreshed_fields
from bdstyler.core.menu_copies import coloring_with_copy, copy_menu, copy_name
from bdstyler.core.menu_scaling import MenuChange, scaling_changes
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.palette import Change
from bdstyler.core.slideshow import (
    chapters_locked_text,
    new_slideshow_title,
    slideshow_fields,
)
from bdstyler.core.slots import (
    SlotRemoval,
    empty_slots,
    moments_following,
    plan_slot_removal,
    thumbnail_moments,
    video_fields,
)
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.templates import infer_coloring
from bdstyler.core.title_names import (
    buttons_showing_names,
    planned_names,
    show_current_names,
    shown_field,
)
from bdstyler.core.tracks import (
    moved,
    moved_at,
    relabeled_at,
    subtitle_file_track,
    toggled_at,
    with_audio_mode,
    with_default_at,
    with_enabled,
    with_forced_at,
    with_keep_styles_at,
    with_language,
    with_look_at,
    with_offset_at,
    without_at,
)
from bdstyler.core.video_format import FormatChange, plan_format_change
from bdstyler.i18n import tr, tr_noop, trn
from bdstyler.models import (
    AudioMode,
    Button,
    Chapter,
    Coloring,
    ElementKind,
    FontStyle,
    ImageElement,
    MediaInfo,
    Menu,
    MenuElement,
    MenuResolution,
    Navigation,
    Rect,
    ShapeElement,
    ShapeKind,
    Slideshow,
    SubtitleColor,
    SubtitleSize,
    TextElement,
    Title,
    VideoFormat,
    label_after_resize,
    new_id,
)

from .chapter_menu_ops import push_series_removal
from .commands import (
    AddElementCommand,
    AddMenuCommand,
    AddTitleCommand,
    RemoveElementsCommand,
    RemoveMenuCommand,
    RemoveTitleCommand,
    ReorderElementsCommand,
    ReorderMenusCommand,
    ResizeElementsCommand,
    SetFieldCommand,
    SetGuidesCommand,
    SetPlaceCommand,
    SetTitlePopupCommand,
    following_popups,
)
from .document import ProjectDocument

#: Name of each shape, for the menus and the properties (translated when displayed).
SHAPE_LABELS: Mapping[ShapeKind, str] = {
    ShapeKind.RECTANGLE: tr_noop("Rectangle"),
    ShapeKind.ELLIPSE: tr_noop("Ellipse"),
    ShapeKind.TRIANGLE: tr_noop("Triangle"),
    ShapeKind.DIAMOND: tr_noop("Losange"),
    ShapeKind.PENTAGON: tr_noop("Pentagone"),
    ShapeKind.HEXAGON: tr_noop("Hexagone"),
    ShapeKind.OCTAGON: tr_noop("Octogone"),
    ShapeKind.STAR: tr_noop("Étoile"),
    ShapeKind.HEART: tr_noop("Cœur"),
    ShapeKind.ARROW: tr_noop("Flèche"),
    ShapeKind.CHEVRON: tr_noop("Chevron"),
    ShapeKind.PARALLELOGRAM: tr_noop("Parallélogramme"),
    ShapeKind.CROSS: tr_noop("Croix"),
    ShapeKind.BANNER: tr_noop("Banderole"),
    ShapeKind.SPEECH_BUBBLE: tr_noop("Bulle de dialogue"),
}
#: The size of a new shape of each kind.
_SHAPE_SIZES: Mapping[ShapeKind, tuple[int, int]] = {
    ShapeKind.RECTANGLE: (360, 220),
    ShapeKind.ELLIPSE: (360, 220),
    ShapeKind.TRIANGLE: (300, 260),
    ShapeKind.DIAMOND: (280, 280),
    ShapeKind.PENTAGON: (280, 266),
    ShapeKind.HEXAGON: (320, 280),
    ShapeKind.OCTAGON: (280, 280),
    ShapeKind.STAR: (300, 286),
    ShapeKind.HEART: (300, 270),
    ShapeKind.ARROW: (360, 200),
    ShapeKind.CHEVRON: (240, 240),
    ShapeKind.PARALLELOGRAM: (360, 200),
    ShapeKind.CROSS: (260, 260),
    ShapeKind.BANNER: (560, 130),
    ShapeKind.SPEECH_BUBBLE: (420, 280),
}
#: The radius of the corners of a new shape, for those that have one.
_SHAPE_RADII = {ShapeKind.RECTANGLE: 16, ShapeKind.SPEECH_BUBBLE: 40}


# --------------------------------------------------------------------------- #
# Elements
# --------------------------------------------------------------------------- #
def _placed(size: tuple[int, int], center: tuple[float, float], bounds: Rect) -> Rect:
    width, height = size
    rect = Rect(round(center[0] - width / 2), round(center[1] - height / 2), width, height)
    return rect.clamped_into(bounds)


def new_element(
    kind: ElementKind,
    menu: Menu,
    center: tuple[float, float],
    *,
    image_path: Path | None = None,
    image_size: tuple[int, int] | None = None,
    shape: ShapeKind = ShapeKind.RECTANGLE,
) -> MenuElement:
    """Makes a default element, centered on ``center`` (menu coordinates)."""
    bounds = menu.bounds
    element: MenuElement
    if kind is ElementKind.TEXT:
        element = TextElement(
            text=tr("Texte"),
            font=FontStyle(size=56, bold=True),
            rect=_placed((640, 100), center, bounds),
        )
    elif kind is ElementKind.IMAGE:
        size = (480, 270)
        if image_size is not None:
            width, height = image_size
            scale = min(1.0, bounds.width / 2 / width, bounds.height / 2 / height)
            size = (max(1, round(width * scale)), max(1, round(height * scale)))
        element = ImageElement(path=image_path, rect=_placed(size, center, bounds))
    elif kind is ElementKind.SHAPE:
        element = ShapeElement(
            shape=shape,
            corner_radius=_SHAPE_RADII.get(shape, 0),
            rect=_placed(_SHAPE_SIZES[shape], center, bounds),
        )
    else:
        number = len(menu.buttons()) + 1
        element = Button(
            label=tr("Bouton {number}").format(number=number),
            rect=_placed((400, 90), center, bounds),
        )
    return element


def add_element(doc: ProjectDocument, menu_id: str, element: MenuElement) -> str:
    """Adds ``element`` in the foreground of the menu; returns its identifier."""
    doc.undo_stack.push(AddElementCommand(doc, menu_id, element, text=tr("Ajouter un élément")))
    return element.id


def delete_elements(doc: ProjectDocument, menu_id: str, element_ids: Sequence[str]) -> None:
    if element_ids:
        doc.undo_stack.push(RemoveElementsCommand(doc, menu_id, element_ids))


def _selected(menu: Menu, element_ids: Sequence[str]) -> list[MenuElement]:
    """The elements of ``menu`` designated by ``element_ids``, in stacking order."""
    wanted = set(element_ids)
    return [element for element in menu.elements if element.id in wanted]


def _moved_together(
    elements: Sequence[MenuElement], offset: tuple[int, int], bounds: Rect
) -> list[Rect]:
    """The rectangles of ``elements`` once moved by ``offset`` as one block that stays inside
    ``bounds``.

    The box that holds them all is what the frame stops, as when the mouse drags a selection
    (:class:`~.menu_editor.drag.DragSession`): they all move by the same distance and keep
    their layout. Kept inside one by one, those that reach the edge would stop while the others
    go on, and the block would be crushed against the edge for good. Only an element that was
    outside the frame, or a block larger than the frame, is then brought back in on its own.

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


def _copies(
    sources: Sequence[MenuElement], offset: tuple[int, int], bounds: Rect
) -> list[MenuElement]:
    """Copies of ``sources`` with new identifiers, moved by ``offset`` and kept in ``bounds``.

    The navigation of the copied buttons is remapped between copies; the links to buttons that
    are *not* copied are cleared so as not to create surprising cross links. The copies of the
    members of a group form a group of their own (:func:`fresh_group_ids`): a copy never joins
    the group of its original.
    """
    id_map = {source.id: new_id() for source in sources}
    rects = _moved_together(sources, offset, bounds)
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


def _add_all(
    doc: ProjectDocument, menu_id: str, elements: Sequence[MenuElement], text: str
) -> list[str]:
    """Adds ``elements`` in the foreground, in a single undo step; returns their identifiers."""
    with doc.macro(text):
        for element in elements:
            doc.undo_stack.push(AddElementCommand(doc, menu_id, element, text=text))
    return [element.id for element in elements]


def duplicate_elements(
    doc: ProjectDocument,
    menu_id: str,
    element_ids: Sequence[str],
    offset: tuple[int, int] = (24, 24),
) -> list[str]:
    """Duplicates elements (offset) and returns the new identifiers.

    The navigation of the copied buttons is remapped between copies; the links to buttons that
    are *not* duplicated are cleared so as not to create surprising cross links.
    """
    menu = doc.require_menu(menu_id)
    sources = _selected(menu, element_ids)
    if not sources:
        return []
    return _add_all(doc, menu_id, _copies(sources, offset, menu.bounds), tr("Dupliquer"))


#: Shift of a paste that would land exactly on elements already in place (a paste into the
#: menu that was copied from, several pastes in a row): one more step for each layer.
PASTE_STEP = 24


def paste_elements(
    doc: ProjectDocument,
    menu_id: str,
    elements: Sequence[MenuElement],
    named: Collection[str] = (),
) -> list[str]:
    """Adds copies of ``elements`` in the foreground of the menu; returns their identifiers.

    The pasted group keeps its layout and its place, unless one of its elements would land
    exactly on an element already there (the extent of one on that of the other): the group
    then moves by :data:`PASTE_STEP` pixels as many times as needed, without leaving the frame
    (against its edge, it stops where it can go no further). As for a duplication, the
    navigation between pasted buttons is kept and the links to other buttons are cleared. The
    actions keep their targets: a title or a menu that this project lacks is shown as not found.
    ``named``: those of ``elements`` that showed the name of their video, given its name of now.
    """
    if not elements:
        return []
    menu = doc.require_menu(menu_id)
    taken = {element.extent for element in menu.elements}

    def placed(shift: int) -> list[Rect]:
        return _moved_together(elements, (shift, shift), menu.bounds)

    def on_another(rects: Sequence[Rect]) -> bool:
        pasted = zip(elements, rects, strict=True)
        return any(element.extent_of(rect) in taken for element, rect in pasted)

    shift, rects = 0, placed(0)
    while on_another(rects):
        further = placed(shift + PASTE_STEP)
        if further == rects:  # against the edge of the frame: no other place
            break
        shift, rects = shift + PASTE_STEP, further
    copies = _copies(elements, (shift, shift), menu.bounds)
    show_current_names(
        doc.project,
        [clone for source, clone in zip(elements, copies, strict=True) if source.id in named],
    )
    return _add_all(doc, menu_id, copies, tr("Coller"))


def cut_elements(doc: ProjectDocument, menu_id: str, element_ids: Sequence[str]) -> None:
    """Deletes elements like :func:`delete_elements`, as a "Cut" undo step (the caller has
    already put them on the clipboard).
    """
    if element_ids:
        doc.undo_stack.push(RemoveElementsCommand(doc, menu_id, element_ids, text=tr("Couper")))


_REORDER_TEXT: Mapping[str, str] = {  # translated when displayed
    "front": tr_noop("Premier plan"),
    "back": tr_noop("Arrière-plan"),
    "forward": tr_noop("Avancer"),
    "backward": tr_noop("Reculer"),
}


def reorder_elements(
    doc: ProjectDocument, menu_id: str, element_ids: Sequence[str], mode: ReorderMode
) -> bool:
    """Changes the stacking order; returns ``False`` if nothing changes.

    A group moves as one (:func:`bdstyler.core.groups.reordered`).
    """
    menu = doc.require_menu(menu_id)
    current = [element.id for element in menu.elements]
    new_order = reordered(current, set(element_ids), mode, group_of(menu.elements))
    if new_order == current:
        return False
    doc.undo_stack.push(ReorderElementsCommand(doc, menu_id, new_order, tr(_REORDER_TEXT[mode])))
    return True


def set_geometries(
    doc: ProjectDocument,
    menu_id: str,
    rects: Mapping[str, Rect],
    *,
    text: str,
    mergeable: bool = False,
) -> int:
    """Applies new rectangles (a single undo step); returns the number of real changes. The label
    that a button has apart from its picture follows the size of its new rectangle
    (:func:`~bdstyler.models.button.label_after_resize`), in the same step.
    """
    changes = {
        element_id: rect
        for element_id, rect in rects.items()
        if doc.require_element(menu_id, element_id).rect != rect
    }
    if not changes:
        return 0

    def push(element_id: str, rect: Rect) -> None:
        element = doc.require_element(menu_id, element_id)
        if isinstance(element, Button) and element.label_rect is not None:
            label = label_after_resize(element.rect, rect, element.label_rect)
            command: QUndoCommand = SetPlaceCommand(
                doc, menu_id, element_id, rect, label, text, mergeable=mergeable
            )
        else:
            command = SetFieldCommand.for_element(
                doc, menu_id, element_id, "rect", rect, text, mergeable=mergeable
            )
        doc.undo_stack.push(command)

    if len(changes) == 1:
        ((element_id, rect),) = changes.items()
        push(element_id, rect)
    else:
        with doc.macro(text):
            for element_id, rect in changes.items():
                push(element_id, rect)
    return len(changes)


def resize_elements(
    doc: ProjectDocument,
    menu_id: str,
    elements: Sequence[MenuElement],
    *,
    text: str,
    session: object = None,
) -> int:
    """Gives the elements of a menu the boxes and lengths of ``elements``, copies of them that
    the resize of a block made (:mod:`bdstyler.core.group_resize`), as one undo step; returns the
    number of elements changed. The steps of one ``session`` merge into one.
    """
    changes: dict[tuple[str, str], Any] = {}
    for element in elements:
        now = doc.require_element(menu_id, element.id)
        for field, value in changed_fields(now, element).items():
            changes[element.id, field] = value
    if changes:
        command = ResizeElementsCommand(doc, menu_id, changes, text, session=session)
        doc.undo_stack.push(command)
    return len({element_id for element_id, _ in changes})


def place_labels(
    doc: ProjectDocument, menu_id: str, element_ids: Sequence[str], placement: Placement
) -> int:
    """Puts the label of the buttons of ``element_ids`` that show a video, the locked ones left
    alone, where ``placement`` says (:meth:`~bdstyler.core.label_placement.PlacementMemory.place`,
    with the memory of the document), in one undo step; returns the number of buttons changed.
    """
    menu = doc.require_menu(menu_id)
    text = tr("Texte dans le bouton") if placement == "inside" else tr("Placer le texte")
    commands: list[SetPlaceCommand] = []
    for element in _selected(menu, element_ids):
        if isinstance(element, Button) and element.thumbnail_title_id and not element.locked:
            rect, label = doc.placement_memory.place(menu_id, element, placement, menu.bounds)
            command = SetPlaceCommand(doc, menu_id, element.id, rect, label, text)
            if not command.changes_nothing:
                commands.append(command)
    if len(commands) == 1:
        doc.undo_stack.push(commands[0])
    elif commands:
        with doc.macro(text):
            for command in commands:
                doc.undo_stack.push(command)
    return len(commands)


def nudge_elements(
    doc: ProjectDocument, menu_id: str, element_ids: Sequence[str], dx: int, dy: int
) -> int:
    """Moves elements to the pixel, as one block that does not leave the frame
    (:func:`_moved_together`); consecutive arrows on the same element merge into a single undo
    step. The hidden members of the groups that move whole move with them
    (:func:`bdstyler.core.groups.with_followers`).
    """
    menu = doc.require_menu(menu_id)
    moving: dict[str, MenuElement] = {}
    for element_id in element_ids:
        element = menu.get_element(element_id)
        if element is not None and not element.locked:
            moving[element_id] = element
    moved = _moved_together(list(moving.values()), (dx, dy), menu.bounds)
    rects = with_followers(menu.elements, dict(zip(moving, moved, strict=True)), menu.bounds)
    return set_geometries(doc, menu_id, rects, text=tr("Déplacer"), mergeable=True)


#: Name of each alignment, for the actions and the undo steps (translated when displayed).
ALIGN_LABELS: Mapping[AlignMode, str] = {
    "left": tr_noop("Aligner à gauche"),
    "hcenter": tr_noop("Centrer horizontalement"),
    "right": tr_noop("Aligner à droite"),
    "top": tr_noop("Aligner en haut"),
    "vcenter": tr_noop("Centrer verticalement"),
    "bottom": tr_noop("Aligner en bas"),
}
DISTRIBUTE_LABELS: Mapping[Axis, str] = {
    "horizontal": tr_noop("Répartir horizontalement"),
    "vertical": tr_noop("Répartir verticalement"),
}


def align_elements(
    doc: ProjectDocument, menu_id: str, element_ids: Sequence[str], mode: AlignMode
) -> int:
    """Aligns elements in a single undo step; returns the number of elements moved.

    Several elements align on the rectangle that encloses them all, a single one on the menu.
    Locked elements do not move but count in the enclosing rectangle: the others can be
    aligned on them. What is aligned is the extent of each element: for a shape turned a quarter
    turn, the box it fills.
    """
    menu = doc.require_menu(menu_id)
    elements = _selected(menu, element_ids)
    if not elements:
        return 0
    reference = menu.bounds if len(elements) == 1 else enclosing(e.extent for e in elements)
    movable = {element.id: element for element in elements if not element.locked}
    extents = {element_id: element.extent for element_id, element in movable.items()}
    targets: Mapping[str, Rect] = aligned(extents, mode, reference)
    if targets:
        across = mode in ("left", "hcenter", "right")
        targets = _block_inside(movable, targets, across, menu.bounds)
    rects = {
        element_id: _put(movable[element_id], extent, menu.bounds)
        for element_id, extent in targets.items()
    }
    return set_geometries(doc, menu_id, rects, text=tr(ALIGN_LABELS[mode]))


def distribute_elements(
    doc: ProjectDocument, menu_id: str, element_ids: Sequence[str], axis: Axis
) -> int:
    """Leaves equal gaps between at least three elements, in a single undo step; returns the
    number of elements moved. The two outermost ones stay in place, locked ones do not move.
    The gaps are those between the extents of the elements, as for an alignment.
    """
    menu = doc.require_menu(menu_id)
    elements = _selected(menu, element_ids)
    if len(elements) < 3:
        return 0
    placed = distributed({element.id: element.extent for element in elements}, axis)
    movable = {element.id: element for element in elements if not element.locked}
    targets: Mapping[str, Rect] = {key: placed[key] for key in movable}
    if targets:
        targets = _block_inside(movable, targets, axis == "horizontal", menu.bounds)
    rects = {
        element_id: _put(element, targets[element_id], menu.bounds)
        for element_id, element in movable.items()
    }
    return set_geometries(doc, menu_id, rects, text=tr(DISTRIBUTE_LABELS[axis]))


def apply_auto_navigation(doc: ProjectDocument, menu_id: str) -> int:
    """Recomputes the navigation of all the buttons; returns the number of modified buttons."""
    menu = doc.require_menu(menu_id)
    buttons = menu.buttons()
    proposed = auto_navigation(buttons)
    changed = [button for button in buttons if proposed[button.id] != button.navigation]
    if not changed:
        return 0
    text = tr("Navigation automatique")
    with doc.macro(text):
        for button in changed:
            doc.undo_stack.push(
                SetFieldCommand.for_element(
                    doc, menu_id, button.id, "navigation", proposed[button.id], text
                )
            )
    return len(changed)


def set_default_button(doc: ProjectDocument, menu_id: str, button_id: str | None) -> None:
    """Nothing is recorded if the menu already starts on that button."""
    command = SetFieldCommand.for_menu(
        doc, menu_id, "default_button_id", button_id, tr("Bouton par défaut"), mergeable=False
    )
    if not command.changes_nothing:
        doc.undo_stack.push(command)


def recolor(doc: ProjectDocument, changes: Sequence[Change], coloring: Coloring | None) -> int:
    """Gives fields of the menus other colors (see :mod:`bdstyler.core.palette`) and records how
    they follow the variants of the template, in one undo step; returns the number of fields
    changed. Nothing is recorded if nothing changes.
    """
    keep = coloring == doc.project.coloring
    if not changes and keep:
        return 0
    text = tr("Changer les couleurs")
    with doc.macro(text):
        for use, color in changes:
            command = (
                SetFieldCommand.for_element(
                    doc, use.menu_id, use.element_id, use.field, color, text
                )
                if use.element_id
                else SetFieldCommand.for_menu(doc, use.menu_id, use.field, color, text)
            )
            doc.undo_stack.push(command)
        if not keep:
            doc.undo_stack.push(SetFieldCommand.for_project(doc, "coloring", coloring, text))
    return len(changes)


def _push_menu_changes(
    doc: ProjectDocument, menu_id: str, changes: Sequence[MenuChange], text: str
) -> None:
    """One command for each change, in the order given (the order of
    :func:`~bdstyler.core.menu_scaling.scaling_changes` keeps every element inside the plane at
    every step); to be called inside a macro.
    """
    for change in changes:
        if change.element_id:
            doc.undo_stack.push(
                SetFieldCommand.for_element(
                    doc, menu_id, change.element_id, change.field, change.value, text
                )
            )
        elif change.field == "guides":  # the rulers follow, nothing else of the menu is told
            doc.undo_stack.push(SetGuidesCommand(doc, menu_id, change.value, text))
        else:
            doc.undo_stack.push(
                SetFieldCommand.for_menu(doc, menu_id, change.field, change.value, text)
            )


def set_video_format(doc: ProjectDocument, video_format: VideoFormat) -> FormatChange | None:
    """Changes the video format of the disc, in one undo step: the format, the frame rate that a
    disc of this format can have (the nearest one, see
    :func:`~bdstyler.core.video_format.nearest_rate`) and every menu of the other size, converted
    with all that it holds (:mod:`bdstyler.core.menu_scaling`). Returns what was changed, or
    ``None`` (nothing is recorded) if the disc already has that format.
    """
    change = plan_format_change(doc.project, video_format)
    if change.empty:
        return None
    text = setting("video_format").heading
    with doc.macro(text), following_popups(doc):
        doc.undo_stack.push(
            SetFieldCommand.for_project(doc, "disc.video_format", video_format, text)
        )
        if change.frame_rate is not None:
            doc.undo_stack.push(
                SetFieldCommand.for_project(doc, "disc.frame_rate", change.frame_rate, text)
            )
        for conversion in change.conversions:
            _push_menu_changes(doc, conversion.menu_id, conversion.changes, text)
    return change


def describe_format_change(change: FormatChange) -> str:
    """What changing the video format did, in a sentence for the status bar."""
    assert change.video_format is not None
    width, height = change.video_format.size
    parts = [tr("Disque en {width} × {height}").format(width=width, height=height)]
    converted = len(change.conversions)
    if converted:
        parts.append(
            trn("{count} menu converti", "{count} menus convertis", converted).format(
                count=converted
            )
        )
    if change.frame_rate is not None:
        parts.append(tr("cadence {rate}").format(rate=frame_rate_name(change.frame_rate)))
    return ", ".join(parts) + "."


def convert_menu(doc: ProjectDocument, menu_id: str) -> bool:
    """Takes a menu to the size of the disc, with its elements, in one undo step. Returns
    whether anything changed (``False``: the menu already has the size of the disc).
    """
    menu = doc.require_menu(menu_id)
    changes = scaling_changes(menu, doc.project.disc.menu_resolution)
    if not changes:
        return False
    text = tr("Convertir au format du disque")
    with doc.macro(text):
        _push_menu_changes(doc, menu_id, changes, text)
    return True


# --------------------------------------------------------------------------- #
# Menus and titles
# --------------------------------------------------------------------------- #
def add_menu(doc: ProjectDocument, name: str | None = None) -> str:
    """Creates an empty menu (default resolution of the disc) and returns its identifier."""
    resolution: MenuResolution = doc.project.disc.menu_resolution
    label = name or tr("Menu {number}").format(number=len(doc.project.menus) + 1)
    menu = Menu(name=label, resolution=resolution)
    doc.undo_stack.push(AddMenuCommand(doc, menu))
    return menu.id


def duplicate_menu(doc: ProjectDocument, menu_id: str) -> str:
    """Puts a copy of the menu right after it (:mod:`bdstyler.core.menu_copies`), in one undo
    step; returns its identifier. The main menu stays the one it was.
    """
    project = doc.project
    source = doc.require_menu(menu_id)
    names = [menu.name for menu in project.menus]
    clone, ids = copy_menu(source, copy_name(source.name, names))
    coloring = project.coloring or infer_coloring(project)  # found while the menus are as before
    if coloring is not None:
        coloring = coloring_with_copy(coloring, ids)
    text = tr("Dupliquer le menu")
    with doc.macro(text):
        _before_the_menus_change(doc, coloring, text)
        doc.undo_stack.push(AddMenuCommand(doc, clone, project.menus.index(source) + 1))
    return clone.id


def move_menu(doc: ProjectDocument, menu_id: str, index: int) -> bool:
    """Puts the menu at the place ``index`` of the list of menus (clamped to it), in one undo
    step. Returns whether anything changed (``False``: the menu is there already). The main menu
    stays the one it was, and no button leads anywhere else.
    """
    project = doc.project
    menu = doc.require_menu(menu_id)
    order = [other.id for other in project.menus]
    old = order.index(menu.id)
    index = max(0, min(index, len(order) - 1))
    if index == old:
        return False
    order.insert(index, order.pop(old))
    coloring = project.coloring or infer_coloring(project)  # found while the menus are as before
    text = tr("Déplacer le menu")
    with doc.macro(text):
        _before_the_menus_change(doc, coloring, text)
        doc.undo_stack.push(ReorderMenusCommand(doc, order, text))
    return True


def _before_the_menus_change(doc: ProjectDocument, coloring: Coloring | None, text: str) -> None:
    """Pushes, in the undo step of a change of the list of menus, what keeps the disc and its
    colors as they are. The main menu is named: while none is (or the one named is gone), it is
    the first of the list, and a copy or another order would make another menu the main one.
    ``coloring``, what the project records after the change, is recorded now (``None``: nothing
    to record): a coloring that was only found again
    (:func:`~bdstyler.core.templates.infer_coloring`) cannot be found once the menus have changed.
    """
    main = doc.project.main_menu()
    if main is not None and doc.project.top_menu_id != main.id:
        doc.undo_stack.push(SetFieldCommand.for_project(doc, "top_menu_id", main.id, text))
    if coloring is not None:
        command = SetFieldCommand.for_project(doc, "coloring", coloring, text)
        if not command.changes_nothing:
            doc.undo_stack.push(command)


def delete_menu(doc: ProjectDocument, menu_id: str) -> None:
    """Removes a menu of the disc, or takes the pop-up menu of a title away from it."""
    owner = doc.project.popup_owner(menu_id)
    if owner is not None:
        remove_popup(doc, owner.id)
    else:
        doc.undo_stack.push(RemoveMenuCommand(doc, menu_id))


def add_popup(doc: ProjectDocument, title_id: str) -> str:
    """Gives the title the standard pop-up menu, made from its tracks and chapters as they are
    now (:mod:`bdstyler.core.standard_popup`); it takes the place of the one that the title has.
    One undo step; returns the identifier of the menu.
    """
    title = doc.require_title(title_id)
    text = tr("Créer le menu pop-up") if title.popup is None else tr("Refaire le menu pop-up")
    popup = standard_popup(doc.project, title)
    doc.undo_stack.push(SetTitlePopupCommand(doc, title_id, popup, text))
    return popup.id


def remove_popup(doc: ProjectDocument, title_id: str) -> None:
    """Takes its pop-up menu away from the title, in one undo step (none if it has none)."""
    if doc.require_title(title_id).popup is not None:
        text = tr("Retirer le menu pop-up")
        doc.undo_stack.push(SetTitlePopupCommand(doc, title_id, None, text))


def add_title(doc: ProjectDocument, path: Path, analysis: Analysis | None = None) -> str:
    """Adds a title from a video file, enriched with its analysis if it succeeded
    (media, tracks, chapters of the file: see :func:`bdstyler.core.media_import.new_title`).
    """
    title = new_title(path, analysis)
    doc.undo_stack.push(AddTitleCommand(doc, title))
    return title.id


def add_slideshow(doc: ProjectDocument, photos: Sequence[Path], name: str = "") -> str:
    """Adds a title that shows ``photos``, in this order (see :mod:`bdstyler.core.slideshow`);
    returns its identifier.
    """
    command = AddTitleCommand(doc, new_slideshow_title(photos, name))
    command.setText(tr("Ajouter un diaporama"))
    doc.undo_stack.push(command)
    return command.title_id


def set_slideshow(doc: ProjectDocument, title_id: str, show: Slideshow, text: str = "") -> None:
    """Gives the title the slideshow ``show`` (its photos, durations, transition, fit, music): its
    chapters follow the photos, and the pictures of the buttons their chapters, in one undo step. A
    title that played a video plays the photos instead
    (:func:`~bdstyler.core.slideshow.slideshow_fields`). Nothing if the title has this slideshow
    already. ``show`` is a new object, not the one of the title changed in place: undo gives that
    one back.
    """
    title = doc.require_title(title_id)
    if title.slideshow == show:
        return
    text = text or tr("Modifier le diaporama")
    fields = slideshow_fields(title, show)
    moments = moments_following(doc.project, title, fields)
    with doc.macro(text), following_popups(doc):
        _push_moments(doc, moments, text)
        for field, value in fields.items():
            doc.undo_stack.push(SetFieldCommand.for_title(doc, title_id, field, value, text))


def apply_analysis(doc: ProjectDocument, title_id: str, info: MediaInfo) -> list[str]:
    """Updates a title after a new analysis, in a single undo step; returns the changed fields
    (the user's choices that are still valid are kept).
    """
    title = doc.require_title(title_id)
    fields = refreshed_fields(title, info)
    moments = moments_following(doc.project, title, fields)
    with doc.macro(tr("Analyser le titre")), following_popups(doc):
        _push_moments(doc, moments, tr("Analyser le titre"))
        for field, value in fields.items():
            doc.undo_stack.push(
                SetFieldCommand.for_title(doc, title_id, field, value, tr("Analyser le titre"))
            )
    return list(fields)


def delete_title(doc: ProjectDocument, title_id: str) -> None:
    """Removes the title, in one undo step. Its chapter pages go with it when they are part of a
    series (the disc's menu, :mod:`bdstyler.core.chapter_series`): the pages of the titles before
    and after are joined, and the main menu and the start of the disc move to menus that stay.
    Other chapter pages stay, with buttons that lead nowhere.
    """
    removal = plan_series_removal(doc.project, {title_id})
    if not removal.pages:
        doc.undo_stack.push(RemoveTitleCommand(doc, title_id))
        return
    text = tr("Supprimer le titre")
    with doc.macro(text), following_popups(doc):
        push_series_removal(doc, removal, text)
        doc.undo_stack.push(RemoveTitleCommand(doc, title_id))
        for menu_id in removal.pages:
            doc.undo_stack.push(RemoveMenuCommand(doc, menu_id))


def set_disc_start(doc: ProjectDocument, title_id: str, on: bool) -> None:
    """The disc starts by playing this title (``on``, which takes the start from the title or the
    menu that had it), or on its main menu again: one undo step, or none if nothing changes. A
    start that is not this title's (a menu, another title) is not its to take back.
    """
    if on:
        start = title_start(title_id)
    elif starts_disc(doc.project, title_id):
        start = main_menu_start()
    else:
        return
    command = SetFieldCommand.for_project(doc, "first_play", start, tr("Lancement du disque"))
    if not command.changes_nothing:
        doc.undo_stack.push(command)


# --------------------------------------------------------------------------- #
# Texts that show the name of a video: see bdstyler.core.title_names
# --------------------------------------------------------------------------- #
def show_name_of(doc: ProjectDocument, menu_id: str, element_id: str, title_id: str | None) -> None:
    """The text, or the label of the button, shows the name of the title and follows it from now
    on (``None``: it keeps its text and follows none), in one undo step.
    """
    element = doc.require_element(menu_id, element_id)
    field = shown_field(element)
    name = None if title_id is None else doc.require_title(title_id).name
    text = tr("Nom de la vidéo")
    with doc.macro(text):
        if name is not None and name != getattr(element, field):
            doc.undo_stack.push(
                SetFieldCommand.for_element(doc, menu_id, element_id, field, name, text)
            )
        doc.undo_stack.push(
            SetFieldCommand.for_element(doc, menu_id, element_id, "name_title_id", title_id, text)
        )


def name_videos(doc: ProjectDocument, names: Sequence[str]) -> int:
    """Gives the videos the names of a list, in their order: the texts that show them follow, and
    so do, from now on, the buttons that bore the old names. One undo step, or none if no name
    changes. Returns how many videos were renamed.
    """
    planned = planned_names(doc.project, names)
    if not planned:
        return 0
    bearing = list(buttons_showing_names(doc.project, {title.id for title, _name in planned}))
    text = tr("Nommer les vidéos")
    with doc.macro(text), following_popups(doc):
        for menu, button, title in bearing:
            doc.undo_stack.push(
                SetFieldCommand.for_element(
                    doc, menu.id, button.id, "name_title_id", title.id, text
                )
            )
        for title, name in planned:
            doc.undo_stack.push(SetFieldCommand.for_title(doc, title.id, "name", name, text))
    return len(planned)


# --------------------------------------------------------------------------- #
# Video slots (templates): see bdstyler.core.slots
# --------------------------------------------------------------------------- #
def assign_video(doc: ProjectDocument, title_id: str, analysis: Analysis) -> None:
    """Gives the title the analyzed video, in one undo step: its name, its end of playback and
    the buttons that lead to it stay; tracks and chapters follow the video
    (:func:`bdstyler.core.slots.video_fields`).
    """
    title = doc.require_title(title_id)
    fields = video_fields(doc.project, title, analysis)
    moments = thumbnail_moments(doc.project, title, fields)
    text = tr("Choisir la vidéo")
    with doc.macro(text), following_popups(doc):
        _push_moments(doc, moments, text)
        for field, value in fields.items():
            doc.undo_stack.push(SetFieldCommand.for_title(doc, title_id, field, value, text))


def add_videos(doc: ProjectDocument, analyses: Sequence[Analysis]) -> tuple[list[str], list[str]]:
    """The videos fill the free slots first, in the order of the project, then become new
    titles; one undo step. Returns the identifiers of the filled slots and of the added titles.
    """
    free = [title.id for title in empty_slots(doc.project)]
    filled: list[str] = []
    added: list[str] = []
    with doc.macro(tr("Ajouter des vidéos")), following_popups(doc):
        for analysis in analyses:
            if len(filled) < len(free):
                slot = free[len(filled)]
                assign_video(doc, slot, analysis)
                filled.append(slot)
            else:
                added.append(add_title(doc, analysis.path, analysis))
    return filled, added


def remove_empty_slots(doc: ProjectDocument) -> SlotRemoval:
    """Removes the titles without a video and the buttons that lead to them, in one undo step.

    The titles that went on to a removed one go on to what followed it, the disc starts on the
    main menu if it started a removed title, the menus left with nothing but buttons to other menus
    go with the buttons that showed them (those that also choose a track show the main menu
    instead), and the navigation of the menus that lost buttons is computed again from their layout.
    Returns what was removed (nothing if no empty slot).
    """
    removal = plan_slot_removal(doc.project, relink_series=True)
    if not removal.titles:
        return removal
    text = tr("Retirer les emplacements vides")
    with doc.macro(text), following_popups(doc):
        push_series_removal(
            doc,
            SeriesRemoval(edits=tuple(removal.relinks), top_menu_id=removal.top_menu_id),
            text,
        )
        for menu_id, button_ids in removal.buttons.items():
            doc.undo_stack.push(RemoveElementsCommand(doc, menu_id, button_ids, text))
        for menu_id, button_id in removal.thumbnails:
            doc.undo_stack.push(
                SetFieldCommand.for_element(
                    doc, menu_id, button_id, "thumbnail_title_id", None, text
                )
            )
        for (menu_id, button_id), actions in removal.actions.items():
            doc.undo_stack.push(
                SetFieldCommand.for_element(doc, menu_id, button_id, "actions", actions, text)
            )
        for title_id, action in removal.end_actions.items():
            doc.undo_stack.push(
                SetFieldCommand.for_title(doc, title_id, "end_action", action, text)
            )
        if removal.first_play is not None:
            doc.undo_stack.push(
                SetFieldCommand.for_project(doc, "first_play", removal.first_play, text)
            )
        for title_id in removal.titles:
            doc.undo_stack.push(RemoveTitleCommand(doc, title_id))
        for menu_id in removal.menus:
            doc.undo_stack.push(RemoveMenuCommand(doc, menu_id))
        for menu_id in removal.buttons:
            apply_auto_navigation(doc, menu_id)
            menu = doc.require_menu(menu_id)
            buttons = menu.buttons()
            if menu.default_button() is None and buttons:
                set_default_button(doc, menu_id, buttons[0].id)
    return removal


# --------------------------------------------------------------------------- #
# Titles: chapters and tracks (one undo step each; ValueError if impossible)
# --------------------------------------------------------------------------- #
def _push_title(
    doc: ProjectDocument,
    title_id: str,
    field: str,
    value: Any,
    text: str,
    *,
    mergeable: bool = False,
    merge_key: Hashable = None,
) -> None:
    command = SetFieldCommand.for_title(
        doc, title_id, field, value, text, mergeable=mergeable, merge_key=merge_key
    )
    moments = (
        moments_following(doc.project, doc.require_title(title_id), {field: value})
        if field == "chapters"
        else []
    )
    if not moments:
        doc.undo_stack.push(command)
        return
    with doc.macro(text):
        _push_moments(doc, moments, text)
        doc.undo_stack.push(command)


def _push_moments(doc: ProjectDocument, moments: Sequence[tuple[str, str, int]], text: str) -> None:
    """Gives the buttons the moments of their pictures (:mod:`bdstyler.core.slots`)."""
    for menu_id, button_id, time in moments:
        doc.undo_stack.push(
            SetFieldCommand.for_element(doc, menu_id, button_id, "thumbnail_time_ms", time, text)
        )


def _duration(title: Title) -> int | None:
    """Known duration of the video (after analysis), otherwise ``None``."""
    return title.duration_ms or None


def _editable_chapters(doc: ProjectDocument, title_id: str) -> Title:
    """The title, for a change of its chapters: :class:`ChapterError` for a slideshow, whose
    chapters follow its photos.
    """
    title = doc.require_title(title_id)
    if title.slideshow is not None:
        raise ChapterError(chapters_locked_text())
    return title


def add_chapter(
    doc: ProjectDocument, title_id: str, time_ms: int | None = None, name: str = ""
) -> int:
    """Adds a chapter (at ``time_ms``, or after the last one); returns its position."""
    title = _editable_chapters(doc, title_id)
    duration = _duration(title)
    when = next_chapter_time(title.chapters, duration) if time_ms is None else time_ms
    chapters, index = insert_chapter(title.chapters, when, name, duration_ms=duration)
    _push_title(doc, title_id, "chapters", chapters, tr("Ajouter un chapitre"))
    return index


def update_chapter(
    doc: ProjectDocument,
    title_id: str,
    index: int,
    *,
    time_ms: int | None = None,
    name: str | None = None,
) -> int:
    """Changes chapter ``index`` (chronological order); returns its new position. Of a
    slideshow, only the name can change: it is that of the photo.
    """
    title = doc.require_title(title_id)
    if title.slideshow is not None:
        return _name_slide(doc, title, index, time_ms, name)
    chapters, position = edit_chapter(
        title.chapters, index, time_ms=time_ms, name=name, duration_ms=_duration(title)
    )
    if chapters != sorted(title.chapters, key=lambda chapter: chapter.time_ms):
        _push_title(doc, title_id, "chapters", chapters, tr("Modifier un chapitre"))
    return position


def _name_slide(
    doc: ProjectDocument, title: Title, index: int, time_ms: int | None, name: str | None
) -> int:
    """:func:`update_chapter` of a slideshow: chapter ``index`` is photo ``index``."""
    show = title.slideshow
    assert show is not None
    chapters = title.sorted_chapters()
    if not 0 <= index < min(len(show.slides), len(chapters)):
        raise ChapterError(chapters_locked_text())
    if time_ms is not None and time_ms != chapters[index].time_ms:
        raise ChapterError(chapters_locked_text())
    if name is not None and name != chapters[index].name:
        slides = list(show.slides)
        slides[index] = dataclasses.replace(slides[index], name=name.strip())
        set_slideshow(
            doc, title.id, dataclasses.replace(show, slides=slides), tr("Modifier un chapitre")
        )
    return index


def delete_chapters(doc: ProjectDocument, title_id: str, indices: Sequence[int]) -> None:
    if indices:
        chapters = remove_chapters(_editable_chapters(doc, title_id).chapters, indices)
        _push_title(doc, title_id, "chapters", chapters, tr("Supprimer des chapitres"))


def auto_chapter_title(doc: ProjectDocument, title_id: str, every_minutes: float) -> int:
    """Replaces the chapters with one every ``every_minutes`` minutes; returns their number."""
    duration = _duration(_editable_chapters(doc, title_id))
    if duration is None:
        raise ChapterError(
            tr("Durée inconnue : analysez la vidéo avant le chapitrage automatique.")
        )
    chapters = auto_chapters(duration, every_minutes)
    _push_title(doc, title_id, "chapters", chapters, tr("Chapitrage automatique"))
    return len(chapters)


def import_source_chapters(doc: ProjectDocument, title_id: str) -> int:
    """Replaces the chapters with those of the video file; returns their number."""
    title = _editable_chapters(doc, title_id)
    if title.media is None or not title.media.chapters:
        raise ChapterError(tr("Le fichier vidéo ne contient aucun chapitre."))
    chapters = chapters_for(title.media)
    _push_title(doc, title_id, "chapters", chapters, tr("Reprendre les chapitres du fichier"))
    return len(chapters)


def detect_chapter_title(doc: ProjectDocument, title_id: str, chapters: Sequence[Chapter]) -> int:
    """Replaces the chapters with those that a detection found; returns their number.

    The search itself (an ffmpeg pass over the whole video) runs before, in a background task,
    so that the document stays the only thing that changes the project. ``ChapterError`` (and
    nothing pushed) if the duration is unknown, if an instant is out of the video or repeated,
    or if nothing but the first chapter was found. A result equal to the current list pushes
    nothing.
    """
    title = _editable_chapters(doc, title_id)
    duration = _duration(title)
    if duration is None:
        raise ChapterError(
            tr("Durée inconnue : analysez la vidéo avant la détection des chapitres.")
        )
    checked = validate_chapters(chapters, duration)
    if len(checked) < 2:
        raise ChapterError(
            tr(
                "Aucune coupure trouvée : les chapitres n'ont pas changé. Essayez une autre "
                "méthode, une sensibilité plus haute ou un écart plus court."
            )
        )
    if checked != title.sorted_chapters():
        _push_title(doc, title_id, "chapters", checked, tr("Détection des chapitres"))
    return len(checked)


def set_audio_track_enabled(
    doc: ProjectDocument, title_id: str, stream_index: int, enabled: bool
) -> None:
    tracks = with_enabled(doc.require_title(title_id).audio_tracks, stream_index, enabled)
    _push_title(doc, title_id, "audio_tracks", tracks, tr("Choisir les pistes audio"))


def move_audio_track(doc: ProjectDocument, title_id: str, stream_index: int, delta: int) -> None:
    current = doc.require_title(title_id).audio_tracks
    tracks = moved(current, stream_index, delta)
    if tracks != current:
        _push_title(doc, title_id, "audio_tracks", tracks, tr("Réordonner les pistes audio"))


def set_audio_track_language(
    doc: ProjectDocument, title_id: str, stream_index: int, language: str
) -> None:
    current = doc.require_title(title_id).audio_tracks
    tracks = with_language(current, stream_index, language)
    if tracks != current:
        _push_title(doc, title_id, "audio_tracks", tracks, tr("Langue de la piste audio"))


def set_audio_track_mode(
    doc: ProjectDocument, title_id: str, stream_index: int, mode: AudioMode
) -> None:
    """What the disc does with the sound of a track: converted to AC-3 unless it already is, or
    kept as the file has it (EXPERIMENTAL). ``KeyError`` for a stream that the title does not
    list, ``ValueError`` for a ``mode`` that is not one; nothing is pushed then. A sound that
    cannot be kept is not refused here: the plan converts it and says why.
    """
    current = doc.require_title(title_id).audio_tracks
    tracks = with_audio_mode(current, stream_index, AudioMode(mode))
    if tracks != current:
        _push_title(doc, title_id, "audio_tracks", tracks, tr("Son de la piste audio"))


# -- subtitle tracks (designated by their rank: a subtitle file has no stream) ----------
def add_subtitle_files(doc: ProjectDocument, title_id: str, paths: Sequence[Path]) -> int:
    """Adds subtitle files (SRT, ASS, SSA or WebVTT) to the title (checked, language guessed);
    returns their number.
    """
    current = doc.require_title(title_id).subtitle_tracks
    known = {track.path for track in current if track.path is not None}
    added = [subtitle_file_track(path) for path in paths if path not in known]
    if added:
        label = (
            tr("Ajouter des sous-titres")
            if len(added) > 1
            else tr("Ajouter un fichier de sous-titres")
        )
        _push_title(doc, title_id, "subtitle_tracks", [*copy.deepcopy(current), *added], label)
    return len(added)


def remove_subtitle_file(doc: ProjectDocument, title_id: str, position: int) -> None:
    tracks = without_at(doc.require_title(title_id).subtitle_tracks, position)
    _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Retirer un fichier de sous-titres"))


def set_subtitle_track_enabled(
    doc: ProjectDocument, title_id: str, position: int, enabled: bool
) -> None:
    current = doc.require_title(title_id).subtitle_tracks
    tracks = toggled_at(current, position, enabled)
    if tracks != current:
        _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Choisir les sous-titres"))


def move_subtitle_track(doc: ProjectDocument, title_id: str, position: int, delta: int) -> None:
    current = doc.require_title(title_id).subtitle_tracks
    tracks = moved_at(current, position, delta)
    if tracks != current:
        _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Réordonner les sous-titres"))


def set_subtitle_track_language(
    doc: ProjectDocument, title_id: str, position: int, language: str
) -> None:
    current = doc.require_title(title_id).subtitle_tracks
    tracks = relabeled_at(current, position, language)
    if tracks != current:
        _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Langue des sous-titres"))


def set_subtitle_track_look(
    doc: ProjectDocument,
    title_id: str,
    position: int,
    *,
    color: SubtitleColor | None,
    size: SubtitleSize | None,
) -> None:
    """The look of the letters of a subtitle track drawn from a text: its own ``color`` and
    ``size``, each ``None`` for the disc's. One step to undo for both. ``KeyError`` for a track
    that the title does not have, ``ValueError`` for a value that is not a color or a size;
    nothing is pushed then, nor when nothing changes. A track that is copied (PGS) is not refused
    here: it keeps its pictures, and the plan says so.
    """
    current = doc.require_title(title_id).subtitle_tracks
    tracks = with_look_at(
        current,
        position,
        None if color is None else SubtitleColor(color),
        None if size is None else SubtitleSize(size),
    )
    if tracks != current:
        text = tr("Aspect d'une piste de sous-titres")
        _push_title(doc, title_id, "subtitle_tracks", tracks, text)


def set_subtitle_track_offset(
    doc: ProjectDocument,
    title_id: str,
    position: int,
    offset_ms: int,
    *,
    mergeable: bool = False,
) -> None:
    """The time shift of a subtitle track, in whole milliseconds (positive: later, negative:
    earlier, up to an hour either way; any kind of track, a copied one included). One step to
    undo; with ``mergeable``, consecutive changes of the shift of the *same* track are one
    step (a spin box clicked several times), those of two tracks never are. ``KeyError`` for a
    track that the title does not have, :class:`~bdstyler.core.tracks.TrackError` for a shift
    that is not a whole number of milliseconds in range; nothing is pushed then, nor when
    nothing changes.
    """
    current = doc.require_title(title_id).subtitle_tracks
    tracks = with_offset_at(current, position, offset_ms)
    if tracks != current:
        text = tr("Décalage d'une piste de sous-titres")
        key = ("subtitle_offset", position)
        _push_title(
            doc, title_id, "subtitle_tracks", tracks, text, mergeable=mergeable, merge_key=key
        )


def set_subtitle_track_forced(
    doc: ProjectDocument, title_id: str, position: int, forced: bool
) -> None:
    """Flags the subtitles of a track as forced, or not (EXPERIMENTAL). One step to undo.
    ``KeyError`` for a track that the title does not have,
    :class:`~bdstyler.core.tracks.TrackError` for a value that is not a boolean; nothing is
    pushed then, nor when nothing changes. A track that is copied (PGS) is not refused here: it
    keeps the flags of its own pictures, and the plan says so.
    """
    current = doc.require_title(title_id).subtitle_tracks
    tracks = with_forced_at(current, position, forced)
    if tracks != current:
        _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Sous-titres forcés d'une piste"))


def set_subtitle_track_keep_styles(
    doc: ProjectDocument, title_id: str, position: int, keep_styles: bool
) -> None:
    """An ASS or SSA subtitle track keeps the colors and the places of its file or stream, or does
    not (EXPERIMENTAL). One step to undo. ``KeyError`` for a track that the title does not have,
    :class:`~bdstyler.core.tracks.TrackError` for a value that is not a boolean; nothing is pushed
    then, nor when nothing changes. A track that is not an ASS or SSA one is not refused here:
    there is nothing to keep, and the plan says so.
    """
    current = doc.require_title(title_id).subtitle_tracks
    tracks = with_keep_styles_at(current, position, keep_styles)
    if tracks != current:
        text = tr("Styles gardés d'une piste de sous-titres")
        _push_title(doc, title_id, "subtitle_tracks", tracks, text)


def set_default_subtitle(doc: ProjectDocument, title_id: str, position: int | None) -> None:
    """Track shown when the title starts (``None``: none)."""
    current = doc.require_title(title_id).subtitle_tracks
    tracks = with_default_at(current, position)
    if tracks != current:
        _push_title(doc, title_id, "subtitle_tracks", tracks, tr("Sous-titres au lancement"))
