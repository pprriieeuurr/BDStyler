"""The "Title" panel: subtitle tracks (SRT files, tracks of the video, at startup)."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.plan import SubtitleSource, compile_project
from bdstyler.core import media_import
from bdstyler.core.video_format import apply_video_format
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import (
    FPS_23_976,
    MediaInfo,
    Project,
    SubtitleStreamInfo,
    Title,
    VideoFormat,
    VideoStreamInfo,
)


@pytest.fixture
def srt(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    return path


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    film = sample_project.titles[0]
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0, codec="h264", width=1920, height=1080, frame_rate=FPS_23_976
        ),
        subtitles=[
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=5, codec="dvd_subtitle", language="ger"),
        ],
    )
    film.subtitle_tracks = media_import.subtitle_tracks_for(film.media)
    return ProjectDocument(sample_project)


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    return doc.project.titles[0]


@pytest.fixture
def panel(doc: ProjectDocument, film: Title) -> TitlePanel:
    widget = TitlePanel()
    doc.titleChanged.connect(widget.on_title_changed)
    widget.set_context(doc, film.id)
    return widget


def cell(panel: TitlePanel, row: int, column: int) -> str:
    item = panel.subtitle_tracks.table.item(row, column)
    assert item is not None
    return item.text()


def options(panel: TitlePanel) -> list[str]:
    combo = panel.default_subtitle_combo
    return [combo.itemText(k) for k in range(combo.count())]


def settle(qapp: QApplication) -> None:
    """Lets the deferred rereading of the table go through."""
    qapp.processEvents()


class TestTable:
    def test_each_track_says_what_it_becomes(self, panel: TitlePanel) -> None:
        assert panel.subtitle_tracks.table.rowCount() == 3
        assert cell(panel, 0, 1) == "#3 · PGS · fre"
        assert [cell(panel, row, 3) for row in range(3)] == ["1 · copiée", "2 · rendue", "—"]
        assert options(panel) == [
            "Aucun sous-titre",
            "Piste 1 (fre)",
            "Piste 2 (eng)",
        ]
        assert panel.default_subtitle_combo.currentText() == "Aucun sous-titre"

    @pytest.mark.parametrize(
        ("video_format", "picture", "expected"),
        [
            (VideoFormat.HD_1080, (1920, 1080), ["1 · copiée", "2 · rendue", "—"]),
            (VideoFormat.HD_1080, (1280, 720), ["ignorée", "1 · rendue", "—"]),
            (VideoFormat.HD_720, (1280, 720), ["1 · copiée", "2 · rendue", "—"]),
            (VideoFormat.HD_720, (1920, 1080), ["ignorée", "1 · rendue", "—"]),
        ],
        ids=["1080-on-1080", "720-on-1080", "720-on-720", "1080-on-720"],
    )
    def test_a_pgs_track_is_copied_only_at_the_picture_size_of_the_disc(
        self,
        doc: ProjectDocument,
        film: Title,
        video_format: VideoFormat,
        picture: tuple[int, int],
        expected: list[str],
    ) -> None:
        assert film.media is not None and film.media.video is not None
        film.media.video = dataclasses.replace(
            film.media.video, width=picture[0], height=picture[1]
        )
        apply_video_format(doc.project, video_format)  # the menus and the rate follow the disc
        widget = TitlePanel()
        widget.set_context(doc, film.id)
        assert [cell(widget, row, 3) for row in range(3)] == expected
        sources = [sub.source for sub in compile_project(doc.project).titles[0].subtitles]
        assert [
            source is SubtitleSource.PGS for source in sources
        ] == [  # the plan reads the same rule
            text.endswith("copiée") for text in expected if text[0].isdigit()
        ]

    def test_a_checked_track_that_cannot_be_burnt_says_so(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.set_subtitle_track_enabled(doc, film.id, 2, True)
        assert cell(panel, 2, 3) == "ignorée"
        assert len(options(panel)) == 3  # still not offered at startup

    def test_unchecking_renumbers(self, panel: TitlePanel, qapp: QApplication) -> None:
        item = panel.subtitle_tracks.table.item(0, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Unchecked)
        settle(qapp)
        assert [cell(panel, row, 3) for row in range(3)] == ["—", "1 · rendue", "—"]

    def test_an_invalid_language_is_refused_in_the_panel(
        self, panel: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        item = panel.subtitle_tracks.table.item(1, 2)
        assert item is not None
        item.setText("anglais")
        settle(qapp)
        assert "trois lettres" in panel.subtitle_tracks.message.text()
        assert film.subtitle_tracks[1].language == "eng" and cell(panel, 1, 2) == "eng"


class TestFiles:
    def test_adding_an_srt_file(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title, srt: Path
    ) -> None:
        panel.choose_subtitle_files = lambda: [srt]
        panel.add_subtitle_button.click()
        assert panel.subtitle_tracks.table.rowCount() == 4
        assert cell(panel, 3, 1) == "Fichier · film.fr.srt"
        assert (cell(panel, 3, 2), cell(panel, 3, 3)) == ("fre", "3 · rendue")
        assert panel.subtitle_tracks.message.text() == "1 fichier de sous-titres ajouté."
        assert panel.remove_subtitle_button.isEnabled()  # the new row is selected
        doc.undo_stack.undo()
        assert panel.subtitle_tracks.table.rowCount() == 3

    def test_the_same_file_is_not_added_twice(
        self, panel: TitlePanel, film: Title, srt: Path
    ) -> None:
        panel.choose_subtitle_files = lambda: [srt]
        panel.add_subtitle_button.click()
        panel.add_subtitle_button.click()
        assert (
            len(film.subtitle_tracks) == 4
            and panel.subtitle_tracks.message.text() == "Déjà dans la liste."
        )

    def test_a_missing_file_is_flagged(self, panel: TitlePanel, tmp_path: Path) -> None:
        panel.choose_subtitle_files = lambda: [tmp_path / "parti.srt"]
        panel.add_subtitle_button.click()
        assert cell(panel, 3, 1) == "Fichier · parti.srt (introuvable)"

    def test_only_files_can_be_removed(self, panel: TitlePanel, film: Title, srt: Path) -> None:
        panel.subtitle_tracks.table.selectRow(0)
        assert not panel.remove_subtitle_button.isEnabled()
        panel.choose_subtitle_files = lambda: [srt]
        panel.add_subtitle_button.click()
        panel.subtitle_tracks.table.selectRow(3)
        panel.remove_subtitle_button.click()
        assert [t.path for t in film.subtitle_tracks] == [None, None, None]

    def test_moving_a_file_before_the_video_tracks(
        self, panel: TitlePanel, film: Title, srt: Path
    ) -> None:
        panel.choose_subtitle_files = lambda: [srt]
        panel.add_subtitle_button.click()
        for _ in range(3):
            panel.subtitle_tracks.up_button.click()
        assert film.subtitle_tracks[0].path == srt
        assert cell(panel, 0, 3) == "1 · rendue" and not panel.subtitle_tracks.up_button.isEnabled()


class TestAtStart:
    def test_choosing_the_track_shown_at_start(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        combo = panel.default_subtitle_combo
        combo.setCurrentIndex(2)
        combo.activated.emit(2)
        assert [t.default for t in film.subtitle_tracks] == [False, True, False]
        assert compile_project(doc.project).titles[0].default_subtitle == 2
        assert panel.default_subtitle_combo.currentText().startswith("Piste 2")
        doc.undo_stack.undo()
        assert not any(t.default for t in film.subtitle_tracks)

    def test_unchecking_the_start_track_resets_the_choice(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.set_default_subtitle(doc, film.id, 0)
        assert panel.default_subtitle_combo.currentText().startswith("Piste 1")
        ops.set_subtitle_track_enabled(doc, film.id, 0, False)
        assert panel.default_subtitle_combo.currentText() == "Aucun sous-titre"
        assert not film.subtitle_tracks[0].default
