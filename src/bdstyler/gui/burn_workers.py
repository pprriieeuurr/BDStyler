"""The threads of the "Burn the disc" dialog: the look at the drives, the burn, the check of a disc.

None blocks the interface (the dialog is in :mod:`.burn_dialog`):

* the drives and the disc of the chosen one are looked at in a **short-lived thread**
  (:class:`Look`): a drive that has just taken a disc can make a command wait, and the window
  must not. It is a plain Python thread that knows nothing of Qt — the dialog comes and takes what
  it found — so that the dialog can close, or go, without waiting for a drive that does not
  answer;
* the burn runs in a **worker thread** (:class:`BurnWorker`): its progress comes back as signals,
  and a stop goes through a ``threading.Event`` that the burn reads between two commands;
* the check of a disc that was burned before — read, compared with its image, nothing written —
  runs in a worker thread of the same kind (:class:`VerifyWorker`).

A worker burns an image, or a disc folder: the folder is first written as a temporary ISO image
(:class:`~bdstyler.core.folder_image.TemporaryImage`), which takes minutes for a full disc and is
the first part of the progress bar. The image belongs to whoever made the ``TemporaryImage`` — the
dialog erases it once the worker has ended. A BD-RE that holds data is erased only once the user
agreed, which is asked before those minutes: the worker looks at the disc again after the image is
written, and writes nothing if it is not the disc that the user agreed to erase.
"""

from __future__ import annotations

import logging
import threading
import traceback
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QWidget

from bdstyler.burn import (
    Backend,
    BurnCancelled,
    BurnError,
    BurnOptions,
    Disc,
    Drive,
    VerifyCancelled,
    find_drive,
)
from bdstyler.core.folder_image import TemporaryImage
from bdstyler.i18n import tr
from bdstyler.tasks import OperationCancelled, TaskContext, ToolError

__all__ = ["BUILD_SHARE", "BurnWorker", "Look", "Sight", "VerifyWorker", "look_at"]

_LOG = logging.getLogger(__name__)

#: The part of the progress bar that is the image of a folder being written; the burn, and the
#: check of the disc, have the rest. The disk writes the image far faster than the burner burns it.
BUILD_SHARE = 0.1


@dataclass(frozen=True, slots=True)
class Sight:
    """What a look at the drives found."""

    #: The drives of the machine; ``None``: they were not listed this time.
    drives: tuple[Drive, ...] | None
    #: The drive whose disc was looked at; ``None``: there is no drive.
    drive: Drive | None
    #: Its disc; ``None``: it could not be looked at, and ``problem`` says why.
    disc: Disc | None
    problem: str = ""


def look_at(
    backend: Backend, drive: Drive | None, *, list_drives: bool, prefer: str | None = None
) -> Sight:
    """Looks once at the drives (when ``list_drives``) and at the disc of ``drive``. When
    ``drive`` is ``None`` or has gone, it is the drive that ``prefer`` names (the one of the last
    burn), else the first one. Never raises."""
    drives: tuple[Drive, ...] | None = None
    disc: Disc | None = None
    problem = ""
    try:
        if list_drives:
            drives = tuple(backend.drives())
            if drive is None or all(known.address != drive.address for known in drives):
                drive = find_drive(drives, prefer) or (drives[0] if drives else None)
        if drive is not None:
            disc = backend.disc(drive)
    except BurnError as exc:
        problem = str(exc)
    except Exception:  # a defect must not leave the dialog waiting for an answer
        _LOG.exception("looking at the drives")
        problem = tr("Erreur interne en interrogeant le graveur (détails dans le journal).")
    return Sight(drives, drive, disc, problem)


class Look:
    """A look at the drives, in a thread of its own: ``sight`` is what it found, ``None`` for
    as long as it looks.

    The thread holds nothing of Qt: a look that nobody waits for any more ends by itself and
    is forgotten, wherever the dialog has gone.
    """

    def __init__(
        self,
        backend: Backend,
        drive: Drive | None,
        *,
        list_drives: bool,
        prefer: str | None = None,
    ) -> None:
        self.sight: Sight | None = None
        self._thread = threading.Thread(
            target=self._run,
            args=(backend, drive, list_drives, prefer),
            name="burn-look",
            daemon=True,
        )
        self._thread.start()

    def _run(
        self, backend: Backend, drive: Drive | None, list_drives: bool, prefer: str | None
    ) -> None:
        self.sight = look_at(backend, drive, list_drives=list_drives, prefer=prefer)

    def join(self, timeout: float) -> None:
        """Waits for the look, ``timeout`` seconds at most."""
        self._thread.join(timeout)


def _identity(disc: Disc) -> tuple[object, ...]:
    """What tells one disc from another, and not one look at it from another (the speeds, and
    what the drive says when it is not ready, may change)."""
    return (
        disc.state,
        disc.kind,
        disc.capacity,
        disc.media_id,
        disc.label,
        disc.rewritable,
        disc.unformatted,
    )


class _Worker(QThread):
    """A worker thread of the dialog: ``start()`` executes ``run`` in the thread, which says how
    it ended by signal — never by raising, which would be lost in the thread.

    A stop goes through :meth:`cancel`, from the interface thread; the work reads it between two
    commands to the drive.
    """

    progressed = Signal(str, float)
    succeeded = Signal(object)  # BurnReport, or VerifyReport
    failed = Signal(str, bool)  # the message; the disc received data
    stopped = Signal(object)  # BurnCancelled
    crashed = Signal(str)  # program defect: full traceback, for the log

    def __init__(self, backend: Backend, drive: Drive, parent: QWidget | None) -> None:
        super().__init__(parent)
        self._backend = backend
        self._drive = drive
        self._stop = threading.Event()

    def cancel(self) -> None:
        """Requests a stop; called from the interface thread (``threading.Event`` is safe)."""
        self._stop.set()

    @property
    def cancel_requested(self) -> bool:
        return self._stop.is_set()

    def run(self) -> None:  # worker thread
        context = TaskContext(progress=self.progressed.emit, cancel=self._stop.is_set)
        try:
            report = self._work(context)
        except BurnCancelled as exc:
            self.stopped.emit(exc)
        except OperationCancelled:  # stopped before the drive was written to
            self.stopped.emit(self._untouched())
        except ToolError as exc:
            self.failed.emit(str(exc), bool(getattr(exc, "written", False)))
        except Exception:  # a defect must not freeze the interface: it is reported
            self.crashed.emit(traceback.format_exc())
        else:
            self.succeeded.emit(report)

    def _work(self, context: TaskContext) -> object:
        raise NotImplementedError

    def _untouched(self) -> BurnCancelled:
        """A stop that came before the disc was touched: while the image of a folder was written."""
        return BurnCancelled(written=False)


class BurnWorker(_Worker):
    """Worker thread of a burn.

    ``source`` is an image to burn, or the :class:`~bdstyler.core.folder_image.TemporaryImage` of
    a disc folder, which the worker writes first — unless an earlier disc of the series has
    written it already, and it burns that. ``confirmed``: the disc that the user agreed to
    erase (``options.overwrite``); after the image of a folder is written, the worker looks at the
    disc again and burns nothing if it is another.
    """

    def __init__(
        self,
        backend: Backend,
        source: Path | TemporaryImage,
        drive: Drive,
        options: BurnOptions,
        parent: QWidget | None = None,
        *,
        confirmed: Disc | None = None,
    ) -> None:
        super().__init__(backend, drive, parent)
        self._source = source
        self._options = options
        self._confirmed = confirmed

    def _work(self, context: TaskContext) -> object:
        source = self._source
        if not isinstance(source, TemporaryImage):
            image = source
        elif source.path is not None:  # a disc of the series that is burned again from the image
            image = source.path
        else:
            image = source.build(context.scaled(0.0, BUILD_SHARE))
            self._confirm_disc(context)
            context = context.scaled(BUILD_SHARE, 1.0)
        return self._backend.burn(image, self._drive, self._options, context)

    def _confirm_disc(self, context: TaskContext) -> None:
        """The image is written: the disc that the user agreed to erase, minutes ago, must still
        be the one in the drive. Raises :class:`~bdstyler.burn.BurnError` if it is not, and
        :class:`~bdstyler.tasks.OperationCancelled` after a stop."""
        context.check()
        confirmed = self._confirmed
        if confirmed is None or not self._options.overwrite:
            return
        now = self._backend.disc(self._drive)
        if _identity(now) != _identity(confirmed):
            raise BurnError(
                tr(
                    "Le disque du graveur n'est plus celui dont vous avez accepté l'effacement "
                    "pendant la préparation de l'image : rien n'a été écrit. Recommencez la "
                    "gravure."
                )
            )


class VerifyWorker(_Worker):
    """Worker thread of the check of a disc: its sectors are read and compared with ``image``,
    nothing is written. ``eject``: the tray is opened afterwards."""

    def __init__(
        self,
        backend: Backend,
        image: Path,
        drive: Drive,
        *,
        eject: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(backend, drive, parent)
        self._image = image
        self._eject = eject

    def _work(self, context: TaskContext) -> object:
        return self._backend.verify(self._image, self._drive, context, eject=self._eject)

    def _untouched(self) -> BurnCancelled:
        return VerifyCancelled()
