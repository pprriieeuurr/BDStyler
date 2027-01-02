"""Schema 16 of the project file: the outline and the shadow of the label of a button.

A release that reads no further than schema 15 would open such a project, ignore these and save it
again without them. Hence the new schema, so that it refuses the file instead.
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
from bdstyler.models import Button, Project

#: The settings of the label in the style of a button, and a value other than the default of each.
EFFECTS = {
    "text_outline_color": "#112233FF",
    "text_outline_width": 3,
    "text_shadow": True,
    "text_shadow_color": "#44556677",
    "text_shadow_dx": -7,
    "text_shadow_dy": 9,
    "text_shadow_blur": 0,
}


def effects(button: Button) -> dict[str, object]:
    return {name: getattr(button.style, name) for name in EFFECTS}


def first_button(project: Project) -> Button:
    return next(e for menu in project.menus for e in menu.elements if isinstance(e, Button))


def test_a_project_is_saved_at_schema_16(sample_project: Project) -> None:
    assert Project.SCHEMA_VERSION == 16
    assert project_to_dict(sample_project)["schema_version"] == 16


def test_the_effects_are_saved_and_read_back(sample_project: Project, tmp_path: Path) -> None:
    button = first_button(sample_project)
    for name, value in EFFECTS.items():
        setattr(button.style, name, value)
    path = tmp_path / "contour.bdstyler"
    save_project(sample_project, path)
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == Project.SCHEMA_VERSION
    assert effects(first_button(load_project(path))) == EFFECTS


def test_a_file_of_schema_15_has_none_of_them(sample_project: Project) -> None:
    data = project_to_dict(sample_project)
    data["schema_version"] = 15
    removed = 0
    for menu in data["project"]["menus"]:
        for element in menu["elements"]:
            if "style" in element:
                for name in EFFECTS:
                    del element["style"][name]
                removed += 1
    assert removed
    assert project_from_dict(data) == sample_project


def test_the_releases_before_refuse_the_file(
    sample_project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = project_to_dict(sample_project)
    monkeypatch.setattr(Project, "SCHEMA_VERSION", 15)
    with pytest.raises(ProjectFormatError, match="plus récente") as refused:
        project_from_dict(data)
    assert "jusqu'au schéma 15" in str(refused.value)


def test_the_text_of_the_module_says_what_schema_16_holds() -> None:
    text = " ".join((project_io.__doc__ or "").split())
    assert "Schema 16 adds the outline and the shadow of the label of a button" in text
    for name in EFFECTS:
        assert name in text
    assert f'"schema_version": {Project.SCHEMA_VERSION}' in text
