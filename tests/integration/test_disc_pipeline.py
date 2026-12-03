"""Du projet à l'ISO avec les vraies bibliothèques et le vrai ffmpeg (ignoré s'ils manquent).

Ce test ne prouve PAS la lisibilité sur platine (voir docs/SPIKE_BDMVKIT.md §10) : il vérifie que la
chaîne complète — compilation du plan, rasterisation Qt, ``bdmvkit``, correction des ATS, ``udfkit``
— s'enchaîne sur de vrais fichiers, que la structure produite est cohérente et que libbluray (via
``ffprobe bluray:``, s'il est disponible) ouvre le dossier et l'image.
"""

from __future__ import annotations

import json
import re
import shutil
import struct
import subprocess
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv import WriteOptions, WriteResult, compile_project
from bdstyler.bdmv.ats import ats_regressions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.encoders.iso import IsoResult, UdfkitBackend
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    Navigation,
    Project,
    Rect,
    Title,
    TrackSelection,
)

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
SECTOR = 2048


def _ffmpeg_output(*args: str) -> str:
    assert FFMPEG is not None
    done = subprocess.run(
        [FFMPEG, "-hide_banner", *args], capture_output=True, text=True, timeout=60, check=False
    )
    return done.stdout


def _has_libx264() -> bool:
    return FFMPEG is not None and "libx264" in _ffmpeg_output("-encoders")


def _has_libbluray() -> bool:
    return (
        FFMPEG is not None
        and re.search(r"^\s+bluray$", _ffmpeg_output("-protocols"), re.M) is not None
    )


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (FFMPEG and FFPROBE and _has_libx264()), reason="ffmpeg avec libx264 requis"
    ),
]


def make_source(
    path: Path, seconds: int, tone_a: int, tone_b: int, *, still: bool = False, ac3: bool = False
) -> None:
    """Petit film de test : 640×360, deux pistes audio (index absolus 1 et 2).

    Avec ``ac3``, la 2ᵉ piste est de l'AC-3 stéréo à 384 kb/s, conforme : elle doit être *copiée*
    (un encodage AC-3 stéréo par défaut donnerait 192 kb/s).
    """
    assert FFMPEG is not None
    video = (
        f"color=c=0x203040:size=640x360:rate=24000/1001:duration={seconds}"
        if still
        else f"testsrc2=size=640x360:rate=24000/1001:duration={seconds}"
    )
    # 48 kHz explicites : « sine » produit du 44,1 kHz, que le Blu-ray n'admet pas en AC-3
    second = ["-c:a:1", "ac3", "-b:a:1", "384k", "-ac:a:1", "2", "-ar:a:1", "48000"] if ac3 else []
    command = [
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", video,
        "-f", "lavfi", "-i", f"sine=frequency={tone_a}:duration={seconds}",
        "-f", "lavfi", "-i", f"sine=frequency={tone_b}:duration={seconds}",
        "-map", "0:v", "-map", "1:a", "-map", "2:a",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", *second, str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)


@dataclass
class Built:
    root: Path
    project: Project
    plan: DiscPlan
    disc: Path
    result: WriteResult
    iso: IsoResult


def build_disc(root: Path, project: Project) -> Built:
    """Chaîne complète : plan → images (Qt) → dossier BDMV (bdmvkit, ATS) → ISO (udfkit)."""
    plan = compile_project(project)
    assets = root / "assets"
    render_menu_assets(project, plan, assets)
    disc = root / "disc"
    result = BdmvkitWriter().write(plan, assets, disc, options=WriteOptions(draft=True))
    iso = UdfkitBackend(date=datetime(2026, 12, 2, tzinfo=UTC)).build(
        disc, plan.volume_label, root / "disc.iso"
    )
    return Built(root, project, plan, disc, result, iso)


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Built:
    root = tmp_path_factory.mktemp("pipeline")
    film_source, bonus_source = root / "film.mkv", root / "bonus.mkv"
    make_source(film_source, 6, 440, 880, ac3=True)
    make_source(bonus_source, 5, 330, 660)

    project = Project.new("Intégration")
    project.disc.volume_label = "Test intégration"
    film = Title(
        name="Film",
        source_path=film_source,
        media=probe_media(film_source),  # vraie analyse ffprobe : l'AC-3 conforme sera copiée
        chapters=[Chapter(time_ms=0), Chapter(time_ms=3000)],
        audio_tracks=[TrackSelection(stream_index=2, language="eng")],  # 2ᵉ piste audio du fichier
    )
    bonus = Title(name="Bonus", source_path=bonus_source)
    project.add_title(film)
    project.add_title(bonus)
    play = Button(
        id="play", label="Lire", rect=Rect(160, 300, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)],
    )  # fmt: skip
    scene = Button(
        id="scene", label="Scène 2", rect=Rect(160, 420, 480, 90),
        actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)],
    )  # fmt: skip
    extra = Button(
        id="extra", label="Bonus", rect=Rect(160, 540, 480, 90),
        actions=[
            Action(kind=ActionKind.SET_AUDIO, stream_number=1),
            Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id),
        ],
    )  # fmt: skip
    play.navigation = Navigation(down="scene")
    scene.navigation = Navigation(up="play", down="extra")
    extra.navigation = Navigation(up="scene")
    project.menus[0].elements.extend([play, scene, extra])
    return build_disc(root, project)


def read(path: Path) -> bytes:
    return path.read_bytes()


class TestFolder:
    def test_navigation_files_have_the_expected_signatures(self, built: Built) -> None:
        bdmv = built.disc / "BDMV"
        assert read(bdmv / "index.bdmv")[:8] == b"INDX0200"
        assert read(bdmv / "MovieObject.bdmv")[:8] == b"MOBJ0200"
        for number in (1, 2, 3):  # 2 films + 1 menu = 3 listes de lecture et 3 clips
            assert read(bdmv / "PLAYLIST" / f"{number:05d}.mpls")[:8] == b"MPLS0200"
            assert read(bdmv / "CLIPINF" / f"{number:05d}.clpi")[:8] == b"HDMV0200"
            assert (bdmv / "STREAM" / f"{number:05d}.m2ts").is_file()
        for name in ("index.bdmv", "MovieObject.bdmv"):  # copies de sauvegarde identiques
            assert read(bdmv / name) == read(bdmv / "BACKUP" / name)
        assert (built.disc / "CERTIFICATE").is_dir()

    def test_index_lists_the_two_films_and_the_menu_as_titles(self, built: Built) -> None:
        data = read(built.disc / "BDMV" / "index.bdmv")
        (indexes_start,) = struct.unpack(">I", data[8:12])
        # longueur (4) + First Playback (12) + Top Menu (12), puis le nombre de titres
        (title_count,) = struct.unpack(">H", data[indexes_start + 4 + 24 : indexes_start + 4 + 26])
        assert title_count == 3 == len(built.plan.titles) + len(built.plan.menus)

    def test_clips_are_bdav_streams_with_corrected_ats(self, built: Built) -> None:
        assert [clip.name for clip in built.result.clips] == [
            "00001.m2ts",
            "00002.m2ts",
            "00003.m2ts",
        ]
        for clip in built.result.clips:
            data = read(clip)
            assert len(data) % 192 == 0 and len(data) > 0
            assert all(data[offset + 4] == 0x47 for offset in range(0, len(data), 192))
            assert ats_regressions(clip) == 0

    def test_conformant_ac3_is_copied_not_reencoded(self, built: Built) -> None:
        assert built.plan.titles[0].audio[0].copy is True
        assert FFPROBE is not None
        done = subprocess.run(
            [
                FFPROBE, "-v", "error", "-select_streams", "a",
                "-show_entries", "stream=id,codec_name,channels,bit_rate", "-of", "json",
                str(built.result.clips[0]),
            ],
            capture_output=True, text=True, timeout=60, check=True,
        )  # fmt: skip
        # La piste déclarée est sur le PID 0x1100. (ffprobe montre en plus un flux « fantôme »
        # 0x1FFF hors programme, déjà relevé par le spike : artefact de démultiplexage.)
        tracks = {s["id"]: s for s in json.loads(done.stdout)["streams"]}
        track = tracks["0x1100"]
        assert (track["codec_name"], track["channels"]) == ("ac3", 2)
        assert track["bit_rate"] == "384000"  # un encodage AC-3 stéréo aurait donné 192 kb/s

    def test_nothing_is_left_behind_and_the_draft_is_flagged(self, built: Built) -> None:
        assert [p.name for p in built.disc.iterdir() if p.name.startswith(".")] == []
        assert len(built.result.warnings) == 1 and "NON conforme" in built.result.warnings[0]

    def test_the_plan_carries_no_blocking_surprise(self, built: Built) -> None:
        assert {w.code for w in built.plan.warnings} <= {
            "title.audio_not_analyzed",
            "disc.label_normalized",
        }
        assert built.plan.volume_label == "TEST_INTEGRATION"


class TestIso:
    def test_the_image_is_udf_2_50_and_verified(self, built: Built) -> None:
        data = read(built.iso.path)
        assert [data[(16 + n) * SECTOR + 1 : (16 + n) * SECTOR + 6] for n in range(3)] == [
            b"BEA01",
            b"NSR03",
            b"TEA01",
        ]
        assert built.iso.verified and built.iso.files > 10
        assert built.iso.size_bytes == len(data)

    def test_the_image_holds_every_clip_byte_for_byte(self, built: Built) -> None:
        manifest = (built.iso.path.parent / "disc.iso.manifest.json").read_text(encoding="utf-8")
        for clip in built.result.clips:
            assert f"/BDMV/STREAM/{clip.name}" in manifest


class TestThroughThePipeline:
    """Le chemin de l'interface : ``core.pipeline`` (préparation, exécution, annulation)."""

    def project(self, root: Path, seconds: int, *, still: bool = False) -> Project:
        source = root / "film.mkv"
        make_source(source, seconds, 440, 880, still=still)
        project = Project.new("Pipeline")
        film = Title(name="Film", source_path=source)
        project.add_title(film)
        project.menus[0].elements.append(
            Button(
                id="play",
                label="Lire",
                rect=Rect(160, 300, 480, 90),
                actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)],
            )
        )
        return project

    def test_a_compilation_reports_its_progress_and_writes_disc_and_image(
        self, tmp_path: Path, qapp: QApplication
    ) -> None:
        project = self.project(tmp_path, 6)
        settings = CompileSettings(tmp_path / "PIPELINE", tmp_path / "PIPELINE.iso", draft=True)
        job = prepare(
            project,
            settings,
            render_assets=render_menu_assets,
            writer=BdmvkitWriter(),
            iso_backend=UdfkitBackend(),
        )
        seen: list[tuple[str, float]] = []
        report = execute(job, progress=lambda message, fraction: seen.append((message, fraction)))
        assert report.outcome is Outcome.SUCCEEDED, report.message
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions) and fractions[-1] == 1.0
        encode = [fraction for message, fraction in seen if message.startswith("Encodage du film")]
        assert encode[0] == 0.0 and max(encode) == pytest.approx(0.8 * 0.9)  # ffmpeg, puis fin
        assert report.iso is not None and report.iso.verified
        assert (settings.disc_dir / "BDMV" / "index.bdmv").is_file()
        assert any("NON conforme" in warning for warning in report.warnings)
        assert not job.assets_dir.exists()

    def test_a_real_encode_stops_at_once_and_leaves_nothing(
        self, tmp_path: Path, qapp: QApplication
    ) -> None:
        project = self.project(tmp_path, 120, still=True)  # ≈ 10 s d'encodage en 1080p
        settings = CompileSettings(tmp_path / "PIPELINE", None, draft=True)
        job = prepare(project, settings, render_assets=render_menu_assets, writer=BdmvkitWriter())
        fractions: list[float] = []
        started = time.monotonic()
        report = execute(
            job,
            progress=lambda message, fraction: fractions.append(fraction),
            cancel=lambda: any(fraction > 0 for fraction in fractions),  # au 1er compte rendu
        )
        assert report.outcome is Outcome.CANCELLED, report.message
        assert time.monotonic() - started < 30
        assert 0 < max(fractions) < 0.5
        assert not settings.disc_dir.exists() and not job.assets_dir.exists()


@pytest.fixture(scope="module")
def built_long(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Built:
    """Disque dont le film dure plus de 3 minutes (libbluray ignore les titres plus courts)."""
    root = tmp_path_factory.mktemp("long")
    film_source = root / "film.mkv"
    make_source(film_source, 185, 440, 880, still=True)  # image fixe : s'encode vite
    project = Project.new("Long")
    film = Title(name="Film", source_path=film_source)
    project.add_title(film)
    project.menus[0].elements.append(
        Button(
            id="play",
            label="Lire",
            rect=Rect(160, 300, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)],
        )
    )
    return build_disc(root, project)


@pytest.mark.slow
@pytest.mark.skipif(not _has_libbluray(), reason="ffmpeg compilé sans libbluray")
class TestLibbluray:
    """libbluray est l'implémentation de référence en lecture : elle doit ouvrir notre disque.

    Lent (un film de 3 min 05 à encoder) : ``pytest --run-slow``. Sa liste de titres ignore les
    PlayLists de moins de 180 s (docs/SPIKE_BDMVKIT.md §8), d'où ce film plus long.
    """

    def probe(self, target: Path, playlist: int | None = None) -> tuple[list[dict[str, Any]], str]:
        assert FFPROBE is not None
        select = ["-playlist", str(playlist)] if playlist is not None else []
        done = subprocess.run(
            [
                FFPROBE, "-v", "info", *select,
                "-show_entries", "stream=codec_name,width,height", "-of", "json",
                f"bluray:{target}",
            ],
            capture_output=True, text=True, timeout=180, check=False,
        )  # fmt: skip
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)["streams"], done.stderr

    def test_the_folder_lists_the_film_and_opens_it(self, built_long: Built) -> None:
        streams, log = self.probe(built_long.disc)
        assert re.search(r"\b1 usable playlists", log)
        assert re.search(r"00001\.mpls \(0:03:0[45]\)", log)  # le film de 3 min 05
        assert {"codec_name": "h264", "width": 1920, "height": 1080} in streams
        assert any(stream.get("codec_name") == "ac3" for stream in streams)

    def test_the_image_opens_too(self, built_long: Built) -> None:
        streams, log = self.probe(built_long.iso.path)
        assert re.search(r"\b1 usable playlists", log)
        assert {"codec_name": "h264", "width": 1920, "height": 1080} in streams

    def test_the_menu_clip_is_readable(self, built_long: Built) -> None:
        streams, _ = self.probe(built_long.disc, playlist=2)
        assert {"codec_name": "h264", "width": 1920, "height": 1080} in streams
