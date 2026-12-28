"""The table of tracks shared by the audio and subtitle lists of the "Title" panel."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace

import pytest
from PySide6.QtCore import QEvent, QObject, QRect, Qt
from PySide6.QtGui import QTextDocument, QTextLayout, QTextOption
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QPushButton,
    QScrollArea,
    QStyle,
    QStyleOptionViewItem,
)

from bdstyler.gui.track_table import CHECK, DISC, LANGUAGE, TRACK, TrackRow, TrackTable

ROWS = [
    TrackRow(
        burned=True,
        name="#1 · AC-3",
        language="fre",
        disc="1 · copiée",
        name_tip="VF",
        disc_tip="Piste 1 du disque",
        burn_tip="Graver le flux #1",
    ),
    TrackRow(burned=False, name="#2 · DTS", language="eng", disc="2 · copiée", disc_tip="Piste 2"),
    TrackRow(burned=True, name="Fichier · film.srt", language="ger", disc="2 · rendue"),
]


def test_the_tooltip_of_a_track_shows_its_name_as_written(qapp: QApplication) -> None:
    table = TrackTable()
    name = "<i>Commentary</i> <2>"
    table.set_rows([TrackRow(True, "#1 · AC-3", "eng", disc="1", name_tip=name)])
    document = QTextDocument()
    document.setHtml(table.table.item(0, TRACK).toolTip())
    assert document.toPlainText() == name
    table.close()


@pytest.fixture
def tracks(qapp: QApplication) -> Iterator[TrackTable]:
    widget = TrackTable()
    widget.set_rows(ROWS)
    yield widget
    widget.close()


@pytest.fixture
def calls(tracks: TrackTable) -> list[tuple[object, ...]]:
    """Every signal of the table, in order."""
    seen: list[tuple[object, ...]] = []
    tracks.burnToggled.connect(lambda row, burned: seen.append(("burn", row, burned)))
    tracks.languageEdited.connect(lambda row, text: seen.append(("language", row, text)))
    tracks.moveRequested.connect(lambda row, delta: seen.append(("move", row, delta)))
    tracks.selectionChanged.connect(lambda: seen.append(("selection",)))
    return seen


def cell(tracks: TrackTable, row: int, column: int) -> str:
    item = tracks.table.item(row, column)
    assert item is not None
    return item.text()


def tip(tracks: TrackTable, row: int, column: int) -> str:
    item = tracks.table.item(row, column)
    assert item is not None
    return item.toolTip()


def checked(tracks: TrackTable, row: int) -> bool:
    item = tracks.table.item(row, CHECK)
    assert item is not None
    return item.checkState() == Qt.CheckState.Checked


def painted_name(tracks: TrackTable, row: int) -> str:
    """The name of the track of ``row`` as it is drawn, whose spaces may differ from its text."""
    option = QStyleOptionViewItem()
    delegate = tracks.table.itemDelegateForColumn(TRACK)
    index = tracks.table.model().index(row, TRACK)
    option.rect = tracks.table.visualRect(index)  # as the view asks for the cell it paints
    delegate.initStyleOption(option, index)
    return str(option.text)


class TestTheHeader:
    """The column of the boxes has no title, which took the room of the names of the tracks, and
    the last column a short one: their tooltips and names for a screen reader say what they are."""

    def test_what_the_titles_do_not_say_is_in_their_tooltips(self, tracks: TrackTable) -> None:
        check = tracks.table.horizontalHeaderItem(CHECK)
        disc = tracks.table.horizontalHeaderItem(DISC)
        assert check is not None and disc is not None
        assert check.text() == "" and check.toolTip() == "Gravée sur le disque"
        assert check.data(Qt.ItemDataRole.AccessibleTextRole) == "Gravée sur le disque"
        assert disc.text() == "Disque"
        assert disc.toolTip() == "Numéro de la piste sur le disque, et ce qu'elle y devient"

    def test_a_box_has_a_name_for_a_screen_reader(self, tracks: TrackTable) -> None:
        item = tracks.table.item(0, CHECK)
        assert item is not None
        assert item.data(Qt.ItemDataRole.AccessibleTextRole) == "Gravée"


class TestALongName:
    """The name of a sound, with its bit rate, is far longer than a narrow panel gives the
    "Track" column: it goes on to the next lines, and its row grows with it."""

    NAME = "#1 · AC-3 5.1 · 640 kb/s · 48 kHz"
    LONG = TrackRow(True, NAME, "fre", disc="1 · copiée")

    @pytest.fixture
    def shown(self, qapp: QApplication) -> Iterator[TrackTable]:
        widget = TrackTable()
        widget.set_rows([self.LONG, TrackRow(True, "#2 · DTS", "eng", disc="2 · copiée")])
        widget.resize(300, 400)
        widget.show()
        qapp.processEvents()
        yield widget
        widget.close()

    def test_the_whole_name_has_room_on_the_lines_of_its_row(self, shown: TrackTable) -> None:
        table = shown.table
        margin = table.style().pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin) + 1
        area = QRect(0, 0, table.columnWidth(TRACK) - 2 * margin - 1, 10_000)
        flags = Qt.TextFlag.TextWordWrap
        drawn = table.fontMetrics().boundingRect(area, flags, painted_name(shown, 0))
        assert drawn.width() <= area.width() and drawn.height() <= table.rowHeight(0)
        assert table.rowHeight(0) > table.rowHeight(1)  # a short name keeps one line
        assert cell(shown, 0, TRACK) == self.NAME  # the text itself is not changed

    def test_a_number_stays_on_the_line_of_its_unit(self, shown: TrackTable) -> None:
        drawn = painted_name(shown, 0)
        assert "640\u00a0kb/\ufeffs" in drawn and "48\u00a0kHz" in drawn

    def test_a_unit_is_never_cut_in_two(self, shown: TrackTable) -> None:
        """Qt breaks a line after a "/": "448 kb/" went on to "s · 48 kHz"."""
        text = painted_name(shown, 0)
        for width in range(40, 300):
            layout = QTextLayout(text, shown.table.font())
            option = layout.textOption()
            option.setWrapMode(QTextOption.WrapMode.WordWrap)  # as a cell is painted
            layout.setTextOption(option)
            layout.beginLayout()
            lines = []
            while (line := layout.createLine()).isValid():
                line.setLineWidth(width)
                lines.append(text[line.textStart() : line.textStart() + line.textLength()])
            layout.endLayout()
            assert not any(line.rstrip().endswith("/") for line in lines[:-1]), (width, lines)

    def test_the_row_comes_back_to_one_line_with_the_room(
        self, shown: TrackTable, qapp: QApplication
    ) -> None:
        shown.resize(900, 400)
        qapp.processEvents()
        assert shown.table.rowHeight(0) == shown.table.rowHeight(1)

    def test_a_few_tracks_are_read_without_scrolling_the_table(self, qapp: QApplication) -> None:
        panel = QScrollArea()  # as the panel of a title, which gives its parts their least height
        panel.setWidgetResizable(True)
        tracks = TrackTable()
        tracks.set_rows([self.LONG] * 4)
        panel.setWidget(tracks)
        panel.resize(300, 150)
        panel.show()
        for _ in range(3):  # the layout grows the table, then the table drops its scroll bar
            qapp.processEvents()
        assert not tracks.table.verticalScrollBar().isVisible()
        panel.close()


class TestTheNameOfAFile:
    """The name of a subtitle file, words joined by dots or underscores, has no space to wrap at:
    it goes on after its separators, and the dot of a number stays with its number."""

    NAME = "Fichier · Holiday.in.Greece.2025.1080p.director's.commentary.fr.forced.srt"

    @pytest.mark.parametrize(
        "name",
        [NAME, "Fichier · vacances_en_Grece_2025_version_longue_commentee_fr.ass"],
        ids=["dots", "underscores"],
    )
    def test_it_is_read_on_the_lines_of_its_row(self, qapp: QApplication, name: str) -> None:
        widget = TrackTable()
        widget.set_rows([TrackRow(True, name, "fre", disc="1 · rendue")])
        widget.resize(480, 400)
        widget.show()
        qapp.processEvents()
        table = widget.table
        margin = table.style().pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin) + 1
        area = QRect(0, 0, table.columnWidth(TRACK) - 2 * margin - 1, 10_000)
        drawn = table.fontMetrics().boundingRect(
            area, Qt.TextFlag.TextWordWrap, painted_name(widget, 0)
        )
        assert drawn.width() <= area.width()  # no word is wider than the column: none is cut
        assert table.rowHeight(0) >= min(drawn.height(), 3 * table.fontMetrics().lineSpacing())
        assert cell(widget, 0, TRACK) == name  # the text itself is not changed
        widget.close()

    @pytest.mark.parametrize(
        ("name", "painted"),
        [
            (
                "Fichier · Film.2.5.AC-3.5.1.fr_FR.srt",
                "Fichier · Film.|2.5.|AC-3.5.1.|fr_|FR.|srt",
            ),
            ("#1 · AC-3 5.1 · DTS-HD MA 7.1", "#1 · AC-3 5.1 · DTS-HD MA 7.1"),
            (
                "Fichier · Serie.S01E02.2019.720p.fr.srt",
                "Fichier · Serie.|S01E02.|2019.|720p.|fr.|srt",
            ),
            (
                "Fichier · Film.2021.H.264.x.265.fr.23.976.srt",
                "Fichier · Film.|2021.|H.264.|x.265.|fr.|23.976.|srt",
            ),
            (
                "Fichier · Shrek.2.2004.1080p.srt",
                "Fichier · Shrek.|2.|2004.|1080p.|srt",
            ),
        ],
        ids=["file", "sound", "episode", "codecs", "sequel"],
    )
    def test_where_it_may_go_on(self, qapp: QApplication, name: str, painted: str) -> None:
        widget = TrackTable()
        widget.set_rows([TrackRow(True, name, "fre")])
        assert painted_name(widget, 0).replace("\u200b", "|") == painted
        widget.close()


class TestTheRoomOfTheNames:
    """A sound with its bit rate is read in the panel as it is at most window sizes, where its
    name was cut after "AC-3 5.1": what "Disc" says goes on to a second line, and the box takes
    no more than its own room.
    """

    ROWS = (
        TrackRow(True, "#1 · AC-3 5.1 · 448 kb/s · 48 kHz", "fre", disc="1 · copiée"),
        TrackRow(True, "#4 · AAC stéréo · 160 kb/s · 48 kHz", "spa", disc="4 · AC-3 stéréo"),
        TrackRow(True, "#5 · AC-3 stéréo · 192 kb/s · 48 kHz", "eng", disc="5 · copiée"),
        TrackRow(True, "#7 · SRT · eng", "eng", disc="6 · renderizada"),  # one long word
    )

    @pytest.fixture
    def shown(self, qapp: QApplication) -> Iterator[TrackTable]:
        widget = TrackTable()
        widget.set_rows(self.ROWS)
        widget.resize(276, 500)  # the table of the panel at its narrowest, beside its scroll bar
        widget.show()
        qapp.processEvents()
        yield widget
        widget.close()

    @staticmethod
    def drawn(tracks: TrackTable, row: int, column: int) -> tuple[QRect, QRect]:
        """The room that the cell gives its text, and the room that the text takes in it."""
        option = QStyleOptionViewItem()
        delegate = tracks.table.itemDelegateForColumn(column) or tracks.table.itemDelegate()
        index = tracks.table.model().index(row, column)
        option.rect = tracks.table.visualRect(index)  # as the view asks for the cell it paints
        delegate.initStyleOption(option, index)
        margin = tracks.table.style().pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin) + 1
        area = QRect(0, 0, tracks.table.columnWidth(column) - 2 * margin - 1, 10_000)
        flags = Qt.TextFlag.TextWordWrap
        return area, tracks.table.fontMetrics().boundingRect(area, flags, option.text)

    @pytest.mark.parametrize("column", [TRACK, DISC], ids=["the name", "what Disc says"])
    def test_every_word_is_read(self, shown: TrackTable, column: int) -> None:
        lines = shown.table.fontMetrics().lineSpacing()
        for row in range(len(self.ROWS)):
            area, text = self.drawn(shown, row, column)
            assert text.width() <= area.width(), row
            # lines, not pixels: a line may be a pixel taller than the spacing of the font
            assert text.height() <= shown.table.rowHeight(row), row
            assert round(text.height() / lines) <= 3, row

    def test_no_name_is_cut_by_what_holds_its_numbers_and_units(self, qapp: QApplication) -> None:
        """Held in one piece, "192 kb/s" took "48 kHz" to a fourth line, which is cut, at widths
        where the plain text of the name takes three: the default width of the panel among them.
        """
        rows = (
            TrackRow(True, "#1 · DTS-HD MA 7.1 · 4000 kb/s · 48 kHz", "eng", disc="1 · DTS-HD MA"),
            TrackRow(True, "#2 · AC-3 stéréo · 192 kb/s · 48 kHz", "eng", disc="2 · copiée"),
            TrackRow(True, "#3 · AC-3 5.1 · 448 kb/s · 48 kHz", "fre", disc="3 · copiée"),
        )
        widget = TrackTable()
        widget.set_rows(rows)
        widget.show()
        table = widget.table
        margin = table.style().pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin) + 1
        delegate = table.itemDelegateForColumn(TRACK)
        metrics = table.fontMetrics()

        def asked(row: int) -> str:
            """The text of the name of ``row``, as the view asks for the cell that it paints."""
            index = table.model().index(row, TRACK)
            option = QStyleOptionViewItem()
            option.rect = table.visualRect(index)
            delegate.initStyleOption(option, index)
            return str(option.text)

        cut = []
        for width in range(260, 460):
            widget.resize(width, 500)
            qapp.processEvents()
            area = QRect(0, 0, table.columnWidth(TRACK) - 2 * margin - 1, 10_000)
            for row, track in enumerate(rows):
                plain, drawn = (
                    round(
                        metrics.boundingRect(area, Qt.TextFlag.TextWordWrap, text).height()
                        / metrics.lineSpacing()
                    )
                    for text in (track.name, asked(row))
                )
                if plain <= 3 < drawn:
                    cut.append((width, row))
        assert not cut, cut[:8]
        widget.resize(900, 500)
        qapp.processEvents()
        assert "4000\u00a0kb/\ufeffs" in asked(0)  # with the room, a number stays with its unit
        widget.close()

    def test_the_columns_settle_when_the_rows_need_a_scroll_bar(self, qapp: QApplication) -> None:
        """The bar narrows the room: where "Disc" then gave its own to a name, the rows got
        shorter, the bar left, "Disc" took its room again, without end.
        """

        class Resizes(QObject):
            seen = 0

            def eventFilter(self, watched: QObject, event: QEvent) -> bool:
                self.seen += event.type() == QEvent.Type.Resize
                return False

        def settle() -> None:
            for _ in range(10):
                qapp.processEvents()

        rows = [
            replace(row, name=row.name.replace("#", f"#{n}")) for n in range(2) for row in self.ROWS
        ]
        for width in range(260, 340, 3):
            tracks, resizes = TrackTable(), Resizes()
            tracks.set_rows(rows)
            tracks.table.viewport().installEventFilter(resizes)
            tracks.resize(width, 900)
            tracks.show()
            settle()
            before = resizes.seen
            settle()
            assert resizes.seen == before, width
            tracks.close()

    def test_rows_given_again_out_of_sight_keep_their_columns(self, qapp: QApplication) -> None:
        """As after an Undo on another tab: told by whether the bar of a tall table is seen, its
        room was taken twice, and "Disc" kept a second line until the panel was resized.
        """
        rows = [
            replace(row, name=row.name.replace("#", f"#{n}")) for n in range(3) for row in self.ROWS
        ]
        for width in range(260, 340):
            tracks = TrackTable()
            tracks.set_rows(rows)
            tracks.resize(width, 300)  # the table scrolls: its rows are many
            tracks.show()
            for _ in range(10):
                qapp.processEvents()
            assert tracks.table.verticalScrollBar().isVisible()
            shown = tracks.table.columnWidth(DISC)
            tracks.hide()
            tracks.set_rows(rows)
            tracks.show()
            for _ in range(10):
                qapp.processEvents()
            assert tracks.table.columnWidth(DISC) == shown, width
            tracks.close()

    def test_the_titles_of_the_columns_are_whole_and_nothing_scrolls_sideways(
        self, shown: TrackTable
    ) -> None:
        header = shown.table.horizontalHeader()
        for column in (LANGUAGE, DISC):
            assert header.sectionSize(column) >= header.sectionSizeHint(column), column
        assert not shown.table.horizontalScrollBar().isVisible()


class TestRows:
    def test_each_row_says_what_the_track_becomes(self, tracks: TrackTable) -> None:
        assert tracks.table.rowCount() == 3
        assert [cell(tracks, 0, column) for column in (TRACK, LANGUAGE, DISC)] == [
            "#1 · AC-3",
            "fre",
            "1 · copiée",
        ]
        assert [checked(tracks, row) for row in range(3)] == [True, False, True]
        assert tip(tracks, 0, CHECK) == "Graver le flux #1"
        assert tip(tracks, 0, TRACK) == "VF"
        assert tip(tracks, 0, DISC) == "Piste 1 du disque"
        assert "trois lettres" in tip(tracks, 0, LANGUAGE)

    def test_a_track_not_burned_shows_a_dash(self, tracks: TrackTable) -> None:
        assert cell(tracks, 1, DISC) == "—"
        assert tip(tracks, 1, DISC) == "Non gravée"

    def test_only_the_language_is_typed(self, tracks: TrackTable) -> None:
        def flags(column: int) -> Qt.ItemFlag:
            item = tracks.table.item(0, column)
            assert item is not None
            return item.flags()

        assert flags(LANGUAGE) & Qt.ItemFlag.ItemIsEditable
        assert flags(CHECK) & Qt.ItemFlag.ItemIsUserCheckable
        for column in (CHECK, TRACK, DISC):
            assert not flags(column) & Qt.ItemFlag.ItemIsEditable

    def test_filling_the_table_is_not_an_edit(
        self, tracks: TrackTable, calls: list[tuple[object, ...]]
    ) -> None:
        tracks.set_rows(list(reversed(ROWS)), select=2)
        assert calls == []
        assert cell(tracks, 0, TRACK) == "Fichier · film.srt"

    def test_select_takes_the_last_row_if_there_are_fewer(self, tracks: TrackTable) -> None:
        tracks.set_rows(ROWS, select=1)
        assert tracks.selected_row() == 1
        tracks.set_rows(ROWS[:2], select=5)
        assert tracks.selected_row() == 1
        tracks.set_rows([], select=0)
        assert tracks.table.rowCount() == 0 and tracks.selected_row() is None

    def test_the_selection_of_a_row_still_there_is_kept(self, tracks: TrackTable) -> None:
        tracks.table.selectRow(0)
        tracks.set_rows(ROWS)
        assert tracks.selected_row() == 0


class TestUserEdits:
    def test_checking_a_track_asks_to_burn_it(
        self, tracks: TrackTable, calls: list[tuple[object, ...]]
    ) -> None:
        item = tracks.table.item(1, CHECK)
        assert item is not None
        item.setCheckState(Qt.CheckState.Checked)
        assert calls == [("burn", 1, True)]

    def test_typing_a_language(self, tracks: TrackTable, calls: list[tuple[object, ...]]) -> None:
        item = tracks.table.item(2, LANGUAGE)
        assert item is not None
        item.setText("spa")
        assert calls == [("language", 2, "spa")]

    def test_the_other_columns_say_nothing(
        self, tracks: TrackTable, calls: list[tuple[object, ...]]
    ) -> None:
        for column in (TRACK, DISC):
            item = tracks.table.item(0, column)
            assert item is not None
            item.setText("autre")
        assert calls == []


class TestArrows:
    def test_without_a_selection_they_are_disabled(self, tracks: TrackTable) -> None:
        assert not tracks.up_button.isEnabled() and not tracks.down_button.isEnabled()

    @pytest.mark.parametrize(
        ("row", "up", "down"), [(0, False, True), (1, True, True), (2, True, False)]
    )
    def test_they_follow_the_selection(
        self, tracks: TrackTable, row: int, up: bool, down: bool
    ) -> None:
        tracks.table.selectRow(row)
        assert (tracks.up_button.isEnabled(), tracks.down_button.isEnabled()) == (up, down)

    def test_they_ask_to_move_the_selected_row(
        self, tracks: TrackTable, calls: list[tuple[object, ...]]
    ) -> None:
        tracks.table.selectRow(1)
        tracks.up_button.click()
        tracks.down_button.click()
        assert calls == [("selection",), ("move", 1, -1), ("move", 1, 1)]
        assert cell(tracks, 1, TRACK) == "#2 · DTS"  # the panel moves it, in the model

    def test_set_rows_updates_them(self, tracks: TrackTable) -> None:
        tracks.table.selectRow(1)
        tracks.set_rows(ROWS[:2])
        assert tracks.up_button.isEnabled() and not tracks.down_button.isEnabled()


class TestPanelParts:
    def test_message_in_red_for_a_refusal(self, tracks: TrackTable) -> None:
        assert tracks.message.isHidden()
        tracks.show_message("1 fichier de sous-titres ajouté.")
        assert not tracks.message.isHidden() and tracks.message.property("tone") is None
        tracks.show_message("Code de langue refusé", error=True)
        assert tracks.message.property("tone") == "error"  # the red of the theme
        tracks.show_message("")
        assert tracks.message.isHidden() and tracks.message.text() == ""

    def test_the_panel_buttons_and_rows_find_their_place(
        self, tracks: TrackTable, qapp: QApplication
    ) -> None:
        add, remove = QPushButton("Ajouter SRT…"), QPushButton("Retirer")
        tracks.add_buttons(add, remove)
        combo = QComboBox()
        row = QFormLayout()
        row.addRow("Au lancement", combo)
        tracks.add_row(row)
        tracks.show_message("Message")
        tracks.resize(600, 400)
        tracks.show()
        qapp.processEvents()
        assert add.x() < remove.x() < tracks.up_button.x() < tracks.down_button.x()
        assert tracks.up_button.y() < combo.y() < tracks.message.y()


class TestTheRoomOfTheRows:
    """A cell of two lines (the look of its own that a subtitle track says) has a row that shows
    both, and the table is as tall as its rows. Measured on the widgets (their own metrics).
    """

    TWO = TrackRow(True, "#4 · SRT · eng", "eng", disc="2 · rendue\njaune, grande")

    @pytest.fixture
    def shown(self, qapp: QApplication) -> Iterator[TrackTable]:
        widget = TrackTable()
        widget.set_rows([ROWS[0], self.TWO])
        widget.resize(330, 300)
        widget.show()
        qapp.processEvents()
        yield widget
        widget.close()

    def test_a_cell_of_two_lines_has_room_for_both(self, shown: TrackTable) -> None:
        table = shown.table
        line = table.fontMetrics().lineSpacing()
        assert table.rowHeight(1) >= table.rowHeight(0) + line

    def test_the_table_is_tall_enough_to_show_every_row(
        self, shown: TrackTable, qapp: QApplication
    ) -> None:
        shown.set_rows([self.TWO] * 3)  # three rows of two lines: more than its least height
        for _ in range(3):  # the layout grows the table, then the table drops its scroll bar
            qapp.processEvents()
        table = shown.table
        assert not table.verticalScrollBar().isVisible()
        assert table.viewport().height() >= sum(table.rowHeight(row) for row in range(3))

    def test_a_row_is_its_usual_height_again_with_one_line(self, shown: TrackTable) -> None:
        table = shown.table
        usual = table.rowHeight(0)
        shown.set_rows([ROWS[0], replace(self.TWO, disc="2 · rendue")])
        assert table.rowHeight(1) == usual

    def test_a_row_that_is_not_burned_keeps_its_usual_height(self, shown: TrackTable) -> None:
        table = shown.table
        shown.set_rows([ROWS[0], replace(self.TWO, burned=False)])  # the cell then says "—"
        assert table.rowHeight(1) == table.rowHeight(0)

    def test_the_second_line_takes_no_room_from_the_name_of_the_track(
        self, shown: TrackTable
    ) -> None:
        header = shown.table.horizontalHeader()
        metrics = shown.table.fontMetrics()
        whole = metrics.horizontalAdvance(self.TWO.disc.replace("\n", " "))
        assert header.sectionSize(DISC) < whole  # the column is as wide as its longest line


class TestTheRoomOfTheColumns:
    """The "On the disc" column asks for its longest text, and no more than leaves the "Track"
    column its minimum: a long text never makes the table scroll sideways. Measured on the widgets
    (their own metrics), at widths that depend on no font.
    """

    LONG = "4 · " + "DTS-HD MA 7.1 24 bits 96 kHz copiée telle quelle " * 2

    @pytest.fixture
    def long(self, qapp: QApplication) -> Iterator[TrackTable]:
        widget = TrackTable()
        widget.set_rows([TrackRow(True, "#4 · TrueHD 7.1", "spa", disc=self.LONG, disc_tip="tip")])
        yield widget
        widget.close()

    @staticmethod
    def shown(tracks: TrackTable, width: int, qapp: QApplication) -> None:
        tracks.resize(width, 300)
        tracks.show()
        qapp.processEvents()

    @staticmethod
    def wanted(tracks: TrackTable) -> int:
        """The width that the column needs for its longest text, with its margins."""
        metrics = tracks.table.fontMetrics()
        margin = tracks.table.style().pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin) + 1
        return metrics.horizontalAdvance(cell(tracks, 0, DISC)) + 2 * margin

    def test_a_text_that_does_not_fit_is_cut_and_the_table_does_not_scroll(
        self, long: TrackTable, qapp: QApplication
    ) -> None:
        self.shown(long, 330, qapp)
        table, header = long.table, long.table.horizontalHeader()
        assert not table.horizontalScrollBar().isVisible()
        assert header.sectionSize(DISC) < self.wanted(long)  # cut: the room is not there
        assert header.sectionSize(TRACK) >= header.minimumSectionSize()
        assert sum(header.sectionSize(column) for column in range(4)) <= table.viewport().width()
        assert tip(long, 0, DISC) == "tip"

    def test_with_the_room_the_column_has_its_whole_text(
        self, long: TrackTable, qapp: QApplication
    ) -> None:
        self.shown(long, 330, qapp)
        long.resize(self.wanted(long) + 700, 300)  # the panel is widened: the limit is lifted
        qapp.processEvents()
        header = long.table.horizontalHeader()
        assert header.sectionSize(DISC) >= self.wanted(long)
        assert header.sectionSize(TRACK) > header.minimumSectionSize()
        assert not long.table.horizontalScrollBar().isVisible()

    def test_it_follows_the_width_both_ways(self, long: TrackTable, qapp: QApplication) -> None:
        self.shown(long, 330, qapp)
        header = long.table.horizontalHeader()
        narrow = header.sectionSize(DISC)
        long.resize(self.wanted(long) + 700, 300)
        qapp.processEvents()
        assert header.sectionSize(DISC) > narrow
        long.resize(330, 300)
        qapp.processEvents()
        assert header.sectionSize(DISC) == narrow
        assert not long.table.horizontalScrollBar().isVisible()

    def test_short_texts_keep_their_width_whatever_the_room(
        self, tracks: TrackTable, qapp: QApplication
    ) -> None:
        self.shown(tracks, 800, qapp)
        header = tracks.table.horizontalHeader()
        wide = header.sectionSize(DISC)
        tracks.resize(400, 300)  # enough room for them: nothing is cut
        qapp.processEvents()
        assert header.sectionSize(DISC) == wide
