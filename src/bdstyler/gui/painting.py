"""Painters of the menu elements.

Each function draws an element in a *local* frame: the origin (0, 0) is the top-left corner
of the element and its size is ``element.rect.width × element.rect.height``.
The same code serves the editor (``QGraphicsItem.paint``) and the compilation, which
rasterizes each button state into an RGBA image (``gui/menu_raster.py``): what the user sees
in the editor is therefore exactly what will be burned.

The effects of an element may draw beyond its size (:func:`bdstyler.core.effects.reach`): a shape
turned about its centre, a shadow, the outline of a text. What they are made of is worked out by
:mod:`bdstyler.core.effects`, which the renderer of the Android application
(:mod:`bdstyler.raster.menus`) follows as well: both draw the same.
"""

from __future__ import annotations

import math
from collections import OrderedDict
from collections.abc import Callable, Hashable, Iterator, Sequence
from dataclasses import replace
from functools import partial
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QFontInfo,
    QFontMetricsF,
    QIcon,
    QImage,
    QPaintDevice,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QTextLayout,
    QTextLine,
    QTextOption,
)

from bdstyler.core import effects
from bdstyler.core.thumbnail_area import (
    LINE_HEIGHT,
    frame_box,
    label_font,
    label_for,
    label_plate,
    layout_of,
    one_line_label,
    one_line_text,
    sign_is_cut,
    smallest_plate_letters,
    widest_border,
)
from bdstyler.encoders.ffmpeg import Frame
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
from bdstyler.models.shapes import (
    Point,
    button_figure,
    drawing,
    label_box,
    outline,
    quarter_box,
)

from .qt_utils import RASTER_FORMAT, load_pixmap, to_qcolor
from .thumbnail_painting import fill_outline, paint_frame, punch_hole

#: What stands for the movie behind a pop-up menu: dark as a movie is, but lighter than the bar
#: of the standard pop-up menu, which would not be seen on black.
_MOVIE_PLACE = QColor("#3b414c")
_MOVIE_PLACE_TEXT = QColor("#a7afbd")
_ALIGNMENTS = {
    TextAlign.LEFT: Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
    TextAlign.CENTER: Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
    TextAlign.RIGHT: Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
}
#: The share of the room that a line leaves free which is at its left.
_SHARES = {TextAlign.LEFT: 0.0, TextAlign.CENTER: 0.5, TextAlign.RIGHT: 1.0}
#: How far past an edge of its box the ink of a letter can go without showing as cut, in pixels.
_INK_SLACK = 0.5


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
    """The text, over its outline and its shadow."""
    if effects.has_underlay(element):
        hints = painter.renderHints()
        letters = partial(_text_mask, element, hints)
        _paint_underlays(painter, element, letters, _drawn(make_font(element.font), hints))
    _paint_letters(painter, element, to_qcolor(element.color))


def _drawn(font: QFont, hints: QPainter.RenderHint) -> Hashable:
    """The letters that Qt really draws: the font it finds for that family, and how smooth."""
    return font.key(), font.hintingPreference(), QFontInfo(font).family(), hints


def _paint_letters(painter: QPainter, element: TextElement, color: QColor) -> None:
    painter.save()
    painter.setPen(color)
    painter.setFont(make_font(element.font))
    area = QRectF(0, 0, element.rect.width, element.rect.height)
    painter.drawText(area, element.text, _wrapped(_ALIGNMENTS[element.align]))
    painter.restore()


def _laid_out(text: str, font: QFont, width: float) -> Iterator[tuple[QTextLine, str]]:
    """The lines in which ``drawText`` lays out ``text`` in ``width`` pixels, each with what it
    shows, without the spaces that end it.
    """
    layout = QTextLayout(text.replace("\n", "\u2028"), font)  # as drawText breaks it
    layout.setTextOption(_wrapped(Qt.AlignmentFlag.AlignLeft))
    units = text.encode("utf-16-le", "surrogatepass")  # Qt counts in UTF-16 units
    layout.beginLayout()
    while (line := layout.createLine()).isValid():
        line.setLineWidth(width)
        start = 2 * line.textStart()
        part = units[start : start + 2 * line.textLength()]
        yield line, part.decode("utf-16-le", "surrogatepass").rstrip()
    layout.endLayout()


def text_shows_whole(element: TextElement) -> bool:
    """Whether :func:`paint_text` shows the whole text of ``element``. Qt cuts what it draws at the
    box of the element when a line is wider than it, its slant counted, or when the lines are
    higher than it; the letters of every line then have to be inside the box. Else nothing is cut,
    even what goes a little past an edge.
    """
    font = make_font(element.font)
    metrics = QFontMetricsF(font)
    width, height = element.rect.width, element.rect.height
    share = _SHARES[element.align]
    # drawText: the first line at 0, the leading only between two lines, negative in some fonts
    top, widest = -metrics.leading(), 0.0
    inside = True
    for line, text in _laid_out(element.text, font, width):
        top = math.ceil(top + metrics.leading())  # a line starts on a whole pixel, as in drawText
        if text:  # a line without a letter has nothing to cut
            ink = metrics.tightBoundingRect(text)
            left = (width - line.horizontalAdvance()) * share
            baseline = top + line.ascent()
            inside = inside and (
                left + ink.left() >= -_INK_SLACK
                and left + ink.right() <= width + _INK_SLACK
                and baseline + ink.top() >= -_INK_SLACK
                and baseline + ink.bottom() <= height + _INK_SLACK
            )
        top += line.height()
        widest = max(widest, line.naturalTextWidth())
    return inside or (widest <= width and top <= height)


def words_box(element: TextElement) -> QRectF:
    """Where the lines of a text are in its box, which can be far larger; empty without words."""
    if not element.text.strip():
        return QRectF()
    area = QRectF(0, 0, element.rect.width, element.rect.height)
    flags = _ALIGNMENTS[element.align] | Qt.TextFlag.TextWordWrap
    metrics = QFontMetricsF(make_font(element.font))
    return metrics.boundingRect(area, int(flags), element.text)


def paint_shape(painter: QPainter, element: ShapeElement) -> None:
    """The shape, turned about its centre, over its shadow."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if effects.has_underlay(element):
        _paint_underlays(painter, element, partial(_shape_mask, element))
    if element.gradient or element.rotation % 90:
        _paint_figure(painter, element)
    else:
        # Upright, or turned by quarter turns: on whole pixels, in the box turned with it.
        width, height, x, y = quarter_box(element.rect.width, element.rect.height, element.rotation)
        if x or y:
            painter.translate(x, y)
        if element.shape in (ShapeKind.RECTANGLE, ShapeKind.ELLIPSE):
            _paint_box_shape(painter, element, width, height)
        else:
            _paint_polygon_shape(painter, element, width, height)
    painter.restore()


def _paint_figure(painter: QPainter, element: ShapeElement) -> None:
    """A shape turned by any angle, or filled with a gradient: its outlines, as a path."""
    made = effects.figure_of(element)
    painter.setPen(Qt.PenStyle.NoPen)
    if element.gradient:
        x, y, texture = _texture(painter, element, effects.pixel_box(made.area))
        # The pixels of the texture are those of the menu: its corner goes on that of its box.
        painter.setBrushOrigin(QPointF(x, y))
        painter.setBrush(QBrush(texture))
    else:
        painter.setBrush(to_qcolor(element.fill))
    painter.drawPath(shape_path([made.area]))
    if made.ring:
        painter.setBrush(to_qcolor(element.stroke_color))
        painter.drawPath(shape_path(made.ring))


def _paint_box_shape(painter: QPainter, element: ShapeElement, width: int, height: int) -> None:
    half = element.stroke_width / 2
    area = QRectF(0, 0, width, height).adjusted(half, half, -half, -half)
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


def _paint_polygon_shape(painter: QPainter, element: ShapeElement, width: int, height: int) -> None:
    color, ring = drawing(
        element.shape,
        width,
        height,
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


# --------------------------------------------------------------------------- #
# What the effects draw: layers under an element, the texture of a gradient
# --------------------------------------------------------------------------- #
#: A picture and where its corner is, from the corner of its element.
_Placed = tuple[int, int, QImage]
#: The most pixels of the texture of a gradient: beyond, a shape is far larger than any menu, and
#: its texture is only made for what the painter shows of it.
_LARGEST_TEXTURE = 8_000_000
#: The most pixels that the texture of a gradient has around what it fills: those of a menu shown
#: at a thirtieth of its size, smaller than the editor ever shows it.
_MOST_AROUND = 16


class _Recent:
    """The pictures made for the elements drawn last, by what they were made from: the editor
    draws an element again and again while it is moved, and its shadow does not change.

    The ones used least recently are forgotten beyond ``count`` of them, or ``room`` bytes.
    ``room`` bounds the memory, which a few pictures of large elements can fill. ``count`` bounds
    how many small ones pile up, and is far above what a menu needs (two for a shape over a
    shadow and filled with a gradient): a menu is painted in the same order every time, so a
    count smaller than what one menu needs would always have dropped the picture wanted next,
    and nothing would ever be found again.
    """

    def __init__(self, count: int = 1024, room: int = 96 * 1024 * 1024) -> None:
        self._count = count
        self._room = room
        self._size = 0
        self._kept: OrderedDict[Hashable, list[_Placed]] = OrderedDict()

    def of(self, key: Hashable, make: Callable[[], list[_Placed]]) -> list[_Placed]:
        """The pictures kept under ``key``; made by ``make``, and kept, if there are none."""
        found = self._kept.get(key)
        if found is not None:
            self._kept.move_to_end(key)
            return found
        made = self._kept[key] = make()
        self._size += self._weight(made)
        while len(self._kept) > 1 and (len(self._kept) > self._count or self._size > self._room):
            _, dropped = self._kept.popitem(last=False)
            self._size -= self._weight(dropped)
        return made

    @staticmethod
    def _weight(pictures: list[_Placed]) -> int:
        return sum(picture.sizeInBytes() for _, _, picture in pictures)


_RECENT = _Recent()


def _paint_underlays(
    painter: QPainter,
    element: TextElement | ShapeElement,
    mask: Callable[[int, int, int, int], bytes],
    drawn: Hashable = None,
) -> None:
    """Draws what is under an element: its shadow, the outline of its text
    (:func:`bdstyler.core.effects.underlays`), at whole pixels of the menu.

    ``mask`` gives the silhouette of the element as Qt draws it; ``drawn``: what that silhouette
    depends on and the model of the element does not tell.
    """
    layers = partial(effects.underlays, element, mask)
    _draw_layers(painter, ("under", effects.look(element), drawn), layers)


def _paint_label_underlays(
    painter: QPainter,
    button: Button,
    words: Callable[[QPainter, QColor], None],
    font: FontStyle,
    area: QRectF,
    laid: Hashable,
) -> None:
    """The outline and the shadow of the label of ``button``, under its letters, which ``words``
    draws with a painter in a color (:func:`bdstyler.core.effects.label_underlays`), cut to what
    the button covers, which is all that the disc holds of it.

    ``area``: the box that the letters are laid out in; ``laid``: what their places in it depend
    on, the font apart.
    """
    hints = painter.renderHints()
    box = area.left(), area.top(), area.right(), area.bottom()
    key = ("label", effects.label_look(button.style), box, _drawn(make_font(font), hints), laid)
    letters = partial(_words_mask, words, hints)
    layers = partial(effects.label_underlays, button.style, box, font.size, letters)
    covered, rect = button.footprint(), button.rect
    painter.save()
    painter.setClipRect(
        QRectF(covered.x - rect.x, covered.y - rect.y, covered.width, covered.height),
        Qt.ClipOperation.IntersectClip,
    )
    _draw_layers(painter, key, layers)
    painter.restore()


def _draw_layers(
    painter: QPainter, key: Hashable, layers: Callable[[], list[effects.Layer]]
) -> None:
    """Draws the layers under what is drawn next, at whole pixels of the menu: made by
    ``layers`` and kept under ``key``, which tells what they are made from.
    """

    def made() -> list[_Placed]:
        return [
            (layer.x, layer.y, _picture(layer.pixels, layer.width, layer.height))
            for layer in layers()
        ]

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)  # in a zoomed editor
    for x, y, picture in _RECENT.of(key, made):
        painter.drawImage(QPoint(x, y), picture)
    painter.restore()


def _text_mask(
    element: TextElement,
    hints: QPainter.RenderHint,
    left: int,
    top: int,
    width: int,
    height: int,
) -> bytes:
    """The silhouette of a text in a box (see :func:`bdstyler.core.effects.underlays`): its
    letters as a painter with these ``hints`` draws them.
    """

    def words(painter: QPainter, color: QColor) -> None:
        _paint_letters(painter, element, color)

    return _words_mask(words, hints, left, top, width, height)


def _words_mask(
    words: Callable[[QPainter, QColor], None],
    hints: QPainter.RenderHint,
    left: int,
    top: int,
    width: int,
    height: int,
) -> bytes:
    """How opaque each pixel of a box is once ``words`` has drawn letters on it in white, with a
    painter that has these ``hints``.
    """
    image, painter = _scratch(left, top, width, height)
    painter.setRenderHints(painter.renderHints(), False)
    painter.setRenderHints(hints, True)
    words(painter, QColor(Qt.GlobalColor.white))
    painter.end()
    return _opacity(image)


def _shape_mask(element: ShapeElement, left: int, top: int, width: int, height: int) -> bytes:
    """The silhouette of a shape in a box: its edge, the stroke included, filled."""
    image, painter = _scratch(left, top, width, height)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    outer = shape_path([effects.figure_of(element).outer])
    painter.fillPath(outer, QColor(Qt.GlobalColor.white))
    painter.end()
    return _opacity(image)


def _texture(painter: QPainter, element: ShapeElement, box: tuple[int, int, int, int]) -> _Placed:
    """The colors of the gradient of a shape, pixel by pixel, over ``box`` (left, top, right and
    bottom, from the corner of the element) and the pixels around it that the painter takes
    colors from (:func:`_taken_around`), to fill it with.

    A texture repeats itself: without these pixels, the edge of what is filled would take some
    of the color of the opposite edge.
    """
    left, top, right, bottom = box
    if (right - left) * (bottom - top) > _LARGEST_TEXTURE:
        seen = _in_sight(painter).toAlignedRect()
        left, top = max(left, seen.x()), max(top, seen.y())
        right, bottom = min(right, seen.x() + seen.width()), min(bottom, seen.y() + seen.height())
    colors = effects.gradient_of(element)
    around = _taken_around(painter)
    left, top = left - around, top - around
    width, height = max(1, right + around - left), max(1, bottom + around - top)

    def made() -> list[_Placed]:
        return [(left, top, _picture(colors.texture(left, top, width, height), width, height))]

    return _RECENT.of(("texture", colors, left, top, width, height), made)[0]


def _taken_around(painter: QPainter) -> int:
    """How many pixels beyond what it fills with a texture ``painter`` takes colors from.

    A pixel of its device that the edge of a shape goes through takes the color found at its
    middle, as far as half of it out of the shape, and a painter that smooths mixes the pixels
    of the texture on either side of that point: one pixel of the menu when the painter shows
    the menu at its size or larger, more when it shows it smaller, as the editor mostly does.
    """
    shown = painter.combinedTransform()
    scale = min(math.hypot(shown.m11(), shown.m12()), math.hypot(shown.m21(), shown.m22()))
    if scale <= 0:
        return 1
    # A scale that misses one by a hair, as a turned painter gives it, asks no pixel more.
    return min(_MOST_AROUND, math.ceil(round(0.5 / scale + 0.5, 6)))


def _picture(pixels: bytes, width: int, height: int) -> QImage:
    """A picture of :mod:`bdstyler.core.effects` (four bytes a pixel, the colors multiplied by the
    opacity) as an image that keeps its own pixels.
    """
    return QImage(pixels, width, height, 4 * width, RASTER_FORMAT).copy()


def _scratch(left: int, top: int, width: int, height: int) -> tuple[QImage, QPainter]:
    """An empty picture of a box given from the corner of an element, and a painter that draws on
    it in the frame of that element.
    """
    image = QImage(width, height, RASTER_FORMAT)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.translate(-left, -top)
    return image, painter


def _opacity(image: QImage) -> bytes:
    """How opaque each pixel of a picture in :data:`RASTER_FORMAT` is: a byte a pixel, row by
    row.
    """
    width, height, stride = image.width(), image.height(), image.bytesPerLine()
    data = bytes(image.constBits())
    if stride != 4 * width:  # lines possibly padded: tighten them
        data = b"".join(data[row * stride : row * stride + 4 * width] for row in range(height))
    return data[3 : 4 * width * height : 4]


def _in_sight(painter: QPainter) -> QRectF:
    """What the device of ``painter`` shows, in the frame it draws in.

    The window of the painter is all that its device shows, in the units that its own transform
    leads to: however many pixels the screen has for one of them, and wherever a widget is in
    the window of the application. An image that was given a pixel ratio shows less than its
    window tells, never more.
    """
    inverse, found = painter.worldTransform().inverted()
    if not found:
        return QRectF()
    return inverse.mapRect(QRectF(painter.window()))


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
    # The font of the system, not the one the application was given: the interface sets its own
    # on the whole application, and the marker is burned on the disc where a picture is missing,
    # which is the same disc whatever the font of the window.
    font = QFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont))
    font.setPixelSize(max(12, min(28, round(area.height() / 6))))
    painter.setFont(font)
    painter.drawText(area, message, _wrapped(Qt.AlignmentFlag.AlignCenter))
    painter.restore()


def paint_movie_place(painter: QPainter, area: QRectF) -> None:
    """The place of the movie behind a pop-up menu, in the editor and in the previews (never on a
    disc): opaque and dark whatever the background of that menu, which the disc does not have,
    and it says what will be there.
    """
    painter.save()
    painter.fillRect(area, _MOVIE_PLACE)
    font = QFont(painter.font())
    font.setPixelSize(max(1, round(area.height() / 30)))
    painter.setFont(font)
    painter.setPen(_MOVIE_PLACE_TEXT)
    # High on the picture: a pop-up menu is nearly always at its bottom.
    band = QRectF(area.left(), area.top() + area.height() * 0.1, area.width(), area.height() * 0.12)
    painter.drawText(
        band,
        tr("Le film est ici, derrière le menu pop-up"),
        _wrapped(Qt.AlignmentFlag.AlignCenter),
    )
    painter.restore()


def paint_image(painter: QPainter, element: ImageElement) -> None:
    area = QRectF(0, 0, element.rect.width, element.rect.height)
    pixmap = load_pixmap(element.path)
    if pixmap is None:
        name = Path(element.path).name if element.path else tr("aucune image")
        paint_missing(painter, area, tr("Image introuvable\n{name}").format(name=name))
    elif element.opacity >= 100:
        draw_pixmap_fitted(painter, pixmap, area, element.fit)
    elif element.opacity > 0:
        painter.save()
        painter.setOpacity(painter.opacity() * element.opacity / 100)
        draw_pixmap_fitted(painter, pixmap, area, element.fit)
        painter.restore()


def _paint_thumbnail_placeholder(painter: QPainter, area: QRectF) -> None:
    """The play sign, where the picture of a video is not (yet, or at all): a dark rounded box
    with a triangle in it.
    """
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


def _label_size(label: str, font: FontStyle, width: float, one_line: bool = False) -> QSizeF:
    """What the lines of ``label`` in ``font`` take once wrapped to ``width``, as ``drawText``
    wraps them: the width of the widest and the height of all. ``one_line``: the label is one
    line already, which is not wrapped.
    """
    flags = Qt.AlignmentFlag.AlignCenter.value
    if not one_line:
        flags |= Qt.TextFlag.TextWordWrap.value
    room = QRectF(0, 0, max(width, 1.0), 100_000)
    return QFontMetricsF(make_font(font)).boundingRect(room, flags, label).size()


def _paint_button_picture(
    painter: QPainter, button: Button, state: ButtonState, inside: QPainterPath
) -> None:
    """The picture that a button shows in ``state``, if it has one that can be read, fitted to
    the whole button and cut to the outline of its fill (``inside``); nothing else, so that
    the plain box stays where the file is missing or damaged.
    """
    pixmap = load_pixmap(button.style.image_for(state))
    if pixmap is None:
        return
    painter.save()
    # Within the clip that the painter already has: the editor and the sidebar draw in one.
    painter.setClipPath(inside, Qt.ClipOperation.IntersectClip)
    whole = QRectF(0, 0, button.rect.width, button.rect.height)
    draw_pixmap_fitted(painter, pixmap, whole, button.style.image_fit)
    painter.restore()


def _plate_lines(
    label: str, font: QFont, width: float, device: QPaintDevice
) -> tuple[QTextLayout, list[QTextLine]]:
    """The lines of ``label`` once wrapped to ``width``, as ``drawText`` wraps them, and the
    layout that holds them.
    """
    # a line break of the label is a line separator to QTextLayout, as drawText takes it
    layout = QTextLayout(label.replace("\n", "\u2028"), font, device)
    layout.setTextOption(_wrapped(Qt.AlignmentFlag.AlignHCenter))
    lines: list[QTextLine] = []
    layout.beginLayout()
    while (line := layout.createLine()).isValid():
        line.setLineWidth(width)
        lines.append(line)
    layout.endLayout()
    return layout, lines


def _spread(lines: Sequence[QTextLine], font: QFont, pitch: float, device: QPaintDevice) -> bool:
    """Whether ``drawText`` sets ``lines`` further than ``pitch`` apart: a font whose lines are
    higher (Segoe UI, Comic Sans), or one that adds room between them (Nirmala Text, Gabriola).
    """
    leading = max(QFontMetricsF(font, device).leading(), 0.0)
    return any(line.height() + leading > pitch for line in lines)


def _plate_holds(button: Button, font: FontStyle, area: QRectF, device: QPaintDevice) -> bool:
    """Whether ``area``, the text area of the plate, holds the label of ``button`` whole in
    ``font``, its lines as :func:`_paint_label_plate` sets them.
    """
    made = make_font(font)
    _, lines = _plate_lines(button.label, made, area.width(), device)
    if any(line.naturalTextWidth() > area.width() for line in lines):
        return False
    pitch = LINE_HEIGHT * font.size
    if _spread(lines, made, pitch, device):
        return pitch * len(lines) <= area.height()
    # as drawText sets them, which starts each line on a whole pixel
    return _label_size(button.label, font, area.width()).height() <= area.height()


def _plate_letters(button: Button, area: QRectF, device: QPaintDevice) -> FontStyle:
    """The letters of the label of ``button`` on its plate: those of ``label_font``, made smaller
    still while Qt needs more room than the core counted (a font wider than its estimate, such as
    Verdana), down to the same smallest size.
    """
    font = label_font(button)
    if _plate_holds(button, font, area, device):
        return font
    low, high = smallest_plate_letters(button), font.size - 1
    while low < high:  # what fits at a size fits at any smaller one
        middle = (low + high + 1) // 2
        if _plate_holds(button, replace(font, size=middle), area, device):
            low = middle
        else:
            high = middle - 1
    return replace(font, size=low)


def _paint_label_plate(painter: QPainter, button: Button, state: ButtonState) -> None:
    """The plate of a label placed apart from the picture (``thumbnail_area.label_plate``), from
    the corner of the picture box: the fill of the state and its border, as those of a rectangle
    button with the same corners, then the label in the color of the text of the state, centred,
    cut at the text area of the plate; a label higher than that area is written from its top.
    """
    plate = label_plate(button)
    if plate is None:
        return
    style = button.style.for_state(state)
    half = style.border_width / 2
    box = QRectF(plate.box.left, plate.box.top, plate.box.width, plate.box.height)
    body = box.adjusted(half, half, -half, -half)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(to_qcolor(style.fill)))
    painter.drawRoundedRect(body, plate.radius, plate.radius)
    if style.border_width > 0:
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(to_qcolor(style.border_color), style.border_width))
        painter.drawRoundedRect(body, plate.radius, plate.radius)
    if plate.text is None:
        return
    area = QRectF(plate.text.left, plate.text.top, plate.text.width, plate.text.height)
    font = _plate_letters(button, area, painter.device())
    higher = _label_size(button.label, font, area.width()).height() > area.height()
    words = partial(_plate_words, area=area, label=button.label, font=font, higher=higher, box=box)
    if effects.label_has_underlay(button.style):
        # lines set closer than drawText would may go a little above and below the text area
        _paint_label_underlays(
            painter, button, words, font, box, (button.label, higher, area.getRect())
        )
    words(painter, to_qcolor(style.text_color))


def _plate_words(
    painter: QPainter,
    color: QColor,
    *,
    area: QRectF,
    label: str,
    font: FontStyle,
    higher: bool,
    box: QRectF,
) -> None:
    """The letters of a label on its plate ``box``, laid out in its text ``area``; ``higher``:
    they do not fit there, and are written from its top.
    """
    painter.setPen(color)
    painter.setFont(make_font(font))
    pitch = LINE_HEIGHT * font.size
    if higher and _paint_close_lines(painter, area, label, make_font(font), pitch, box):
        return
    down = Qt.AlignmentFlag.AlignTop if higher else Qt.AlignmentFlag.AlignVCenter
    painter.drawText(area, label, _wrapped(Qt.AlignmentFlag.AlignHCenter | down))


def _paint_close_lines(
    painter: QPainter, area: QRectF, label: str, font: QFont, pitch: float, plate: QRectF
) -> bool:
    """The text of a plate whose font takes more than ``pitch`` a line (:func:`_spread`: Segoe UI,
    Comic Sans, the font that stands in for one without a character of it), its lines ``pitch``
    apart: that is what the core counts to fit a text to its plate
    (:data:`~bdstyler.core.thumbnail_area.LINE_HEIGHT`), as the other renderer lays its lines.
    Centred, or from the top where the lines do not fit, and cut at the text area (and by as much
    above and below it as a line is higher than ``pitch``, never past ``plate``). ``False``, and
    nothing drawn: ``drawText`` sets them no further apart.
    """
    layout, lines = _plate_lines(label, font, area.width(), painter.device())
    if not _spread(lines, font, pitch, painter.device()):
        return False
    excess = max(max(line.height() for line in lines) - pitch, 0.0)
    room = area.height() - pitch * len(lines)
    top = max(room / 2, 0.0)
    for number, line in enumerate(lines):
        # each line in its slot, what it takes more on both sides of it
        line.setPosition(QPointF(0, top + number * pitch - (line.height() - pitch) / 2))
    # a clip of the painter: QTextLayout only leaves out the lines that are wholly outside its own
    painter.save()
    clip = area.adjusted(0, -excess / 2, 0, excess / 2).intersected(plate)
    painter.setClipRect(clip, Qt.ClipOperation.IntersectClip)
    layout.draw(painter, area.topLeft())
    painter.restore()
    return True


def paint_button(
    painter: QPainter,
    button: Button,
    state: ButtonState = ButtonState.NORMAL,
    *,
    frame: Frame | None = None,
    hole: bool = False,
) -> None:
    """Draws a button in one of its three states (normal, selected, activated): its fill, the
    picture that it has in that state, its border, then its label. The fill, the pictures and the
    border follow the shape of the button.

    A button that shows a video has a box for it in the top of its content (``thumbnail_area``).
    There it shows the play sign; or, over the fill and the picture and under the border, the
    picture of the video if ``frame`` is the one for that box (the editor, the previews); or,
    with ``hole``, nothing: the pixels are made transparent, which is what the disc carries, the
    picture of the video being in the background of its menu. Not both. A ``frame`` of another
    size is not drawn, and the sign stays. Nothing here ever asks for a picture: the caller has it.

    The box of the picture is at the origin of the painter. A label placed apart from the picture
    is drawn on its plate (:func:`_paint_label_plate`), which may go beyond that box, to the left
    and above it too: the button covers its ``footprint``.
    """
    if frame is not None and hole:
        raise ValueError("a button shows the picture of its video or a hole in its place, not both")
    style = button.style.for_state(state)
    width, height = button.rect.width, button.rect.height
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # The fill, the picture over it, the border over both: the border of a pen is drawn apart.
    half = style.border_width / 2
    body = QRectF(0, 0, width, height).adjusted(half, half, -half, -half)
    radius = button.style.corner_radius
    shape = button.style.shape
    painter.setBrush(QBrush(to_qcolor(style.fill)))
    painter.setPen(Qt.PenStyle.NoPen)
    inside = fill_outline(button, style.border_width)
    if shape is ShapeKind.RECTANGLE:
        painter.drawRoundedRect(body, radius, radius)
    else:  # polygons, as the other renderer fills them
        painter.drawPath(inside)
    _paint_button_picture(painter, button, state, inside)
    layout = layout_of(button)
    shown = False  # the picture of the video, or its hole, is where the sign would be
    if layout is not None and layout.box is not None:
        if frame is not None and (box := frame_box(button, frame)) is not None:
            paint_frame(painter, button, frame, box)
            shown = True
        elif hole:
            punch_hole(painter, layout.box)
            shown = True
    # beyond the round corners of the button, the play sign is cut and goes under the border, as
    # a picture does
    cut = layout is not None and not shown and sign_is_cut(button, layout.sign)
    if layout is not None and cut:
        sign = layout.sign
        painter.save()
        painter.setClipPath(
            fill_outline(button, widest_border(button.style)), Qt.ClipOperation.IntersectClip
        )
        _paint_thumbnail_placeholder(painter, QRectF(sign.left, sign.top, sign.width, sign.height))
        painter.restore()
    if style.border_width > 0:
        if shape is ShapeKind.RECTANGLE:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(to_qcolor(style.border_color), style.border_width))
            painter.drawRoundedRect(body, radius, radius)
        else:
            made = button_figure(shape, width, height, radius, style.border_width)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(to_qcolor(style.border_color))
            painter.drawPath(shape_path(made.ring))

    if layout is not None and button.label_rect is not None:  # the label is apart from the box
        if not shown and not cut:
            sign = layout.sign
            _paint_thumbnail_placeholder(
                painter, QRectF(sign.left, sign.top, sign.width, sign.height)
            )
        _paint_label_plate(painter, button, state)
        painter.restore()
        return

    font = label_font(button)
    label = button.label
    option = _wrapped(Qt.AlignmentFlag.AlignCenter)
    one_line = one_line_label(button)
    if layout is None:
        padding = max(8.0, style.border_width + 4.0)
        size = _label_size(button.label, font, width - 2 * padding)
        placed = label_box(shape, width, height, padding, size.height(), size.width())
        left, top, right, bottom = placed
        label_area = QRectF(left, top, right - left, bottom - top)
    else:
        if not shown and not cut:  # drawn over the border, as it always was
            sign = layout.sign
            _paint_thumbnail_placeholder(
                painter, QRectF(sign.left, sign.top, sign.width, sign.height)
            )
        if one_line:  # the first line only
            line = one_line_text(label)
            label = _first_line(line, make_font(font), layout.label.width, painter.device())
            # measured as one line: drawText, which rounds a width otherwise now and then, must
            # not wrap it once more
            option.setWrapMode(QTextOption.WrapMode.NoWrap)
        # taller than counted if the font takes more, so that a shape does not cut the label
        size = _label_size(label, font, layout.label.width, one_line)
        area = label_for(button, layout, size.height(), size.width())
        label_area = QRectF(area.left, area.top, area.width, area.height)
    words = partial(_button_words, area=label_area, label=label, font=font, option=option)
    if effects.label_has_underlay(button.style) and label:
        _paint_label_underlays(painter, button, words, font, label_area, (label, option.wrapMode()))
    words(painter, to_qcolor(style.text_color))
    painter.restore()


def _button_words(
    painter: QPainter,
    color: QColor,
    *,
    area: QRectF,
    label: str,
    font: FontStyle,
    option: QTextOption,
) -> None:
    """The letters of a label inside the box of its button."""
    painter.setPen(color)
    painter.setFont(make_font(font))
    painter.drawText(area, label, option)
