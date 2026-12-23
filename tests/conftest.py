"""Common pytest configuration.

* Qt runs in "offscreen" mode: no real window, no display server required
  (CI, SSH, session without a screen). The variable must be set *before* the first import of Qt.
* ``sample_project`` provides a realistic project (2 titles, 2 menus, buttons, navigation,
  actions) shared by the tests of the models, of the serialization and of the interface.
* ``analysed_title`` makes a title whose video file exists and has been analysed (the tests of
  the picture of a title and of the detection of chapters, which need no real video).
* ``numbered_clip`` and ``reference_frames`` make real, tiny clips whose every picture is
  different, and the pictures ffmpeg decodes from them: what frame extraction is checked against.
* ``breaks_clip`` makes a real, tiny clip with black pictures, silences and cuts at known
  instants (``BreaksClip``): what the detection of chapters is checked against.
* ``rebuilt_clip`` makes one with the same kind of breaks, in which the size of the picture or
  the layout of the sound changes half way (``RebuiltClip``): ffmpeg rebuilds its filters there.
* ``bitmap_stream`` makes real picture-subtitle streams (``dvd_subtitle`` in Matroska or a VOB,
  ``dvb_subtitle`` in Matroska or a transport stream) with ffmpeg's own encoders, from cues that
  the renderer without Qt draws, optionally with a video and a sound: what the conversion of picture
  subtitles is checked against (none was read from a real DVD or broadcast).
* ``ffmpeg_8_1_log`` makes the real ffmpeg's detectors read as ffmpeg 8.1 and later writes them
  (the name of the filter in the graph in front of each finding): what the log parser is checked
  against, as the ffmpeg of the tests is older.
* ``disc_folder`` makes a small disc folder (the one that holds ``BDMV``), ``images_left`` lists
  the temporary images that burning it left beside it, and ``iso_spy`` watches the ISO images that
  burning a folder writes (and can make a build fail or take its time).
* ``language``: a test that installs another language of the texts gets the previous one back.
* ``bundled_fonts``: the folder of the four Liberation Sans files that the Android application
  bundles, which the renderer of the subtitles without Qt draws with: the same letters on every
  machine.
"""

from __future__ import annotations

import copy
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import re
import shutil
import stat
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, NamedTuple

import pytest

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

    from bdstyler.burn.engine import MmcBackend
    from bdstyler.burn.simulator import SimulatedDrive

    from .encoders.bitmap_stream_support import BitmapStreams

from bdstyler import i18n
from bdstyler.encoders import detection
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    AudioStreamInfo,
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
    TrackSelection,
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


class Scsi:
    """What the tests of a burn know of the commands that a simulated drive was sent, by what they
    do, so that no test spells the opcodes out again.

    ``WRITING``: the commands that write to a disc or change it (FORMAT UNIT, WRITE(10),
    SYNCHRONIZE CACHE, CLOSE TRACK/SESSION, SET STREAMING); ``READING``: the only ones that the
    check of a disc may send (TEST UNIT READY, INQUIRY, PREVENT ALLOW, READ CAPACITY, READ(10), GET
    CONFIGURATION, READ DISC STRUCTURE, and START STOP UNIT to open the tray); ``HDIUTIL_LIST``:
    what ``hdiutil burn -list`` said on the machine of the trials, which has one burner.
    """

    WRITING = frozenset({0x04, 0x2A, 0x35, 0x5B, 0xB6})
    READING = frozenset({0x00, 0x12, 0x1E, 0x25, 0x28, 0x46, 0xAD, 0x1B})
    HDIUTIL_LIST = (
        "OpenFirmware device paths for attached burners:\n"
        " 1  HL-DT-ST BD-RE  BU40N\n"
        "    IOService:/AppleACPI/PCI0@0/XHC1@14/USB/IOBDServices\n"
    )

    @classmethod
    def writes(cls, drive: SimulatedDrive) -> list[int]:
        """The commands among those that ``drive`` was sent that write to a disc (their opcodes);
        empty: nothing was written."""
        return [command[0] for command in drive.commands if command[0] in cls.WRITING]

    @staticmethod
    def on_disc(image: Path) -> bytes:
        """What a drive holds once ``image`` is burned: the file, padded to a whole sector."""
        data = image.read_bytes()
        return data + bytes(-len(data) % 2048)


@pytest.fixture(scope="session")
def scsi() -> type[Scsi]:
    """The opcodes and the helpers of the burn tests (:class:`Scsi`)."""
    return Scsi


@pytest.fixture
def disc_folder(tmp_path: Path) -> Path:
    """A small disc folder, the one that holds ``BDMV``: real names, arbitrary content, an image
    of about 1 MB. It is ``tmp_path / "Mon disque"``: the images made from it go beside it."""
    root = tmp_path / "Mon disque"
    (root / "BDMV" / "STREAM").mkdir(parents=True)
    (root / "BDMV" / "PLAYLIST").mkdir()
    (root / "CERTIFICATE" / "BACKUP").mkdir(parents=True)
    (root / "BDMV" / "index.bdmv").write_bytes(b"INDX0200" + bytes(148))
    (root / "BDMV" / "PLAYLIST" / "00001.mpls").write_bytes(b"MPLS0200" + bytes(206))
    (root / "BDMV" / "STREAM" / "00001.m2ts").write_bytes(bytes(range(256)) * 1200)
    return root


@pytest.fixture
def images_left() -> Callable[[Path], list[Path]]:
    """``images_left(folder)``: the directories of temporary images that are beside ``folder``
    (what burning it must not leave) and, if any, the ISO images kept beside it."""

    def found(folder: Path) -> list[Path]:
        return sorted([*folder.parent.glob("bdstyler-image-*"), *folder.parent.glob("*.iso")])

    return found


class IsoSpy:
    """The images that burning a disc folder writes. ``builds``: where each one was asked for;
    ``written``: what each one held once written; ``before`` runs at the start of each build
    (it may stop it, change a disc, raise), ``error`` makes each build fail with it."""

    def __init__(self) -> None:
        self.builds: list[Path] = []
        self.written: list[bytes] = []
        self.before: Callable[[], None] | None = None
        self.error: Exception | None = None


@pytest.fixture
def iso_spy(monkeypatch: pytest.MonkeyPatch) -> IsoSpy:
    """``udfkit``'s image maker of :mod:`bdstyler.core.folder_image`, watched: what it writes is
    the real image, so that it burns."""
    from bdstyler.core import folder_image
    from bdstyler.encoders.iso import UdfkitBackend

    spy = IsoSpy()

    class Spied(UdfkitBackend):
        def build(self, folder: Path, label: str, out_iso: Path, **options: Any) -> Any:
            spy.builds.append(out_iso)
            if spy.before is not None:
                spy.before()
            if spy.error is not None:
                raise spy.error
            result = super().build(folder, label, out_iso, **options)
            spy.written.append(out_iso.read_bytes())
            return result

    monkeypatch.setattr(folder_image, "UdfkitBackend", Spied)
    return spy


@pytest.fixture(scope="session")
def qapp() -> Iterator[QApplication]:
    """A single ``QApplication`` for the whole session (interface and rasterization)."""
    from PySide6.QtWidgets import QApplication  # deferred import: Qt is not always required

    app = QApplication.instance() or QApplication([])
    assert isinstance(app, QApplication)
    # The style of the application (gui/app.py): the same look on every platform. The tests would
    # else draw with the native style of Windows or macOS, which the application never uses.
    app.setStyle("Fusion")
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


@pytest.fixture(scope="session")
def bundled_fonts() -> Path:
    """The fonts that the Android application bundles (the renderer of the subtitles without Qt)."""
    folder = (
        Path(__file__).resolve().parents[1]
        / "android"
        / "app"
        / "src"
        / "main"
        / "python"
        / "bdstyler_android"
        / "fonts"
    )
    assert folder.is_dir(), folder
    return folder


@pytest.fixture
def language() -> Iterator[None]:
    """The test chooses the language of the texts; the one of the others comes back."""
    before = i18n.current_language()
    yield
    i18n.install(before)


@pytest.fixture
def packaged(monkeypatch: pytest.MonkeyPatch) -> str:
    """The environment that the start of a packaged BDStyler leaves; returns its folder.

    PyInstaller puts the folder of its libraries in ``LD_LIBRARY_PATH``, and its hook for
    PySide6 points ``QT_PLUGIN_PATH`` and ``QML2_IMPORT_PATH`` inside it.
    """
    bundle = os.path.join(os.sep, "opt", "bdstyler", "_internal")
    monkeypatch.setattr(sys, "_MEIPASS", bundle, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", bundle)
    monkeypatch.setenv("QT_PLUGIN_PATH", os.path.join(bundle, "PySide6", "Qt", "plugins"))
    monkeypatch.setenv("QML2_IMPORT_PATH", os.path.join(bundle, "PySide6", "Qt", "qml"))
    # The application sets it as it starts: setting it here makes it go away with the test.
    monkeypatch.setenv("PYINSTALLER_RESET_ENVIRONMENT", "0")
    return bundle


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
    """``analysed_title(duration_ms=60_000, /, *, write=True, audio=(), **video)``: a title whose
    video was analysed: 1920x1080 H.264 at 23.976 pictures a second, unless ``video`` gives other
    fields of ``VideoStreamInfo`` (``duration_ms=`` is that of the stream, the first argument
    that of the file). ``audio`` lists the indices of the audio streams of the file; the title
    has a checked track for each, in that order. Its file is written (a few bytes) in
    ``tmp_path`` unless ``write`` is false.
    """
    made = 0

    def make(
        duration_ms: int = 60_000,
        /,
        *,
        write: bool = True,
        audio: Sequence[int] = (),
        **video: Any,
    ) -> Title:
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
            audio=[AudioStreamInfo(index=index, codec="ac3") for index in audio],
        )
        tracks = [TrackSelection(stream_index=index) for index in audio]
        return Title(name="Film", source_path=path, media=media, audio_tracks=tracks)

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


def _ffprobe_or_skip() -> str:
    executable = shutil.which("ffprobe")
    if executable is None:
        pytest.skip("ffprobe not in the PATH")
    return executable


@pytest.fixture(scope="session")
def real_ffmpeg() -> None:
    """Skips the tests that use it when ffmpeg is not in the PATH (``usefixtures``)."""
    _ffmpeg_or_skip()


@pytest.fixture(scope="session")
def real_tools() -> None:
    """Skips the tests that use it when ffmpeg or ffprobe is not in the PATH (``usefixtures``)."""
    _ffmpeg_or_skip()
    _ffprobe_or_skip()


@pytest.fixture(scope="session")
def numbered_clip(tmp_path_factory: pytest.TempPathFactory) -> Callable[..., Path]:
    """``numbered_clip(container, seconds=6, fps=25, gop=100, output_ts_offset=None,
    pictures=None)``: a tiny clip (64x36, H.264 with B-frames, no sound) in ``mkv``, ``mp4``,
    ``ts`` or ``m2ts``.

    ``fps`` is a number, a ``Fraction`` or ``"24000/1001"``; ``gop`` the distance between key
    frames; ``output_ts_offset`` shifts the timestamps by that many seconds, as a broadcast
    capture that does not start at 0. ``pictures``: an expression of the ``select`` filter
    (``"eq(mod(n\\,4)\\,0)"``) that keeps only some of the pictures of the ``fps`` grid, at
    their times, which makes a variable-rate clip (``fps`` is then its grid); the pictures that
    stay are numbered from 0. Each clip is made once per test session. Skips the test when ffmpeg
    is missing.
    """
    folder = tmp_path_factory.mktemp("clips")
    made: dict[tuple[object, ...], Path] = {}

    def make(
        container: str,
        seconds: float = 6,
        fps: int | str | Fraction = 25,
        gop: int = 100,
        output_ts_offset: float | None = None,
        pictures: str | None = None,
    ) -> Path:
        executable = _ffmpeg_or_skip()
        rate = Fraction(fps)
        key = (container, seconds, rate, gop, output_ts_offset, pictures)
        if key not in made:
            out = folder / f"clip{len(made)}.{container}"
            source = f"testsrc2=size={CLIP_SIZE[0]}x{CLIP_SIZE[1]}:duration={seconds}"
            source += f":rate={rate.numerator}/{rate.denominator}"
            source += f",select='{pictures}'" if pictures else ""
            source += f",{_NUMBER_THE_PICTURES}"
            command = [
                executable, "-hide_banner", "-nostdin", "-v", "error", "-y",
                "-f", "lavfi", "-i", source,
                "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                "-g", str(gop), "-sc_threshold", "0",
            ]  # fmt: skip
            if pictures:  # the times of the pictures stay what they are: no copies to fill the grid
                command += ["-fps_mode", "passthrough"]
            if output_ts_offset is not None:
                command += ["-output_ts_offset", str(output_ts_offset)]
            subprocess.run([*command, *_CLIP_MUXERS[container], str(out)], check=True, timeout=120)
            made[key] = out
        return made[key]

    return make


@pytest.fixture(scope="session")
def bitmap_stream(tmp_path_factory: pytest.TempPathFactory, bundled_fonts: Path) -> BitmapStreams:
    """``bitmap_stream(kind="dvd", container="mkv", cues=CUES, *, canvas, video, offset,
    audio_lead, ends, outline)``: a real ``dvd_subtitle`` (``mkv`` or ``vob``) or ``dvb_subtitle``
    (``mkv`` or ``ts``) stream, made by ffmpeg's own encoder from cues that the renderer without
    Qt draws (``tests/encoders/bitmap_stream_support.py`` says how); ``bitmap_stream.join`` puts
    several in one file. Each is made once per test session. Skips the test when ffmpeg or the
    encoder is missing.
    """
    from .encoders.bitmap_stream_support import BitmapStreams

    return BitmapStreams(tmp_path_factory.mktemp("bitmap_streams"), bundled_fonts)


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


@pytest.fixture(scope="session")
def analysed_clip() -> Callable[[BreaksClip | RebuiltClip | Path], Title]:
    """``analysed_clip(clip)``: the title that the import of a real clip gives (``analyze`` then
    ``new_title``: video, sound, chapters). Skips the test when ffprobe is missing.

    ffprobe reads each file once, and each call gives a title of its own (the tests change
    them: the duration of the picture, the tracks checked).
    """
    from bdstyler.core.media_import import Analysis, analyze, new_title

    analyses: dict[Path, Analysis] = {}

    def make(clip: BreaksClip | RebuiltClip | Path) -> Title:
        path = clip if isinstance(clip, Path) else clip.path
        _ffprobe_or_skip()
        if path not in analyses:
            analyses[path] = analyze(path)
        title = new_title(path, copy.deepcopy(analyses[path]))
        assert title.media is not None, f"ffprobe could not read {path}"
        return title

    return make


#: The real class, kept before the ``spawned`` fixture replaces ``subprocess.Popen``.
_REAL_POPEN = subprocess.Popen


def _run_unwatched(command: list[str], *, timeout: float = 120) -> None:
    """Runs a command that makes a test clip without ``spawned`` counting it: a clip is made once
    per session, by whichever test asks first, so a count of processes must not depend on it."""
    with _REAL_POPEN(command) as process:
        try:
            process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            raise
    if process.returncode:
        raise subprocess.CalledProcessError(process.returncode, command)


@pytest.fixture
def spawned(monkeypatch: pytest.MonkeyPatch) -> list[subprocess.Popen[str]]:
    """Keeps each process that is started with ``subprocess.Popen`` (the launchers of
    ``bdstyler.encoders.runner``, hence ffmpeg and ffprobe), to check that none survives a
    cancellation or a failure."""
    processes: list[subprocess.Popen[str]] = []

    def popen(*args: Any, **kwargs: Any) -> subprocess.Popen[str]:
        process: subprocess.Popen[str] = _REAL_POPEN(*args, **kwargs)
        processes.append(process)
        return process

    monkeypatch.setattr(subprocess, "Popen", popen)
    return processes


#: How ffmpeg up to 8.0 starts the line of a detector: the name of the filter.
_CLASS_NAMED = re.compile(r"^\[(blackdetect|silencedetect|scdet) @")
#: Where ffmpeg 8.1 and later find the filter in the graph of the detection (the filters of a
#: ``-filter_complex`` are named by their place in it; the number is not the same for each).
_PLACE_IN_GRAPH: Final = {"blackdetect": 1, "silencedetect": 12, "scdet": 1}


@pytest.fixture
def ffmpeg_8_1_log(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Makes the findings of the detectors read as ffmpeg 8.1 and later writes them.

    From 8.1 the three filters log through their filter context, which a ``-filter_complex``
    names ``Parsed_<filter>_<place in the graph>``: ``[Parsed_blackdetect_1 @ 0x…] black_start:…``
    where ffmpeg 8.0 and the 6.1 that the tests run on write ``[blackdetect @ 0x…] …`` (the words
    after the bracket did not change: upstream ``vf_blackdetect.c``, ``af_silencedetect.c``,
    ``vf_scdet.c``, n8.0 against n8.1 and n9.0). The installed ffmpeg is what runs; only the lines
    that the detection reads are renamed, on their way to it (a newer ffmpeg already writes them
    so, and nothing changes). Returns the lines that reached it, as it sees them.
    """
    delivered: list[str] = []
    real = detection.run_ffmpeg

    def run(command: Sequence[str | Path], **options: Any) -> Any:
        sink = options.get("stderr_sink")
        if sink is not None:

            def renamed(line: str) -> bool:
                line = _CLASS_NAMED.sub(
                    lambda found: f"[Parsed_{found[1]}_{_PLACE_IN_GRAPH[found[1]]} @", line
                )
                delivered.append(line)
                return bool(sink(line))

            options["stderr_sink"] = renamed
        return real(command, **options)

    monkeypatch.setattr(detection, "run_ffmpeg", run)
    return delivered


class BreaksClip(NamedTuple):
    """A clip made by ``breaks_clip`` and what is in it, in seconds from its start.

    A detector sees these instants within a picture or two (0.04 s at 25 pictures a second):
    the tests allow 0.1 s.
    """

    path: Path
    duration_s: float = 22.0
    #: Where the black pictures that last 1 s or more end (4-5 s and 12-13.5 s).
    black_ends: tuple[float, ...] = (5.0, 13.5)
    #: A black that lasts 0.3 s only (9-9.3 s): seen at a high sensitivity, not at the others.
    short_black: tuple[float, float] = (9.0, 9.3)
    #: A black from this instant to the end of the clip.
    black_tail: float = 20.5
    #: Where the silences end (4-6 s and 15-17 s).
    silence_ends: tuple[float, ...] = (6.0, 17.0)
    #: A silence from this instant to the end of the clip.
    silence_tail: float = 20.0
    #: Every cut of the picture: the edges of the blacks, and the picture inverted at 19 s.
    scene_cuts: tuple[float, ...] = (4.0, 5.0, 9.0, 9.3, 12.0, 13.5, 19.0, 20.5)


#: The pictures of ``breaks_clip`` are black in these windows (``T`` seconds) and inverted from
#: 19 s; its sound is a sine that is silent in these (``t`` seconds).
_BLACK_WINDOWS = "between(T,4,5)+between(T,9,9.3)+between(T,12,13.5)+gte(T,20.5)"
_SILENT_WINDOWS = "between(t,4,6)+between(t,15,17)+gte(t,20)"


#: The containers whose clock starts at the first packet of the picture when it is read alone
#: (MPEG-TS); the others start it at the start of the container, whichever stream starts first.
_CLOCK_OF_THE_PICTURE = {"ts", "m2ts"}


def _breaks_clip_at(
    path: Path, container: str, audio_delay: float, video_delay: float
) -> BreaksClip:
    """What is in a clip whose sound starts ``audio_delay`` s and whose picture starts
    ``video_delay`` s after the other one: the instants of the sound and those of the picture are
    given on the clock of the picture (where the preview of a title counts)."""
    clip = BreaksClip(path)
    start = video_delay if container in _CLOCK_OF_THE_PICTURE else min(audio_delay, video_delay)
    sound, picture = audio_delay - start, video_delay - start

    def later(times: tuple[float, ...], by: float) -> tuple[float, ...]:
        return tuple(time + by for time in times)

    return clip._replace(
        black_ends=later(clip.black_ends, picture),
        short_black=(clip.short_black[0] + picture, clip.short_black[1] + picture),
        black_tail=clip.black_tail + picture,
        silence_ends=later(clip.silence_ends, sound),
        silence_tail=clip.silence_tail + sound,
        scene_cuts=later(clip.scene_cuts, picture),
    )


@pytest.fixture(scope="session")
def breaks_clip(tmp_path_factory: pytest.TempPathFactory) -> Callable[..., BreaksClip]:
    """``breaks_clip(container="mkv", output_ts_offset=None, *, audio_delay=0, video_delay=0)``:
    a clip of 22 s (64x36, 25 pictures a second, H.264 and AC-3 stereo) with black pictures,
    silences and cuts at the instants that ``BreaksClip`` gives, in ``mkv``, ``mp4``, ``ts`` or
    ``m2ts``.

    ``output_ts_offset`` shifts the timestamps by that many seconds, as a broadcast capture that
    does not start at 0. ``audio_delay`` and ``video_delay`` make the sound or the picture start
    that many seconds after the other (one of them at most), as a capture whose streams do not
    start together: the instants of the clip are then on the clock of the picture.

    Each clip is made once per test session; a key frame every 2 s. Skips the test when ffmpeg
    is missing.
    """
    folder = tmp_path_factory.mktemp("breaks")
    made: dict[tuple[str, float | None, float, float], BreaksClip] = {}

    def make(
        container: str = "mkv",
        output_ts_offset: float | None = None,
        *,
        audio_delay: float = 0.0,
        video_delay: float = 0.0,
    ) -> BreaksClip:
        executable = _ffmpeg_or_skip()
        assert audio_delay >= 0 and video_delay >= 0 and 0 in (audio_delay, video_delay)
        key = (container, output_ts_offset, audio_delay, video_delay)
        if key not in made:
            out = folder / f"breaks{len(made)}.{container}"
            black = _BLACK_WINDOWS
            picture = (
                f"testsrc2=size={CLIP_SIZE[0]}x{CLIP_SIZE[1]}:rate=25:duration=22,"
                f"geq=lum='if({black},0,if(gte(T,19),255-lum(X,Y),lum(X,Y)))'"
                f":cb='if({black},128,cb(X,Y))':cr='if({black},128,cr(X,Y))'"
            )
            sound = f"aevalsrc='sin(2*PI*440*t)*0.5*not({_SILENT_WINDOWS})':s=48000:d=22:c=stereo"
            command = [
                executable, "-hide_banner", "-nostdin", "-v", "error", "-y",
                *(["-itsoffset", str(video_delay)] if video_delay else []),
                "-f", "lavfi", "-i", picture,
                *(["-itsoffset", str(audio_delay)] if audio_delay else []),
                "-f", "lavfi", "-i", sound,
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-g", "50", "-sc_threshold", "0", "-c:a", "ac3", "-b:a", "96k",
            ]  # fmt: skip
            if not (audio_delay or video_delay):
                # (the stream that starts late would be cut short: the end of the other one
                # would then be the end of the clip, and the tail of the silence too short)
                command.append("-shortest")
            if output_ts_offset is not None:
                command += ["-output_ts_offset", str(output_ts_offset)]
            _run_unwatched([*command, *_CLIP_MUXERS[container], str(out)])
            made[key] = _breaks_clip_at(out, container, audio_delay, video_delay)
        return made[key]

    return make


class RebuiltClip(NamedTuple):
    """A clip made by ``rebuilt_clip`` and what is in it, in seconds from its start.

    ffmpeg rebuilds its filter graph at ``change_s``, where the picture changes size or the sound
    changes layout. The black picture and the silence of 8 to 12 s go across the change (one each,
    ``black_ends`` and ``silence_ends`` have their end once). A detector sees these instants within
    a picture or two: the tests allow 0.1 s.
    """

    path: Path
    duration_s: float = 20.0
    change_s: float = 10.0
    #: Where the pictures come back after a black picture (at 2-3 s, 8-12 s and 14-15 s).
    black_ends: tuple[float, ...] = (3.0, 12.0, 15.0)
    #: Where the sound comes back after a silence (at 2-4 s, 8-12 s and 16-18 s).
    silence_ends: tuple[float, ...] = (4.0, 12.0, 18.0)
    #: Where a black picture and a silence end together (the 2-3 s and 8-12 s ones).
    both_ends: tuple[float, ...] = (3.0, 12.0)
    #: The cuts of the picture (the edges of the blacks, but for the change itself, which no
    #: detector can compare: there is no picture of the same size before it).
    scene_cuts: tuple[float, ...] = (2.0, 3.0, 8.0, 12.0, 14.0, 15.0)


#: Pictures black and sound silent (``T`` and ``t`` in seconds of the half), in the first half
#: and in the second one: the ones at the end of the first (8-10 s) and at the start of the
#: second (0-2 s) are one, which goes across the change.
_REBUILT_HALVES = {
    "first": ("between(T,2,3)+between(T,8,10)", "between(t,2,4)+between(t,8,10)"),
    "second": ("between(T,0,2)+between(T,4,5)", "between(t,0,2)+between(t,6,8)"),
}


@pytest.fixture(scope="session")
def rebuilt_clip(tmp_path_factory: pytest.TempPathFactory) -> Callable[[str], RebuiltClip]:
    """``rebuilt_clip(change)``: a transport stream of 20 s (25 pictures a second, H.264 and AC-3)
    with black pictures, silences and cuts at the instants that ``RebuiltClip`` gives, which
    changes at 10 s: ``"size"`` (the picture goes from 64x36 to 96x54 inside ONE H.264 stream)
    or ``"layout"`` (the sound goes from 5.1 to stereo inside ONE AC-3 stream), the other stream
    staying as it is. What a broadcast does when a programme and its adverts differ. Each clip is
    made once per test session. Skips the test when ffmpeg is missing.
    """
    folder = tmp_path_factory.mktemp("rebuilt")
    made: dict[str, RebuiltClip] = {}

    def run(*arguments: str) -> None:
        executable = _ffmpeg_or_skip()
        command = [executable, "-hide_banner", "-nostdin", "-v", "error", "-y", *arguments]
        _run_unwatched(command)

    def picture(half: str, size: str) -> Path:
        out = folder / f"{half}-{size}.h264"
        if not out.exists():
            black = _REBUILT_HALVES[half][0]
            source = (
                f"testsrc2=size={size}:rate=25:duration=10,geq=lum='if({black},0,lum(X,Y))'"
                f":cb='if({black},128,cb(X,Y))':cr='if({black},128,cr(X,Y))'"
            )
            run(
                "-f", "lavfi", "-i", source, "-c:v", "libx264", "-preset", "ultrafast",
                "-pix_fmt", "yuv420p", "-g", "50", "-sc_threshold", "0", "-f", "h264", str(out),
            )  # fmt: skip
        return out

    def sound(half: str, layout: str) -> Path:
        out = folder / f"{half}-{layout}.ac3"
        if not out.exists():
            silent = _REBUILT_HALVES[half][1]
            source = f"aevalsrc='sin(2*PI*440*t)*0.5*not({silent})':s=48000:d=10:c={layout}"
            run("-f", "lavfi", "-i", source, "-c:a", "ac3", "-b:a", "384k", "-f", "ac3", str(out))
        return out

    def make(change: str) -> RebuiltClip:
        assert change in ("size", "layout")
        if change not in made:
            sizes = ("64x36", "96x54") if change == "size" else ("64x36", "64x36")
            layouts = ("stereo", "stereo") if change == "size" else ("5.1", "stereo")
            streams = {}
            for kind, parts in (
                ("h264", [picture("first", sizes[0]), picture("second", sizes[1])]),
                ("ac3", [sound("first", layouts[0]), sound("second", layouts[1])]),
            ):
                joined = folder / f"{change}.{kind}"
                joined.write_bytes(b"".join(part.read_bytes() for part in parts))
                streams[kind] = joined
            out = folder / f"{change}.ts"
            run(
                "-framerate", "25", "-i", str(streams["h264"]), "-i", str(streams["ac3"]),
                "-map", "0:v", "-map", "1:a", "-c", "copy", "-f", "mpegts", str(out),
            )  # fmt: skip
            made[change] = RebuiltClip(out)
        return made[change]

    return make
