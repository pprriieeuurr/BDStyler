"""Conversions entre modèles et types Qt, et petits utilitaires graphiques."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QObject, QRectF, QTranslator
from PySide6.QtGui import QColor, QIcon, QPixmap

from bdstyler.i18n import tr_noop
from bdstyler.models import RGBA, Rect

#: Extensions d'image acceptées (glisser-déposer, sélecteurs de fichier).
IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff"})
#: Extensions vidéo proposées à l'import d'un titre.
VIDEO_EXTENSIONS = frozenset(
    {".mkv", ".mp4", ".mov", ".avi", ".m2ts", ".mts", ".ts", ".m4v", ".wmv"}
)

#: Filtres des sélecteurs de fichier, à traduire à l'affichage : ``tr(IMAGE_FILTER)``.
IMAGE_FILTER = tr_noop(
    "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff);;Tous les fichiers (*)"
)
VIDEO_FILTER = tr_noop(
    "Vidéos (*.mkv *.mp4 *.mov *.avi *.m2ts *.mts *.ts *.m4v *.wmv);;Tous les fichiers (*)"
)

#: Langue des textes de Qt lui-même : rien à traduire.
QT_SOURCE_LANGUAGE = "en"


def qt_translator(
    language: str, folder: str | None = None, parent: QObject | None = None
) -> QTranslator | None:
    """Traductions des boutons et boîtes standard de Qt (``qtbase_<langue>.qm`` de PySide6).

    ``None`` pour l'anglais, langue de Qt, ou si le fichier manque dans ``folder`` (par défaut,
    le dossier des traductions de Qt).
    """
    if language == QT_SOURCE_LANGUAGE:
        return None
    if folder is None:
        folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    translator = QTranslator(parent)
    return translator if translator.load(f"qtbase_{language}", folder) else None


def to_qcolor(value: str) -> QColor:
    """``#RRGGBBAA`` → ``QColor`` (attention : le format texte de Qt est ``#AARRGGBB``)."""
    r, g, b, a = RGBA.from_hex(value)
    return QColor(r, g, b, a)


def from_qcolor(color: QColor) -> str:
    return RGBA(color.red(), color.green(), color.blue(), color.alpha()).to_hex()


def to_qrectf(rect: Rect) -> QRectF:
    return QRectF(rect.x, rect.y, rect.width, rect.height)


def to_rect(qrect: QRectF) -> Rect:
    """``QRectF`` → :class:`Rect` entier ; on arrondit les *bords* (pas la taille) pour éviter
    toute dérive lors de déplacements répétés ; taille minimale 1×1."""
    left, top = round(qrect.left()), round(qrect.top())
    right, bottom = round(qrect.right()), round(qrect.bottom())
    return Rect(left, top, max(1, right - left), max(1, bottom - top))


def color_swatch_icon(value: str, size: int = 16) -> QIcon:
    """Pastille de couleur (avec damier sous la transparence pour que l'alpha reste visible)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor("#ffffff"))
    from PySide6.QtGui import QPainter  # import local : utilisé uniquement ici

    painter = QPainter(pixmap)
    half = size // 2
    painter.fillRect(0, 0, half, half, QColor("#bbbbbb"))
    painter.fillRect(half, half, size - half, size - half, QColor("#bbbbbb"))
    painter.fillRect(0, 0, size, size, to_qcolor(value))
    painter.setPen(QColor("#555555"))
    painter.drawRect(0, 0, size - 1, size - 1)
    painter.end()
    return QIcon(pixmap)


# --------------------------------------------------------------------------- #
# Cache d'images
# --------------------------------------------------------------------------- #
_PIXMAP_CACHE: dict[tuple[str, int], QPixmap] = {}
_PIXMAP_CACHE_LIMIT = 64


def load_pixmap(path: Path | None) -> QPixmap | None:
    """Charge une image (cache invalidé par la date de modification).

    Retourne ``None`` si le chemin est vide, le fichier absent ou illisible — l'appelant
    affiche alors un repère « image introuvable » plutôt que de planter.
    """
    if path is None:
        return None
    try:
        mtime = os.stat(path).st_mtime_ns
    except OSError:
        return None
    key = (str(path), mtime)
    cached = _PIXMAP_CACHE.get(key)
    if cached is not None:
        return cached
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return None
    if len(_PIXMAP_CACHE) >= _PIXMAP_CACHE_LIMIT:
        _PIXMAP_CACHE.clear()
    _PIXMAP_CACHE[key] = pixmap
    return pixmap
