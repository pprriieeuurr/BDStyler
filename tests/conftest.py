"""Common pytest configuration.

* Qt runs in "offscreen" mode: no real window, no display server required
  (CI, SSH, session without a screen). The variable must be set *before* the first import of Qt.
* ``sample_project`` provides a realistic project (2 titles, 2 menus, buttons, navigation,
  actions) shared by the tests of the models, of the serialization and of the interface.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import stat
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

    from bdstyler.burn.engine import MmcBackend
    from bdstyler.burn.simulator import SimulatedDrive

from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    ImageElement,
    Menu,
    Navigation,
    Project,
    Rect,
    ShapeElement,
    TextElement,
    Title,
)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-slow",
        action="store_true",
        default=False,
        help="also run the tests marked 'slow' (minutes of video to encode, an image over 4 GiB)",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--run-slow") or os.environ.get("BDSTYLER_RUN_SLOW"):
        return
    skip = pytest.mark.skip(reason="slow test: run with --run-slow (or BDSTYLER_RUN_SLOW=1)")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def no_burning_tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """No test ever opens the burning tool of the machine: a real disc could be in its drive.

    What would start it is replaced for every test, and a test that got that far fails. The
    tests of the burn give their own start, or replace the search of the tool.
    """
    from bdstyler.burn import system_tool as burner

    started: list[list[str]] = []

    def remember(command: Sequence[str], environ: Mapping[str, str]) -> None:
        started.append(list(command))

    monkeypatch.setattr(burner, "_spawn", remember)
    yield
    assert not started, f"a test tried to open a burning tool: {started}"


@pytest.fixture(autouse=True)
def no_real_drive(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """No test ever talks to an optical drive of the machine: a real disc could be in it.

    For every test, BDStyler burns nothing itself (:func:`bdstyler.burn.backend` gives
    ``None``, as on a system that it does not know), and each door to the drives of a system
    is shut: one that a test reaches fails that test — at once, and at its end too, should
    the refusal have been caught on the way (a look at the drives never raises). The tests of
    the burn use a simulated drive, and those of a door give it their own system.

    The value is the list of the doors that were reached: the test of the doors empties it.
    """
    from bdstyler import burn
    from bdstyler.burn import linux, macos, windows

    reached: list[str] = []

    def shut(door: str) -> Callable[..., None]:
        def refuse(*args: object, **kwargs: object) -> None:
            reached.append(door)
            raise AssertionError("a test tried to reach an optical drive of the machine")

        return refuse

    monkeypatch.setattr(burn, "backend", lambda platform=sys.platform: None)
    for module, door in (
        (windows, "_kernel32"),
        (windows, "_cfgmgr32"),
        (linux, "_open"),
        (linux, "_ioctl"),
        (linux, "_run"),
        (macos, "_run"),
        (macos, "_start"),
    ):
        monkeypatch.setattr(module, door, shut(f"{module.__name__}.{door}"))
    yield reached
    assert not reached, f"a test tried to reach an optical drive of the machine: {reached}"


@pytest.fixture
def burner_on() -> Callable[[SimulatedDrive], MmcBackend]:
    """The burning engine of BDStyler on a simulated drive, ``S:``, which is opened as often as
    wanted: ``burner_on(SimulatedDrive())`` is what a dialog or a command burns with."""
    from bdstyler.burn.engine import MmcBackend
    from bdstyler.burn.job import Drive

    def backend(drive: SimulatedDrive) -> MmcBackend:
        def open_drive(_: Drive) -> SimulatedDrive:
            drive.closed = False
            return drive

        return MmcBackend(lambda: [Drive("sim:0", "BDSTYLER SIMULATED BD-R", "S:")], open_drive)

    return backend


@pytest.fixture(scope="session")
def qapp() -> Iterator[QApplication]:
    """A single ``QApplication`` for the whole session (interface and rasterization)."""
    from PySide6.QtWidgets import QApplication  # deferred import: Qt is not always required

    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    _load_a_font()
    yield app


#: System fonts loaded when the "offscreen" platform has none (Windows, Linux, macOS).
_SYSTEM_FONTS = (
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf",
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
)


def _load_a_font() -> None:
    """The "offscreen" platform has no font: a real one is loaded, so that the text
    (menus, subtitles) is really drawn in the tests.
    """
    from PySide6.QtGui import QFontDatabase

    if QFontDatabase.families():
        return
    for path in _SYSTEM_FONTS:
        if path.is_file() and QFontDatabase.addApplicationFont(str(path)) >= 0:
            return


class ReadOnly:
    """Marks files and folders "read-only", the way some Windows profiles mark every folder of
    Documents.

    Windows: the "read-only" attribute (``os.rmdir`` then fails: access denied). POSIX: no write
    permission (nothing can be removed from such a folder). The code under test must get past it.
    """

    #: As root, POSIX ignores permissions: nothing is refused, the tests then prove less.
    effective = sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() != 0

    def __call__(self, *paths: Path) -> None:
        for path in paths:
            if sys.platform == "win32":
                os.chmod(path, stat.S_IREAD)
            else:
                os.chmod(path, 0o555 if path.is_dir() else 0o444)

    def tree(self, root: Path) -> None:
        """Marks ``root`` and everything in it."""
        self(*root.rglob("*"), root)


@pytest.fixture
def read_only() -> ReadOnly:
    return ReadOnly()


@pytest.fixture
def sample_media(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Files cited by ``sample_project`` (relative paths), in the current folder.

    Compilation refuses a video that cannot be found: the tests that compile the sample project
    need these files. Dummy content: only the existence and the name matter.
    """
    folder = tmp_path / "medias"
    for name in ("films/demo.mkv", "films/bonus.mp4", "img/logo.png"):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(b"factice")
    monkeypatch.chdir(folder)
    return folder


@pytest.fixture
def sample_project() -> Project:
    """Consistent project: no validation error (see tests/models/test_validation.py)."""
    project = Project.new("Démo")
    main = project.menus[0]
    chapters_menu = Menu(name="Chapitres")
    project.add_menu(chapters_menu)

    film = Title(
        name="Film",
        source_path=Path("films/demo.mkv"),
        chapters=[Chapter(time_ms=0, name="Début"), Chapter(time_ms=600_000, name="Milieu")],
    )
    bonus = Title(name="Bonus", source_path=Path("films/bonus.mp4"))
    project.add_title(film)
    project.add_title(bonus)

    play = Button(
        id="btn-play",
        label="Lire le film",
        rect=Rect(160, 400, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)],
    )
    scenes = Button(
        id="btn-scenes",
        label="Chapitres",
        rect=Rect(160, 520, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_MENU, menu_id=chapters_menu.id)],
    )
    extras = Button(
        id="btn-extras",
        label="Bonus",
        rect=Rect(160, 640, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)],
    )
    play.navigation = Navigation(down=scenes.id)
    scenes.navigation = Navigation(up=play.id, down=extras.id)
    extras.navigation = Navigation(up=scenes.id)
    main.elements.extend(
        [
            ShapeElement(name="bandeau", rect=Rect(0, 0, 1920, 220)),
            TextElement(name="titre", rect=Rect(160, 60, 1200, 120), text="Mon disque Blu-ray"),
            ImageElement(name="logo", rect=Rect(1500, 60, 300, 120), path=Path("img/logo.png")),
            play,
            scenes,
            extras,
        ]
    )
    main.default_button_id = play.id

    chapter_1 = Button(
        id="btn-ch1",
        label="Début",
        rect=Rect(160, 300, 480, 90),
        actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=1)],
    )
    chapter_2 = Button(
        id="btn-ch2",
        label="Milieu",
        rect=Rect(160, 420, 480, 90),
        actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)],
    )
    chapter_1.navigation = Navigation(down=chapter_2.id)
    chapter_2.navigation = Navigation(up=chapter_1.id)
    chapters_menu.elements.extend([chapter_1, chapter_2])
    return project
