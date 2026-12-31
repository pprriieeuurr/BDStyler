"""A film whose file carries a title of more than 255 bytes, compiled in draft with the real
ffmpeg, ffprobe and bdmvkit (skipped if missing).

ffmpeg takes the title of the source for the name of the service in the table that describes a
clip (SDT), and refuses to write a clip whose name is longer ("Too long service or provider name"):
no disc could be made of such a file, neither by copying its video nor by encoding it, nor with it
behind a menu. Each clip therefore gets a name of its own.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.media_import import menu_video
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    Background,
    BackgroundKind,
    Button,
    EncodingMode,
    Menu,
    Project,
    Rect,
    Title,
)

from .copy_support import bluray_options, encode, framemd5, has_libx264

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")

FFPROBE = shutil.which("ffprobe")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (has_libx264() and FFPROBE), reason="ffmpeg with libx264 required"),
]

#: The title of the file: 300 characters, and more than the 255 bytes a name of a service holds.
LONG_TITLE = "Les vacances d'été, " * 15

#: The menus, both with the film behind them (4 s): one that plays it again, for a clip longer
#: than the film (ffmpeg writes a file of one play first, then the clip from it), and one that reads
#: it as it is.
MENUS = {"Boucle": 6.0, "Direct": 3.0}


@dataclass(frozen=True)
class Made:
    film: Path
    streams: Path  # BDMV/STREAM of the disc


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Made:
    """A disc of the film twice, its video copied then encoded, and two menus over it."""
    root = tmp_path_factory.mktemp("long-title")
    options = [*bluray_options(fast=True), "-metadata", f"title={LONG_TITLE}"]
    film = encode(root / "film.mkv", options, frames=96, muxer="matroska")

    project = Project.new("Titre long")
    project.disc.frame_rate = FPS_23_976
    titles = [
        Title(name=name, source_path=film, media=probe_media(film), encoding=encoding)
        for name, encoding in (
            ("Copié", EncodingMode.REMUX),
            ("Encodé", EncodingMode.TRANSCODE),
        )
    ]
    for title in titles:
        project.add_title(title)

    main = project.menus[0]
    main.name, second_name = MENUS
    second = Menu(name=second_name, resolution=main.resolution)
    project.add_menu(second)
    for menu, other in ((main, second), (second, main)):
        menu.background = Background(
            kind=BackgroundKind.VIDEO,
            video_path=film,
            video_duration_ms=menu_video(film),
        )
        menu.clip_duration_ms = round(MENUS[menu.name] * 1000)
        jump = Action(kind=ActionKind.JUMP_MENU, menu_id=other.id)
        menu.elements.append(
            Button(id=f"to-{other.name}", label=other.name, rect=Rect(1300, 500, 480, 110),
                   actions=[jump])
        )  # fmt: skip
    for k, title in enumerate(titles):
        play = Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
        main.elements.append(
            Button(id=f"play-{k}", label=title.name, rect=Rect(160, 500 + 150 * k, 480, 110),
                   actions=[play])
        )  # fmt: skip

    folder = root / "disc"
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return Made(film, folder / "BDMV" / "STREAM")


def _service_names(clip: Path) -> list[str]:
    """The name of the service of each program of ``clip``, as ffprobe reads its SDT."""
    assert FFPROBE is not None
    command = [FFPROBE, "-v", "error", "-show_programs", "-of", "json", str(clip)]
    done = subprocess.run(command, capture_output=True, check=True, timeout=120)
    return [program["tags"]["service_name"] for program in json.loads(done.stdout)["programs"]]


def test_the_title_of_the_file_is_longer_than_a_name_of_service() -> None:
    assert len(LONG_TITLE) == 300 and len(LONG_TITLE.encode()) > 255


def test_each_clip_has_a_name_of_its_own(made: Made) -> None:
    clips = sorted(made.streams.glob("*.m2ts"))
    assert [clip.name for clip in clips] == [f"{number:05d}.m2ts" for number in (1, 2, 3, 4)]
    assert [_service_names(clip) for clip in clips] == [["BDStyler"]] * 4


def test_the_video_of_the_film_is_copied(made: Made) -> None:
    """Copied, not encoded after a copy that failed: the pictures of the clip are those of the
    file, and those of the title that is encoded are not."""
    assert framemd5(made.streams / "00001.m2ts") == framemd5(made.film)
    assert framemd5(made.streams / "00002.m2ts") != framemd5(made.film)
