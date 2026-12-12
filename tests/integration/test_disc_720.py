"""A 720 disc written for real (EXPERIMENTAL, never tried on a player): real ffmpeg, x264 and
``bdmvkit``, the draft preset.

The judge is the disc itself: what ffprobe says of the clips, and what the independent parser
(:mod:`bdstyler.diagnostics.bdparse`) reads in ``index.bdmv``, the clip information files, the
PlayLists and the IG streams of the menus. A 720 disc declares the video format 5 and the rate
code 1, 6 or 7 everywhere, its menus are 1280×720, and a 1080 disc written the same way still
declares the format 6.

This does not prove that a player plays it: nothing here has been tried on one.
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
    Deinterlace,
    VideoFormat,
)

from .disc720_support import (
    RATE_CODES,
    declared,
    first_bytes,
    inspected,
    pgs_sizes,
    project_file,
    run,
    source,
    stream_values,
)
from .interlace_support import field_count, interlaced_source, write_disc

pytest.importorskip("bdmvkit")
pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("real_tools")]

RATES = {"23.976": FPS_23_976, "50": FPS_50, "59.94": FPS_59_94}


@pytest.fixture(scope="module")
def films(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Real 1280×720 movies, one for each rate of a 720 disc."""
    root = tmp_path_factory.mktemp("films-720")
    return {
        "23.976": source(root, rate="24000/1001"),
        "50": source(root, rate="50"),
        "59.94": source(root, rate="60000/1001"),
    }


@pytest.fixture(scope="module")
def disc_50(
    tmp_path_factory: pytest.TempPathFactory, films: dict[str, Path], qapp: QApplication
) -> tuple[Path, Path]:
    """A 720p50 disc compiled once, with the project that made it: (disc, project file)."""
    root = tmp_path_factory.mktemp("disc-720p50")
    project = project_file(root, films["50"], rate=FPS_50, video_format=VideoFormat.HD_720)
    disc = root / "disc"
    assert run("compile", project, "--out", disc, "--draft") == cli.SUCCESS
    return disc, project


class TestA720p50Disc:
    def test_the_clips_are_1280x720_at_50_progressive_pictures_a_second(
        self, disc_50: tuple[Path, Path]
    ) -> None:
        disc, _ = disc_50
        for number in (1, 2):  # the movie, then its menu
            clip = disc / "BDMV" / "STREAM" / f"{number:05d}.m2ts"
            values = stream_values(clip, "width", "height", "r_frame_rate", "level", "field_order")
            assert values["width"] == "1280" and values["height"] == "720", clip.name
            assert values["r_frame_rate"] == "50/1", clip.name
            assert values["level"] == "41", clip.name  # High@4.1 holds 720p at 60 pictures
            assert values["field_order"] == "progressive", clip.name

    def test_every_file_declares_the_video_format_5_and_the_rate_code_6(
        self, disc_50: tuple[Path, Path]
    ) -> None:
        found = declared(disc_50[0])
        assert found["index"] == (5, 6)
        assert found["clips"] == {"00001": {(5, 6)}, "00002": {(5, 6)}}
        assert found["playlists"] and all(
            codes == {(5, 6)} for codes in found["playlists"].values()
        )
        assert found["menus"] == {"00002": (1280, 720, 6)}  # the plane of the IG stream
        assert set(first_bytes(disc_50[0]).values()) == {0x56}

    def test_the_judges_find_nothing_to_say_with_the_project_as_it_was_compiled(
        self, disc_50: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
    ) -> None:
        disc, project = disc_50
        result = inspected(disc, capsys, "--project", project, expect=cli.SUCCESS)
        assert result["problems"] == []
        texts = [check["text"] for check in result["checks"]]
        assert "index.bdmv: video format 5 rate 6 (expected format 5 rate 6)" in texts
        assert any(
            text.startswith("clip 00001: video attributes format 5 rate 6") for text in texts
        )
        assert any(
            text.startswith("00001.mpls: video attributes format 5 rate 6") for text in texts
        )
        assert "clip 00002: menu frame rate code 6 (expected 6)" in texts
        assert all(check["ok"] for check in result["checks"])

    def test_the_disc_alone_has_no_problem(
        self, disc_50: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
    ) -> None:
        result = inspected(disc_50[0], capsys, expect=cli.SUCCESS)
        assert result["problems"] == [] and len(result["checks"]) >= 15

    def test_a_project_that_does_not_know_it_is_720_finds_the_mismatch_and_does_not_crash(
        self,
        disc_50: tuple[Path, Path],
        tmp_path: Path,
        films: dict[str, Path],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # the same film in a project that asks for a 1080 disc: what the disc holds is not it
        disc, _ = disc_50
        plain = project_file(tmp_path, films["50"], rate=FPS_23_976)
        result = inspected(disc, capsys, "--project", plain, expect=cli.PROBLEMS)
        assert result["problems"], "a 720 disc that a 1080 project is compared with must differ"
        assert any("1280" in problem or "720" in problem for problem in result["problems"])

    def test_the_options_of_compile_make_inspect_agree_with_a_project_that_is_1080(
        self,
        disc_50: tuple[Path, Path],
        tmp_path: Path,
        films: dict[str, Path],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        disc, _ = disc_50
        plain = project_file(tmp_path, films["50"], rate=FPS_23_976)  # saved as a 1080 project
        options = ("--video-format", "720", "--frame-rate", "50")
        result = inspected(disc, capsys, "--project", plain, *options, expect=cli.SUCCESS)
        assert result["problems"] == []

    def test_the_work_folder_is_gone_and_the_folder_is_complete(
        self, disc_50: tuple[Path, Path]
    ) -> None:
        disc, _ = disc_50
        assert [p.name for p in disc.iterdir() if p.name.startswith(".bdstyler-work")] == []
        assert sorted(p.name for p in (disc / "BDMV" / "STREAM").iterdir()) == [
            "00001.m2ts",
            "00002.m2ts",
        ]
        assert (disc / "BDMV" / "index.bdmv").is_file()

    def test_the_project_file_is_as_it_was_saved(
        self, disc_50: tuple[Path, Path], tmp_path: Path
    ) -> None:
        _, project = disc_50
        saved = load_project(project)
        assert saved.disc.video_format is VideoFormat.HD_720 and saved.disc.frame_rate == FPS_50


class TestTheOtherRates:
    @pytest.mark.parametrize("rate", ["23.976", "59.94"])
    def test_the_rate_code_follows_the_rate(
        self,
        tmp_path: Path,
        films: dict[str, Path],
        qapp: QApplication,
        capsys: pytest.CaptureFixture[str],
        rate: str,
    ) -> None:
        project = project_file(
            tmp_path, films[rate], rate=RATES[rate], video_format=VideoFormat.HD_720
        )
        disc = tmp_path / "disc"
        assert run("compile", project, "--out", disc, "--draft") == cli.SUCCESS
        code = RATE_CODES[rate]
        found = declared(disc)
        assert found["index"] == (5, code)
        assert all(
            codes == {(5, code)}
            for codes in (*found["clips"].values(), *found["playlists"].values())
        )
        assert {menu[2] for menu in found["menus"].values()} == {code}
        clip = disc / "BDMV" / "STREAM" / "00001.m2ts"
        expected = {"23.976": "24000/1001", "59.94": "60000/1001"}[rate]
        assert stream_values(clip, "r_frame_rate")["r_frame_rate"] == expected
        assert stream_values(clip, "level")["level"] == "41"
        assert inspected(disc, capsys, "--project", project)["problems"] == []

    def test_the_options_of_the_command_line_make_the_same_disc_from_a_1080_project(
        self,
        tmp_path: Path,
        films: dict[str, Path],
        qapp: QApplication,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        project = project_file(tmp_path, films["59.94"], rate=FPS_23_976)  # a 1080 project
        before = project.read_bytes()
        disc = tmp_path / "disc"
        args = ("compile", project, "--out", disc, "--draft")
        assert run(*args, "--video-format", "720", "--frame-rate", "59.94") == cli.SUCCESS
        assert declared(disc)["index"] == (5, 7)
        assert project.read_bytes() == before  # the project is not saved
        assert load_project(project).disc.video_format is VideoFormat.HD_1080

    def test_a_disc_at_25_goes_to_50_with_the_format_alone(
        self,
        tmp_path: Path,
        films: dict[str, Path],
        qapp: QApplication,
    ) -> None:
        # 25 pictures a second as 1080i is 50 as 720p: the rate follows the format
        project = project_file(tmp_path, films["50"], rate=FPS_25)
        disc = tmp_path / "disc"
        assert run("compile", project, "--out", disc, "--draft", "--video-format", "720") == 0
        assert declared(disc)["index"] == (5, 6)

    def test_a_rate_that_a_720_disc_does_not_have_writes_nothing(
        self, tmp_path: Path, films: dict[str, Path], qapp: QApplication
    ) -> None:
        project = project_file(tmp_path, films["50"], rate=FPS_23_976)
        disc = tmp_path / "disc"
        for text in ("25", "29.97", "24", "30", "60"):
            status = run(
                "compile", project, "--out", disc, "--draft",
                "--video-format", "720", "--frame-rate", text,
            )  # fmt: skip
            assert status == cli.PROBLEMS
            assert not disc.exists()


class TestAThousandEightyControl:
    def test_a_1080_disc_still_declares_the_video_format_6(
        self, tmp_path: Path, qapp: QApplication, capsys: pytest.CaptureFixture[str]
    ) -> None:
        film = source(tmp_path, rate="24000/1001", size="1920x1080")
        project = project_file(tmp_path, film, rate=FPS_23_976)
        disc = tmp_path / "disc"
        assert run("compile", project, "--out", disc, "--draft") == cli.SUCCESS
        found = declared(disc)
        assert found["index"] == (6, 1)
        assert found["clips"] == {"00001": {(6, 1)}, "00002": {(6, 1)}}
        assert found["menus"] == {"00002": (1920, 1080, 1)}
        assert set(first_bytes(disc).values()) == {0x61}
        clip = disc / "BDMV" / "STREAM" / "00001.m2ts"
        values = stream_values(clip, "width", "height", "r_frame_rate")
        assert (values["width"], values["height"], values["r_frame_rate"]) == (
            "1920", "1080", "24000/1001",
        )  # fmt: skip
        result = inspected(disc, capsys, "--project", project, expect=cli.SUCCESS)
        assert result["problems"] == []
        # nothing of a 720 disc is judged: the list of the checks has none of its own
        assert not [c for c in result["checks"] if "video format" in c["text"]]


class TestTheSources:
    def test_a_1080_source_is_fitted_into_the_720_frame(
        self, tmp_path: Path, qapp: QApplication
    ) -> None:
        film = source(tmp_path, rate="24000/1001", size="1920x1080")
        project = project_file(tmp_path, film, rate=FPS_23_976, video_format=VideoFormat.HD_720)
        disc = tmp_path / "disc"
        assert run("compile", project, "--out", disc, "--draft") == cli.SUCCESS
        clip = disc / "BDMV" / "STREAM" / "00001.m2ts"
        values = stream_values(clip, "width", "height")
        assert (values["width"], values["height"]) == ("1280", "720")

    def test_an_interlaced_source_is_deinterlaced_onto_a_720p50_disc(self, tmp_path: Path) -> None:
        # a disc with no menu at all, written by the writer itself: the folder is complete
        film = interlaced_source(tmp_path / "entrelace.mkv", order="tff")
        plan, disc = write_disc(
            tmp_path, {"Film": (film, Deinterlace.ON)}, FPS_50, video_format=VideoFormat.HD_720
        )
        assert plan.video_format is VideoFormat.HD_720 and plan.menus == ()
        clip = disc / "BDMV" / "STREAM" / "00001.m2ts"
        values = stream_values(clip, "width", "height", "r_frame_rate", "field_order")
        assert (values["width"], values["height"], values["r_frame_rate"]) == (
            "1280",
            "720",
            "50/1",
        )
        assert values["field_order"] == "progressive"
        assert field_count(clip).mostly_progressive()  # no comb
        assert declared(disc)["index"] == (5, 6) and declared(disc)["menus"] == {}


class TestSubtitles:
    SRT = "1\n00:00:00,500 --> 00:00:02,000\nUne ligne\n\n2\n00:00:02,100 --> 00:00:02,900\nDeux\n"

    def test_a_subtitle_track_is_drawn_for_the_frame_of_the_disc(
        self, tmp_path: Path, films: dict[str, Path], qapp: QApplication
    ) -> None:
        srt = tmp_path / "film.fr.srt"
        srt.write_text(self.SRT, encoding="utf-8")
        project = project_file(
            tmp_path, films["50"], rate=FPS_50, video_format=VideoFormat.HD_720, subtitles=srt
        )
        disc = tmp_path / "disc"
        assert run("compile", project, "--out", disc, "--draft") == cli.SUCCESS
        sizes = pgs_sizes(disc / "BDMV" / "STREAM" / "00001.m2ts", tmp_path)
        assert sizes and set(sizes) == {(1280, 720)}

    def test_it_is_still_for_1920x1080_on_a_1080_disc(
        self, tmp_path: Path, qapp: QApplication
    ) -> None:
        film = source(tmp_path, rate="24000/1001", size="1920x1080")
        srt = tmp_path / "film.fr.srt"
        srt.write_text(self.SRT, encoding="utf-8")
        project = project_file(tmp_path, film, rate=FPS_23_976, subtitles=srt)
        disc = tmp_path / "disc"
        assert run("compile", project, "--out", disc, "--draft") == cli.SUCCESS
        sizes = pgs_sizes(disc / "BDMV" / "STREAM" / "00001.m2ts", tmp_path)
        assert sizes and set(sizes) == {(1920, 1080)}
