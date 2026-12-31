"""Small pictures of the photos of a slideshow, for the list of the panel of a title.

A photo of many megapixels, or on a network share, takes time to read: they are read outside the
interface thread, one at a time, and only those that the list shows are asked for. Each is turned
as the camera held it (:func:`~bdstyler.encoders.pictures.probe_picture`), as the disc shows it.

The threads are those of :mod:`bdstyler.gui.frame_loader`: stopped with their owner, joined when
the application quits.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, Signal, Slot
from PySide6.QtGui import QImage, QImageReader, QTransform

from bdstyler.encoders.pictures import PictureError, probe_picture

from .frame_loader import ThreadJob, run_job, track

__all__ = ["PhotoThumbnails", "Thumbnail", "read_thumbnail"]

#: EXIF orientations that turn a photo by a quarter: its width and height change places.
_QUARTER_TURNS = (5, 6, 7, 8)


@dataclass(frozen=True)
class Thumbnail:
    """What could be read of a photo."""

    #: The picture, upright and no larger than asked; ``None``: it cannot be shown.
    image: QImage | None = None
    #: Without a picture: the file is not there.
    missing: bool = False
    #: Without a picture: it is not one that a disc can take.
    unreadable: bool = False


def read_thumbnail(path: Path, box: QSize) -> Thumbnail:
    """The photo ``path`` reduced to fit in ``box`` (pixels), upright; never raises."""
    try:
        if not path.is_file():
            return Thumbnail(missing=True)
        orientation = probe_picture(path).orientation
    except (PictureError, OSError, ValueError):  # ValueError: a NUL character in the path
        return Thumbnail(unreadable=True)
    reader = QImageReader(str(path))
    reader.setDecideFormatFromContent(True)
    reader.setAutoTransform(False)  # turned below, as the disc turns it
    wanted = box.transposed() if orientation in _QUARTER_TURNS else box
    size = reader.size()
    if size.isValid() and (size.width() > wanted.width() or size.height() > wanted.height()):
        # a JPEG is then decoded at a fraction of its size
        reader.setScaledSize(size.scaled(wanted, Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        return Thumbnail()
    if image.width() > wanted.width() or image.height() > wanted.height():
        image = image.scaled(
            wanted,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return Thumbnail(_upright(image, orientation))


def _upright(image: QImage, orientation: int) -> QImage:
    """``image`` turned as the EXIF ``orientation`` of its file says it was held."""
    if orientation in _QUARTER_TURNS:
        image = image.transformed(QTransform().rotate(90 if orientation in (5, 6) else 270))
    if orientation in (2, 5, 7):
        image = image.flipped(Qt.Orientation.Horizontal)
    elif orientation == 3:
        image = image.flipped(Qt.Orientation.Horizontal | Qt.Orientation.Vertical)
    elif orientation == 4:
        image = image.flipped(Qt.Orientation.Vertical)
    return image


class _ReadJob(ThreadJob):
    """One photo read."""

    def __init__(self, path: Path, box: QSize, closed: threading.Event) -> None:
        super().__init__(closed)
        self.path = path
        self.box = QSize(box)
        self.outcome: Thumbnail | None = None

    def run(self) -> None:  # worker thread
        if not self.cancelled():
            self.outcome = read_thumbnail(self.path, self.box)


class PhotoThumbnails(QObject):
    """The thumbnails of the photos, kept once read; the list that shows them is its parent."""

    #: A photo was read, or could not be: its path.
    read = Signal(object)

    def __init__(self, box: QSize, parent: QObject | None = None) -> None:
        super().__init__(parent)
        #: The size in pixels that the pictures fit in.
        self.box = QSize(box)
        self._known: dict[Path, Thumbnail] = {}
        self._wanted: list[Path] = []
        self._job: _ReadJob | None = None
        self._closed = threading.Event()
        closed = self._closed
        self.destroyed.connect(lambda *_: closed.set())  # no reference to self: it is gone
        track(self)

    def get(self, path: Path) -> Thumbnail | None:
        """What was read of ``path``; ``None``: not read yet."""
        return self._known.get(path)

    def want(self, paths: Iterable[Path]) -> None:
        """Reads these photos, in this order, in place of those asked before."""
        self._wanted = [path for path in dict.fromkeys(paths) if path not in self._known]
        self._pump()

    def forget(self) -> None:
        """Photos are read again when asked: a file may have changed or come back."""
        self._known.clear()

    def cancel(self) -> None:
        """Wants nothing any more (:func:`~bdstyler.gui.frame_loader.stop_all_jobs`)."""
        self._wanted.clear()
        if self._job is not None:
            self._job.stop.set()

    def is_busy(self) -> bool:
        return self._job is not None or bool(self._wanted)

    def _pump(self) -> None:
        if self._job is not None or not self._wanted:
            return
        self._job = _ReadJob(self._wanted.pop(0), self.box, self._closed)
        run_job(self._job, self._on_finished)

    @Slot()
    def _on_finished(self) -> None:
        job, self._job = self._job, None
        if job is not None and job.outcome is not None:
            self._known[job.path] = job.outcome
            self.read.emit(job.path)
        self._pump()
