"""Orchestration of the compilation, with a simulated writer and ISO maker.

We check the sequence (plan → images → disc → ISO), the progress, the cancellation, and
above all the **cleanup**: what was created disappears on failure, nothing else is touched.
The real chain is exercised by ``tests/integration/test_disc_pipeline.py``.
"""

from __future__ import annotations

import dataclasses
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from bdstyler import files
from bdstyler.bdmv import DiscPlan, WriteOptions, WriteResult
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core.pipeline import (
    CompileJob,
    CompileSettings,
    Outcome,
    PipelineError,
    assess,
    check_outputs,
    default_iso_backend,
    default_writer,
    execute,
    format_duration,
    prepare,
    suggest_outputs,
)
from bdstyler.encoders.iso import IsoConformance, IsoResult, UdfkitBackend
from bdstyler.models import Background, BackgroundKind, MenuResolution, Project
from bdstyler.tasks import (
    BackendError,
    CancelCheck,
    OperationCancelled,
    ProgressCallback,
    TaskContext,
)

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")


# --------------------------------------------------------------------------- #
# Test doubles
# --------------------------------------------------------------------------- #
@dataclasses.dataclass
class FakeWriter:
    """Writes a fake disc; ``fail`` / ``cancel_at`` / ``crash`` simulate the incidents."""

    name: str = "faux"
    missing: list[str] = dataclasses.field(default_factory=list)
    problems: list[str] = dataclasses.field(default_factory=list)
    fail: str | None = None
    crash: bool = False
    cancel_at: float | None = None  # asks to stop once this fraction is reached
    #: ``ReadOnly`` (conftest): marks what it wrote "read-only" before an incident.
    mark: Any = None
    calls: list[dict[str, Any]] = dataclasses.field(default_factory=list)

    def missing_requirements(self) -> list[str]:
        return list(self.missing)

    def _incident(self, out_dir: Path) -> None:
        if self.mark is not None:  # like the folders of Documents on some Windows profiles
            self.mark.tree(out_dir / "BDMV")
            self.mark(out_dir / "CERTIFICATE", out_dir / ".bdstyler-work-x")
            if sys.platform == "win32":  # the disc folder too (POSIX: ours stays writable)
                self.mark(out_dir)

    def unsupported(self, plan: DiscPlan) -> list[str]:
        return list(self.problems)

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
        self.calls.append({"assets": sorted(assets_dir.rglob("*.png")), "options": options})
        if out_dir.exists() and any(out_dir.iterdir()):  # like the real one: empty output required
            raise BackendError(f"Le dossier de sortie « {out_dir} » doit être vide ou absent.")
        context = TaskContext(progress, cancel)
        (out_dir / "BDMV" / "STREAM").mkdir(parents=True)
        (out_dir / "CERTIFICATE").mkdir()
        (out_dir / ".bdstyler-work-x").mkdir()
        for fraction in (0.25, 0.5, 0.75, 1.0):
            if self.cancel_at is not None and fraction >= self.cancel_at:
                self._incident(out_dir)
                raise OperationCancelled
            if self.fail is not None and fraction >= 0.5:
                self._incident(out_dir)
                raise BackendError(self.fail)
            if self.crash and fraction >= 0.5:
                self._incident(out_dir)
                raise RuntimeError("défaut du programme")
            context.report("Encodage", fraction)
        (out_dir / "BDMV" / "index.bdmv").write_bytes(b"INDX0200")
        return WriteResult(disc_dir=out_dir, clips=(), warnings=("avertissement de l'écrivain",))


@dataclasses.dataclass
class FakeIso:
    name: str = "faux-iso"
    conformance: IsoConformance = IsoConformance.BD_ROM
    missing: list[str] = dataclasses.field(default_factory=list)
    fail: str | None = None
    cancel: bool = False
    calls: list[tuple[Path, str, Path]] = dataclasses.field(default_factory=list)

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
        self.calls.append((folder, label, out_iso))
        if out_iso.exists():  # like UdfkitBackend without "overwrite"
            raise BackendError(f"L'image « {out_iso} » existe déjà.")
        context = TaskContext(progress, cancel)
        out_iso.write_bytes(b"\0" * 2048)  # unfinished image…
        out_iso.with_name(out_iso.name + ".sha256").write_text("abc  image\n")
        if self.cancel:
            raise OperationCancelled
        if self.fail is not None:
            raise BackendError(self.fail)
        context.report("Image", 0.5)
        context.report("Image", 1.0)
        return IsoResult(out_iso, 2048, 1, 3, 2, "abc", verified=True)


def render(project: Project, plan: DiscPlan, directory: Path) -> list[Path]:
    """Pretends to write all the images that the plan names."""
    written = []
    for menu in plan.menus:
        names = [menu.background]
        for button in menu.buttons:
            names += [button.images.normal, button.images.selected, button.images.activated]
        for name in names:
            path = directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"png")
            written.append(path)
    return written


@pytest.fixture
def settings(tmp_path: Path) -> CompileSettings:
    return CompileSettings(disc_dir=tmp_path / "sortie" / "DEMO", iso_path=tmp_path / "DEMO.iso")


def prepared(
    project: Project,
    settings: CompileSettings,
    writer: FakeWriter | None = None,
    iso: FakeIso | None = None,
) -> CompileJob:
    return prepare(
        project,
        settings,
        render_assets=render,
        writer=writer or FakeWriter(),
        iso_backend=iso or FakeIso(),
    )


def recorder() -> tuple[list[tuple[str, float]], Callable[[str, float], None]]:
    seen: list[tuple[str, float]] = []
    return seen, lambda message, fraction: seen.append((message, fraction))


# --------------------------------------------------------------------------- #
class TestAssess:
    def test_a_compilable_project(self, sample_project: Project) -> None:
        result = assess(sample_project, writer=FakeWriter(), iso_backend=FakeIso())
        assert result.plan is not None and result.errors == () and result.iso_errors == ()
        assert result.ready(iso=True)
        # titles never analyzed: the plan warns that the audio tracks are assumed
        assert any("analys" in warning for warning in result.warnings)

    def test_an_uncompilable_project_lists_its_errors(self, sample_project: Project) -> None:
        sample_project.titles.clear()
        result = assess(sample_project, writer=FakeWriter())
        assert result.plan is None and not result.ready(iso=False)
        assert any("titre" in error for error in result.errors)

    def test_what_the_writer_lacks_or_refuses_is_blocking(self, sample_project: Project) -> None:
        writer = FakeWriter(missing=["« ffmpeg » (doit se trouver dans le PATH)"])
        writer.problems = ["cadence de 24 i/s non prise en charge"]
        result = assess(sample_project, writer=writer)
        assert result.errors == (
            "Il manque « ffmpeg » (doit se trouver dans le PATH).",
            "Cadence de 24 i/s non prise en charge.",
        )
        assert not result.ready(iso=False)

    def test_a_720p_menu_blocks_and_says_what_to_do(self, sample_project: Project) -> None:
        sample_project.menus[1].resolution = MenuResolution.HD_720
        result = assess(sample_project, writer=FakeWriter())
        assert result.plan is None and not result.ready(iso=False)
        assert any("seuls les menus 1920 × 1080 peuvent être gravés" in e for e in result.errors)

    def test_a_missing_iso_tool_only_blocks_the_image(self, sample_project: Project) -> None:
        iso = FakeIso(missing=["la bibliothèque Python « udfkit »"])
        result = assess(sample_project, writer=FakeWriter(), iso_backend=iso)
        assert result.iso_errors == ("Il manque la bibliothèque Python « udfkit ».",)
        assert result.ready(iso=False) and not result.ready(iso=True)

    def test_a_missing_video_blocks_before_any_encoding(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        (sample_media / "films" / "bonus.mp4").unlink()
        result = assess(sample_project, writer=FakeWriter())
        assert result.errors == (
            f"La vidéo du titre « Bonus » est introuvable ({Path('films/bonus.mp4')}) : rouvrez "
            "le projet pour la chercher dans un dossier.",
        )
        assert not result.ready(iso=False)

    def test_missing_menu_pictures_are_announced(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        (sample_media / "img" / "logo.png").unlink()
        menu = sample_project.menus[0]
        menu.background = Background(kind=BackgroundKind.IMAGE, image_path=Path("fond.png"))
        result = assess(sample_project, writer=FakeWriter())
        assert result.ready(iso=False)
        assert result.warnings[-2:] == (
            "Menu « Menu principal » : l'image de fond « fond.png » est introuvable ; le fond "
            "sera de couleur unie.",
            "Menu « Menu principal » : l'image « logo.png » est introuvable ; un repère « Image "
            "introuvable » sera gravé à sa place.",
        )


class TestOutputs:
    def test_suggestions_avoid_what_exists(self, tmp_path: Path) -> None:
        assert suggest_outputs(tmp_path, "DEMO") == (tmp_path / "DEMO", tmp_path / "DEMO.iso")
        (tmp_path / "DEMO").mkdir()
        assert suggest_outputs(tmp_path, "DEMO")[0] == tmp_path / "DEMO"  # empty: usable
        (tmp_path / "DEMO" / "BDMV").mkdir()
        assert suggest_outputs(tmp_path, "DEMO") == (tmp_path / "DEMO_2", tmp_path / "DEMO_2.iso")
        (tmp_path / "DEMO_2.iso").write_bytes(b"")
        assert suggest_outputs(tmp_path, "DEMO")[0] == tmp_path / "DEMO_3"

    def test_free_outputs_have_no_problem(self, settings: CompileSettings) -> None:
        assert check_outputs(settings) == []
        assert check_outputs(dataclasses.replace(settings, iso_path=None)) == []

    def test_a_folder_that_is_not_empty_is_refused(self, settings: CompileSettings) -> None:
        settings.disc_dir.mkdir(parents=True)
        (settings.disc_dir / "notes.txt").write_text("à moi")
        (problem,) = check_outputs(settings)
        assert "n'est pas vide" in problem

    def test_a_file_in_place_of_the_folder_is_refused(self, settings: CompileSettings) -> None:
        settings.disc_dir.parent.mkdir(parents=True)
        settings.disc_dir.write_text("fichier")
        assert "est un fichier" in check_outputs(settings)[0]

    def test_an_existing_image_or_companion_is_refused(self, settings: CompileSettings) -> None:
        assert settings.iso_path is not None
        settings.iso_path.write_bytes(b"")
        assert "existe déjà" in check_outputs(settings)[0]
        settings.iso_path.unlink()
        settings.iso_path.with_name("DEMO.iso.manifest.json").write_text("{}")
        assert "existent déjà" in check_outputs(settings)[0]

    def test_the_image_cannot_go_inside_the_disc_folder(self, settings: CompileSettings) -> None:
        inside = dataclasses.replace(settings, iso_path=settings.disc_dir / "DEMO.iso")
        assert check_outputs(inside) == [
            "L'image ISO ne peut pas être écrite dans le dossier du disque."
        ]

    def test_relative_paths_are_refused(self) -> None:
        problems = check_outputs(CompileSettings(Path("DEMO"), Path("DEMO.iso")))
        assert len(problems) == 2 and all("chemin complet" in p for p in problems)


class TestPrepare:
    def test_the_job_has_the_plan_and_the_menu_images(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        job = prepared(sample_project, settings)
        try:
            assert job.plan.volume_label and job.plan.titles
            assert (job.assets_dir / job.plan.menus[0].background).is_file()
            assert job.warnings and job.iso_backend is not None
        finally:
            job.discard()
        assert not job.assets_dir.exists()

    def test_without_an_image_no_iso_tool_is_kept(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        job = prepared(sample_project, dataclasses.replace(settings, iso_path=None))
        job.discard()
        assert job.iso_backend is None

    def test_every_problem_is_listed_before_anything_is_written(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        settings.disc_dir.mkdir(parents=True)
        (settings.disc_dir / "notes.txt").write_text("à moi")
        writer = FakeWriter(missing=["« ffmpeg »"])
        iso = FakeIso(missing=["« udfkit »"])
        with pytest.raises(PipelineError) as error:
            prepared(sample_project, settings, writer, iso)
        assert len(error.value.problems) == 3 and writer.calls == []

    def test_a_menu_rendering_failure_leaves_nothing_behind(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        used: list[Path] = []

        def broken(project: Project, plan: DiscPlan, directory: Path) -> None:
            used.append(directory)
            (directory / "moitie.png").write_bytes(b"png")
            raise RuntimeError("police introuvable")

        with pytest.raises(PipelineError, match="rendu des menus impossible : police introuvable"):
            prepare(
                sample_project,
                settings,
                render_assets=broken,
                writer=FakeWriter(),
                iso_backend=FakeIso(),
            )
        assert used and not used[0].exists()

    def test_an_image_without_an_iso_tool_is_refused(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        with pytest.raises(PipelineError, match="aucun outil d'image ISO"):
            prepare(sample_project, settings, render_assets=render, writer=FakeWriter())


class TestExecute:
    def test_disc_and_image_are_written(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        writer, iso = FakeWriter(), FakeIso()
        job = prepared(sample_project, settings, writer, iso)
        seen, progress = recorder()
        report = execute(job, progress=progress)
        assert report.outcome is Outcome.SUCCEEDED
        assert report.disc_dir == settings.disc_dir and report.iso is not None
        assert (settings.disc_dir / "BDMV" / "index.bdmv").is_file()
        assert iso.calls == [(settings.disc_dir, job.plan.volume_label, settings.iso_path)]
        assert "image ISO" in report.message and "relue et vérifiée" in report.message
        assert "avertissement de l'écrivain" in report.warnings
        assert not job.assets_dir.exists()  # temporary images deleted
        # the writer saw the images; its progress takes 0–90 %, the image 90–100 %
        assert writer.calls[0]["assets"]
        fractions = [fraction for _, fraction in seen]
        assert fractions == [0.225, 0.45, 0.675, 0.9, 0.95, 1.0]

    def test_without_an_image_the_disc_takes_the_whole_bar(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        job = prepared(sample_project, dataclasses.replace(settings, iso_path=None))
        seen, progress = recorder()
        report = execute(job, progress=progress)
        assert report.outcome is Outcome.SUCCEEDED and report.iso is None
        assert [fraction for _, fraction in seen] == [0.25, 0.5, 0.75, 1.0]
        assert report.message.startswith("Disque compilé en ")

    def test_draft_is_passed_to_the_writer(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        writer = FakeWriter()
        execute(prepared(sample_project, dataclasses.replace(settings, draft=True), writer))
        assert writer.calls[0]["options"] == WriteOptions(draft=True)

    def test_a_writer_failure_removes_the_disc(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        job = prepared(sample_project, settings, FakeWriter(fail="ffmpeg a échoué"))
        report = execute(job)
        assert report.outcome is Outcome.FAILED and report.disc_dir is None
        assert report.message == "La compilation a échoué : ffmpeg a échoué"
        assert not settings.disc_dir.exists()  # created by us: removed entirely
        assert settings.disc_dir.parent.exists()  # but not its parent
        assert settings.iso_path is not None and not settings.iso_path.exists()

    def test_a_cancel_during_the_disc_leaves_nothing(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        job = prepared(sample_project, settings, FakeWriter(cancel_at=0.5))
        report = execute(job)
        assert report.outcome is Outcome.CANCELLED and report.disc_dir is None
        assert "rien n'a été conservé" in report.message and not settings.disc_dir.exists()
        assert not job.assets_dir.exists()

    def test_a_cancel_asked_before_the_start_writes_nothing(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        writer = FakeWriter()
        report = execute(prepared(sample_project, settings, writer), cancel=lambda: True)
        assert report.outcome is Outcome.CANCELLED and writer.calls == []

    def test_an_empty_folder_chosen_by_the_user_is_kept_but_emptied(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        settings.disc_dir.mkdir(parents=True)
        execute(prepared(sample_project, settings, FakeWriter(fail="échec")))
        assert settings.disc_dir.is_dir() and list(settings.disc_dir.iterdir()) == []

    def test_files_that_are_not_ours_are_never_removed(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        job = prepared(sample_project, settings)  # empty output at preparation…
        settings.disc_dir.mkdir(parents=True)
        (settings.disc_dir / "BDMV").mkdir()  # … filled in the meantime by someone else
        (settings.disc_dir / "BDMV" / "a-moi.txt").write_text("précieux")
        report = execute(job)
        assert report.outcome is Outcome.FAILED and "doit être vide" in report.message
        assert (settings.disc_dir / "BDMV" / "a-moi.txt").read_text() == "précieux"

    def test_an_image_failure_keeps_the_complete_disc(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        report = execute(prepared(sample_project, settings, iso=FakeIso(fail="disque plein")))
        assert report.outcome is Outcome.FAILED and report.disc_dir == settings.disc_dir
        assert "L'image ISO n'a pas pu être créée : disque plein" in report.message
        assert "conservé" in report.message
        assert (settings.disc_dir / "BDMV" / "index.bdmv").is_file()
        assert settings.iso_path is not None
        assert list(settings.iso_path.parent.glob("DEMO.iso*")) == []  # image and companions

    def test_a_cancel_during_the_image_keeps_the_complete_disc(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        report = execute(prepared(sample_project, settings, iso=FakeIso(cancel=True)))
        assert report.outcome is Outcome.CANCELLED and report.disc_dir == settings.disc_dir
        assert report.message.startswith("Image ISO annulée.")
        assert settings.iso_path is not None and not settings.iso_path.exists()

    def test_an_image_that_appeared_meanwhile_is_never_removed(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        job = prepared(sample_project, settings)
        assert settings.iso_path is not None
        settings.iso_path.write_bytes(b"image d'un autre")
        report = execute(job)
        assert report.outcome is Outcome.FAILED and "existe déjà" in report.message
        assert settings.iso_path.read_bytes() == b"image d'un autre"

    def test_a_program_defect_is_raised_after_cleaning_up(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        job = prepared(sample_project, settings, FakeWriter(crash=True))
        with pytest.raises(RuntimeError, match="défaut du programme"):
            execute(job)
        assert not settings.disc_dir.exists() and not job.assets_dir.exists()


class TestCleanupObstacles:
    """Folders marked "read-only" (some Windows profiles mark all of Documents that way) do not
    stay behind; what cannot be erased all the same is named, never passed over."""

    @pytest.fixture
    def stubborn(self, monkeypatch: pytest.MonkeyPatch) -> Callable[[str], None]:
        """``stubborn("BDMV")``: erasing an entry of that name fails (a file still open…)."""
        refused: set[str] = set()
        real = files.remove_path

        def remove_path(path: Path) -> None:
            if path.name in refused:
                raise PermissionError(13, "fichier ouvert", str(path))
            real(path)

        monkeypatch.setattr(files, "remove_path", remove_path)
        return refused.add

    def test_a_failure_in_read_only_folders_leaves_nothing(
        self, sample_project: Project, settings: CompileSettings, read_only: Any
    ) -> None:
        writer = FakeWriter(fail="ffmpeg a échoué", mark=read_only)
        report = execute(prepared(sample_project, settings, writer))
        assert report.message == "La compilation a échoué : ffmpeg a échoué"
        assert not settings.disc_dir.exists() and settings.disc_dir.parent.exists()

    def test_a_cancel_in_read_only_folders_leaves_nothing(
        self, sample_project: Project, settings: CompileSettings, read_only: Any
    ) -> None:
        writer = FakeWriter(cancel_at=0.5, mark=read_only)
        report = execute(prepared(sample_project, settings, writer))
        assert report.message == "Compilation annulée : rien n'a été conservé."
        assert not settings.disc_dir.exists()

    def test_a_cancel_names_what_stays(
        self, sample_project: Project, settings: CompileSettings, stubborn: Callable[[str], None]
    ) -> None:
        stubborn("BDMV")
        report = execute(prepared(sample_project, settings, FakeWriter(cancel_at=0.5)))
        bdmv = settings.disc_dir / "BDMV"
        assert report.outcome is Outcome.CANCELLED and report.disc_dir is None
        assert report.message == (
            f"Compilation annulée. Impossible d'effacer « {bdmv} » : supprimez-le vous-même."
        )
        assert bdmv.is_dir() and not (settings.disc_dir / "CERTIFICATE").exists()

    def test_a_failure_names_what_stays(
        self, sample_project: Project, settings: CompileSettings, stubborn: Callable[[str], None]
    ) -> None:
        stubborn("BDMV")
        stubborn("CERTIFICATE")
        report = execute(prepared(sample_project, settings, FakeWriter(fail="échec")))
        disc = settings.disc_dir
        assert report.outcome is Outcome.FAILED
        assert report.message == (
            f"La compilation a échoué : échec. Impossible d'effacer « {disc / 'BDMV'} » ; "
            f"« {disc / 'CERTIFICATE'} » : supprimez-les vous-même."
        )
        assert not (disc / ".bdstyler-work-x").exists()  # the rest is gone

    def test_an_image_that_stays_is_named(
        self, sample_project: Project, settings: CompileSettings, stubborn: Callable[[str], None]
    ) -> None:
        assert settings.iso_path is not None
        stubborn(settings.iso_path.name)
        report = execute(prepared(sample_project, settings, iso=FakeIso(fail="disque plein")))
        assert report.outcome is Outcome.FAILED and report.disc_dir == settings.disc_dir
        assert report.message.startswith("L'image ISO n'a pas pu être créée : disque plein — ")
        assert report.message.endswith(
            f". Impossible d'effacer « {settings.iso_path} » : supprimez-le vous-même."
        )
        assert not settings.iso_path.with_name("DEMO.iso.sha256").exists()

    def test_an_image_cancelled_with_a_file_that_stays(
        self, sample_project: Project, settings: CompileSettings, stubborn: Callable[[str], None]
    ) -> None:
        assert settings.iso_path is not None
        stubborn(settings.iso_path.name)
        report = execute(prepared(sample_project, settings, iso=FakeIso(cancel=True)))
        assert report.outcome is Outcome.CANCELLED
        assert report.message.startswith("Image ISO annulée. Le dossier du disque")
        assert "Impossible d'effacer" in report.message

    def test_the_prepared_images_go_even_marked_read_only(
        self, sample_project: Project, settings: CompileSettings, read_only: Any
    ) -> None:
        job = prepared(sample_project, settings)
        read_only.tree(job.assets_dir)
        job.discard()
        assert not job.assets_dir.exists()


class TestHelpers:
    @pytest.mark.parametrize(
        ("seconds", "text"),
        [(0, "0:00"), (42.4, "0:42"), (725, "12:05"), (3723, "1:02:03"), (-5, "0:00")],
    )
    def test_durations_are_readable(self, seconds: float, text: str) -> None:
        assert format_duration(seconds) == text

    def test_default_tools(self) -> None:
        assert isinstance(default_writer(), BdmvkitWriter)
        assert isinstance(default_iso_backend(), UdfkitBackend)
