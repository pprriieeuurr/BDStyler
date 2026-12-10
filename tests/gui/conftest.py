"""Fixtures of the interface tests (the session ``QApplication``: ``tests/conftest.py``).

* ``fake_frames`` (every test): ffmpeg's place in the pictures of a title is taken by a recording
  fake, so that no window test starts a process, and a test can hold, fail or count extractions;
* ``pump`` waits for what a worker thread will deliver to the interface thread;
* ``make_preview``, ``pictured``, ``shows`` and ``times_heard`` build a ``FramePreview`` and read
  it (its picture is the fake's, whose colour is the instant);
* ``make_panel`` builds the "Title" panel on the ``film`` and ``doc`` of the test module, as the
  window wires it;
* ``choose_encoding`` picks a mode in the "Video" combo of a title panel;
* ``fake_detection`` takes the place of the task and of ffmpeg in the detection of chapters of
  the chapter editor: it finds what the test says, at once, and records what was asked;
* ``picker_answers``, ``choose_button`` and ``with_a_thumbnail`` stand for the dialog that chooses
  a thumbnail's instant on the picture, which no test may run modally, and find its button.
"""

from __future__ import annotations

import gc
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QClipboard, QColor, QGuiApplication
from PySide6.QtWidgets import QApplication, QDialog, QPushButton, QWidget

from bdstyler.core.chapter_detection import DetectionRequest
from bdstyler.core.frames import Frame, FrameCache, FrameKey
from bdstyler.core.frames import extract_for_preview as real_extract_for_preview
from bdstyler.gui import chapter_editor, frame_loader, links
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.compile_dialog import CompileDialog
from bdstyler.gui.diagnosis_dialog import DiagnosisDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.frame_picker import FramePickerDialog
from bdstyler.gui.frame_preview import FramePreview, PreviewState
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.recovery import RecoveryDialog
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.i18n import tr
from bdstyler.models import Chapter, EncodingMode, Project, Title
from bdstyler.tasks import CancelCheck, OperationCancelled, TaskContext

#: Windows held by reference cycles of their own: only the cyclic garbage collector frees them
#: (in the tests, ``MainWindow`` is never freed and ``TrackTable`` at once). Without a parent,
#: such a window would die on whatever thread runs the collector, maybe the worker of a later
#: test, while Qt widgets must die on their own thread: the CI of v0.7.1 crashed so once.
FREED_BY_THE_COLLECTOR = (
    BurnDialog,
    CompileDialog,
    DiagnosisDialog,
    FramePickerDialog,
    FramePreview,
    PreferencesDialog,
    RecoveryDialog,
    TitlePanel,
)


def delete_leftover_windows() -> None:
    """Deletes on the main thread the windows above that a test left without a parent; a
    compilation or a burn still running is left alone (deleting its thread would abort), and
    ``make_dialog`` deletes its dialogs itself once their work has ended.

    Also does what the event loop would have done: deletes the widgets that were told to
    ``deleteLater`` (the inspector drops the labels of its form that way). ``processEvents``
    does not, so they would wait, parentless and shown by the next test's events, and take the
    activation from the window that test opens (``test_the_focus_is_painted`` failed so, after
    the tests of the palette).
    """
    if QApplication.instance() is None:
        return
    # The collector is kept off while the list is made: before Python 3.12, the Python objects
    # made for it could start it halfway, destroy a window still to be listed and crash the
    # interpreter (the CI of v0.12.0, on Python 3.11).
    gc.disable()
    try:
        widgets = QApplication.topLevelWidgets()
    finally:
        gc.enable()
    for widget in widgets:
        if (
            isinstance(widget, FREED_BY_THE_COLLECTOR)
            and shiboken6.isValid(widget)  # not deleted with a window before it
            and widget.parent() is None
            and not (isinstance(widget, (BurnDialog, CompileDialog)) and widget.is_running())
        ):
            shiboken6.delete(widget)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture(autouse=True)
def delete_parentless_windows() -> Iterator[None]:
    """After each test, ``delete_leftover_windows``."""
    yield
    delete_leftover_windows()


@pytest.fixture
def clean_up_now() -> Callable[[], None]:
    """What the end of every test does (``delete_parentless_windows``), for a test to do at once
    and look at the result.
    """
    return delete_leftover_windows


@pytest.fixture(autouse=True)
def opened_outside(monkeypatch: pytest.MonkeyPatch) -> list[str | Path]:
    """No test opens a browser or a file manager: what BDStyler would have handed to the
    system (:mod:`bdstyler.gui.links`, its only doors) is noted here instead, the addresses as
    they are and the folders as their path.
    """
    opened: list[str | Path] = []

    def note(target: str | Path) -> bool:
        opened.append(target)
        return True

    monkeypatch.setattr(links, "open_url", note)
    monkeypatch.setattr(links, "open_folder", note)
    return opened


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    """Document on the sample project; ``menus[0]`` is the main menu."""
    return ProjectDocument(sample_project)


@pytest.fixture
def offscreen_clipboard(qapp: QApplication) -> Iterator[QClipboard]:
    """The clipboard of the "offscreen" platform, emptied before and after the test.

    That clipboard lives in the test process. On a real platform (``QT_QPA_PLATFORM`` set to
    something else), the test is skipped: it would overwrite the clipboard of the user.
    """
    if QGuiApplication.platformName() != "offscreen":
        pytest.skip("needs the offscreen platform: the system clipboard is left alone")
    board = QGuiApplication.clipboard()
    board.clear()
    yield board
    board.clear()


class FakeFrames:
    """Stands for ffmpeg in ``bdstyler.gui.frame_loader``: no process, a 4x3 picture whose colour
    is the instant (:meth:`frame` tells which), and a record of what was asked.

    An extraction that has nothing to wait for (no gate, no ``delay``) ends at once, whatever the
    cancellation; one that waits polls ``cancel()`` like ``run_capture`` does and ends in
    ``OperationCancelled`` unless ``ignore_cancel`` (ffmpeg that was about to finish).
    """

    SIZE = (4, 3)

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        #: The extractions started, in order.
        self.calls: list[FrameKey] = []
        #: The extractions that saw their cancellation, in order.
        self.cancelled: list[FrameKey] = []
        #: The most extractions that ran at the same time.
        self.max_running = 0
        #: Seconds that every extraction lasts at least.
        self.delay = 0.0
        self.ignore_cancel = False
        self._lock = threading.Lock()
        self._running = 0
        self._gates: dict[FrameKey | None, threading.Event] = {}
        self._failure: BaseException | None = None
        self._monkeypatch = monkeypatch

    @property
    def times(self) -> list[int]:
        """The instants (ms) of the extractions started."""
        return [key.time_ms for key in self.calls]

    @staticmethod
    def colour(time_ms: int) -> QColor:
        """The colour of the picture of an instant: its 24 low bits."""
        return QColor(time_ms & 255, time_ms >> 8 & 255, time_ms >> 16 & 255)

    @classmethod
    def frame(cls, time_ms: int) -> Frame:
        """The picture made for an instant: every pixel has its colour, opaque."""
        colour = cls.colour(time_ms)
        pixel = bytes([colour.red(), colour.green(), colour.blue(), 255])
        return Frame(cls.SIZE[0], cls.SIZE[1], pixel * (cls.SIZE[0] * cls.SIZE[1]))

    def hold(self, key: FrameKey | None = None) -> None:
        """The extractions of ``key`` (of every key: ``None``) wait until :meth:`release`."""
        self._gates[key] = threading.Event()

    def release(self, key: FrameKey | None = None) -> None:
        """Lets go what :meth:`hold` kept back: the extractions of ``key``, or all of them."""
        for held in [held for held in self._gates if key is None or held == key]:
            self._gates.pop(held).set()

    def fail_with(self, error: BaseException | None) -> None:
        """From now on every extraction ends by raising ``error`` (``None``: succeeds again)."""
        self._failure = error

    def use_real(self) -> None:
        """Back to the real extraction (ffmpeg) for the rest of the test."""
        self._monkeypatch.setattr(frame_loader, "extract_for_preview", real_extract_for_preview)

    def __call__(self, key: FrameKey, cancel: CancelCheck) -> Frame:  # worker thread
        with self._lock:
            self.calls.append(key)
            self._running += 1
            self.max_running = max(self.max_running, self._running)
            gate = self._gates.get(key, self._gates.get(None))
        try:
            deadline = time.monotonic() + self.delay
            while (gate is not None and not gate.is_set()) or time.monotonic() < deadline:
                if cancel() and not self.ignore_cancel:
                    with self._lock:
                        self.cancelled.append(key)
                    raise OperationCancelled
                time.sleep(0.002)
            if self._failure is not None:
                raise self._failure
            return self.frame(key.time_ms)
        finally:
            with self._lock:
                self._running -= 1


@pytest.fixture(autouse=True)
def fake_frames(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeFrames]:
    """No test of the interface runs ffmpeg for the picture of a title (``use_real()`` brings it
    back), and none leaves an extraction thread behind or a picture in the shared cache.
    """
    fake = FakeFrames(monkeypatch)
    monkeypatch.setattr(frame_loader, "extract_for_preview", fake)
    frame_loader.shared_cache().clear()
    yield fake
    fake.release()
    frame_loader.stop_all_jobs()
    frame_loader.shared_cache().clear()
    assert frame_loader.running_jobs() == 0


@pytest.fixture
def pump(qapp: QApplication) -> Callable[..., None]:
    """``pump(condition, timeout=5.0)``: runs the events of the interface thread until the
    condition holds (what a worker thread delivers arrives that way); fails after ``timeout``.
    """

    def run(condition: Callable[[], bool], timeout: float = 5.0) -> None:
        deadline = time.monotonic() + timeout
        while not condition():
            if time.monotonic() > deadline:
                pytest.fail(f"the condition did not hold within {timeout:g} s")
            qapp.processEvents()
            time.sleep(0.005)

    return run


@pytest.fixture
def make_preview(qapp: QApplication) -> Iterator[Callable[..., FramePreview]]:
    """``make_preview(title=None, *, shown=True, debounce_ms=0, cache=None)``: a preview of
    ``title``, shown unless ``shown`` is false; hidden again at the end of the test.
    """
    made: list[FramePreview] = []

    def build(
        title: Title | None = None,
        *,
        shown: bool = True,
        debounce_ms: int = 0,
        cache: FrameCache | None = None,
    ) -> FramePreview:
        preview = FramePreview(debounce_ms=debounce_ms, cache=cache)
        made.append(preview)
        preview.set_source(title)
        if shown:
            preview.show()
        return preview

    yield build
    for preview in made:
        if shiboken6.isValid(preview):
            preview.hide()


@pytest.fixture
def pictured(pump: Callable[..., None]) -> Callable[..., None]:
    """``pictured(preview, at=None, timeout=5.0)``: waits until the preview shows a picture (the
    one of ``at`` ms, if given); a picture that is on show while the next one is made is not.
    """

    def wait(preview: FramePreview, at: int | None = None, timeout: float = 5.0) -> None:
        pump(
            lambda: preview.state is PreviewState.SHOWN and (at is None or preview.time_ms == at),
            timeout,
        )

    return wait


@pytest.fixture
def shows() -> Callable[[FramePreview, int], bool]:
    """``shows(preview, time_ms)``: whether the picture on show is the fake's for ``time_ms``."""

    def check(preview: FramePreview, time_ms: int) -> bool:
        image = preview.current_image()
        return image is not None and image.pixelColor(0, 0) == FakeFrames.colour(time_ms)

    return check


@pytest.fixture
def times_heard() -> Callable[[FramePreview], list[int]]:
    """``times_heard(preview)``: the list that grows by each ``timeChanged`` of the preview."""

    def listen(preview: FramePreview) -> list[int]:
        heard: list[int] = []
        preview.timeChanged.connect(heard.append)
        return heard

    return listen


class PickerAnswers:
    """Stands for ``FramePickerDialog.exec``: records the dialogs that were to be run, moves each
    to ``move_to`` (ms, if set) as a user would, and answers ``accept``.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.opened: list[FramePickerDialog] = []
        self.move_to: int | None = None
        self.accept = True

        def run(dialog: FramePickerDialog) -> int:  # a function: it is the dialog's method
            self.opened.append(dialog)
            if self.move_to is not None:
                dialog.preview.seek(self.move_to, now=True)
            return QDialog.DialogCode.Accepted if self.accept else QDialog.DialogCode.Rejected

        monkeypatch.setattr(FramePickerDialog, "exec", run)


@pytest.fixture
def picker_answers(monkeypatch: pytest.MonkeyPatch) -> PickerAnswers:
    return PickerAnswers(monkeypatch)


@pytest.fixture
def choose_button() -> Callable[[QWidget], QPushButton]:
    """``choose_button(panel)``: the "Choose on the picture…" button of a properties panel."""

    def find(panel: QWidget) -> QPushButton:
        return next(
            button
            for button in panel.findChildren(QPushButton)
            if button.text() == tr("Choisir sur l'image…")
        )

    return find


@pytest.fixture
def with_a_thumbnail(analysed_title: Callable[..., Title]) -> Callable[[Project], Title]:
    """``with_a_thumbnail(project)``: the first title of ``project`` is analysed (a minute at
    23.976 pictures a second) and its file is there; the button ``btn-play`` of the sample
    project takes its thumbnail from it. Returns the title.
    """

    def prepare(project: Project) -> Title:
        film, made = project.titles[0], analysed_title()
        film.source_path, film.media = made.source_path, made.media
        button = project.menus[0].get_button("btn-play")
        assert button is not None
        button.thumbnail_title_id = film.id
        return film

    return prepare


@pytest.fixture
def choose_encoding() -> Callable[[TitlePanel, EncodingMode], None]:
    """``choose_encoding(panel, mode)``: picks ``mode`` in the "Video" combo of a title panel as
    a click on its list does.
    """

    def choose(panel: TitlePanel, mode: EncodingMode) -> None:
        combo = panel.encoding_combo
        index = next(i for i in range(combo.count()) if combo.value_at(i) is mode)
        combo.setCurrentIndex(index)
        combo.activated.emit(index)

    return choose


@pytest.fixture
def make_panel(
    doc: ProjectDocument, film: Title, qapp: QApplication
) -> Iterator[Callable[..., TitlePanel]]:
    """``make_panel(title=None, *, shown=True)``: the "Title" panel on ``title`` (the ``film`` of
    the test module, which also provides the ``doc`` that holds it), as the window wires it;
    hidden again at the end of the test.
    """
    made: list[TitlePanel] = []

    def build(title: Title | None = None, *, shown: bool = True) -> TitlePanel:
        panel = TitlePanel()
        made.append(panel)
        doc.titleChanged.connect(panel.on_title_changed)
        panel.set_context(doc, (title or film).id)
        if shown:
            panel.show()
            qapp.processEvents()
        return panel

    yield build
    for panel in made:
        if shiboken6.isValid(panel):
            panel.hide()


class FakeDetection:
    """Stands for the task and for ffmpeg in ``bdstyler.gui.chapter_editor``: the detection of
    chapters runs at once, in the interface thread, and finds what :meth:`finds` says or fails
    with what :meth:`fail_with` says. It records what the editor asked.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        #: What ``detect_chapters`` was given, in order.
        self.requests: list[DetectionRequest] = []
        #: The text and the parent of each task that was run, in order.
        self.texts: list[str] = []
        self.parents: list[QWidget] = []
        #: Called while the task runs, as the user could act with the dialog open.
        self.meanwhile: Callable[[], None] | None = None
        self._chapters: list[Chapter] = []
        self._failure: BaseException | None = None
        monkeypatch.setattr(chapter_editor, "run_task", self._run_task)
        monkeypatch.setattr(chapter_editor, "detect_chapters", self._detect)

    def finds(self, *times_ms: int) -> None:
        """From now on the detection finds chapters at these instants (the first one at 0),
        named as the real one names them.
        """
        self._chapters = [
            Chapter(time_ms=time_ms, name=tr("Chapitre {number}").format(number=number))
            for number, time_ms in enumerate(times_ms, start=1)
        ]

    def fail_with(self, error: BaseException) -> None:
        """From now on the detection ends by raising ``error``."""
        self._failure = error

    def _run_task(
        self, parent: QWidget, text: str, task: Callable[[TaskContext], object]
    ) -> object:
        self.parents.append(parent)
        self.texts.append(text)
        if self.meanwhile is not None:
            self.meanwhile()
        return task(TaskContext())

    def _detect(self, request: DetectionRequest, context: TaskContext) -> list[Chapter]:
        self.requests.append(request)
        if self._failure is not None:
            raise self._failure
        return list(self._chapters)


@pytest.fixture
def fake_detection(monkeypatch: pytest.MonkeyPatch) -> FakeDetection:
    """No test of the interface decodes a video to find chapters (a test that wants the real
    detection does not ask for this fixture).
    """
    return FakeDetection(monkeypatch)
