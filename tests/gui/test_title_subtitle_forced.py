"""The forced flag of one subtitle track in the "Title" panel (EXPERIMENTAL): the check box under
the table, the sentence of a copied track, what the "On the disc" tooltip says of it, and one step
to undo for each change.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel

from bdstyler import i18n
from bdstyler.core import media_import
from bdstyler.core.tracks import TrackError
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import Project, SubtitleStreamInfo, SubtitleTrack, Title

from .title_subtitle_support import analysed_film, select, tip, written_srt

Panel = Callable[..., TitlePanel]

#: The rows of the table: a PGS track of the video (copied), a text track of it, an SRT file, a
#: format that the disc does not take (XSUB), and a DVD track (converted).
COPIED, TEXT, FILE, IGNORED, CONVERTED = 0, 1, 2, 3, 4


@pytest.fixture
def film(sample_project: Project, tmp_path: Path) -> Title:
    srt = written_srt(tmp_path)
    film = analysed_film(
        sample_project,
        SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
        SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
        SubtitleStreamInfo(index=5, codec="xsub", language="ger"),
        SubtitleStreamInfo(index=6, codec="dvd_subtitle", language="ita"),
    )
    assert film.media is not None
    tracks = media_import.subtitle_tracks_for(film.media)
    film.subtitle_tracks = [
        tracks[0],
        tracks[1],
        SubtitleTrack(path=srt, language="spa"),
        *tracks[2:],
    ]
    film.subtitle_tracks[IGNORED].enabled = True  # checked, but not a format that is burned
    return film


@pytest.fixture
def panel(make_panel: Panel) -> TitlePanel:
    return make_panel()


def forced(film: Title) -> list[bool]:
    return [track.forced for track in film.subtitle_tracks]


def check(panel: TitlePanel) -> QCheckBox:
    return panel.subtitle_track_box.forced_check


def sentence(panel: TitlePanel) -> QLabel:
    return panel.subtitle_track_box.forced_reason


class TestTheCheckBox:
    def test_without_a_selected_track_it_is_disabled_and_not_checked(
        self, panel: TitlePanel
    ) -> None:
        assert panel.subtitle_tracks.selected_row() is None
        assert not check(panel).isEnabled() and not check(panel).isChecked()
        assert not sentence(panel).isVisible()

    @pytest.mark.parametrize("row", [TEXT, FILE, CONVERTED])
    def test_a_track_that_is_drawn_or_converted_can_be_forced(
        self, panel: TitlePanel, row: int
    ) -> None:
        select(panel, row)
        assert check(panel).isEnabled()
        assert not sentence(panel).isVisible()

    def test_a_copied_track_cannot_and_the_panel_says_why(self, panel: TitlePanel) -> None:
        select(panel, COPIED)
        assert not check(panel).isEnabled()
        assert sentence(panel).isVisible()
        assert sentence(panel).text() == (
            "Cette piste PGS est reprise telle quelle : elle garde ses propres indicateurs."
        )

    def test_the_sentence_goes_when_another_track_is_selected(self, panel: TitlePanel) -> None:
        select(panel, COPIED)
        select(panel, TEXT)
        assert not sentence(panel).isVisible() and check(panel).isEnabled()
        select(panel, COPIED)
        panel.subtitle_tracks.table.clearSelection()
        assert not sentence(panel).isVisible()

    def test_a_track_that_the_disc_does_not_take_cannot_be_forced(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[IGNORED].forced = True
        panel.refresh()
        select(panel, IGNORED)
        assert not check(panel).isEnabled()
        assert check(panel).isChecked()  # what the project holds is shown all the same
        assert not sentence(panel).isVisible()  # not a copied track: nothing to say

    def test_it_shows_the_flag_that_the_track_holds_and_follows_the_selection(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[TEXT].forced = True
        film.subtitle_tracks[CONVERTED].forced = True
        panel.refresh()
        select(panel, TEXT)
        assert check(panel).isChecked()
        select(panel, FILE)
        assert not check(panel).isChecked()
        select(panel, CONVERTED)
        assert check(panel).isChecked()
        select(panel, COPIED)
        assert not check(panel).isChecked()

    def test_a_copied_track_that_holds_the_flag_shows_it_disabled(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[COPIED].forced = True  # from a project file written by hand
        panel.refresh()
        select(panel, COPIED)
        assert check(panel).isChecked() and not check(panel).isEnabled()

    def test_a_track_that_is_not_checked_shows_its_flag_disabled_and_keeps_it(
        self, panel: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        film.subtitle_tracks[TEXT].forced = True
        panel.refresh()
        select(panel, TEXT)
        assert check(panel).isEnabled()
        item = panel.subtitle_tracks.table.item(TEXT, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Unchecked)
        qapp.processEvents()
        assert panel.subtitle_tracks.selected_row() == TEXT
        assert not check(panel).isEnabled() and check(panel).isChecked()
        item = panel.subtitle_tracks.table.item(TEXT, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Checked)
        qapp.processEvents()
        assert check(panel).isEnabled() and film.subtitle_tracks[TEXT].forced

    def test_the_label_and_the_tooltip_say_experimental_and_the_open_point(
        self, panel: TitlePanel, language: None
    ) -> None:
        assert check(panel).text() == "Piste forcée (expérimental)"
        text = check(panel).toolTip()
        assert "expérimental" in text and "jamais essayé sur une platine" in text
        assert "sous-titres sont coupés" in text and "ne commande pas" in text
        assert "garde ses propres indicateurs" in text  # a copied track

    @pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
    def test_they_are_said_in_the_language_of_the_interface(
        self, make_panel: Panel, name: str, language: None
    ) -> None:
        assert i18n.install(name) == name
        panel = make_panel()
        assert check(panel).text() != "Piste forcée (expérimental)"
        assert check(panel).toolTip() and "expérimental" not in check(panel).toolTip()
        assert "BDStyler" in check(panel).toolTip()


class TestChoosing:
    def test_a_click_flags_the_track_in_one_step_to_undo_with_its_text(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        select(panel, TEXT)
        steps = doc.undo_stack.count()
        check(panel).click()
        assert forced(film) == [False, True, False, False, False]
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Sous-titres forcés d'une piste"
        assert panel.subtitle_tracks.selected_row() == TEXT
        assert check(panel).isChecked()
        doc.undo_stack.undo()
        assert forced(film) == [False] * 5
        assert not check(panel).isChecked()  # shown again from the model
        doc.undo_stack.redo()
        assert forced(film) == [False, True, False, False, False]
        assert check(panel).isChecked()

    def test_a_second_click_clears_it(self, panel: TitlePanel, film: Title) -> None:
        select(panel, FILE)
        check(panel).click()
        check(panel).click()
        assert forced(film) == [False] * 5 and not check(panel).isChecked()

    def test_every_toggle_is_its_own_step_even_on_one_track(
        self, panel: TitlePanel, doc: ProjectDocument
    ) -> None:
        select(panel, TEXT)
        steps = doc.undo_stack.count()
        for _ in range(3):
            check(panel).click()
        assert doc.undo_stack.count() == steps + 3

    def test_two_tracks_are_two_steps_and_undo_goes_one_at_a_time(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        select(panel, TEXT)
        check(panel).click()
        select(panel, CONVERTED)
        check(panel).click()
        assert forced(film) == [False, True, False, False, True]
        doc.undo_stack.undo()
        assert forced(film) == [False, True, False, False, False]
        doc.undo_stack.undo()
        assert forced(film) == [False] * 5

    def test_the_other_tracks_and_the_rest_of_the_track_are_not_touched(
        self, panel: TitlePanel, film: Title
    ) -> None:
        before = [
            (t.enabled, t.language, t.default, t.color, t.size, t.offset_ms)
            for t in film.subtitle_tracks
        ]
        select(panel, FILE)
        check(panel).click()
        after = [
            (t.enabled, t.language, t.default, t.color, t.size, t.offset_ms)
            for t in film.subtitle_tracks
        ]
        assert after == before

    def test_a_flag_and_an_offset_are_two_changes_of_two_kinds(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        select(panel, TEXT)
        panel.subtitle_track_box.offset_spin.setValue(1500)
        check(panel).click()
        assert (film.subtitle_tracks[TEXT].offset_ms, film.subtitle_tracks[TEXT].forced) == (
            1500,
            True,
        )
        doc.undo_stack.undo()  # the flag only
        assert (film.subtitle_tracks[TEXT].offset_ms, film.subtitle_tracks[TEXT].forced) == (
            1500,
            False,
        )


class TestTheOperation:
    def test_a_rank_that_the_title_does_not_have_is_a_key_error_and_pushes_nothing(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        steps = doc.undo_stack.count()
        for rank in (-1, 5, 99):
            with pytest.raises(KeyError):
                ops.set_subtitle_track_forced(doc, film.id, rank, True)
        assert doc.undo_stack.count() == steps

    @pytest.mark.parametrize("value", ["yes", 1, None])
    def test_what_is_not_a_boolean_is_refused_and_pushes_nothing(
        self, doc: ProjectDocument, film: Title, value: object
    ) -> None:
        steps = doc.undo_stack.count()
        with pytest.raises(TrackError):
            ops.set_subtitle_track_forced(doc, film.id, TEXT, value)  # type: ignore[arg-type]
        assert doc.undo_stack.count() == steps and forced(film) == [False] * 5

    def test_the_same_value_pushes_nothing(self, doc: ProjectDocument, film: Title) -> None:
        steps = doc.undo_stack.count()
        ops.set_subtitle_track_forced(doc, film.id, TEXT, False)
        assert doc.undo_stack.count() == steps
        ops.set_subtitle_track_forced(doc, film.id, TEXT, True)
        ops.set_subtitle_track_forced(doc, film.id, TEXT, True)
        assert doc.undo_stack.count() == steps + 1

    def test_a_copied_track_is_not_refused_the_plan_says_it_keeps_its_flags(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        ops.set_subtitle_track_forced(doc, film.id, COPIED, True)
        assert film.subtitle_tracks[COPIED].forced

    def test_a_track_that_is_not_burned_can_be_flagged_all_the_same(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        ops.set_subtitle_track_forced(doc, film.id, IGNORED, True)
        assert film.subtitle_tracks[IGNORED].forced


class TestNothingIsPushedByShowing:
    """What is shown again is not a choice of the user: a check box that the panel set does not
    push a step, whatever makes the panel read the model again."""

    def test_selecting_rows_pushes_nothing(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        film.subtitle_tracks[TEXT].forced = True
        film.subtitle_tracks[FILE].forced = True
        panel.refresh()
        steps = doc.undo_stack.count()
        for row in (TEXT, FILE, COPIED, TEXT, IGNORED, CONVERTED, FILE):
            select(panel, row)
        panel.subtitle_tracks.table.clearSelection()
        assert doc.undo_stack.count() == steps
        assert forced(film) == [False, True, True, False, False]

    def test_refreshing_and_undoing_other_things_push_nothing(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        film.subtitle_tracks[TEXT].forced = True
        panel.refresh()
        select(panel, TEXT)
        ops.set_subtitle_track_language(doc, film.id, FILE, "ger")
        steps = doc.undo_stack.count()
        panel.refresh()
        doc.undo_stack.undo()
        doc.undo_stack.redo()
        assert doc.undo_stack.count() == steps
        assert film.subtitle_tracks[TEXT].forced and check(panel).isChecked()

    def test_a_new_title_context_pushes_nothing(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        film.subtitle_tracks[TEXT].forced = True
        panel.refresh()
        select(panel, TEXT)
        steps = doc.undo_stack.count()
        panel.set_context(doc, film.id)
        assert doc.undo_stack.count() == steps


class TestTheCell:
    def test_the_tooltip_of_the_disc_column_says_a_forced_track_is_one(
        self, panel: TitlePanel, film: Title
    ) -> None:
        before = [
            panel.subtitle_tracks.table.item(row, 3).text()  # type: ignore[union-attr]
            for row in range(5)
        ]
        select(panel, TEXT)
        check(panel).click()
        assert "Piste forcée (expérimental)" in tip(panel, TEXT)
        assert "jamais essayé sur une platine" in tip(panel, TEXT)
        after = [
            panel.subtitle_tracks.table.item(row, 3).text()  # type: ignore[union-attr]
            for row in range(5)
        ]
        assert after == before  # not the cell: a longer text would widen the column

    def test_a_track_that_is_not_forced_says_nothing_of_it(self, panel: TitlePanel) -> None:
        for row in (COPIED, TEXT, FILE, CONVERTED):
            assert "forcée" not in tip(panel, row)

    def test_a_copied_track_never_says_it(self, panel: TitlePanel, film: Title) -> None:
        film.subtitle_tracks[COPIED].forced = True
        panel.refresh()
        assert "forcée" not in tip(panel, COPIED)

    def test_it_is_said_in_the_language_of_the_interface(
        self, make_panel: Panel, film: Title, language: None
    ) -> None:
        film.subtitle_tracks[TEXT].forced = True
        assert i18n.install("en") == "en"
        panel = make_panel()
        assert "Forced track (experimental)" in tip(panel, TEXT)


class TestTheFlagFollowsItsTrack:
    def test_moving_the_track_moves_its_flag_with_it(self, panel: TitlePanel, film: Title) -> None:
        film.subtitle_tracks[FILE].forced = True
        panel.refresh()
        select(panel, FILE)
        panel._move_subtitle(FILE, -1)
        assert film.subtitle_tracks[FILE - 1].forced
        assert panel.subtitle_tracks.selected_row() == FILE - 1
        assert check(panel).isChecked()


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it", "pl"])
@pytest.mark.parametrize("row", [COPIED, TEXT])
def test_the_check_box_does_not_widen_the_panel_at_its_narrowest(
    make_panel: Panel, qapp: QApplication, name: str, row: int, language: None
) -> None:
    """At its narrowest the panel (a scroll area) asks for as much horizontal scrolling with the
    check box and its sentence as without them, in every language: the text of a check box does
    not wrap, and a text that is too long would make the whole panel scroll. (What the panel asks
    for without them is what it asked for before: a few pixels in some languages, with a
    vertical scroll bar.)"""
    assert i18n.install(name) == name
    panel = make_panel()
    panel.resize(panel.minimumWidth(), 1400)
    select(panel, row)
    qapp.processEvents()
    box = panel.subtitle_track_box
    assert box.forced_check.isVisible()
    assert box.forced_reason.isVisible() == (row == COPIED)
    with_row = panel.horizontalScrollBar().maximum()
    for widget in (box.forced_check, box.forced_reason):
        widget.hide()
    for _ in range(3):
        qapp.processEvents()
    without_row = panel.horizontalScrollBar().maximum()
    assert with_row <= without_row
    assert box.forced_check.minimumSizeHint().width() < panel.viewport().width()
