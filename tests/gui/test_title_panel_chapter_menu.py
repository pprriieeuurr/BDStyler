"""The button of the chapter menu in the "Title" panel (issue 16, since 2.2.0): where it is, what
it says, when it can be used and why not, what it asks for, and that it fits at the narrowest
width of the panel in every language. The window, the right click and the command that offer the
same thing: ``tests/gui/test_chapter_menu_window.py``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QGroupBox

from bdstyler import i18n
from bdstyler.core.chapter_menu_update import apply_update, plan_update
from bdstyler.gui import operations as ops
from bdstyler.gui.chapter_menu_ops import generate_chapter_menu
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.i18n import tr
from bdstyler.models import Title

from ..core.chapter_menus_support import narrow, pages_for

MakePanel = Callable[..., TitlePanel]
GENERATE, UPDATE = "Générer le menu de chapitres…", "Mettre à jour le menu de chapitres"


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    """The film of the sample project: a video, two chapters, and a main menu to go back to."""
    return doc.project.titles[0]


@pytest.fixture
def panel(make_panel: MakePanel, doc: ProjectDocument) -> TitlePanel:
    """The panel of the film, wired to the changes of the project as the window wires it."""
    widget = make_panel()
    doc.projectChanged.connect(widget.on_project_changed)
    doc.menuAdded.connect(widget.on_project_changed)
    doc.menuRemoved.connect(widget.on_project_changed)
    for signal in (doc.menuChanged, doc.elementAdded, doc.elementRemoved, doc.elementChanged):
        signal.connect(widget.on_menu_edited)
    return widget


def make_pages(doc: ProjectDocument, film: Title) -> None:
    """The pages of the film, in the project."""
    pages_for(doc.project, film)
    doc.projectChanged.emit()


class TestTheButton:
    def test_it_is_in_the_chapters_section_under_the_editor_of_the_chapters(
        self, panel: TitlePanel
    ) -> None:
        button = panel.chapter_menu_button
        assert isinstance(button.parentWidget(), QGroupBox)
        assert button.parentWidget() is panel.chapters_box
        assert panel.chapters.parentWidget() is panel.chapters_box
        top = QPoint(0, 0)
        assert button.mapTo(panel.chapters_box, top).y() >= (
            panel.chapters.mapTo(panel.chapters_box, top).y() + panel.chapters.height()
        )

    def test_it_offers_to_generate_the_menu_of_a_title_that_has_none(
        self, panel: TitlePanel
    ) -> None:
        button = panel.chapter_menu_button
        assert button.text() == GENERATE and button.isEnabled()
        assert "un bouton par chapitre" in button.toolTip()

    def test_it_offers_to_update_the_menu_of_a_title_that_has_one(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        make_pages(doc, film)
        button = panel.chapter_menu_button
        assert button.text() == UPDATE and button.isEnabled()
        assert "ajoute ou retire des pages" in button.toolTip()
        assert "ont changé" not in button.toolTip()

    def test_it_follows_the_pages_that_undo_takes_away(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        generate_chapter_menu(doc, film.id, measure=narrow)
        assert panel.chapter_menu_button.text() == UPDATE
        doc.undo_stack.undo()
        assert panel.chapter_menu_button.text() == GENERATE
        doc.undo_stack.redo()
        assert panel.chapter_menu_button.text() == UPDATE

    def test_it_says_when_the_chapters_are_not_those_of_the_pages(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        make_pages(doc, film)
        button = panel.chapter_menu_button
        ops.add_chapter(doc, film.id, 1_200_000)
        assert button.text() == UPDATE
        assert button.toolTip().startswith("Les chapitres ont changé depuis la création")
        apply_update(doc.project, plan_update(doc.project, film.id, measure=narrow))
        doc.menuChanged.emit(doc.project.menus[-1].id)  # the pages as they are now
        assert "ont changé" not in button.toolTip()

    def test_clicking_it_asks_for_the_menu_of_the_title_shown(
        self, panel: TitlePanel, film: Title, qapp: QApplication
    ) -> None:
        asked: list[str] = []
        panel.chapterMenuRequested.connect(asked.append)
        panel.chapter_menu_button.click()
        assert asked == [film.id]


class TestWhenItCannotBeUsed:
    def disabled(self, panel: TitlePanel) -> str:
        button = panel.chapter_menu_button
        assert not button.isEnabled()
        asked: list[str] = []
        panel.chapterMenuRequested.connect(asked.append)
        button.click()
        assert asked == []  # a disabled button asks for nothing
        return button.toolTip()

    def test_a_slot_that_waits_for_its_video(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        film.source_path = None
        panel.refresh()
        assert panel.chapter_menu_button.text() == GENERATE
        assert "n'a pas encore de vidéo" in self.disabled(panel)

    def test_a_title_with_a_single_chapter(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.delete_chapters(doc, film.id, [1])
        assert "au moins deux chapitres" in self.disabled(panel)
        doc.undo_stack.undo()
        assert panel.chapter_menu_button.isEnabled()

    def test_a_project_without_any_menu(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        for menu in list(doc.project.menus):
            ops.delete_menu(doc, menu.id)
        assert "aucun menu" in self.disabled(panel)
        doc.undo_stack.undo()
        doc.undo_stack.undo()
        assert panel.chapter_menu_button.isEnabled()

    def test_a_single_menu_is_enough(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.delete_menu(doc, doc.project.menus[1].id)
        assert len(doc.project.menus) == 1
        assert panel.chapter_menu_button.isEnabled()

    def test_pages_whose_title_lost_chapters_cannot_be_updated(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        make_pages(doc, film)
        ops.delete_chapters(doc, film.id, [1])
        assert panel.chapter_menu_button.text() == UPDATE
        assert "au moins deux chapitres" in self.disabled(panel)

    def test_a_title_with_a_chapter_added_is_enabled_again(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title
    ) -> None:
        ops.delete_chapters(doc, film.id, [1])
        assert not panel.chapter_menu_button.isEnabled()
        ops.add_chapter(doc, film.id, 900_000)
        assert panel.chapter_menu_button.isEnabled()
        assert max(chapter.time_ms for chapter in film.chapters) == 900_000


class TestTheNarrowestPanel:
    @pytest.fixture
    def shown(
        self, qapp: QApplication, doc: ProjectDocument
    ) -> Iterator[Callable[..., TitlePanel]]:
        made: list[TitlePanel] = []

        def show(title: Title, *, button: bool = True) -> TitlePanel:
            widget = TitlePanel()
            made.append(widget)
            widget.set_context(doc, title.id)
            widget.chapter_menu_button.setVisible(button)
            widget.resize(widget.minimumWidth(), 1200)
            widget.show()
            qapp.processEvents()
            return widget

        yield show
        for widget in made:
            widget.close()

    @pytest.mark.parametrize("name", i18n.available_languages())
    @pytest.mark.parametrize("pages", [False, True], ids=["to generate", "to update"])
    @pytest.mark.usefixtures("wider_font", "language")
    def test_the_text_is_whole_and_the_panel_does_not_scroll_sideways_for_it(
        self,
        shown: Callable[..., TitlePanel],
        doc: ProjectDocument,
        film: Title,
        name: str,
        pages: bool,
    ) -> None:
        i18n.install(name)
        if pages:
            pages_for(doc.project, film)
        without = shown(film, button=False)
        panel = shown(film)
        button = panel.chapter_menu_button
        assert panel.width() == panel.minimumWidth() == 310
        assert button.text() == tr(UPDATE if pages else GENERATE)
        assert button.isVisibleTo(panel)
        assert button.width() >= button.sizeHint().width()  # the whole text, not an ellipsis
        assert button.width() >= button.minimumSizeHint().width()
        assert panel.horizontalScrollBar().maximum() == without.horizontalScrollBar().maximum()
        assert (
            panel.widget().minimumSizeHint().width() == without.widget().minimumSizeHint().width()
        )
