"""The "Compile the disc" dialog: settings, checks, worker thread, cancellation.

The writer and the ISO image are simulated (no encoding) but the dialog is the real one: real
``QThread``, real signals between threads, real rasterization of the menus. The real chain is
exercised by ``tests/integration/test_disc_pipeline.py``.
"""

from __future__ import annotations

import dataclasses
import shutil
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import shiboken6
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QAbstractItemView, QApplication, QDialog, QListWidget, QPushButton

from bdstyler import i18n
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.bdmv.bdmvkit_writer import _idr_note
from bdstyler.bdmv.idr_start import IdrStartResult
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.burn.system_tool import BurnTool
from bdstyler.core import diagnosis, pipeline
from bdstyler.core.disc_choices import DISC_SETTINGS, DiscSetting
from bdstyler.core.pipeline import CompileJob, CompileReport, Outcome
from bdstyler.core.settings import SettingsStore, read_settings
from bdstyler.core.templates import get_template
from bdstyler.encoders.iso import IsoConformance, IsoResult
from bdstyler.gui import screen_fit
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.compile_dialog import (
    CompileDialog,
    CompileWorker,
    Phase,
    default_output_base,
    folder_of_discs,
)
from bdstyler.gui.design.tokens import current
from bdstyler.gui.design.widgets import Dot
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.i18n import tr
from bdstyler.models import DiscType, Project, SubtitleColor, SubtitleSize, Title, VideoQuality
from bdstyler.tasks import CancelCheck, OperationCancelled, ProgressCallback, TaskContext

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")

MESSAGE = "Encodage du film 1/2 : Film"


@dataclasses.dataclass
class SlowWriter:
    """Fake writer: reports its progress; ``block`` makes it last until the stop."""

    name: str = "simulé"
    missing: list[str] = dataclasses.field(default_factory=list)
    block: bool = False
    crash: bool = False
    bound: int | None = None  # what ``size_bound`` answers
    threads: list[int] = dataclasses.field(default_factory=list)
    images: list[Path] = dataclasses.field(default_factory=list)

    def missing_requirements(self) -> list[str]:
        return list(self.missing)

    def unsupported(self, plan: DiscPlan) -> list[str]:
        return []

    def size_bound(self, plan: DiscPlan) -> int | None:
        return self.bound

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        return None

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
        self.threads.append(threading.get_ident())
        self.images = sorted(assets_dir.rglob("*.png"))
        context = TaskContext(progress, cancel)
        (out_dir / "BDMV").mkdir(parents=True)
        if self.crash:
            raise RuntimeError("défaut simulé")
        deadline = time.monotonic() + 20  # safety net: a test never stays blocked
        step = 0
        while self.block and time.monotonic() < deadline:  # until the cancellation
            step += 1
            context.report(MESSAGE, min(0.5, step / 1000))
            time.sleep(0.005)
        for fraction in (0.25, 0.5, 1.0):
            context.report(MESSAGE, fraction)
        return WriteResult(disc_dir=out_dir, clips=())


#: What the writer says of a forced copy whose video started on an I picture (issue #33): made by
#: the function of the writer that words it, so that the test follows the words of the real note.
FIRST_PICTURE_NOTE = _idr_note(
    "Film", IdrStartResult(dropped=1, renumbered=96, until=None, seconds=0.5)
)


@dataclasses.dataclass
class NotingWriter(SlowWriter):
    """Says what a forced copy did to the first picture of a video, as the real writer does."""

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
        result = super().write(
            plan, assets_dir, out_dir, options=options, progress=progress, cancel=cancel
        )
        return dataclasses.replace(result, warnings=(FIRST_PICTURE_NOTE,))


@dataclasses.dataclass
class FittingWriter(SlowWriter):
    """Fits the video to the disc: ``rate`` for each movie, 20 GB at most (60 GB otherwise)."""

    rate: int = 18_000_000

    def size_bound(self, plan: DiscPlan) -> int | None:
        return 20 * 10**9 if plan.video_quality is VideoQuality.FIT else 60 * 10**9

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        return (self.rate,) * len(plan.titles) if plan.video_quality is VideoQuality.FIT else None


@dataclasses.dataclass
class FilesWriter(SlowWriter):
    """Writes a few files in the disc folder, as a real disc has them: it can be imaged."""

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
        result = super().write(
            plan, assets_dir, out_dir, options=options, progress=progress, cancel=cancel
        )
        (out_dir / "BDMV" / "STREAM").mkdir()
        (out_dir / "BDMV" / "index.bdmv").write_bytes(b"INDX0200" + bytes(148))
        (out_dir / "BDMV" / "STREAM" / "00001.m2ts").write_bytes(bytes(range(256)) * 400)
        return result


@dataclasses.dataclass
class QuickIso:
    name: str = "iso simulée"
    conformance: IsoConformance = IsoConformance.BD_ROM
    missing: list[str] = dataclasses.field(default_factory=list)

    def missing_requirements(self) -> list[str]:
        return list(self.missing)

    def build(
        self,
        folder: Path,
        label: str,
        out_iso: Path,
        *,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> IsoResult:
        TaskContext(progress, cancel).report("Écriture de l'image ISO", 1.0)
        out_iso.write_bytes(b"\0" * 4096)
        return IsoResult(out_iso, 4096, 2, 1, 1, "abc", verified=True)


@dataclasses.dataclass
class FailingIso(QuickIso):
    """An image that is not made: ``error`` is raised instead."""

    error: Exception = dataclasses.field(default_factory=lambda: OSError("Disque plein"))

    def build(
        self,
        folder: Path,
        label: str,
        out_iso: Path,
        *,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> IsoResult:
        raise self.error


@pytest.fixture
def make_dialog(
    qapp: QApplication, sample_project: Project, tmp_path: Path
) -> Callable[..., CompileDialog]:
    created: list[CompileDialog] = []

    def make(
        project: Project | None = None,
        writer: SlowWriter | None = None,
        iso: QuickIso | None = None,
        settings_store: SettingsStore | None = None,
    ) -> CompileDialog:
        dialog = CompileDialog(
            project or sample_project,
            base_dir=tmp_path,
            writer=writer or SlowWriter(),
            iso_backend=iso or QuickIso(),
            settings_store=settings_store,
        )
        dialog.confirm_cancel = lambda: pytest.fail("confirmation inattendue")
        dialog.show()
        created.append(dialog)
        return dialog

    yield make  # type: ignore[misc]
    for dialog in created:  # never a worker thread still alive at the end of a test
        # Without a parent, the dialog would wait for the cyclic garbage collector, which can
        # run on the worker thread of a later test: Qt widgets die on their own thread, here.
        if dialog.wait() and burn_ended(dialog.burn_dialog) and shiboken6.isValid(dialog):
            shiboken6.delete(dialog)


def burn_ended(dialog: BurnDialog | None) -> bool:
    """Ends what a burn dialog does (its burn is stopped, its drive is left alone); ``False``:
    its burn did not end, and its thread must not be deleted."""
    if dialog is None or not shiboken6.isValid(dialog):
        return True
    dialog.request_cancel()
    ended = dialog.wait()
    dialog.stop_looking(5.0)
    return ended


def checks(dialog: CompileDialog) -> list[str]:
    return [dialog.checks_list.item(row).text() for row in range(dialog.checks_list.count())]


def process_until(condition: Callable[[], bool], timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timeout exceeded"
        QApplication.processEvents()
        time.sleep(0.005)


def rail(window: MainWindow) -> list[tuple[QPushButton, QAction]]:
    """The command buttons of the rail of the File view, from top to bottom, each with its
    command (the "Information" page has buttons of its own, which are not in the rail).
    """
    view = window._backstage
    assert view is not None
    return [(b, action) for b, action in view.command_buttons if view._rail.isAncestorOf(b)]


def rail_commands(window: MainWindow) -> list[QAction]:
    return [action for _button, action in rail(window)]


def click_in_file_view(window: MainWindow, action: QAction) -> None:
    """Clicks "File" in the title bar, then ``action`` in the rail of the File view, as a user
    does: the File view closes, then the command runs.
    """
    window._header.file_button.click()
    view = window._backstage
    assert view is not None and view.isVisible()
    (button,) = [b for b, each in rail(window) if each is action]
    assert button.isVisible() and button.isEnabled()
    button.click()
    assert not view.isVisible()


#: The combo of the dialog for each setting of the table.
COMBOS = {
    "disc_type": "disc_combo",
    "video_quality": "quality_combo",
    "subtitle_size": "subtitle_size_combo",
    "subtitle_color": "subtitle_color_combo",
    "subtitle_outline": "subtitle_outline_combo",
    "subtitle_margin": "subtitle_margin_combo",
    "video_format": "format_combo",
    "frame_rate": "rate_combo",
    "ac3_bit_rate": "ac3_combo",
}


# --------------------------------------------------------------------------- #
def test_the_tooltip_of_a_check_shows_a_name_as_it_is_written(
    make_dialog: Callable[..., CompileDialog], sample_project: Project
) -> None:
    """Qt guesses whether a tooltip is rich text: the name of a title in a check, "<b>Film</b>",
    was shown in bold without its tags."""
    from PySide6.QtGui import QTextDocument

    sample_project.titles[0].name = "<b>Film</b> & <suite"
    sample_project.titles[0].source_path = None  # "… has no video yet": a check with the name
    dialog = make_dialog(sample_project)
    items = [dialog.checks_list.item(row) for row in range(dialog.checks_list.count())]
    named = [item for item in items if "<b>Film</b> & <suite" in item.text()]
    assert named
    for item in named:
        document = QTextDocument()
        document.setHtml(item.toolTip())
        assert document.toPlainText() == item.text().split("  ", 1)[1]


def test_every_check_is_in_view_where_the_screen_has_the_room(
    make_dialog: Callable[..., CompileDialog],
    on_screen: Callable[[QRect], None],
    qapp: QApplication,
) -> None:
    """The dialog opens high enough for its checks, however many lines their names take: the
    height of a list does not say what it holds."""
    on_screen(QRect(0, 0, 1920, 1040))
    series = get_template("series").build()  # six episodes to be filled: six errors
    for title in series.titles:
        title.name = f"{title.name}, au nom très long qui se replie sur plusieurs lignes " * 2
    dialog = make_dialog(series)
    qapp.processEvents()
    view = dialog.checks_list
    heights = sum(view.sizeHintForRow(row) for row in range(view.count()))
    assert heights > view.sizeHint().height()  # the case that is meant
    assert view.verticalScrollBar().maximum() == 0


def test_no_check_is_cut_in_its_middle_while_it_compiles(
    make_dialog: Callable[..., CompileDialog],
    on_screen: Callable[[QRect], None],
    qapp: QApplication,
) -> None:
    """Once it has started, the checks are a few rows that scroll: whole ones, whatever the
    lines that each one takes, at the width that the dialog has."""
    on_screen(QRect(0, 0, 1920, 1040))
    dialog = make_dialog(writer=SlowWriter(block=True))
    view = dialog.checks_list

    def cut() -> bool:
        for _ in range(3):
            qapp.processEvents()
        assert view.verticalScrollBar().value() == 0
        bottoms = [view.visualItemRect(view.item(row)).bottom() + 1 for row in range(view.count())]
        return view.viewport().height() not in bottoms

    assert dialog.start()
    assert not cut() and view.height() <= 96
    dialog.resize(dialog.minimumWidth(), dialog.height())  # narrower: the rows take more lines
    assert not cut()
    dialog.request_cancel()
    assert dialog.wait()
    assert not cut()


@pytest.mark.parametrize("height", [752, 800, 900])
def test_the_checks_keep_two_rows_where_the_screen_still_holds_them(
    make_dialog: Callable[..., CompileDialog],
    on_screen: Callable[[QRect], None],
    qapp: QApplication,
    height: int,
) -> None:
    """On a small screen, the settings give their room up when the compilation starts: the list
    of checks keeps its few rows, and does not fall to one row for nothing."""
    on_screen(QRect(0, 0, 1366, height))
    dialog = make_dialog(writer=SlowWriter(block=True))
    view = dialog.checks_list
    assert dialog.start()
    for _ in range(3):
        qapp.processEvents()
    assert view.count() >= 2
    rows = [view.visualItemRect(view.item(row)).bottom() + 1 for row in range(view.count())]
    assert sum(bottom <= view.viewport().height() for bottom in rows) >= 2
    dialog.request_cancel()
    assert dialog.wait()


def cut_rows(view: QListWidget) -> list[int]:
    """The rows of which a part only is shown at the bottom of the list, read at its top."""
    assert view.verticalScrollBar().value() == 0
    end = view.viewport().height()
    rects = [view.visualItemRect(view.item(row)) for row in range(view.count())]
    return [row for row, rect in enumerate(rects) if rect.top() < end <= rect.bottom()]


def whole_rows(view: QListWidget) -> int:
    end = view.viewport().height()
    return sum(view.visualItemRect(view.item(row)).bottom() < end for row in range(view.count()))


@pytest.mark.parametrize("height", [700, 728, 768, 800])
def test_no_check_is_cut_in_its_middle_before_it_compiles(
    make_dialog: Callable[..., CompileDialog],
    on_screen: Callable[[QRect], None],
    qapp: QApplication,
    sample_project: Project,
    height: int,
) -> None:
    """On the screen of a laptop, the list of checks has the room that is left, whatever it is:
    it ends with a row, and the next one is reached by scrolling."""
    for number in range(12):  # more checks than the list can show
        sample_project.add_title(Title(name=f"Titre {number} encore sans sa vidéo, au nom long"))
    on_screen(QRect(0, 0, 1366, height))
    dialog = make_dialog()
    view = dialog.checks_list
    for room in range(view.height(), view.height() + 70, 5):  # every height of a row, and more
        dialog.resize(dialog.width(), dialog.height() + 5)
        for _ in range(3):
            qapp.processEvents()
        assert view.verticalScrollBar().maximum() > 0 and whole_rows(view) >= 1
        assert not cut_rows(view), room


def test_a_scrolled_list_of_checks_is_shown_down_to_its_frame(
    make_dialog: Callable[..., CompileDialog],
    on_screen: Callable[[QRect], None],
    qapp: QApplication,
    sample_project: Project,
) -> None:
    """The room left empty under the last whole row is that of the top of the list: kept while
    scrolled, it cut the bottom row through its text above a blank band.
    """
    for number in range(12):
        sample_project.add_title(Title(name=f"Titre {number} encore sans sa vidéo, au nom long"))
    on_screen(QRect(0, 0, 1366, 728))
    view = make_dialog().checks_list
    bar = view.verticalScrollBar()
    for _ in range(3):
        qapp.processEvents()
    held = view.viewportMargins().bottom()
    assert held > 0 and not cut_rows(view)
    bar.setValue(bar.singleStep())
    for _ in range(3):
        qapp.processEvents()
    assert bar.value() > 0 and view.viewportMargins().bottom() == 0
    bar.setValue(0)
    for _ in range(3):
        qapp.processEvents()
    assert view.viewportMargins().bottom() == held and not cut_rows(view)


def test_the_checks_keep_their_rows_where_the_settings_can_give_way(
    make_dialog: Callable[..., CompileDialog],
    on_screen: Callable[[QRect], None],
    qapp: QApplication,
) -> None:
    """A screen that holds the running dialog, settings in view, but not the result under them:
    the settings, locked, scroll, and the checks keep the rows that they had."""
    on_screen(QRect(0, 0, 1920, 1040))
    measured = make_dialog(writer=SlowWriter(block=True))
    assert measured.start()
    for _ in range(3):
        qapp.processEvents()
    needed = screen_fit.natural_height(measured)
    measured.request_cancel()
    assert measured.wait()

    on_screen(QRect(0, 0, 1366, needed + screen_fit.FRAME_ROOM.height() + 4))
    dialog = make_dialog(writer=SlowWriter(block=True))
    view = dialog.checks_list
    assert dialog.start()
    for _ in range(3):
        qapp.processEvents()
    shown = whole_rows(view)
    assert shown >= 2 and dialog._settings_area.isVisible()  # the case that is meant
    dialog.request_cancel()
    assert dialog.wait()
    for _ in range(5):
        qapp.processEvents()
    assert dialog.result_label.isVisible() and dialog._settings_area.isVisible()
    assert whole_rows(view) == shown and not cut_rows(view)


def test_a_check_taller_than_the_list_can_be_scrolled_to_its_last_line(
    make_dialog: Callable[..., CompileDialog], qapp: QApplication
) -> None:
    """The list scrolls by item by default: an item that is taller than the viewport (the long
    row of a forced copy, in a dialog at its minimum height) cannot be shown whole, and scrolling
    by one item puts it entirely out of view. It scrolls by pixel, to the end of its content.
    """
    dialog = make_dialog()
    view = dialog.checks_list
    view.clear()
    sentence = "la copie forcée de la vidéo est impossible, parce que sa première image ne peut pas"
    dialog._add_check("⚠", " ".join([sentence] * 6), None)
    dialog._add_check("✓", "Prêt", None)
    view.setFixedHeight(66)  # the viewport of the dialog at its minimum height: 64 to 68 pixels
    for _ in range(3):
        qapp.processEvents()
    height = view.viewport().height()
    heights = [view.visualItemRect(view.item(row)).height() for row in range(view.count())]
    assert heights[0] > height  # the case that is meant: an item that no viewport holds whole
    assert view.verticalScrollMode() is QAbstractItemView.ScrollMode.ScrollPerPixel
    scroll = view.verticalScrollBar()
    assert scroll.maximum() >= sum(heights) - height  # the whole content can be brought in view
    scroll.setValue(scroll.maximum())
    assert view.visualItemRect(view.item(view.count() - 1)).bottom() < height


class TestSetup:
    def test_outputs_are_suggested_and_the_project_is_ready(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog()
        assert Path(dialog.folder_edit.text()) == tmp_path / "BDSTYLER"
        assert Path(dialog.iso_edit.text()) == tmp_path / "BDSTYLER.iso"
        assert dialog.iso_check.isChecked() and not dialog.draft_check.isChecked()
        assert dialog.compile_button.isEnabled() and dialog.phase is Phase.SETUP
        assert any(line.startswith("✓  Prêt : 2 films, 2 menus") for line in checks(dialog))
        assert any(line.startswith("⚠") for line in checks(dialog))  # titles not analyzed
        assert not dialog.progress_box.isVisible()

    def test_the_title_of_the_checks_turns_red_where_something_blocks(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        dialog = make_dialog()
        heading = dialog.checks_heading
        assert heading.label.property("kind") == "warning"  # warnings only
        assert heading.findChildren(Dot)[0].color() == current().warning
        sample_project.titles[0].source_path = None
        heading = make_dialog(sample_project).checks_heading
        assert heading.label.property("kind") == "danger"
        assert heading.findChildren(Dot)[0].color() == current().danger

    def test_titles_without_a_video_offer_to_add_them(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        assert not make_dialog().videos_button.isVisible()  # every title has its video
        dialog = make_dialog(get_template("series").build())
        assert dialog.videos_button.isVisible() and dialog.videos_button.text()
        assert dialog.compile_button.isDefault()  # Enter still compiles, or does nothing
        asked: list[bool] = []
        dialog.videos_requested.connect(lambda: asked.append(dialog.isVisible()))
        dialog.videos_button.click()
        assert asked == [False]  # the dialog is closed first: the window takes over

    def test_a_project_that_cannot_be_compiled(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        sample_project.titles.clear()
        dialog = make_dialog(sample_project)
        assert not dialog.compile_button.isEnabled()
        assert any(line.startswith("✗") for line in checks(dialog))

    def test_a_menu_picture_that_cannot_be_read_is_announced(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        tmp_path: Path,
    ) -> None:
        unreadable = (
            "⚠  Menu « Menu principal » : l'image « logo.png » ne peut pas être lue (fichier "
            "abîmé ou format inconnu) ; un repère « Image introuvable » sera gravé à sa place."
        )
        dialog = make_dialog()  # the logo of the sample project is no picture: Qt says so
        assert unreadable in checks(dialog)
        assert dialog.compile_button.isEnabled()  # a warning, not a refusal
        asked: list[Path] = []

        def readable(path: Path) -> bool:
            asked.append(path)
            return True

        told = CompileDialog(
            sample_project,
            base_dir=tmp_path,
            writer=SlowWriter(),
            iso_backend=QuickIso(),
            readable=readable,
        )
        assert asked == [Path("img/logo.png")]
        assert unreadable not in checks(told)  # deleted after the test, as any such dialog

    def test_a_missing_tool_blocks_and_says_so(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog(
            writer=SlowWriter(missing=["« ffmpeg » (doit se trouver dans le PATH)"])
        )
        assert not dialog.compile_button.isEnabled()
        assert "✗  Il manque « ffmpeg » (doit se trouver dans le PATH)." in checks(dialog)

    def test_a_missing_iso_tool_only_blocks_the_image(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog(iso=QuickIso(missing=["la bibliothèque Python « udfkit »"]))
        assert not dialog.iso_check.isChecked() and dialog.compile_button.isEnabled()
        assert not dialog.iso_edit.isEnabled()
        dialog.iso_check.setChecked(True)
        assert not dialog.compile_button.isEnabled()
        assert "✗  Il manque la bibliothèque Python « udfkit »." in checks(dialog)

    def test_a_folder_that_is_not_empty_blocks(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog()
        busy = tmp_path / "occupé"
        busy.mkdir()
        (busy / "notes.txt").write_text("à moi")
        dialog.folder_edit.setText(str(busy))
        assert not dialog.compile_button.isEnabled()
        assert dialog.output_label.isVisible() and "n'est pas vide" in dialog.output_label.text()
        dialog.folder_edit.setText(str(tmp_path / "libre"))
        assert dialog.compile_button.isEnabled() and not dialog.output_label.isVisible()
        assert dialog.compile_button.toolTip() == ""
        dialog.folder_edit.setText(str(busy))  # why it is off, at the button too
        assert "n'est pas vide" in dialog.compile_button.toolTip()
        QApplication.processEvents()
        assert dialog.output_label.y() < dialog.burn_check.y()  # under the paths

    def test_the_size_and_the_room_are_announced(
        self,
        make_dialog: Callable[..., CompileDialog],
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        small = tmp_path / "petit"  # a volume of its own, with 3 GB free

        def room(path: Path) -> tuple[int, int]:
            return (2, 3 * 10**9) if small in (path, *path.parents) else (1, 100 * 10**9)

        monkeypatch.setattr(pipeline, "_room", room)
        dialog = make_dialog(writer=SlowWriter(bound=4 * 10**9))
        assert "✓  Taille : 4,00 Go au plus, de quoi tenir sur un BD-25." in checks(dialog)
        assert not any("n'a que" in line for line in checks(dialog))
        dialog.folder_edit.setText(str(small / "DISQUE"))
        assert (
            f"⚠  Le volume de « {small / 'DISQUE'} » n'a que 3,00 Go de libre ; selon "
            "l'encodage, la compilation peut demander jusqu'à 4,00 Go."
        ) in checks(dialog)
        assert dialog.compile_button.isEnabled()  # a warning, not a refusal

    @pytest.mark.parametrize(
        ("bound", "nearly_full"),
        [(4 * 10**9, False), (22 * 10**9, False), (23 * 10**9, True), (25 * 10**9, True)],
    )
    def test_a_disc_nearly_full_is_not_called_a_sure_thing(
        self, make_dialog: Callable[..., CompileDialog], bound: int, nearly_full: bool
    ) -> None:
        """Past 90 % of the room the size is a warning, with the caution of the gauge: a disc
        filled to its capacity has never been burned.
        """
        lines = checks(make_dialog(writer=SlowWriter(bound=bound)))
        size = next(line for line in lines if "Taille :" in line)
        caution = "Aucun disque rempli presque à sa capacité n'a encore été gravé"
        assert size.startswith("⚠" if nearly_full else "✓") and "de quoi tenir sur un BD-25" in size
        assert any(line.startswith(f"⚠  {caution}") for line in lines) == nearly_full

    def test_draft_mode_is_flagged(self, make_dialog: Callable[..., CompileDialog]) -> None:
        dialog = make_dialog()
        video = "•  Vidéo : qualité standard, constante (CRF 19) ; la taille dépend des images."
        assert video in checks(dialog)
        dialog.draft_check.setChecked(True)
        assert any("NON conforme" in line for line in checks(dialog))
        assert "NON conforme" in dialog.burn_check.toolTip()  # why it cannot be asked
        assert video not in checks(dialog)  # a draft is encoded as such: its note says so
        assert dialog.settings().draft

    def test_the_video_fitted_to_the_disc(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        sample_project.disc.video_quality = VideoQuality.FIT
        dialog = make_dialog(writer=FittingWriter())
        assert checks(dialog)[-3:-1] == [
            "•  Vidéo ajustée au BD-25 : 18,0 Mbit/s en moyenne.",
            "✓  Taille : 20,00 Go au plus, de quoi tenir sur un BD-25.",
        ]
        dialog.draft_check.setChecked(True)  # a draft is encoded at constant quality
        assert checks(dialog)[-2].startswith("⚠  Taille : jusqu'à 60,00 Go selon l'encodage")

    def test_below_the_floor_a_warning_that_a_draft_does_without(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        sample_project.disc.video_quality = VideoQuality.FIT
        dialog = make_dialog(writer=FittingWriter(rate=4_160_000))
        floor = "⚠  Vidéo ajustée au BD-25 : 4,2 Mbit/s en moyenne, sous les 6,0 Mbit/s conseillés"
        assert any(line.startswith(floor) for line in checks(dialog))
        dialog.draft_check.setChecked(True)  # encoded at constant quality: no rate to warn of
        assert not any(line.startswith(floor) for line in checks(dialog))

    def test_the_disc_and_the_video_are_chosen_here(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        sample_project.disc.video_quality = VideoQuality.HIGH
        dialog = make_dialog(writer=FittingWriter())
        discs, qualities = dialog.disc_combo, dialog.quality_combo
        assert [discs.itemText(i) for i in range(discs.count())] == [
            "BD-25 (25 Go, une couche)",
            "BD-50 (50 Go, deux couches)",
            "DVD-5 AVCHD (4,7 Go, une couche)",
            "DVD-9 AVCHD (8,5 Go, deux couches)",
        ]
        assert [qualities.itemText(i) for i in range(qualities.count())] == [
            "Qualité standard (CRF 19)",
            "Haute qualité (CRF 17)",
            "Ajustée au disque",
        ]
        assert (discs.currentIndex(), qualities.currentIndex()) == (0, 1)  # as in the project
        assert qualities.toolTip() == (
            "Qualité constante plus fine : une image plus fidèle, des fichiers plus gros"
        )
        assert (
            "•  Vidéo : haute qualité, constante (CRF 17) ; la taille dépend des images, plus "
            "grande qu'en qualité standard."
        ) in checks(dialog)
        qualities.setCurrentIndex(2)
        assert sample_project.disc.video_quality is VideoQuality.FIT
        assert qualities.toolTip().startswith("Le débit moyen qui remplit le disque choisi")
        assert "•  Vidéo ajustée au BD-25 : 18,0 Mbit/s en moyenne." in checks(dialog)
        discs.setCurrentIndex(1)
        assert sample_project.disc.disc_type is DiscType.BD50
        assert checks(dialog)[-3:-1] == [
            "•  Vidéo ajustée au BD-50 : 18,0 Mbit/s en moyenne.",
            "✓  Taille : 20,00 Go au plus, de quoi tenir sur un BD-50.",
        ]
        assert dialog.compile_button.isEnabled()

    @pytest.mark.parametrize("name", ["fr", "en", "de"])
    @pytest.mark.parametrize("each", DISC_SETTINGS, ids=lambda each: each.field)
    def test_the_combos_come_from_the_core_table(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        language: None,
        each: DiscSetting,
        name: str,
    ) -> None:
        assert set(COMBOS) == {setting.field for setting in DISC_SETTINGS}  # none left out
        i18n.install(name)
        for chosen in each.options:  # the combo starts on what the project holds
            setattr(sample_project.disc, each.field, chosen.value)
            combo = getattr(make_dialog(), COMBOS[each.field])
            assert [combo.itemText(i) for i in range(combo.count())] == [
                tr(option.label) for option in each.options
            ]
            assert [combo.itemData(i) for i in range(combo.count())] == [
                option.key for option in each.options
            ]
            assert [
                combo.itemData(i, Qt.ItemDataRole.ToolTipRole) for i in range(combo.count())
            ] == [tr(option.hint) if option.hint else None for option in each.options]
            assert combo.currentData() == chosen.key
            assert combo.currentText() == tr(chosen.label)

    def test_browse_buttons_fill_the_paths(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog()
        dialog.choose_folder = lambda start: tmp_path / "ailleurs"
        dialog.choose_iso = lambda start: tmp_path / "ailleurs.iso"
        dialog.folder_button.click()
        dialog.iso_button.click()
        assert dialog.settings().disc_dir == tmp_path / "ailleurs"
        assert dialog.settings().iso_path == tmp_path / "ailleurs.iso"


class TestCompilation:
    def test_the_note_of_a_forced_copy_that_made_a_first_picture_an_idr_picture_is_in_the_log(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        """The channel of the note, not its making (``tests/bdmv/test_idr_start_wiring.py`` has
        that): a note that the writer returns, worded as the real writer words it, travels with
        the other notes in both interfaces (they open this dialog): the log of the dialog, and the
        report (the Android application reads it too).
        """
        dialog = make_dialog(writer=NotingWriter())
        assert dialog.start() and dialog.wait()
        report = dialog.report
        assert report is not None and FIRST_PICTURE_NOTE in report.warnings
        assert f"Avertissement : {FIRST_PICTURE_NOTE}" in dialog.log_view.toPlainText()

    def test_it_runs_in_a_worker_thread_and_reports(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        writer = SlowWriter()
        dialog = make_dialog(writer=writer)
        reports: list[CompileReport] = []
        dialog.compiled.connect(reports.append)
        assert dialog.start()
        assert dialog.phase is Phase.RUNNING and not dialog.close_button.isEnabled()
        assert dialog.cancel_button.isVisible() and not dialog.folder_edit.isEnabled()
        assert not dialog.disc_combo.isEnabled() and not dialog.quality_combo.isEnabled()
        assert not dialog.subtitle_size_combo.isEnabled()
        assert not dialog.subtitle_color_combo.isEnabled()
        assert not dialog.rate_combo.isEnabled() and not dialog.ac3_combo.isEnabled()
        assert dialog.wait()
        report = dialog.report
        assert report is not None and report.outcome is Outcome.SUCCEEDED
        assert reports == [report] and dialog.phase is Phase.FINISHED
        assert writer.threads and writer.threads[0] != threading.get_ident()  # other thread
        assert writer.images  # the menus were really rasterized, before the start
        assert "Vidéo : qualité standard, constante (CRF 19)" in dialog.log_view.toPlainText()
        assert dialog.progress_bar.value() == 1000 and dialog.progress_bar.format() == "100,0 %"
        assert dialog.result_label.text().startswith("✓  Disque compilé en ")
        assert dialog.close_button.isEnabled() and not dialog.compile_button.isVisible()
        log = dialog.log_view.toPlainText()
        assert MESSAGE in log and "Écriture de l'image ISO" in log
        assert (tmp_path / "BDSTYLER.iso").is_file()
        opened: list[Path] = []
        dialog.open_folder = opened.append
        dialog.open_button.click()
        assert opened == [tmp_path]  # the folder that contains the disc and its image
        assert dialog.diagnose_button.isVisible()  # the disc can be read back at once

    def test_the_wait_of_the_preparation_is_announced(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        render, said = dialog._render_assets, []

        def rendering(*args: Any, **kwargs: Any) -> Any:
            said.append((dialog.preparing_label.isVisible(), dialog.preparing_label.text()))
            return render(*args, **kwargs)

        dialog._render_assets = rendering
        assert not dialog.preparing_label.isVisible()
        assert dialog.start()
        assert said == [(True, "Préparation des menus…")]
        assert not dialog.preparing_label.isVisible()

    def test_the_end_is_signalled_to_the_system(
        self, make_dialog: Callable[..., CompileDialog], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        alerted: list[object] = []
        monkeypatch.setattr(QApplication, "alert", lambda widget, msecs: alerted.append(widget))
        dialog = make_dialog()
        dialog.start()
        assert alerted == []
        assert dialog.wait()
        assert alerted == [dialog]

    def test_the_verdict_comes_before_the_progress(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        assert dialog.start() and dialog.wait()
        QApplication.processEvents()
        assert dialog.result_label.isVisible() and dialog.progress_box.isVisible()
        assert dialog.result_label.y() < dialog.progress_box.y()

    def test_progress_and_remaining_time_are_shown(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog(writer=SlowWriter(block=True))
        dialog.start()
        process_until(lambda: dialog.progress_bar.value() >= 20)
        assert dialog.step_label.text() == MESSAGE
        assert "%" in dialog.windowTitle()  # progress readable even when minimized
        dialog._update_times()
        assert dialog.time_label.text().startswith("Écoulé : 0:0")
        dialog.request_cancel()
        assert dialog.wait()

    def test_cancel_stops_the_work_and_removes_what_was_written(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog(writer=SlowWriter(block=True))
        dialog.start()
        process_until(lambda: dialog.progress_bar.value() > 0)
        dialog.cancel_button.click()
        assert not dialog.cancel_button.isEnabled() and "Arrêt en cours" in dialog.step_label.text()
        assert dialog.wait()
        report = dialog.report
        assert report is not None and report.outcome is Outcome.CANCELLED
        assert dialog.result_label.text().startswith("■  Compilation annulée")
        assert not (tmp_path / "BDSTYLER").exists() and not (tmp_path / "BDSTYLER.iso").exists()
        assert "Annulation demandée." in dialog.log_view.toPlainText()
        assert not dialog.open_button.isVisible() and not dialog.diagnose_button.isVisible()

    def test_escape_while_running_asks_before_cancelling(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog(writer=SlowWriter(block=True))
        dialog.start()
        asked: list[bool] = []
        dialog.confirm_cancel = lambda: asked.append(False) or False
        dialog.reject()  # Esc: "no, continue"
        assert dialog.phase is Phase.RUNNING and dialog.isVisible() and asked == [False]
        dialog.confirm_cancel = lambda: asked.append(True) or True
        dialog.close()  # the close button: "yes, stop"
        assert asked == [False, True] and dialog.isVisible()  # open until the stop
        assert dialog.wait()
        assert dialog.report is not None and dialog.report.outcome is Outcome.CANCELLED
        dialog.reject()
        assert not dialog.isVisible() and dialog.result() == QDialog.DialogCode.Rejected

    def test_a_defect_in_the_worker_is_reported_not_frozen(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog(writer=SlowWriter(crash=True))
        dialog.start()
        assert dialog.wait()
        report = dialog.report
        assert report is not None and report.outcome is Outcome.FAILED
        assert "Erreur interne" in report.message
        assert "RuntimeError: défaut simulé" in dialog.log_view.toPlainText()
        assert not (tmp_path / "BDSTYLER").exists()  # cleaned up despite the defect

    def test_a_refusal_at_preparation_keeps_the_settings_open(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog()
        (tmp_path / "BDSTYLER").mkdir()
        (tmp_path / "BDSTYLER" / "arrivé-entre-temps.txt").write_text("x")
        dialog.compile_button.setEnabled(True)  # displayed state not refreshed yet
        assert not dialog.start()
        assert dialog.phase is Phase.SETUP and "n'est pas vide" in dialog.output_label.text()


BURN_TOOL = BurnTool("Graveur d'essai", Path("graveur"), ("{image}",))
HANDED_OVER = "Gravure confiée à « Graveur d'essai ». Dans sa fenêtre, choisissez le graveur"


def fake_burner(dialog: CompileDialog, tool: BurnTool | None = BURN_TOOL) -> list[Path]:
    """The dialog burns with ``tool`` (``None``: no tool here); returns the images handed over."""
    burned: list[Path] = []
    dialog.burner.find = lambda: tool
    dialog.burner.start = lambda tool, image: burned.append(image)
    dialog.burner.confirm = lambda question: pytest.fail(f"question inattendue : {question}")
    dialog.burner.report = lambda text: burned.append(Path(text))  # what was said instead
    return burned


class TestBurn:
    """What is offered once the disc is compiled. BDStyler burns nothing itself in these
    tests, as on a system that it does not know (fixture ``no_real_drive``): the image goes to
    the burning tool of the system."""

    def test_the_compiled_disc_is_handed_to_the_burning_tool(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog()
        burned = fake_burner(dialog)
        assert not dialog.burn_button.isVisible()  # nothing to burn before the compilation
        assert dialog.burn_check.isEnabled() and not dialog.burn_check.isChecked()
        dialog.start()
        assert not dialog.burn_check.isEnabled()  # a choice of before the compilation
        assert dialog.wait()
        assert burned == []  # not asked: nothing opens by itself
        assert dialog.burn_button.isVisible() and dialog.burn_button.isEnabled()
        assert dialog.burn_button.text() == "Graver le disque…"
        assert (
            dialog.burn_button.toolTip() == "Graver l'image ISO du disque sur un BD-R ou un BD-RE"
        )
        dialog.burn_button.click()
        assert burned == [tmp_path / "BDSTYLER.iso"] and dialog.burn_dialog is None
        assert dialog.step_label.text().startswith(HANDED_OVER)
        assert HANDED_OVER in dialog.log_view.toPlainText()
        assert dialog.isVisible() and dialog.phase is Phase.FINISHED  # the dialog stays

    def test_asked_before_the_compilation_the_tool_opens_at_its_end(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog()
        burned = fake_burner(dialog)
        dialog.burn_check.setChecked(True)
        dialog.start()
        # the box is hidden while the compilation runs: the log says what comes next
        assert "Le disque sera gravé à la fin de la compilation." in dialog.log_view.toPlainText()
        assert dialog.wait()
        assert burned == [tmp_path / "BDSTYLER.iso"]
        assert dialog.step_label.text().startswith(HANDED_OVER)

    def test_without_an_image_the_folder_of_the_disc_is_what_burns(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        said = fake_burner(dialog)
        dialog.burn_check.setChecked(True)
        dialog.iso_check.setChecked(False)
        assert not dialog.burn_check.isEnabled()  # asked before: it is the image that is burned
        dialog.start()
        assert dialog.wait()
        assert said == [] and dialog.burn_dialog is None  # so nothing opens by itself
        assert dialog.report is not None and dialog.report.iso is None
        assert dialog.burn_button.isVisible() and dialog.burn_button.isEnabled()
        assert dialog.burn_button.toolTip() == (
            "Graver le dossier du disque sur un BD-R ou un BD-RE : BDStyler en écrit d'abord "
            "l'image ISO, puis l'efface"
        )
        # here BDStyler burns nothing itself, and the tool of the system takes an image only
        assert not dialog.burn()
        assert len(said) == 1 and str(said[0]).startswith("BDStyler ne grave pas lui-même")
        assert dialog.burn_dialog is None and dialog.step_label.text() == "Terminé."

    def test_with_an_image_the_tooltip_still_says_the_image(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        fake_burner(dialog)
        dialog.start()
        assert dialog.wait()
        assert dialog.burn_button.toolTip() == (
            "Graver l'image ISO du disque sur un BD-R ou un BD-RE"
        )

    def test_a_draft_is_not_burned(self, make_dialog: Callable[..., CompileDialog]) -> None:
        dialog = make_dialog()
        burned = fake_burner(dialog)
        dialog.burn_check.setChecked(True)
        dialog.draft_check.setChecked(True)
        assert not dialog.burn_check.isEnabled()
        dialog.start()
        assert dialog.wait()
        assert "gravé à la fin" not in dialog.log_view.toPlainText()
        report = dialog.report
        assert report is not None and report.iso is not None  # the image exists, though
        assert dialog.burn_button.isVisible() and not dialog.burn_button.isEnabled()
        assert "mode brouillon" in dialog.burn_button.toolTip()
        assert not dialog.burn() and burned == []

    def test_after_a_failure_the_settings_are_taken_up_again(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog(writer=SlowWriter(crash=True))
        assert not dialog.retry_button.isVisible()
        dialog.folder_edit.setText(str(tmp_path / "mien"))
        dialog.draft_check.setChecked(True)
        dialog.start()
        assert dialog.wait()
        assert dialog.retry_button.isVisible() and dialog.retry_button.text()
        asked: list[object] = []
        dialog.retry_requested.connect(asked.append)
        dialog.retry_button.click()
        assert asked == [dialog] and not dialog.isVisible()
        again = make_dialog()
        again.take_over(dialog)
        assert again.folder_edit.text() == str(tmp_path / "mien")
        assert again.iso_check.isChecked() and again.draft_check.isChecked()
        (tmp_path / "mien").mkdir(exist_ok=True)
        (tmp_path / "mien" / "notes.txt").write_text("à moi")  # written to since
        later = make_dialog()
        image = later.iso_edit.text()
        later.take_over(dialog)
        assert later.folder_edit.text() == str(tmp_path / "mien_2")  # a free one beside it
        assert later.iso_edit.text() == image and later.compile_button.isEnabled()

    @pytest.mark.parametrize(
        "error", [OSError("Disque plein"), OperationCancelled()], ids=["failed", "cancelled"]
    )
    def test_after_an_image_that_was_not_made_the_disc_goes_beside_the_one_kept(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path, error: Exception
    ) -> None:
        dialog = make_dialog(iso=FailingIso(error=error))
        dialog.folder_edit.setText(str(tmp_path / "grand" / "MonDisque"))
        dialog.iso_edit.setText(str(tmp_path / "autre" / "MonImage.iso"))
        dialog.start()
        assert dialog.wait()
        assert (tmp_path / "grand" / "MonDisque" / "BDMV").is_dir()  # the disc is kept
        assert dialog.retry_button.isVisible()
        again = make_dialog()
        again.take_over(dialog)
        assert again.folder_edit.text() == str(tmp_path / "grand" / "MonDisque_2")
        assert again.iso_edit.text() == str(tmp_path / "autre" / "MonImage.iso")
        assert again.compile_button.isEnabled()

    @pytest.mark.parametrize("own_name", ["", "MonDisque"], ids=["suggested", "chosen"])
    def test_an_image_named_like_its_disc_follows_it(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path, own_name: str
    ) -> None:
        dialog = make_dialog(iso=FailingIso())
        if own_name:
            dialog.folder_edit.setText(str(tmp_path / own_name))
            dialog.iso_edit.setText(str(tmp_path / f"{own_name}.iso"))
        name = own_name or "BDSTYLER"
        assert Path(dialog.folder_edit.text()) == tmp_path / name
        for number in (2, 3):  # one failure after another: _2 then _3, not _2_2
            dialog.start()
            assert dialog.wait()
            again = make_dialog(iso=FailingIso())
            again.take_over(dialog)
            assert Path(again.folder_edit.text()) == tmp_path / f"{name}_{number}"
            assert Path(again.iso_edit.text()) == tmp_path / f"{name}_{number}.iso"
            dialog = again

    @pytest.mark.parametrize("beside", ["empty", "full"])
    @pytest.mark.parametrize("volume", ["Vacances 2023", "Serie 2"])
    def test_a_number_that_the_name_has_of_its_own_stays(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        tmp_path: Path,
        volume: str,
        beside: str,
    ) -> None:
        """A year, or the number of a volume name: no proposal wrote it, so the next folder is
        numbered after the whole name, whatever folder stands beside it.
        """
        sample_project.disc.volume_label = volume
        name = volume.upper().replace(" ", "_")
        other = tmp_path / name.rsplit("_", 1)[0]  # VACANCES, or SERIE
        other.mkdir()
        if beside == "full":
            (other / "notes.txt").write_text("à moi")
        dialog = make_dialog(iso=FailingIso())
        assert Path(dialog.folder_edit.text()) == tmp_path / name
        for number in (2, 3):  # one failure after another
            dialog.start()
            assert dialog.wait()
            again = make_dialog(iso=FailingIso())
            again.take_over(dialog)
            assert Path(again.folder_edit.text()) == tmp_path / f"{name}_{number}"
            assert Path(again.iso_edit.text()) == tmp_path / f"{name}_{number}.iso"
            dialog = again

    def test_a_number_that_was_typed_stays(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        """The same for a folder that the user named: Noel_24 is not the 24th Noel."""
        (tmp_path / "Noel").mkdir()
        dialog = make_dialog(iso=FailingIso())
        dialog.folder_edit.setText(str(tmp_path / "Noel_24"))
        dialog.start()
        assert dialog.wait()
        again = make_dialog()
        again.take_over(dialog)
        assert Path(again.folder_edit.text()) == tmp_path / "Noel_24_2"

    def test_a_number_that_was_proposed_goes_on(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        """The name was taken when the dialog opened: its proposal, numbered, goes on."""
        (tmp_path / "BDSTYLER").mkdir()
        (tmp_path / "BDSTYLER" / "notes.txt").write_text("à moi")
        dialog = make_dialog(iso=FailingIso())
        assert Path(dialog.folder_edit.text()) == tmp_path / "BDSTYLER_2"
        dialog.start()
        assert dialog.wait()
        again = make_dialog()
        again.take_over(dialog)
        assert Path(again.folder_edit.text()) == tmp_path / "BDSTYLER_3"

    def test_an_image_written_since_gives_way_but_not_the_folder(
        self, make_dialog: Callable[..., CompileDialog], tmp_path: Path
    ) -> None:
        dialog = make_dialog(writer=SlowWriter(crash=True))
        dialog.folder_edit.setText(str(tmp_path / "mien"))
        dialog.iso_edit.setText(str(tmp_path / "mien_image.iso"))
        dialog.start()
        assert dialog.wait()
        (tmp_path / "mien_image.iso").write_bytes(b"someone else's")
        again = make_dialog()
        image = again.iso_edit.text()
        again.take_over(dialog)
        assert again.folder_edit.text() == str(tmp_path / "mien")
        assert again.iso_edit.text() == image and again.compile_button.isEnabled()

    def test_a_success_offers_no_way_back(self, make_dialog: Callable[..., CompileDialog]) -> None:
        dialog = make_dialog()
        dialog.start()
        assert dialog.wait()
        assert not dialog.retry_button.isVisible()

    def test_a_compilation_that_failed_offers_no_burn(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog(writer=SlowWriter(crash=True))
        burned = fake_burner(dialog)
        dialog.burn_check.setChecked(True)
        dialog.start()
        assert dialog.wait()
        assert not dialog.burn_button.isVisible() and burned == []

    def test_without_a_burning_tool_the_reason_is_said(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        said = fake_burner(dialog, tool=None)
        dialog.start()
        assert dialog.wait()
        dialog.burn_button.click()
        assert len(said) == 1 and str(said[0]).startswith("Aucun ")
        assert dialog.step_label.text() == "Terminé."  # nothing was handed over


class TestBurnWithTheEngine:
    """Where BDStyler burns itself: the burn dialog opens on the image, here on a simulated
    drive that holds a blank BD-R."""

    @pytest.fixture
    def drive(self) -> SimulatedDrive:
        return SimulatedDrive(settle_polls=0)

    @pytest.fixture
    def compiled(
        self,
        make_dialog: Callable[..., CompileDialog],
        drive: SimulatedDrive,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
    ) -> CompileDialog:
        """A dialog whose disc is compiled, without the burn having been asked."""
        dialog = make_dialog()
        fake_burner(dialog, tool=None)
        dialog.burn_backend = lambda: burner_on(drive)
        dialog.start()
        assert dialog.wait()
        return dialog

    def test_the_button_opens_the_burn_dialog_on_the_image(
        self, compiled: CompileDialog, drive: SimulatedDrive, tmp_path: Path
    ) -> None:
        assert compiled.burn_dialog is None  # not asked: nothing opens by itself
        compiled.burn_button.click()
        burning = compiled.burn_dialog
        assert burning is not None and burning.isVisible() and burning.isModal()
        assert burning.parent() is compiled
        assert burning.windowTitle() == "Graver le disque — BDSTYLER.iso"
        assert burning.image_label.toolTip() == str(tmp_path / "BDSTYLER.iso")
        assert burning.wait()
        assert burning.disc_label.text() == "BD-R vierge, 25,0 Go (BDSTYL-SIM-000)"
        assert not burning.is_running() and drive.image == b""  # the user says when
        assert not compiled.is_burning()
        burning.burn_button.click()
        assert compiled.is_burning()
        assert burning.wait()
        assert not compiled.is_burning()
        assert drive.image == (tmp_path / "BDSTYLER.iso").read_bytes() and drive.finalized
        said = "Disque gravé et vérifié : il est identique à l'image."
        assert compiled.step_label.text() == said and said in compiled.log_view.toPlainText()
        burning.reject()
        assert not burning.isVisible() and compiled.isVisible()

    def test_asked_before_the_compilation_the_burn_starts_at_its_end(
        self,
        make_dialog: Callable[..., CompileDialog],
        drive: SimulatedDrive,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        alerted: list[object] = []
        monkeypatch.setattr(QApplication, "alert", lambda widget, msecs: alerted.append(widget))
        dialog = make_dialog()
        fake_burner(dialog, tool=None)
        dialog.burn_backend = lambda: burner_on(drive)
        dialog.burn_check.setChecked(True)
        assert "la gravure commence d'elle-même" in dialog.burn_check.toolTip()
        dialog.start()
        assert dialog.wait()
        burning = dialog.burn_dialog
        assert burning is not None and burning.isVisible()
        assert burning.wait()  # the look at the drive, then the burn: without a click
        assert alerted == [burning]  # once, when the disc is ready
        assert drive.image == (tmp_path / "BDSTYLER.iso").read_bytes() and drive.finalized
        assert burning.report is not None and burning.isVisible()
        assert dialog.step_label.text().startswith("Disque gravé et vérifié")

    def test_asked_before_the_compilation_without_a_disc_nothing_starts(
        self,
        make_dialog: Callable[..., CompileDialog],
        drive: SimulatedDrive,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        alerted: list[object] = []
        monkeypatch.setattr(QApplication, "alert", lambda widget, msecs: alerted.append(widget))
        drive.loaded = False
        dialog = make_dialog()
        dialog.burn_backend = lambda: burner_on(drive)
        dialog.burn_check.setChecked(True)
        dialog.start()
        assert dialog.wait()
        burning = dialog.burn_dialog
        assert burning is not None and burning.wait()
        assert burning.disc_label.text() == "Aucun disque dans le graveur."
        assert not burning.is_running() and burning.report is None
        assert alerted == [burning]  # the burn asked for waits for the user
        assert dialog.step_label.text() == "Terminé."

    def test_without_an_image_the_burn_dialog_opens_on_the_folder_and_erases_the_image(
        self,
        make_dialog: Callable[..., CompileDialog],
        drive: SimulatedDrive,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        iso_spy: Any,
        images_left: Callable[[Path], list[Path]],
        tmp_path: Path,
    ) -> None:
        dialog = make_dialog(writer=FilesWriter())
        fake_burner(dialog, tool=None)
        dialog.burn_backend = lambda: burner_on(drive)
        dialog.iso_check.setChecked(False)
        dialog.start()
        assert dialog.wait()
        assert dialog.burn_button.isEnabled() and dialog.burn_dialog is None
        dialog.burn_button.click()
        burning = dialog.burn_dialog
        assert burning is not None and burning.isVisible() and burning.parent() is dialog
        assert burning.windowTitle() == "Graver le disque — BDSTYLER"
        assert burning.image_label.toolTip() == str(tmp_path / "BDSTYLER")
        assert burning.wait() and not burning.system_button.isEnabled()
        assert not dialog.is_burning() and iso_spy.builds == []  # the user says when
        burning.burn_button.click()
        assert dialog.is_burning()
        assert burning.wait() and not dialog.is_burning()
        assert drive.image == iso_spy.written[0] and drive.finalized
        said = "Disque gravé et vérifié : il est identique à l'image."
        assert dialog.step_label.text() == said and said in dialog.log_view.toPlainText()
        assert images_left(tmp_path / "BDSTYLER") == []  # the image of the folder is gone
        assert sorted(path.name for path in tmp_path.iterdir()) == ["BDSTYLER", "medias"]
        burning.reject()

    def test_without_an_image_the_preferences_of_the_dialog_reach_the_burn_dialog(
        self,
        make_dialog: Callable[..., CompileDialog],
        drive: SimulatedDrive,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        iso_spy: Any,
        tmp_path: Path,
    ) -> None:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        store.set_burn_choices("S:", 17984, False)
        dialog = make_dialog(writer=FilesWriter(), settings_store=store)
        fake_burner(dialog, tool=None)
        dialog.burn_backend = lambda: burner_on(drive)
        dialog.iso_check.setChecked(False)
        dialog.start()
        assert dialog.wait() and dialog.burn()
        burning = dialog.burn_dialog
        assert burning is not None and burning.wait()
        assert burning.speed_combo.currentText() == "4×" and not burning.eject_check.isChecked()

    def test_a_draft_folder_is_not_burned_without_an_image_either(
        self,
        make_dialog: Callable[..., CompileDialog],
        drive: SimulatedDrive,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
    ) -> None:
        dialog = make_dialog(writer=FilesWriter())
        dialog.burn_backend = lambda: burner_on(drive)
        dialog.iso_check.setChecked(False)
        dialog.draft_check.setChecked(True)
        dialog.start()
        assert dialog.wait()
        assert not dialog.burn_button.isEnabled() and not dialog.burn()
        assert "mode brouillon" in dialog.burn_button.toolTip() and dialog.burn_dialog is None

    def test_the_tool_of_the_system_stays_at_hand(
        self, compiled: CompileDialog, tmp_path: Path
    ) -> None:
        handed = fake_burner(compiled)
        compiled.burn()
        burning = compiled.burn_dialog
        assert burning is not None and burning.wait()
        burning.system_button.click()
        assert handed == [tmp_path / "BDSTYLER.iso"]
        assert burning.result_label.text().startswith(HANDED_OVER)

    def test_the_preferences_of_the_dialog_reach_the_burn_dialog(
        self,
        make_dialog: Callable[..., CompileDialog],
        drive: SimulatedDrive,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        tmp_path: Path,
    ) -> None:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        store.set_burn_choices("S:", 17984, False)  # what the last burn chose
        dialog = make_dialog(settings_store=store)
        fake_burner(dialog, tool=None)
        dialog.burn_backend = lambda: burner_on(drive)
        dialog.start()
        assert dialog.wait()
        assert dialog.burn()
        burning = dialog.burn_dialog
        assert burning is not None and burning.wait()
        assert burning.speed_combo.currentText() == "4×" and not burning.eject_check.isChecked()
        assert burning.verify_check.isChecked()
        burning.speed_combo.setCurrentIndex(3)  # 2×
        burning.eject_check.setChecked(True)
        assert burning.start() and burning.wait()
        saved = read_settings(tmp_path / "settings.json")  # what it was told, it says back
        assert (saved.burn_drive, saved.burn_speed, saved.burn_eject) == ("S:", 8992, True)

    def test_without_preferences_the_burn_dialog_remembers_nothing(
        self,
        compiled: CompileDialog,
        drive: SimulatedDrive,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("BDSTYLER_CONFIG_DIR", str(tmp_path / "config"))
        assert compiled.burn()
        burning = compiled.burn_dialog
        assert burning is not None and burning.wait()
        burning.speed_combo.setCurrentIndex(2)
        burning.eject_check.setChecked(False)
        assert burning.start() and burning.wait()
        assert not (tmp_path / "config").exists()

    def test_each_click_opens_a_dialog_of_its_own(self, compiled: CompileDialog) -> None:
        compiled.burn()
        first = compiled.burn_dialog
        assert first is not None and first.wait()
        first.reject()
        compiled.burn()
        second = compiled.burn_dialog
        assert second is not None and second is not first and second.wait()
        assert second.isVisible()


class TestWorker:
    def test_progress_signals_are_throttled_but_keep_steps_and_end(
        self, qapp: QApplication
    ) -> None:
        def execute(job: Any, *, progress: ProgressCallback, cancel: CancelCheck) -> CompileReport:
            for n in range(1000):
                progress("Encodage", n / 2000)
            progress("ATS", 0.9)
            progress("ATS", 1.0)
            return CompileReport(Outcome.SUCCEEDED, "fini")

        worker = CompileWorker(job=None, execute=execute)  # type: ignore[arg-type]
        seen: list[tuple[str, float]] = []
        reports: list[CompileReport] = []
        worker.progressed.connect(lambda message, fraction: seen.append((message, fraction)))
        worker.reported.connect(reports.append)
        worker.run()  # directly, in this thread: signals delivered on the spot
        assert len(seen) < 20 and seen[0] == ("Encodage", 0.0)
        assert ("ATS", 0.9) in seen and seen[-1] == ("ATS", 1.0)
        assert [report.message for report in reports] == ["fini"]

    def test_cancel_is_seen_by_the_compilation(self, qapp: QApplication) -> None:
        answers: list[bool] = []

        def execute(job: CompileJob, *, progress: ProgressCallback, cancel: CancelCheck) -> Any:
            answers.append(cancel())
            worker.cancel()
            answers.append(cancel())
            return CompileReport(Outcome.CANCELLED, "annulé")

        worker = CompileWorker(job=None, execute=execute)  # type: ignore[arg-type]
        worker.run()
        assert answers == [False, True] and worker.cancel_requested


class TestMainWindow:
    @pytest.fixture
    def window(self, qapp: QApplication, sample_project: Project, tmp_path: Path) -> MainWindow:
        win = MainWindow(
            ProjectDocument(sample_project, tmp_path / "demo.bdstyler"), restore_state=False
        )
        win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        win.disc_writer = lambda: SlowWriter(block=True)
        win.iso_backend = QuickIso
        win.show()
        qapp.processEvents()
        return win

    def test_the_action_opens_a_modal_dialog_next_to_the_project(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        assert window.act_compile.shortcut().toString() == "Ctrl+Shift+B"
        window.act_compile.trigger()
        dialog = window.compile_dialog
        assert dialog is not None and dialog.isVisible() and dialog.isModal()
        assert Path(dialog.folder_edit.text()) == tmp_path / "BDSTYLER"  # next to the project
        dialog.reject()

    def test_the_outputs_are_proposed_in_the_folder_chosen_for_the_discs(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        discs = tmp_path / "discs"
        discs.mkdir()
        window.settings_store.set_output_dir(discs)
        dialog = window.compile_disc()
        assert Path(dialog.folder_edit.text()) == discs / "BDSTYLER"
        assert Path(dialog.iso_edit.text()) == discs / "BDSTYLER.iso"
        dialog.reject()

    def test_the_unsaved_changes_are_put_aside_before_the_dialog_opens(
        self, window: MainWindow
    ) -> None:
        # Hours of encoding ahead: the recovery copy does not wait for its minute.
        asked: list[bool] = []
        window.recovery.save_now = lambda: bool(asked.append(window.compile_dialog is None))  # type: ignore[method-assign]
        window.compile_disc().reject()
        assert asked == [True]

    def test_after_a_cancellation_the_window_opens_the_settings_again(
        self, window: MainWindow
    ) -> None:
        dialog = window.compile_disc()
        folder = dialog.folder_edit.text()
        dialog.start()
        dialog.request_cancel()
        assert dialog.wait()
        dialog.retry_button.click()
        again = window.compile_dialog
        assert again is not None and again is not dialog and again.isVisible()
        assert again.phase is Phase.SETUP and again.folder_edit.text() == folder
        again.reject()

    def test_adding_videos_is_asked_of_the_window(self, window: MainWindow) -> None:
        window.document.project.add_title(Title(name="Free"))  # a title that waits for one
        asked: list[bool] = []
        window.add_titles = lambda: asked.append(True)  # type: ignore[method-assign]
        dialog = window.compile_disc()
        dialog.videos_button.click()
        assert asked == [True] and not dialog.isVisible()

    def test_the_look_of_the_subtitles_is_chosen_here_and_can_be_undone(
        self, window: MainWindow
    ) -> None:
        disc, stack = window.document.project.disc, window.document.undo_stack
        dialog = window.compile_disc()
        sizes, colors = dialog.subtitle_size_combo, dialog.subtitle_color_combo
        assert [sizes.itemText(i) for i in range(sizes.count())] == ["Petits", "Normaux", "Grands"]
        assert [colors.itemText(i) for i in range(colors.count())] == ["Blancs", "Jaunes"]
        assert (sizes.currentIndex(), colors.currentIndex()) == (1, 0)  # as in the project
        sizes.setCurrentIndex(2)
        colors.setCurrentIndex(1)
        assert (disc.subtitle_size, disc.subtitle_color) == (
            SubtitleSize.LARGE,
            SubtitleColor.YELLOW,
        )
        assert [stack.text(i) for i in range(stack.count())] == [
            "Taille des sous-titres",
            "Couleur des sous-titres",
        ]
        dialog.reject()
        window.act_undo.trigger()
        window.act_undo.trigger()
        assert (disc.subtitle_size, disc.subtitle_color) == (
            SubtitleSize.NORMAL,
            SubtitleColor.WHITE,
        )
        disc.subtitle_size = SubtitleSize.SMALL
        reopened = window.compile_disc()
        assert reopened.subtitle_size_combo.currentIndex() == 0
        reopened.reject()

    def test_the_choices_of_the_dialog_can_be_undone(self, window: MainWindow) -> None:
        disc, stack = window.document.project.disc, window.document.undo_stack
        dialog = window.compile_disc()
        dialog.quality_combo.setCurrentIndex(2)  # fitted to the disc
        dialog.disc_combo.setCurrentIndex(1)  # BD-50
        assert (disc.video_quality, disc.disc_type) == (VideoQuality.FIT, DiscType.BD50)
        assert [stack.text(i) for i in range(stack.count())] == [
            "Qualité de la vidéo",
            "Type de disque",
        ]
        assert window.document.is_modified
        assert (
            "•  Vidéo ajustée au BD-50 : son débit sera calculé à l'écriture, une fois les vidéos "
            "mesurées."
        ) in checks(dialog)
        dialog.reject()
        window.act_undo.trigger()
        window.act_undo.trigger()
        assert (disc.video_quality, disc.disc_type) == (VideoQuality.STANDARD, DiscType.BD25)
        assert not window.document.is_modified
        reopened = window.compile_disc()
        assert (reopened.disc_combo.currentIndex(), reopened.quality_combo.currentIndex()) == (0, 0)
        assert (
            "•  Vidéo : qualité standard, constante (CRF 19) ; la taille dépend des images."
        ) in checks(reopened)
        reopened.reject()

    @pytest.mark.parametrize("each", DISC_SETTINGS, ids=lambda each: each.field)
    def test_every_setting_has_its_undo_text(self, window: MainWindow, each: DiscSetting) -> None:
        disc, stack = window.document.project.disc, window.document.undo_stack
        before = getattr(disc, each.field)
        other = next(option.value for option in each.options if option.value != before)
        window._set_disc_field(each.field, other)
        assert stack.count() == 1 and stack.undoText() == each.title  # the French source
        assert getattr(disc, each.field) == other and window.document.is_modified
        window.act_undo.trigger()
        assert getattr(disc, each.field) == before and not window.document.is_modified
        window.act_redo.trigger()
        assert getattr(disc, each.field) == other

    def test_the_undo_text_is_in_the_language_of_the_interface(
        self, window: MainWindow, language: None
    ) -> None:
        i18n.install("en")
        stack = window.document.undo_stack
        for each in DISC_SETTINGS:
            before = getattr(window.document.project.disc, each.field)
            window._set_disc_field(
                each.field, next(o.value for o in each.options if o.value != before)
            )
        assert [stack.text(i) for i in range(stack.count())] == [
            "Disc type",
            "Video quality",
            "Subtitle size",
            "Subtitle color",
            "Subtitle outline",
            "Subtitle margin",
            "Video format",
            "Disc frame rate",
            "AC-3 bit rate",
        ]

    def test_a_field_that_is_not_a_choice_is_refused_and_pushes_nothing(
        self, window: MainWindow
    ) -> None:
        with pytest.raises(KeyError):
            window._set_disc_field("volume_label", VideoQuality.FIT)
        assert window.document.undo_stack.count() == 0 and not window.document.is_modified

    def test_quitting_is_refused_while_compiling(self, window: MainWindow) -> None:
        dialog = window.compile_disc()
        dialog.start()
        told: list[str] = []
        window.show_information = lambda title, text: told.append(title)
        window.close()
        assert window.isVisible() and told == ["Compilation en cours"]
        assert window.compile_disc() is dialog  # only one compilation at a time
        dialog.request_cancel()
        assert dialog.wait()
        assert window.statusBar().currentMessage().startswith("Compilation annulée")
        window.document.mark_saved()
        window.close()
        assert not window.isVisible()

    def test_an_image_is_burned_from_the_file_view_and_the_burn_button(
        self, window: MainWindow, tmp_path: Path
    ) -> None:
        burn_button = window._toolbar.burn_button
        burn_menu = burn_button.menu()
        assert burn_button.isVisible() and burn_menu is not None
        assert burn_menu.actions() == [window.act_burn, window.act_burn_folder]
        commands = rail_commands(window)
        assert commands[commands.index(window.act_compile) + 1] is window.act_burn
        assert window.act_diagnose in commands
        assert window.act_burn.text() == "&Graver une image ISO…"
        image = tmp_path / "film.iso"
        burned: list[Path] = []
        window.burner.find = lambda: BURN_TOOL
        window.burner.start = lambda tool, path: burned.append(path)
        window.choose_image = lambda: None  # the file dialog is canceled
        click_in_file_view(window, window.act_burn)
        assert burned == [] and window.statusBar().currentMessage() == ""
        window.choose_image = lambda: image
        click_in_file_view(window, window.act_burn)
        assert burned == [image] and window.burn_dialog is None
        assert window.statusBar().currentMessage().startswith(HANDED_OVER)
        window.act_burn.trigger()  # the same command in the list of the "Burn" button
        assert burned == [image, image]

    def test_the_menu_bar_of_macos_burns_after_the_diagnosis(
        self,
        qapp: QApplication,
        sample_project: Project,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Only macOS keeps a menu bar: its File menu has the disc commands."""
        monkeypatch.setattr(MainWindow, "_uses_system_menu_bar", lambda self: True)
        window = MainWindow(
            ProjectDocument(sample_project, tmp_path / "demo.bdstyler"), restore_state=False
        )
        file_menu = window.menuBar().actions()[0].menu()
        assert file_menu is not None
        actions = file_menu.actions()
        assert actions[actions.index(window.act_compile) + 1] is window.act_diagnose
        assert actions[actions.index(window.act_diagnose) + 1] is window.act_burn
        assert actions[actions.index(window.act_burn) + 1] is window.act_burn_folder

    def test_a_disc_folder_is_burned_from_the_file_view(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        disc_folder: Path,
        iso_spy: Any,
        images_left: Callable[[Path], list[Path]],
    ) -> None:
        commands = rail_commands(window)
        assert commands[commands.index(window.act_burn) + 1] is window.act_burn_folder
        assert window.act_burn_folder.text() == "Graver un dossier de d&isque…"
        drive = SimulatedDrive(settle_polls=0)
        window.burn_backend = lambda: burner_on(drive)
        window.burner.find = lambda: pytest.fail("outil du système inattendu")
        window.choose_folder = lambda: None  # the folder dialog is canceled
        click_in_file_view(window, window.act_burn_folder)
        assert window.burn_dialog is None and window.statusBar().currentMessage() == ""
        window.choose_folder = lambda: disc_folder
        click_in_file_view(window, window.act_burn_folder)
        dialog = window.burn_dialog
        assert dialog is not None and dialog.isVisible() and dialog.isModal()
        assert dialog.windowTitle() == "Graver le disque — Mon disque"
        assert dialog.wait() and not dialog.is_running()  # the user says when
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.image == iso_spy.written[0] and drive.finalized
        assert window.statusBar().currentMessage() == (
            "Disque gravé et vérifié : il est identique à l'image."
        )
        assert images_left(disc_folder) == []
        dialog.reject()
        assert burn_ended(dialog)

    def test_a_disc_folder_given_is_not_asked_for(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        disc_folder: Path,
    ) -> None:
        window.burn_backend = lambda: burner_on(SimulatedDrive(settle_polls=0))
        window.choose_folder = lambda: pytest.fail("dossier demandé sans raison")
        assert window.burn_folder(disc_folder)
        dialog = window.burn_dialog
        assert dialog is not None and dialog.wait()
        dialog.reject()
        assert burn_ended(dialog)

    def test_a_folder_without_bdmv_opens_the_dialog_that_says_why(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        tmp_path: Path,
        iso_spy: Any,
    ) -> None:
        empty = tmp_path / "vide"
        empty.mkdir()
        window.burn_backend = lambda: burner_on(SimulatedDrive(settle_polls=0))
        assert window.burn_folder(empty)
        dialog = window.burn_dialog
        assert dialog is not None and dialog.wait()
        message = f"« {empty} » ne contient pas de dossier BDMV."
        assert dialog.folder_note.isVisible() and dialog.folder_note.text() == message
        assert not dialog.burn_button.isEnabled() and not dialog.start()
        assert iso_spy.builds == []
        dialog.reject()
        assert burn_ended(dialog)

    def test_where_bdstyler_burns_nothing_itself_a_folder_is_not_handed_over(
        self, window: MainWindow, disc_folder: Path
    ) -> None:
        said: list[str] = []
        window.burner.find = lambda: pytest.fail("un dossier ne se confie pas à l'outil")
        window.burner.report = said.append
        window.choose_folder = lambda: disc_folder
        window.act_burn_folder.trigger()
        assert window.burn_dialog is None and window.statusBar().currentMessage() == ""
        assert len(said) == 1 and said[0].startswith(
            "BDStyler ne grave pas lui-même sur ce système"
        )
        assert "ne grave qu'une image ISO, pas un dossier" in said[0]
        window.choose_folder = lambda: None  # canceled: nothing is said
        window.act_burn_folder.trigger()
        assert len(said) == 1

    def test_the_burn_dialog_of_a_folder_uses_the_preferences_of_the_window(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        disc_folder: Path,
    ) -> None:
        window.settings_store.set_burn_choices("S:", 17984, False)
        window.burn_backend = lambda: burner_on(SimulatedDrive(settle_polls=0))
        assert window.burn_folder(disc_folder)
        dialog = window.burn_dialog
        assert dialog is not None and dialog.wait()
        assert dialog.speed_combo.currentText() == "4×" and not dialog.eject_check.isChecked()
        dialog.reject()
        assert burn_ended(dialog)

    def test_quitting_is_refused_while_the_image_of_a_folder_is_written(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        disc_folder: Path,
        held: Any,
        images_left: Callable[[Path], list[Path]],
        pump: Callable[..., None],
    ) -> None:
        window.burn_backend = lambda: burner_on(SimulatedDrive(settle_polls=0))
        assert window.burn_folder(disc_folder)
        dialog = window.burn_dialog
        assert dialog is not None and dialog.wait() and dialog.start()
        pump(held.reached.is_set, 10.0)
        told: list[str] = []
        window.show_information = lambda title, text: told.append(title)
        window.close()
        assert window.isVisible() and told == ["Gravure en cours"]
        dialog.request_cancel()
        held.release.set()
        assert dialog.wait()
        assert images_left(disc_folder) == []
        dialog.reject()
        assert burn_ended(dialog)
        window.document.mark_saved()
        window.close()
        assert not window.isVisible()

    def test_where_bdstyler_burns_itself_the_file_view_opens_the_burn_dialog(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        tmp_path: Path,
    ) -> None:
        image = tmp_path / "film.iso"
        image.write_bytes(bytes(range(256)) * 8 * 40)
        drive = SimulatedDrive(settle_polls=0)
        window.burn_backend = lambda: burner_on(drive)
        window.burner.find = lambda: pytest.fail("outil du système inattendu")
        window.choose_image = lambda: None  # the file dialog is canceled
        click_in_file_view(window, window.act_burn)
        assert window.burn_dialog is None
        window.choose_image = lambda: image
        click_in_file_view(window, window.act_burn)
        dialog = window.burn_dialog
        assert dialog is not None and dialog.isVisible() and dialog.isModal()
        assert dialog.windowTitle() == "Graver le disque — film.iso"
        assert dialog.wait() and not dialog.is_running()  # the user says when
        dialog.burn_button.click()
        assert dialog.wait()
        assert drive.image == image.read_bytes() and drive.finalized
        assert window.statusBar().currentMessage() == (
            "Disque gravé et vérifié : il est identique à l'image."
        )
        dialog.reject()
        assert burn_ended(dialog)

    def test_the_burn_dialog_uses_the_preferences_of_the_window(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        tmp_path: Path,
    ) -> None:
        image = tmp_path / "film.iso"
        image.write_bytes(bytes(range(256)) * 8 * 40)
        store = window.settings_store
        assert store.path is None  # a window without a file of its own: nothing goes to the disk
        store.set_burn_choices("S:", 17984, False)
        drive = SimulatedDrive(settle_polls=0)
        window.burn_backend = lambda: burner_on(drive)
        assert window.burn_image(image)
        dialog = window.burn_dialog
        assert dialog is not None and dialog.wait()
        assert dialog.speed_combo.currentText() == "4×" and not dialog.eject_check.isChecked()
        dialog.speed_combo.setCurrentIndex(3)
        assert dialog.start() and dialog.wait()
        assert store.settings.burn_speed == 8992  # the next dialog of the window starts from it
        dialog.reject()
        assert burn_ended(dialog)
        window.burn_backend = lambda: burner_on(SimulatedDrive(settle_polls=0))  # a blank disc
        assert window.burn_image(image)
        again = window.burn_dialog
        assert again is not None and again is not dialog and again.wait()
        assert again.speed_combo.currentText() == "2×"
        again.reject()
        assert burn_ended(again)

    def test_the_disc_compiled_burns_with_the_preferences_of_the_window(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
    ) -> None:
        window.settings_store.set_burn_choices("S:", 17984, False)
        window.disc_writer = SlowWriter  # without blocking
        compiling = window.compile_disc()
        compiling.burn_backend = lambda: burner_on(SimulatedDrive(settle_polls=0))
        compiling.start()
        assert compiling.wait() and compiling.burn()
        burning = compiling.burn_dialog
        assert burning is not None and burning.wait()
        assert burning.speed_combo.currentText() == "4×" and not burning.eject_check.isChecked()
        burning.reject()
        assert burn_ended(burning)
        compiling.reject()

    def test_quitting_is_refused_while_burning(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        tmp_path: Path,
    ) -> None:
        image = tmp_path / "film.iso"
        image.write_bytes(bytes(range(256)) * 8 * 300)
        drive = SimulatedDrive(settle_polls=0, seconds_per_megabyte=2.0)
        window.burn_backend = lambda: burner_on(drive)
        assert window.burn_image(image)
        dialog = window.burn_dialog
        assert dialog is not None and dialog.wait()
        assert dialog.start()
        told: list[str] = []
        window.show_information = lambda title, text: told.append(title)
        window.close()
        assert window.isVisible() and told == ["Gravure en cours"]
        dialog.request_cancel()
        assert dialog.wait()
        dialog.reject()
        assert burn_ended(dialog)
        window.document.mark_saved()
        window.close()
        assert not window.isVisible()

    def test_quitting_is_refused_while_a_disc_is_checked(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
        tmp_path: Path,
    ) -> None:
        """A check writes nothing, but it holds the drive: the window does not quit under it."""
        image = tmp_path / "film.iso"
        image.write_bytes(bytes(range(256)) * 8 * 300)
        drive = SimulatedDrive(
            settle_polls=0,
            profile=0x43,
            data=bytearray(image.read_bytes()),
            seconds_per_megabyte=4.0,
        )
        window.burn_backend = lambda: burner_on(drive)
        assert window.burn_image(image)
        dialog = window.burn_dialog
        assert dialog is not None and dialog.wait()
        assert dialog.verify() and dialog.is_running()
        told: list[tuple[str, str]] = []
        window.show_information = lambda title, text: told.append((title, text))
        window.close()
        assert window.isVisible()
        assert told == [
            (
                "Vérification en cours",
                "Arrêtez la vérification ou attendez sa fin avant de quitter BDStyler.",
            )
        ]  # no burn is under way: the box does not speak of one
        dialog.reject()  # a check is stopped at once
        assert dialog.wait()
        assert dialog.result_label.text().startswith("■  Vérification interrompue")
        dialog.reject()
        assert burn_ended(dialog)
        window.document.mark_saved()
        window.close()
        assert not window.isVisible()

    def test_quitting_is_refused_while_the_compiled_disc_burns(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
    ) -> None:
        drive = SimulatedDrive(settle_polls=0)
        window.disc_writer = SlowWriter  # without blocking
        compiling = window.compile_disc()
        compiling.burn_backend = lambda: burner_on(drive)
        compiling.start()
        assert compiling.wait()
        assert compiling.burn()
        burning = compiling.burn_dialog
        assert burning is not None and burning.wait()
        drive.seconds_per_megabyte = 60.0  # 4096 bytes: a quarter of a second
        assert burning.start()
        told: list[str] = []
        window.show_information = lambda title, text: told.append(title)
        window.close()
        assert window.isVisible() and told == ["Gravure en cours"]
        assert burning.wait() and burning.report is not None
        burning.reject()
        assert burn_ended(burning)
        compiling.reject()
        window.document.mark_saved()
        window.close()
        assert not window.isVisible()

    def test_quitting_is_refused_while_the_compiled_disc_is_checked(
        self,
        window: MainWindow,
        burner_on: Callable[[SimulatedDrive], MmcBackend],
    ) -> None:
        """The check that the compile dialog's burn window offers is a check, not a burn: the box
        that refuses to quit says so, as for the burn window of the main window."""
        drive = SimulatedDrive(settle_polls=0)
        window.disc_writer = SlowWriter  # without blocking
        compiling = window.compile_disc()
        compiling.burn_backend = lambda: burner_on(drive)
        compiling.start()
        assert compiling.wait()
        assert compiling.burn()
        burning = compiling.burn_dialog
        assert burning is not None and burning.wait()
        assert burning.start() and burning.wait()
        assert burning.report is not None
        drive.ejected = False  # the burned disc is put back, to be checked
        burning.look()
        assert burning.wait() and not burning.is_checking()
        drive.seconds_per_megabyte = 300.0  # the 4096 bytes of the image take over a second
        assert burning.verify() and burning.is_checking() and burning.is_running()
        told: list[str] = []
        window.show_information = lambda title, text: told.append(title)
        window.close()
        assert window.isVisible() and told == ["Vérification en cours"]
        burning.reject()  # a check is stopped at once
        assert burning.wait()
        burning.reject()
        assert burn_ended(burning)
        compiling.reject()
        window.document.mark_saved()
        window.close()
        assert not window.isVisible()

    def test_the_disc_compiled_is_diagnosed_at_once(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        asked: list[tuple[Path, bool]] = []

        def diagnose(path: Path, *, expected: Any = None, **kwargs: Any) -> diagnosis.Diagnosis:
            asked.append((path, expected is not None))
            return diagnosis.Diagnosis(path, "folder", compared=expected is not None)

        monkeypatch.setattr(diagnosis, "diagnose", diagnose)
        window.disc_writer = SlowWriter  # without blocking
        compiling = window.compile_disc()
        compiling.start()
        assert compiling.wait() and compiling.diagnose_button.isVisible()
        compiling.diagnose_button.click()
        assert not compiling.isVisible()
        assert compiling.result() == QDialog.DialogCode.Accepted
        dialog = window.diagnosis_dialog
        assert dialog is not None and dialog.isVisible() and dialog.isModal()
        assert Path(dialog.path_edit.text()) == tmp_path / "BDSTYLER"
        assert dialog.compare_check.isChecked()
        process_until(lambda: dialog.found is not None)  # without a click
        assert asked == [(tmp_path / "BDSTYLER", True)]  # compared with the project
        assert dialog.verdict_label.text().startswith("✓  Aucun problème trouvé.")
        dialog.reject()


class TestTheFolderOfTheDiscs:
    """The folder chosen for the discs, and "Create an ISO image", kept from one disc to the next
    (issue #43).
    """

    @pytest.fixture
    def store(self, tmp_path: Path) -> SettingsStore:
        return SettingsStore(tmp_path / "config" / "settings.json", environ={"PATH": ""})

    def test_the_base_is_the_chosen_folder_while_it_is_there(self, tmp_path: Path) -> None:
        kept = tmp_path / "discs"
        project = tmp_path / "films" / "p.bdstyler"
        assert default_output_base(project, kept) == project.parent  # not there
        kept.mkdir()
        assert default_output_base(project, kept) == kept
        assert default_output_base(project) == project.parent

    @pytest.mark.parametrize(
        ("name", "made", "expected"),
        [
            ("BDSTYLER", False, "discs"),  # a disc folder: the one that holds it
            ("BDSTYLER_2", True, "discs"),  # named after the disc, numbered
            ("bdstyler_2", True, "discs/bdstyler_2"),  # a folder of one's own, not the disc
            ("Films", True, "discs/Films"),  # an empty folder chosen for the discs: itself
            ("holiday disc", False, "discs"),  # typed: the disc goes there
        ],
    )
    def test_the_folder_that_the_star_keeps(
        self, tmp_path: Path, name: str, made: bool, expected: str
    ) -> None:
        disc_dir = tmp_path / "discs" / name
        if made:
            disc_dir.mkdir(parents=True)
        assert folder_of_discs(disc_dir, "BDSTYLER") == tmp_path / expected

    def test_a_folder_that_is_not_empty_is_not_one_for_the_discs(self, tmp_path: Path) -> None:
        folder = tmp_path / "Films"
        folder.mkdir()
        (folder / "notes.txt").write_text("à moi")
        assert folder_of_discs(folder, "BDSTYLER") == tmp_path

    def test_the_star_keeps_the_folder_of_the_disc_and_gives_it_back(
        self,
        make_dialog: Callable[..., CompileDialog],
        store: SettingsStore,
        tmp_path: Path,
    ) -> None:
        dialog = make_dialog(settings_store=store)
        star = dialog.default_folder_button
        assert star.isVisible() and star.isEnabled() and not star.isChecked()
        elsewhere = tmp_path / "elsewhere"
        dialog.folder_edit.setText(str(elsewhere / "BDSTYLER"))
        assert str(elsewhere) in star.toolTip()
        star.click()
        assert star.isChecked()
        assert store.path is not None and read_settings(store.path).output_dir == elsewhere
        assert Path(dialog.folder_edit.text()) == elsewhere / "BDSTYLER"
        # the same folder, another disc in it: still ticked; another folder: not
        dialog.folder_edit.setText(str(elsewhere / "BDSTYLER_2"))
        assert star.isChecked()
        dialog.folder_edit.setText(str(tmp_path / "other" / "BDSTYLER"))
        assert not star.isChecked()
        dialog.folder_edit.setText(str(elsewhere / "BDSTYLER"))
        star.click()
        assert not star.isChecked() and read_settings(store.path).output_dir is None

    def test_an_empty_folder_chosen_for_the_discs_gets_this_one_too(
        self,
        make_dialog: Callable[..., CompileDialog],
        store: SettingsStore,
        tmp_path: Path,
    ) -> None:
        discs = tmp_path / "Discs"
        discs.mkdir()
        dialog = make_dialog(settings_store=store)
        dialog.choose_folder = lambda start: discs
        dialog.folder_button.click()
        assert Path(dialog.folder_edit.text()) == discs
        dialog.default_folder_button.click()
        assert store.settings.output_dir == discs
        assert Path(dialog.folder_edit.text()) == discs / "BDSTYLER"
        assert Path(dialog.iso_edit.text()) == discs / "BDSTYLER.iso"  # it was the one proposed
        assert dialog.default_folder_button.isChecked()

    def test_the_image_proposed_keeps_following_the_folders(
        self,
        make_dialog: Callable[..., CompileDialog],
        store: SettingsStore,
        tmp_path: Path,
    ) -> None:
        first, second = tmp_path / "Discs", tmp_path / "More discs"
        first.mkdir()
        second.mkdir()
        dialog = make_dialog(settings_store=store)
        for folder in (first, second):
            dialog.folder_edit.setText(str(folder))  # typed, the image left as proposed
            dialog.default_folder_button.click()
            assert Path(dialog.iso_edit.text()) == folder / "BDSTYLER.iso"

    def test_after_a_retry_the_image_proposed_still_follows_the_folders(
        self,
        make_dialog: Callable[..., CompileDialog],
        store: SettingsStore,
        tmp_path: Path,
    ) -> None:
        dialog = make_dialog(settings_store=store)
        dialog.folder_edit.setText(str(tmp_path / "mien"))  # the image left as proposed
        (tmp_path / "BDSTYLER").mkdir()
        (tmp_path / "BDSTYLER" / "notes.txt").write_text("à moi")  # written to since
        again = make_dialog(settings_store=store)  # which proposes BDSTYLER_2 itself
        again.take_over(dialog)
        discs = tmp_path / "Discs"
        discs.mkdir()
        again.folder_edit.setText(str(discs))
        again.default_folder_button.click()
        assert Path(again.iso_edit.text()) == discs / "BDSTYLER.iso"

    @pytest.mark.usefixtures("sample_media")
    @pytest.mark.parametrize(
        ("folder_on_it", "image_on_it"),
        [(True, True), (True, False), (False, True)],
        ids=["both on it", "the folder on it", "the image on it"],
    )
    def test_what_lay_in_the_folder_of_the_discs_gone_since_is_not_taken_up_again(
        self,
        make_dialog: Callable[..., CompileDialog],
        store: SettingsStore,
        tmp_path: Path,
        folder_on_it: bool,
        image_on_it: bool,
    ) -> None:
        """A drive unplugged may be why the image failed: the outputs stayed on it, while the
        checks said that the disc was proposed elsewhere.
        """
        drive = tmp_path / "usb"
        discs = drive / "discs"
        discs.mkdir(parents=True)
        assert store.set_output_dir(discs) is None
        dialog = make_dialog(settings_store=store, writer=SlowWriter(crash=True))
        folder = (discs if folder_on_it else tmp_path) / "mien"
        image = (discs if image_on_it else tmp_path) / "mien.iso"
        dialog.folder_edit.setText(str(folder))
        dialog.iso_edit.setText(str(image))
        assert dialog.start() and dialog.wait()
        shutil.rmtree(drive)  # unplugged
        again = make_dialog(settings_store=store)
        own_folder, own_image = again.folder_edit.text(), again.iso_edit.text()
        again.take_over(dialog)
        assert again.folder_edit.text() == (own_folder if folder_on_it else str(folder))
        assert again.iso_edit.text() == (own_image if image_on_it else str(image))

    @pytest.mark.usefixtures("sample_media")
    def test_what_lay_on_a_drive_plugged_in_since_then_lost_is_not_taken_up_again(
        self,
        make_dialog: Callable[..., CompileDialog],
        store: SettingsStore,
        tmp_path: Path,
    ) -> None:
        """The dialog opened without the drive: it was there all the same when it compiled."""
        drive = tmp_path / "usb"
        discs = drive / "discs"
        assert store.set_output_dir(discs) is None  # not plugged in yet
        dialog = make_dialog(settings_store=store, writer=SlowWriter(crash=True))
        discs.mkdir(parents=True)  # plugged in, then chosen by hand
        dialog.folder_edit.setText(str(discs / "mien"))
        dialog.iso_edit.setText(str(discs / "mien.iso"))
        assert dialog.start() and dialog.wait()
        shutil.rmtree(drive)  # unplugged
        again = make_dialog(settings_store=store)
        own = again.folder_edit.text(), again.iso_edit.text()
        again.take_over(dialog)
        assert (again.folder_edit.text(), again.iso_edit.text()) == own

    @pytest.mark.usefixtures("sample_media")
    def test_a_folder_typed_while_that_of_the_discs_was_already_gone_is_taken_up_again(
        self,
        make_dialog: Callable[..., CompileDialog],
        store: SettingsStore,
        tmp_path: Path,
    ) -> None:
        discs = tmp_path / "usb" / "discs"
        assert store.set_output_dir(discs) is None  # never there
        dialog = make_dialog(settings_store=store, writer=SlowWriter(crash=True))
        dialog.folder_edit.setText(str(discs / "mien"))
        dialog.iso_edit.setText(str(tmp_path / "mien.iso"))
        assert dialog.start() and dialog.wait()
        shutil.rmtree(tmp_path / "usb", ignore_errors=True)  # what the failed run made
        again = make_dialog(settings_store=store)
        again.take_over(dialog)
        assert again.folder_edit.text() == str(discs / "mien")

    def test_an_image_chosen_elsewhere_stays_where_it_is(
        self,
        make_dialog: Callable[..., CompileDialog],
        store: SettingsStore,
        tmp_path: Path,
    ) -> None:
        discs = tmp_path / "Discs"
        discs.mkdir()
        dialog = make_dialog(settings_store=store)
        dialog.folder_edit.setText(str(discs))
        dialog.iso_edit.setText(str(tmp_path / "mine.iso"))
        dialog.default_folder_button.click()
        assert Path(dialog.folder_edit.text()) == discs / "BDSTYLER"
        assert Path(dialog.iso_edit.text()) == tmp_path / "mine.iso"

    def test_the_star_needs_a_complete_path(
        self, make_dialog: Callable[..., CompileDialog], store: SettingsStore
    ) -> None:
        dialog = make_dialog(settings_store=store)
        dialog.folder_edit.setText("discs")
        assert not dialog.default_folder_button.isEnabled()

    def test_the_star_is_locked_while_it_compiles(
        self, make_dialog: Callable[..., CompileDialog], store: SettingsStore
    ) -> None:
        dialog = make_dialog(writer=SlowWriter(block=True), settings_store=store)
        assert dialog.start()
        assert not dialog.default_folder_button.isEnabled()
        dialog.request_cancel()
        assert dialog.wait()

    def test_without_preferences_there_is_no_star(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        assert not make_dialog().default_folder_button.isVisible()

    def test_a_folder_that_is_not_there_is_said(
        self,
        make_dialog: Callable[..., CompileDialog],
        store: SettingsStore,
        tmp_path: Path,
    ) -> None:
        store.set_output_dir(tmp_path / "gone")
        dialog = make_dialog(settings_store=store)
        assert any(line.startswith("⚠") and "gone" in line for line in checks(dialog))
        assert Path(dialog.folder_edit.text()) == tmp_path / "BDSTYLER"  # the base given
        dialog.default_folder_button.click()  # another one chosen: nothing more to say
        assert not any("gone" in line for line in checks(dialog))

    def test_the_iso_box_is_as_the_person_left_it(
        self, make_dialog: Callable[..., CompileDialog], store: SettingsStore
    ) -> None:
        store.set_compile_iso(False)
        dialog = make_dialog(settings_store=store)
        assert not dialog.iso_check.isChecked()
        dialog.iso_check.click()
        assert dialog.start() and dialog.wait()
        assert store.path is not None and read_settings(store.path).compile_iso is True

    def test_a_box_that_the_person_did_not_touch_is_not_kept(
        self, make_dialog: Callable[..., CompileDialog], store: SettingsStore
    ) -> None:
        dialog = make_dialog(settings_store=store)
        dialog.iso_check.setChecked(False)  # as the program does when no image can be made
        assert dialog.start() and dialog.wait()
        assert store.settings.compile_iso is True
