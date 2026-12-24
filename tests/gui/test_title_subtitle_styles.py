"""Keeping the styles of an ASS or SSA track in the "Title" panel (EXPERIMENTAL): the check box
under the table, the list of colors that it disables, what the "On the disc" tooltip says of it,
and one step to undo for each change.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QCheckBox

from bdstyler import i18n
from bdstyler.core import media_import
from bdstyler.core.tracks import TrackError
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import (
    Project,
    SubtitleColor,
    SubtitleSize,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
)

from .title_subtitle_support import analysed_film, cell, select, tip, written_srt

Panel = Callable[..., TitlePanel]

#: The rows of the table: a PGS track of the video (copied), an SRT stream, an ASS stream, an SRT
#: file, an ASS file, a DVD track (converted) and a format that the disc does not take (XSUB).
COPIED, SRT_STREAM, ASS_STREAM, SRT_FILE, ASS_FILE, CONVERTED, IGNORED = range(7)
STYLED = (ASS_STREAM, ASS_FILE)
NOT_STYLED = (COPIED, SRT_STREAM, SRT_FILE, CONVERTED, IGNORED)


@pytest.fixture
def film(sample_project: Project, tmp_path: Path) -> Title:
    srt, ass = written_srt(tmp_path), tmp_path / "film.styled.ass"
    ass.write_text("[Events]\nFormat: Start, End, Text\nDialogue: 0:00:01.00,0:00:02.00,x\n")
    film = analysed_film(
        sample_project,
        SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
        SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
        SubtitleStreamInfo(index=5, codec="ass", language="jpn"),
        SubtitleStreamInfo(index=6, codec="dvd_subtitle", language="ita"),
        SubtitleStreamInfo(index=7, codec="xsub", language="ger"),
    )
    assert film.media is not None
    streams = media_import.subtitle_tracks_for(film.media)  # pgs, srt, ass, dvd, xsub
    film.subtitle_tracks = [
        streams[0],
        streams[1],
        streams[2],
        SubtitleTrack(path=srt, language="spa"),
        SubtitleTrack(path=ass, language="fre"),
        streams[3],
        streams[4],
    ]
    film.subtitle_tracks[IGNORED].enabled = True  # checked, but not a format that is burned
    return film


@pytest.fixture
def panel(make_panel: Panel) -> TitlePanel:
    return make_panel()


def kept(film: Title) -> list[bool]:
    return [track.keep_styles for track in film.subtitle_tracks]


def check(panel: TitlePanel) -> QCheckBox:
    return panel.subtitle_track_box.styles_check


class TestTheCheckBox:
    def test_without_a_selected_track_it_is_disabled_and_not_checked(
        self, panel: TitlePanel
    ) -> None:
        assert panel.subtitle_tracks.selected_row() is None
        assert not check(panel).isEnabled() and not check(panel).isChecked()

    @pytest.mark.parametrize("row", STYLED)
    def test_an_ass_or_ssa_track_can_keep_its_styles(self, panel: TitlePanel, row: int) -> None:
        select(panel, row)
        assert check(panel).isEnabled()

    @pytest.mark.parametrize("row", NOT_STYLED)
    def test_no_other_track_can(self, panel: TitlePanel, row: int) -> None:
        select(panel, row)
        assert not check(panel).isEnabled()

    def test_an_ssa_stream_and_an_upper_case_file_are_ass_tracks_too(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.media.subtitles[1] = SubtitleStreamInfo(index=4, codec="ssa", language="eng")  # type: ignore[union-attr]
        film.subtitle_tracks[SRT_FILE].path = film.subtitle_tracks[SRT_FILE].path.with_suffix(  # type: ignore[union-attr]
            ".SSA"
        )
        panel.refresh()
        select(panel, SRT_STREAM)
        assert check(panel).isEnabled()
        select(panel, SRT_FILE)
        assert check(panel).isEnabled()

    def test_it_shows_the_choice_that_the_track_holds_and_follows_the_selection(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[ASS_STREAM].keep_styles = True
        film.subtitle_tracks[SRT_FILE].keep_styles = True  # a project file edited by hand
        panel.refresh()
        select(panel, ASS_STREAM)
        assert check(panel).isChecked()
        select(panel, ASS_FILE)
        assert not check(panel).isChecked()
        select(panel, SRT_FILE)
        assert check(panel).isChecked() and not check(panel).isEnabled()
        panel.subtitle_tracks.table.clearSelection()
        assert not check(panel).isChecked()

    def test_a_track_that_is_not_checked_shows_its_choice_disabled_and_keeps_it(
        self, panel: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        film.subtitle_tracks[ASS_FILE].keep_styles = True
        panel.refresh()
        select(panel, ASS_FILE)
        assert check(panel).isEnabled()
        item = panel.subtitle_tracks.table.item(ASS_FILE, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Unchecked)
        qapp.processEvents()
        assert panel.subtitle_tracks.selected_row() == ASS_FILE
        assert not check(panel).isEnabled() and check(panel).isChecked()
        item = panel.subtitle_tracks.table.item(ASS_FILE, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Checked)
        qapp.processEvents()
        assert check(panel).isEnabled() and film.subtitle_tracks[ASS_FILE].keep_styles

    def test_the_label_and_the_tooltip_say_experimental_what_is_kept_and_what_is_not(
        self, panel: TitlePanel, language: None
    ) -> None:
        assert check(panel).text() == "Garder les styles (expérimental)"
        text = check(panel).toolTip()
        assert "expérimental" in text and "jamais essayé sur une platine" in text
        for word in ("couleurs", "alignement", "marges", "positions"):
            assert word in text, word
        for word in ("transparence", "polices", "karaoké", "dessins", "rotation", "échelle"):
            assert word in text, word
        assert "Seules les pistes ASS et SSA" in text

    @pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
    def test_they_are_said_in_the_language_of_the_interface(
        self, make_panel: Panel, name: str, language: None
    ) -> None:
        assert i18n.install(name) == name
        panel = make_panel()
        assert check(panel).text() != "Garder les styles (expérimental)"
        assert check(panel).toolTip() and "expérimental" not in check(panel).toolTip()
        assert "ASS" in check(panel).toolTip()


class TestTheListOfColors:
    def colors_enabled(self, panel: TitlePanel) -> bool:
        return panel.subtitle_track_box.color_combo.isEnabled()

    def sizes_enabled(self, panel: TitlePanel) -> bool:
        return panel.subtitle_track_box.size_combo.isEnabled()

    def test_a_track_that_keeps_its_styles_has_no_color_to_choose_and_the_panel_says_why(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[ASS_FILE].keep_styles = True
        panel.refresh()
        select(panel, ASS_FILE)
        box = panel.subtitle_track_box
        assert not self.colors_enabled(panel)
        assert box.reason.isVisible()
        assert box.reason.text() == (
            "Les couleurs viennent du fichier de sous-titres : la couleur choisie ici ne sert pas."
        )

    def test_the_size_is_still_the_choice_of_the_track(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[ASS_FILE].keep_styles = True
        panel.refresh()
        select(panel, ASS_FILE)
        assert self.sizes_enabled(panel)  # the letters are still drawn at the size of the look

    def test_the_color_the_track_holds_is_shown_and_kept(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[ASS_FILE].color = SubtitleColor.YELLOW
        film.subtitle_tracks[ASS_FILE].keep_styles = True
        panel.refresh()
        select(panel, ASS_FILE)
        box = panel.subtitle_track_box
        assert box.color_combo.value_at(box.color_combo.currentIndex()) is SubtitleColor.YELLOW
        select(panel, SRT_FILE)
        select(panel, ASS_FILE)
        assert film.subtitle_tracks[ASS_FILE].color is SubtitleColor.YELLOW

    def test_a_track_that_keeps_nothing_has_its_list_of_colors_and_no_sentence(
        self, panel: TitlePanel
    ) -> None:
        for row in (ASS_FILE, ASS_STREAM, SRT_FILE, SRT_STREAM):
            select(panel, row)
            assert self.colors_enabled(panel), row
            assert not panel.subtitle_track_box.reason.isVisible(), row

    def test_ticking_the_box_disables_the_list_at_once_and_clearing_it_gives_it_back(
        self, panel: TitlePanel
    ) -> None:
        select(panel, ASS_STREAM)
        check(panel).click()
        assert not self.colors_enabled(panel) and panel.subtitle_track_box.reason.isVisible()
        check(panel).click()
        assert self.colors_enabled(panel) and not panel.subtitle_track_box.reason.isVisible()

    def test_a_copied_track_keeps_its_own_sentence(self, panel: TitlePanel) -> None:
        select(panel, COPIED)
        assert panel.subtitle_track_box.reason.text().startswith("Cette piste PGS est reprise")
        assert not self.colors_enabled(panel)


class TestChoosing:
    def test_a_click_makes_the_track_keep_its_styles_in_one_step_to_undo_with_its_text(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        select(panel, ASS_FILE)
        steps = doc.undo_stack.count()
        check(panel).click()
        assert kept(film) == [False, False, False, False, True, False, False]
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Styles gardés d'une piste de sous-titres"
        assert panel.subtitle_tracks.selected_row() == ASS_FILE
        assert check(panel).isChecked()
        doc.undo_stack.undo()
        assert kept(film) == [False] * 7
        assert not check(panel).isChecked()  # shown again from the model
        doc.undo_stack.redo()
        assert kept(film)[ASS_FILE] and check(panel).isChecked()

    def test_a_second_click_clears_it(self, panel: TitlePanel, film: Title) -> None:
        select(panel, ASS_STREAM)
        check(panel).click()
        check(panel).click()
        assert kept(film) == [False] * 7 and not check(panel).isChecked()

    def test_every_toggle_is_its_own_step_even_on_one_track(
        self, panel: TitlePanel, doc: ProjectDocument
    ) -> None:
        select(panel, ASS_STREAM)
        steps = doc.undo_stack.count()
        for _ in range(3):
            check(panel).click()
        assert doc.undo_stack.count() == steps + 3

    def test_two_tracks_are_two_steps_and_undo_goes_one_at_a_time(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        select(panel, ASS_STREAM)
        check(panel).click()
        select(panel, ASS_FILE)
        check(panel).click()
        assert kept(film) == [False, False, True, False, True, False, False]
        doc.undo_stack.undo()
        assert kept(film) == [False, False, True, False, False, False, False]
        doc.undo_stack.undo()
        assert kept(film) == [False] * 7

    def test_the_other_tracks_and_the_rest_of_the_track_are_not_touched(
        self, panel: TitlePanel, film: Title
    ) -> None:
        def state() -> list[tuple]:
            return [
                (t.enabled, t.language, t.default, t.color, t.size, t.offset_ms, t.forced)
                for t in film.subtitle_tracks
            ]

        film.subtitle_tracks[ASS_FILE].color = SubtitleColor.YELLOW
        film.subtitle_tracks[ASS_FILE].size = SubtitleSize.LARGE
        before = state()
        select(panel, ASS_FILE)
        check(panel).click()
        assert state() == before

    def test_the_choice_and_an_offset_are_two_changes_of_two_kinds(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        select(panel, ASS_STREAM)
        panel.subtitle_track_box.offset_spin.setValue(1500)
        check(panel).click()
        track = film.subtitle_tracks[ASS_STREAM]
        assert (track.offset_ms, track.keep_styles) == (1500, True)
        doc.undo_stack.undo()  # the choice only
        track = film.subtitle_tracks[ASS_STREAM]  # the undo put another list in the title
        assert (track.offset_ms, track.keep_styles) == (1500, False)


class TestTheOperation:
    def test_a_rank_that_the_title_does_not_have_is_a_key_error_and_pushes_nothing(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        steps = doc.undo_stack.count()
        for rank in (-1, 7, 99):
            with pytest.raises(KeyError):
                ops.set_subtitle_track_keep_styles(doc, film.id, rank, True)
        assert doc.undo_stack.count() == steps

    @pytest.mark.parametrize("value", ["yes", 1, None])
    def test_what_is_not_a_boolean_is_refused_and_pushes_nothing(
        self, doc: ProjectDocument, film: Title, value: object
    ) -> None:
        steps = doc.undo_stack.count()
        with pytest.raises(TrackError):
            ops.set_subtitle_track_keep_styles(doc, film.id, ASS_FILE, value)  # type: ignore[arg-type]
        assert doc.undo_stack.count() == steps and kept(film) == [False] * 7

    def test_the_same_value_pushes_nothing(self, doc: ProjectDocument, film: Title) -> None:
        steps = doc.undo_stack.count()
        ops.set_subtitle_track_keep_styles(doc, film.id, ASS_FILE, False)
        assert doc.undo_stack.count() == steps
        ops.set_subtitle_track_keep_styles(doc, film.id, ASS_FILE, True)
        ops.set_subtitle_track_keep_styles(doc, film.id, ASS_FILE, True)
        assert doc.undo_stack.count() == steps + 1

    def test_a_track_that_is_not_an_ass_one_is_not_refused_the_plan_says_it_has_none_to_keep(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        ops.set_subtitle_track_keep_styles(doc, film.id, SRT_FILE, True)
        assert film.subtitle_tracks[SRT_FILE].keep_styles


class TestNothingIsPushedByShowing:
    """What is shown again is not a choice of the user: a check box that the panel set does not
    push a step, whatever makes the panel read the model again."""

    def test_selecting_rows_pushes_nothing(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        film.subtitle_tracks[ASS_STREAM].keep_styles = True
        film.subtitle_tracks[ASS_FILE].keep_styles = True
        panel.refresh()
        steps = doc.undo_stack.count()
        for row in (ASS_STREAM, ASS_FILE, COPIED, SRT_FILE, IGNORED, CONVERTED, ASS_FILE):
            select(panel, row)
        panel.subtitle_tracks.table.clearSelection()
        assert doc.undo_stack.count() == steps
        assert kept(film) == [False, False, True, False, True, False, False]

    def test_refreshing_and_undoing_other_things_push_nothing(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        film.subtitle_tracks[ASS_STREAM].keep_styles = True
        panel.refresh()
        select(panel, ASS_STREAM)
        ops.set_subtitle_track_language(doc, film.id, SRT_FILE, "ger")
        steps = doc.undo_stack.count()
        panel.refresh()
        doc.undo_stack.undo()
        doc.undo_stack.redo()
        assert doc.undo_stack.count() == steps
        assert film.subtitle_tracks[ASS_STREAM].keep_styles and check(panel).isChecked()

    def test_a_new_title_context_pushes_nothing(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        film.subtitle_tracks[ASS_STREAM].keep_styles = True
        panel.refresh()
        select(panel, ASS_STREAM)
        steps = doc.undo_stack.count()
        panel.set_context(doc, film.id)
        assert doc.undo_stack.count() == steps


class TestTheCell:
    def test_the_tooltip_of_the_disc_column_says_a_track_that_keeps_its_styles_does(
        self, panel: TitlePanel
    ) -> None:
        before = [cell(panel, row) for row in range(7)]
        select(panel, ASS_FILE)
        check(panel).click()
        assert "Styles du fichier gardés (expérimental)" in tip(panel, ASS_FILE)
        assert "jamais essayé sur une platine" in tip(panel, ASS_FILE)
        assert [cell(panel, row) for row in range(7)] == before  # a longer text would widen it

    def test_a_track_that_keeps_nothing_says_nothing_of_it(self, panel: TitlePanel) -> None:
        for row in range(5):
            assert "Styles du fichier gardés" not in tip(panel, row)

    def test_a_track_that_has_no_styles_never_says_it(self, panel: TitlePanel, film: Title) -> None:
        film.subtitle_tracks[SRT_FILE].keep_styles = True  # by hand: the plan says it is ignored
        film.subtitle_tracks[COPIED].keep_styles = True
        panel.refresh()
        assert "Styles du fichier gardés" not in tip(panel, SRT_FILE)
        assert "Styles du fichier gardés" not in tip(panel, COPIED)

    def test_the_look_on_the_second_line_leaves_the_color_out_for_a_track_that_keeps_its_styles(
        self, panel: TitlePanel, film: Title
    ) -> None:
        track = film.subtitle_tracks[ASS_FILE]
        track.color, track.size = SubtitleColor.YELLOW, SubtitleSize.LARGE
        panel.refresh()
        assert cell(panel, ASS_FILE).endswith("jaune, grande")
        track.keep_styles = True
        panel.refresh()
        assert cell(panel, ASS_FILE).endswith("\ngrande")
        assert "jaune" not in cell(panel, ASS_FILE)
        track.size = None
        panel.refresh()
        assert "\n" not in cell(panel, ASS_FILE)  # nothing of its own to say

    def test_it_is_said_in_the_language_of_the_interface(
        self, make_panel: Panel, film: Title, language: None
    ) -> None:
        film.subtitle_tracks[ASS_FILE].keep_styles = True
        assert i18n.install("en") == "en"
        panel = make_panel()
        assert "Styles of the file kept (experimental)" in tip(panel, ASS_FILE)


class TestTheChoiceFollowsItsTrack:
    def test_moving_the_track_moves_its_choice_with_it(
        self, panel: TitlePanel, film: Title
    ) -> None:
        film.subtitle_tracks[ASS_FILE].keep_styles = True
        panel.refresh()
        select(panel, ASS_FILE)
        panel._move_subtitle(ASS_FILE, -1)
        assert film.subtitle_tracks[ASS_FILE - 1].keep_styles
        assert panel.subtitle_tracks.selected_row() == ASS_FILE - 1
        assert check(panel).isChecked()


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it", "pl"])
@pytest.mark.parametrize("row", [COPIED, ASS_FILE])
def test_the_check_box_does_not_widen_the_panel_at_its_narrowest(
    make_panel: Panel, qapp: QApplication, name: str, row: int, language: None
) -> None:
    """At its narrowest the panel (a scroll area) asks for as much horizontal scrolling with the
    check box as without it, in every language: the text of a check box does not wrap, and a
    text that is too long would make the whole panel scroll."""
    assert i18n.install(name) == name
    panel = make_panel()
    panel.resize(panel.minimumWidth(), 1400)
    select(panel, row)
    qapp.processEvents()
    box = panel.subtitle_track_box
    assert box.styles_check.isVisible()
    with_row = panel.horizontalScrollBar().maximum()
    box.styles_check.hide()
    for _ in range(3):
        qapp.processEvents()
    without_row = panel.horizontalScrollBar().maximum()
    assert with_row <= without_row
    assert box.styles_check.minimumSizeHint().width() < panel.viewport().width()
