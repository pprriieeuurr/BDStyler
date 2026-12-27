"""The mouse on the guides of a menu: making one by dragging it out of a ruler, moving one,
taking one off.

The gestures belong to the view (:class:`~bdstyler.gui.menu_editor.view.MenuView`), which gives
them the positions of the mouse in its viewport, from its own events or from those of a ruler. A
gesture shows the guide where the mouse is (:class:`~bdstyler.gui.menu_editor.overlay.GuidePreview`,
drawn by the scene) and changes the project once, when the mouse is released, through
:mod:`bdstyler.gui.guide_ops`: one undo step.

* Dragged out of a ruler and let go inside the menu, a guide is made; let go back over a ruler, or
  with the mouse off the view or the guide off the menu, nothing is made.
* A guide that the mouse goes down on, within ``GRAB_PX`` pixels of the screen, is moved; let go
  where nothing is made, it is removed. It stays where it is until the mouse moves: a click leaves
  it, though the pixel of the screen under it may be another pixel of the menu. The resize handle
  of an element keeps the mouse over a guide that crosses it.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, Qt

from bdstyler.models import Guide, GuideOrientation

from .. import guide_ops
from .items import ElementItem, GroupHandle
from .overlay import GuidePreview

if TYPE_CHECKING:
    from .view import MenuView

__all__ = ["GRAB_PX", "GuideEditor", "grabbed_guide"]

#: How near a guide the mouse must go down to take it, in pixels of the screen: the same at any
#: zoom, unlike the menu pixels it stands for.
GRAB_PX = 3.0


def grabbed_guide(
    guides: Sequence[Guide],
    size: tuple[float, float],
    point: tuple[float, float],
    origin: tuple[float, float],
    zoom: float,
) -> int | None:
    """The index of the guide that ``point`` (a place of the screen) is on or within ``GRAB_PX``
    of, the nearest one; ``None`` if there is none. ``origin`` is the place of the screen where
    the corner of the menu is, ``zoom`` the number of screen pixels for a pixel of the menu and
    ``size`` the menu's width and height: a guide beyond the menu is not drawn, so it is not
    grabbed.
    """
    best: tuple[float, int] | None = None
    for index, guide in enumerate(guides):
        vertical = guide.orientation is GuideOrientation.VERTICAL
        if not 0 <= guide.position <= size[0 if vertical else 1]:
            continue
        screen = origin[0 if vertical else 1] + guide.position * zoom
        distance = abs(point[0 if vertical else 1] - screen)
        if distance <= GRAB_PX and (best is None or distance < best[0]):
            best = (distance, index)
    return None if best is None else best[1]


@dataclass(frozen=True, slots=True)
class _Gesture:
    """A guide being made (``index`` is ``None``) or moved (the ``guide`` at ``index``)."""

    orientation: GuideOrientation
    index: int | None = None
    guide: Guide | None = None


class GuideEditor:
    """The gestures on the guides of one view."""

    def __init__(self, view: MenuView) -> None:
        self._view = view
        self._gesture: _Gesture | None = None
        #: Where the mouse went down on the guide in hand, as long as it has not left that place.
        self._still_at: QPointF | None = None
        self._cursor_set = False

    @property
    def active(self) -> bool:
        """Whether a guide is being made or moved."""
        return self._gesture is not None

    def _live(self) -> bool:
        """Whether the guides can be worked with: shown, in the editor and not in simulation."""
        scene = self._view.menu_scene
        return scene.show_guides and not scene.simulation and scene.menu() is not None

    # ---------------------------------------------------------------- what is under the mouse
    def guide_at(self, viewport_pos: QPointF) -> int | None:
        """The guide that a mouse at ``viewport_pos`` would take, if any: none under the handle
        of an element, which keeps the mouse.
        """
        view = self._view
        menu = view.menu_scene.menu()
        if menu is None or not self._live():
            return None
        item = view.itemAt(viewport_pos.toPoint())
        if item is not None and (
            isinstance(item.parentItem(), ElementItem) or isinstance(item, GroupHandle)
        ):  # a resize handle
            return None
        origin = view.viewportTransform().map(QPointF(0.0, 0.0))
        return grabbed_guide(
            menu.guides,
            (float(menu.size[0]), float(menu.size[1])),
            (viewport_pos.x(), viewport_pos.y()),
            (origin.x(), origin.y()),
            view.zoom,
        )

    def hover(self, viewport_pos: QPointF) -> None:
        """The mouse moves over the view without a button: the pointer says a guide can be
        taken.
        """
        index = self.guide_at(viewport_pos)
        menu = self._view.menu_scene.menu()
        if index is None or menu is None:
            self._show_cursor(None)
        else:
            self._show_cursor(_cursor_for(menu.guides[index].orientation))

    def _show_cursor(self, shape: Qt.CursorShape | None) -> None:
        viewport = self._view.viewport()
        if shape is not None:
            viewport.setCursor(shape)
            self._cursor_set = True
        elif self._cursor_set:
            viewport.unsetCursor()
            self._cursor_set = False

    # ---------------------------------------------------------------------- the gestures
    def begin_new(self, orientation: GuideOrientation, viewport_pos: QPointF) -> bool:
        """The mouse went down on a ruler: a guide of this direction follows it. Returns whether
        the gesture began (not if the guides cannot be worked with now).
        """
        if self._gesture is not None or not self._live():
            return False
        self._gesture = _Gesture(orientation)
        self.move(viewport_pos)
        return True

    def begin_move(self, viewport_pos: QPointF) -> bool:
        """The mouse went down on the view: if it is on a guide, that guide follows it. Returns
        whether it took one; the event is then the gesture's, not the scene's.
        """
        index = self.guide_at(viewport_pos)
        menu = self._view.menu_scene.menu()
        if self._gesture is not None or index is None or menu is None:
            return False
        guide = menu.guides[index]
        self._gesture = _Gesture(guide.orientation, index, guide)
        self._still_at = QPointF(viewport_pos)
        self.move(viewport_pos)
        return True

    def move(self, viewport_pos: QPointF) -> None:
        """The mouse is at ``viewport_pos``: the guide is shown there, or where it is if the mouse
        has not moved since it took it.
        """
        gesture = self._gesture
        if gesture is None:
            return
        if viewport_pos != self._still_at:
            self._still_at = None  # it has moved: the guide follows it from now on
        position = (
            gesture.guide.position
            if gesture.guide is not None and self._still_at is not None
            else self._target(viewport_pos)
        )
        self._show_cursor(_cursor_for(gesture.orientation))
        preview = GuidePreview(gesture.orientation, position, gesture.index)
        self._view.menu_scene.set_guide_preview(preview)

    def finish(self, viewport_pos: QPointF) -> bool:
        """The mouse is let go at ``viewport_pos``: the guide is made, moved or removed. Returns
        whether the project changed.
        """
        gesture = self._gesture
        if gesture is None:
            return False
        if viewport_pos == self._still_at:  # a click: the guide was not moved
            self.cancel()
            return False
        target = self._target(viewport_pos)
        self.cancel()
        scene = self._view.menu_scene
        menu = scene.menu()
        if menu is None:
            return False
        doc, menu_id = scene.document, scene.menu_id
        if gesture.index is None:
            return target is not None and guide_ops.add_guide(
                doc, menu_id, gesture.orientation, target
            )
        if gesture.index >= len(menu.guides) or menu.guides[gesture.index] != gesture.guide:
            return False  # the guides changed under the mouse (Undo): not this one any more
        if target is None:
            return guide_ops.remove_guide(doc, menu_id, gesture.index)
        return guide_ops.move_guide(doc, menu_id, gesture.index, target)

    def cancel(self) -> None:
        """Ends the gesture without changing the project (Escape, the rulers going away)."""
        if self._gesture is not None:
            self._gesture = self._still_at = None
            self._view.menu_scene.set_guide_preview(None)
            self._show_cursor(None)

    def _target(self, viewport_pos: QPointF) -> int | None:
        """Where the guide goes with the mouse at ``viewport_pos``, in whole pixels of the menu
        (on the grid when snapping is on); ``None`` where it is not made, which is off the view
        (over a ruler too) or off the menu.
        """
        gesture, view = self._gesture, self._view
        menu = view.menu_scene.menu()
        if (
            gesture is None
            or menu is None
            or not view.viewport().rect().contains(viewport_pos.toPoint())
        ):
            return None
        vertical = gesture.orientation is GuideOrientation.VERTICAL
        scene_pos = view.scene_point(viewport_pos)
        coordinate = scene_pos.x() if vertical else scene_pos.y()
        grid = view.menu_scene.snap_grid()
        position = round(coordinate / grid) * grid if grid else math.floor(coordinate + 0.5)
        position = int(position)
        return position if 0 <= position <= menu.size[0 if vertical else 1] else None


def _cursor_for(orientation: GuideOrientation) -> Qt.CursorShape:
    """The pointer over a guide: it goes across it, whichever way it lies."""
    if orientation is GuideOrientation.VERTICAL:
        return Qt.CursorShape.SizeHorCursor
    return Qt.CursorShape.SizeVerCursor
