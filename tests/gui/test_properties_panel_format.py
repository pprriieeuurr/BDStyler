"""The size of a menu in the properties panel: the one of the disc, shown and not chosen; a menu
of the other size says so, and is converted, with what it holds, by a button (one undo step).
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING

import pytest
import shiboken6
from PySide6.QtWidgets import QApplication, QComboBox

from bdstyler import i18n
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.gui.properties_panel import PropertiesPanel
from bdstyler.models import MenuResolution, Project, VideoFormat

if TYPE_CHECKING:
    from conftest import MenuSizeRow

LANGUAGES = ("fr", "en", "de", "es", "it")
MATCHING = {
    VideoFormat.HD_1080: "1920 × 1080 (celle du disque)",
    VideoFormat.HD_720: "1280 × 720 (celle du disque)",
}


@pytest.fixture
def make_panel(qapp: QApplication) -> Iterator[Callable[[ProjectDocument], PropertiesPanel]]:
    """``make_panel(doc)``: the inspector of the menu form of the main menu, wired as the windows
    wire it (it is told of the menus and of the project that change).
    """
    made: list[PropertiesPanel] = []

    def build(doc: ProjectDocument) -> PropertiesPanel:
        panel = PropertiesPanel()
        doc.menuChanged.connect(panel.on_menu_changed)
        doc.projectChanged.connect(panel.on_project_changed)
        panel.set_context(doc, doc.project.menus[0].id, [])
        panel.show()
        qapp.processEvents()
        made.append(panel)
        return panel

    yield build
    for panel in made:
        panel.hide()
        shiboken6.delete(panel)


def at_720(project: Project) -> Project:
    """``project`` as a disc of 1280 × 720 that was not told to its menus (they are still 1080)."""
    project.disc.video_format = VideoFormat.HD_720
    return project


class TestWhatTheRowSays:
    @pytest.mark.parametrize("video_format", list(VideoFormat), ids=lambda each: each.name)
    def test_a_menu_of_the_size_of_the_disc_says_so_and_nothing_else(
        self,
        make_panel: Callable[..., PropertiesPanel],
        menu_size_row: Callable[..., MenuSizeRow],
        sample_project: Project,
        video_format: VideoFormat,
    ) -> None:
        ops.set_video_format(ProjectDocument(sample_project), video_format)
        row = menu_size_row(make_panel(ProjectDocument(sample_project)))
        assert (row.size, row.flagged) == (MATCHING[video_format], False)

    def test_it_is_a_text_and_no_longer_a_list(
        self, make_panel: Callable[..., PropertiesPanel], doc: ProjectDocument
    ) -> None:
        panel = make_panel(doc)
        sizes = [
            combo for combo in panel.findChildren(QComboBox) if "×" in combo.itemText(0)
        ]  # the list "1920 × 1080 / 1280 × 720" of the versions before
        assert sizes == []

    def test_a_menu_of_the_other_size_says_both_sizes_and_offers_the_conversion(
        self,
        make_panel: Callable[..., PropertiesPanel],
        menu_size_row: Callable[..., MenuSizeRow],
        sample_project: Project,
    ) -> None:
        row = menu_size_row(make_panel(ProjectDocument(at_720(sample_project))))
        assert (row.size, row.flagged) == ("1920 × 1080", True)
        assert row.note == (
            "Ce menu fait 1920 × 1080 et le disque 1280 × 720 : il ne pourra pas être gravé "
            "tant qu'il n'est pas converti."
        )
        assert row.convert.text() == "Convertir au format du disque" and row.convert.isEnabled()
        assert "une seule étape d'annulation" in row.convert.toolTip()

    def test_a_1080_disc_says_it_the_other_way_round(
        self,
        make_panel: Callable[..., PropertiesPanel],
        menu_size_row: Callable[..., MenuSizeRow],
        sample_project: Project,
    ) -> None:
        sample_project.menus[0].resolution = MenuResolution.HD_720
        row = menu_size_row(make_panel(ProjectDocument(sample_project)))
        assert (row.size, row.flagged) == ("1280 × 720", True)
        assert "Ce menu fait 1280 × 720 et le disque 1920 × 1080" in row.note

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_texts_are_in_the_language_of_the_interface(
        self,
        make_panel: Callable[..., PropertiesPanel],
        menu_size_row: Callable[..., MenuSizeRow],
        sample_project: Project,
        language: None,
        name: str,
    ) -> None:
        assert i18n.install(name) == name
        row = menu_size_row(make_panel(ProjectDocument(at_720(sample_project))))
        assert row.convert.text() == i18n.tr("Convertir au format du disque")
        assert "1920 × 1080" in row.note and "1280 × 720" in row.note
        if name != "fr":  # translated, not left in French
            assert row.convert.text() != "Convertir au format du disque"
            assert not row.note.startswith("Ce menu fait")


class TestTheConversion:
    def test_the_button_converts_the_menu_in_one_step_and_the_panel_follows(
        self,
        make_panel: Callable[..., PropertiesPanel],
        menu_size_row: Callable[..., MenuSizeRow],
        sample_project: Project,
    ) -> None:
        doc = ProjectDocument(at_720(sample_project))
        panel, menu = make_panel(doc), doc.project.menus[0]
        before = copy.deepcopy(doc.project)
        menu_size_row(panel).convert.click()
        assert menu.resolution is MenuResolution.HD_720
        play = menu.get_button("btn-play")
        assert play is not None and (play.rect.width, play.rect.height) == (320, 60)
        assert doc.project.menus[1].resolution is MenuResolution.HD_1080  # the others: not asked
        assert doc.undo_stack.count() == 1  # a dozen fields moved
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == (MATCHING[VideoFormat.HD_720], False)
        assert doc.undo_stack.undoText() == "Convertir au format du disque"

        doc.undo_stack.undo()
        assert doc.project == before
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == ("1920 × 1080", True)
        doc.undo_stack.redo()
        assert menu.resolution is MenuResolution.HD_720
        assert menu_size_row(panel).flagged is False

    def test_the_other_menus_keep_their_own_note_until_they_are_converted(
        self,
        make_panel: Callable[..., PropertiesPanel],
        menu_size_row: Callable[..., MenuSizeRow],
        sample_project: Project,
    ) -> None:
        doc = ProjectDocument(at_720(sample_project))
        panel = make_panel(doc)
        panel.set_context(doc, doc.project.menus[1].id, [])
        menu_size_row(panel).convert.click()
        assert [menu.resolution for menu in doc.project.menus] == [
            MenuResolution.HD_1080,
            MenuResolution.HD_720,
        ]
        panel.set_context(doc, doc.project.menus[0].id, [])
        assert menu_size_row(panel).flagged

    def test_changing_the_format_of_the_disc_updates_the_panel_without_rebuilding_it(
        self,
        make_panel: Callable[..., PropertiesPanel],
        menu_size_row: Callable[..., MenuSizeRow],
        sample_project: Project,
    ) -> None:
        doc = ProjectDocument(sample_project)
        panel = make_panel(doc)
        assert menu_size_row(panel).size == MATCHING[VideoFormat.HD_1080]
        ops.set_video_format(doc, VideoFormat.HD_720)  # the menu goes with the disc: one step
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == (MATCHING[VideoFormat.HD_720], False)
        doc.undo_stack.undo()
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == (MATCHING[VideoFormat.HD_1080], False)

    def test_only_the_disc_changing_leaves_the_menu_flagged(
        self,
        make_panel: Callable[..., PropertiesPanel],
        menu_size_row: Callable[..., MenuSizeRow],
        sample_project: Project,
    ) -> None:
        doc = ProjectDocument(sample_project)
        panel = make_panel(doc)
        doc.apply_project_field("disc.video_format", VideoFormat.HD_720)  # not through the dialog
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == ("1920 × 1080", True)
        assert "le disque 1280 × 720" in row.note


class TestTheMinimumWidth:
    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_note_and_the_button_fit_the_narrowest_panel(
        self,
        make_panel: Callable[..., PropertiesPanel],
        menu_size_row: Callable[..., MenuSizeRow],
        sample_project: Project,
        language: None,
        name: str,
    ) -> None:
        i18n.install(name)
        panel = make_panel(ProjectDocument(at_720(sample_project)))
        panel.resize(panel.minimumWidth(), 700)
        QApplication.processEvents()
        row = menu_size_row(panel)
        assert row.flagged
        viewport = panel.viewport().width()
        assert viewport > 0 and row.convert.geometry().right() <= viewport
        assert row.convert.width() >= row.convert.sizeHint().width()  # not squeezed
        assert row.label.width() <= viewport
        assert row.label.heightForWidth(row.label.width()) <= row.label.height()  # all shown


@pytest.mark.parametrize("window_class", [MainWindow, ModernWindow], ids=lambda c: c.__name__)
class TestInTheWindows:
    def test_the_button_of_the_panel_of_the_window_converts_the_menu(
        self,
        qapp: QApplication,
        sample_project: Project,
        menu_size_row: Callable[..., MenuSizeRow],
        window_class: type[MainWindow],
    ) -> None:
        at_720(sample_project)
        window = window_class(ProjectDocument(sample_project), restore_state=False)
        window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        window.resize(1400, 850)
        window.show()
        qapp.processEvents()
        scene = window.current_scene()
        assert scene is not None
        scene.clearSelection()
        qapp.processEvents()
        panel, stack = window._props, window.document.undo_stack
        row = menu_size_row(panel)
        assert (row.size, row.flagged) == ("1920 × 1080", True)
        row.convert.click()
        assert stack.count() == 1 and sample_project.menus[0].resolution is MenuResolution.HD_720
        assert scene.sceneRect().width() == 1280  # the canvas follows
        assert menu_size_row(panel).flagged is False
        window.act_undo.trigger()
        assert scene.sceneRect().width() == 1920 and menu_size_row(panel).flagged
