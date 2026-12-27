"""The dialog to choose an instant on the picture of a title.

The picture, the slider and the steps are those of ``FramePreview`` (``test_frame_preview.py``);
here: the opening instant, the field and the preview that follow each other, what is answered, and
the states without a picture. The extraction is the fake of ``conftest.py``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING

import pytest
import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox

from bdstyler import i18n
from bdstyler.core.frames import FrameSource, frame_source, snap
from bdstyler.gui.design.dialog import SIDE_MARGIN
from bdstyler.gui.frame_loader import running_jobs
from bdstyler.gui.frame_picker import FramePickerDialog
from bdstyler.gui.frame_preview import FramePreview, PreviewState
from bdstyler.i18n import SOURCE_LANGUAGE
from bdstyler.models import Title
from bdstyler.tasks import ToolError

if TYPE_CHECKING:
    from conftest import FakeFrames

Pump = Callable[..., None]
AnalysedTitle = Callable[..., Title]
MakePicker = Callable[..., FramePickerDialog]
Shows = Callable[[FramePreview, int], bool]


@pytest.fixture
def make_picker(qapp: QApplication) -> Iterator[MakePicker]:
    """``make_picker(title, time_ms=0, *, shown=True)``: the dialog, shown (not run: nothing
    here blocks) unless ``shown`` is false; closed at the end of the test.
    """
    made: list[FramePickerDialog] = []

    def build(title: Title, time_ms: int = 0, *, shown: bool = True) -> FramePickerDialog:
        dialog = FramePickerDialog(title, time_ms)
        made.append(dialog)
        if shown:
            dialog.show()
            qapp.processEvents()
        return dialog

    yield build
    for dialog in made:
        if shiboken6.isValid(dialog):
            dialog.hide()


def snapped(title: Title, time_ms: int) -> int:
    """The instant of the picture shown at ``time_ms``."""
    source = frame_source(title)
    assert isinstance(source, FrameSource)
    return snap(source, time_ms)


def timecode_of(ms: int) -> str:
    seconds, millis = divmod(ms, 1000)
    return f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}.{millis:03d}"


# --------------------------------------------------------------------------- #
# Opening
# --------------------------------------------------------------------------- #
class TestOpening:
    def test_it_opens_on_the_picture_of_the_given_instant(
        self,
        make_picker: MakePicker,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        shows: Shows,
    ) -> None:
        dialog = make_picker(analysed_title(), 20_000)
        pump(lambda: shows(dialog.preview, 20_020))
        assert fake_frames.times == [20_020]  # one request, for the picture of 20 s
        assert dialog.time_ms == 20_020
        assert dialog.time_input.text() == "00:00:20.020"
        assert dialog.minimumWidth() >= 560

    def test_the_instant_is_shown_once(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle
    ) -> None:
        """The field under the picture shows the instant: the preview does not repeat it."""
        dialog = make_picker(analysed_title(), 20_000)
        assert dialog.time_input.isVisible()
        assert not dialog.preview._time_label.isVisible()

    def test_it_opens_high_enough_for_the_whole_picture(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle, fake_frames: FakeFrames
    ) -> None:
        """Not a small picture between two empty bars: the picture area is as high as the width
        of the dialog asks for (the size hint of a dialog does not know that).

        The extraction is held: the fake picture is 4x3, and its arrival changes the aspect that
        the title reserved (the dialog is sized for the title's, as it is for a real picture, which
        has it), so the answer would depend on whether the worker thread was quicker than the
        measure.
        """
        fake_frames.hold()
        dialog = make_picker(analysed_title(), 0)
        area = dialog.preview._picture
        # the area takes the width of the dialog, between the margins that every dialog has
        assert area.width() >= dialog.width() - 2 * SIDE_MARGIN - 2
        assert area.height() >= area.heightForWidth(area.width())

    def test_an_instant_past_the_video_opens_on_its_last_picture(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle
    ) -> None:
        dialog = make_picker(analysed_title(), 10_000_000)
        assert dialog.time_ms == 59_934
        assert dialog.time_input.text() == "00:00:59.934"

    def test_a_dialog_that_is_not_shown_asks_for_nothing(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle, fake_frames: FakeFrames
    ) -> None:
        dialog = make_picker(analysed_title(), 20_000, shown=False)
        QTest.qWait(30)
        assert fake_frames.calls == []
        assert dialog.time_ms == 20_020


# --------------------------------------------------------------------------- #
# The field and the preview
# --------------------------------------------------------------------------- #
class TestField:
    def test_moving_the_preview_writes_the_instant_in_the_field(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle
    ) -> None:
        dialog = make_picker(analysed_title(), 20_000)
        dialog.preview.forward_frame.click()
        assert dialog.time_input.text() == "00:00:20.061"
        dialog.preview.slider.seekRequested.emit(10_000)
        assert dialog.time_input.text() == timecode_of(dialog.preview.time_ms) == "00:00:10.010"
        dialog.preview.back_second.click()
        assert dialog.time_input.text() == timecode_of(dialog.preview.time_ms)

    def test_typing_a_timecode_moves_the_preview_without_touching_the_field(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle
    ) -> None:
        title = analysed_title()
        dialog = make_picker(title)
        dialog.time_input.clear()
        typed = ""
        for character in "00:00:45.678":  # "00:00:4", "00:00:45.6"… all read as instants
            QTest.keyClick(dialog.time_input, character)
            typed += character
            assert dialog.time_input.text() == typed
        assert dialog.preview.time_ms == snapped(title, 45_678)
        assert dialog.time_ms == snapped(title, 45_678)
        assert dialog.time_input.text() == "00:00:45.678"  # as typed, until it is done with

    def test_enter_shows_the_instant_of_the_picture_and_accepts_it(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle
    ) -> None:
        title = analysed_title()
        dialog = make_picker(title)
        dialog.time_input.clear()
        QTest.keyClicks(dialog.time_input, "00:00:45.678")
        QTest.keyClick(dialog.time_input, Qt.Key.Key_Return)
        assert dialog.result() == QDialog.DialogCode.Accepted
        assert dialog.time_input.text() == timecode_of(snapped(title, 45_678))
        assert dialog.time_ms == snapped(title, 45_678) != 45_678

    def test_a_text_that_is_no_instant_cannot_be_accepted(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle
    ) -> None:
        dialog = make_picker(analysed_title(), 20_000)
        dialog.time_input.selectAll()
        QTest.keyClicks(dialog.time_input, "abc")
        assert not dialog.ok_button.isEnabled()
        QTest.keyClick(dialog.time_input, Qt.Key.Key_Return)
        assert dialog.result() == QDialog.DialogCode.Rejected  # nothing was accepted
        assert dialog.time_input.text() == "abc"  # nor written over
        assert dialog.time_ms == 20_020  # the picture did not move
        dialog.time_input.setText("00:00:05.000")
        assert dialog.ok_button.isEnabled()

    def test_an_instant_typed_past_the_video_is_shown_as_its_last_picture(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle
    ) -> None:
        dialog = make_picker(analysed_title())
        dialog.time_input.clear()
        QTest.keyClicks(dialog.time_input, "01:30:00.000")
        QTest.keyClick(dialog.time_input, Qt.Key.Key_Return)
        assert dialog.time_input.text() == "00:00:59.934"
        assert dialog.time_ms == 59_934


# --------------------------------------------------------------------------- #
# The answer
# --------------------------------------------------------------------------- #
class TestAnswer:
    def test_choosing_this_picture_answers_with_its_instant(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle
    ) -> None:
        dialog = make_picker(analysed_title(), 20_000)
        dialog.preview.forward_frame.click()
        assert dialog.ok_button.text() == "Choisir cette image"
        dialog.ok_button.click()
        assert dialog.result() == QDialog.DialogCode.Accepted
        assert dialog.time_ms == 20_061

    def test_cancel_rejects(self, make_picker: MakePicker, analysed_title: AnalysedTitle) -> None:
        dialog = make_picker(analysed_title(), 20_000)
        assert dialog.isVisible()
        dialog.buttons.button(QDialogButtonBox.StandardButton.Cancel).click()
        assert dialog.result() == QDialog.DialogCode.Rejected
        assert not dialog.isVisible()  # closed, which is all that the default result does not say

    def test_the_two_buttons_have_no_access_key_in_common(
        self, make_picker: MakePicker, analysed_title: AnalysedTitle
    ) -> None:
        dialog = make_picker(analysed_title())
        keys = [
            text[text.index("&") + 1].lower()
            for button in dialog.buttons.buttons()
            if "&" in (text := button.text().replace("&&", ""))
        ]
        assert len(keys) == len(set(keys))


# --------------------------------------------------------------------------- #
# Without a picture
# --------------------------------------------------------------------------- #
class TestWithoutPicture:
    @pytest.mark.parametrize("kind", ["slot", "file gone"])
    def test_a_message_replaces_the_picture_and_a_typed_instant_is_answered(
        self,
        kind: str,
        make_picker: MakePicker,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
    ) -> None:
        title = Title(name="Slot") if kind == "slot" else analysed_title(write=False)
        dialog = make_picker(title, 7_000)
        assert dialog.preview.state is PreviewState.UNAVAILABLE and dialog.preview.message
        assert dialog.time_input.text() == "00:00:07.000"  # nothing to snap to
        dialog.time_input.selectAll()
        QTest.keyClicks(dialog.time_input, "00:01:30.500")
        assert dialog.ok_button.isEnabled()
        dialog.ok_button.click()
        assert dialog.result() == QDialog.DialogCode.Accepted
        assert dialog.time_ms == 90_500
        assert fake_frames.calls == []

    def test_a_failing_extraction_leaves_the_instant_to_choose(
        self,
        make_picker: MakePicker,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
    ) -> None:
        fake_frames.fail_with(ToolError("ffmpeg est introuvable"))
        dialog = make_picker(analysed_title(), 20_000)
        pump(lambda: dialog.preview.state is PreviewState.FAILED)
        assert dialog.ok_button.isEnabled() and dialog.preview.slider.isEnabled()
        dialog.preview.forward_frame.click()
        assert dialog.time_input.text() == "00:00:20.061"


# --------------------------------------------------------------------------- #
# Lifetime and languages
# --------------------------------------------------------------------------- #
def test_deleting_the_dialog_while_a_picture_is_read_leaves_nothing_behind(
    make_picker: MakePicker,
    analysed_title: AnalysedTitle,
    fake_frames: FakeFrames,
    pump: Pump,
) -> None:
    fake_frames.hold()
    dialog = make_picker(analysed_title(), 20_000)
    pump(lambda: fake_frames.calls)
    shiboken6.delete(dialog)
    pump(lambda: running_jobs() == 0)
    assert len(fake_frames.cancelled) == 1


@pytest.mark.parametrize(
    "language", [name for name in i18n.available_languages() if name != SOURCE_LANGUAGE]
)
def test_the_dialog_speaks_each_language(
    language: str, make_picker: MakePicker, analysed_title: AnalysedTitle
) -> None:
    previous = i18n.current_language()
    try:
        title = analysed_title()
        i18n.install(SOURCE_LANGUAGE)
        french = make_picker(title, shown=False)
        source = [french.windowTitle(), french.ok_button.text()]
        assert i18n.install(language) == language
        dialog = make_picker(title, shown=False)
        words = [dialog.windowTitle(), dialog.ok_button.text()]
    finally:
        i18n.install(previous)
    assert all(words) and all(
        word != original for word, original in zip(words, source, strict=True)
    )
