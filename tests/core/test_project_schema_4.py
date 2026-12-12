"""Schema 4 of the project file: menu guides and element groups, and what became of the others.

Schema 5 (the deinterlacing of a title) has its own file, ``test_project_schema_5.py``, and so has
the current one (6, the effects of the menu elements), ``test_schema_effects.py``; what follows
holds for the file of every schema after the 4th too, so it reads the schema from
``Project.SCHEMA_VERSION``.
"""

from __future__ import annotations

import copy
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from bdstyler.core import project_io
from bdstyler.core.locations import map_paths
from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.core.templates import get_template
from bdstyler.core.user_templates import (
    TemplateError,
    extract_template,
    read_template,
    template_project,
    write_template,
)
from bdstyler.models import Guide, GuideOrientation, Project, to_jsonable


@pytest.fixture
def decorated(sample_project: Project) -> Project:
    """The sample project with guides on both its menus and two groups on the main one."""
    main, chapters = sample_project.menus
    main.guides = [Guide(GuideOrientation.VERTICAL, 960), Guide(GuideOrientation.HORIZONTAL, 540)]
    chapters.guides = [Guide(GuideOrientation.VERTICAL, 5000)]  # outside the frame: kept
    banner, title, logo, play, scenes, extras = main.elements
    banner.group_id = title.group_id = "decor"
    play.group_id = scenes.group_id = extras.group_id = "buttons"
    logo.group_id = "alone"  # a group of one: harmless, and kept as it is
    return sample_project


def as_schema_3(project: Project) -> dict[str, Any]:
    """The envelope that version 1.0 wrote for ``project``: schema 3, none of the new keys."""
    data = project_to_dict(project)
    data["schema_version"] = 3
    for menu in data["project"]["menus"]:
        del menu["guides"]
        for element in menu["elements"]:
            del element["group_id"]
    return data


def written(data: Any, path: Path) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class TestVersion:
    def test_the_schema_has_not_gone_back_before_the_guides(self) -> None:
        assert Project.SCHEMA_VERSION >= 4

    def test_a_saved_file_says_its_schema(self, sample_project: Project, tmp_path: Path) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        assert f'"schema_version": {Project.SCHEMA_VERSION}' in path.read_text(encoding="utf-8")

    def test_every_schema_before_it_has_a_migration(self) -> None:
        """A bump without its migration would make every older file unreadable."""
        assert set(project_io._MIGRATIONS) == set(range(1, Project.SCHEMA_VERSION))

    def test_the_migration_from_3_changes_nothing(self, decorated: Project) -> None:
        payload = to_jsonable(decorated)
        assert project_io._MIGRATIONS[3](copy.deepcopy(payload)) == payload


class TestOlderFiles:
    def test_a_schema_3_file_has_no_guide_and_no_group(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        loaded = load_project(written(as_schema_3(sample_project), tmp_path / "v1.bdstyler"))
        assert all(menu.guides == [] for menu in loaded.menus)
        assert all(element.group_id is None for menu in loaded.menus for element in menu.elements)
        assert project_from_dict(as_schema_3(sample_project)) == sample_project  # nothing else

    def test_a_schema_3_file_is_saved_again_in_the_current_schema_with_the_new_keys(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_3(sample_project), tmp_path / "v1.bdstyler")
        save_project(load_project(path), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["menus"][0]["guides"] == []
        assert data["project"]["menus"][0]["elements"][0]["group_id"] is None

    def test_a_schema_3_file_that_has_the_new_keys_anyway_keeps_them(
        self, decorated: Project
    ) -> None:
        """What a hand edit may do: the migration does not wipe fields that are there."""
        data = project_to_dict(decorated)
        data["schema_version"] = 3
        assert project_from_dict(data) == decorated

    def test_a_schema_1_file_goes_through_every_migration(self, sample_project: Project) -> None:
        data = as_schema_3(sample_project)
        data["schema_version"] = 1
        del data["project"]["disc"]
        loaded = project_from_dict(data)
        assert loaded.disc == sample_project.disc
        assert loaded.menus[0].guides == []

    def test_a_schema_2_file_gets_the_disc_it_was_made_with_and_no_guide(
        self, sample_project: Project
    ) -> None:
        data = as_schema_3(sample_project)
        data["schema_version"] = 2
        data["project"]["disc"] = {"volume_label": "VIEUX", "disc_type": "bd50"}
        loaded = project_from_dict(data)
        assert loaded.disc.volume_label == "VIEUX"
        assert loaded.disc.disc_type.value == "bd25"  # what schema 2 held under that name: nothing
        assert loaded.menus[1].guides == []


class TestNewerFiles:
    @pytest.mark.parametrize("ahead", [1, 2, 94])
    def test_a_later_schema_is_refused(self, decorated: Project, ahead: int) -> None:
        schema = Project.SCHEMA_VERSION + ahead
        data = project_to_dict(decorated)
        data["schema_version"] = schema
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            project_from_dict(data)
        assert f"schéma {schema}" in str(refused.value) and (
            f"jusqu'au schéma {Project.SCHEMA_VERSION}" in str(refused.value)
        )

    def test_guides_and_groups_are_read_back_equal(
        self, decorated: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(decorated, path)
        loaded = load_project(path)
        assert loaded == map_paths(decorated, lambda p: tmp_path / p)
        assert loaded.menus[0].guides == decorated.menus[0].guides
        assert loaded.menus[1].guides == [Guide(GuideOrientation.VERTICAL, 5000)]
        assert [e.group_id for e in loaded.menus[0].elements] == [
            "decor",
            "decor",
            "alone",
            "buttons",
            "buttons",
            "buttons",
        ]
        save_project(loaded, path)  # and again: the file does not change
        assert load_project(path) == loaded

    def test_the_file_writes_the_new_keys_where_the_reference_says(
        self, decorated: Project
    ) -> None:
        main = project_to_dict(decorated)["project"]["menus"][0]
        assert main["guides"] == [
            {"orientation": "vertical", "position": 960},
            {"orientation": "horizontal", "position": 540},
        ]
        assert main["elements"][0]["group_id"] == "decor"

    def test_a_damaged_guide_is_reported_with_its_place(
        self, decorated: Project, tmp_path: Path
    ) -> None:
        data = project_to_dict(decorated)
        data["project"]["menus"][1]["guides"][0]["position"] = "left"
        with pytest.raises(ProjectFormatError, match=r"menus\[1\]\.guides\[0\]\.position"):
            load_project(written(data, tmp_path / "x.bdstyler"))


# --------------------------------------------------------------------------- #
# The templates of the user
# --------------------------------------------------------------------------- #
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
    """A project whose menus come from a template (no file of its own) and carry both."""
    project = get_template("movie").build("gold")
    main = project.menus[0]
    main.guides = [Guide(GuideOrientation.VERTICAL, 960), Guide(GuideOrientation.HORIZONTAL, 90)]
    main.elements[0].group_id = main.elements[1].group_id = "pair"
    return project


class TestTemplates:
    def test_a_saved_template_says_its_schema_and_keeps_guides_and_groups(
        self, movie: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        with zipfile.ZipFile(path) as archive:
            data = json.loads(archive.read("template.json"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["project"]["menus"][0]["guides"][1] == {
            "orientation": "horizontal",
            "position": 90,
        }
        kept = read_template(path).project.menus[0]
        assert kept.guides == movie.menus[0].guides
        assert kept.elements[0].group_id == kept.elements[1].group_id == "pair"

    def test_a_project_made_from_a_template_has_its_guides_and_groups(
        self, movie: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        made = extract_template(path, tmp_path / "copies")
        assert made.menus[0].guides == movie.menus[0].guides
        assert made.menus[0].elements[0].group_id == "pair"

    def test_a_template_of_schema_3_still_loads_without_them(
        self, movie: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Ancien")
        with zipfile.ZipFile(path) as archive:
            old = json.loads(archive.read("template.json"))["project"]
        for menu in old["menus"]:
            del menu["guides"]
            for element in menu["elements"]:
                del element["group_id"]
        content = read_template(rewritten(path, schema_version=3, project=old))
        assert all(menu.guides == [] for menu in content.project.menus)
        assert all(
            element.group_id is None for menu in content.project.menus for element in menu.elements
        )
        assert content.project.menus[0].elements[0].rect == movie.menus[0].elements[0].rect

    def test_a_template_of_a_later_schema_is_refused(self, movie: Project, tmp_path: Path) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Futur")
        with pytest.raises(TemplateError, match="plus récente"):
            read_template(rewritten(path, schema_version=Project.SCHEMA_VERSION + 1))

    def test_the_template_of_a_project_is_a_copy_that_shares_nothing(self, movie: Project) -> None:
        kept = template_project(movie)
        assert kept.menus[0].guides == movie.menus[0].guides
        assert kept.menus[0].guides is not movie.menus[0].guides
        kept.menus[0].guides.append(Guide(GuideOrientation.VERTICAL, 1))
        kept.menus[0].elements[0].group_id = "other"
        assert movie.menus[0].guides == [
            Guide(GuideOrientation.VERTICAL, 960),
            Guide(GuideOrientation.HORIZONTAL, 90),
        ]
        assert movie.menus[0].elements[0].group_id == "pair"
