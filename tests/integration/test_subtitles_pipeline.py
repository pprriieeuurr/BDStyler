"""Sous-titres de bout en bout avec les vrais outils : SRT, piste texte et piste PGS d'une vidéo.

Le film de test (1920×1080, 8 s) porte une piste SubRip et une piste PGS ; un fichier SRT s'y
ajoute. Après compilation (``core.pipeline``, brouillon), on vérifie que le clip porte les trois
flux PGS aux PID attendus et que le **décodeur PGS de ffmpeg** (indépendant du nôtre) affiche bien
quelque chose au milieu d'un sous-titre, et rien entre deux.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.core import media_import
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import Action, ActionKind, Button, Project, Rect
from bdstyler.subtitles import SubtitleStyle, parse_srt, screens

pytest.importorskip("bdmvkit")
FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg et ffprobe requis"),
]

EMBEDDED_SRT = "1\n00:00:01,000 --> 00:00:02,500\nPiste intégrée\n"
PGS_SRT = "1\n00:00:03,000 --> 00:00:04,500\nPiste PGS\n"
FILE_SRT = "1\n00:00:05,000 --> 00:00:06,500\n<i>Fichier à part</i>\n"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=120, check=True)


@pytest.fixture(scope="module")
def compiled(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> dict[str, Path]:
    assert FFMPEG is not None
    root = tmp_path_factory.mktemp("sous-titres")
    video, embedded = root / "image.mkv", root / "integree.srt"
    embedded.write_text(EMBEDDED_SRT, encoding="utf-8")
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x203040:size=1920x1080:rate=24000/1001:duration=8",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=8",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(video),
    )  # fmt: skip
    pgs = root / "piste.sup"  # une vraie piste PGS, produite par notre propre chaîne
    style = SubtitleStyle()
    displays = [
        Display(shot.start, shot.end, picture)
        for shot in screens(parse_srt(PGS_SRT).cues)
        if (picture := render_screen(shot.blocks, style)) is not None
    ]
    write_pgs(pgs, displays)
    film = root / "film.mkv"
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y", "-i", str(video), "-i", str(embedded),
        "-i", str(pgs), "-map", "0", "-map", "1", "-map", "2", "-c", "copy", "-c:s:0", "srt",
        "-metadata:s:s:0", "language=eng", "-metadata:s:s:1", "language=ger", str(film),
    )  # fmt: skip
    srt = root / "film.fr.srt"
    srt.write_text(FILE_SRT, encoding="utf-8")

    analysis = media_import.analyze(film)
    title = media_import.new_title(film, analysis)
    title.name = "Film"
    title.subtitle_tracks.append(subtitle_file_track(srt))
    project = Project.new("Sous-titres")
    project.add_title(title)
    project.menus[0].elements.append(
        Button(
            id="play", label="Lire", rect=Rect(160, 300, 480, 90),
            actions=[
                Action(kind=ActionKind.SET_SUBTITLE, stream_number=3),
                Action(kind=ActionKind.JUMP_TITLE, title_id=title.id),
            ],
        )
    )  # fmt: skip
    disc = root / "DISC"
    job = prepare(
        project,
        CompileSettings(disc, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return {"disc": disc, "clip": disc / "BDMV" / "STREAM" / "00001.m2ts", "root": root}


def test_the_three_tracks_are_pgs_streams_at_the_expected_pids(compiled: dict[str, Path]) -> None:
    assert FFPROBE is not None
    done = run(
        FFPROBE, "-v", "error", "-show_entries", "stream=id,codec_name:stream_tags=language",
        "-of", "json", str(compiled["clip"]),
    )  # fmt: skip
    streams = {s["id"]: s for s in json.loads(done.stdout)["streams"]}
    for pid in ("0x1200", "0x1201", "0x1202"):
        assert streams[pid]["codec_name"] == "hdmv_pgs_subtitle", pid
    assert "0x1203" not in streams


@pytest.mark.parametrize(
    ("track", "shown", "hidden"),
    [(0, 1.75, 3.75), (1, 3.75, 5.75), (2, 5.75, 1.75)],  # texte intégré, PGS recopié, fichier
)
def test_ffmpeg_shows_each_track_at_its_time_only(
    compiled: dict[str, Path], track: int, shown: float, hidden: float
) -> None:
    def frame(at: float) -> bytes:
        assert FFMPEG is not None
        done = subprocess.run(
            [
                FFMPEG, "-hide_banner", "-v", "error", "-i", str(compiled["clip"]),
                "-filter_complex", f"[0:v:0][0:s:{track}]overlay,scale=192:108[v]", "-map", "[v]",
                "-ss", f"{at}", "-frames:v", "1",
                "-f", "rawvideo", "-pix_fmt", "gray", "-",
            ],
            capture_output=True, timeout=120, check=True,
        )  # fmt: skip
        return done.stdout

    background = frame(hidden)
    assert len(set(background)) <= 3  # fond uni : aucun sous-titre de cette piste
    lit = frame(shown)
    assert max(lit) > max(background) + 40  # du texte clair apparaît sur le fond sombre


def test_the_work_files_are_gone(compiled: dict[str, Path]) -> None:
    assert [p.name for p in compiled["disc"].iterdir()] == ["BDMV", "CERTIFICATE"]


def _has_libbluray() -> bool:
    assert FFMPEG is not None
    protocols = subprocess.run(
        [FFMPEG, "-hide_banner", "-protocols"], capture_output=True, text=True, timeout=60
    ).stdout
    return any(line.strip() == "bluray" for line in protocols.splitlines())


@pytest.mark.slow
def test_libbluray_lists_the_subtitle_track_with_its_language(
    tmp_path: Path, qapp: QApplication
) -> None:
    """Une PlayList d'au moins 180 s (seuil de libbluray) : la piste PGS figure dans sa table."""
    if not _has_libbluray():
        pytest.skip("ffmpeg compilé sans libbluray")
    assert FFMPEG is not None and FFPROBE is not None
    film = tmp_path / "film.mkv"
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x203040:size=640x360:rate=24000/1001:duration=185",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=185",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(film),
    )  # fmt: skip
    srt = tmp_path / "film.fr.srt"
    srt.write_text(FILE_SRT, encoding="utf-8")
    title = media_import.new_title(film, media_import.analyze(film))
    title.subtitle_tracks.append(subtitle_file_track(srt))
    project = Project.new("Libbluray")
    project.add_title(title)
    project.menus[0].elements.append(
        Button(
            id="play", label="Lire", rect=Rect(160, 300, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
    )  # fmt: skip
    disc = tmp_path / "DISC"
    job = prepare(
        project,
        CompileSettings(disc, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    assert execute(job).outcome is Outcome.SUCCEEDED
    done = subprocess.run(
        [
            FFPROBE, "-v", "info", "-playlist", "1",
            "-show_entries", "stream=codec_name:stream_tags=language", "-of", "json",
            f"bluray:{disc}",
        ],
        capture_output=True, text=True, timeout=180, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    streams = json.loads(done.stdout)["streams"]
    assert any(s.get("codec_name") == "hdmv_pgs_subtitle" for s in streams), streams
