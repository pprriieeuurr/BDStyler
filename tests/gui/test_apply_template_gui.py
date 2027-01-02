"""Applying a template to the open project: the button of the New page, the box that asks and the
one step that it makes (:mod:`bdstyler.gui.restyle_dialog`, :mod:`bdstyler.gui.restyle_ops`).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFontDatabase, QFontMetricsF, QImage, QKeySequence, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QMessageBox

from bdstyler.core import media_import
from bdstyler.core.chapter_menus import ChapterMenuOptions
from bdstyler.core.media_import import Analysis
from bdstyler.core.project_io import project_to_dict
from bdstyler.core.restyle import Restyle, RestyleChoices, restyle, videos_of
from bdstyler.core.slots import video_fields
from bdstyler.core.templates import BLANK, build_template
from bdstyler.gui.chapter_menu_ops import generate_chapter_menu
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.painting import make_font, paint_text, text_shows_whole
from bdstyler.gui.restyle_dialog import ApplyTemplateDialog
from bdstyler.gui.shell.file_view import NEW, FileView
from bdstyler.models import (
    FPS_23_976,
    AudioStreamInfo,
    Background,
    BackgroundKind,
    FontStyle,
    MediaInfo,
    MenuMusic,
    Project,
    Rect,
    Severity,
    SourceChapter,
    TextElement,
    Title,
    VideoStreamInfo,
    validate_project,
)
from bdstyler.models.chapter_pages import pages_of


def conformant(path: Path, chapters: int = 0) -> MediaInfo:
    return MediaInfo(
        path=path,
        container="matroska,webm",
        duration_ms=600_000,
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
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000, language="fre")],
        chapters=[SourceChapter(time_ms=n * 30_000) for n in range(chapters)],
    )


@pytest.fixture(autouse=True)
def fake_ffprobe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(media_import, "probe_media", conformant)


def films(count: int, chapters: int = 0) -> Project:
    project = Project.new("Mes films")
    for number in range(1, count + 1):
        title = Title(name=f"Film {number}")
        project.add_title(title)
        path = Path(f"Film {number}.mkv")
        found = Analysis(path, conformant(path, chapters))
        for field, value in video_fields(project, title, found).items():
            setattr(title, field, value)
        title.name = f"Film {number}"
    main = project.main_menu()
    assert main is not None
    main.elements.append(TextElement(text="Vacances"))
    return project


@pytest.fixture
def window(qapp: QApplication) -> Iterator[MainWindow]:
    made: list[MainWindow] = []

    def build(project: Project) -> MainWindow:
        win = MainWindow(ProjectDocument(project), restore_state=False)
        win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        win.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
        win.resize(1280, 800)
        win.show()
        made.append(win)
        return win

    yield build  # type: ignore[misc]
    for win in made:
        assert win.close()


def new_page(window: MainWindow) -> FileView:
    window.act_new.trigger()
    view = window._backstage
    assert view is not None and window._backstage_open() and view.current_page == NEW
    return view


def choose(view: FileView, key: str) -> None:
    view.gallery.setCurrentRow(view.gallery.values().index(key))


Answer = Callable[[str, Callable[[RestyleChoices], Restyle], list[Title]], RestyleChoices | None]


def accepts(asked: list[str], **changes: object) -> Answer:
    def answer(
        name: str, preview: Callable[[RestyleChoices], Restyle], videos: list[Title]
    ) -> RestyleChoices:
        asked.append(name)
        return RestyleChoices(**changes)  # type: ignore[arg-type]

    return answer


class TestButton:
    def test_it_shows_for_a_project_with_videos(
        self, window: Callable[[Project], MainWindow]
    ) -> None:
        view = new_page(window(films(2)))
        choose(view, "series")
        assert view.apply_button.isVisibleTo(view)
        choose(view, BLANK)
        assert not view.apply_button.isVisibleTo(view)  # the empty project has no place

    def test_it_is_hidden_for_a_blank_project(
        self, window: Callable[[Project], MainWindow]
    ) -> None:
        view = new_page(window(build_template(BLANK)))
        choose(view, "series")
        assert not view.apply_button.isVisibleTo(view)
        assert view.create_button.isEnabled()


class TestApplying:
    def test_cancelling_changes_nothing(self, window: Callable[[Project], MainWindow]) -> None:
        win = window(films(2))
        before = project_to_dict(win.document.project)
        win.ask_apply_template = lambda *_args: None
        view = new_page(win)
        choose(view, "series")
        view.apply_button.click()
        assert win._backstage_open()  # the person can choose another template
        assert project_to_dict(win.document.project) == before
        assert win.document.undo_stack.count() == 0

    def test_it_is_one_step_that_undo_takes_back(
        self, window: Callable[[Project], MainWindow]
    ) -> None:
        project = films(2, chapters=4)
        win = window(project)
        before = project_to_dict(project)
        asked: list[str] = []
        win.ask_apply_template = accepts(asked)
        view = new_page(win)
        choose(view, "movie")
        view.apply_button.click()
        assert len(asked) == 1
        assert not win._backstage_open()
        doc = win.document
        main = doc.project.main_menu()
        assert main is not None
        editor = win.current_view()
        assert editor is not None and editor.menu_scene.menu_id == main.id
        assert sorted(win.open_menu_ids()) == sorted(m.id for m in doc.project.menus)
        assert doc.project.titles[0].name == "Film 1"
        assert [m.name for m in doc.project.menus] == ["Menu principal", "Chapitres"]
        assert doc.undo_stack.count() == 1
        after = project_to_dict(doc.project)
        assert not [i for i in validate_project(doc.project) if i.severity is Severity.ERROR]

        doc.undo_stack.undo()
        assert project_to_dict(doc.project) == before
        assert set(win.open_menu_ids()) <= {m.id for m in doc.project.menus}
        doc.undo_stack.redo()
        assert project_to_dict(doc.project) == after

    def test_undo_opens_one_tab_for_each_chapter_menu(
        self, window: Callable[[Project], MainWindow]
    ) -> None:
        project = films(1, chapters=24)
        film = project.titles[0]
        win = window(project)
        generate_chapter_menu(win.document, film.id, ChapterMenuOptions())
        pages = pages_of(win.document.project, film.id)
        win.ask_apply_template = accepts([])
        win.apply_template("series")
        win.document.undo_stack.undo()
        opened = set(win.open_menu_ids())
        assert pages[0].id in opened and not {page.id for page in pages[1:]} & opened

    def test_chapter_pages_are_made_again(self, window: Callable[[Project], MainWindow]) -> None:
        project = films(1, chapters=8)
        film = project.titles[0]
        win = window(project)
        generate_chapter_menu(win.document, film.id, ChapterMenuOptions())
        old = {page.id for page in pages_of(win.document.project, film.id)}
        before = project_to_dict(win.document.project)
        win.ask_apply_template = accepts([])
        win.apply_template("movie")
        pages = pages_of(win.document.project, film.id)
        assert pages and not old & {page.id for page in pages}
        win.document.undo_stack.undo()
        assert project_to_dict(win.document.project) == before

    def test_the_title_that_is_kept_is_drawn_whole(
        self, window: Callable[[Project], MainWindow]
    ) -> None:
        project = films(1)
        written = "Nos vacances en Bretagne 2025"  # too long for the box of "series" as it is
        template = build_template("series").main_menu()
        assert template is not None
        given = max(e.font.size for e in template.elements if isinstance(e, TextElement))
        main = project.main_menu()
        assert main is not None
        heading = main.elements[-1]
        assert isinstance(heading, TextElement)
        heading.text = written
        win = window(project)
        win.ask_apply_template = accepts([])
        win.apply_template("series")
        menu = win.document.project.main_menu()
        assert menu is not None
        kept = next(e for e in menu.elements if isinstance(e, TextElement) and e.text == written)
        # smaller letters, and nothing of them cut away, on one line or on two with the fonts of
        # the system
        assert kept.font.size < given
        assert cut_away(kept) < FAINT

    def test_empty_places_can_stay(self, window: Callable[[Project], MainWindow]) -> None:
        win = window(films(2))
        win.ask_apply_template = accepts([], remove_empty=False)
        win.apply_template("series")
        assert len(win.document.project.titles) == 6
        keys = win.act_undo.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        assert keys  # the message gives the shortcut of the system: Ctrl+Z, or ⌘Z on a Mac
        assert keys in win.statusBar().currentMessage()
        win.document.undo_stack.undo()
        assert len(win.document.project.titles) == 2


# --------------------------------------------------------------------------- #
# Whether a text is drawn whole
# --------------------------------------------------------------------------- #
@pytest.fixture
def liberation(qapp: QApplication, bundled_fonts: Path) -> Iterator[str]:
    """The family of Liberation Sans, whose letters are the same on every system."""
    fonts = [
        QFontDatabase.addApplicationFont(str(path))
        for path in sorted(bundled_fonts.glob("LiberationSans-*.ttf"))
    ]
    yield QFontDatabase.applicationFontFamilies(fonts[0])[0]
    for font in fonts:
        QFontDatabase.removeApplicationFont(font)


def cut_away(element: TextElement) -> int:
    """How opaque the most opaque pixel that :func:`paint_text` cuts from the letters of a text
    aligned left is (0: none), seen against the same text drawn with no clip at all.
    """
    width, height, margin = element.rect.width, element.rect.height, element.font.size
    pictures = []
    for as_the_disc in (True, False):
        size = width + 2 * margin, height + 6 * margin
        image = QImage(*size, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.translate(margin, margin)
        if as_the_disc:
            paint_text(painter, element)
        else:
            painter.setPen(QColor(Qt.GlobalColor.white))
            painter.setFont(make_font(element.font))
            flags = Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextDontClip
            flags |= Qt.TextFlag.TextForceLeftToRight  # paint_text lays out left to right
            painter.drawText(QRectF(0, 0, width, height), int(flags), element.text)
        painter.end()
        pictures.append(image)
    if pictures[0] == pictures[1]:
        return 0
    drawn, free = (bytes(picture.constBits())[3::4] for picture in pictures)
    return max(abs(one - other) for one, other in zip(drawn, free, strict=True))


#: The opacity below which a pixel that is cut does not show.
FAINT = 160


@pytest.mark.parametrize(
    ("text", "width", "height", "whole"),
    [
        ("VACANCES", 900, 200, True),
        ("VACANCES", 900, 100, True),  # a line higher than the box, its capitals inside it
        ("Égypte gypsy", 900, 100, False),  # the tails of the letters go below the box
        ("Vacances", 200, 400, False),  # a word wider than the box
        ("Vacances à la mer", 500, 150, False),  # the second line is below the box
        ("Vacances à la mer", 500, 300, True),
        ("VACANCES\n\n\n", 900, 130, True),  # empty lines at the end have no letter to cut
        ("ÉTÉ ру", 900, 100, False),  # the tails of the letters of a second alphabet
        ("שלום abc", 900, 200, True),  # written from right to left
    ],
)
def test_a_text_shows_whole_when_none_of_its_letters_are_cut(
    liberation: str, text: str, width: int, height: int, whole: bool
) -> None:
    font = FontStyle(family=liberation, size=100)
    element = TextElement(text=text, font=font, rect=Rect(0, 0, width, height))
    assert text_shows_whole(element) is whole
    assert (cut_away(element) < FAINT) is whole


def test_the_lines_are_where_draw_text_puts_them(liberation: str) -> None:
    """At every size, a text is said whole from the height at which nothing of it is cut, wherever
    the system puts its lines: the leading of Liberation Sans is negative at some sizes, and the
    metrics of Linux and macOS are not whole numbers of pixels.
    """
    for size in range(30, 100):
        element = TextElement(text="HH\nHH", font=FontStyle(family=liberation, size=size))
        low, high = size, 4 * size  # the least height at which nothing of the letters is cut
        while low < high:
            middle = (low + high) // 2
            element.rect = Rect(0, 0, 900, middle)
            if cut_away(element) < FAINT:
                high = middle
            else:
                low = middle + 1
        assert not text_shows_whole(replace(element, rect=Rect(0, 0, 900, low - 1))), size
        assert text_shows_whole(replace(element, rect=Rect(0, 0, 900, low + 1))), size


def test_a_text_too_large_for_a_picture_is_not_said_whole(liberation: str) -> None:
    font = FontStyle(family=liberation, size=100)
    element = TextElement(text="a\n" * 400, font=font, rect=Rect(0, 0, 900, 200))
    assert not text_shows_whole(element)


def test_what_is_said_whole_is_drawn_whole(liberation: str) -> None:
    """Around the widths and heights from which Qt cuts, slanted letters too."""
    text = "Fête à Évry, mai 2026"
    said = set()
    for bold, italic in ((False, False), (True, True)):
        for size in (40, 63, 97):
            font = FontStyle(family=liberation, size=size, bold=bold, italic=italic)
            metrics = QFontMetricsF(make_font(font))
            wide, line = round(metrics.horizontalAdvance(text)), round(metrics.height())
            for width, height in (
                (wide + size // 2, line + 2),
                (wide + 2, line - size // 10),
                (wide, line - size // 4),
                (wide - 2, 2 * line + 2),
                (wide * 2 // 3, 2 * line - size // 4),
            ):
                element = TextElement(text=text, font=font, rect=Rect(0, 0, width, height))
                whole = text_shows_whole(element)
                said.add(whole)
                if whole:
                    assert cut_away(element) < FAINT, (size, italic, width, height)
    assert said == {True, False}


class TestBox:
    def box(self, project: Project, key: str = "series") -> ApplyTemplateDialog:
        template = build_template(key)
        return ApplyTemplateDialog(
            "Modèle", lambda choices: restyle(project, template, choices), videos_of(project)
        )

    def test_the_videos_show_the_place_that_they_take(self, qapp: QApplication) -> None:
        dialog = self.box(films(3))
        rows = [dialog.videos.item(row).text() for row in range(dialog.videos.count())]
        assert rows == ["Film 1 → Épisode 1", "Film 2 → Épisode 2", "Film 3 → Épisode 3"]
        assert not dialog.empty_box.isHidden() and dialog.empty_box.isChecked()
        assert not dialog.heading_box.isHidden() and "Vacances" in dialog.heading_box.text()
        assert dialog.music_box.isHidden()
        dialog.deleteLater()

    def test_the_order_can_be_changed(self, qapp: QApplication) -> None:
        project = films(3)
        first, second, third = (title.id for title in project.titles)
        dialog = self.box(project)
        assert not dialog.up_button.isEnabled() and dialog.down_button.isEnabled()
        dialog.down_button.click()  # Film 1 goes down one place
        assert dialog.videos.currentRow() == 1
        rows = [dialog.videos.item(row).text() for row in range(dialog.videos.count())]
        assert rows == ["Film 2 → Épisode 1", "Film 1 → Épisode 2", "Film 3 → Épisode 3"]
        assert dialog.choices().videos == (second, first, third)
        dialog.up_button.click()
        assert dialog.videos.currentRow() == 0
        assert dialog.choices().videos == (first, second, third)
        dialog.deleteLater()

    def test_the_videos_without_a_place_say_so(self, qapp: QApplication) -> None:
        dialog = self.box(films(2), "movie")
        assert dialog.videos.item(1).text() == "Film 2 → sans bouton"
        assert "sans bouton à elle dans les menus" in dialog.summary.text()
        assert dialog.empty_box.isHidden()
        dialog.deleteLater()

    def test_it_opens_inside_a_small_screen(self, qapp: QApplication) -> None:
        dialog = self.box(films(12), "movie")
        dialog.show()
        qapp.processEvents()
        screen = dialog.screen().availableGeometry()
        assert dialog.height() <= screen.height() and dialog.width() <= screen.width()
        assert dialog.apply_button.isVisibleTo(dialog)
        dialog.close()
        dialog.deleteLater()

    def test_the_empty_titles_of_the_project_show_the_box(self, qapp: QApplication) -> None:
        project = films(2)
        project.add_title(Title(name="Générique"))
        dialog = self.box(project, "movie")  # no place of the template stays empty
        assert not dialog.empty_box.isHidden()
        assert "« Générique »" in dialog.summary.text()
        dialog.empty_box.setChecked(False)
        assert "1 emplacement reste à remplir." in dialog.summary.text()
        dialog.deleteLater()

    def test_moving_to_an_end_keeps_the_focus_on_the_list(self, qapp: QApplication) -> None:
        dialog = self.box(films(2))
        dialog.show()
        dialog.activateWindow()
        dialog.down_button.setFocus()
        dialog.down_button.click()
        assert not dialog.down_button.isEnabled()
        assert dialog.focusWidget() is dialog.videos
        assert dialog.empty_box.isChecked()
        dialog.close()
        dialog.deleteLater()

    def test_a_long_name_leaves_the_place_shown(self, qapp: QApplication) -> None:
        project = films(1)
        project.titles[0].name = "Un film au nom vraiment très long " * 6 + "<b>"
        dialog = self.box(project, "movie")
        dialog.show()
        qapp.processEvents()
        item = dialog.videos.item(0)
        assert dialog.videos.visualItemRect(item).width() <= dialog.videos.viewport().width()
        assert not dialog.videos.horizontalScrollBar().isVisible()
        assert item.text().startswith("Un film") and item.text().endswith("<b> → Film")
        assert "…" in item.text() and "&lt;b&gt;" in item.toolTip()
        full = item.data(Qt.ItemDataRole.AccessibleTextRole)
        assert full == project.titles[0].name + " → Film" and "…" not in full
        shown = len(item.text())
        dialog.resize(dialog.width() + 300, dialog.height())  # more room: the names are cut less
        qapp.processEvents()
        assert len(dialog.videos.item(0).text()) > shown
        dialog.close()
        dialog.deleteLater()

    def test_enter_on_a_move_button_moves_and_does_not_apply(self, qapp: QApplication) -> None:
        dialog = self.box(films(3))
        dialog.show()
        dialog.activateWindow()
        dialog.down_button.setFocus()
        QTest.keyClick(dialog.down_button, Qt.Key.Key_Return)
        assert dialog.isVisible() and dialog.result() == 0
        assert dialog.videos.item(0).text().startswith("Film 2 → ")
        dialog.close()
        dialog.deleteLater()

    @pytest.mark.parametrize(
        ("focus", "outcome"),
        [("cancel", QDialog.DialogCode.Rejected), ("list", QDialog.DialogCode.Accepted)],
    )
    def test_enter_on_cancel_cancels(
        self, qapp: QApplication, focus: str, outcome: QDialog.DialogCode
    ) -> None:
        dialog = self.box(films(2))
        done: list[int] = []
        dialog.finished.connect(done.append)
        dialog.show()
        dialog.activateWindow()
        buttons = dialog.findChild(QDialogButtonBox)
        assert buttons is not None
        cancel = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        target = cancel if focus == "cancel" else dialog.videos
        target.setFocus()
        QTest.keyClick(target, Qt.Key.Key_Return)
        assert done == [outcome] and not dialog.isVisible()
        dialog.deleteLater()

    def test_it_says_what_the_videos_get_and_what_goes(self, qapp: QApplication) -> None:
        project = films(1)  # a video without chapters or pop-up menu
        main = project.main_menu()
        assert main is not None
        main.music = MenuMusic(path=Path("theme.mp3"), duration_ms=30_000)
        main.background = Background(kind=BackgroundKind.VIDEO, video_path=Path("fond.mp4"))
        dialog = self.box(project, "movie")
        said = dialog.summary.text()
        assert "Un menu pop-up (expérimental) est ajouté à : « Film 1 »." in said
        assert "6 chapitres répartis sont ajoutés à « Film 1 », qui n'en avait pas." in said
        assert "Vidéo de fond retirée avec son menu : « Menu principal »." in said
        assert "Musique retirée" not in said  # the music of the main menu is kept
        dialog.music_box.setChecked(False)
        said = dialog.summary.text()
        assert "Musique retirée avec son menu : « Menu principal »." in said
        dialog.deleteLater()

    def test_it_says_how_many_places_get_no_button(self, qapp: QApplication) -> None:
        dialog = self.box(build_template("series"), "travel")  # six places, then four
        said = dialog.summary.text()
        assert "6 emplacements restent à remplir." in said
        assert "Dans ce modèle, 2 de ces emplacements n'ont pas de bouton." in said
        dialog.deleteLater()

    def test_it_says_that_the_only_slot_left_gets_no_button(self, qapp: QApplication) -> None:
        project = films(4)
        project.add_title(Title(name="Making of"))  # a title of its own without a video
        dialog = self.box(project, "travel")  # four places
        dialog.empty_box.setChecked(False)
        said = dialog.summary.text()
        assert "1 emplacement reste à remplir." in said
        assert "Dans ce modèle, cet emplacement n'a pas de bouton." in said
        dialog.deleteLater()

    def test_it_says_that_the_title_will_be_cut(self, qapp: QApplication) -> None:
        project = films(1)
        main = project.main_menu()
        assert main is not None
        heading = main.elements[-1]
        assert isinstance(heading, TextElement)
        heading.text = " ".join(["Vacances"] * 40)  # no size of letters holds it
        dialog = self.box(project)
        assert "il sera coupé" in dialog.summary.text()
        dialog.heading_box.setChecked(False)
        assert "il sera coupé" not in dialog.summary.text()
        dialog.deleteLater()
