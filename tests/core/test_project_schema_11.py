"""Schema 11 of the project file: the pop-up menu that a title may have (issue #13).

The releases up to 2.3.0 read a project with the fields they know and write only those: a title
that has a pop-up menu would come back without it when such a version saved the file again.
Hence the new schema, so that they refuse the file instead. The release candidate 2.2.0rc1 wrote
the pop-up menu as schema 8, which stays taken (``test_project_release_candidate``); releases
2.2.0 to 2.3.0, which have no pop-up menu, write schemas 9 and 10.
"""

from __future__ import annotations

import copy
import json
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
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.user_templates import read_template, write_template
from bdstyler.models import ImageElement, Project, Rect, to_jsonable


@pytest.fixture
def with_popup(sample_project: Project) -> Project:
    """The sample project, whose first title has a pop-up menu with a picture of its own."""
    title = sample_project.titles[0]
    title.popup = standard_popup(sample_project, title)
    title.popup.elements.append(
        ImageElement(name="logo", rect=Rect(1500, 860, 80, 60), path=Path("img/small.png"))
    )
    return sample_project


def as_schema_7(project: Project) -> dict[str, Any]:
    """The envelope that release 2.0 wrote for ``project``: schema 7, no title has the key."""
    data = project_to_dict(project)
    data["schema_version"] = 7
    for title in data["project"]["titles"]:
        del title["popup"]
    return data


def as_schema_10(project: Project) -> dict[str, Any]:
    """The envelope that release 2.3.0 wrote for ``project``: schema 10, no title has the key."""
    data = as_schema_7(project)
    data["schema_version"] = 10
    return data


def written(data: Any, path: Path) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class TestVersion:
    def test_every_older_schema_migrates(self) -> None:
        """A bump without its migration would make every file of schema 7 to 10 unreadable."""
        assert Project.SCHEMA_VERSION >= 11
        assert set(project_io._MIGRATIONS) == set(range(1, Project.SCHEMA_VERSION))

    @pytest.mark.parametrize("number", [7, 8, 9, 10])
    def test_the_migrations_since_7_change_nothing(self, with_popup: Project, number: int) -> None:
        payload = to_jsonable(with_popup)
        assert project_io._MIGRATIONS[number](copy.deepcopy(payload)) == payload

    @pytest.mark.parametrize("known", [5, 6, 7, 8, 9, 10])
    def test_the_versions_before_refuse_a_file_that_may_have_a_popup(
        self, with_popup: Project, monkeypatch: pytest.MonkeyPatch, known: int
    ) -> None:
        """The releases up to 2.3.0 would drop the pop-up menu when they saved the project again,
        and the candidate 2.2.0rc1 (schema 8) what the releases after it added.
        """
        data = project_to_dict(with_popup)
        monkeypatch.setattr(Project, "SCHEMA_VERSION", known)
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            project_from_dict(data)
        assert f"jusqu'au schéma {known}" in str(refused.value)

    def test_the_text_of_the_module_says_what_schema_11_holds(self) -> None:
        text = " ".join((project_io.__doc__ or "").split())
        assert "Schema 8 is the number of the release candidate 2.2.0rc1" in text
        assert "Schema 11 brings the pop-up menu of a title" in text
        assert "titles[].popup" in text
        assert f'"schema_version": {Project.SCHEMA_VERSION}' in text


class TestOlderFiles:
    def test_a_file_of_2_0_loads_without_a_popup(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        loaded = load_project(written(as_schema_7(sample_project), tmp_path / "v2_0.bdstyler"))
        assert [title.popup for title in loaded.titles] == [None, None]
        assert project_from_dict(as_schema_7(sample_project)) == sample_project  # nothing else

    def test_a_file_of_2_0_is_saved_again_as_the_current_schema(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_7(sample_project), tmp_path / "v2_0.bdstyler")
        save_project(load_project(path), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert [title["popup"] for title in data["project"]["titles"]] == [None, None]

    def test_a_file_of_2_3_loads_without_a_popup(self, sample_project: Project) -> None:
        loaded = project_from_dict(as_schema_10(sample_project))
        assert [title.popup for title in loaded.titles] == [None, None]
        assert loaded == sample_project  # nothing else is changed


class TestPopup:
    def test_a_popup_is_read_back_equal(self, with_popup: Project, tmp_path: Path) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(with_popup, path)
        loaded = load_project(path)
        assert loaded.titles[0].popup is not None
        assert loaded == map_paths(with_popup, lambda p: tmp_path / p)

    def test_the_menus_of_the_disc_do_not_have_it(self, with_popup: Project) -> None:
        """A pop-up menu belongs to its title: nothing can lead to it."""
        popup = with_popup.titles[0].popup
        assert popup is not None
        assert with_popup.get_menu(popup.id) is None
        assert with_popup.find_menu(popup.id) is popup
        assert with_popup.popup_owner(popup.id) is with_popup.titles[0]
        assert with_popup.every_menu() == [*with_popup.menus, popup]

    def test_a_menu_of_the_disc_is_found_too_and_has_no_owner(self, with_popup: Project) -> None:
        main = with_popup.menus[0]
        assert with_popup.find_menu(main.id) is main
        assert with_popup.popup_owner(main.id) is None
        assert with_popup.find_menu("missing") is None
        assert with_popup.popup_owner("missing") is None

    def test_its_pictures_follow_the_project(self, with_popup: Project, tmp_path: Path) -> None:
        """The paths of a pop-up menu are stored and read relative to the project, as others are."""
        folder = tmp_path / "project"
        (folder / "img").mkdir(parents=True)
        absolute = map_paths(with_popup, lambda p: folder / p)
        path = folder / "p.bdstyler"
        save_project(absolute, path)
        stored = json.loads(path.read_text(encoding="utf-8"))["project"]["titles"][0]["popup"]
        assert stored["elements"][-1]["path"] == "img/small.png"
        assert load_project(path) == absolute


class TestTemplates:
    def test_a_template_leaves_the_popup_out(self, with_popup: Project, tmp_path: Path) -> None:
        """Its buttons are the tracks and the chapters of a video that a template does not have."""
        with_popup.menus[0].elements = [
            element for element in with_popup.menus[0].elements if element.name != "logo"
        ]
        path = tmp_path / "t.bdtemplate"
        write_template(path, with_popup, "Mon modèle")
        content = read_template(path)
        assert [title.popup for title in content.project.titles] == [None, None]
        assert content.files == ()
