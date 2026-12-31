"""A button that resumes the video left for the menus, in the editor of the phone."""

from __future__ import annotations

from types import ModuleType

from bdstyler.models import ActionKind, Project

from .test_android_editor import editor, element_of

__all__ = ["editor"]  # fixture of test_android_editor, used here


def test_a_button_resumes(editor: ModuleType, sample_project: Project) -> None:
    session = editor.Editor(sample_project)
    menu_id = sample_project.menus[0].id
    where = {"menu_id": menu_id, "element_id": "btn-play"}
    session.apply("set_actions", {**where, "actions": [{"kind": "resume"}]})
    (action,) = element_of(session, menu_id, "btn-play")["actions"]
    assert action["kind"] == "resume"
    button = sample_project.menus[0].get_button("btn-play")
    assert button is not None and [each.kind for each in button.actions] == [ActionKind.RESUME]
    names = {each["key"]: each["name"] for each in editor.choices()["action_kinds"]}
    assert names["resume"] == "Reprendre la lecture"
    session.undo()
    assert element_of(session, menu_id, "btn-play")["actions"][0]["kind"] != "resume"
