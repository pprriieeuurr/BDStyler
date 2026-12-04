"""The table of tracks shared by the audio and subtitle lists of the "Title" panel."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QComboBox, QFormLayout, QPushButton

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
        assert not tracks.message.isHidden() and tracks.message.styleSheet() == ""
        tracks.show_message("Code de langue refusé", error=True)
        assert "#d32f2f" in tracks.message.styleSheet()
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
