"""The handles around several selected elements, which resize them as one block (issue #48).

With two elements or more selected that are not locked, eight handles surround the box of what
they cover, which the scene frames. A drag of one of them scales the block about the opposite
corner or side (:mod:`bdstyler.core.group_resize`, worked out from the elements as they were at
the press), shown on the items, and written at the release of the left button as one undo step.
It is given up without a change of the project like every gesture of the canvas (Escape, a right
click, a lost release, F5), and when the selection changes or a member is changed or removed.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from fractions import Fraction
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QRegion

from bdstyler.core.group_resize import Anchor, GroupResize
from bdstyler.core.snapping import snap_axis
from bdstyler.i18n import tr
from bdstyler.models import MenuElement

from .. import operations as ops
from ..design.tokens import current
from .geometry import HandleAnchor, edge_lines
from .items import ElementItem, GroupHandle

if TYPE_CHECKING:
    from .drag import Snapper
    from .scene import MenuScene

#: An edge that a handle moves: its axis, the point that stays and how far the edge is from it.
_Edge = tuple[str, Fraction, Fraction]


class GroupHandles:
    """The handles around the selection of ``scene``, and the resize that one of them does."""

    def __init__(self, scene: MenuScene) -> None:
        self._scene = scene
        self._handles: list[GroupHandle] = []  # made the first time that they show
        self._shown = False
        self._stale = False  # elements have moved since the handles were put around them
        #: The resize under way, if any, from the elements as they were at the press.
        self._resize: GroupResize | None = None
        self._anchor = HandleAnchor.SE
        self._press = QPointF()
        self._snapper: Snapper | None = None
        #: The members as the resize shows them now, which a release writes.
        self._result: list[MenuElement] | None = None

    @property
    def active(self) -> bool:
        """Whether a resize is under way."""
        return self._resize is not None

    @property
    def member_ids(self) -> frozenset[str]:
        """The elements of the resize under way (none without one)."""
        return frozenset() if self._resize is None else self._resize.member_ids

    def handles(self) -> list[GroupHandle]:
        """The handles that show."""
        return list(self._handles) if self._shown else []

    def ids(self) -> list[str]:
        """The selected elements that the handles resize: those that are not locked, if there are
        two at least; none in the simulation of the remote.
        """
        if self._scene.simulation:
            return []
        movable = [
            item.element_id
            for item in self._scene.selectedItems()
            if isinstance(item, ElementItem) and not item.element.locked
        ]
        return movable if len(movable) >= 2 else []

    def box(self) -> QRectF | None:
        """What the handles surround: what the elements that they resize cover, as they are shown
        now (a drag or a resize under way included); ``None``: there are none.
        """
        box: QRectF | None = None
        for element_id in self.ids():
            item = self._scene.item_for(element_id)
            if item is not None:
                covered = item.covered_rect()
                box = covered if box is None else box.united(covered)
        return box

    # -- showing ----------------------------------------------------------
    def refresh(self) -> None:
        """Shows the handles or takes them away, as the selection and the locks are, around the
        box.
        """
        self._stale = False
        box = self.box()
        if box is not None and not self._handles:
            self._handles = [GroupHandle(self, anchor) for anchor in HandleAnchor]
            for handle in self._handles:
                self._scene.addItem(handle)
        if box is None and not self._shown:
            return
        self._shown = box is not None
        for handle in self._handles:
            handle.setVisible(self._shown)  # one that had the mouse lets it go: see drop
        self._put(box)
        self._scene.update()

    def place(self) -> None:
        """Elements have moved: the handles that show go around them again, once for all the
        moves of an event (:meth:`settle`), at the latest at the next turn of the event loop.
        """
        if self._shown and not self._stale:
            self._stale = True
            QTimer.singleShot(0, self._scene, self.settle)

    def settle(self) -> None:
        """Puts the handles around the elements where they are now, if some have moved."""
        if self._stale:
            self.refresh()

    def _put(self, box: QRectF | None) -> None:
        if box is None:
            return
        for handle in self._handles:
            anchor = handle.anchor
            handle.setPos(box.x() + anchor.fx * box.width(), box.y() + anchor.fy * box.height())

    def paint_frame(self, painter: QPainter) -> None:
        """The dashed frame of the box that the handles surround, cut where they stand: the scene
        paints it over its items, the handles included.
        """
        box = self.box() if self._shown else None
        if box is None:
            return
        view = painter.worldTransform()
        frame = view.mapRect(box)
        painter.save()
        painter.resetTransform()  # in the pixels of the screen, as the handles are
        clear = QRegion(frame.toAlignedRect().adjusted(-2, -2, 2, 2))
        for handle in self._handles:
            square = handle.deviceTransform(view).mapRect(handle.boundingRect())
            clear -= QRegion(square.toAlignedRect())
        painter.setClipRegion(clear, Qt.ClipOperation.IntersectClip)
        pen = QPen(QColor(current().accent), 1.0, Qt.PenStyle.DashLine)
        pen.setCosmetic(True)  # one pixel of the screen, on a dense one too
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(frame)
        painter.restore()

    # -- the resize -------------------------------------------------------
    def press(self, anchor: HandleAnchor, pos: QPointF) -> bool:
        """The left button goes down on the ``anchor`` handle at ``pos`` of the scene; whether a
        resize starts.
        """
        ids, menu = self.ids(), self._scene.menu()
        if not ids or menu is None:
            return False
        self._resize = GroupResize(menu.elements, ids, menu.bounds)
        self._anchor, self._press = anchor, pos
        self._snapper = self._scene.snapper(self._resize.member_ids)
        self._result = None
        return True

    def move(self, pos: QPointF, modifiers: Qt.KeyboardModifier) -> None:
        """The mouse goes on to ``pos`` with the handle: the block is shown resized."""
        resize, snapper = self._resize, self._snapper
        if resize is None or snapper is None:
            return
        anchor, sx, sy, uniform = self._factors(resize, snapper, pos - self._press, modifiers)
        scaling = resize.scaled(anchor, sx, sy, uniform=uniform)
        texts = self._scene.resize_options.texts
        self._result = resize.elements(anchor, scaling, texts=texts)
        for element in self._result:
            item = self._scene.item_for(element.id)
            if item is not None:
                item.apply_preview(element)
        box = resize.box_of(self._result)
        shown = QRectF(box.x, box.y, box.width, box.height)
        self._scene.set_hit_lines(edge_lines(shown, self._anchor, snapper.lines))
        self._scene.item_geometry_changed()
        self.settle()

    def _factors(
        self,
        resize: GroupResize,
        snapper: Snapper,
        delta: QPointF,
        modifiers: Qt.KeyboardModifier,
    ) -> tuple[Anchor, Fraction, Fraction, bool]:
        """The point that stays, the factors of the two axes and whether they are one, the mouse
        gone ``delta`` from where it was pressed. A corner keeps the proportions unless the
        options say not to (Shift says the contrary); a side stretches its axis alone, unless a
        shape turned by another angle than a quarter turn is among the members.
        """
        box, anchor = resize.box, self._anchor
        fx, fy = Fraction(anchor.fx), Fraction(anchor.fy)
        fixed = (box.x + box.width * (1 - fx), box.y + box.height * (1 - fy))
        reach_x, reach_y = box.width * (2 * fx - 1), box.height * (2 * fy - 1)  # to the handle
        # where the handle goes, from the point that stays
        x = float(reach_x) + delta.x()
        y = float(reach_y) + delta.y()
        corner = bool(reach_x and reach_y)
        inverted = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
        keep = corner and self._scene.resize_options.keep_proportions != inverted
        uniform = keep or resize.uniform
        edges: list[_Edge] = []
        if reach_x:
            edges.append(("x", fixed[0], reach_x))
        if reach_y:
            edges.append(("y", fixed[1], reach_y))
        if corner and uniform:  # the mouse, projected on the diagonal of the box
            along = (x * float(reach_x) + y * float(reach_y)) / float(reach_x**2 + reach_y**2)
            factor = _snapped_factor(along, edges, snapper)
            return fixed, factor, factor, True
        factors: dict[str, Fraction] = {}
        for edge in edges:
            axis, _, reach = edge
            along = (x if axis == "x" else y) / float(reach)
            factors[axis] = _snapped_factor(along, [edge], snapper)
        if uniform:  # a side, the factor of which both axes take
            (factor,) = factors.values()
            return fixed, factor, factor, True
        return fixed, factors.get("x", Fraction(1)), factors.get("y", Fraction(1)), False

    def release(self) -> None:
        """The left button goes up: what is shown is written, as one undo step."""
        resize, result = self._resize, self._result
        if resize is None:
            return
        self._resize = self._snapper = self._result = None  # written: nothing left to give up
        self._scene.set_hit_lines(())
        if result is not None:
            ops.resize_elements(
                self._scene.document, self._scene.menu_id, result, text=tr("Redimensionner")
            )
        self._redraw(resize.member_ids)

    def drop(self) -> None:
        """Gives up the resize under way, if any: the elements are drawn as the model has them."""
        resize = self._resize
        if resize is None:
            return
        self._resize = self._snapper = self._result = None
        self._scene.set_hit_lines(())
        self._redraw(resize.member_ids)

    def cancel(self) -> None:
        """:meth:`drop`, the handle that has the mouse letting it go."""
        self.drop()
        grabber = self._scene.mouseGrabberItem()
        if grabber is not None and grabber in self._handles:
            grabber.ungrabMouse()

    def _redraw(self, ids: Iterable[str]) -> None:
        for element_id in ids:
            item = self._scene.item_for(element_id)
            if item is not None:
                item.sync_from_model()
        self.refresh()


def _snapped_factor(factor: float, edges: Sequence[_Edge], snapper: Snapper) -> Fraction:
    """``factor``, or the nearest one that puts one of the ``edges`` that move on a line within
    the tolerance of the snapping, else the longest of them on the grid.
    """
    met: list[tuple[float, Fraction]] = []
    for axis, fixed, reach in edges:
        position = float(fixed) + float(reach) * factor
        lines = [line for line in snapper.lines if line.axis == axis]
        _, found = snap_axis([position], lines, snapper.tolerance)
        if found:
            line = found[0].position
            met.append((abs(line - position), (Fraction(line) - fixed) / reach))
    if met:
        return min(met)[1]
    if snapper.grid:
        _, fixed, reach = max(edges, key=lambda edge: abs(edge[2]))
        position = float(fixed) + float(reach) * factor
        return (Fraction(round(position / snapper.grid) * snapper.grid) - fixed) / reach
    return Fraction(factor)
