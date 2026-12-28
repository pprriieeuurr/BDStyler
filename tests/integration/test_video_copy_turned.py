"""A 1920×1080 video at 23.976 that a copy takes, but whose file says to turn it (the display
matrix of an MP4, as a phone held upright or upside down writes it): a real disc compiled as the
interface does it. A copy would put the pictures on the disc as they are stored, lying on their
side or upside down, so none is made: the title is encoded, which turns them; a forced copy of it
stops the compilation.

The video is dark gray with a white block in its top left corner, so that where the block is on the
disc tells which way up its pictures are. The same video, not turned, is copied as it is: the
disc takes it, and only the rotation keeps the others from being copied. (What the writer asks of
ffmpeg is checked in ``tests/bdmv/test_copy_turned.py``.)

ffmpeg and ffprobe must be in the PATH, with libx264.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.encoders.ffprobe import probe_media, probe_rotation
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    Button,
    Chapter,
    EncodingMode,
    Navigation,
    Project,
    Rect,
    Title,
    TrackSelection,
)

from .copy_support import FFMPEG, framemd5, has_libx264, video_options

pytest.importorskip("bdmvkit")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.usefixtures("real_tools"),
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]


@dataclass(frozen=True)
class Compiled:
    """A disc compiled, what the compilation said and its progress messages."""

    plan: DiscPlan
    streams: Path
    warnings: tuple[str, ...]
    messages: tuple[str, ...]


def compiled(project: Project, folder: Path) -> Compiled:
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    messages: list[str] = []
    report = execute(job, progress=lambda message, _: messages.append(message))
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return Compiled(job.plan, folder / "BDMV" / "STREAM", report.warnings, tuple(messages))


def project_of_titles(*titles: Title) -> Project:
    """A 1080 disc at 23.976 of these titles, each with a button in the main menu."""
    project = Project.new("Caméra")
    project.disc.frame_rate = FPS_23_976
    for title in titles:
        project.add_title(title)
    buttons = [
        Button(
            id=f"play-{number}",
            label=title.name,
            rect=Rect(160, 240 + 120 * number, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
        for number, title in enumerate(titles)
    ]
    for position, button in enumerate(buttons):
        button.navigation = Navigation(
            up=buttons[position - 1].id, down=buttons[(position + 1) % len(buttons)].id
        )
    project.menus[0].elements.extend(buttons)
    return project


def title_of(name: str, source: Path) -> Title:
    """A title of the movie with its sound, one chapter at its start."""
    return Title(
        name=name,
        source_path=source,
        media=probe_media(source),
        chapters=[Chapter(time_ms=0)],
        audio_tracks=[TrackSelection(stream_index=1, language="fra")],
    )


def forced(title: Title) -> Title:
    title.encoding, title.copy_unchecked = EncodingMode.REMUX, True
    return title


@dataclass(frozen=True)
class Turn:
    """A file that asks its players to turn its pictures."""

    name: str  # of its title on the disc
    rotation: int  # given to ffmpeg (-display_rotation): degrees against the clock
    probed: int  # what the analysis of the file reads
    white: tuple[int, int]  # a pixel of the block in the 1920×1080 picture of the disc
    dark: tuple[int, int]  # a pixel of the picture opposite to the block
    barred: bool  # the picture stands between two black bars


#: A quarter turn against the clock, a quarter turn with it, and a half turn.
TURNS = (
    Turn("Left", 90, 90, white=(700, 1000), dark=(700, 100), barred=True),
    Turn("Right", -90, -90, white=(1200, 100), dark=(1200, 1000), barred=True),
    Turn("Down", 180, -180, white=(1600, 1000), dark=(300, 100), barred=False),
)


def marked_video(path: Path) -> Path:
    """Four seconds as a copy takes them (bdmvkit's x264 settings of a Blu-ray disc): dark gray,
    a white block in the top left corner, an AC-3 sound.
    """
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x202020:size=1920x1080:rate=24000/1001",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
        "-t", "4", "-vf", "drawbox=x=0:y=0:w=640:h=270:color=white:t=fill",
        *video_options((24000, 1001), fast=True), "-c:a", "ac3", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return path


def turned_file(source: Path, rotation: int, path: Path) -> Path:
    """``source`` with its pictures as they are, the file asking players to turn them."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-display_rotation", str(rotation), "-i", str(source), "-c", "copy", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return path


def luma(clip: Path) -> bytes:
    """The first picture of ``clip`` as 1920×1080 bytes of gray, one a pixel."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip), "-map", "0:v:0",
        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-",
    ]  # fmt: skip
    data = subprocess.run(command, check=True, capture_output=True, timeout=300).stdout
    assert len(data) == 1920 * 1080
    return data


def gray(picture: bytes, at: tuple[int, int]) -> int:
    x, y = at
    return picture[y * 1920 + x]


def copy_title(name: str, source: Path) -> Title:
    title = title_of(name, source)
    title.encoding = EncodingMode.REMUX
    return title


@pytest.fixture(scope="module")
def sources(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """The video not turned (``Upright``), and as each of the files asks to turn it."""
    root = tmp_path_factory.mktemp("turned-sources")
    upright = marked_video(root / "upright.mp4")
    found = {"Upright": upright}
    for turn in TURNS:
        found[turn.name] = turned_file(upright, turn.rotation, root / f"{turn.name}.mp4")
    return found


@pytest.fixture(scope="module")
def disc(
    sources: dict[str, Path], tmp_path_factory: pytest.TempPathFactory, qapp: QApplication
) -> Compiled:
    """A disc of the four videos, their copy asked for and not forced."""
    titles = [copy_title(name, source) for name, source in sources.items()]
    return compiled(project_of_titles(*titles), tmp_path_factory.mktemp("turned-disc") / "disc")


def test_the_files_say_to_turn_their_pictures(sources: dict[str, Path]) -> None:
    assert probe_rotation(sources["Upright"], 0) == 0
    for turn in TURNS:
        assert probe_rotation(sources[turn.name], 0) == turn.probed


class TestTheDisc:
    def test_the_video_that_is_not_turned_is_copied_as_it_is(
        self, disc: Compiled, sources: dict[str, Path]
    ) -> None:
        assert disc.plan.titles[0].copy_video
        assert framemd5(disc.streams / "00001.m2ts") == framemd5(sources["Upright"])
        assert not any("« Upright » : copie de la vidéo refusée" in w for w in disc.warnings)

    def test_the_videos_to_be_turned_are_encoded_and_the_compilation_says_why(
        self, disc: Compiled
    ) -> None:
        for turn in TURNS:
            assert (
                f"« {turn.name} » : copie de la vidéo refusée après examen (vidéo tournée de "
                f"{abs(turn.probed)}°, qu'une copie ne redresse pas) ; elle a été ré-encodée."
            ) in disc.warnings
        encoded = {message for message in disc.messages if message.startswith("Encodage du film")}
        assert encoded == {
            f"Encodage du film {number}/4 : {turn.name}" for number, turn in enumerate(TURNS, 2)
        }

    @pytest.mark.parametrize("turn", TURNS, ids=[turn.name for turn in TURNS])
    def test_the_pictures_on_the_disc_are_the_way_up_that_the_file_asks(
        self, disc: Compiled, turn: Turn
    ) -> None:
        number = 2 + TURNS.index(turn)
        picture = luma(disc.streams / f"{number:05d}.m2ts")
        assert gray(picture, turn.white) > 200  # the block, where it goes
        assert gray(picture, turn.dark) < 100  # and not where it was stored
        # a quarter turn stands the picture up between two black bars, a half turn fills it
        assert (gray(picture, (100, 540)) < 8) == turn.barred


def test_a_forced_copy_of_a_video_to_be_turned_stops_the_compilation(
    sources: dict[str, Path], tmp_path: Path, qapp: QApplication
) -> None:
    title = forced(copy_title("Left", sources["Left"]))
    job = prepare(
        project_of_titles(title),
        CompileSettings(tmp_path / "disc", None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.FAILED
    assert (
        "la copie forcée de la vidéo est impossible (vidéo tournée de 90°, qu'une copie ne "
        "redresse pas)"
    ) in report.message
    assert not list((tmp_path / "disc").rglob("*.m2ts"))
