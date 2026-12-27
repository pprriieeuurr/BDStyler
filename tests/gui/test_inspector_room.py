"""The room of the inspector: at its narrowest width, its forms neither scroll sideways nor cut
their boxes, in any language.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
import shiboken6
from PySide6.QtWidgets import QApplication, QCheckBox

from bdstyler import i18n
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.properties_panel import PropertiesPanel

#: A height at which a form is longer than the panel: its vertical scroll bar takes some width.
_HEIGHT = 500

MakeProperties = Callable[[str], PropertiesPanel]


@pytest.fixture
def narrow_form(doc: ProjectDocument, qapp: QApplication) -> Iterator[MakeProperties]:
    """``narrow_form(element_id)``: the properties of that element of the main menu, or of the
    menu for "", at the narrowest width of the panel.
    """
    made: list[PropertiesPanel] = []

    def build(element_id: str) -> PropertiesPanel:
        panel = PropertiesPanel()
        panel.set_context(doc, doc.project.menus[0].id, [element_id] if element_id else [])
        panel.resize(panel.minimumWidth(), _HEIGHT)
        panel.show()
        qapp.processEvents()
        made.append(panel)
        return panel

    yield build
    for panel in made:
        panel.hide()
        shiboken6.delete(panel)


@pytest.mark.parametrize("language_name", i18n.available_languages())
@pytest.mark.parametrize("element_id", ["", "btn-play", "titre", "bandeau", "logo"])
def test_no_form_scrolls_sideways_nor_cuts_its_boxes(
    narrow_form: MakeProperties,
    language: None,
    language_name: str,
    element_id: str,
    qapp: QApplication,
) -> None:
    assert i18n.install(language_name) == language_name
    panel = narrow_form(element_id)
    for tab in ("properties", "style", "navigation"):
        panel.set_tab(tab)
        qapp.processEvents()
        assert panel.horizontalScrollBar().maximum() == 0, tab
        for box in panel.findChildren(QCheckBox):
            if box.isVisible():
                assert box.width() >= box.sizeHint().width(), (tab, box.text())
