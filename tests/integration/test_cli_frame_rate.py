"""``bdstyler-cli compile --frame-rate``: the disc is written at the rate asked, whatever the
project says (real ffmpeg, x264 and ``bdmvkit``).

The three rates of ``DISC_RATES`` are what the writer accepts: the byte that ``index.bdmv`` and the
clip information files declare is the judge, the project file must stay as it was.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler import cli, i18n
from bdstyler.core.project_io import load_project, save_project
from bdstyler.core.settings import SettingsStore
from bdstyler.diagnostics import bdparse
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    Action,
    ActionKind,
    Button,
    FrameRate,
    Project,
    Rect,
    Title,
)

pytest.importorskip("bdmvkit")
pytest.importorskip("udfkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

#: What the application information of ``index.bdmv`` holds for each rate of a disc (the table
#: of the format: 1 is 23.976, 3 is 25, 4 is 29.97).
CODES = {FPS_23_976: 1, FPS_25: 3, FPS_29_97: 4}


@pytest.fixture(autouse=True)
def source_language() -> Iterator[None]:
    yield
    i18n.install(None)


@pytest.fixture(scope="module")
def film(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A film of three seconds, 640×360 at 23.976 pictures a second, with one sound."""
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    path = tmp_path_factory.mktemp("film") / "film.mkv"
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24000/1001:duration=3",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(path),
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=120)
    return path


def project_file(folder: Path, film: Path, rate: FrameRate) -> Path:
    """A project of one film and a menu that plays it, saved with ``rate`` as its disc rate."""
    project = Project.new("Cadence")
    project.disc.frame_rate = rate
    title = Title(name="Film", source_path=film)
    project.add_title(title)
    project.menus[0].elements.append(
        Button(
            id="play",
            label="Lire",
            rect=Rect(160, 300, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
    )
    path = folder / "cadence.bdstyler"
    save_project(project, path)
    return path


def run(*args: str | Path) -> int:
    store = SettingsStore(None, environ={})
    store.settings.language = "fr"
    return cli.main([str(arg) for arg in args], settings=store)


def declared_rate(disc: Path) -> int:
    """The rate code of the application information of ``index.bdmv``."""
    index = bdparse.parse_index((disc / "BDMV" / "index.bdmv").read_bytes())
    code: int = index["app_info"]["frame_rate"]
    return code


def clip_rate(disc: Path, number: int) -> str:
    """The video format and rate (one byte, in hex) that the information file of a clip declares."""
    data = (disc / "BDMV" / "CLIPINF" / f"{number:05d}.clpi").read_bytes()
    (video,) = [
        stream
        for stream in bdparse.parse_clpi(data)["programs"][0]["streams"]
        if stream["coding"] == "0x1B"
    ]
    return str(video["attr"][:2])


def inspect(disc: Path, capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    capsys.readouterr()
    assert run("inspect", disc) == cli.SUCCESS
    result: dict[str, Any] = json.loads(capsys.readouterr().out)
    return result


@pytest.mark.parametrize("rate", list(CODES), ids=lambda rate: rate.label)
def test_the_disc_is_written_at_the_rate_of_the_option(
    tmp_path: Path,
    film: Path,
    qapp: QApplication,
    rate: FrameRate,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # the project asks for another rate than the option: the option wins, for this command only
    saved = FPS_25 if rate != FPS_25 else FPS_23_976
    path = project_file(tmp_path, film, saved)
    before = path.read_bytes()
    disc = tmp_path / "disc"

    assert run("compile", path, "--out", disc, "--draft", "--frame-rate", rate.label) == 0

    assert declared_rate(disc) == CODES[rate]
    assert path.read_bytes() == before  # the project is not saved
    assert load_project(path).disc.frame_rate == saved
    result = inspect(disc, capsys)
    assert result["problems"] == [] and len(result["checks"]) >= 15


def test_a_fraction_is_the_same_rate_as_its_label(
    tmp_path: Path, film: Path, qapp: QApplication
) -> None:
    path = project_file(tmp_path, film, FPS_23_976)
    disc = tmp_path / "disc"
    assert run("compile", path, "--out", disc, "--draft", "--frame-rate", "30000/1001") == 0
    assert declared_rate(disc) == CODES[FPS_29_97]


def test_the_rate_of_the_project_is_the_one_of_the_disc_without_the_option(
    tmp_path: Path, film: Path, qapp: QApplication
) -> None:
    path = project_file(tmp_path, film, FPS_29_97)
    disc = tmp_path / "disc"
    assert run("compile", path, "--out", disc, "--draft") == 0
    assert declared_rate(disc) == CODES[FPS_29_97]
    assert clip_rate(disc, 1)[1] == "4"  # the low half of the byte is the rate


def test_a_project_saved_at_a_rate_the_writer_refuses_is_written_at_the_one_asked(
    tmp_path: Path, film: Path, qapp: QApplication, capsys: pytest.CaptureFixture[str]
) -> None:
    path = project_file(tmp_path, film, FrameRate(24))  # what the Android editor used to offer
    disc = tmp_path / "disc"
    assert run("compile", path, "--out", disc, "--draft") == cli.PROBLEMS  # nothing is written
    out = capsys.readouterr().out
    assert "Cadence de 24 i/s non prise en charge (23.976, 25 ou 29.97 seulement)" in out
    assert not disc.exists()

    assert run("compile", path, "--out", disc, "--draft", "--frame-rate", "25") == 0
    assert declared_rate(disc) == CODES[FPS_25]
    assert load_project(path).disc.frame_rate == FrameRate(24)  # still as it was saved


def test_a_rate_the_disc_cannot_have_writes_nothing(
    tmp_path: Path, film: Path, qapp: QApplication
) -> None:
    path = project_file(tmp_path, film, FPS_23_976)
    disc = tmp_path / "disc"
    for text in ("30", "50", "60000/1001"):
        status = run("compile", path, "--out", disc, "--draft", "--frame-rate", text)
        assert status == cli.PROBLEMS
        assert not disc.exists()
