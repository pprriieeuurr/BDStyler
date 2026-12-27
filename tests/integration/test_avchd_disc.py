"""A DVD (AVCHD) disc made with the real libraries and the real ffmpeg (skipped if missing):
its navigation files, the rates of its clips, its sounds and the pop-up menu clip.

This does NOT prove that a player reads it: no AVCHD disc of BDStyler has been tried on one.
"""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv import avchd
from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import compile_project
from bdstyler.bdmv.video_copy import scan_video
from bdstyler.core.standard_popup import standard_popup
from bdstyler.diagnostics import bdparse, semantics, udfcheck
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.encoders.iso import UdfkitBackend
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.models import (
    Action,
    ActionKind,
    AudioMode,
    Button,
    Chapter,
    DiscType,
    Project,
    Rect,
    Title,
    TrackSelection,
    VideoQuality,
)

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def _listed(option: str) -> str:
    assert FFMPEG is not None
    done = subprocess.run(
        [FFMPEG, "-hide_banner", option], capture_output=True, text=True, timeout=60, check=False
    )
    return done.stdout


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (FFMPEG and FFPROBE and "libx264" in _listed("-encoders")),
        reason="ffmpeg with libx264 required",
    ),
]


def _source(path: Path) -> None:
    """A movie of 4 s with three sounds: AAC, DTS and a 96 kHz lossless one."""
    assert FFMPEG is not None
    if " dca " not in _listed("-encoders"):
        pytest.skip("this ffmpeg has no DTS encoder")
    command = [
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24000/1001:duration=4",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=4",
        "-f", "lavfi", "-i", "sine=frequency=550:sample_rate=48000:duration=4",
        "-f", "lavfi", "-i", "sine=frequency=660:sample_rate=96000:duration=4",
        "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:a",
        "-c:v", "libx264", "-preset", "ultrafast",
        "-c:a:0", "aac",
        "-c:a:1", "dca", "-strict", "-2", "-ac:a:1", "2", "-b:a:1", "768k",
        "-c:a:2", "flac", "-ac:a:2", "2",
        str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)


@pytest.fixture(scope="module")
def disc(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication):
    """(plan, folder, image) of a DVD-5 disc with a movie, a main menu and a pop-up menu."""
    root = tmp_path_factory.mktemp("avchd")
    _source(root / "film.mkv")
    project = Project.new("AVCHD")
    project.disc.disc_type = DiscType.DVD5
    project.disc.volume_label = "AVCHD"
    media = probe_media(root / "film.mkv")
    tracks = [
        TrackSelection(stream_index=stream.index, language="fra", audio_mode=mode)
        for stream, mode in zip(
            media.audio, (AudioMode.AUTO, AudioMode.KEEP, AudioMode.KEEP), strict=True
        )
    ]
    film = Title(
        name="Film",
        source_path=root / "film.mkv",
        media=media,
        chapters=[Chapter(time_ms=0), Chapter(time_ms=2000)],
        audio_tracks=tracks,
    )
    project.add_title(film)
    project.menus[0].elements.append(_play_button(film))
    film.popup = standard_popup(project, film)
    plan = compile_project(project)
    assets = root / "assets"
    render_menu_assets(project, plan, assets)
    folder = root / "disc"
    BdmvkitWriter().write(plan, assets, folder, options=WriteOptions(draft=True))
    image = UdfkitBackend().build(folder, plan.volume_label, root / "disc.iso")
    return plan, folder, image.path


def _play_button(title: Title) -> Button:
    return Button(
        id="play",
        label="Lire",
        rect=Rect(160, 300, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
    )


def _navigation_files(folder: Path) -> list[Path]:
    bdmv = folder / "BDMV"
    found = []
    for copy in (bdmv, bdmv / "BACKUP"):
        found += [copy / "index.bdmv", copy / "MovieObject.bdmv"]
        found += sorted((copy / "PLAYLIST").glob("*.mpls"))
        found += sorted((copy / "CLIPINF").glob("*.clpi"))
    return found


def test_the_plan_says_what_a_dvd_changes(disc) -> None:
    plan, _, _ = disc
    codes = {warning.code for warning in plan.warnings}
    assert {
        "disc.avchd_experimental",
        "title.audio_not_kept",
        "title.audio_resampled",
    } <= codes
    assert [(a.codec, a.sample_rate) for a in plan.titles[0].audio] == [
        ("ac3", 48_000),
        ("ac3", 48_000),
        ("lpcm", 48_000),
    ]


def test_every_navigation_file_has_the_version_of_avchd(disc) -> None:
    _, folder, _ = disc
    files = _navigation_files(folder)
    assert len(files) >= 10
    assert {path.read_bytes()[4:8] for path in files} == {b"0100"}


def test_the_index_carries_the_avchd_extension(disc) -> None:
    _, folder, _ = disc
    for copy in (folder / "BDMV", folder / "BDMV" / "BACKUP"):
        data = (copy / "index.bdmv").read_bytes()
        start = struct.unpack_from(">I", data, 12)[0]
        assert data[start:] == avchd.index_extension(1)


def test_only_the_folders_of_the_format_stay(disc) -> None:
    _, folder, _ = disc
    bdmv = folder / "BDMV"
    assert not any((bdmv / name).exists() for name in ("BDJO", "JAR", "META"))
    assert (bdmv / "AUXDATA").is_dir() and (folder / "CERTIFICATE" / "BACKUP").is_dir()


def test_no_picture_peaks_above_the_rate_of_a_dvd(disc) -> None:
    """The movie and the menu: their streams announce at most 16 Mbit/s and 14 Mbit of buffer."""
    _, folder, _ = disc
    videos = 0
    for clip in sorted((folder / "BDMV" / "STREAM").glob("*.m2ts")):
        sps = scan_video(clip).sps
        if sps is None:  # the clip of the pop-up menu has no picture
            continue
        videos += 1
        assert sps.nal_hrd is not None
        assert max(sps.nal_hrd.bit_rates) <= 16_000_000, clip.name
        assert max(sps.nal_hrd.cpb_sizes) <= 14_000_000, clip.name
    assert videos >= 2  # the movie and the menu


def test_the_sounds_on_the_disc(disc) -> None:
    _, folder, _ = disc
    assert FFPROBE is not None
    done = subprocess.run(
        [
            FFPROBE, "-v", "error", "-select_streams", "a",
            "-show_entries", "stream=codec_name,sample_rate", "-of", "json",
            str(folder / "BDMV" / "STREAM" / "00001.m2ts"),
        ],
        capture_output=True, text=True, timeout=60, check=True,
    )  # fmt: skip
    found = [(s["codec_name"], s["sample_rate"]) for s in json.loads(done.stdout)["streams"]]
    assert found == [("ac3", "48000"), ("ac3", "48000"), ("pcm_bluray", "48000")]


def test_the_pop_up_clip_arrives_slowly_enough(disc) -> None:
    _, folder, _ = disc
    playlist = bdparse.parse_mpls((folder / "BDMV" / "PLAYLIST" / "00001.mpls").read_bytes())
    (path,) = playlist["subpaths"]
    clip = path["items"][0]["clip"]
    data = (folder / "BDMV" / "STREAM" / f"{clip}.m2ts").read_bytes()
    first, last = (
        int.from_bytes(data[at : at + 4], "big") & 0x3FFFFFFF for at in (0, len(data) - 192)
    )
    rate = (len(data) - 192) * 8 / ((last - first) % (1 << 30) / 27_000_000)
    assert rate <= avchd.AVCHD_TS_BPS


def test_the_disc_does_what_the_plan_asks_and_its_image_is_udf_2_50(disc) -> None:
    plan, folder, image = disc
    checks = semantics.check_disc(expectations_from_plan(plan), bdparse.read_disc(folder))
    assert semantics.failures(checks) == []
    report = udfcheck.check_image(image)
    assert report.ok, report.problems
    assert report.revision == 0x0250


def test_the_rates_of_the_fitted_video_are_those_of_a_dvd() -> None:
    """A two-hour movie fitted to a DVD-5 takes its room, at no more than 16 Mbit/s."""
    project = Project.new("Ajusté")
    project.disc.disc_type = DiscType.DVD5
    project.disc.video_quality = VideoQuality.FIT
    film = Title(name="Film", source_path=Path("film.mkv"))
    project.add_title(film)
    project.menus[0].elements.append(_play_button(film))
    plan = compile_project(project)
    plan = replace(plan, titles=(replace(plan.titles[0], duration_s=7200.0),))
    (rate,) = BdmvkitWriter().video_rates(plan)
    assert 4_000_000 < rate < 5_200_000
    assert BdmvkitWriter().size_bound(plan) <= 4_700_000_000


@pytest.mark.slow  # a movie of 3 min 05: libbluray lists no shorter title
@pytest.mark.skipif(
    not (FFMPEG and "bluray" in _listed("-protocols").split()), reason="no libbluray in ffmpeg"
)
def test_libbluray_opens_the_movie(tmp_path: Path, qapp: QApplication) -> None:
    assert FFMPEG is not None and FFPROBE is not None
    source = tmp_path / "film.mkv"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=0x203040:size=640x360:rate=24000/1001:duration=185",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=185",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(source),
        ],
        check=True, timeout=120,
    )  # fmt: skip
    project = Project.new("Long")
    project.disc.disc_type = DiscType.DVD5
    film = Title(name="Film", source_path=source)
    project.add_title(film)
    project.menus[0].elements.append(_play_button(film))
    plan = compile_project(project)
    assets = tmp_path / "assets"
    render_menu_assets(project, plan, assets)
    BdmvkitWriter().write(plan, assets, tmp_path / "disc", options=WriteOptions(draft=True))
    image = UdfkitBackend().build(tmp_path / "disc", plan.volume_label, tmp_path / "disc.iso")
    done = subprocess.run(
        [
            FFPROBE, "-v", "info",
            "-show_entries", "stream=codec_name,width,height", "-of", "json",
            f"bluray:{image.path}",
        ],
        capture_output=True, text=True, timeout=180, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    assert "1 usable playlists" in done.stderr
    streams = json.loads(done.stdout)["streams"]
    assert {"codec_name": "h264", "width": 1920, "height": 1080} in streams
    assert any(stream["codec_name"] == "ac3" for stream in streams)
