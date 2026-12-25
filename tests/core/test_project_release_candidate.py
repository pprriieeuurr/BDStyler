"""A file of the release candidate 2.2.0rc1 (schema 8) in release 2.4.0 (schema 11).

The candidate gave each title a pop-up menu (``titles[].popup``). Releases 2.2.0 to 2.3.0 did not
have it: they refused a project of the candidate that had one, so as not to lose it when they saved
the project again. Release 2.4.0 has the pop-up menu again: it opens the files of the candidate as
they are, their pop-up menus included, and saves them as the current schema, which the candidate
and those releases refuse. What those releases added to a button (its pictures, its shape) is at
its default.

The three files of ``data/release_candidate_2_2_0rc1`` were written by the candidate itself, from
a disc of one film with two sounds, two subtitles and five chapters: a project without a pop-up
menu, the same one with the standard pop-up menu of its title, and the template that the candidate
makes of it (a template keeps no pop-up menu). They are not to be changed.
"""

from __future__ import annotations

import copy
import json
import re
import zipfile
from pathlib import Path
from typing import Any

import pytest

from bdstyler import __version__
from bdstyler.bdmv import compile_project
from bdstyler.core import project_io, recovery
from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.core.user_templates import read_template
from bdstyler.models import (
    ButtonState,
    FitMode,
    Project,
    Severity,
    ShapeKind,
    to_jsonable,
    validate_project,
)

DATA = Path(__file__).parent / "data" / "release_candidate_2_2_0rc1"
FILES = ("without_popup.bdstyler", "with_popup.bdstyler")
#: What a title of the candidate holds when it has a pop-up menu: a menu like the others.
SOME_MENU: dict[str, Any] = {"id": "menu-popup", "name": "Pop-up", "elements": []}


def envelope(name: str) -> dict[str, Any]:
    """A file of the candidate, as the JSON that it holds."""
    data: dict[str, Any] = json.loads((DATA / name).read_text(encoding="utf-8"))
    return data


def as_candidate(project: Project) -> dict[str, Any]:
    """The envelope that the candidate wrote for ``project``, which has no pop-up menu: schema 8, a
    ``null`` one in each title. What the later releases added to a project stays in it at its
    defaults, and a file that has it at its defaults is read as one that does not have it.
    """
    data = project_to_dict(project)
    data["schema_version"] = 8
    data["app_version"] = "2.2.0rc1"
    for title in data["project"]["titles"]:
        title["popup"] = None
    return data


def as_schema_7(data: dict[str, Any]) -> dict[str, Any]:
    """What release 2.1 wrote of the same project: schema 7, and no ``popup`` key."""
    old = copy.deepcopy(data)
    old["schema_version"] = 7
    for title in old["project"]["titles"]:
        title.pop("popup", None)
    return old


def assert_kept(old: Any, new: Any, place: str = "popup") -> None:
    """Every key and value of the JSON ``old`` is in ``new``, which may hold more keys: those
    that later releases added.
    """
    if isinstance(old, dict):
        assert isinstance(new, dict), place
        for key, value in old.items():
            assert key in new, f"{place}.{key}"
            assert_kept(value, new[key], f"{place}.{key}")
    elif isinstance(old, list):
        assert isinstance(new, list) and len(new) == len(old), place
        for at, (before, after) in enumerate(zip(old, new, strict=True)):
            assert_kept(before, after, f"{place}[{at}]")
    else:
        assert new == old, place


def written(data: Any, path: Path) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def rewritten(path: Path, folder: Path, **replaced: Any) -> Path:
    """A copy of the template ``path``, made in ``folder``, with some keys of its ``template.json``
    replaced.
    """
    target = folder / "changed.bdtemplate"
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(target, "w") as copy_:
        for name in source.namelist():
            content = source.read(name)
            if name == "template.json":
                content = json.dumps({**json.loads(content), **replaced}).encode()
            copy_.writestr(name, content)
    return target


class TestTheNumbers:
    def test_the_release_takes_11_and_the_candidate_had_8(self) -> None:
        assert Project.SCHEMA_VERSION >= 11
        assert set(project_io._MIGRATIONS) == set(range(1, Project.SCHEMA_VERSION))

    @pytest.mark.parametrize("number", [7, 8, 9, 10])
    def test_the_migrations_since_7_change_nothing(self, number: int) -> None:
        """They take no field away: the pop-up menu stays as the file holds it."""
        for name in FILES:
            payload = envelope(name)["project"]
            assert project_io._MIGRATIONS[number](copy.deepcopy(payload)) == payload

    def test_the_files_of_the_candidate_say_what_they_are(self) -> None:
        for name in FILES:
            data = envelope(name)
            assert data["schema_version"] == 8
            assert data["app_version"] == "2.2.0rc1"
            assert all("popup" in title for title in data["project"]["titles"])
        assert envelope("with_popup.bdstyler")["project"]["titles"][0]["popup"] is not None
        assert envelope("without_popup.bdstyler")["project"]["titles"][0]["popup"] is None

    def test_the_candidate_refuses_a_file_of_this_release(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What the candidate would drop in silence when it saved the file again (the pictures and
        the shapes of the buttons, and what the releases after it add), it refuses to open (it
        reads up to schema 8).
        """
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        version = Project.SCHEMA_VERSION
        assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == version
        monkeypatch.setattr(Project, "SCHEMA_VERSION", 8)
        with pytest.raises(ProjectFormatError, match="plus récente") as refused:
            load_project(path)
        assert f"schéma {version}" in str(refused.value)
        assert "jusqu'au schéma 8" in str(refused.value)


class TestARealProjectOfTheCandidate:
    def test_one_without_a_pop_up_menu_opens(self) -> None:
        project = load_project(DATA / "without_popup.bdstyler")
        assert [title.name for title in project.titles] == ["Film"]
        assert project.menus and project.titles[0].chapters
        assert project.titles[0].popup is None

    def test_it_is_the_project_that_schema_7_would_have_read(self) -> None:
        """The ``null`` that each title holds is no menu, and nothing else is changed."""
        data = envelope("without_popup.bdstyler")
        assert project_from_dict(data) == project_from_dict(as_schema_7(data))

    def test_it_is_saved_again_as_the_current_schema(self, tmp_path: Path) -> None:
        path = tmp_path / "again.bdstyler"
        save_project(load_project(DATA / "without_popup.bdstyler"), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["app_version"] == __version__
        assert [title["popup"] for title in data["project"]["titles"]] == [None]

    def test_one_with_a_pop_up_menu_opens_with_it(self) -> None:
        stored = envelope("with_popup.bdstyler")["project"]["titles"][0]["popup"]
        project = load_project(DATA / "with_popup.bdstyler")
        popup = project.titles[0].popup
        assert popup is not None and project.popup_owner(popup.id) is project.titles[0]
        assert_kept(stored, to_jsonable(popup))  # its elements, their actions, its default button
        assert len(popup.buttons()) == 12
        for button in popup.buttons():  # what the later releases added to them: the defaults
            assert button.style.shape is ShapeKind.RECTANGLE
            assert button.style.image_fit is FitMode.COVER
            assert [button.style.image_for(state) for state in ButtonState] == [None] * 3
        from_json = project_from_dict(envelope("with_popup.bdstyler"), DATA / "with_popup.bdstyler")
        assert from_json == project

    def test_it_is_saved_again_with_its_whole_pop_up_menu(self, tmp_path: Path) -> None:
        path = tmp_path / "again.bdstyler"
        project = load_project(DATA / "with_popup.bdstyler")
        save_project(project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["app_version"] == __version__
        stored = envelope("with_popup.bdstyler")["project"]["titles"][0]["popup"]
        assert_kept(stored, data["project"]["titles"][0]["popup"])
        assert load_project(path) == project

    def test_the_disc_made_of_it_has_its_pop_up_menu(self) -> None:
        project = load_project(DATA / "with_popup.bdstyler")
        assert [i for i in validate_project(project) if i.severity is Severity.ERROR] == []
        (title,) = compile_project(project).titles
        assert title.popup is not None and len(title.popup.buttons) == 12

    def test_a_template_of_the_candidate_opens(self) -> None:
        """The candidate keeps no pop-up menu in a template: it is read as any template is."""
        content = read_template(DATA / "template_without_popup.bdtemplate")
        assert content.name == "Essai rc1"
        assert [title.name for title in content.project.titles] == ["Film"]
        assert content.project.titles[0].popup is None

    def test_a_template_that_has_a_pop_up_menu_opens_without_it(self, tmp_path: Path) -> None:
        """One made by hand: a template keeps no pop-up menu, whatever wrote it."""
        template = DATA / "template_without_popup.bdtemplate"
        with zipfile.ZipFile(template) as archive:
            project = json.loads(archive.read("template.json"))["project"]
        project["titles"][0]["popup"] = SOME_MENU
        content = read_template(rewritten(template, tmp_path, project=project))
        assert [title.popup for title in content.project.titles] == [None]


class TestACopyOfRecoveryOfTheCandidate:
    """The copy that the interface keeps of an open project holds a project file: it is restored as
    the file is opened, its pop-up menus included.
    """

    @staticmethod
    def left(folder: Path, name: str) -> recovery.Recovery:
        data = {"format": recovery.FORMAT_ID, "name": "Film", "document": envelope(name)}
        (folder / "abc.recovery.json").write_text(json.dumps(data), encoding="utf-8")
        (found,) = recovery.pending(folder)
        return found

    def test_one_without_a_pop_up_menu_is_restored(self, tmp_path: Path) -> None:
        project = recovery.read(self.left(tmp_path, "without_popup.bdstyler"))
        assert [title.name for title in project.titles] == ["Film"]
        assert project.titles[0].popup is None

    def test_one_with_a_pop_up_menu_is_restored_with_it(self, tmp_path: Path) -> None:
        found = self.left(tmp_path, "with_popup.bdstyler")
        popup = recovery.read(found).titles[0].popup
        assert popup is not None and len(popup.buttons()) == 12
        assert found.file.is_file()  # reading a copy deletes nothing


class TestWhatTheKeyHolds:
    """The candidate and this release write a menu or ``null``; a file edited by hand may hold
    anything.
    """

    def test_a_menu_is_read_as_the_pop_up_menu_of_its_title(self, sample_project: Project) -> None:
        data = as_candidate(sample_project)
        data["project"]["titles"][1]["popup"] = SOME_MENU
        first, second = project_from_dict(data).titles
        assert first.popup is None and second.popup is not None
        assert (second.popup.id, second.popup.name) == ("menu-popup", "Pop-up")

    def test_an_empty_object_is_a_menu_with_the_defaults(self, sample_project: Project) -> None:
        data = as_candidate(sample_project)
        data["project"]["titles"][0]["popup"] = {}
        popup = project_from_dict(data).titles[0].popup
        assert popup is not None and popup.elements == []

    @pytest.mark.parametrize("value", [[], 0, False, "", "menu", 1.5])
    def test_what_is_not_an_object_is_refused_with_its_place(
        self, sample_project: Project, value: object
    ) -> None:
        data = as_candidate(sample_project)
        data["project"]["titles"][1]["popup"] = value
        with pytest.raises(ProjectFormatError, match=re.escape("titles[1].popup")) as refused:
            project_from_dict(data)
        assert "Projet invalide" in str(refused.value)

    def test_null_or_no_key_at_all_is_no_pop_up_menu(self, sample_project: Project) -> None:
        data = as_candidate(sample_project)
        assert project_from_dict(data) == sample_project  # ``null`` in every title
        for title in data["project"]["titles"]:
            del title["popup"]
        assert project_from_dict(data) == sample_project  # the key is absent

    @pytest.mark.parametrize("version", [7, 8, 9, 10, Project.SCHEMA_VERSION])
    def test_the_menu_is_kept_whatever_schema_the_file_says(
        self, sample_project: Project, version: int
    ) -> None:
        """Only the candidate (8) and this release write it: a file of another schema that has one
        was edited by hand, and it is read as well.
        """
        data = as_candidate(sample_project)
        data["schema_version"] = version
        data["project"]["titles"][0]["popup"] = SOME_MENU
        popup = project_from_dict(data).titles[0].popup
        assert popup is not None and popup.id == "menu-popup"


class TestTheFileIsNeverTouched:
    @pytest.mark.parametrize("name", FILES)
    def test_a_file_of_the_candidate_is_not_rewritten_by_the_opening(
        self, tmp_path: Path, name: str
    ) -> None:
        path = written(envelope(name), tmp_path / "candidate.bdstyler")
        before = path.read_bytes()
        load_project(path)
        assert path.read_bytes() == before
        assert [p.name for p in tmp_path.iterdir()] == ["candidate.bdstyler"]
