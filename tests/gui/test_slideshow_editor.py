"""The editor of the photos of a slideshow in the "Title" panel: the list and its thumbnails, the
order, the times, the transition, the fit and the music, each change one undo step; what the panel
keeps for a slideshow, and the commands of the window that make one or give one up.
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent, QImage, QKeyEvent, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QMessageBox

from bdstyler import i18n
from bdstyler.core import media_import
from bdstyler.core.settings import SettingsStore
from bdstyler.core.slots import is_slot
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.pending_entry import enter_typed_field
from bdstyler.gui.photo_thumbnails import Thumbnail, read_thumbnail
from bdstyler.gui.shell.project_menu import fill_context_menu
from bdstyler.gui.slideshow_editor import SlideshowEditor, long_enough
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import (
    FitMode,
    Project,
    Slide,
    Slideshow,
    SlideTransition,
    Title,
)
from bdstyler.tasks import ToolError

from .test_accessible_names import unnamed

Pump = Callable[..., None]
MakeEditor = Callable[[str], SlideshowEditor]

#: The four quarters of a test photo, from the top left.
_COLORS = {"red": "#d00000", "green": "#00b000", "blue": "#0000d0", "white": "#ffffff"}


def picture(path: Path, orientation: int = 1) -> Path:
    """A 64×32 JPEG of four quarters (red and green over blue and white), which says that the
    camera was held as ``orientation`` (Exif).
    """
    image = QImage(64, 32, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    for number, color in enumerate(_COLORS.values()):
        painter.fillRect(32 * (number % 2), 16 * (number // 2), 32, 16, QColor(color))
    painter.end()
    assert image.save(str(path), "JPG", 95)
    if orientation != 1:
        tiff = (
            b"II*\x00"
            + struct.pack("<IH", 8, 1)
            + struct.pack("<HHIHH", 0x0112, 3, 1, orientation, 0)
            + struct.pack("<I", 0)
        )
        payload = b"Exif\x00\x00" + tiff
        jpeg = path.read_bytes()
        segment = b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload
        path.write_bytes(jpeg[:2] + segment + jpeg[2:])
    return path


def corners(image: QImage) -> tuple[str, ...]:
    """The colors near the four corners of ``image``, from the top left."""

    def nearest(x: int, y: int) -> str:
        seen = QColor(image.pixel(x, y))

        def distance(name: str) -> int:
            color = QColor(_COLORS[name])
            return (
                abs(color.red() - seen.red())
                + abs(color.green() - seen.green())
                + abs(color.blue() - seen.blue())
            )

        return min(_COLORS, key=distance)

    width, height = image.width(), image.height()
    return tuple(
        nearest(x, y) for y in (height // 8, height * 7 // 8) for x in (width // 8, width * 7 // 8)
    )


def photos(folder: Path, *names: str) -> list[Path]:
    return [picture(folder / name) for name in names]


def show_of(doc: ProjectDocument, title_id: str) -> Slideshow:
    show = doc.require_title(title_id).slideshow
    assert show is not None
    return show


def names(doc: ProjectDocument, title_id: str) -> list[str]:
    return [slide.path.name for slide in show_of(doc, title_id).slides]


def times(doc: ProjectDocument, title_id: str) -> list[int]:
    return [slide.duration_ms for slide in show_of(doc, title_id).slides]


def choose(combo: object, value: object) -> None:
    """Chooses ``value`` in a list, as a click does."""
    index = next(row for row in range(combo.count()) if combo.value_at(row) == value)  # type: ignore[attr-defined]
    combo.setCurrentIndex(index)  # type: ignore[attr-defined]
    combo.activated.emit(index)  # type: ignore[attr-defined]


def one_step(doc: ProjectDocument, change: Callable[[], object], text: str) -> None:
    """``change`` is one step of the history, named ``text``."""
    before = doc.undo_stack.count()
    change()
    assert doc.undo_stack.count() == before + 1
    assert doc.undo_stack.undoText() == text


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    return ProjectDocument(sample_project)


@pytest.fixture
def make_editor(qapp: QApplication, doc: ProjectDocument) -> Iterator[MakeEditor]:
    made: list[SlideshowEditor] = []

    def build(title_id: str) -> SlideshowEditor:
        editor = SlideshowEditor()
        editor.set_context(doc, title_id)
        editor.resize(320, 700)
        editor.show()
        editor.activateWindow()
        qapp.processEvents()
        made.append(editor)
        return editor

    yield build
    for editor in made:
        editor.hide()
        shiboken6.delete(editor)


@pytest.fixture
def show_title(doc: ProjectDocument, tmp_path: Path) -> str:
    return ops.add_slideshow(doc, photos(tmp_path, "0.jpg", "1.jpg", "2.jpg"), "Vacances")


# --------------------------------------------------------------------------- #
# Thumbnails
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("orientation", "seen"),
    [
        (1, ("red", "green", "blue", "white")),
        (2, ("green", "red", "white", "blue")),
        (3, ("white", "blue", "green", "red")),
        (4, ("blue", "white", "red", "green")),
        (5, ("red", "blue", "green", "white")),
        (6, ("blue", "red", "white", "green")),
        (7, ("white", "green", "blue", "red")),
        (8, ("green", "white", "red", "blue")),
    ],
)
def test_a_thumbnail_is_turned_as_the_camera_was_held(
    qapp: QApplication, tmp_path: Path, orientation: int, seen: tuple[str, ...]
) -> None:
    found = read_thumbnail(picture(tmp_path / "photo.jpg", orientation), QSize(64, 64))
    assert found.image is not None and not found.missing
    assert (found.image.width() < found.image.height()) is (orientation > 4)
    assert corners(found.image) == seen


def test_a_photo_that_is_gone_or_unreadable_has_no_thumbnail(
    qapp: QApplication, tmp_path: Path
) -> None:
    box = QSize(64, 64)
    assert read_thumbnail(tmp_path / "gone.jpg", box) == Thumbnail(missing=True)
    (tmp_path / "broken.jpg").write_bytes(b"not a picture")
    assert read_thumbnail(tmp_path / "broken.jpg", box) == Thumbnail(unreadable=True)


def test_the_list_shows_the_photos_and_reads_those_on_screen(
    make_editor: MakeEditor, doc: ProjectDocument, tmp_path: Path, pump: Pump
) -> None:
    paths = photos(tmp_path, *[f"{number:02}.jpg" for number in range(30)])
    (tmp_path / "broken.jpg").write_bytes(b"not a picture")
    title_id = ops.add_slideshow(doc, [*paths, tmp_path / "broken.jpg", tmp_path / "gone.jpg"])
    editor = make_editor(title_id)
    assert editor.photos.count() == 32
    assert editor.photos.item(0).text() == "1. 00.jpg\n5 s"
    pump(lambda: editor.thumbnails.get(paths[0]) is not None and not editor.thumbnails.is_busy())
    assert editor.thumbnails.get(paths[-1]) is None  # not on screen: not read
    editor.photos.scrollToBottom()
    broken, last = editor.photos.item(30), editor.photos.item(31)
    pump(lambda: "introuvable" in last.text() and "illisible" in broken.text())
    assert last.text() == "32. gone.jpg\n5 s · introuvable"
    assert broken.text() == "31. broken.jpg\n5 s · illisible"
    pump(lambda: editor.thumbnails.get(paths[-1]) is not None)


# --------------------------------------------------------------------------- #
# Changes
# --------------------------------------------------------------------------- #
def test_each_change_is_one_step(
    make_editor: MakeEditor,
    doc: ProjectDocument,
    show_title: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = show_of(doc, show_title)
    steps = doc.undo_stack.count()
    editor = make_editor(show_title)
    assert editor.photos.selected_rows() == [0]

    editor.photos.select_rows([1])
    one_step(doc, lambda: editor.duration_spin.setValue(8.0), "Durée des photos")
    assert times(doc, show_title) == [5000, 8000, 5000]
    assert editor.photos.selected_rows() == [1]
    one_step(doc, editor.apply_all_button.click, "Durée de toutes les photos")
    assert times(doc, show_title) == [8000, 8000, 8000]
    assert not editor.apply_all_button.isEnabled()

    one_step(
        doc,
        lambda: choose(editor.transition_combo, SlideTransition.CUT),
        "Transition du diaporama",
    )
    assert show_of(doc, show_title).transition is SlideTransition.CUT
    assert not editor.fade_spin.isVisibleTo(editor)
    choose(editor.transition_combo, SlideTransition.FADE)
    assert editor.fade_spin.isVisibleTo(editor)
    one_step(doc, lambda: editor.fade_spin.setValue(5.0), "Durée du fondu du diaporama")
    assert show_of(doc, show_title).transition_ms == 5000
    assert times(doc, show_title) == [10_000, 10_000, 10_000]  # two fades of 5 s
    assert "allongées" in editor.message_label.text()
    one_step(doc, lambda: choose(editor.fit_combo, FitMode.COVER), "Ajustement des photos")
    assert show_of(doc, show_title).fit is FitMode.COVER

    editor.photos.select_rows([0])
    one_step(doc, editor.remove_button.click, "Retirer des photos")
    assert names(doc, show_title) == ["1.jpg", "2.jpg"]
    assert editor.photos.selected_rows() == [0]
    editor.choose_photos = lambda: photos(tmp_path, "10.jpg", "9.jpg")
    one_step(doc, editor.add_button.click, "Ajouter des photos")
    assert names(doc, show_title) == ["1.jpg", "2.jpg", "9.jpg", "10.jpg"]
    assert editor.photos.selected_rows() == [2, 3]
    assert times(doc, show_title) == [10_000] * 4  # as the others

    one_step(doc, editor.up_button.click, "Déplacer des photos")
    assert names(doc, show_title) == ["1.jpg", "9.jpg", "10.jpg", "2.jpg"]
    assert editor.photos.selected_rows() == [1, 2]
    editor.down_button.click()
    assert names(doc, show_title) == ["1.jpg", "2.jpg", "9.jpg", "10.jpg"]
    assert not editor.down_button.isEnabled()
    one_step(doc, lambda: editor.photos.moveRequested.emit([3], 0), "Déplacer des photos")
    assert names(doc, show_title) == ["10.jpg", "1.jpg", "2.jpg", "9.jpg"]
    before = doc.undo_stack.count()
    editor.photos.moveRequested.emit([0], 1)  # where it is: nothing to do
    assert doc.undo_stack.count() == before

    monkeypatch.setattr(media_import, "menu_music", lambda path: None)
    music = tmp_path / "music.mp3"
    music.write_bytes(b"music")
    editor.choose_music = lambda: music
    one_step(doc, editor.music_button.click, "Choisir la musique du diaporama")
    assert show_of(doc, show_title).music == music
    assert editor.music_label.text() == "music.mp3"
    one_step(doc, editor.remove_music_button.click, "Retirer la musique du diaporama")
    assert show_of(doc, show_title).music is None

    while doc.undo_stack.index() > steps:
        doc.undo_stack.undo()
    assert show_of(doc, show_title) == original
    editor.refresh()  # as the panel does at each change of the title
    assert editor.photos.count() == 3


def test_music_without_sound_is_refused(
    make_editor: MakeEditor,
    doc: ProjectDocument,
    show_title: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(path: Path) -> None:
        raise ToolError(f"« {path.name} » ne contient aucune piste audio.")

    monkeypatch.setattr(media_import, "menu_music", refuse)
    editor = make_editor(show_title)
    editor.choose_music = lambda: Path("film.mkv")
    before = doc.undo_stack.count()
    editor.music_button.click()
    assert doc.undo_stack.count() == before and show_of(doc, show_title).music is None
    assert "aucune piste audio" in editor.message_label.text()


def test_the_keys_of_the_list_move_and_remove_photos(
    make_editor: MakeEditor, doc: ProjectDocument, show_title: str
) -> None:
    editor = make_editor(show_title)
    editor.photos.setFocus()
    QTest.keyClick(editor.photos, Qt.Key.Key_Down, Qt.KeyboardModifier.ControlModifier)
    assert names(doc, show_title) == ["1.jpg", "0.jpg", "2.jpg"]
    assert editor.photos.selected_rows() == [1]
    QTest.keyClick(editor.photos, Qt.Key.Key_Delete)
    assert names(doc, show_title) == ["1.jpg", "2.jpg"]
    # Delete and Ctrl+A are also shortcuts of the window: the list takes them
    for key, modifier in (
        (Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier),
        (Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier),
    ):
        event = QKeyEvent(QEvent.Type.ShortcutOverride, key, modifier)
        event.ignore()
        QApplication.sendEvent(editor.photos, event)
        assert event.isAccepted()


def test_pictures_dropped_on_the_list_are_added_there(
    make_editor: MakeEditor, doc: ProjectDocument, show_title: str, tmp_path: Path
) -> None:
    editor = make_editor(show_title)
    dropped = photos(tmp_path, "b.jpg", "a.jpg")
    (tmp_path / "notes.txt").write_text("no picture", encoding="utf-8")
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path)) for path in [*dropped, tmp_path / "notes.txt"]])
    left, no_key = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    entered = QDragEnterEvent(QPoint(10, 4), Qt.DropAction.CopyAction, mime, left, no_key)
    editor.photos.dragEnterEvent(entered)
    assert entered.isAccepted()
    event = QDropEvent(QPointF(10, 4), Qt.DropAction.CopyAction, mime, left, no_key)
    one_step(doc, lambda: editor.photos.dropEvent(event), "Ajouter des photos")
    assert names(doc, show_title) == ["a.jpg", "b.jpg", "0.jpg", "1.jpg", "2.jpg"]

    text = QMimeData()
    text.setUrls([QUrl.fromLocalFile(str(tmp_path / "notes.txt"))])
    entered = QDragEnterEvent(QPoint(10, 4), Qt.DropAction.CopyAction, text, left, no_key)
    editor.photos.dragEnterEvent(entered)
    assert not entered.isAccepted()


def test_long_enough_lengthens_only_the_photos_too_short() -> None:
    show = Slideshow(
        slides=[
            Slide(path=Path("a.jpg"), duration_ms=3000),
            Slide(path=Path("b.jpg"), duration_ms=9000),
        ]
    )
    assert long_enough(show) == (show, 0)
    new, count = long_enough(
        Slideshow(slides=list(show.slides), transition_ms=4000)  # two fades of 4 s
    )
    assert count == 1 and [slide.duration_ms for slide in new.slides] == [8000, 9000]
    assert new.slides[1] is show.slides[1]


# --------------------------------------------------------------------------- #
# Typed times
# --------------------------------------------------------------------------- #
def test_a_time_typed_is_never_written_to_other_photos(
    make_editor: MakeEditor, doc: ProjectDocument, show_title: str, tmp_path: Path
) -> None:
    other = ops.add_slideshow(doc, photos(tmp_path, "x.jpg", "y.jpg"), "Autre")
    editor = make_editor(show_title)
    spin = editor.duration_spin
    spin.setFocus()
    spin.selectAll()
    QTest.keyClicks(spin, "12")
    editor.set_context(doc, other)  # same times: the text typed must not go there
    editor.photos.setFocus()
    QApplication.processEvents()
    assert times(doc, other) == [5000, 5000] and times(doc, show_title) == [5000] * 3


def test_a_time_typed_is_entered_when_the_project_is_saved(
    qapp: QApplication, doc: ProjectDocument, show_title: str
) -> None:
    panel = TitlePanel()
    panel.set_context(doc, show_title)
    panel.show()
    panel.activateWindow()
    spin = panel.slideshow.duration_spin
    spin.setFocus()
    qapp.processEvents()
    spin.selectAll()
    QTest.keyClicks(spin, "7")
    enter_typed_field(panel)
    assert times(doc, show_title) == [7000, 5000, 5000]
    assert spin.hasFocus()


def test_times_that_differ_are_blank_until_one_is_given(
    make_editor: MakeEditor, doc: ProjectDocument, show_title: str
) -> None:
    editor = make_editor(show_title)
    editor.photos.select_rows([0])
    editor.duration_spin.setValue(6.0)
    editor.photos.select_rows([0, 1])
    spin = editor.duration_spin
    assert spin.text() == "" and spin.lineEdit().placeholderText() == "(plusieurs)"
    assert not editor.apply_all_button.isEnabled()
    one_step(doc, spin.stepUp, "Durée des photos")  # each from its own time
    assert times(doc, show_title) == [6500, 5500, 5000]
    spin.setFocus()
    spin.selectAll()
    QTest.keyClicks(spin, "5")
    one_step(doc, lambda: QTest.keyClick(spin, Qt.Key.Key_Return), "Durée des photos")
    assert times(doc, show_title) == [5000, 5000, 5000]
    assert spin.text() == spin.textFromValue(5.0) + spin.suffix()  # "5,0 s" or "5.0 s"


# --------------------------------------------------------------------------- #
# The panel and the chapter editor
# --------------------------------------------------------------------------- #
def video_only(panel: TitlePanel) -> list[object]:
    chapters = panel.chapters
    return [
        panel.analyze_button,
        panel.encoding_combo,
        panel.unchecked_check,
        panel.deinterlace_combo,
        panel.audio_section,
        chapters.time_input,
        chapters.add_button,
        chapters.remove_button,
        chapters.automatic,
    ]


def test_the_panel_shows_what_a_slideshow_has(
    qapp: QApplication, doc: ProjectDocument, show_title: str
) -> None:
    film = doc.project.titles[0]
    panel = TitlePanel()
    panel.set_context(doc, film.id)
    panel.resize(320, 700)
    panel.show()
    assert all(widget.isVisibleTo(panel) for widget in video_only(panel))  # type: ignore[attr-defined]
    assert not panel.slideshow_section.isVisibleTo(panel)

    panel.set_context(doc, show_title)
    assert panel.slideshow_section.isVisibleTo(panel)
    assert panel.slideshow_section.box.title() == "Photos (3)"
    assert not any(widget.isVisibleTo(panel) for widget in video_only(panel))  # type: ignore[attr-defined]
    assert panel.video_button.text() == "Remplacer par une vidéo…"
    assert not panel.photos_button.isVisibleTo(panel)
    assert unnamed(panel) == []
    time_item, name_item = panel.chapters.table.item(1, 0), panel.chapters.table.item(1, 1)
    assert not time_item.flags() & Qt.ItemFlag.ItemIsEditable  # the instant of its photo
    assert name_item.flags() & Qt.ItemFlag.ItemIsEditable

    panel.set_context(doc, film.id)
    assert all(widget.isVisibleTo(panel) for widget in video_only(panel))  # type: ignore[attr-defined]


def test_the_names_of_the_photos_widen_those_of_a_video_only_beside_photos(
    qapp: QApplication, doc: ProjectDocument, show_title: str
) -> None:
    panel = TitlePanel()
    (fade,) = (
        label for label in panel.slideshow.findChildren(QLabel) if label.text() == "Durée du fondu"
    )
    (analysis,) = (label for label in panel.findChildren(QLabel) if label.text() == "Analyse")
    fade.setText("Dauer der Überblendung zwischen zwei Fotos")  # some languages are long
    video, photos = doc.project.titles[0].id, show_title
    panel.set_context(doc, video)
    of_a_video = analysis.minimumWidth()
    panel.set_context(doc, photos)
    assert analysis.minimumWidth() == fade.minimumWidth() > of_a_video  # lined up with them
    panel.set_context(doc, video)
    assert analysis.minimumWidth() == of_a_video
    panel.set_context(doc, photos)
    panel.setStyleSheet("QLabel { padding: 0px; }")  # as a change of theme applies the style again
    panel.set_context(doc, video)
    assert analysis.minimumWidth() == of_a_video


def test_a_title_without_a_video_offers_photos(qapp: QApplication, doc: ProjectDocument) -> None:
    slot = Title(name="Libre")
    doc.project.add_title(slot)
    panel = TitlePanel()
    asked: list[str] = []
    panel.choosePhotosRequested.connect(asked.append)
    panel.set_context(doc, slot.id)
    assert panel.photos_button.isVisibleTo(panel)
    panel.photos_button.click()
    assert asked == [slot.id]
    panel.set_context(doc, doc.project.titles[0].id)
    assert not panel.photos_button.isVisibleTo(panel)


# --------------------------------------------------------------------------- #
# The window
# --------------------------------------------------------------------------- #
@pytest.fixture
def window(qapp: QApplication, sample_project: Project, tmp_path: Path) -> MainWindow:
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    window = MainWindow(ProjectDocument(sample_project), restore_state=False, settings=store)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    qapp.processEvents()
    return window


def test_the_command_makes_a_slideshow_sorted_by_name(window: MainWindow, tmp_path: Path) -> None:
    asked: list[str] = []

    def chosen(heading: str) -> list[Path]:
        asked.append(heading)
        return photos(tmp_path, "IMG_10.jpg", "IMG_2.jpg")

    window.choose_photos = chosen
    doc = window.document
    one_step(doc, window.act_add_slideshow.trigger, "Ajouter un diaporama")
    title = doc.project.titles[-1]
    assert names(doc, title.id) == ["IMG_2.jpg", "IMG_10.jpg"]
    assert asked == ["Ajouter un diaporama"]
    assert window._title_panel.title_id == title.id
    assert "diaporama de 2 photos" in window.statusBar().currentMessage()
    window.choose_photos = lambda heading: []
    count = doc.undo_stack.count()
    window.act_add_slideshow.trigger()
    assert doc.undo_stack.count() == count


def test_a_title_without_a_video_takes_photos(window: MainWindow, tmp_path: Path) -> None:
    doc = window.document
    slot = Title(name="Libre")
    doc.project.add_title(slot)
    window.choose_photos = lambda heading: photos(tmp_path, "a.jpg", "b.jpg")
    one_step(doc, lambda: window.choose_title_photos(slot.id), "Choisir des photos")
    title = doc.require_title(slot.id)
    assert title.name == "Libre" and names(doc, slot.id) == ["a.jpg", "b.jpg"]
    doc.undo_stack.undo()
    assert is_slot(doc.require_title(slot.id))


def test_a_video_replaces_a_slideshow_only_once_confirmed(
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    doc = window.document
    title_id = ops.add_slideshow(doc, photos(tmp_path, "a.jpg", "b.jpg"), "Été")
    asked: list[str] = []

    def question(*args: object) -> QMessageBox.StandardButton:
        asked.append(str(args[2]))
        assert args[4] == QMessageBox.StandardButton.No  # Enter keeps the photos
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", question)
    window.choose_video = lambda name: pytest.fail("a video asked for")
    before = doc.undo_stack.count()
    window.choose_title_video(title_id)
    assert doc.undo_stack.count() == before and show_of(doc, title_id).slides
    assert "2 photos" in asked[0] and "Annuler" in asked[0]

    window.confirm_replace_slideshow = lambda title: True
    chosen: list[str] = []
    window.choose_video = lambda name: chosen.append(name)  # given up in the file dialog
    window.choose_title_video(title_id)
    assert chosen == ["Été"] and show_of(doc, title_id).slides
    assert doc.undo_stack.count() == before


def test_the_menus_offer_a_slideshow(window: MainWindow) -> None:
    def entries(kind: str, identifier: str) -> list[str]:
        menu = QMenu()
        fill_context_menu(menu, window._navigation, window.document, kind, identifier)
        return [action.text() for action in menu.actions()]

    for kind in ("titles", ""):
        assert "Ajouter un diaporama…" in entries(kind, "")
    slot = Title(name="Libre")
    window.document.project.add_title(slot)
    assert "Choisir des photos…" in entries("title", slot.id)
    assert "Choisir des photos…" not in entries("title", window.document.project.titles[0].id)
    asked: list[str] = []
    window.choose_photos = lambda heading: asked.append(heading) or []
    window._navigation.addSlideshowRequested.emit()
    window._navigation.choosePhotosRequested.emit(slot.id)
    window._title_panel.choosePhotosRequested.emit(slot.id)  # its button under the video's
    assert asked == ["Ajouter un diaporama", "Photos de « Libre »", "Photos de « Libre »"]


@pytest.mark.parametrize("language_name", i18n.available_languages())
def test_the_photos_fit_the_narrowest_window(
    qapp: QApplication,
    sample_project: Project,
    language: None,
    language_name: str,
    wider_font: None,
    tmp_path: Path,
) -> None:
    assert i18n.install(language_name) == language_name
    document = ProjectDocument(sample_project)
    long_name = "Une photo au nom vraiment très long des vacances à la mer 2026 (retouchée).jpg"
    title_id = ops.add_slideshow(document, photos(tmp_path, long_name, "1.jpg"))
    ops.set_slideshow(document, title_id, _with_music(document, title_id, tmp_path))
    window = MainWindow(document, restore_state=False)
    window.resize(window.minimumSizeHint().width(), 800)
    window.show()
    qapp.processEvents()
    window.show_title(title_id)
    window._format_pane.show_page("title")
    qapp.processEvents()
    panel = window._title_panel
    assert panel.verticalScrollBar().isVisible()  # which takes some of its width
    assert panel.horizontalScrollBar().maximum() == 0
    assert panel.slideshow.photos.horizontalScrollBar().maximum() == 0


def _with_music(doc: ProjectDocument, title_id: str, folder: Path) -> Slideshow:
    show = show_of(doc, title_id)
    music = folder / "Une musique au nom également très long pour le menu.mp3"
    return Slideshow(slides=list(show.slides), music=music)
