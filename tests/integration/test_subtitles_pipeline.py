"""Subtitles end to end with the real tools: SRT, text track and PGS track of a video.

The test movie (1920×1080, 8 s) carries a SubRip track and a PGS track; an SRT file is added to
it. After compilation (``core.pipeline``, draft), we check that the clip carries the three PGS
streams at the expected PIDs and that **ffmpeg's PGS decoder** (independent of ours) does show
something in the middle of a subtitle, and nothing in between.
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
from bdstyler.bdmv.plan import plan_from_json, plan_to_json
from bdstyler.core import media_import
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.subtitle_look import subtitle_style
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import Action, ActionKind, Button, DiscSettings, Project, Rect
from bdstyler.raster.subtitles import render_screen as render_without_qt
from bdstyler.subtitles import BOX_OPACITY, SubtitleStyle, parse_srt, screens

pytest.importorskip("bdmvkit")
FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required"),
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
    pgs = root / "piste.sup"  # a real PGS track, produced by our own chain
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
    plan = root / "plan.json"
    plan.write_text(plan_to_json(job.plan), encoding="utf-8")
    clip = disc / "BDMV" / "STREAM" / "00001.m2ts"
    return {"disc": disc, "clip": clip, "root": root, "plan": plan}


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
    [(0, 1.75, 3.75), (1, 3.75, 5.75), (2, 5.75, 1.75)],  # embedded text, PGS copied, file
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
    assert len(set(background)) <= 3  # plain background: no subtitle of this track
    lit = frame(shown)
    assert max(lit) > max(background) + 40  # light text appears on the dark background


def test_ffmpeg_decodes_the_box_behind_a_subtitle_as_the_grey_it_should_be(
    tmp_path: Path, bundled_fonts: Path
) -> None:
    """EXPERIMENTAL box (#10): the black at 60 % that the stream gives it is what a decoder
    paints over a white picture, 40 % of white (102), and nothing before or after the cue or
    outside the box. (ffmpeg's decoder is not a player: that one has not been tried.)
    """
    assert FFMPEG is not None
    style = subtitle_style(DiscSettings(subtitle_box=True))
    (shot,) = screens(
        parse_srt(
            "1\n00:00:01,000 --> 00:00:03,000\nBonjour, tout le monde !\nOù êtes-vous ?\n"
        ).cues
    )
    picture = render_without_qt(shot.blocks, style, bundled_fonts)
    assert picture is not None
    sup = tmp_path / "boxed.sup"
    write_pgs(sup, [Display(shot.start, shot.end, picture)])

    def grey(at: float, x: int, y: int) -> int:
        """The grey of the pixel (x, y) of the picture at ``at`` s, a white one under the cue."""
        done = subprocess.run(
            [
                FFMPEG, "-hide_banner", "-v", "error",
                "-f", "lavfi", "-i", "color=c=white:size=1920x1080:rate=25:duration=4",
                "-f", "sup", "-i", str(sup),
                "-filter_complex", f"[0:v][1:s]overlay,crop=4:4:{x}:{y}[v]", "-map", "[v]",
                "-ss", f"{at}", "-frames:v", "1",
                "-f", "rawvideo", "-pix_fmt", "gray", "-",
            ],
            capture_output=True, timeout=120, check=True,
        )  # fmt: skip
        assert len(done.stdout) == 16
        return round(sum(done.stdout) / 16)

    inside = (picture.x + 4, picture.y + picture.height // 2)  # in the box, clear of the letters
    assert abs(grey(2.0, *inside) - round(255 * (1 - BOX_OPACITY / 255))) <= 3
    assert grey(0.5, *inside) == 255  # before the cue
    assert grey(3.5, *inside) == 255  # after it
    assert grey(2.0, 20, 20) == 255  # far from the box


def test_the_independent_judges_find_the_tracks_and_the_settings(
    compiled: dict[str, Path],
) -> None:
    plan = plan_from_json(compiled["plan"].read_text(encoding="utf-8"))
    checks = semantics.check_disc(expectations_from_plan(plan), bdparse.read_disc(compiled["disc"]))
    assert semantics.failures(checks) == []
    texts = [check.text for check in checks]
    assert "title 1: 3 subtitle track(s) in the MPLS (expected 3)" in texts
    assert any(text.endswith("'Lire': subtitle setting 3 (expected 3)") for text in texts)


def test_the_work_files_are_gone(compiled: dict[str, Path]) -> None:
    # sorted: the order of a folder listing depends on the system and its file system
    assert sorted(p.name for p in compiled["disc"].iterdir()) == ["BDMV", "CERTIFICATE"]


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
    """A PlayList of at least 180 s (libbluray's threshold): the PGS track is in its table."""
    if not _has_libbluray():
        pytest.skip("ffmpeg built without libbluray")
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
    checks = semantics.check_disc(expectations_from_plan(job.plan), bdparse.read_disc(disc))
    assert semantics.failures(checks) == []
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
