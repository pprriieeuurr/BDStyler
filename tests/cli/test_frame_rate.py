"""``--frame-rate`` of ``validate`` and ``compile``: the disc at another frame rate than the
project's, for one command, with the refusals of the disc writer and without touching the file.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler import cli
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.project_io import load_project, save_project
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    AudioStreamInfo,
    FrameRate,
    MediaInfo,
    Project,
    VideoStreamInfo,
)
from bdstyler.tasks import CancelCheck, ProgressCallback

#: What the command line says of a value that is no frame rate: the same line for any of them.
UNREADABLE = "bdstyler-cli: cadence « {rate} » incomprise : un nombre d'images par seconde"


@dataclasses.dataclass
class Writer:
    """A disc writer that writes a pretend disc and keeps the plans it was given. It refuses what
    the real one refuses (``BdmvkitWriter.unsupported``): the sentences are the real ones.
    """

    name: str = "faux"
    plans: list[DiscPlan] = dataclasses.field(default_factory=list)

    def missing_requirements(self) -> list[str]:
        return []

    def unsupported(self, plan: DiscPlan) -> list[str]:
        self.plans.append(plan)
        return BdmvkitWriter().unsupported(plan)

    def size_bound(self, plan: DiscPlan) -> int | None:
        return 1_000_000_000

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        return None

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
        (out_dir / "BDMV" / "STREAM").mkdir(parents=True)
        (out_dir / "BDMV" / "index.bdmv").write_bytes(b"INDX0200")
        return WriteResult(disc_dir=out_dir, clips=(), warnings=())

    @property
    def rates(self) -> list[FrameRate]:
        """The frame rate of each plan that was judged or written, in order."""
        return [plan.frame_rate for plan in self.plans]


@pytest.fixture
def writer(monkeypatch: pytest.MonkeyPatch) -> Writer:
    fake = Writer()
    monkeypatch.setattr(cli, "default_writer", lambda: fake)
    monkeypatch.setattr(cli, "default_iso_backend", lambda: None)
    return fake


def media(rate: FrameRate) -> MediaInfo:
    """A phone video at ``rate``, analysed: the plan can say what becomes of it."""
    return MediaInfo(
        path=Path("films/demo.mkv"),
        container="matroska,webm",
        duration_ms=3_600_000,  # the chapters of the sample are inside
        video=VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=rate),
        audio=[AudioStreamInfo(codec="aac", channels=2)],
    )


@pytest.fixture
def project_file(sample_project: Project, sample_media: Path) -> Path:
    """The sample project, at 23.976, whose film was filmed at 25."""
    sample_project.titles[0].media = media(FPS_25)
    path = sample_media / "demo.bdstyler"
    save_project(sample_project, path)
    return path


def digest(path: Path) -> tuple[str, int]:
    """What proves that a file was not written: its bytes and its time."""
    return hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns


def warnings_of(project: Path, run_cli: Callable[..., int], capsys: Any, *args: str) -> list[str]:
    assert run_cli("validate", project, "--json", *args) == cli.SUCCESS
    return list(json.loads(capsys.readouterr().out)["warnings"])


class TestValidate:
    def test_the_project_is_judged_at_the_rate_asked(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("validate", project_file, "--frame-rate", "25") == cli.SUCCESS
        assert writer.rates == [FPS_25]
        assert capsys.readouterr().out.splitlines()[-1] == "Le projet peut être compilé."

    def test_a_video_at_that_rate_is_no_longer_converted(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # the film was filmed at 25: on the disc of the project (23.976) it is converted, on a
        # disc at 25 it is not; the disc itself is told to be 1080i, not tried on a player
        own = warnings_of(project_file, run_cli, capsys)
        at_25 = warnings_of(project_file, run_cli, capsys, "--frame-rate", "25")
        assert writer.rates == [FPS_23_976, FPS_25]
        (gone,) = set(own) - set(at_25)
        assert "Film" in gone and "25" in gone and "23.976" in gone
        (declared,) = set(at_25) - set(own)
        assert "Disque à 25 i/s" in declared and "1080i" in declared and "non essayé" in declared
        # and the other way: a disc at 29.97 converts it too, in its own words
        at_30 = warnings_of(project_file, run_cli, capsys, "--frame-rate", "29.97")
        changed = set(at_30) - set(own)
        (converted,) = (line for line in changed if "Film" in line)
        assert "29.97" in converted
        (untried,) = changed - {converted}
        assert "Disque à 29.97 i/s" in untried and "1080i" in untried

    def test_a_disc_at_23_976_has_no_such_note(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # the fake writer: the real one needs ffmpeg and ffprobe, which four of the six test
        # jobs do not have (validate would then report them missing)
        assert not [line for line in warnings_of(project_file, run_cli, capsys) if "1080i" in line]
        assert writer.rates == [FPS_23_976]

    @pytest.mark.parametrize(
        ("text", "rate"),
        [
            ("23.976", FPS_23_976),
            ("24000/1001", FPS_23_976),
            ("25", FPS_25),
            ("25/1", FPS_25),
            ("29.97", FPS_29_97),
            ("30000/1001", FPS_29_97),
            (" 25 ", FPS_25),
        ],
    )
    def test_the_rates_of_a_disc_are_understood_as_a_number_or_a_fraction(
        self, writer: Writer, project_file: Path, run_cli: Callable[..., int], text: str, rate: Any
    ) -> None:
        assert run_cli("validate", project_file, "--frame-rate", text) == cli.SUCCESS
        assert writer.rates == [rate]

    @pytest.mark.parametrize(
        ("text", "label"),
        [
            ("24", "24"),
            ("30", "30.000"),  # 30 is not 29.97: no rounding of what the user wrote
            ("50", "50"),
            ("59.94", "59.94"),
            ("60000/1001", "59.94"),
            ("1e-3", "0.001"),
        ],
    )
    def test_a_rate_that_the_writer_refuses_is_refused_with_its_sentence(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        text: str,
        label: str,
    ) -> None:
        assert run_cli("validate", project_file, "--frame-rate", text) == cli.PROBLEMS
        out = capsys.readouterr().out.splitlines()
        assert out[0] == (
            f"Erreur : Cadence de {label} i/s non prise en charge (23.976, 25 ou 29.97 seulement)."
        )
        assert out[-1] == "Le projet ne peut pas être compilé : 1 erreur."

    def test_a_refused_rate_is_reported_by_the_json_like_any_blocking_issue(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("validate", project_file, "--json", "--frame-rate", "50") == cli.PROBLEMS
        result = json.loads(capsys.readouterr().out)
        assert result["ready"] is False
        assert result["errors"] == [
            "Cadence de 50 i/s non prise en charge (23.976, 25 ou 29.97 seulement)."
        ]

    def test_the_refusal_follows_the_language(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("validate", project_file, "--frame-rate", "24", language="en") == 1
        assert capsys.readouterr().out.splitlines()[0] == (
            "Error: Frame rate of 24 fps not supported (23.976, 25 or 29.97 only)."
        )

    def test_a_rate_the_project_already_holds_is_judged_as_before(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run_cli("validate", project_file, "--json") == cli.SUCCESS
        plain = json.loads(capsys.readouterr().out)
        assert run_cli("validate", project_file, "--json", "--frame-rate", "23.976") == 0
        assert json.loads(capsys.readouterr().out) == plain

    @pytest.mark.parametrize("held", [FPS_24, FPS_50])
    def test_a_project_that_holds_a_refused_rate_is_cured_by_the_option(
        self,
        writer: Writer,
        sample_project: Project,
        sample_media: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        held: FrameRate,
    ) -> None:
        # saved by an earlier Android application, or written by hand
        sample_project.disc.frame_rate = held
        path = sample_media / "ancien.bdstyler"
        save_project(sample_project, path)
        assert run_cli("validate", path) == cli.PROBLEMS
        assert "non prise en charge" in capsys.readouterr().out
        assert run_cli("validate", path, "--frame-rate", "25") == cli.SUCCESS
        assert run_cli("validate", path) == cli.PROBLEMS  # the file still holds it

    @pytest.mark.parametrize(
        "text",
        ["abc", "0", "-5", "1/0", "", "nan", "1e400", "1e-400", "1e-320", "25 fps", "25,5"],
    )
    def test_a_value_that_is_no_rate_is_one_line_and_status_2(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        text: str,
    ) -> None:
        assert run_cli("validate", project_file, "--frame-rate", text) == cli.UNUSABLE
        out, err = capsys.readouterr()
        assert out == ""
        assert err.splitlines() == [
            UNREADABLE.format(rate=text) + " (25, 29.97…) ou une fraction (30000/1001)"
        ]
        assert "Traceback" not in err and writer.plans == []

    def test_the_option_without_a_value_is_an_error_of_the_command_line(
        self, project_file: Path, run_cli: Callable[..., int], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli("validate", project_file, "--frame-rate") == cli.UNUSABLE
        assert "--frame-rate" in capsys.readouterr().err

    def test_the_project_file_is_never_written(
        self,
        writer: Writer,
        project_file: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        before = digest(project_file)
        for text in ("25", "29.97", "50", "abc"):
            run_cli("validate", project_file, "--frame-rate", text)
            run_cli("validate", project_file, "--json", "--frame-rate", text)
        capsys.readouterr()
        assert digest(project_file) == before
        assert load_project(project_file).disc.frame_rate == FPS_23_976

    def test_nothing_is_left_from_one_command_to_the_next(
        self, writer: Writer, project_file: Path, run_cli: Callable[..., int]
    ) -> None:
        for args in (["--frame-rate", "25"], [], ["--frame-rate", "29.97"], []):
            assert run_cli("validate", project_file, *args) == cli.SUCCESS
        assert writer.rates == [FPS_25, FPS_23_976, FPS_29_97, FPS_23_976]

    def test_the_other_commands_have_no_such_option(
        self, project_file: Path, run_cli: Callable[..., int], capsys: pytest.CaptureFixture[str]
    ) -> None:
        for command in ("inspect", "burn"):
            assert run_cli(command, project_file, "--frame-rate", "25") == cli.UNUSABLE
        assert "unrecognized arguments: --frame-rate 25" in capsys.readouterr().err


class TestHelp:
    @pytest.mark.parametrize("command", ["validate", "compile"])
    def test_the_option_is_listed_with_the_rates_of_the_table(
        self, command: str, run_cli: Callable[..., int], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli(command, "--help") == cli.SUCCESS
        text = " ".join(capsys.readouterr().out.split())
        assert "--frame-rate CADENCE" in text
        assert "23.976, 25, 29.97" in text
        assert "le projet n'est pas modifié" in text
        assert "29.97 s'écrit 29.97 ou 30000/1001, pas 30" in text

    @pytest.mark.parametrize("command", ["validate", "compile"])
    def test_it_is_in_the_language_of_the_interface(
        self, command: str, run_cli: Callable[..., int], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_cli(command, "--help", language="en") == cli.SUCCESS
        text = " ".join(capsys.readouterr().out.split())
        assert "--frame-rate RATE" in text
        assert "frame rate of the disc for this command only" in text

    def test_the_module_says_it(self) -> None:
        assert "--frame-rate" in (cli.__doc__ or "")


class TestCompile:
    @pytest.fixture(autouse=True)
    def qt(self, qapp: QApplication) -> None:
        """The menus are drawn by Qt: the application of the session, which has a font."""

    def test_the_disc_is_written_at_the_rate_asked(
        self,
        writer: Writer,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        before = digest(project_file)
        disc = tmp_path / "DISQUE"
        assert run_cli("compile", project_file, "--out", disc, "--frame-rate", "29.97") == 0
        assert (disc / "BDMV" / "index.bdmv").is_file()
        assert writer.rates[-1] == FPS_29_97 and set(writer.rates) == {FPS_29_97}
        assert capsys.readouterr().out.splitlines()[-1].startswith("Disque compilé en ")
        assert digest(project_file) == before  # the project is not written, nor re-saved

    def test_without_the_option_it_is_the_rate_of_the_project(
        self, writer: Writer, project_file: Path, tmp_path: Path, run_cli: Callable[..., int]
    ) -> None:
        assert run_cli("compile", project_file, "--out", tmp_path / "A", "--frame-rate", "25") == 0
        assert run_cli("compile", project_file, "--out", tmp_path / "B") == cli.SUCCESS
        assert set(writer.rates[:-1]) == {FPS_25} and writer.rates[-1] == FPS_23_976

    @pytest.mark.parametrize("text", ["24", "30", "50", "59.94"])
    def test_a_rate_that_the_writer_refuses_writes_nothing(
        self,
        writer: Writer,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        text: str,
    ) -> None:
        before, disc = digest(project_file), tmp_path / "DISQUE"
        assert run_cli("compile", project_file, "--out", disc, "--frame-rate", text) == 1
        out = capsys.readouterr().out.splitlines()
        assert len(out) == 1 and out[0].startswith("Erreur : Cadence de ")
        assert out[0].endswith(" i/s non prise en charge (23.976, 25 ou 29.97 seulement).")
        assert not disc.exists() and digest(project_file) == before

    @pytest.mark.parametrize("text", ["abc", "0", "-5", "1/0", ""])
    def test_a_value_that_is_no_rate_is_said_before_anything_starts(
        self,
        writer: Writer,
        project_file: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
        text: str,
    ) -> None:
        disc = tmp_path / "DISQUE"
        assert run_cli("compile", project_file, "--out", disc, "--frame-rate", text) == 2
        out, err = capsys.readouterr()
        assert out == "" and len(err.splitlines()) == 1
        assert err.startswith(UNREADABLE.format(rate=text))
        assert writer.plans == [] and not disc.exists()

    def test_the_environment_is_left_as_it_was(
        self, writer: Writer, project_file: Path, tmp_path: Path, run_cli: Callable[..., int]
    ) -> None:
        folder = Path.cwd()
        run_cli("compile", project_file, "--out", tmp_path / "A", "--frame-rate", "25")
        assert Path.cwd() == folder and "BDSTYLER_FRAME_RATE" not in os.environ
