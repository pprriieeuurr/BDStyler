"""``--video-format`` of ``validate``, ``compile`` and ``inspect --project``: the disc at another
video format than the project's (1080 or 720, EXPERIMENTAL), for one command, in memory only: the
rate and the menus follow as in the window, the project file is never written.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from bdstyler import cli
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.core import diagnosis
from bdstyler.core.project_io import load_project, save_project
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Project,
    VideoFormat,
)
from bdstyler.tasks import CancelCheck, ProgressCallback

from .disc_support import Writer, digest, warnings_of

#: What the command line says of a value that is no video format: one line, for any of them.
UNREADABLE = (
    "bdstyler-cli: format vidéo « {text} » incompris : 1080 ou 720 (1080p et 720p sont acceptés)"
)
EXPERIMENTAL = "Disque 720p : expérimental, essayé en partie sur une seule platine"


def formats_of(writer: Writer) -> list[VideoFormat]:
    return [plan.video_format for plan in writer.plans]


@pytest.fixture
def project_at_25(sample_project: Project, sample_media: Path) -> Path:
    """The sample project saved at 25 pictures a second (a 1080i disc)."""
    sample_project.disc.frame_rate = FPS_25
    path = sample_media / "a-25.bdstyler"
    save_project(sample_project, path)
    return path


@pytest.fixture
def project_720(sample_project: Project, sample_media: Path) -> Path:
    """The sample project as the application saves a 720 disc: its menus follow its format."""
    apply_video_format(sample_project, VideoFormat.HD_720)
    sample_project.disc.frame_rate = FPS_50
    path = sample_media / "en-720.bdstyler"
    save_project(sample_project, path)
    return path


class TestValidate:
    def test_the_project_is_judged_as_a_720_disc(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("validate", project_file, "--video-format", "720") == cli.SUCCESS
        (plan,) = writer.plans
        assert plan.video_format is VideoFormat.HD_720 and plan.frame_rate == FPS_23_976
        assert {(menu.width, menu.height) for menu in plan.menus} == {(1280, 720)}
        out = capsys.readouterr().out.splitlines()
        assert any(line.startswith(f"Avertissement : {EXPERIMENTAL}") for line in out)
        assert out[-1] == "Le projet peut être compilé."

    @pytest.mark.parametrize(
        ("text", "video_format"),
        [
            ("720", VideoFormat.HD_720),
            ("720p", VideoFormat.HD_720),
            ("720P", VideoFormat.HD_720),
            (" 720 ", VideoFormat.HD_720),
            ("1080", VideoFormat.HD_1080),
            ("1080p", VideoFormat.HD_1080),
            ("1080P", VideoFormat.HD_1080),
        ],
    )
    def test_the_formats_are_understood_with_or_without_the_p(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        text: str,
        video_format: VideoFormat,
    ) -> None:
        assert run_cli("validate", project_file, "--video-format", text) == cli.SUCCESS
        assert formats_of(writer) == [video_format]

    def test_a_1080_disc_has_no_note_and_is_judged_as_without_the_option(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("validate", project_file, "--json") == cli.SUCCESS
        plain = json.loads(capsys.readouterr().out)
        assert run_cli("validate", project_file, "--json", "--video-format", "1080") == cli.SUCCESS
        assert json.loads(capsys.readouterr().out) == plain
        assert formats_of(writer) == [VideoFormat.HD_1080] * 2

    def test_the_rate_follows_the_format_then_the_rate_of_the_option_is_applied(
        self, writer: Writer, project_at_25: Path, run_cli: Callable[..., int]
    ) -> None:
        # 25 pictures a second as 1080i is 50 as 720p; --frame-rate comes after the change
        assert run_cli("validate", project_at_25, "--video-format", "720") == cli.SUCCESS
        assert run_cli(
            "validate", project_at_25, "--video-format", "720", "--frame-rate", "59.94"
        ) == (cli.SUCCESS)
        assert run_cli("validate", project_at_25, "--frame-rate", "29.97") == cli.SUCCESS
        assert [plan.frame_rate for plan in writer.plans] == [FPS_50, FPS_59_94, FPS_29_97]
        assert formats_of(writer) == [VideoFormat.HD_720, VideoFormat.HD_720, VideoFormat.HD_1080]

    def test_the_options_can_be_given_in_either_order(
        self, writer: Writer, project_at_25: Path, run_cli: Callable[..., int]
    ) -> None:
        assert run_cli(
            "validate", project_at_25, "--frame-rate", "59.94", "--video-format", "720"
        ) == (cli.SUCCESS)
        assert writer.plans[-1].frame_rate == FPS_59_94

    @pytest.mark.parametrize("text", ["25", "29.97", "24"])
    def test_a_rate_of_a_1080_disc_is_refused_on_a_720_one_with_its_own_list(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        text: str,
    ) -> None:
        args = ("validate", project_file, "--video-format", "720", "--frame-rate", text)
        assert run_cli(*args) == cli.PROBLEMS
        out = capsys.readouterr().out.splitlines()
        assert out[0].startswith("Erreur : Cadence de ")
        assert out[0].endswith(" i/s non prise en charge (23.976, 50 ou 59.94 seulement).")
        assert out[-1] == "Le projet ne peut pas être compilé : 1 erreur."

    def test_a_rate_of_a_720_disc_is_still_refused_on_a_1080_one(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("validate", project_file, "--frame-rate", "50") == cli.PROBLEMS
        assert "(23.976, 25 ou 29.97 seulement)" in capsys.readouterr().out

    def test_a_720_project_goes_back_to_1080_with_the_option(
        self, writer: Writer, project_720: Path, run_cli: Callable[..., int]
    ) -> None:
        assert run_cli("validate", project_720) == cli.SUCCESS
        assert run_cli("validate", project_720, "--video-format", "1080") == cli.SUCCESS
        first, second = writer.plans
        assert first.video_format is VideoFormat.HD_720 and first.frame_rate == FPS_50
        assert second.video_format is VideoFormat.HD_1080 and second.frame_rate == FPS_25
        assert {(menu.width, menu.height) for menu in second.menus} == {(1920, 1080)}

    def test_the_json_says_the_same(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        warnings = warnings_of(project_file, run_cli, capsys, "--video-format", "720")
        assert [line for line in warnings if line.startswith(EXPERIMENTAL)]

    def test_the_refusal_follows_the_language(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        args = ("validate", project_file, "--video-format", "720", "--frame-rate", "25")
        assert run_cli(*args, language="en") == cli.PROBLEMS
        assert capsys.readouterr().out.splitlines()[0] == (
            "Error: Frame rate of 25 fps not supported (23.976, 50 or 59.94 only)."
        )

    @pytest.mark.parametrize(
        "text", ["abc", "", "480", "1080i", "720x1280", "7.20", "-720", "720 p", "0", "1e3"]
    )
    def test_a_value_that_is_no_format_is_one_line_and_status_2(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        text: str,
    ) -> None:
        assert run_cli("validate", project_file, "--video-format", text) == cli.UNUSABLE
        out, err = capsys.readouterr()
        assert out == "" and err.splitlines() == [UNREADABLE.format(text=text)]
        assert "Traceback" not in err and writer.plans == []

    def test_the_option_without_a_value_is_an_error_of_the_command_line(
        self, project_file: Path, run_cli: Callable[..., int], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("validate", project_file, "--video-format") == cli.UNUSABLE
        assert "--video-format" in capsys.readouterr().err

    def test_the_project_file_is_never_written(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        before = digest(project_file)
        for text in ("720", "720p", "1080", "abc"):
            run_cli("validate", project_file, "--video-format", text)
            run_cli(
                "validate", project_file, "--json", "--video-format", text, "--frame-rate", "50"
            )
        capsys.readouterr()
        assert digest(project_file) == before
        saved = load_project(project_file)
        assert (
            saved.disc.frame_rate == FPS_23_976 and saved.disc.video_format is VideoFormat.HD_1080
        )

    def test_nothing_is_left_from_one_command_to_the_next(
        self, writer: Writer, project_file: Path, run_cli: Callable[..., int]
    ) -> None:
        for args in (["--video-format", "720"], [], ["--video-format", "1080"], []):
            assert run_cli("validate", project_file, *args) == cli.SUCCESS
        assert formats_of(writer) == [VideoFormat.HD_1080] * 4 or formats_of(writer)[0] is (
            VideoFormat.HD_720
        )
        assert formats_of(writer) == [
            VideoFormat.HD_720, VideoFormat.HD_1080, VideoFormat.HD_1080, VideoFormat.HD_1080,
        ]  # fmt: skip

    def test_an_unreadable_project_is_said_before_the_option(
        self, writer: Writer, tmp_path: Path, run_cli: Callable[..., int], capsys: Any
    ) -> None:
        assert run_cli("validate", tmp_path / "absent.bdstyler", "--video-format", "abc") == 2
        assert "impossible d'ouvrir" in capsys.readouterr().err


class TestInspect:
    """``inspect --project`` compares a disc with what the project asks: the project is read as
    ``compile`` read it, with the same options.
    """

    @pytest.fixture
    def expected(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[Any]:
        """What the diagnosis is asked to compare the disc with (the reading is simulated)."""
        asked: list[Any] = []

        def diagnose(path: Path, **kwargs: Any) -> diagnosis.Diagnosis:
            asked.append(kwargs["expected"])
            return diagnosis.Diagnosis(path=path, kind="folder", disc={}, compared=True)

        monkeypatch.setattr(cli.diagnosis, "diagnose", diagnose)
        (tmp_path / "BDMV").mkdir()
        return asked

    def video_of(self, asked: list[Any]) -> tuple[int, int] | None:
        video: tuple[int, int] | None = asked[-1].video  # (video format code, frame rate code)
        return video

    def test_a_1080_project_asks_for_no_video_format_judgment(
        self, expected: list[Any], project_file: Path, tmp_path: Path, run_cli: Callable[..., int]
    ) -> None:
        assert run_cli("inspect", tmp_path, "--project", project_file) == cli.SUCCESS
        assert self.video_of(expected) is None

    def test_the_options_make_the_project_a_720_disc_as_compile_made_it(
        self, expected: list[Any], project_file: Path, tmp_path: Path, run_cli: Callable[..., int]
    ) -> None:
        args = ("inspect", tmp_path, "--project", project_file)
        assert run_cli(*args, "--video-format", "720", "--frame-rate", "50") == cli.SUCCESS
        assert self.video_of(expected) == (5, 6)
        assert run_cli(*args, "--video-format", "720", "--frame-rate", "59.94") == cli.SUCCESS
        assert self.video_of(expected) == (5, 7)
        assert run_cli(*args, "--video-format", "720") == cli.SUCCESS
        assert self.video_of(expected) == (5, 1)

    def test_a_project_that_is_a_720_disc_by_itself_needs_no_option(
        self, expected: list[Any], project_720: Path, tmp_path: Path, run_cli: Callable[..., int]
    ) -> None:
        assert run_cli("inspect", tmp_path, "--project", project_720) == cli.SUCCESS
        assert self.video_of(expected) == (5, 6)
        # and the option can take it back to 1080
        args = ("inspect", tmp_path, "--project", project_720, "--video-format", "1080")
        assert run_cli(*args) == cli.SUCCESS
        assert self.video_of(expected) is None

    def test_the_frame_rate_alone_is_applied_too(
        self, expected: list[Any], project_720: Path, tmp_path: Path, run_cli: Callable[..., int]
    ) -> None:
        args = ("inspect", tmp_path, "--project", project_720, "--frame-rate", "23.976")
        assert run_cli(*args) == cli.SUCCESS
        assert self.video_of(expected) == (5, 1)

    @pytest.mark.parametrize("option", [["--video-format", "720"], ["--frame-rate", "50"]])
    def test_an_option_without_a_project_says_what_it_needs(
        self,
        expected: list[Any],
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        option: list[str],
    ) -> None:
        assert run_cli("inspect", tmp_path, *option) == cli.UNUSABLE
        out, err = capsys.readouterr()
        assert out == "" and err.splitlines() == [
            "bdstyler-cli: --video-format et --frame-rate disent ce que le projet demande : "
            "ils n'ont de sens qu'avec --project."
        ]
        assert expected == []

    def test_a_value_that_is_no_format_is_said_before_the_reading(
        self,
        expected: list[Any],
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("inspect", tmp_path, "--project", project_file, "--video-format", "x") == 2
        assert capsys.readouterr().err.splitlines() == [UNREADABLE.format(text="x")]
        assert expected == []

    def test_the_project_file_is_never_written(
        self, expected: list[Any], project_file: Path, tmp_path: Path, run_cli: Callable[..., int]
    ) -> None:
        before = digest(project_file)
        args = ("inspect", tmp_path, "--project", project_file, "--video-format", "720")
        assert run_cli(*args, "--frame-rate", "50") == cli.SUCCESS
        assert digest(project_file) == before


class TestHelp:
    @pytest.mark.parametrize("command", ["validate", "compile", "inspect"])
    def test_the_option_is_listed(
        self, command: str, run_cli: Callable[..., int], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli(command, "--help") == cli.SUCCESS
        text = " ".join(capsys.readouterr().out.split())
        assert "--video-format FORMAT" in text and "1080 ou 720" in text
        assert "--frame-rate CADENCE" in text

    @pytest.mark.parametrize("command", ["validate", "compile"])
    def test_it_says_experimental_and_in_memory_only(
        self, command: str, run_cli: Callable[..., int], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli(command, "--help") == cli.SUCCESS
        text = " ".join(capsys.readouterr().out.split())
        assert "pour cette commande seulement, le projet n'est pas modifié" in text
        assert "EXPÉRIMENTAL, essayé en partie sur une seule platine, à 50 i/s" in text
        assert "1280×720" in text and "23.976, 50 ou 59.94" in text

    @pytest.mark.parametrize("command", ["validate", "compile"])
    def test_it_is_in_the_language_of_the_interface(
        self, command: str, run_cli: Callable[..., int], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli(command, "--help", language="en") == cli.SUCCESS
        text = " ".join(capsys.readouterr().out.split())
        assert "--video-format FORMAT" in text
        assert "video format of the disc for this command only" in text
        assert "EXPERIMENTAL" in text

    def test_the_module_says_it(self) -> None:
        text = " ".join((cli.__doc__ or "").split())
        assert "--video-format FORMAT" in text and "experimental" in text
        assert (
            "inspect DISC [--project PROJECT [--video-format FORMAT] [--frame-rate RATE]]" in text
        )


class TestCompile:
    @pytest.fixture(autouse=True)
    def qt(self, qapp: QApplication) -> None:
        """The menus are drawn by Qt: the application of the session, which has a font."""

    @dataclasses.dataclass
    class Looking(Writer):
        """The pretend writer, that looks at the images of the menus it is given."""

        sizes: list[tuple[int, int]] = dataclasses.field(default_factory=list)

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
            for menu in plan.menus:
                size = QImage(str(assets_dir / menu.background)).size()
                self.sizes.append((size.width(), size.height()))
            return super().write(plan, assets_dir, out_dir, options=options)

    @pytest.fixture
    def looking(self, monkeypatch: pytest.MonkeyPatch) -> Looking:
        fake = self.Looking()
        monkeypatch.setattr(cli, "default_writer", lambda: fake)
        monkeypatch.setattr(cli, "default_iso_backend", lambda: None)
        return fake

    def test_the_menus_are_drawn_at_the_frame_of_a_720_disc(
        self, looking: Looking, project_file: Path, tmp_path: Path, run_cli: Callable[..., int]
    ) -> None:
        disc = tmp_path / "DISQUE"
        args = (
            "compile",
            project_file,
            "--out",
            disc,
            "--video-format",
            "720",
            "--frame-rate",
            "50",
        )
        assert run_cli(*args) == cli.SUCCESS
        assert (disc / "BDMV" / "index.bdmv").is_file()
        (plan,) = looking.plans[-1:]
        assert plan.video_format is VideoFormat.HD_720 and plan.frame_rate == FPS_50
        assert looking.sizes == [(1280, 720)] * len(plan.menus) and looking.sizes
        # a button is placed on the frame of the disc
        assert all(
            button.rect.x + button.rect.width <= 1280 and button.rect.y + button.rect.height <= 720
            for menu in plan.menus
            for button in menu.buttons
        )

    def test_without_the_option_the_menus_are_1920x1080_as_they_always_were(
        self, looking: Looking, project_file: Path, tmp_path: Path, run_cli: Callable[..., int]
    ) -> None:
        assert run_cli("compile", project_file, "--out", tmp_path / "A") == cli.SUCCESS
        assert looking.plans[-1].video_format is VideoFormat.HD_1080
        assert set(looking.sizes) == {(1920, 1080)}

    def test_the_project_file_is_not_written_and_the_next_command_starts_from_it(
        self, looking: Looking, project_file: Path, tmp_path: Path, run_cli: Callable[..., int]
    ) -> None:
        before = digest(project_file)
        args = ("compile", project_file, "--out", tmp_path / "A", "--video-format", "720p")
        assert run_cli(*args) == cli.SUCCESS
        assert digest(project_file) == before
        assert run_cli("compile", project_file, "--out", tmp_path / "B") == cli.SUCCESS
        assert [plan.video_format for plan in looking.plans if plan.video_format][-1] is (
            VideoFormat.HD_1080
        )
        assert load_project(project_file).disc.video_format is VideoFormat.HD_1080

    def test_a_rate_that_a_720_disc_refuses_writes_nothing(
        self,
        looking: Looking,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        disc = tmp_path / "DISQUE"
        args = (
            "compile",
            project_file,
            "--out",
            disc,
            "--video-format",
            "720",
            "--frame-rate",
            "25",
        )
        assert run_cli(*args) == cli.PROBLEMS
        out = capsys.readouterr().out.splitlines()
        assert len(out) == 1 and out[0].endswith("(23.976, 50 ou 59.94 seulement).")
        assert not disc.exists() and looking.sizes == []

    @pytest.mark.parametrize("text", ["abc", "", "480"])
    def test_a_value_that_is_no_format_is_said_before_anything_starts(
        self,
        looking: Looking,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        text: str,
    ) -> None:
        disc = tmp_path / "DISQUE"
        assert run_cli("compile", project_file, "--out", disc, "--video-format", text) == 2
        out, err = capsys.readouterr()
        assert out == "" and err.splitlines() == [UNREADABLE.format(text=text)]
        assert looking.plans == [] and not disc.exists()
