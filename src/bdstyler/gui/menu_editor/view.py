"""Editing view: zoom, panning, fit to window, dropping images."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMimeData, QPointF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QMouseEvent,
    QPainter,
    QPalette,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QGraphicsView, QWidget

from ..qt_utils import IMAGE_EXTENSIONS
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

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self._auto_fit:
            self.fit_in_view()

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom_by(1.15 ** (event.angleDelta().y() / 120.0), under_mouse=True)
            event.accept()
        else:
            super().wheelEvent(event)

    # -------------------------------------------------------------- mouse
    def cancel_gesture(self) -> None:
        """Ends the gesture of the mouse going on, if any, without changing the project: the
        panning, and those of the scene (:meth:`MenuScene.cancel_gesture`). For a gesture whose
        release will not come: the menu of a right click takes it.
        """
        self._end_panning()
        self.menu_scene.cancel_gesture()

    def _end_panning(self) -> None:
        if self._panning:
            self._panning = False
            self.unsetCursor()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not event.buttons() & Qt.MouseButton.MiddleButton:
            self._end_panning()  # its release went elsewhere (a menu, another window)
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = True
            self._pan_last = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not event.buttons() & Qt.MouseButton.MiddleButton:
            self._end_panning()  # its release went elsewhere: the view no longer follows the mouse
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
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._panning and event.button() == Qt.MouseButton.MiddleButton:
            self._end_panning()
            if not event.buttons():
                # the last button: a left gesture made while the view panned has had its release,
                # but the scene does not see this one, so an item would keep the mouse (or the
                # rubber band its place): what is left of that gesture goes
                self.menu_scene.cancel_gesture()
            event.accept()
            return
        super().mouseReleaseEvent(event)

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
