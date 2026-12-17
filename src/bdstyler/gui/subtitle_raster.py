"""Rendering of text subtitles as images, for the disc's PGS stream.

:func:`render_screen` draws a subtitle screen (:class:`bdstyler.subtitles.Screen`, one or
several blocks of styled lines) at its place in the video picture and returns the useful
area as RGBA, with its position. Convention expected by ``bdmv/pgs.py``: **white** text,
**black** outline, antialiased in gray — never with ClearType, whose red channel alone the
stream would keep: see :data:`~bdstyler.gui.qt_utils.RASTER_FORMAT`; the chosen colors
(``SubtitleStyle.fill`` / ``outline``) only apply to the palette of the stream.

The outline is obtained by drawing the text in black **shifted in sixteen directions** (thirty-two
for the thick outline, :func:`~bdstyler.subtitles.outline_directions`), then
in white on top: this is the usual subtitle technique, eight times faster here than a real
outline stroke (``QPainter.strokePath``, ≈ 26 ms against ≈ 3 ms for two lines), because the
text benefits from the glyph cache. A movie with 1,500 subtitles renders in a few seconds.

The box behind the text, when the style has one (``SubtitleStyle.box``), is filled first, under
the outline and the text: black at :data:`~bdstyler.subtitles.BOX_OPACITY`, as the rectangles
that :func:`~bdstyler.subtitles.box_rectangles` gives (the union of the lines, each larger by the
padding), the same that the renderer of ``raster/subtitles.py`` draws. The layout does not change
for it: the margins of the style already hold the padding.

**Usable outside the interface thread**: only ``QImage``, ``QPainter`` and ``QFont`` are
used — never ``QPixmap`` —, which Qt allows in a worker thread ("painting in threads", text
included on Windows and with FontConfig); a test checks it byte for byte. The compilation
therefore calls this rendering from its worker thread, screen by screen. A
``QGuiApplication`` must exist (font database).

Layout: each line is centered (or aligned left or right, depending on ``{\\anN}``); a line
too long for the safe area is split between two words; the bottom blocks rest on the bottom
margin, the top ones on the top margin. The place of a block, its width and the left edge of each
row come from :mod:`bdstyler.subtitle_layout`, which the renderer of ``raster/subtitles.py`` asks
too; a block that has a place of its own (a track that keeps the styles of an ASS file) is put
there. Plain text uses the regular face of the font, ``<b>`` its bold face.

Colors: the letters are white and the palette gives them the color of the look, unless a piece of
text has a color of its own (a track that keeps the styles of its file): the screen is then drawn
in true colors, each piece in its own (``style.fill`` for one that has none), and the outline stays
black. Only the pen of the pass of the letters changes.

A line is drawn word by word, so the words are put in the order in which they are read on
screen (:func:`visual_order`): from the right for Arabic or Hebrew, the Latin words and the
numbers among them from the left. Qt shapes and orders the letters inside each word.
"""

from __future__ import annotations

import math
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QFontMetricsF,
    QGuiApplication,
    QImage,
    QPainter,
)

from bdstyler.i18n import tr
from bdstyler.subtitle_layout import block_origin, text_width
from bdstyler.subtitles import (
    BOX_OPACITY,
    Block,
    Line,
    Picture,
    Rect,
    Span,
    SubtitleStyle,
    box_rectangles,
    merged_blocks,
    outline_directions,
)

from .qt_utils import RASTER_FORMAT

__all__ = ["RasterError", "render_screen", "visual_order"]

#: Fonts tried in order when the style does not impose one (all sans serif).
_FAMILIES = ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans", "Segoe UI"]


class RasterError(RuntimeError):
    """Rendering impossible (no ``QGuiApplication``)."""


@dataclass(slots=True)
class _Piece:
    """Piece of a laid-out line: text, font (underline included), width, and the color of its
    letters when the file gives one (``None``: the look's)."""

    text: str
    font: QFont
    width: float
    color: str | None = None


@dataclass(slots=True)
class _Placed:
    piece: _Piece
    x: float
    baseline: float


def render_screen(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
    """Image of a subtitle screen; ``None`` if nothing is visible."""
    if QGuiApplication.instance() is None:
        raise RasterError(tr("Le rendu des sous-titres nécessite une QGuiApplication (polices)."))
    if not QFontDatabase.families():  # e.g. "offscreen" platform without a loaded font
        raise RasterError(tr("Aucune police n'est disponible pour dessiner les sous-titres."))
    metrics = QFontMetricsF(_font(style, Span("")))
    line_height = metrics.height() * style.line_spacing
    placed: list[_Placed] = []
    rooms: list[tuple[float, float, float, float]] = []  # the room each row takes, for the box
    for block in merged_blocks(blocks, style):
        max_width = text_width(block.place, style)
        rows = [row for line in block.lines for row in _wrapped(line, style, max_width)]
        if not rows:
            continue
        height = line_height * len(rows)
        widths = [sum(piece.width for piece in row) for row in rows]
        top, lefts = block_origin(block.alignment, block.place, style, widths, height)
        for number, (row, width, x) in enumerate(zip(rows, widths, lefts, strict=True)):
            baseline = top + number * line_height + metrics.ascent()
            rooms.append(
                (x, top + number * line_height, x + width, top + (number + 1) * line_height)
            )
            for piece in row:
                placed.append(_Placed(piece, x, baseline))
                x += piece.width
    if not placed:
        return None
    return _paint(placed, box_rectangles(rooms, style) if style.box else [], style)


def _paint(
    placed: Sequence[_Placed], boxes: Sequence[Rect], style: SubtitleStyle
) -> Picture | None:
    """The box, then the outline (shifted black text), then the white text, in the useful area
    clamped to the image.
    """
    ink = QRectF()
    for item in placed:
        bounds = QFontMetricsF(item.piece.font).boundingRect(item.piece.text)
        ink = ink.united(bounds.translated(item.x, item.baseline))
    margin = style.outline_px + 2
    area = ink.adjusted(-margin, -margin, margin, margin)
    for left, top, right, bottom in boxes:  # the box reaches further than the outline
        area = area.united(QRectF(left, top, right - left, bottom - top))
    left, top = max(0, math.floor(area.left())), max(0, math.floor(area.top()))
    right = min(style.frame_width, math.ceil(area.right()))
    bottom = min(style.frame_height, math.ceil(area.bottom()))
    if right <= left or bottom <= top:
        return None
    width, height = right - left, bottom - top
    image = QImage(width, height, RASTER_FORMAT)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.translate(-left, -top)
        for box_left, box_top, box_right, box_bottom in boxes:  # under the outline and the text
            painter.fillRect(
                QRect(box_left, box_top, box_right - box_left, box_bottom - box_top),
                QColor(0, 0, 0, BOX_OPACITY),
            )
        radius = style.outline_px
        directions = outline_directions(radius)
        offsets = [
            (radius * math.cos(2 * math.pi * k / directions),
             radius * math.sin(2 * math.pi * k / directions))
            for k in range(directions)
        ] if radius > 0 else []  # fmt: skip
        # White letters, whatever the colors of the look: those are the palette's. Letters that
        # have colors of their own (a track that keeps the styles of its file) are drawn in them,
        # and the ones that have none take the fill of the look; only the pen of that pass changes.
        true_colors = any(item.piece.color for item in placed)
        for outline_pass, shifts in ((True, offsets), (False, [(0.0, 0.0)])):
            painter.setPen(QColor("black" if outline_pass else "white"))
            for dx, dy in shifts:
                for item in placed:
                    if true_colors and not outline_pass:
                        painter.setPen(QColor(item.piece.color or style.fill))
                    painter.setFont(item.piece.font)
                    painter.drawText(QPointF(item.x + dx, item.baseline + dy), item.piece.text)
    finally:
        painter.end()
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)  # "straight" alpha
    stride = rgba.bytesPerLine()
    data = bytes(rgba.constBits())
    if stride != width * 4:  # lines possibly padded: tighten them
        data = b"".join(data[row * stride : row * stride + width * 4] for row in range(height))
    return Picture(rgba=data, width=width, height=height, x=left, y=top)


def _font(style: SubtitleStyle, span: Span) -> QFont:
    font = QFont()
    # The family of the style first, then the usual ones: a family that the machine lacks falls
    # back to the same sans-serif as a disc without a font (Qt would otherwise take the font of the
    # application, which is not a subtitle font).
    font.setFamilies([style.font_family, *_FAMILIES] if style.font_family else _FAMILIES)
    font.setStyleHint(QFont.StyleHint.SansSerif)
    font.setPixelSize(style.size_px)
    # Plain text in the regular weight. Not semi-bold: a font without a semi-bold face (Arial,
    # Helvetica, Liberation Sans, DejaVu Sans) would draw it with its bold face, and bold would
    # no longer show.
    font.setWeight(QFont.Weight.Bold if span.bold else QFont.Weight.Normal)
    font.setItalic(span.italic)
    font.setUnderline(span.underline)
    return font


def _wrapped(line: Line, style: SubtitleStyle, max_width: float) -> list[list[_Piece]]:
    """Splits a too-wide line between two words (a lone word that is too wide stays whole)."""
    words: list[_Piece] = []
    for span in line:
        font = _font(style, span)
        metrics = QFontMetricsF(font)
        for token in _tokens(span.text):
            words.append(_Piece(token, font, metrics.horizontalAdvance(token), span.color))
    rows: list[list[_Piece]] = [[]]
    width = 0.0
    for word in words:
        if word.text.isspace():
            if rows[-1]:
                rows[-1].append(word)
                width += word.width
            continue
        if rows[-1] and width + word.width > max_width:
            while rows[-1] and rows[-1][-1].text.isspace():  # no space at the end of a line
                width -= rows[-1].pop().width
            rows.append([])
            width = 0.0
        rows[-1].append(word)
        width += word.width
    for row in rows:
        while row and row[-1].text.isspace():
            row.pop()
    from_right = _reads_from_right([word.text for word in words])
    if from_right is None:
        return [row for row in rows if row]  # no word is read from the right: as written
    return [
        [row[index] for index in visual_order([piece.text for piece in row], from_right)]
        for row in rows
        if row
    ]


def _direction(token: str) -> str:
    """How a word takes part in the order of its line: ``"R"`` read from the right (Arabic,
    Hebrew), ``"L"`` from the left, ``"N"`` a number, ``""`` neither (spaces, punctuation).
    """
    classes = {unicodedata.bidirectional(char) for char in token}
    if classes & {"R", "AL"}:
        return "R"
    if "L" in classes:
        return "L"
    return "N" if classes & {"EN", "AN"} else ""


def _reads_from_right(tokens: Sequence[str]) -> bool | None:
    """Whether the line is read from the right: its first word that has a direction says so.
    ``None`` when no word of it is read from the right, the case of nearly every line.
    """
    directions = [direction for direction in map(_direction, tokens) if direction in ("L", "R")]
    if "R" not in directions:
        return None
    return directions[0] == "R"


def visual_order(tokens: Sequence[str], from_right: bool) -> list[int]:
    """The ranks of ``tokens`` (the words and the spaces of a row, as they are written) from
    the left of the screen to the right, for a line read ``from_right`` or not.

    This is the Unicode bidirectional algorithm, word by word: a word has the direction of its
    letters; a number among words read from the right stays written from the left; spaces and
    punctuation between two words of the same direction go with them, otherwise with the line.
    """
    base = "R" if from_right else "L"
    kinds = [_direction(token) for token in tokens]
    # a number is a number after a word read from the right; after one read from the left, or
    # at the start of a line read from the left, it is one more word read from the left
    strong = base
    for index, kind in enumerate(kinds):
        if kind in ("L", "R"):
            strong = kind
        elif kind == "N" and strong == "L":
            kinds[index] = "L"
    # what has no direction takes that of its two neighbors when they agree (a number counts
    # as read from the right here), else that of the line
    resolved = list(kinds)
    for index, kind in enumerate(kinds):
        if kind:
            continue
        before = next((k for k in reversed(kinds[:index]) if k), base)
        after = next((k for k in kinds[index + 1 :] if k), base)
        sides = {"R" if side == "N" else side for side in (before, after)}
        resolved[index] = sides.pop() if len(sides) == 1 else base
    if from_right:
        levels = [1 if kind == "R" else 2 for kind in resolved]
    else:
        levels = [{"L": 0, "R": 1, "N": 2}[kind] for kind in resolved]
    order = list(range(len(tokens)))
    for level in range(max(levels, default=0), 0, -1):
        start = 0
        while start < len(order):
            if levels[order[start]] < level:
                start += 1
                continue
            end = start
            while end < len(order) and levels[order[end]] >= level:
                end += 1
            order[start:end] = reversed(order[start:end])
            start = end
    return order


def _tokens(text: str) -> list[str]:
    """Words and spaces, in order (``"a  b"`` → ``["a", "  ", "b"]``)."""
    tokens: list[str] = []
    for char in text:
        if tokens and tokens[-1][-1].isspace() == char.isspace():
            tokens[-1] += char
        else:
            tokens.append(char)
    return tokens
