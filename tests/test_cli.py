"""The command line (``bdstyler.cli``): its commands, their output and their return codes."""

from __future__ import annotations

import dataclasses
import io
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tomllib
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from bdstyler import __version__, cli, i18n
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.burn import BurnError, BurnOptions, BurnReport, Drive
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.burn.system_tool import BurnTool
from bdstyler.core import diagnosis
from bdstyler.core.diagnosis import Libbluray
from bdstyler.core.project_io import save_project
from bdstyler.core.settings import SettingsStore
from bdstyler.encoders.iso import IsoConformance, IsoResult
from bdstyler.models import (
    FPS_23_976,
    AudioStreamInfo,
    DiscType,
    EncodingMode,
    Guide,
    GuideOrientation,
    MediaInfo,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    Title,
    VideoQuality,
    VideoStreamInfo,
    shapes,
    to_jsonable,
)
from bdstyler.tasks import (
    BackendError,
    CancelCheck,
    OperationCancelled,
    ProgressCallback,
    TaskContext,
)

ROOT = Path(__file__).resolve().parent.parent
#: What schema 6 adds to the elements of a menu: the keys of their effects.
EFFECT_KEYS = {"outline_color", "outline_width", "opacity"}
EFFECT_KEYS |= {"gradient", "gradient_color", "gradient_angle"}
EFFECT_KEYS |= {"shadow", "shadow_color", "shadow_dx", "shadow_dy", "shadow_blur"}
#: The logo of the sample project, which is not a picture (``sample_media``).
UNREADABLE_LOGO = (
    "Menu « Menu principal » : l'image « logo.png » ne peut pas être lue (fichier abîmé ou format "
    "inconnu) ; un repère « Image introuvable » sera gravé à sa place."
)


@dataclasses.dataclass
class Writer:
    """A disc writer that writes a pretend disc; ``fail`` and ``ctrl_c`` simulate incidents."""

    name: str = "faux"
    missing: list[str] = dataclasses.field(default_factory=list)
    problems: list[str] = dataclasses.field(default_factory=list)
    bound: int | None = 1_000_000_000  # little: no volume lacks room for it
    fail: str | None = None
    #: Ctrl+C pressed this many times while the disc is written.
    ctrl_c: int = 0
    options: list[WriteOptions | None] = dataclasses.field(default_factory=list)
    plans: list[DiscPlan] = dataclasses.field(default_factory=list)

    def missing_requirements(self) -> list[str]:
        return list(self.missing)

    def unsupported(self, plan: DiscPlan) -> list[str]:
        return list(self.problems)

    def size_bound(self, plan: DiscPlan) -> int | None:
        return self.bound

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
        self.options.append(options)
        self.plans.append(plan)
        context = TaskContext(progress, cancel)
        (out_dir / "BDMV" / "STREAM").mkdir(parents=True)
        (out_dir / "BDMV" / "index.bdmv").write_bytes(b"INDX0200")
        for fraction in (0.02, 0.03, 0.2, 0.4, 0.6, 0.8):
            context.report("Encodage du film 1/1 : Film", fraction)
            if fraction == 0.2:
                for _ in range(self.ctrl_c):
                    signal.raise_signal(signal.SIGINT)
                if self.fail is not None:
                    raise BackendError(self.fail)
        context.report("Dossier BDMV terminé", 1.0)
        return WriteResult(disc_dir=out_dir, clips=(), warnings=("avertissement de l'écrivain",))


@dataclasses.dataclass
class Iso:
    name: str = "faux-iso"
    conformance: IsoConformance = IsoConformance.BD_ROM
    missing: list[str] = dataclasses.field(default_factory=list)

    def missing_requirements(self) -> list[str]:
        return list(self.missing)

    def build(
        self,
        folder: Path,
        label: str,
        out_iso: Path,
        *,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> IsoResult:
        out_iso.write_bytes(bytes(2048))
        return IsoResult(out_iso, 2048, 1, 1, 1, "0" * 64, verified=True)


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


def test_a_packaged_command_line_gives_its_programs_the_library_path_of_the_system(
    packaged: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str | None] = []
    monkeypatch.setattr(
        SettingsStore, "apply", lambda store: seen.append(os.environ.get("LD_LIBRARY_PATH"))
    )
    run("--version")
    assert seen == [None]  # before anything is read or started


class TestValidate:
    def test_a_compilable_project(
        self, tools: object, project_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("validate", project_file) == cli.SUCCESS
        lines = capsys.readouterr().out.splitlines()
        assert lines[-3] == (
            "Vidéo : qualité standard, constante (CRF 19) ; la taille dépend des images."
        )
        assert lines[-2].startswith("Taille : ") and "BD-25" in lines[-2]
        assert lines[-1] == "Le projet peut être compilé."

    def test_a_copy_that_is_refused_says_where_the_box_to_force_it_is(
        self,
        tools: object,
        sample_project: Project,
        sample_media: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """The projects that this command compiles are made in the interface, which has the box
        « Forcer la copie » that would keep a copy refused for its level (issue #30).
        """
        film = sample_project.titles[0]
        film.encoding = EncodingMode.REMUX
        film.media = MediaInfo(
            path=Path("demo.mkv"),
            duration_ms=3_600_000,
            video=VideoStreamInfo(
                codec="h264", profile="High", level="5.1", width=1920, height=1080,
                frame_rate=FPS_23_976, pixel_format="yuv420p",
            ),
        )  # fmt: skip
        path = sample_media / "copie.bdstyler"
        save_project(sample_project, path)
        run("validate", path, "--json")
        warnings = output(capsys)["warnings"]
        assert any("copie de la vidéo impossible (niveau 5.1" in line for line in warnings)
        assert any(
            "cochez « Forcer la copie (à vos risques) » dans le panneau" in w for w in warnings
        )

    def test_the_disc_and_the_encoding_of_the_project(
        self,
        tools: object,
        sample_project: Project,
        sample_media: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        sample_project.disc.disc_type = DiscType.BD50
        sample_project.disc.video_quality = VideoQuality.FIT
        path = sample_media / "ajuste.bdstyler"
        save_project(sample_project, path)
        assert run("validate", path, "--json") == cli.SUCCESS
        result = output(capsys)
        assert result["video"] == (
            "Vidéo ajustée au BD-50 : son débit sera calculé à l'écriture, une fois les vidéos "
            "mesurées."
        )
        assert result["video_rates"] is None  # titles never analyzed: their lengths are unknown
        assert result["size"] == "Taille : 1,00 Go au plus, de quoi tenir sur un BD-50."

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
        assert result["size_bound"] == 1_000_000_000
        assert result["size"].startswith("Taille : ")
        assert result["video"].startswith("Vidéo : qualité standard")
        assert result["video_rates"] is None

    @pytest.fixture
    def ac3_project(
        self,
        sample_project: Project,
        sample_media: Path,
        analysed_title: Callable[..., Title],
    ) -> Project:
        """The sample project whose films each have an AC-3 5.1 track that a disc copies."""
        for title in sample_project.titles:
            made = analysed_title(5_400_000, audio=(1,))
            assert made.media is not None
            made.media.audio[0] = AudioStreamInfo(
                index=1, codec="ac3", channels=6, bit_rate=448_000, language="fre"
            )
            title.source_path, title.media, title.audio_tracks = (
                made.source_path,
                made.media,
                made.audio_tracks,
            )
        return sample_project

    def test_the_loudness_of_the_project_is_honoured_and_announced(
        self,
        tools: object,
        ac3_project: Project,
        sample_media: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """There is no option for it: the project says it (``disc.normalize_loudness``), as it says
        the bit rate of the AC-3 sound.
        """
        said = "serait copiée telle quelle ; pour en régler le volume à -23 LUFS"
        reports = {}
        for value in (False, True):
            ac3_project.disc.normalize_loudness = value
            path = sample_media / f"volume-{value}.bdstyler"
            save_project(ac3_project, path)
            assert run("validate", path, "--json") == cli.SUCCESS  # a warning, no refusal
            as_json = output(capsys)
            assert run("validate", path) == cli.SUCCESS
            reports[value] = (as_json, capsys.readouterr().out)
        off, on = reports[False], reports[True]
        assert not any(said in warning for warning in off[0]["warnings"]) and said not in off[1]
        assert [said in warning for warning in on[0]["warnings"]].count(True) == 2  # two films
        assert on[1].count(said) == 2
        assert (on[0]["ready"], on[0]["errors"]) == (True, [])
        assert on[0]["size_bound"] == off[0]["size_bound"]

    def test_the_loudness_in_the_project_file_is_read_as_a_switch(
        self, tools: object, ac3_project: Project, sample_media: Path
    ) -> None:
        path = sample_media / "volume.bdstyler"
        ac3_project.disc.normalize_loudness = True
        save_project(ac3_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["disc"]["normalize_loudness"] is True
        assert run("validate", path) == cli.SUCCESS

    def test_a_schema_3_project_and_a_current_one_give_the_same_report(
        self,
        tools: object,
        sample_project: Project,
        sample_media: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Version 1.0 wrote schema 3; guides and groups (schema 4) do not touch the disc, nor
        does the deinterlacing (schema 5) of a title whose source is not known to be interlaced,
        nor the look of the subtitles (schema 6) when it is the usual one, nor the effects
        (schema 7) left as a new element has them.
        """
        old, new = sample_media / "v1.bdstyler", sample_media / "v2.bdstyler"
        save_project(sample_project, old)
        data = json.loads(old.read_text(encoding="utf-8"))
        data["schema_version"] = 3
        for menu in data["project"]["menus"]:
            del menu["guides"]
            for element in menu["elements"]:
                del element["group_id"]
                for key in EFFECT_KEYS & element.keys():
                    del element[key]
        for title in data["project"]["titles"]:
            del title["deinterlace"]
        old.write_text(json.dumps(data), encoding="utf-8")
        main = sample_project.menus[0]
        main.guides = [Guide(GuideOrientation.VERTICAL, 960)]
        main.elements[3].group_id = main.elements[4].group_id = "g"
        save_project(sample_project, new)
        assert json.loads(new.read_text(encoding="utf-8"))["schema_version"] == (
            Project.SCHEMA_VERSION
        )
        reports = []
        for path in (old, new):
            assert run("validate", path, "--json") == cli.SUCCESS
            reports.append({**output(capsys), "project": None})
            assert run("validate", path) == cli.SUCCESS
            reports.append(capsys.readouterr().out)
        assert reports[0] == reports[2] and reports[1] == reports[3]

    @pytest.mark.parametrize("schema", [4, 5, 6])
    def test_a_project_of_1_2_to_1_6_and_one_with_effects_give_the_same_report(
        self,
        tools: object,
        sample_project: Project,
        sample_media: Path,
        capsys: pytest.CaptureFixture[str],
        schema: int,
    ) -> None:
        """Version 1.2 wrote schema 4, version 1.3 schema 5 and versions 1.5 and 1.6 schema 6; the
        effects of schema 7 change the look of a menu, not what is said of the disc. An arrow that
        these versions turned a quarter turn along the edge of the menu is still inside it, though
        the box that schema 7 turns is not.
        """
        old, new = sample_media / f"schema-{schema}.bdstyler", sample_media / "effects.bdstyler"
        drawn = Rect(8, 300, 33, 170)  # the box that the arrow filled, and still fills
        arrow = ShapeElement(shape=ShapeKind.ARROW, rect=shapes.unturned(drawn, 90), rotation=90)
        assert arrow.rect == Rect(-60, 369, 170, 33)
        sample_project.menus[0].elements.append(arrow)
        save_project(sample_project, old)
        data = json.loads(old.read_text(encoding="utf-8"))
        data["schema_version"] = schema
        for menu in data["project"]["menus"]:
            for element in menu["elements"]:
                for key in EFFECT_KEYS & element.keys():
                    del element[key]
        if schema == 4:
            for title in data["project"]["titles"]:
                del title["deinterlace"]
        data["project"]["menus"][0]["elements"][-1]["rect"] = to_jsonable(drawn)
        old.write_text(json.dumps(data), encoding="utf-8")
        banner, title, logo = sample_project.menus[0].elements[:3]
        banner.rotation, banner.gradient, banner.shadow = 180, True, True
        title.outline_width, title.shadow, title.shadow_dx = 6, True, -40
        logo.opacity = 50
        save_project(sample_project, new)
        assert json.loads(new.read_text(encoding="utf-8"))["schema_version"] == (
            Project.SCHEMA_VERSION
        )
        reports = []
        for path in (old, new):
            assert run("validate", path, "--json") == cli.SUCCESS
            reports.append({**output(capsys), "project": None})
            assert run("validate", path) == cli.SUCCESS
            reports.append(capsys.readouterr().out)
        assert reports[0] == reports[2] and reports[1] == reports[3]

    def test_without_a_size_bound_nothing_is_said_about_the_disc(
        self, tools: tuple[Writer, Iso], project_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        tools[0].bound = None
        assert run("validate", project_file, "--json") == cli.SUCCESS
        assert output(capsys)["size"] is None

    def test_a_project_that_gives_no_disc_says_nothing_of_its_video(
        self,
        tools: object,
        sample_project: Project,
        sample_media: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        sample_project.titles.clear()
        path = sample_media / "vide.bdstyler"
        save_project(sample_project, path)
        assert run("validate", path, "--json") == cli.PROBLEMS
        result = output(capsys)
        assert (result["video"], result["video_rates"], result["size"]) == (None, None, None)

    def test_the_messages_follow_the_language(
        self, tools: object, project_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("validate", project_file, language="en") == cli.SUCCESS
        assert capsys.readouterr().out.splitlines()[-1] == "The project can be compiled."

    def test_a_menu_picture_that_cannot_be_read_is_announced(
        self,
        tools: object,
        project_file: Path,
        sample_media: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run("validate", project_file, "--json") == cli.SUCCESS  # a warning only
        assert UNREADABLE_LOGO in output(capsys)["warnings"]  # the sample's logo is no picture
        logo = QImage(8, 6, QImage.Format.Format_RGB32)
        logo.fill(QColor("#336699"))
        assert logo.save(str(sample_media / "img" / "logo.png"), "PNG")
        assert run("validate", project_file, "--json") == cli.SUCCESS
        assert UNREADABLE_LOGO not in output(capsys)["warnings"]

    def test_the_pictures_of_the_buttons_that_are_missing_or_cannot_be_read_are_announced(
        self,
        tools: object,
        sample_project: Project,
        sample_media: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        plain = sample_media / "plain.bdstyler"
        save_project(sample_project, plain)
        assert run("validate", plain, "--json") == cli.SUCCESS
        keys = set(output(capsys))
        play = sample_project.menus[0].get_button("btn-play")
        scenes = sample_project.menus[0].get_button("btn-scenes")
        assert play is not None and scenes is not None
        play.style.image_path = Path("img/absent.png")
        scenes.style.selected.image_path = Path("img/logo.png")  # the sample's logo is no picture
        path = sample_media / "pictures.bdstyler"
        save_project(sample_project, path)
        assert run("validate", path, "--json") == cli.SUCCESS  # warnings, no refusal
        result = output(capsys)
        assert set(result) == keys  # nothing is added to the answer
        assert result["warnings"][-2:] == [
            "Menu « Menu principal » : l'image « absent.png » du bouton « Lire le film » est "
            "introuvable ; le bouton sera gravé sans elle (couleur de fond, bordure et texte).",
            "Menu « Menu principal » : l'image « logo.png » du bouton « Chapitres » ne peut pas "
            "être lue (fichier abîmé ou format inconnu) ; le bouton sera gravé sans elle "
            "(couleur de fond, bordure et texte).",
        ]
        assert run("validate", path) == cli.SUCCESS
        assert result["warnings"][-1] in capsys.readouterr().out  # the text form says it too

    @pytest.mark.parametrize("content", [None, b"{ not json", b'{"format": "autre"}'])
    def test_an_unreadable_project(
        self, tools: object, tmp_path: Path, capsys: pytest.CaptureFixture[str], content: bytes
    ) -> None:
        path = tmp_path / "projet.bdstyler"
        if content is not None:
            path.write_bytes(content)
        assert run("validate", path) == cli.UNUSABLE
        assert capsys.readouterr().err.startswith(f"bdstyler-cli: impossible d'ouvrir « {path} »")


def test_a_drawing_with_text_is_read_without_ending_the_process(tmp_path: Path) -> None:
    """Qt aborts when it draws text without an application: one is started for drawings."""
    svg = tmp_path / "title.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="36">'
        '<text x="2" y="20">Hello</text></svg>',
        encoding="utf-8",
    )
    renamed = tmp_path / "title.png"
    shutil.copyfile(svg, renamed)
    code = (
        "import sys; from pathlib import Path; from bdstyler import cli; "
        "read = cli._qt_reading(); print(*[read(Path(p)) for p in sys.argv[1:]])"
    )
    done = subprocess.run(
        [sys.executable, "-c", code, str(svg), str(renamed)],
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
    )
    assert (done.returncode, done.stdout.split()) == (0, ["True", "True"]), done.stderr


class TestCommandLine:
    def test_installed_as_a_console_command(self) -> None:
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        assert pyproject["project"]["scripts"] == {"bdstyler-cli": "bdstyler.cli:main"}

    def test_version(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert run("--version") == cli.SUCCESS
        assert capsys.readouterr().out.strip() == f"BDStyler {__version__}"

    @pytest.mark.parametrize("language", ["en", "de", "es", "it"])
    @pytest.mark.parametrize(
        "command",
        [
            [],
            ["validate"],
            ["compile"],
            ["inspect"],
            ["burn"],
            ["templates"],
            ["new"],
            ["import-dvdstyler"],
        ],
    )
    def test_the_help_leaves_no_french_behind(
        self, language: str, command: list[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run(*command, "--help", language=language) == cli.SUCCESS
        help_text = capsys.readouterr().out
        assert "bdstyler-cli" in help_text
        french = re.findall(
            r"\b(commandes|COMMANDE|PROJET|DISQUE|DOSSIER|affiche|fichier|dossier|disque|projet|"
            r"Vérifie|Relit|relit|écrit|compare le|encodage|dessinés|obligatoire|aussi|"
            r"Ouvre|outil|gravure|graveur|grave|graver|aussitôt)\b",
            help_text,
        )
        assert french == []

    @pytest.mark.parametrize("command", ["validate", "compile"])
    def test_the_loudness_is_a_setting_of_the_project_not_an_option(
        self, command: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run(command, "--help") == cli.SUCCESS
        help_text = capsys.readouterr().out.lower()
        assert [word for word in ("loudness", "lufs", "r128", "normali") if word in help_text] == []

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
# compile
# --------------------------------------------------------------------------- #
class TestCompile:
    @pytest.fixture(autouse=True)
    def qt(self, qapp: QApplication) -> None:
        """The menus are drawn by Qt: the application of the session, which has a font."""

    def test_the_disc_is_written(
        self,
        tools: tuple[Writer, Iso],
        project_file: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        disc = tmp_path / "DISQUE"
        assert run("compile", project_file, "--out", disc) == cli.SUCCESS
        assert (disc / "BDMV" / "index.bdmv").is_file()
        assert tools[0].options[0] == WriteOptions(draft=False)
        out, err = capsys.readouterr()
        lines = out.splitlines()
        assert lines[0].startswith("Avertissement : ")  # announced by the plan, before encoding
        assert lines[-4].startswith("Vidéo : qualité standard, constante (CRF 19)")
        assert lines[-3].startswith("Taille : ") and "BD-25" in lines[-3]
        assert lines[-2] == "Avertissement : avertissement de l'écrivain"  # found on the way
        assert lines[-1].startswith("Disque compilé en ") and lines[-1].endswith(str(disc))
        # a line at each step, then every 5 %
        progress = err.splitlines()
        assert "  2 %  Encodage du film 1/1 : Film" in progress
        assert not any(line.startswith("  3 %") for line in progress)
        assert progress[-1] == "100 %  Dossier BDMV terminé"

    @pytest.mark.parametrize("value", [False, True])
    def test_the_plan_given_to_the_writer_carries_the_loudness_of_the_project(
        self,
        tools: tuple[Writer, Iso],
        sample_project: Project,
        sample_media: Path,
        tmp_path: Path,
        value: bool,
    ) -> None:
        sample_project.disc.normalize_loudness = value
        path = sample_media / "volume.bdstyler"
        save_project(sample_project, path)
        assert run("compile", path, "--out", tmp_path / "DISQUE") == cli.SUCCESS
        (plan,) = tools[0].plans
        assert plan.normalize_loudness is value

    def test_a_menu_picture_that_cannot_be_read_is_announced_before_encoding(
        self,
        tools: tuple[Writer, Iso],
        project_file: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run("compile", project_file, "--out", tmp_path / "DISQUE") == cli.SUCCESS
        lines = capsys.readouterr().out.splitlines()
        announced = lines.index(f"Avertissement : {UNREADABLE_LOGO}")
        assert announced < lines.index("Avertissement : avertissement de l'écrivain")

    def test_a_draft_with_its_image(
        self,
        tools: tuple[Writer, Iso],
        project_file: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        disc, image = tmp_path / "DISQUE", tmp_path / "disque.iso"
        assert run("compile", project_file, "--out", disc, "--iso", image, "--draft") == 0
        assert tools[0].options[0] == WriteOptions(draft=True)
        assert image.is_file()
        out = capsys.readouterr().out
        assert f"image ISO : {image}" in out
        assert not any(line.startswith("Vidéo") for line in out.splitlines())  # a draft

    def test_relative_outputs_start_from_the_current_folder(
        self, tools: object, project_file: Path, sample_media: Path
    ) -> None:
        assert run("compile", project_file, "--out", "DISQUE") == cli.SUCCESS
        assert (sample_media / "DISQUE" / "BDMV" / "index.bdmv").is_file()

    def test_what_blocks_is_said_before_anything_is_written(
        self,
        tools: tuple[Writer, Iso],
        project_file: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        tools[0].missing = ["ffmpeg"]
        (tmp_path / "PLEIN").mkdir()
        (tmp_path / "PLEIN" / "fichier").write_bytes(b"")
        assert run("compile", project_file, "--out", tmp_path / "PLEIN") == cli.PROBLEMS
        out = capsys.readouterr().out.splitlines()
        assert out[0] == "Erreur : Il manque ffmpeg."
        assert out[1].startswith(f"Erreur : Le dossier « {tmp_path / 'PLEIN'} » n'est pas vide")
        assert tools[0].options == []  # nothing written

    def test_a_failure_leaves_nothing(
        self,
        tools: tuple[Writer, Iso],
        project_file: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        tools[0].fail = "disque plein"
        disc = tmp_path / "DISQUE"
        assert run("compile", project_file, "--out", disc) == cli.PROBLEMS
        assert (
            capsys.readouterr()
            .out.splitlines()[-1]
            .startswith("La compilation a échoué : disque plein")
        )
        assert not disc.exists()

    def test_ctrl_c_stops_the_compilation_which_cleans_up(
        self,
        tools: tuple[Writer, Iso],
        project_file: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        tools[0].ctrl_c = 1
        disc = tmp_path / "DISQUE"
        before = signal.getsignal(signal.SIGINT)
        assert run("compile", project_file, "--out", disc) == cli.INTERRUPTED
        out, err = capsys.readouterr()
        assert out.splitlines()[-1] == "Compilation annulée : rien n'a été conservé."
        assert "Arrêt en cours…" in err.splitlines()
        assert not disc.exists()
        assert signal.getsignal(signal.SIGINT) is before  # Ctrl+C is given back

    def test_a_second_ctrl_c_interrupts_at_once_and_still_cleans_up(
        self,
        tools: tuple[Writer, Iso],
        project_file: Path,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        tools[0].ctrl_c = 2
        disc = tmp_path / "DISQUE"
        before = signal.getsignal(signal.SIGINT)
        assert run("compile", project_file, "--out", disc) == cli.INTERRUPTED
        assert capsys.readouterr().out.splitlines()[-1] == "Compilation annulée."
        assert not disc.exists()
        assert signal.getsignal(signal.SIGINT) is before

    def test_without_a_font_nothing_is_drawn(
        self,
        tools: object,
        project_file: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(cli, "_font_families", list)
        assert run("compile", project_file, "--out", tmp_path / "DISQUE") == cli.PROBLEMS
        assert capsys.readouterr().out.startswith("Erreur : Aucune police n'est disponible")

    def test_an_unreadable_project(self, tmp_path: Path) -> None:
        missing = tmp_path / "absent.bdstyler"
        assert run("compile", missing, "--out", tmp_path / "DISQUE") == cli.UNUSABLE

    def test_the_output_folder_is_required(self, project_file: Path) -> None:
        assert run("compile", project_file) == cli.UNUSABLE


class TestBurn:
    """``burn`` on a simulated drive: the engine is the real one."""

    @pytest.fixture
    def image(self, tmp_path: Path) -> Path:
        path = tmp_path / "film.iso"
        path.write_bytes(bytes(range(256)) * 8 * 300 + b"fin")  # 300 sectors and a little more
        return path

    @pytest.fixture
    def drive(
        self, monkeypatch: pytest.MonkeyPatch, burner_on: Callable[[SimulatedDrive], MmcBackend]
    ) -> SimulatedDrive:
        """The machine has one burner, which holds a blank BD-R."""
        simulated = SimulatedDrive(settle_polls=0)
        backend = burner_on(simulated)
        monkeypatch.setattr(cli.burning, "backend", lambda: backend)
        return simulated

    @staticmethod
    def on_disc(image: Path) -> bytes:
        data = image.read_bytes()
        return data + bytes(-len(data) % 2048)

    def test_the_image_is_burned_checked_and_ejected(
        self, image: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("burn", image) == cli.SUCCESS
        assert drive.image == self.on_disc(image) and drive.finalized and drive.ejected
        assert drive.speed == 8992  # by itself: 2×, when the drive offers 6× and 4×
        said = capsys.readouterr()
        lines = said.out.splitlines()
        assert lines[:3] == [
            "Graveur : S: — BDSTYLER SIMULATED BD-R",
            "Disque : BD-R vierge, 25,0 Go (BDSTYL-SIM-000)",
            "Image : film.iso (1 Mo)",
        ]
        assert lines[3] == "Disque gravé et vérifié : il est identique à l'image."
        assert re.fullmatch(r"Durée : 0 min 0\d s", lines[4])
        progress = said.err.splitlines()
        assert progress[0].endswith("Préparation du graveur…")
        assert any("Gravure : " in line for line in progress)
        assert any("Vérification" in line for line in progress)
        assert progress[-1].startswith("100 %")

    def test_what_is_said_follows_the_language(
        self, image: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("burn", image, language="en") == cli.SUCCESS
        said = capsys.readouterr()
        assert "Graveur" not in said.out and "gravé" not in said.out
        assert "Gravure" not in said.err and "Vérification" not in said.err

    def test_without_the_check_and_without_ejecting(
        self, image: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("burn", image, "--no-verify", "--no-eject") == cli.SUCCESS
        assert drive.image == self.on_disc(image) and not drive.ejected
        assert not any(command[0] == 0x28 for command in drive.commands)  # nothing read again
        assert "Disque gravé (non vérifié)." in capsys.readouterr().out

    @pytest.mark.parametrize(
        ("asked", "first"), [("2", 8992), ("4x", 17984), ("6", 26976), ("max", 26976), ("3", 8992)]
    )
    def test_the_speed_is_a_multiple_or_the_fastest(
        self, image: Path, drive: SimulatedDrive, asked: str, first: int
    ) -> None:
        assert run("burn", image, "--speed", asked, "--no-eject") == cli.SUCCESS
        assert drive.speeds_asked[0] == first

    def test_a_speed_that_means_nothing(
        self, image: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("burn", image, "--speed", "vite") == cli.UNUSABLE
        assert "vitesse « vite » incomprise" in capsys.readouterr().err
        assert drive.commands == []

    @pytest.mark.parametrize("name", ["S:", "s", "sim:0", "bdstyler simulated bd-r"])
    def test_the_drive_can_be_named(self, image: Path, drive: SimulatedDrive, name: str) -> None:
        assert run("burn", image, "--drive", name, "--no-verify") == cli.SUCCESS
        assert drive.image == self.on_disc(image)

    def test_a_drive_that_the_machine_does_not_have(
        self, image: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("burn", image, "--drive", "Z:") == cli.UNUSABLE
        assert capsys.readouterr().err.strip() == (
            "bdstyler-cli: aucun graveur « Z: » ; ceux de la machine : S: — BDSTYLER SIMULATED BD-R"
        )
        assert drive.image == b""

    def test_what_the_burn_window_remembers_is_not_used(
        self, image: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # a script does the same thing every time: it takes the first burner that holds a disc,
        # at the automatic speed, and opens the tray, whatever the last burn of the window chose
        drives = [Drive("sim:0", "BDSTYLER SIMULATED 0", "S:"), Drive("sim:1", "SIM 1", "T:")]
        simulated = {
            "sim:0": SimulatedDrive(settle_polls=0),
            "sim:1": SimulatedDrive(settle_polls=0),
        }

        def open_drive(wanted: Drive) -> SimulatedDrive:
            simulated[wanted.address].closed = False
            return simulated[wanted.address]

        backend = MmcBackend(lambda: drives, open_drive)
        monkeypatch.setattr(cli.burning, "backend", lambda: backend)
        file = tmp_path / "config" / "settings.json"
        store = SettingsStore(file, environ={})
        store.set_burn_choices("T:", 17984, False)  # the burner T:, 4×, the tray stays shut
        store.settings.language = "fr"
        remembered = file.read_bytes()
        assert cli.main(["burn", str(image)], settings=store) == cli.SUCCESS
        first, second = simulated["sim:0"], simulated["sim:1"]
        assert first.image == self.on_disc(image) and second.image == b""
        assert first.speeds_asked[0] == 8992 and first.ejected
        assert file.read_bytes() == remembered  # and the command does not change them
        assert (store.settings.burn_drive, store.settings.burn_speed) == ("T:", 17984)

    def test_a_new_bd_re_is_formatted_and_burned(
        self, image: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        drive.profile, drive.formatted = 0x43, False
        assert run("burn", image) == cli.SUCCESS
        assert drive.image[: len(self.on_disc(image))] == self.on_disc(image) and drive.ejected
        said = capsys.readouterr()
        assert said.out.splitlines()[1] == (
            "Disque : BD-RE vierge, 24,2 Go, formaté avant la gravure (BDSTYL-SIM-000)"
        )
        assert "Formatage du disque vierge" in said.err

    def test_a_bd_re_that_holds_data_is_erased_only_with_overwrite(
        self, image: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        drive.profile, drive.data = 0x43, bytearray(b"\x5a" * 2048 * 300)
        assert run("burn", image) == cli.PROBLEMS
        assert capsys.readouterr().out.splitlines()[-1] == (
            "Erreur : Le disque du graveur contient des données : ajoutez --overwrite pour les "
            "effacer et graver."
        )
        assert not any(command[0] in (0x04, 0x2A) for command in drive.commands)
        assert run("burn", image, "--overwrite") == cli.SUCCESS
        assert drive.image[: len(self.on_disc(image))] == self.on_disc(image)

    def test_the_drives_are_named_with_their_disc(
        self, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("burn", "--list-drives") == cli.SUCCESS
        assert capsys.readouterr().out.strip() == (
            "S: — BDSTYLER SIMULATED BD-R : BD-R vierge, 25,0 Go (BDSTYL-SIM-000)"
        )
        drive.loaded = False
        assert run("burn", "--list-drives") == cli.SUCCESS
        assert capsys.readouterr().out.strip().endswith(": Aucun disque dans le graveur.")
        assert not any(command[0] in (0x2A, 0x5B, 0x1B) for command in drive.commands)

    def test_a_machine_without_a_drive(
        self,
        image: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(cli.burning, "backend", lambda: MmcBackend(list, SimulatedDrive))
        assert run("burn", "--list-drives") == cli.SUCCESS
        assert capsys.readouterr().out.strip() == "Aucun graveur n'a été trouvé."
        assert run("burn", image) == cli.UNUSABLE
        assert "aucun graveur n'a été trouvé" in capsys.readouterr().err

    def test_a_drive_without_a_disc(
        self, image: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        drive.loaded = False
        assert run("burn", image) == cli.PROBLEMS
        lines = capsys.readouterr().out.splitlines()
        assert lines[1] == "Disque : Aucun disque dans le graveur."
        assert lines[-1] == "Erreur : Aucun disque dans le graveur."

    def test_a_disc_that_reads_back_altered(
        self, image: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        drive.corrupt_sector = 100
        assert run("burn", image) == cli.PROBLEMS
        assert capsys.readouterr().out.splitlines()[-1] == (
            "Erreur : Le disque gravé diffère de l'image au secteur 100 : il ne faut pas s'y fier."
        )
        assert not drive.ejected

    def test_a_disc_that_the_drive_could_not_close_is_a_problem(
        self, image: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        drive.forgets_closing_above = 0
        assert run("burn", image, "--no-eject") == cli.PROBLEMS
        assert "n'a toutefois pas pu fermer le disque" in capsys.readouterr().out

    def test_ctrl_c_stops_the_burn_and_closes_what_was_written(
        self,
        image: Path,
        drive: SimulatedDrive,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        backend = cli.burning.backend()
        assert backend is not None

        class CtrlC:
            """The same burner, with a Ctrl+C once the writing has begun."""

            drives = backend.drives
            disc = backend.disc

            def burn(
                self, image: Path, drive: Drive, options: BurnOptions, context: TaskContext
            ) -> BurnReport:
                pressed = False

                def progress(message: str, fraction: float) -> None:
                    nonlocal pressed
                    assert context.progress is not None
                    context.progress(message, fraction)
                    if message.startswith("Gravure : ") and not pressed:
                        pressed = True
                        signal.raise_signal(signal.SIGINT)

                return backend.burn(image, drive, options, TaskContext(progress, context.cancel))

        monkeypatch.setattr(cli.burning, "backend", CtrlC)
        drive.seconds_per_megabyte = 2.0  # slow enough for the writing to be told before its end
        assert run("burn", image) == cli.INTERRUPTED
        said = capsys.readouterr()
        assert said.out.splitlines()[-1] == (
            "Gravure interrompue : le disque est incomplet et ne peut plus servir."
        )
        assert "Arrêt en cours…" in said.err
        assert 0 < len(drive.image) < len(self.on_disc(image))
        assert drive.closed_sessions == 1 and not drive.locked and not drive.ejected

    def test_where_bdstyler_burns_nothing_itself(
        self, image: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("burn", image) == cli.PROBLEMS  # no engine for this system
        assert capsys.readouterr().out.strip() == (
            "Erreur : BDStyler ne grave pas lui-même sur ce système : --system-tool ouvre "
            "l'outil de gravure du système."
        )
        assert run("burn", "--list-drives") == cli.SUCCESS
        assert capsys.readouterr().out.strip() == "Aucun graveur n'a été trouvé."

    def test_an_image_that_does_not_exist(
        self, tmp_path: Path, drive: SimulatedDrive, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("burn", tmp_path / "absente.iso") == cli.UNUSABLE
        assert "est introuvable" in capsys.readouterr().err
        # a folder is a disc folder now, and this one holds no BDMV
        assert run("burn", tmp_path) == cli.UNUSABLE
        assert f"« {tmp_path} » ne contient pas de dossier BDMV." in capsys.readouterr().err
        assert run("burn") == cli.UNUSABLE
        assert "aucune image à graver n'est donnée" in capsys.readouterr().err
        assert drive.commands == []


class TestBurnProgress:
    def test_a_line_at_each_step_then_every_five_percent(self) -> None:
        stream = io.StringIO()
        now = [0.0]
        progress = cli._BurnProgress(stream, clock=lambda: now[0])
        progress("Préparation du graveur…", 0.0)
        progress("Gravure : 1,00 Mo sur 100 Mo", 0.01)
        progress("Gravure : 2,00 Mo sur 100 Mo (4×)", 0.02)  # the same step, 1 % further
        progress("Gravure : 7,00 Mo sur 100 Mo (4×)", 0.07)
        progress("Fermeture du disque…", 0.55)
        progress("Fermeture du disque…", 0.56)
        assert stream.getvalue().splitlines() == [
            "  0 %  Préparation du graveur…",
            "  1 %  Gravure : 1,00 Mo sur 100 Mo",
            "  7 %  Gravure : 7,00 Mo sur 100 Mo (4×)",
            " 55 %  Fermeture du disque…",
        ]

    def test_a_step_that_lasts_is_said_again_every_half_minute(self) -> None:
        stream = io.StringIO()
        now = [0.0]
        progress = cli._BurnProgress(stream, clock=lambda: now[0])
        progress("Fermeture du disque…", 0.55)
        now[0] = 29.0
        progress("Fermeture du disque…", 0.55)
        now[0] = 31.0
        progress("Fermeture du disque…", 0.55)
        progress("Disque gravé (non vérifié).", 1.0)
        progress("Disque gravé (non vérifié).", 1.0)  # the end is always said
        assert len(stream.getvalue().splitlines()) == 4


class TestBurnWithTheToolOfTheSystem:
    """``burn --system-tool``: the image is handed to the burning program of the system."""

    TOOL = BurnTool("Graveur d'essai", Path("graveur"), ("{image}",))

    @pytest.fixture
    def image(self, tmp_path: Path) -> Path:
        path = tmp_path / "film.iso"
        path.write_bytes(bytes(2048))
        return path

    @pytest.fixture
    def started(self, monkeypatch: pytest.MonkeyPatch) -> list[tuple[BurnTool, Path]]:
        """The system has a burning tool, which is not really started."""
        calls: list[tuple[BurnTool, Path]] = []
        monkeypatch.setattr(cli, "find_burn_tool", lambda: self.TOOL)
        monkeypatch.setattr(cli, "start_burn", lambda tool, image: calls.append((tool, image)))
        return calls

    def test_the_image_is_handed_to_the_tool_of_the_system(
        self,
        image: Path,
        started: list[tuple[BurnTool, Path]],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run("burn", image, "--system-tool") == cli.SUCCESS
        assert started == [(self.TOOL, image)]
        said = capsys.readouterr().out
        assert said.startswith("Gravure confiée à « Graveur d'essai ». Dans sa fenêtre, ")

    def test_what_is_said_follows_the_language(
        self,
        image: Path,
        started: list[tuple[BurnTool, Path]],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run("burn", "--system-tool", image, language="en") == cli.SUCCESS
        said = capsys.readouterr().out
        assert "Graveur d'essai" in said and "Gravure" not in said and "fenêtre" not in said

    def test_a_system_without_a_burning_tool(
        self,
        image: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(cli, "find_burn_tool", lambda: None)
        assert run("burn", image, "--system-tool") == cli.PROBLEMS
        assert capsys.readouterr().out.startswith("Erreur : Aucun ")

    def test_a_tool_that_does_not_start(
        self,
        image: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        def refuse(tool: BurnTool, image: Path) -> None:
            raise BurnError("Impossible de lancer « Graveur d'essai » : accès refusé")

        monkeypatch.setattr(cli, "find_burn_tool", lambda: self.TOOL)
        monkeypatch.setattr(cli, "start_burn", refuse)
        assert run("burn", image, "--system-tool") == cli.PROBLEMS
        assert capsys.readouterr().out.strip() == (
            "Erreur : Impossible de lancer « Graveur d'essai » : accès refusé"
        )

    def test_an_image_that_does_not_exist(
        self,
        tmp_path: Path,
        started: list[tuple[BurnTool, Path]],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert run("burn", tmp_path / "absente.iso", "--system-tool") == cli.UNUSABLE
        assert started == []
        assert "est introuvable" in capsys.readouterr().err


def test_ctrl_c_outside_a_compilation(
    tools: object, project_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(*args: object, **kwargs: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "assess", interrupted)
    assert run("validate", project_file) == cli.INTERRUPTED


def test_the_progress_shows_each_step_then_every_5_percent() -> None:
    stream = io.StringIO()
    progress = cli._Progress(stream)
    for message, fraction in [("A", 0.0), ("A", 0.04), ("A", 0.05), ("B", 0.051), ("B", 1.0)]:
        progress(message, fraction)
    assert stream.getvalue().splitlines() == ["  0 %  A", "  5 %  A", "  5 %  B", "100 %  B"]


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


@dataclasses.dataclass
class FakeLibbluray:
    """libbluray as a test wants it, whatever the ffmpeg of the machine."""

    answer: Libbluray = dataclasses.field(
        default_factory=lambda: Libbluray(skipped="pas d'essai ici")
    )
    targets: list[Path] = dataclasses.field(default_factory=list)

    def __call__(self, target: Path, **kwargs: Any) -> Libbluray:
        self.targets.append(target)
        return self.answer


@pytest.fixture
def libbluray(monkeypatch: pytest.MonkeyPatch) -> FakeLibbluray:
    fake = FakeLibbluray()
    monkeypatch.setattr(diagnosis, "probe_libbluray", fake)
    return fake


@pytest.mark.usefixtures("libbluray")
class TestInspectAFolder:
    def test_what_is_read_back(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        disc = write_disc(tmp_path / "DISQUE")
        assert run("inspect", disc) == cli.SUCCESS
        captured = capsys.readouterr()
        result = json.loads(captured.out)
        assert (result["kind"], result["path"], result["problems"]) == ("folder", str(disc), [])
        assert len(result["disc"]["index"]["titles"]) == 1
        assert result["disc"]["backup_identical"] == {
            "index.bdmv": True,
            "MovieObject.bdmv": True,
        }
        # without a project, its files are checked with one another
        assert result["compared"] is False
        assert result["checks"] == [
            {"ok": True, "text": "index.bdmv: consistent lengths"},
            {"ok": True, "text": "MovieObject.bdmv: consistent lengths"},
            {"ok": True, "text": "BACKUP/index.bdmv identical to index.bdmv"},
            {"ok": True, "text": "BACKUP/MovieObject.bdmv identical to MovieObject.bdmv"},
        ]
        assert result["libbluray"] == {
            "skipped": "pas d'essai ici",
            "opened": False,
            "playlists": [],
            "streams": [],
            "problem": None,
        }
        assert "Lecture du disque…" in captured.err  # the progress, beside the JSON

    def test_a_file_that_disagrees_with_another(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        disc = write_disc(tmp_path / "DISQUE")
        (disc / "BDMV" / "BACKUP" / "index.bdmv").write_bytes(b"INDX0100")
        assert run("inspect", disc) == cli.PROBLEMS
        assert output(capsys)["problems"] == ["BACKUP/index.bdmv identical to index.bdmv"]

    def test_what_libbluray_cannot_open_is_a_problem(
        self,
        tmp_path: Path,
        libbluray: FakeLibbluray,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        libbluray.answer = Libbluray(problem="bd_open() failed")
        disc = write_disc(tmp_path / "DISQUE")
        assert run("inspect", disc / "BDMV") == cli.PROBLEMS
        result = output(capsys)
        assert result["problems"] == ["libbluray : bd_open() failed"]
        assert result["libbluray"]["problem"] == "bd_open() failed"
        assert libbluray.targets == [disc]  # the disc folder, not BDMV

    @pytest.mark.parametrize("stop", [OperationCancelled, KeyboardInterrupt])
    def test_a_stopped_reading(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        stop: type[BaseException],
    ) -> None:
        def stopped(path: Path, **kwargs: Any) -> diagnosis.Diagnosis:
            raise stop

        monkeypatch.setattr(diagnosis, "diagnose", stopped)
        assert run("inspect", write_disc(tmp_path / "DISQUE")) == cli.INTERRUPTED
        captured = capsys.readouterr()
        assert captured.out == "" and "Lecture annulée." in captured.err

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
        assert result["compared"] is True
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


@pytest.mark.usefixtures("libbluray")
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
        assert "checks" not in result and result["libbluray"]["skipped"] == "pas d'essai ici"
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
