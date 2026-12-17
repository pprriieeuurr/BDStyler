"""The compile dialog holds on a small screen (issue #32), before, during and after a compilation.
On a screen of 1024x576 points (a taskbar of 40 px) it fits, its messages are in view and its
buttons are reachable; on a large screen it is what it was.

The screen is simulated (``on_screen``, see ``test_screen_fit.py``): the offscreen platform has one
screen of 800x800.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QWidget

from bdstyler import i18n
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.gui.compile_dialog import CompileDialog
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


@pytest.fixture
def look(qapp: QApplication, language: None) -> Iterator[Callable[[str, float], None]]:
    """``look(speaks, points)``: the language of the texts, and the size of their font."""
    before = qapp.font()

    def use(speaks: str, points: float) -> None:
        assert i18n.install(speaks) == speaks
        font = QFont(before)
        font.setPointSizeF(points)
        qapp.setFont(font)

    yield use
    qapp.setFont(before)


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
        while time.monotonic() < deadline:
            context.report("Encodage du film 1/2 : Film", 0.25)  # raises once it is canceled
            time.sleep(0.005)
        return WriteResult(disc_dir=out_dir, clips=())


@pytest.mark.usefixtures("sample_media")
class TestTheCompileDialog:
    @pytest.fixture
    def make(
        self, sample_project: Project, tmp_path: Path, qapp: QApplication
    ) -> Iterator[Callable[[], CompileDialog]]:
        made: list[CompileDialog] = []

        def build() -> CompileDialog:
            dialog = CompileDialog(
                sample_project, base_dir=tmp_path, writer=Waiting(), iso_backend=None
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
        make: Callable[[], CompileDialog],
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

    def test_the_settings_give_their_room_to_the_messages_where_the_screen_is_short(
        self, make: Callable[[], CompileDialog], on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(SMALL)
        dialog = make()
        dialog.show()
        assert dialog.start()
        assert not dialog._settings_area.isVisible()

    def test_where_the_screen_holds_the_dialog_the_settings_stay_and_nothing_scrolls(
        self, make: Callable[[], CompileDialog], on_screen: Callable[[QRect], None]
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
        assert dialog.height() == dialog.minimumSizeHint().height()  # to the least it asks for
        assert area.verticalScrollBar().maximum() == 0  # nothing of the settings is hidden
        assert dialog.log_view.minimumHeight() == 120
        dialog.request_cancel()
        assert dialog.wait()
        settled()
        assert area.verticalScrollBar().maximum() == 0

    def test_the_settings_are_put_away_only_where_the_screen_cannot_hold_them(
        self, make: Callable[[], CompileDialog], on_screen: Callable[[QRect], None]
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
