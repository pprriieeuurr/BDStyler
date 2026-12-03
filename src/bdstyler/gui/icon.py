"""BDStyler's icon, drawn by Qt at each size (no image file to embed).

A blue disc with iridescent highlights, pierced in its center, and an orange badge marked
with a "play" triangle. Each size is painted on its own: the strokes stay sharp at 16 px.

:func:`ico_bytes` turns it into an ``.ico`` file for the Windows executable, and
:func:`icns_bytes` into an ``.icns`` file for the macOS application (``tools/build_app.py``):
Explorer and the Finder read the icon from the application's resources, before Qt starts.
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

__all__ = [
    "ICNS_IMAGES",
    "ICON_SIZES",
    "app_icon",
    "icns_bytes",
    "ico_bytes",
    "png_bytes",
    "render_icon",
]

#: Painted sizes (taskbar, window title, Alt+Tab, Explorer).
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)

# .ico file: header (reserved, type 1 = icon, number of images), then one entry per image
# (width, height — 0 for 256 —, colors, reserved, planes, bits per pixel, bytes, offset).
_ICO_HEADER = struct.Struct("<HHH")
_ICO_ENTRY = struct.Struct("<BBBBHHII")
#: Images of the macOS ``.icns`` file, all PNG: type and size in pixels. The "@2x" types (ic11 to
#: ic14, ic10) are the Retina versions of the size half as large.
ICNS_IMAGES = (
    (b"icp4", 16), (b"icp5", 32), (b"icp6", 64), (b"ic07", 128), (b"ic08", 256), (b"ic09", 512),
    (b"ic11", 32), (b"ic12", 64), (b"ic13", 256), (b"ic14", 512), (b"ic10", 1024),
)  # fmt: skip
# .icns file: "icns" and the length of the file, then each image behind its type and its length
# (8-byte header included), big-endian.
_ICNS_ELEMENT = struct.Struct(">4sI")

_DISC_EDGE = QColor("#0B3D91")
_SHEEN = ("#1D4ED8", "#60A5FA", "#A78BFA", "#2563EB", "#38BDF8", "#1E40AF")
_BADGE = QColor("#F59E0B")
_BADGE_EDGE = QColor("#B45309")


def render_icon(size: int) -> QImage:
    """The icon painted at ``size`` × ``size`` pixels, transparent background."""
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
    """Application icon, at all the sizes of :data:`ICON_SIZES`."""
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(QPixmap.fromImage(render_icon(size)))
    return icon


def png_bytes(image: QImage) -> bytes:
    """``image`` encoded as PNG, in memory."""
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    # The PySide6 6.12 stubs want the format as bytes, but Qt only accepts it as text.
    if not image.save(buffer, "PNG"):  # type: ignore[call-overload]
        raise RuntimeError(tr("Qt n'a pas pu encoder l'image en PNG."))
    return bytes(buffer.data().data())


def ico_bytes(sizes: Sequence[int] = ICON_SIZES) -> bytes:
    """The icon in ``.ico`` format, one PNG image per size (read by Windows since Vista)."""
    if not sizes or any(not 1 <= size <= 256 for size in sizes):
        raise ValueError(
            tr("Tailles d'icône attendues entre 1 et 256 px : {sizes}.").format(sizes=list(sizes))
        )
    images = [png_bytes(render_icon(size)) for size in sizes]
    offset = _ICO_HEADER.size + _ICO_ENTRY.size * len(images)
    entries = []
    for size, image in zip(sizes, images, strict=True):
        side = size % 256  # 256 px is written as 0
        entries.append(_ICO_ENTRY.pack(side, side, 0, 0, 1, 32, len(image), offset))
        offset += len(image)
    return _ICO_HEADER.pack(0, 1, len(images)) + b"".join(entries) + b"".join(images)


def icns_bytes() -> bytes:
    """The icon in macOS ``.icns`` format: the PNG images of :data:`ICNS_IMAGES`, 16 to
    1024 px (Finder, Dock, Retina screens)."""
    rendered: dict[int, bytes] = {}
    elements = []
    for kind, size in ICNS_IMAGES:
        if size not in rendered:
            rendered[size] = png_bytes(render_icon(size))
        image = rendered[size]
        elements.append(_ICNS_ELEMENT.pack(kind, _ICNS_ELEMENT.size + len(image)) + image)
    body = b"".join(elements)
    return _ICNS_ELEMENT.pack(b"icns", _ICNS_ELEMENT.size + len(body)) + body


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

    # Light central ring, then the hole, truly transparent.
    ring = s * 0.17
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 150))
    painter.drawEllipse(center, ring, ring)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    hole = max(s * 0.075, 1.5)  # visible even at 16 px
    painter.drawEllipse(center, hole, hole)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

    # "Play" badge at the bottom right.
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
