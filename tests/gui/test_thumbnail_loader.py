"""The loader of the pictures that buttons show of their videos (issue 1, since 2.2.0): which
pictures it asks for and when, one extraction at a time, what it remembers, and that it ends clean.
The extraction is the fake of ``conftest.py``, which serves a thumbnail at the size of its box and
colours it with its instant.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import shiboken6
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication

from bdstyler.core.frames import Frame, FrameCache, FrameKey
from bdstyler.core.thumbnails import wanted_thumbnails
from bdstyler.encoders.ffmpeg import FfmpegError, NoFrameError
from bdstyler.encoders.runner import ProcessTimeout
from bdstyler.gui import frame_loader
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.frame_loader import FrameLoader, running_jobs, stop_all_jobs
from bdstyler.gui.thumbnail_loader import (
    BACKGROUND_KEYS,
    SETTLE_MS,
    THUMBNAIL_BUDGET,
    ThumbnailLoader,
)
from bdstyler.models import Button, Menu, Project, Rect, Title
from bdstyler.tasks import BackendUnavailableError

if TYPE_CHECKING:
    from conftest import FakeFrames

Pump = Callable[..., None]

#: The pictures of a 23.976 pictures a second video at these instants (ms): 20000 and 40000 are
#: between two pictures, and the picture that shows there is the one of the next instant.
SNAPPED = {0: 0, 20_000: 20_020, 40_000: 40_040, 5_000: 5_005}


@dataclass
class World:
    project: Project
    doc: ProjectDocument
    menu: Menu
    film: Title
    loader: ThumbnailLoader
    shots: list[Button]

    def keys(self, menu: Menu | None = None) -> list[FrameKey]:
        """The keys that the compile would ask for, from the project."""
        return [r.key for r in wanted_thumbnails(self.project, menu or self.menu)]


class Heard:
    """The menus that the loader said had other pictures, in order."""

    def __init__(self, loader: ThumbnailLoader) -> None:
        self.menus: list[tuple[str, ...]] = []
        loader.changed.connect(self.menus.append)


def shot(menu: Menu, film: Title, number: int, time_ms: int) -> Button:
    """A button of the size of those of the sample project that shows ``film`` at ``time_ms``."""
    button = Button(
        id=f"shot-{number}",
        label=f"Image {number}",
        rect=Rect(160, 40 + number * 4, 480, 90),
        thumbnail_title_id=film.id,
        thumbnail_time_ms=time_ms,
    )
    menu.elements.append(button)
    return button


@pytest.fixture
def make_world(
    qapp: QApplication, sample_project: Project, analysed_title: Callable[..., Title]
) -> Iterator[Callable[..., World]]:
    """``make_world(instants=(0, 20_000, 40_000), budget=...)``: a project whose first menu has a
    button for each instant (``shot-0``...), all showing its first title, analysed and there, and
    a loader that follows its document (no menu asked for yet).
    """
    made: list[ThumbnailLoader] = []

    def build(
        instants: Sequence[int] = (0, 20_000, 40_000), *, budget: int = THUMBNAIL_BUDGET
    ) -> World:
        film = sample_project.titles[0]
        analysed = analysed_title()
        film.source_path, film.media = analysed.source_path, analysed.media
        menu = sample_project.menus[0]
        shots = [shot(menu, film, number, ms) for number, ms in enumerate(instants)]
        doc = ProjectDocument(sample_project)
        loader = ThumbnailLoader(budget=budget)
        loader.set_document(doc)
        made.append(loader)
        return World(sample_project, doc, menu, film, loader, shots)

    yield build
    for loader in made:
        loader.dispose()
        loader.deleteLater()


def idle(world: World) -> Callable[[], bool]:
    return lambda: not world.loader.is_busy()


# --------------------------------------------------------------------------- #
# What is asked, in which order
# --------------------------------------------------------------------------- #
class TestTheQueue:
    def test_the_pictures_come_one_at_a_time_in_the_order_of_the_buttons(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world()
        heard = Heard(world.loader)
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.times == [0, 20_020, 40_040]
        assert fake_frames.max_running == 1
        assert all(key.height is not None for key in fake_frames.calls)  # thumbnails, covering
        # said once when the buttons were noted, then once for each picture that arrived
        assert heard.menus == [(world.menu.id,)] * 4

    def test_each_button_gets_its_picture_at_the_size_of_its_box(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world()
        world.loader.request_menu(world.menu)
        pump(idle(world))
        for button, ms in zip(world.shots, (0, 20_000, 40_000), strict=True):
            frame = world.loader.frame_for(world.menu.id, button)
            assert frame is not None
            assert (frame.width, frame.height) == (464, 51)  # a button of 480 x 90
            assert frame == fake_frames.frame(SNAPPED[ms], (464, 51))
        assert set(world.loader.frames_for(world.menu)) == {button.id for button in world.shots}

    def test_two_buttons_that_show_one_picture_extract_it_once(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0, 20_000, 0))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.times == [0, 20_020]
        first, _, third = world.shots
        assert world.loader.frame_for(world.menu.id, first) is not None
        assert world.loader.frame_for(world.menu.id, third) is not None

    def test_a_menu_asked_for_twice_is_extracted_once(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world()
        world.loader.request_menu(world.menu)
        world.loader.request_menu(world.menu)  # while the first is still queued
        pump(idle(world))
        world.loader.request_menu(world.menu)  # and when all are here
        pump(idle(world))
        assert fake_frames.times == [0, 20_020, 40_040]

    def test_what_arrives_is_said_for_the_menus_that_show_it(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        other = twin_menu(world)
        world.loader.request_menu(world.menu)
        world.loader.request_menu(other)
        heard = Heard(world.loader)  # from now on: the arrival of the one picture
        pump(idle(world))
        assert fake_frames.times == [0]  # the same picture for both
        assert heard.menus == [tuple(sorted((world.menu.id, other.id)))]

    def test_an_arrival_is_said_for_the_menus_that_show_that_picture_only(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        other = twin_menu(world, 20_000)  # another picture, in another menu
        world.loader.request_menu(world.menu)
        world.loader.request_menu(other)
        heard = Heard(world.loader)
        pump(idle(world))
        assert fake_frames.times == [0, 20_020]
        assert heard.menus == [(world.menu.id,), (other.id,)]  # each said for its own, in order


def twin_menu(world: World, time_ms: int = 0) -> Menu:
    """A second menu with a button of the id of ``shot-0`` that shows the same video at ``time_ms``
    (button ids are only unique within their menu).
    """
    other = Menu(name="Autre menu")
    world.project.add_menu(other)
    shot(other, world.film, 0, time_ms)
    return other


# --------------------------------------------------------------------------- #
# What is not asked for
# --------------------------------------------------------------------------- #
class TestWhatIsNotAsked:
    def test_a_slot_an_unanalysed_title_and_a_hidden_button_ask_for_nothing(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0, 0, 0, 0))
        slot = Title(name="Épisode à venir")  # waits for its video
        unread = Title(name="Pas lu", source_path=Path("films/unread.mkv"))  # never analysed
        world.project.add_title(slot)
        world.project.add_title(unread)
        world.shots[1].thumbnail_title_id = slot.id
        world.shots[2].thumbnail_title_id = unread.id
        world.shots[3].visible = False
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.times == [0]  # the first button alone
        for hidden in world.shots[1:]:
            assert world.loader.frame_for(world.menu.id, hidden) is None

    def test_a_button_that_shows_no_video_asks_for_nothing(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world(())
        world.loader.request_menu(world.menu)  # the three plain buttons of the sample project
        pump(idle(world))
        assert fake_frames.calls == []
        assert world.loader.frames_for(world.menu) == {}

    def test_a_button_whose_title_is_gone_asks_for_nothing(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        world.shots[0].thumbnail_title_id = "nobody"
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.calls == []

    def test_a_button_too_small_for_a_picture_asks_for_nothing(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        world.shots[0].rect = Rect(0, 0, 12, 12)
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.calls == []

    def test_a_button_larger_than_its_menu_asks_for_nothing(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        # it is refused by the check of the project: a picture of its size is not worth taking,
        # and the editor must not ask for one while the button is dragged to that size
        world = make_world((0,))
        world.shots[0].rect = Rect(0, 0, 20_000, 12_000)
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.calls == []
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is None

    def test_a_typed_instant_is_snapped_to_its_picture_before_it_is_keyed(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((20_000, 20_010, 20_020))  # three typings of one picture
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.times == [20_020]
        for button in world.shots:
            assert world.loader.frame_for(world.menu.id, button) is not None


# --------------------------------------------------------------------------- #
# What the painters get
# --------------------------------------------------------------------------- #
class TestWhatThePaintersGet:
    def test_nothing_is_here_before_the_picture_has_come(
        self, make_world: Callable[..., World], fake_frames: FakeFrames
    ) -> None:
        world = make_world()
        fake_frames.hold()
        world.loader.request_menu(world.menu)
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is None
        assert world.loader.frames_for(world.menu) == {}
        fake_frames.release()

    def test_a_button_that_changed_shows_the_sign_until_its_new_picture_is_here(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        button = world.shots[0]
        assert world.loader.frame_for(world.menu.id, button) is not None
        button.thumbnail_time_ms = 20_000  # another instant: no picture for it yet
        assert world.loader.frame_for(world.menu.id, button) is None
        button.thumbnail_time_ms = 0
        assert world.loader.frame_for(world.menu.id, button) is not None  # the old one is its own
        button.rect = Rect(160, 40, 470, 90)  # another size, as on a drag of its handle
        assert world.loader.frame_for(world.menu.id, button) is None
        button.rect = Rect(160, 40, 480, 90)
        other = world.project.titles[1]
        button.thumbnail_title_id = other.id  # another title
        assert world.loader.frame_for(world.menu.id, button) is None

    def test_a_picture_is_by_menu_and_button(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        other = twin_menu(world, 20_000)  # a button of the same id in another menu
        world.loader.request_menu(world.menu)
        pump(idle(world))
        twin = other.buttons()[0]
        assert twin.id == world.shots[0].id
        size = (464, 51)
        assert world.loader.frame_for(world.menu.id, world.shots[0]) == fake_frames.frame(0, size)
        assert world.loader.frame_for(other.id, twin) == fake_frames.frame(20_020, size)
        assert world.loader.frame_for("another menu", twin) is None

    def test_a_button_is_looked_up_by_its_id_in_the_menu_that_was_asked(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        stranger = Button(id="shot-0", rect=Rect(0, 0, 480, 90), thumbnail_title_id=world.film.id)
        assert world.loader.frame_for(world.menu.id, stranger) is not None  # its own fields
        stranger.thumbnail_time_ms = 20_000  # not what shot-0 shows
        assert world.loader.frame_for(world.menu.id, stranger) is None


# --------------------------------------------------------------------------- #
# What fails
# --------------------------------------------------------------------------- #
class TestWhatFails:
    def test_a_key_that_failed_is_not_tried_again(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0, 20_000))
        fake_frames.fail_with(NoFrameError("pas d'image"))
        for _ in range(3):
            world.loader.request_menu(world.menu)
            pump(idle(world))
        assert fake_frames.times == [0, 20_020]  # once each, however often it was asked for
        assert world.loader.frames_for(world.menu) == {}

    def test_another_instant_is_another_key_that_is_tried(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        fake_frames.fail_with(FfmpegError("ffmpeg a échoué"))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        fake_frames.fail_with(None)
        world.shots[0].thumbnail_time_ms = 20_000
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.times == [0, 20_020]
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is not None

    def test_a_relinked_file_is_another_key_that_is_tried(
        self,
        make_world: Callable[..., World],
        fake_frames: FakeFrames,
        analysed_title: Callable[..., Title],
        pump: Pump,
    ) -> None:
        world = make_world((0,))
        fake_frames.fail_with(OSError("illisible"))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        fake_frames.fail_with(None)
        again = analysed_title()  # the title is relinked to a file that is there
        world.film.source_path, world.film.media = again.source_path, again.media
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert [key.path for key in fake_frames.calls][1:] == [again.source_path]
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is not None

    def test_the_failures_are_forgotten_on_demand(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        fake_frames.fail_with(NoFrameError("pas d'image"))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        fake_frames.fail_with(None)
        world.loader.forget_failures()
        pump(lambda: len(fake_frames.calls) == 2 and not world.loader.is_busy())
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is not None

    def test_another_project_forgets_the_failures_of_the_last_one(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        fake_frames.fail_with(NoFrameError("pas d'image"))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        fake_frames.fail_with(None)
        again = ProjectDocument(world.project)  # the same files, in another window's document
        world.loader.set_document(again)
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert len(fake_frames.calls) == 2

    def test_ffmpeg_missing_is_noticed_once_and_nothing_else_is_asked(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world()
        fake_frames.fail_with(BackendUnavailableError("« ffmpeg » est introuvable"))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert len(fake_frames.calls) == 1  # not once for each of the three buttons
        assert world.loader.frames_for(world.menu) == {}
        fake_frames.fail_with(None)  # ffmpeg installed: the preferences say so
        world.loader.forget_failures()
        pump(lambda: len(fake_frames.calls) == 4 and not world.loader.is_busy())
        assert set(world.loader.frames_for(world.menu)) == {b.id for b in world.shots}

    def test_a_file_that_did_not_answer_in_time_is_not_asked_for_other_pictures(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0, 20_000, 40_000))
        fake_frames.fail_with(ProcessTimeout("ffmpeg ne répond pas"))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.times == [0]  # the other two would last as long
        fake_frames.fail_with(None)
        world.loader.forget_failures()
        pump(lambda: len(fake_frames.calls) == 4 and not world.loader.is_busy())

    def test_a_defect_is_logged_and_does_not_loop(
        self,
        make_world: Callable[..., World],
        fake_frames: FakeFrames,
        pump: Pump,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        world = make_world((0, 20_000))
        fake_frames.fail_with(RuntimeError("défaut"))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.times == [0, 20_020]
        assert sum("Extracting a thumbnail failed" in line for line in caplog.messages) == 2

    def test_a_picture_of_another_size_than_asked_is_dropped_and_not_asked_again(
        self,
        make_world: Callable[..., World],
        fake_frames: FakeFrames,
        monkeypatch: pytest.MonkeyPatch,
        pump: Pump,
    ) -> None:
        world = make_world((0,))
        monkeypatch.setattr(
            frame_loader, "extract_for_preview", lambda key, cancel: fake_frames.frame(0)
        )  # 4 x 3, whatever the box
        world.loader.request_menu(world.menu)
        pump(idle(world))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is None
        assert len(world.loader._cache) == 0  # not kept: it would never be drawn
        assert len(world.loader._failed) == 1  # and not asked for again


# --------------------------------------------------------------------------- #
# Many pictures, a small cache
# --------------------------------------------------------------------------- #
class TestMorePicturesThanTheCacheHolds:
    def test_each_key_is_extracted_once_and_nothing_loops(
        self,
        make_world: Callable[..., World],
        fake_frames: FakeFrames,
        qapp: QApplication,
        pump: Pump,
    ) -> None:
        picture = 464 * 51 * 4
        world = make_world((0, 5_000, 20_000, 40_000, 10_000), budget=2 * picture + 1)
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert len(fake_frames.calls) == 5  # one extraction for each key
        shown = world.loader.frames_for(world.menu)
        assert len(shown) == 2  # the two last, which the cache holds: the others show the sign
        for _ in range(20):  # painting asks again and again: nothing is extracted for it
            for button in world.shots:
                world.loader.frame_for(world.menu.id, button)
            world.loader.frames_for(world.menu)
            qapp.processEvents()
        assert len(fake_frames.calls) == 5
        assert not world.loader.is_busy()

    def test_the_sidebar_and_the_editor_asking_over_and_over_start_nothing(
        self,
        make_world: Callable[..., World],
        fake_frames: FakeFrames,
        qapp: QApplication,
        pump: Pump,
    ) -> None:
        world = make_world((0, 5_000, 20_000), budget=464 * 51 * 4 + 1)  # room for one
        world.loader.request_menu(world.menu)
        pump(idle(world))
        calls = len(fake_frames.calls)
        for _ in range(10):
            world.doc.elementChanged.emit(world.menu.id, "shot-0")  # an edit of a button: a pause
            pump(lambda: not world.loader._timer.isActive())
            pump(idle(world))
        # each pause asks for what the cache lost, once: three keys, one picture kept
        assert len(fake_frames.calls) <= calls + 10 * 2
        assert not world.loader.is_busy()


# --------------------------------------------------------------------------- #
# The pause after the last change
# --------------------------------------------------------------------------- #
class TestThePauseAfterAChange:
    def test_a_burst_of_resizes_asks_for_one_picture_at_the_size_where_it_stopped(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        button = world.shots[0]
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert len(fake_frames.calls) == 1
        for width in range(490, 560, 10):  # the handle moves: a change for each step
            button.rect = Rect(160, 40, width, 90)
            world.doc.elementChanged.emit(world.menu.id, button.id)
            QApplication.processEvents()  # the pause is not over: nothing is asked
            assert world.loader.frame_for(world.menu.id, button) is None  # the sign, meanwhile
        assert len(fake_frames.calls) == 1  # nothing asked during the burst
        pump(lambda: len(fake_frames.calls) == 2 and not world.loader.is_busy())
        assert (fake_frames.calls[1].width, fake_frames.calls[1].height) == (534, 51)  # 550 wide
        assert world.loader.frame_for(world.menu.id, button) is not None
        assert len(fake_frames.calls) == 2

    def test_a_changed_instant_is_asked_for_after_the_pause(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        world.shots[0].thumbnail_time_ms = 20_000
        world.doc.elementChanged.emit(world.menu.id, "shot-0")
        pump(lambda: len(fake_frames.calls) == 2 and not world.loader.is_busy())
        assert fake_frames.times == [0, 20_020]
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is not None

    def test_a_title_that_is_analysed_later_gets_its_pictures(
        self,
        make_world: Callable[..., World],
        fake_frames: FakeFrames,
        analysed_title: Callable[..., Title],
        pump: Pump,
    ) -> None:
        world = make_world((0,))
        later = world.project.titles[1]  # known, not analysed yet
        world.shots[0].thumbnail_title_id = later.id
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.calls == []
        analysed = analysed_title()
        later.source_path, later.media = analysed.source_path, analysed.media
        world.doc.titleChanged.emit(later.id)
        pump(lambda: len(fake_frames.calls) == 1 and not world.loader.is_busy())
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is not None

    def test_a_relinked_title_shows_the_sign_at_once_and_its_new_picture_after_the_pause(
        self,
        make_world: Callable[..., World],
        fake_frames: FakeFrames,
        analysed_title: Callable[..., Title],
        pump: Pump,
    ) -> None:
        world = make_world((0,))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is not None
        heard = Heard(world.loader)
        again = analysed_title()
        world.film.source_path, world.film.media = again.source_path, again.media
        world.doc.titleChanged.emit(world.film.id)
        # the picture of the file it was is not the one of the file it is, and the scene and the
        # sidebar are told at once, so that they stop painting it
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is None
        assert heard.menus == [(world.menu.id,)]
        pump(lambda: len(fake_frames.calls) == 2 and not world.loader.is_busy())
        assert fake_frames.calls[1].path == again.source_path
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is not None

    def test_a_removed_title_leaves_the_sign(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        heard = Heard(world.loader)
        world.project.remove_title(world.film.id)
        world.doc.titleRemoved.emit(world.film.id)
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is None
        assert heard.menus == [(world.menu.id,)]  # nothing will ask again: this is the only word
        pump(lambda: not world.loader._timer.isActive())
        assert heard.menus == [(world.menu.id,)]
        assert len(fake_frames.calls) == 1

    def test_a_title_that_becomes_a_slot_leaves_the_sign_and_the_menus_are_told(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        twin = twin_menu(world)
        world.loader.request_menu(world.menu)
        world.loader.request_menu(twin)
        pump(idle(world))
        assert set(world.loader.frames_for(twin)) == {"shot-0"}
        heard = Heard(world.loader)
        world.film.source_path = None  # the video is taken away: it waits for another one
        world.doc.titleChanged.emit(world.film.id)
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is None
        assert world.loader.frames_for(twin) == {}
        assert heard.menus == [tuple(sorted((world.menu.id, twin.id)))]  # once, for both menus
        pump(lambda: not world.loader._timer.isActive())
        assert heard.menus == [tuple(sorted((world.menu.id, twin.id)))]  # and nothing later
        assert len(fake_frames.calls) == 1

    def test_the_pictures_of_the_other_titles_stay_when_one_title_is_relinked(
        self,
        make_world: Callable[..., World],
        fake_frames: FakeFrames,
        analysed_title: Callable[..., Title],
        pump: Pump,
    ) -> None:
        world = make_world((0, 20_000))
        other = world.project.titles[1]
        elsewhere = analysed_title()  # its own file, not the one of the first title
        other.source_path, other.media = elsewhere.source_path, elsewhere.media
        world.shots[1].thumbnail_title_id = other.id
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert world.loader.frame_for(world.menu.id, world.shots[1]) is not None
        again = analysed_title()
        world.film.source_path, world.film.media = again.source_path, again.media
        world.doc.titleChanged.emit(world.film.id)
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is None  # the relinked one
        assert world.loader.frame_for(world.menu.id, world.shots[1]) is not None  # not that one

    def test_a_change_of_something_else_asks_for_nothing(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, qapp: QApplication
    ) -> None:
        world = make_world(())
        world.loader.request_menu(world.menu)
        world.doc.elementChanged.emit(world.menu.id, "btn-play")  # a plain button
        world.doc.elementChanged.emit(world.menu.id, "bandeau")  # a shape
        assert not world.loader._timer.isActive()
        assert SETTLE_MS > 0

    def test_a_menu_that_is_removed_is_forgotten(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        other = twin_menu(world)
        world.loader.request_menu(other)
        pump(idle(world))
        world.doc.apply_remove_menu(other.id)
        assert world.loader.frames_for(other) == {}
        assert other.id not in world.loader._open
        world.doc.apply_insert_menu(other)  # undone: its picture is still in the cache
        pump(lambda: len(world.loader.frames_for(other)) == 1)
        assert fake_frames.times == [0]  # and is not extracted again


# --------------------------------------------------------------------------- #
# The menus that are not shown
# --------------------------------------------------------------------------- #
class TestTheOtherMenus:
    def test_the_menus_that_are_not_shown_are_asked_for_after_the_one_that_is(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0, 20_000))
        other = twin_menu(world, 20_000)
        shot(other, world.film, 1, 40_000)
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert fake_frames.times == [0, 20_020, 40_040]  # the shown menu first, then the other
        assert len(fake_frames.calls) == 3  # the twin of 20_000 shares the picture of shot-1
        assert len(world.loader.frames_for(other)) == 2

    def test_no_more_than_the_limit_is_asked_for_menus_that_are_not_shown(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        crowd = Menu(name="Chapitres")
        world.project.add_menu(crowd)
        count = BACKGROUND_KEYS + 10
        for number in range(count):
            shot(crowd, world.film, number, (number + 1) * 1_000)  # none of the first menu's
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert len(fake_frames.calls) == 1 + BACKGROUND_KEYS
        assert len(world.loader.frames_for(crowd)) == BACKGROUND_KEYS
        world.loader.request_menu(crowd)  # the user opens it: the rest follows
        pump(idle(world))
        assert len(fake_frames.calls) == 1 + count
        assert len(world.loader.frames_for(crowd)) == count

    def test_a_pause_does_not_give_the_limit_back(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        crowd = Menu(name="Chapitres")
        world.project.add_menu(crowd)
        for number in range(BACKGROUND_KEYS + 10):
            shot(crowd, world.film, number, (number + 1) * 1_000)  # none of the first menu's
        world.loader.request_menu(world.menu)
        pump(idle(world))
        world.doc.projectChanged.emit()
        pump(lambda: not world.loader._timer.isActive())
        pump(idle(world))
        assert len(fake_frames.calls) == 1 + BACKGROUND_KEYS

    def test_a_card_does_not_keep_the_photo_that_its_button_showed_before(
        self,
        make_world: Callable[..., World],
        fake_frames: FakeFrames,
        pump: Pump,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        """The photos of a slideshow moved: the buttons of a menu that was never shown have their
        new photo, or the sign, even once no more pictures are asked for that menu.
        """
        extracted: list[int] = []

        def of_photo(key: FrameKey, _cancel: object) -> Frame:  # its colour says which photo
            extracted.append(int(key.path.stem))
            assert key.height is not None
            return fake_frames.frame(int(key.path.stem), (key.width, key.height))

        monkeypatch.setattr(frame_loader, "extract_for_preview", of_photo)
        photos = [tmp_path / f"{number}.jpg" for number in range(BACKGROUND_KEYS + 6)]
        for path in photos:
            path.write_bytes(b"photo")
        world = make_world(())
        title = world.doc.require_title(ops.add_slideshow(world.doc, photos))
        chapters = Menu(name="Chapitres")
        world.project.add_menu(chapters)
        for number, chapter in enumerate(title.sorted_chapters()[:BACKGROUND_KEYS]):
            shot(chapters, title, number, chapter.time_ms)
        world.loader.request_menu(world.menu)  # no button there: the other menu is asked for
        pump(idle(world))
        assert extracted == list(range(BACKGROUND_KEYS))  # all that the other menus get
        heard = Heard(world.loader)
        show = title.slideshow
        assert show is not None
        ops.set_slideshow(world.doc, title.id, replace(show, slides=show.slides[::-1]))
        pump(lambda: not world.loader._timer.isActive())
        pump(idle(world))
        for number, button in enumerate(chapters.buttons()):
            now = len(photos) - 1 - number  # the photo of its chapter now
            frame = world.loader.frame_for(chapters.id, button)
            if now < BACKGROUND_KEYS:  # its picture is here
                assert frame == fake_frames.frame(now, (464, 51))
            else:
                assert frame is None
        assert len(extracted) == BACKGROUND_KEYS  # nothing more is asked for it
        assert (chapters.id,) in heard.menus  # its card is drawn again


# --------------------------------------------------------------------------- #
# The end of a job, and of the loader
# --------------------------------------------------------------------------- #
class TestTheEnd:
    def test_stopping_every_job_starts_nothing_in_their_place_and_fails_nothing(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0, 20_000, 40_000))
        twin_menu(world, 5_000)  # a menu that is not shown, with a picture of its own
        fake_frames.hold()
        world.loader.request_menu(world.menu)
        pump(lambda: len(fake_frames.calls) == 1)  # the first runs, two wait
        stop_all_jobs()  # the application quits
        pump(lambda: not world.loader._job)
        assert len(fake_frames.calls) == 1  # nothing took its place
        assert fake_frames.cancelled == [fake_frames.calls[0]]
        assert not world.loader.is_busy()
        assert world.loader._failed == set()  # a stop is not a failure
        fake_frames.release()
        world.loader.request_menu(world.menu)  # asked again: all three, the first included
        pump(idle(world))
        assert fake_frames.times == [0, 0, 20_020, 40_040, 5_005]  # and then the other menu

    def test_a_job_that_runs_when_the_loader_is_disposed_delivers_nothing(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0, 20_000))
        heard = Heard(world.loader)
        fake_frames.hold()
        world.loader.request_menu(world.menu)
        pump(lambda: len(fake_frames.calls) == 1)
        seen = len(heard.menus)
        world.loader.dispose()
        fake_frames.release()
        pump(lambda: running_jobs() == 0)
        for _ in range(5):
            QApplication.processEvents()
        assert len(fake_frames.calls) == 1  # the second never started
        assert len(heard.menus) == seen  # nothing was said
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is None
        world.loader.request_menu(world.menu)  # a disposed loader asks for nothing
        assert not world.loader.is_busy() and len(heard.menus) == seen
        assert len(fake_frames.calls) == 1

    def test_a_disposed_loader_gives_no_picture_to_a_window_that_closes(
        self, make_world: Callable[..., World], pump: Pump
    ) -> None:
        world = make_world((0,))
        world.loader.request_menu(world.menu)
        pump(idle(world))
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is not None
        world.loader.dispose()
        assert world.loader.frame_for(world.menu.id, world.shots[0]) is None
        assert world.loader.frames_for(world.menu) == {}

    def test_deleting_the_owner_while_a_job_runs_is_safe(
        self,
        qapp: QApplication,
        sample_project: Project,
        analysed_title: Callable[..., Title],
        fake_frames: FakeFrames,
        pump: Pump,
    ) -> None:
        owner = QObject()
        loader = ThumbnailLoader(owner)
        film = sample_project.titles[0]
        analysed = analysed_title()
        film.source_path, film.media = analysed.source_path, analysed.media
        menu = sample_project.menus[0]
        shot(menu, film, 0, 0)
        shot(menu, film, 1, 20_000)
        loader.set_document(ProjectDocument(sample_project))
        heard = Heard(loader)
        fake_frames.hold()
        loader.request_menu(menu)
        pump(lambda: len(fake_frames.calls) == 1)
        seen = len(heard.menus)
        loader.dispose()
        shiboken6.delete(owner)  # the loader goes with it, ffmpeg is still "running"
        assert not shiboken6.isValid(loader)
        fake_frames.release()
        pump(lambda: running_jobs() == 0)
        for _ in range(5):
            qapp.processEvents()
        assert len(heard.menus) == seen
        assert len(fake_frames.calls) == 1
        stop_all_jobs()  # the application's quit, with a loader that is gone, does not fail

    def test_the_loader_is_stopped_with_the_other_loaders(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        world = make_world((0,))
        assert world.loader in frame_loader._LOADERS
        fake_frames.hold()
        world.loader.request_menu(world.menu)
        pump(lambda: running_jobs() == 1)
        stop_all_jobs()
        assert running_jobs() == 0

    def test_a_chapter_preview_and_the_thumbnails_do_not_cancel_each_other(
        self, make_world: Callable[..., World], fake_frames: FakeFrames, pump: Pump
    ) -> None:
        """The preview keeps only its latest request, and stops what it was extracting for it: the
        thumbnails are not its requests (and the preview is not theirs).
        """
        world = make_world((0, 20_000))
        preview = FrameLoader(FrameCache())
        first = FrameKey(Path("film.mkv"), (1, 2), 0, 500, 640, False)
        fake_frames.hold()
        preview.request(first)
        world.loader.request_menu(world.menu)
        pump(lambda: len(fake_frames.calls) == 2)  # both run, each its own job
        preview.request(FrameKey(Path("film.mkv"), (1, 2), 0, 900, 640, False))
        pump(lambda: fake_frames.cancelled)  # the preview stopped what it was extracting
        fake_frames.release()
        pump(lambda: not preview.is_busy() and not world.loader.is_busy())
        assert fake_frames.cancelled == [first]  # only the preview's own, replaced by its next
        assert set(world.loader.frames_for(world.menu)) == {"shot-0", "shot-1"}
        preview.deleteLater()

    def test_a_loader_without_a_project_asks_for_nothing(
        self, qapp: QApplication, fake_frames: FakeFrames
    ) -> None:
        loader = ThumbnailLoader()
        loader.request_menu(Menu(name="Seul"))
        loader.set_document(None)
        loader.forget_failures()
        assert fake_frames.calls == [] and not loader.is_busy()
        loader.dispose()
        loader.deleteLater()
