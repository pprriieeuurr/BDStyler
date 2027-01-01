"""The templates of the user in the editor of the Android application
(``bdstyler_android.user_templates``): made from a project, imported, shared, renamed and
deleted, their files in the storage of the application and the copies of their pictures and
musics in the media folder of the phone.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.core.user_templates import TemplateStore

from .test_android_bridge import run_android
from .test_android_editor_kotlin import block, function, sources, squeezed

ANDROID_PYTHON = Path(__file__).resolve().parents[1] / "android" / "app" / "src" / "main" / "python"


@pytest.fixture
def bridge(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.syspath_prepend(str(ANDROID_PYTHON))
    from bdstyler_android import bridge

    monkeypatch.setattr(bridge, "_files_dir", tmp_path / "files")
    monkeypatch.setattr(bridge, "_media_dirs", (tmp_path / "Media", tmp_path / "own"))
    monkeypatch.setattr(bridge, "_editor", None)
    monkeypatch.setattr(bridge, "_pictures", None)
    yield bridge


def answer(text: str) -> Any:
    return json.loads(text)


def own_templates(bridge: ModuleType) -> list[dict[str, Any]]:
    return [each for each in answer(bridge.editor_choices())["templates"] if each["user"]]


def project_with_picture(bridge: ModuleType, folder: Path, name: str = "Vacances") -> Path:
    """A project from the "movie" template, with a picture on its main menu, open."""
    picture = folder / "fond.png"
    picture.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(32))
    bridge.editor_new("movie", "")
    state = answer(bridge.editor_state())["state"]
    menu = state["menus"][0]["id"]
    for operation, values in (
        ("add_element", {"menu_id": menu, "kind": "image", "path": str(picture)}),
        ("set_name", {"name": name}),
    ):
        response = answer(bridge.editor_edit(operation, json.dumps(values), ""))
        assert response["error"] is None, response["error"]
    return picture


def pictures_of(state: dict[str, Any]) -> list[str]:
    return [
        element["path"]
        for menu in state["menus"]
        for element in menu["elements"]
        if element["kind"] == "image"
    ]


def test_a_project_saved_as_a_template_starts_new_projects(
    bridge: ModuleType, tmp_path: Path
) -> None:
    picture = project_with_picture(bridge, tmp_path)
    assert answer(bridge.editor_template_name()) == {"name": "Vacances"}

    saved = answer(bridge.editor_save_template("Mes vacances", "La mer", False))

    assert saved == {"exists": False, "name": "Mes vacances", "error": None}
    [template] = own_templates(bridge)
    assert (template["name"], template["description"]) == ("Mes vacances", "La mer")
    assert template["key"].startswith("user:")
    assert template["file_name"] == "Mes vacances.bdtemplate"
    assert template["variants"] == []
    # the private storage holds the template, not the media folder of the phone
    assert list((tmp_path / "files" / "user-templates" / "templates").glob("*.bdtemplate"))
    assert not (tmp_path / "Media").exists()

    made = answer(bridge.editor_new(template["key"], ""))

    assert made["error"] is None, made["error"]
    state = made["state"]
    assert state["name"] == "Nouveau projet"
    [copy] = pictures_of(state)
    assert Path(copy).parent.parent == tmp_path / "Media" / "Templates"
    assert Path(copy).read_bytes() == picture.read_bytes()
    assert answer(bridge.editor_template_name()) == {"name": ""}
    # the slot of the film is empty: the video is not part of a template
    [film] = state["titles"]
    assert (film["path"], film["missing"]) == (None, False)


def test_a_name_taken_asks_before_replacing(bridge: ModuleType, tmp_path: Path) -> None:
    project_with_picture(bridge, tmp_path)
    answer(bridge.editor_save_template("Fête", "1", False))

    asked = answer(bridge.editor_save_template("  fête ", "2", False))

    assert asked == {"exists": True, "name": "Fête", "error": None}
    assert [each["description"] for each in own_templates(bridge)] == ["1"]
    replaced = answer(bridge.editor_save_template("fête", "2", True))
    assert replaced == {"exists": False, "name": "fête", "error": None}
    assert [(each["name"], each["description"]) for each in own_templates(bridge)] == [
        ("fête", "2")
    ]


def test_a_project_that_names_a_missing_file_makes_no_template(
    bridge: ModuleType, tmp_path: Path
) -> None:
    picture = project_with_picture(bridge, tmp_path)
    picture.unlink()

    saved = answer(bridge.editor_save_template("Perdu", "", False))

    assert not saved["exists"] and "fond.png" in saved["error"]
    assert own_templates(bridge) == []


def test_a_template_exported_is_imported_again(bridge: ModuleType, tmp_path: Path) -> None:
    project_with_picture(bridge, tmp_path)
    answer(bridge.editor_save_template("Partage", "", False))
    [template] = own_templates(bridge)
    shared = tmp_path / "cache" / "export.bdtemplate"
    shared.parent.mkdir()

    exported = answer(bridge.editor_export_template(template["key"], str(shared)))

    assert exported == {"name": "Partage", "error": None}
    assert answer(bridge.editor_import_template(str(shared))) == {
        "name": "Partage",
        "new": False,
        "error": None,
    }
    assert answer(bridge.editor_delete_template(template["key"])) == {
        "name": "Partage",
        "error": None,
    }
    assert own_templates(bridge) == []
    assert answer(bridge.editor_import_template(str(shared))) == {
        "name": "Partage",
        "new": True,
        "error": None,
    }
    [imported] = own_templates(bridge)
    # an import copies the pictures into the media folder of the phone
    assert list((tmp_path / "Media" / "Templates").iterdir())
    assert answer(bridge.editor_new(imported["key"], ""))["error"] is None


def test_a_file_that_is_no_template_is_not_imported(bridge: ModuleType, tmp_path: Path) -> None:
    source = tmp_path / "rien.bdtemplate"
    source.write_text("nothing", encoding="utf-8")

    imported = answer(bridge.editor_import_template(str(source)))

    assert (imported["name"], imported["new"]) == ("", False)
    assert imported["error"]
    assert own_templates(bridge) == []


def test_renaming_and_deleting_templates(bridge: ModuleType, tmp_path: Path) -> None:
    project_with_picture(bridge, tmp_path)
    answer(bridge.editor_save_template("Un", "", False))
    answer(bridge.editor_save_template("Deux", "", False))
    first, second = sorted(own_templates(bridge), key=lambda each: each["name"] != "Un")

    taken = answer(bridge.editor_rename_template(second["key"], "UN", ""))

    assert taken["error"] == "Un autre modèle porte déjà ce nom."
    renamed = answer(bridge.editor_rename_template(second["key"], "Trois", "Le 3"))
    assert renamed == {"name": "Trois", "error": None}
    assert [(each["name"], each["description"]) for each in own_templates(bridge)] == [
        ("Trois", "Le 3"),
        ("Un", ""),
    ]
    answer(bridge.editor_delete_template(first["key"]))
    for response in (
        answer(bridge.editor_delete_template(first["key"])),
        answer(bridge.editor_rename_template(first["key"], "Quatre", "")),
        answer(bridge.editor_export_template(first["key"], str(tmp_path / "x.bdtemplate"))),
    ):
        assert response["error"] == "Ce modèle n'existe plus."
    gone = answer(bridge.editor_new(first["key"], ""))
    assert (gone["state"], gone["error"]) == (None, "Ce modèle n'existe plus.")


def test_without_the_media_folder_of_the_phone_the_copies_go_to_that_of_the_application(
    bridge: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    blocked = tmp_path / "blocked"
    blocked.write_bytes(b"")  # a file where the folder should be: it cannot be made
    monkeypatch.setattr(bridge, "_media_dirs", (blocked / "Media", tmp_path / "own"))
    project_with_picture(bridge, tmp_path)
    answer(bridge.editor_save_template("Privé", "", False))
    [template] = own_templates(bridge)

    state = answer(bridge.editor_new(template["key"], ""))["state"]

    [copy] = pictures_of(state)
    assert Path(copy).parent.parent == tmp_path / "own" / "Templates"


def test_the_copies_of_a_store_may_be_apart(tmp_path: Path) -> None:
    apart = TemplateStore(tmp_path / "store", files=tmp_path / "copies")
    assert apart.is_copy(tmp_path / "copies" / "image.png")
    assert not apart.is_copy(tmp_path / "store" / "template-files" / "image.png")
    own = TemplateStore(tmp_path / "store")
    assert own.is_copy(tmp_path / "store" / "template-files" / "image.png")


def test_the_dialog_that_renames_a_template_stays_until_the_core_has_renamed_it() -> None:
    """A name that another template has is refused (above): the dialog, closed by the core's yes
    alone, keeps what was typed below the error, to be corrected.
    """
    text = dict(sources())
    renaming = squeezed(block(text["Editor.kt"], "fun renameTemplate("))
    succeeded = "if (succeeded(response, R.string.template_not_renamed))"
    assert f"{succeeded} viewModelScope.launch {{ renamed() }}" in renaming
    dialog = squeezed(function(text["Templates.kt"], "RenameTemplateDialog"))
    assert "onClick = { model.renameTemplate(template.key, name, description, done) }" in dialog
    assert "done()" not in dialog  # the button does not close it by itself


def test_a_failed_export_leaves_no_file_at_the_place_chosen() -> None:
    """The picker of Android makes the file before anything is written: a template that cannot be
    exported, or a write that stops, removes it. A file that has content and that nothing has
    written to, one that the user chose to replace, is kept.
    """
    text = dict(sources())
    exporting = squeezed(block(text["Editor.kt"], "fun exportTemplate("))
    assert "files.write(copy, uri) { begun = true } done = true" in exporting
    assert "} finally { copy.delete() if (!done) files.discard(uri, begun) }" in exporting
    writing = squeezed(text["EditorFiles.kt"])
    # told once the file is emptied, before it is written
    assert "target.use { output -> begun() source.inputStream()" in writing
    discarding = squeezed(block(text["EditorFiles.kt"], "fun discard("))
    assert (
        "if (begun || describe(uri).second == 0L) "
        "{ DocumentsContract.deleteDocument(context.contentResolver, uri) }"
    ) in discarding


def test_the_templates_need_no_qt(tmp_path: Path) -> None:
    said = run_android(
        "import json, sys\n"
        "from pathlib import Path\n"
        "from bdstyler_android import bridge\n"
        "bridge._files_dir = Path(sys.argv[1]) / 'files'\n"
        "bridge._media_dirs = (Path(sys.argv[1]) / 'Media',)\n"
        "bridge.editor_new('movie', '')\n"
        "print(bridge.editor_save_template('Sans Qt', '', False))\n"
        "key = [t for t in json.loads(bridge.editor_choices())['templates'] if t['user']][0]\n"
        "print(json.loads(bridge.editor_new(key['key'], ''))['error'])\n",
        str(tmp_path),
    )
    saved, error = said.splitlines()
    assert json.loads(saved)["error"] is None and error == "None"
