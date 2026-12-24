"""The time offset of one subtitle track in the "Title" panel: the number under the table, what the
"On the disc" cell says of it, and one step to undo for each change of it (not for each click of
the same track: the clicks of a spin box are one step).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QSpinBox

from bdstyler import i18n
from bdstyler.core import media_import
from bdstyler.core.tracks import TrackError
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import (
    MAX_SUBTITLE_OFFSET_MS,
    Project,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
)

from .title_subtitle_support import analysed_film, cell, tip, written_srt

Panel = Callable[..., TitlePanel]

#: The rows of the table: a PGS track of the video (copied), a text track of it, an SRT file, and
#: a format that the disc does not take (XSUB).
COPIED, TEXT, FILE, IGNORED = 0, 1, 2, 3


@pytest.fixture
def film(sample_project: Project, tmp_path: Path) -> Title:
    srt = written_srt(tmp_path)
    film = analysed_film(
        sample_project,
        SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
        SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
        SubtitleStreamInfo(index=5, codec="xsub", language="ger"),
    )
    assert film.media is not None
    film.subtitle_tracks = [
        *media_import.subtitle_tracks_for(film.media),
        SubtitleTrack(path=srt, language="spa", label=srt.name),
    ]
    film.subtitle_tracks[2:] = [film.subtitle_tracks[3], film.subtitle_tracks[2]]  # file, XSUB
    film.subtitle_tracks[IGNORED].enabled = True  # checked, but not a format that is burned
    return film


@pytest.fixture
def panel(make_panel: Panel) -> TitlePanel:
    return make_panel()


def offsets(film: Title) -> list[int]:
    return [track.offset_ms for track in film.subtitle_tracks]


def spin(panel: TitlePanel) -> QSpinBox:
    return panel.subtitle_track_box.offset_spin


def enter(panel: TitlePanel, value: int) -> None:
    """What the user does with the spin box: another number, entered."""
    spin(panel).setValue(value)


class TestTheSpin:
    def test_without_a_selected_track_it_is_disabled_at_zero(self, panel: TitlePanel) -> None:
        assert panel.subtitle_tracks.selected_row() is None
        assert not spin(panel).isEnabled() and spin(panel).value() == 0

    @pytest.mark.parametrize("row", [COPIED, TEXT, FILE])
    def test_every_track_that_goes_to_the_disc_can_be_shifted_a_copied_one_too(
        self, panel: TitlePanel, row: int
    ) -> None:
        panel.subtitle_tracks.table.selectRow(row)
        assert spin(panel).isEnabled()

    def test_a_track_that_the_disc_does_not_take_cannot_be_shifted(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[IGNORED].offset_ms = 400
        panel.refresh()
        panel.subtitle_tracks.table.selectRow(IGNORED)
        assert not spin(panel).isEnabled()
        assert spin(panel).value() == 400  # what the project holds is shown all the same

    def test_it_shows_the_offset_that_the_track_holds_and_follows_the_selection(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[TEXT].offset_ms = 1500
        film.subtitle_tracks[FILE].offset_ms = -800
        panel.refresh()
        panel.subtitle_tracks.table.selectRow(TEXT)
        assert spin(panel).value() == 1500
        panel.subtitle_tracks.table.selectRow(FILE)
        assert spin(panel).value() == -800
        panel.subtitle_tracks.table.selectRow(COPIED)
        assert spin(panel).value() == 0
        panel.subtitle_tracks.table.clearSelection()
        assert spin(panel).value() == 0 and not spin(panel).isEnabled()

    def test_a_track_that_is_not_checked_shows_its_offset_disabled_and_keeps_it(
        self, panel: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        film.subtitle_tracks[TEXT].offset_ms = 1500
        panel.refresh()
        panel.subtitle_tracks.table.selectRow(TEXT)
        assert spin(panel).isEnabled()
        item = panel.subtitle_tracks.table.item(TEXT, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Unchecked)
        qapp.processEvents()
        assert panel.subtitle_tracks.selected_row() == TEXT
        assert not spin(panel).isEnabled() and spin(panel).value() == 1500
        item = panel.subtitle_tracks.table.item(TEXT, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Checked)
        qapp.processEvents()
        assert spin(panel).isEnabled() and film.subtitle_tracks[TEXT].offset_ms == 1500


class TestChoosing:
    def test_an_offset_is_one_step_to_undo_with_its_text(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        steps = doc.undo_stack.count()
        enter(panel, 1500)
        assert offsets(film) == [0, 1500, 0, 0]
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Décalage d'une piste de sous-titres"
        assert panel.subtitle_tracks.selected_row() == TEXT  # the track stays selected
        doc.undo_stack.undo()
        assert offsets(film) == [0, 0, 0, 0]
        assert spin(panel).value() == 0  # shown again from the model
        doc.undo_stack.redo()
        assert offsets(film) == [0, 1500, 0, 0]
        assert spin(panel).value() == 1500

    def test_a_copied_track_can_be_shifted_and_it_is_the_model_that_holds_it(
        self, panel: TitlePanel, film: Title
    ) -> None:
        panel.subtitle_tracks.table.selectRow(COPIED)
        enter(panel, -250)
        assert film.subtitle_tracks[COPIED].offset_ms == -250

    def test_each_click_of_the_spin_of_one_track_is_the_same_step(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        steps = doc.undo_stack.count()
        for _ in range(4):
            spin(panel).stepUp()
        assert offsets(film) == [0, 400, 0, 0]
        assert doc.undo_stack.count() == steps + 1  # four clicks, one step
        doc.undo_stack.undo()
        assert offsets(film) == [0, 0, 0, 0]  # all four are undone together

    def test_the_offsets_of_two_tracks_are_two_steps_not_one(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        enter(panel, 100)
        panel.subtitle_tracks.table.selectRow(FILE)
        enter(panel, 100)
        assert offsets(film) == [0, 100, 100, 0]
        doc.undo_stack.undo()  # only the second one
        assert offsets(film) == [0, 100, 0, 0]
        assert spin(panel).value() == 0
        doc.undo_stack.undo()
        assert offsets(film) == [0, 0, 0, 0]

    def test_going_back_to_a_track_does_not_continue_its_step_once_another_was_changed(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        steps = doc.undo_stack.count()
        panel.subtitle_tracks.table.selectRow(TEXT)
        enter(panel, 100)
        panel.subtitle_tracks.table.selectRow(FILE)
        enter(panel, 100)
        panel.subtitle_tracks.table.selectRow(TEXT)
        enter(panel, 300)
        assert doc.undo_stack.count() == steps + 3
        doc.undo_stack.undo()
        assert offsets(film) == [0, 100, 100, 0]

    def test_another_kind_of_change_in_between_ends_the_step(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        enter(panel, 100)
        ops.set_subtitle_track_language(doc, film.id, TEXT, "ger")
        enter(panel, 200)
        doc.undo_stack.undo()
        assert offsets(film)[TEXT] == 100 and film.subtitle_tracks[TEXT].language == "ger"

    def test_choosing_what_the_track_already_has_pushes_nothing(
        self, panel: TitlePanel, doc: ProjectDocument
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        steps = doc.undo_stack.count()
        enter(panel, 0)
        assert doc.undo_stack.count() == steps

    def test_a_number_typed_and_entered_is_one_step(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        panel.subtitle_tracks.table.selectRow(FILE)
        steps = doc.undo_stack.count()
        spin(panel).setFocus()
        spin(panel).selectAll()
        QTest.keyClicks(spin(panel), "-1500")
        assert doc.undo_stack.count() == steps  # nothing is made of the digits
        QTest.keyClick(spin(panel), Qt.Key.Key_Return)
        assert offsets(film)[FILE] == -1500
        assert doc.undo_stack.count() == steps + 1

    def test_the_other_tracks_and_the_rest_of_the_track_are_not_touched(
        self, panel: TitlePanel, film: Title
    ) -> None:
        before = [(t.enabled, t.language, t.default, t.color, t.size) for t in film.subtitle_tracks]
        panel.subtitle_tracks.table.selectRow(FILE)
        enter(panel, 900)
        after = [(t.enabled, t.language, t.default, t.color, t.size) for t in film.subtitle_tracks]
        assert after == before
        assert offsets(film) == [0, 0, 900, 0]


class TestTheOperation:
    def test_a_rank_that_the_title_does_not_have_is_a_key_error_and_pushes_nothing(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        steps = doc.undo_stack.count()
        for rank in (-1, 4, 99):
            with pytest.raises(KeyError):
                ops.set_subtitle_track_offset(doc, film.id, rank, 100)
        assert doc.undo_stack.count() == steps

    @pytest.mark.parametrize("value", [MAX_SUBTITLE_OFFSET_MS + 1, -MAX_SUBTITLE_OFFSET_MS - 1])
    def test_a_number_beyond_an_hour_is_refused_and_pushes_nothing(
        self, doc: ProjectDocument, film: Title, value: int
    ) -> None:
        steps = doc.undo_stack.count()
        with pytest.raises(TrackError):
            ops.set_subtitle_track_offset(doc, film.id, TEXT, value)
        assert doc.undo_stack.count() == steps and offsets(film) == [0, 0, 0, 0]

    def test_the_bounds_themselves_are_taken(self, doc: ProjectDocument, film: Title) -> None:
        ops.set_subtitle_track_offset(doc, film.id, TEXT, MAX_SUBTITLE_OFFSET_MS)
        ops.set_subtitle_track_offset(doc, film.id, FILE, -MAX_SUBTITLE_OFFSET_MS)
        assert offsets(film) == [0, 3_600_000, -3_600_000, 0]

    def test_by_default_every_change_is_its_own_step(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        steps = doc.undo_stack.count()
        for value in (100, 200, 300):
            ops.set_subtitle_track_offset(doc, film.id, TEXT, value)
        assert doc.undo_stack.count() == steps + 3

    def test_with_mergeable_the_changes_of_one_track_are_one_step_and_those_of_two_are_not(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        steps = doc.undo_stack.count()
        for value in (100, 200, 300):
            ops.set_subtitle_track_offset(doc, film.id, TEXT, value, mergeable=True)
        assert doc.undo_stack.count() == steps + 1
        ops.set_subtitle_track_offset(doc, film.id, FILE, 50, mergeable=True)
        assert doc.undo_stack.count() == steps + 2
        doc.undo_stack.undo()
        assert offsets(film) == [0, 300, 0, 0]
        doc.undo_stack.undo()
        assert offsets(film) == [0, 0, 0, 0]

    def test_the_same_value_pushes_nothing(self, doc: ProjectDocument, film: Title) -> None:
        ops.set_subtitle_track_offset(doc, film.id, TEXT, 100)
        steps = doc.undo_stack.count()
        ops.set_subtitle_track_offset(doc, film.id, TEXT, 100)
        ops.set_subtitle_track_offset(doc, film.id, TEXT, 100, mergeable=True)
        assert doc.undo_stack.count() == steps

    def test_a_track_that_is_not_burned_can_be_given_an_offset_all_the_same(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        """The choice is the project's: the plan leaves the track out, the offset waits."""
        ops.set_subtitle_track_offset(doc, film.id, IGNORED, 20)
        assert film.subtitle_tracks[IGNORED].offset_ms == 20


class TestNothingIsPushedByShowing:
    """What is shown again is not a choice of the user: a spin box that was set by the panel does
    not push a step, whatever makes the panel read the model again."""

    def test_selecting_rows_pushes_nothing(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        film.subtitle_tracks[TEXT].offset_ms = 1500
        film.subtitle_tracks[FILE].offset_ms = -800
        panel.refresh()
        steps = doc.undo_stack.count()
        for row in (TEXT, FILE, COPIED, TEXT, IGNORED, FILE):
            panel.subtitle_tracks.table.selectRow(row)
        panel.subtitle_tracks.table.clearSelection()
        assert doc.undo_stack.count() == steps
        assert offsets(film) == [0, 1500, -800, 0]

    def test_refreshing_and_undoing_other_things_push_nothing(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        film.subtitle_tracks[TEXT].offset_ms = 1500
        panel.refresh()
        panel.subtitle_tracks.table.selectRow(TEXT)
        ops.set_subtitle_track_language(doc, film.id, FILE, "ger")
        steps = doc.undo_stack.count()
        panel.refresh()
        doc.undo_stack.undo()
        doc.undo_stack.redo()
        assert doc.undo_stack.count() == steps
        assert offsets(film)[TEXT] == 1500 and spin(panel).value() == 1500

    def test_a_new_title_context_pushes_nothing(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        film.subtitle_tracks[TEXT].offset_ms = 40
        panel.refresh()
        panel.subtitle_tracks.table.selectRow(TEXT)
        steps = doc.undo_stack.count()
        panel.set_context(doc, film.id)
        assert doc.undo_stack.count() == steps


class TestTheCell:
    def test_the_cell_says_what_it_always_said_and_the_tooltip_the_offset(
        self, panel: TitlePanel, film: Title
    ) -> None:
        before = [cell(panel, row) for row in range(4)]
        panel.subtitle_tracks.table.selectRow(TEXT)
        enter(panel, 1500)
        assert [cell(panel, row) for row in range(4)] == before  # no longer cell, no wider column
        assert "Décalage de cette piste : +1500 ms (un nombre positif la retarde)." in tip(
            panel, TEXT
        )
        assert "Piste 2 du disque : texte dessiné en images PGS à la compilation" in tip(
            panel, TEXT
        )

    def test_a_negative_offset_is_signed(self, panel: TitlePanel) -> None:
        panel.subtitle_tracks.table.selectRow(FILE)
        enter(panel, -250)
        assert "−" not in tip(panel, FILE) and "-250 ms" in tip(panel, FILE)

    def test_a_track_that_is_not_shifted_says_nothing_of_it(self, panel: TitlePanel) -> None:
        for row in (COPIED, TEXT, FILE):
            assert "Décalage" not in tip(panel, row)

    def test_a_copied_track_says_it_too(self, panel: TitlePanel) -> None:
        panel.subtitle_tracks.table.selectRow(COPIED)
        enter(panel, 40)
        assert "+40 ms" in tip(panel, COPIED)
        assert cell(panel, COPIED) == "1 · copiée"

    def test_it_is_said_in_the_language_of_the_interface(
        self, make_panel: Panel, film: Title, language: None
    ) -> None:
        film.subtitle_tracks[TEXT].offset_ms = 1500
        assert i18n.install("en") == "en"
        panel = make_panel()
        assert "Offset of this track: +1500 ms (a positive number delays it)." in tip(panel, TEXT)


class TestTheOffsetFollowsItsTrack:
    def test_moving_the_track_moves_its_offset_with_it(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[FILE].offset_ms = 700
        panel.refresh()
        panel.subtitle_tracks.table.selectRow(FILE)
        panel._move_subtitle(FILE, -1)
        assert film.subtitle_tracks[FILE - 1].offset_ms == 700
        assert panel.subtitle_tracks.selected_row() == FILE - 1
        assert spin(panel).value() == 700


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it", "pl"])
def test_the_panel_has_room_for_the_offset_at_its_narrowest(
    make_panel: Panel, film: Title, name: str, language: None
) -> None:
    """The offset adds height to the panel, not width: what the content needs is the same with and
    without the row, in every language, and the number (at its largest) is not clipped."""
    assert i18n.install(name) == name
    panel = make_panel()
    panel.subtitle_tracks.table.selectRow(TEXT)
    box = panel.subtitle_track_box
    (label,) = [each for each in box.findChildren(QLabel) if each.buddy() is box.offset_spin]
    with_row = panel.content.minimumSizeHint().width()
    for widget in (label, box.offset_spin):
        widget.hide()
    panel.content.layout().activate()  # type: ignore[union-attr]
    without_row = panel.content.minimumSizeHint().width()
    for widget in (label, box.offset_spin):
        widget.show()
    assert with_row <= without_row
    wide = QFontMetrics(box.offset_spin.font()).horizontalAdvance(f"-{MAX_SUBTITLE_OFFSET_MS} ms")
    assert box.offset_spin.minimumSizeHint().width() >= wide
    assert box.offset_spin.minimumSizeHint().width() <= panel.content.minimumSizeHint().width()
