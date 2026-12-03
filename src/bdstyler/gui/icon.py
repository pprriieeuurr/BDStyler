"""Icône de BDStyler, dessinée par Qt à chaque taille (aucun fichier image à embarquer).

Un disque bleu aux reflets irisés, percé en son centre, et une pastille orange marquée d'un
triangle « lecture ». Chaque taille est peinte pour elle-même : les traits restent nets en 16 px.

:func:`ico_bytes` en fait un fichier ``.ico`` pour l'exécutable Windows (``tools/build_app.py``) :
l'explorateur lit l'icône dans les ressources du programme, avant que Qt ne démarre.
"""

from __future__ import annotations

import struct
from collections.abc import Sequence

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QIcon,
    QImage,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
)

from bdstyler.i18n import tr

__all__ = ["ICON_SIZES", "app_icon", "ico_bytes", "png_bytes", "render_icon"]

#: Tailles peintes (barre des tâches, titre de fenêtre, Alt+Tab, explorateur).
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)

# Fichier .ico : en-tête (réservé, type 1 = icône, nombre d'images), puis une entrée par image
# (largeur, hauteur — 0 pour 256 —, couleurs, réservé, plans, bits par pixel, octets, position).
_ICO_HEADER = struct.Struct("<HHH")
_ICO_ENTRY = struct.Struct("<BBBBHHII")

_DISC_EDGE = QColor("#0B3D91")
_SHEEN = ("#1D4ED8", "#60A5FA", "#A78BFA", "#2563EB", "#38BDF8", "#1E40AF")
_BADGE = QColor("#F59E0B")
_BADGE_EDGE = QColor("#B45309")


def render_icon(size: int) -> QImage:
    """L'icône peinte en ``size`` × ``size`` pixels, fond transparent."""
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        _paint(painter, float(size))
    finally:
        painter.end()
    return image


def app_icon() -> QIcon:
    """Icône de l'application, à toutes les tailles de :data:`ICON_SIZES`."""
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(QPixmap.fromImage(render_icon(size)))
    return icon


def png_bytes(image: QImage) -> bytes:
    """``image`` encodée en PNG, en mémoire."""
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    # Les stubs de PySide6 6.12 veulent le format en octets, mais Qt ne l'accepte qu'en texte.
    if not image.save(buffer, "PNG"):  # type: ignore[call-overload]
        raise RuntimeError(tr("Qt n'a pas pu encoder l'image en PNG."))
    return bytes(buffer.data().data())


def ico_bytes(sizes: Sequence[int] = ICON_SIZES) -> bytes:
    """L'icône au format ``.ico``, une image PNG par taille (lu par Windows depuis Vista)."""
    if not sizes or any(not 1 <= size <= 256 for size in sizes):
        raise ValueError(
            tr("Tailles d'icône attendues entre 1 et 256 px : {sizes}.").format(sizes=list(sizes))
        )
    images = [png_bytes(render_icon(size)) for size in sizes]
    offset = _ICO_HEADER.size + _ICO_ENTRY.size * len(images)
    entries = []
    for size, image in zip(sizes, images, strict=True):
        side = size % 256  # 256 px s'écrit 0
        entries.append(_ICO_ENTRY.pack(side, side, 0, 0, 1, 32, len(image), offset))
        offset += len(image)
    return _ICO_HEADER.pack(0, 1, len(images)) + b"".join(entries) + b"".join(images)


def _paint(painter: QPainter, s: float) -> None:
    line = max(1.0, s / 48)
    disc = QRectF(line, line, s - 2 * line, s - 2 * line)
    center = disc.center()
    sheen = QConicalGradient(center, 30)
    for index, color in enumerate(_SHEEN):
        sheen.setColorAt(index / len(_SHEEN), QColor(color))
    sheen.setColorAt(1.0, QColor(_SHEEN[0]))
    painter.setPen(QPen(_DISC_EDGE, line))
    painter.setBrush(sheen)
    painter.drawEllipse(disc)

    # Anneau central clair, puis le trou, vraiment transparent.
    ring = s * 0.17
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 150))
    painter.drawEllipse(center, ring, ring)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    hole = max(s * 0.075, 1.5)  # visible même en 16 px
    painter.drawEllipse(center, hole, hole)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

    # Pastille « lecture » en bas à droite.
    radius = s * 0.23
    badge = QPointF(s - radius - line / 2, s - radius - line / 2)
    painter.setPen(QPen(_BADGE_EDGE, line))
    painter.setBrush(_BADGE)
    painter.drawEllipse(badge, radius, radius)
    side = radius * 0.95
    triangle = QPolygonF(
        [
            QPointF(badge.x() - side * 0.38, badge.y() - side * 0.5),
            QPointF(badge.x() - side * 0.38, badge.y() + side * 0.5),
            QPointF(badge.x() + side * 0.5, badge.y()),
        ]
    )
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("white"))
    painter.drawPolygon(triangle)
