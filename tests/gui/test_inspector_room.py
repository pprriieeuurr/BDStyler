"""The room of the inspector: at its narrowest width, its forms neither scroll sideways nor cut
their boxes, and at its default width the default of the thumbnail's source reads whole, in any
language.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
import shiboken6
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QSpinBox,
    QStyle,
    QStyleOptionComboBox,
)

from bdstyler import i18n
from bdstyler.core import media_import
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.properties_panel import PropertiesPanel, ValueCombo, _hold_its_texts
from bdstyler.i18n import tr
from bdstyler.models import (
    Background,
    BackgroundKind,
    FitMode,
    Project,
    Rect,
    ShapeKind,
    TextAlign,
    TextElement,
    Title,
)

from .test_title_panel import film_media

#: A height at which a form is longer than the panel: its vertical scroll bar takes some width.
_HEIGHT = 500

MakeProperties = Callable[..., PropertiesPanel]


@pytest.fixture
def narrow_form(doc: ProjectDocument, qapp: QApplication) -> Iterator[MakeProperties]:
    """``narrow_form(*element_ids)``: the properties of those elements of the main menu, or of the
    menu for "", at the narrowest width of the panel.
    """
    made: list[PropertiesPanel] = []

    def build(*element_ids: str) -> PropertiesPanel:
        menu = doc.project.menus[0]
        # by its id, or by the name that the sample gives its shape, its text and its image
        chosen = [
            next(element.id for element in menu.elements if each in (element.id, element.name))
            for each in element_ids
            if each
        ]
        panel = PropertiesPanel()
        panel.set_context(doc, menu.id, chosen)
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


@pytest.mark.parametrize("language_name", i18n.available_languages())
@pytest.mark.parametrize("state", ["several", "text apart"])
def test_the_forms_of_a_selection_and_of_a_text_apart_do_not_scroll_sideways(
    doc: ProjectDocument,
    with_a_thumbnail: Callable[[Project], Title],
    narrow_form: MakeProperties,
    language: None,
    language_name: str,
    state: str,
) -> None:
    """The spin boxes of the area of several items and of a text apart stand two to a row."""
    assert i18n.install(language_name) == language_name
    with_a_thumbnail(doc.project)
    if state == "several":
        panel = narrow_form("btn-play", "btn-scenes")
    else:
        video = doc.project.menus[0].get_button("btn-play")
        video.label_rect = Rect(0, 600, 640, 60)
        panel = narrow_form(video.id)
    assert panel.horizontalScrollBar().maximum() == 0


@pytest.mark.parametrize("language_name", i18n.available_languages())
def test_the_style_of_several_elements_fits_the_panel_at_its_narrowest(
    doc: ProjectDocument,
    narrow_form: MakeProperties,
    language: None,
    language_name: str,
    qapp: QApplication,
) -> None:
    """Every kind at once, with values that differ: their fields read "(plusieurs)"."""
    assert i18n.install(language_name) == language_name
    menu = doc.project.menus[0]
    scenes = menu.get_button("btn-scenes")
    scenes.style.shape, scenes.style.image_fit = ShapeKind.ELLIPSE, FitMode.STRETCH
    menu.elements.append(
        TextElement(id="note", rect=Rect(100, 100, 400, 80), text="Note", align=TextAlign.RIGHT)
    )
    panel = narrow_form("titre", "note", "bandeau", "logo", "btn-play", "btn-scenes")
    panel.set_tab("style")
    qapp.processEvents()
    assert panel.horizontalScrollBar().maximum() == 0
    for box in panel.findChildren(QCheckBox):
        if box.isVisible():
            assert box.width() >= box.sizeHint().width(), box.text()
    mixed = 0
    for spin in panel.findChildren(QSpinBox):
        line = spin.lineEdit()
        if spin.isVisible() and line.placeholderText():
            mixed += 1
            assert line.width() > line.fontMetrics().horizontalAdvance(line.placeholderText())
    for combo in panel.findChildren(ValueCombo):
        if combo.isVisible() and combo.currentIndex() < 0:
            mixed += 1
            option = QStyleOptionComboBox()
            combo.initStyleOption(option)
            room = combo.style().subControlRect(
                QStyle.ComplexControl.CC_ComboBox,
                option,
                QStyle.SubControl.SC_ComboBoxEditField,
                combo,
            )
            assert room.width() >= combo.fontMetrics().horizontalAdvance(combo.placeholderText())
    assert mixed >= 4  # the size, the alignment, the shape and the fit at least


@pytest.mark.parametrize("language_name", i18n.available_languages())
def test_the_default_source_of_a_thumbnail_reads_whole_at_the_default_width(
    qapp: QApplication, sample_project: Project, language: None, language_name: str
) -> None:
    assert i18n.install(language_name) == language_name
    window = MainWindow(ProjectDocument(sample_project), restore_state=False)
    window.resize(1280, 800)  # the inspector has its default width, and is longer than the window
    window.show()
    qapp.processEvents()
    view = window.current_view()
    assert view is not None
    view.scene().select_ids(["btn-play"])
    qapp.processEvents()
    panel = window._props
    assert panel.verticalScrollBar().isVisible()  # which takes its width from the list
    none = tr("(aucune — texte seul)")
    combo = next(each for each in panel.findChildren(ValueCombo) if each.currentText() == none)
    metrics = combo.fontMetrics()
    option = QStyleOptionComboBox()
    combo.initStyleOption(option)
    field = combo.style().subControlRect(
        QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxEditField, combo
    )
    # Fusion keeps one pixel of the field on each side of the text
    assert metrics.horizontalAdvance(none) <= field.width() - 2, field.width()


@pytest.mark.parametrize("language_name", i18n.available_languages())
def test_the_title_tab_does_not_scroll_sideways_in_the_narrowest_window(
    qapp: QApplication, sample_project: Project, language: None, language_name: str
) -> None:
    assert i18n.install(language_name) == language_name
    film = sample_project.titles[0]
    film.media = film_media()
    film.audio_tracks = media_import.audio_tracks_for(film.media)
    film.subtitle_tracks = media_import.subtitle_tracks_for(film.media)
    window = MainWindow(ProjectDocument(sample_project), restore_state=False)
    window.resize(window.minimumSizeHint().width(), 800)
    window.show()
    qapp.processEvents()
    window.show_title(film.id)
    window._format_pane.show_page("title")
    qapp.processEvents()
    panel = window._title_panel
    assert panel.verticalScrollBar().isVisible()  # which takes some of its width
    assert panel.horizontalScrollBar().maximum() == 0


def cut_texts(combo: QComboBox) -> list[tuple[str, int]]:
    """The entries of a list that do not fit in its field, with the room of it."""
    option = QStyleOptionComboBox()
    combo.initStyleOption(option)
    field = combo.style().subControlRect(
        QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxEditField, combo
    )
    # Fusion keeps one pixel of the field on each side of the text
    metrics, room = combo.fontMetrics(), field.width() - 2
    return [
        (combo.itemText(row), room)
        for row in range(combo.count())
        if metrics.horizontalAdvance(combo.itemText(row)) > room
    ]


def cut_choices(panel: PropertiesPanel) -> list[tuple[str, int]]:
    """The entries of the lists shown that do not fit in their field, with the room of it."""
    shown = (each for each in panel.findChildren(ValueCombo) if each.isVisible())
    return [cut for combo in shown for cut in cut_texts(combo)]


def test_a_list_held_to_its_texts_takes_the_room_that_they_take(qapp: QApplication) -> None:
    # Qt sizes a list by the ink of its texts, which can take less room than the texts do: on
    # macOS, a few pixels less, and their ends were cut. Wide spaces, which take room and have no
    # ink, make that difference on every system.
    combo = ValueCombo()
    combo.addItem("\u2003Remplir (rogner)\u2003")
    _hold_its_texts(combo)
    combo.resize(combo.minimumWidth(), combo.sizeHint().height())
    assert not cut_texts(combo)
    shiboken6.delete(combo)


@pytest.mark.parametrize("language_name", i18n.available_languages())
def test_the_lists_of_a_video_menu_read_whole_in_the_narrowest_window(
    qapp: QApplication, sample_project: Project, language: None, language_name: str
) -> None:
    assert i18n.install(language_name) == language_name
    sample_project.menus[0].background = Background(kind=BackgroundKind.VIDEO)
    window = MainWindow(ProjectDocument(sample_project), restore_state=False)
    window.resize(window.minimumSizeHint().width(), 800)
    window.show()
    qapp.processEvents()
    scene = window.current_scene()
    assert scene is not None
    scene.clearSelection()  # the panel shows the menu
    qapp.processEvents()
    panel = window._props
    assert panel.horizontalScrollBar().maximum() == 0
    assert not cut_choices(panel)


@pytest.mark.parametrize("language_name", i18n.available_languages())
@pytest.mark.parametrize("element_id", ["btn-play", "btn-scenes", "titre", "bandeau", "logo"])
def test_the_lists_of_an_element_read_whole_in_the_narrowest_panel(
    qapp: QApplication,
    narrow_form: MakeProperties,
    language: None,
    language_name: str,
    element_id: str,
) -> None:
    assert i18n.install(language_name) == language_name
    panel = narrow_form(element_id)
    cut = []
    for tab in ("properties", "style", "navigation"):
        panel.set_tab(tab)
        qapp.processEvents()
        assert panel.horizontalScrollBar().maximum() == 0, tab
        cut += [(tab, *choice) for choice in cut_choices(panel)]
    assert not cut


@pytest.mark.parametrize("language_name", i18n.available_languages())
def test_no_list_passes_the_edge_of_its_form_at_any_width(
    qapp: QApplication, narrow_form: MakeProperties, language: None, language_name: str
) -> None:
    # Qt leaves the spacing of a form out of its test for a row that goes under its name: over
    # that many pixels of widths, a list kept as wide as its texts passed the edge of the panel.
    assert i18n.install(language_name) == language_name
    panel = narrow_form("btn-play")
    passing = []
    for tab in ("properties", "style"):
        panel.set_tab(tab)
        for width in range(panel.minimumWidth(), panel.minimumWidth() + 140, 2):
            panel.resize(width, _HEIGHT)
            qapp.processEvents()
            passing += [
                (tab, width, combo.currentText())
                for combo in panel.findChildren(ValueCombo)
                if combo.isVisible() and combo.x() + combo.width() > combo.parentWidget().width()
            ]
    assert not passing
