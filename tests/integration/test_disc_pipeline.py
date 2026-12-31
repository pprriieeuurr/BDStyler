"""From project to ISO with the real libraries and the real ffmpeg (skipped if they are missing).

This test does NOT prove readability on a player (see docs/SPIKE_BDMVKIT.md §10): it checks that
the complete chain — compilation of the plan, Qt rasterization, ``bdmvkit``, ATS fixing, ``udfkit``
— runs on real files, that the produced structure is consistent, that the independent judges of
``bdstyler.diagnostics`` find on the disc what the plan asks, and that libbluray (via
``ffprobe bluray:``, if available) opens the folder and the image — from folders with awkward
names too.
"""

from __future__ import annotations

import itertools
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from array import array
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from bdstyler import cli, i18n
from bdstyler.bdmv import WriteOptions, WriteResult, bdmvkit_writer, clip_layout, compile_project
from bdstyler.bdmv.ats import ats_regressions, scan_pcr
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.pes_check import pes_stamps
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import diagnosis, media_import
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.project_io import save_project
from bdstyler.core.settings import SettingsStore
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.diagnostics import bdparse, ig_pictures, semantics, udfcheck
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.encoders.iso import IsoResult, UdfkitBackend
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.models import (
    Action,
    ActionKind,
    Background,
    BackgroundKind,
    Button,
    ButtonState,
    Chapter,
    DiscType,
    MenuMusic,
    Navigation,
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
SECTOR = 2048
#: A folder named as people name them: spaces, apostrophes (straight and curly), accents, a
#: ligature, French quotes, and signs that ffmpeg's own syntaxes reserve (filters, lists of
#: files, numbered pictures).
AWKWARD = "Été d'Ève – l’œuvre « n°1 » [100%, a=b; #2 & co]"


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
        not (FFMPEG and FFPROBE and _has_libx264()), reason="ffmpeg with libx264 required"
    ),
]


def make_source(
    path: Path, seconds: int, tone_a: int, tone_b: int, *, still: bool = False, ac3: bool = False
) -> None:
    """Small test movie: 640×360, two audio tracks (absolute indexes 1 and 2).

    With ``ac3``, the 2nd track is compliant stereo AC-3 at 384 kb/s: it must be *copied*
    (a default stereo AC-3 encoding would give 192 kb/s).
    """
    assert FFMPEG is not None
    video = (
        f"color=c=0x203040:size=640x360:rate=24000/1001:duration={seconds}"
        if still
        else f"testsrc2=size=640x360:rate=24000/1001:duration={seconds}"
    )
    # explicit 48 kHz: "sine" produces 44.1 kHz, which Blu-ray does not accept in AC-3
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
    """Complete chain: plan → images (Qt) → BDMV folder (bdmvkit, ATS) → ISO (udfkit)."""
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
        media=probe_media(film_source),  # real ffprobe analysis: the compliant AC-3 will be copied
        chapters=[Chapter(time_ms=0), Chapter(time_ms=3000)],
        audio_tracks=[TrackSelection(stream_index=2, language="eng")],  # 2nd audio track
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
        for number in (1, 2, 3):  # 2 movies + 1 menu = 3 playlists and 3 clips
            assert read(bdmv / "PLAYLIST" / f"{number:05d}.mpls")[:8] == b"MPLS0200"
            assert read(bdmv / "CLIPINF" / f"{number:05d}.clpi")[:8] == b"HDMV0200"
            assert (bdmv / "STREAM" / f"{number:05d}.m2ts").is_file()
        for name in ("index.bdmv", "MovieObject.bdmv"):  # identical backup copies
            assert read(bdmv / name) == read(bdmv / "BACKUP" / name)
        assert (built.disc / "CERTIFICATE").is_dir()

    def test_index_lists_the_two_films_and_the_menu_as_titles(self, built: Built) -> None:
        data = read(built.disc / "BDMV" / "index.bdmv")
        (indexes_start,) = struct.unpack(">I", data[8:12])
        # length (4) + First Playback (12) + Top Menu (12), then the number of titles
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
        # The declared track is on PID 0x1100. (ffprobe also shows a "phantom" stream
        # 0x1FFF outside the program, already noted by the spike: a demultiplexing artifact.)
        tracks = {s["id"]: s for s in json.loads(done.stdout)["streams"]}
        track = tracks["0x1100"]
        assert (track["codec_name"], track["channels"]) == ("ac3", 2)
        assert track["bit_rate"] == "384000"  # a stereo AC-3 encoding would have given 192 kb/s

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


def rgba_picture(path: Path) -> ig_pictures.Picture:
    """A PNG as RGBA bytes (alpha not premultiplied), row after row."""
    image = QImage(str(path)).convertToFormat(QImage.Format.Format_RGBA8888)
    assert not image.isNull(), path
    width, height, stride = image.width(), image.height(), image.bytesPerLine()
    data = bytes(image.constBits())
    rows = (data[row * stride : row * stride + 4 * width] for row in range(height))
    return ig_pictures.Picture(width, height, b"".join(rows))


def judge(plan: DiscPlan, disc: Path, iso: Path | None) -> list[semantics.Check]:
    """The disc read back by ``bdstyler.diagnostics``: no check may fail."""
    checks = semantics.check_disc(expectations_from_plan(plan), bdparse.read_disc(disc))
    assert semantics.failures(checks) == []
    if iso is not None:
        report = udfcheck.check_image(iso)
        assert report.ok, report.problems
        assert report.revision == 0x0250 and report.metadata_partition
    return checks


class TestTheClipsOfTheMovies:
    """Laid out as the clips of a disc, not as ffmpeg leaves them (issue #41,
    :mod:`bdstyler.bdmv.clip_layout`), and read back by the parser of ``bdstyler.diagnostics``."""

    def test_the_clock_has_a_pid_that_the_clip_information_names(self, built: Built) -> None:
        bdmv = built.disc / "BDMV"
        for title in built.plan.titles:
            name = f"{title.number:05d}"
            info = bdparse.read_m2ts(bdmv / "STREAM" / f"{name}.m2ts")
            assert info["pat_crc_ok"] and info["pmt"]["crc_ok"]
            assert info["pmt"]["pcr_pid"] == "0x1001"
            pids = info["pid_packets"]
            assert pids["0x1001"] and pids["0x001F"] and "0x0011" not in pids
            for folder in ("CLIPINF", "BACKUP/CLIPINF"):
                data = read(bdmv / folder / f"{name}.clpi")
                at = int.from_bytes(data[8:12], "big")
                assert int.from_bytes(data[at + 12 : at + 14], "big") == 0x1001
            # the times start at 600 s, as tsMuxeR's
            assert 600 * 90_000 <= info["video_first_pts"] < 601 * 90_000

    def test_each_sound_packet_holds_one_frame(self, built: Built) -> None:
        stamps = [s.pts for s in pes_stamps(built.disc / "BDMV" / "STREAM" / "00001.m2ts", 0x1100)]
        assert len(stamps) > 1
        # 1536 samples at 48 kHz are 32 ms, 2880 ticks of 90 kHz
        assert {b - a for a, b in itertools.pairwise(stamps)} == {2880}

    def test_the_program_map_says_what_the_video_and_the_sounds_are(self, built: Built) -> None:
        info = bdparse.read_m2ts(built.disc / "BDMV" / "STREAM" / "00001.m2ts")
        found = {s["pid"]: s["descriptors"] for s in info["pmt"]["streams"]}
        assert found["0x1011"].endswith("050848444d56ff1b613f")  # 1080p at 23.976
        # AC-3 at 384 kbit/s, stereo, as tsMuxeR describes it: no language, no other descriptor
        assert found["0x1100"] == "050441432d33810408380400"

    def test_a_copy_from_matroska_with_a_long_title_keeps_its_clock_close(
        self, tmp_path: Path
    ) -> None:
        """Copied from Matroska at 23.976 without B-frames, whose times are in milliseconds, a clip
        could get the PCR only every 125 ms with the times that :data:`clip_layout.MUX_OPTIONS`
        asks for, past the 100 ms of a transport stream; and a title past 255 bytes stopped
        ffmpeg, which gave it to the service of the clip."""
        assert FFMPEG is not None
        source, clip = tmp_path / "film.mkv", tmp_path / "film.m2ts"
        ffmpeg = [FFMPEG, "-v", "error", "-y"]
        made = [
            *ffmpeg, "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24000/1001:duration=6",
            "-f", "lavfi", "-i", "sine=duration=6", "-c:v", "libx264", "-preset", "ultrafast",
            "-bf", "0", "-c:a", "ac3", "-metadata", f"title={'A long title ' * 24}", str(source),
        ]  # fmt: skip
        copied = [
            *ffmpeg, "-i", str(source), "-map", "0", "-c", "copy", *clip_layout.MUX_OPTIONS,
            "-f", "mpegts", "-mpegts_m2ts_mode", "1", str(clip),
        ]  # fmt: skip
        for command in (made, copied):
            subprocess.run(command, check=True, capture_output=True, timeout=120)
        _, points = scan_pcr(clip)
        assert len(points) > 1
        # in the 27 MHz units of a PCR: 100 ms at most between two of them
        assert max(b.pcr - a.pcr for a, b in itertools.pairwise(points)) <= 2_700_000


class TestIndependentJudges:
    """The disc and its image read back by ``bdstyler.diagnostics``, which shares no code with
    the writer: what the plan asks, the UDF structures, the button pictures."""

    def test_the_disc_does_what_the_plan_asks_and_its_image_is_udf_2_50(self, built: Built) -> None:
        assert len(judge(built.plan, built.disc, built.iso.path)) >= 70

    def test_the_buttons_shown_are_the_pictures_drawn(self, built: Built) -> None:
        menu = built.plan.menus[0]
        clip = f"{built.plan.menu_title_number(menu.number):05d}.m2ts"
        segments = bdparse.read_m2ts(built.disc / "BDMV" / "STREAM" / clip)["ig_segments"]
        page = bdparse.summarize_ig(segments)["ics"]["pages"][0]
        shown = ig_pictures.pictures(segments, page["palette_id"])
        written = [button for group in page["bogs"] for button in group["buttons"]]
        for button, found in zip(menu.buttons, written, strict=True):
            for state in ButtonState:
                original = rgba_picture(built.root / "assets" / button.images.for_state(state))
                picture = shown[found[state.value]["start"]]
                for background in ((0, 0, 0), (255, 255, 255)):
                    difference = ig_pictures.compare(picture, original, background)
                    # the PNGs already hold the shared palette: only the BT.709 rounding remains
                    assert difference.maximum <= 4, (button.label, state, background, difference)

    def test_the_palette_of_the_buttons_leaves_the_transparent_entry_alone(
        self, built: Built
    ) -> None:
        """Entry 255 of a palette is transparent by definition, and no palette defines it: a
        set-top player drew no button of the menus that did (docs/QUALIFICATION.md §5)."""
        for menu in built.plan.menus:
            clip = f"{built.plan.menu_title_number(menu.number):05d}.m2ts"
            segments = bdparse.read_m2ts(built.disc / "BDMV" / "STREAM" / clip)["ig_segments"]
            (palette,) = bdparse.summarize_ig(segments)["palettes"]
            assert palette["entries"] <= 255 and palette["max_index"] <= 254, menu.name


class TestCommandLine:
    """``bdstyler-cli``: ``inspect`` gives the same verdict as the judges, in JSON; ``compile``
    writes, without the window, a disc they accept."""

    @pytest.fixture(autouse=True)
    def source_language(self) -> Iterator[None]:
        yield
        i18n.install(None)

    @staticmethod
    def run(*args: str | Path) -> int:
        store = SettingsStore(None, environ={})
        store.settings.language = "fr"
        return cli.main([str(arg) for arg in args], settings=store)

    def test_the_folder_does_what_its_project_asks(
        self, built: Built, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        project = tmp_path / "integration.bdstyler"
        save_project(built.project, project)
        assert self.run("inspect", built.disc, "--project", project) == cli.SUCCESS
        result = json.loads(capsys.readouterr().out)
        assert result["problems"] == [] and len(result["checks"]) >= 70
        assert sorted(result["disc"]["streams"]) == ["00001", "00002", "00003"]

    def test_the_image_is_udf_2_50(self, built: Built, capsys: pytest.CaptureFixture[str]) -> None:
        assert self.run("inspect", built.iso.path) == cli.SUCCESS
        result = json.loads(capsys.readouterr().out)
        assert result["problems"] == []
        assert (result["udf"]["revision"], result["udf"]["metadata_partition"]) == ("2.50", True)

    def test_a_disc_compiled_without_the_window_passes_the_judges(
        self, built: Built, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        project = tmp_path / "integration.bdstyler"
        save_project(built.project, project)
        disc, image = tmp_path / "CLI", tmp_path / "CLI.iso"
        assert self.run("compile", project, "--out", disc, "--iso", image, "--draft") == 0
        out, err = capsys.readouterr()
        assert out.splitlines()[-1].startswith("Disque compilé en ")
        assert err.splitlines()[-1].startswith("100 %")
        assert self.run("inspect", disc, "--project", project) == cli.SUCCESS
        result = json.loads(capsys.readouterr().out)
        assert result["problems"] == [] and len(result["checks"]) >= 70
        self.check_libbluray(result["libbluray"])
        assert self.run("inspect", image) == cli.SUCCESS
        result = json.loads(capsys.readouterr().out)
        assert result["udf"]["revision"] == "2.50"
        self.check_libbluray(result["libbluray"])

    def test_awkward_names_change_nothing(
        self,
        tmp_path: Path,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Every path of a compilation in folders named as people name them (``AWKWARD``): the
        project file, its film (recorded relative to it), a subtitle file and a menu picture
        (absolute paths), the disc, its image and the temporary files. They reach ffmpeg,
        ``bdmvkit``, ``udfkit`` and libbluray as arguments, never through a shell: the judges
        accept the disc as they accept the others.
        """
        base = tmp_path / AWKWARD
        temporary = base / "Temp d'Ève"  # as under a Windows account named so
        temporary.mkdir(parents=True)
        monkeypatch.setattr(tempfile, "tempdir", str(temporary))
        folder = base / "Projets d'été"
        film = folder / "Vidéos « été »" / "Film d'été, à l'œuvre.mkv"
        film.parent.mkdir(parents=True)
        make_source(film, 5, 440, 880)
        subtitles = base / "Sous-titres d’été" / "Dialogues d'Ève.fr.srt"
        subtitles.parent.mkdir()
        subtitles.write_text(
            "1\n00:00:01,000 --> 00:00:03,000\nÇa tourne, l’été !\n", encoding="utf-8"
        )
        picture = base / "Images [été]" / "Fond d'écran 100%.png"
        picture.parent.mkdir()
        background = QImage(1920, 1080, QImage.Format.Format_RGB32)
        background.fill(0xC03020)  # far from the color of a menu without its picture
        assert background.save(str(picture))

        title = media_import.new_title(film, media_import.analyze(film))
        title.subtitle_tracks.append(subtitle_file_track(subtitles))
        project = Project.new("Été")
        project.add_title(title)
        menu = project.menus[0]
        menu.background = Background(kind=BackgroundKind.IMAGE, image_path=picture)
        menu.elements.append(
            Button(
                id="play", label="Lire", rect=Rect(160, 300, 480, 90),
                actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
            )
        )  # fmt: skip
        path = folder / "Mon disque d'été.bdstyler"
        save_project(project, path)
        stored = json.loads(path.read_text(encoding="utf-8"))["project"]["titles"][0]
        assert stored["source_path"] == "Vidéos « été »/Film d'été, à l'œuvre.mkv"

        disc, image = base / "Disque d'été", base / "Disque d'été.iso"
        assert self.run("compile", path, "--out", disc, "--iso", image, "--draft") == 0
        capsys.readouterr()
        assert self.run("inspect", disc, "--project", path) == cli.SUCCESS
        result = json.loads(capsys.readouterr().out)
        assert result["problems"] == [] and len(result["checks"]) >= 40
        texts = [check["text"] for check in result["checks"]]
        assert "title 1: 1 subtitle track(s) in the MPLS (expected 1)" in texts
        assert result["disc"]["streams"]["00001"]["pid_packets"]["0x1200"] > 0  # the SRT, drawn
        self.check_libbluray(result["libbluray"])
        assert FFMPEG is not None  # the menu: its picture, behind the buttons
        menu_clip = disc / "BDMV" / "STREAM" / "00002.m2ts"
        done = subprocess.run(
            [
                FFMPEG, "-hide_banner", "-v", "error", "-i", str(menu_clip), "-frames:v", "1",
                "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
            ],
            capture_output=True, timeout=60, check=True,
        )  # fmt: skip
        assert all(abs(a - b) <= 16 for a, b in zip(done.stdout, (0xC0, 0x30, 0x20), strict=True))
        assert self.run("inspect", image) == cli.SUCCESS
        result = json.loads(capsys.readouterr().out)
        assert result["problems"] == [] and result["udf"]["revision"] == "2.50"
        self.check_libbluray(result["libbluray"])
        assert list(temporary.iterdir()) == []  # the temporary files went there, then left

    @staticmethod
    def check_libbluray(found: dict[str, Any]) -> None:
        """libbluray, if ffprobe embeds it, opens the disc: nothing of 3 minutes to list."""
        if not _has_libbluray():
            assert found["skipped"]
            return
        assert found == {
            "skipped": None,
            "opened": True,
            "playlists": [],
            "streams": [],
            "problem": None,
        }


def one_film(root: Path, seconds: int, *, still: bool = False) -> Project:
    """A project of one film, never analyzed (the writer measures it), and its menu."""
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


class TestThroughThePipeline:
    """The path of the interface: ``core.pipeline`` (preparation, execution, cancellation)."""

    def test_a_compilation_reports_its_progress_and_writes_disc_and_image(
        self, tmp_path: Path, qapp: QApplication
    ) -> None:
        project = one_film(tmp_path, 6)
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
        assert encode[0] == 0.0 and max(encode) == pytest.approx(0.8 * 0.9)  # ffmpeg, then end
        assert report.iso is not None and report.iso.verified
        assert (settings.disc_dir / "BDMV" / "index.bdmv").is_file()
        assert any("NON conforme" in warning for warning in report.warnings)
        assert not job.assets_dir.exists()
        judge(job.plan, settings.disc_dir, report.iso.path)

    def test_a_real_encode_stops_at_once_and_leaves_nothing(
        self, tmp_path: Path, qapp: QApplication
    ) -> None:
        project = one_film(tmp_path, 120, still=True)  # ≈ 10 s of encoding in 1080p
        settings = CompileSettings(tmp_path / "PIPELINE", None, draft=True)
        job = prepare(project, settings, render_assets=render_menu_assets, writer=BdmvkitWriter())
        fractions: list[float] = []
        started = time.monotonic()
        report = execute(
            job,
            progress=lambda message, fraction: fractions.append(fraction),
            cancel=lambda: any(fraction > 0 for fraction in fractions),  # at the 1st report
        )
        assert report.outcome is Outcome.CANCELLED, report.message
        assert time.monotonic() - started < 30
        assert 0 < max(fractions) < 0.5
        assert not settings.disc_dir.exists() and not job.assets_dir.exists()


def make_three_tracks(path: Path, seconds: int) -> None:
    """A film with three sounds: AAC stereo at 440 Hz (stream 1), compliant stereo AC-3 at
    384 kb/s and 880 Hz (stream 2), AAC 5.1 at 660 Hz (stream 3)."""
    assert FFMPEG is not None
    tone = f"sample_rate=48000:duration={seconds}"
    command = [
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=24000/1001:duration={seconds}",
        "-f", "lavfi", "-i", f"sine=frequency=440:{tone}",
        "-f", "lavfi", "-i", f"sine=frequency=880:{tone}",
        "-f", "lavfi", "-i", f"sine=frequency=660:{tone}",
        "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:a",
        "-c:v", "libx264", "-preset", "ultrafast",
        "-c:a:0", "aac", "-ac:a:0", "2",
        "-c:a:1", "ac3", "-b:a:1", "384k", "-ac:a:1", "2",
        "-c:a:2", "aac", "-ac:a:2", "6",
        str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)


def make_silent(path: Path, seconds: int) -> None:
    """A film without sound."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=24000/1001:duration={seconds}",
        "-c:v", "libx264", "-preset", "ultrafast", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)


@pytest.fixture(scope="module")
def sounds(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Built:
    """A film whose three tracks are chosen in another order than the file's, and a film
    without sound."""
    root = tmp_path_factory.mktemp("sons")
    film_source, silent_source = root / "film.mkv", root / "muet.mkv"
    make_three_tracks(film_source, 6)
    make_silent(silent_source, 4)
    film = Title(
        name="Film",
        source_path=film_source,
        media=probe_media(film_source),
        audio_tracks=[
            TrackSelection(stream_index=2, language="fra"),  # AC-3 at 384 kb/s: copied
            TrackSelection(stream_index=3, language="eng"),  # AAC 5.1: AC-3 5.1
            TrackSelection(stream_index=1, language="deu"),  # AAC stereo: AC-3 stereo
        ],
    )
    silent = Title(name="Muet", source_path=silent_source, media=probe_media(silent_source))
    project = Project.new("Pistes audio")
    project.add_title(film)
    project.add_title(silent)
    project.menus[0].elements.append(
        Button(
            id="play", label="Lire", rect=Rect(160, 300, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)],
        )
    )  # fmt: skip
    return build_disc(root, project)


def audio_streams(clip: Path) -> dict[str, dict[str, Any]]:
    """The audio streams of ``clip`` as ffprobe sees them, by PID (``"0x1100"``)."""
    assert FFPROBE is not None
    done = subprocess.run(
        [
            FFPROBE, "-v", "error", "-select_streams", "a",
            "-show_entries", "stream=id,codec_name,channels,bit_rate", "-of", "json", str(clip),
        ],
        capture_output=True, text=True, timeout=60, check=True,
    )  # fmt: skip
    return {stream["id"]: stream for stream in json.loads(done.stdout)["streams"]}


def frames(path: Path, stream: str) -> list[tuple[str, str]]:
    """Size and CRC of each packet of ``stream`` (``0:2``, ``0:#0x1100``), not decoded."""
    assert FFMPEG is not None
    done = subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-i", str(path),
            "-map", stream, "-c", "copy", "-f", "framecrc", "-",
        ],
        capture_output=True, text=True, timeout=60, check=True,
    )  # fmt: skip
    rows = [line.split(",") for line in done.stdout.splitlines() if not line.startswith("#")]
    return [(row[4].strip(), row[5].strip()) for row in rows if len(row) >= 6]


def sound(clip: Path, stream: str, start: float = 0, seconds: float | None = None) -> array[int]:
    """``stream`` of ``clip`` decoded: 48 kHz, mono, 16 bits."""
    assert FFMPEG is not None
    window = ["-ss", str(start), *(["-t", str(seconds)] if seconds else [])]
    done = subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", *window, "-i", str(clip),
            "-map", stream, "-ac", "1", "-ar", "48000", "-f", "s16le", "-",
        ],
        capture_output=True, timeout=60, check=True,
    )  # fmt: skip
    samples = array("h")
    samples.frombytes(done.stdout)
    if sys.byteorder == "big":
        samples.byteswap()
    return samples


def pitch(samples: array[int]) -> float:
    """Frequency of a pure tone, in Hz: it crosses zero twice per period."""
    crossings = sum((a < 0) != (b < 0) for a, b in itertools.pairwise(samples))
    return crossings / 2 / (len(samples) / 48000)


def attributes(attr: str) -> tuple[int, str]:
    """Audio attributes of a playlist entry: its presentation type and its language."""
    data = bytes.fromhex(attr)
    return data[0] >> 4, data[1:4].decode("ascii")


class TestAudioTracks:
    """Three tracks of one film — one copied, two encoded, in stereo and in 5.1 — chosen in
    another order than the file's, and a film without sound, which gets a track of silence:
    each track of the disc carries the sound it was given, at its place."""

    @staticmethod
    def clip(built: Built, number: int) -> Path:
        return built.disc / "BDMV" / "STREAM" / f"{number:05d}.m2ts"

    def test_the_plan_copies_one_track_and_encodes_the_others(self, sounds: Built) -> None:
        film, silent = sounds.plan.titles
        assert [(a.stream_index, a.copy, a.channels, a.language) for a in film.audio] == [
            (2, True, 2, "fra"),
            (3, False, 6, "eng"),
            (1, False, 2, "deu"),
        ]
        assert [(a.stream_index, a.copy, a.channels) for a in silent.audio] == [(None, False, 2)]

    def test_the_playlists_give_each_track_its_place_and_language(self, sounds: Built) -> None:
        disc = bdparse.read_disc(sounds.disc, with_ig=False)
        found = {}
        for name in ("00001", "00002"):
            (item,) = disc["playlists"][name]["items"]
            found[name] = [
                (stream["pid"], stream["coding"], *attributes(stream["attr"]))
                for stream in item["streams"]
                if stream["kind"] == "audio"
            ]
        stereo, surround = 3, 6  # the audio presentation types of the playlists
        assert found == {
            "00001": [
                (0x1100, "0x81", stereo, "fra"),
                (0x1101, "0x81", surround, "eng"),
                (0x1102, "0x81", stereo, "deu"),
            ],
            "00002": [(0x1100, "0x81", stereo, "und")],
        }
        judge(sounds.plan, sounds.disc, sounds.iso.path)

    def test_each_track_is_coded_as_planned(self, sounds: Built) -> None:
        tracks = audio_streams(self.clip(sounds, 1))
        assert [
            (tracks[pid]["codec_name"], tracks[pid]["channels"], tracks[pid]["bit_rate"])
            for pid in ("0x1100", "0x1101", "0x1102")
        ] == [("ac3", 2, "384000"), ("ac3", 6, "448000"), ("ac3", 2, "192000")]
        silence = audio_streams(self.clip(sounds, 2))["0x1100"]
        assert (silence["codec_name"], silence["channels"]) == ("ac3", 2)

    def test_the_copied_track_keeps_the_frames_of_its_source(self, sounds: Built) -> None:
        source = sounds.project.titles[0].source_path
        assert source is not None
        copied = frames(self.clip(sounds, 1), "0:#0x1100")
        assert len(copied) >= 150  # 32 ms each: about 5 s of sound
        assert copied == frames(source, "0:2")[: len(copied)]

    def test_each_track_carries_the_sound_of_its_source(self, sounds: Built) -> None:
        clip = self.clip(sounds, 1)
        heard = [pitch(sound(clip, f"0:#{pid}", 1, 2)) for pid in ("0x1100", "0x1101", "0x1102")]
        assert heard == [
            pytest.approx(880, rel=0.02),
            pytest.approx(660, rel=0.02),
            pytest.approx(440, rel=0.02),
        ]

    def test_the_film_without_sound_gets_silence_as_long_as_its_picture(
        self, sounds: Built
    ) -> None:
        samples = sound(self.clip(sounds, 2), "0:#0x1100")
        assert max(map(abs, samples)) <= 1
        assert len(samples) / 48000 == pytest.approx(4.004, abs=0.05)  # 96 pictures at 23.976


@pytest.mark.slow
def test_fitted_to_the_disc_the_film_gets_the_rate_planned(
    tmp_path: Path, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A film "fitted to the disc", encoded by the real x264 at its Blu-ray settings (slow), on a
    disc made small enough that the film's share is 8 Mbit/s: the clip takes the room that rate
    gives it, and the judges find on the disc what the plan asks.
    """
    project = one_film(tmp_path, 8)
    project.disc.video_quality = VideoQuality.FIT
    plan = compile_project(project)
    source = probe_media(project.titles[0].source_path)  # type: ignore[arg-type]
    seconds = ((source.video.duration_ms if source.video else None) or source.duration_ms) / 1000
    sound_bps = 222_223  # AC-3 stereo at 192 kbit/s: what its packets take (issue #41)
    room = (8_000_000 + sound_bps) * seconds / 8 * 1.08 + bdmvkit_writer._fixed_bytes(plan)
    monkeypatch.setitem(bdmvkit_writer._DISC_BYTES, DiscType.BD25, math.ceil(room / 0.97))
    rates = bdmvkit_writer._fit_rates(plan, [seconds])
    assert rates is not None and rates[0] == pytest.approx(8_000_000, rel=0.001)

    settings = CompileSettings(tmp_path / "FIT", None)
    job = prepare(project, settings, render_assets=render_menu_assets, writer=BdmvkitWriter())
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    planned = (rates[0] + sound_bps) * seconds / 8  # picture and sound, without the stream's share
    clip = settings.disc_dir / "BDMV" / "STREAM" / "00001.m2ts"
    assert 0.8 * planned <= clip.stat().st_size <= 1.08 * planned + 30_000_000 / 8
    judge(job.plan, settings.disc_dir, None)


@pytest.fixture(scope="module")
def built_long(tmp_path_factory: pytest.TempPathFactory, qapp: QApplication) -> Built:
    """Disc whose movie lasts more than 3 minutes (libbluray ignores shorter titles)."""
    root = tmp_path_factory.mktemp("long")
    film_source = root / "film.mkv"
    make_source(film_source, 185, 440, 880, still=True)  # still picture: encodes fast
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
def test_the_long_disc_passes_the_independent_judges(built_long: Built) -> None:
    judge(built_long.plan, built_long.disc, built_long.iso.path)


@pytest.mark.slow
@pytest.mark.skipif(not _has_libbluray(), reason="ffmpeg built without libbluray")
class TestLibbluray:
    """libbluray is the reference implementation for reading: it must open our disc.

    Slow (a 3 min 05 movie to encode): ``pytest --run-slow``. Its list of titles ignores
    PlayLists shorter than 180 s (docs/SPIKE_BDMVKIT.md §8), hence this longer movie.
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
        assert re.search(r"00001\.mpls \(0:03:0[45]\)", log)  # the 3 min 05 movie
        assert {"codec_name": "h264", "width": 1920, "height": 1080} in streams
        assert any(stream.get("codec_name") == "ac3" for stream in streams)

    def test_the_image_opens_too(self, built_long: Built) -> None:
        streams, log = self.probe(built_long.iso.path)
        assert re.search(r"\b1 usable playlists", log)
        assert {"codec_name": "h264", "width": 1920, "height": 1080} in streams

    def test_the_menu_clip_is_readable(self, built_long: Built) -> None:
        streams, _ = self.probe(built_long.disc, playlist=2)
        assert {"codec_name": "h264", "width": 1920, "height": 1080} in streams

    @pytest.mark.parametrize("target", ["disc", "image"])
    def test_the_diagnosis_says_what_libbluray_reads(self, built_long: Built, target: str) -> None:
        path = built_long.disc if target == "disc" else built_long.iso.path
        found = diagnosis.diagnose(path)
        assert found.problems == []
        (name, seconds), *others = found.libbluray.playlists
        assert (name, others) == ("00001", []) and 184 <= seconds <= 185  # the 3 min 05 movie
        kinds = [(stream.kind, stream.codec) for stream in found.libbluray.streams]
        assert ("video", "h264") in kinds and ("audio", "ac3") in kinds
        sections = {section.title: section.lines for section in diagnosis.report(found)}
        assert [line.text for line in sections["libbluray"][:2]] == [
            "libbluray ouvre le disque.",
            f"Titres d'au moins 3 minutes : 00001.mpls (3:0{seconds - 180}).",
        ]


class TestMenuMusic:
    """A menu with music made by the real tools: its clip plays the sound file several times in
    a row and carries its sound, and the judges read back a menu that plays it again without
    end, the button chosen kept.
    """

    def test_the_menu_plays_its_music_again_and_again(
        self, tmp_path: Path, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert FFMPEG is not None
        monkeypatch.setattr(bdmvkit_writer, "MUSIC_AT_LEAST_S", 7.0)  # 3 plays, not 100
        music = tmp_path / "theme.wav"  # 660 Hz for 3 s; the film has 440 and 880 Hz
        tone = ["-f", "lavfi", "-i", "sine=frequency=660:duration=3"]
        subprocess.run(
            [FFMPEG, "-hide_banner", "-v", "error", "-y", *tone, str(music)], check=True, timeout=60
        )
        project = one_film(tmp_path, 4)
        project.menus[0].music = MenuMusic(path=music)  # never analyzed: the writer measures it
        built = build_disc(tmp_path, project)

        (menu,) = built.plan.menus
        assert menu.music == music
        texts = [check.text for check in judge(built.plan, built.disc, built.iso.path)]
        assert f"menu {menu.name}: played to the end of its music (still_mode=0)" in texts
        assert f"menu {menu.name}: 1 audio track(s) in the MPLS (its music: 1)" in texts
        assert f"menu {menu.name}: its object plays PlayList 2 again without end" in texts
        assert f"menu {menu.name}: its object selects button 0 before it plays (expected 0)" in (
            texts
        )
        assert f"menu {menu.name}: its object selects no button as it plays again (0)" in texts

        clip = built.disc / "BDMV" / "STREAM" / "00002.m2ts"
        assert ats_regressions(clip) == 0
        info = probe_media(clip)
        (track,) = info.audio
        assert (track.codec, track.channels, track.sample_rate) == ("ac3", 2, 48000)
        assert info.duration_ms == pytest.approx(9000, abs=200)  # the music three times
        assert pitch(sound(clip, "0:a:0", 0.5, 2.0)) == pytest.approx(660, abs=5)
        assert pitch(sound(clip, "0:a:0", 6.5, 2.0)) == pytest.approx(660, abs=5)  # third time

    def test_a_menu_of_a_chosen_length_fades_in_and_out(
        self, tmp_path: Path, qapp: QApplication
    ) -> None:
        """Its clip lasts what was chosen, the music looped under it, and fades once: at its start
        and at its end, not where the file starts again (issue #45).
        """
        assert FFMPEG is not None
        music = tmp_path / "theme.wav"  # 660 Hz for 3 s
        tone = ["-f", "lavfi", "-i", "sine=frequency=660:duration=3"]
        subprocess.run(
            [FFMPEG, "-hide_banner", "-v", "error", "-y", *tone, str(music)], check=True, timeout=60
        )
        project = one_film(tmp_path, 4)
        menu = project.menus[0]
        menu.music = MenuMusic(path=music, fade_in_ms=1_000, fade_out_ms=1_000)
        menu.clip_duration_ms = 8_000
        built = build_disc(tmp_path, project)
        judge(built.plan, built.disc, built.iso.path)

        clip = built.disc / "BDMV" / "STREAM" / "00002.m2ts"
        assert probe_media(clip).duration_ms == pytest.approx(8000, abs=200)
        samples = sound(clip, "0:a:0")

        def level(part: array[int]) -> float:
            return math.sqrt(sum(sample * sample for sample in part) / len(part))

        full = level(samples[3 * 48000 : 4 * 48000])
        assert level(samples[:4800]) < 0.15 * full
        assert level(samples[-4800:]) < 0.15 * full
        # where the file starts again, the music goes on as loud
        assert level(samples[round(2.95 * 48000) :][:4800]) == pytest.approx(full, rel=0.1)
        assert pitch(sound(clip, "0:a:0", 5.0, 2.0)) == pytest.approx(660, abs=5)
