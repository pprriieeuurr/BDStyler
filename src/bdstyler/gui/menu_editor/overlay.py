"""What the scene draws over the menu for the editor only (never in a picture of the disc)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen

from bdstyler.core.snapping import Line, guide_lines
from bdstyler.models import Guide, GuideOrientation

__all__ = ["GUIDE_COLOR", "HIT_COLOR", "GuidePreview", "paint_guides", "paint_hit_lines"]

#: The lines that a dragged element lies on: pink, which nothing else of the editor is.
HIT_COLOR = QColor("#ff2bd6")
#: The guides: cyan, apart from the pink of the lines hit, the green and amber of the safe areas
#: and the arrows of the links.
GUIDE_COLOR = QColor("#22d3ee")
_LABEL_BACKGROUND = QColor(8, 10, 14, 215)
_LABEL_PIXELS = 11


@dataclass(frozen=True, slots=True)
class GuidePreview:
    """A guide that is being made or moved with the mouse, and where it is for now."""

    orientation: GuideOrientation
    #: Where it is for now; ``None`` once the mouse has left the menu, where letting go removes a
    #: guide that was being moved and makes none.
    position: int | None
    #: The index of the guide that is being moved: it is not drawn where it was.
    replaces: int | None = None


def _segments(lines: Iterable[Line], frame: QRectF) -> list[QLineF]:
    """The ``lines`` as segments across the ``frame``."""
    return [
        QLineF(line.position, frame.top(), line.position, frame.bottom())
        if line.axis == "x"
        else QLineF(frame.left(), line.position, frame.right(), line.position)
        for line in lines
    ]


def _paint_lines(painter: QPainter, segments: list[QLineF], color: QColor) -> None:
    """The ``segments``, one device pixel thick whatever the zoom, crisp rather than spread."""
    if not segments:
        return
    painter.save()
    pen = QPen(color, 1.0)
    pen.setCosmetic(True)
    painter.setPen(pen)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    painter.drawLines(segments)
    painter.restore()


def paint_hit_lines(painter: QPainter, lines: Iterable[Line], frame: QRectF) -> None:
    """The ``lines`` across the ``frame``, one device pixel thick whatever the zoom."""
    _paint_lines(painter, _segments(lines, frame), HIT_COLOR)


def paint_guides(
    painter: QPainter,
    guides: Sequence[Guide],
    frame: QRectF,
    preview: GuidePreview | None = None,
    visible: QRectF | None = None,
) -> None:
    """The ``guides`` that are in the ``frame`` (as many as they attract, see
    :func:`~bdstyler.core.snapping.guide_lines`) and, when a guide is being made or moved, where it
    is for now with its position beside it. ``visible`` is the part of the menu on screen, where
    that position is written.
    """
    skipped = preview.replaces if preview is not None else None
    shown = [guide for index, guide in enumerate(guides) if index != skipped]
    made = (
        Guide(preview.orientation, preview.position)
        if preview is not None and preview.position is not None
        else None
    )
    lines = guide_lines([*shown, *([made] if made else [])], frame.width(), frame.height())
    _paint_lines(painter, _segments(lines, frame), GUIDE_COLOR)
    if made is not None and visible is not None:
        _paint_position(painter, made, visible.intersected(frame))


def _paint_position(painter: QPainter, guide: Guide, area: QRectF) -> None:
    """The position of the guide in menu pixels, beside it, at the top of ``area`` for a vertical
    guide and at its left for a horizontal one; in the pixels of the screen, not of the menu.
    """
    if area.isEmpty():
        return
    vertical = guide.orientation is GuideOrientation.VERTICAL
    anchor = (
        QPointF(guide.position, area.top()) if vertical else QPointF(area.left(), guide.position)
    )
    at = painter.worldTransform().map(anchor)
    painter.save()
    painter.resetTransform()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    font = painter.font()
    font.setPixelSize(_LABEL_PIXELS)
    painter.setFont(font)
    text = str(guide.position)
    metrics = QFontMetrics(font)
    width, height = metrics.horizontalAdvance(text) + 10, metrics.height() + 4
    # beside the line, below the top edge or above the line, inside the view whichever way
    box = (
        QRectF(at.x() + 6, at.y() + 6, width, height)
        if vertical
        else QRectF(at.x() + 6, at.y() - height - 4, width, height)
    )
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(_LABEL_BACKGROUND)
    painter.drawRoundedRect(box, 3, 3)
    painter.setPen(GUIDE_COLOR)
    painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
    painter.restore()
