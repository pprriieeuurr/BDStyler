"""Editing view: zoom, panning, fit to window, dropping images."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QMimeData, QObject, QPointF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPalette,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QGraphicsView, QWidget

from ..qt_utils import IMAGE_EXTENSIONS
from .guides import GuideEditor
from .rulers import Ruler, Rulers
from .scene import MenuScene


def _image_paths(mime: QMimeData) -> list[Path]:
    if not mime.hasUrls():
        return []
    paths = [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]
    return [path for path in paths if path.suffix.lower() in IMAGE_EXTENSIONS]


class MenuView(QGraphicsView):
    """Shows a :class:`MenuScene`.

    * Ctrl + wheel: zoom centered on the cursor; wheel: scrolling.
    * Middle button: panning.
    * As long as the user has not zoomed by hand, the menu is fitted to the window again at
      each resize.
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
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
            | QPainter.RenderHint.TextAntialiasing
        )
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        # Dark gray beyond the menu, through the palette: a background brush on the view would
        # hide the menu's own background (and the grid), which the scene paints, because
        # QGraphicsView asks its scene for the background only when it has no brush of its own.
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Base, QColor("#1e1e1e"))
        self.setPalette(palette)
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
        self._rulers_wanted = False
        self._guides = GuideEditor(self)
        self._rulers = Rulers(self, self._guides)
        for ruler in (self._rulers.horizontal, self._rulers.vertical):
            ruler.installEventFilter(self)  # what the mouse finds there first: see eventFilter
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
        """Fits the whole menu to the window (small margin) and follows the resizes."""
        # Classic fitInView pitfall: a scroll bar appearing during the computation shrinks the
        # visible area and skews the result. They are hidden for the duration of the fit.
        horizontal = self.horizontalScrollBarPolicy()
        vertical = self.verticalScrollBarPolicy()
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        try:
            self.fitInView(
                self.menu_scene.sceneRect().adjusted(-24, -24, 24, 24),
                Qt.AspectRatioMode.KeepAspectRatio,
            )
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
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        # Qt sends the second press of a double click as this event alone: it is a press all the
        # same. With the middle button, and over no element with the left one, it is nothing but a
        # press: the canvas is panned, or a selection is drawn (Qt draws none from a double click)
        button, left = event.button(), Qt.MouseButton.LeftButton
        if button == Qt.MouseButton.MiddleButton or (
            button == left and self.itemAt(event.position().toPoint()) is None
        ):
            self.mousePressEvent(event)
            return
        if button == left:  # on an element: a guide lying over it is taken first
            self._left_pressed(event.buttons())
            if self._guides.begin_move(event.position()):
                event.accept()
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

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._droppable(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if self._droppable(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = self._droppable(event.mimeData())
        if not paths:
            event.ignore()
            return
        self.filesDropped.emit(paths, self.mapToScene(event.position().toPoint()))
        event.acceptProposedAction()
