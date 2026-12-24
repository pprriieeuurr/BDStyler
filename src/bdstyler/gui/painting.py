"""Painters of the menu elements.

Each function draws an element in a *local* frame: the origin (0, 0) is the top-left corner
of the element and its size is ``element.rect.width × element.rect.height``.
The same code serves the editor (``QGraphicsItem.paint``) and the compilation, which
rasterizes each button state into an RGBA image (``gui/menu_raster.py``): what the user sees
in the editor is therefore exactly what will be burned.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QIcon,
    QPaintDevice,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QTextLayout,
    QTextOption,
)

from bdstyler.core.thumbnail_area import label_font, one_line_label, one_line_text
from bdstyler.i18n import tr
from bdstyler.models import (
    Button,
    ButtonState,
    FitMode,
    FontStyle,
    ImageElement,
    MenuElement,
    ShapeElement,
    ShapeKind,
    TextAlign,
    TextElement,
)
from bdstyler.models.shapes import Point, drawing, outline

from .qt_utils import load_pixmap, to_qcolor

_ALIGNMENTS = {
    TextAlign.LEFT: Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
    TextAlign.CENTER: Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
    TextAlign.RIGHT: Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
}


def make_font(style: FontStyle) -> QFont:
    """Qt font; the size is in *pixels* (the menu is a graphics plane in pixels)."""
    font = QFont(style.family)
    font.setPixelSize(style.size)
    font.setBold(style.bold)
    font.setItalic(style.italic)
    return font


def _wrapped(alignment: Qt.AlignmentFlag) -> QTextOption:
    option = QTextOption(alignment)
    option.setWrapMode(QTextOption.WrapMode.WordWrap)
    return option


def _first_line(text: str, font: QFont, width: float, device: QPaintDevice) -> str:
    """The first line of ``text``, which holds no line break, as ``drawText`` wraps it in
    ``width`` pixels: ``text`` itself if it fits, its last spaces counted, else its first line
    without the spaces that end it.
    """
    layout = QTextLayout(text, font, device)
    layout.setTextOption(_wrapped(Qt.AlignmentFlag.AlignCenter))
    layout.beginLayout()
    line = layout.createLine()
    if line.isValid():
        line.setLineWidth(width)
    layout.endLayout()
    if not line.isValid():
        return text
    # Qt counts in UTF-16 units: a character beyond the basic plane (an emoji) takes two.
    units = text.encode("utf-16-le", "surrogatepass")
    end = 2 * (line.textStart() + line.textLength())
    if end >= len(units) and QFontMetricsF(font, device).horizontalAdvance(text) <= width:
        return text  # as it is: drawText centres a text of one line with its last spaces
    # The spaces at the end of a line that wraps, or that go past the room, do not count: drawn
    # without wrapping, they would move the line to the left and cut its first letters.
    return units[:end].decode("utf-16-le", "surrogatepass").rstrip(" ")


def paint_element(
    painter: QPainter, element: MenuElement, state: ButtonState = ButtonState.NORMAL
) -> None:
    """Draws any element; ``state`` only concerns buttons."""
    if isinstance(element, Button):
        paint_button(painter, element, state)
    elif isinstance(element, TextElement):
        paint_text(painter, element)
    elif isinstance(element, ImageElement):
        paint_image(painter, element)
    else:
        paint_shape(painter, element)


def paint_text(painter: QPainter, element: TextElement) -> None:
    painter.save()
    painter.setPen(to_qcolor(element.color))
    painter.setFont(make_font(element.font))
    area = QRectF(0, 0, element.rect.width, element.rect.height)
    painter.drawText(area, element.text, _wrapped(_ALIGNMENTS[element.align]))
    painter.restore()


def paint_shape(painter: QPainter, element: ShapeElement) -> None:
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if element.shape in (ShapeKind.RECTANGLE, ShapeKind.ELLIPSE):
        _paint_box_shape(painter, element)
    else:
        _paint_polygon_shape(painter, element)
    painter.restore()


def _paint_box_shape(painter: QPainter, element: ShapeElement) -> None:
    half = element.stroke_width / 2
    area = QRectF(0, 0, element.rect.width, element.rect.height).adjusted(half, half, -half, -half)
    painter.setBrush(QBrush(to_qcolor(element.fill)))
    if element.stroke_width > 0:
        painter.setPen(QPen(to_qcolor(element.stroke_color), element.stroke_width))
    else:
        painter.setPen(Qt.PenStyle.NoPen)
    if element.shape is ShapeKind.ELLIPSE:
        painter.drawEllipse(area)
    elif element.corner_radius > 0:
        painter.drawRoundedRect(area, element.corner_radius, element.corner_radius)
    else:
        painter.drawRect(area)


def _paint_polygon_shape(painter: QPainter, element: ShapeElement) -> None:
    color, ring = drawing(
        element.shape,
        element.rect.width,
        element.rect.height,
        element.corner_radius,
        element.rotation,
        element.stroke_width,
    )
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(to_qcolor(element.fill))
    painter.drawPath(shape_path([color]))
    if ring:
        painter.setBrush(to_qcolor(element.stroke_color))
        painter.drawPath(shape_path(ring))


#: The height of the icon of the shapes that are wider than tall, for 16 wide.
_ICON_HEIGHTS = {
    ShapeKind.RECTANGLE: 12,
    ShapeKind.ELLIPSE: 12,
    ShapeKind.HEXAGON: 14,
    ShapeKind.HEART: 14,
    ShapeKind.ARROW: 12,
    ShapeKind.PARALLELOGRAM: 11,
    ShapeKind.BANNER: 9,
    ShapeKind.SPEECH_BUBBLE: 14,
}


def shape_icon(shape: ShapeKind, color: str) -> QIcon:
    """A small picture of ``shape``, filled with ``color``, for the menus."""
    width, height = 16, _ICON_HEIGHTS.get(shape, 16)
    radius = {ShapeKind.RECTANGLE: 2, ShapeKind.SPEECH_BUBBLE: 3}.get(shape, 0)
    path = shape_path([outline(shape, width, height, radius=radius)])
    icon = QIcon()
    for scale in (1, 2):
        pixmap = QPixmap(20 * scale, 20 * scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(scale, scale)
        painter.translate((20 - width) / 2, (20 - height) / 2)
        painter.fillPath(path, to_qcolor(color))
        painter.end()
        icon.addPixmap(pixmap)
    return icon


def shape_path(outlines: Sequence[Sequence[Point]]) -> QPainterPath:
    """The outlines of :mod:`bdstyler.models.shapes` as a Qt path, filled like theirs."""
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.WindingFill)
    for points in outlines:
        path.addPolygon(QPolygonF([QPointF(x, y) for x, y in points]))
        path.closeSubpath()
    return path


def draw_pixmap_fitted(painter: QPainter, pixmap: QPixmap, target: QRectF, fit: FitMode) -> None:
    """Draws ``pixmap`` into ``target`` according to the fit mode."""
    source = QRectF(pixmap.rect())
    if source.isEmpty() or target.isEmpty():
        return
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    if fit is FitMode.STRETCH:
        painter.drawPixmap(target, pixmap, source)
    elif fit is FitMode.CONTAIN:
        scale = min(target.width() / source.width(), target.height() / source.height())
        width, height = source.width() * scale, source.height() * scale
        dest = QRectF(
            target.x() + (target.width() - width) / 2,
            target.y() + (target.height() - height) / 2,
            width,
            height,
        )
        painter.drawPixmap(dest, pixmap, source)
    else:  # COVER: fill the frame and crop the source
        scale = max(target.width() / source.width(), target.height() / source.height())
        visible_w, visible_h = target.width() / scale, target.height() / scale
        cropped = QRectF(
            (source.width() - visible_w) / 2,
            (source.height() - visible_h) / 2,
            visible_w,
            visible_h,
        )
        painter.drawPixmap(target, pixmap, cropped)
    painter.restore()


def paint_missing(painter: QPainter, area: QRectF, message: str) -> None:
    """Hatched "missing media" marker (the file may have been moved or deleted)."""
    painter.save()
    painter.setBrush(QBrush(QColor(255, 255, 255, 40), Qt.BrushStyle.BDiagPattern))
    pen = QPen(QColor(255, 255, 255, 120), 1, Qt.PenStyle.DashLine)
    pen.setCosmetic(True)
    painter.setPen(pen)
    painter.drawRect(area)
    painter.setPen(QColor(255, 255, 255, 200))
    font = QFont()
    font.setPixelSize(max(12, min(28, round(area.height() / 6))))
    painter.setFont(font)
    painter.drawText(area, message, _wrapped(Qt.AlignmentFlag.AlignCenter))
    painter.restore()


def paint_image(painter: QPainter, element: ImageElement) -> None:
    area = QRectF(0, 0, element.rect.width, element.rect.height)
    pixmap = load_pixmap(element.path)
    if pixmap is None:
        name = Path(element.path).name if element.path else tr("aucune image")
        paint_missing(painter, area, tr("Image introuvable\n{name}").format(name=name))
    else:
        draw_pixmap_fitted(painter, pixmap, area, element.fit)


def _paint_thumbnail_placeholder(painter: QPainter, area: QRectF) -> None:
    """Video thumbnail: the real frame will be extracted by ffmpeg at compile time."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 140))
    painter.drawRoundedRect(area, 6, 6)
    size = min(area.width(), area.height()) * 0.3
    cx, cy = area.center().x(), area.center().y()
    triangle = QPolygonF(
        [
            QPointF(cx - size * 0.4, cy - size / 2),
            QPointF(cx - size * 0.4, cy + size / 2),
            QPointF(cx + size * 0.6, cy),
        ]
    )
    painter.setBrush(QColor(255, 255, 255, 210))
    painter.drawPolygon(triangle)


def paint_button(
    painter: QPainter, button: Button, state: ButtonState = ButtonState.NORMAL
) -> None:
    """Draws a button in one of its three states (normal, selected, activated)."""
    style = button.style.for_state(state)
    width, height = button.rect.width, button.rect.height
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    half = style.border_width / 2
    body = QRectF(0, 0, width, height).adjusted(half, half, -half, -half)
    painter.setBrush(QBrush(to_qcolor(style.fill)))
    if style.border_width > 0:
        painter.setPen(QPen(to_qcolor(style.border_color), style.border_width))
    else:
        painter.setPen(Qt.PenStyle.NoPen)
    radius = button.style.corner_radius
    painter.drawRoundedRect(body, radius, radius)

    padding = max(8.0, style.border_width + 4.0)
    content = QRectF(0, 0, width, height).adjusted(padding, padding / 2, -padding, -padding / 2)
    label_area = content
    if button.thumbnail_title_id is not None:
        thumb = QRectF(content.left(), content.top(), content.width(), content.height() * 0.62)
        _paint_thumbnail_placeholder(painter, thumb)
        label_area = QRectF(
            content.left(),
            thumb.bottom() + 4,
            content.width(),
            content.bottom() - thumb.bottom() - 4,
        )
    painter.setPen(to_qcolor(style.text_color))
    font = make_font(label_font(button))
    painter.setFont(font)
    label = button.label
    option = _wrapped(Qt.AlignmentFlag.AlignCenter)
    if one_line_label(button):
        label = _first_line(one_line_text(label), font, label_area.width(), painter.device())
        # measured as one line: drawText, which rounds a width otherwise now and then, must not
        # wrap it once more
        option.setWrapMode(QTextOption.WrapMode.NoWrap)
    painter.drawText(label_area, label, option)
    painter.restore()
