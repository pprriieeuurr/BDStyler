"""``compile``: the pictures of the videos that buttons show (issue 1, since 2.2.0) are got before
the menus are drawn, with their progress on the error output; what could not be had is printed as a
warning, with the line that counts them; Ctrl+C stops them. No option is added.

ffmpeg is a fake camera (``tests/core/thumbnails_support.py``); the menus are drawn by Qt, the disc
is a pretend one. The real chain is ``tests/integration/test_thumbnail_disc.py``.
"""

from __future__ import annotations

import argparse
import dataclasses
import signal
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from bdstyler import cli
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.core.project_io import save_project
from bdstyler.models import Project
from bdstyler.tasks import CancelCheck, OperationCancelled, ProgressCallback, ToolError

from ..core.thumbnails_support import EXPERIMENTAL, PLAY, Camera
from .disc_support import Writer, media

LOG_LINE = "Vignettes vidéo : 1 extraite."


@dataclasses.dataclass
class Seeing(Writer):
    """The pretend writer, that keeps the background of each menu it is given."""

    backgrounds: list[QImage] = dataclasses.field(default_factory=list)

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        self.backgrounds += [QImage(str(assets_dir / menu.background)) for menu in plan.menus]
        return super().write(plan, assets_dir, out_dir, options=options)


@pytest.fixture
def project_file(sample_project: Project, sample_media: Path) -> Path:
    """The sample project, whose film is analysed and shown by the button Play, at 5 s."""
    film = sample_project.titles[0]
    film.media = media(sample_project.disc.frame_rate)
    play = sample_project.menus[0].get_button(PLAY)
    assert play is not None
    play.thumbnail_title_id, play.thumbnail_time_ms = film.id, 5_000
    path = sample_media / "demo.bdstyler"
    save_project(sample_project, path)
    return path


@pytest.fixture
def camera(monkeypatch: pytest.MonkeyPatch) -> Camera:
    """ffmpeg, as the command line gets it."""
    fake = Camera()
    monkeypatch.setattr(cli, "extract_for_preview", fake)
    return fake


@pytest.fixture
def seeing(monkeypatch: pytest.MonkeyPatch) -> Seeing:
    fake = Seeing()
    monkeypatch.setattr(cli, "default_writer", lambda: fake)
    monkeypatch.setattr(cli, "default_iso_backend", lambda: None)
    return fake


@pytest.fixture(autouse=True)
def drawn_by_qt(qapp: QApplication) -> None:
    """The menus are drawn by Qt: the application of the session has a font."""


class TestTheCompilation:
    def test_the_pictures_are_extracted_counted_and_burned(
        self,
        seeing: Seeing,
        camera: Camera,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("compile", project_file, "--out", tmp_path / "DISQUE") == cli.SUCCESS
        out, err = capsys.readouterr()
        lines = out.splitlines()
        assert len(camera.calls) == 1
        assert f"Avertissement : {EXPERIMENTAL}" in lines
        assert LOG_LINE in lines
        assert lines.index(f"Avertissement : {EXPERIMENTAL}") < lines.index(LOG_LINE)
        assert lines.index(LOG_LINE) < next(i for i, x in enumerate(lines) if x.startswith("Vidéo"))
        assert "Extraction des vignettes…" in err
        picture = seeing.backgrounds[0]
        centre = picture.pixelColor(300, 440)  # inside the box of the button Play
        assert (centre.red(), centre.green(), centre.blue()) == (camera.times[0] % 256, 1, 2)

    def test_what_could_not_be_had_is_a_warning_and_the_sign_stays(
        self,
        seeing: Seeing,
        camera: Camera,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        camera.fails = lambda key: ToolError("ffmpeg s'est arrêté en erreur (code 1)")
        assert run_cli("compile", project_file, "--out", tmp_path / "DISQUE") == cli.SUCCESS
        lines = capsys.readouterr().out.splitlines()
        assert (
            "Avertissement : La vignette de « Lire le film » ne peut pas être extraite : ffmpeg "
            "s'est arrêté en erreur (code 1) ; le signe de lecture sera gravé à sa place."
        ) in lines
        assert "Vignettes vidéo : 1 gardée avec le signe de lecture." in lines

    def test_a_project_that_shows_no_video_is_compiled_as_it_always_was(
        self,
        seeing: Seeing,
        camera: Camera,
        sample_project: Project,
        sample_media: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        sample_project.titles[0].media = media(sample_project.disc.frame_rate)
        path = sample_media / "plain.bdstyler"
        save_project(sample_project, path)
        assert run_cli("compile", path, "--out", tmp_path / "DISQUE") == cli.SUCCESS
        out, err = capsys.readouterr()
        assert camera.calls == [] and "Vignettes" not in out and "Extraction" not in err

    def test_the_pictures_are_got_before_the_disc_is_prepared(
        self,
        seeing: Seeing,
        camera: Camera,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        order: list[str] = []
        camera.on_call = lambda key: order.append("extraction")
        real = cli.prepare

        def prepare(*args: Any, **kwargs: Any) -> Any:
            order.append("prepare")
            return real(*args, **kwargs)

        monkeypatch.setattr(cli, "prepare", prepare)
        assert run_cli("compile", project_file, "--out", tmp_path / "DISQUE") == cli.SUCCESS
        assert order == ["extraction", "prepare"]

    def test_a_draft_gets_them_too(
        self,
        seeing: Seeing,
        camera: Camera,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
    ) -> None:
        assert run_cli("compile", project_file, "--out", tmp_path / "D", "--draft") == cli.SUCCESS
        assert len(camera.calls) == 1


class TestCtrlC:
    def test_the_first_stops_the_pictures_before_anything_is_made(
        self,
        seeing: Seeing,
        camera: Camera,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        camera.on_call = lambda key: signal.raise_signal(signal.SIGINT)
        camera.fails = lambda key: OperationCancelled() if camera.cancels[-1]() else None
        before = signal.getsignal(signal.SIGINT)
        assert run_cli("compile", project_file, "--out", tmp_path / "DISQUE") == cli.INTERRUPTED
        out, err = capsys.readouterr()
        assert out.splitlines()[-1] == "Compilation annulée."
        assert "Arrêt en cours…" in err.splitlines()
        assert seeing.plans == [] and not (tmp_path / "DISQUE").exists()  # nothing was prepared
        assert signal.getsignal(signal.SIGINT) is before  # Ctrl+C is given back

    def test_a_second_one_interrupts_at_once(
        self,
        seeing: Seeing,
        camera: Camera,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        def twice(key: object) -> None:
            signal.raise_signal(signal.SIGINT)
            signal.raise_signal(signal.SIGINT)

        camera.on_call = twice
        before = signal.getsignal(signal.SIGINT)
        assert run_cli("compile", project_file, "--out", tmp_path / "DISQUE") == cli.INTERRUPTED
        assert capsys.readouterr().out.splitlines()[-1] == "Compilation annulée."
        assert signal.getsignal(signal.SIGINT) is before


def test_the_command_has_no_new_option() -> None:
    parser = cli._parser()
    commands = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    assert sorted(commands.choices["compile"]._option_string_actions) == [
        "--draft",
        "--frame-rate",
        "--help",
        "--iso",
        "--out",
        "--video-format",
        "-h",
    ]
