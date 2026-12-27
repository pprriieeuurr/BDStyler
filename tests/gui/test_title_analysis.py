"""Analysis of the videos in the interface: import, new analysis, list of the side panel,
report."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, QRect, Qt, QUrl
from PySide6.QtGui import QDropEvent, QFontMetrics, QImage, QPainter
from PySide6.QtWidgets import QApplication, QListWidgetItem, QStyleOptionViewItem

from bdstyler.core import media_import
from bdstyler.encoders.ffprobe import ProbeError
from bdstyler.gui import main_window
from bdstyler.gui.design.tokens import current
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell import sidebar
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
from bdstyler.tasks import BackendUnavailableError, OperationCancelled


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


def title_item(window: MainWindow, title_id: str) -> QListWidgetItem:
    """The row of a title in the list of the side panel."""
    videos = window._tree.video_list  # internal detail of the window
    row = videos.row_of(title_id)
    assert row >= 0, f"titre {title_id} absent de la liste"
    item = videos.item(row)
    assert item.data(Qt.ItemDataRole.UserRole) == title_id
    return item


def state_of(window: MainWindow, title_id: str) -> str:
    """The state of the analysis of a title that its row shows: ✓, ↻, ⚠, ✗, ? or ○ (painted as a
    colored dot before the name).
    """
    return str(title_item(window, title_id).data(sidebar._SYMBOL))


def painted_states(window: MainWindow, title_id: str) -> set[str]:
    """The states whose color the row of a title is painted with: ✓ green, ↻ amber, ✗ red (the
    amber of a forced copy, ⚠, is the one of ↻: the shape tells them apart, as the next test does).
    """
    videos = window._tree.video_list
    option = QStyleOptionViewItem()
    option.font = videos.font()
    option.fontMetrics = QFontMetrics(videos.font())
    option.rect = QRect(0, 0, 300, 28)
    image = QImage(300, 28, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.black)
    painter = QPainter(image)
    index = videos.indexFromItem(title_item(window, title_id))
    videos.itemDelegate().paint(painter, option, index)
    painter.end()
    colors = current()
    states = {colors.success: "✓", colors.warning: "↻", colors.danger: "✗"}
    painted = {image.pixelColor(x, y).name() for x in range(300) for y in range(28)}
    return {states[color] for color in painted if color in states}


def test_the_states_differ_by_their_shape_too(qapp: QApplication) -> None:
    """Not by their color alone, which some do not tell apart."""

    def shape(symbol: str) -> frozenset[tuple[int, int]]:
        image = QImage(20, 20, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.fillPath(sidebar._state_mark(symbol, QPointF(10, 10)), Qt.GlobalColor.white)
        painter.end()
        return frozenset(
            (x, y) for x in range(20) for y in range(20) if image.pixelColor(x, y).alpha() > 127
        )

    shapes = [shape(symbol) for symbol in "✓↻⚠✗?"]
    assert len(set(shapes)) == 5 and all((10, 10) in pixels for pixels in shapes)
    assert shape("○") == shape("✓")  # a slot keeps the disc: its row says it has no video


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
        item = title_item(window, title.id)
        assert item.text() == "nouveau" and state_of(window, title.id) == "✓"
        assert painted_states(window, title.id) == {"✓"}
        assert item.data(sidebar._DETAIL) == "1:00:00 · 2 chapitres"
        assert "Vidéo : H.264 High@4.1" in item.toolTip()

    def test_a_failed_analysis_still_adds_the_title(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(media_import, "probe_media", unreadable)
        window.add_title_paths([Path("abime.mkv")])
        title = window.document.project.titles[-1]
        assert title.media is None and title.audio_tracks == []
        message = window.statusBar().currentMessage()
        assert "1 non analysé" in message and "abime.mkv" in message
        assert title_item(window, title.id).text() == "abime"
        assert state_of(window, title.id) == "?" and painted_states(window, title.id) == set()

    def test_import_of_several_files_is_one_undo_step(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(media_import, "probe_media", conformant)
        count = len(window.document.project.titles)
        window.add_title_paths([Path("a.mkv"), Path("b.mkv")])
        assert len(window.document.project.titles) == count + 2
        window.document.undo_stack.undo()
        assert len(window.document.project.titles) == count


def no_ffprobe(path: Path) -> MediaInfo:
    raise BackendUnavailableError("« ffprobe » est introuvable.")


class TestWithoutFfprobe:
    def test_the_preferences_are_offered_once_and_the_titles_added(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(media_import, "probe_media", no_ffprobe)
        offered: list[str] = []
        opened: list[bool] = []
        window.ask_open_preferences = lambda text: offered.append(text) is None
        monkeypatch.setattr(window, "edit_preferences", lambda: opened.append(True))
        count = len(window.document.project.titles)
        window.add_title_paths([Path("a.mkv"), Path("b.mkv")])
        assert len(window.document.project.titles) == count + 2
        assert offered == ["« ffprobe » est introuvable."] and opened == [True]
        assert "2 non analysés" in window.statusBar().currentMessage()

    def test_a_reanalysis_offers_them_too(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(media_import, "probe_media", no_ffprobe)
        offered: list[str] = []
        window.ask_open_preferences = lambda text: offered.append(text) is not None
        steps = window.document.undo_stack.count()
        window.reanalyze_title(window.document.project.titles[0].id)
        assert offered == ["« ffprobe » est introuvable."]
        assert window.document.undo_stack.count() == steps


class TestReanalysis:
    def test_reanalysis_fills_the_title_in_one_undo_step(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = window.document.project.titles[0]
        assert film.media is None and state_of(window, film.id) == "?"
        monkeypatch.setattr(media_import, "probe_media", conformant)
        window._tree.analyzeRequested.emit(film.id)  # like the context menu
        refreshed = window.document.require_title(film.id)
        assert refreshed.media is not None and len(refreshed.audio_tracks) == 1
        assert len(refreshed.chapters) == 2  # the user's ones are kept
        assert title_item(window, film.id).text() == "Film"
        assert state_of(window, film.id) == "✓" and painted_states(window, film.id) == {"✓"}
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
    def test_the_report_is_shown_from_the_list(self, window: MainWindow) -> None:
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
        assert refused in title_item(window, film.id).toolTip()

    def test_the_report_and_the_list_say_that_an_ac3_is_encoded_again_for_the_volume(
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
        assert again not in title_item(window, film.id).toolTip()
        window._set_disc_field("normalize_loudness", True)  # what the Compile dialog does
        window.show_title_report(film.id)
        assert again in shown[1][1] and "copiée telle quelle" not in shown[1][1]
        assert again in title_item(window, film.id).toolTip()  # the list follows the setting
        window.document.undo_stack.undo()
        assert again not in title_item(window, film.id).toolTip()

    def test_unknown_title_shows_nothing(self, window: MainWindow) -> None:
        window.show_title_report("inconnu")  # must neither crash nor show anything
