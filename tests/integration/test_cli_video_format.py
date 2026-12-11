"""``bdstyler-cli compile --video-format`` for real (real ffmpeg, x264 and ``bdmvkit``).
EXPERIMENTAL, never tried on a player.

The option turns the project into a disc of the other format in memory, for this command only:
the project file is never written, the frame rate follows the format unless ``--frame-rate`` says
otherwise, and a rate that the format refuses writes nothing. The judge is what the disc declares
(the application information of ``index.bdmv``, the first byte of the video attributes of the clip
information files and of the PlayLists, the plane of the IG stream of the menu).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler import cli
from bdstyler.core.project_io import load_project
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_50,
    FPS_59_94,
    FrameRate,
    VideoFormat,
)

from .disc720_support import (
    RATE_CODES,
    declared,
    first_bytes,
    inspected,
    project_file,
    run,
    source,
    stream_values,
)

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]


@pytest.fixture(scope="module")
def film(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A real 1280×720 movie at 50 pictures a second, three seconds, with one sound."""
    return source(tmp_path_factory.mktemp("film-cli-720"), rate="50")


class TestFromAProjectThatIs1080:
    def test_the_option_and_the_rate_make_a_720p50_disc_and_the_project_is_untouched(
        self, tmp_path: Path, film: Path, qapp: QApplication, capsys: pytest.CaptureFixture[str]
    ) -> None:
        project = project_file(tmp_path, film, rate=FPS_25)  # saved as a 1080 disc at 25
        before = project.read_bytes()
        disc = tmp_path / "disc"

        args = ("--video-format", "720", "--frame-rate", "50")
        assert run("compile", project, "--out", disc, "--draft", *args) == cli.SUCCESS

        assert project.read_bytes() == before  # the project file is never written
        saved = load_project(project)
        assert saved.disc.video_format is VideoFormat.HD_1080 and saved.disc.frame_rate == FPS_25
        found = declared(disc)
        assert found["index"] == (5, 6)
        assert found["clips"] == {"00001": {(5, 6)}, "00002": {(5, 6)}}
        assert found["menus"] == {"00002": (1280, 720, 6)}
        assert set(first_bytes(disc).values()) == {0x56}
        values = stream_values(
            disc / "BDMV" / "STREAM" / "00001.m2ts", "width", "height", "r_frame_rate"
        )
        assert (values["width"], values["height"], values["r_frame_rate"]) == (
            "1280",
            "720",
            "50/1",
        )
        assert (
            inspected(disc, capsys, "--project", project, *args, expect=cli.SUCCESS)["problems"]
            == []
        )

    def test_the_frame_rate_follows_the_format_when_none_is_asked(
        self, tmp_path: Path, film: Path, qapp: QApplication
    ) -> None:
        # 25 is the 1080 rate of the cadence of 50: the 720 disc is written at 50
        project = project_file(tmp_path, film, rate=FPS_25)
        disc = tmp_path / "disc"
        assert (
            run("compile", project, "--out", disc, "--draft", "--video-format", "720")
            == cli.SUCCESS
        )
        assert declared(disc)["index"] == (5, 6)

    @pytest.mark.parametrize("text", ["720", "720p", "720P", " 720 "])
    def test_the_spellings_of_the_format_write_the_same_disc(
        self, tmp_path: Path, film: Path, qapp: QApplication, text: str
    ) -> None:
        project = project_file(tmp_path, film, rate=FPS_23_976)
        disc = tmp_path / "disc"
        assert (
            run("compile", project, "--out", disc, "--draft", "--video-format", text) == cli.SUCCESS
        )
        # 23.976 is a rate of both formats: it stays, with the format 5
        assert declared(disc)["index"] == (5, RATE_CODES["23.976"])

    def test_59_94_is_the_rate_code_7(self, tmp_path: Path, film: Path, qapp: QApplication) -> None:
        project = project_file(tmp_path, film, rate=FPS_25)
        disc = tmp_path / "disc"
        args = ("--video-format", "720p", "--frame-rate", FPS_59_94.label)
        assert run("compile", project, "--out", disc, "--draft", *args) == cli.SUCCESS
        assert declared(disc)["index"] == (5, RATE_CODES["59.94"])
        assert set(first_bytes(disc).values()) == {0x57}

    @pytest.mark.parametrize("rate", [FPS_25, FrameRate(30000, 1001)], ids=lambda r: r.label)
    def test_a_1080_rate_is_refused_and_nothing_is_written(
        self,
        tmp_path: Path,
        film: Path,
        qapp: QApplication,
        capsys: pytest.CaptureFixture[str],
        rate: FrameRate,
    ) -> None:
        project = project_file(tmp_path, film, rate=FPS_23_976)
        disc = tmp_path / "disc"
        capsys.readouterr()
        args = ("--video-format", "720", "--frame-rate", rate.label)
        assert run("compile", project, "--out", disc, "--draft", *args) == cli.PROBLEMS
        out = capsys.readouterr().out
        assert "23.976, 50 ou 59.94 seulement" in out
        assert not disc.exists()


class TestFromAProjectThatIs720:
    def test_the_option_brings_it_back_to_a_1080_disc(
        self, tmp_path: Path, film: Path, qapp: QApplication
    ) -> None:
        project = project_file(tmp_path, film, rate=FPS_50, video_format=VideoFormat.HD_720)
        before = project.read_bytes()
        disc = tmp_path / "disc"
        args = ("--video-format", "1080", "--frame-rate", "25")
        assert run("compile", project, "--out", disc, "--draft", *args) == cli.SUCCESS
        assert project.read_bytes() == before
        assert load_project(project).disc.video_format is VideoFormat.HD_720
        found = declared(disc)
        assert found["index"] == (4, 3)  # 1080i, 25: the format 4, not the 6 of 1080p
        assert found["menus"] == {"00002": (1920, 1080, 3)}
        assert set(first_bytes(disc).values()) == {0x43}
        values = stream_values(disc / "BDMV" / "STREAM" / "00001.m2ts", "width", "height")
        assert (values["width"], values["height"]) == ("1920", "1080")

    def test_without_the_option_it_is_written_as_it_is_saved(
        self, tmp_path: Path, film: Path, qapp: QApplication
    ) -> None:
        project = project_file(tmp_path, film, rate=FPS_50, video_format=VideoFormat.HD_720)
        disc = tmp_path / "disc"
        assert run("compile", project, "--out", disc, "--draft") == cli.SUCCESS
        assert declared(disc)["index"] == (5, 6)


class TestInspectOfARealDisc:
    def test_the_disc_alone_has_no_problem_and_the_project_says_what_it_is_not(
        self, tmp_path: Path, film: Path, qapp: QApplication, capsys: pytest.CaptureFixture[str]
    ) -> None:
        project = project_file(tmp_path, film, rate=FPS_50, video_format=VideoFormat.HD_720)
        disc = tmp_path / "disc"
        assert run("compile", project, "--out", disc, "--draft") == cli.SUCCESS

        assert inspected(disc, capsys, expect=cli.SUCCESS)["problems"] == []
        # compared with the same project as a 1080 disc, the disc differs: said, not crashed
        asked_1080 = inspected(
            disc, capsys, "--project", project, "--video-format", "1080", expect=cli.PROBLEMS
        )
        assert asked_1080["problems"]
