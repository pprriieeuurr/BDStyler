"""A slideshow made on the computer, opened in the editor of the Android application
(``bdstyler_android.editor``): it is a title that plays something, not one waiting for a video,
and the chapters follow its photos.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core import media_import
from bdstyler.core.project_io import load_project, save_project
from bdstyler.core.slideshow import chapters_locked_text, new_slideshow_title
from bdstyler.models import Action, ActionKind, Button, MediaInfo, Project, Rect, VideoStreamInfo

ANDROID_PYTHON = Path(__file__).parents[1] / "android" / "app" / "src" / "main" / "python"
PHOTOS = ["plage.jpg", "port.jpg", "phare.png"]


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import editor

    yield editor


def touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    return path


def saved(folder: Path) -> Path:
    """A project with a slideshow of three photos and its music, saved with its files."""
    project = Project.new("Vacances")
    title = new_slideshow_title([touch(folder / "photos" / name) for name in PHOTOS], "Été")
    assert title.slideshow is not None
    title.slideshow.music = touch(folder / "air.mp3")
    project.add_title(title)
    play = Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=3)
    button = Button(label="Phare", rect=Rect(100, 100, 400, 100), actions=[play])
    project.menus[0].elements.append(button)
    file = folder / "vacances.bdstyler"
    save_project(project, file)
    return file


def opened(editor: ModuleType, file: Path) -> Any:
    return editor.Editor.open(file, file_name=file.name, uri="content://disc", folder=file.parent)


def test_a_slideshow_is_shown_as_a_title_that_plays_something(
    editor: ModuleType, tmp_path: Path
) -> None:
    session = opened(editor, saved(tmp_path))
    state = session.state()
    [title] = state["titles"]
    assert title["slideshow"] is True and title["path"] is None and title["file"] == ""
    assert title["symbol"] == "✓" and "3" in title["status"]
    assert title["missing"] is False and state["missing"] == []
    assert title["duration_ms"] == 3 * 5000 - 2 * 1000
    assert [chapter["name"] for chapter in title["chapters"]] == ["Photo 1", "Photo 2", "Photo 3"]
    assert state["empty_slots"] == 0
    assert [issue["message"] for issue in state["issues"] if "Été" in issue["message"]] == []


def test_its_chapters_are_its_photos(editor: ModuleType, tmp_path: Path) -> None:
    session = opened(editor, saved(tmp_path))
    [title] = session.project.titles
    refused = [
        ("add_chapter", {"title_id": title.id}),
        ("delete_chapter", {"title_id": title.id, "index": 1}),
        ("auto_chapters", {"title_id": title.id, "minutes": 1.0}),
        ("import_chapters", {"title_id": title.id}),
        ("import_chapter_file", {"title_id": title.id, "path": str(tmp_path / "chapters.txt")}),
        ("edit_chapter", {"title_id": title.id, "index": 1, "time": "00:00:07.000"}),
    ]
    for operation, arguments in refused:
        with pytest.raises(editor.EditError) as failure:
            session.apply(operation, arguments)
        assert str(failure.value) == chapters_locked_text()

    session.apply("edit_chapter", {"title_id": title.id, "index": 1, "name": " Le port "})
    [title] = session.project.titles
    assert title.slideshow is not None and title.slideshow.slides[1].name == "Le port"
    names = [chapter["name"] for chapter in session.state()["titles"][0]["chapters"]]
    assert names == ["Photo 1", "Le port", "Photo 3"]
    session.undo()
    assert session.project.titles[0].slideshow.slides[1].name == ""


def test_its_missing_files_are_looked_for(editor: ModuleType, tmp_path: Path) -> None:
    file = saved(tmp_path / "disc")
    (tmp_path / "disc" / "photos" / "port.jpg").unlink()
    (tmp_path / "disc" / "air.mp3").unlink()
    session = opened(editor, file)
    state = session.state()
    assert state["titles"][0]["missing"] is True
    assert {(entry["name"], entry["kind"]) for entry in state["missing"]} == {
        ("port.jpg", "image"),
        ("air.mp3", "audio"),
    }
    assert all(entry["used_by"] == ["Été"] for entry in state["missing"])
    elsewhere = touch(tmp_path / "found" / "port.jpg")
    [photo] = [entry for entry in state["missing"] if entry["name"] == "port.jpg"]
    session.apply("relink", {"old": photo["path"], "new": elsewhere.as_posix()})
    [title] = session.project.titles
    assert title.slideshow is not None and title.slideshow.slides[1].path == elsewhere
    session.export(tmp_path / "disc" / "out.bdstyler", file.parent)
    assert load_project(tmp_path / "disc" / "out.bdstyler").titles[0].slideshow is not None


def test_videos_and_the_removal_of_slots_leave_it_alone(
    editor: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def probe(path: Path) -> MediaInfo:
        video = VideoStreamInfo(index=0, codec="h264", width=1920, height=1080, duration_ms=60_000)
        return MediaInfo(path=path, container="mp4", duration_ms=60_000, video=video)

    monkeypatch.setattr(media_import, "probe_media", probe)
    session = opened(editor, saved(tmp_path))
    film = touch(tmp_path / "film.mp4")
    session.apply("add_videos", {"paths": [film.as_posix()]})
    slideshow, video = session.project.titles
    assert slideshow.slideshow is not None and slideshow.source_path is None
    assert video.source_path == film
    session.apply("remove_empty_slots", {})
    assert len(session.project.titles) == 2
    # choosing a video for the slideshow replaces it, and the chapters of its photos: those that
    # the buttons ask for are spread over the video, as for a slot
    session.apply("assign_video", {"title_id": slideshow.id, "path": film.as_posix()})
    replaced = session.project.titles[0]
    assert replaced.slideshow is None and replaced.source_path == film
    assert [chapter.time_ms for chapter in replaced.chapters] == [0, 20_000, 40_000]
