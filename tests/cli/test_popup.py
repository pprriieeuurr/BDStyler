"""``validate`` and ``compile`` of a project whose film has a pop-up menu (EXPERIMENTAL): they say
that nobody has tried it on a player, once, before anything is encoded; the rest of what they say,
and the keys of the JSON, are those of any project.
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
from bdstyler.bdmv import DiscPlan, WriteResult
from bdstyler.core.project_io import save_project
from bdstyler.core.standard_popup import standard_popup
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    ImageElement,
    Project,
    Rect,
    TrackSelection,
)

from .disc_support import Writer, digest, media

#: What a disc with such a menu is told, however many there are.
EXPERIMENTAL = (
    "Menus pop-up : fonction expérimentale, relue par des logiciels et pas encore essayée sur "
    "platine."
)
#: The keys of ``validate --json``: programs read them.
KEYS = {
    "project",
    "ready",
    "errors",
    "iso_errors",
    "warnings",
    "size_bound",
    "size",
    "video",
    "video_rates",
}


@pytest.fixture
def project(sample_project: Project, sample_media: Path) -> Project:
    """The sample project, its film analysed (one sound, two chapters)."""
    film = sample_project.titles[0]
    film.media = media(FPS_23_976)
    film.audio_tracks = [TrackSelection(stream_index=film.media.audio[0].index, language="fre")]
    return sample_project


def saved(project: Project, path: Path) -> Path:
    save_project(project, path)
    return path


def with_popup(project: Project) -> Project:
    """The film of ``project`` with the menu that BDStyler proposes for it."""
    film = project.titles[0]
    film.popup = standard_popup(project, film)
    return project


class TestValidate:
    @pytest.fixture
    def validated(
        self, writer: Writer, run_cli: Callable[..., int], capsys: pytest.CaptureFixture[str]
    ) -> Callable[..., dict[str, Any]]:
        """``validated(path, *options)``: the JSON of the command, which must succeed."""

        def run(path: Path, *options: str) -> dict[str, Any]:
            assert run_cli("validate", path, "--json", *options) == cli.SUCCESS
            found: dict[str, Any] = json.loads(capsys.readouterr().out)
            return found

        return run

    def test_one_more_warning_and_the_keys_of_any_project(
        self, project: Project, sample_media: Path, validated: Callable[..., dict[str, Any]]
    ) -> None:
        plain = validated(saved(project, sample_media / "sans.bdstyler"))
        path = saved(with_popup(project), sample_media / "avec.bdstyler")
        before = digest(path)
        found = validated(path)
        assert set(found) == set(plain) == KEYS
        assert [text for text in found["warnings"] if text not in plain["warnings"]] == [
            EXPERIMENTAL
        ]
        # the size is the writer's to bound, and the one of these tests always says the same
        same = KEYS - {"project", "warnings", "size_bound", "size"}
        assert {key: found[key] for key in same} == {key: plain[key] for key in same}
        assert (found["ready"], found["errors"]) == (True, [])
        assert digest(path) == before  # it is only read

    def test_it_is_said_once_for_all_the_films(
        self, project: Project, sample_media: Path, validated: Callable[..., dict[str, Any]]
    ) -> None:
        bonus = with_popup(project).titles[1]
        bonus.media = dataclasses.replace(media(FPS_23_976), path=bonus.source_path)
        bonus.popup = standard_popup(project, bonus)
        found = validated(saved(project, sample_media / "deux.bdstyler"))
        assert found["warnings"].count(EXPERIMENTAL) == 1

    def test_the_sentence_and_the_verdict(
        self,
        writer: Writer,
        project: Project,
        sample_media: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        path = saved(with_popup(project), sample_media / "avec.bdstyler")
        assert run_cli("validate", path) == cli.SUCCESS
        lines = capsys.readouterr().out.splitlines()
        assert lines.count(f"Avertissement : {EXPERIMENTAL}") == 1
        assert lines[-1] == "Le projet peut être compilé."
        film, bonus = writer.plans[0].titles
        assert film.popup is not None and bonus.popup is None

    def test_a_menu_that_the_disc_will_not_have_is_announced_and_not_called_experimental(
        self, project: Project, sample_media: Path, validated: Callable[..., dict[str, Any]]
    ) -> None:
        popup = with_popup(project).titles[0].popup
        assert popup is not None
        for button in popup.buttons():
            button.visible = False
        warnings = validated(saved(project, sample_media / "sans-bouton.bdstyler"))["warnings"]
        assert (
            "Menu pop-up de « Film » : il n'a aucun bouton visible, il ne sera pas sur le disque."
        ) in warnings
        assert EXPERIMENTAL not in warnings

    def test_a_picture_that_is_missing_is_announced_with_the_film(
        self, project: Project, sample_media: Path, validated: Callable[..., dict[str, Any]]
    ) -> None:
        popup = with_popup(project).titles[0].popup
        assert popup is not None
        popup.elements.insert(0, ImageElement(rect=Rect(100, 100, 200, 200), path=Path("vu.png")))
        warnings = validated(saved(project, sample_media / "image.bdstyler"))["warnings"]
        (found,) = [text for text in warnings if "vu.png" in text]
        assert found.startswith("« Film » : l'image « vu.png » de son menu pop-up est introuvable")

    def test_a_button_that_leads_nowhere_blocks_the_disc(
        self,
        writer: Writer,
        project: Project,
        sample_media: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        popup = with_popup(project).titles[0].popup
        assert popup is not None
        popup.buttons()[0].actions = [Action(kind=ActionKind.JUMP_TITLE, title_id="parti")]
        path = saved(project, sample_media / "nulle-part.bdstyler")
        assert run_cli("validate", path, "--json") == cli.PROBLEMS
        found = json.loads(capsys.readouterr().out)
        assert set(found) == KEYS
        assert found["ready"] is False and len(found["errors"]) == 1
        assert popup.buttons()[0].label in found["errors"][0]
        assert run_cli("validate", path) == cli.PROBLEMS
        lines = capsys.readouterr().out.splitlines()
        assert lines[0] == f"Erreur : {found['errors'][0]}"
        assert lines[-1] == "Le projet ne peut pas être compilé : 1 erreur."

    def test_it_follows_the_format_of_the_disc(
        self,
        writer: Writer,
        project: Project,
        sample_media: Path,
        validated: Callable[..., dict[str, Any]],
    ) -> None:
        path = saved(with_popup(project), sample_media / "avec.bdstyler")
        found = validated(path, "--video-format", "720")
        assert found["errors"] == [] and EXPERIMENTAL in found["warnings"]
        popup = writer.plans[0].titles[0].popup
        assert popup is not None and (popup.width, popup.height) == (1280, 720)
        for button in popup.buttons:
            assert button.rect.right <= 1280 and button.rect.bottom <= 720


class Keeper(Writer):
    """A disc writer that also keeps the size of the pictures that it is given, by their name."""

    pictures: dict[str, tuple[int, int]]

    def write(self, plan: DiscPlan, assets_dir: Path, out_dir: Path, **options: Any) -> WriteResult:
        self.pictures = {}
        for path in sorted(assets_dir.rglob("*.png")):
            picture = QImage(str(path))
            name = path.relative_to(assets_dir).as_posix()
            self.pictures[name] = (picture.width(), picture.height())
        return super().write(plan, assets_dir, out_dir, **options)


class TestCompile:
    @pytest.fixture(autouse=True)
    def qt(self, qapp: QApplication) -> None:
        """The menus are drawn by Qt: the application of the session, which has a font."""

    @pytest.fixture
    def keeper(self, monkeypatch: pytest.MonkeyPatch) -> Keeper:
        kept = Keeper()
        monkeypatch.setattr(cli, "default_writer", lambda: kept)
        monkeypatch.setattr(cli, "default_iso_backend", lambda: None)
        return kept

    def test_the_writer_is_given_the_menu_and_its_pictures(
        self,
        keeper: Keeper,
        project: Project,
        sample_media: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        path = saved(with_popup(project), sample_media / "avec.bdstyler")
        disc = tmp_path / "DISQUE"
        assert run_cli("compile", path, "--out", disc) == cli.SUCCESS
        lines = capsys.readouterr().out.splitlines()
        assert lines.count(f"Avertissement : {EXPERIMENTAL}") == 1
        # said before the long encoding, with the other warnings
        size = next(place for place, line in enumerate(lines) if line.startswith("Taille : "))
        assert lines.index(f"Avertissement : {EXPERIMENTAL}") < size
        assert lines[-1].startswith("Disque compilé en ")
        popup = keeper.plans[-1].titles[0].popup
        assert popup is not None and popup.buttons
        wanted = {popup.background: (1920, 1080)}
        for button in popup.buttons:
            shape = (button.rect.width, button.rect.height)
            images = button.images
            for name in (images.normal, images.selected, images.activated):
                wanted[name] = shape
        drawn = {n: size for n, size in keeper.pictures.items() if n.startswith("popups/")}
        assert drawn == wanted

    def test_a_project_without_one_draws_nothing_for_it(
        self,
        keeper: Keeper,
        project: Project,
        sample_media: Path,
        tmp_path: Path,
        run_cli: Callable[..., int],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        path = saved(project, sample_media / "sans.bdstyler")
        assert run_cli("compile", path, "--out", tmp_path / "DISQUE") == cli.SUCCESS
        assert "pop-up" not in capsys.readouterr().out
        assert keeper.pictures and not any(n.startswith("popups/") for n in keeper.pictures)
