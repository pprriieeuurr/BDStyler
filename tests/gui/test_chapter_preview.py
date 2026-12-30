"""The picture in the chapter editor: what moves it, what it adds to the chapters, what it does
when there is no picture.

The panels are the real ones (``TitlePanel`` holds the editor); the extraction is the fake of
``conftest.py`` unless a test asks for ffmpeg. The widget itself (steps, debounce, stale
pictures): ``test_frame_preview.py``.
"""

from __future__ import annotations

import dataclasses
import shutil
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QStyle, QStyleOptionComboBox

from bdstyler import i18n
from bdstyler.core.chapters import MAX_TIMECODE_MS
from bdstyler.core.frames import FrameSource, extract_frame, frame_source, frame_time_ms
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui import frame_loader
from bdstyler.gui.chapter_editor import ChapterEditor
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.frame_preview import PREVIEW_WIDTH, FramePreview, PreviewState
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.i18n import SOURCE_LANGUAGE, tr
from bdstyler.models import (
    Chapter,
    Deinterlace,
    EncodingMode,
    Project,
    ScanType,
    SourceChapter,
    Title,
)
from bdstyler.tasks import ToolError

if TYPE_CHECKING:
    from conftest import FakeFrames

Pump = Callable[..., None]
AnalysedTitle = Callable[..., Title]
MakePanel = Callable[..., TitlePanel]
ChooseEncoding = Callable[[TitlePanel, EncodingMode], None]
ChooseDeinterlace = Callable[[TitlePanel, Deinterlace], None]
Pictured = Callable[..., None]
Shows = Callable[[FramePreview, int], bool]

#: A selected chapter is shown at its own instant, between two pictures of a 23.976 pictures a
#: second video (on a video whose picture starts late, the grid would show the next picture).
SECOND_CHAPTER = 20_000


@pytest.fixture
def film(analysed_title: AnalysedTitle) -> Title:
    """A minute of video, analysed, its file there, with a chapter at 0 and one at 20 s."""
    title = analysed_title()
    title.chapters = [
        Chapter(time_ms=0, name="Début"),
        Chapter(time_ms=SECOND_CHAPTER, name="Milieu"),
    ]
    return title


@pytest.fixture
def doc(qapp: QApplication, film: Title) -> ProjectDocument:
    project = Project.new("Démo")
    project.add_title(film)
    return ProjectDocument(project)


def chapter_times(title: Title) -> list[int]:
    return [chapter.time_ms for chapter in title.chapters]


def selected_rows(panel: TitlePanel) -> list[int]:
    return sorted({index.row() for index in panel.chapters.table.selectedIndexes()})


def click_row(editor: ChapterEditor, row: int) -> None:
    """A mouse click on the first cell of ``row`` of the table of ``editor``."""
    item = editor.table.item(row, 0)
    assert item is not None
    QTest.mouseClick(
        editor.table.viewport(),
        Qt.MouseButton.LeftButton,
        pos=editor.table.visualItemRect(item).center(),
    )


def shows_bytes(preview: FramePreview, expected: bytes) -> bool:
    """Whether the picture on show has these RGBA bytes."""
    image = preview.current_image()
    return image is not None and bytes(image.constBits()) == expected


def the_source(title: Title) -> FrameSource:
    source = frame_source(title)
    assert isinstance(source, FrameSource)
    return source


# --------------------------------------------------------------------------- #
# When the picture is asked for, and where it goes
# --------------------------------------------------------------------------- #
class TestMoving:
    def test_a_shown_panel_shows_the_start(
        self, make_panel: MakePanel, fake_frames: FakeFrames, pump: Pump, shows: Shows
    ) -> None:
        preview = make_panel().chapters.preview
        pump(lambda: shows(preview, 0))
        assert fake_frames.times == [0]
        assert shows(preview, 0)

    def test_a_hidden_panel_asks_for_nothing_and_shown_asks_for_where_it_is(
        self, make_panel: MakePanel, fake_frames: FakeFrames, pump: Pump, shows: Shows
    ) -> None:
        panel = make_panel(shown=False)
        preview = panel.chapters.preview
        panel.chapters.table.selectRow(1)  # moves the instant, but nobody sees a picture
        QTest.qWait(30)
        assert fake_frames.calls == []
        panel.show()
        pump(lambda: shows(preview, SECOND_CHAPTER))
        assert fake_frames.times == [SECOND_CHAPTER]

    def test_selecting_one_row_goes_to_its_chapter(
        self, make_panel: MakePanel, pump: Pump, shows: Shows
    ) -> None:
        panel = make_panel()
        preview = panel.chapters.preview
        pump(lambda: shows(preview, 0))
        panel.chapters.table.selectRow(1)
        assert preview.time_ms == SECOND_CHAPTER
        assert preview.slider.selected_chapter == SECOND_CHAPTER  # the mark is the chapter's own
        pump(lambda: shows(preview, SECOND_CHAPTER))

    def test_clicking_the_selected_row_again_goes_back_to_its_chapter(
        self, make_panel: MakePanel
    ) -> None:
        """A click on the row that is selected changes no selection: the preview follows it all
        the same, or the only way back to a chapter after looking elsewhere is another row.
        """
        editor = make_panel().chapters
        click_row(editor, 1)
        assert editor.preview.time_ms == SECOND_CHAPTER
        editor.preview.seek(5_005)  # looking elsewhere in the video
        click_row(editor, 1)
        assert editor.preview.time_ms == SECOND_CHAPTER
        assert editor.preview.slider.selected_chapter == SECOND_CHAPTER
        click_row(editor, 0)
        assert editor.preview.time_ms == 0

    @pytest.mark.parametrize("how", ["click", "shift+tab"])
    def test_a_time_typed_that_moves_rows_shows_the_chapter_of_the_row_gone_to(
        self, how: str, make_panel: MakePanel, film: Title
    ) -> None:
        """A time typed in a cell is taken in as the cell is left, before the table shows the new
        order: the picture goes to the chapter of the row gone to, not to the one that took it.
        """
        film.chapters.append(Chapter(time_ms=40_000, name="Fin"))
        editor = make_panel().chapters
        typed_row, new_time, gone_to = (1, "00:00:50.000", 2)
        if how == "shift+tab":  # from the time of "Fin" back to the name of "Milieu"
            typed_row, new_time, gone_to = (2, "00:00:10.000", 1)
        click_row(editor, gone_to)
        shown = editor.preview.time_ms
        click_row(editor, typed_row)
        table = editor.table
        table.setFocus()
        table.editItem(table.item(typed_row, 0))
        line = table.indexWidget(table.model().index(typed_row, 0))
        assert isinstance(line, QLineEdit)
        line.selectAll()
        QTest.keyClicks(line, new_time)

        if how == "click":
            click_row(editor, gone_to)
        else:
            QTest.keyClick(line, Qt.Key.Key_Backtab)

        assert editor.preview.time_ms == shown
        QApplication.processEvents()  # the table shows the new order
        assert editor.preview.time_ms == shown

    def test_a_click_that_leaves_two_rows_selected_leaves_the_instant(
        self, make_panel: MakePanel
    ) -> None:
        # not a real click with Shift: QTest leaves the modifier set for the tests that follow
        panel = make_panel()
        panel.chapters.preview.seek(5_005)
        panel.chapters.table.selectAll()
        panel.chapters.table.cellClicked.emit(1, 0)
        assert selected_rows(panel) == [0, 1]
        assert panel.chapters.preview.time_ms == 5_005

    def test_selecting_two_rows_leaves_it_where_it_is(self, make_panel: MakePanel) -> None:
        panel = make_panel()
        preview = panel.chapters.preview
        preview.seek(5_005)
        panel.chapters.table.selectAll()
        assert preview.time_ms == 5_005
        assert preview.slider.selected_chapter is None

    def test_a_typed_timecode_goes_there_and_text_that_is_not_one_does_not(
        self, make_panel: MakePanel
    ) -> None:
        panel = make_panel()
        preview, typed = panel.chapters.preview, panel.chapters.time_input
        typed.setText("00:00:30.000")
        assert preview.time_ms == 30_030
        for text in ("00:00:", "abc", "", "99:99:99", "-3"):
            typed.setText(text)
            assert preview.time_ms == 30_030, text
        assert typed.text() == "-3"  # the field is the user's: nothing writes over it

    def test_a_timecode_past_the_end_stops_at_the_last_picture(self, make_panel: MakePanel) -> None:
        panel = make_panel()
        panel.chapters.time_input.setText("01:30:00.000")
        assert panel.chapters.preview.time_ms == 59_934  # a minute of 23.976: 1438 pictures

    def test_the_instant_is_not_moved_by_what_only_refreshes_the_panel(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        choose_deinterlace: ChooseDeinterlace,
    ) -> None:
        panel = make_panel()
        preview = panel.chapters.preview
        panel.chapters.table.selectRow(1)
        preview.seek(5_005)
        encoding = panel.encoding_combo
        remux = next(
            i for i in range(encoding.count()) if encoding.value_at(i) is EncodingMode.REMUX
        )
        reanalysed = dataclasses.replace(film.media) if film.media is not None else None

        def new_analysis() -> None:
            film.media = reanalysed
            doc.titleChanged.emit(film.id)

        for refresh in (
            panel.refresh,
            lambda: panel.on_title_changed(film.id),
            lambda: encoding.activated.emit(remux),
            lambda: choose_deinterlace(panel, Deinterlace.ON),  # another picture, the same instant
            new_analysis,
        ):
            refresh()
            assert preview.time_ms == 5_005
            assert selected_rows(panel) == [1]

    def test_a_time_typed_in_a_cell_shows_the_new_start_and_a_name_leaves_the_instant(
        self, make_panel: MakePanel, film: Title, qapp: QApplication
    ) -> None:
        panel = make_panel()
        editor, preview = panel.chapters, panel.chapters.preview
        preview.seek(5_005)
        name_cell = editor.table.item(1, 1)
        assert name_cell is not None
        name_cell.setText("Acte 2")
        QTest.qWait(10)  # the table is read again at the next turn of the event loop
        assert film.chapters[1].name == "Acte 2" and preview.time_ms == 5_005
        time_cell = editor.table.item(1, 0)  # a new item: the table was rebuilt
        assert time_cell is not None
        time_cell.setText("00:00:30.000")
        QTest.qWait(10)
        assert chapter_times(film) == [0, 30_000]
        assert preview.time_ms == 30_000  # the chapter's new start, as it is

    def test_another_title_has_no_row_selected(
        self, make_panel: MakePanel, doc: ProjectDocument
    ) -> None:
        bonus = Title(name="Bonus", chapters=[Chapter(time_ms=0), Chapter(time_ms=5_000)])
        doc.project.add_title(bonus)
        panel = make_panel()
        panel.chapters.table.selectRow(1)
        assert panel.chapters.move_button.isEnabled()
        panel.set_context(doc, bonus.id)
        assert selected_rows(panel) == []
        assert not panel.chapters.move_button.isEnabled()
        assert not panel.chapters.remove_button.isEnabled()


# --------------------------------------------------------------------------- #
# Chapters put where the picture is
# --------------------------------------------------------------------------- #
class TestPlacing:
    def test_add_here_adds_a_chapter_at_the_picture_shown(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        editor = make_panel().chapters
        at = frame_time_ms(the_source(film), 100)  # picture 100 of 23.976: 4170 ms
        assert at == 4_170
        editor.preview.seek(at, now=True)
        steps = doc.undo_stack.count()
        editor.here_button.click()
        assert chapter_times(film) == [0, at, SECOND_CHAPTER]
        assert doc.undo_stack.count() == steps + 1  # one step
        assert editor.table.item(1, 0) is not None
        assert {index.row() for index in editor.table.selectedIndexes()} == {1}
        assert editor.preview.time_ms == at  # the picture stays
        doc.undo_stack.undo()
        assert chapter_times(film) == [0, SECOND_CHAPTER]

    def test_add_here_twice_at_the_same_instant_is_refused_in_the_editor(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        editor = make_panel().chapters
        editor.preview.seek(4_170)
        editor.here_button.click()
        steps = doc.undo_stack.count()
        editor.here_button.click()
        assert "commence déjà" in editor.message_label.text()
        assert not editor.message_label.isHidden()
        assert chapter_times(film) == [0, 4_170, SECOND_CHAPTER]
        assert doc.undo_stack.count() == steps

    @pytest.mark.parametrize("width", [None, 310])  # None: the width the panel asks for
    def test_the_field_of_the_instant_shows_its_format_whole_and_says_the_rest_in_its_tooltip(
        self, make_panel: MakePanel, width: int | None, qapp: QApplication
    ) -> None:
        """The placeholder said the format and what an empty field does: more than the field of
        a panel of 310 px shows, which cut it. The word of the button next to it did too.
        """
        panel = make_panel(shown=False)
        if width is not None:
            panel.setFixedWidth(width)
        panel.show()
        qapp.processEvents()
        editor = panel.chapters
        field = editor.time_input
        assert field.placeholderText() == "HH:MM:SS.mmm"
        text_area = field.width() - 2 * 8  # the padding of a field
        assert field.fontMetrics().horizontalAdvance(field.placeholderText()) <= text_area
        assert "vide" in field.toolTip()
        assert editor.remove_button.accessibleName() == "Supprimer"  # an icon with a name

    def test_add_here_leaves_what_was_typed_alone(self, make_panel: MakePanel, film: Title) -> None:
        editor = make_panel().chapters
        editor.time_input.setText("00:00:40.000")
        editor.preview.seek(4_170)
        editor.here_button.click()
        assert editor.time_input.text() == "00:00:40.000"
        assert chapter_times(film) == [0, 4_170, SECOND_CHAPTER]

    def test_a_typed_instant_is_cleared_when_added_and_kept_when_refused(
        self, make_panel: MakePanel, film: Title
    ) -> None:
        editor = make_panel().chapters
        editor.time_input.setText("00:00:40.000")
        editor.add_button.click()
        assert editor.time_input.text() == "" and chapter_times(film)[-1] == 40_000
        editor.time_input.setText("00:00:40.000")  # a chapter starts there now
        editor.add_button.click()
        assert "commence déjà" in editor.message_label.text()
        assert editor.time_input.text() == "00:00:40.000"

    def test_move_here_moves_the_selected_chapter_and_selects_its_new_place(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        panel = make_panel()
        editor = panel.chapters
        editor.table.selectRow(0)
        editor.preview.seek(30_030)
        steps = doc.undo_stack.count()
        editor.move_button.click()
        assert chapter_times(film) == [SECOND_CHAPTER, 30_030]  # the first one went past
        assert doc.undo_stack.count() == steps + 1
        assert selected_rows(panel) == [1]
        assert editor.preview.time_ms == 30_030
        doc.undo_stack.undo()
        assert chapter_times(film) == [0, SECOND_CHAPTER]

    def test_move_here_needs_exactly_one_chapter_and_a_picture(self, make_panel: MakePanel) -> None:
        editor = make_panel().chapters
        editor.table.clearSelection()
        assert editor.here_button.isEnabled() and not editor.move_button.isEnabled()
        editor.table.selectRow(1)
        assert editor.move_button.isEnabled()
        editor.table.selectAll()
        assert not editor.move_button.isEnabled()

    def test_move_here_to_a_taken_instant_is_refused_and_changes_nothing(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        editor = make_panel().chapters
        editor.table.selectRow(1)
        editor.preview.seek(0)  # where the first chapter is
        steps = doc.undo_stack.count()
        editor.move_button.click()
        assert "commence déjà" in editor.message_label.text()
        assert chapter_times(film) == [0, SECOND_CHAPTER]
        assert doc.undo_stack.count() == steps

    def test_a_chapter_moved_to_its_own_instant_changes_nothing(
        self, make_panel: MakePanel, doc: ProjectDocument
    ) -> None:
        editor = make_panel().chapters
        editor.table.selectRow(0)
        editor.preview.seek(0)
        steps = doc.undo_stack.count()
        editor.move_button.click()
        assert doc.undo_stack.count() == steps
        assert editor.message_label.isHidden()

    def test_move_here_leaves_the_selected_chapter_between_two_pictures_where_it_is(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        editor = make_panel().chapters
        editor.table.selectRow(1)
        steps = doc.undo_stack.count()
        editor.move_button.click()
        assert chapter_times(film) == [0, SECOND_CHAPTER]
        assert doc.undo_stack.count() == steps

    def test_the_slider_marks_the_chapters_after_each_change(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        panel = make_panel()
        editor = panel.chapters

        def marks() -> list[int]:
            return list(editor.preview.slider.chapters)

        assert marks() == [0, SECOND_CHAPTER]
        editor.time_input.setText("00:00:40.000")
        editor.add_button.click()
        assert marks() == [0, SECOND_CHAPTER, 40_000]
        editor.table.selectRow(1)
        assert editor.preview.slider.selected_chapter == SECOND_CHAPTER
        editor.table.selectRow(2)
        editor.remove_button.click()
        assert marks() == [0, SECOND_CHAPTER]
        doc.undo_stack.undo()
        assert marks() == [0, SECOND_CHAPTER, 40_000]
        editor.interval_input.setValue(0.5)
        editor.auto_button.click()
        assert marks() == [0, 30_000]
        assert film.media is not None
        film.media.chapters = [SourceChapter(time_ms=0), SourceChapter(time_ms=45_000)]
        panel.refresh()
        editor.import_button.click()
        assert marks() == [0, 45_000]
        doc.undo_stack.undo()
        assert marks() == [0, 30_000]

    def test_a_copied_video_comes_with_the_note_about_key_pictures(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        panel = make_panel()
        note = panel.chapters.preview.note_label
        assert (
            note.isHidden()
        )  # automatic: the video is encoded, with a key picture at each chapter
        for mode, shown in (
            (EncodingMode.REMUX, True),
            (EncodingMode.TRANSCODE, False),
            (EncodingMode.REMUX, True),
            (EncodingMode.AUTO, False),
        ):
            film.encoding = mode
            panel.refresh()
            assert note.isHidden() is not shown, mode

    def test_the_note_follows_the_video_combo_and_its_undo(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        choose_encoding: ChooseEncoding,
    ) -> None:
        """The panel does not refresh itself for what it pushes: the note must still follow."""
        panel = make_panel()
        note = panel.chapters.preview.note_label
        assert note.isHidden()
        for mode, shown in (
            (EncodingMode.REMUX, True),
            (EncodingMode.AUTO, False),
            (EncodingMode.REMUX, True),
            (EncodingMode.TRANSCODE, False),
        ):
            choose_encoding(panel, mode)
            assert film.encoding is mode
            assert note.isHidden() is not shown, mode
        choose_encoding(panel, EncodingMode.REMUX)
        assert not note.isHidden()
        doc.undo_stack.undo()  # back to transcoding: the document tells the panel
        assert film.encoding is EncodingMode.TRANSCODE and note.isHidden()
        doc.undo_stack.redo()
        assert not note.isHidden()

    def test_the_note_is_for_the_title_of_the_panel_only(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        other = Title(name="Autre", chapters=[Chapter(time_ms=0)])
        doc.project.add_title(other)
        panel = make_panel()
        note = panel.chapters.preview.note_label
        other.encoding = EncodingMode.REMUX
        doc.titleChanged.emit(other.id)  # another title copied: not this one's note
        assert note.isHidden()


# --------------------------------------------------------------------------- #
# The picture is deinterlaced as the encoding of the title will deinterlace the video
# --------------------------------------------------------------------------- #
class TestDeinterlacing:
    """The picture of an instant is cached with whether it was deinterlaced, so that going back to
    a choice would show a picture made before and ask for none: the tests empty the cache before
    each change to see what is asked for.
    """

    @staticmethod
    def deinterlaced(fake_frames: FakeFrames) -> bool:
        """Whether the last picture asked for is deinterlaced."""
        return fake_frames.calls[-1].deinterlace

    @staticmethod
    def forget() -> None:
        frame_loader.shared_cache().clear()

    def test_the_picture_follows_the_choice_of_the_title_and_its_undo(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        fake_frames: FakeFrames,
        pictured: Pictured,
        choose_deinterlace: ChooseDeinterlace,
    ) -> None:
        panel = make_panel()
        preview = panel.chapters.preview
        pictured(preview)
        assert not self.deinterlaced(fake_frames)  # progressive, automatic
        preview.seek(5_005, now=True)
        pictured(preview, 5_005)
        for choice, expected in (
            (Deinterlace.ON, True),  # a file that is flagged wrongly: what ON is for
            (Deinterlace.OFF, False),
            (Deinterlace.ON, True),
        ):
            self.forget()
            choose_deinterlace(panel, choice)
            pictured(preview, 5_005)  # a new picture of the same instant
            assert self.deinterlaced(fake_frames) is expected, choice
        self.forget()
        doc.undo_stack.undo()  # the document tells the panel, which tells the picture
        pictured(preview, 5_005)
        assert film.deinterlace is Deinterlace.OFF and not self.deinterlaced(fake_frames)
        self.forget()
        doc.undo_stack.redo()
        pictured(preview, 5_005)
        assert film.deinterlace is Deinterlace.ON and self.deinterlaced(fake_frames)

    def test_an_interlaced_video_is_shown_as_it_is_encoded(
        self,
        make_panel: MakePanel,
        film: Title,
        fake_frames: FakeFrames,
        pictured: Pictured,
        choose_deinterlace: ChooseDeinterlace,
    ) -> None:
        assert film.media is not None and film.media.video is not None
        film.media.video.scan_type = ScanType.INTERLACED
        panel = make_panel()
        preview = panel.chapters.preview
        pictured(preview)
        assert self.deinterlaced(fake_frames)  # automatic: the analysis decides
        self.forget()
        choose_deinterlace(panel, Deinterlace.OFF)  # the comb stays in the encoding: and here
        pictured(preview)
        assert not self.deinterlaced(fake_frames)
        self.forget()
        choose_deinterlace(panel, Deinterlace.AUTO)
        pictured(preview)
        assert self.deinterlaced(fake_frames)

    def test_a_choice_that_changes_no_picture_asks_for_none(
        self,
        make_panel: MakePanel,
        film: Title,
        fake_frames: FakeFrames,
        pictured: Pictured,
        choose_deinterlace: ChooseDeinterlace,
    ) -> None:
        assert film.media is not None and film.media.video is not None
        film.media.video.scan_type = ScanType.INTERLACED
        panel = make_panel()
        pictured(panel.chapters.preview)
        asked = len(fake_frames.calls)
        self.forget()
        choose_deinterlace(panel, Deinterlace.ON)  # automatic already deinterlaces this video
        pictured(panel.chapters.preview)
        assert len(fake_frames.calls) == asked and self.deinterlaced(fake_frames)


# --------------------------------------------------------------------------- #
# No picture: the typed timecode is all there is
# --------------------------------------------------------------------------- #
class TestWithoutPicture:
    @pytest.mark.parametrize("kind", ["slot", "not analysed", "file gone"])
    def test_a_typed_timecode_still_adds_a_chapter(
        self,
        kind: str,
        make_panel: MakePanel,
        doc: ProjectDocument,
        analysed_title: AnalysedTitle,
        tmp_path: Path,
        fake_frames: FakeFrames,
    ) -> None:
        title = {
            "slot": Title(name="Slot"),
            "not analysed": Title(name="Raw", source_path=tmp_path / "raw.mkv"),
            "file gone": analysed_title(write=False),
        }[kind]
        doc.project.add_title(title)
        editor = make_panel(title).chapters
        assert editor.preview.state is PreviewState.UNAVAILABLE
        assert not editor.here_button.isEnabled() and not editor.move_button.isEnabled()
        editor.time_input.setText("00:00:42.000")
        assert editor.preview.time_ms == 42_000  # the instant is kept, picture or not
        editor.add_button.click()
        assert chapter_times(title) == [42_000]
        assert fake_frames.calls == []

    def test_a_timecode_of_hundreds_of_hours_is_typed_without_an_error(
        self, make_panel: MakePanel, doc: ProjectDocument
    ) -> None:
        slot = Title(name="Slot")
        doc.project.add_title(slot)
        editor = make_panel(slot).chapters
        heard: list[int] = []
        editor.preview.timeChanged.connect(heard.append)
        editor.time_input.setText("99999999999:00:00")  # no timecode: the last is 99:59:59.999
        assert heard == [] and editor.preview.time_ms == 0
        editor.time_input.setText("99:59:59.999")  # a slot has no video to hold it to
        assert heard == [MAX_TIMECODE_MS] and editor.preview.time_ms == MAX_TIMECODE_MS

    def test_a_failing_ffmpeg_leaves_the_chapters_to_be_placed(
        self, make_panel: MakePanel, film: Title, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        fake_frames.fail_with(ToolError("ffmpeg est introuvable"))
        editor = make_panel().chapters
        pump(lambda: editor.preview.state is PreviewState.FAILED)
        editor.time_input.setText("00:00:30.000")
        editor.add_button.click()
        editor.preview.seek(4_170)
        editor.here_button.click()  # the instants are known, only the picture is missing
        assert chapter_times(film) == [0, 4_170, SECOND_CHAPTER, 30_000]

    def test_the_buttons_follow_the_file_when_the_panel_is_shown_again(
        self, make_panel: MakePanel, film: Title, pictured: Pictured
    ) -> None:
        panel = make_panel()
        pictured(panel.chapters.preview)
        assert panel.chapters.here_button.isEnabled()
        panel.hide()
        assert film.source_path is not None
        film.source_path.unlink()
        panel.show()
        assert panel.chapters.preview.state is PreviewState.UNAVAILABLE
        assert not panel.chapters.here_button.isEnabled()


# --------------------------------------------------------------------------- #
# Room
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("language", i18n.available_languages())
def test_the_picture_does_not_widen_the_panel(
    language: str, make_panel: MakePanel, qapp: QApplication
) -> None:
    previous = i18n.current_language()
    try:
        assert i18n.install(language) == language
        editor = make_panel(shown=False).chapters
        assert editor.minimumSizeHint().width() <= 310  # the panel's own minimum width
    finally:
        i18n.install(previous)
    if language != SOURCE_LANGUAGE:
        assert editor.here_button.text() != "Ajouter ici"


@pytest.mark.parametrize("language", i18n.available_languages())
def test_the_picture_does_not_widen_the_panel_in_a_wider_font(
    language: str, make_panel: MakePanel, qapp: QApplication, wider_font: None
) -> None:
    """DejaVu Sans, the font of the CI on Linux, is wider than Segoe UI or Arial: the row of the
    steps of the preview asked for 277 px, the one of the interval of the chapters for 324.
    """
    previous = i18n.current_language()
    try:
        assert i18n.install(language) == language
        editor = make_panel(shown=False).chapters
        assert editor.minimumSizeHint().width() <= 310  # the panel's own minimum width
    finally:
        i18n.install(previous)


@pytest.mark.parametrize("language", i18n.available_languages())
def test_the_detection_form_is_not_cut_in_a_panel_of_310_pixels(
    language: str, make_panel: MakePanel, qapp: QApplication
) -> None:
    """Every text of the form of the detection (the labels, the choices of both combos, the
    longest value of the gap, the button) has the room it needs, where the user sees it.
    """
    previous = i18n.current_language()
    try:
        assert i18n.install(language) == language
        panel = make_panel(shown=False)
        panel.setFixedWidth(310)
        panel.show()
        qapp.processEvents()
        editor = panel.chapters
        editor.automatic.header.click()  # the form is folded until its header is clicked
        qapp.processEvents()
        assert editor.detect_button.isVisible()
        for combo in (editor.method_combo, editor.sensitivity_combo):
            option = QStyleOptionComboBox()
            combo.initStyleOption(option)
            field = combo.style().subControlRect(
                QStyle.ComplexControl.CC_ComboBox,
                option,
                QStyle.SubControl.SC_ComboBoxEditField,
                combo,
            )
            metrics = QFontMetrics(combo.font())
            for index in range(combo.count()):
                text = combo.itemText(index)
                assert metrics.horizontalAdvance(text) <= field.width(), (language, text)
            # whatever the font: the name is above the list, which has the whole width of the editor
            assert combo.width() >= editor.width() - 2, language
        wanted = {tr("Méthode"), tr("Écart minimum"), tr("Sensibilité")}
        labels = [label for label in editor.findChildren(QLabel) if label.text() in wanted]
        assert len(labels) == 3
        for label in labels:
            assert label.width() >= label.sizeHint().width(), (language, label.text())
        gap = editor.gap_input
        longest = f"{gap.maximum():.1f}{gap.suffix()}"
        assert QFontMetrics(gap.font()).horizontalAdvance(longest) <= gap.lineEdit().width()
        button = editor.detect_button
        assert button.width() >= QFontMetrics(button.font()).horizontalAdvance(button.text())
        assert button.width() >= editor.width() - 2  # a row of its own, as wide as the editor
    finally:
        i18n.install(previous)
    if language != SOURCE_LANGUAGE:
        assert editor.detect_button.text() != "Détecter"


# --------------------------------------------------------------------------- #
# With ffmpeg
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg and ffprobe not in the PATH",
)
def test_a_chapter_added_here_starts_on_the_picture_that_was_shown(
    make_panel: MakePanel,
    doc: ProjectDocument,
    fake_frames: FakeFrames,
    numbered_clip: Callable[..., Path],
    reference_frames: Callable[[Path, int], list[bytes]],
    pump: Pump,
    pictured: Pictured,
) -> None:
    fake_frames.use_real()
    clip = numbered_clip("mp4", seconds=4, fps="24000/1001")  # 23.976: the instants are rounded
    pictures = reference_frames(clip, PREVIEW_WIDTH)
    title = Title(name="Clip", source_path=clip, media=probe_media(clip))
    doc.project.add_title(title)
    editor = make_panel(title).chapters
    pictured(editor.preview, timeout=30)
    for index in (50, 51, 72):
        at = frame_time_ms(the_source(title), index)
        editor.preview.seek(at, now=True)
        expected = pictures[index]
        pump(partial(shows_bytes, editor.preview, expected), timeout=30)
        editor.here_button.click()
        assert at in chapter_times(title)
        # what the encoder will start the chapter on: the first picture at or after its instant
        assert extract_frame(clip, at / 1000, width=PREVIEW_WIDTH).rgba == expected
