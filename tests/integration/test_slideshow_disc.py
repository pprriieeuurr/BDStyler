"""A disc with a slideshow of three photos, compiled by the real chain (ffmpeg, bdmvkit, udfkit):
a video of the right length, a chapter mark where each photo is alone on screen, the pictures
there, a clean diagnosis (skipped if the tools are missing).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.slideshow import new_slideshow_title, slideshow_chapters
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import Action, ActionKind, Button, Project, Rect

from ..bdmv.test_slideshow_clip import frames_at, near, pictures, pixel, with_orientation
from .copy_support import has_libx264

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")

FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (has_libx264() and FFPROBE), reason="ffmpeg with libx264 required"),
]


@dataclass(frozen=True)
class Made:
    plan: DiscPlan
    disc: Path
    warnings: tuple[str, ...]


def run(*arguments: str | Path) -> None:
    assert FFMPEG is not None
    command = [FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", *map(str, arguments)]
    subprocess.run(command, check=True, capture_output=True, timeout=300)


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Made:
    """A slideshow of a red photo, a photo stored lying and a half transparent PNG, 3 s each
    with fades, a music and a subtitle file; a menu plays it and its third photo.
    """
    root = tmp_path_factory.mktemp("slideshow-disc")
    red = root / "rouge.jpg"
    run("-f", "lavfi", "-i", "color=c=0xC00000:s=1600x900", "-frames:v", "1", red)
    lying = root / "couchée.jpg"
    run(
        "-f", "lavfi", "-i", "color=c=0x00A000:s=600x900", "-f", "lavfi",
        "-i", "color=c=0x0000C0:s=600x900", "-filter_complex", "hstack", "-frames:v", "1", lying,
    )  # fmt: skip
    lying.write_bytes(with_orientation(lying.read_bytes(), 6))  # shown upright: green on top
    clear = root / "moitié.png"
    run(
        "-f", "lavfi", "-i",
        "color=c=white:s=1280x720,format=rgba,geq=r=255:g=255:b=0:a='if(lt(X,640),255,0)'",
        "-frames:v", "1", clear,
    )  # fmt: skip
    music = root / "air.m4a"
    run("-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-ac", "2", music)
    subtitles = root / "légendes.srt"
    subtitles.write_text("1\n00:00:00,500 --> 00:00:02,000\nLa plage\n", encoding="utf-8")

    project = Project.new("Diaporama")
    title = new_slideshow_title([red, lying, clear], "Vacances", duration_ms=3000)
    assert title.slideshow is not None
    title.slideshow = replace(title.slideshow, music=music)
    title.chapters = slideshow_chapters(title.slideshow)
    title.subtitle_tracks = [subtitle_file_track(subtitles)]
    project.add_title(title)
    main = project.menus[0]
    for k, action in enumerate(
        (
            Action(kind=ActionKind.JUMP_TITLE, title_id=title.id),
            Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=3),
        )
    ):
        main.elements.append(
            Button(id=f"b{k}", label=f"Voir {k}", rect=Rect(160, 500 + 150 * k, 480, 110),
                   actions=[action])
        )  # fmt: skip

    folder = root / "disc"
    job = prepare(
        project,
        CompileSettings(folder, None),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return Made(job.plan, folder, tuple(report.warnings))


def movie(made: Made) -> Path:
    return made.disc / "BDMV" / "STREAM" / "00001.m2ts"


def test_the_disc_is_what_the_plan_says(made: Made) -> None:
    checks = semantics.check_disc(expectations_from_plan(made.plan), bdparse.read_disc(made.disc))
    assert [str(check) for check in semantics.failures(checks)] == []
    assert not (made.disc / "BDMV").parent.joinpath(".bdstyler-work").exists()
    assert sorted(entry.name for entry in made.disc.iterdir()) == ["BDMV", "CERTIFICATE"]


def test_the_video_lasts_as_long_as_the_show(made: Made) -> None:
    assert FFPROBE is not None
    command = [
        FFPROBE, "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=nb_read_frames,pix_fmt,color_range", "-of", "json",
        str(movie(made)),
    ]  # fmt: skip
    done = subprocess.run(command, check=True, capture_output=True, timeout=300)
    [video] = json.loads(done.stdout)["streams"]
    rate = made.plan.frame_rate
    assert int(video["nb_read_frames"]) == frames_at(7000, rate)
    assert video["pix_fmt"] == "yuv420p" and video.get("color_range", "tv") == "tv"


def test_a_chapter_mark_where_each_photo_is_alone(made: Made) -> None:
    playlist = made.disc / "BDMV" / "PLAYLIST" / "00001.mpls"
    marks = [
        mark["time"]
        for mark in bdparse.parse_mpls(playlist.read_bytes())["marks"]
        if mark["type"] == 1
    ]
    seconds = [(time - marks[0]) / 45_000 for time in marks]
    assert seconds == pytest.approx([0.0, 3.0, 5.0], abs=0.05)


def test_the_pictures_at_the_chapters(made: Made) -> None:
    rate = made.plan.frame_rate
    first, second, third = pictures(
        movie(made), [0, frames_at(3000, rate), frames_at(5000, rate)], (1920, 1080)
    )

    def at(picture: bytes, x: int, y: int) -> tuple[int, int, int]:
        return pixel(picture, x, y, 1920)

    assert near(at(first, 200, 200), (192, 0, 0))
    assert near(at(second, 960, 200), (0, 160, 0))  # turned as the camera held it
    assert near(at(second, 960, 880), (0, 0, 192))
    assert near(at(second, 100, 540), (0, 0, 0))
    assert near(at(third, 480, 540), (255, 255, 0))
    assert near(at(third, 1440, 540), (0, 0, 0))  # what is transparent is black


def test_the_sound_is_there_and_fades_out(made: Made) -> None:
    assert FFMPEG is not None

    def level(start: float) -> float:
        command = [
            FFMPEG, "-hide_banner", "-nostdin", "-ss", f"{start}", "-t", "0.3",
            "-i", str(movie(made)), "-map", "0:a:0", "-af", "volumedetect", "-f", "null", "-",
        ]  # fmt: skip
        done = subprocess.run(command, check=True, capture_output=True, text=True, timeout=300)
        [line] = [line for line in done.stderr.splitlines() if "mean_volume" in line]
        return float(line.split("mean_volume:")[1].split()[0])

    assert level(3.0) > -30
    assert level(6.7) < level(3.0) - 10
    assert any("expérimentale" in warning for warning in made.warnings)
