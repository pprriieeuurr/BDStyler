"""Schema 10 of the project file: the shape of the buttons (issue #40), and what became of schema 9.

A version that reads a project with the fields it knows and writes only those, release 2.2.0
included, would turn a button in the shape of a star back into a rectangle when it saved the file
again. Hence the new schema, so that it refuses the file instead. The shape, ``style.shape``, is
optional: a button of schema 9 or before is the rectangle that every button was until then.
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
from bdstyler.models import Button, Project, ShapeKind, to_jsonable


def buttons_of(project: Project) -> list[Button]:
    return [e for menu in project.menus for e in menu.elements if isinstance(e, Button)]


def buttons_data(data: dict[str, Any]) -> list[dict[str, Any]]:
    """The JSON of the buttons of an envelope."""
    return [
        element
        for menu in data["project"]["menus"]
        for element in menu["elements"]
        if element["kind"] == "button"
    ]


def as_schema_9(project: Project) -> dict[str, Any]:
    """The envelope that schema 9 wrote for ``project``: no shape on its buttons."""
    data = project_to_dict(project)
    data["schema_version"] = 9
    for element in buttons_data(data):
        del element["style"]["shape"]
    return data


def written(data: Any, path: Path) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.fixture
def shaped(sample_project: Project) -> Project:
    """The sample with a star and a speech bubble among its buttons."""
    first, second = buttons_of(sample_project)[:2]
    first.style.shape = ShapeKind.STAR
    second.style.shape = ShapeKind.SPEECH_BUBBLE
    return sample_project


class TestVersion:
    def test_the_schema_is_10_or_later(self) -> None:
        assert Project.SCHEMA_VERSION >= 10
        assert set(project_io._MIGRATIONS) == set(range(1, Project.SCHEMA_VERSION))

    def test_the_migration_from_9_changes_nothing(self, shaped: Project) -> None:
        payload = to_jsonable(shaped)
        assert project_io._MIGRATIONS[9](copy.deepcopy(payload)) == payload

    def test_the_text_of_the_module_says_what_schema_10_holds(self) -> None:
        text = " ".join((project_io.__doc__ or "").split())
        assert "Schema 10 adds the shape of the buttons" in text
        assert "style.shape" in text
        assert f'"schema_version": {Project.SCHEMA_VERSION}' in text


class TestSchema9Files:
    def test_their_buttons_are_rectangles(self, shaped: Project, tmp_path: Path) -> None:
        loaded = load_project(written(as_schema_9(shaped), tmp_path / "v9.bdstyler"))
        assert [button.style.shape for button in buttons_of(loaded)] == [ShapeKind.RECTANGLE] * 5

    def test_nothing_else_is_changed(self, sample_project: Project) -> None:
        assert project_from_dict(as_schema_9(sample_project)) == sample_project

    def test_it_is_saved_again_with_the_shape_of_every_button(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_9(sample_project), tmp_path / "v9.bdstyler")
        save_project(load_project(path), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert {button["style"]["shape"] for button in buttons_data(data)} == {"rectangle"}


class TestTheShapesAreKept:
    @pytest.mark.parametrize("shape", list(ShapeKind))
    def test_each_shape_survives_a_save_and_a_load(
        self, sample_project: Project, tmp_path: Path, shape: ShapeKind
    ) -> None:
        buttons_of(sample_project)[0].style.shape = shape
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert buttons_data(data)[0]["style"]["shape"] == shape.value
        loaded = load_project(path)
        assert buttons_of(loaded)[0].style.shape is shape

    @pytest.mark.parametrize("value", ["circle", "", None, 1, ["star"]])
    def test_a_shape_that_does_not_exist_is_refused_with_its_place(
        self, sample_project: Project, tmp_path: Path, value: object
    ) -> None:
        data = project_to_dict(sample_project)
        buttons_data(data)[0]["style"]["shape"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("style.shape")) as refused:
            load_project(written(data, tmp_path / "x.bdstyler"))
        assert "elements[" in str(refused.value)

    def test_a_version_of_schema_9_refuses_the_file(
        self, shaped: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What a version before the shapes would drop in silence, it refuses to open."""
        path = tmp_path / "p.bdstyler"
        save_project(shaped, path)
        version = Project.SCHEMA_VERSION
        monkeypatch.setattr(Project, "SCHEMA_VERSION", 9)
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            load_project(path)
        assert f"schéma {version}" in str(refused.value)
        assert "jusqu'au schéma 9" in str(refused.value)


class TestTemplates:
    def test_a_user_template_keeps_the_shapes(self, tmp_path: Path) -> None:
        movie = get_template("movie").build("gold")
        buttons_of(movie)[0].style.shape = ShapeKind.HEART
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Coeurs")
        assert buttons_of(read_template(path).project)[0].style.shape is ShapeKind.HEART
        with zipfile.ZipFile(path) as archive:
            data = json.loads(archive.read("template.json"))
        assert data["schema_version"] == Project.SCHEMA_VERSION

    def test_a_template_of_schema_9_loads_as_rectangles(self, tmp_path: Path) -> None:
        path, old = tmp_path / "t.bdtemplate", tmp_path / "old.bdtemplate"
        write_template(path, get_template("movie").build("gold"), "Ancien")
        with zipfile.ZipFile(path) as source, zipfile.ZipFile(old, "w") as target:
            for name in source.namelist():
                content = source.read(name)
                if name == "template.json":
                    data = json.loads(content)
                    data["schema_version"] = 9
                    for element in buttons_data(data):
                        del element["style"]["shape"]
                    content = json.dumps(data).encode()
                target.writestr(name, content)
        buttons = buttons_of(read_template(old).project)
        assert buttons and all(b.style.shape is ShapeKind.RECTANGLE for b in buttons)

    def test_the_templates_of_the_program_draw_rectangles(self) -> None:
        for button in buttons_of(get_template("movie").build("gold")):
            assert button.style.shape is ShapeKind.RECTANGLE

    def test_the_next_schema_is_refused(self, tmp_path: Path) -> None:
        path, newer = tmp_path / "t.bdtemplate", tmp_path / "newer.bdtemplate"
        write_template(path, get_template("movie").build("gold"), "Suivant")
        with zipfile.ZipFile(path) as source, zipfile.ZipFile(newer, "w") as target:
            for name in source.namelist():
                content = source.read(name)
                if name == "template.json":
                    data = json.loads(content)
                    data["schema_version"] = Project.SCHEMA_VERSION + 1
                    content = json.dumps(data).encode()
                target.writestr(name, content)
        with pytest.raises(TemplateError, match="plus récente"):
            read_template(newer)
