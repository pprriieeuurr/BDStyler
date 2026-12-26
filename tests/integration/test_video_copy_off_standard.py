"""A camera's 1920×1080 progressive video at 50 or 59.94 pictures a second, level 4.2, copied onto
a 1080 disc with its copy forced (``copy_rules.OFF_STANDARD_RULES``, EXPERIMENTAL: the standard has
no 1080p at these rates): a real disc compiled as the interface does it, read back by the judges of
``bdstyler.diagnostics`` and by ffprobe.

What is proven: the pictures of the camera are on the disc as they were (the md5 of each decoded
picture); their clip, their PlayList and their pop-up menu declare 1080p at their rate, while the
index, the menu and a film at 23.976 declare the disc's; and a camera clip whose copy is not forced
is encoded as ever, at the disc's rate. Nothing here says what a player does with such a disc: none
has been tried.

ffmpeg and ffprobe must be in the PATH, with libx264.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.standard_popup import standard_popup
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import (
    FPS_23_976,
    FPS_50,
    FPS_59_94,
    Action,
    ActionKind,
    Button,
    EncodingMode,
    Navigation,
    Project,
    Rect,
    Title,
)

from ..bdmv.popup_support import read_composition
from .copy_support import FFMPEG, framemd5, has_libx264
from .disc720_support import declared, stream_values
from .popup_disc_support import PopupDisc, movie, title_of

pytest.importorskip("bdmvkit")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.usefixtures("real_tools"),
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]


def camera_file(
    path: Path, rate: tuple[int, int], *, seconds: int = 4, mbps: int | None = None
) -> Path:
    """``seconds`` of what a camera records into an MTS file: 1920×1080 progressive H.264 High at
    level 4.2 at ``rate``, an IDR picture each second, an AC-3 sound; ``mbps``: a video at that
    constant bit rate (with the padding that keeps it), else what the test pattern takes.
    """
    assert FFMPEG is not None
    every = str(round(rate[0] / rate[1]))
    at_rate = []
    if mbps is not None:
        at_rate = [
            "-b:v", f"{mbps}M", "-maxrate", f"{mbps}M", "-bufsize", f"{mbps}M",
            "-x264-params", "nal-hrd=cbr",
        ]  # fmt: skip
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size=1920x1080:rate={rate[0]}/{rate[1]}",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
        "-t", str(seconds), "-c:v", "libx264", "-preset", "superfast", "-pix_fmt", "yuv420p",
        "-profile:v", "high", "-level:v", "4.2", "-g", every, "-keyint_min", every,
        "-sc_threshold", "0", *at_rate, "-c:a", "ac3", "-f", "mpegts", "-mpegts_m2ts_mode", "1",
        str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=300)
    return path


@dataclass(frozen=True)
class Compiled:
    """A disc compiled, what the compilation said and its progress messages."""

    disc: PopupDisc
    warnings: tuple[str, ...]
    messages: tuple[str, ...]


def compiled(project: Project, folder: Path) -> Compiled:
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    messages: list[str] = []
    report = execute(job, progress=lambda message, _: messages.append(message))
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return Compiled(PopupDisc(project, job.plan, folder), report.warnings, tuple(messages))


def project_of_titles(*titles: Title) -> Project:
    """A 1080 disc at 23.976 of these titles, each with a button in the main menu."""
    project = Project.new("Caméra")
    project.disc.frame_rate = FPS_23_976
    for title in titles:
        project.add_title(title)
    buttons = [
        Button(
            id=f"play-{number}",
            label=title.name,
            rect=Rect(160, 240 + 120 * number, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
        for number, title in enumerate(titles)
    ]
    for position, button in enumerate(buttons):
        button.navigation = Navigation(
            up=buttons[position - 1].id, down=buttons[(position + 1) % len(buttons)].id
        )
    project.menus[0].elements.extend(buttons)
    return project


def forced(title: Title) -> Title:
    title.encoding, title.copy_unchecked = EncodingMode.REMUX, True
    return title


@pytest.fixture(scope="module")
def sources(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("camera-sources")
    return {
        "Europe": camera_file(root / "00000.MTS", (50, 1)),
        "America": camera_file(root / "00001.MTS", (60000, 1001)),
        "Film": movie(root / "film.mkv", 4),
    }


@pytest.fixture(scope="module")
def disc(
    sources: dict[str, Path], tmp_path_factory: pytest.TempPathFactory, qapp: QApplication
) -> Compiled:
    """Two camera clips, their copies forced, and a film to encode, each with a pop-up menu."""
    europe = forced(title_of("Europe", sources["Europe"], 1, (0, 2)))
    america = forced(title_of("America", sources["America"], 1, (0, 2)))
    film = title_of("Film", sources["Film"], 1, (0, 2))
    project = project_of_titles(europe, america, film)
    for title in (europe, america, film):
        title.popup = standard_popup(project, title)
    return compiled(project, tmp_path_factory.mktemp("camera-disc") / "disc")


class TestTheDisc:
    def test_the_two_titles_have_a_rate_of_their_own(self, disc: Compiled) -> None:
        europe, america, film = disc.disc.plan.titles
        assert (europe.video_rate, america.video_rate, film.video_rate) == (
            FPS_50,
            FPS_59_94,
            None,
        )
        assert europe.copy_unchecked and america.copy_unchecked and not film.copy_video
        assert disc.disc.plan.frame_rate == FPS_23_976

    def test_the_compilation_says_that_they_are_beyond_the_standard(self, disc: Compiled) -> None:
        for name, rate in (("Europe", "50"), ("America", "59.94")):
            said = [warning for warning in disc.warnings if warning.startswith(f"« {name} » : ")]
            assert any(
                f"hors de la norme Blu-ray, qui n'a pas de 1080p à {rate} i/s" in warning
                for warning in said
            )
            # an x264 stream of its own settings has no HRD and one slice a picture
            assert any("malgré ce que l'examen d'une copie lui reproche" in w for w in said)
        encoded = [message for message in disc.messages if message.startswith("Encodage du film")]
        assert encoded == ["Encodage du film 3/3 : Film"] * len(encoded) and encoded

    def test_the_files_of_each_title_declare_its_format_and_rate(self, disc: Compiled) -> None:
        found = declared(disc.disc.folder)
        assert found["index"] == (6, 1)  # the disc's, not the first title's
        assert {name: codes for name, codes in found["clips"].items() if codes} == {
            "00001": {(6, 6)},
            "00002": {(6, 7)},
            "00003": {(6, 1)},
            "00004": {(6, 1)},  # the main menu
        }
        assert {name: codes for name, codes in found["playlists"].items() if codes} == {
            "00001": {(6, 6)},
            "00002": {(6, 7)},
            "00003": {(6, 1)},
            "00004": {(6, 1)},
        }
        # the pop-up menus declare the rate of their movie, the main menu the disc's
        rates = {
            title: read_composition(disc.disc.menu_stream(title)[0].payload).rate
            for title in (1, 2, 3)
        }
        assert rates == {1: 6, 2: 7, 3: 1}
        assert found["menus"]["00004"] == (1920, 1080, 1)

    @pytest.mark.parametrize(
        ("number", "rate", "name"), [(1, "50/1", "Europe"), (2, "60000/1001", "America")]
    )
    def test_the_pictures_of_the_camera_are_on_the_disc_as_they_were(
        self, disc: Compiled, sources: dict[str, Path], number: int, rate: str, name: str
    ) -> None:
        clip = disc.disc.streams / f"{number:05d}.m2ts"
        assert stream_values(
            clip, "codec_name", "profile", "level", "width", "height", "field_order", "r_frame_rate"
        ) == {
            "codec_name": "h264",
            "profile": "High",
            "level": "42",
            "width": "1920",
            "height": "1080",
            "field_order": "progressive",
            "r_frame_rate": rate,
        }
        assert framemd5(clip) == framemd5(sources[name])

    def test_the_judges_of_the_disc_find_nothing_to_say(self, disc: Compiled) -> None:
        checks = semantics.check_disc(
            expectations_from_plan(disc.disc.plan), bdparse.read_disc(disc.disc.folder)
        )
        assert semantics.failures(checks) == []


def test_a_camera_clip_whose_copy_is_not_forced_is_encoded_at_the_rate_of_the_disc(
    sources: dict[str, Path], tmp_path: Path, qapp: QApplication
) -> None:
    title = title_of("Europe", sources["Europe"], 1, (0, 2))
    title.encoding = EncodingMode.REMUX
    result = compiled(project_of_titles(title), tmp_path / "disc")
    (planned,) = result.disc.plan.titles
    assert not planned.copy_video and planned.video_rate is None
    assert any("Forcer la copie (à vos risques)" in warning for warning in result.warnings)
    found = declared(result.disc.folder)
    assert found["index"] == (6, 1) and found["clips"]["00001"] == {(6, 1)}
    assert stream_values(result.disc.streams / "00001.m2ts", "r_frame_rate") == {
        "r_frame_rate": "24000/1001"
    }


def test_a_camera_clip_too_heavy_for_a_disc_stops_the_compilation(
    tmp_path: Path, qapp: QApplication
) -> None:
    """50 Mbit/s, as XAVC S cameras record: more than a disc takes. A transport stream says no bit
    rate, so the analysis lets it through and the clip made is measured.
    """
    title = forced(
        title_of(
            "Europe", camera_file(tmp_path / "heavy.MTS", (50, 1), seconds=2, mbps=50), 1, (0,)
        )
    )
    assert title.media is not None and title.media.video is not None
    assert title.media.video.bit_rate is None
    job = prepare(
        project_of_titles(title),
        CompileSettings(tmp_path / "disc", None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.FAILED
    assert "la copie forcée de la vidéo est impossible (débit de " in report.message
    assert "Mbit/s en moyenne dans la copie (40.0 au plus)" in report.message


def test_a_video_recorded_upright_is_not_copied(tmp_path: Path, qapp: QApplication) -> None:
    """A phone held upright writes pictures lying on their side and asks its players to turn
    them: encoding them turns them, a copy of them onto the disc would not.
    """
    assert FFMPEG is not None
    lying = camera_file(tmp_path / "lying.MTS", (50, 1), seconds=2)
    upright = tmp_path / "upright.mp4"
    command = [
        FFMPEG, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-display_rotation", "90", "-i", str(lying), "-c", "copy", str(upright),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=600)
    title = forced(title_of("Europe", upright, 1, (0,)))
    job = prepare(
        project_of_titles(title),
        CompileSettings(tmp_path / "disc", None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.FAILED
    assert "vidéo tournée de 90°, qu'une copie ne redresse pas" in report.message
