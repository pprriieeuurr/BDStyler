"""Orchestration of the compilation, with a simulated writer and ISO maker.

We check the sequence (plan → images → disc → ISO), the progress, the cancellation, and
above all the **cleanup**: what was created disappears on failure, nothing else is touched.
The real chain is exercised by ``tests/integration/test_disc_pipeline.py``.
"""

from __future__ import annotations

import copy
import dataclasses
import re
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler import files, i18n
from bdstyler.bdmv import DiscPlan, PlanError, WriteOptions, WriteResult, compile_project
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.capacity import (
    BD25_BYTES,
    BD50_BYTES,
    DVD5_BYTES,
    DVD9_BYTES,
    Content,
    image_size,
    measure,
)
from bdstyler.bdmv.plan import AudioPlan
from bdstyler.core import pipeline
from bdstyler.core.pipeline import (
    CompileJob,
    CompileSettings,
    DiscUsage,
    Outcome,
    PipelineError,
    UsageLevel,
    assess,
    capacity_caution,
    check_outputs,
    check_space,
    default_iso_backend,
    default_writer,
    disc_usage,
    execute,
    format_duration,
    prepare,
    size_outlook,
    suggest_outputs,
    usage_lines,
    video_outlook,
)
from bdstyler.core.video_format import apply_video_format
from bdstyler.encoders.iso import IsoConformance, IsoResult, UdfkitBackend
from bdstyler.i18n import format_size
from bdstyler.models import (
    FPS_23_976,
    Ac3BitRate,
    AudioMode,
    AudioStreamInfo,
    Background,
    BackgroundKind,
    Button,
    DiscType,
    EncodingMode,
    ImageElement,
    MediaInfo,
    Menu,
    MenuMusic,
    MenuResolution,
    Project,
    Rect,
    Title,
    TrackSelection,
    VideoFormat,
    VideoQuality,
    VideoStreamInfo,
)
from bdstyler.tasks import (
    BackendError,
    CancelCheck,
    OperationCancelled,
    ProgressCallback,
    TaskContext,
)

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")

GB = 1_000_000_000


def copied(title: Title) -> None:
    """Gives ``title`` an analysis of a compliant video, and asks for its copy as it is."""
    title.encoding = EncodingMode.REMUX
    title.media = MediaInfo(
        path=title.source_path or Path("film.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_23_976,
            pixel_format="yuv420p",
        ),
    )


def analyze(project: Project, *seconds: float | None) -> None:
    """Gives each title the analysis of a compliant video of that many seconds (``None``: none)."""
    for title, length in zip(project.titles, seconds, strict=True):
        title.media = (
            None
            if length is None
            else MediaInfo(
                path=title.source_path or Path("film.mkv"),
                duration_ms=round(length * 1000),
                video=VideoStreamInfo(
                    codec="h264",
                    profile="High",
                    level="4.1",
                    width=1920,
                    height=1080,
                    frame_rate=FPS_23_976,
                    pixel_format="yuv420p",
                ),
            )
        )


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
    bound: int | None = None  # what ``size_bound`` answers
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
class FittingWriter(FakeWriter):
    """Fits the video to the disc: its rates, and a bound for each encoding."""

    rates: tuple[int, ...] = (18_000_000, 18_000_000)

    def size_bound(self, plan: DiscPlan) -> int | None:
        return 20 * GB if plan.video_quality is VideoQuality.FIT else 60 * GB

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        return self.rates if plan.video_quality is VideoQuality.FIT else None


@dataclasses.dataclass
class RatedWriter(FakeWriter):
    """A bound of its own whatever the quality; ``rates`` for the video fitted to the disc."""

    rates: tuple[int, ...] | None = (18_000_000, 18_000_000)

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        return self.rates if plan.video_quality is VideoQuality.FIT else None


@dataclasses.dataclass
class SpyWriter(RatedWriter):
    """Records which questions of the writer protocol are asked; anything else fails."""

    asked: list[str] = dataclasses.field(default_factory=list)

    def size_bound(self, plan: DiscPlan) -> int | None:
        self.asked.append("size_bound")
        return super().size_bound(plan)

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        self.asked.append("video_rates")
        return super().video_rates(plan)

    def missing_requirements(self) -> list[str]:
        raise AssertionError("looked for the tools")

    def unsupported(self, plan: DiscPlan) -> list[str]:
        raise AssertionError("asked what the writer refuses")

    def write(self, *args: Any, **kwargs: Any) -> WriteResult:
        raise AssertionError("wrote a disc")


@dataclasses.dataclass
class FakeIso:
    name: str = "faux-iso"
    conformance: IsoConformance = IsoConformance.BD_ROM
    missing: list[str] = dataclasses.field(default_factory=list)
    fail: str | None = None
    cancel: bool = False
    size: int = 2048  # of the image it says it wrote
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
        return IsoResult(out_iso, self.size, 1, 3, 2, "abc", verified=True)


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

    def test_a_menu_of_the_other_size_blocks_and_says_what_to_do(
        self, sample_project: Project
    ) -> None:
        sample_project.menus[1].resolution = MenuResolution.HD_720
        result = assess(sample_project, writer=FakeWriter())
        assert result.plan is None and not result.ready(iso=False)
        said = "le disque en 1920 × 1080 : convertissez-le au format du disque"
        assert any(said in error for error in result.errors)

    def test_a_720_project_is_judged_writable_and_keeps_its_warning(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        # the writer writes the format now (EXPERIMENTAL): nothing stands against the plan but
        # what any disc may lack, the tools; and the plan says that no player has tried it
        apply_video_format(sample_project, VideoFormat.HD_720)
        writer = BdmvkitWriter()
        result = assess(sample_project, writer=writer)
        assert result.plan is not None and result.plan.video_format is VideoFormat.HD_720
        assert writer.unsupported(result.plan) == []
        assert all(error.startswith("Il manque") for error in result.errors)
        assert not any("720p n'est pas encore gérée" in error for error in result.errors)
        said = "expérimental, essayé en partie sur une seule platine"
        assert any(said in w for w in result.warnings)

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

    def test_a_missing_video_behind_a_menu_blocks_too(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        video = sample_media / "loop.mp4"
        video.write_bytes(b"x")
        menu = sample_project.menus[0]
        menu.background = Background(kind=BackgroundKind.VIDEO, video_path=video)
        plan = assess(sample_project, writer=FakeWriter()).plan
        assert plan is not None and plan.menus[0].video == video
        video.unlink()
        result = assess(sample_project, writer=FakeWriter())
        assert result.plan is None  # the compilation says it, before any encoding
        assert any(f"vidéo de fond « {video} » est introuvable" in e for e in result.errors)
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

    def test_menu_pictures_that_cannot_be_read_are_announced(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        (sample_media / "fond.png").write_bytes(b"abime")
        menu = sample_project.menus[0]
        menu.background = Background(kind=BackgroundKind.IMAGE, image_path=Path("fond.png"))
        asked: list[Path] = []

        def unreadable(path: Path) -> bool:
            asked.append(path)
            return False

        result = assess(sample_project, writer=FakeWriter(), readable=unreadable)
        assert result.ready(iso=False)  # a warning: the disc is burned without them
        assert result.warnings[-2:] == (
            "Menu « Menu principal » : l'image de fond « fond.png » ne peut pas être lue "
            "(fichier abîmé ou format inconnu) ; le fond sera de couleur unie.",
            "Menu « Menu principal » : l'image « logo.png » ne peut pas être lue (fichier abîmé "
            "ou format inconnu) ; un repère « Image introuvable » sera gravé à sa place.",
        )
        assert asked == [Path("fond.png"), Path("img/logo.png")]

    def test_only_the_pictures_found_are_read(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        menu = sample_project.menus[0]
        menu.background = Background(kind=BackgroundKind.IMAGE, image_path=Path("fond.png"))
        asked: list[Path] = []

        def readable(path: Path) -> bool:
            asked.append(path)
            return True

        result = assess(sample_project, writer=FakeWriter(), readable=readable)
        assert asked == [Path("img/logo.png")]  # the background is missing: said so, not read
        assert result.warnings[-1] == (
            "Menu « Menu principal » : l'image de fond « fond.png » est introuvable ; le fond "
            "sera de couleur unie."
        )
        assert not any("ne peut pas être lue" in warning for warning in result.warnings)

    def test_the_pictures_of_a_popup_are_announced_with_the_movie_that_has_it(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        (sample_media / "abime.png").write_bytes(b"abime")
        film, bonus = sample_project.titles
        film.popup = Menu(
            elements=[
                Button(label="Fermer", rect=Rect(100, 900, 300, 90)),
                ImageElement(path=Path("img/absente.png"), rect=Rect(500, 900, 90, 90)),
                ImageElement(path=Path("abime.png"), rect=Rect(700, 900, 90, 90)),
                ImageElement(path=Path("cachee.png"), rect=Rect(900, 900, 90, 90), visible=False),
                ImageElement(rect=Rect(1100, 900, 90, 90)),  # none chosen yet
            ],
            # the movie is behind this menu: its background is drawn nowhere
            background=Background(kind=BackgroundKind.IMAGE, image_path=Path("nulle-part.png")),
        )
        bonus.popup = Menu(elements=[Button(label="Fermer", rect=Rect(100, 900, 300, 90))])
        asked: list[Path] = []

        def readable(path: Path) -> bool:
            asked.append(path)
            return path.name == "logo.png"

        result = assess(sample_project, writer=FakeWriter(), readable=readable)
        assert result.ready(iso=False)  # warnings: the disc is burned without them
        assert result.warnings[-2:] == (
            "« Film » : l'image « absente.png » de son menu pop-up est introuvable ; un repère "
            "« Image introuvable » sera gravé à sa place.",
            "« Film » : l'image « abime.png » de son menu pop-up ne peut pas être lue (fichier "
            "abîmé ou format inconnu) ; un repère « Image introuvable » sera gravé à sa place.",
        )
        assert asked == [Path("img/logo.png"), Path("abime.png")]
        said = " ".join(result.warnings)
        assert "nulle-part.png" not in said and "cachee.png" not in said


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

    def test_the_folder_of_the_image_may_be_missing(
        self, settings: CompileSettings, tmp_path: Path
    ) -> None:
        """Like that of the disc folder: the compilation makes it."""
        deep = dataclasses.replace(settings, iso_path=tmp_path / "images" / "2025" / "DEMO.iso")
        assert check_outputs(deep) == []

    def test_a_file_in_the_way_of_the_image_is_refused(
        self, settings: CompileSettings, tmp_path: Path
    ) -> None:
        (tmp_path / "notes.txt").write_text("à moi")
        for iso_path in (
            tmp_path / "notes.txt" / "DEMO.iso",
            tmp_path / "notes.txt" / "images" / "2025" / "DEMO.iso",
        ):
            blocked = dataclasses.replace(settings, iso_path=iso_path)
            assert check_outputs(blocked) == [
                f"« {tmp_path / 'notes.txt'} » est un fichier, pas un dossier."
            ]

    @pytest.mark.skipif(sys.platform != "win32", reason="on POSIX every path has its root")
    def test_an_image_on_a_volume_that_is_not_there_is_refused(
        self, settings: CompileSettings
    ) -> None:
        letter = next((c for c in "ZYXWVUTSRQPONMLKJIHG" if not Path(f"{c}:/").exists()), None)
        if letter is None:
            pytest.skip("every drive letter is taken")
        away = dataclasses.replace(settings, iso_path=Path(f"{letter}:/images/DEMO.iso"))
        assert check_outputs(away) == [f"« {letter}:\\ » est introuvable."]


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

    def test_an_image_that_could_not_be_written_is_refused_before_anything_is_encoded(
        self, sample_project: Project, settings: CompileSettings, tmp_path: Path
    ) -> None:
        (tmp_path / "notes.txt").write_text("à moi")
        blocked = dataclasses.replace(settings, iso_path=tmp_path / "notes.txt" / "DEMO.iso")
        writer, iso = FakeWriter(), FakeIso()
        with pytest.raises(PipelineError, match="est un fichier, pas un dossier") as error:
            prepared(sample_project, blocked, writer, iso)
        assert len(error.value.problems) == 1 and writer.calls == [] and iso.calls == []
        assert not settings.disc_dir.exists()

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

    @pytest.mark.parametrize("error", [StopIteration(), AssertionError(), KeyError()])
    def test_a_menu_rendering_failure_without_a_message_is_named_by_its_type(
        self, sample_project: Project, settings: CompileSettings, error: Exception
    ) -> None:
        def broken(project: Project, plan: DiscPlan, directory: Path) -> None:
            raise error

        with pytest.raises(PipelineError) as refusal:
            prepare(
                sample_project,
                settings,
                render_assets=broken,
                writer=FakeWriter(),
                iso_backend=FakeIso(),
            )
        reason = f"rendu des menus impossible : {type(error).__name__}"
        assert refusal.value.problems == (reason,)
        assert str(refusal.value) == f"Compilation impossible : {reason}"

    def test_an_image_without_an_iso_tool_is_refused(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        with pytest.raises(PipelineError, match="aucun outil d'image ISO"):
            prepare(sample_project, settings, render_assets=render, writer=FakeWriter())

    def test_the_pictures_are_read_before_anything_is_drawn(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        job = prepare(
            sample_project,
            settings,
            render_assets=render,
            writer=FakeWriter(),
            iso_backend=FakeIso(),
            readable=lambda path: False,
        )
        job.discard()
        assert job.warnings[-1] == (
            "Menu « Menu principal » : l'image « logo.png » ne peut pas être lue (fichier abîmé "
            "ou format inconnu) ; un repère « Image introuvable » sera gravé à sa place."
        )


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

    def test_the_missing_folder_of_the_image_is_made(
        self, sample_project: Project, settings: CompileSettings, tmp_path: Path
    ) -> None:
        iso_path = tmp_path / "images" / "2025" / "DEMO.iso"
        iso = FakeIso()
        job = prepared(sample_project, dataclasses.replace(settings, iso_path=iso_path), iso=iso)
        assert not iso_path.parent.parent.exists()  # nothing is made before the image is written
        report = execute(job)
        assert report.outcome is Outcome.SUCCEEDED and report.iso is not None
        assert report.iso.path == iso_path and iso_path.is_file()
        assert iso.calls == [(settings.disc_dir, job.plan.volume_label, iso_path)]

    def test_a_folder_of_the_image_that_cannot_be_made_keeps_the_complete_disc(
        self, sample_project: Project, settings: CompileSettings, tmp_path: Path
    ) -> None:
        iso_path = tmp_path / "images" / "DEMO.iso"
        iso = FakeIso()
        job = prepared(sample_project, dataclasses.replace(settings, iso_path=iso_path), iso=iso)
        (tmp_path / "images").write_text("un fichier, entre-temps")
        report = execute(job)
        assert report.outcome is Outcome.FAILED and report.disc_dir == settings.disc_dir
        assert "L'image ISO n'a pas pu être créée" in report.message
        assert "conservé" in report.message and iso.calls == []
        assert (settings.disc_dir / "BDMV" / "index.bdmv").is_file()
        assert (tmp_path / "images").read_text() == "un fichier, entre-temps"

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

    def test_what_stays_is_named_in_name_order(
        self,
        sample_project: Project,
        settings: CompileSettings,
        stubborn: Callable[[str], None],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The same message on every system, whatever order it lists the disc folder in."""
        listed = Path.iterdir

        def backwards(folder: Path) -> Iterator[Path]:
            return iter(sorted(listed(folder), reverse=True))

        monkeypatch.setattr(Path, "iterdir", backwards)
        for name in ("CERTIFICATE", "BDMV", ".bdstyler-work-x"):
            stubborn(name)
        report = execute(prepared(sample_project, settings, FakeWriter(fail="échec")))
        disc = settings.disc_dir
        assert report.message == (
            "La compilation a échoué : échec. Impossible d'effacer "
            f"« {disc / '.bdstyler-work-x'} » ; « {disc / 'BDMV'} » ; "
            f"« {disc / 'CERTIFICATE'} » : supprimez-les vous-même."
        )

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


class TestRoom:
    """Before anything is written: the free space of the outputs, the disc it needs."""

    def test_the_writer_bounds_the_size(self, sample_project: Project) -> None:
        assert assess(sample_project, writer=FakeWriter(bound=123)).size_bound == 123
        sample_project.titles.clear()  # no plan: nothing to bound
        assert assess(sample_project, writer=FakeWriter(bound=123)).size_bound is None

    def test_without_a_bound_nothing_is_said(self, settings: CompileSettings) -> None:
        assert check_space(settings, None) == []

    def test_outputs_on_one_volume_add_up(
        self, settings: CompileSettings, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(pipeline, "_room", lambda path: (1, 15 * GB))
        assert check_space(dataclasses.replace(settings, iso_path=None), 10 * GB) == []
        assert check_space(settings, 10 * GB) == [  # 10 GB of folder, as much of image
            f"Le volume de « {settings.disc_dir} » n'a que 15,00 Go de libre ; selon "
            "l'encodage, la compilation peut demander jusqu'à 20,00 Go."
        ]

    @pytest.mark.parametrize(
        ("image", "needed"),
        [("none", "18,00 Go"), ("same volume", "20,00 Go"), ("another", "18,00 Go")],
    )
    def test_the_folding_of_a_truehd_takes_room_beside_the_disc(
        self,
        settings: CompileSettings,
        monkeypatch: pytest.MonkeyPatch,
        image: str,
        needed: str,
    ) -> None:
        """A movie with a TrueHD is written twice for a while, before the image is made."""
        monkeypatch.setattr(pipeline, "fold_room", lambda plan: 8 * GB)
        if image == "none":
            settings = dataclasses.replace(settings, iso_path=None)
        rooms = {settings.disc_dir: (1, 5 * GB), settings.iso_path: (1, 5 * GB)}
        if image == "another":
            rooms[settings.iso_path] = (2, 50 * GB)
        monkeypatch.setattr(pipeline, "_room", rooms.__getitem__)
        assert check_space(settings, 10 * GB, SimpleNamespace(titles=())) == [
            f"Le volume de « {settings.disc_dir} » n'a que 5,00 Go de libre ; selon "
            f"l'encodage, la compilation peut demander jusqu'à {needed}."
        ]

    @pytest.mark.parametrize(
        ("draft", "quality", "counted"),
        [
            (False, VideoQuality.FIT, VideoQuality.FIT),
            (True, VideoQuality.FIT, VideoQuality.STANDARD),  # a draft is not fitted to the disc
            (True, VideoQuality.HIGH, VideoQuality.HIGH),
        ],
    )
    def test_the_folding_counts_the_video_as_it_is_encoded(
        self,
        settings: CompileSettings,
        monkeypatch: pytest.MonkeyPatch,
        draft: bool,
        quality: VideoQuality,
        counted: VideoQuality,
    ) -> None:
        @dataclasses.dataclass(frozen=True)
        class Plan:
            video_quality: VideoQuality
            titles: tuple[object, ...] = ()

        asked: list[VideoQuality] = []
        monkeypatch.setattr(
            pipeline, "fold_room", lambda plan: asked.append(plan.video_quality) or 0
        )
        monkeypatch.setattr(pipeline, "_room", lambda path: (1, 50 * GB))
        check_space(dataclasses.replace(settings, draft=draft), 10 * GB, Plan(quality))  # type: ignore[arg-type]
        assert asked == [counted]

    def test_outputs_on_two_volumes_count_apart(
        self, settings: CompileSettings, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        rooms = {settings.disc_dir: (1, 15 * GB), settings.iso_path: (2, 5 * GB)}
        monkeypatch.setattr(pipeline, "_room", rooms.__getitem__)
        assert check_space(settings, 10 * GB) == [
            f"Le volume de « {settings.iso_path} » n'a que 5,00 Go de libre ; selon "
            "l'encodage, la compilation peut demander jusqu'à 10,00 Go."
        ]

    def test_a_volume_that_cannot_be_read_says_nothing(
        self, settings: CompileSettings, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(pipeline, "_room", lambda path: None)
        assert check_space(settings, 10 * GB) == []

    def test_the_volume_of_a_folder_still_to_create(self, tmp_path: Path) -> None:
        settings = CompileSettings(disc_dir=tmp_path / "pas" / "encore" / "DEMO")
        assert check_space(settings, 1) == []
        [warning] = check_space(settings, 10**18)  # an exabyte: no volume has that much
        assert warning.startswith(f"Le volume de « {settings.disc_dir} » n'a que ")

    @pytest.mark.parametrize(
        ("bound", "disc", "fits", "text"),
        [
            (
                20 * GB,
                DiscType.BD25,
                True,
                "Taille : 20,00 Go au plus, de quoi tenir sur un BD-25.",
            ),
            (
                BD25_BYTES,
                DiscType.BD25,
                True,
                "Taille : 25,03 Go au plus, de quoi tenir sur un BD-25.",
            ),
            (
                BD25_BYTES + 1,
                DiscType.BD25,
                False,
                "Taille : jusqu'à 25,03 Go selon l'encodage, peut-être plus qu'un BD-25 n'en "
                "contient (un BD-50 suffira) ; la taille réelle sera vérifiée à la fin. La vidéo "
                "« Ajustée au disque » est calculée pour tenir sur un BD-25.",
            ),
            (
                BD25_BYTES + 1,
                DiscType.BD50,
                True,
                "Taille : 25,03 Go au plus, de quoi tenir sur un BD-50.",
            ),
            (
                BD50_BYTES + 1,
                DiscType.BD25,
                False,
                "Taille : jusqu'à 50,05 Go selon l'encodage, peut-être plus qu'un BD-25 n'en "
                "contient ; la taille réelle sera vérifiée à la fin. La vidéo « Ajustée au "
                "disque » est calculée pour tenir sur un BD-25.",
            ),
            (
                BD50_BYTES + 1,
                DiscType.BD50,
                False,
                "Taille : jusqu'à 50,05 Go selon l'encodage, peut-être plus qu'un BD-50 n'en "
                "contient ; la taille réelle sera vérifiée à la fin. La vidéo « Ajustée au "
                "disque » est calculée pour tenir sur un BD-50.",
            ),
        ],
    )
    def test_the_disc_chosen_holds_it_or_maybe_not(
        self, sample_project: Project, bound: int, disc: DiscType, fits: bool, text: str
    ) -> None:
        plan = dataclasses.replace(compile_project(sample_project), disc_type=disc)
        assert size_outlook(bound, plan) == (fits, text)

    def test_fitted_to_the_disc_the_advice_to_fit_it_is_left_out(
        self, sample_project: Project
    ) -> None:
        plan = dataclasses.replace(
            compile_project(sample_project), video_quality=VideoQuality.FIT
        )  # a draft, or a disc where nothing is left for the picture: the bound of the peak
        assert size_outlook(BD25_BYTES + 1, plan) == (
            False,
            "Taille : jusqu'à 25,03 Go selon l'encodage, peut-être plus qu'un BD-25 n'en "
            "contient (un BD-50 suffira) ; la taille réelle sera vérifiée à la fin.",
        )


class TestVideo:
    """How the movies will be encoded: the line of the checks, the rates fitted to the disc."""

    def test_at_constant_quality(self, sample_project: Project) -> None:
        plan = compile_project(sample_project)
        assert video_outlook(plan, None) == (
            "Vidéo : qualité standard, constante (CRF 19) ; la taille dépend des images."
        )
        high = dataclasses.replace(plan, video_quality=VideoQuality.HIGH)
        assert video_outlook(high, None) == (
            "Vidéo : haute qualité, constante (CRF 17) ; la taille dépend des images, plus "
            "grande qu'en qualité standard."
        )

    def test_fitted_to_the_disc(self, sample_project: Project) -> None:
        plan = dataclasses.replace(
            compile_project(sample_project),
            disc_type=DiscType.BD50,
            video_quality=VideoQuality.FIT,
        )
        assert video_outlook(plan, None) == (
            "Vidéo ajustée au BD-50 : son débit sera calculé à l'écriture, une fois les vidéos "
            "mesurées."
        )
        assert video_outlook(plan, (17_840_000, 17_840_000)) == (
            "Vidéo ajustée au BD-50 : 17,8 Mbit/s en moyenne."
        )
        assert video_outlook(plan, (38_812_444, 40_000_000)) == (
            "Vidéo ajustée au BD-50 : de 38,8 Mbit/s à 40,0 Mbit/s en moyenne selon le film."
        )

    def test_a_copied_movie_is_not_fitted(self, sample_project: Project) -> None:
        copied(sample_project.titles[0])
        sample_project.disc.video_quality = VideoQuality.FIT
        plan = compile_project(sample_project)
        assert [title.copy_video for title in plan.titles] == [True, False]
        assert video_outlook(plan, (4_000_000, 17_840_000)) == (
            "Vidéo ajustée au BD-25 : 17,8 Mbit/s en moyenne."
        )
        low = assess(sample_project, writer=FittingWriter(rates=(4_160_000, 7_000_000)))
        assert low.video_warnings == ()  # the copy keeps its own rate: no floor for it

    @pytest.mark.parametrize("quality", list(VideoQuality))
    def test_every_movie_copied(self, sample_project: Project, quality: VideoQuality) -> None:
        for title in sample_project.titles:
            copied(title)
        sample_project.disc.video_quality = quality
        plan = compile_project(sample_project)
        assert video_outlook(plan, None) == (
            "Vidéo : copiée telle quelle, sans ré-encodage (expérimental)."
        )

    def test_the_assessment_has_the_rates_and_a_bound_for_each_mode(
        self, sample_project: Project
    ) -> None:
        writer = FittingWriter()
        standard = assess(sample_project, writer=writer)
        assert standard.video_rates is None
        assert standard.bound(draft=False) == standard.bound(draft=True) == 60 * GB
        sample_project.disc.video_quality = VideoQuality.FIT
        fitted = assess(sample_project, writer=writer)
        assert fitted.video_rates == (18_000_000, 18_000_000)
        assert fitted.bound(draft=False) == 20 * GB
        assert fitted.bound(draft=True) == 60 * GB  # a draft is encoded at constant quality

    def test_a_job_knows_the_room_and_the_rates_of_its_settings(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        sample_project.disc.video_quality = VideoQuality.FIT
        job = prepared(sample_project, settings, writer=FittingWriter())
        assert (job.size_bound, job.video_rates) == (20 * GB, (18_000_000, 18_000_000))
        job.discard()
        draft = prepared(sample_project, dataclasses.replace(settings, draft=True), FittingWriter())
        assert (draft.size_bound, draft.video_rates) == (60 * GB, None)
        draft.discard()

    @pytest.mark.parametrize(
        ("disc", "advice"),
        [
            (
                DiscType.BD25,
                "L'image sera dégradée : choisissez un BD-50, ou répartissez les titres sur "
                "plusieurs disques.",
            ),
            (
                DiscType.BD50,
                "L'image sera dégradée : répartissez les titres sur plusieurs disques.",
            ),
        ],
    )
    def test_below_the_floor_the_picture_suffers(
        self, sample_project: Project, disc: DiscType, advice: str
    ) -> None:
        sample_project.disc.disc_type = disc
        sample_project.disc.video_quality = VideoQuality.FIT
        assessment = assess(sample_project, writer=FittingWriter(rates=(4_160_000, 5_000_000)))
        assert assessment.all_warnings(draft=False)[-1] == (
            f"Vidéo ajustée au {disc.label} : 4,2 Mbit/s en moyenne, sous les 6,0 Mbit/s "
            f"conseillés pour la haute définition. {advice}"
        )
        assert assessment.all_warnings(draft=True) == assessment.warnings  # CRF 24, no rate
        assert not any("conseillés" in warning for warning in assessment.warnings)
        at_the_floor = assess(sample_project, writer=FittingWriter(rates=(6_000_000, 6_000_000)))
        assert at_the_floor.video_warnings == ()

    def test_a_draft_is_not_warned_of_a_rate_it_does_not_use(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        sample_project.disc.video_quality = VideoQuality.FIT
        writer = FittingWriter(rates=(4_160_000, 5_000_000))
        job = prepared(sample_project, settings, writer=writer)
        assert any("conseillés" in warning for warning in job.warnings)
        job.discard()
        draft = prepared(sample_project, dataclasses.replace(settings, draft=True), writer)
        assert not any("conseillés" in warning for warning in draft.warnings)
        draft.discard()


class TestTheFloorWarningAndTheSoundThatIsKept:
    """The picture fitted to the disc below the quality floor: when the movie that gets the least
    keeps the original sound of tracks (EXPERIMENTAL), the warning says what that costs.
    """

    DEGRADED = (4_160_000, 5_000_000)  # the rates that the writer fits: the first movie is lowest
    NOTE = "Le son d'origine gardé de « Film » en prend"

    @staticmethod
    def keeping(project: Project, title: int, *streams: AudioStreamInfo, mode: AudioMode) -> None:
        """The movie ``title`` of the project has these audio streams, all marked ``mode``."""
        analyze(project, 3600, 3600)
        film = project.titles[title]
        assert film.media is not None
        film.media.audio = list(streams)
        film.audio_tracks = [
            TrackSelection(stream_index=each.index, audio_mode=mode) for each in streams
        ]

    @pytest.fixture
    def fitted(self, sample_project: Project) -> Project:
        sample_project.disc.video_quality = VideoQuality.FIT
        return sample_project

    def last_warning(self, project: Project) -> str:
        assessment = assess(project, writer=FittingWriter(rates=self.DEGRADED))
        return assessment.all_warnings(draft=False)[-1]

    def test_a_movie_that_keeps_a_dts_track_is_told_what_it_takes(self, fitted: Project) -> None:
        dts = AudioStreamInfo(index=1, codec="dts", channels=6, bit_rate=1_509_000, profile="DTS")
        self.keeping(fitted, 0, dts, mode=AudioMode.KEEP)
        warning = self.last_warning(fitted)
        assert warning.startswith("Vidéo ajustée au BD-25 : 4,2 Mbit/s en moyenne, sous les")
        assert warning.endswith(
            " Le son d'origine gardé de « Film » en prend 1,5 Mbit/s : repassez ces pistes en "
            "AC-3 dans le panneau du titre pour laisser plus de place à l'image."
        )

    def test_the_sound_of_every_kept_track_is_added_up(self, fitted: Project) -> None:
        dts = AudioStreamInfo(index=1, codec="dts", channels=6, bit_rate=1_509_000, profile="DTS")
        truehd = AudioStreamInfo(
            index=2, codec="truehd", channels=6, bit_depth=24, channel_layout="5.1(side)"
        )
        self.keeping(fitted, 0, dts, truehd, mode=AudioMode.KEEP)
        # 1.509 Mbit/s of DTS, and the TrueHD: what its 6 channels of 24 bits at 48 kHz take
        # unpacked (6.912 Mbit/s, its file giving no rate), its packing on the disc (1.843) and
        # its AC-3 core (0.640)
        assert " en prend 10,9 Mbit/s : " in self.last_warning(fitted)

    def test_a_movie_that_converts_its_sound_is_warned_as_it_always_was(
        self, fitted: Project
    ) -> None:
        dts = AudioStreamInfo(index=1, codec="dts", channels=6, bit_rate=1_509_000, profile="DTS")
        self.keeping(fitted, 0, dts, mode=AudioMode.AUTO)
        assert self.last_warning(fitted) == (
            "Vidéo ajustée au BD-25 : 4,2 Mbit/s en moyenne, sous les 6,0 Mbit/s conseillés "
            "pour la haute définition. L'image sera dégradée : choisissez un BD-50, ou "
            "répartissez les titres sur plusieurs disques."
        )

    def test_an_ac3_track_that_is_kept_takes_nothing_to_say(self, fitted: Project) -> None:
        ac3 = AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000)
        self.keeping(fitted, 0, ac3, mode=AudioMode.KEEP)
        assert self.NOTE not in self.last_warning(fitted)

    def test_a_sound_that_is_kept_by_another_movie_is_not_the_one_said(
        self, fitted: Project
    ) -> None:
        dts = AudioStreamInfo(index=1, codec="dts", channels=6, bit_rate=1_509_000, profile="DTS")
        self.keeping(fitted, 1, dts, mode=AudioMode.KEEP)  # the second movie is not the lowest
        assert "Le son d'origine gardé" not in self.last_warning(fitted)

    def test_a_track_that_the_disc_cannot_keep_is_not_counted_as_kept(
        self, fitted: Project
    ) -> None:
        mono = AudioStreamInfo(
            index=1, codec="flac", channels=1, bit_depth=16, channel_layout="mono"
        )
        self.keeping(fitted, 0, mono, mode=AudioMode.KEEP)  # converted to AC-3 with a warning
        assert "Le son d'origine gardé" not in self.last_warning(fitted)

    @pytest.mark.parametrize("name", ["en", "de", "es", "it"])
    def test_the_sentence_is_in_the_language_of_the_interface(
        self, fitted: Project, name: str, language: None
    ) -> None:
        dts = AudioStreamInfo(index=1, codec="dts", channels=6, bit_rate=1_509_000, profile="DTS")
        self.keeping(fitted, 0, dts, mode=AudioMode.KEEP)
        assert i18n.install(name) == name
        warning = self.last_warning(fitted)
        assert "Film" in warning and "1.5" in warning.replace(",", ".")
        assert "gardé" not in warning and "repassez" not in warning


#: Lengths (s) of the two movies of the sample project, and what each says about the disc.
_SHORT = (1800.0, 1800.0)  # an hour at the peak rate: well inside a BD-25
_LONG = (10_800.0, 7_200.0)  # five hours: more than even a BD-50 holds at the peak rate
_ENORMOUS = (43_200.0, 43_200.0)  # a day: fitted to a disc, the picture falls below the floor
_CLAIMS = ("OK", "sûr", "safe", "garanti", "compatible")
#: What only French writes (the accents of the source, a space before a double punctuation mark,
#: the words that English shares with no one), and what German, Spanish and Italian never write.
_FRENCH = re.compile(
    r"[àâçéèêëîïôûùüÿœæ«»]| [:;?!%](?=\s|$)"
    r"|\b(?:aucune?|introuvable|fichiers?|dossiers?|boutons?|titres?|pistes?|chapitres?"
    r"|avec|dans|une|des|les|sur|projet|disque|langue)\b",
    re.IGNORECASE,
)
_FRENCH_ONLY = re.compile(r"[çâêîôûëïÿœæ]| [:;?!](?=\s|$)", re.IGNORECASE)


def claims_safety(lines: tuple[str, ...]) -> bool:
    return any(claim.lower() in line.lower() for line in lines for claim in _CLAIMS)


class TestDiscUsage:
    """What the size gauge shows: the numbers of ``assess``, without ``assess``."""

    @pytest.mark.parametrize("disc", list(DiscType))
    @pytest.mark.parametrize("quality", list(VideoQuality))
    @pytest.mark.parametrize(
        "lengths", [_SHORT, _LONG, _ENORMOUS, (1800.0, None)], ids=["short", "long", "day", "blind"]
    )
    def test_the_numbers_are_those_of_assess(
        self,
        sample_project: Project,
        disc: DiscType,
        quality: VideoQuality,
        lengths: tuple[float | None, float | None],
    ) -> None:
        sample_project.disc.disc_type, sample_project.disc.video_quality = disc, quality
        analyze(sample_project, *lengths)
        writer = BdmvkitWriter()
        usage = disc_usage(sample_project, writer=writer)
        assessment = assess(sample_project, writer=writer)
        assert (usage.disc_type, usage.video_quality) == (disc, quality)
        assert usage.size_bound == assessment.size_bound
        assert usage.video_rates == assessment.video_rates
        assert usage.below_floor == bool(assessment.video_warnings)
        room = {
            DiscType.BD25: BD25_BYTES,
            DiscType.BD50: BD50_BYTES,
            DiscType.DVD5: DVD5_BYTES,
            DiscType.DVD9: DVD9_BYTES,
        }[disc]
        assert usage.room == room
        if assessment.size_bound is None:
            assert (usage.fraction, usage.fits) == (None, None)
        else:
            assert usage.fraction == assessment.size_bound / room
            assert usage.fits == (assessment.size_bound <= room)
        assert usage.fitted == (assessment.video_rates is not None)

    @pytest.mark.parametrize("disc", list(DiscType))
    @pytest.mark.parametrize("quality", list(VideoQuality))
    @pytest.mark.parametrize(
        "lengths", [_SHORT, _LONG, (1800.0, None)], ids=["short", "long", "blind"]
    )
    def test_the_sentences_are_those_of_the_compile_dialog(
        self,
        sample_project: Project,
        disc: DiscType,
        quality: VideoQuality,
        lengths: tuple[float | None, float | None],
    ) -> None:
        sample_project.disc.disc_type, sample_project.disc.video_quality = disc, quality
        analyze(sample_project, *lengths)
        writer = BdmvkitWriter()
        lines = usage_lines(disc_usage(sample_project, writer=writer))
        assessment = assess(sample_project, writer=writer)
        assert assessment.plan is not None
        assert video_outlook(assessment.plan, assessment.video_rates) in lines
        if assessment.size_bound is not None:
            assert size_outlook(assessment.size_bound, assessment.plan)[1] == lines[0]
        assert not claims_safety(lines)

    def test_a_copied_video_counts_at_the_peak_unless_the_video_is_fitted(
        self, sample_project: Project
    ) -> None:
        """What the guide says of the gauge: at constant quality a copy counts at the peak rate
        like any movie; fitted to the disc, at the rate of its analysis (the peak when unknown).
        """
        analyze(sample_project, 3600.0, 1800.0)
        film = sample_project.titles[0]
        copied(film)
        assert film.media is not None and film.media.video is not None
        video = film.media.video
        writer = BdmvkitWriter()

        def usage_of(quality: VideoQuality, rate: int | None) -> DiscUsage:
            video.bit_rate = rate
            sample_project.disc.video_quality = quality
            usage = disc_usage(sample_project, writer=writer)
            assessment = assess(sample_project, writer=writer)
            assert (usage.size_bound, usage.video_rates) == (
                assessment.size_bound,
                assessment.video_rates,
            )
            return usage

        constant = [usage_of(VideoQuality.STANDARD, rate) for rate in (None, 10_000_000)]
        assert len({usage.size_bound for usage in constant}) == 1  # its own rate changes nothing
        assert all(usage.video_rates is None for usage in constant)
        for rate, counted in [
            (10_000_000, 10_000_000),
            (20_000_000, 20_000_000),
            (None, 40_000_000),
        ]:
            rates = usage_of(VideoQuality.FIT, rate).video_rates
            assert rates is not None and rates[0] == counted, rate
        fitted = usage_of(VideoQuality.FIT, 10_000_000)
        assert fitted.size_bound is not None and constant[0].size_bound is not None
        assert fitted.size_bound < constant[0].size_bound

    def test_the_size_follows_the_bit_rate_of_the_ac3_sound(self, sample_project: Project) -> None:
        """The gauge is computed from the project after every edit: the bit rate of the AC-3
        sound needs no entry of its own in its menu (``DiscSetting.affects_size`` stays false).
        """
        analyze(sample_project, *_SHORT)
        for title in sample_project.titles:  # every movie has a DTS 5.1, converted to AC-3 5.1
            assert title.media is not None
            title.media.audio = [
                AudioStreamInfo(index=1, codec="dts", channels=6, bit_rate=1_509_000, profile="DTS")
            ]
            title.audio_tracks = [TrackSelection(stream_index=1)]

        def bound(rate: Ac3BitRate) -> int:
            sample_project.disc.ac3_bit_rate = rate
            size = disc_usage(sample_project, writer=BdmvkitWriter()).size_bound
            assert size is not None
            return size

        automatic = bound(Ac3BitRate.AUTO)
        assert automatic == bound(Ac3BitRate.K448)  # what a 5.1 track always got
        assert bound(Ac3BitRate.K640) > automatic > bound(Ac3BitRate.K192)
        rates = [bound(rate) for rate in Ac3BitRate if rate is not Ac3BitRate.AUTO]
        assert rates == sorted(rates)  # more bit rate, more disc

    def test_a_length_not_known_yet_is_unknown(self, sample_project: Project) -> None:
        usage = disc_usage(sample_project, writer=BdmvkitWriter())  # titles never analyzed
        assert usage.level is UsageLevel.UNKNOWN
        assert (usage.size_bound, usage.fraction, usage.fits) == (None, None, None)
        assert usage.problem == "" and usage.plan is not None
        lines = usage_lines(usage)
        assert "Analysez les vidéos" in lines[0] and lines[0].startswith("La taille est inconnue")
        assert lines[1:] == (video_outlook(usage.plan, None),)

    def test_the_length_of_a_menu_music_is_needed_too(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        analyze(sample_project, *_SHORT)
        (sample_media / "musique.mp3").write_bytes(b"factice")
        music = MenuMusic(path=Path("musique.mp3"))
        sample_project.menus[0].music = music
        assert disc_usage(sample_project, writer=BdmvkitWriter()).level is UsageLevel.UNKNOWN
        music.duration_ms = 90_000
        known = disc_usage(sample_project, writer=BdmvkitWriter())
        assert known.size_bound is not None and known.level is UsageLevel.FITS

    @pytest.mark.parametrize("quality", list(VideoQuality))
    def test_a_project_that_cannot_be_compiled_says_why(
        self, sample_project: Project, quality: VideoQuality
    ) -> None:
        sample_project.disc.disc_type, sample_project.disc.video_quality = DiscType.BD50, quality
        sample_project.titles.clear()
        with pytest.raises(PlanError) as caught:
            compile_project(sample_project)
        usage = disc_usage(sample_project, writer=BdmvkitWriter())
        assert usage.level is UsageLevel.INCOMPLETE and usage.plan is None
        assert (usage.disc_type, usage.video_quality) == (DiscType.BD50, quality)
        assert usage.problem == caught.value.issues[0].message
        assert (usage.size_bound, usage.fraction, usage.fits, usage.video_rates) == (None,) * 4
        assert (usage.below_floor, usage.fitted, usage.no_room) == (False,) * 3
        assert usage.fit_rates is None
        assert usage_lines(usage) == (
            f"La taille est inconnue : le projet ne peut pas encore être compilé. {usage.problem}",
        )

    def test_every_blocking_problem_is_incomplete_not_an_error(
        self, sample_project: Project
    ) -> None:
        sample_project.titles[1].source_path = None  # a title without its video
        usage = disc_usage(sample_project, writer=BdmvkitWriter())
        assert usage.level is UsageLevel.INCOMPLETE
        assert "Bonus" in usage.problem and "pas encore de vidéo" in usage.problem
        sample_project.titles[1].source_path = Path("films/bonus.mp4")
        for menu in sample_project.menus:  # a menu without a visible button
            menu.elements = [e for e in menu.elements if not isinstance(e, Button)]
        usage = disc_usage(sample_project, writer=BdmvkitWriter())
        assert usage.level is UsageLevel.INCOMPLETE and usage.problem
        assert usage.problem == assess(sample_project, writer=FakeWriter()).errors[0]

    @pytest.mark.parametrize(
        ("disc", "bound", "level"),
        [
            (DiscType.BD25, 1, UsageLevel.FITS),
            (DiscType.BD25, int(BD25_BYTES * 0.90), UsageLevel.FITS),
            (DiscType.BD25, int(BD25_BYTES * 0.90) + 1, UsageLevel.TIGHT),
            (DiscType.BD25, BD25_BYTES, UsageLevel.TIGHT),
            (DiscType.BD25, BD25_BYTES + 1, UsageLevel.MAY_EXCEED),
            (DiscType.BD25, BD50_BYTES, UsageLevel.MAY_EXCEED),
            (DiscType.BD25, BD50_BYTES + 1, UsageLevel.EXCEEDS),
            (DiscType.BD50, BD25_BYTES + 1, UsageLevel.FITS),
            (DiscType.BD50, int(BD50_BYTES * 0.90), UsageLevel.FITS),
            (DiscType.BD50, int(BD50_BYTES * 0.90) + 1, UsageLevel.TIGHT),
            (DiscType.BD50, BD50_BYTES, UsageLevel.TIGHT),
            (DiscType.BD50, BD50_BYTES + 1, UsageLevel.EXCEEDS),
        ],
    )
    def test_the_level_at_the_boundaries(
        self, sample_project: Project, disc: DiscType, bound: int, level: UsageLevel
    ) -> None:
        sample_project.disc.disc_type = disc
        usage = disc_usage(sample_project, writer=FakeWriter(bound=bound))
        assert usage.level is level
        assert usage.size_bound == bound and usage.fits == (bound <= usage.room)
        assert usage.room == (BD25_BYTES if disc is DiscType.BD25 else BD50_BYTES)
        assert usage.fraction == bound / usage.room  # not capped

    def test_the_fraction_is_not_capped(self, sample_project: Project) -> None:
        usage = disc_usage(sample_project, writer=FakeWriter(bound=2 * BD25_BYTES))
        assert usage.fraction == 2.0 and usage.fits is False

    def test_a_constant_quality_says_what_the_fitted_video_would_give(
        self, sample_project: Project
    ) -> None:
        writer = FittingWriter()  # 60 GB at constant quality, 20 GB and 18 Mbit/s fitted
        standard = disc_usage(sample_project, writer=writer)
        assert (standard.video_rates, standard.fitted) == (None, False)
        assert standard.fit_rates == (18_000_000, 18_000_000)
        assert standard.level is UsageLevel.EXCEEDS
        assert "Vidéo ajustée au BD-25 : 18,0 Mbit/s en moyenne." in usage_lines(standard)
        sample_project.disc.disc_type = DiscType.BD50
        assert "Vidéo ajustée au BD-50 : 18,0 Mbit/s en moyenne." in usage_lines(
            disc_usage(sample_project, writer=writer)
        )
        sample_project.disc.video_quality = VideoQuality.FIT
        fitted = disc_usage(sample_project, writer=writer)
        assert (fitted.video_rates, fitted.fitted) == ((18_000_000,) * 2, True)
        assert fitted.fit_rates is None  # it is the video that is fitted: nothing to preview
        assert fitted.size_bound == 20 * GB and fitted.level is UsageLevel.FITS
        lines = usage_lines(fitted)
        assert lines[1] == "Vidéo ajustée au BD-50 : 18,0 Mbit/s en moyenne."
        assert len(lines) == 2

    def test_the_fitted_video_is_not_offered_when_the_disc_holds_the_size(
        self, sample_project: Project
    ) -> None:
        usage = disc_usage(sample_project, writer=RatedWriter(bound=10 * GB))
        assert usage.fit_rates == (18_000_000, 18_000_000)  # known, but not worth a word
        assert len(usage_lines(usage)) == 2
        assert not any("ajustée" in line for line in usage_lines(usage))

    def test_nothing_is_fitted_when_every_video_is_copied(self, sample_project: Project) -> None:
        for title in sample_project.titles:
            copied(title)
        usage = disc_usage(sample_project, writer=RatedWriter(bound=60 * GB))
        assert usage.fit_rates is None
        lines = usage_lines(usage)
        assert lines.count("Vidéo : copiée telle quelle, sans ré-encodage (expérimental).") == 1
        copied_once = sample_project.titles[1]
        copied_once.encoding = EncodingMode.TRANSCODE  # one movie is encoded again
        assert disc_usage(sample_project, writer=RatedWriter(bound=60 * GB)).fit_rates is not None

    def test_the_video_fitted_below_the_floor_is_said(self, sample_project: Project) -> None:
        sample_project.disc.video_quality = VideoQuality.FIT
        low = (4_160_000, 5_000_000)
        usage = disc_usage(sample_project, writer=RatedWriter(bound=20 * GB, rates=low))
        assessment = assess(sample_project, writer=RatedWriter(bound=20 * GB, rates=low))
        assert usage.below_floor and len(assessment.video_warnings) == 1
        assert assessment.video_warnings[0] in usage_lines(usage)
        for rates in ((6_000_000, 6_000_000), (6_000_000, 40_000_000)):  # at the floor: fine
            at_the_floor = disc_usage(
                sample_project, writer=RatedWriter(bound=20 * GB, rates=rates)
            )
            assert not at_the_floor.below_floor
            assert not any("conseillés" in line for line in usage_lines(at_the_floor))

    def test_a_copied_video_is_not_below_the_floor(self, sample_project: Project) -> None:
        copied(sample_project.titles[0])
        sample_project.disc.video_quality = VideoQuality.FIT
        writer = RatedWriter(bound=20 * GB, rates=(4_000_000, 7_000_000))
        usage = disc_usage(sample_project, writer=writer)
        assert not usage.below_floor
        assert assess(sample_project, writer=writer).video_warnings == ()

    @pytest.mark.parametrize(
        ("minutes", "advice"),
        [
            (10, "L'image sera dégradée. Le son d'origine gardé de"),
            (20, "L'image sera dégradée : choisissez un DVD-9, ou répartissez"),
        ],
        ids=["held by the stream", "held by the room"],
    )
    def test_below_the_floor_another_disc_is_advised_only_when_it_would_help(
        self, sample_project: Project, minutes: int, advice: str
    ) -> None:
        sample_project.disc.disc_type = DiscType.DVD5
        sample_project.disc.video_quality = VideoQuality.FIT
        plan = compile_project(sample_project)
        kept = tuple(AudioPlan(codec="lpcm", channels=6, bit_depth=depth) for depth in (24, 16))
        plan = dataclasses.replace(
            plan,
            titles=tuple(
                dataclasses.replace(title, audio=kept, duration_s=minutes * 60.0)
                for title in plan.titles
            ),
        )
        rates = BdmvkitWriter().video_rates(plan)  # at most the 5.1 Mbit/s the sound leaves
        [floor] = pipeline._floor_notes(plan, rates)
        assert advice in floor

    def test_the_floor_is_said_for_the_video_a_constant_quality_would_fit(
        self, sample_project: Project
    ) -> None:
        low = (4_160_000, 5_000_000)
        usage = disc_usage(sample_project, writer=RatedWriter(bound=60 * GB, rates=low))
        assert not usage.below_floor  # the quality chosen is constant: its rates are not fitted
        plan = usage.plan
        assert plan is not None
        fit_plan = dataclasses.replace(plan, video_quality=VideoQuality.FIT)
        [floor] = pipeline._floor_notes(fit_plan, low)
        lines = usage_lines(usage)
        assert floor in lines
        assert not any(line.startswith("Vidéo ajustée au BD-25 : de ") for line in lines)

    def test_nothing_left_for_the_picture(self, sample_project: Project) -> None:
        sample_project.disc.video_quality = VideoQuality.FIT
        for bound in (60 * GB, 5 * GB):  # whatever the bound at the peak rate says
            usage = disc_usage(sample_project, writer=RatedWriter(bound=bound, rates=None))
            assert usage.no_room and not usage.fitted and usage.level is UsageLevel.EXCEEDS
            lines = usage_lines(usage)
            assert lines[1] == (
                "Il ne reste rien pour la vidéo « Ajustée au disque » : tout le reste (son, "
                "sous-titres, menus, vidéos copiées) remplit déjà un BD-25."
            )
            assert not any("calculé à l'écriture" in line for line in lines)
        sample_project.disc.video_quality = VideoQuality.STANDARD  # constant: rates are never known
        assert not disc_usage(sample_project, writer=RatedWriter(bound=60 * GB)).no_room
        analyze(sample_project, 3600.0, 3600.0)  # with the real writer, nothing to fit but sound
        sample_project.disc.video_quality = VideoQuality.FIT
        assert not disc_usage(sample_project, writer=BdmvkitWriter()).no_room
        analyze(sample_project, 1_000_000.0, 1_000_000.0)
        enormous = disc_usage(sample_project, writer=BdmvkitWriter())
        assert enormous.no_room and enormous.level is UsageLevel.EXCEEDS

    @pytest.mark.parametrize(
        ("share", "level"),
        [(0.5, UsageLevel.FITS), (0.90, UsageLevel.FITS), (0.95, UsageLevel.TIGHT)],
    )
    def test_a_disc_nearly_full_is_never_called_safe(
        self, sample_project: Project, share: float, level: UsageLevel
    ) -> None:
        usage = disc_usage(sample_project, writer=FakeWriter(bound=int(BD25_BYTES * share)))
        lines = usage_lines(usage)
        caution = "Aucun disque rempli presque à sa capacité n'a encore été gravé"
        assert usage.level is level
        assert any(line.startswith(caution) for line in lines) == (level is UsageLevel.TIGHT)
        assert not claims_safety(lines)

    @pytest.mark.parametrize(
        ("disc", "bound", "cautioned"),
        [
            (DiscType.BD25, 1, False),
            (DiscType.BD25, int(BD25_BYTES * 0.90), False),
            (DiscType.BD25, int(BD25_BYTES * 0.90) + 1, True),
            (DiscType.BD25, BD25_BYTES, True),
            (DiscType.BD25, BD25_BYTES + 1, False),  # it may not even fit: another sentence says so
            (DiscType.BD50, BD25_BYTES, False),  # the room of a BD-50 is the one that counts
            (DiscType.BD50, int(BD50_BYTES * 0.90) + 1, True),
            (DiscType.BD50, BD50_BYTES, True),
            (DiscType.BD50, BD50_BYTES + 1, False),
        ],
    )
    def test_the_caution_is_for_a_size_nearly_the_room_of_the_disc(
        self, sample_project: Project, disc: DiscType, bound: int, cautioned: bool
    ) -> None:
        sample_project.disc.disc_type = disc
        plan = compile_project(sample_project)
        caution = capacity_caution(bound, plan)
        assert bool(caution) is cautioned
        usage = disc_usage(sample_project, writer=FakeWriter(bound=bound))
        # What the gauge says is what the Compile dialog says: one sentence for both.
        assert (caution in usage_lines(usage)) is cautioned
        assert (usage.level is UsageLevel.TIGHT) is cautioned

    @pytest.mark.parametrize("bound", [BD25_BYTES + 1, BD50_BYTES + 1, 80 * GB])
    def test_a_disc_that_may_overflow_says_so_not_the_caution(
        self, sample_project: Project, bound: int
    ) -> None:
        lines = usage_lines(disc_usage(sample_project, writer=FakeWriter(bound=bound)))
        assert "peut-être plus qu'un BD-25 n'en contient" in lines[0]
        assert not any("n'a encore été gravé" in line for line in lines)

    def test_a_fitted_video_of_a_long_film_is_nearly_full_by_design(
        self, sample_project: Project
    ) -> None:
        analyze(sample_project, *_LONG)
        sample_project.disc.video_quality = VideoQuality.FIT
        usage = disc_usage(sample_project, writer=BdmvkitWriter())
        assert usage.fitted and 0.96 < (usage.fraction or 0) < 0.98
        assert usage.level is UsageLevel.TIGHT
        assert usage_lines(usage)[-1].startswith("Aucun disque rempli presque")

    def test_the_real_writer_reads_an_hour_as_room_to_spare(self, sample_project: Project) -> None:
        analyze(sample_project, *_SHORT)
        usage = disc_usage(sample_project, writer=BdmvkitWriter())
        assert usage.level is UsageLevel.FITS and usage.fits is True
        analyze(sample_project, *_LONG)
        assert disc_usage(sample_project, writer=BdmvkitWriter()).level is UsageLevel.EXCEEDS
        sample_project.disc.disc_type = DiscType.BD50
        assert disc_usage(sample_project, writer=BdmvkitWriter()).level is UsageLevel.EXCEEDS

    def test_only_the_arithmetic_of_the_writer_is_used(
        self, sample_project: Project, sample_media: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def forbidden(*args: object, **kwargs: object) -> None:
            raise AssertionError("assess does more than the gauge may")

        for name in (
            "assess",
            "_missing_videos",
            "_missing_pictures",
            "missing_button_pictures",
            "thumbnail_warnings",
        ):
            monkeypatch.setattr(pipeline, name, forbidden)
        monkeypatch.setattr(pipeline.shutil, "which", forbidden)
        (sample_media / "films" / "bonus.mp4").unlink()  # a missing video: assess would refuse
        sample_project.disc.video_quality = VideoQuality.FIT
        writer = SpyWriter(bound=10 * GB)
        usage = disc_usage(sample_project, writer=writer)
        assert usage.size_bound == 10 * GB and usage.video_rates == (18_000_000, 18_000_000)
        assert writer.asked == ["size_bound", "video_rates"]
        sample_project.disc.video_quality = VideoQuality.STANDARD
        writer.asked.clear()
        disc_usage(sample_project, writer=writer)
        assert writer.asked == ["size_bound", "video_rates", "video_rates"]  # + what fitting gives

    @pytest.mark.parametrize("language", ["en", "de", "es", "it"])
    def test_every_sentence_is_translated(self, sample_project: Project, language: str) -> None:
        before = i18n.current_language()
        try:
            french = self.every_case(sample_project)
            assert i18n.install(language) == language
            translated = self.every_case(sample_project)
        finally:
            i18n.install(before)
        leftover = _FRENCH if language == "en" else _FRENCH_ONLY
        assert len(french) == len(translated) == 5
        for source, shown in zip(french, translated, strict=True):
            assert shown != source and not leftover.search(shown), (language, shown)
            assert re.findall(r"\{[^}]*\}", shown) == []  # every field was filled

    @staticmethod
    def every_case(project: Project) -> list[str]:
        """The new sentences, each in the language now installed, from a copy of ``project``."""
        project = copy.deepcopy(project)
        cases = []
        unknown = disc_usage(project, writer=BdmvkitWriter())  # never analyzed
        cases.append(usage_lines(unknown)[0])
        tight = disc_usage(project, writer=FakeWriter(bound=int(BD25_BYTES * 0.95)))
        cases.append(usage_lines(tight)[-1])
        project.disc.video_quality = VideoQuality.FIT
        cases.append(
            usage_lines(disc_usage(project, writer=RatedWriter(bound=60 * GB, rates=None)))[1]
        )
        project.disc.video_quality = VideoQuality.STANDARD
        cases.append(usage_lines(disc_usage(project, writer=FittingWriter()))[2])  # preview
        project.titles.clear()
        cases.append(usage_lines(disc_usage(project, writer=BdmvkitWriter()))[0])
        return cases

    def test_a_usage_is_a_value(self, sample_project: Project) -> None:
        usage = disc_usage(sample_project, writer=FakeWriter(bound=10 * GB))
        with pytest.raises(dataclasses.FrozenInstanceError):
            usage.size_bound = 0  # type: ignore[misc]
        assert usage.plan is not None and "plan" not in repr(usage)
        assert usage == dataclasses.replace(usage, plan=None)  # the plan only words the numbers
        assert usage != dataclasses.replace(usage, size_bound=11 * GB)
        assert usage == disc_usage(sample_project, writer=FakeWriter(bound=10 * GB))
        assert isinstance(usage, DiscUsage)


class TestDiscSize:
    """Once the folder is written: room for the image, and the size against BD-25 and BD-50."""

    def test_an_image_without_room_enough_is_not_started(
        self, sample_project: Project, settings: CompileSettings, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        iso = FakeIso()
        monkeypatch.setattr(pipeline, "_room", lambda path: (1, 1_000_000))
        report = execute(prepared(sample_project, settings, iso=iso))
        assert report.outcome is Outcome.FAILED and report.disc_dir == settings.disc_dir
        assert iso.calls == [] and (settings.disc_dir / "BDMV" / "index.bdmv").is_file()
        needed = format_size(image_size(measure(settings.disc_dir)) + 1_000_000, 2)
        assert report.message == (
            f"L'image ISO n'a pas pu être créée : il faut {needed} sur le volume de "
            f"« {settings.iso_path} », qui n'a que 1 Mo de libre — Le dossier du disque, "
            f"complet, est conservé : {settings.disc_dir}"
        )

    def test_a_disc_beyond_a_bd25_is_flagged(
        self, sample_project: Project, settings: CompileSettings, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        file_system = image_size(Content(size=0, entries=10))
        measured = Content(size=BD25_BYTES + GB - file_system, entries=10)  # image: BD-25 + 1 GB
        monkeypatch.setattr(pipeline, "measure", lambda folder: measured)
        report = execute(prepared(sample_project, dataclasses.replace(settings, iso_path=None)))
        assert report.outcome is Outcome.SUCCEEDED
        assert report.warnings[-1] == (
            "Le disque occupe 26,03 Go, 1,00 Go de plus qu'un BD-25 n'en contient : gravez-le "
            "sur un BD-50."
        )

    def test_a_bd50_holds_what_a_bd25_does_not(
        self, sample_project: Project, settings: CompileSettings, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        sample_project.disc.disc_type = DiscType.BD50
        file_system = image_size(Content(size=0, entries=10))
        measured = Content(size=BD25_BYTES + GB - file_system, entries=10)  # image: BD-25 + 1 GB
        monkeypatch.setattr(pipeline, "measure", lambda folder: measured)
        report = execute(prepared(sample_project, dataclasses.replace(settings, iso_path=None)))
        assert report.outcome is Outcome.SUCCEEDED
        assert not any(warning.startswith("Le disque occupe") for warning in report.warnings)
        iso = FakeIso(size=BD50_BYTES + GB // 2)
        again = dataclasses.replace(settings, disc_dir=settings.disc_dir.with_name("AGAIN"))
        # The folder is measured at 26 GB, so the image would need as much: the room that this
        # computer has is not what is tested (a runner with less would stop before the image).
        monkeypatch.setattr(pipeline, "_room", lambda path: None)
        report = execute(prepared(sample_project, again, iso=iso))
        assert report.outcome is Outcome.SUCCEEDED
        assert report.warnings[-1] == (
            "Le disque occupe 50,55 Go, 500 Mo de plus qu'un BD-50 n'en contient."
        )

    def test_the_image_is_measured_to_the_byte(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        iso = FakeIso(size=BD50_BYTES + GB // 2)
        report = execute(prepared(sample_project, settings, iso=iso))
        assert report.outcome is Outcome.SUCCEEDED
        assert report.warnings[-1] == (
            "Le disque occupe 50,55 Go, 500 Mo de plus qu'un BD-50 n'en contient."
        )

    def test_a_disc_that_fits_says_nothing(
        self, sample_project: Project, settings: CompileSettings
    ) -> None:
        report = execute(prepared(sample_project, settings))
        assert report.outcome is Outcome.SUCCEEDED
        assert not any(warning.startswith("Le disque occupe") for warning in report.warnings)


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
