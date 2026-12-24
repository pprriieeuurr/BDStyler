"""The look of one subtitle track in the "Title" panel: the lists under the table, the "On the disc"
cell that says it, and one step to undo for each choice.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.core import media_import
from bdstyler.core.project_io import project_to_dict
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import (
    FPS_23_976,
    MediaInfo,
    Project,
    SubtitleColor,
    SubtitleSize,
    SubtitleStreamInfo,
    SubtitleTrack,
    Title,
    VideoStreamInfo,
)

Panel = Callable[..., TitlePanel]
Choose = Callable[..., None]

#: The rows of the table: a PGS track of the video, a text track of it, an SRT file, a format that
#: is not burned (XSUB) and a picture track of a DVD (converted).
COPIED, TEXT, FILE, IGNORED, CONVERTED = 0, 1, 2, 3, 4


@pytest.fixture
def film(sample_project: Project, tmp_path: Path) -> Title:
    srt = tmp_path / "film.fr.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    film = sample_project.titles[0]
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0, codec="h264", width=1920, height=1080, frame_rate=FPS_23_976
        ),
        subtitles=[
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="fre"),
            SubtitleStreamInfo(index=4, codec="subrip", language="eng"),
            SubtitleStreamInfo(index=5, codec="xsub", language="ger"),
            SubtitleStreamInfo(index=6, codec="dvd_subtitle", language="ita"),
        ],
    )
    film.subtitle_tracks = [
        *media_import.subtitle_tracks_for(film.media),
        SubtitleTrack(path=srt, language="spa", label=srt.name),
    ]
    # the order of the rows: PGS, text, XSUB, DVD, file; put the file third, the DVD last
    film.subtitle_tracks[2:] = [
        film.subtitle_tracks[4],
        film.subtitle_tracks[2],
        film.subtitle_tracks[3],
    ]
    film.subtitle_tracks[IGNORED].enabled = True  # checked, but not a format that is burned
    return film


def cell(panel: TitlePanel, row: int, column: int = 3) -> str:
    item = panel.subtitle_tracks.table.item(row, column)
    assert item is not None
    return item.text()


def tip(panel: TitlePanel, row: int) -> str:
    item = panel.subtitle_tracks.table.item(row, 3)
    assert item is not None
    return item.toolTip()


def look(film: Title, row: int) -> tuple[SubtitleColor | None, SubtitleSize | None]:
    track = film.subtitle_tracks[row]
    return track.color, track.size


def lists(panel: TitlePanel) -> tuple[object, object]:
    box = panel.subtitle_track_box
    return (
        box.color_combo.value_at(box.color_combo.currentIndex()),
        box.size_combo.value_at(box.size_combo.currentIndex()),
    )


@pytest.fixture
def panel(make_panel: Panel) -> TitlePanel:
    return make_panel()


class TestTheLists:
    def test_the_rows_are_what_the_fixture_says(self, panel: TitlePanel) -> None:
        assert [cell(panel, row) for row in range(5)] == [
            "1 · copiée",
            "2 · rendue",
            "3 · rendue",
            "ignorée",
            "4 · convertie",
        ]

    def test_without_a_selected_track_they_are_disabled(self, panel: TitlePanel) -> None:
        box = panel.subtitle_track_box
        assert panel.subtitle_tracks.selected_row() is None
        assert not box.color_combo.isEnabled() and not box.size_combo.isEnabled()
        assert box.reason.isHidden()

    @pytest.mark.parametrize("row", [TEXT, FILE])
    def test_a_track_that_is_drawn_can_be_given_a_look(self, panel: TitlePanel, row: int) -> None:
        panel.subtitle_tracks.table.selectRow(row)
        box = panel.subtitle_track_box
        assert box.color_combo.isEnabled() and box.size_combo.isEnabled()
        assert lists(panel) == (None, None) and box.reason.isHidden()

    def test_a_copied_track_keeps_its_look_and_says_so(self, panel: TitlePanel) -> None:
        panel.subtitle_tracks.table.selectRow(COPIED)
        box = panel.subtitle_track_box
        assert not box.color_combo.isEnabled() and not box.size_combo.isEnabled()
        assert box.reason.isVisible()
        assert "reprise telle quelle" in box.reason.text()
        assert "garde l'aspect qu'elle a" in box.reason.text()

    def test_a_converted_track_keeps_its_pictures_and_says_so(self, panel: TitlePanel) -> None:
        panel.subtitle_tracks.table.selectRow(CONVERTED)
        box = panel.subtitle_track_box
        assert not box.color_combo.isEnabled() and not box.size_combo.isEnabled()
        assert box.reason.isVisible()
        assert "convertie en PGS avec ses couleurs" in box.reason.text()
        assert "ne peut pas changer son aspect" in box.reason.text()

    def test_no_look_can_be_chosen_for_a_converted_track_but_one_can_for_a_text_track(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        """A key pressed on a list that is enabled moves it and pushes a step; on the lists of a
        converted track, which are disabled, nothing happens, and nothing is pushed."""
        box = panel.subtitle_track_box
        panel.subtitle_tracks.table.selectRow(TEXT)
        steps = doc.undo_stack.count()
        QTest.keyClick(box.color_combo, Qt.Key.Key_Down)
        assert doc.undo_stack.count() == steps + 1 and look(film, TEXT)[0] is not None
        panel.subtitle_tracks.table.selectRow(CONVERTED)
        steps = doc.undo_stack.count()
        for combo in (box.color_combo, box.size_combo):
            QTest.keyClick(combo, Qt.Key.Key_Down)
        assert doc.undo_stack.count() == steps
        assert look(film, CONVERTED) == (None, None)

    def test_what_a_converted_track_holds_of_a_look_stays_but_is_not_announced(
        self, panel: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        """The plan drops it (with a warning), the table does not announce it, and unticking and
        ticking the track does not lose it: it is what the project file holds."""
        film.subtitle_tracks[CONVERTED].color = SubtitleColor.YELLOW
        panel.refresh()
        assert cell(panel, CONVERTED) == "4 · convertie"
        assert "Aspect propre" not in tip(panel, CONVERTED)
        panel.subtitle_tracks.table.selectRow(CONVERTED)
        assert lists(panel)[0] is SubtitleColor.YELLOW  # still what the project holds
        assert not panel.subtitle_track_box.color_combo.isEnabled()
        for state in (Qt.CheckState.Unchecked, Qt.CheckState.Checked):
            item = panel.subtitle_tracks.table.item(CONVERTED, 0)
            assert item is not None
            item.setCheckState(state)
            qapp.processEvents()
        assert look(film, CONVERTED) == (SubtitleColor.YELLOW, None)
        assert not panel.subtitle_track_box.color_combo.isEnabled()

    def test_a_track_that_is_not_burned_at_all_cannot_be_given_one_either(
        self, panel: TitlePanel
    ) -> None:
        panel.subtitle_tracks.table.selectRow(IGNORED)
        box = panel.subtitle_track_box
        assert not box.color_combo.isEnabled() and not box.size_combo.isEnabled()
        assert box.reason.isHidden()  # the table already says "ignorée"

    def test_a_track_that_is_not_checked_shows_its_look_disabled(
        self, panel: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        film.subtitle_tracks[TEXT].color = SubtitleColor.YELLOW
        panel.refresh()
        panel.subtitle_tracks.table.selectRow(TEXT)
        assert panel.subtitle_track_box.color_combo.isEnabled()
        item = panel.subtitle_tracks.table.item(TEXT, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Unchecked)
        qapp.processEvents()
        assert panel.subtitle_tracks.selected_row() == TEXT
        assert not panel.subtitle_track_box.color_combo.isEnabled()
        assert lists(panel)[0] is SubtitleColor.YELLOW  # still what the project holds
        item = panel.subtitle_tracks.table.item(TEXT, 0)  # the table was filled again
        assert item is not None
        item.setCheckState(Qt.CheckState.Checked)
        qapp.processEvents()
        assert panel.subtitle_track_box.color_combo.isEnabled()
        assert look(film, TEXT) == (SubtitleColor.YELLOW, None)  # the choice was never lost

    def test_the_lists_follow_the_selection(self, panel: TitlePanel, film: Title) -> None:
        film.subtitle_tracks[TEXT].color = SubtitleColor.YELLOW
        film.subtitle_tracks[FILE].size = SubtitleSize.SMALL
        panel.refresh()
        panel.subtitle_tracks.table.selectRow(TEXT)
        assert lists(panel) == (SubtitleColor.YELLOW, None)
        panel.subtitle_tracks.table.selectRow(FILE)
        assert lists(panel) == (None, SubtitleSize.SMALL)
        panel.subtitle_tracks.table.clearSelection()
        assert lists(panel) == (None, None)
        assert not panel.subtitle_track_box.color_combo.isEnabled()


class TestChoosing:
    def test_a_color_is_one_step_to_undo_with_its_text(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument, choose_look: Choose
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        steps = doc.undo_stack.count()
        choose_look(panel, color=SubtitleColor.YELLOW)
        assert look(film, TEXT) == (SubtitleColor.YELLOW, None)
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Aspect d'une piste de sous-titres"
        assert panel.subtitle_tracks.selected_row() == TEXT  # the track stays selected
        assert lists(panel) == (SubtitleColor.YELLOW, None)
        doc.undo_stack.undo()
        assert look(film, TEXT) == (None, None)
        assert lists(panel) == (None, None)  # the lists are shown again from the model
        doc.undo_stack.redo()
        assert look(film, TEXT) == (SubtitleColor.YELLOW, None)
        assert lists(panel) == (SubtitleColor.YELLOW, None)

    def test_a_size_keeps_the_color_and_is_another_step(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument, choose_look: Choose
    ) -> None:
        panel.subtitle_tracks.table.selectRow(FILE)
        choose_look(panel, color=SubtitleColor.YELLOW)
        steps = doc.undo_stack.count()
        choose_look(panel, size=SubtitleSize.LARGE)
        assert look(film, FILE) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)
        assert doc.undo_stack.count() == steps + 1
        doc.undo_stack.undo()
        assert look(film, FILE) == (SubtitleColor.YELLOW, None)  # only the size is undone

    def test_the_disc_s_entry_gives_the_look_of_the_disc_back(
        self, panel: TitlePanel, film: Title, choose_look: Choose
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        choose_look(panel, color=SubtitleColor.WHITE, size=SubtitleSize.SMALL)
        assert look(film, TEXT) == (SubtitleColor.WHITE, SubtitleSize.SMALL)
        choose_look(panel, color=None)
        assert look(film, TEXT) == (None, SubtitleSize.SMALL)
        choose_look(panel, size=None)
        assert look(film, TEXT) == (None, None)

    def test_choosing_what_the_track_already_has_pushes_nothing(
        self, panel: TitlePanel, doc: ProjectDocument, choose_look: Choose
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        steps = doc.undo_stack.count()
        choose_look(panel, color=None, size=None)
        assert doc.undo_stack.count() == steps

    def test_the_choice_is_for_the_track_selected_only(
        self, panel: TitlePanel, film: Title, choose_look: Choose
    ) -> None:
        panel.subtitle_tracks.table.selectRow(FILE)
        choose_look(panel, color=SubtitleColor.YELLOW, size=SubtitleSize.LARGE)
        assert [look(film, row) for row in range(5)] == [
            (None, None),
            (None, None),
            (SubtitleColor.YELLOW, SubtitleSize.LARGE),
            (None, None),
            (None, None),
        ]

    def test_a_choice_made_elsewhere_is_shown_when_the_track_is_selected(
        self, panel: TitlePanel, film: Title, doc: ProjectDocument
    ) -> None:
        """An undo step of the panel's own kind, pushed by something else (the Android-less
        desktop has the operation only): the panel reads itself again from the model.
        """
        ops.set_subtitle_track_look(
            doc, film.id, TEXT, color=SubtitleColor.YELLOW, size=SubtitleSize.SMALL
        )
        panel.subtitle_tracks.table.selectRow(TEXT)
        assert lists(panel) == (SubtitleColor.YELLOW, SubtitleSize.SMALL)


class TestTheCell:
    def test_a_track_with_nothing_of_its_own_says_what_it_always_said(
        self, panel: TitlePanel
    ) -> None:
        assert cell(panel, TEXT) == "2 · rendue"
        assert (
            tip(panel, TEXT) == "Piste 2 du disque : texte dessiné en images PGS à la compilation"
        )

    def test_the_look_of_its_own_is_said_on_a_second_line_and_in_the_tooltip(
        self, panel: TitlePanel, film: Title, choose_look: Choose
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        choose_look(panel, color=SubtitleColor.YELLOW, size=SubtitleSize.LARGE)
        assert cell(panel, TEXT) == "2 · rendue\njaune, grande"
        assert "Piste 2 du disque : texte dessiné en images PGS à la compilation" in tip(
            panel, TEXT
        )
        assert "Aspect propre à cette piste : jaune, grande (le reste suit le disque)." in tip(
            panel, TEXT
        )
        assert cell(panel, FILE) == "3 · rendue"  # the other track is not concerned

    def test_the_row_grows_with_the_second_line_and_comes_back_without_it(
        self, panel: TitlePanel, doc: ProjectDocument, choose_look: Choose
    ) -> None:
        """A row that keeps the height of one line cuts the second one: "2 · rendue…" was all that
        was read of the look of a track."""
        table = panel.subtitle_tracks.table
        usual = table.rowHeight(TEXT)
        line = table.fontMetrics().lineSpacing()
        panel.subtitle_tracks.table.selectRow(TEXT)
        choose_look(panel, color=SubtitleColor.YELLOW)  # one step to undo
        assert cell(panel, TEXT) == "2 · rendue\njaune"
        assert table.rowHeight(TEXT) >= usual + line
        assert table.rowHeight(FILE) == usual  # the other track is not concerned
        doc.undo_stack.undo()
        assert table.rowHeight(TEXT) == usual
        doc.undo_stack.redo()
        assert table.rowHeight(TEXT) >= usual + line
        choose_look(panel, color=None)
        assert table.rowHeight(TEXT) == usual

    def test_each_of_the_two_is_said_alone(self, panel: TitlePanel, choose_look: Choose) -> None:
        panel.subtitle_tracks.table.selectRow(FILE)
        choose_look(panel, size=SubtitleSize.SMALL)
        assert cell(panel, FILE) == "3 · rendue\npetite"
        choose_look(panel, size=None, color=SubtitleColor.WHITE)
        assert cell(panel, FILE) == "3 · rendue\nblanche"

    def test_a_copied_track_does_not_say_a_look_it_does_not_have(
        self, panel: TitlePanel, film: Title
    ) -> None:
        """The plan drops it (with a warning), so the table does not announce it."""
        film.subtitle_tracks[COPIED].color = SubtitleColor.YELLOW
        panel.refresh()
        assert cell(panel, COPIED) == "1 · copiée"
        assert "Aspect propre" not in tip(panel, COPIED)

    def test_the_look_is_said_in_the_language_of_the_interface(
        self, make_panel: Panel, film: Title, language: None
    ) -> None:
        film.subtitle_tracks[TEXT].color = SubtitleColor.YELLOW
        film.subtitle_tracks[TEXT].size = SubtitleSize.LARGE
        assert i18n.install("en") == "en"
        panel = make_panel()
        assert cell(panel, TEXT) == "2 · rendered\nyellow, large"
        assert "This track's own look: yellow, large" in tip(panel, TEXT)


class TestTheTrackKeepsItsLook:
    def test_unticking_and_ticking_the_track_keeps_it(
        self, panel: TitlePanel, film: Title, qapp: QApplication, choose_look: Choose
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        choose_look(panel, color=SubtitleColor.YELLOW, size=SubtitleSize.LARGE)
        item = panel.subtitle_tracks.table.item(TEXT, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Unchecked)
        qapp.processEvents()
        assert cell(panel, TEXT) == "—"
        item = panel.subtitle_tracks.table.item(TEXT, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Checked)
        qapp.processEvents()
        assert cell(panel, TEXT) == "2 · rendue\njaune, grande"
        assert look(film, TEXT) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)

    def test_moving_the_track_takes_the_look_with_it(
        self, panel: TitlePanel, film: Title, qapp: QApplication, choose_look: Choose
    ) -> None:
        panel.subtitle_tracks.table.selectRow(TEXT)
        choose_look(panel, color=SubtitleColor.YELLOW)
        panel._move_subtitle(TEXT, 1)  # the arrow of the table
        qapp.processEvents()
        assert look(film, FILE) == (SubtitleColor.YELLOW, None)
        assert panel.subtitle_tracks.selected_row() == FILE
        assert lists(panel) == (SubtitleColor.YELLOW, None)
        assert cell(panel, FILE) == "3 · rendue\njaune"

    def test_the_look_is_what_the_project_file_holds(
        self, panel: TitlePanel, doc: ProjectDocument, choose_look: Choose
    ) -> None:
        panel.subtitle_tracks.table.selectRow(FILE)
        choose_look(panel, color=SubtitleColor.YELLOW, size=SubtitleSize.LARGE)
        saved = project_to_dict(doc.project)["project"]["titles"][0]["subtitle_tracks"]
        assert [(track["color"], track["size"]) for track in saved] == [
            (None, None),
            (None, None),
            ("yellow", "large"),
            (None, None),
            (None, None),
        ]


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it", "pl"])
def test_the_box_does_not_make_the_panel_wider(
    qapp: QApplication, make_panel: Panel, name: str, language: None
) -> None:
    """The panel has no room to spare: whatever the language, the room that its content asks for
    is that of the rest (the box adds height, never width).
    """
    assert i18n.install(name) == name
    panel = make_panel()
    panel.subtitle_tracks.table.selectRow(TEXT)
    qapp.processEvents()
    with_box = panel.content.minimumSizeHint().width()
    panel.subtitle_track_box.hide()
    qapp.processEvents()
    assert with_box == panel.content.minimumSizeHint().width()
    assert panel.subtitle_track_box.minimumSizeHint().width() <= with_box
