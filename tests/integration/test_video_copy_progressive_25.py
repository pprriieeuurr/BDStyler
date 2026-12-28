"""Two 1920×1080 videos at 25, then at 29.97, pictures a second copied onto a 1080 disc at their
rate: one coded in progressive pictures, its copy forced (``copy_rules.forced_interlaced_rule``,
EXPERIMENTAL: the standard has these rates in 1080i only), and one coded as interlaced with
progressive pictures (PsF), copied as it is: a real disc compiled as the interface does it, read
back by the judges of ``bdstyler.diagnostics`` and by ffprobe.

What is proven: the pictures of both sources are on the disc as they were (the md5 of each decoded
picture), their coding too; the files of the progressive title declare 1080p at the rate of the
disc, the index, the menus and the other title 1080i, and only the progressive video is said to be
beyond the standard. Nothing here says what a player does with such a disc: none has been tried.

ffmpeg and ffprobe must be in the PATH, with libx264.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders import ffprobe
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.models import FPS_25, FPS_29_97, EncodingMode, FrameRate, Project

from .copy_support import FFMPEG, bluray_options, bluray_source, encode, framemd5, has_libx264
from .disc720_support import declared, stream_values
from .popup_disc_support import title_of
from .test_video_copy_off_standard import Compiled, compiled, forced, project_of_titles

pytest.importorskip("bdmvkit")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.usefixtures("real_tools"),
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

#: The rates of a 1080i disc: the rate of the project and the code of its frame rate.
RATES = {(25, 1): (FPS_25, 3), (30000, 1001): (FPS_29_97, 4)}


def with_sound(video: Path, path: Path) -> Path:
    """``video`` with an AC-3 sound beside it, its pictures as they were, in a transport stream."""
    assert FFMPEG is not None
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(video),
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-map", "0:v", "-map",
        "1:a", "-c:v", "copy", "-c:a", "ac3", "-shortest", "-f", "mpegts",
        "-mpegts_m2ts_mode", "1", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return path


@pytest.fixture(scope="module", params=list(RATES), ids=["25", "29.97"])
def rate(request: pytest.FixtureRequest) -> tuple[int, int]:
    found: tuple[int, int] = request.param
    return found


@pytest.fixture(scope="module")
def sources(rate: tuple[int, int], tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Four seconds each of x264's Blu-ray settings at ``rate``: whole progressive pictures, and
    the same coded as interlaced (``fake-interlaced``, what BDStyler's own discs at these rates
    are made of).
    """
    root = tmp_path_factory.mktemp("sources-25")
    progressive = bluray_source(root / "frames.ts", rate=rate, frames=100, container="mpegts")
    psf = encode(
        root / "fields.ts", bluray_options(fast=True, rate=rate), frames=100, muxer="mpegts",
        rate=rate,
    )  # fmt: skip
    return {
        "Camera": with_sound(progressive, root / "camera.m2ts"),
        "Export": with_sound(psf, root / "export.m2ts"),
    }


def project_at(disc_rate: FrameRate, sources: dict[str, Path]) -> Project:
    """The camera's video, its copy forced, and the export, copied as it is."""
    camera = forced(title_of("Camera", sources["Camera"], 1, (0, 2)))
    export = title_of("Export", sources["Export"], 1, (0, 2))
    export.encoding = EncodingMode.REMUX
    project = project_of_titles(camera, export)
    project.disc.frame_rate = disc_rate
    return project


@pytest.fixture(scope="module")
def disc(
    rate: tuple[int, int],
    sources: dict[str, Path],
    tmp_path_factory: pytest.TempPathFactory,
    qapp: QApplication,
) -> Compiled:
    folder = tmp_path_factory.mktemp("disc-25") / "disc"
    return compiled(project_at(RATES[rate][0], sources), folder)


class TestTheDisc:
    def test_both_videos_are_copied_at_the_rate_of_the_disc(self, disc: Compiled) -> None:
        camera, export = disc.disc.plan.titles
        assert camera.copy_video and camera.copy_unchecked and camera.video_rate is None
        assert export.copy_video and not export.copy_unchecked and export.video_rate is None
        assert camera.declared_progressive and not export.declared_progressive
        encoded = [message for message in disc.messages if message.startswith("Encodage du film")]
        assert not encoded

    def test_only_the_progressive_video_is_said_to_be_beyond_the_standard(
        self, disc: Compiled
    ) -> None:
        said = [warning for warning in disc.warnings if "hors de la norme Blu-ray" in warning]
        assert len(said) == 1 and said[0].startswith("« Camera » : ")

    def test_only_the_files_of_the_progressive_title_declare_1080p(
        self, rate: tuple[int, int], disc: Compiled
    ) -> None:
        code = RATES[rate][1]
        found = declared(disc.disc.folder)
        assert found["index"] == (4, code)
        for kind in ("clips", "playlists"):
            assert found[kind]["00001"] == {(6, code)}, kind  # "Camera"
            rest = {
                codes for name, files in found[kind].items() if name != "00001" for codes in files
            }
            assert rest == {(4, code)}, kind

    @pytest.mark.parametrize(
        ("number", "name", "fields"), [(1, "Camera", False), (2, "Export", True)]
    )
    def test_the_pictures_are_on_the_disc_as_they_were(
        self,
        rate: tuple[int, int],
        disc: Compiled,
        sources: dict[str, Path],
        number: int,
        name: str,
        fields: bool,
    ) -> None:
        clip = disc.disc.streams / f"{number:05d}.m2ts"
        assert stream_values(clip, "codec_name", "width", "height", "r_frame_rate") == {
            "codec_name": "h264",
            "width": "1920",
            "height": "1080",
            "r_frame_rate": f"{rate[0]}/{rate[1]}",
        }
        assert framemd5(clip) == framemd5(sources[name])
        video = probe_media(clip).video
        assert video is not None and video.interlaced_coding is fields

    def test_the_judges_of_the_disc_find_nothing_to_say(self, disc: Compiled) -> None:
        checks = semantics.check_disc(
            expectations_from_plan(disc.disc.plan), bdparse.read_disc(disc.disc.folder)
        )
        assert semantics.failures(checks) == []


class TestAHeaderThatTheAnalysisCouldNotRead:
    """A PsF export whose header the analysis could not read, its copy forced: the plan takes it
    for progressive pictures, but the clip that is copied says how they are coded, and the disc
    declares them as it does every PsF, 1080i.
    """

    def test_the_clip_says_that_its_pictures_are_coded_as_interlaced(
        self,
        rate: tuple[int, int],
        sources: dict[str, Path],
        tmp_path: Path,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(ffprobe, "_read_field_coding", lambda *_: None)
        export = forced(title_of("Export", sources["Export"], 1, (0, 2)))
        project = project_of_titles(export)
        project.disc.frame_rate = RATES[rate][0]
        made = compiled(project, tmp_path / "disc")
        assert made.disc.plan.titles[0].declared_progressive  # what the plan could tell
        found = declared(made.disc.folder)
        code = RATES[rate][1]
        for kind in ("clips", "playlists"):
            assert found[kind]["00001"] == {(4, code)}, kind
