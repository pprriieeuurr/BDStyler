"""The picture of a title at an instant, part 1: when it asks for a picture and when it does not,
how the instant moves (the debounce, the late pictures that are dropped) and what it is made of.

The extraction is the fake of ``conftest.py`` (its picture is 4x3 pixels, coloured by the instant),
and ``make_preview``, ``pictured``, ``shows`` and ``times_heard`` of the same file build and read
the widget. What replaces the picture, the parts, the languages and ffmpeg itself:
``test_frame_preview_states.py``.
"""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from bdstyler.core import frames
from bdstyler.core.frames import (
    FrameCache,
    FrameKey,
    frame_key,
    frame_source,
    last_frame_ms,
    snap,
)
from bdstyler.gui import frame_preview
from bdstyler.gui.frame_loader import running_jobs, shared_cache
from bdstyler.gui.frame_preview import PREVIEW_WIDTH, FramePreview, PreviewState
from bdstyler.i18n import tr
from bdstyler.models import ScanType, Title
from bdstyler.tasks import ToolError

if TYPE_CHECKING:
    from conftest import FakeFrames

Pump = Callable[..., None]
AnalysedTitle = Callable[..., Title]
Make = Callable[..., FramePreview]
Pictured = Callable[..., None]
Shows = Callable[[FramePreview, int], bool]
TimesHeard = Callable[[FramePreview], list[int]]


def key_of(title: Title, time_ms: int) -> FrameKey:
    source = frame_source(title)
    assert not isinstance(source, frames.Unavailable)
    return frame_key(source, time_ms, PREVIEW_WIDTH)


# --------------------------------------------------------------------------- #
# Asking only when seen
# --------------------------------------------------------------------------- #
class TestVisibility:
    def test_a_hidden_preview_asks_for_nothing(
        self, make_preview: Make, analysed_title: AnalysedTitle, fake_frames: FakeFrames
    ) -> None:
        preview = make_preview(analysed_title(), shown=False)
        preview.seek(5000)
        preview.seek(9000, now=True)
        QTest.qWait(30)
        assert fake_frames.calls == []
        assert preview.state is PreviewState.IDLE
        assert preview.time_ms == snap(frame_source(analysed_title()), 9000)  # type: ignore[arg-type]

    def test_showing_it_asks_once_for_the_current_instant(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pictured: Pictured,
        shows: Shows,
    ) -> None:
        title = analysed_title()
        preview = make_preview(title, shown=False)
        preview.seek(5000)
        preview.show()
        pictured(preview)
        assert fake_frames.calls == [key_of(title, preview.time_ms)]
        assert fake_frames.calls[0].width == PREVIEW_WIDTH
        assert shows(preview, preview.time_ms)

    def test_the_picture_arrives_as_an_image_of_its_own_size(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pictured: Pictured,
    ) -> None:
        preview = make_preview(analysed_title())
        assert preview.current_image() is None
        pictured(preview)
        image = preview.current_image()
        assert image is not None
        assert (image.width(), image.height()) == fake_frames.SIZE  # as extracted, not scaled
        assert preview.message == ""

    def test_giving_a_title_to_a_shown_preview_asks_at_once_for_its_start(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pictured: Pictured,
    ) -> None:
        preview = make_preview(None)
        preview.set_source(analysed_title())
        pictured(preview)
        assert fake_frames.times == [0]

    def test_hiding_it_cancels_what_runs(
        self, make_preview: Make, analysed_title: AnalysedTitle, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        fake_frames.hold()
        preview = make_preview(analysed_title())
        pump(lambda: fake_frames.calls)
        assert preview.state is PreviewState.LOADING
        preview.hide()
        pump(lambda: fake_frames.cancelled)
        assert preview.state is PreviewState.IDLE
        pump(lambda: running_jobs() == 0)
        assert preview.current_image() is None  # nothing was shown

    def test_showing_it_again_asks_again_unless_the_picture_is_there(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
    ) -> None:
        preview = make_preview(analysed_title())
        pictured(preview)
        preview.hide()
        preview.show()
        assert preview.state is PreviewState.SHOWN  # the picture of this instant is on show
        preview.hide()
        preview.seek(5000)
        preview.show()
        pump(lambda: len(fake_frames.calls) == 2 and preview.state is PreviewState.SHOWN)
        assert fake_frames.times == [0, preview.time_ms]

    def test_a_file_replaced_while_hidden_is_read_again_when_shown(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
    ) -> None:
        title = analysed_title()
        assert title.source_path is not None
        preview = make_preview(title)
        pictured(preview)
        preview.hide()
        title.source_path.write_bytes(b"another video, longer than the first one")
        preview.show()
        pump(lambda: len(fake_frames.calls) == 2)
        assert fake_frames.calls[0].stamp != fake_frames.calls[1].stamp
        assert fake_frames.calls[0].time_ms == fake_frames.calls[1].time_ms

    def test_a_file_that_went_while_hidden_is_a_message_when_shown(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pictured: Pictured,
    ) -> None:
        title = analysed_title()
        assert title.source_path is not None
        preview = make_preview(title)
        pictured(preview)
        preview.hide()
        title.source_path.unlink()
        preview.show()
        assert preview.state is PreviewState.UNAVAILABLE
        assert preview.message == tr("Le fichier vidéo est introuvable.")
        assert preview.current_image() is None
        assert not preview.can_seek

    def test_a_change_of_what_can_be_shown_is_announced(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pictured: Pictured,
    ) -> None:
        title = analysed_title()
        assert title.source_path is not None
        preview = make_preview(None)
        announced: list[bool] = []
        preview.sourceChanged.connect(lambda: announced.append(preview.can_seek))
        preview.set_source(title)  # a title, a source
        preview.set_source(title)  # the same one: nothing changed
        assert announced == [True]
        pictured(preview)
        preview.hide()
        title.source_path.unlink()
        preview.show()  # the file went while it was hidden
        assert announced == [True, False]
        preview.set_source(None)
        assert announced == [True, False, False]


# --------------------------------------------------------------------------- #
# Seeking
# --------------------------------------------------------------------------- #
class TestSeek:
    def test_five_seeks_in_a_burst_ask_once_for_the_last(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
        times_heard: TimesHeard,
    ) -> None:
        preview = make_preview(analysed_title(), debounce_ms=300)
        pictured(preview)
        heard = times_heard(preview)
        for ms in (1000, 2000, 3000, 4000, 5000):
            preview.seek(ms)
        assert len(heard) == 5  # the instant follows each one
        pump(lambda: len(fake_frames.calls) == 2 and preview.state is PreviewState.SHOWN)
        assert fake_frames.times == [0, preview.time_ms]
        assert preview.time_ms == heard[-1]

    def test_a_seek_waits_for_the_quiet_time_and_now_does_not(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
    ) -> None:
        preview = make_preview(analysed_title(), debounce_ms=60_000)  # it would never come
        pictured(preview)
        preview.seek(3000)
        QTest.qWait(30)
        assert fake_frames.times == [0]
        preview.seek(3000, now=True)
        pump(lambda: len(fake_frames.calls) == 2 and preview.state is PreviewState.SHOWN)
        assert fake_frames.times == [0, preview.time_ms]

    def test_seeking_far_asks_for_a_frame_that_is_not_the_one_on_show(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
        shows: Shows,
    ) -> None:
        preview = make_preview(analysed_title())
        pictured(preview)
        assert shows(preview, 0)
        preview.seek(5000, now=True)
        pump(lambda: shows(preview, 5005))  # another picture, that of the instant asked for

    def test_the_previous_picture_stays_while_the_next_one_is_made(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
        shows: Shows,
    ) -> None:
        preview = make_preview(analysed_title())
        pictured(preview)
        fake_frames.hold()
        preview.seek(5000, now=True)
        pump(lambda: len(fake_frames.calls) == 2)
        assert preview.state is PreviewState.LOADING
        assert shows(preview, 0)  # still the first picture
        assert preview.message == ""
        fake_frames.release()
        pump(lambda: shows(preview, preview.time_ms))

    def test_with_no_picture_yet_a_message_says_it_is_read(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
    ) -> None:
        fake_frames.hold()
        preview = make_preview(analysed_title())
        pump(lambda: fake_frames.calls)
        assert (preview.state, preview.message) == (
            PreviewState.LOADING,
            tr("Lecture de l'image…"),
        )
        fake_frames.release()
        pictured(preview)
        assert preview.message == ""

    def test_a_picture_that_comes_late_is_not_shown(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
        shows: Shows,
    ) -> None:
        title = analysed_title()
        old = key_of(title, 0)
        fake_frames.ignore_cancel = True  # ffmpeg that was about to finish
        fake_frames.hold(old)
        preview = make_preview(title)
        pump(lambda: fake_frames.calls == [old])
        shown: list[int] = []
        original = preview._picture.show_image
        preview._picture.show_image = lambda image: (  # type: ignore[method-assign]
            shown.append(image.pixelColor(0, 0).red()),
            original(image),
        )
        preview.seek(5005, now=True)
        fake_frames.release(old)  # the old picture comes, after the new one was asked for
        pictured(preview)
        assert fake_frames.times == [0, 5005]
        assert shown == [fake_frames.colour(5005).red()]  # only the new one was ever shown
        assert shows(preview, 5005)
        assert shared_cache().get(old) is not None  # kept, for later

    def test_a_picture_of_another_instant_is_not_taken(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
    ) -> None:
        title = analysed_title()
        fake_frames.hold()
        preview = make_preview(title)
        pump(lambda: fake_frames.calls)
        preview._on_loaded(key_of(title, 4000), fake_frames.frame(4000))
        preview._on_failed(key_of(title, 4000), ToolError("not for this instant"))
        assert (preview.state, preview.current_image()) == (PreviewState.LOADING, None)
        fake_frames.release()
        pictured(preview)

    def test_an_instant_asked_for_again_while_another_runs_comes_back_from_the_cache(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
        shows: Shows,
    ) -> None:
        preview = make_preview(analysed_title())
        pictured(preview)
        preview.seek(5000, now=True)
        pictured(preview)
        fake_frames.hold()
        preview.seek(9000, now=True)
        pump(lambda: len(fake_frames.calls) == 3)
        preview.seek(0, now=True)  # back to the first picture: it is in the cache
        assert preview.state is PreviewState.SHOWN
        assert shows(preview, 0)
        pump(lambda: fake_frames.cancelled)  # and the extraction of 9000 is no longer wanted
        assert len(fake_frames.calls) == 3
        fake_frames.release()

    def test_the_picture_on_show_is_not_asked_for_again_even_if_the_cache_forgot_it(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
    ) -> None:
        preview = make_preview(analysed_title(), cache=FrameCache(0))  # keeps nothing
        pictured(preview)
        preview.seek(5000, now=True)
        pictured(preview, at=5005)
        fake_frames.hold()
        preview.seek(9000, now=True)
        pump(lambda: len(fake_frames.calls) == 3)
        preview.seek(5005, now=True)  # the picture that is still on show
        assert preview.state is PreviewState.SHOWN
        pump(lambda: fake_frames.cancelled)  # what ran for 9000 is dropped
        preview.hide()
        preview.show()
        assert (preview.state, len(fake_frames.calls)) == (PreviewState.SHOWN, 3)
        fake_frames.release()

    def test_stop_drops_what_runs_and_the_next_seek_asks_again(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pump: Pump,
        pictured: Pictured,
    ) -> None:
        fake_frames.hold()
        preview = make_preview(analysed_title())
        pump(lambda: fake_frames.calls)
        preview.stop()
        assert preview.state is PreviewState.IDLE
        pump(lambda: fake_frames.cancelled)
        fake_frames.release()
        pump(lambda: running_jobs() == 0)
        preview.seek(2000, now=True)
        pictured(preview)
        assert fake_frames.times == [0, preview.time_ms]

    def test_pictures_come_from_the_cache_given_or_the_shared_one(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pictured: Pictured,
    ) -> None:
        own = FrameCache()
        preview = make_preview(analysed_title(), cache=own)
        pictured(preview)
        assert len(own) == 1

    def test_an_interlaced_video_is_asked_deinterlaced(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pictured: Pictured,
    ) -> None:
        preview = make_preview(analysed_title(scan_type=ScanType.INTERLACED))
        pictured(preview)
        assert fake_frames.calls[0].deinterlace is True


# --------------------------------------------------------------------------- #
# The instant
# --------------------------------------------------------------------------- #
class TestInstant:
    def test_it_is_kept_within_the_video_and_on_a_picture(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        times_heard: TimesHeard,
    ) -> None:
        title = analysed_title()
        preview = make_preview(title, shown=False)
        source = frame_source(title)
        assert not isinstance(source, frames.Unavailable)
        heard = times_heard(preview)
        preview.seek(-5)
        preview.seek(10**9)
        preview.seek(1000)  # picture 24 (1001 ms) is the first at or after it
        assert heard == [0, last_frame_ms(source), 1001]
        assert preview.time_ms == 1001
        assert preview.slider.maximum() == last_frame_ms(source)  # the slider ends where it does

    def test_a_step_of_one_picture_goes_by_the_rate(
        self, make_preview: Make, analysed_title: AnalysedTitle
    ) -> None:
        preview = make_preview(analysed_title(), shown=False)
        for expected in (41, 83, 125):  # 23.976 pictures a second
            preview.forward_frame.click()
            assert preview.time_ms == expected
        preview.back_frame.click()
        assert preview.time_ms == 83

    def test_steps_from_a_chapter_just_after_a_picture_show_each_picture_once(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pictured: Pictured,
    ) -> None:
        picture = Fraction(1001, 24_000)  # 23.976 pictures a second
        plain = fake_frames.frame
        # the fake tells when its picture shows, as ffmpeg does: the first at or after the instant
        fake_frames.frame = lambda time_ms, size=None: dataclasses.replace(  # type: ignore[method-assign]
            plain(time_ms, size),
            time=math.ceil(Fraction(2 * time_ms - 1, 2000) / picture) * picture,
        )
        preview = make_preview(analysed_title())
        # a chapter 1 ms after picture 24 (1001 ms): picture 25 shows there
        preview.seek(1002, exact=True, now=True)
        pictured(preview, at=1002)
        preview.forward_frame.click()
        preview.forward_frame.click()  # before the picture of the first step is read
        assert preview.time_ms == 1124  # picture 27 is at 1126 ms
        pictured(preview, at=1124)
        preview.back_frame.click()
        assert preview.time_ms == 1082  # picture 26, at 1084 ms

    def test_a_step_of_a_second_back_returns_to_the_start(
        self, make_preview: Make, analysed_title: AnalysedTitle
    ) -> None:
        preview = make_preview(analysed_title(), shown=False)
        preview.seek(125)
        preview.forward_second.click()
        assert preview.time_ms == 1126  # 24 pictures, a little over a second
        preview.back_second.click()
        assert preview.time_ms == 125

    def test_the_ten_second_buttons_do_what_page_down_and_page_up_do(
        self, make_preview: Make, analysed_title: AnalysedTitle
    ) -> None:
        preview = make_preview(analysed_title(), shown=False)
        preview.seek(125)
        preview.forward_ten.click()
        assert preview.time_ms == 10_135  # 240 pictures at 23.976 from 125 ms
        preview.back_ten.click()
        assert preview.time_ms == 125
        preview.back_ten.click()
        assert preview.time_ms == 0  # not before the start
        QTest.keyClick(preview.slider, Qt.Key.Key_PageUp)
        assert preview.time_ms == 10_010  # the key is the same step from the start
        preview.seek(125)
        preview.slider.stepRequested.emit(0, 10)
        assert preview.time_ms == 10_135

    def test_the_ten_second_buttons_stop_at_the_ends(
        self, make_preview: Make, analysed_title: AnalysedTitle
    ) -> None:
        title = analysed_title()
        preview = make_preview(title, shown=False)
        source = frame_source(title)
        assert not isinstance(source, frames.Unavailable)
        preview.seek(10**9)
        preview.forward_ten.click()
        assert preview.time_ms == last_frame_ms(source)

    def test_the_slider_and_the_keys_move_it_too(
        self, make_preview: Make, analysed_title: AnalysedTitle
    ) -> None:
        title = analysed_title()
        preview = make_preview(title, shown=False)
        source = frame_source(title)
        assert not isinstance(source, frames.Unavailable)
        preview.slider.seekRequested.emit(10_000)
        assert preview.time_ms == snap(source, 10_000) == 10_010
        assert preview.slider.value() == 10_010  # and the handle is on the picture
        preview.slider.stepRequested.emit(2, 0)
        assert preview.time_ms == 10_093
        preview.slider.stepRequested.emit(0, 10)
        assert preview.time_ms == 20_103  # 10 s is 240 pictures
        QTest.keyClick(preview.slider, Qt.Key.Key_Left)
        assert preview.time_ms == 20_061
        QTest.keyClick(preview.slider, Qt.Key.Key_End)
        assert preview.time_ms == last_frame_ms(source)
        QTest.keyClick(preview.slider, Qt.Key.Key_Home)
        assert preview.time_ms == 0

    def test_the_time_is_written_as_a_timecode(
        self, make_preview: Make, analysed_title: AnalysedTitle
    ) -> None:
        preview = make_preview(analysed_title(7_300_000), shown=False)  # a long film
        preview.seek(3_723_456)
        assert preview.time_ms == 3_723_469  # the picture at or after what was asked
        assert preview._time_label.text() == "01:02:03.469"

    def test_a_refresh_with_the_same_title_changes_nothing(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        monkeypatch: pytest.MonkeyPatch,
        pictured: Pictured,
        times_heard: TimesHeard,
    ) -> None:
        title = analysed_title()
        preview = make_preview(title)
        pictured(preview)
        preview.seek(5000, now=True)
        pictured(preview)
        heard = times_heard(preview)
        stats: list[Title] = []
        monkeypatch.setattr(
            frame_preview, "frame_source", lambda found: stats.append(found) or None
        )
        preview.set_source(title)
        preview.set_source(title)
        assert (stats, heard) == ([], [])  # no stat, no signal
        assert (preview.time_ms, len(fake_frames.calls), preview.state) == (
            5005,
            2,
            PreviewState.SHOWN,
        )

    def test_another_title_starts_at_its_beginning(
        self,
        make_preview: Make,
        analysed_title: AnalysedTitle,
        fake_frames: FakeFrames,
        pictured: Pictured,
        times_heard: TimesHeard,
    ) -> None:
        preview = make_preview(analysed_title())
        pictured(preview)
        preview.seek(5000, now=True)
        pictured(preview)
        heard = times_heard(preview)
        preview.set_source(analysed_title())
        assert (preview.time_ms, heard) == (0, [0])
        pictured(preview)
        assert fake_frames.times[-1] == 0

    def test_the_same_title_analysed_again_keeps_its_instant_within_the_new_video(
        self, make_preview: Make, analysed_title: AnalysedTitle
    ) -> None:
        title = analysed_title(60_000)
        assert title.media is not None
        preview = make_preview(title, shown=False)
        preview.seek(50_000)
        title.media = dataclasses.replace(title.media, duration_ms=120_000)
        preview.set_source(title)
        assert preview.time_ms == 50_008  # kept
        title.media = dataclasses.replace(title.media, duration_ms=20_000)
        preview.set_source(title)
        source = frame_source(title)
        assert not isinstance(source, frames.Unavailable)
        assert preview.time_ms == last_frame_ms(source) <= 20_000  # and kept within the video
        assert preview.slider.maximum() == preview.time_ms

    def test_two_titles_of_the_same_video_are_two_titles(
        self, make_preview: Make, analysed_title: AnalysedTitle, times_heard: TimesHeard
    ) -> None:
        first = analysed_title()
        second = Title(name="Copy", source_path=first.source_path, media=first.media)
        preview = make_preview(first, shown=False)
        preview.seek(5000)
        heard = times_heard(preview)
        preview.set_source(second)  # same file, same analysis: the pictures are the same
        assert (preview.time_ms, heard) == (0, [0])  # the instant is that of a title

    def test_the_same_title_with_another_file_is_read_again(
        self, make_preview: Make, analysed_title: AnalysedTitle, tmp_path: Path
    ) -> None:
        title = analysed_title()
        preview = make_preview(title, shown=False)
        assert preview.can_seek
        title.source_path = tmp_path / "chosen-later.mkv"  # not there (yet): the analysis is old
        preview.set_source(title)
        assert preview.state is PreviewState.UNAVAILABLE
        assert preview.message == tr("Le fichier vidéo est introuvable.")

    def test_no_title_is_an_empty_preview(
        self, make_preview: Make, analysed_title: AnalysedTitle, times_heard: TimesHeard
    ) -> None:
        preview = make_preview(analysed_title(), shown=False)
        preview.seek(5000)
        heard = times_heard(preview)
        preview.set_source(None)
        preview.set_source(None)
        assert (preview.state, preview.message, preview.time_ms, heard) == (
            PreviewState.IDLE,
            "",
            0,
            [0],
        )
        assert not (preview.can_seek or preview.slider.isEnabled())
