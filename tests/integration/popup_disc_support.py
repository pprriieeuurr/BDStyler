"""Real discs with pop-up menus (``Title.popup``, EXPERIMENTAL), made from movies of a few seconds:
what the tests that read such a disc back (``test_popup_disc.py``) and those that play it with
libbluray (``test_popup_libbluray.py``) share.

ffmpeg and ffprobe must be in the PATH, with libx264.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any

from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan, MenuPlan
from bdstyler.bdmv.popup_stream import Segment
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.core.video_format import apply_video_format
from bdstyler.diagnostics import bdparse
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    Button,
    Chapter,
    Deinterlace,
    EncodingMode,
    FrameRate,
    Menu,
    Navigation,
    Project,
    Rect,
    ShapeElement,
    Title,
    TrackSelection,
    VideoFormat,
)

from ..bdmv.popup_support import packets_of, pes_of
from .copy_support import bluray_source, has_libx264
from .interlace_support import disc_of, project_of

__all__ = [
    "GRAPHICS_PID",
    "SOUND_PID",
    "TEXT_PID",
    "PopupDisc",
    "disc_of_one_movie",
    "disc_of_three_movies",
    "has_libx264",
    "write_disc",
    "write_disc_of_a_copied_movie",
]

FFMPEG = shutil.which("ffmpeg")
#: The sounds of the movies, one pure tone each (Hz), and their languages.
TONES = (440, 880, 660)
LANGUAGES = ("fra", "eng", "deu")
#: The PIDs of a clip: its first sound, its first subtitles, the graphics of a menu.
SOUND_PID, TEXT_PID, GRAPHICS_PID = 0x1100, 0x1200, 0x1400


@dataclass(frozen=True)
class PopupDisc:
    """A disc written, with what asked for it."""

    project: Project
    plan: DiscPlan
    folder: Path  # holds BDMV

    @property
    def streams(self) -> Path:
        return self.folder / "BDMV" / "STREAM"

    @cached_property
    def playlists(self) -> dict[int, dict[str, Any]]:
        """The PlayLists of the disc, by their numbers."""
        folder = self.folder / "BDMV" / "PLAYLIST"
        return {
            int(path.stem): bdparse.parse_mpls(path.read_bytes())
            for path in sorted(folder.iterdir())
        }

    def movie_clip(self, playlist: int) -> str:
        """The clip that a PlayList plays: that of a movie, or of a menu of the disc."""
        (item,) = self.playlists[playlist]["items"]
        clip: str = item["clip"]
        return clip

    def menu_clip(self, playlist: int) -> str | None:
        """The clip of the pop-up menu that a PlayList names, if it names one."""
        paths = self.playlists[playlist]["subpaths"]
        clips: list[str] = [item["clip"] for path in paths for item in path["items"]]
        assert len(clips) < 2
        return clips[0] if clips else None

    def pids(self, playlist: int, kind: str) -> list[int]:
        """The PIDs of the tracks of ``kind`` ("audio", "pg") that a PlayList lists, in order."""
        (item,) = self.playlists[playlist]["items"]
        return [stream["pid"] for stream in item["streams"] if stream["kind"] == kind]

    def menu_stream(self, playlist: int) -> list[Segment]:
        """The stream of the pop-up menu of a PlayList, from the packets of its clip."""
        clip = self.menu_clip(playlist)
        assert clip is not None
        packets = packets_of((self.streams / f"{clip}.m2ts").read_bytes())
        return [
            Segment(kind=pes.payload[0], payload=pes.payload[3:], pts=pes.pts, dts=pes.dts)
            for pes in pes_of(packets, GRAPHICS_PID)
        ]

    def popup(self, title: int) -> MenuPlan:
        """The plan of the pop-up menu of the title number ``title``."""
        popup = self.plan.titles[title - 1].popup
        assert popup is not None
        return popup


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
    """The project of a 1080 disc:

    * « Film »: three sounds, two subtitle tracks, three chapters, the standard pop-up menu;
    * « Bonus »: two sounds, no subtitles, a pop-up menu made by hand, whose buttons do several
      things at once or go elsewhere, over a panel;
    * « Court »: one sound, no pop-up menu;

    and a main menu whose buttons also choose a sound and subtitles that are not the first ones:
    the disc then has copies of the PlayList of « Film » that list them first.
    """
    project = Project.new("Menus pop-up")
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

    def chapter(title: Title, number: int) -> Action:
        return Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=number)

    def sound(number: int) -> Action:
        return Action(kind=ActionKind.SET_AUDIO, stream_number=number)

    def subtitles(number: int | None) -> Action:
        return Action(kind=ActionKind.SET_SUBTITLE, stream_number=number)

    main = project.menus[0]
    choices = [
        ("Lire", (play(film),)),
        ("Anglais", (sound(2),)),
        ("VOST", (sound(2), subtitles(2), play(film))),
        ("Bonus", (play(bonus),)),
        ("Court", (play(short),)),
    ]
    _column(
        main,
        [
            _button(name, Rect(160, 240 + 120 * place, 480, 90), *actions)
            for place, (name, actions) in enumerate(choices)
        ],
    )
    film.popup = standard_popup(project, film)
    menu = Menu(name="À la main")
    menu.elements.append(ShapeElement(rect=Rect(200, 700, 1500, 300), fill="#102030C0"))
    choices = [
        ("Anglais, scène 2", (sound(2), chapter(bonus, 2))),
        ("Film, scène 3", (chapter(film, 3),)),
        ("Anglais, menu", (sound(2), Action(kind=ActionKind.JUMP_MENU))),
        ("Rien", ()),
    ]
    _column(
        menu,
        [
            _button(name, Rect(240 + 360 * place, 800, 340, 80), *actions)
            for place, (name, actions) in enumerate(choices)
        ],
    )
    hidden = _button("Caché", Rect(240, 720, 200, 60), play(short))
    hidden.visible = False
    menu.elements.append(hidden)
    bonus.popup = menu
    return project


def disc_of_one_movie(root: Path, video_format: VideoFormat, rate: FrameRate) -> Project:
    """The project of a disc of ``video_format`` at ``rate``: one movie at that rate, two sounds,
    subtitles, two chapters, a main menu and the standard pop-up menu.
    """
    project = Project.new("Menu pop-up")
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
    film.popup = standard_popup(project, film)
    return project


def write_disc_of_a_copied_movie(root: Path) -> PopupDisc:
    """A 1080 disc that holds one movie and nothing else: no main menu, the movie starts by itself,
    its video copied as it is, without sound nor subtitles to choose. Its pop-up menu has two
    buttons, "Scène 2" and "Fermer", so that the movie has a single PlayList.
    """
    source = bluray_source(root / "film.mkv")
    project = project_of(
        {"Film": (source, Deinterlace.AUTO)}, FPS_23_976, encoding=EncodingMode.REMUX
    )
    (film,) = project.titles
    film.chapters = [Chapter(time_ms=0), Chapter(time_ms=2000)]
    scene = Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)
    film.popup = Menu(name="Scènes")
    _column(
        film.popup,
        [
            _button("Scène 2", Rect(160, 860, 480, 80), scene),
            _button("Fermer", Rect(160, 950, 480, 80)),
        ],
    )
    plan = disc_of(project)
    assets = root / "assets"
    render_menu_assets(project, plan, assets)
    folder = root / "disc"
    BdmvkitWriter().write(plan, assets, folder, options=WriteOptions(draft=True))
    return PopupDisc(project, plan, folder)


def write_disc(project: Project, folder: Path) -> PopupDisc:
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
    return PopupDisc(project, job.plan, folder)
