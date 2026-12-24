"""The sound of an audio track: the list of the title panel and the reason that it gives."""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.core.audio_choices import AUDIO_MODE_OPTIONS
from bdstyler.gui.audio_mode_box import AudioModeBox
from bdstyler.models import AudioMode


@pytest.fixture
def box(qapp: QApplication) -> AudioModeBox:
    widget = AudioModeBox()
    widget.resize(320, 120)
    widget.show()
    qapp.processEvents()
    return widget


def combo_texts(box: AudioModeBox) -> list[str]:
    return [box.combo.itemText(i) for i in range(box.combo.count())]


def test_the_list_is_the_table_of_the_core_in_its_order(box: AudioModeBox) -> None:
    assert combo_texts(box) == [option.name for option in AUDIO_MODE_OPTIONS]
    assert [box.combo.value_at(i) for i in range(box.combo.count())] == [
        AudioMode.AUTO,
        AudioMode.KEEP,
    ]
    for index, option in enumerate(AUDIO_MODE_OPTIONS):
        assert box.combo.itemData(index, Qt.ItemDataRole.ToolTipRole) == option.tooltip


def test_it_says_that_the_original_sound_is_experimental(box: AudioModeBox) -> None:
    assert "expérimental" in combo_texts(box)[1]
    assert "EXPÉRIMENTAL" in box.combo.itemData(1, Qt.ItemDataRole.ToolTipRole)
    assert "xpérimental" not in combo_texts(box)[0]  # what a disc always did is not


def test_the_name_of_the_list_is_its_label(box: AudioModeBox) -> None:
    assert box.label.text() == "Son de la piste sélectionnée"
    assert box.label.buddy() is box.combo


def test_without_a_track_the_list_is_disabled_on_the_default_choice(box: AudioModeBox) -> None:
    assert not box.combo.isEnabled()
    assert box.combo.currentData() is None and box.combo.currentIndex() == 0
    assert not box.reason.isVisible() and box.reason.text() == ""


def test_a_track_is_shown_with_its_choice_and_the_tooltip_of_it(box: AudioModeBox) -> None:
    box.show_track(AudioMode.KEEP)
    assert box.combo.isEnabled() and box.combo.currentIndex() == 1
    assert box.combo.toolTip() == AUDIO_MODE_OPTIONS[1].tooltip
    box.show_track(AudioMode.AUTO)
    assert box.combo.currentIndex() == 0 and box.combo.toolTip() == AUDIO_MODE_OPTIONS[0].tooltip


def test_the_reason_is_shown_with_the_track_and_gone_with_it(box: AudioModeBox) -> None:
    box.show_track(AudioMode.KEEP, "mono : la piste sera convertie")
    assert box.reason.isVisible() and box.reason.text() == "mono : la piste sera convertie"
    box.show_track(AudioMode.KEEP)  # a track that can be kept: nothing to say
    assert not box.reason.isVisible()
    box.show_track(AudioMode.KEEP, "mono")
    box.show_track(None, "mono")  # no track: a reason would be about nothing
    assert not box.reason.isVisible() and box.reason.text() == ""
    assert not box.combo.isEnabled()


def test_showing_a_track_does_not_say_that_the_user_chose(box: AudioModeBox) -> None:
    chosen: list[AudioMode] = []
    box.chosen.connect(chosen.append)
    box.show_track(AudioMode.KEEP)
    box.show_track(AudioMode.AUTO)
    box.combo.setCurrentIndex(1)  # not the user's activation either
    assert chosen == []


def test_the_user_choosing_a_sound_is_said_with_its_mode(box: AudioModeBox) -> None:
    chosen: list[AudioMode] = []
    box.chosen.connect(chosen.append)
    box.show_track(AudioMode.AUTO)
    box.combo.setCurrentIndex(1)
    box.combo.activated.emit(1)
    box.combo.setCurrentIndex(0)
    box.combo.activated.emit(0)
    assert chosen == [AudioMode.KEEP, AudioMode.AUTO]
    assert all(isinstance(mode, AudioMode) for mode in chosen)  # not the plain text of a StrEnum


@pytest.mark.parametrize("name", ["en", "de", "es", "it", "pl"])
def test_the_texts_follow_the_language_of_the_interface(
    qapp: QApplication, name: str, language: None
) -> None:
    assert i18n.install(name) == name
    widget = AudioModeBox()
    assert combo_texts(widget) == [option.name for option in AUDIO_MODE_OPTIONS]
    assert "Son d'origine" not in combo_texts(widget)[1]
    assert widget.label.text() != "Son de la piste sélectionnée"
