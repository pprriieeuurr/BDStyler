"""The "Force the copy" check box of the "Title" panel (issue #30): when it can be ticked, what a
click does to the title, its undo, and the project file that keeps it.

The plan and the writer behind it are tested where they are (``tests/bdmv``,
``tests/integration/test_video_copy_forced.py``).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from bdstyler.core import media_import
from bdstyler.core.project_io import load_project, save_project
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import (
    FPS_23_976,
    FPS_50,
    EncodingMode,
    FrameRate,
    MediaInfo,
    Project,
    Title,
    VideoFormat,
    VideoStreamInfo,
)

MakePanel = Callable[..., TitlePanel]
ChooseEncoding = Callable[[TitlePanel, EncodingMode], None]


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    return doc.project.titles[0]


def analyse(
    title: Title, *, width: int = 1920, height: int = 1080, rate: FrameRate = FPS_23_976
) -> Title:
    """``title`` with the analysis of an H.264 video of that size and rate (the sample project's
    disc is 1080p at 23.976 images a second), asked to be copied.
    """
    title.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0, codec="h264", profile="High", level="4.1", width=width, height=height,
            frame_rate=rate, average_frame_rate=rate, pixel_format="yuv420p",
        ),
    )  # fmt: skip
    title.encoding = EncodingMode.REMUX
    return title


class TestWhenItCanBeTicked:
    @pytest.mark.parametrize(
        ("mode", "enabled"),
        [
            (EncodingMode.AUTO, False),
            (EncodingMode.TRANSCODE, False),
            (EncodingMode.REMUX, True),
        ],
    )
    def test_only_a_title_that_is_copied_can_be_forced(
        self, make_panel: MakePanel, film: Title, mode: EncodingMode, enabled: bool
    ) -> None:
        film.encoding = mode
        assert make_panel().unchecked_check.isEnabled() is enabled

    def test_it_is_off_for_a_new_title(self, make_panel: MakePanel, film: Title) -> None:
        assert not film.copy_unchecked
        assert not make_panel().unchecked_check.isChecked()

    def test_it_can_be_ticked_as_soon_as_the_copy_is_chosen(
        self, make_panel: MakePanel, film: Title, choose_encoding: ChooseEncoding
    ) -> None:
        """What the user does: opens the list "Video", picks the copy, then ticks the box, in the
        panel that was showing the title all along (nothing reloads it between the two clicks).
        """
        panel = make_panel()
        assert not panel.unchecked_check.isEnabled()
        choose_encoding(panel, EncodingMode.REMUX)
        assert film.encoding is EncodingMode.REMUX
        assert panel.unchecked_check.isEnabled()
        panel.unchecked_check.click()
        assert film.copy_unchecked

    def test_it_is_greyed_again_when_the_copy_is_given_up(
        self, make_panel: MakePanel, film: Title, choose_encoding: ChooseEncoding
    ) -> None:
        film.encoding = EncodingMode.REMUX
        panel = make_panel()
        assert panel.unchecked_check.isEnabled()
        choose_encoding(panel, EncodingMode.TRANSCODE)
        assert not panel.unchecked_check.isEnabled()
        choose_encoding(panel, EncodingMode.REMUX)
        assert panel.unchecked_check.isEnabled()


class TestWhatAClickDoes:
    def test_it_forces_the_copy_of_the_title_and_one_undo_gives_it_back(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        film.encoding = EncodingMode.REMUX
        panel = make_panel()
        panel.unchecked_check.click()
        assert film.copy_unchecked and panel.unchecked_check.isChecked()
        doc.undo_stack.undo()
        assert not film.copy_unchecked and not panel.unchecked_check.isChecked()
        doc.undo_stack.redo()
        assert film.copy_unchecked and panel.unchecked_check.isChecked()
        panel.unchecked_check.click()
        assert not film.copy_unchecked

    def test_each_title_shows_its_own_choice(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        other = doc.project.titles[1]
        film.encoding = other.encoding = EncodingMode.REMUX
        film.copy_unchecked = True
        panel = make_panel()
        assert panel.unchecked_check.isChecked()
        panel.set_context(doc, other.id)
        assert not panel.unchecked_check.isChecked()


class TestWhatTheTitleSaysOfIt:
    """The line "Analysis" of the panel follows the box, as the lists of titles do."""

    def test_the_line_of_the_panel_says_the_copy_is_forced_as_soon_as_the_box_is_ticked(
        self, make_panel: MakePanel, film: Title
    ) -> None:
        analyse(film)
        panel = make_panel()
        assert panel.status_label.text().startswith("✓ conforme")
        panel.unchecked_check.click()
        assert panel.status_label.text().startswith("⚠ copie forcée")
        panel.unchecked_check.click()
        assert panel.status_label.text().startswith("✓ conforme")

    def test_it_is_not_said_of_a_video_that_is_no_longer_copied(
        self, make_panel: MakePanel, film: Title, choose_encoding: ChooseEncoding
    ) -> None:
        analyse(film).copy_unchecked = True
        panel = make_panel()
        assert panel.status_label.text().startswith("⚠ copie forcée")
        choose_encoding(panel, EncodingMode.AUTO)
        assert "forcée" not in panel.status_label.text()
        choose_encoding(panel, EncodingMode.REMUX)
        assert panel.status_label.text().startswith("⚠ copie forcée")

    def test_the_undo_of_the_click_gives_the_line_back_too(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        analyse(film)
        panel = make_panel()
        panel.unchecked_check.click()
        doc.undo_stack.undo()
        assert panel.status_label.text().startswith("✓ conforme")

    def test_a_disc_that_cannot_take_the_video_makes_the_copy_an_error(
        self, make_panel: MakePanel, film: Title
    ) -> None:
        """A video of 720p at 50 images a second, on the disc of the project (1080p at 23.976):
        the compilation would stop, the line of the panel says so before it is tried.
        """
        analyse(film, width=1280, height=720, rate=FPS_50)
        panel = make_panel()
        panel.unchecked_check.click()
        assert panel.status_label.text().startswith("✗ copie forcée impossible")
        panel.unchecked_check.click()
        assert "impossible" not in panel.status_label.text()  # encoded, as the report says

    def test_the_box_tells_that_the_compilation_stops_when_the_copy_cannot_be_made(
        self, make_panel: MakePanel, film: Title, choose_encoding: ChooseEncoding
    ) -> None:
        film.encoding = EncodingMode.REMUX
        panel = make_panel()
        stops = "la compilation s'arrête et dit pourquoi"
        assert stops in panel.unchecked_check.toolTip()
        choose_encoding(panel, EncodingMode.AUTO)  # greyed: the tooltip says when it opens
        assert stops in panel.unchecked_check.toolTip()
        assert "Disponible quand la vidéo est copiée" in panel.unchecked_check.toolTip()

    def test_the_box_tells_what_a_video_that_starts_on_an_i_picture_becomes(
        self, make_panel: MakePanel, film: Title, choose_encoding: ChooseEncoding
    ) -> None:
        """Issue #33: the first picture becomes an IDR picture, without encoding anything again."""
        film.encoding = EncodingMode.REMUX
        panel = make_panel()
        starts = "image I qui n'est pas une image IDR"
        assert starts in panel.unchecked_check.toolTip()
        assert "sans ré-encodage" in panel.unchecked_check.toolTip()
        choose_encoding(panel, EncodingMode.AUTO)
        assert starts in panel.unchecked_check.toolTip()


def project_of_a_forced_copy(project: Project) -> Title:
    film = analyse(project.titles[0])
    film.copy_unchecked = True
    return film


def forced_720p50(project: Project) -> Title:
    """The film as a 1280×720 video at 50 pictures a second whose copy is forced, on the sample
    project's 1080 disc at 23.976 (issue #30): the disc cannot take it.
    """
    film = analyse(project.titles[0], width=1280, height=720, rate=FPS_50)
    film.copy_unchecked = True
    return film


class TestTheListsOfTitles:
    """The tree of the classic window and the list of the modern one tell the same."""

    def test_the_tree_of_the_project_marks_a_forced_copy_and_a_copy_that_is_impossible(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        project_of_a_forced_copy(sample_project)
        window = MainWindow(ProjectDocument(sample_project), restore_state=False)
        window.show()
        qapp.processEvents()
        titles = window._tree.topLevelItem(0)
        assert titles.child(0).text(0).startswith("⚠ Film")
        assert "copie forcée" in titles.child(0).toolTip(0)
        # the same film on a disc that does not take it
        analyse(sample_project.titles[0], width=1280, height=720, rate=FPS_50)
        window.document.projectChanged.emit()
        titles = window._tree.topLevelItem(0)
        assert titles.child(0).text(0).startswith("✗ Film")
        assert "copie forcée impossible" in titles.child(0).toolTip(0)

    def test_the_list_of_the_modern_window_does_the_same(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        project_of_a_forced_copy(sample_project)
        window = ModernWindow(ProjectDocument(sample_project), restore_state=False)
        window.show()
        qapp.processEvents()
        videos = window._navigation.video_list
        symbol, detail = Qt.ItemDataRole.UserRole + 3, Qt.ItemDataRole.UserRole + 2
        assert "copie forcée" in videos.item(0).toolTip()
        assert "impossible" not in videos.item(0).toolTip()
        assert videos.item(0).data(symbol) == "⚠"
        assert str(videos.item(0).data(detail)).startswith("copie forcée ·")
        analyse(sample_project.titles[0], width=1280, height=720, rate=FPS_50)
        window.document.projectChanged.emit()
        assert "copie forcée impossible" in videos.item(0).toolTip()
        assert videos.item(0).data(symbol) == "✗"  # the disc is the project's: it cannot take it
        assert str(videos.item(0).data(detail)).startswith("copie forcée impossible ·")


class TestTheMessagesOfTheClassicWindow:
    """What the window says after an analysis and in the report of a title is what the lists say:
    the disc is the project's, so a forced copy that it cannot take is a ✗ there too.
    """

    def test_the_report_of_the_analysis_starts_with_the_status_of_the_disc(
        self, qapp: QApplication, sample_project: Project
    ) -> None:
        film = forced_720p50(sample_project)
        window = MainWindow(ProjectDocument(sample_project), restore_state=False)
        told: list[str] = []
        window.show_information = lambda title, text: told.append(text)
        window.show_title_report(film.id)
        (report,) = told
        assert report.startswith("✗ copie forcée impossible\n\n")
        assert "il faut un disque 720p à 50 i/s" in report
        # the same film on the disc that takes it
        sample_project.disc.video_format = VideoFormat.HD_720
        sample_project.disc.frame_rate = FPS_50
        window.show_title_report(film.id)
        assert told[1].startswith("⚠ copie forcée\n\n")

    def test_the_message_after_a_new_analysis_says_it_too(
        self, qapp: QApplication, sample_project: Project, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = forced_720p50(sample_project)
        analysed = film.media
        assert analysed is not None
        monkeypatch.setattr(media_import, "probe_media", lambda path: analysed)
        window = MainWindow(ProjectDocument(sample_project), restore_state=False)
        window.reanalyze_title(film.id)
        assert "analysé : ✗ copie forcée impossible" in window.statusBar().currentMessage()

    def test_the_message_after_a_video_is_chosen_says_it_too(
        self, qapp: QApplication, sample_project: Project, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = forced_720p50(sample_project)
        analysed = film.media
        assert analysed is not None
        monkeypatch.setattr(media_import, "probe_media", lambda path: analysed)
        window = MainWindow(ProjectDocument(sample_project), restore_state=False)
        window.choose_video = lambda name: Path("autre.mkv")
        window.choose_title_video(film.id)
        assert "autre.mkv — ✗ copie forcée impossible" in window.statusBar().currentMessage()


class TestInTheProjectFile:
    def test_the_choice_is_kept_by_the_file(
        self, film: Title, doc: ProjectDocument, tmp_path: Path
    ) -> None:
        film.encoding = EncodingMode.REMUX
        film.copy_unchecked = True
        path = tmp_path / "forced.bdstyler"
        save_project(doc.project, path)
        reloaded = load_project(path)
        assert reloaded.titles[0].encoding is EncodingMode.REMUX
        assert reloaded.titles[0].copy_unchecked is True
        assert reloaded.titles[1].copy_unchecked is False
