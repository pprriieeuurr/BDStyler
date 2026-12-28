"""The music of a menu in its properties: chosen, shown with its length, removed, undone."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QFileDialog,
    QGroupBox,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
)

from bdstyler.core import media_import
from bdstyler.core.standard_popup import standard_popup
from bdstyler.encoders.ffprobe import ProbeError
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.properties_panel import PropertiesPanel, _ClipLengthSpin
from bdstyler.models import AudioStreamInfo, MediaInfo, MenuMusic, Project


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> MainWindow:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    scene = win.current_scene()
    assert scene is not None
    scene.clearSelection()  # nothing selected: the panel shows the menu
    qapp.processEvents()
    return win


def music_group(window: MainWindow) -> QGroupBox:
    return next(box for box in window._props.findChildren(QGroupBox) if box.title() == "Musique")


#: The names of the rows of the group of the music.
ROWS = ("Fichier", "Fondu d'entrée", "Fondu de sortie")


def shown(window: MainWindow) -> str:
    """What the group says of the music: the text beside "Fichier"."""
    texts = [label.text() for label in music_group(window).findChildren(QLabel)]
    (text,) = [text for text in texts if text not in ROWS]
    return text


def button(window: MainWindow, text: str) -> QPushButton:
    return next(b for b in music_group(window).findChildren(QPushButton) if b.text() == text)


@pytest.fixture
def choose(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """The file dialog answers ``theme.mp3``, which the analysis finds 3 min 05 long."""
    path = tmp_path / "theme.mp3"
    path.write_bytes(b"mp3")
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", staticmethod(lambda *args, **kwargs: (str(path), ""))
    )
    monkeypatch.setattr(
        media_import,
        "probe_sound",
        lambda found: MediaInfo(path=found, duration_ms=185_300, audio=[AudioStreamInfo(index=0)]),
    )
    return path


def test_a_menu_is_silent_until_a_music_is_chosen(window: MainWindow) -> None:
    assert shown(window) == "Aucune : le menu est silencieux."
    assert not button(window, "Retirer").isEnabled()
    assert button(window, "Choisir…").isEnabled()


def test_choosing_a_file_sets_the_music_with_its_length(window: MainWindow, choose: Path) -> None:
    button(window, "Choisir…").click()
    menu = window.document.project.menus[0]
    assert menu.music == MenuMusic(path=choose, duration_ms=185_300)
    assert shown(window) == "theme.mp3 (3:05)"
    assert button(window, "Retirer").isEnabled()
    assert window.document.undo_stack.count() == 1  # one step, the file and its length together
    assert window.document.undo_stack.undoText() == "Musique du menu"


def test_undo_and_redo_show_the_music_of_the_model(window: MainWindow, choose: Path) -> None:
    button(window, "Choisir…").click()
    stack = window.document.undo_stack
    stack.undo()
    assert window.document.project.menus[0].music is None
    assert shown(window) == "Aucune : le menu est silencieux."
    stack.redo()
    assert shown(window) == "theme.mp3 (3:05)"


def test_removing_the_music_makes_the_menu_silent_again(window: MainWindow, choose: Path) -> None:
    button(window, "Choisir…").click()
    button(window, "Retirer").click()
    assert window.document.project.menus[0].music is None
    assert shown(window) == "Aucune : le menu est silencieux."
    assert not button(window, "Retirer").isEnabled()
    window.document.undo_stack.undo()
    assert shown(window) == "theme.mp3 (3:05)"


def test_a_cancelled_dialog_changes_nothing(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        QFileDialog, "getOpenFileName", staticmethod(lambda *args, **kwargs: ("", ""))
    )
    button(window, "Choisir…").click()
    assert window.document.project.menus[0].music is None
    assert window.document.undo_stack.count() == 0


def test_a_file_without_sound_is_refused_with_its_reason(
    window: MainWindow, choose: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def probe(found: Path) -> MediaInfo:
        raise ProbeError("ffprobe n'a pas pu lire « theme.mp3 »")

    said: list[str] = []
    monkeypatch.setattr(media_import, "probe_sound", probe)
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        staticmethod(lambda parent, title, text: said.append(f"{title} | {text}")),
    )
    button(window, "Choisir…").click()
    assert said == ["Musique du menu | ffprobe n'a pas pu lire « theme.mp3 »"]
    assert window.document.project.menus[0].music is None
    assert window.document.undo_stack.count() == 0


@pytest.mark.parametrize("fails", [False, True])
def test_the_pointer_waits_while_the_file_is_read(
    window: MainWindow, choose: Path, monkeypatch: pytest.MonkeyPatch, fails: bool
) -> None:
    pointers: list[Qt.CursorShape | None] = []

    def waiting() -> Qt.CursorShape | None:
        cursor = QApplication.overrideCursor()
        return None if cursor is None else cursor.shape()

    def probe(found: Path) -> MediaInfo:
        pointers.append(waiting())
        if fails:
            raise ProbeError("illisible")
        return MediaInfo(path=found, duration_ms=1000, audio=[AudioStreamInfo(index=0)])

    monkeypatch.setattr(media_import, "probe_sound", probe)
    monkeypatch.setattr(
        QMessageBox, "warning", staticmethod(lambda *args: pointers.append(waiting()))
    )
    button(window, "Choisir…").click()
    assert pointers == [Qt.CursorShape.WaitCursor] + ([None] if fails else [])
    assert waiting() is None


def test_the_music_of_another_menu_is_its_own(window: MainWindow, choose: Path) -> None:
    button(window, "Choisir…").click()
    other = window.document.project.menus[1]
    window.open_menu(other.id)
    QApplication.processEvents()
    assert shown(window) == "Aucune : le menu est silencieux."
    assert other.music is None


def fade_spins(window: MainWindow) -> list[QDoubleSpinBox]:
    """The fade-in and the fade-out of the group of the music."""
    return music_group(window).findChildren(QDoubleSpinBox)


def length_spin(window: MainWindow) -> QSpinBox:
    (spin,) = window._props.findChildren(_ClipLengthSpin)
    return spin


def shown_rows(window: MainWindow) -> tuple[bool, list[bool]]:
    """Whether the length of the menu is offered, and each fade of its music."""
    props = window._props
    length = length_spin(window).isVisibleTo(props)
    return length, [spin.isVisibleTo(props) for spin in fade_spins(window)]


def typed(spin: QSpinBox | QDoubleSpinBox, text: str) -> None:
    spin.selectAll()
    QTest.keyClicks(spin, text)
    QTest.keyClick(spin, Qt.Key.Key_Return)


class TestALengthAndFades:
    """The length of the clip of a menu that moves and the fades of its music (issue #45)."""

    def test_a_still_menu_offers_neither(self, window: MainWindow) -> None:
        assert shown_rows(window) == (False, [False, False])

    def test_a_music_brings_them_and_its_removal_takes_them_away(
        self, window: MainWindow, choose: Path
    ) -> None:
        button(window, "Choisir…").click()
        assert shown_rows(window) == (True, [True, True])
        assert length_spin(window).text() == "Automatique (≥ 5 min)"
        assert [spin.value() for spin in fade_spins(window)] == [0.0, 0.0]
        button(window, "Retirer").click()
        assert shown_rows(window) == (False, [False, False])
        window.document.undo_stack.undo()
        assert shown_rows(window) == (True, [True, True])

    def test_a_length_is_typed_in_seconds_and_undone(
        self, window: MainWindow, choose: Path
    ) -> None:
        button(window, "Choisir…").click()
        menu = window.document.project.menus[0]
        typed(length_spin(window), "90")
        assert menu.clip_duration_ms == 90_000
        assert window.document.undo_stack.undoText() == "Durée du menu"
        window.document.undo_stack.undo()
        assert menu.clip_duration_ms is None
        assert length_spin(window).value() == 0
        window.document.undo_stack.redo()
        assert length_spin(window).value() == 90

    def test_no_length_shorter_than_5_s_is_offered(self, window: MainWindow, choose: Path) -> None:
        button(window, "Choisir…").click()
        menu = window.document.project.menus[0]
        spin = length_spin(window)
        typed(spin, "3")
        assert (spin.value(), menu.clip_duration_ms) == (5, 5_000)
        spin.stepBy(-1)  # below the shortest: automatic
        assert (spin.value(), menu.clip_duration_ms) == (0, None)
        spin.stepBy(1)
        assert (spin.value(), menu.clip_duration_ms) == (5, 5_000)

    def test_a_length_typed_and_not_entered_is_kept_when_the_menu_changes(
        self, window: MainWindow, choose: Path
    ) -> None:
        button(window, "Choisir…").click()
        menu, other = window.document.project.menus[:2]
        spin = length_spin(window)
        spin.selectAll()
        QTest.keyClicks(spin, "3")  # no Enter, and shorter than any length offered
        window.open_menu(other.id)  # takes the form down
        QApplication.processEvents()
        assert (menu.clip_duration_ms, other.clip_duration_ms) == (5_000, None)
        assert window.document.undo_stack.undoText() == "Durée du menu"

    def test_a_length_being_typed_stays_while_the_panel_is_refreshed(
        self, window: MainWindow, choose: Path
    ) -> None:
        button(window, "Choisir…").click()
        menu = window.document.project.menus[0]
        spin = length_spin(window)
        window.activateWindow()
        spin.setFocus()
        spin.selectAll()
        QTest.keyClicks(spin, "45")
        window._props.refresh()  # anything that changes the project elsewhere
        QTest.keyClick(spin, Qt.Key.Key_Return)
        assert menu.clip_duration_ms == 45_000

    def test_an_arrow_after_typing_steps_from_the_number_typed(
        self, window: MainWindow, choose: Path
    ) -> None:
        button(window, "Choisir…").click()
        menu = window.document.project.menus[0]
        spin = length_spin(window)
        window.activateWindow()
        spin.setFocus()
        spin.selectAll()
        QTest.keyClicks(spin, "45")  # no Enter
        QTest.keyClick(spin, Qt.Key.Key_Up)
        assert (spin.value(), menu.clip_duration_ms) == (50, 50_000)

    def test_an_arrow_back_to_the_entered_length_is_no_change(
        self, window: MainWindow, choose: Path
    ) -> None:
        button(window, "Choisir…").click()
        menu = window.document.project.menus[0]
        spin = length_spin(window)
        window.activateWindow()
        spin.setFocus()
        spin.selectAll()
        QTest.keyClicks(spin, "30")
        QTest.keyClick(spin, Qt.Key.Key_Return)
        window.document.undo_stack.setClean()  # saved: a step after it is not merged into it
        spin.selectAll()
        QTest.keyClicks(spin, "35")  # typed, not entered
        QTest.keyClick(spin, Qt.Key.Key_Down)
        assert (spin.value(), menu.clip_duration_ms) == (30, 30_000)
        assert window.document.undo_stack.isClean()

    def test_the_down_arrow_acts_on_a_number_typed_over_automatic(
        self, window: MainWindow, choose: Path
    ) -> None:
        button(window, "Choisir…").click()
        menu = window.document.project.menus[0]
        spin = length_spin(window)
        window.activateWindow()
        spin.setFocus()
        spin.selectAll()
        QTest.keyClicks(spin, "45")  # typed, not entered, over the automatic length
        QTest.keyClick(spin, Qt.Key.Key_Down)
        assert (spin.value(), menu.clip_duration_ms) == (40, 40_000)

    def test_a_length_left_in_a_menu_that_an_undo_makes_still_is_not_written(
        self, window: MainWindow, choose: Path
    ) -> None:
        button(window, "Choisir…").click()
        menu = window.document.project.menus[0]
        spin = length_spin(window)
        window.activateWindow()
        spin.setFocus()
        spin.selectAll()
        QTest.keyClicks(spin, "45")  # no Enter
        window.document.undo_stack.undo()  # the music goes
        QApplication.processEvents()
        assert menu.music is None and menu.clip_duration_ms is None
        assert window.document.undo_stack.canRedo()
        window.document.undo_stack.redo()  # and can come back
        assert menu.music is not None

    def test_the_fades_are_typed_in_seconds_and_stay_with_another_file(
        self, window: MainWindow, choose: Path
    ) -> None:
        button(window, "Choisir…").click()
        fade_in, fade_out = fade_spins(window)
        fade_in.setValue(1.5)
        fade_out.setValue(3.0)
        menu = window.document.project.menus[0]
        assert menu.music is not None
        assert (menu.music.fade_in_ms, menu.music.fade_out_ms) == (1_500, 3_000)
        assert window.document.undo_stack.undoText() == "Fondu de sortie"
        button(window, "Choisir…").click()  # another file, or the same one again
        assert menu.music is not None
        assert (menu.music.fade_in_ms, menu.music.fade_out_ms) == (1_500, 3_000)
        assert [spin.value() for spin in fade_spins(window)] == [1.5, 3.0]

    def test_a_file_that_says_more_than_the_panel_offers_is_shown_as_it_is(
        self, window: MainWindow
    ) -> None:
        menu = window.document.project.menus[0]
        menu.music = MenuMusic(path=Path("theme.mp3"), fade_in_ms=250)
        menu.clip_duration_ms = 2_000
        window._props.refresh()
        assert length_spin(window).value() == 2
        assert fade_spins(window)[0].value() == pytest.approx(0.2, abs=0.11)
        assert window.document.undo_stack.count() == 0  # shown, not changed

    def test_a_pop_up_menu_has_no_length(self, window: MainWindow) -> None:
        project = window.document.project
        film = project.titles[0]
        film.popup = standard_popup(project, film)
        window.open_menu(film.popup.id)
        QApplication.processEvents()
        assert not window._props.findChildren(_ClipLengthSpin)


class TestTheNameOfTheFile:
    """It is often one long word, which no line can break: the row "File" asked for all of its
    width, the panel scrolled sideways and the ends of its fields were out of view.
    """

    @pytest.fixture
    def shown_at_320(
        self, qapp: QApplication, sample_project: Project
    ) -> Iterator[Callable[[str], tuple[PropertiesPanel, QLabel]]]:
        """Shows the form of a menu, 320 px wide, whose music has the name given: the panel, and
        the label that says that name."""
        doc = ProjectDocument(sample_project)
        menu = sample_project.menus[0]
        panel = PropertiesPanel()

        def show(name: str) -> tuple[PropertiesPanel, QLabel]:
            menu.music = MenuMusic(path=Path("sons") / name, duration_ms=185_300)
            panel.set_context(doc, menu.id, [])
            panel.resize(320, 700)
            panel.show()
            qapp.processEvents()
            labels = panel.findChildren(QLabel)
            (label,) = [label for label in labels if label.text() == f"{name} (3:05)"]
            return panel, label

        yield show
        panel.hide()
        shiboken6.delete(panel)

    @pytest.mark.parametrize(
        "name",
        [
            "Vacances.En.Bretagne.2026.Episode.03.Le.Phare.1080p.BluRay.x265.10bit.DTS.mkv",
            "V" * 90 + ".flac",
        ],
        ids=["with dots", "letters only"],
    )
    def test_a_long_one_wraps_and_the_panel_does_not_scroll_sideways(
        self, shown_at_320: Callable[[str], tuple[PropertiesPanel, QLabel]], name: str
    ) -> None:
        panel, label = shown_at_320(name)
        assert panel.horizontalScrollBar().maximum() == 0
        assert label.height() >= label.heightForWidth(label.width())  # every line of it is there
        assert label.height() >= 2 * label.fontMetrics().height()

    def test_one_that_looks_like_markup_is_shown_as_it_is_written(
        self, shown_at_320: Callable[[str], tuple[PropertiesPanel, QLabel]]
    ) -> None:
        _panel, label = shown_at_320("<i>Theme.flac")  # a name that Linux and macOS accept
        as_written = QLabel("<i>Theme.flac (3:05)")
        as_written.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(False)
        assert label.sizeHint() == as_written.sizeHint()  # "<i>" takes its room: it is shown
