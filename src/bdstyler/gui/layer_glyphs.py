"""The small pictures of the layers panel: the kind of a layer, its eye and its lock.

Each one is drawn with the pen of the row, around a centre, in a square of about 16 pixels, so
that it takes the color of the text (selected, dimmed, in any theme) and needs no image file.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from bdstyler.models import ElementKind

from .layer_rows import Toggle

__all__ = ["paint_eye", "paint_kind", "paint_lock"]

#: How strongly each state is drawn: an eye that is open and a lock that is closed stand out. The
#: faintest, which one clicks as well, keeps 3:1 on the rows of the panel.
_EYE_ALPHA = {Toggle.ON: 0.85, Toggle.MIXED: 0.75, Toggle.OFF: 0.7}
_LOCK_ALPHA = {Toggle.ON: 0.95, Toggle.MIXED: 0.75, Toggle.OFF: 0.7}


def _start(painter: QPainter, center: QPointF, color: QColor, alpha: float) -> QColor:
    """Saves the painter, centres it, sets the pen; returns the color of the strokes."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(center)
    stroke = QColor(color)
    stroke.setAlphaF(color.alphaF() * alpha)
    pen = QPen(stroke, 1.4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    return stroke


def paint_kind(painter: QPainter, kind: ElementKind | None, center: QPointF, color: QColor) -> None:
    """The kind of a row: a letter for a text, a landscape for an image, a circle for a shape, a
    pill for a button; ``None``, a group, is two squares one over the other.
    """
    stroke = _start(painter, center, color, 0.8)
    if kind is ElementKind.TEXT:
        painter.drawLine(QPointF(-5, -5), QPointF(5, -5))
        painter.drawLine(QPointF(0, -5), QPointF(0, 5.5))
        painter.drawLine(QPointF(-2, 5.5), QPointF(2, 5.5))
    elif kind is ElementKind.IMAGE:
        painter.drawRoundedRect(QRectF(-6.5, -5.5, 13, 11), 1.5, 1.5)
        painter.drawPolyline([QPointF(-6, 4), QPointF(-2, -0.5), QPointF(1, 2.5), QPointF(3, 0.5)])
        painter.setBrush(stroke)
        painter.drawEllipse(QPointF(3.5, -2.5), 1, 1)
    elif kind is ElementKind.SHAPE:
        painter.drawEllipse(QPointF(0, 0), 6, 6)
    elif kind is ElementKind.BUTTON:
        painter.drawRoundedRect(QRectF(-7.5, -5, 15, 10), 5, 5)
        painter.drawLine(QPointF(-3, 0), QPointF(3, 0))
    else:
        painter.drawRect(QRectF(-6.5, -6.5, 8.5, 8.5))
        painter.drawRect(QRectF(-2, -2, 8.5, 8.5))
    painter.restore()


def paint_eye(painter: QPainter, state: Toggle, center: QPointF, color: QColor) -> None:
    """An eye: open with its pupil when shown, crossed out when hidden, with a dash instead of
    the pupil for a group of which only some members are shown.
    """
    stroke = _start(painter, center, color, _EYE_ALPHA[state])
    outline = QPainterPath(QPointF(-7.5, 0))
    outline.quadTo(QPointF(0, -8.5), QPointF(7.5, 0))
    outline.quadTo(QPointF(0, 8.5), QPointF(-7.5, 0))
    painter.drawPath(outline)
    if state is Toggle.ON:
        painter.setBrush(stroke)
        painter.drawEllipse(QPointF(0, 0), 2.3, 2.3)
    elif state is Toggle.MIXED:
        painter.drawLine(QPointF(-3, 0), QPointF(3, 0))
    else:
        painter.drawLine(QPointF(-6, 6), QPointF(6, -6))
    painter.restore()


def paint_lock(painter: QPainter, state: Toggle, center: QPointF, color: QColor) -> None:
    """A padlock: closed with its keyhole when locked, open when not (faint), closed with a dash
    for a group of which only some members are locked.
    """
    stroke = _start(painter, center, color, _LOCK_ALPHA[state])
    lift = 2.5 if state is Toggle.OFF else 0.0  # an open lock raises its shackle
    shackle = QPainterPath(QPointF(-3, -1.5))
    shackle.lineTo(-3, -3.5 - lift)
    shackle.arcTo(QRectF(-3, -6.5 - lift, 6, 6), 180, -180)
    if state is not Toggle.OFF:
        shackle.lineTo(3, -1.5)
    painter.drawPath(shackle)
    painter.drawRoundedRect(QRectF(-5, -1.5, 10, 8), 1.6, 1.6)
    if state is Toggle.ON:
        painter.setBrush(stroke)
        painter.drawEllipse(QPointF(0, 2.5), 1.1, 1.1)
    elif state is Toggle.MIXED:
        painter.drawLine(QPointF(-2, 2.5), QPointF(2, 2.5))
    painter.restore()
