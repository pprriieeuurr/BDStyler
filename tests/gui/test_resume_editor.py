"""A button that resumes the video left for the menus, in the desktop editor: offered to the buttons
of the menus of the disc, not to those of the pop-up menus, and said to be experimental.
"""

from __future__ import annotations

import pytest
import shiboken6
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.gui.descriptions import describe_action
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.properties_panel import ActionsEditor, PropertiesPanel
from bdstyler.models import Action, ActionKind, Project


def resume() -> Action:
    return Action(kind=ActionKind.RESUME)


def offered(editor: ActionsEditor) -> list[ActionKind]:
    return [editor._kind.value_at(index) for index in range(editor._kind.count())]


def test_a_button_of_a_menu_may_resume(qapp: QApplication, sample_project: Project) -> None:
    editor = ActionsEditor()
    editor.set_data([Action()], sample_project)
    emitted: list[list[Action]] = []
    editor.changed.connect(emitted.append)
    assert ActionKind.RESUME in offered(editor)
    assert editor._resumes.isHidden()
    index = offered(editor).index(ActionKind.RESUME)
    editor._kind.activated.emit(index)
    assert emitted == [[resume()]]
    assert not editor._resumes.isHidden() and "platine" in editor._resumes.text()
    assert editor._target.isHidden() and editor._number.isHidden()
    assert editor._list.item(0).text() == "Reprendre la lecture"


def test_a_button_of_a_pop_up_menu_is_not_offered_it(
    qapp: QApplication, sample_project: Project
) -> None:
    film = sample_project.titles[0]
    editor = ActionsEditor()
    editor.set_data([Action()], sample_project, film)
    assert ActionKind.RESUME not in offered(editor)
    # one that a file holds shows all the same
    editor.set_data([resume()], sample_project, film)
    assert editor._kind.value_at(editor._kind.currentIndex()) is ActionKind.RESUME
    editor.set_data([Action()], sample_project)
    assert ActionKind.RESUME in offered(editor)


def test_it_is_described(sample_project: Project) -> None:
    assert describe_action(sample_project, resume()) == "Reprendre la lecture"


@pytest.mark.parametrize("language_name", i18n.available_languages())
def test_the_narrowest_panel_does_not_scroll_sideways(
    qapp: QApplication, sample_project: Project, language: None, language_name: str
) -> None:
    assert i18n.install(language_name) == language_name
    button = sample_project.menus[0].get_button("btn-play")
    assert button is not None
    button.actions = [resume()]
    panel = PropertiesPanel()
    panel.set_context(ProjectDocument(sample_project), sample_project.menus[0].id, [button.id])
    panel.resize(panel.minimumWidth(), 500)
    panel.show()
    qapp.processEvents()
    try:
        assert panel.horizontalScrollBar().maximum() == 0
    finally:
        panel.hide()
        shiboken6.delete(panel)
