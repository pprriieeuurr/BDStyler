"""The box of the loudness of the disc: its text, its tooltip and what it says of a choice."""

from __future__ import annotations

import html

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.core.disc_choices import NORMALIZE_LOUDNESS
from bdstyler.gui.loudness_box import LoudnessBox

LANGUAGES = ("fr", "en", "de", "es", "it", "pl")


def shown(qapp: QApplication, box: LoudnessBox) -> LoudnessBox:
    box.show()
    qapp.processEvents()
    return box


def click(box: LoudnessBox) -> None:
    """A click of the user, in the middle of the box."""
    QTest.mouseClick(box, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(5, 5))


class TestWhatItShows:
    def test_it_starts_unchecked_by_default(self, qapp: QApplication) -> None:
        assert not shown(qapp, LoudnessBox()).isChecked()

    @pytest.mark.parametrize("value", [False, True])
    def test_it_starts_on_the_value_it_is_given(self, qapp: QApplication, value: bool) -> None:
        assert shown(qapp, LoudnessBox(value)).isChecked() is value

    def test_the_text_is_that_of_the_description(self, qapp: QApplication) -> None:
        box = shown(qapp, LoudnessBox())
        assert box.text() == "Normaliser le volume (EBU R128, -23 LUFS)"
        assert box.text() == NORMALIZE_LOUDNESS.name

    def test_the_tooltip_says_what_it_does_and_is_plain_text_that_wraps(
        self, qapp: QApplication
    ) -> None:
        tip = shown(qapp, LoudnessBox()).toolTip()
        assert tip.startswith("<qt>") and tip.endswith("</qt>")  # Qt wraps a rich text
        assert html.unescape(tip.removeprefix("<qt>").removesuffix("</qt>")) == (
            NORMALIZE_LOUDNESS.tooltip
        )
        assert "-23 LUFS" in html.unescape(tip)

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_texts_follow_the_language_of_the_interface(
        self, qapp: QApplication, language: None, name: str
    ) -> None:
        i18n.install(name)
        box = shown(qapp, LoudnessBox())
        assert box.text() == NORMALIZE_LOUDNESS.name
        assert "-23" in box.text() and "R128" in box.text()
        assert html.unescape(box.toolTip()) == f"<qt>{NORMALIZE_LOUDNESS.tooltip}</qt>"
        assert (name == "fr") == box.text().startswith("Normaliser")

    def test_it_is_a_box_that_the_keyboard_reaches(self, qapp: QApplication) -> None:
        box = shown(qapp, LoudnessBox())
        assert box.focusPolicy() & Qt.FocusPolicy.TabFocus


class TestWhatItSays:
    def test_a_click_says_the_new_value_once(self, qapp: QApplication) -> None:
        box = shown(qapp, LoudnessBox())
        told: list[bool] = []
        box.chosen.connect(told.append)
        click(box)
        assert box.isChecked() and told == [True]
        click(box)
        assert not box.isChecked() and told == [True, False]

    def test_the_value_it_says_is_a_bool(self, qapp: QApplication) -> None:
        box = shown(qapp, LoudnessBox(True))
        told: list[object] = []
        box.chosen.connect(told.append)
        click(box)
        assert told == [False] and type(told[0]) is bool

    def test_the_space_key_chooses_too(self, qapp: QApplication) -> None:
        box = shown(qapp, LoudnessBox())
        told: list[bool] = []
        box.chosen.connect(told.append)
        box.setFocus()
        QTest.keyClick(box, Qt.Key.Key_Space)
        assert told == [True] and box.isChecked()

    def test_a_value_that_is_shown_is_not_a_choice(self, qapp: QApplication) -> None:
        box = shown(qapp, LoudnessBox())
        told: list[bool] = []
        box.chosen.connect(told.append)
        box.set_value(True)
        assert box.isChecked()
        box.set_value(False)
        assert not box.isChecked()
        box.setChecked(True)  # nor is a change of the program
        assert told == []

    def test_a_disabled_box_cannot_be_chosen(self, qapp: QApplication) -> None:
        box = shown(qapp, LoudnessBox())
        box.setEnabled(False)
        told: list[bool] = []
        box.chosen.connect(told.append)
        click(box)
        assert told == [] and not box.isChecked()
