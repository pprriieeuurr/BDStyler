"""Conversions between models and Qt types, and small graphics utilities."""

from __future__ import annotations

import html
import os
import re
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QLibraryInfo,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QRectF,
    QSize,
    Qt,
    QTranslator,
)
from PySide6.QtGui import (
    QClipboard,
    QColor,
    QContextMenuEvent,
    QFontDatabase,
    QGuiApplication,
    QIcon,
    QImage,
    QImageReader,
    QKeyEvent,
    QKeySequence,
    QMouseEvent,
    QPixmap,
    QResizeEvent,
)
from PySide6.QtGui import Qt as GuiQt
from PySide6.QtWidgets import (
    QLabel,
    QMenu,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from bdstyler.i18n import tr, tr_noop
from bdstyler.models import RGBA, Rect

from .design.tokens import DARK, LIGHT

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
#: Colors of a status (light theme, dark theme): those of the theme, for what is drawn from
#: Python, where the style sheet does not reach (an item of a list, a text in HTML).
TONES = {
    "error": (LIGHT.danger, DARK.danger),
    "success": (LIGHT.success, DARK.success),
    "warning": (LIGHT.warning_text, DARK.warning_text),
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


def literal_tooltip(text: str) -> str:
    """``text``, which holds a name or a path, as a tooltip that shows it as it is written: as it
    is where Qt shows it so, escaped where Qt would take it for rich text (:func:`plain_tooltip`).
    """
    return plain_tooltip(text) if GuiQt.mightBeRichText(text) else text


#: A line of a text may break after this one (U+200B, which has no width and no look).
_BREAK = "\u200b"
#: What a line may break at inside a word, and how long a stretch may be without one.
_BREAK_AFTER = "\\/,;:=|[]()&?-_."
_RUN_BREAKS, _LONGEST_RUN = 24, 16


def breakable(text: str) -> str:
    """``text`` with places to break a line in the words that have none.

    A label wraps at the spaces: a word longer than the label (a path of Windows or a network
    one, the text of a filter graph, which ffmpeg quotes in a failure) stays whole and is cut off at
    the edge. Only the words of ``_RUN_BREAKS`` characters or more are touched: after each
    punctuation mark of ``_BREAK_AFTER``, and every ``_LONGEST_RUN`` characters where there is
    none. Anything shorter is as it was written.
    """
    words = re.split(r"(\s+)", text)
    return "".join(_with_breaks(word) if len(word) >= _RUN_BREAKS else word for word in words)


def _with_breaks(word: str) -> str:
    pieces: list[str] = []
    run = 0
    for character in word:
        pieces.append(character)
        run += 1
        if character in _BREAK_AFTER or run >= _LONGEST_RUN:
            pieces.append(_BREAK)
            run = 0
    return "".join(pieces).removesuffix(_BREAK)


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


class BreakableLabel(QLabel):
    """A label for the name of a file: shown as it is written, even if it looks like markup, and
    wrapped even where it has no space.

    A label that wraps asks for the width of its longest word, and the panel that holds it grows
    to that width. The places where this one breaks a line (:func:`breakable`) do not show, and
    never leave it: :meth:`text` gives the text back as it is written, and so does what is
    selected in it, if its text can be selected (``setTextInteractionFlags``), by each of the
    ways that Qt has to take it: the keys, the menu of the right button, the selection that the
    middle button pastes on Linux. The last one, dragging what is selected, has no such handle:
    a press on the selection starts another one.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = ""
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.PlainText)

    def setText(self, text: str) -> None:
        self._text = text
        super().setText(breakable(text))
        self.setAccessibleName(text)  # what a screen reader says

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Asks for its height again when it was given too little: for a name that has just changed,
        a form in a panel that scrolls reserves the height that the name has at another width, the
        one that the label would like, and the last lines would be cut."""
        super().resizeEvent(event)
        if self.height() < self.heightForWidth(self.width()):
            self.updateGeometry()

    def text(self) -> str:
        return self._text

    def selectedText(self) -> str:
        selected = super().selectedText().replace("\u2029", "\n")  # Qt's end of a line
        if selected == super().text():
            return self._text  # exactly, should it have such a character of its own
        return selected.replace(_BREAK, "")

    def copy(self) -> None:
        """Copies what is selected, as it is written."""
        if self.hasSelectedText():
            QGuiApplication.clipboard().setText(self.selectedText())

    def select_all(self) -> None:
        """What the keys do: a label of Qt has no method for it."""
        keys = Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier
        self.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, *keys))

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.matches(QKeySequence.StandardKey.Copy) and self.hasSelectedText():
            self.copy()
            return
        super().keyPressEvent(event)
        if event.matches(QKeySequence.StandardKey.SelectAll):
            self._offer_selection()

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        if not self.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse:
            super().contextMenuEvent(event)
            return
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.addAction(tr("&Copier"), self.copy).setEnabled(self.hasSelectedText())
        menu.addAction(tr("&Tout sélectionner"), self.select_all)
        menu.popup(event.globalPos())

    def mousePressEvent(self, event: QMouseEvent) -> None:
        shift = event.modifiers() == Qt.KeyboardModifier.ShiftModifier  # extends the selection
        if event.button() == Qt.MouseButton.LeftButton and not shift:
            self.setSelection(0, 0)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self._offer_selection()

    def _offer_selection(self) -> None:
        """What the middle button pastes, where the system has that (Linux)."""
        clipboard = QGuiApplication.clipboard()
        if clipboard.supportsSelection() and self.hasSelectedText():
            clipboard.setText(self.selectedText(), QClipboard.Mode.Selection)


class NamedEditorDelegate(QStyledItemDelegate):
    """The field that a cell of a table turns into takes the heading of its column as its name for
    a screen reader: Qt gives it none."""

    def createEditor(
        self,
        parent: QWidget,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> QWidget:
        editor = super().createEditor(parent, option, index)
        heading = index.model().headerData(index.column(), Qt.Orientation.Horizontal)
        editor.setAccessibleName(str(heading or ""))
        return editor
