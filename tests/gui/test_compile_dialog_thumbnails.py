"""The pictures of the videos that buttons show, in the "Compile disc" dialog (issue 1, since
2.2.0): they are got before the menus are drawn, in a worker thread behind a dialog that can stop
them, and burned in the background of the menu; a project that shows none compiles as it always did.

ffmpeg is a fake camera (``tests/core/thumbnails_support.py``); the dialog, its threads and the
drawing of the menus are the real ones. The real chain is
``tests/integration/test_thumbnail_disc.py``.
"""

from __future__ import annotations

import dataclasses
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import shiboken6
from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.core.frames import FrameKey, extract_for_preview
from bdstyler.core.thumbnail_area import layout_of
from bdstyler.core.thumbnails import thumbnail_warnings
from bdstyler.gui import compile_dialog, menu_raster
from bdstyler.gui.background import TaskDialog
from bdstyler.gui.compile_dialog import CompileDialog, Phase
from bdstyler.models import Button, Project, Title
from bdstyler.tasks import CancelCheck, OperationCancelled, ProgressCallback, ToolError

from ..core.thumbnails_support import EXPERIMENTAL, PLAY, Camera
from .test_compile_dialog import SlowWriter

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")


@dataclasses.dataclass
class SeeingWriter(SlowWriter):
    """Reads the background of each menu as the writer is given it, before the images go."""

    backgrounds: list[QImage] = dataclasses.field(default_factory=list)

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
        for name in (menu.background for menu in plan.menus):
            self.backgrounds.append(QImage(str(assets_dir / name)))
        return super().write(
            plan, assets_dir, out_dir, options=options, progress=progress, cancel=cancel
        )


@pytest.fixture
def shown(sample_project: Project, analysed_title: Callable[..., Title]) -> Project:
    """The sample project, whose film is analysed (an hour) and shown by the button Play, at 5 s."""
    made = analysed_title(3_600_000)
    film = sample_project.titles[0]
    film.source_path, film.media = made.source_path, made.media
    play = sample_project.menus[0].get_button(PLAY)
    assert play is not None
    play.thumbnail_title_id, play.thumbnail_time_ms = film.id, 5_000
    return sample_project


@pytest.fixture
def prepared(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """What ``prepare`` was given by the dialog, each time (``prepare`` is the real one)."""
    asked: list[dict[str, Any]] = []
    real = compile_dialog.prepare

    def spy(*args: Any, **kwargs: Any) -> Any:
        asked.append(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(compile_dialog, "prepare", spy)
    return asked


@pytest.fixture
def open_dialog(qapp: QApplication, tmp_path: Path) -> Iterator[Callable[..., CompileDialog]]:
    """``open_dialog(project, writer=None, extract=None)``: the dialog, shown, with a writer that
    writes nothing and no ISO image, and ``extract`` for ffmpeg."""
    made: list[CompileDialog] = []

    def make(
        project: Project, writer: SlowWriter | None = None, extract: Camera | None = None
    ) -> CompileDialog:
        dialog = CompileDialog(
            project,
            base_dir=tmp_path,
            writer=writer or SlowWriter(),
            iso_backend=None,
            extract_frame=extract,
        )
        dialog.confirm_cancel = lambda: pytest.fail("confirmation inattendue")
        dialog.show()
        made.append(dialog)
        return dialog

    yield make
    for dialog in made:
        if dialog.wait() and shiboken6.isValid(dialog):
            shiboken6.delete(dialog)


def during_the_extraction(
    dialog: CompileDialog, action: Callable[[TaskDialog], None], started: threading.Event
) -> None:
    """Runs ``action`` once, in the interface thread, when the dialog of the extraction is open and
    the extraction has begun: the nested event loop of ``start()`` runs it."""
    timer = QTimer(dialog)
    timer.setInterval(5)

    def tick() -> None:
        task = dialog.findChild(TaskDialog)
        if task is not None and started.is_set():
            timer.stop()
            action(task)

    timer.timeout.connect(tick)
    timer.start()


def hanging(camera: Camera, started: threading.Event, gate: threading.Event) -> None:
    """The first extraction waits for ``gate`` and stops when it is asked to."""

    def wait(key: FrameKey) -> None:
        started.set()
        deadline = time.monotonic() + 20  # safety net: a test never stays blocked
        while not gate.is_set() and time.monotonic() < deadline:
            if camera.cancels[-1]():
                raise OperationCancelled
            time.sleep(0.002)

    camera.on_call = wait


def centre(project: Project, image: QImage) -> tuple[int, int, int]:
    """The colour at the middle of the box of the Play button, in the background of its menu."""
    play = project.menus[0].get_button(PLAY)
    assert isinstance(play, Button)
    layout = layout_of(play)
    assert layout is not None and layout.box is not None
    left, top, right, bottom = layout.box
    colour = image.pixelColor(play.rect.x + (left + right) // 2, play.rect.y + (top + bottom) // 2)
    return colour.red(), colour.green(), colour.blue()


class TestWithoutThumbnails:
    def test_the_extraction_is_never_opened_and_the_menus_are_drawn_as_always(
        self,
        open_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        prepared: list[dict[str, Any]],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def refused(*args: object, **kwargs: object) -> None:
            raise AssertionError("the pictures of the videos are not asked for")

        monkeypatch.setattr(compile_dialog, "run_task", refused)
        camera = Camera()
        dialog = open_dialog(sample_project, extract=camera)
        assert dialog.start() and dialog.wait()
        assert camera.calls == [] and dialog.findChildren(TaskDialog) == []
        (given,) = prepared
        assert given["render_assets"] is menu_raster.render_menu_assets  # not even a wrapper
        assert "Vignettes" not in dialog.log_view.toPlainText()

    def test_ffmpeg_is_the_extractor_of_the_dialog_unless_another_is_given(
        self, open_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        assert open_dialog(sample_project)._extract_frame is extract_for_preview
        camera = Camera()
        assert open_dialog(sample_project, extract=camera)._extract_frame is camera


class TestWithThumbnails:
    def test_the_picture_is_got_in_a_worker_thread_and_burned_in_the_background(
        self, open_dialog: Callable[..., CompileDialog], shown: Project
    ) -> None:
        camera, writer = Camera(), SeeingWriter()
        dialog = open_dialog(shown, writer, camera)
        assert dialog.start() and dialog.wait()
        assert len(camera.calls) == 1 and camera.threads[0] != threading.get_ident()
        (instant,) = camera.times
        assert centre(shown, writer.backgrounds[0]) == (instant % 256, 1, 2)  # the picture itself
        assert dialog._report is not None and dialog._report.outcome.value == "succeeded"

    def test_the_log_counts_the_pictures_and_says_that_they_are_experimental(
        self, open_dialog: Callable[..., CompileDialog], shown: Project
    ) -> None:
        dialog = open_dialog(shown, extract=Camera())
        assert dialog.start() and dialog.wait()
        log = dialog.log_view.toPlainText()
        assert "Vignettes vidéo : 1 extraite." in log
        assert f"Avertissement : {EXPERIMENTAL}" in log
        assert log.index("Vignettes vidéo : 1 extraite.") < log.index("Compilation lancée") + 400

    def test_the_note_is_in_the_checks_before_anything_is_extracted(
        self, open_dialog: Callable[..., CompileDialog], shown: Project
    ) -> None:
        camera = Camera()
        dialog = open_dialog(shown, extract=camera)
        texts = [dialog.checks_list.item(n).text() for n in range(dialog.checks_list.count())]
        assert any(EXPERIMENTAL in text for text in texts)
        assert camera.calls == []  # opening the dialog extracts nothing
        assert thumbnail_warnings(shown)[-1] == EXPERIMENTAL

    def test_a_picture_that_cannot_be_had_keeps_the_play_sign_and_the_compilation_goes_on(
        self, open_dialog: Callable[..., CompileDialog], shown: Project
    ) -> None:
        camera, writer = Camera(), SeeingWriter()
        camera.fails = lambda key: ToolError("ffmpeg s'est arrêté en erreur (code 1)")
        dialog = open_dialog(shown, writer, camera)
        assert dialog.start() and dialog.wait()
        assert dialog._report is not None and dialog._report.outcome.value == "succeeded"
        log = dialog.log_view.toPlainText()
        assert "Vignettes vidéo : 1 gardée avec le signe de lecture." in log
        assert (
            "Avertissement : La vignette de « Lire le film » ne peut pas être extraite : "
            "ffmpeg s'est arrêté en erreur (code 1) ; le signe de lecture sera gravé à sa place."
        ) in log
        assert centre(shown, writer.backgrounds[0]) != (camera.times[0] % 256, 1, 2)

    def test_the_dialog_that_shows_the_work_says_what_it_does(
        self, open_dialog: Callable[..., CompileDialog], shown: Project
    ) -> None:
        camera, started, gate = Camera(), threading.Event(), threading.Event()
        hanging(camera, started, gate)
        dialog = open_dialog(shown, extract=camera)
        seen: list[str] = []

        def look(task: TaskDialog) -> None:
            seen.append(task.label.text())
            gate.set()

        during_the_extraction(dialog, look, started)
        assert dialog.start() and dialog.wait()
        assert seen[0] in ("Extraction des vignettes…",)


class TestStopping:
    def test_stopping_the_extraction_leaves_the_dialog_as_it_was(
        self,
        open_dialog: Callable[..., CompileDialog],
        shown: Project,
        prepared: list[dict[str, Any]],
    ) -> None:
        camera, started, gate = Camera(), threading.Event(), threading.Event()
        hanging(camera, started, gate)
        writer = SlowWriter()
        dialog = open_dialog(shown, writer, camera)
        during_the_extraction(dialog, lambda task: task.cancel_button.click(), started)
        assert dialog.start() is False
        assert prepared == [] and writer.threads == []  # nothing was prepared, nothing written
        assert dialog._worker is None and dialog._phase is Phase.SETUP
        assert dialog.compile_button.isEnabled() and dialog.isVisible()
        assert dialog.log_view.toPlainText() == ""
        assert dialog.findChildren(TaskDialog) == [] or all(
            not each.isVisible() for each in dialog.findChildren(TaskDialog)
        )

    def test_it_can_be_started_again_after_a_stop(
        self, open_dialog: Callable[..., CompileDialog], shown: Project
    ) -> None:
        camera, started, gate = Camera(), threading.Event(), threading.Event()
        hanging(camera, started, gate)
        dialog = open_dialog(shown, extract=camera)
        during_the_extraction(dialog, lambda task: task.cancel_button.click(), started)
        assert dialog.start() is False
        gate.set()  # from now on the camera does not wait
        assert dialog.start() and dialog.wait()
        assert dialog._report is not None and dialog._report.outcome.value == "succeeded"

    def test_closing_the_dialog_while_the_pictures_are_got_is_refused(
        self, open_dialog: Callable[..., CompileDialog], shown: Project
    ) -> None:
        camera, started, gate = Camera(), threading.Event(), threading.Event()
        hanging(camera, started, gate)
        dialog = open_dialog(shown, extract=camera)
        outcome: list[bool] = []

        def close_it(task: TaskDialog) -> None:
            dialog.reject()  # Escape
            dialog.close()  # the close button
            outcome.append(dialog.isVisible() and shiboken6.isValid(task))
            gate.set()

        during_the_extraction(dialog, close_it, started)
        assert dialog.start() and dialog.wait()  # the work ended, and the compilation followed
        assert outcome == [True]
        assert dialog._report is not None and dialog._report.outcome.value == "succeeded"

    def test_a_defect_of_the_extraction_does_not_lock_the_dialog(
        self, open_dialog: Callable[..., CompileDialog], shown: Project
    ) -> None:
        camera = Camera()
        camera.fails = lambda key: RuntimeError("défaut simulé")
        dialog = open_dialog(shown, extract=camera)
        with pytest.raises(RuntimeError, match="défaut simulé"):
            dialog.start()
        assert dialog._phase is Phase.SETUP and dialog.compile_button.isEnabled()
        dialog.reject()  # not refused: nothing is running
        assert not dialog.isVisible()
