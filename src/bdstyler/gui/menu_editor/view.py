"""Editing view: zoom, panning, fit to window, dropping images.

Around the menu, the view paints the canvas color of the interface and the soft shadow that the
menu casts on it. It does so in :meth:`MenuView.drawBackground`, before the scene draws the
background of the menu: a background brush on the view, or a style sheet background on its
viewport, would stop ``QGraphicsView`` from asking the scene at all.
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QEvent, QMimeData, QObject, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPalette,
    QPen,
    QRegion,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QFrame, QGraphicsView, QWidget

from bdstyler.i18n import tr

from ..design.tokens import current
from ..design.widgets import FocusRing
from ..qt_utils import IMAGE_EXTENSIONS
from ..shell.drop_overlay import DropOverlay
from .guides import GuideEditor
from .rulers import Ruler, Rulers
from .scene import MenuScene

#: The room left around a menu fitted in the view: this share of the smaller side of the view,
#: within these bounds, in pixels of the screen.
_FIT_SHARE = 0.07
_FIT_BOUNDS = (24, 80)
#: The shadow under the menu, in pixels of the screen: how far it fades on each side of its edge,
#: how far down it falls, and how dark it is where it is darkest.
_SHADOW_BLUR = 32
_SHADOW_OFFSET = 10
_SHADOW_ALPHA = 0.55
#: The same on a light canvas, where the shadow of the dark one would weigh as much again.
_SHADOW_ALPHA_ON_LIGHT = 0.3


def _image_paths(mime: QMimeData) -> list[Path]:
    if not mime.hasUrls():
        return []
    paths = [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]
    return [path for path in paths if path.suffix.lower() in IMAGE_EXTENSIONS]


def _shift_as_ctrl(event: QMouseEvent) -> None:
    """With the mouse on the menu, Shift does what Ctrl does, as in many programs: a press, a
    release or a double click of the left button made with Shift is given Ctrl too, before the
    view reads it (to say whether a rubber band adds to the selection) and before the scene does
    (whether a click adds an item to it, or takes it out). Qt knows Ctrl only.
    """
    if (
        event.button() == Qt.MouseButton.LeftButton
        and event.modifiers() & Qt.KeyboardModifier.ShiftModifier
    ):
        event.setModifiers(event.modifiers() | Qt.KeyboardModifier.ControlModifier)


def _fit_margin(width: int, height: int) -> int:
    """The room left around a menu fitted in a viewport of ``width`` × ``height`` pixels; none in
    one too small to give any away.
    """
    low, high = _FIT_BOUNDS
    side = min(width, height)
    margin = min(max(round(side * _FIT_SHARE), low), high)
    return margin if side > 4 * margin else 0


@lru_cache(maxsize=2)
def _shadow_tile(alpha: float) -> QImage:
    """The shadow of a rectangle, ``alpha`` dark where it is darkest: its four corners, and a
    pixel of each of its edges, to be stretched along them. A square of 4 × ``_SHADOW_BLUR`` + 1
    pixels.
    """
    blur = _SHADOW_BLUR
    spread = blur / 2.5 * math.sqrt(2)  # a Gaussian blur of the edge, cut off ``blur`` away
    rise = [(1 + math.erf((step + 0.5 - blur) / spread)) / 2 for step in range(2 * blur)]
    across = [*rise, 1.0, *reversed(rise)]
    size = len(across)
    pixels = bytearray(4 * size * size)  # black, but for the alpha (every fourth byte)
    pixels[3::4] = bytes(round(255 * alpha * x * y) for y in across for x in across)
    tile = QImage(bytes(pixels), size, size, 4 * size, QImage.Format.Format_RGBA8888_Premultiplied)
    return tile.copy()  # its own pixels, not those of the bytes


def _slices(start: int, length: int) -> tuple[tuple[int, int, int, int], ...]:
    """A side of the shadow in three: its two ends, from the corners of the tile, and what lies
    between them, from its middle; as (start, length, start in the tile, length in the tile).
    """
    end = min(2 * _SHADOW_BLUR, length // 2)  # cut short on a side shorter than two corners
    far = 4 * _SHADOW_BLUR + 1 - end
    return (
        (start, end, 0, end),
        (start + end, length - 2 * end, 2 * _SHADOW_BLUR, 1),
        (start + length - end, end, far, end),
    )


def _paint_shadow(painter: QPainter, board: QRect) -> None:
    """The shadow that ``board``, a rectangle of the screen, casts below itself."""
    blur = _SHADOW_BLUR
    outer = board.translated(0, _SHADOW_OFFSET).adjusted(-blur, -blur, blur, blur)
    tile = _shadow_tile(_SHADOW_ALPHA if current().dark else _SHADOW_ALPHA_ON_LIGHT)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)  # no seams between pieces
    for x, width, from_x, across in _slices(outer.x(), outer.width()):
        for y, height, from_y, down in _slices(outer.y(), outer.height()):
            if width > 0 and height > 0:
                source = QRectF(from_x, from_y, across, down)
                painter.drawImage(QRectF(x, y, width, height), tile, source)


class MenuView(QGraphicsView):
    """Shows a :class:`MenuScene` on the canvas of the interface.

    * The menu casts a shadow on the canvas, and is outlined while images are dragged over it.
    * A drag on an empty part of the menu (or on a locked element, ``MenuScene``) draws a rubber
      band; Shift does what Ctrl does (:func:`_shift_as_ctrl`).
    * Ctrl + wheel: zoom centered on the cursor; wheel: scrolling.
    * Middle button: panning.
    * As long as the user has not zoomed by hand, the menu is fitted to the window again, with
      room around it, at each resize.
    * The images dropped on the view are reported through ``filesDropped``.
    * The rulers (:meth:`set_rulers_visible`) are along the top and the left; guides are pulled out
      of them, moved and taken off with the mouse (:mod:`.guides`).
    """

    zoomChanged = Signal(float)  # factor (1.0 = 100 %)
    cursorMoved = Signal(int, int)  # cursor position in menu pixels
    filesDropped = Signal(list, QPointF)  # image paths, position in the scene

    ZOOM_MIN = 0.05
    ZOOM_MAX = 8.0

    def __init__(self, scene: MenuScene, parent: QWidget | None = None) -> None:
        super().__init__(scene, parent)
        self.setObjectName("menuCanvas")  # the rules of design/style_editor.py
        self.setAccessibleName(tr("Menu"))
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
            | QPainter.RenderHint.TextAntialiasing
        )
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self._use_canvas_color()
        # The overlays (navigation arrows, grid) go beyond the items' rectangles: the whole view
        # is repainted rather than partial areas.
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._auto_fit = True
        self._panning = False
        self._pan_last = QPointF()
        self._drop_hint = False  # images are dragged over the view
        self._rulers_wanted = False
        self._guides = GuideEditor(self)
        self._rulers = Rulers(self, self._guides)
        for ruler in (self._rulers.horizontal, self._rulers.vertical):
            ruler.installEventFilter(self)  # what the mouse finds there first: see eventFilter
        FocusRing(self)  # where the keyboard is, when it came by Tab
        self.zoomChanged.connect(self._rulers.update)
        self.cursorMoved.connect(self._rulers.set_cursor)
        scene.sceneRectChanged.connect(self._rulers.update)
        scene.sceneRectChanged.connect(self._follow_size)
        scene.simulationChanged.connect(self._apply_rulers)

    # ------------------------------------------------------------------- zoom
    @property
    def menu_scene(self) -> MenuScene:
        scene = self.scene()
        assert isinstance(scene, MenuScene)
        return scene

    @property
    def zoom(self) -> float:
        return float(self.transform().m11())

    def set_zoom(self, factor: float) -> None:
        factor = min(max(factor, self.ZOOM_MIN), self.ZOOM_MAX)
        self.resetTransform()
        self.scale(factor, factor)
        self._auto_fit = False
        self.zoomChanged.emit(self.zoom)

    def zoom_by(self, ratio: float, *, under_mouse: bool = False) -> None:
        target = min(max(self.zoom * ratio, self.ZOOM_MIN), self.ZOOM_MAX)
        applied = target / self.zoom
        if abs(applied - 1.0) < 1e-9:
            return
        anchor = (
            QGraphicsView.ViewportAnchor.AnchorUnderMouse
            if under_mouse
            else QGraphicsView.ViewportAnchor.AnchorViewCenter
        )
        self.setTransformationAnchor(anchor)
        self.scale(applied, applied)
        self._auto_fit = False
        self.zoomChanged.emit(self.zoom)

    def fit_in_view(self) -> None:
        """Fits the whole menu to the window, with room around it, and follows the resizes."""
        # A scroll bar appearing during the computation shrinks the visible area and skews the
        # result: they are hidden for the duration of the fit.
        horizontal = self.horizontalScrollBarPolicy()
        vertical = self.verticalScrollBarPolicy()
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        try:
            area = self.viewport().size()
            margin = _fit_margin(area.width(), area.height())
            board = self.menu_scene.sceneRect()
            factor = min(
                (area.width() - 2 * margin) / max(board.width(), 1.0),
                (area.height() - 2 * margin) / max(board.height(), 1.0),
            )
            factor = min(max(factor, self.ZOOM_MIN), self.ZOOM_MAX)
            self.resetTransform()
            self.scale(factor, factor)
            self.centerOn(board.center())
        finally:
            self.setHorizontalScrollBarPolicy(horizontal)
            self.setVerticalScrollBarPolicy(vertical)
        self._auto_fit = True
        self.zoomChanged.emit(self.zoom)

    def _follow_size(self, *_args: object) -> None:
        """The menu changed size (its resolution): fitted again, unless zoomed by hand."""
        if self._auto_fit:
            self.fit_in_view()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._rulers.place()
        if self._auto_fit:
            self.fit_in_view()

    def viewportEvent(self, event: QEvent) -> bool:
        handled = super().viewportEvent(event)
        if event.type() == QEvent.Type.Resize:  # the scroll bars came or went: the viewport moved
            self._rulers.place()
        return handled

    def _use_canvas_color(self) -> None:
        """The canvas color for whatever of the view is not painted by drawBackground."""
        palette = self.palette()
        for role in (QPalette.ColorRole.Base, QPalette.ColorRole.Window):
            palette.setColor(role, QColor(current().canvas))
        self.setPalette(palette)
        # The area that the view looks through keeps the palette it was given at the start: it
        # takes the new one too, or it is the old canvas that shows where nothing is drawn yet.
        self.viewport().setPalette(palette)

    def restyle(self) -> None:
        """The colors changed: the canvas is painted in the new ones."""
        self._use_canvas_color()
        self.viewport().update()

    # --------------------------------------------------------------- painting
    def drawBackground(self, painter: QPainter, rect: QRectF | QRect) -> None:
        """The canvas and the shadow of the menu, then what the scene draws under the elements
        (the background of the menu and the grid).
        """
        painter.fillRect(rect, QColor(current().canvas))
        scene = self.scene()
        if scene is not None:  # None once the scene is deleted, before the view
            transform = painter.worldTransform()
            board = transform.mapRect(scene.sceneRect()).toRect()
            exposed = transform.mapRect(QRectF(rect)).toAlignedRect()
            painter.save()
            painter.resetTransform()
            # outside the menu only: a background that lets through shows the canvas, not shadow
            around = QRegion(exposed).subtracted(QRegion(board))
            painter.setClipRegion(around, Qt.ClipOperation.IntersectClip)
            _paint_shadow(painter, board)
            painter.restore()
        super().drawBackground(painter, rect)

    def drawForeground(self, painter: QPainter, rect: QRectF | QRect) -> None:
        super().drawForeground(painter, rect)  # the scene's: safe areas, guides, arrows
        if self._drop_hint:
            self._paint_drop_hint(painter)
        elif not (self.menu_scene.simulation or self._offered()) and self._is_empty():
            self._paint_empty_hint(painter)

    def _offered(self) -> bool:
        """The window says over itself what dropping the files held would do: in a small one, its
        words stood on the hint of an empty menu."""
        overlay = self.window().findChild(DropOverlay)
        return overlay is not None and overlay.isVisible()

    def _is_empty(self) -> bool:
        menu = self.menu_scene.menu()
        return menu is not None and not menu.elements

    def _paint_empty_hint(self, painter: QPainter) -> None:
        """A menu with nothing on it says how to fill it, over its background and in the pixels
        of the screen.
        """
        board = painter.worldTransform().mapRect(self.menu_scene.sceneRect())
        text = tr(
            "Menu vide : ajoutez des éléments depuis la barre d'outils, ou glissez-y des images."
        )
        flags = int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap)
        colors = current()
        painter.save()
        painter.resetTransform()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setFont(self.font())
        room = QRectF(0, 0, max(120.0, min(board.width() - 48, 340.0)), board.height())
        words = painter.boundingRect(room, flags, text)
        pill = words.adjusted(-14, -10, 14, 10)
        pill.moveCenter(board.center())
        painter.setPen(QPen(QColor(colors.border), 1.0))
        painter.setBrush(QColor(colors.panel))
        painter.drawRoundedRect(pill, 10, 10)
        painter.setPen(QColor(colors.text_soft))
        painter.drawText(pill.adjusted(14, 10, -14, -10), flags, text)
        painter.restore()

    def _paint_drop_hint(self, painter: QPainter) -> None:
        """Images are held over the view: the menu is where they go."""
        board = painter.worldTransform().mapRect(self.menu_scene.sceneRect())
        accent = QColor(current().accent)
        wash = QColor(accent)
        wash.setAlpha(20)
        painter.save()
        painter.resetTransform()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(accent, 2.0, Qt.PenStyle.DashLine))
        painter.setBrush(wash)
        painter.drawRoundedRect(board.adjusted(-6, -6, 6, 6), 6, 6)
        painter.restore()

    def _set_drop_hint(self, shown: bool) -> None:
        if shown != self._drop_hint:
            self._drop_hint = shown
            self.viewport().update()

    # ------------------------------------------------------------------ rulers
    @property
    def rulers_visible(self) -> bool:
        return self._rulers.shown

    def set_rulers_visible(self, visible: bool) -> None:
        """Shows the rulers and, with them, the guides of the menu: drawn, taken with the mouse
        and attracting the elements. They are not in simulation, which is a player's screen.
        """
        self._rulers_wanted = visible
        self.menu_scene.set_show_guides(visible)
        self._apply_rulers()

    def _apply_rulers(self, *_args: object) -> None:
        shown = self._rulers_wanted and not self.menu_scene.simulation
        if shown == self._rulers.shown:
            return
        self._guides.cancel()
        self._rulers.set_shown(shown)
        if self._auto_fit:  # the margins changed the viewport without a resize of the view
            self.fit_in_view()

    def scene_point(self, viewport_pos: QPointF) -> QPointF:
        """Where ``viewport_pos``, a place of the viewport, is in the menu (to the fraction)."""
        inverse, _invertible = self.viewportTransform().inverted()
        return inverse.map(viewport_pos)

    def mark_cursor(self, viewport_pos: QPointF) -> None:
        """Marks on the rulers where a mouse at ``viewport_pos`` is (it may be on a ruler)."""
        scene_pos = self.scene_point(viewport_pos)
        self._rulers.set_cursor(round(scene_pos.x()), round(scene_pos.y()))

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_by(1.15 ** (event.angleDelta().y() / 120.0), under_mouse=True)
            event.accept()
        else:
            super().wheelEvent(event)

    # -------------------------------------------------------------- mouse
    def cancel_gesture(self) -> None:
        """Ends the gesture of the mouse going on, if any, without changing the project: a guide
        in hand, the panning, and those of the scene (:meth:`MenuScene.cancel_gesture`). For a
        gesture whose release will not come: the menu of a right click takes it.
        """
        self._guides.cancel()
        self._stop_panning()
        self.menu_scene.cancel_gesture()

    def _stop_panning(self) -> None:
        if self._panning:
            self._panning = False
            self.unsetCursor()

    def _drop_lost(self, buttons: Qt.MouseButton) -> None:
        """Gives up the gestures of the view whose button is no longer down among ``buttons``:
        their release went elsewhere (a menu, a dialog, another window). A guide in hand needs
        the left button, the panning the middle one."""
        if self._guides.active and not buttons & Qt.MouseButton.LeftButton:
            self._guides.cancel()
        if self._panning and not buttons & Qt.MouseButton.MiddleButton:
            self._stop_panning()

    def _left_pressed(self, buttons: Qt.MouseButton) -> None:
        """The left button goes down on the view or on a ruler, ``buttons`` being down: what it
        was doing lost its release (a guide in hand, a gesture of the scene), and so did the
        panning unless the middle button is still down."""
        self._guides.cancel()
        self._drop_lost(buttons)
        self.menu_scene.give_up_lost_gesture(buttons)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        # The rulers: a press there may pull a new guide while an old one, whose release was
        # lost, is still in hand; a move with no button would carry that old one along.
        if isinstance(watched, Ruler) and isinstance(event, QMouseEvent):
            if event.type() == QEvent.Type.MouseButtonPress:
                if event.button() == Qt.MouseButton.LeftButton:
                    self._left_pressed(event.buttons())
            elif event.type() == QEvent.Type.MouseMove:
                self._drop_lost(event.buttons())
        return super().eventFilter(watched, event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        left = Qt.MouseButton.LeftButton
        if event.button() == left:
            self._left_pressed(event.buttons())
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = True
            self._pan_last = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        if event.button() == left and self._guides.begin_move(event.position()):
            event.accept()  # a guide is taken: not the scene's press
            return
        _shift_as_ctrl(event)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        # Qt sends the second press of a double click as this event alone: it is a press all the
        # same. With the middle button, and with the left one over no element or over a locked one
        # that a band can be drawn from (``MenuScene.background_element``), it is nothing but a
        # press: the canvas is panned, or a selection is drawn (Qt draws none from a double click)
        button, left = event.button(), Qt.MouseButton.LeftButton
        if button == Qt.MouseButton.MiddleButton:
            self.mousePressEvent(event)
            return
        _shift_as_ctrl(event)  # the second of two quick clicks is a click with Shift too
        if button == left:  # a guide lying over an element is taken first
            self._left_pressed(event.buttons())
            if self._guides.begin_move(event.position()):
                event.accept()
                return
            pos = event.position().toPoint()
            locked = self.menu_scene.background_element(self, pos)
            if locked is not None or self.itemAt(pos) is None:
                self.mousePressEvent(event)
                toggling = event.modifiers() & Qt.KeyboardModifier.ControlModifier
                if locked is not None and not toggling:
                    self.menu_scene.double_clicked(locked)  # picked out and edited at the release
                return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._drop_lost(event.buttons())  # the scene gives up its own when the move reaches it
        if self._panning:
            delta = event.position() - self._pan_last
            self._pan_last = event.position()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - round(delta.x())
            )
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - round(delta.y()))
            event.accept()
            return
        scene_pos = self.mapToScene(event.position().toPoint())
        self.cursorMoved.emit(round(scene_pos.x()), round(scene_pos.y()))
        if self._guides.active:
            self._guides.move(event.position())
            event.accept()
            return
        super().mouseMoveEvent(event)
        if not event.buttons():
            self._guides.hover(event.position())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._panning and event.button() == Qt.MouseButton.MiddleButton:
            self._stop_panning()
            if not event.buttons():
                # The last button up. The scene never saw the middle one, whose press and release
                # the panning takes: down at the release of the left button, it kept the item
                # that had the mouse, or the rubber band, of the gesture that ended then.
                self.cancel_gesture()
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and self._guides.active:
            self._guides.finish(event.position())
            event.accept()
            return
        _shift_as_ctrl(event)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape and self._guides.active:
            self._guides.cancel()  # the guide in hand is let go of, nothing changes
            event.accept()
            return
        super().keyPressEvent(event)

    # --------------------------------------------------------------- drop
    def _droppable(self, mime: QMimeData) -> list[Path]:
        """The images that a drop would add to the menu: none in simulation, where the menu is
        played and nothing of it can be changed."""
        return [] if self.menu_scene.simulation else _image_paths(mime)

    def _consider(self, event: QDragMoveEvent) -> None:
        """Takes a drag of images, and shows where they would go."""
        wanted = bool(self._droppable(event.mimeData()))
        self._set_drop_hint(wanted)
        if wanted:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        self._consider(event)

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        self._consider(event)

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._set_drop_hint(False)  # not to the scene, which was never told of the drag
        event.accept()

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_drop_hint(False)
        paths = self._droppable(event.mimeData())
        if not paths:
            event.ignore()
            return
        self.filesDropped.emit(paths, self.mapToScene(event.position().toPoint()))
        event.acceptProposedAction()
