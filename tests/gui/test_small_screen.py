"""The dialogs that report on a long operation hold on a small screen (issue #32): the compile
dialog, the burn dialog, the diagnosis dialog and the error dialog, in each of the states where
they show messages. On a screen of 1024x576 points (a taskbar of 40 px) each fits, its messages are
in view and its buttons are reachable; on a large screen each is nearly what it was (the setup of
the compile dialog opens a little higher).

The screen is simulated (``on_screen``, see ``test_screen_fit.py``): the offscreen platform has one
screen of 800x800.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QFont, QScreen
from PySide6.QtWidgets import QApplication, QPlainTextEdit, QWidget

from bdstyler import i18n
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.burn import Drive
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.gui import burn_dialog, screen_fit
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.compile_dialog import CompileDialog
from bdstyler.gui.crash import ErrorDialog, report_details
from bdstyler.gui.diagnosis_dialog import DiagnosisDialog
from bdstyler.gui.screen_fit import FRAME_ROOM, room
from bdstyler.models import Project
from bdstyler.tasks import CancelCheck, ProgressCallback, TaskContext

#: 1024x576 points (1280x720 at 125 %), a taskbar of 40 px taken out: the smallest target.
SMALL = QRect(0, 0, 1024, 536)
#: A 1920x1080 screen at 100 %.
LARGE = QRect(0, 0, 1920, 1040)

#: The language and the size of the text (in points) that each test is run with: the five
#: languages at the usual size, and the one whose texts are the longest at a size larger by a
#: quarter.
LOOKS = [
    pytest.param("fr", 9.0, id="fr"),
    pytest.param("en", 9.0, id="en"),
    pytest.param("de", 9.0, id="de"),
    pytest.param("es", 9.0, id="es"),
    pytest.param("it", 9.0, id="it"),
    pytest.param("de", 11.25, id="de-large-text"),
]


@pytest.fixture(scope="module")
def usual_font(qapp: QApplication) -> Iterator[QFont]:
    """The font of the application as the module finds it, and as it leaves it.

    A change of the font of the application is told to every window that is alive, and a run of the
    whole suite keeps hundreds of them (a change took 5 s on a runner of GitHub, and much more on a
    macOS one): the font is changed as seldom as it can be, not at the start and at the end of each
    test."""
    before = qapp.font()
    yield before
    qapp.setFont(before)


@pytest.fixture(autouse=True)
def plain_text(request: pytest.FixtureRequest, qapp: QApplication, usual_font: QFont) -> None:
    """A test that does not ask for a look has the usual font, whichever one the test before had."""
    if "look" not in request.fixturenames and qapp.font() != usual_font:
        qapp.setFont(usual_font)


@pytest.fixture
def look(qapp: QApplication, usual_font: QFont) -> Iterator[Callable[[str, float], None]]:
    """``look(speaks, points)``: the language of the texts, and the size of their font (which
    stays until a test that does not ask for a look, or the end of the module, puts the usual one
    back: the tests of one size follow each other)."""
    speaking = i18n.current_language()

    def use(speaks: str, points: float) -> None:
        assert i18n.install(speaks) == speaks
        font = QFont(usual_font)
        font.setPointSizeF(points)
        if qapp.font() != font:
            qapp.setFont(font)

    yield use
    i18n.install(speaking)


def settled() -> None:
    """The events that a window leaves to the event loop (a layout, a timer of 0 ms) are handled."""
    for _ in range(10):
        QApplication.processEvents()


def in_view(widget: QWidget, dialog: QWidget) -> bool:
    """The whole of ``widget`` is inside the dialog."""
    assert widget.isVisible(), widget
    top_left = widget.mapTo(dialog, QPoint(0, 0))
    return dialog.rect().contains(QRect(top_left, widget.size()))


def holds(dialog: QWidget, available: QRect) -> None:
    """The dialog, and the least that it asks for, are inside the screen."""
    settled()
    allowed = room(available)
    assert dialog.width() <= allowed.width(), dialog.width()
    assert dialog.height() <= allowed.height(), dialog.height()
    assert dialog.minimumSizeHint().height() <= allowed.height(), dialog.minimumSizeHint()
    assert available.contains(dialog.frameGeometry()), dialog.frameGeometry()


# ---------------------------------------------------------------------- the compile dialog
class Waiting(BdmvkitWriter):
    """The real writer for what it refuses and counts; it writes nothing and waits for the stop."""

    ends = False  # True: it does not wait

    def missing_requirements(self) -> list[str]:
        return []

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
        context = TaskContext(progress, cancel)
        deadline = time.monotonic() + 20  # a safety net: a test never stays blocked
        while not self.ends and time.monotonic() < deadline:
            context.report("Encodage du film 1/2 : Film", 0.25)  # raises once it is canceled
            time.sleep(0.005)
        return WriteResult(disc_dir=out_dir, clips=())


class Ending(Waiting):
    """...and it succeeds at once."""

    ends = True


@pytest.mark.usefixtures("sample_media")
class TestTheCompileDialog:
    @pytest.fixture
    def make(
        self, sample_project: Project, tmp_path: Path, qapp: QApplication
    ) -> Iterator[Callable[..., CompileDialog]]:
        made: list[CompileDialog] = []

        def build(writer: Waiting | None = None, folder: str = "") -> CompileDialog:
            dialog = CompileDialog(
                sample_project,
                base_dir=tmp_path / folder,
                writer=writer or Waiting(),
                iso_backend=None,
            )
            made.append(dialog)
            return dialog

        yield build
        for dialog in made:
            dialog.request_cancel()
            if dialog.wait():  # never a worker thread still alive at the end of a test
                shiboken6.delete(dialog)

    @staticmethod
    def reads(dialog: CompileDialog) -> None:
        """The messages are in view, a few lines high at least, and the buttons are reachable."""
        log = dialog.log_view
        assert in_view(log, dialog)
        assert log.height() >= 4 * log.fontMetrics().lineSpacing()
        for widget in (dialog.progress_bar, dialog.step_label, dialog.close_button):
            assert in_view(widget, dialog)

    @pytest.mark.parametrize(("speaks", "points"), LOOKS)
    def test_it_holds_on_a_small_screen_before_during_and_after_the_compilation(
        self,
        make: Callable[..., CompileDialog],
        on_screen: Callable[[QRect], None],
        look: Callable[[str, float], None],
        speaks: str,
        points: float,
    ) -> None:
        look(speaks, points)
        on_screen(SMALL)
        dialog = make()
        dialog.show()
        holds(dialog, SMALL)
        assert dialog.compile_button.isEnabled() and in_view(dialog.compile_button, dialog)
        assert dialog.start()
        settled()
        holds(dialog, SMALL)
        self.reads(dialog)
        assert in_view(dialog.cancel_button, dialog)
        for number in range(30):  # a log that is long is read by scrolling it
            dialog._log(
                f"ligne {number} du journal de la compilation, assez longue pour se replier"
            )
        holds(dialog, SMALL)
        dialog.request_cancel()
        assert dialog.wait()
        holds(dialog, SMALL)
        self.reads(dialog)
        assert in_view(dialog.result_label, dialog)

    def test_a_message_that_wraps_in_several_lines_is_given_all_of_them(
        self, make: Callable[..., CompileDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        """The end of a compilation shows where the disc is, a path that wraps: the minimum that
        Qt gives the window does not count the lines that the width leaves a wrapped text (Windows
        grows the window by itself, the other platforms do not), and the settings, which have the
        room that is left, were cut off."""
        on_screen(LARGE)
        dialog = make(Ending(), folder="un-dossier-au-nom-assez-long-pour-se-replier-" * 3)
        dialog.show()
        assert dialog.start()
        assert dialog.wait()
        settled()
        layout = dialog.layout()
        assert layout is not None
        assert dialog.height() >= layout.totalMinimumHeightForWidth(dialog.width())
        assert dialog._settings_area.verticalScrollBar().maximum() == 0  # all of them are in view

    def test_the_lines_of_a_message_count_in_what_the_screen_holds(
        self, make: Callable[..., CompileDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        """A screen that holds the dialog with a message of one line, and not with the lines that
        the message takes, is a screen that is too short: the settings give way, and a bar shows
        what is out of view, instead of the settings being cut off with nothing to scroll."""
        folder = "un-dossier-au-nom-assez-long-pour-se-replier-" * 3
        on_screen(LARGE)
        measured = make(Ending(), folder=folder)
        measured.show()
        assert measured.start()
        assert measured.wait()
        settled()
        layout = measured.layout()
        assert layout is not None
        plain = layout.totalMinimumSize().height()
        wrapped = layout.totalMinimumHeightForWidth(measured.width())
        assert wrapped > plain  # the message takes more than a line
        usable = QRect(0, 0, 1920, (plain + wrapped) // 2 + FRAME_ROOM.height())
        on_screen(usable)
        dialog = make(Ending(), folder=folder)
        dialog.show()
        assert dialog.start()
        assert dialog.wait()
        settled()
        area = dialog._settings_area
        bar = area.verticalScrollBar()
        assert dialog.height() <= room(usable).height()
        assert not area.isVisible() or bar.maximum() == 0 or bar.isVisibleTo(area)
        assert dialog.minimumSizeHint().height() <= room(usable).height()

    def test_the_settings_give_their_room_to_the_messages_where_the_screen_is_short(
        self, make: Callable[..., CompileDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SMALL)
        dialog = make()
        dialog.show()
        assert dialog.start()
        assert not dialog._settings_area.isVisible()
        # and the messages, which had given way while the settings were in view, have their lines
        assert dialog.log_view.minimumHeight() == 120

    def test_a_dialog_that_grows_when_the_compilation_starts_is_brought_back_inside(
        self, make: Callable[..., CompileDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = make()
        dialog.show()
        settled()
        low = LARGE.bottom() + 1 - dialog.frameGeometry().height() - 5  # 5 px above the taskbar
        dialog.move(dialog.x(), low)
        settled()
        assert dialog.start()  # the progress appears: the dialog gets much higher
        settled()
        assert dialog._settings_area.isVisible()  # the screen holds it all: nothing is put away
        assert dialog.frameGeometry().top() < low
        assert dialog.frameGeometry().bottom() <= LARGE.bottom() + 4

    def test_a_dialog_that_grows_when_the_compilation_ends_is_brought_back_inside(
        self, make: Callable[..., CompileDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = make()
        dialog.show()
        assert dialog.start()
        settled()
        low = LARGE.bottom() + 1 - dialog.frameGeometry().height()  # its bottom on the taskbar
        dialog.move(dialog.x(), low)
        settled()
        dialog.request_cancel()
        assert dialog.wait()  # the result appears: the dialog is higher by what it takes
        settled()
        assert dialog.frameGeometry().top() < low
        assert dialog.frameGeometry().bottom() <= LARGE.bottom() + 4

    def test_it_compiles_where_the_screen_cannot_be_asked(
        self, make: Callable[..., CompileDialog], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The screen is asked in the middle of the operation, after the dialog has changed: a
        failure there would leave a dialog that neither goes on nor can be closed."""
        monkeypatch.setattr(screen_fit, "_no_screen_reported", False)

        def broken(widget: QWidget) -> QScreen:
            raise RuntimeError("the screen cannot be asked")

        monkeypatch.setattr(screen_fit, "_screen_of", broken)
        dialog = make()
        dialog.show()
        assert dialog.start()
        settled()
        assert dialog.cancel_button.isVisible()
        dialog.request_cancel()
        assert dialog.wait()
        settled()
        assert not dialog.is_running()

    def test_where_the_screen_holds_the_dialog_the_settings_stay_and_nothing_scrolls(
        self, make: Callable[..., CompileDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = make()
        dialog.resize(720, dialog.minimumSizeHint().height())  # as low as it can be set up
        dialog.show()
        settled()
        setup, before = dialog.minimumSizeHint().height(), dialog.height()
        area = dialog._settings_area
        assert area.verticalScrollBar().maximum() == 0
        assert dialog.start()
        settled()
        assert area.isVisible()  # the settings stay, locked, as they did
        assert dialog.minimumSizeHint().height() > setup  # and the window grows, as it did
        assert dialog.height() > before
        layout = dialog.layout()
        assert layout is not None
        # To the least that its layout asks, the wrapped texts at the width of the window counted,
        # and not to the height that it prefers. A window does not shrink when what it asks for
        # does (an empty label is higher than a label that has its text): a line of slack.
        least = max(
            dialog.minimumSizeHint().height(), layout.totalMinimumHeightForWidth(dialog.width())
        )
        assert least <= dialog.height() <= least + dialog.fontMetrics().height()
        assert area.verticalScrollBar().maximum() == 0  # nothing of the settings is hidden
        assert dialog.log_view.minimumHeight() == 120
        dialog.request_cancel()
        assert dialog.wait()
        settled()
        assert area.verticalScrollBar().maximum() == 0

    def test_the_settings_are_put_away_only_where_the_screen_cannot_hold_them(
        self, make: Callable[..., CompileDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = make()
        dialog.show()
        assert dialog.start()
        settled()
        needed = dialog.minimumSizeHint().height()  # the settings, the progress and the log
        dialog.request_cancel()
        assert dialog.wait()
        for slack, put_away in ((20, False), (-20, True)):
            usable = QRect(0, 0, 1920, needed + FRAME_ROOM.height() + slack)
            on_screen(usable)
            again = make()
            again.show()
            assert again.start()
            settled()
            assert again._settings_area.isVisible() is not put_away, slack
            assert again.height() <= room(usable).height()
            again.request_cancel()
            assert again.wait()


# ---------------------------------------------------------------------- the burn dialog
def process_until(condition: Callable[[], bool], timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timeout exceeded"
        QApplication.processEvents()
        time.sleep(0.005)


def one_burner(simulated: SimulatedDrive) -> MmcBackend:
    """A machine with a single burner, which is the simulated drive."""
    drive = Drive("sim:0", "BDSTYLER SIMULATED 0", "S:")

    def open_it(_drive: Drive) -> SimulatedDrive:
        simulated.closed = False  # each look and each burn opens the drive again
        return simulated

    return MmcBackend(lambda: [drive], open_it)


class TestTheBurnDialog:
    @pytest.fixture
    def in_state(
        self, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> Iterator[Callable[[str], BurnDialog]]:
        """``in_state("idle" | "burning" | "stopped" | "burned")``: a dialog, its log a few lines
        long where it burns; "stopped" is a burn that the user stopped, "burned" one that went on
        to its end."""
        # the dialog looks at its drive by itself every two seconds: only the looks of the test
        monkeypatch.setattr(burn_dialog, "_LOOK_EVERY_MS", 3_600_000)
        made: list[BurnDialog] = []

        def build(state: str) -> BurnDialog:
            image = tmp_path / f"film{len(made)}.iso"
            image.write_bytes(bytes(range(256)) * 8 * 3000 + b"fin")  # 6 MB: it burns for 25 s
            speed = 0.0 if state == "burned" else 4.0
            simulated = SimulatedDrive(settle_polls=0, seconds_per_megabyte=speed)
            dialog = BurnDialog(image, backend=one_burner(simulated))
            dialog.confirm_cancel = lambda: pytest.fail("confirmation inattendue")
            dialog.confirm_overwrite = lambda disc: pytest.fail("effacement demandé sans raison")
            made.append(dialog)
            dialog.show()
            assert dialog.wait()
            if state == "idle":
                return dialog
            dialog.burn_button.click()
            if state == "burned":
                assert dialog.wait()
                settled()
                return dialog
            process_until(dialog.progress_box.isVisible)
            for number in range(12):
                dialog._log(
                    f"ligne {number} du journal de la gravure, assez longue pour se replier"
                )
            if state == "stopped":
                dialog.cancel_button.click()
                assert dialog.wait()
            settled()
            return dialog

        yield build
        for dialog in made:  # never a burn nor a look still running at the end of a test
            if not shiboken6.isValid(dialog):
                continue
            dialog.request_cancel()
            ended = dialog.wait()
            dialog.stop_looking(5.0)
            if ended:
                shiboken6.delete(dialog)

    @pytest.mark.parametrize("state", ["idle", "burning", "stopped", "burned"])
    @pytest.mark.parametrize(("speaks", "points"), LOOKS)
    def test_it_holds_on_a_small_screen_in_each_state(
        self,
        in_state: Callable[[str], BurnDialog],
        on_screen: Callable[[QRect], None],
        look: Callable[[str, float], None],
        speaks: str,
        points: float,
        state: str,
    ) -> None:
        look(speaks, points)
        on_screen(SMALL)
        dialog = in_state(state)
        holds(dialog, SMALL)
        assert in_view(dialog.close_button, dialog)
        if state == "idle":
            assert in_view(dialog.burn_button, dialog)
        else:
            log = dialog.log_view
            assert in_view(log, dialog) and log.height() >= 4 * log.fontMetrics().lineSpacing()
            for widget in (dialog.progress_bar, dialog.step_label):
                assert in_view(widget, dialog)
        if state == "burning":
            assert in_view(dialog.cancel_button, dialog)  # the stop is reachable
        if state in ("stopped", "burned"):
            assert in_view(dialog.result_label, dialog)  # the result is read

    def test_the_settings_scroll_before_the_first_look_where_the_screen_is_short(
        self,
        tmp_path: Path,
        on_screen: Callable[[QRect], None],
        look: Callable[[str, float], None],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The minimum of the dialog is worked out before it is shown, when the lines that its
        wrapped texts take are not known: it is worked out again once it is shown, not only when
        the first look at the drive ends (which may take a while), or the end of the settings is
        cut, with no bar to reach it."""
        look("de", 11.25)
        monkeypatch.setattr(BurnDialog, "look", lambda self, *, list_drives=False: None)
        image = tmp_path / "film.iso"
        image.write_bytes(bytes(range(256)) * 8 * 300 + b"fin")
        cut: list[str] = []
        for height in range(380, 470, 6):  # the usable height of the screen
            on_screen(QRect(0, 0, 1280, height))
            dialog = BurnDialog(image, backend=one_burner(SimulatedDrive(settle_polls=0)))
            try:
                dialog.show()
                settled()
                area = dialog._settings_area
                bar = area.verticalScrollBar()
                if (
                    bar.maximum() > 0
                    and area.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
                ):
                    cut.append(f"{height}: {bar.maximum()} px of the settings cannot be reached")
            finally:
                shiboken6.delete(dialog)
        assert cut == []

    def test_where_the_screen_holds_the_dialog_the_settings_stay_and_the_log_is_roomy(
        self, in_state: Callable[[str], BurnDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = in_state("burning")
        area, log = dialog._settings_area, dialog.log_view
        assert area.isVisible()
        assert area.verticalScrollBar().maximum() == 0  # nothing of the settings is hidden
        assert log.height() >= QPlainTextEdit.sizeHint(log).height() - 5  # as high as a text box

    def test_the_log_has_its_lines_and_the_dialog_opens_as_high_as_it_asks(
        self, in_state: Callable[[str], BurnDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        assert in_state("idle").log_view.minimumHeight() == 110  # as it was
        on_screen(SMALL)
        dialog = in_state("idle")
        assert dialog.height() < room(SMALL).height()  # not stretched to all that the screen leaves

    def test_where_the_screen_leaves_the_least_that_it_asks_for_the_settings_do_not_scroll(
        self, in_state: Callable[[str], BurnDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        least = in_state("burning").minimumHeight()
        usable = QRect(0, 0, 1920, least + FRAME_ROOM.height() + 20)
        on_screen(usable)
        dialog = in_state("burning")
        assert dialog.height() <= room(usable).height()
        assert dialog._settings_area.isVisible()  # they fit, so they stay
        assert dialog._settings_area.verticalScrollBar().maximum() == 0

    def test_a_dialog_that_grows_when_the_burn_ends_is_brought_back_inside(
        self, in_state: Callable[[str], BurnDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(LARGE)
        dialog = in_state("burning")
        dialog.resize(dialog.minimumSize())  # the user made it as small as it goes
        settled()
        low = LARGE.bottom() + 1 - dialog.frameGeometry().height()  # its bottom on the taskbar
        dialog.move(dialog.x(), low)
        settled()
        dialog.cancel_button.click()
        assert dialog.wait()  # the result appears: the dialog is higher by what it takes
        settled()
        assert dialog.frameGeometry().top() < low
        assert dialog.frameGeometry().bottom() <= LARGE.bottom() + 4

    def test_it_burns_where_the_screen_cannot_be_asked(
        self, in_state: Callable[[str], BurnDialog], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The dialog is made, and starts, whatever the screen says: it asks it at every step."""
        monkeypatch.setattr(screen_fit, "_no_screen_reported", False)

        def broken(widget: QWidget) -> QScreen:
            raise RuntimeError("the screen cannot be asked")

        monkeypatch.setattr(screen_fit, "_screen_of", broken)
        dialog = in_state("burning")
        assert dialog.cancel_button.isVisible()
        dialog.cancel_button.click()
        assert dialog.wait()
        assert dialog._settings_area.isVisible()

    def test_where_the_screen_is_short_the_settings_give_their_room_while_it_burns(
        self, in_state: Callable[[str], BurnDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SMALL)
        dialog = in_state("burning")
        assert not dialog._settings_area.isVisible()
        dialog.cancel_button.click()
        assert dialog.wait()
        assert dialog._settings_area.isVisible()  # another disc can be burned: they are back


# ---------------------------------------------------------------------- the others
class TestTheOthers:
    def test_the_diagnosis_dialog_opens_smaller_where_the_screen_holds_less(
        self, qapp: QApplication, tmp_path: Path, on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SMALL)
        dialog = DiagnosisDialog(None, base_dir=tmp_path)
        dialog.show()
        holds(dialog, SMALL)
        assert dialog.minimumWidth() == 720
        assert dialog.minimumHeight() <= room(SMALL).height()  # lowered to what the screen holds
        dialog.close()
        on_screen(LARGE)
        dialog = DiagnosisDialog(None, base_dir=tmp_path)
        dialog.show()
        assert dialog.size() == QSize(720, 540)  # as it was
        assert dialog.minimumSize() == QSize(720, 540)  # and it cannot be made smaller, as it was
        dialog.close()

    def test_the_error_dialog_is_shown_where_the_screen_cannot_be_asked(
        self, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """It reports the crashes: it is shown whatever happens, a modal one that is not shown is
        waited for for ever."""

        def no_screen(widget: QWidget) -> QRect:
            raise RuntimeError("the screen cannot be asked")

        monkeypatch.setattr(screen_fit, "available_geometry", no_screen)
        dialog = ErrorDialog(
            report_details("Traceback\n"),
            log_dir=tmp_path,
            open_url=lambda url: None,
            open_folder=lambda path: None,
        )
        dialog.show()
        assert dialog.isVisible()
        shiboken6.delete(dialog)

    def test_the_error_dialog_holds_where_its_minimum_would_not(
        self, qapp: QApplication, tmp_path: Path, on_screen: Callable[[QRect], None]
    ) -> None:
        screen = QRect(0, 0, 911, 472)  # 1366x768 at 150 %
        on_screen(screen)
        details = report_details("Traceback\n" + "ligne\n" * 40)
        dialog = ErrorDialog(
            details, log_dir=tmp_path, open_url=lambda url: None, open_folder=lambda path: None
        )
        dialog.show()
        holds(dialog, screen)
        shiboken6.delete(dialog)
