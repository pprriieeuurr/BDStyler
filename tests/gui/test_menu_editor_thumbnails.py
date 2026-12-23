"""The editor and the panel of the menus show the picture of the video that a button shows, where
the play sign was (issue 1, since 2.2.0), and painting never extracts one: the window owns a loader
that asks when a menu opens or the project changes, and the painters only look the picture up.
The extraction is the fake of ``conftest.py`` (a picture the size of the box, coloured by its
instant).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QLineEdit

from bdstyler.core import frames, thumbnails
from bdstyler.gui import commands
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.frame_loader import running_jobs
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_raster import render_menu_preview
from bdstyler.gui.shell.sidebar import _PICTURE
from bdstyler.models import Button, Menu, Project, Rect, Title

if TYPE_CHECKING:
    from conftest import FakeFrames

Pump = Callable[..., None]

#: The instant that the button shows, and the picture that shows there at 23.976 pictures a second:
#: a bright green in the fake (``FakeFrames.colour``).
INSTANT, SNAPPED = 51_000, 51_009
#: Where the box of the button ``btn-play`` (160, 400, 480 x 90) is on the menu: the box in the
#: button is (8, 4, 472, 55). The rounded corners and the number of the button are over it.
BOX = (168, 404, 632, 455)
CORNER, MIDDLE = (230, 408), (400, 430)  # the number of the button is in the top left corner


@pytest.fixture
def project(sample_project: Project, with_a_thumbnail: Callable[..., Title]) -> Project:
    """The sample project, whose button ``btn-play`` shows its first title at ``INSTANT``."""
    with_a_thumbnail(sample_project)
    button = sample_project.menus[0].get_button("btn-play")
    assert button is not None
    button.thumbnail_time_ms = INSTANT
    return sample_project


@pytest.fixture
def window(qapp: QApplication, project: Project) -> MainWindow:
    """A window on the project: the main menu is open, its buttons are asked for."""
    win = MainWindow(ProjectDocument(project), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    win.resize(1400, 850)
    win.show()
    qapp.processEvents()
    return win


def green(fake: FakeFrames, time_ms: int = SNAPPED) -> QColor:
    """The colour of the picture of the fake at ``time_ms``."""
    return fake.colour(time_ms)


def picture_of(scene: MenuScene) -> QImage:
    """The menu as the scene paints it, one pixel for a pixel of the menu."""
    rect = scene.sceneRect()
    image = QImage(int(rect.width()), int(rect.height()), QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    scene.render(painter, QRectF(image.rect()), rect)
    painter.end()
    return image


def settled(window: MainWindow) -> Callable[[], bool]:
    return lambda: not window._thumbnails.is_busy() and not window._thumbnails._timer.isActive()


def the_button(window: MainWindow) -> Button:
    found = window.document.project.menus[0].get_button("btn-play")
    assert found is not None
    return found


# --------------------------------------------------------------------------- #
# In the editor
# --------------------------------------------------------------------------- #
class TestInTheEditor:
    def test_the_sign_is_drawn_and_nothing_is_extracted_while_the_picture_is_not_here(
        self, qapp: QApplication, project: Project, fake_frames: FakeFrames
    ) -> None:
        scene = MenuScene(ProjectDocument(project), project.menus[0].id)  # no loader
        for _ in range(3):
            image = picture_of(scene)
        for point in (CORNER, MIDDLE):
            assert image.pixelColor(*point) != green(fake_frames)
        assert fake_frames.calls == []

    def test_the_picture_takes_the_place_of_the_sign_when_it_has_come(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        pump(settled(window))
        assert fake_frames.times == [SNAPPED]
        image = picture_of(scene)
        for point in (CORNER, MIDDLE, (BOX[2] - 8, BOX[3] - 4)):
            assert image.pixelColor(*point) == green(fake_frames)  # exactly: opaque, 1 px to 1 px
        # and only in the box: above it, the fill of the button
        assert image.pixelColor(MIDDLE[0], BOX[1] - 1) != green(fake_frames)

    def test_the_scene_is_painted_again_when_a_picture_arrives(
        self,
        window: MainWindow,
        fake_frames: FakeFrames,
        monkeypatch: pytest.MonkeyPatch,
        pump: Pump,
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        pump(settled(window))
        repaints: list[object] = []
        monkeypatch.setattr(scene, "update", lambda *args: repaints.append(args))
        window._thumbnails.changed.emit((scene.menu_id,))
        window._thumbnails.changed.emit(("another menu",))  # not this scene's: left alone
        assert len(repaints) == 1

    def test_the_picture_follows_the_state_that_the_editor_shows(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        pump(settled(window))
        for state in scene.preview_state.__class__:
            scene.set_preview_state(state)
            assert picture_of(scene).pixelColor(*MIDDLE) == green(fake_frames)  # no state fill

    def test_a_scene_without_a_loader_again_draws_the_sign(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        pump(settled(window))
        scene.set_thumbnails(None)
        assert picture_of(scene).pixelColor(*CORNER) != green(fake_frames)
        scene.set_thumbnails(window._thumbnails)
        assert picture_of(scene).pixelColor(*CORNER) == green(fake_frames)

    def test_a_scene_that_let_go_of_its_loader_does_not_hear_it_any_more(
        self,
        window: MainWindow,
        monkeypatch: pytest.MonkeyPatch,
        pump: Pump,
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        pump(settled(window))
        repaints: list[object] = []
        monkeypatch.setattr(scene, "update", lambda *args: repaints.append(args))
        scene.set_thumbnails(None)
        repaints.clear()  # letting go repaints once, with the sign
        window._thumbnails.changed.emit((scene.menu_id,))
        assert repaints == []
        scene.set_thumbnails(window._thumbnails)
        scene.dispose()  # the tab is closed
        repaints.clear()
        window._thumbnails.changed.emit((scene.menu_id,))
        assert repaints == []

    def test_painting_never_looks_at_a_file(
        self,
        window: MainWindow,
        fake_frames: FakeFrames,
        monkeypatch: pytest.MonkeyPatch,
        pump: Pump,
    ) -> None:
        scene = window.current_scene()
        assert scene is not None
        pump(settled(window))
        film = window.document.project.titles[0]
        real_stat = Path.stat

        def guarded(self: Path, *args: object, **kwargs: object) -> object:
            assert self != film.source_path, "a paint touched the file of the video"
            return real_stat(self, *args, **kwargs)  # type: ignore[arg-type]

        def never(*args: object, **kwargs: object) -> object:
            raise AssertionError("a paint asked where the picture of a title comes from")

        monkeypatch.setattr(Path, "stat", guarded)
        for module in (frames, thumbnails):
            monkeypatch.setattr(module, "frame_source", never)
        assert picture_of(scene).pixelColor(*MIDDLE) == green(fake_frames)
        window._navigation.refresh_thumbnails()
        window._thumbnails.frames_for(window.document.project.menus[0])
        assert len(fake_frames.calls) == 1


# --------------------------------------------------------------------------- #
# What asks, and when
# --------------------------------------------------------------------------- #
class TestWhatAsks:
    def test_opening_a_menu_asks_for_its_pictures_once(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        pump(settled(window))
        assert fake_frames.times == [SNAPPED]
        project = window.document.project
        chapters = project.menus[1]
        window.open_menu(chapters.id)  # nothing there shows a video
        window.open_menu(project.menus[0].id)  # back to the first: nothing more to ask
        pump(settled(window))
        assert fake_frames.times == [SNAPPED]

    def test_a_new_instant_typed_in_the_panel_is_asked_for_and_undone(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        pump(settled(window))
        scene = window.current_scene()
        assert scene is not None
        scene.select_ids(["btn-play"])
        field = next(
            edit
            for edit in window._props.findChildren(QLineEdit)
            if edit.placeholderText() == "HH:MM:SS.mmm"
        )
        field.setText("00:00:30.000")
        field.editingFinished.emit()
        button = the_button(window)
        assert button.thumbnail_time_ms == 30_000
        assert picture_of(scene).pixelColor(*MIDDLE) != green(fake_frames)  # the sign, meanwhile
        pump(lambda: len(fake_frames.calls) == 2 and settled(window)())
        assert fake_frames.times == [SNAPPED, 30_030]  # the picture that shows at 30 s
        assert picture_of(scene).pixelColor(*MIDDLE) == green(fake_frames, 30_030)

        window.document.undo_stack.undo()  # the old instant: never the picture of the new one
        assert button.thumbnail_time_ms == INSTANT
        assert picture_of(scene).pixelColor(*MIDDLE) != green(fake_frames, 30_030)
        pump(settled(window))
        assert picture_of(scene).pixelColor(*MIDDLE) == green(fake_frames)
        window.document.undo_stack.redo()
        assert picture_of(scene).pixelColor(*MIDDLE) != green(fake_frames)
        pump(settled(window))
        assert picture_of(scene).pixelColor(*MIDDLE) == green(fake_frames, 30_030)
        assert len(fake_frames.calls) == 2  # both pictures were kept: nothing was asked again

    def test_a_resize_is_asked_for_once_after_it_and_the_picture_has_the_new_size(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        pump(settled(window))
        scene = window.current_scene()
        assert scene is not None
        menu = window.document.project.menus[0]
        button = the_button(window)
        for width in (500, 520, 540):  # the handle moves, and the editor commits each step
            rect = button.rect
            commands_pushed = window.document.undo_stack.count()
            window.document.apply_element_field(
                menu.id, button.id, "rect", type(rect)(rect.x, rect.y, width, rect.height)
            )
            assert window.document.undo_stack.count() == commands_pushed  # no step of the history
            QApplication.processEvents()  # the pause is not over: nothing is asked
            assert picture_of(scene).pixelColor(*MIDDLE) != green(fake_frames)  # the sign
        assert len(fake_frames.calls) == 1
        pump(lambda: len(fake_frames.calls) == 2 and settled(window)())
        assert (fake_frames.calls[1].width, fake_frames.calls[1].height) == (524, 51)
        assert picture_of(scene).pixelColor(*MIDDLE) == green(fake_frames)

    def test_the_failure_to_extract_leaves_the_sign_and_is_not_retried_by_painting(
        self,
        qapp: QApplication,
        project: Project,
        fake_frames: FakeFrames,
        pump: Pump,
    ) -> None:
        fake_frames.fail_with(OSError("illisible"))
        win = MainWindow(ProjectDocument(project), restore_state=False)
        win.show()
        pump(settled(win))
        scene = win.current_scene()
        assert scene is not None
        for _ in range(5):
            assert picture_of(scene).pixelColor(*MIDDLE) != green(fake_frames)
            qapp.processEvents()
        assert len(fake_frames.calls) == 1

    def test_a_project_that_replaces_the_one_shown_is_followed(
        self,
        window: MainWindow,
        fake_frames: FakeFrames,
        analysed_title: Callable[..., Title],
        pump: Pump,
    ) -> None:
        pump(settled(window))
        other = Project.new("Autre")
        film = Title(name="Autre film")
        analysed = analysed_title()
        film.source_path, film.media = analysed.source_path, analysed.media
        other.add_title(film)
        other.menus[0].elements.append(
            Button(id="mine", thumbnail_title_id=film.id, thumbnail_time_ms=0)
        )
        window.set_document(ProjectDocument(other))
        pump(lambda: len(fake_frames.calls) == 2 and settled(window)())
        assert fake_frames.calls[1].path == analysed.source_path
        scene = window.current_scene()
        assert scene is not None and scene.menu_id == other.menus[0].id
        assert window._thumbnails.frame_for(scene.menu_id, other.menus[0].buttons()[0]) is not None

    def test_the_preferences_make_it_try_again_what_failed(
        self, qapp: QApplication, project: Project, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        fake_frames.fail_with(OSError("ffmpeg introuvable"))
        win = MainWindow(ProjectDocument(project), restore_state=False)
        win.show()
        pump(settled(win))
        assert len(fake_frames.calls) == 1
        fake_frames.fail_with(None)
        win._follow_preferences()  # accepted: the folder of the tools may have changed
        pump(lambda: len(fake_frames.calls) == 2 and settled(win)())
        scene = win.current_scene()
        assert scene is not None
        assert picture_of(scene).pixelColor(*MIDDLE) == green(fake_frames)


# --------------------------------------------------------------------------- #
# In the panel of the menus
# --------------------------------------------------------------------------- #
class TestInThePanelOfTheMenus:
    @staticmethod
    def card(window: MainWindow, row: int = 0) -> QImage:
        pixmap = window._navigation.menu_list.item(row).data(_PICTURE)
        assert isinstance(pixmap, QPixmap)
        return pixmap.toImage()

    def test_the_card_shows_the_picture_after_its_pause(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        sidebar = window._navigation
        before = self.card(window)
        pump(lambda: not window._thumbnails.is_busy())
        pump(lambda: not sidebar._timer.isActive() and not sidebar._changed)
        after = self.card(window)
        assert after != before
        ratio = after.width() / 1920
        colour = after.pixelColor(round(MIDDLE[0] * ratio), round(MIDDLE[1] * ratio))
        for channel in ("red", "green", "blue"):
            assert abs(getattr(colour, channel)() - getattr(green(fake_frames), channel)()) <= 3
        assert fake_frames.times == [SNAPPED]

    def test_a_card_of_a_menu_without_a_video_is_the_picture_it_always_was(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        pump(settled(window))
        chapters = window.document.project.menus[1]
        card = self.card(window, 1)
        plain = render_menu_preview(chapters, card.width())
        assert card == plain.convertToFormat(card.format())

    def test_the_card_of_a_menu_whose_pictures_are_not_there_is_the_preview_without_them(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        fake_frames.hold()
        pump(lambda: fake_frames.calls)
        menu = window.document.project.menus[0]
        card = self.card(window)
        sign = render_menu_preview(menu, card.width())
        assert card == sign.convertToFormat(card.format())
        fake_frames.release()
        pump(settled(window))

    def test_a_side_panel_that_let_go_of_its_loader_does_not_hear_it_any_more(
        self, window: MainWindow, pump: Pump
    ) -> None:
        pump(settled(window))
        sidebar = window._navigation
        pump(lambda: not sidebar._timer.isActive() and not sidebar._changed)
        sidebar.set_thumbnails(None)
        window._thumbnails.changed.emit((window.document.project.menus[0].id,))
        assert sidebar._changed == set()
        sidebar.set_thumbnails(window._thumbnails)
        window._thumbnails.changed.emit((window.document.project.menus[0].id,))
        assert sidebar._changed == {window.document.project.menus[0].id}

    def test_only_the_menus_that_got_a_picture_are_drawn_again(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        pump(settled(window))
        sidebar = window._navigation
        pump(lambda: not sidebar._timer.isActive())
        sidebar._on_pictures_changed(("a menu", window.document.project.menus[0].id))
        assert sidebar._changed == {"a menu", window.document.project.menus[0].id}
        pump(lambda: not sidebar._changed)
        sidebar._on_pictures_changed("not a tuple")  # nothing to draw again, nothing fails
        assert sidebar._changed == set()


# --------------------------------------------------------------------------- #
# The end of the window
# --------------------------------------------------------------------------- #
class TestTheEndOfTheWindow:
    def test_closing_the_window_while_a_job_runs_is_safe_and_starts_nothing_more(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        fake_frames.hold()
        menu_id = window.document.project.menus[0].id
        heard: list[object] = []
        window._thumbnails.changed.connect(heard.append)
        window.document.apply_element_field(menu_id, "btn-play", "thumbnail_time_ms", 20_000)
        pump(lambda: len(fake_frames.calls) == 2)  # the one at load, the one just asked for
        window.document.apply_element_field(menu_id, "btn-play", "thumbnail_time_ms", 30_000)
        pump(lambda: len(window._thumbnails._queue) == 1)  # a third waits for the second
        window.document.undo_stack.setClean()  # nothing to save
        said = len(heard)
        assert window.close()
        fake_frames.release()
        pump(lambda: running_jobs() == 0)
        for _ in range(5):
            QApplication.processEvents()
        assert len(fake_frames.calls) == 2  # nothing started in the place of the job
        assert len(heard) == said  # and nothing was said to a window that is closed

    def test_a_menu_opened_after_the_loader_was_disposed_asks_for_nothing(
        self, window: MainWindow, fake_frames: FakeFrames, pump: Pump
    ) -> None:
        pump(settled(window))
        window._thumbnails.dispose()
        window.document.apply_element_field(
            window.document.project.menus[0].id, "btn-play", "thumbnail_time_ms", 20_000
        )
        window.open_menu(window.document.project.menus[1].id)
        for _ in range(5):
            QApplication.processEvents()
        assert len(fake_frames.calls) == 1

    def test_a_removed_menu_loses_its_pictures_and_its_undo_gives_them_back_without_extracting(
        self,
        window: MainWindow,
        fake_frames: FakeFrames,
        pump: Pump,
    ) -> None:
        pump(settled(window))
        project = window.document.project
        film = project.titles[0]
        menu = Menu(name="Autre")
        menu.elements.append(
            Button(
                id="shot",
                rect=Rect(160, 400, 480, 90),
                thumbnail_title_id=film.id,
                thumbnail_time_ms=20_000,
            )
        )
        window.document.undo_stack.push(commands.AddMenuCommand(window.document, menu))
        window.open_menu(menu.id)
        pump(lambda: len(fake_frames.calls) == 2 and settled(window)())
        assert window._thumbnails.frames_for(menu).keys() == {"shot"}
        window.document.undo_stack.push(commands.RemoveMenuCommand(window.document, menu.id))
        assert window._thumbnails.frames_for(menu) == {}
        window.document.undo_stack.undo()
        pump(lambda: window._thumbnails.frames_for(menu) != {})
        assert len(fake_frames.calls) == 2  # the picture was kept
