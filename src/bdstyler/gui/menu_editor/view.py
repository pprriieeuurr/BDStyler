"""Vue d'édition : zoom, panoramique, ajustement à la fenêtre, dépôt d'images."""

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
    """Affiche une :class:`MenuScene`.

    * Ctrl + molette : zoom centré sur le curseur ; molette : défilement.
    * Bouton du milieu : panoramique.
    * Tant que l'utilisateur n'a pas zoomé à la main, le menu est ré-ajusté à la fenêtre
      à chaque redimensionnement.
    * Les images déposées sur la vue sont signalées via ``filesDropped``.
    """

    zoomChanged = Signal(float)  # facteur (1.0 = 100 %)
    cursorMoved = Signal(int, int)  # position du curseur en pixels du menu
    filesDropped = Signal(list, QPointF)  # chemins d'images, position dans la scène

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
        self.setBackgroundBrush(QColor("#1e1e1e"))
        # Les surcouches (flèches de navigation, grille) débordent des rectangles des items :
        # on repeint toute la vue plutôt que des zones partielles.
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
        """Ajuste le menu entier à la fenêtre (petite marge) et suit les redimensionnements."""
        # Piège classique de fitInView : l'apparition d'une barre de défilement pendant le calcul
        # réduit la zone visible et fausse le résultat. On les masque le temps de l'ajustement.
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

    # -------------------------------------------------------------- souris
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = True
            self._pan_last = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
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
            self._panning = False
            self.unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    # --------------------------------------------------------------- dépôt
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if _image_paths(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if _image_paths(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        paths = _image_paths(event.mimeData())
        if not paths:
            event.ignore()
            return
        self.filesDropped.emit(paths, self.mapToScene(event.position().toPoint()))
        event.acceptProposedAction()
