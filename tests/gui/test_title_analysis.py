"""Analysis of the videos in the interface: import, new analysis, tree, report."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QApplication, QTreeWidgetItem

from bdstyler.core import media_import
from bdstyler.encoders.ffprobe import ProbeError
from bdstyler.gui import main_window
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    AudioStreamInfo,
    EncodingMode,
    MediaInfo,
    Project,
    SourceChapter,
    VideoStreamInfo,
)
from bdstyler.tasks import OperationCancelled


def conformant(path: Path) -> MediaInfo:
    """What ffprobe would say of a movie already in Blu-ray format."""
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
    tree = window._tree  # internal detail of the window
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
        window._tree.analyzeRequested.emit(film.id)  # like the context menu
        refreshed = window.document.require_title(film.id)
        assert refreshed.media is not None and len(refreshed.audio_tracks) == 1
        assert len(refreshed.chapters) == 2  # the user's ones are kept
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


class TestInTheBackground:
    def test_ffprobe_runs_outside_the_interface_thread(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        in_main_thread: list[bool] = []

        def probe(path: Path) -> MediaInfo:
            in_main_thread.append(threading.current_thread() is threading.main_thread())
            return conformant(path)

        monkeypatch.setattr(media_import, "probe_media", probe)
        window.add_title_paths([Path("a.mkv"), Path("b.mkv")])
        assert in_main_thread == [False, False]
        assert window.document.project.titles[-1].media is not None

    @pytest.mark.parametrize("action", ["add", "choose", "reanalyze"])
    def test_a_stopped_analysis_changes_nothing(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch, action: str
    ) -> None:
        def stopped(parent: object, text: str, task: object) -> object:
            raise OperationCancelled

        monkeypatch.setattr(main_window, "run_task", stopped)
        project = window.document.project
        film = project.titles[0]
        steps, count, source = (
            window.document.undo_stack.count(),
            len(project.titles),
            film.source_path,
        )
        if action == "add":
            window.add_title_paths([Path("a.mkv")])
        elif action == "choose":
            window.choose_video = lambda name: Path("autre.mkv")
            window.choose_title_video(film.id)
        else:
            window.reanalyze_title(film.id)
        assert window.document.undo_stack.count() == steps
        assert len(project.titles) == count and film.source_path == source
        assert window.statusBar().currentMessage() == "Analyse annulée : rien n'a changé."

    def test_dropped_videos_are_analyzed_once_the_drop_is_over(
        self, window: MainWindow, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(media_import, "probe_media", conformant)
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(Path.cwd() / "lâché.mkv"))])
        event = QDropEvent(
            QPointF(10, 10),
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        count = len(window.document.project.titles)
        window.dropEvent(event)
        assert len(window.document.project.titles) == count  # the drop is not over yet
        qapp.processEvents()
        assert window.document.project.titles[-1].name == "lâché"


class TestReport:
    def test_the_report_is_shown_from_the_tree(self, window: MainWindow) -> None:
        shown: list[tuple[str, str]] = []
        window.show_information = lambda title, text: shown.append((title, text))
        film = window.document.project.titles[0]
        window._tree.reportRequested.emit(film.id)
        assert shown[0][0] == "Analyse de « Film »"
        assert shown[0][1].startswith("? non analysé\n\nFichier : films")
        assert "Non analysé" in shown[0][1]

    def test_the_copy_is_judged_at_the_frame_rate_of_the_disc(self, window: MainWindow) -> None:
        shown: list[tuple[str, str]] = []
        window.show_information = lambda title, text: shown.append((title, text))
        project = window.document.project
        film = project.titles[0]
        film.media = conformant(Path("films/film.mkv"))
        film.encoding = EncodingMode.REMUX
        project.disc.frame_rate = FPS_25
        window.document.projectChanged.emit()  # as a change of the disc's settings does
        window.show_title_report(film.id)
        refused = "copie impossible : cadence de 23.976 i/s, celle du disque est de 25 i/s"
        assert refused in shown[0][1]
        assert refused in tree_item(window, film.id).toolTip(0)

    def test_the_report_and_the_tree_say_that_an_ac3_is_encoded_again_for_the_volume(
        self, window: MainWindow
    ) -> None:
        shown: list[tuple[str, str]] = []
        window.show_information = lambda title, text: shown.append((title, text))
        film = window.document.project.titles[0]
        film.media = conformant(Path("films/film.mkv"))
        film.audio_tracks = media_import.audio_tracks_for(film.media)
        again = "ré-encodée pour en régler le volume, avec une petite perte"
        window.show_title_report(film.id)
        assert "copiée telle quelle" in shown[0][1] and again not in shown[0][1]
        assert again not in tree_item(window, film.id).toolTip(0)
        window._set_disc_field("normalize_loudness", True)  # what the Compile dialog does
        window.show_title_report(film.id)
        assert again in shown[1][1] and "copiée telle quelle" not in shown[1][1]
        assert again in tree_item(window, film.id).toolTip(0)  # the tree follows the setting
        window.document.undo_stack.undo()
        assert again not in tree_item(window, film.id).toolTip(0)

    def test_unknown_title_shows_nothing(self, window: MainWindow) -> None:
        window.show_title_report("inconnu")  # must neither crash nor show anything
