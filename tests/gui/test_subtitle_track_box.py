"""The look of one subtitle track: the two lists under the table of the title panel."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QLabel

from bdstyler import i18n
from bdstyler.core.subtitle_choices import SUBTITLE_TRACK_COLORS, SUBTITLE_TRACK_SIZES
from bdstyler.gui.subtitle_track_box import SubtitleTrackBox
from bdstyler.models import SubtitleColor, SubtitleSize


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
        assert {"Aspect de la piste sélectionnée", "Couleur", "Taille"} <= labels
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


@pytest.mark.parametrize("name", ["fr", "en", "de", "es", "it"])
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
        assert widget.label.text() != "Aspect de la piste sélectionnée"
    for combo in (widget.color_combo, widget.size_combo):
        metrics = QFontMetrics(combo.font())
        widest = max(metrics.horizontalAdvance(combo.itemText(i)) for i in range(combo.count()))
        assert widest < combo.width()
    assert widget.width() >= widget.minimumSizeHint().width()
