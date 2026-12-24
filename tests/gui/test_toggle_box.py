"""The check box of a toggle of the disc: the text and the tooltip of its description, and what it
says of a choice. The two toggles that exist (the loudness, the box behind the subtitles) share it.
"""

from __future__ import annotations

import html

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox

from bdstyler import i18n
from bdstyler.core.disc_choices import DISC_TOGGLES, NORMALIZE_LOUDNESS, SUBTITLE_BOX, DiscToggle
from bdstyler.gui.loudness_box import LoudnessBox
from bdstyler.gui.toggle_box import ToggleBox

LANGUAGES = ("fr", "en", "de", "es", "it", "pl")
TOGGLES = pytest.mark.parametrize("toggle", DISC_TOGGLES, ids=lambda each: each.field)


def shown(qapp: QApplication, box: ToggleBox) -> ToggleBox:
    box.show()
    qapp.processEvents()
    return box


def click(box: QCheckBox) -> None:
    QTest.mouseClick(box, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(5, 5))


@TOGGLES
class TestWhatItShows:
    def test_it_starts_unchecked_by_default_and_on_the_value_it_is_given(
        self, qapp: QApplication, toggle: DiscToggle
    ) -> None:
        assert not shown(qapp, ToggleBox(toggle)).isChecked()
        assert shown(qapp, ToggleBox(toggle, True)).isChecked()
        assert not shown(qapp, ToggleBox(toggle, False)).isChecked()

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_text_and_the_tooltip_are_those_of_the_description_in_every_language(
        self, qapp: QApplication, language: None, toggle: DiscToggle, name: str
    ) -> None:
        i18n.install(name)
        box = shown(qapp, ToggleBox(toggle))
        assert box.text() == toggle.name
        tip = box.toolTip()
        assert tip.startswith("<qt>") and tip.endswith("</qt>")  # plain text, which Qt wraps
        assert html.unescape(tip.removeprefix("<qt>").removesuffix("</qt>")) == toggle.tooltip

    def test_it_knows_its_toggle_and_the_keyboard_reaches_it(
        self, qapp: QApplication, toggle: DiscToggle
    ) -> None:
        box = shown(qapp, ToggleBox(toggle))
        assert box.description is toggle
        assert box.focusPolicy() & Qt.FocusPolicy.TabFocus


@TOGGLES
def test_it_is_still_a_check_box_whose_own_methods_are_its_own(
    qapp: QApplication, toggle: DiscToggle
) -> None:
    """What the box knows of its description is not named like a method of a button (``toggle()``
    flips a check box: an attribute of that name would hide it).
    """
    box = shown(qapp, ToggleBox(toggle))
    box.toggle()
    assert box.isChecked() and box.description is toggle
    box.toggle()
    assert not box.isChecked()


@TOGGLES
class TestWhatItSays:
    def test_a_click_says_the_new_value_once_as_a_bool(
        self, qapp: QApplication, toggle: DiscToggle
    ) -> None:
        box = shown(qapp, ToggleBox(toggle))
        told: list[object] = []
        box.chosen.connect(told.append)
        click(box)
        assert box.isChecked() and told == [True] and type(told[0]) is bool
        click(box)
        assert not box.isChecked() and told == [True, False]

    def test_a_value_that_is_shown_is_not_a_choice(
        self, qapp: QApplication, toggle: DiscToggle
    ) -> None:
        box = shown(qapp, ToggleBox(toggle))
        told: list[bool] = []
        box.chosen.connect(told.append)
        box.set_value(True)
        assert box.isChecked()
        box.set_value(False)
        box.setChecked(True)  # nor is a change of the program
        assert told == []

    def test_a_disabled_box_cannot_be_chosen(self, qapp: QApplication, toggle: DiscToggle) -> None:
        box = shown(qapp, ToggleBox(toggle))
        box.setEnabled(False)
        told: list[bool] = []
        box.chosen.connect(told.append)
        click(box)
        assert told == [] and not box.isChecked()

    def test_two_boxes_do_not_hear_each_other(self, qapp: QApplication, toggle: DiscToggle) -> None:
        first, second = shown(qapp, ToggleBox(toggle)), shown(qapp, ToggleBox(toggle))
        told: list[bool] = []
        second.chosen.connect(told.append)
        click(first)
        assert told == []


def test_the_two_toggles_have_a_box_each_with_their_own_text(qapp: QApplication) -> None:
    loudness, box = ToggleBox(NORMALIZE_LOUDNESS), ToggleBox(SUBTITLE_BOX)
    assert loudness.text() != box.text() and loudness.toolTip() != box.toolTip()


def test_the_box_of_the_loudness_is_the_one_toggle_box_for_its_toggle(qapp: QApplication) -> None:
    box = LoudnessBox(True)
    assert isinstance(box, ToggleBox) and box.description is NORMALIZE_LOUDNESS and box.isChecked()
