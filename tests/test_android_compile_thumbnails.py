"""The compilation of the phone and the pictures of the videos that buttons show (issue 1, since
2.2.0): they are got before the disc is prepared, by the ffmpeg of the application, with their
progress inside the compile phase; a stop ends the work before anything is written; what could not
be had is said in the warnings. Nothing of it was tried on a device.

``prepare`` and ``execute`` are spies: what they are given is what counts here. The disc itself is
``tests/integration/test_android_films_disc.py`` and ``test_thumbnail_disc.py``.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from bdstyler.core.pipeline import Outcome, PipelineError
from bdstyler.models import Project, Title
from bdstyler.tasks import ToolError

from .core.thumbnails_support import EXPERIMENTAL, PLAY, Camera
from .test_android_editor import editor

__all__ = ["editor"]  # a fixture of test_android_editor: it sets the path of the application

PHASES = ("compile", "check")


class Spies:
    """What the compilation of the phone does, with ``prepare`` and ``execute`` replaced."""

    def __init__(self) -> None:
        self.order: list[str] = []
        self.prepared: list[dict[str, Any]] = []
        self.reports: list[tuple[str, str, float]] = []
        self.warnings: list[str] = ["avertissement du disque"]
        #: What ``execute`` tells ``progress``, in the order of the calls.
        self.parts: tuple[float, ...] = (0.0, 0.5, 1.0)

    def prepare(self, *args: Any, **kwargs: Any) -> Any:
        self.order.append("prepare")
        self.prepared.append(kwargs)
        return SimpleNamespace(plan=None)

    def execute(self, job: Any, *, progress: Callable[[str, float], None], **_: Any) -> Any:
        self.order.append("execute")
        for part in self.parts:
            progress("encodage", part)
        return SimpleNamespace(
            outcome=Outcome.FAILED, message="", warnings=list(self.warnings), iso=None
        )

    def report(self, phase: str, message: str, done: float) -> None:
        self.reports.append((phase, message, done))


@pytest.fixture
def compiling(editor: ModuleType, monkeypatch: pytest.MonkeyPatch) -> tuple[ModuleType, Spies]:
    from bdstyler_android import compiling as module

    spies = Spies()
    monkeypatch.setattr(module, "prepare", spies.prepare)
    monkeypatch.setattr(module, "execute", spies.execute)
    return module, spies


@pytest.fixture
def camera(compiling: tuple[ModuleType, Spies], monkeypatch: pytest.MonkeyPatch) -> Camera:
    """ffmpeg, as the compilation of the phone gets it."""
    module, spies = compiling
    fake = Camera()
    fake.on_call = lambda key: spies.order.append("extraction")
    monkeypatch.setattr(module, "extract_for_preview", fake)
    return fake


@pytest.fixture
def shown(sample_project: Project, analysed_title: Callable[..., Title]) -> Project:
    """The sample project, whose film is analysed and shown by the button Play, at 5 s."""
    made = analysed_title(3_600_000)
    film = sample_project.titles[0]
    film.source_path, film.media = made.source_path, made.media
    play = sample_project.menus[0].get_button(PLAY)
    assert play is not None
    play.thumbnail_title_id, play.thumbnail_time_ms = film.id, 5_000
    return sample_project


def compile_it(
    module: ModuleType, project: Project, tmp_path: Path, spies: Spies, **kw: Any
) -> Any:
    return module.compile_and_check(
        project, tmp_path / "disc", tmp_path / "disc.iso", spies.report, **kw
    )


class TestWithoutThumbnails:
    def test_the_compilation_is_what_it_always_was(
        self,
        compiling: tuple[ModuleType, Spies],
        camera: Camera,
        sample_project: Project,
        tmp_path: Path,
    ) -> None:
        module, spies = compiling
        result = compile_it(module, sample_project, tmp_path, spies)
        assert camera.calls == [] and spies.order == ["prepare", "execute"]
        (given,) = spies.prepared
        assert given["render_assets"] is module.render_menu_assets  # not even a wrapper
        assert result["warnings"] == ["avertissement du disque"]
        # ``execute`` is told 0, 0.5, 1 of the phase that goes from 0 to 0.95: as it was
        assert [done for _, message, done in spies.reports if message == "encodage"] == [
            0.0,
            pytest.approx(0.475),
            pytest.approx(0.95),
        ]


class TestWithThumbnails:
    def test_the_pictures_are_got_before_the_disc_is_prepared_and_given_by_name(
        self,
        compiling: tuple[ModuleType, Spies],
        camera: Camera,
        shown: Project,
        tmp_path: Path,
    ) -> None:
        module, spies = compiling
        compile_it(module, shown, tmp_path, spies)
        assert spies.order == ["extraction", "prepare", "execute"]
        (given,) = spies.prepared
        handed = given["render_assets"]
        base = module.render_menu_assets  # itself a partial: it holds the fonts of the phone
        assert isinstance(handed, functools.partial) and handed.func is base.func
        assert handed.keywords == {**base.keywords, "frames": handed.keywords["frames"]}
        assert list(handed.keywords["frames"]) == [(shown.menus[0].id, PLAY)]

    def test_the_progress_goes_on_inside_the_compile_phase_and_never_back(
        self,
        compiling: tuple[ModuleType, Spies],
        camera: Camera,
        shown: Project,
        tmp_path: Path,
    ) -> None:
        module, spies = compiling
        compile_it(module, shown, tmp_path, spies, start=0.1, checking=0.9)
        fractions = [done for _, _, done in spies.reports]
        assert fractions == sorted(fractions)  # it never goes back
        assert fractions[0] == 0.1 and fractions[-1] == pytest.approx(0.9)
        said = [message for _, message, _ in spies.reports]
        assert "Extraction des vignettes…" in said
        assert max(
            done for _, message, done in spies.reports if message == "Extraction des vignettes…"
        ) == pytest.approx(0.1 + 0.8 * 0.1)  # a tenth of the phase

    def test_what_was_found_is_said_in_the_warnings_after_those_of_the_disc(
        self,
        compiling: tuple[ModuleType, Spies],
        camera: Camera,
        shown: Project,
        tmp_path: Path,
    ) -> None:
        module, spies = compiling
        camera.fails = lambda key: ToolError("ffmpeg s'est arrêté en erreur (code 1)")
        result = compile_it(module, shown, tmp_path, spies)
        assert result["warnings"] == [
            "avertissement du disque",
            "La vignette de « Lire le film » ne peut pas être extraite : ffmpeg s'est arrêté en "
            "erreur (code 1) ; le signe de lecture sera gravé à sa place.",
            "Vignettes vidéo : 1 gardée avec le signe de lecture.",
        ]

    def test_the_note_on_the_pictures_is_the_work_of_the_disc_and_the_count_is_said_too(
        self,
        compiling: tuple[ModuleType, Spies],
        camera: Camera,
        shown: Project,
        tmp_path: Path,
    ) -> None:
        module, spies = compiling
        spies.warnings = [EXPERIMENTAL]  # what ``prepare`` puts in the job: said by ``assess``
        result = compile_it(module, shown, tmp_path, spies)
        assert result["warnings"] == [EXPERIMENTAL, "Vignettes vidéo : 1 extraite."]

    def test_a_stop_ends_the_work_before_anything_is_prepared_or_written(
        self,
        compiling: tuple[ModuleType, Spies],
        camera: Camera,
        shown: Project,
        tmp_path: Path,
    ) -> None:
        module, spies = compiling
        result = compile_it(module, shown, tmp_path, spies, cancel=lambda: True)
        assert result["outcome"] == Outcome.CANCELLED.value and result["ok"] is False
        assert result["message"] == "Compilation annulée."
        assert camera.calls == [] and spies.order == []  # not even one picture, nor a disc
        assert not (tmp_path / "disc").exists() and "compile" in result["seconds"]

    def test_a_stop_during_a_picture_is_a_stop_not_a_failure_of_the_button(
        self,
        compiling: tuple[ModuleType, Spies],
        camera: Camera,
        shown: Project,
        tmp_path: Path,
    ) -> None:
        module, spies = compiling
        stop = {"asked": False}

        def during(key: object) -> None:
            stop["asked"] = True

        camera.on_call = during
        result = compile_it(module, shown, tmp_path, spies, cancel=lambda: stop["asked"])
        assert result["outcome"] == Outcome.CANCELLED.value
        assert spies.order == []  # the disc was never prepared

    def test_a_refused_disc_is_said_as_before(
        self,
        compiling: tuple[ModuleType, Spies],
        camera: Camera,
        shown: Project,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        module, spies = compiling

        def refuse(*args: Any, **kwargs: Any) -> Any:
            raise PipelineError(["Il manque « ffmpeg »."])

        monkeypatch.setattr(module, "prepare", refuse)
        result = compile_it(module, shown, tmp_path, spies)
        assert result["ok"] is False and "ffmpeg" in result["message"]
        assert result["outcome"] == Outcome.FAILED.value
