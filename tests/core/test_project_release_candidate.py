"""A file of the release candidate 2.2.0rc1 (schema 8) in release 2.2.0 (schema 9).

The candidate, which no release followed, gave each title a pop-up menu (``titles[].popup``),
which release 2.2.0 does not have. Its project files are schema 8, and the pictures of the
buttons of release 2.2.0 are schema 9, so that no version takes a file of the other for one of its
own: the candidate refuses what this release writes, and this release refuses a pop-up menu that
it would lose when it saved the project again, and reads the rest as it reads a file of schema 7.

The three files of ``data/release_candidate_2_2_0rc1`` were written by the candidate itself, from
a disc of one film with two sounds, two subtitles and five chapters: a project without a pop-up
menu, the same one with the standard pop-up menu of its title, and the template that the candidate
makes of it (a template keeps no pop-up menu).
"""

from __future__ import annotations

import copy
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from bdstyler import __version__
from bdstyler.core import project_io, recovery
from bdstyler.core.project_io import (
    ProjectFormatError,
    load_project,
    project_from_dict,
    project_to_dict,
    save_project,
)
from bdstyler.core.user_templates import TemplateError, read_template
from bdstyler.models import Project

DATA = Path(__file__).parent / "data" / "release_candidate_2_2_0rc1"
#: What a title of the candidate holds when it has a pop-up menu: a menu like the others.
SOME_MENU: dict[str, Any] = {"id": "menu-popup", "name": "Pop-up", "elements": []}


def envelope(name: str) -> dict[str, Any]:
    """A file of the candidate, as the JSON that it holds."""
    data: dict[str, Any] = json.loads((DATA / name).read_text(encoding="utf-8"))
    return data


def as_candidate(project: Project) -> dict[str, Any]:
    """The envelope that the candidate wrote for ``project``: schema 8, a ``null`` pop-up menu in
    each title. The pictures of the buttons, which this release adds, stay in it at their
    defaults, and a file that has them at their defaults is read as one that does not have them.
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
    def test_the_release_took_9_and_the_candidate_8(self) -> None:
        assert Project.SCHEMA_VERSION >= 9
        assert set(project_io._MIGRATIONS) == set(range(1, Project.SCHEMA_VERSION))
        assert project_io._MIGRATIONS[8] is project_io._release_candidate

    def test_the_migration_from_7_changes_nothing(self, sample_project: Project) -> None:
        """A file of schema 7 has no pop-up menu: the migration leaves it as it is."""
        payload = project_to_dict(sample_project)["project"]
        assert project_io._MIGRATIONS[7](copy.deepcopy(payload)) == payload

    def test_the_files_of_the_candidate_say_what_they_are(self) -> None:
        for name in ("without_popup.bdstyler", "with_popup.bdstyler"):
            data = envelope(name)
            assert data["schema_version"] == 8
            assert data["app_version"] == "2.2.0rc1"
            assert all("popup" in title for title in data["project"]["titles"])
        assert envelope("with_popup.bdstyler")["project"]["titles"][0]["popup"] is not None
        assert envelope("without_popup.bdstyler")["project"]["titles"][0]["popup"] is None

    def test_the_candidate_refuses_a_file_of_this_release(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What the candidate would drop in silence when it saved the file again (the pictures of
        the buttons, and what release 2.2.0 adds), it refuses to open (it reads up to schema 8).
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

    def test_it_is_the_project_that_schema_7_would_have_read(self) -> None:
        """The ``null`` that each title holds is not read, and nothing else is changed."""
        data = envelope("without_popup.bdstyler")
        assert project_from_dict(data) == project_from_dict(as_schema_7(data))

    def test_it_is_saved_again_without_the_key(self, tmp_path: Path) -> None:
        path = tmp_path / "again.bdstyler"
        save_project(load_project(DATA / "without_popup.bdstyler"), path)
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["app_version"] == __version__
        assert "popup" not in text

    def test_one_with_a_pop_up_menu_is_refused_and_says_what_to_do(self) -> None:
        with pytest.raises(ProjectFormatError) as refused:
            load_project(DATA / "with_popup.bdstyler")
        message = str(refused.value)
        assert "2.2.0rc1" in message
        assert "« Film »" in message
        assert "menu pop-up" in message
        assert "Ouvrez-le avec la 2.2.0rc1" in message

    def test_the_refusal_is_the_same_whatever_the_way_in(self) -> None:
        """From the file or from its JSON: the same error, with the same words, not a trace."""
        with pytest.raises(ProjectFormatError) as from_file:
            load_project(DATA / "with_popup.bdstyler")
        with pytest.raises(ProjectFormatError, match="menu pop-up") as from_json:
            project_from_dict(envelope("with_popup.bdstyler"))
        assert str(from_json.value) == str(from_file.value)

    def test_a_template_of_the_candidate_opens(self) -> None:
        """The candidate keeps no pop-up menu in a template: it is read as any template is."""
        content = read_template(DATA / "template_without_popup.bdtemplate")
        assert content.name == "Essai rc1"
        assert [title.name for title in content.project.titles] == ["Film"]

    def test_a_template_that_has_a_pop_up_menu_is_refused(self, tmp_path: Path) -> None:
        """One made by hand: what the candidate never writes is not read in silence either."""
        template = DATA / "template_without_popup.bdtemplate"
        with zipfile.ZipFile(template) as archive:
            project = json.loads(archive.read("template.json"))["project"]
        project["titles"][0]["popup"] = SOME_MENU
        with pytest.raises(TemplateError, match="Modèle invalide") as refused:
            read_template(rewritten(template, tmp_path, project=project))
        assert "menu pop-up" in str(refused.value)


class TestACopyOfRecoveryOfTheCandidate:
    """The copy that the interface keeps of an open project holds a project file: the guard is in
    the reading of the project, so it holds for the copy as for the file.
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

    def test_one_with_a_pop_up_menu_is_refused_and_stays_where_it_is(self, tmp_path: Path) -> None:
        found = self.left(tmp_path, "with_popup.bdstyler")
        with pytest.raises(ProjectFormatError, match=r"2\.2\.0rc1"):
            recovery.read(found)
        assert found.file.is_file()  # nothing is deleted: the candidate can still open the project


class TestWhatDecidesIsTheMenu:
    @pytest.mark.parametrize("popup", [SOME_MENU, {}, [], 0, False, "", "menu", 1.5])
    def test_any_value_but_null_is_a_pop_up_menu_that_would_be_lost(
        self, sample_project: Project, popup: object
    ) -> None:
        data = as_candidate(sample_project)
        data["project"]["titles"][1]["popup"] = popup
        with pytest.raises(ProjectFormatError, match="menu pop-up") as refused:
            project_from_dict(data)
        assert f"« {sample_project.titles[1].name} »" in str(refused.value)

    @pytest.mark.parametrize("version", [1, 5, 7, 8])
    def test_it_does_not_matter_which_schema_the_file_says(
        self, sample_project: Project, version: int
    ) -> None:
        """No version but the candidate wrote the key: a file of schema 7 that has one was
        edited by hand, or is not what it says, and is refused as well (the schemas 1 to 8).
        """
        data = as_candidate(sample_project)
        data["schema_version"] = version
        data["project"]["titles"][0]["popup"] = SOME_MENU
        with pytest.raises(ProjectFormatError, match="menu pop-up"):
            project_from_dict(data)

    @pytest.mark.parametrize("version", [9, Project.SCHEMA_VERSION])
    def test_a_file_that_says_9_or_more_is_not_looked_at_for_a_pop_up_menu(
        self, sample_project: Project, version: int
    ) -> None:
        """The edge, on purpose: schema 9 is release 2.2.0, which has no pop-up menu and does not
        read the key (no version writes it there; only a hand can), as it does not read any
        field it does not know, and so is every schema after it. The menu is not carried over:
        the project is saved without it.
        """
        data = project_to_dict(sample_project)
        data["schema_version"] = version
        data["project"]["titles"][0]["popup"] = SOME_MENU
        opened = project_from_dict(data)
        assert opened == sample_project
        assert "popup" not in project_to_dict(opened)["project"]["titles"][0]

    def test_null_or_no_key_at_all_is_no_pop_up_menu(self, sample_project: Project) -> None:
        data = as_candidate(sample_project)
        assert project_from_dict(data) == sample_project  # ``null`` in every title
        for title in data["project"]["titles"]:
            del title["popup"]
        assert project_from_dict(data) == sample_project  # the key is absent

    def test_the_first_title_that_has_one_is_named(self, sample_project: Project) -> None:
        data = as_candidate(sample_project)
        for title in data["project"]["titles"]:
            title["popup"] = SOME_MENU
        with pytest.raises(ProjectFormatError) as refused:
            project_from_dict(data)
        assert f"« {sample_project.titles[0].name} »" in str(refused.value)
        assert f"« {sample_project.titles[1].name} »" not in str(refused.value)

    @pytest.mark.parametrize("name", [None, "", "   ", 12, ["Film"]])
    def test_a_title_without_a_name_is_told_by_its_place(
        self, sample_project: Project, name: object
    ) -> None:
        data = as_candidate(sample_project)
        data["project"]["titles"][1].update(name=name, popup=SOME_MENU)
        with pytest.raises(ProjectFormatError) as refused:
            project_from_dict(data)
        assert "« 2 »" in str(refused.value)

    def test_a_long_name_is_cut(self, sample_project: Project) -> None:
        data = as_candidate(sample_project)
        data["project"]["titles"][0].update(name="é" * 500, popup=SOME_MENU)
        with pytest.raises(ProjectFormatError) as refused:
            project_from_dict(data)
        assert "é" * 100 in str(refused.value)
        assert "é" * 101 not in str(refused.value)

    @pytest.mark.parametrize("titles", [None, 3, "Film", {"popup": SOME_MENU}, [3, None, "x"]])
    def test_what_is_not_a_list_of_titles_is_left_to_the_reading(self, titles: object) -> None:
        """The guard only looks for a pop-up menu: a wrong shape is reported where it is read."""
        payload: dict[str, Any] = {"titles": titles}
        assert project_io._release_candidate(payload) is payload

    def test_a_wrong_shape_is_still_reported_by_the_reading(self, sample_project: Project) -> None:
        data = as_candidate(sample_project)
        data["project"]["titles"] = 3
        with pytest.raises(ProjectFormatError, match="Projet invalide") as refused:
            project_from_dict(data)
        assert "menu pop-up" not in str(refused.value)

    def test_nothing_is_changed_by_the_guard(self, sample_project: Project) -> None:
        payload = as_candidate(sample_project)["project"]
        before = copy.deepcopy(payload)
        assert project_io._release_candidate(payload) is payload
        assert payload == before


class TestTheFileIsNeverTouched:
    def test_a_refused_file_stays_as_it_is(self, tmp_path: Path) -> None:
        path = tmp_path / "candidate.bdstyler"
        text = (DATA / "with_popup.bdstyler").read_text(encoding="utf-8")
        path.write_text(text, encoding="utf-8")
        with pytest.raises(ProjectFormatError):
            load_project(path)
        assert path.read_text(encoding="utf-8") == text
        assert [p.name for p in tmp_path.iterdir()] == ["candidate.bdstyler"]

    def test_a_file_of_the_candidate_that_opens_is_not_rewritten_by_the_opening(
        self, tmp_path: Path
    ) -> None:
        path = written(envelope("without_popup.bdstyler"), tmp_path / "candidate.bdstyler")
        before = path.read_bytes()
        load_project(path)
        assert path.read_bytes() == before
