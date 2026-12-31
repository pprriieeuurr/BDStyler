"""Pictures of a title, taken outside the interface thread: one at a time, the latest wanted.

The preview of the chapter editor asks for a picture at every step of a slider, and ffmpeg takes
from a tenth of a second to more than a second to give one: asking in the interface thread would
freeze the window, asking for each step would pile up work nobody will look at.
:class:`FrameLoader` runs **one extraction at a time**
(:func:`~bdstyler.core.frames.extract_for_preview`, in a thread of its own). A new request stops
the one that runs (ffmpeg is killed within 50 ms) and what was asked last starts as soon as it has
ended: the pictures of the steps in between are never extracted. A picture that comes back for
something no longer wanted is kept in the cache, not shown.

Lifetime of the threads, which is what a ``QThread`` punishes (Qt aborts the process when one is
destroyed while it runs: the crash of the CI of v0.7.1):

* a job is a ``QThread`` without a parent, kept in a registry of this module until it has ended,
  so that Python never drops the object of a thread that still runs;
* a job is stopped when its loader says so (a new request, :meth:`FrameLoader.cancel`), when its
  loader is destroyed (the widget that owns it is deleted while ffmpeg runs: an ``Event`` that
  the ``destroyed`` signal sets, not tied to the loader), and when the application quits
  (:func:`stop_all_jobs`, joined on ``aboutToQuit``);
* the end of a job reaches the loader through ``QThread.finished``, a queued signal that dies
  with the loader: nothing arrives at a loader that has been deleted.

Everything here but the jobs themselves runs in the interface thread, the registry and the cache
included.

Another loader may run its extractions the same way (:func:`start_job`, :func:`track`): the one of
the thumbnails of the buttons keeps a queue of keys instead of the latest one
(:mod:`bdstyler.gui.thumbnail_loader`), and is stopped, joined and counted with these. A loader of
another kind of picture runs threads of its own the same way (:class:`ThreadJob`, :func:`run_job`):
the thumbnails of the photos of a slideshow (:mod:`bdstyler.gui.photo_thumbnails`).
"""

from __future__ import annotations

import functools
import logging
import threading
import weakref
from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import QCoreApplication, QObject, QThread, Signal, Slot

from bdstyler.core.frames import Frame, FrameCache, FrameKey, extract_for_preview
from bdstyler.i18n import tr
from bdstyler.tasks import OperationCancelled, ToolError

__all__ = [
    "FrameLoader",
    "ThreadJob",
    "run_job",
    "running_jobs",
    "shared_cache",
    "start_job",
    "stop_all_jobs",
    "track",
]

_LOG = logging.getLogger(__name__)


@functools.cache
def shared_cache() -> FrameCache:
    """The cache that the loaders share unless they are given their own: the picture chosen in
    the chapter editor is already there when the thumbnail picker opens on it.
    """
    return FrameCache()


# --------------------------------------------------------------------------- #
# Jobs
# --------------------------------------------------------------------------- #
class ThreadJob(QThread):
    """A job of a loader of pictures, run in a thread of its own (:func:`run_job`): only ``run``
    leaves the interface thread. ``closed`` is set when the loader is gone.
    """

    def __init__(self, closed: threading.Event) -> None:
        super().__init__()  # no parent: see the module
        #: Set by the loader to stop this job (superseded, cancelled).
        self.stop = threading.Event()
        self._closed = closed

    def cancelled(self) -> bool:
        """Polled by the work (a worker thread): ``threading.Event`` is safe to read."""
        return self.stop.is_set() or self._closed.is_set()


class _Job(ThreadJob):
    """One extraction."""

    def __init__(self, key: FrameKey, closed: threading.Event) -> None:
        super().__init__(closed)
        self.key = key
        #: The picture, or what raised in its place; ``None`` until the job has ended.
        self.outcome: Frame | BaseException | None = None

    def run(self) -> None:  # worker thread
        try:
            # looked up here, in this module, so that the tests can put a fake in its place
            self.outcome = extract_for_preview(self.key, self.cancelled)
        except BaseException as exc:  # handed to the interface thread, never raised here
            self.outcome = exc


#: The jobs that run (or have ended and are still to be forgotten), oldest first.
_JOBS: list[ThreadJob] = []


class _Stoppable(Protocol):
    """What :func:`stop_all_jobs` asks of a loader: to want nothing any more."""

    def cancel(self) -> None: ...


#: The loaders that are alive.
_LOADERS: weakref.WeakSet[_Stoppable] = weakref.WeakSet()


def _purge() -> None:
    """Forgets the jobs that have ended: dropping the last reference to one that has not would
    destroy a running thread.
    """
    _JOBS[:] = [job for job in _JOBS if not job.isFinished()]


def start_job(key: FrameKey, closed: threading.Event, finished: Callable[[], None]) -> _Job:
    """Starts the extraction of ``key`` in a thread of its own, registered here until it has
    ended. ``finished`` (a slot of the loader, which Qt queues to the interface thread and drops
    with the loader) is called when it has; ``closed`` stops it when set.
    """
    job = _Job(key, closed)
    run_job(job, finished)
    return job


def run_job(job: ThreadJob, finished: Callable[[], None]) -> None:
    """Starts ``job``, registered here until it has ended. ``finished`` (a slot of the loader,
    which Qt queues to the interface thread and drops with the loader) is called when it has.
    """
    _purge()
    job.finished.connect(finished)
    _JOBS.append(job)
    job.start()


def track(loader: _Stoppable) -> None:
    """Has :func:`stop_all_jobs` call ``loader.cancel()``, and joins the jobs when the application
    quits (also for a loader that is the first of its application).
    """
    _LOADERS.add(loader)
    app = QCoreApplication.instance()
    if app is not None:
        _stop_at_quit(app)


def running_jobs() -> int:
    """Number of extractions that have not ended yet (the stopped ones included)."""
    _purge()
    return len(_JOBS)


def stop_all_jobs(timeout_ms: int = 5000) -> None:
    """Stops every extraction, waits for the threads to end (at most ``timeout_ms`` each) and
    makes the loaders forget what they waited for: nothing starts again in the place of a job
    that was stopped.

    Runs when the application quits, so that no thread (nor ffmpeg) outlives the interpreter.
    """
    for loader in list(_LOADERS):
        loader.cancel()
    for job in _JOBS:  # also those of loaders that are gone
        job.stop.set()
    for job in _JOBS:
        job.wait(timeout_ms)
    _purge()


@functools.cache
def _stop_at_quit(app: QCoreApplication) -> None:
    """Joins the jobs when ``app`` quits: once for the application, however many loaders."""
    app.aboutToQuit.connect(stop_all_jobs)


# --------------------------------------------------------------------------- #
# Loader
# --------------------------------------------------------------------------- #
class FrameLoader(QObject):
    """Asks for pictures and delivers the one wanted last; the owner is its parent, so that
    deleting the owner ends the loader, and the job that runs for it.

    ``cache`` is where pictures are looked up first and kept (default: :func:`shared_cache`).
    """

    #: ``(FrameKey, Frame)``: the picture wanted (emitted at once if the cache has it).
    loaded = Signal(object, object)
    #: ``(FrameKey, error)``: the picture wanted could not be made. ``error`` is a ``ToolError``
    #: (ffmpeg missing, failing or without a picture: ``NoFrameError``, time limit) or an
    #: ``OSError``; a defect is logged and comes as a ``ToolError`` with a general message.
    failed = Signal(object, object)

    def __init__(self, cache: FrameCache | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._cache = shared_cache() if cache is None else cache  # an empty cache is falsy
        self._job: _Job | None = None
        #: What the owner waits for: set by a request, cleared once it was delivered or dropped.
        self._wanted: FrameKey | None = None
        self._closed = threading.Event()
        closed = self._closed
        self.destroyed.connect(lambda *_: closed.set())  # no reference to self: it is gone
        track(self)

    def is_busy(self) -> bool:
        """An extraction thread still runs (one that has been stopped counts until it ends)."""
        return self._job is not None

    def request(self, key: FrameKey) -> None:
        """Wants the picture of ``key``, and no longer the one asked before.

        ``loaded`` (or ``failed``) follows: at once if the cache has it, else when it has been
        extracted. The job that runs for another key is stopped; the one that runs for this key is
        left alone, even if it was stopped before (asked for, stopped, asked for again): when it
        ends it delivers, or starts again for what is still wanted.
        """
        self._wanted = key
        job = self._job
        if job is not None and job.key == key:
            return
        self._stop()
        self._dispatch()

    def cancel(self) -> None:
        """Wants nothing any more: stops the job that runs and drops what it was making."""
        self._wanted = None
        self._stop()

    # ------------------------------------------------------------------ internals
    def _stop(self) -> None:
        if self._job is not None:
            self._job.stop.set()

    def _dispatch(self) -> None:
        """Delivers what is wanted from the cache, or starts extracting it if no job runs (the
        one that runs, once it has ended, calls this again).
        """
        key = self._wanted
        if key is None:
            return
        frame = self._cache.get(key)
        if frame is not None:
            self._wanted = None
            self.loaded.emit(key, frame)
        elif self._job is None:
            self._job = start_job(key, self._closed, self._on_finished)

    @Slot()
    def _on_finished(self) -> None:
        job, self._job = self._job, None
        if job is None:
            return
        outcome, job.outcome = job.outcome, None  # the cache keeps the picture, not the job
        wanted = job.key == self._wanted
        if isinstance(outcome, Frame):
            self._cache.put(job.key, outcome)
            if wanted:
                self._wanted = None
                self.loaded.emit(job.key, outcome)
        elif isinstance(outcome, OperationCancelled) and job.stop.is_set():
            pass  # stopped: what is wanted now, if anything, starts below
        elif isinstance(outcome, BaseException):  # a cancellation nobody asked for is a defect
            error = _reportable(outcome)
            if wanted:
                self._wanted = None
                self.failed.emit(job.key, error)
        self._dispatch()


def _reportable(error: BaseException) -> ToolError | OSError:
    """The error as the owner shows it; a defect is logged and told in general terms."""
    if isinstance(error, (ToolError, OSError)):
        return error
    _LOG.error("Extracting a picture failed", exc_info=error)
    return ToolError(tr("La lecture de l'image a échoué de façon inattendue."))
