"""Conversions between models and Qt types, and small graphics utilities."""

from __future__ import annotations

import html
import os
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QObject, QRectF, QSize, QTranslator
from PySide6.QtGui import (
    QColor,
    QFontDatabase,
    QGuiApplication,
    QIcon,
    QImage,
    QImageReader,
    QPixmap,
    QResizeEvent,
)
from PySide6.QtWidgets import QLabel, QWidget

from bdstyler.i18n import tr_noop
from bdstyler.models import RGBA, Rect

#: Format of the images painted for the disc (menus, subtitles). Under Windows, Qt draws text
#: with ClearType on ``Format_ARGB32_Premultiplied`` and ``Format_RGB32``, whatever the font
#: asks (``QFont.StyleStrategy.NoSubpixelAntialias`` changes nothing): antialiasing by
#: subpixel, made for a computer screen, whose blue and orange edges a television shows as they
#: are. This format holds the same premultiplied pixels, bytes in another order, and Qt
#: antialiases text on it in gray.
RASTER_FORMAT = QImage.Format.Format_RGBA8888_Premultiplied

#: Accepted image extensions (drag and drop, file dialogs).
IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff"})
#: Video extensions offered when importing a title.
VIDEO_EXTENSIONS = frozenset(
    {".mkv", ".mp4", ".mov", ".avi", ".m2ts", ".mts", ".ts", ".m4v", ".wmv"}
)

#: Filters of the file dialogs, to translate when displayed: ``tr(IMAGE_FILTER)``.
IMAGE_FILTER = tr_noop(
    "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff);;Tous les fichiers (*)"
)
VIDEO_FILTER = tr_noop(
    "Vidéos (*.mkv *.mp4 *.mov *.avi *.m2ts *.mts *.ts *.m4v *.wmv);;Tous les fichiers (*)"
)
AUDIO_FILTER = tr_noop(
    "Sons (*.mp3 *.m4a *.aac *.flac *.ogg *.opus *.wav *.wma *.ac3 *.mka);;Tous les fichiers (*)"
)

#: Language of Qt's own texts: nothing to translate.
QT_SOURCE_LANGUAGE = "en"
#: Colors of a status (light theme, dark theme): readable on both backgrounds.
TONES = {
    "error": ("#b3261e", "#f28b82"),
    "success": ("#1e7b34", "#81c995"),
    "warning": ("#8a5300", "#fdd663"),
}


def qt_translator(
    language: str, folder: str | None = None, parent: QObject | None = None
) -> QTranslator | None:
    """Translations of Qt's standard buttons and dialogs (PySide6's ``qtbase_<language>.qm``).

    ``None`` for English, Qt's language, or if the file is missing from ``folder`` (by default,
    Qt's translations folder).
    """
    if language == QT_SOURCE_LANGUAGE:
        return None
    if folder is None:
        folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    translator = QTranslator(parent)
    return translator if translator.load(f"qtbase_{language}", folder) else None


def tone(kind: str) -> str:
    """Color for "error", "success" or "warning" suited to the current theme (light or dark
    background)."""
    dark = QGuiApplication.palette().window().color().lightness() < 128
    return TONES[kind][int(dark)]


def plain_tooltip(*lines: str) -> str:
    """A tooltip that shows ``lines`` as they are written.

    Qt guesses whether a tooltip is rich text, and a line that holds the name of a title, of a
    menu or of a file may look like it: "<b>Film</b>" was shown in bold and "Film <1>" lost its
    end. Everything is escaped, and said to be rich text.
    """
    escaped = (html.escape(line, quote=False).replace("\n", "<br>") for line in lines)
    return f"<qt>{'<br>'.join(escaped)}</qt>"


def to_qcolor(value: str) -> QColor:
    """``#RRGGBBAA`` → ``QColor`` (beware: Qt's text format is ``#AARRGGBB``)."""
    r, g, b, a = RGBA.from_hex(value)
    return QColor(r, g, b, a)


def from_qcolor(color: QColor) -> str:
    return RGBA(color.red(), color.green(), color.blue(), color.alpha()).to_hex()


def to_rect(qrect: QRectF) -> Rect:
    """``QRectF`` → integer :class:`Rect`; the *edges* are rounded (not the size) to avoid any
    drift during repeated moves; minimum size 1×1.
    """
    left, top = round(qrect.left()), round(qrect.top())
    right, bottom = round(qrect.right()), round(qrect.bottom())
    return Rect(left, top, max(1, right - left), max(1, bottom - top))


def color_swatch_icon(value: str, size: int = 16) -> QIcon:
    """Color swatch (with a checkerboard under the transparency so that alpha stays visible)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor("#ffffff"))
    from PySide6.QtGui import QPainter  # local import: only used here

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
# Image cache
# --------------------------------------------------------------------------- #
#: The pictures decoded to be drawn, the one used least recently first; the key of a picture is its
#: path, the date of its modification and its size, so that a file written again is read again.
_PIXMAP_CACHE: OrderedDict[tuple[str, int, int], QPixmap] = OrderedDict()
#: How many pictures are kept, and how many bytes they take decoded (four a pixel): a menu of twelve
#: buttons with a picture for each of their three states draws thirty-six, and a photograph of
#: 4000 by 3000 pixels is 48 MB once decoded.
_PIXMAP_CACHE_LIMIT = 64
_PIXMAP_CACHE_BYTES = 256 * 1024 * 1024


def _decoded_bytes(pixmap: QPixmap) -> int:
    return pixmap.width() * pixmap.height() * 4


def load_pixmap(path: Path | None) -> QPixmap | None:
    """Loads an image (cache invalidated by the modification date and the size).

    Returns ``None`` if the path is empty, the file missing or unreadable — the caller then
    shows a "missing image" marker rather than crashing.

    The cache keeps the pictures used last: when it holds more than ``_PIXMAP_CACHE_LIMIT`` of
    them, or more than ``_PIXMAP_CACHE_BYTES`` once decoded, the one used longest ago goes, and the
    next one if that is not enough; the picture just loaded always stays, however big it is.
    """
    if path is None:
        return None
    try:
        status = os.stat(path)
    except (OSError, ValueError):  # a name that cannot be one (a null character) is no file
        return None
    key = (str(path), status.st_mtime_ns, status.st_size)
    cached = _PIXMAP_CACHE.get(key)
    if cached is not None:
        _PIXMAP_CACHE.move_to_end(key)
        return cached
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return None
    for older in [held for held in _PIXMAP_CACHE if held[0] == key[0]]:
        del _PIXMAP_CACHE[older]  # the file as it was before it was written again
    _PIXMAP_CACHE[key] = pixmap
    held_bytes = sum(_decoded_bytes(held) for held in _PIXMAP_CACHE.values())
    while len(_PIXMAP_CACHE) > 1 and (
        len(_PIXMAP_CACHE) > _PIXMAP_CACHE_LIMIT or held_bytes > _PIXMAP_CACHE_BYTES
    ):
        _, evicted = _PIXMAP_CACHE.popitem(last=False)
        held_bytes -= _decoded_bytes(evicted)
    return pixmap


_READABLE_CACHE: dict[tuple[str, int, int], bool] = {}


def picture_readable(path: Path) -> bool:
    """True if Qt can read the picture at ``path``, as :func:`load_pixmap` reads it to draw the
    menus: a file damaged, or in a format that Qt does not know, cannot be (``ReadablePicture``
    of ``core.pipeline``). Cache invalidated by the modification date and the size.

    Reads with ``QImageReader``: from any thread, even without a Qt application.
    """
    try:
        status = os.stat(path)
    except (OSError, ValueError):  # idem
        return False
    key = (str(path), status.st_mtime_ns, status.st_size)
    readable = _READABLE_CACHE.get(key)
    if readable is None:
        readable = not QImageReader(str(path)).read().isNull()
        if len(_READABLE_CACHE) >= _PIXMAP_CACHE_LIMIT:
            _READABLE_CACHE.clear()
        _READABLE_CACHE[key] = readable
    return readable


def installed_fonts() -> list[str]:
    """The font families that Qt can draw with on this machine (``InstalledFonts`` of
    ``core.pipeline``). A Qt application must exist; a family that several foundries provide may
    come with its foundry, ``"Helvetica [Adobe]"``.
    """
    return QFontDatabase.families()


class WrappedLabel(QLabel):
    """A label that wraps its text and always has the room of all of it.

    The minimum size that a layout reads from a word-wrapped label is the one of its narrowest
    wrapping, and a window cannot know how high its labels will be once it has its width: a dialog
    that opens shorter than what its layouts need (a small screen) cuts the text of the label in
    half. This one asks, at each width it gets, for the height that its text needs at that width.
    """

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setWordWrap(True)
        self._needed = 0  # the height of the text at the width the label has had last

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        return QSize(hint.width(), max(hint.height(), self._needed))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        needed = self.heightForWidth(self.width())
        if needed != self._needed:
            self._needed = needed
            self.updateGeometry()  # the layouts read the minimum again
