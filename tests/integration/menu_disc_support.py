"""Real discs with a main menu, made from movies of a few seconds: what the tests of what a disc
gives the software players read back.

ffmpeg and ffprobe must be in the PATH, with libx264.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.core.video_format import apply_video_format
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    Button,
    Chapter,
    FrameRate,
    Menu,
    Navigation,
    Project,
    Rect,
    Title,
    TrackSelection,
    VideoFormat,
)

__all__ = ["MenuDisc", "disc_of_one_movie", "disc_of_three_movies", "write_disc"]

FFMPEG = shutil.which("ffmpeg")
#: The sounds of the movies, one pure tone each (Hz), and their languages.
TONES = (440, 880, 660)
LANGUAGES = ("fra", "eng", "deu")


@dataclass(frozen=True)
class MenuDisc:
    """A disc written."""

    folder: Path  # holds BDMV

    @property
    def streams(self) -> Path:
        return self.folder / "BDMV" / "STREAM"


def movie(path: Path, seconds: int, *, sounds: int = 1, rate: str = "24000/1001") -> Path:
    """A movie of ``seconds``: the test pattern of ffmpeg in 640×360, ``sounds`` pure tones."""
    assert FFMPEG is not None
    command = [FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y"]
    command += ["-f", "lavfi", "-i", f"testsrc2=size=640x360:rate={rate}:duration={seconds}"]
    for tone in TONES[:sounds]:
        command += ["-f", "lavfi", "-i"]
        command.append(f"sine=frequency={tone}:sample_rate=48000:duration={seconds}")
    for stream in range(sounds + 1):
        command += ["-map", str(stream)]
    command += ["-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path)]
    subprocess.run(command, check=True, timeout=180)
    return path


def subtitle_file(path: Path, text: str, seconds: int) -> Path:
    """A subtitle file that shows ``text`` from the first second to the last but one."""
    path.write_text(f"1\n00:00:01,000 --> 00:00:{seconds - 1:02d},000\n{text}\n", encoding="utf-8")
    return path


def title_of(name: str, source: Path, sounds: int, chapters: Sequence[int]) -> Title:
    """A title that keeps every sound of its movie; ``chapters`` in seconds."""
    return Title(
        name=name,
        source_path=source,
        media=probe_media(source),
        chapters=[Chapter(time_ms=1000 * second) for second in chapters],
        audio_tracks=[
            TrackSelection(stream_index=1 + number, language=LANGUAGES[number])
            for number in range(sounds)
        ],
    )


def _button(name: str, rect: Rect, *actions: Action) -> Button:
    return Button(id=name, label=name, rect=rect, actions=list(actions))


def _column(menu: Menu, buttons: Sequence[Button]) -> None:
    """Adds ``buttons`` to ``menu``, up and down going from one to the next."""
    for position, button in enumerate(buttons):
        button.navigation = Navigation(
            up=buttons[position - 1].id, down=buttons[(position + 1) % len(buttons)].id
        )
    menu.elements.extend(buttons)


def disc_of_three_movies(root: Path) -> Project:
    """The project of a 1080 disc: « Film » (three sounds, two subtitle tracks, three chapters),
    « Bonus » (two sounds) and « Court » (one sound), and a main menu whose buttons also choose a
    sound and subtitles that are not the first ones (the disc then has copies of the PlayList of
    « Film » that list them first).
    """
    project = Project.new("Lecteurs logiciels")
    project.disc.frame_rate = FPS_23_976
    film = title_of("Film", movie(root / "film.mkv", 8, sounds=3), 3, (0, 3, 6))
    for language, text in (("fra", "En français"), ("eng", "In English")):
        track = subtitle_file_track(subtitle_file(root / f"film.{language}.srt", text, 8))
        track.language = language
        film.subtitle_tracks.append(track)
    bonus = title_of("Bonus", movie(root / "bonus.mkv", 5, sounds=2), 2, (0, 2))
    short = title_of("Court", movie(root / "court.mkv", 4), 1, (0,))
    for title in (film, bonus, short):
        project.add_title(title)

    def play(title: Title) -> Action:
        return Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)

    sound = Action(kind=ActionKind.SET_AUDIO, stream_number=2)
    subtitles = Action(kind=ActionKind.SET_SUBTITLE, stream_number=2)
    choices = [
        ("Lire", (play(film),)),
        ("Anglais", (sound,)),
        ("VOST", (sound, subtitles, play(film))),
        ("Bonus", (play(bonus),)),
        ("Court", (play(short),)),
    ]
    _column(
        project.menus[0],
        [
            _button(name, Rect(160, 240 + 120 * place, 480, 90), *actions)
            for place, (name, actions) in enumerate(choices)
        ],
    )
    return project


def disc_of_one_movie(root: Path, video_format: VideoFormat, rate: FrameRate) -> Project:
    """The project of a disc of ``video_format`` at ``rate``: one movie at that rate, two sounds,
    subtitles, two chapters and a main menu.
    """
    project = Project.new("Lecteurs logiciels")
    apply_video_format(project, video_format)
    project.disc.frame_rate = rate
    label = f"{rate.numerator}/{rate.denominator}"
    source = movie(root / "film.mkv", 4, sounds=2, rate=label)
    film = title_of("Film", source, 2, (0, 2))
    film.subtitle_tracks.append(subtitle_file_track(subtitle_file(root / "film.srt", "Oui", 4)))
    project.add_title(film)
    width, height = video_format.size
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
    project.menus[0].elements.append(
        _button("Lire", Rect(width // 8, height // 3, width // 4, height // 12), play)
    )
    return project


def write_disc(project: Project, folder: Path) -> MenuDisc:
    """Compiles ``project`` in draft into ``folder``, as the interface does."""
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return MenuDisc(folder)
