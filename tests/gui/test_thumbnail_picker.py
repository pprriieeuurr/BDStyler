"""Choosing the instant of a button's video thumbnail on the picture, from the properties panel.

The dialog itself: ``test_frame_picker.py``. Here, with its run replaced by ``picker_answers``
(no test runs a modal dialog): when the button is on, what is opened, and that an answer is
one undo step like a typed instant.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QFocusEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton, QWidget

from bdstyler import i18n
from bdstyler.core.frames import Unavailable
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.frame_preview import unavailable_text
from bdstyler.gui.properties_panel import PropertiesPanel, ValueCombo
from bdstyler.i18n import tr
from bdstyler.models import Button, Title

if TYPE_CHECKING:
    from conftest import PickerAnswers

ChooseButton = Callable[[QWidget], QPushButton]
WithAThumbnail = Callable[..., Title]

#: The picture shown at 5 s of a 23.976 pictures a second video is that of picture 120, 5.005 s;
#: the one at 30 s is that of 30.030 s.
FIFTH_SECOND, THIRTIETH_SECOND = 5_005, 30_030


@pytest.fixture
def film(doc: ProjectDocument, with_a_thumbnail: WithAThumbnail) -> Title:
    return with_a_thumbnail(doc.project)


@pytest.fixture
def button(doc: ProjectDocument, film: Title) -> Button:
    found = doc.project.menus[0].get_button("btn-play")
    assert found is not None and found.thumbnail_title_id == film.id
    return found


@pytest.fixture
def panel(doc: ProjectDocument, button: Button, qapp: QApplication) -> Iterator[PropertiesPanel]:
    """The inspector on ``btn-play``, wired as the windows wire it."""
    widget = PropertiesPanel()
    doc.elementChanged.connect(widget.on_element_changed)
    doc.titleChanged.connect(widget.on_project_changed)
    widget.set_context(doc, doc.project.menus[0].id, [button.id])
    widget.show()
    qapp.processEvents()
    yield widget
    widget.hide()
    shiboken6.delete(widget)


def moment_field(panel: PropertiesPanel) -> QLineEdit:
    return next(
        edit for edit in panel.findChildren(QLineEdit) if edit.placeholderText() == "HH:MM:SS.mmm"
    )


def source_combo(panel: PropertiesPanel) -> ValueCombo:
    return next(
        combo
        for combo in panel.findChildren(ValueCombo)
        if combo.itemText(0) == tr("(aucune — texte seul)")
    )


# --------------------------------------------------------------------------- #
# When the button is on
# --------------------------------------------------------------------------- #
class TestButtonState:
    def test_an_analysed_title_can_be_chosen_on(
        self, panel: PropertiesPanel, choose_button: ChooseButton
    ) -> None:
        choose = choose_button(panel)
        assert choose.isEnabled()
        assert choose.toolTip() == tr(
            "Ouvre l'image de la vidéo pour choisir l'instant de la vignette."
        )

    @pytest.mark.parametrize("case", ["none", "unknown", "slot", "not analysed"])
    def test_without_a_picture_to_show_it_is_off_and_says_why(
        self,
        case: str,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        button: Button,
        choose_button: ChooseButton,
        tmp_path: Path,
    ) -> None:
        slot, raw = Title(name="Slot"), Title(name="Raw", source_path=tmp_path / "raw.mkv")
        doc.project.add_title(slot)
        doc.project.add_title(raw)
        button.thumbnail_title_id, reason = {
            "none": (None, tr("Choisissez d'abord le titre source de la vignette.")),
            "unknown": ("gone", tr("Choisissez d'abord le titre source de la vignette.")),
            "slot": (slot.id, unavailable_text(Unavailable.SLOT)),
            "not analysed": (raw.id, unavailable_text(Unavailable.NOT_ANALYSED)),
        }[case]
        panel.refresh()
        choose = choose_button(panel)
        assert not choose.isEnabled()
        assert choose.toolTip() == reason

    def test_it_follows_the_source_title_chosen_in_the_combo_and_undo(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        choose_button: ChooseButton,
    ) -> None:
        slot = Title(name="Slot")
        doc.project.add_title(slot)
        panel.refresh()
        combo, choose = source_combo(panel), choose_button(panel)
        combo.activated.emit(next(i for i in range(combo.count()) if combo.value_at(i) == slot.id))
        assert (
            not choose.isEnabled()
        )  # the panel pushed that change itself: it asked for no refresh
        doc.undo_stack.undo()
        assert choose.isEnabled()

    def test_the_field_of_the_instant_waits_for_a_source_title(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
    ) -> None:
        assert moment_field(panel).isEnabled()
        combo = source_combo(panel)
        combo.activated.emit(0)  # "(none, text alone)"
        assert not moment_field(panel).isEnabled()
        doc.undo_stack.undo()
        assert moment_field(panel).isEnabled()

    def test_an_undo_that_takes_the_title_away_leaves_the_keyboard_in_the_field(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        qapp: QApplication,
    ) -> None:
        """Disabled under the keyboard, the field passed it on, and what was typed in it was
        written as it went: the undone choice could no longer be done again.
        """
        combo = source_combo(panel)
        combo.activated.emit(0)  # "(none, text alone)"
        combo.activated.emit(1)  # the film again
        moment = moment_field(panel)
        panel.activateWindow()
        moment.setFocus()
        moment.selectAll()
        QTest.keyClicks(moment, "00:05:00.000")
        doc.undo_stack.undo()  # no title again
        qapp.processEvents()
        assert moment.hasFocus() and moment.text() == "00:05:00.000"
        assert doc.undo_stack.canRedo()

    def test_the_field_of_the_instant_goes_off_once_the_keyboard_leaves_it(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        qapp: QApplication,
    ) -> None:
        """It stayed on, without a title, until the panel was shown again: an instant could be typed
        for no video. The menu of the field only borrows the keyboard, which comes back.
        """
        combo = source_combo(panel)
        combo.activated.emit(0)  # "(none, text alone)"
        combo.activated.emit(1)  # the film again
        moment = moment_field(panel)
        panel.activateWindow()
        moment.setFocus()
        doc.undo_stack.undo()  # no title again
        qapp.processEvents()
        assert moment.hasFocus() and moment.isEnabled()
        QApplication.sendEvent(
            moment, QFocusEvent(QEvent.Type.FocusOut, Qt.FocusReason.PopupFocusReason)
        )
        assert moment.isEnabled()
        source_combo(panel).setFocus()
        assert not moment.isEnabled()
        assert doc.undo_stack.canRedo()  # nothing was written

    def test_it_follows_the_analysis_of_the_title(
        self,
        doc: ProjectDocument,
        film: Title,
        panel: PropertiesPanel,
        choose_button: ChooseButton,
    ) -> None:
        media, film.media = film.media, None  # the video is analysed again
        doc.titleChanged.emit(film.id)
        assert not choose_button(panel).isEnabled()
        film.media = media
        doc.titleChanged.emit(film.id)
        assert choose_button(panel).isEnabled()


# --------------------------------------------------------------------------- #
# Choosing
# --------------------------------------------------------------------------- #
class TestChoosing:
    def test_the_dialog_opens_on_the_instant_of_the_button_for_its_title(
        self,
        panel: PropertiesPanel,
        button: Button,
        choose_button: ChooseButton,
        picker_answers: PickerAnswers,
    ) -> None:
        button.thumbnail_time_ms = 5_000
        panel.refresh()
        choose_button(panel).click()
        (dialog,) = picker_answers.opened
        assert dialog.preview.can_seek
        assert dialog.time_ms == FIFTH_SECOND  # the picture shown at 5 s
        assert dialog.time_input.text() == "00:00:05.005"
        assert dialog.parent() is panel.window()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert not shiboken6.isValid(dialog)  # and it is let go of afterwards

    def test_the_instant_chosen_is_one_undo_step_like_a_typed_one(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        button: Button,
        choose_button: ChooseButton,
        picker_answers: PickerAnswers,
    ) -> None:
        steps = doc.undo_stack.count()
        picker_answers.move_to = 30_000
        choose_button(panel).click()
        assert button.thumbnail_time_ms == THIRTIETH_SECOND
        assert moment_field(panel).text() == "00:00:30.030"
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == tr("Instant de la vignette")
        doc.undo_stack.undo()
        assert button.thumbnail_time_ms == 0
        assert moment_field(panel).text() == "00:00:00.000"

    def test_two_choices_in_a_row_are_two_undo_steps(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        button: Button,
        choose_button: ChooseButton,
        picker_answers: PickerAnswers,
    ) -> None:
        steps = doc.undo_stack.count()
        for ms in (30_000, 10_000):
            picker_answers.move_to = ms
            choose_button(panel).click()
        assert doc.undo_stack.count() == steps + 2  # not merged into one, as keystrokes are
        doc.undo_stack.undo()
        assert button.thumbnail_time_ms == THIRTIETH_SECOND

    def test_a_dialog_that_is_cancelled_changes_nothing(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        button: Button,
        choose_button: ChooseButton,
        picker_answers: PickerAnswers,
    ) -> None:
        steps = doc.undo_stack.count()
        picker_answers.move_to, picker_answers.accept = 30_000, False
        choose_button(panel).click()
        assert len(picker_answers.opened) == 1
        assert button.thumbnail_time_ms == 0 and doc.undo_stack.count() == steps

    def test_the_same_instant_again_adds_no_step(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        button: Button,
        choose_button: ChooseButton,
        picker_answers: PickerAnswers,
    ) -> None:
        button.thumbnail_time_ms = FIFTH_SECOND
        panel.refresh()
        steps = doc.undo_stack.count()
        choose_button(panel).click()  # accepted as opened
        assert button.thumbnail_time_ms == FIFTH_SECOND and doc.undo_stack.count() == steps

    def test_an_instant_typed_in_the_field_still_works(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        button: Button,
    ) -> None:
        steps = doc.undo_stack.count()
        field = moment_field(panel)
        field.setText("00:00:42.000")
        field.editingFinished.emit()
        assert button.thumbnail_time_ms == 42_000
        assert doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == tr("Instant de la vignette")
        field.setText("not an instant")
        field.editingFinished.emit()
        assert field.text() == "00:00:42.000" and doc.undo_stack.count() == steps + 1


# --------------------------------------------------------------------------- #
# Room
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("language", i18n.available_languages())
def test_the_field_holds_its_timecode_at_the_narrowest_width_of_the_panel(
    language: str, doc: ProjectDocument, button: Button, qapp: QApplication
) -> None:
    # beside the button the field was 43 px wide in English, 60 in French and 63 in German, and
    # cut the hours and minutes of 00:00:00.000 (about 90 px)
    previous = i18n.current_language()
    widget = None
    try:
        assert i18n.install(language) == language
        widget = PropertiesPanel()
        widget.set_context(doc, doc.project.menus[0].id, [button.id])
        widget.resize(widget.minimumWidth(), 900)
        widget.show()
        qapp.processEvents()
        field, choose = (
            moment_field(widget),
            next(
                b
                for b in widget.findChildren(QPushButton)
                if b.text() == tr("Choisir sur l'image…")
            ),
        )
        timecode = field.fontMetrics().horizontalAdvance("00:00:00.000")
        assert field.width() >= timecode + 8, (language, field.width(), timecode)
        # the button is under the field, not beside it
        assert choose.mapTo(widget, choose.rect().topLeft()).y() >= (
            field.mapTo(widget, field.rect().bottomLeft()).y()
        )
        assert choose.width() <= widget.width()
    finally:
        if widget is not None:
            widget.hide()
            shiboken6.delete(widget)
        i18n.install(previous)


# --------------------------------------------------------------------------- #
# What the group says of itself
# --------------------------------------------------------------------------- #
#: What the note says of the picture, in each language, of the way a disc is tried: a player.
PLAYER = {"fr": "platine", "en": "player", "de": "Player", "es": "reproductor", "it": "lettore"}


def notes_in(language: str, doc: ProjectDocument, button: Button) -> dict[str, object]:
    """The tooltips of the group of the thumbnail, in ``language``, by the widget that has them."""
    previous = i18n.current_language()
    widget = None
    try:
        assert i18n.install(language) == language
        widget = PropertiesPanel()
        widget.set_context(doc, doc.project.menus[0].id, [button.id])
        widget.show()
        QApplication.processEvents()
        choose = next(
            b for b in widget.findChildren(QPushButton) if b.text() == tr("Choisir sur l'image…")
        )
        return {
            "moment": moment_field(widget).toolTip(),
            "source": source_combo(widget).toolTip(),
            "sections": [section.toolTip() for section in widget._sections],
            "choose": choose.toolTip(),
        }
    finally:
        if widget is not None:
            widget.hide()
            shiboken6.delete(widget)
        i18n.install(previous)


@pytest.mark.parametrize("language", i18n.available_languages())
def test_the_group_says_when_the_picture_is_taken_and_that_it_is_not_tried_on_a_player(
    language: str, doc: ProjectDocument, button: Button, qapp: QApplication
) -> None:
    notes = notes_in(language, doc, button)
    note = notes["moment"]
    assert isinstance(note, str) and note and "{" not in note  # a sentence, nothing to fill in
    assert PLAYER[language] in note, (language, note)
    assert notes["source"] == note
    assert note in notes["sections"]  # type: ignore[operator]
    assert notes["choose"] != note  # the button of the picture keeps its own
    if language != "fr":
        assert note != notes_in("fr", doc, button)["moment"]  # translated, not the source
