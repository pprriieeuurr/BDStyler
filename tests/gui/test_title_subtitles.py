"""The "Title" panel: subtitle tracks (SRT files, tracks of the video, at startup)."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFormLayout, QLabel, QStyle

from bdstyler import i18n
from bdstyler.bdmv.plan import SubtitleSource, compile_project
from bdstyler.core import media_import
from bdstyler.core.video_format import apply_video_format
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.gui.track_table import DISC, TRACK
from bdstyler.models import (
    FPS_23_976,
    MediaInfo,
    Project,
    SubtitleStreamInfo,
    Title,
    VideoFormat,
    VideoStreamInfo,
)

from .title_subtitle_support import select


@pytest.fixture
def srt(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    return path


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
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
            SubtitleStreamInfo(index=5, codec="dvd_subtitle", language="ger"),
        ],
    )
    film.subtitle_tracks = media_import.subtitle_tracks_for(film.media)
    return ProjectDocument(sample_project)


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    return doc.project.titles[0]


@pytest.fixture
def panel(doc: ProjectDocument, film: Title) -> TitlePanel:
    widget = TitlePanel()
    doc.titleChanged.connect(widget.on_title_changed)
    widget.set_context(doc, film.id)
    return widget


def cell(panel: TitlePanel, row: int, column: int) -> str:
    item = panel.subtitle_tracks.table.item(row, column)
    assert item is not None
    return item.text()


def options(panel: TitlePanel) -> list[str]:
    combo = panel.default_subtitle_combo
    return [combo.itemText(k) for k in range(combo.count())]


def settle(qapp: QApplication) -> None:
    """Lets the deferred rereading of the table go through."""
    qapp.processEvents()


class TestTable:
    def test_each_track_says_what_it_becomes(self, panel: TitlePanel) -> None:
        assert panel.subtitle_tracks.table.rowCount() == 3
        assert cell(panel, 0, 1) == "#3 · PGS · fre"
        assert [cell(panel, row, 3) for row in range(3)] == [
            "1 · copiée",
            "2 · rendue",
            "3 · convertie",
        ]
        assert options(panel) == [
            "Aucun sous-titre",
            "Piste 1 (fre)",
            "Piste 2 (eng)",
            "Piste 3 (ger)",
        ]
        assert panel.default_subtitle_combo.currentText() == "Aucun sous-titre"

    @pytest.mark.parametrize(
        ("video_format", "picture", "expected"),
        [
            (VideoFormat.HD_1080, (1920, 1080), ["1 · copiée", "2 · rendue", "3 · convertie"]),
            (VideoFormat.HD_1080, (1280, 720), ["ignorée", "1 · rendue", "2 · convertie"]),
            (VideoFormat.HD_720, (1280, 720), ["1 · copiée", "2 · rendue", "3 · convertie"]),
            (VideoFormat.HD_720, (1920, 1080), ["ignorée", "1 · rendue", "2 · convertie"]),
        ],
        ids=["1080-on-1080", "720-on-1080", "720-on-720", "1080-on-720"],
    )
    def test_a_pgs_track_is_copied_only_at_the_picture_size_of_the_disc(
        self,
        doc: ProjectDocument,
        film: Title,
        video_format: VideoFormat,
        picture: tuple[int, int],
        expected: list[str],
    ) -> None:
        assert film.media is not None and film.media.video is not None
        film.media.video = dataclasses.replace(
            film.media.video, width=picture[0], height=picture[1]
        )
        apply_video_format(doc.project, video_format)  # the menus and the rate follow the disc
        widget = TitlePanel()
        widget.set_context(doc, film.id)
        assert [cell(widget, row, 3) for row in range(3)] == expected
        sources = [sub.source for sub in compile_project(doc.project).titles[0].subtitles]
        assert [
            source is SubtitleSource.PGS for source in sources
        ] == [  # the plan reads the same rule
            text.endswith("copiée") for text in expected if text[0].isdigit()
        ]

    def test_a_checked_track_that_cannot_be_burnt_says_so(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        assert film.media is not None
        film.media.subtitles.append(SubtitleStreamInfo(index=6, codec="xsub", language="spa"))
        film.subtitle_tracks = media_import.subtitle_tracks_for(film.media)
        widget = TitlePanel()
        widget.set_context(doc, film.id)
        assert [cell(widget, row, 3) for row in range(4)][3] == "—"  # not checked at import
        ops.set_subtitle_track_enabled(doc, film.id, 3, True)
        widget.refresh()
        assert cell(widget, 3, 3) == "ignorée"
        assert len(options(widget)) == 4  # not offered at startup: the three burned tracks
        item = widget.subtitle_tracks.table.item(3, 3)
        assert item is not None and "XSUB" in item.toolTip() and "DVD" not in item.toolTip()

    def test_unchecking_renumbers(self, panel: TitlePanel, qapp: QApplication) -> None:
        item = panel.subtitle_tracks.table.item(0, 0)
        assert item is not None
        item.setCheckState(Qt.CheckState.Unchecked)
        settle(qapp)
        assert [cell(panel, row, 3) for row in range(3)] == ["—", "1 · rendue", "2 · convertie"]

    def test_an_invalid_language_is_refused_in_the_panel(
        self, panel: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        item = panel.subtitle_tracks.table.item(1, 2)
        assert item is not None
        item.setText("anglais")
        settle(qapp)
        assert "trois lettres" in panel.subtitle_tracks.message.text()
        assert film.subtitle_tracks[1].language == "eng" and cell(panel, 1, 2) == "eng"


class TestFiles:
    def test_adding_an_srt_file(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title, srt: Path
    ) -> None:
        panel.choose_subtitle_files = lambda: [srt]
        panel.add_subtitle_button.click()
        assert panel.subtitle_tracks.table.rowCount() == 4
        assert cell(panel, 3, 1) == "Fichier · film.fr.srt"
        assert (cell(panel, 3, 2), cell(panel, 3, 3)) == ("fre", "4 · rendue")
        assert panel.subtitle_tracks.message.text() == "1 fichier de sous-titres ajouté."
        assert panel.remove_subtitle_button.isEnabled()  # the new row is selected
        doc.undo_stack.undo()
        assert panel.subtitle_tracks.table.rowCount() == 3

    def test_the_same_file_is_not_added_twice(
        self, panel: TitlePanel, film: Title, srt: Path
    ) -> None:
        panel.choose_subtitle_files = lambda: [srt]
        panel.add_subtitle_button.click()
        panel.add_subtitle_button.click()
        assert (
            len(film.subtitle_tracks) == 4
            and panel.subtitle_tracks.message.text() == "Déjà dans la liste."
        )

    def test_a_missing_file_is_flagged(self, panel: TitlePanel, tmp_path: Path) -> None:
        panel.choose_subtitle_files = lambda: [tmp_path / "parti.srt"]
        panel.add_subtitle_button.click()
        assert cell(panel, 3, 1) == "Fichier · parti.srt (introuvable)"

    def test_only_files_can_be_removed(self, panel: TitlePanel, film: Title, srt: Path) -> None:
        panel.subtitle_tracks.table.selectRow(0)
        assert not panel.remove_subtitle_button.isEnabled()
        panel.choose_subtitle_files = lambda: [srt]
        panel.add_subtitle_button.click()
        panel.subtitle_tracks.table.selectRow(3)
        panel.remove_subtitle_button.click()
        assert [t.path for t in film.subtitle_tracks] == [None, None, None]

    def test_moving_a_file_before_the_video_tracks(
        self, panel: TitlePanel, film: Title, srt: Path
    ) -> None:
        panel.choose_subtitle_files = lambda: [srt]
        panel.add_subtitle_button.click()
        for _ in range(3):
            panel.subtitle_tracks.up_button.click()
        assert film.subtitle_tracks[0].path == srt
        assert cell(panel, 0, 3) == "1 · rendue" and not panel.subtitle_tracks.up_button.isEnabled()


class TestAtStart:
    def test_choosing_the_track_shown_at_start(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        combo = panel.default_subtitle_combo
        combo.setCurrentIndex(2)
        combo.activated.emit(2)
        assert [t.default for t in film.subtitle_tracks] == [False, True, False]
        assert compile_project(doc.project).titles[0].default_subtitle == 2
        assert panel.default_subtitle_combo.currentText().startswith("Piste 2")
        doc.undo_stack.undo()
        assert not any(t.default for t in film.subtitle_tracks)

    def test_unchecking_the_start_track_resets_the_choice(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.set_default_subtitle(doc, film.id, 0)
        assert panel.default_subtitle_combo.currentText().startswith("Piste 1")
        ops.set_subtitle_track_enabled(doc, film.id, 0, False)
        assert panel.default_subtitle_combo.currentText() == "Aucun sous-titre"
        assert not film.subtitle_tracks[0].default


def hints(panel: TitlePanel) -> list[str]:
    return [label.text() for label in panel.findChildren(QLabel)]


def tip(panel: TitlePanel, row: int) -> str:
    item = panel.subtitle_tracks.table.item(row, 3)
    assert item is not None
    return item.toolTip()


class TestConvertedTracks:
    """A DVD or DVB picture track is converted to PGS when the disc is compiled (EXPERIMENTAL):
    the table says so, with its tooltip, and the hint under the table too."""

    def test_the_cell_says_converted_and_the_tooltip_says_experimental(
        self, panel: TitlePanel
    ) -> None:
        assert cell(panel, 2, 3) == "3 · convertie"
        text = tip(panel, 2)
        assert text.startswith("Piste 3 du disque : images DVD ou DVB converties en PGS")
        assert "EXPÉRIMENTAL" in text and "jamais essayé sur une platine" in text

    def test_a_copied_and_a_drawn_track_keep_their_own_tooltips(self, panel: TitlePanel) -> None:
        assert tip(panel, 0) == "Piste 1 du disque : flux PGS repris tel quel"
        assert "EXPÉRIMENTAL" not in tip(panel, 1)
        assert tip(panel, 1) == "Piste 2 du disque : texte dessiné en images PGS à la compilation"

    def test_a_track_that_is_unchecked_says_nothing(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.set_subtitle_track_enabled(doc, film.id, 2, False)
        assert cell(panel, 2, 3) == "—" and "converties" not in tip(panel, 2)

    def test_a_converted_track_is_offered_for_the_start_and_numbered_in_the_plan(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        assert options(panel)[3] == "Piste 3 (ger)"
        ops.set_default_subtitle(doc, film.id, 2)
        assert panel.default_subtitle_combo.currentText() == "Piste 3 (ger)"
        title = compile_project(doc.project).titles[0]
        assert title.default_subtitle == 3
        assert title.subtitles[2].source is SubtitleSource.BITMAP

    def test_what_is_not_burned_keeps_saying_so_without_the_picture_formats_of_dvd(
        self, doc: ProjectDocument, film: Title
    ) -> None:
        assert film.media is not None and film.media.video is not None
        film.media.video = dataclasses.replace(film.media.video, width=1280, height=720)
        widget = TitlePanel()
        widget.set_context(doc, film.id)
        assert cell(widget, 0, 3) == "ignorée"  # a PGS made for another picture size
        text = tip(widget, 0)
        assert "PGS d'une autre taille d'image" in text and "XSUB" in text
        assert "DVD" not in text and "pas encore" not in text
        assert cell(widget, 2, 3) == "2 · convertie"  # a picture track is converted at any size

    def test_the_hint_says_that_picture_tracks_are_converted(self, panel: TitlePanel) -> None:
        (hint,) = [text for text in hints(panel) if text.startswith("Les pistes texte")]
        assert "les pistes image (DVD, DVB) sont converties en PGS (expérimental)" in hint
        assert "les pistes PGS sont reprises telles quelles" in hint

    @pytest.mark.parametrize(
        ("name", "cell_text", "tooltip", "hint"),
        [
            (
                "en",
                "3 · converted",
                ("EXPERIMENTAL", "never tried on a player"),
                "image tracks (DVD, DVB) are converted to PGS (experimental)",
            ),
            (
                "de",
                "3 · umgewandelt",
                ("EXPERIMENTELL", "noch nie auf einem Player ausprobiert"),
                "Bildspuren (DVD, DVB) werden in PGS umgewandelt (experimentell)",
            ),
            (
                "es",
                "3 · convertida",
                ("EXPERIMENTAL", "nunca probado en un reproductor"),
                "las pistas de imagen (DVD, DVB) se convierten a PGS (experimental)",
            ),
            (
                "it",
                "3 · convertita",
                ("SPERIMENTALE", "mai provato su un lettore"),
                "le tracce a immagine (DVD, DVB) vengono convertite in PGS (sperimentale)",
            ),
            (
                "pl",
                "3 · przekonwertowana",
                ("EKSPERYMENTALNE", "nigdy niewypróbowane na odtwarzaczu"),
                "ścieżki graficzne (DVD, DVB) są konwertowane na PGS (eksperymentalne)",
            ),
        ],
    )
    def test_it_is_said_in_the_language_of_the_interface(
        self,
        doc: ProjectDocument,
        film: Title,
        language: None,
        name: str,
        cell_text: str,
        tooltip: tuple[str, str],
        hint: str,
    ) -> None:
        assert i18n.install(name) == name
        widget = TitlePanel()
        widget.set_context(doc, film.id)
        assert cell(widget, 2, 3) == cell_text
        assert all(part in tip(widget, 2) for part in tooltip)
        assert any(hint in text for text in hints(widget))


class TestTheParagraphThatClosesTheSection:
    """The settings of a PGS track say two sentences that those of a text track do not. When they
    go, with the selection of another track, the section is measured again: the paragraph that
    closes it keeps all its lines at the width of the panel (it was cut at its foot, with room
    left empty under the table), whatever that width."""

    @pytest.mark.parametrize("width", [320, 380, 450])
    def test_it_keeps_all_its_lines_when_the_sentences_go(
        self, doc: ProjectDocument, film: Title, qapp: QApplication, width: int
    ) -> None:
        widget = TitlePanel()
        widget.set_context(doc, film.id)
        widget.resize(width, 900)
        widget.show()
        qapp.processEvents()
        form = widget.subtitle_track_box.parentWidget().layout()
        assert isinstance(form, QFormLayout)
        closing = form.itemAt(form.rowCount() - 1, QFormLayout.ItemRole.SpanningRole).widget()
        assert isinstance(closing, QLabel)
        for row in (0, 1, 0, 1):  # a PGS track, a text track: the sentences come, then go
            select(widget, row)
            qapp.processEvents()
            assert widget.subtitle_track_box.reason.isVisibleTo(widget) == (row == 0)
            assert closing.height() >= closing.heightForWidth(closing.width()), (row, width)


class TestTheRoomOfConvertedTracks:
    """The word of a converted track ("3 · convertie" and its translations) is longer than that of a
    drawn one ("2 · rendue"): the "On the disc" column takes the difference from the "Track"
    column. At the narrowest the panel can be, in every language, the word is whole, the table
    does not scroll sideways and the panel does not ask for more width, nor scroll further, than
    with a track that is drawn from a text. Measured on the widgets (their own metrics), whatever
    the font.
    """

    @staticmethod
    def narrow(doc: ProjectDocument, film: Title, codec: str, qapp: QApplication) -> TitlePanel:
        """The panel at its minimum width, its third track being a ``codec`` stream."""
        assert film.media is not None
        film.media.subtitles[2] = SubtitleStreamInfo(index=5, codec=codec, language="ger")
        film.subtitle_tracks = media_import.subtitle_tracks_for(film.media)
        widget = TitlePanel()
        widget.set_context(doc, film.id)
        widget.resize(widget.minimumWidth(), 900)
        widget.show()
        qapp.processEvents()
        return widget

    @pytest.mark.parametrize("name", i18n.available_languages())
    def test_the_word_is_whole_and_the_panel_does_not_get_wider(
        self,
        doc: ProjectDocument,
        film: Title,
        qapp: QApplication,
        language: None,
        name: str,
    ) -> None:
        self.check(doc, film, qapp, name)

    @pytest.mark.parametrize("name", i18n.available_languages())
    def test_it_holds_in_a_font_as_wide_as_dejavu_sans(
        self,
        wider_font: None,
        doc: ProjectDocument,
        film: Title,
        qapp: QApplication,
        language: None,
        name: str,
    ) -> None:
        """What holds with Segoe UI must hold where the font is wider, as on Linux: the title of
        the first column ("Masterizzata" in Italian, which holds a box) is what gives way, not
        the word of the track."""
        self.check(doc, film, qapp, name)

    def check(self, doc: ProjectDocument, film: Title, qapp: QApplication, name: str) -> None:
        assert i18n.install(name) == name
        converted = self.narrow(doc, film, "dvd_subtitle", qapp)
        drawn = self.narrow(doc, film, "subrip", qapp)  # same rows, same scroll bar
        try:
            assert cell(converted, 2, 3) != cell(drawn, 2, 3)  # the word that is measured
            table = converted.subtitle_tracks.table
            header = table.horizontalHeader()
            margin = table.style().pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin) + 1
            wanted = table.fontMetrics().horizontalAdvance(cell(converted, 2, 3)) + 2 * margin
            assert header.sectionSize(DISC) >= wanted  # the word is not cut
            assert header.sectionSize(TRACK) >= header.minimumSectionSize()
            assert not table.horizontalScrollBar().isVisible()
            content, reference = converted.widget(), drawn.widget()
            assert content is not None and reference is not None
            assert content.minimumSizeHint().width() <= reference.minimumSizeHint().width()
            assert converted.minimumWidth() == drawn.minimumWidth()
            # the panel scrolls sideways where another part of it needs more than 310 px (German)
            scrolled, reference_scrolled = (
                converted.horizontalScrollBar(),
                drawn.horizontalScrollBar(),
            )
            assert scrolled.maximum() <= reference_scrolled.maximum()
        finally:
            converted.close()
            drawn.close()
