"""The look of one subtitle track: the two lists under the table of the title panel."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from bdstyler import i18n
from bdstyler.core.subtitle_choices import SUBTITLE_TRACK_COLORS, SUBTITLE_TRACK_SIZES
from bdstyler.gui.subtitle_track_box import SubtitleTrackBox
from bdstyler.models import MAX_SUBTITLE_OFFSET_MS, SubtitleColor, SubtitleSize


@pytest.fixture
def box(qapp: QApplication) -> SubtitleTrackBox:
    widget = SubtitleTrackBox()
    widget.resize(300, 160)
    widget.show()
    qapp.processEvents()
    return widget


def texts(combo_box: SubtitleTrackBox, size: bool = False) -> list[str]:
    combo = combo_box.size_combo if size else combo_box.color_combo
    return [combo.itemText(i) for i in range(combo.count())]


def current(box: SubtitleTrackBox) -> tuple[object, object]:
    return (
        box.color_combo.value_at(box.color_combo.currentIndex()),
        box.size_combo.value_at(box.size_combo.currentIndex()),
    )


def choose(combo: object, index: int) -> None:
    combo.setCurrentIndex(index)  # type: ignore[attr-defined]
    combo.activated.emit(index)  # type: ignore[attr-defined]


class TestTheLists:
    def test_they_are_the_tables_of_the_core_in_their_order(self, box: SubtitleTrackBox) -> None:
        assert texts(box) == [option.name for option in SUBTITLE_TRACK_COLORS]
        assert texts(box, size=True) == [option.name for option in SUBTITLE_TRACK_SIZES]
        assert [box.color_combo.value_at(i) for i in range(3)] == [None, *SubtitleColor]
        assert [box.size_combo.value_at(i) for i in range(4)] == [None, *SubtitleSize]
        for index, option in enumerate(SUBTITLE_TRACK_COLORS):
            assert box.color_combo.itemData(index, Qt.ItemDataRole.ToolTipRole) == option.tooltip
        for index, option in enumerate(SUBTITLE_TRACK_SIZES):
            assert box.size_combo.itemData(index, Qt.ItemDataRole.ToolTipRole) == option.tooltip

    def test_the_first_entry_of_each_is_the_disc_s(self, box: SubtitleTrackBox) -> None:
        assert texts(box)[0] == texts(box, size=True)[0] == "Comme le disque"

    def test_the_names_of_the_lists_stand_above_them(self, box: SubtitleTrackBox) -> None:
        labels = {label.text() for label in box.findChildren(QLabel)}
        assert {"Réglages de la piste sélectionnée", "Couleur", "Taille", "Décalage"} <= labels
        for label in box.findChildren(QLabel):
            buddy = label.buddy()
            if buddy is not None:  # the label of a list sits above it, never beside it
                assert label.geometry().bottom() <= buddy.geometry().top()


class TestWhatItShows:
    def test_without_a_track_the_lists_are_disabled_on_the_disc_s(
        self, box: SubtitleTrackBox
    ) -> None:
        assert not box.color_combo.isEnabled() and not box.size_combo.isEnabled()
        assert current(box) == (None, None)
        assert box.reason.isHidden()

    def test_a_track_is_shown_with_its_color_and_its_size(self, box: SubtitleTrackBox) -> None:
        box.show_track(SubtitleColor.YELLOW, SubtitleSize.LARGE)
        assert box.color_combo.isEnabled() and box.size_combo.isEnabled()
        assert current(box) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)
        box.show_track(None, SubtitleSize.SMALL)
        assert current(box) == (None, SubtitleSize.SMALL)
        box.show_track(SubtitleColor.WHITE, None)
        assert current(box) == (SubtitleColor.WHITE, None)  # white is a choice, not the disc's

    def test_the_tooltip_of_a_list_is_that_of_its_entry(self, box: SubtitleTrackBox) -> None:
        box.show_track(None, None)
        assert box.color_combo.toolTip() == SUBTITLE_TRACK_COLORS[0].tooltip != ""
        assert box.size_combo.toolTip() == SUBTITLE_TRACK_SIZES[0].tooltip != ""
        box.show_track(SubtitleColor.YELLOW, SubtitleSize.LARGE)
        assert box.color_combo.toolTip() == ""  # the disc's own names say it all
        assert box.size_combo.toolTip() == ""

    def test_a_track_that_cannot_be_chosen_keeps_the_values_that_it_holds(
        self, box: SubtitleTrackBox
    ) -> None:
        """A track that is not checked keeps its look: the lists show it, disabled."""
        box.show_track(SubtitleColor.YELLOW, SubtitleSize.LARGE, editable=False)
        assert not box.color_combo.isEnabled() and not box.size_combo.isEnabled()
        assert current(box) == (SubtitleColor.YELLOW, SubtitleSize.LARGE)

    def test_the_reason_is_shown_with_the_track_and_gone_with_it(
        self, box: SubtitleTrackBox
    ) -> None:
        box.show_track(None, None, editable=False, reason="piste copiée")
        assert box.reason.isVisible() and box.reason.text() == "piste copiée"
        box.show_track(None, None)  # a track that can be chosen: nothing to say
        assert box.reason.isHidden() and box.reason.text() == ""
        box.show_track(None, None, editable=False, reason="piste copiée")
        box.show_none()
        assert box.reason.isHidden() and not box.color_combo.isEnabled()
        assert current(box) == (None, None)


class TestWhatItSays:
    def test_showing_a_track_does_not_say_that_the_user_chose(self, box: SubtitleTrackBox) -> None:
        chosen: list[tuple[object, object]] = []
        box.chosen.connect(lambda color, size: chosen.append((color, size)))
        box.show_track(SubtitleColor.YELLOW, SubtitleSize.LARGE)
        box.show_track(None, None)
        box.show_none()
        box.color_combo.setCurrentIndex(2)  # not the user's activation either
        assert chosen == []

    def test_choosing_a_color_says_the_color_and_the_size_that_stand(
        self, box: SubtitleTrackBox
    ) -> None:
        chosen: list[tuple[object, object]] = []
        box.chosen.connect(lambda color, size: chosen.append((color, size)))
        box.show_track(None, SubtitleSize.SMALL)
        choose(box.color_combo, 2)
        assert chosen == [(SubtitleColor.YELLOW, SubtitleSize.SMALL)]

    def test_choosing_a_size_says_the_size_and_the_color_that_stand(
        self, box: SubtitleTrackBox
    ) -> None:
        chosen: list[tuple[object, object]] = []
        box.chosen.connect(lambda color, size: chosen.append((color, size)))
        box.show_track(SubtitleColor.WHITE, None)
        choose(box.size_combo, 3)
        assert chosen == [(SubtitleColor.WHITE, SubtitleSize.LARGE)]

    def test_the_disc_s_entry_says_none_and_the_values_are_not_plain_texts(
        self, box: SubtitleTrackBox
    ) -> None:
        chosen: list[tuple[object, object]] = []
        box.chosen.connect(lambda color, size: chosen.append((color, size)))
        box.show_track(SubtitleColor.YELLOW, SubtitleSize.LARGE)
        choose(box.color_combo, 0)
        choose(box.size_combo, 2)
        assert chosen == [(None, SubtitleSize.LARGE), (None, SubtitleSize.NORMAL)]
        assert chosen[1][1] is SubtitleSize.NORMAL  # not the text of a StrEnum


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it", "pl"])
def test_the_texts_follow_the_language_and_fit_the_lists(
    qapp: QApplication, name: str, language: None
) -> None:
    """Every entry has the room it needs in its list at the narrowest the box can be, whatever
    the language (the width is taken from the font metrics, not from a constant).
    """
    assert i18n.install(name) == name
    widget = SubtitleTrackBox()
    widget.resize(widget.minimumSizeHint().width(), widget.sizeHint().height())
    widget.show()
    qapp.processEvents()
    assert texts(widget) == [option.name for option in SUBTITLE_TRACK_COLORS]
    assert texts(widget, size=True) == [option.name for option in SUBTITLE_TRACK_SIZES]
    if name != "fr":
        assert widget.label.text() != "Réglages de la piste sélectionnée"
    for combo in (widget.color_combo, widget.size_combo):
        metrics = QFontMetrics(combo.font())
        widest = max(metrics.horizontalAdvance(combo.itemText(i)) for i in range(combo.count()))
        assert widest < combo.width()
    assert widget.width() >= widget.minimumSizeHint().width()
    # the offset: its name stands above it, and its largest value fits at the narrowest width
    labels = {label.buddy(): label.text() for label in widget.findChildren(QLabel)}
    assert labels[widget.offset_spin] != ""
    if name != "fr":
        assert labels[widget.offset_spin] != "Décalage"
    spin = widget.offset_spin
    wide = QFontMetrics(spin.font()).horizontalAdvance(f"-{MAX_SUBTITLE_OFFSET_MS} ms")
    assert spin.width() >= spin.minimumSizeHint().width() >= wide
    assert spin.toolTip() != "" and (name == "fr" or "Décale" not in spin.toolTip())


class TestTheOffset:
    def test_it_is_a_number_of_milliseconds_an_hour_either_way(self, box: SubtitleTrackBox) -> None:
        spin = box.offset_spin
        assert (spin.minimum(), spin.maximum()) == (-3_600_000, 3_600_000)
        assert spin.singleStep() == 100
        assert spin.suffix() == " ms"
        assert not spin.keyboardTracking()  # an entry is made when it is entered, not at each digit

    def test_it_says_which_way_it_goes(self, box: SubtitleTrackBox) -> None:
        tip = box.offset_spin.toolTip()
        assert "positif retarde" in tip and "négatif les avance" in tip
        assert "n'est pas gravé" in tip

    def test_its_name_stands_above_it(self, box: SubtitleTrackBox) -> None:
        (label,) = [each for each in box.findChildren(QLabel) if each.buddy() is box.offset_spin]
        assert label.text() == "Décalage"
        assert label.geometry().bottom() <= box.offset_spin.geometry().top()

    def test_without_a_track_it_is_disabled_at_zero(self, box: SubtitleTrackBox) -> None:
        assert not box.offset_spin.isEnabled() and box.offset_spin.value() == 0

    def test_a_track_is_shown_with_its_offset(self, box: SubtitleTrackBox) -> None:
        box.show_track(None, None, offset_ms=1500)
        assert box.offset_spin.isEnabled() and box.offset_spin.value() == 1500
        box.show_track(None, None, offset_ms=-250)
        assert box.offset_spin.value() == -250
        box.show_none()
        assert box.offset_spin.value() == 0 and not box.offset_spin.isEnabled()

    def test_a_track_whose_look_cannot_be_chosen_can_still_be_shifted(
        self, box: SubtitleTrackBox
    ) -> None:
        """A copied track keeps its own look, not its own times."""
        box.show_track(None, None, editable=False, reason="piste copiée", offset_ms=40)
        assert not box.color_combo.isEnabled() and not box.size_combo.isEnabled()
        assert box.offset_spin.isEnabled() and box.offset_spin.value() == 40

    def test_a_track_that_is_not_on_the_disc_shows_its_offset_disabled(
        self, box: SubtitleTrackBox
    ) -> None:
        box.show_track(None, None, offset_ms=900, offset_editable=False)
        assert not box.offset_spin.isEnabled() and box.offset_spin.value() == 900

    def test_showing_a_track_does_not_say_that_the_user_chose(self, box: SubtitleTrackBox) -> None:
        chosen: list[int] = []
        box.offsetChosen.connect(chosen.append)
        box.show_track(None, None, offset_ms=1500)
        box.show_track(SubtitleColor.WHITE, SubtitleSize.SMALL, offset_ms=-20)
        box.show_none()
        assert chosen == []
        assert box.offset_spin.value() == 0

    def test_a_change_of_the_user_is_said_once_with_the_value(self, box: SubtitleTrackBox) -> None:
        chosen: list[int] = []
        box.offsetChosen.connect(chosen.append)
        box.show_track(None, None, offset_ms=1500)
        box.offset_spin.setValue(1600)
        assert chosen == [1600]
        box.offset_spin.stepBy(-1)
        assert chosen == [1600, 1500]

    def test_what_is_typed_is_said_when_it_is_entered_not_at_each_digit(
        self, box: SubtitleTrackBox
    ) -> None:
        chosen: list[int] = []
        box.offsetChosen.connect(chosen.append)
        box.show_track(None, None)
        box.offset_spin.setFocus()
        box.offset_spin.selectAll()
        QTest.keyClicks(box.offset_spin, "-250")
        assert chosen == []
        QTest.keyClick(box.offset_spin, Qt.Key.Key_Return)
        assert chosen == [-250]

    def test_the_value_that_is_shown_again_is_not_said(self, box: SubtitleTrackBox) -> None:
        chosen: list[int] = []
        box.offsetChosen.connect(chosen.append)
        box.show_track(None, None, offset_ms=100)
        box.show_track(None, None, offset_ms=100)
        box.offset_spin.setValue(100)  # already the value
        assert chosen == []

    def test_the_other_two_lists_do_not_say_the_offset(self, box: SubtitleTrackBox) -> None:
        chosen: list[int] = []
        box.offsetChosen.connect(chosen.append)
        box.show_track(None, None, offset_ms=900)
        choose(box.color_combo, 1)
        assert chosen == []


class TestTheForcedFlag:
    """The check box of the forced flag (EXPERIMENTAL) and the sentence under it."""

    def test_it_says_experimental_and_what_is_not_known(self, box: SubtitleTrackBox) -> None:
        assert box.forced_check.text() == "Piste forcée (expérimental)"
        tip = box.forced_check.toolTip()
        assert "forcé" in tip and "expérimental" in tip and "jamais essayé" in tip
        assert "sous-titres sont coupés" in tip and "ne commande pas" in tip
        assert "garde ses propres indicateurs" in tip

    def test_without_a_track_it_is_disabled_and_not_checked(self, box: SubtitleTrackBox) -> None:
        assert not box.forced_check.isEnabled() and not box.forced_check.isChecked()
        assert not box.forced_reason.isVisible()

    def test_a_track_is_shown_with_its_flag(self, box: SubtitleTrackBox) -> None:
        box.show_track(None, None, forced=True)
        assert box.forced_check.isEnabled() and box.forced_check.isChecked()
        box.show_track(None, None, forced=False)
        assert box.forced_check.isEnabled() and not box.forced_check.isChecked()
        box.show_none()
        assert not box.forced_check.isEnabled() and not box.forced_check.isChecked()

    def test_a_flag_that_cannot_be_chosen_is_shown_disabled_with_its_sentence(
        self, box: SubtitleTrackBox
    ) -> None:
        box.show_track(None, None, forced=True, forced_editable=False, forced_reason="copiée")
        assert box.forced_check.isChecked() and not box.forced_check.isEnabled()
        assert box.forced_reason.isVisible() and box.forced_reason.text() == "copiée"
        box.show_track(None, None, forced=False)
        assert not box.forced_reason.isVisible()  # the sentence goes with the track

    def test_it_does_not_depend_on_the_look_or_on_the_offset(self, box: SubtitleTrackBox) -> None:
        box.show_track(None, None, editable=False, offset_editable=False, forced=True)
        assert box.forced_check.isEnabled()  # the box decides for the lists and the offset only
        box.show_track(None, None, forced_editable=False)
        assert box.color_combo.isEnabled() and box.offset_spin.isEnabled()

    def test_showing_a_track_does_not_say_that_the_user_chose(self, box: SubtitleTrackBox) -> None:
        chosen: list[bool] = []
        box.forcedChosen.connect(chosen.append)
        box.show_track(None, None, forced=True)
        box.show_track(SubtitleColor.WHITE, SubtitleSize.SMALL, forced=False)
        box.show_track(None, None, forced=True, forced_editable=False)
        box.show_none()
        assert chosen == []

    def test_a_click_says_the_new_state_once(self, box: SubtitleTrackBox) -> None:
        chosen: list[bool] = []
        box.forcedChosen.connect(chosen.append)
        box.show_track(None, None, forced=False)
        box.forced_check.click()
        box.forced_check.click()
        assert chosen == [True, False]

    def test_a_disabled_box_says_nothing(self, box: SubtitleTrackBox) -> None:
        chosen: list[bool] = []
        box.forcedChosen.connect(chosen.append)
        box.show_track(None, None, forced_editable=False)
        box.forced_check.click()  # a click on a disabled box does nothing
        QTest.keyClick(box.forced_check, Qt.Key.Key_Space)
        assert chosen == [] and not box.forced_check.isChecked()

    def test_the_other_controls_do_not_say_the_flag(self, box: SubtitleTrackBox) -> None:
        chosen: list[bool] = []
        box.forcedChosen.connect(chosen.append)
        box.show_track(None, None)
        choose(box.color_combo, 1)
        box.offset_spin.setValue(100)
        assert chosen == []

    def test_the_flag_is_not_said_by_the_look_or_the_offset_signals(
        self, box: SubtitleTrackBox
    ) -> None:
        looks: list[object] = []
        offsets: list[int] = []
        box.chosen.connect(lambda color, size: looks.append((color, size)))
        box.offsetChosen.connect(offsets.append)
        box.show_track(None, None)
        box.forced_check.click()
        assert looks == [] and offsets == []

    @pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
    def test_the_texts_follow_the_language(
        self, qapp: QApplication, name: str, language: None
    ) -> None:
        assert i18n.install(name) == name
        widget = SubtitleTrackBox()
        assert widget.forced_check.text() != "Piste forcée (expérimental)"
        assert widget.forced_check.toolTip() and "expérimental" not in widget.forced_check.toolTip()


class TestKeepingTheStyles:
    """The check box of the styles of an ASS or SSA track (EXPERIMENTAL), and the list of colors
    that it can disable on its own."""

    def test_it_says_experimental_and_what_is_kept(self, box: SubtitleTrackBox) -> None:
        assert box.styles_check.text() == "Garder les styles (expérimental)"
        tip = box.styles_check.toolTip()
        assert "expérimental" in tip and "jamais essayé" in tip and "Seules les pistes ASS" in tip

    def test_without_a_track_it_is_disabled_and_not_checked(self, box: SubtitleTrackBox) -> None:
        assert not box.styles_check.isEnabled() and not box.styles_check.isChecked()

    def test_it_is_disabled_unless_the_track_has_styles(self, box: SubtitleTrackBox) -> None:
        box.show_track(None, None)
        assert not box.styles_check.isEnabled()  # a track that the panel did not say has styles
        box.show_track(None, None, keep_styles_editable=True)
        assert box.styles_check.isEnabled() and not box.styles_check.isChecked()

    def test_a_track_is_shown_with_its_choice(self, box: SubtitleTrackBox) -> None:
        box.show_track(None, None, keep_styles=True, keep_styles_editable=True)
        assert box.styles_check.isChecked()
        box.show_track(None, None, keep_styles=True, keep_styles_editable=False)
        assert box.styles_check.isChecked() and not box.styles_check.isEnabled()
        box.show_none()
        assert not box.styles_check.isChecked()

    def test_the_list_of_colors_can_be_disabled_alone(self, box: SubtitleTrackBox) -> None:
        box.show_track(SubtitleColor.YELLOW, SubtitleSize.LARGE, color_editable=False)
        assert not box.color_combo.isEnabled() and box.size_combo.isEnabled()
        assert box.color_combo.value_at(box.color_combo.currentIndex()) is SubtitleColor.YELLOW
        box.show_track(None, None)  # nothing said: the lists go together
        assert box.color_combo.isEnabled() and box.size_combo.isEnabled()
        box.show_track(None, None, editable=False)
        assert not box.color_combo.isEnabled() and not box.size_combo.isEnabled()
        box.show_track(None, None, editable=False, color_editable=True)
        assert box.color_combo.isEnabled() and not box.size_combo.isEnabled()

    def test_showing_a_track_does_not_say_that_the_user_chose(self, box: SubtitleTrackBox) -> None:
        chosen: list[bool] = []
        box.stylesChosen.connect(chosen.append)
        box.show_track(None, None, keep_styles=True, keep_styles_editable=True)
        box.show_track(SubtitleColor.WHITE, None, keep_styles=False)
        box.show_none()
        assert chosen == []

    def test_a_click_says_the_new_state_once(self, box: SubtitleTrackBox) -> None:
        chosen: list[bool] = []
        box.stylesChosen.connect(chosen.append)
        box.show_track(None, None, keep_styles_editable=True)
        box.styles_check.click()
        box.styles_check.click()
        assert chosen == [True, False]

    def test_a_disabled_box_says_nothing(self, box: SubtitleTrackBox) -> None:
        chosen: list[bool] = []
        box.stylesChosen.connect(chosen.append)
        box.show_track(None, None, keep_styles_editable=False)
        box.styles_check.click()
        QTest.keyClick(box.styles_check, Qt.Key.Key_Space)
        assert chosen == [] and not box.styles_check.isChecked()

    def test_the_other_controls_do_not_say_it_and_it_does_not_say_theirs(
        self, box: SubtitleTrackBox
    ) -> None:
        kept: list[bool] = []
        looks: list[object] = []
        forced: list[bool] = []
        offsets: list[int] = []
        box.stylesChosen.connect(kept.append)
        box.chosen.connect(lambda color, size: looks.append((color, size)))
        box.forcedChosen.connect(forced.append)
        box.offsetChosen.connect(offsets.append)
        box.show_track(None, None, keep_styles_editable=True)
        choose(box.color_combo, 1)
        box.offset_spin.setValue(100)
        box.forced_check.click()
        assert kept == []
        kept_before = (looks, forced, offsets)
        box.styles_check.click()
        assert kept == [True] and (looks, forced, offsets) == kept_before

    @pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
    def test_the_texts_follow_the_language(
        self, qapp: QApplication, name: str, language: None
    ) -> None:
        assert i18n.install(name) == name
        widget = SubtitleTrackBox()
        assert widget.styles_check.text() != "Garder les styles (expérimental)"
        assert widget.styles_check.toolTip() and "expérimental" not in widget.styles_check.toolTip()
