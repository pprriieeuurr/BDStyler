"""Common pytest configuration.

* Qt runs in "offscreen" mode: no real window, no display server required
  (CI, SSH, session without a screen). The variable must be set *before* the first import of Qt.
* ``sample_project`` provides a realistic project (2 titles, 2 menus, buttons, navigation,
  actions) shared by the tests of the models, of the serialization and of the interface.
* ``analysed_title`` makes a title whose video file exists and has been analysed (the tests of
  the picture of a title, which need no real video).
* ``numbered_clip`` and ``reference_frames`` make real, tiny clips whose every picture is
  different, and the pictures ffmpeg decodes from them: what frame extraction is checked against.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import shutil
import stat
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

    from bdstyler.burn.engine import MmcBackend
    from bdstyler.burn.simulator import SimulatedDrive

from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    Button,
    Chapter,
    ImageElement,
    MediaInfo,
    Menu,
    Navigation,
    Project,
    Rect,
    ShapeElement,
    TextElement,
    Title,
    VideoStreamInfo,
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
def analysed_title(tmp_path: Path) -> Callable[..., Title]:
    """``analysed_title(duration_ms=60_000, /, *, write=True, **video)``: a title whose video was
    analysed: 1920x1080 H.264 at 23.976 pictures a second, unless ``video`` gives other fields of
    ``VideoStreamInfo`` (``duration_ms=`` is that of the stream, the first argument that of the
    file). Its file is written (a few bytes) in ``tmp_path`` unless ``write`` is false.
    """
    made = 0

    def make(duration_ms: int = 60_000, /, *, write: bool = True, **video: Any) -> Title:
        nonlocal made
        made += 1
        path = tmp_path / f"video{made}.mkv"
        if write:
            path.write_bytes(b"video")
        fields: dict[str, Any] = {
            "codec": "h264",
            "width": 1920,
            "height": 1080,
            "frame_rate": FPS_23_976,
        }
        media = MediaInfo(
            path=path,
            duration_ms=duration_ms,
            video=VideoStreamInfo(**{**fields, **video}),
        )
        return Title(name="Film", source_path=path, media=media)

    return make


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


# --------------------------------------------------------------------------- #
# Real clips, to check the frames that ffmpeg extracts
# --------------------------------------------------------------------------- #
#: Containers of ``numbered_clip``: extension → muxer options (``m2ts`` is MPEG-TS with the
#: 4 bytes of timecode that Blu-ray adds to each packet).
_CLIP_MUXERS = {
    "mkv": ["-f", "matroska"],
    "mp4": ["-f", "mp4"],
    "ts": ["-f", "mpegts"],
    "m2ts": ["-f", "mpegts", "-mpegts_m2ts_mode", "1"],
}
#: Turns the top 6 rows of a picture into the binary number of the picture (16 cells of 4
#: pixels, white = 1): two pictures of a clip never decode to the same bytes, however the
#: encoder blurs them, so a picture taken for its neighbour is always seen.
_NUMBER_THE_PICTURES = (
    "geq=lum='if(lt(Y,6),255*mod(floor(N/pow(2,floor(X/4))),2),lum(X,Y))':cb='cb(X,Y)':cr='cr(X,Y)'"
)
#: Size of the pictures of the clips (and of the references: same width, no scaling).
CLIP_SIZE = (64, 36)


def _ffmpeg_or_skip() -> str:
    executable = shutil.which("ffmpeg")
    if executable is None:
        pytest.skip("ffmpeg not in the PATH")
    return executable


@pytest.fixture(scope="session")
def numbered_clip(tmp_path_factory: pytest.TempPathFactory) -> Callable[..., Path]:
    """``numbered_clip(container, seconds=6, fps=25, gop=100, output_ts_offset=None)``: a tiny
    clip (64x36, H.264 with B-frames, no sound) in ``mkv``, ``mp4``, ``ts`` or ``m2ts``.

    ``fps`` is a number, a ``Fraction`` or ``"24000/1001"``; ``gop`` the distance between key
    frames; ``output_ts_offset`` shifts the timestamps by that many seconds, as a broadcast
    capture that does not start at 0. Each clip is made once per test session. Skips the test
    when ffmpeg is missing.
    """
    folder = tmp_path_factory.mktemp("clips")
    made: dict[tuple[object, ...], Path] = {}

    def make(
        container: str,
        seconds: float = 6,
        fps: int | str | Fraction = 25,
        gop: int = 100,
        output_ts_offset: float | None = None,
    ) -> Path:
        executable = _ffmpeg_or_skip()
        rate = Fraction(fps)
        key = (container, seconds, rate, gop, output_ts_offset)
        if key not in made:
            out = folder / f"clip{len(made)}.{container}"
            source = f"testsrc2=size={CLIP_SIZE[0]}x{CLIP_SIZE[1]}:duration={seconds}"
            source += f":rate={rate.numerator}/{rate.denominator},{_NUMBER_THE_PICTURES}"
            command = [
                executable, "-hide_banner", "-nostdin", "-v", "error", "-y",
                "-f", "lavfi", "-i", source,
                "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                "-g", str(gop), "-sc_threshold", "0",
            ]  # fmt: skip
            if output_ts_offset is not None:
                command += ["-output_ts_offset", str(output_ts_offset)]
            subprocess.run([*command, *_CLIP_MUXERS[container], str(out)], check=True, timeout=120)
            made[key] = out
        return made[key]

    return make


@pytest.fixture(scope="session")
def reference_frames() -> Callable[[Path, int], list[bytes]]:
    """``reference_frames(clip, width)``: every picture of the clip, in order, as the RGBA bytes
    of a whole decode with the chain of ``frame_command`` minus its ``select`` (same scaling).

    The frames of a one-picture extraction are compared with these: the reference does not
    depend on the seek that is being tested. Decoded once per clip and width.
    """
    decoded: dict[tuple[Path, int], list[bytes]] = {}

    def decode(clip: Path, width: int) -> list[bytes]:
        if (clip, width) not in decoded:
            command = [
                _ffmpeg_or_skip(), "-hide_banner", "-nostdin", "-v", "error",
                "-i", str(clip), "-map", "0:v:0",
                "-vf", f"scale=trunc(iw*sar/2)*2:ih,setsar=1,scale={width}:-2",
                "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgba",
            ]  # fmt: skip
            # the size of one picture: that of the first one
            size = len(
                subprocess.run(
                    [*command, "-frames:v", "1", "-"], check=True, capture_output=True, timeout=60
                ).stdout
            )
            everything = subprocess.run(
                [*command, "-"], check=True, capture_output=True, timeout=120
            ).stdout
            frames = [everything[start : start + size] for start in range(0, len(everything), size)]
            assert all(len(frame) == size for frame in frames) and len(set(frames)) == len(frames)
            decoded[(clip, width)] = frames
        return decoded[(clip, width)]

    return decode
