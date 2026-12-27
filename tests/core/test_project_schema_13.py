"""Schema 13 of the project file: the texts that show the name of a video (issue 42).

A release that reads no further than schema 12 would open a project whose texts follow names,
ignore the links and save it again without them: renaming a video would no longer rename them.
Hence the new schema, so that it refuses the file instead.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bdstyler.core import project_io
from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.core.user_templates import read_template, write_template
from bdstyler.models import Button, Project, TextElement


@pytest.fixture
def linked(sample_project: Project) -> Project:
    """The sample project, whose heading and whose bonus button show a name."""
    film, bonus = sample_project.titles
    heading = sample_project.menus[0].elements[1]
    extras = sample_project.menus[0].get_element("btn-extras")
    assert isinstance(heading, TextElement) and isinstance(extras, Button)
    heading.name_title_id = film.id
    extras.name_title_id = bonus.id
    return sample_project


def links(project: Project) -> list[str | None]:
    return [
        getattr(element, "name_title_id", None)
        for menu in project.every_menu()
        for element in menu.elements
    ]


def test_the_links_are_saved_and_read_back(linked: Project, tmp_path: Path) -> None:
    path = tmp_path / "noms.bdstyler"
    save_project(linked, path)
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == Project.SCHEMA_VERSION
    loaded = load_project(path)
    assert links(loaded) == links(linked)
    assert [link for link in links(loaded) if link] == [title.id for title in linked.titles]


def test_a_template_keeps_them(linked: Project, tmp_path: Path) -> None:
    menu = linked.menus[0]  # a template needs the pictures of its menus: the sample has none
    menu.elements = [element for element in menu.elements if element.name != "logo"]
    path = tmp_path / "noms.bdtemplate"
    write_template(path, linked, name="Noms", description="")
    assert links(read_template(path).project) == links(linked)


def test_a_file_of_schema_12_has_no_link(sample_project: Project) -> None:
    data = project_to_dict(sample_project)
    data["schema_version"] = 12
    for menu in data["project"]["menus"]:
        for element in menu["elements"]:
            element.pop("name_title_id", None)
    loaded = project_from_dict(data)
    assert set(links(loaded)) == {None}
    assert loaded == sample_project  # nothing else changes


@pytest.mark.parametrize("known", [10, 11, 12])
def test_the_versions_before_refuse_the_file(
    linked: Project, monkeypatch: pytest.MonkeyPatch, known: int
) -> None:
    data = project_to_dict(linked)
    monkeypatch.setattr(Project, "SCHEMA_VERSION", known)
    with pytest.raises(ProjectFormatError, match="plus récente") as refused:
        project_from_dict(data)
    assert f"jusqu'au schéma {known}" in str(refused.value)


def test_the_text_of_the_module_says_what_schema_13_holds() -> None:
    text = " ".join((project_io.__doc__ or "").split())
    assert "Schema 13 adds the texts that show the name of a title" in text
    assert "name_title_id" in text
    assert f'"schema_version": {Project.SCHEMA_VERSION}' in text
