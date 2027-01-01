"""The pictures that buttons show of their videos, got outside the interface thread.

A button that shows a video (``Button.thumbnail_title_id`` at ``thumbnail_time_ms``) shows its
picture in the editor and in the thumbnails of the menus, in place of the play sign. The pictures
come from ffmpeg and take from a tenth of a second to more than a second each, so painting never
asks for one: the painters are given what is here (:meth:`ThumbnailLoader.frame_for`,
:meth:`~ThumbnailLoader.frames_for`), which is a lookup in memory, and the sign where there is
none yet.

What asks is the code that sees a change, not the one that draws: a menu that opens
(:meth:`~ThumbnailLoader.request_menu`), then, after a pause of :data:`SETTLE_MS` that a burst of
changes keeps restarting, the changes of the project that can change a picture (the title of a
button or its instant, the size of the button, a title that was analysed or relinked). So a
button being resized asks for its picture once, at the size where the mouse was released, and a
picture that arrives repaints without asking for anything: a cache that is too small for the
pictures cannot make a loop of asking, arriving, repainting and losing it again.

The pictures are those of the compile (:func:`bdstyler.core.thumbnails.wanted_thumbnails`: the
size of the box of the button, covered, at the instant of a picture of the video), so what is
shown is what the disc will carry. The first picture of the video behind a menu (since 2.8.0,
:func:`bdstyler.core.frames.background_key`) is got the same way, for the canvas and the
thumbnails of the menus (:meth:`ThumbnailLoader.background_frame`). The pictures are extracted
**one at a time** in a thread of their own, through the jobs of :mod:`bdstyler.gui.frame_loader`
(the same registry, the same stop and join when the application quits, and the same
``extract_for_preview`` that the tests replace), the keys waiting in a queue; where the loader of
the chapter editor keeps only the latest key.

What is remembered, and until when:

* the pictures, in a cache of their own (:data:`THUMBNAIL_BUDGET`), by the key of the file as it
  was: a file that is replaced has another key;
* the keys that failed, and the files that did not answer in time, so that a failure is not tried
  again at every change: until :meth:`~ThumbnailLoader.forget_failures` (a project that is opened,
  the preferences that name the tools) or a key that is not the same (another instant, another
  size, another file);
* that ffmpeg is missing, once (not once for each button): nothing more is asked until then.

Only the menus that the window shows are asked for first. The thumbnails of the other menus in
the panel on the left are asked for once the queue is empty, :data:`BACKGROUND_KEYS` pictures at
most for a project: a project of fifty chapter buttons does not queue fifty extractions that nobody
looked at. The others keep the play sign until their menu is opened. Once asked for, a menu says
again at each pause what its buttons show, even when no more pictures are asked for it: its card
shows what they show now (a picture that is here, or the sign), not what they showed before.

Everything here runs in the interface thread, but the extractions. Experimental: a picture of a
video in a button has not been tried on a player yet (since 2.2.0).
"""

from __future__ import annotations

import contextlib
import logging
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from PySide6.QtCore import QObject, QTimer, Signal, Slot
from shiboken6 import isValid

from bdstyler.core.frames import Frame, FrameCache, FrameKey, background_key
from bdstyler.core.thumbnail_area import frame_fits, layout_of
from bdstyler.core.thumbnails import wanted_thumbnails
from bdstyler.encoders.runner import ProcessTimeout
from bdstyler.models import Button, Menu, Title
from bdstyler.tasks import BackendUnavailableError, OperationCancelled, ToolError

from .document import ProjectDocument
from .frame_loader import _Job, start_job, track

__all__ = [
    "BACKGROUND_KEYS",
    "SETTLE_MS",
    "THUMBNAIL_BUDGET",
    "ThumbnailLoader",
]

_LOG = logging.getLogger(__name__)

#: Bytes of pictures that the loader keeps: 640 pictures of a button 600 pixels wide and 63 high.
THUMBNAIL_BUDGET: Final = 96 * 1024 * 1024
#: The pause after the last change of the project before the pictures are asked for.
SETTLE_MS: Final = 250
#: The pictures of the menus that the window does not show that are asked for, for a project.
BACKGROUND_KEYS: Final = 24


def _picture_files(title: Title | None) -> frozenset[Path | None]:
    """The files that the pictures of ``title`` are taken from: its video, or its photos."""
    if title is None:
        return frozenset()
    if title.slideshow is not None:
        return frozenset(slide.path for slide in title.slideshow.slides)
    return frozenset({title.source_path})


@dataclass(frozen=True, slots=True)
class _Shown:
    """What a button was last asked to show, to know that the picture it has is still its own."""

    title_id: str
    time_ms: int
    #: The size of its box: the size of the picture.
    size: tuple[int, int]
    key: FrameKey


class ThumbnailLoader(QObject):
    """Asks for the pictures of the buttons that show a video, and keeps them for the painters.

    The window that owns it is its parent: deleting the window ends the loader, and the extraction
    that runs for it. ``budget`` is what its cache keeps, in bytes.
    """

    #: ``(menu ids)``: the buttons of these menus show another picture than before (one arrived,
    #: or one was dropped because its title, its file or its instant changed): paint them again.
    changed = Signal(object)

    def __init__(self, parent: QObject | None = None, *, budget: int = THUMBNAIL_BUDGET) -> None:
        super().__init__(parent)
        self._cache = FrameCache(budget)
        self._doc: ProjectDocument | None = None
        #: The keys that wait for their turn, and the extraction that runs.
        self._queue: deque[FrameKey] = deque()
        self._job: _Job | None = None
        #: By (menu id, button id): what each button shows, as it was last asked.
        self._shown: dict[tuple[str, str], _Shown] = {}
        #: By menu id: the key of the picture of the video behind it, as it was last asked.
        self._backgrounds: dict[str, FrameKey] = {}
        #: The menus that the window showed, in the order of the asking, then those that it asks
        #: for on its own, which count against ``_background_left``.
        self._open: list[str] = []
        self._background_left = BACKGROUND_KEYS
        self._scanned = False  # the other menus were looked at since the project last changed
        self._failed: set[FrameKey] = set()
        self._stalled: set[Path] = set()  # the files that did not answer in time
        self._no_ffmpeg = False
        self._disposed = False
        self._closed = threading.Event()
        closed = self._closed
        self.destroyed.connect(lambda *_: closed.set())  # no reference to self: it is gone
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SETTLE_MS)
        self._timer.timeout.connect(self._settle)
        track(self)

    # ------------------------------------------------------------------ what the painters get
    def frame_for(self, menu_id: str, button: Button) -> Frame | None:
        """The picture that ``button`` of the menu ``menu_id`` shows, or ``None`` (the play sign).

        A lookup in memory and nothing else: no file is touched and nothing is asked for, because
        the painters call it for every repaint of the canvas. The picture is the one that was
        asked for the title, the instant and the size that the button has *now*, so that one that
        is being resized, or whose instant was just changed, shows the sign until the new picture
        has come, and never the picture of what it was.
        """
        shown = self._shown.get((menu_id, button.id))
        if shown is None or self._disposed:
            return None
        layout = layout_of(button)
        if (
            layout is None
            or layout.size != shown.size
            or button.thumbnail_title_id != shown.title_id
            or button.thumbnail_time_ms != shown.time_ms
        ):
            return None
        frame = self._cache.get(shown.key)
        return frame if frame is not None and frame_fits(frame, layout) else None

    def frames_for(self, menu: Menu) -> dict[str, Frame]:
        """The pictures of the buttons of ``menu`` that have one, by the id of the button: what
        ``render_menu_preview`` is given. Same rules as :meth:`frame_for`.
        """
        found: dict[str, Frame] = {}
        for button in menu.buttons():
            frame = self.frame_for(menu.id, button)
            if frame is not None:
                found[button.id] = frame
        return found

    def background_frame(self, menu: Menu) -> Frame | None:
        """The first picture of the video behind ``menu``, or ``None`` (none yet, or no video): a
        lookup in memory, as :meth:`frame_for`.
        """
        key = self._backgrounds.get(menu.id)
        if key is None or self._disposed or key.path != menu.background.video:
            return None
        return self._cache.get(key)

    # ------------------------------------------------------------------ what asks
    def set_document(self, doc: ProjectDocument | None) -> None:
        """Follows another project: what was asked for the previous one is dropped, what failed
        for it is forgotten (the pictures are kept: they are by file, and the same file may be
        in this project too).
        """
        self._detach()
        self.cancel()
        self._shown.clear()
        self._backgrounds.clear()
        self._open.clear()
        self._forget()
        self._doc = doc
        if doc is not None:
            for signal, slot in self._wiring(doc):
                signal.connect(slot)

    def request_menu(self, menu: Menu) -> None:
        """Asks for the pictures of the buttons of ``menu`` (the menu that the window shows now),
        those that are not here, not asked for and have not failed.
        """
        if self._doc is None:  # none, or disposed
            return
        if menu.id not in self._open:
            self._open.append(menu.id)
        self._ask(menu)
        self._pump()

    def forget_failures(self) -> None:
        """What failed, and that ffmpeg is missing, is tried again at the next pause: ffmpeg was
        installed, its folder was set, the video was brought back.
        """
        self._forget()
        self._timer.start()

    def cancel(self) -> None:
        """Wants nothing any more: stops the extraction that runs and drops those that wait (the
        loader of :func:`~bdstyler.gui.frame_loader.stop_all_jobs`, when the application quits). A
        key that was stopped is not a key that failed; it is asked again by the next request.
        """
        if isValid(self):  # the application quits after a window that is gone: its timer too
            self._timer.stop()
        self._queue.clear()
        self._scanned = False
        if self._job is not None:
            self._job.stop.set()

    def dispose(self) -> None:
        """The window closes: nothing is asked any more, and what the extraction that runs gives
        is dropped.
        """
        self._disposed = True
        self._detach()
        self.cancel()

    def is_busy(self) -> bool:
        """An extraction runs or waits for its turn."""
        return self._job is not None or bool(self._queue)

    # ------------------------------------------------------------------ internals
    def _forget(self) -> None:
        self._failed.clear()
        self._stalled.clear()
        self._no_ffmpeg = False
        self._background_left = BACKGROUND_KEYS
        self._scanned = False

    def _wiring(self, doc: ProjectDocument) -> tuple[tuple[Any, Callable[..., None]], ...]:
        """The signals of the project that can change a picture, and what answers each."""
        return (
            (doc.elementAdded, self._on_element),
            (doc.elementChanged, self._on_element),
            (doc.titleChanged, self._on_title),
            (doc.titleRemoved, self._on_title),
            (doc.menuChanged, self._on_changes),
            (doc.menuRemoved, self._on_menu_removed),
            (doc.projectChanged, self._on_changes),
        )

    def _detach(self) -> None:
        doc, self._doc = self._doc, None
        if doc is None:
            return
        with contextlib.suppress(RuntimeError, TypeError):  # the document is gone already
            for signal, slot in self._wiring(doc):
                signal.disconnect(slot)

    def _wanted(self, key: FrameKey) -> bool:
        """Whether ``key`` is still to be asked for: not here, not on its way, not failed."""
        return not (
            self._no_ffmpeg
            or key in self._failed
            or key.path in self._stalled
            or key in self._queue
            or (self._job is not None and self._job.key == key)
            or self._cache.get(key) is not None
        )

    def _ask(self, menu: Menu, room: int | None = None) -> int:
        """Notes what the buttons of ``menu`` show, and the video behind it, and queues the keys
        that are to be asked for, at most ``room`` of them if it is given; returns how many were
        queued. Takes one ``stat`` of the video behind the menu and of that of each button.
        """
        doc = self._doc
        assert doc is not None
        requests = wanted_thumbnails(doc.project, menu)
        moved = False
        asked = {request.button_id for request in requests}
        for slot in [slot for slot in self._shown if slot[0] == menu.id and slot[1] not in asked]:
            del self._shown[slot]
            moved = True
        queued = 0
        video = menu.background.video
        behind = None if video is None else background_key(video)
        if self._backgrounds.get(menu.id) != behind:
            if behind is None:
                del self._backgrounds[menu.id]
            else:
                self._backgrounds[menu.id] = behind
            moved = True
        if behind is not None and self._wanted(behind) and (room is None or room > 0):
            self._queue.append(behind)
            queued += 1
        for request in requests:
            button = menu.get_element(request.button_id)
            layout = layout_of(button) if isinstance(button, Button) else None
            if not isinstance(button, Button) or layout is None or layout.size is None:
                continue
            assert button.thumbnail_title_id is not None  # it has a layout
            shown = _Shown(
                button.thumbnail_title_id, request.requested_ms, layout.size, request.key
            )
            if self._shown.get((menu.id, button.id)) != shown:
                self._shown[(menu.id, button.id)] = shown
                moved = True
            if self._wanted(request.key) and (room is None or queued < room):
                self._queue.append(request.key)
                queued += 1
        if moved:
            self.changed.emit((menu.id,))
        return queued

    def _others(self) -> None:
        """The menus that the window did not show, once, when nothing else is to be extracted."""
        doc = self._doc
        if doc is None or self._scanned:
            return
        self._scanned = True
        for menu in doc.project.menus:
            if menu.id not in self._open and self._background_left > 0:
                self._background_left -= self._ask(menu, self._background_left)

    def _pump(self, *, others: bool = True) -> None:
        """Starts the next extraction if none runs; once the queue is empty, the loader may ask
        for the pictures of the other menus (never after a stop: nothing starts in the place of a
        job that was stopped).
        """
        if self._doc is None or self._job is not None or self._no_ffmpeg:
            return
        if not self._queue and others:
            self._others()
        while self._queue:
            key = self._queue.popleft()
            if key in self._failed or key.path in self._stalled or self._cache.get(key) is not None:
                continue  # settled while it waited
            self._job = start_job(key, self._closed, self._on_finished)
            return

    def _menus_showing(self, key: FrameKey) -> tuple[str, ...]:
        menus = {menu for (menu, _), shown in self._shown.items() if shown.key == key}
        menus.update(menu for menu, behind in self._backgrounds.items() if behind == key)
        return tuple(sorted(menus))

    def _drop(self, title_id: str) -> None:
        """Forgets what the buttons that show ``title_id`` were asked when its file is another one
        now (none of its photos, for a slideshow), or it has none (a slot) or is gone: what they
        have is not what they show.
        """
        doc = self._doc
        title = doc.project.get_title(title_id) if doc is not None else None
        paths = _picture_files(title)
        stale = [
            slot
            for slot, shown in self._shown.items()
            if shown.title_id == title_id and shown.key.path not in paths
        ]
        for slot in stale:
            del self._shown[slot]
        if stale:
            self.changed.emit(tuple(sorted({menu for menu, _ in stale})))

    # ------------------------------------------------------------------ what the project says
    def _on_element(self, menu_id: str, element_id: str) -> None:
        """A button that shows a video, or showed one, changed: ask again after the pause."""
        doc = self._doc
        menu = doc.project.get_menu(menu_id) if doc is not None else None
        element = menu.get_element(element_id) if menu is not None else None
        if (menu_id, element_id) in self._shown or (
            isinstance(element, Button) and element.thumbnail_title_id is not None
        ):
            self._timer.start()

    def _on_title(self, title_id: str) -> None:
        """A title was analysed, relinked or removed: its buttons ask again after the pause."""
        self._drop(title_id)
        self._timer.start()

    def _on_changes(self, *_args: object) -> None:
        self._timer.start()

    def _on_menu_removed(self, menu_id: str) -> None:
        if menu_id in self._open:
            self._open.remove(menu_id)
        for slot in [slot for slot in self._shown if slot[0] == menu_id]:
            del self._shown[slot]
        self._backgrounds.pop(menu_id, None)

    @Slot()
    def _settle(self) -> None:
        """The pause is over: the open menus say again what their buttons show, and so do the
        others whose pictures were asked for, which queue nothing here: their cards must not keep
        what a button showed before (the photos of a slideshow moved), even once no more pictures
        of menus that are not shown may be asked for.
        """
        doc = self._doc
        if doc is None:
            return
        self._scanned = False
        for menu_id in list(self._open):
            menu = doc.project.get_menu(menu_id)
            if menu is not None:
                self._ask(menu)
        others = {menu_id for menu_id, _ in self._shown}.difference(self._open)
        for menu in doc.project.menus:
            if menu.id in others:
                self._ask(menu, 0)
        self._pump()

    @Slot()
    def _on_finished(self) -> None:
        job, self._job = self._job, None
        if job is None:
            return
        outcome, job.outcome = job.outcome, None  # the cache keeps the picture, not the job
        if self._disposed:
            return
        key = job.key
        if isinstance(outcome, OperationCancelled) and job.stop.is_set():
            self._pump(others=False)  # stopped, not failed: what was asked since may start
            return
        arrived = False
        if isinstance(outcome, Frame):
            if outcome.width == key.width and key.height in (None, outcome.height):
                self._cache.put(key, outcome)
                arrived = True
            else:  # never drawn (``frame_fits``): not a picture for this key
                _LOG.error("A thumbnail came with another size than asked: %r", key)
                self._failed.add(key)
        elif isinstance(outcome, BackendUnavailableError):
            self._no_ffmpeg = True
            self._queue.clear()
        elif isinstance(outcome, BaseException):
            self._failed.add(key)
            if isinstance(outcome, ProcessTimeout):  # its other pictures would cost as long
                self._stalled.add(key.path)
            elif not isinstance(outcome, (ToolError, OSError)):
                _LOG.error("Extracting a thumbnail failed", exc_info=outcome)
        self._pump()
        if arrived:
            self.changed.emit(self._menus_showing(key))
