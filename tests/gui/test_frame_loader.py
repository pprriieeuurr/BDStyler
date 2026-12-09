"""The loader of the pictures of a title: one extraction at a time, the latest one wanted, and no
thread or process left behind. The extraction is the fake of ``conftest.py`` (held, failed or
counted at will); the last tests run ffmpeg and the application's quit for real.
"""

from __future__ import annotations

import subprocess
import sys
import textwrap
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import shiboken6
from PySide6.QtCore import QObject, QThread
from PySide6.QtWidgets import QApplication

from bdstyler.core.frames import Frame, FrameCache, FrameKey, extract_for_preview
from bdstyler.gui import frame_loader
from bdstyler.gui.frame_loader import FrameLoader, running_jobs, shared_cache, stop_all_jobs
from bdstyler.i18n import tr
from bdstyler.tasks import OperationCancelled, ToolError

if TYPE_CHECKING:
    from conftest import FakeFrames

Pump = Callable[..., None]


def key_at(time_ms: int = 0, *, name: str = "film.mkv", width: int = 640) -> FrameKey:
    return FrameKey(Path(name), (1, 2), 0, time_ms, width, False)


class Heard:
    """What a loader said, in order."""

    def __init__(self, loader: FrameLoader) -> None:
        self.loaded: list[tuple[FrameKey, Frame]] = []
        self.failed: list[tuple[FrameKey, BaseException]] = []
        loader.loaded.connect(lambda key, frame: self.loaded.append((key, frame)))
        loader.failed.connect(lambda key, error: self.failed.append((key, error)))

    @property
    def keys(self) -> list[FrameKey]:
        return [key for key, _ in self.loaded]


@pytest.fixture
def cache() -> FrameCache:
    return FrameCache()


@pytest.fixture
def loader(qapp: QApplication, cache: FrameCache) -> FrameLoader:
    return FrameLoader(cache)


@pytest.fixture
def heard(loader: FrameLoader) -> Heard:
    return Heard(loader)


def settled(loader: FrameLoader) -> Callable[[], bool]:
    return lambda: not loader.is_busy()


# --------------------------------------------------------------------------- #
# Delivery and cache
# --------------------------------------------------------------------------- #
class TestDelivery:
    def test_a_request_is_loaded_once_and_kept(
        self,
        loader: FrameLoader,
        heard: Heard,
        cache: FrameCache,
        fake_frames: FakeFrames,
        pump: Pump,
    ) -> None:
        key = key_at(1500)
        loader.request(key)
        pump(lambda: heard.loaded)
        pump(settled(loader))
        assert heard.loaded == [(key, fake_frames.frame(1500))]
        assert fake_frames.calls == [key]
        assert cache.get(key) == fake_frames.frame(1500)
        assert heard.failed == []

    def test_a_cached_key_is_loaded_before_request_returns(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        key = key_at(40)
        loader.request(key)
        pump(lambda: heard.loaded)
        pump(settled(loader))
        loader.request(key)
        assert heard.keys == [key, key]  # the second one has arrived, with no event processed
        assert not loader.is_busy()
        assert fake_frames.calls == [key]  # and nothing was extracted for it

    def test_the_cache_is_looked_up_by_the_whole_key(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        loader.request(key_at(40))
        pump(lambda: heard.loaded)
        pump(settled(loader))
        loader.request(key_at(40, width=320))  # same instant, other width: another picture
        pump(lambda: len(heard.loaded) == 2)
        assert [key.width for key in fake_frames.calls] == [640, 320]

    def test_loaders_share_one_cache_unless_given_their_own(
        self, qapp: QApplication, pump: Pump
    ) -> None:
        first, second = FrameLoader(), FrameLoader()
        arrived = Heard(second)
        key = key_at(900)
        first.request(key)
        pump(lambda: shared_cache().get(key) is not None)
        second.request(key)
        assert arrived.keys == [key]  # from the cache of the first, at once

    def test_a_cache_that_is_empty_is_still_the_one_given(
        self, loader: FrameLoader, heard: Heard, cache: FrameCache, pump: Pump
    ) -> None:
        assert len(cache) == 0  # an empty cache is falsy: ``cache or shared`` would skip it
        loader.request(key_at(80))
        pump(lambda: heard.loaded)
        assert len(cache) == 1
        assert len(shared_cache()) == 0

    def test_the_extraction_runs_outside_the_interface_thread(
        self,
        qapp: QApplication,
        loader: FrameLoader,
        heard: Heard,
        fake_frames: FakeFrames,
        monkeypatch: pytest.MonkeyPatch,
        pump: Pump,
    ) -> None:
        threads: list[QThread] = []

        def extract(key: FrameKey, cancel: Callable[[], bool]) -> Frame:
            threads.append(QThread.currentThread())
            return fake_frames.frame(key.time_ms)

        monkeypatch.setattr(frame_loader, "extract_for_preview", extract)
        loader.request(key_at(10))
        pump(lambda: heard.loaded)
        assert threads
        assert threads[0] != qapp.thread()


# --------------------------------------------------------------------------- #
# Latest wins
# --------------------------------------------------------------------------- #
class TestLatestWins:
    def test_what_is_asked_last_is_what_comes(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        a, b, c = key_at(100), key_at(200), key_at(300)
        fake_frames.hold(a)
        loader.request(a)
        pump(lambda: fake_frames.calls == [a])
        loader.request(b)
        loader.request(c)
        pump(lambda: heard.loaded)
        pump(settled(loader))
        assert fake_frames.cancelled == [a]  # its cancel() became true, ffmpeg would be killed
        assert fake_frames.calls == [a, c]  # b never ran
        assert heard.loaded == [(c, fake_frames.frame(300))]

    def test_fifty_requests_in_a_row_never_run_two_extractions_at_once(
        self,
        qapp: QApplication,
        loader: FrameLoader,
        heard: Heard,
        fake_frames: FakeFrames,
        pump: Pump,
    ) -> None:
        fake_frames.delay = 0.003
        for time_ms in range(50):
            loader.request(key_at(time_ms))
            qapp.processEvents()  # the jobs that have ended hand over to the next
            time.sleep(0.001)
        pump(lambda: bool(heard.keys) and heard.keys[-1] == key_at(49))
        assert fake_frames.max_running == 1
        assert heard.keys == sorted(heard.keys, key=lambda key: key.time_ms)

    def test_the_first_extraction_is_stopped_and_the_last_of_fifty_runs(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        fake_frames.hold(key_at(0))
        for time_ms in range(50):
            loader.request(key_at(time_ms))
        pump(lambda: heard.loaded)
        assert fake_frames.times == [0, 49]
        assert heard.keys == [key_at(49)]

    def test_asking_again_for_what_runs_changes_nothing(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        key = key_at(500)
        fake_frames.hold(key)
        loader.request(key)
        pump(lambda: fake_frames.calls == [key])
        loader.request(key)
        loader.request(key)
        time.sleep(0.05)  # a job that had been stopped would have noticed by now (it polls)
        assert fake_frames.cancelled == []
        fake_frames.release()
        pump(lambda: heard.loaded)
        pump(settled(loader))
        assert fake_frames.calls == [key]
        assert heard.keys == [key]

    def test_what_ends_for_something_no_longer_wanted_is_kept_not_shown(
        self,
        loader: FrameLoader,
        heard: Heard,
        cache: FrameCache,
        fake_frames: FakeFrames,
        pump: Pump,
    ) -> None:
        a, b = key_at(100), key_at(200)
        fake_frames.ignore_cancel = True  # ffmpeg was about to write it when the stop came
        fake_frames.hold(a)
        loader.request(a)
        pump(lambda: fake_frames.calls == [a])
        loader.request(b)
        fake_frames.release(a)
        pump(lambda: heard.loaded)
        pump(settled(loader))
        assert heard.keys == [b]
        assert cache.get(a) == fake_frames.frame(100)  # a was not lost: the next request is instant
        assert fake_frames.calls == [a, b]

    def test_a_stopped_extraction_is_started_again_when_its_key_is_asked_again(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        a, b = key_at(100), key_at(200)
        fake_frames.hold(a)
        loader.request(a)
        pump(lambda: fake_frames.calls == [a])
        loader.request(b)  # stops the job of a ...
        loader.request(a)  # ... which is asked for again before it has ended
        pump(lambda: fake_frames.calls == [a, a])  # so it cannot serve: a new one starts
        fake_frames.release()
        pump(lambda: heard.loaded)
        pump(settled(loader))
        assert heard.keys == [a]  # once
        assert b not in fake_frames.calls

    def test_a_request_after_a_cancel_is_served_even_if_the_old_job_still_runs(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        key = key_at(100)
        fake_frames.hold(key)
        loader.request(key)
        pump(lambda: fake_frames.calls == [key])
        loader.cancel()  # the pane is hidden ...
        loader.request(key)  # ... and shown again at once
        pump(lambda: fake_frames.calls == [key, key])
        fake_frames.release()
        pump(lambda: heard.loaded)
        pump(settled(loader))
        assert heard.keys == [key]

    def test_a_cache_hit_stops_the_job_that_is_now_of_no_use(
        self,
        loader: FrameLoader,
        heard: Heard,
        cache: FrameCache,
        fake_frames: FakeFrames,
        pump: Pump,
    ) -> None:
        a, b = key_at(100), key_at(200)
        cache.put(b, fake_frames.frame(200))
        fake_frames.hold(a)
        loader.request(a)
        pump(lambda: fake_frames.calls == [a])
        loader.request(b)
        assert heard.keys == [b]
        pump(settled(loader))
        assert fake_frames.cancelled == [a]
        assert heard.keys == [b]  # and a, which has ended, is not shown after it


# --------------------------------------------------------------------------- #
# Failures
# --------------------------------------------------------------------------- #
class TestFailures:
    @pytest.mark.parametrize("error", [ToolError("ffmpeg is missing"), OSError("no such file")])
    def test_a_failure_is_told_once_and_not_kept(
        self,
        error: BaseException,
        loader: FrameLoader,
        heard: Heard,
        cache: FrameCache,
        fake_frames: FakeFrames,
        pump: Pump,
    ) -> None:
        key = key_at(70)
        fake_frames.fail_with(error)
        loader.request(key)
        pump(lambda: heard.failed)
        pump(settled(loader))
        assert heard.failed == [(key, error)]
        assert heard.loaded == []
        assert cache.get(key) is None
        fake_frames.fail_with(None)  # fixed: asking again tries again
        loader.request(key)
        pump(lambda: heard.loaded)
        assert fake_frames.calls == [key, key]
        assert heard.keys == [key]

    def test_a_cancellation_that_nobody_asked_for_is_a_defect_and_does_not_loop(
        self,
        loader: FrameLoader,
        heard: Heard,
        fake_frames: FakeFrames,
        caplog: pytest.LogCaptureFixture,
        pump: Pump,
    ) -> None:
        fake_frames.fail_with(OperationCancelled())  # not stopped, and yet it says it was
        key = key_at(70)
        with caplog.at_level("ERROR", logger="bdstyler.gui.frame_loader"):
            loader.request(key)
            pump(lambda: heard.failed)
        pump(settled(loader))
        assert [failed_key for failed_key, _ in heard.failed] == [key]
        assert fake_frames.calls == [key]  # no new job in its place, for ever
        assert len(caplog.records) == 1

    def test_a_defect_is_logged_and_told_in_general_terms(
        self,
        loader: FrameLoader,
        heard: Heard,
        fake_frames: FakeFrames,
        caplog: pytest.LogCaptureFixture,
        pump: Pump,
    ) -> None:
        defect = RuntimeError("secret detail of the defect")
        fake_frames.fail_with(defect)
        with caplog.at_level("ERROR", logger="bdstyler.gui.frame_loader"):
            loader.request(key_at(70))
            pump(lambda: heard.failed)
        (_, error) = heard.failed[0]
        assert isinstance(error, ToolError)
        assert str(error) == tr("La lecture de l'image a échoué de façon inattendue.")
        assert [record.exc_info[1] for record in caplog.records if record.exc_info] == [defect]

    def test_the_failure_of_what_is_no_longer_wanted_is_not_told(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        a, b = key_at(100), key_at(200)
        fake_frames.ignore_cancel = True
        fake_frames.fail_with(ToolError("broken"))
        fake_frames.hold(a)
        loader.request(a)
        pump(lambda: fake_frames.calls == [a])
        loader.request(b)
        fake_frames.release(a)
        pump(lambda: heard.failed)
        pump(settled(loader))
        assert [key for key, _ in heard.failed] == [b]  # a failed too, nobody waited for it
        assert fake_frames.calls == [a, b]


# --------------------------------------------------------------------------- #
# Cancel
# --------------------------------------------------------------------------- #
class TestCancel:
    def test_cancel_stops_the_job_and_nothing_comes_of_it(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        key = key_at(100)
        fake_frames.hold(key)
        loader.request(key)
        pump(lambda: fake_frames.calls == [key])
        assert loader.is_busy()
        loader.cancel()
        pump(settled(loader))
        assert fake_frames.cancelled == [key]
        assert (heard.loaded, heard.failed) == ([], [])
        assert fake_frames.calls == [key]  # and nothing started in its place

    def test_a_picture_that_ends_after_cancel_is_kept_for_later_not_shown(
        self,
        loader: FrameLoader,
        heard: Heard,
        cache: FrameCache,
        fake_frames: FakeFrames,
        pump: Pump,
    ) -> None:
        key = key_at(100)
        fake_frames.ignore_cancel = True
        fake_frames.hold(key)
        loader.request(key)
        pump(lambda: fake_frames.calls == [key])
        loader.cancel()
        fake_frames.release()
        pump(settled(loader))
        assert heard.loaded == []
        assert cache.get(key) == fake_frames.frame(100)

    def test_cancel_with_nothing_running_is_harmless(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames
    ) -> None:
        loader.cancel()
        loader.cancel()
        assert not loader.is_busy()
        assert (heard.loaded, heard.failed, fake_frames.calls) == ([], [], [])


# --------------------------------------------------------------------------- #
# The fake of the other tests of the interface
# --------------------------------------------------------------------------- #
class TestTheFake:
    def test_every_extraction_waits_for_a_general_hold(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        fake_frames.hold()
        loader.request(key_at(100))
        pump(lambda: fake_frames.calls)
        time.sleep(0.02)
        assert heard.loaded == []
        fake_frames.release()
        pump(lambda: heard.loaded)

    def test_its_pictures_tell_the_instant_they_were_made_for(
        self, fake_frames: FakeFrames
    ) -> None:
        times = [0, 1, 255, 256, 41_708, 65_536, 5_400_000]
        pictures = [fake_frames.frame(time_ms) for time_ms in times]
        assert len({picture.rgba for picture in pictures}) == len(times)
        assert [int.from_bytes(picture.rgba[:3], "little") for picture in pictures] == times
        assert {(picture.width, picture.height) for picture in pictures} == {fake_frames.SIZE}

    def test_it_stands_in_for_the_real_extraction_until_asked_not_to(
        self, fake_frames: FakeFrames
    ) -> None:
        assert frame_loader.extract_for_preview is fake_frames
        fake_frames.use_real()
        assert frame_loader.extract_for_preview is extract_for_preview


# --------------------------------------------------------------------------- #
# Lifetime of the threads
# --------------------------------------------------------------------------- #
class TestLifetime:
    def test_a_loader_deleted_during_a_job_stops_it_and_hears_nothing_more(
        self, qapp: QApplication, cache: FrameCache, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        owner = QObject()  # the widget that owns the loader
        loader = FrameLoader(cache, owner)
        heard = Heard(loader)
        key = key_at(100)
        fake_frames.hold(key)
        loader.request(key)
        pump(lambda: fake_frames.calls == [key])
        shiboken6.delete(owner)  # the loader goes with it, ffmpeg is still "running"
        pump(lambda: running_jobs() == 0)  # the thread was stopped, not destroyed while it ran
        assert fake_frames.cancelled == [key]
        assert (heard.loaded, heard.failed) == ([], [])
        assert cache.get(key) is None

    def test_a_loader_that_is_dropped_stops_its_job_too(
        self, qapp: QApplication, cache: FrameCache, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        loader = FrameLoader(cache)
        key = key_at(100)
        fake_frames.hold(key)
        loader.request(key)
        pump(lambda: fake_frames.calls == [key])
        del loader
        pump(lambda: running_jobs() == 0)
        assert fake_frames.cancelled == [key]

    def test_stop_all_jobs_ends_them_and_the_loaders_start_nothing_after_it(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        key = key_at(100)
        fake_frames.hold(key)
        loader.request(key)
        pump(lambda: fake_frames.calls == [key])
        stop_all_jobs()
        assert running_jobs() == 0
        pump(settled(loader))  # the end of the job reaches the loader: it does not start again
        assert fake_frames.calls == [key]
        assert (heard.loaded, heard.failed) == ([], [])
        other = key_at(200)  # and it still serves what is asked next
        loader.request(other)
        pump(lambda: heard.loaded)
        assert heard.keys == [other]

    def test_stop_all_jobs_stops_the_jobs_that_no_loader_owns(
        self, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        key = key_at(100)
        fake_frames.hold(key)
        orphan = frame_loader._Job(key, threading.Event())
        frame_loader._JOBS.append(orphan)
        orphan.start()
        pump(lambda: fake_frames.calls == [key])
        stop_all_jobs()
        assert running_jobs() == 0
        assert fake_frames.cancelled == [key]

    def test_what_is_asked_right_after_stop_all_jobs_is_still_served(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        key = key_at(100)
        fake_frames.hold(key)
        loader.request(key)
        pump(lambda: fake_frames.calls == [key])
        stop_all_jobs()  # the end of the job has not reached the loader yet ...
        loader.request(key)  # ... when the same picture is asked for again
        fake_frames.release()
        pump(lambda: heard.loaded)
        assert heard.keys == [key]
        assert fake_frames.calls == [key, key]

    def test_the_registry_forgets_the_jobs_that_have_ended(
        self, loader: FrameLoader, heard: Heard, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        loader.request(key_at(100))
        pump(lambda: heard.loaded)
        pump(settled(loader))
        stale = list(frame_loader._JOBS)
        assert len(stale) == 1  # the job that ended, until the next one purges it
        fake_frames.hold(key_at(200))
        loader.request(key_at(200))
        pump(lambda: fake_frames.calls == [key_at(100), key_at(200)])
        assert len(frame_loader._JOBS) == 1
        assert frame_loader._JOBS[0] not in stale
        assert running_jobs() == 1


# --------------------------------------------------------------------------- #
# The application quits, and ffmpeg for real
# --------------------------------------------------------------------------- #
QUIT_WHILE_A_JOB_RUNS = textwrap.dedent(
    """
    import os, threading, time
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from pathlib import Path
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from bdstyler.core.frames import FrameKey
    from bdstyler.gui import frame_loader
    from bdstyler.tasks import OperationCancelled

    app = QApplication([])
    started = threading.Event()

    def extract(key, cancel):  # a job that only ends when it is stopped
        started.set()
        while not cancel():
            time.sleep(0.005)
        raise OperationCancelled

    frame_loader.extract_for_preview = extract
    before = app.receivers("2aboutToQuit()")
    loaders = [frame_loader.FrameLoader() for _ in range(3)]
    print("connections", app.receivers("2aboutToQuit()") - before)
    loaders[0].request(FrameKey(Path("film.mkv"), (1, 2), 0, 0, 640, False))

    def quit_once_started():
        if started.is_set():
            app.quit()
        else:
            QTimer.singleShot(5, quit_once_started)

    QTimer.singleShot(0, quit_once_started)
    app.exec()
    print("running", frame_loader.running_jobs())
    """
)


def test_the_application_quits_with_a_job_running_and_joins_it() -> None:
    done = subprocess.run(
        [sys.executable, "-I", "-c", QUIT_WHILE_A_JOB_RUNS],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    # no "QThread: Destroyed while thread is still running": that aborts the process
    assert (done.returncode, done.stderr) == (0, "")
    # connected once however many loaders exist, and the job was ended by that connection
    assert done.stdout.split() == ["connections", "1", "running", "0"]


def test_a_real_extraction_through_the_loader(
    numbered_clip: Callable[..., Path],
    reference_frames: Callable[[Path, int], list[bytes]],
    fake_frames: FakeFrames,
    loader: FrameLoader,
    heard: Heard,
    pump: Pump,
) -> None:
    clip = numbered_clip("mkv", fps=25)
    status = clip.stat()
    stamp = (status.st_mtime_ns, status.st_size)
    key = FrameKey(clip, stamp, 0, 2000, 64, False)  # 2.000 s at 25 pictures a second: the 50th
    fake_frames.use_real()
    loader.request(key)
    pump(lambda: heard.loaded or heard.failed, timeout=30)
    assert heard.failed == []
    ((loaded_key, frame),) = heard.loaded
    assert loaded_key == key
    assert frame.rgba == reference_frames(clip, 64)[50]
