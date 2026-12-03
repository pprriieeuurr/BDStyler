"""Peintres des éléments de menu.

Chaque fonction dessine un élément dans un repère *local* : l'origine (0, 0) est le coin
haut-gauche de l'élément et sa taille est ``element.rect.width × element.rect.height``.
Le même code sert à l'éditeur (``QGraphicsItem.paint``) et servira à la compilation pour
rasteriser chaque état de bouton en image RGBA (futurs objets ``ODS`` du flux IGS) : ce que
l'utilisateur voit dans l'éditeur est donc exactement ce qui sera gravé.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
    QTextOption,
)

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

from .qt_utils import load_pixmap, to_qcolor

_ALIGNMENTS = {
    TextAlign.LEFT: Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
    TextAlign.CENTER: Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
    TextAlign.RIGHT: Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
}


def make_font(style: FontStyle) -> QFont:
    """Police Qt ; la taille est en *pixels* (le menu est un plan graphique en pixels)."""
    font = QFont(style.family)
    font.setPixelSize(style.size)
    font.setBold(style.bold)
    font.setItalic(style.italic)
    return font


def _wrapped(alignment: Qt.AlignmentFlag) -> QTextOption:
    option = QTextOption(alignment)
    option.setWrapMode(QTextOption.WrapMode.WordWrap)
    return option


def paint_element(
    painter: QPainter, element: MenuElement, state: ButtonState = ButtonState.NORMAL
) -> None:
    """Dessine n'importe quel élément ; ``state`` ne concerne que les boutons."""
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
    painter.restore()


def draw_pixmap_fitted(painter: QPainter, pixmap: QPixmap, target: QRectF, fit: FitMode) -> None:
    """Dessine ``pixmap`` dans ``target`` selon le mode d'adaptation."""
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
    else:  # COVER : on remplit le cadre et on rogne la source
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
    """Repère hachuré « média introuvable » (le fichier a pu être déplacé ou supprimé)."""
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
    """Vignette vidéo : le vrai cadre sera extrait par ffmpeg à la compilation."""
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
    """Dessine un bouton dans l'un de ses trois états (normal, sélectionné, activé)."""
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
    painter.setFont(make_font(button.font))
    painter.drawText(label_area, button.label, _wrapped(Qt.AlignmentFlag.AlignCenter))
    painter.restore()
