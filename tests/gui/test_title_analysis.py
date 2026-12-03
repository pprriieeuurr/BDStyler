"""Analyse des vidéos dans l'interface : import, nouvelle analyse, arbre, rapport."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QTreeWidgetItem

from bdstyler.core import media_import
from bdstyler.encoders.ffprobe import ProbeError
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import (
    FPS_23_976,
    AudioStreamInfo,
    MediaInfo,
    Project,
    SourceChapter,
    VideoStreamInfo,
)


def conformant(path: Path) -> MediaInfo:
    """Ce que ffprobe dirait d'un film déjà au format Blu-ray."""
    return MediaInfo(
        path=path,
        container="matroska,webm",
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0,
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_23_976,
            pixel_format="yuv420p",
        ),
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000, language="fre")],
        chapters=[SourceChapter(time_ms=0, title="Début"), SourceChapter(time_ms=60_000)],
    )


def unreadable(path: Path) -> MediaInfo:
    raise ProbeError(f"ffprobe n'a pas pu lire « {path.name} »")


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> MainWindow:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.show_information = lambda title, text: pytest.fail(f"{title}: {text}")
    return win


def tree_item(window: MainWindow, title_id: str) -> QTreeWidgetItem:
    tree = window._tree  # détail interne de la fenêtre
    titles_root = tree.topLevelItem(0)
    assert titles_root is not None
    for row in range(titles_root.childCount()):
        child = titles_root.child(row)
        if child.data(0, Qt.ItemDataRole.UserRole) == ("title", title_id):
            return child
    raise AssertionError(f"titre {title_id} absent de l'arbre")


class TestImport:
    def test_added_videos_are_analyzed(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(media_import, "probe_media", conformant)
        window.add_title_paths([Path("nouveau.mkv")])
        title = window.document.project.titles[-1]
        assert title.media is not None and title.name == "nouveau"
        assert [t.stream_index for t in title.audio_tracks] == [1]
        assert [c.name for c in title.chapters] == ["Début", "Chapitre 2"]
        assert window.statusBar().currentMessage() == "1 titre ajouté — 1 conforme"
        item = tree_item(window, title.id)
        assert item.text(0).startswith("✓ nouveau")
        assert "Vidéo : H.264 High@4.1" in item.toolTip(0)

    def test_a_failed_analysis_still_adds_the_title(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(media_import, "probe_media", unreadable)
        window.add_title_paths([Path("abime.mkv")])
        title = window.document.project.titles[-1]
        assert title.media is None and title.audio_tracks == []
        message = window.statusBar().currentMessage()
        assert "1 non analysé" in message and "abime.mkv" in message
        assert tree_item(window, title.id).text(0).startswith("? abime")

    def test_import_of_several_files_is_one_undo_step(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(media_import, "probe_media", conformant)
        count = len(window.document.project.titles)
        window.add_title_paths([Path("a.mkv"), Path("b.mkv")])
        assert len(window.document.project.titles) == count + 2
        window.document.undo_stack.undo()
        assert len(window.document.project.titles) == count


class TestReanalysis:
    def test_reanalysis_fills_the_title_in_one_undo_step(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = window.document.project.titles[0]
        assert film.media is None and tree_item(window, film.id).text(0).startswith("? ")
        monkeypatch.setattr(media_import, "probe_media", conformant)
        window._tree.analyzeRequested.emit(film.id)  # comme le menu contextuel
        refreshed = window.document.require_title(film.id)
        assert refreshed.media is not None and len(refreshed.audio_tracks) == 1
        assert len(refreshed.chapters) == 2  # ceux de l'utilisateur sont gardés
        assert tree_item(window, film.id).text(0).startswith("✓ Film")
        assert "analysé : ✓ conforme" in window.statusBar().currentMessage()
        window.document.undo_stack.undo()
        assert window.document.require_title(film.id).media is None
        assert window.document.require_title(film.id).audio_tracks == []

    def test_a_failed_reanalysis_is_reported_and_changes_nothing(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        errors: list[tuple[str, str]] = []
        window.report_error = lambda title, text: errors.append((title, text))
        monkeypatch.setattr(media_import, "probe_media", unreadable)
        steps = window.document.undo_stack.count()
        window.reanalyze_title(window.document.project.titles[0].id)
        assert errors == [("Analyse impossible", "ffprobe n'a pas pu lire « demo.mkv »")]
        assert window.document.undo_stack.count() == steps


class TestReport:
    def test_the_report_is_shown_from_the_tree(self, window: MainWindow) -> None:
        shown: list[tuple[str, str]] = []
        window.show_information = lambda title, text: shown.append((title, text))
        film = window.document.project.titles[0]
        window._tree.reportRequested.emit(film.id)
        assert shown[0][0] == "Analyse de « Film »"
        assert shown[0][1].startswith("? non analysé\n\nFichier : films")
        assert "Non analysé" in shown[0][1]

    def test_unknown_title_shows_nothing(self, window: MainWindow) -> None:
        window.show_title_report("inconnu")  # ne doit ni planter ni afficher quoi que ce soit
