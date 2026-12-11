"""Schema 5 of the project file: the deinterlacing of a title, and what became of schema 4.

Version 1.1 reads a title with the fields it knows and writes only those: a file that holds
``"deinterlace": "off"`` would come back without it. Hence the new schema, so that 1.1 refuses
such a file instead (the one bump of release 1.3: the fields its other issues add reuse it).
"""

from __future__ import annotations

import copy
import json
import re
import zipfile
from pathlib import Path
from typing import Any

import pytest

from bdstyler.core import project_io
from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.core.templates import get_template
from bdstyler.core.user_templates import TemplateError, read_template, write_template
from bdstyler.models import Deinterlace, Project, Title, to_jsonable


def as_schema_4(project: Project) -> dict[str, Any]:
    """The envelope that version 1.1 wrote for ``project``: schema 4, no ``deinterlace`` key."""
    data = project_to_dict(project)
    data["schema_version"] = 4
    for title in data["project"]["titles"]:
        del title["deinterlace"]
    return data


def written(data: Any, path: Path) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class TestVersion:
    def test_the_current_schema_is_5_and_every_older_one_migrates(self) -> None:
        """A bump without its migration would make every file of schema 4 unreadable."""
        assert Project.SCHEMA_VERSION == 5
        assert set(project_io._MIGRATIONS) == {1, 2, 3, 4}

    def test_the_migration_from_4_changes_nothing(self, sample_project: Project) -> None:
        payload = to_jsonable(sample_project)
        assert project_io._MIGRATIONS[4](copy.deepcopy(payload)) == payload

    def test_a_saved_file_says_schema_5(self, sample_project: Project, tmp_path: Path) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 5


class TestSchema4Files:
    def test_a_schema_4_file_loads_with_every_title_automatic(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_4(sample_project), tmp_path / "v1_1.bdstyler")
        loaded = load_project(path)
        assert [title.deinterlace for title in loaded.titles] == [Deinterlace.AUTO] * 2
        assert project_from_dict(as_schema_4(sample_project)) == sample_project  # nothing else

    def test_a_schema_4_file_is_saved_again_as_schema_5_with_the_choice(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_4(sample_project), tmp_path / "v1_1.bdstyler")
        save_project(load_project(path), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == 5
        assert [title["deinterlace"] for title in data["project"]["titles"]] == ["auto", "auto"]

    def test_a_schema_4_file_that_has_the_key_anyway_keeps_it(
        self, sample_project: Project
    ) -> None:
        """What a hand edit may do: the migration does not wipe a field that is there."""
        sample_project.titles[1].deinterlace = Deinterlace.OFF
        data = project_to_dict(sample_project)
        data["schema_version"] = 4
        assert project_from_dict(data).titles[1].deinterlace is Deinterlace.OFF

    def test_a_schema_3_file_goes_through_both_migrations(self, sample_project: Project) -> None:
        data = as_schema_4(sample_project)
        data["schema_version"] = 3
        for menu in data["project"]["menus"]:
            del menu["guides"]
            for element in menu["elements"]:
                del element["group_id"]
        loaded = project_from_dict(data)
        assert loaded == sample_project
        assert all(title.deinterlace is Deinterlace.AUTO for title in loaded.titles)


class TestTheChoiceIsKept:
    @pytest.mark.parametrize("mode", [Deinterlace.OFF, Deinterlace.ON])
    def test_off_and_on_survive_a_save_and_a_load(
        self, sample_project: Project, tmp_path: Path, mode: Deinterlace
    ) -> None:
        sample_project.titles[0].deinterlace = mode
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert [title["deinterlace"] for title in data["project"]["titles"]] == [
            mode.value,
            "auto",
        ]
        loaded = load_project(path)
        assert [title.deinterlace for title in loaded.titles] == [mode, Deinterlace.AUTO]
        save_project(loaded, path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_a_wrong_value_is_reported_with_its_place(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["titles"][1]["deinterlace"] = "yadif"
        with pytest.raises(ProjectFormatError, match=re.escape("titles[1].deinterlace")):
            load_project(written(data, tmp_path / "x.bdstyler"))


class TestNewerFiles:
    def test_a_schema_6_file_is_refused(self, sample_project: Project) -> None:
        data = project_to_dict(sample_project)
        data["schema_version"] = 6
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            project_from_dict(data)
        assert "schéma 6" in str(refused.value)
        assert "jusqu'au schéma 5" in str(refused.value)


def rewritten(path: Path, **replaced: Any) -> Path:
    """The template ``path`` with some keys of its ``template.json`` replaced (a copy)."""
    target = path.with_name("changed.bdtemplate")
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(target, "w") as copy_:
        for name in source.namelist():
            content = source.read(name)
            if name == "template.json":
                content = json.dumps({**json.loads(content), **replaced}).encode()
            copy_.writestr(name, content)
    return target


@pytest.fixture
def movie() -> Project:
    """A project made from a template (no file of its own) with a title that is not deinterlaced."""
    project = get_template("movie").build("gold")
    project.titles = [Title(name="Film", deinterlace=Deinterlace.OFF)]
    return project


class TestTemplates:
    def test_a_template_is_written_at_schema_5_and_one_at_6_is_refused(
        self, movie: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        with zipfile.ZipFile(path) as archive:
            assert json.loads(archive.read("template.json"))["schema_version"] == 5
        with pytest.raises(TemplateError, match="plus récente"):
            read_template(rewritten(path, schema_version=6))

    def test_a_template_keeps_its_titles_empty_so_the_choice_is_not_carried(
        self, movie: Project, tmp_path: Path
    ) -> None:
        """Like the encoding: a template holds slots, the way a title is encoded is the user's."""
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        kept = read_template(path).project
        assert [title.name for title in kept.titles] == ["Film"]
        assert [title.deinterlace for title in kept.titles] == [Deinterlace.AUTO]
