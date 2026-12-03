"""Rendu des sous-titres texte en images, pour le flux PGS du disque.

:func:`render_screen` dessine un écran de sous-titres (:class:`bdstyler.subtitles.Screen`, un ou
plusieurs blocs de lignes stylées) à sa place dans l'image de la vidéo et rend la zone utile en
RGBA, avec sa position. Convention attendue par ``bdmv/pgs.py`` : texte **blanc**, contour **noir**,
anticrénelés ; les couleurs choisies (``SubtitleStyle.fill`` / ``outline``) ne s'appliquent qu'à la
palette du flux.

Le contour est obtenu en dessinant le texte en noir **décalé dans seize directions**, puis en blanc
par-dessus : c'est le procédé usuel des sous-titres, huit fois plus rapide ici qu'un vrai tracé de
contour (``QPainter.strokePath``, ≈ 26 ms contre ≈ 3 ms pour deux lignes), car le texte profite
du cache de glyphes. Un film de 1 500 sous-titres se rend en quelques secondes.

**Utilisable hors du fil de l'interface** : seuls ``QImage``, ``QPainter`` et ``QFont`` servent —
jamais ``QPixmap`` —, ce que Qt permet dans un fil de travail (« painting in threads », texte
compris sous Windows et avec FontConfig) ; un test le vérifie octet pour octet. La compilation
appelle donc ce rendu depuis son fil de travail, écran par écran. Une ``QGuiApplication`` doit
exister (base de polices).

Mise en page : chaque ligne est centrée (ou calée à gauche, à droite, selon ``{\\anN}``) ; une ligne
trop longue pour la zone de sécurité est coupée entre deux mots ; les blocs du bas s'appuient sur la
marge basse, ceux du haut sur la marge haute.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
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
from bdstyler.subtitles import Block, Line, Picture, Span, SubtitleStyle

__all__ = ["RasterError", "render_screen"]

#: Polices essayées dans l'ordre quand le style n'en impose pas (toutes sans empattement).
_FAMILIES = ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans", "Segoe UI"]
#: Directions du contour : assez pour qu'il paraisse rond à 3 px.
_DIRECTIONS = 16


class RasterError(RuntimeError):
    """Rendu impossible (pas de ``QGuiApplication``)."""


@dataclass(slots=True)
class _Piece:
    """Morceau d'une ligne mise en page : texte, police (soulignement compris), largeur."""

    text: str
    font: QFont
    width: float


@dataclass(slots=True)
class _Placed:
    piece: _Piece
    x: float
    baseline: float


def render_screen(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
    """Image d'un écran de sous-titres ; ``None`` s'il n'y a rien de visible."""
    if QGuiApplication.instance() is None:
        raise RasterError(tr("Le rendu des sous-titres nécessite une QGuiApplication (polices)."))
    if not QFontDatabase.families():  # p. ex. plateforme « offscreen » sans police chargée
        raise RasterError(tr("Aucune police n'est disponible pour dessiner les sous-titres."))
    metrics = QFontMetricsF(_font(style, Span("")))
    line_height = metrics.height() * style.line_spacing
    max_width = style.frame_width - 2 * style.margin_side
    placed: list[_Placed] = []
    for block in blocks:
        rows = [row for line in block.lines for row in _wrapped(line, style, max_width)]
        if not rows:
            continue
        height = line_height * len(rows)
        vertical = (block.alignment - 1) // 3  # 0 bas, 1 milieu, 2 haut
        if vertical == 0:
            top = style.frame_height - style.margin_bottom - height
        elif vertical == 2:
            top = float(style.margin_top)
        else:
            top = (style.frame_height - height) / 2
        horizontal = (block.alignment - 1) % 3  # 0 gauche, 1 centre, 2 droite
        for number, row in enumerate(rows):
            width = sum(piece.width for piece in row)
            if horizontal == 0:
                x = float(style.margin_side)
            elif horizontal == 2:
                x = style.frame_width - style.margin_side - width
            else:
                x = (style.frame_width - width) / 2
            baseline = top + number * line_height + metrics.ascent()
            for piece in row:
                placed.append(_Placed(piece, x, baseline))
                x += piece.width
    if not placed:
        return None
    return _paint(placed, style)


def _paint(placed: Sequence[_Placed], style: SubtitleStyle) -> Picture | None:
    """Contour (texte noir décalé) puis texte blanc, dans la zone utile bornée à l'image."""
    ink = QRectF()
    for item in placed:
        bounds = QFontMetricsF(item.piece.font).boundingRect(item.piece.text)
        ink = ink.united(bounds.translated(item.x, item.baseline))
    margin = style.outline_px + 2
    area = ink.adjusted(-margin, -margin, margin, margin)
    left, top = max(0, math.floor(area.left())), max(0, math.floor(area.top()))
    right = min(style.frame_width, math.ceil(area.right()))
    bottom = min(style.frame_height, math.ceil(area.bottom()))
    if right <= left or bottom <= top:
        return None
    width, height = right - left, bottom - top
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.translate(-left, -top)
        radius = style.outline_px
        offsets = [
            (radius * math.cos(2 * math.pi * k / _DIRECTIONS),
             radius * math.sin(2 * math.pi * k / _DIRECTIONS))
            for k in range(_DIRECTIONS)
        ] if radius > 0 else []  # fmt: skip
        for color, shifts in ((QColor("black"), offsets), (QColor("white"), [(0.0, 0.0)])):
            painter.setPen(color)
            for dx, dy in shifts:
                for item in placed:
                    painter.setFont(item.piece.font)
                    painter.drawText(QPointF(item.x + dx, item.baseline + dy), item.piece.text)
    finally:
        painter.end()
    rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)  # alpha « droit »
    stride = rgba.bytesPerLine()
    data = bytes(rgba.constBits())
    if stride != width * 4:  # lignes éventuellement complétées : on les resserre
        data = b"".join(data[row * stride : row * stride + width * 4] for row in range(height))
    return Picture(rgba=data, width=width, height=height, x=left, y=top)


def _font(style: SubtitleStyle, span: Span) -> QFont:
    font = QFont()
    font.setFamilies([style.font_family] if style.font_family else _FAMILIES)
    font.setStyleHint(QFont.StyleHint.SansSerif)
    font.setPixelSize(style.size_px)
    font.setWeight(QFont.Weight.Bold if span.bold else QFont.Weight.DemiBold)
    font.setItalic(span.italic)
    font.setUnderline(span.underline)
    return font


def _wrapped(line: Line, style: SubtitleStyle, max_width: float) -> list[list[_Piece]]:
    """Coupe une ligne trop large entre deux mots (un mot seul trop large reste entier)."""
    words: list[_Piece] = []
    for span in line:
        font = _font(style, span)
        metrics = QFontMetricsF(font)
        for token in _tokens(span.text):
            words.append(_Piece(token, font, metrics.horizontalAdvance(token)))
    rows: list[list[_Piece]] = [[]]
    width = 0.0
    for word in words:
        if word.text.isspace():
            if rows[-1]:
                rows[-1].append(word)
                width += word.width
            continue
        if rows[-1] and width + word.width > max_width:
            while rows[-1] and rows[-1][-1].text.isspace():  # pas d'espace en fin de ligne
                width -= rows[-1].pop().width
            rows.append([])
            width = 0.0
        rows[-1].append(word)
        width += word.width
    for row in rows:
        while row and row[-1].text.isspace():
            row.pop()
    return [row for row in rows if row]


def _tokens(text: str) -> list[str]:
    """Mots et espaces, dans l'ordre (``"a  b"`` → ``["a", "  ", "b"]``)."""
    tokens: list[str] = []
    for char in text:
        if tokens and tokens[-1][-1].isspace() == char.isspace():
            tokens[-1] += char
        else:
            tokens.append(char)
    return tokens
