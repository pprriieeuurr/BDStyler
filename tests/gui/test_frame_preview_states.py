"""The picture of a title at an instant, part 2: what replaces the picture when there is none, the
room reserved for it, the note and the step buttons, the languages, the deletion of the widget
while ffmpeg runs, and the real ffmpeg.

The fake extraction and the fixtures that build and read the widget are those of ``conftest.py``;
when it asks and how the instant moves: ``test_frame_preview.py``.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import shiboken6
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.core import frames
from bdstyler.core.chapters import format_timecode
from bdstyler.core.frames import (
    NoFrameError,
)
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui import frame_preview
from bdstyler.gui.chapter_slider import MAX_MS
from bdstyler.gui.frame_loader import running_jobs
from bdstyler.gui.frame_preview import PREVIEW_WIDTH, FramePreview, PreviewState
from bdstyler.i18n import SOURCE_LANGUAGE, tr
from bdstyler.models import MediaInfo, Title
from bdstyler.tasks import ToolError

if TYPE_CHECKING:
    from conftest import FakeFrames

Pump = Callable[..., None]
AnalysedTitle = Callable[..., Title]
Make = Callable[..., FramePreview]
Pictured = Callable[..., None]
Shows = Callable[[FramePreview, int], bool]
TimesHeard = Callable[[FramePreview], list[int]]


# --------------------------------------------------------------------------- #
# What replaces the picture
# --------------------------------------------------------------------------- #
def test_the_words_are_those_of_the_model() -> None:
    # they live with the rules of the model (a detection of chapters refuses a title that cannot
    # show a picture with the same sentences); the interface exports them as before
    assert frame_preview.unavailable_text is frames.unavailable_text
    assert "unavailable_text" in frame_preview.__all__


class TestDegraded:
    @staticmethod
    def titles(tmp_path: Path, analysed_title: AnalysedTitle) -> dict[str, Title]:
        video = tmp_path / "plain.mkv"
        video.write_bytes(b"video")
        return {
            "slot": Title(name="slot"),
            "not analysed": Title(name="a", source_path=video),
            "no picture": Title(
                name="b", source_path=video, media=MediaInfo(path=video, duration_ms=1000)
            ),
            "gone": analysed_title(write=False),
        }

    @pytest.mark.parametrize("which", ["slot", "not analysed", "no picture", "gone"])
    def test_a_message_stands_for_the_picture_and_the_instant_still_moves(
        self,
        which: str,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        tmp_path: Path,
        times_heard: TimesHeard,
    ) -> None:
        preview = make_preview(self.titles(tmp_path, analysed_title)[which])
        QTest.qWait(20)
        assert preview.state is PreviewState.UNAVAILABLE
        assert preview.message
        assert preview.current_image() is None
        assert not preview.can_seek
        assert not preview.slider.isEnabled()
        assert not any(button.isEnabled() for button in preview.step_buttons)
        heard = times_heard(preview)
        preview.seek(5000)
        preview.seek(-3)
        assert (heard, preview.time_ms) == ([5000, 0], 0)  # typed instants are kept, from 0 up
        preview.seek(5000)
        QTest.qWait(20)
        assert (preview.time_ms, fake_frames.calls) == (5000, [])  # nothing is asked

    @pytest.mark.parametrize("which", ["slot", "gone"])
    def test_an_instant_of_hundreds_of_hours_stops_at_what_the_widgets_count(
        self,
        which: str,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        tmp_path: Path,
        times_heard: TimesHeard,
    ) -> None:
        """No video to snap it to, and more than a slider and a signal count (2**31 ms, 596.5
        hours): a typed instant must not raise in the slot that carries it, nor go unannounced.
        """
        preview = make_preview(self.titles(tmp_path, analysed_title)[which])
        heard = times_heard(preview)
        preview.seek(360_000_000_000_000)
        assert (heard, preview.time_ms) == ([MAX_MS], MAX_MS)
        assert preview._time_label.text() == format_timecode(MAX_MS)
        assert preview.slider.value() == 0  # the handle has no room to go anywhere

    def test_each_reason_has_its_own_words(
        self, make_preview: Make, analysed_title: AnalysedTitle, tmp_path: Path
    ) -> None:
        messages = {
            which: make_preview(title).message
            for which, title in self.titles(tmp_path, analysed_title).items()
        }
        assert len(set(messages.values())) == 4
        assert messages["slot"] == tr("Ce titre attend encore sa vidéo.")
        assert messages["not analysed"] == tr("La vidéo n'est pas encore analysée.")
        assert messages["no picture"] == tr("Ce fichier ne contient pas de vidéo.")
        assert messages["gone"] == tr("Le fichier vidéo est introuvable.")

    def test_a_title_that_becomes_usable_shows_its_picture(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pictured: Pictured,
    ) -> None:
        slot = Title(name="Film")
        preview = make_preview(slot)
        preview.seek(5000)
        usable = analysed_title()
        usable.id = slot.id  # the same title, once its video is chosen and analysed
        preview.set_source(usable)
        pictured(preview)
        assert preview.can_seek and preview.slider.isEnabled()
        assert preview.time_ms == 5005  # what was typed is kept, on a picture
        assert fake_frames.times == [5005]
        assert preview.message == ""

    def test_a_failure_says_why_and_the_controls_stay(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
        shows: Shows,
    ) -> None:
        fake_frames.fail_with(ToolError("ffmpeg is not installed"))
        preview = make_preview(analysed_title())
        pump(lambda: preview.state is PreviewState.FAILED)
        assert preview.message == tr("L'image n'a pas pu être lue : {detail}").format(
            detail="ffmpeg is not installed"
        )
        assert preview.current_image() is None
        assert preview.can_seek and preview.slider.isEnabled() and preview.forward_frame.isEnabled()
        fake_frames.fail_with(None)
        preview.forward_frame.click()  # the next seek tries again
        pictured(preview)
        assert shows(preview, preview.time_ms)
        assert preview.message == ""
        assert len(fake_frames.calls) == 2

    def test_a_failure_is_tried_again_when_the_preview_is_shown_again(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
    ) -> None:
        fake_frames.fail_with(OSError("the disk is gone"))
        preview = make_preview(analysed_title())
        pump(lambda: preview.state is PreviewState.FAILED)
        fake_frames.fail_with(None)
        preview.hide()
        preview.show()
        pictured(preview)

    def test_no_picture_at_an_instant_is_worded_by_the_widget(
        self, make_preview: Make, analysed_title: AnalysedTitle, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        fake_frames.fail_with(NoFrameError("ffmpeg wrote nothing"))
        preview = make_preview(analysed_title())
        pump(lambda: preview.state is PreviewState.FAILED)
        assert preview.message == tr("Pas d'image à cet instant.")

    def test_the_cause_of_a_failure_is_one_short_line(
        self, make_preview: Make, analysed_title: AnalysedTitle, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        fake_frames.fail_with(ToolError("first line\n   second line\n" + "x" * 500))
        preview = make_preview(analysed_title())
        pump(lambda: preview.state is PreviewState.FAILED)
        assert "first line second line" in preview.message
        assert "\n" not in preview.message
        assert len(preview.message) < 250 and preview.message.endswith("…")


# --------------------------------------------------------------------------- #
# Parts: the room of the picture, the note, the chapters
# --------------------------------------------------------------------------- #
class TestParts:
    @pytest.mark.parametrize(
        ("video", "expected"),
        [
            ({}, 225),  # 1920x1080: 16:9
            ({"display_aspect_ratio": "4:3", "width": 1440}, 300),  # the shape of the pixels
            ({"display_aspect_ratio": "0:1", "width": 1920, "height": 960}, 200),  # unknown: size
            ({"display_aspect_ratio": "n/a", "width": 1280, "height": 1280}, 400),
            ({"width": 1080, "height": 1920}, 400),  # portrait: no taller than a square
            ({"width": 4000, "height": 1000}, 160),  # ultra-wide: no flatter than 2.5
            ({"width": 0, "height": 0}, 225),  # nothing known: 16:9
        ],
    )
    def test_the_room_of_the_picture_is_reserved_from_the_analysis(
        self,
        video: dict[str, object],
        expected: int,
        make_preview: Make,
        analysed_title: AnalysedTitle,
    ) -> None:
        preview = make_preview(analysed_title(**video), shown=False)
        assert preview._picture.heightForWidth(400) == expected

    def test_the_height_follows_the_width_and_does_not_collapse(
        self, make_preview: Make, analysed_title: AnalysedTitle
    ) -> None:
        preview = make_preview(None, shown=False)
        assert preview._picture.heightForWidth(900) == 506
        assert preview._picture.heightForWidth(50) == 100  # a very narrow panel

    def test_a_picture_of_the_reserved_shape_does_not_move_the_controls(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        monkeypatch: pytest.MonkeyPatch,
        pictured: Pictured,
    ) -> None:
        monkeypatch.setattr(type(fake_frames), "SIZE", (64, 36))  # 16:9, like the title
        preview = make_preview(analysed_title())
        preview.resize(400, 500)
        before = preview._picture.heightForWidth(400)
        pictured(preview)
        assert preview._picture.heightForWidth(400) == before == 225

    def test_a_picture_that_is_a_few_pixels_off_the_reserved_shape_does_not_move_them(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        monkeypatch: pytest.MonkeyPatch,
        pictured: Pictured,
    ) -> None:
        monkeypatch.setattr(type(fake_frames), "SIZE", (640, 270))  # 2.370, rounded by ffmpeg
        preview = make_preview(analysed_title(display_aspect_ratio="239:100"))  # 2.39 reserved
        before = preview._picture.heightForWidth(400)
        pictured(preview)
        assert preview._picture.heightForWidth(400) == before == 167

    def test_a_picture_of_another_shape_takes_over(
        self, make_preview: Make, analysed_title: AnalysedTitle, pictured: Pictured
    ) -> None:
        preview = make_preview(analysed_title())  # 16:9 reserved, the fake picture is 4:3
        assert preview._picture.heightForWidth(400) == 225
        pictured(preview)
        assert preview._picture.heightForWidth(400) == 300

    def test_the_picture_is_painted_scaled_to_the_widget(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        pictured: Pictured,
        fake_frames: FakeFrames,
    ) -> None:
        preview = make_preview(analysed_title())
        preview.resize(300, 400)
        preview.seek(5005, now=True)
        pictured(preview, at=5005)
        image = preview._picture.grab().toImage()
        assert image.width() > 100  # 4x3 pixels, spread over the width of the widget
        assert image.pixelColor(image.width() // 2, image.height() // 2) == fake_frames.colour(5005)

    def test_the_note_about_copied_videos_is_shown_when_asked(
        self, make_preview: Make, analysed_title: AnalysedTitle
    ) -> None:
        preview = make_preview(analysed_title(), shown=False)
        assert preview.note_label.isHidden()
        preview.set_copy_note(True)
        assert not preview.note_label.isHidden()
        assert "image clé" in preview.note_label.text()
        preview.set_copy_note(False)
        assert preview.note_label.isHidden()

    def test_the_chapters_are_marked_on_the_slider(
        self, make_preview: Make, analysed_title: AnalysedTitle, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        preview = make_preview(analysed_title(), shown=False)
        marked: list[tuple[list[int], int | None]] = []
        monkeypatch.setattr(
            preview.slider,
            "set_chapters",
            lambda times, selected=None: marked.append((times, selected)),
        )
        preview.set_chapters([0, 5000], 5000)
        preview.set_chapters([0])
        assert marked == [([0, 5000], 5000), ([0], None)]

    def test_the_step_buttons_have_names_and_tips_with_their_keys(
        self, make_preview: Make, analysed_title: AnalysedTitle
    ) -> None:
        preview = make_preview(analysed_title(), shown=False)
        buttons = preview.step_buttons
        assert len(buttons) == 6
        assert len({button.accessibleName() for button in buttons}) == 6
        assert len({button.toolTip() for button in buttons}) == 6
        assert all(button.accessibleName() and button.toolTip() for button in buttons)
        assert all(button.autoRepeat() for button in buttons)  # held, they go on


# --------------------------------------------------------------------------- #
# Languages
# --------------------------------------------------------------------------- #
TRANSLATED = [language for language in i18n.available_languages() if language != SOURCE_LANGUAGE]


def words_of(preview: FramePreview) -> list[str]:
    """Every text of the preview that a user reads, hears (accessible names) or is told."""
    return [
        preview.note_label.text(),
        preview.slider.toolTip(),
        preview.slider.accessibleName(),
        preview._picture.accessibleName(),
        preview._time_label.accessibleName(),
        preview.message,
        *(text for button in preview.step_buttons for text in (
            button.toolTip(), button.accessibleName())),
    ]  # fmt: skip


@pytest.mark.parametrize("language", TRANSLATED)
def test_the_preview_speaks_each_language_and_stays_as_narrow(
    language: str, make_preview: Make, qapp: QApplication
) -> None:
    previous = i18n.current_language()
    try:
        i18n.install(SOURCE_LANGUAGE)
        french = words_of(make_preview(Title(name="slot"), shown=False))
        assert i18n.install(language) == language
        preview = make_preview(Title(name="slot"), shown=False)
        words = words_of(preview)
        assert preview.minimumSizeHint().width() <= 260  # the panel has 310 px, margins included
    finally:
        i18n.install(previous)
    assert all(words) and all(word != source for word, source in zip(words, french, strict=True))
    if language == "en":  # and no French left in it
        assert not re.search(r"[àâçéèêëîïôûùüÿœæ«»]| [:;?!]", " ".join(words))


def test_the_preview_stays_as_narrow_in_a_wider_font(
    make_preview: Make, qapp: QApplication, wider_font: None
) -> None:
    """DejaVu Sans, the font of the CI on Linux, is wider than Segoe UI or Arial: the row of the
    fine steps and of the instant asked for 277 px there, 17 more than the panel gives it.
    """
    preview = make_preview(Title(name="slot"), shown=False)
    assert preview.minimumSizeHint().width() <= 260  # the panel has 310 px, margins included


# --------------------------------------------------------------------------- #
# Lifetime
# --------------------------------------------------------------------------- #
def test_deleting_the_preview_while_a_picture_is_read_leaves_nothing_behind(
    make_preview: Make, analysed_title: AnalysedTitle, fake_frames: FakeFrames, pump: Pump
) -> None:
    fake_frames.hold()
    preview = make_preview(analysed_title())
    pump(lambda: fake_frames.calls)
    shiboken6.delete(preview)
    pump(lambda: running_jobs() == 0)  # the job saw its owner go and stopped
    assert len(fake_frames.cancelled) == 1
    QTest.qWait(20)  # nothing arrives for a widget that is gone


# --------------------------------------------------------------------------- #
# With ffmpeg
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg and ffprobe not in the PATH",
)
@pytest.mark.parametrize("container", ["mkv", "ts"])
def test_the_picture_on_show_is_the_picture_of_the_clip_at_that_instant(
    container: str,
    make_preview: Make,
    fake_frames: FakeFrames,
    numbered_clip: Callable[..., Path],
    reference_frames: Callable[[Path, int], list[bytes]],
    pictured: Pictured,
) -> None:
    fake_frames.use_real()
    clip = numbered_clip(container, seconds=4, fps=25)
    pictures = reference_frames(clip, PREVIEW_WIDTH)  # the whole clip, decoded in one go
    preview = make_preview(Title(source_path=clip, media=probe_media(clip)))
    pictured(preview, timeout=30)
    for index in (0, 37, len(pictures) - 1):
        at = index * 40  # 25 pictures a second
        preview.seek(at, now=True)
        pictured(preview, at=at, timeout=30)
        image = preview.current_image()
        assert image is not None
        assert (image.width(), image.height()) == (PREVIEW_WIDTH, 360)
        assert bytes(image.constBits()) == pictures[index], (container, index)
