"""Movable projects: relative paths, moved project, missing files found again."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

from bdstyler.core import locations
from bdstyler.core.locations import (
    find_in_folder,
    from_stored,
    map_paths,
    missing_files,
    project_paths,
    relink,
    to_stored,
)
from bdstyler.core.project_io import load_project, save_project
from bdstyler.models import (
    Background,
    BackgroundKind,
    ImageElement,
    MediaInfo,
    Project,
    Rect,
    SubtitleTrack,
    Title,
)
from bdstyler.tasks import OperationCancelled, TaskContext


def touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    return path


def make_project(film: Path, srt: Path | None = None, logo: Path | None = None) -> Project:
    """Project citing ``film`` (source and analysis), an SRT, an image and a background image."""
    project = Project.new("Déplaçable")
    title = Title(name="Film", source_path=film, media=MediaInfo(path=film))
    if srt is not None:
        title.subtitle_tracks.append(SubtitleTrack(path=srt, language="fre"))
    project.add_title(title)
    if logo is not None:
        menu = project.menus[0]
        menu.background = Background(kind=BackgroundKind.IMAGE, image_path=logo)
        menu.elements.append(ImageElement(rect=Rect(0, 0, 100, 100), path=logo))
    return project


def stored(project_file: Path) -> dict[str, object]:
    data = json.loads(project_file.read_text(encoding="utf-8"))
    title = data["project"]["titles"][0]
    return {
        "saved_in": data["saved_in"],
        "source": title["source_path"],
        "media": title["media"]["path"],
        "srt": title["subtitle_tracks"][0]["path"] if title["subtitle_tracks"] else None,
    }


class TestSaving:
    def test_files_inside_the_project_folder_are_written_relative(self, tmp_path: Path) -> None:
        folder = tmp_path / "Mes disques"
        film = touch(folder / "vidéos" / "film.mkv")
        srt = touch(folder / "film.fr.srt")
        outside = touch(tmp_path / "ailleurs" / "logo.png")
        project_file = folder / "disque.bdstyler"
        save_project(make_project(film, srt, outside), project_file)
        assert stored(project_file) == {
            "saved_in": folder.as_posix(),
            "source": "vidéos/film.mkv",
            "media": "vidéos/film.mkv",
            "srt": "film.fr.srt",
        }
        data = json.loads(project_file.read_text(encoding="utf-8"))
        assert data["project"]["menus"][0]["background"]["image_path"] == outside.as_posix()

    def test_saving_does_not_touch_the_project_in_memory(self, tmp_path: Path) -> None:
        film = touch(tmp_path / "film.mkv")
        project = make_project(film)
        save_project(project, tmp_path / "p.bdstyler")
        assert project.titles[0].source_path == film

    def test_a_file_beside_the_folder_stays_complete(self, tmp_path: Path) -> None:
        film = tmp_path / "vidéos" / "film.mkv"
        assert to_stored(film, tmp_path / "projet") == film
        assert to_stored(Path("relatif.mkv"), tmp_path) == Path("relatif.mkv")

    @pytest.mark.skipif(sys.platform != "win32", reason="Windows drives")
    def test_a_file_on_another_drive_stays_complete(self) -> None:
        film = Path("Q:/vidéos/film.mkv")
        assert to_stored(film, Path("C:/projets")) == film


class TestOpening:
    def test_moving_the_project_folder_moves_its_files(self, tmp_path: Path) -> None:
        folder = tmp_path / "avant" / "projet"
        film, srt = touch(folder / "vidéos" / "film.mkv"), touch(folder / "film.fr.srt")
        save_project(make_project(film, srt), folder / "p.bdstyler")
        moved = tmp_path / "après" / "projet renommé"
        moved.parent.mkdir()
        shutil.move(folder, moved)
        project = load_project(moved / "p.bdstyler")
        title = project.titles[0]
        assert title.source_path == moved / "vidéos" / "film.mkv"
        assert title.media is not None and title.media.path == title.source_path
        assert title.subtitle_tracks[0].path == moved / "film.fr.srt"
        assert missing_files(project) == []

    def test_a_project_moved_alone_keeps_its_outside_files(self, tmp_path: Path) -> None:
        film = touch(tmp_path / "vidéos" / "film.mkv")
        save_project(make_project(film), tmp_path / "a" / "p.bdstyler")
        (tmp_path / "b").mkdir()
        shutil.move(tmp_path / "a" / "p.bdstyler", tmp_path / "b" / "p.bdstyler")
        assert load_project(tmp_path / "b" / "p.bdstyler").titles[0].source_path == film

    def test_a_project_moved_with_a_sibling_folder_finds_it(self, tmp_path: Path) -> None:
        root = tmp_path / "Blu-ray"
        film = touch(root / "vidéos" / "film.mkv")
        save_project(make_project(film), root / "projet" / "p.bdstyler")
        shutil.move(root, tmp_path / "Copie")
        project = load_project(tmp_path / "Copie" / "projet" / "p.bdstyler")
        assert project.titles[0].source_path == tmp_path / "Copie" / "vidéos" / "film.mkv"

    @pytest.mark.parametrize(
        ("saved_in", "film"),
        [
            ("C:/Users/quelqu'un/Disques/projet", "C:/Users/quelqu'un/Disques/vidéos/film.mkv"),
            ("/home/quelqu'un/Disques/projet", "/home/quelqu'un/Disques/vidéos/film.mkv"),
            ("//localhost/bdstyler-absent/projet", "//localhost/bdstyler-absent/vidéos/film.mkv"),
        ],
    )
    def test_a_project_from_another_system_finds_its_files(
        self, tmp_path: Path, saved_in: str, film: str
    ) -> None:
        here = touch(tmp_path / "vidéos" / "film.mkv")
        assert from_stored(Path(film), tmp_path / "projet", saved_in) == here

    def test_a_relative_path_starts_from_the_project_folder(self, tmp_path: Path) -> None:
        assert from_stored(Path("vidéos/film.mkv"), tmp_path) == tmp_path / "vidéos" / "film.mkv"
        assert from_stored(Path("../film.mkv"), tmp_path / "p") == tmp_path / "film.mkv"

    def test_a_missing_file_is_kept_and_reported(self, tmp_path: Path) -> None:
        gone = tmp_path / "vidéos" / "film.mkv"
        save_project(make_project(gone), tmp_path / "ailleurs" / "p.bdstyler")
        project = load_project(tmp_path / "ailleurs" / "p.bdstyler")
        assert project.titles[0].source_path == gone
        assert missing_files(project) == [gone]

    def test_schema_1_projects_still_open(self, tmp_path: Path) -> None:
        film = touch(tmp_path / "vidéos" / "film.mkv")
        project_file = tmp_path / "ancien.bdstyler"
        save_project(make_project(film), project_file)
        data = json.loads(project_file.read_text(encoding="utf-8"))
        del data["saved_in"]
        data["schema_version"] = 1
        title = data["project"]["titles"][0]
        title["source_path"] = title["media"]["path"] = film.as_posix()
        project_file.write_text(json.dumps(data), encoding="utf-8")
        project = load_project(project_file)
        assert project.titles[0].source_path == film
        assert project.disc.video_quality == "standard"  # then from schema 2 to 3


class TestFinding:
    def test_every_path_of_the_model_is_found(self, tmp_path: Path) -> None:
        film, srt, logo = tmp_path / "f.mkv", tmp_path / "f.srt", tmp_path / "l.png"
        assert project_paths(make_project(film, srt, logo)) == [film, srt, logo]

    def test_unchanged_objects_are_shared(self, tmp_path: Path) -> None:
        project = make_project(tmp_path / "f.mkv")
        assert map_paths(project, lambda path: path) is project
        copy = map_paths(project, lambda path: path.with_suffix(".mp4"))
        assert copy is not project and copy.menus is project.menus
        assert project.titles[0].source_path == tmp_path / "f.mkv"

    def test_relink_replaces_every_occurrence(self, tmp_path: Path) -> None:
        lost, found = tmp_path / "old" / "film.mkv", tmp_path / "new" / "film.mkv"
        project = relink(make_project(lost), {lost: found})
        title = project.titles[0]
        assert title.source_path == found
        assert title.media is not None and title.media.path == found

    def test_search_by_name_prefers_matching_parent_folders(self, tmp_path: Path) -> None:
        old = tmp_path / "perdu"
        lost = [
            old / "saison 1" / "épisode.mkv",
            old / "saison 2" / "épisode.mkv",
            old / "Film.MKV",
        ]
        new = tmp_path / "retrouvé"
        for name in ("saison 2/épisode.mkv", "saison 1/épisode.mkv", "film.mkv", "autre.mkv"):
            touch(new / name)
        assert find_in_folder(lost, new) == {
            lost[0]: new / "saison 1" / "épisode.mkv",
            lost[1]: new / "saison 2" / "épisode.mkv",
            lost[2]: new / "film.mkv",
        }

    def test_search_stops_after_its_limit(self, tmp_path: Path) -> None:
        touch(tmp_path / "a.mkv")
        touch(tmp_path / "b.mkv")
        lost = [tmp_path / "x" / "a.mkv", tmp_path / "x" / "b.mkv"]
        assert find_in_folder(lost, tmp_path, limit=1) == {lost[0]: tmp_path / "a.mkv"}

    def test_search_reports_the_files_examined(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(locations, "_REPORT_EVERY", 2)
        for name in ("a.mkv", "b.mkv", "c/d.mkv", "c/e.mkv", "c/f.mkv"):
            touch(tmp_path / name)
        reports: list[tuple[str, float]] = []
        context = TaskContext(progress=lambda text, share: reports.append((text, share)))
        lost = [tmp_path / "x" / "f.mkv"]
        assert find_in_folder(lost, tmp_path, context=context) == {
            lost[0]: tmp_path / "c" / "f.mkv"
        }
        assert reports == [
            (f"{count} fichiers examinés dans « {tmp_path} »…", 0.0) for count in (2, 4)
        ]

    @pytest.mark.parametrize("stop_after", [0, 1, 3])
    def test_search_can_be_stopped(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stop_after: int
    ) -> None:
        # In each folder, every few files, and once the last one is examined.
        monkeypatch.setattr(locations, "_REPORT_EVERY", 2)
        for name in ("a.mkv", "b/c.mkv", "b/d.mkv"):
            touch(tmp_path / name)
        checks = iter(range(stop_after + 1))
        context = TaskContext(cancel=lambda: next(checks) == stop_after)
        with pytest.raises(OperationCancelled):
            find_in_folder([tmp_path / "x" / "c.mkv"], tmp_path, context=context)
