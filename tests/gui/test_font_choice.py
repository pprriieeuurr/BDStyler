"""The list of the fonts of the subtitles in the Compile dialog (``FontChoice``): the usual font
first, the families of the machine, and the family of the project when the machine lacks it.

The machine is a fake list of families; nothing here reads the fonts of the computer that runs the
tests (the CI has DejaVu Sans only). The room that a text needs is measured with the font of the
list itself, as the dialog is.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItemModel
from PySide6.QtWidgets import QApplication, QComboBox, QStyle, QStyleOptionComboBox

from bdstyler import i18n
from bdstyler.gui import subtitle_raster
from bdstyler.gui.font_choice import FontChoice
from bdstyler.gui.subtitle_look_box import SubtitleLookBox
from bdstyler.i18n import tr
from bdstyler.models import DiscSettings

LANGUAGES = ("fr", "en", "de", "es", "it", "pl")
MACHINE = ["Liberation Sans", "Arial", "DejaVu Sans", "Zapfino"]
#: A family that is not on the machine of the tests.
MISSING = "Garamond Premier Pro"


@pytest.fixture(autouse=True)
def _app(qapp: QApplication) -> None:
    """A Qt application for each test."""


def entries(combo: QComboBox) -> list[tuple[str, object]]:
    return [(combo.itemText(i), combo.itemData(i)) for i in range(combo.count())]


def enabled(combo: QComboBox, index: int) -> bool:
    model = combo.model()
    assert isinstance(model, QStandardItemModel)
    item = model.item(index)
    assert item is not None
    return item.isEnabled()


class TestTheList:
    def test_the_default_font_comes_first_and_has_no_family(self) -> None:
        choice = FontChoice("", MACHINE)
        combo = choice.combo
        assert entries(combo)[0] == (tr("Police par défaut"), "")
        assert combo.currentIndex() == 0

    def test_then_come_the_families_of_the_machine_in_alphabetical_order(self) -> None:
        choice = FontChoice("", MACHINE)
        combo = choice.combo
        assert entries(combo)[1:] == [(name, name) for name in sorted(MACHINE, key=str.casefold)]

    def test_a_family_is_listed_once_and_blanks_are_not_families(self) -> None:
        choice = FontChoice("", ["Arial", "arial ", "Arial", "", "  "])
        assert [data for _, data in entries(choice.combo)] == ["", "Arial", "arial"]

    def test_the_order_is_the_same_whatever_order_the_machine_says_them_in(self) -> None:
        """Names that differ by the case only are in a fixed order, the same on every run (a set of
        them has none): the letters of the machine's list are not shuffled between two openings.
        """
        names = ["arial", "aRIAL", "Arial", "ARIAL", "Zapfino", "Abyssinica"]
        for ordered in (names, names[::-1], sorted(names), sorted(names, key=len)):
            choice = FontChoice("", ordered)
            assert [data for _, data in entries(choice.combo)][1:] == [
                "Abyssinica",
                "ARIAL",
                "Arial",
                "aRIAL",
                "arial",
                "Zapfino",
            ]

    def test_the_family_of_the_project_is_the_one_chosen(self) -> None:
        choice = FontChoice("Arial", MACHINE)
        assert choice.combo.currentData() == "Arial"
        assert choice.combo.count() == len(MACHINE) + 1  # nothing added: the machine has it

    def test_it_is_found_whatever_the_case_of_its_letters(self) -> None:
        choice = FontChoice("ARIAL", MACHINE)
        assert choice.combo.currentData() == "Arial"
        assert choice.combo.count() == len(MACHINE) + 1  # not shown a second time as missing

    def test_a_machine_with_no_family_offers_the_default_font_alone(self) -> None:
        choice = FontChoice("", [])
        combo = choice.combo
        assert entries(combo) == [(tr("Police par défaut"), "")]

    def test_the_default_font_says_what_it_is(self) -> None:
        choice = FontChoice("", MACHINE)
        combo = choice.combo
        tooltip = combo.itemData(0, Qt.ItemDataRole.ToolTipRole)
        assert all(family in tooltip for family in subtitle_raster._FAMILIES)
        assert combo.toolTip() == tooltip  # the closed list says it too


class TestAFamilyThatTheMachineLacks:
    def test_it_is_the_first_item_kept_and_chosen(self) -> None:
        choice = FontChoice(MISSING, MACHINE)
        combo = choice.combo
        assert entries(combo)[0] == (tr("{font} (absente)").format(font=MISSING), MISSING)
        assert combo.currentIndex() == 0 and combo.currentData() == MISSING
        assert [data for _, data in entries(combo)[1:]] == ["", *sorted(MACHINE, key=str.casefold)]

    def test_it_can_not_be_chosen_again(self) -> None:
        choice = FontChoice(MISSING, MACHINE)
        combo = choice.combo
        assert not enabled(combo, 0)
        assert all(enabled(combo, index) for index in range(1, combo.count()))

    def test_it_says_that_the_project_keeps_it_and_what_is_drawn_instead(
        self, language: None
    ) -> None:
        i18n.install("en")
        choice = FontChoice(MISSING, MACHINE)
        combo = choice.combo
        tooltip = combo.itemData(0, Qt.ItemDataRole.ToolTipRole)
        assert "keeps this font" in tooltip and "not installed here" in tooltip
        assert "usual font" in tooltip
        assert combo.toolTip() == tooltip  # the closed list says it too

    def test_it_is_shown_in_every_language(self, language: None) -> None:
        texts = set()
        for name in LANGUAGES:
            i18n.install(name)
            choice = FontChoice(MISSING, MACHINE)
            text = choice.combo.itemText(0)
            assert text.startswith(MISSING) and "{" not in text
            texts.add(text)
        assert len(texts) == 6

    def test_spaces_around_the_family_are_not_part_of_it(self) -> None:
        choice = FontChoice(f"  {MISSING}  ", MACHINE)
        assert choice.combo.currentData() == MISSING  # tidied, as the style will have it


class TestWhatIsEmitted:
    def test_choosing_a_family_says_it(self) -> None:
        choice = FontChoice("", MACHINE)
        chosen: list[str] = []
        choice.chosen.connect(chosen.append)
        choice.combo.setCurrentIndex(choice.combo.findData("DejaVu Sans"))
        assert chosen == ["DejaVu Sans"]

    def test_choosing_the_default_font_says_it_with_no_family(self) -> None:
        choice = FontChoice("Arial", MACHINE)
        chosen: list[str] = []
        choice.chosen.connect(chosen.append)
        choice.combo.setCurrentIndex(0)
        assert chosen == [""]

    def test_showing_a_font_says_nothing(self) -> None:
        choice = FontChoice("", MACHINE)
        chosen: list[str] = []
        choice.chosen.connect(chosen.append)
        choice.show_font("Arial")
        choice.show_font(MISSING)
        choice.show_font("")
        choice.show_font("Zapfino", ["Zapfino", "Arial"])
        assert chosen == []

    def test_showing_a_font_chooses_it_in_the_list(self) -> None:
        choice = FontChoice("", MACHINE)
        choice.show_font("Zapfino")
        assert choice.combo.currentData() == "Zapfino"
        choice.show_font("")
        assert choice.combo.currentIndex() == 0 and choice.combo.currentData() == ""

    def test_the_closed_list_says_what_it_shows(self) -> None:
        choice = FontChoice("", MACHINE)
        choice.show_font(MISSING)
        assert choice.combo.toolTip() == choice.combo.itemData(0, 3) != ""
        choice.show_font("Arial")
        assert choice.combo.toolTip() == ""  # a family says nothing of its own

    def test_a_family_that_the_machine_lacks_goes_when_another_is_shown(self) -> None:
        choice = FontChoice(MISSING, MACHINE)
        choice.show_font("Arial")
        assert choice.combo.count() == len(MACHINE) + 1
        assert MISSING not in [data for _, data in entries(choice.combo)]
        choice.show_font(MISSING)
        assert choice.combo.count() == len(MACHINE) + 2  # and comes back

    def test_another_machine_is_another_list(self) -> None:
        choice = FontChoice(MISSING, MACHINE)
        choice.show_font(MISSING, [*MACHINE, MISSING])  # the font is installed meanwhile
        assert choice.combo.currentData() == MISSING
        assert choice.combo.count() == len(MACHINE) + 2
        assert enabled(choice.combo, choice.combo.currentIndex())

    def test_a_family_is_still_found_after_a_missing_one_was_shown(self) -> None:
        choice = FontChoice(MISSING, MACHINE)
        choice.show_font("")
        assert choice.combo.currentIndex() == 0 and choice.combo.itemText(0) == tr(
            "Police par défaut"
        )


class TestTheRoom:
    def test_the_width_does_not_follow_the_longest_family_of_the_machine(self) -> None:
        short = FontChoice("", ["Arial"]).sizeHint().width()
        long = FontChoice("", ["Arial", "X" * 200]).sizeHint().width()
        assert long == short

    def test_a_missing_family_does_not_widen_it_either(self) -> None:
        assert (
            FontChoice(MISSING * 6, MACHINE).sizeHint().width()
            == FontChoice("", MACHINE).sizeHint().width()
        )

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_a_usual_family_that_the_machine_lacks_is_read_whole_in_the_group(
        self, language: None, name: str
    ) -> None:
        """At the width that the group has in the dialog, the text of the first item and the
        default font fit the closed list, in every language: the user reads that it is missing.
        """
        i18n.install(name)
        group = SubtitleLookBox(DiscSettings(subtitle_font=MISSING), MACHINE)
        group.resize(group.minimumSizeHint())
        group.show()
        combo = group.font_choice.combo
        option = QStyleOptionComboBox()
        combo.initStyleOption(option)
        field = combo.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxEditField, combo
        )
        metrics = combo.fontMetrics()
        assert metrics.horizontalAdvance(combo.itemText(0)) <= field.width()
        group.font_choice.show_font("")
        assert metrics.horizontalAdvance(combo.itemText(0)) <= field.width()
