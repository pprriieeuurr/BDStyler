"""Fixtures of the interface tests (the session ``QApplication``: ``tests/conftest.py``).

* ``fake_frames`` (every test): ffmpeg's place in the pictures of a title is taken by a recording
  fake, so that no window test starts a process, and a test can hold, fail or count extractions;
* ``pump`` waits for what a worker thread will deliver to the interface thread;
* ``make_preview``, ``pictured``, ``shows`` and ``times_heard`` build a ``FramePreview`` and read
  it (its picture is the fake's, whose colour is the instant);
* ``make_panel`` builds the "Title" panel on the ``film`` and ``doc`` of the test module, as the
  window wires it;
* ``choose_encoding`` picks a mode in the "Video" combo of a title panel, ``choose_deinterlace``
  a choice in its "Deinterlacing" one, ``choose_sound`` a sound in the list under its audio tracks;
* ``fake_detection`` takes the place of the task and of ffmpeg in the detection of chapters of
  the chapter editor: it finds what the test says, at once, and records what was asked;
* ``picker_answers``, ``choose_button`` and ``with_a_thumbnail`` stand for the dialog that chooses
  a thumbnail's instant on the picture, which no test may run modally, and find its button;
* ``make_dialog``, ``with_videos``, ``writers`` and ``reading`` are what the tests of the rate
  and of the video format of the "Compile disc" dialog share: the dialog on a project (a writer
  that refuses what the real one refuses and writes nothing), the sample project with videos
  analysed at given rates, the two writers, and what the dialog says of its checks and suggestion;
* ``menu_size_row`` reads the "Resolution" row of the menu form of a properties panel: the size it
  states, the note about a menu that is not the disc's size, and the button that converts it;
* ``burning``, ``image`` and ``make_burn_dialog`` are what the tests of the burn dialog share: the
  simulated machine and its drives, an ISO image, and the dialogs that open on them;
  ``looking_by_hand`` keeps the dialog from looking at its drive by itself, ``left`` tells what a
  burn from a folder leaves beside it, and ``no_waiting_for_images`` that nobody waits for an image
  that cannot be erased;
* ``held`` holds the image of a disc folder at its start (``iso_spy`` of the root conftest), so
  that a test sees a burn while its image is being written;
* ``on_screen`` tells the windows that fit themselves to their screen (``gui/screen_fit.py``) how
  much of it is usable: the offscreen platform has one screen of 800x800 only; ``roomy_screen``
  makes it a screen of 1920x1040 (full HD, a taskbar of 40 px), for the tests of a window that asks
  for more than 768 px in width (the compile dialog: 1000 px) and whose minimum width the screen
  must therefore not lower.
"""

from __future__ import annotations

import gc
import itertools
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent, QRect, QSettings, Qt
from PySide6.QtGui import QClipboard, QColor, QFont, QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QWidget

from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.burn import BurnError, BurnOptions, BurnReport, Disc, DiscState, Drive, VerifyReport
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.scsi import TransportError
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.burn.system_tool import BurnTool
from bdstyler.core import folder_image
from bdstyler.core.chapter_detection import DetectionRequest
from bdstyler.core.frames import Frame, FrameCache, FrameKey
from bdstyler.core.frames import extract_for_preview as real_extract_for_preview
from bdstyler.core.settings import SettingsStore
from bdstyler.gui import burn_dialog, chapter_editor, frame_loader, links, main_window, screen_fit
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.compile_dialog import CompileDialog, DiscChoice
from bdstyler.gui.design import theme as design_theme
from bdstyler.gui.design import tokens
from bdstyler.gui.design.accent import AccentPicker
from bdstyler.gui.design.dialog import ShellDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.frame_picker import FramePickerDialog
from bdstyler.gui.frame_preview import FramePreview, PreviewState
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.gui.shell.file_view import FileView
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.i18n import tr
from bdstyler.models import (
    FPS_23_976,
    AudioMode,
    Chapter,
    Deinterlace,
    EncodingMode,
    FrameRate,
    Project,
    Title,
)
from bdstyler.tasks import CancelCheck, OperationCancelled, ProgressCallback, TaskContext

#: Windows held by reference cycles of their own: only the cyclic garbage collector frees them
#: (in the tests, ``TrackTable`` is freed at once). Without a parent, such a window would die on
#: whatever thread runs the collector, maybe the worker of a later test, while Qt widgets must
#: die on their own thread: the CI of v0.7.1 crashed so once. A ``MenuView`` holds itself by its
#: guide editor: hundreds were left to the collector, which destroyed one while Qt listed the
#: widgets, and corrupted the memory (the CI of the tags v2.0.4 and v2.1.4).
FREED_BY_THE_COLLECTOR = (
    AccentPicker,
    FileView,
    FramePreview,
    MenuView,
    ShellDialog,  # every dialog of BDStyler: compile, burn, preferences, palette…
    TitlePanel,
)


def top_level_widgets() -> list[QWidget]:
    """``QApplication.topLevelWidgets()``, with the collector off while the list is made.

    Before Python 3.12, the Python objects made for the list could start the collector halfway:
    it destroyed a widget that was still to be listed (one that a test left without a parent) and
    the memory of the process was corrupted. The CI on Python 3.11 crashed so more than once
    (v0.12.0, and the runs of the tags v1.2.6, v2.0.4 and v2.1.4).
    """
    gc.disable()
    try:
        return QApplication.topLevelWidgets()
    finally:
        gc.enable()


def _working(window: QWidget) -> bool:
    """Whether a compilation or a burn runs in ``window``, a dialog of it or itself."""
    dialogs: list[QWidget] = [window]
    dialogs += window.findChildren(BurnDialog)
    dialogs += window.findChildren(CompileDialog)
    return any(
        isinstance(each, (BurnDialog, CompileDialog)) and each.is_running() for each in dialogs
    )


def delete_leftover_windows() -> None:
    """Deletes on the main thread the windows of BDStyler and those above that a test left
    without a parent; one in which a compilation or a burn still runs is left alone (deleting
    its thread would abort), and ``make_dialog`` deletes its dialogs itself once their work has
    ended. A ``MainWindow`` is never freed otherwise: each change of the main color restyles
    every widget there is, so that left alive they made the later tests of the colors slow, and
    each one a test builds leaves about 14 MB behind (the collector does not free it: Qt holds
    it by the bound methods connected to its actions, where the collector cannot see), so that
    the test process grew to 10 GB, and the macOS runner, which has 7 GB, swapped through the end
    of the suite and did not finish it in the 30 minutes it has.

    Also does what the event loop would have done: deletes the widgets that were told to
    ``deleteLater`` (the inspector drops the labels of its form that way). ``processEvents``
    does not, so they would wait, parentless and shown by the next test's events, and take the
    activation from the window that test opens (``test_the_focus_is_painted`` failed so, after
    the tests of the palette).
    """
    if QApplication.instance() is None:
        return
    for widget in top_level_widgets():
        if (
            isinstance(widget, (main_window.MainWindow, *FREED_BY_THE_COLLECTOR))
            and shiboken6.isValid(widget)  # not deleted with a window before it
            and widget.parent() is None
            and not _working(widget)
        ):
            if isinstance(widget, main_window.MainWindow):
                delete_undo_stack_of(widget)
            shiboken6.delete(widget)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def delete_undo_stack_of(window: main_window.MainWindow) -> None:
    """Deletes the undo stack of the project of a window, before the window and without a signal.

    A ``QUndoStack`` empties itself when it dies, and says so by signals. Left to the collector
    after the window, it did so while the Python objects connected to it were being cleared, and
    the macOS run of the first attempt to delete the main windows crashed in its destructor.
    Deleted first, it would tell the window, whose slots ask it whether the project is saved:
    the Python object of a stack that is being deleted is already invalid, and each slot would
    print an error. So the stack is silenced first: nothing is left to hear it die.
    """
    document = getattr(window, "document", None)
    if document is not None and shiboken6.isValid(document):
        stack = document.undo_stack
        if shiboken6.isValid(stack):
            stack.blockSignals(True)
            shiboken6.delete(stack)


@pytest.fixture(autouse=True)
def delete_parentless_windows() -> Iterator[None]:
    """After each test, ``delete_leftover_windows``."""
    yield
    delete_leftover_windows()


@pytest.fixture(autouse=True)
def preferences_not_offered(monkeypatch: pytest.MonkeyPatch) -> None:
    """A machine without ffprobe: after an analysis, the window would open the box that offers
    the Preferences, and wait there.
    """
    monkeypatch.setattr(main_window.MainWindow, "_ask_open_preferences_box", lambda *_: False)


def release_modifiers() -> None:
    """Puts the keyboard state of the application back to "no modifier pressed".

    A key or a click that ``QTest`` sends with Ctrl, Shift or Alt leaves that modifier as the
    state of the application (``QGuiApplication.keyboardModifiers()``) until the next plain key
    or click. The next test that runs in the same process then starts with it, and whatever asks
    that state without an event of its own acts as if the key were held: ``selectRow`` of an
    extended-selection table extends or toggles the selection instead of replacing it
    (``test_move_here_moves_the_selected_chapter_and_selects_its_new_place`` failed so, when the
    tests of Ctrl+G ran before it in the same worker).
    """
    if QApplication.instance() is None:
        return
    if QGuiApplication.keyboardModifiers() == Qt.KeyboardModifier.NoModifier:
        return
    probe = QWidget()  # any widget does: a release without modifier is what resets the state
    QTest.keyRelease(probe, Qt.Key.Key_Shift)
    shiboken6.delete(probe)


@pytest.fixture(autouse=True)
def no_modifier_left_pressed() -> Iterator[None]:
    """After each test, ``release_modifiers``."""
    yield
    release_modifiers()


@pytest.fixture
def release_modifiers_now() -> Callable[[], None]:
    """What the end of every test does (``no_modifier_left_pressed``), for a test to do at once
    and look at the result.
    """
    return release_modifiers


@pytest.fixture
def clean_up_now() -> Callable[[], None]:
    """What the end of every test does (``delete_parentless_windows``), for a test to do at once
    and look at the result.
    """
    return delete_leftover_windows


#: The folders of the preferences of the tests, numbered within a session.
_PREFERENCES = itertools.count()


@pytest.fixture(scope="session")
def preferences_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("preferences")


@pytest.fixture(autouse=True)
def preferences_apart(monkeypatch: pytest.MonkeyPatch, preferences_root: Path) -> None:
    """No test of the interface reads or writes the preferences of the person who runs it: the
    preferences, the journal and the recovery copies go to a folder of the test, and the layout
    of the window to a file there instead of the settings of the system.
    """
    folder = preferences_root / str(next(_PREFERENCES))
    monkeypatch.setenv("BDSTYLER_CONFIG_DIR", str(folder))

    def layout(*_names: str) -> QSettings:
        return QSettings(str(folder / "layout.ini"), QSettings.Format.IniFormat)

    monkeypatch.setattr(main_window, "QSettings", layout)


@pytest.fixture(scope="session", autouse=True)
def the_look_of_the_application(qapp: QApplication) -> None:
    """The application has the look of BDStyler (style sheet, palette, 13 px font) from the first
    test, as a window gives it when it opens. Without it, a test saw the buttons and the font of
    Qt when it ran alone or before the first test that opens a window, and those of BDStyler
    after it: a layout that held in a run of its file failed in the run of the whole suite.
    """
    design_theme.ensure(qapp, tokens.theme())


#: What Arial at 13 px (the font of the tests on Windows) lacks to be as wide as DejaVu Sans, in
#: pixels a letter: measured on the layouts that the CI on Linux (DejaVu Sans) refused, to a few
#: percent.
_LETTER_SPACING_OF_DEJAVU_SANS = 0.9


@pytest.fixture
def wider_font(qapp: QApplication) -> Iterator[None]:
    """The font of the application as wide as DejaVu Sans, the font of the CI on Linux and of many
    systems. What holds in a narrow space with Segoe UI or Arial must hold in it too, and the
    tests that run on Windows only would not say: there, the font gets a little more room between
    its letters. Elsewhere it is the font of the machine, which is DejaVu Sans on Linux and does
    not need it.
    """
    usual = qapp.font()
    wide = QFont(usual)
    if sys.platform == "win32":
        wide.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, _LETTER_SPACING_OF_DEJAVU_SANS)
    qapp.setFont(wide)
    yield
    qapp.setFont(usual)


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
    is the instant (:meth:`frame` tells which; the size of the box of a thumbnail, which is asked
    at its size), and a record of what was asked.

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
    def frame(cls, time_ms: int, size: tuple[int, int] | None = None) -> Frame:
        """The picture made for an instant: every pixel has its colour, opaque; of ``SIZE``
        (4x3) unless a ``size`` is given (what :meth:`__call__` does for a key that covers a
        box). ``SIZE`` is read when the picture is made: a test may change it.
        """
        width, height = size or cls.SIZE
        colour = cls.colour(time_ms)
        pixel = bytes([colour.red(), colour.green(), colour.blue(), 255])
        return Frame(width, height, pixel * (width * height))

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
            if key.height is None:  # a preview: the picture of the fake
                return self.frame(key.time_ms)
            return self.frame(key.time_ms, (key.width, key.height))  # a thumbnail: its box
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


class RefusingWriter(BdmvkitWriter):
    """What the real writer refuses and counts, without the tools it needs to write."""

    def missing_requirements(self) -> list[str]:
        return []


class EmptyDiscWriter(RefusingWriter):
    """The same, and an empty disc folder when it is asked to write."""

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        (out_dir / "BDMV").mkdir(parents=True)
        return WriteResult(disc_dir=out_dir, clips=())


@pytest.fixture
def writers() -> SimpleNamespace:
    """``writers.refusing`` and ``writers.empty_disc``: the two writers (classes) of the tests of
    the "Compile disc" dialog that never encode.
    """
    return SimpleNamespace(refusing=RefusingWriter, empty_disc=EmptyDiscWriter)


@pytest.fixture
def make_dialog(
    qapp: QApplication, sample_project: Project, tmp_path: Path
) -> Callable[..., CompileDialog]:
    """``make_dialog(project=None, set_disc_field=None, writer=None)``: a "Compile disc" dialog,
    shown, that is only looked at (the project is the sample one by default).
    """

    def make(
        project: Project | None = None,
        set_disc_field: Callable[[str, DiscChoice], None] | None = None,
        writer: RefusingWriter | None = None,
    ) -> CompileDialog:
        dialog = CompileDialog(
            project or sample_project,
            base_dir=tmp_path,
            writer=writer or RefusingWriter(),
            iso_backend=None,
            set_disc_field=set_disc_field,
        )
        dialog.show()
        return dialog

    return make


@pytest.fixture
def with_videos(
    sample_project: Project, analysed_title: Callable[..., Title]
) -> Callable[..., Project]:
    """``with_videos(*(rate, length in ms))``: the sample project with a video analysed at each
    of these rates; the disc is at 23.976, or at ``disc=``.
    """

    def make(*videos: tuple[FrameRate, int], disc: FrameRate = FPS_23_976) -> Project:
        for rate, length in videos:
            sample_project.add_title(analysed_title(length, frame_rate=rate))
        sample_project.disc.frame_rate = disc
        return sample_project

    return make


class DialogReading:
    """What a "Compile disc" dialog says, as a user reads it."""

    #: The checks that say a video is converted to the rate of the disc, whatever the sentence.
    CONVERSION = "title.frame_rate_"

    @classmethod
    def conversions(cls, dialog: CompileDialog) -> int:
        """How many warnings of the plan announce a video converted to the rate of the disc."""
        plan = dialog._assessment.plan
        assert plan is not None
        return sum(issue.code.startswith(cls.CONVERSION) for issue in plan.warnings)

    @staticmethod
    def lines(dialog: CompileDialog) -> list[str]:
        """The lines of the list of checks."""
        return [dialog.checks_list.item(row).text() for row in range(dialog.checks_list.count())]

    @staticmethod
    def suggested(dialog: CompileDialog) -> str | None:
        """What the suggestion says (its sentence and its button), ``None`` when it is not shown."""
        choice = dialog.rate_choice
        if not choice.suggestion.isVisible():
            return None
        return f"{choice.suggestion_label.text()} | {choice.suggestion_button.text()}"

    @staticmethod
    def rates(dialog: CompileDialog) -> list[str]:
        """The texts of the list of rates."""
        combo = dialog.rate_combo
        return [combo.itemText(i) for i in range(combo.count())]


@pytest.fixture
def reading() -> type[DialogReading]:
    """``reading.lines(dialog)``, ``.suggested(dialog)``, ``.conversions(dialog)`` and
    ``.rates(dialog)``: what the dialog says.
    """
    return DialogReading


class MenuSizeRow(SimpleNamespace):
    """What the menu form of a properties panel says about the size of the menu."""

    size: str  #: the "Resolution" row: "1280 × 720 (celle du disque)" or "1920 × 1080"
    note: str  #: the red note about a menu that is not the size of the disc ("" when it is)
    flagged: bool  #: whether the note is shown
    convert: QPushButton  #: the "Convert to the disc format" button (hidden with the note)
    label: QLabel  #: the label of the note


@pytest.fixture
def menu_size_row() -> Callable[[QWidget], MenuSizeRow]:
    """``menu_size_row(panel)``: the size row and the conversion of the menu form of ``panel``."""

    def read(panel: QWidget) -> MenuSizeRow:
        size, note = panel.findChild(QLabel, "menu-size"), panel.findChild(QLabel, "menu-size-note")
        convert = panel.findChild(QPushButton, "menu-convert")
        shown = panel.findChild(QWidget, "menu-mismatch")  # holds the note and the button
        assert size and note and convert and shown
        # ``isHidden``, not ``isVisible``: a form that has just been built is shown by the event
        # loop, but it is the panel that hides or does not hide the note
        return MenuSizeRow(
            size=size.text(),
            note=note.text(),
            flagged=not shown.isHidden(),
            convert=convert,
            label=note,
        )

    return read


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
def choose_deinterlace() -> Callable[[TitlePanel, Deinterlace], None]:
    """``choose_deinterlace(panel, choice)``: picks ``choice`` in the "Deinterlacing" combo of a
    title panel as a click on its list does.
    """

    def choose(panel: TitlePanel, choice: Deinterlace) -> None:
        combo = panel.deinterlace_combo
        index = next(i for i in range(combo.count()) if combo.value_at(i) is choice)
        combo.setCurrentIndex(index)
        combo.activated.emit(index)

    return choose


@pytest.fixture
def choose_sound() -> Callable[[TitlePanel, AudioMode], None]:
    """``choose_sound(panel, mode)``: picks ``mode`` in the list of the sound of the audio track
    selected in a title panel as a click on its list does.
    """

    def choose(panel: TitlePanel, mode: AudioMode) -> None:
        combo = panel.audio_mode_box.combo
        index = next(i for i in range(combo.count()) if combo.value_at(i) is mode)
        combo.setCurrentIndex(index)
        combo.activated.emit(index)

    return choose


@pytest.fixture
def choose_look() -> Callable[..., None]:
    """``choose_look(panel, color=..., size=...)``: picks a color and/or a size (``None``: the
    disc's) in the lists of the look of the subtitle track selected in a title panel, as a click
    on each list does; what is not given is left as it is.
    """

    def choose(panel: TitlePanel, *, color: object = ..., size: object = ...) -> None:
        box = panel.subtitle_track_box
        for combo, value in ((box.color_combo, color), (box.size_combo, size)):
            if value is ...:
                continue
            index = next(i for i in range(combo.count()) if combo.value_at(i) is value)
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


# --------------------------------------------------------------------------- #
# The burn dialog: a machine of simulated drives, an image, dialogs that open on them
# --------------------------------------------------------------------------- #
class Machine:
    """A machine and its burners, ``S:``, ``T:``… — simulated drives that a test can change
    (a disc that is put in), swap (a new blank disc) or take away (a drive unplugged)."""

    LETTERS = "STUV"

    def __init__(self, *drives: SimulatedDrive) -> None:
        self.drives = list(drives)
        #: A drive that the system refuses to open, by its number.
        self.refused: dict[int, TransportError] = {}

    def backend(self) -> MmcBackend:
        return MmcBackend(self._list, self._open)

    def _list(self) -> list[Drive]:
        return [self.drive(number) for number in range(len(self.drives))]

    @classmethod
    def drive(cls, number: int) -> Drive:
        return Drive(f"sim:{number}", f"BDSTYLER SIMULATED {number}", f"{cls.LETTERS[number]}:")

    def _open(self, drive: Drive) -> SimulatedDrive:
        number = int(drive.address.removeprefix("sim:"))
        if number in self.refused:
            raise self.refused[number]
        simulated = self.drives[number]
        simulated.closed = False
        return simulated


class Broken:
    """A burning backend with a defect: what is asked of it raises something unexpected."""

    def __init__(self, *, looks: bool = True, rewritable: bool = False) -> None:
        self.looks = looks
        self.rewritable = rewritable

    def drives(self) -> list[Drive]:
        return [Machine.drive(0)]

    def disc(self, drive: Drive) -> Disc:
        if not self.looks:
            raise RuntimeError("défaut simulé du regard")
        kind = "BD-RE" if self.rewritable else "BD-R"
        return Disc(
            DiscState.BLANK,
            kind,
            25_025_314_816,
            "SIM",
            (17984, 8992),
            rewritable=self.rewritable,
        )

    def burn(
        self, image: Path, drive: Drive, options: BurnOptions, context: TaskContext | None = None
    ) -> BurnReport:
        raise RuntimeError("défaut simulé de la gravure")


class Unlooked:
    """The backend of a system that says nothing of the disc, as macOS' ``hdiutil``: the disc is
    ``UNKNOWN``, a burn is handed over — ``burned`` keeps what it was asked — and a disc is never
    read back."""

    def __init__(self) -> None:
        self.burned: list[tuple[Path, BurnOptions]] = []

    def drives(self) -> list[Drive]:
        return [Machine.drive(0)]

    def disc(self, drive: Drive) -> Disc:
        return Disc(DiscState.UNKNOWN)

    def burn(
        self, image: Path, drive: Drive, options: BurnOptions, context: TaskContext | None = None
    ) -> BurnReport:
        self.burned.append((image, options))
        return BurnReport(drive, image.stat().st_size, 1.0, 1.0, verified=True, ejected=True)

    def verify(
        self,
        image: Path,
        drive: Drive,
        context: TaskContext | None = None,
        *,
        eject: bool = False,
    ) -> VerifyReport:
        raise BurnError("Le système ne relit pas un disque.")


def blank(**settings: object) -> SimulatedDrive:
    """A burner that holds a blank BD-R and makes nobody wait."""
    return SimulatedDrive(settle_polls=0, **settings)  # type: ignore[arg-type]


def rewritable(**settings: object) -> SimulatedDrive:
    """A burner that holds a BD-RE, empty unless ``data`` says otherwise."""
    return blank(profile=0x43, format_polls=0, **settings)


def used(**settings: object) -> SimulatedDrive:
    """A burner that holds a BD-RE with something on it."""
    return rewritable(data=bytearray(b"\x5a" * 2048 * 300), **settings)


def items(combo: object) -> list[str]:
    """The texts of a combo box."""
    return [combo.itemText(index) for index in range(combo.count())]  # type: ignore[attr-defined]


@pytest.fixture
def looking_by_hand(monkeypatch: pytest.MonkeyPatch) -> None:
    """The burn dialog looks at its drive by itself every two seconds: with this fixture only the
    looks that the test asks for (``dialog.look()``, then ``dialog.wait()``) happen, so that a disc
    is put in, and seen, when the test says."""
    monkeypatch.setattr(burn_dialog, "_LOOK_EVERY_MS", 3_600_000)


@pytest.fixture
def no_waiting_for_images(monkeypatch: pytest.MonkeyPatch) -> None:
    """An image that cannot be erased is tried again after a pause: nobody waits for it."""
    monkeypatch.setattr(folder_image, "_REMOVE_PAUSE", 0.0)


@pytest.fixture
def left(images_left: Callable[[Path], list[Path]]) -> Callable[[Path], list[Path]]:
    """``left(folder)``: what a burn from ``folder`` must not leave beside it (the ISO image of the
    dialog's tests, ``film.iso``, is not one of them)."""
    return lambda folder: [path for path in images_left(folder) if path.name != "film.iso"]


@pytest.fixture
def burning(scsi: Any) -> SimpleNamespace:
    """What the tests of the burn dialog use to set the scene: ``Machine``, ``Broken`` and
    ``Unlooked`` (a system that says nothing of the disc, as macOS), the drives ``blank()``,
    ``rewritable()`` and ``used()``, ``on_disc(image)`` (what a drive holds once the image is
    burned), ``writes(drive)`` (the commands that wrote to it) and ``items(combo)``; the texts
    ``BLANK`` (what the dialog says of a blank BD-R), ``BURN_TOOL`` (a burning program of the
    system) and ``HANDED_OVER`` (what the dialog says once the image went to it).
    """
    return SimpleNamespace(
        Machine=Machine,
        Broken=Broken,
        Unlooked=Unlooked,
        blank=blank,
        rewritable=rewritable,
        used=used,
        on_disc=scsi.on_disc,
        writes=scsi.writes,
        items=items,
        BLANK="BD-R vierge, 25,0 Go (BDSTYL-SIM-000)",
        BURN_TOOL=BurnTool("Graveur d'essai", Path("graveur"), ("{image}",)),
        HANDED_OVER="Gravure confiée à « Graveur d'essai ». Dans sa fenêtre, choisissez le graveur",
    )


class HeldBuild:
    """The image maker of a disc folder, held at its start until the test lets it go: the burn
    is then at its first part (``reached`` is set once the maker is waiting)."""

    def __init__(self, iso_spy: Any) -> None:
        self.reached = threading.Event()
        self.release = threading.Event()
        iso_spy.before = self._wait

    def _wait(self) -> None:
        self.reached.set()
        assert self.release.wait(20.0), "the test never let the build go"


@pytest.fixture
def held(iso_spy: Any) -> HeldBuild:
    return HeldBuild(iso_spy)


@pytest.fixture
def image(tmp_path: Path) -> Path:
    """An ISO image of 300 sectors and a little more."""
    path = tmp_path / "film.iso"
    path.write_bytes(bytes(range(256)) * 8 * 300 + b"fin")
    return path


@pytest.fixture
def make_burn_dialog(qapp: QApplication, image: Path) -> Iterator[Callable[..., BurnDialog]]:
    """Dialogs on a machine (or on a backend), shown, their first look made — and their burn
    ended when it started by itself. ``make_burn_dialog(machine=None, *, backend=None,
    auto_start=False, path=None, confirm_overwrite=None, settings=None)``: ``machine`` is a
    ``Machine`` or one drive (none: a machine with a blank disc); the dialog burns ``path`` or the
    ``image``. No question is expected unless an answer is given for it.
    """
    created: list[BurnDialog] = []

    def make(
        machine: Machine | SimulatedDrive | None = None,
        *,
        backend: object = None,
        auto_start: bool = False,
        path: Path | None = None,
        confirm_overwrite: Callable[[Disc], bool] | None = None,
        confirm_mismatch: Callable[[str], bool] | None = None,
        settings: SettingsStore | None = None,
    ) -> BurnDialog:
        if isinstance(machine, SimulatedDrive):
            machine = Machine(machine)
        if backend is None:
            backend = (machine or Machine(blank())).backend()
        dialog = BurnDialog(
            path or image,
            backend=backend,  # type: ignore[arg-type]
            auto_start=auto_start,
            settings=settings,
        )
        dialog.confirm_cancel = lambda: pytest.fail("confirmation inattendue")
        dialog.confirm_overwrite = confirm_overwrite or (
            lambda disc: pytest.fail("effacement demandé sans raison")
        )
        dialog.confirm_mismatch = confirm_mismatch or (
            lambda warning: pytest.fail("question sur la famille du disque sans raison")
        )
        dialog.system_burner.find = lambda: pytest.fail("outil du système inattendu")
        created.append(dialog)
        dialog.show()
        assert dialog.wait()
        return dialog

    yield make
    for dialog in created:  # never a burn nor a look still running at the end of a test
        if not shiboken6.isValid(dialog):
            continue
        dialog.request_cancel()
        ended = dialog.wait()
        dialog.stop_looking(5.0)
        # Without a parent, the dialog would wait for the cyclic garbage collector, which can
        # run on the worker thread of a later test: Qt widgets die on their own thread, here.
        if ended:
            shiboken6.delete(dialog)


@pytest.fixture
def on_screen(monkeypatch: pytest.MonkeyPatch) -> Callable[[QRect], None]:
    """``on_screen(rect)``: the windows that fit themselves to their screen
    (``gui/screen_fit.py``) find ``rect`` as the usable part of it, the taskbar left out."""

    def use(available: QRect) -> None:
        monkeypatch.setattr(screen_fit, "available_geometry", lambda widget: available)

    return use


@pytest.fixture
def roomy_screen(on_screen: Callable[[QRect], None]) -> None:
    """The usable part of the screen is that of a full HD screen, a taskbar of 40 px taken out: a
    window that asks for more than the 768 px of width that the offscreen screen leaves keeps the
    minimum width that it asks for (``screen_fit.fit_to_screen`` lowers it to what the screen
    holds)."""
    on_screen(QRect(0, 0, 1920, 1040))
