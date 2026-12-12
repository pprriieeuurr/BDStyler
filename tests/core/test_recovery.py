"""Recovery copies on disk (``bdstyler.core.recovery``): written, listed, read back, removed."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

import pytest

from bdstyler.core import recovery
from bdstyler.core.project_io import ProjectFormatError, project_to_dict
from bdstyler.models import Project, Rect, ShapeElement, to_jsonable


def test_the_copies_live_in_the_configuration_folder(tmp_path: Path) -> None:
    assert recovery.recovery_dir({"BDSTYLER_CONFIG_DIR": str(tmp_path)}) == tmp_path / "recovery"


def test_each_session_has_its_own_name() -> None:
    first, second = recovery.new_session(), recovery.new_session()
    assert first != second and len(first) == 32


def test_a_copy_gives_the_project_back_as_it_was(tmp_path: Path, sample_project: Project) -> None:
    folder = tmp_path / "recovery"  # made on the first copy
    project_path = tmp_path / "discs" / "Démo.bdstyler"
    moment = datetime(2026, 12, 6, 14, 3, 27)
    file = recovery.write(folder, "abc", sample_project, project_path, now=moment)
    assert file == folder / "abc.recovery.json"
    (found,) = recovery.pending(folder)
    assert found == recovery.Recovery(
        session="abc", file=file, saved_at=moment, project_path=project_path, name="Démo.bdstyler"
    )
    restored = recovery.read(found)
    assert project_to_dict(restored) == project_to_dict(sample_project)
    # The paths stay as they were, never made relative to the folder of the copies.
    assert restored.titles[0].source_path == sample_project.titles[0].source_path


def test_a_project_never_saved_is_named_after_itself(
    tmp_path: Path, sample_project: Project
) -> None:
    recovery.write(tmp_path, "abc", sample_project, None)
    (found,) = recovery.pending(tmp_path)
    assert found.project_path is None and found.name == "Démo"
    assert found.saved_at is not None


def test_a_new_copy_replaces_the_previous_one_of_its_session(
    tmp_path: Path, sample_project: Project
) -> None:
    recovery.write(tmp_path, "abc", sample_project, None)
    sample_project.name = "Renommé"
    recovery.write(tmp_path, "abc", sample_project, None)
    (found,) = recovery.pending(tmp_path)
    assert recovery.read(found).name == "Renommé"
    assert [path.name for path in tmp_path.iterdir()] == ["abc.recovery.json"]  # no temporary


def test_the_most_recent_copy_comes_first(tmp_path: Path, sample_project: Project) -> None:
    for session, day in (("old", 1), ("new", 3), ("middle", 2)):
        recovery.write(tmp_path, session, sample_project, None, now=datetime(2026, 12, day))
    assert [each.session for each in recovery.pending(tmp_path)] == ["new", "middle", "old"]


def test_what_cannot_be_read_is_left_out_and_left_on_disk(
    tmp_path: Path, sample_project: Project
) -> None:
    recovery.write(tmp_path, "good", sample_project, None)
    (tmp_path / "torn.recovery.json").write_text('{"format": "bdstyler-rec', encoding="utf-8")
    (tmp_path / "other.recovery.json").write_text('{"format": "something else"}', "utf-8")
    (tmp_path / "deep.recovery.json").write_text("[" * 100_000, encoding="utf-8")
    (tmp_path / "good.lock").write_text("a lock", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a copy", encoding="utf-8")
    assert [each.session for each in recovery.pending(tmp_path)] == ["good"]
    assert len(list(tmp_path.iterdir())) == 6  # nothing was deleted


def test_no_folder_means_no_copy(tmp_path: Path) -> None:
    assert recovery.pending(tmp_path / "absent") == []
    recovery.discard(tmp_path / "absent", "abc")  # nothing to remove: no error


def test_a_copy_without_a_date_or_a_name_is_still_offered(
    tmp_path: Path, sample_project: Project
) -> None:
    data = {"format": recovery.FORMAT_ID, "document": project_to_dict(sample_project)}
    data |= {"saved_at": "yesterday", "project_path": 12, "name": ""}
    (tmp_path / "abc.recovery.json").write_text(json.dumps(data), encoding="utf-8")
    (found,) = recovery.pending(tmp_path)
    assert found.saved_at is None and found.project_path is None
    assert found.name == "abc.recovery.json"
    assert recovery.read(found).name == "Démo"


@pytest.mark.parametrize("schema", [4, 5])
def test_a_copy_left_by_an_earlier_version_shows_the_menus_it_held(
    tmp_path: Path, sample_project: Project, schema: int
) -> None:
    """A copy holds a project file, of the schema of the version that wrote it: an arrow that
    version 1.2 (schema 4) or 1.3 (schema 5) turned a quarter turn comes back where it was drawn.
    """
    drawn = Rect(100, 100, 301, 100)
    document = project_to_dict(sample_project)
    document["schema_version"] = schema
    arrow = {"kind": "shape", "shape": "arrow", "rotation": 90, "rect": to_jsonable(drawn)}
    document["project"]["menus"][0]["elements"].append(arrow)
    data = {"format": recovery.FORMAT_ID, "name": "Démo", "document": document}
    (tmp_path / "abc.recovery.json").write_text(json.dumps(data), encoding="utf-8")
    (found,) = recovery.pending(tmp_path)
    restored = recovery.read(found).menus[0].elements[-1]
    assert isinstance(restored, ShapeElement)
    assert (restored.rotation, restored.rect) == (90, Rect(201, 0, 100, 301))
    assert restored.extent == drawn


def test_discard_removes_the_copy_of_its_session_only(
    tmp_path: Path, sample_project: Project
) -> None:
    recovery.write(tmp_path, "mine", sample_project, None)
    recovery.write(tmp_path, "theirs", sample_project, None)
    recovery.discard(tmp_path, "mine")
    assert [each.session for each in recovery.pending(tmp_path)] == ["theirs"]


def test_a_copy_that_vanished_or_holds_no_project_is_refused(
    tmp_path: Path, sample_project: Project
) -> None:
    recovery.write(tmp_path, "abc", sample_project, None)
    (found,) = recovery.pending(tmp_path)
    data = json.loads(found.file.read_text(encoding="utf-8"))
    data["document"] = {"format": "bdstyler-project", "schema_version": 3, "project": 5}
    found.file.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ProjectFormatError):
        recovery.read(found)
    found.file.write_text("{", encoding="utf-8")  # torn since it was listed
    with pytest.raises(ProjectFormatError):
        recovery.read(found)
    found.file.unlink()
    with pytest.raises(OSError, match=r"abc\.recovery\.json"):
        recovery.read(found)


def test_a_write_that_fails_leaves_the_previous_copy_and_no_temporary_file(
    tmp_path: Path, sample_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    recovery.write(tmp_path, "abc", sample_project, None)
    before = (tmp_path / "abc.recovery.json").read_bytes()

    def full(source: object, target: object) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "replace", full)
    sample_project.name = "Jamais écrit"
    with pytest.raises(OSError, match="No space left"):
        recovery.write(tmp_path, "abc", sample_project, None)
    assert [path.name for path in tmp_path.iterdir()] == ["abc.recovery.json"]
    assert (tmp_path / "abc.recovery.json").read_bytes() == before
