"""The command line (``bdstyler.cli``): ``validate`` and ``inspect``, their output and codes."""

from __future__ import annotations

import dataclasses
import io
import json
import re
import struct
import tomllib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from bdstyler import __version__, cli, i18n
from bdstyler.bdmv import DiscPlan
from bdstyler.core.project_io import save_project
from bdstyler.core.settings import SettingsStore
from bdstyler.models import Project

ROOT = Path(__file__).resolve().parent.parent


@dataclasses.dataclass
class Writer:
    """What ``validate`` asks of the disc writer."""

    missing: list[str] = dataclasses.field(default_factory=list)
    problems: list[str] = dataclasses.field(default_factory=list)
    bound: int | None = 20_000_000_000

    def missing_requirements(self) -> list[str]:
        return list(self.missing)

    def unsupported(self, plan: DiscPlan) -> list[str]:
        return list(self.problems)

    def size_bound(self, plan: DiscPlan) -> int | None:
        return self.bound


@dataclasses.dataclass
class Iso:
    missing: list[str] = dataclasses.field(default_factory=list)

    def missing_requirements(self) -> list[str]:
        return list(self.missing)


@pytest.fixture(autouse=True)
def source_language() -> Iterator[None]:
    """Each command installs its language: the source language comes back after the test."""
    yield
    i18n.install(None)


@pytest.fixture
def tools(monkeypatch: pytest.MonkeyPatch) -> tuple[Writer, Iso]:
    writer, iso = Writer(), Iso()
    monkeypatch.setattr(cli, "default_writer", lambda: writer)
    monkeypatch.setattr(cli, "default_iso_backend", lambda: iso)
    return writer, iso


@pytest.fixture
def project_file(sample_project: Project, sample_media: Path) -> Path:
    path = sample_media / "demo.bdstyler"
    save_project(sample_project, path)
    return path


def run(*args: str | Path, language: str = "fr") -> int:
    """``bdstyler-cli ARGS`` with Preferences of its own (never those of the machine)."""
    store = SettingsStore(None, environ={})
    store.settings.language = language
    return cli.main([str(arg) for arg in args], settings=store)


def output(capsys: pytest.CaptureFixture[str]) -> Any:
    return json.loads(capsys.readouterr().out)


class TestValidate:
    def test_a_compilable_project(
        self, tools: object, project_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("validate", project_file) == cli.SUCCESS
        lines = capsys.readouterr().out.splitlines()
        assert lines[-2].startswith("Taille : ") and "BD-25" in lines[-2]
        assert lines[-1] == "Le projet peut être compilé."

    def test_what_blocks_is_listed(
        self, tools: tuple[Writer, Iso], project_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        writer, _ = tools
        writer.missing = ["ffmpeg"]
        writer.problems = ["les menus animés ne sont pas pris en charge"]
        assert run("validate", project_file) == cli.PROBLEMS
        out = capsys.readouterr().out.splitlines()
        assert out[:2] == [
            "Erreur : Il manque ffmpeg.",
            "Erreur : Les menus animés ne sont pas pris en charge.",
        ]
        assert out[-1] == "Le projet ne peut pas être compilé : 2 erreurs."

    def test_a_missing_iso_tool_only_blocks_the_image(
        self, tools: tuple[Writer, Iso], project_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        _, iso = tools
        iso.missing = ["udfkit"]
        assert run("validate", project_file) == cli.SUCCESS
        assert "Image ISO impossible : Il manque udfkit." in capsys.readouterr().out
        assert run("validate", project_file, "--iso") == cli.PROBLEMS
        out = capsys.readouterr().out.splitlines()
        assert out[0] == "Erreur : Il manque udfkit."
        assert out[-1] == "Le projet ne peut pas être compilé : 1 erreur."

    def test_json(
        self, tools: tuple[Writer, Iso], project_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        _, iso = tools
        iso.missing = ["udfkit"]
        assert run("validate", project_file, "--json", "--iso") == cli.PROBLEMS
        result = output(capsys)
        assert result["project"] == str(project_file)
        assert (result["ready"], result["errors"]) == (False, [])
        assert result["iso_errors"] == ["Il manque udfkit."]
        assert result["warnings"]  # titles never analyzed: their audio tracks are assumed
        assert result["size_bound"] == 20_000_000_000
        assert result["size"].startswith("Taille : ")

    def test_without_a_size_bound_nothing_is_said_about_the_disc(
        self, tools: tuple[Writer, Iso], project_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        tools[0].bound = None
        assert run("validate", project_file, "--json") == cli.SUCCESS
        assert output(capsys)["size"] is None

    def test_the_messages_follow_the_language(
        self, tools: object, project_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("validate", project_file, language="en") == cli.SUCCESS
        assert capsys.readouterr().out.splitlines()[-1] == "The project can be compiled."

    @pytest.mark.parametrize("content", [None, b"{ not json", b'{"format": "autre"}'])
    def test_an_unreadable_project(
        self, tools: object, tmp_path: Path, capsys: pytest.CaptureFixture[str], content: bytes
    ) -> None:
        path = tmp_path / "projet.bdstyler"
        if content is not None:
            path.write_bytes(content)
        assert run("validate", path) == cli.UNUSABLE
        assert capsys.readouterr().err.startswith(f"bdstyler-cli: impossible d'ouvrir « {path} »")


class TestCommandLine:
    def test_installed_as_a_console_command(self) -> None:
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        assert pyproject["project"]["scripts"] == {"bdstyler-cli": "bdstyler.cli:main"}

    def test_version(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert run("--version") == cli.SUCCESS
        assert capsys.readouterr().out.strip() == f"BDStyler {__version__}"

    @pytest.mark.parametrize("language", ["en", "de", "es", "it"])
    @pytest.mark.parametrize("command", [[], ["validate"], ["inspect"]])
    def test_the_help_leaves_no_french_behind(
        self, language: str, command: list[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run(*command, "--help", language=language) == cli.SUCCESS
        help_text = capsys.readouterr().out
        assert "bdstyler-cli" in help_text
        french = re.findall(
            r"\b(commandes|COMMANDE|PROJET|DISQUE|affiche|fichier|dossier|disque|projet|"
            r"Vérifie|Relit|relit|écrit|compare le)\b",
            help_text,
        )
        assert french == []

    @pytest.mark.parametrize(
        "args", [[], ["compiler"], ["validate"], ["inspect", "disque", "--inconnu"]]
    )
    def test_an_invalid_command_line(
        self, args: list[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run(*args) == cli.UNUSABLE
        assert "usage: bdstyler-cli" in capsys.readouterr().err

    def test_the_output_is_utf8_whatever_the_code_page(self) -> None:
        stream = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        cli._write_utf8(stream)
        stream.write("「映画」 → ✓")
        stream.flush()
        assert stream.buffer.getvalue().decode("utf-8") == "「映画」 → ✓"  # type: ignore[attr-defined]


# --------------------------------------------------------------------------- #
# inspect
# --------------------------------------------------------------------------- #
def index_file(titles: list[tuple[int, int]]) -> bytes:
    """An ``index.bdmv``: First Playback, Top Menu, then HDMV titles (playback, object)."""

    def entry(playback: int, movie_object: int) -> bytes:
        return struct.pack(">IHH4x", 1 << 30, playback << 14, movie_object)

    app_info = struct.pack(">I", 34) + bytes([0x00, 0x61]) + bytes(32)
    start = 8 + 8 + 24 + len(app_info)
    indexes = entry(0, 0) + entry(0, 0) + struct.pack(">H", len(titles))
    indexes += b"".join(entry(playback, number) for playback, number in titles)
    return (
        b"INDX0200"
        + struct.pack(">II", start, 0)
        + bytes(24)
        + app_info
        + struct.pack(">I", len(indexes))
        + indexes
    )


def movie_object_file(count: int) -> bytes:
    """A ``MovieObject.bdmv`` of ``count`` objects without commands."""
    body = bytes(4) + struct.pack(">H", count) + struct.pack(">HH", 0x8000, 0) * count
    return b"MOBJ0200" + struct.pack(">I", 0) + bytes(28) + struct.pack(">I", len(body)) + body


def write_disc(root: Path, *, index: bytes | None = None) -> Path:
    """A disc folder with an index and its movie object (and their copies in ``BACKUP``)."""
    files = {
        "index.bdmv": index_file([(0, 0)]) if index is None else index,
        "MovieObject.bdmv": movie_object_file(1),
    }
    for folder in (root / "BDMV", root / "BDMV" / "BACKUP"):
        folder.mkdir(parents=True)
        for name, data in files.items():
            (folder / name).write_bytes(data)
    return root


class TestInspectAFolder:
    def test_what_is_read_back(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        disc = write_disc(tmp_path / "DISQUE")
        assert run("inspect", disc) == cli.SUCCESS
        result = output(capsys)
        assert (result["kind"], result["path"], result["problems"]) == ("folder", str(disc), [])
        assert len(result["disc"]["index"]["titles"]) == 1
        assert result["disc"]["backup_identical"] == {
            "index.bdmv": True,
            "MovieObject.bdmv": True,
        }
        assert "checks" not in result  # nothing to compare it with

    def test_the_bdmv_folder_itself_designates_its_disc(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        disc = write_disc(tmp_path / "DISQUE")
        assert run("inspect", disc / "BDMV") == cli.SUCCESS
        assert output(capsys)["path"] == str(disc)

    def test_an_unreadable_file_is_a_problem(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        disc = write_disc(tmp_path / "DISQUE", index=b"INDY0200" + bytes(100))
        assert run("inspect", disc) == cli.PROBLEMS
        result = output(capsys)
        assert result["disc"] is None
        assert result["problems"] == ["signature b'INDY' instead of b'INDX'"]

    def test_compared_with_a_project(
        self,
        tmp_path: Path,
        project_file: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        disc = write_disc(tmp_path / "DISQUE")  # one title: the project asks for 2 films, 2 menus
        assert run("inspect", disc, "--project", project_file) == cli.PROBLEMS
        result = output(capsys)
        failed = [check["text"] for check in result["checks"] if not check["ok"]]
        assert failed and result["problems"] == failed
        assert "index: 1 titles = 2 movies + 2 menus" in failed

    def test_a_project_without_a_disc(
        self, tmp_path: Path, sample_project: Project, capsys: pytest.CaptureFixture[str]
    ) -> None:
        sample_project.titles.clear()
        path = tmp_path / "vide.bdstyler"
        save_project(sample_project, path)
        assert run("inspect", write_disc(tmp_path / "DISQUE"), "--project", path) == 2
        assert f"« {path} » ne donne pas de disque : " in capsys.readouterr().err

    def test_a_folder_that_is_not_a_disc(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("inspect", tmp_path) == cli.UNUSABLE
        assert "BDMV/index.bdmv est introuvable" in capsys.readouterr().err

    def test_nothing_there(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert run("inspect", tmp_path / "absent") == cli.UNUSABLE
        assert "est introuvable" in capsys.readouterr().err


class TestInspectAnImage:
    def test_an_image_of_udfkit(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        pytest.importorskip("udfkit")
        from bdstyler.encoders.iso import UdfkitBackend

        disc = write_disc(tmp_path / "DISQUE")
        backend = UdfkitBackend(date=datetime(2026, 12, 2, tzinfo=UTC))
        image = backend.build(disc, "CLI", tmp_path / "disque.iso").path
        assert run("inspect", image) == cli.SUCCESS
        result = output(capsys)
        assert (result["kind"], result["problems"]) == ("image", [])
        udf = result["udf"]
        assert (udf["revision"], udf["metadata_partition"]) == ("2.50", True)
        assert udf["integrity"] == {
            "minimum_read": "2.50",
            "minimum_write": "2.50",
            "maximum_write": "2.50",
        }
        assert udf["partitions"][0]["number"] == 0 and udf["lines"]

    def test_a_file_that_is_not_an_image(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        image = tmp_path / "vide.iso"
        image.write_bytes(bytes(2048 * 600))
        assert run("inspect", image) == cli.PROBLEMS
        result = output(capsys)
        assert result["problems"] and result["udf"]["revision"] is None

    def test_a_project_needs_a_folder(
        self, tmp_path: Path, project_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        image = tmp_path / "vide.iso"
        image.write_bytes(bytes(2048))
        assert run("inspect", image, "--project", project_file) == cli.UNUSABLE
        assert "--project demande un dossier de disque" in capsys.readouterr().err


class TestJson:
    def test_bytes_and_dataclasses(self) -> None:
        @dataclasses.dataclass
        class Point:
            x: int

        assert cli._plain(b"\x01\xff") == "01ff"
        assert cli._plain(Point(3)) == {"x": 3}
        with pytest.raises(TypeError):
            cli._plain(object())
