"""Schema 8 of the project file: the pictures of the buttons, and what became of schema 7.

Release 2.1.2 and the ones before it read a project with the fields they know and write only
those: a button with a picture would come back as a plain box when such a version saved the file
again. Hence the new schema, so that they refuse a file of release 2.2 instead (the one bump of the
release: the fields that its other issues add are optional with a default and reuse it).

Here, the picture that the three states of a button share (``style.image_path``), how it fills
the button (``style.image_fit``) and the picture of each state (``style.<state>.image_path``):
optional, the plain box that every button was until then without them.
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
from bdstyler.core.locations import map_paths
from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.core.templates import get_template
from bdstyler.core.user_templates import TemplateError, read_template, write_template
from bdstyler.models import (
    Button,
    ButtonState,
    FitMode,
    Project,
    to_jsonable,
)

STATES = ("normal", "selected", "activated")


def as_schema_7(project: Project) -> dict[str, Any]:
    """The envelope that release 2.0.0 wrote for ``project``: schema 7, none of the keys of
    the pictures of the buttons.
    """
    data = project_to_dict(project)
    data["schema_version"] = 7
    for menu in data["project"]["menus"]:
        for element in menu["elements"]:
            if element["kind"] == "button":
                del element["style"]["image_path"], element["style"]["image_fit"]
                for state in STATES:
                    del element["style"][state]["image_path"]
    return data


def written(data: Any, path: Path) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def buttons_of(project: Project) -> list[Button]:
    return [e for menu in project.menus for e in menu.elements if isinstance(e, Button)]


def button_data(data: dict[str, Any], button_id: str) -> dict[str, Any]:
    """The JSON of the button ``button_id`` of an envelope."""
    found = [
        element
        for menu in data["project"]["menus"]
        for element in menu["elements"]
        if element["id"] == button_id
    ]
    assert len(found) == 1
    return found[0]


@pytest.fixture
def pictures(tmp_path: Path) -> Path:
    """The folder of the pictures, next to where the project is saved."""
    folder = tmp_path / "pictures"
    folder.mkdir()
    return folder


@pytest.fixture
def decorated(sample_project: Project, pictures: Path) -> Project:
    """The sample: one button with a shared picture, stretched, and a picture for its selected
    state; one with a picture of its own in each state; the others are plain boxes.
    """
    play = buttons_of(sample_project)[0]
    play.style.image_path = pictures / "shared é.png"
    play.style.image_fit = FitMode.STRETCH
    play.style.selected.image_path = pictures / "selected.png"
    scenes = buttons_of(sample_project)[1]
    scenes.style.normal.image_path = pictures / "n.png"
    scenes.style.selected.image_path = pictures / "s.png"
    scenes.style.activated.image_path = pictures / "a.png"
    scenes.style.image_fit = FitMode.CONTAIN
    return sample_project


class TestVersion:
    def test_the_schema_is_8(self) -> None:
        assert Project.SCHEMA_VERSION == 8

    def test_every_older_schema_migrates(self) -> None:
        """A bump without its migration would make every file of schema 7 unreadable."""
        assert set(project_io._MIGRATIONS) == set(range(1, Project.SCHEMA_VERSION))
        assert 7 in project_io._MIGRATIONS

    def test_the_migration_from_7_changes_nothing(self, decorated: Project) -> None:
        payload = to_jsonable(decorated)
        assert project_io._MIGRATIONS[7](copy.deepcopy(payload)) == payload

    def test_a_saved_file_says_8(self, sample_project: Project, tmp_path: Path) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 8

    def test_a_project_that_uses_no_picture_says_8_as_well(self, tmp_path: Path) -> None:
        """The version is that of the release, not of what a project uses: the saved file of a
        project of plain boxes is refused by 2.1.2 too, and that is the safe direction.
        """
        path = tmp_path / "p.bdstyler"
        save_project(Project.new("Démo"), path)
        assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 8

    def test_the_text_of_the_module_says_what_schema_8_holds(self) -> None:
        """The paragraph of the format, written with the code: it names the keys that the file
        has, and says that the other fields of the release reuse the schema.
        """
        text = " ".join((project_io.__doc__ or "").split())
        assert "Schema 8 adds the pictures of the buttons" in text
        for key in ("image_path", "image_fit"):
            assert key in text
        assert "It is the one bump of release 2.1: the other fields that release adds" in text
        assert '"schema_version": 8' in text


class TestSchema7Files:
    def test_a_schema_7_file_loads_with_plain_boxes(
        self, decorated: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_7(decorated), tmp_path / "v2_0.bdstyler")
        loaded = load_project(path)
        for button in buttons_of(loaded):
            assert button.style.image_path is None
            assert button.style.image_fit is FitMode.COVER
            assert [button.style.image_for(state) for state in ButtonState] == [None] * 3
            assert [button.style.for_state(s).image_path for s in ButtonState] == [None] * 3

    def test_nothing_else_is_changed(self, sample_project: Project) -> None:
        """A project that holds no picture is the same one, read from schema 7."""
        assert project_from_dict(as_schema_7(sample_project)) == sample_project

    def test_it_is_saved_again_as_schema_8_with_every_key(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = written(as_schema_7(sample_project), tmp_path / "v2_0.bdstyler")
        save_project(load_project(path), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == 8
        style = button_data(data, "btn-play")["style"]
        assert style["image_path"] is None and style["image_fit"] == "cover"
        assert [style[state]["image_path"] for state in STATES] == [None] * 3

    def test_a_schema_7_file_that_has_the_keys_anyway_keeps_them(self, decorated: Project) -> None:
        """What a hand edit may do: the migration does not wipe fields that are there."""
        data = project_to_dict(decorated)
        data["schema_version"] = 7
        assert project_from_dict(data) == decorated

    def test_a_file_without_the_keys_is_a_plain_box(self, sample_project: Project) -> None:
        """The fields are optional: a file written by hand, or by a tool, without them."""
        data = as_schema_7(sample_project)
        data["schema_version"] = 8
        assert project_from_dict(data) == sample_project

    def test_a_schema_6_file_goes_through_both_migrations(self, sample_project: Project) -> None:
        data = as_schema_7(sample_project)
        data["schema_version"] = 6
        assert project_from_dict(data) == sample_project

    def test_the_template_of_a_button_has_the_same_default_look(self) -> None:
        """What a template of the program builds draws no picture: the discs made from it are
        the ones that they always were.
        """
        project = get_template("movie").build("gold")
        for button in buttons_of(project):
            assert button.style.image_path is None
            assert [button.style.image_for(state) for state in ButtonState] == [None] * 3


class TestThePicturesAreKept:
    def test_each_value_survives_a_save_and_a_load(
        self, decorated: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(decorated, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == 8
        loaded = load_project(path)
        # the paths of the sample are relative to the folder, which a load makes full
        assert loaded == map_paths(decorated, lambda path: tmp_path / path)
        play, scenes, extras = buttons_of(loaded)[:3]
        pictures = tmp_path / "pictures"
        assert play.style.image_path == pictures / "shared é.png"
        assert isinstance(play.style.image_path, Path)
        assert play.style.image_fit is FitMode.STRETCH
        assert play.style.selected.image_path == pictures / "selected.png"
        assert play.style.normal.image_path is None
        assert [scenes.style.for_state(s).image_path for s in ButtonState] == [
            pictures / "n.png",
            pictures / "s.png",
            pictures / "a.png",
        ]
        assert scenes.style.image_fit is FitMode.CONTAIN
        assert isinstance(scenes.style.image_fit, FitMode)
        assert extras.style.image_path is None  # the others are as they were
        save_project(loaded, path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_a_picture_of_the_project_folder_is_saved_relative(
        self, decorated: Project, tmp_path: Path
    ) -> None:
        """So that the folder can be moved with its pictures, as for the other files."""
        path = tmp_path / "p.bdstyler"
        save_project(decorated, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        style = button_data(data, "btn-play")["style"]
        assert style["image_path"] == "pictures/shared é.png"
        assert style["selected"]["image_path"] == "pictures/selected.png"
        assert style["image_fit"] == "stretch"
        assert str(tmp_path) not in json.dumps(data["project"]["menus"][0]["elements"][3:])

    def test_the_project_moved_with_its_pictures_finds_them(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        source = tmp_path / "before"
        (source / "pictures").mkdir(parents=True)
        buttons_of(sample_project)[0].style.image_path = source / "pictures" / "x.png"
        save_project(sample_project, source / "p.bdstyler")
        moved = tmp_path / "after"
        source.rename(moved)
        loaded = load_project(moved / "p.bdstyler")
        assert buttons_of(loaded)[0].style.image_path == moved / "pictures" / "x.png"

    def test_the_other_fields_of_the_style_are_not_touched_by_a_picture(
        self, sample_project: Project
    ) -> None:
        before = button_data(project_to_dict(sample_project), "btn-play")["style"]
        buttons_of(sample_project)[0].style.image_path = Path("a.png")
        after = button_data(project_to_dict(sample_project), "btn-play")["style"]
        assert {key for key in after if after[key] != before[key]} == {"image_path"}

    def test_a_picture_of_a_state_changes_that_state_only(self, sample_project: Project) -> None:
        before = button_data(project_to_dict(sample_project), "btn-play")["style"]
        buttons_of(sample_project)[0].style.activated.image_path = Path("a.png")
        after = button_data(project_to_dict(sample_project), "btn-play")["style"]
        assert {key for key in after if after[key] != before[key]} == {"activated"}
        assert {
            k for k in after["activated"] if after["activated"][k] != before["activated"][k]
        } == {"image_path"}


class TestWrongValues:
    """A hand-edited file is refused with the place of the wrong value, not with a trace."""

    @pytest.mark.parametrize("value", ["huge", "", "Cover", None, 1, True, ["cover"]])
    def test_a_wrong_fit(self, sample_project: Project, tmp_path: Path, value: object) -> None:
        data = project_to_dict(sample_project)
        button_data(data, "btn-scenes")["style"]["image_fit"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("style.image_fit")) as refused:
            load_project(written(data, tmp_path / "x.bdstyler"))
        assert "elements[" in str(refused.value)

    @pytest.mark.parametrize("value", [3, 1.5, True, ["a.png"], {"a": 1}])
    @pytest.mark.parametrize("where", [None, *STATES])
    def test_a_picture_that_is_not_a_path(
        self, sample_project: Project, tmp_path: Path, where: str | None, value: object
    ) -> None:
        data = project_to_dict(sample_project)
        style = button_data(data, "btn-extras")["style"]
        (style if where is None else style[where])["image_path"] = value
        place = "style.image_path" if where is None else f"style.{where}.image_path"
        with pytest.raises(ProjectFormatError, match=re.escape(place)) as refused:
            load_project(written(data, tmp_path / "x.bdstyler"))
        assert "chemin (texte) attendu" in str(refused.value)


class TestEarlierVersionsRefuseThem:
    def test_the_next_schema_is_refused_with_the_version_it_needs(self, decorated: Project) -> None:
        """What a release that comes after this one would write: the message tells which
        version of the format this release reads, so that the file can be taken to a newer one.
        """
        data = project_to_dict(decorated)
        data["schema_version"] = 9
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            project_from_dict(data)
        assert "schéma 9" in str(refused.value) and "jusqu'au schéma 8" in str(refused.value)

    def test_release_2_0_refuses_a_file_that_holds_a_picture(
        self, decorated: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What 2.0.0 would drop in silence when it saved the file again, it refuses to open
        (it reads up to schema 7).
        """
        path = tmp_path / "p.bdstyler"
        save_project(decorated, path)
        monkeypatch.setattr(Project, "SCHEMA_VERSION", 7)
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            load_project(path)
        assert "schéma 8" in str(refused.value) and "jusqu'au schéma 7" in str(refused.value)


@pytest.fixture
def movie() -> Project:
    """A project whose menus come from a template (no file of its own)."""
    return get_template("movie").build("gold")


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


class TestTemplates:
    def test_a_template_is_written_at_8_and_the_next_one_is_refused(
        self, movie: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Mon modèle")
        with zipfile.ZipFile(path) as archive:
            data = json.loads(archive.read("template.json"))
        assert data["schema_version"] == 8
        keys = data["project"]["menus"][0]["elements"]
        assert all(
            "image_path" in element["style"] for element in keys if element["kind"] == "button"
        )
        with pytest.raises(TemplateError, match="plus récente"):
            read_template(rewritten(path, schema_version=9))

    def test_a_template_of_release_2_0_still_loads_as_plain_boxes(
        self, movie: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "t.bdtemplate"
        write_template(path, movie, "Ancien")
        with zipfile.ZipFile(path) as archive:
            old = json.loads(archive.read("template.json"))["project"]
        for menu in old["menus"]:
            for element in menu["elements"]:
                if element["kind"] == "button":
                    del element["style"]["image_path"], element["style"]["image_fit"]
                    for state in STATES:
                        del element["style"][state]["image_path"]
        content = read_template(rewritten(path, schema_version=7, project=old))
        buttons = buttons_of(content.project)
        assert buttons and all(b.style.image_path is None for b in buttons)
        assert content.project.menus == movie.menus


class TestTheVideoThumbnailAddsNoField:
    """The frame of a video in a button (#1) shows what two fields that were already in the file
    ask for: it is not a new schema, and no migration reads or writes them.
    """

    @pytest.fixture
    def shown(self, sample_project: Project) -> Project:
        """The "Bonus" button shows the title "Bonus" at 1 min 23.456 s."""
        button = buttons_of(sample_project)[2]
        button.thumbnail_title_id = sample_project.titles[1].id
        button.thumbnail_time_ms = 83_456
        return sample_project

    def test_the_two_fields_survive_a_save_and_a_load(self, shown: Project, tmp_path: Path) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(shown, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION == 8
        extras = button_data(data, "btn-extras")
        assert extras["thumbnail_title_id"] == shown.titles[1].id
        assert extras["thumbnail_time_ms"] == 83_456
        loaded = load_project(path)
        assert loaded == map_paths(shown, lambda path: tmp_path / path)
        assert buttons_of(loaded)[2].thumbnail_title_id == shown.titles[1].id
        assert buttons_of(loaded)[2].thumbnail_time_ms == 83_456
        save_project(loaded, path)  # and again: the file does not change
        assert json.loads(path.read_text(encoding="utf-8")) == data

    def test_a_file_of_schema_7_already_holds_them_and_loads_as_it_was(
        self, shown: Project
    ) -> None:
        """What release 2.0.0 wrote: the fields are in it, and no migration adds or changes them."""
        old = as_schema_7(shown)
        extras = button_data(old, "btn-extras")
        assert (extras["thumbnail_title_id"], extras["thumbnail_time_ms"]) == (
            shown.titles[1].id,
            83_456,
        )
        loaded = project_from_dict(old)
        assert buttons_of(loaded)[2].thumbnail_title_id == shown.titles[1].id
        assert buttons_of(loaded)[2].thumbnail_time_ms == 83_456

    def test_no_migration_was_added_for_them(self, shown: Project) -> None:
        # the bump of the release is the one of the pictures: 7 -> 8, the identity
        assert set(project_io._MIGRATIONS) == set(range(1, 8))
        payload = to_jsonable(shown)
        assert project_io._MIGRATIONS[7](copy.deepcopy(payload)) == payload

    def test_a_button_that_shows_no_video_writes_the_same_two_keys_as_before(
        self, sample_project: Project
    ) -> None:
        data = project_to_dict(sample_project)
        plain = button_data(data, "btn-extras")
        assert (plain["thumbnail_title_id"], plain["thumbnail_time_ms"]) == (None, 0)
