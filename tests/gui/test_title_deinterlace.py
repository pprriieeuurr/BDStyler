"""The deinterlacing of a title in the "Title" panel: its list, its undo, its words in the five
languages, the width it asks of the panel, and the two windows that hold the panel.

The model, the plan and the encoding behind the choice are tested where they are
(``tests/bdmv``); the picture of the chapter editor that follows it: ``test_chapter_preview.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QVBoxLayout,
)

from bdstyler import i18n
from bdstyler.core.settings import SettingsStore
from bdstyler.core.video_choices import DEINTERLACE_OPTIONS, deinterlace_option
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.i18n import tr
from bdstyler.models import Deinterlace, Project, Title

LANGUAGES = ("fr", "en", "de", "es", "it")
MakePanel = Callable[..., TitlePanel]
Choose = Callable[[TitlePanel, Deinterlace], None]


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    return doc.project.titles[0]


def texts(combo: QComboBox) -> list[str]:
    return [combo.itemText(index) for index in range(combo.count())]


# --------------------------------------------------------------------------- #
# The list
# --------------------------------------------------------------------------- #
class TestTheList:
    def test_it_offers_the_choices_of_the_table_in_order(self, make_panel: MakePanel) -> None:
        combo = make_panel().deinterlace_combo
        assert [combo.value_at(index) for index in range(combo.count())] == list(Deinterlace)
        assert texts(combo) == [option.name for option in DEINTERLACE_OPTIONS]
        assert texts(combo) == [
            "Automatique (selon l'analyse)",
            "Ne pas désentrelacer",
            "Toujours désentrelacer",
            "Garder les trames (expérimental)",
        ]

    def test_it_is_under_the_video_list_in_the_group_of_the_playback(
        self, make_panel: MakePanel
    ) -> None:
        panel = make_panel()
        combo, video = panel.deinterlace_combo, panel.encoding_combo
        assert combo.parentWidget() is video.parentWidget()
        assert combo.mapTo(panel, combo.rect().topLeft()).y() > (
            video.mapTo(panel, video.rect().bottomLeft()).y()
        )

    @pytest.mark.parametrize("choice", list(Deinterlace))
    def test_it_shows_the_choice_of_the_title(
        self, make_panel: MakePanel, film: Title, choice: Deinterlace
    ) -> None:
        film.deinterlace = choice
        combo = make_panel().deinterlace_combo
        assert combo.value_at(combo.currentIndex()) is choice
        assert combo.currentText() == deinterlace_option(choice).name

    def test_a_new_title_is_automatic(self, make_panel: MakePanel) -> None:
        combo = make_panel().deinterlace_combo
        assert combo.value_at(combo.currentIndex()) is Deinterlace.AUTO

    def test_each_entry_and_the_closed_list_say_what_the_choice_does(
        self, make_panel: MakePanel, choose_deinterlace: Choose
    ) -> None:
        panel = make_panel()
        combo = panel.deinterlace_combo
        for index, option in enumerate(DEINTERLACE_OPTIONS):
            assert combo.itemData(index, Qt.ItemDataRole.ToolTipRole) == option.tooltip
            assert option.tooltip
        for option in DEINTERLACE_OPTIONS:
            choose_deinterlace(panel, option.value)
            assert combo.toolTip() == option.tooltip  # as the list of the quality of the dialog

    def test_the_other_title_of_the_project_shows_its_own_choice(
        self, make_panel: MakePanel, doc: ProjectDocument
    ) -> None:
        first, other = doc.project.titles[:2]
        other.deinterlace = Deinterlace.ON
        panel = make_panel(first)
        assert panel.deinterlace_combo.value_at(panel.deinterlace_combo.currentIndex()) is (
            Deinterlace.AUTO
        )
        panel.set_context(doc, other.id)
        assert panel.deinterlace_combo.value_at(panel.deinterlace_combo.currentIndex()) is (
            Deinterlace.ON
        )
        panel.set_context(doc, first.id)
        assert panel.deinterlace_combo.value_at(panel.deinterlace_combo.currentIndex()) is (
            Deinterlace.AUTO
        )


# --------------------------------------------------------------------------- #
# The change: one undo step, nothing else touched
# --------------------------------------------------------------------------- #
class TestChange:
    def test_a_choice_is_one_undoable_step_that_the_list_follows(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        choose_deinterlace: Choose,
    ) -> None:
        panel = make_panel()
        combo = panel.deinterlace_combo
        steps = doc.undo_stack.count()
        assert not doc.is_modified
        choose_deinterlace(panel, Deinterlace.OFF)
        assert film.deinterlace is Deinterlace.OFF
        assert doc.is_modified and doc.undo_stack.count() == steps + 1
        assert doc.undo_stack.undoText() == "Désentrelacement"
        assert isinstance(doc.undo_stack.command(steps), SetFieldCommand)
        doc.undo_stack.undo()
        assert film.deinterlace is Deinterlace.AUTO
        assert combo.value_at(combo.currentIndex()) is Deinterlace.AUTO  # the list follows
        assert combo.toolTip() == deinterlace_option(Deinterlace.AUTO).tooltip
        assert not doc.is_modified
        doc.undo_stack.redo()
        assert film.deinterlace is Deinterlace.OFF
        assert combo.value_at(combo.currentIndex()) is Deinterlace.OFF
        assert combo.toolTip() == deinterlace_option(Deinterlace.OFF).tooltip

    def test_the_experimental_choice_is_one_undoable_step_like_the_others(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        choose_deinterlace: Choose,
    ) -> None:
        panel = make_panel()
        combo = panel.deinterlace_combo
        steps = doc.undo_stack.count()
        choose_deinterlace(panel, Deinterlace.FIELDS)
        assert film.deinterlace is Deinterlace.FIELDS and doc.undo_stack.count() == steps + 1
        assert "EXPÉRIMENTAL" in combo.toolTip()  # the closed list says it too
        doc.undo_stack.undo()
        assert film.deinterlace is Deinterlace.AUTO
        doc.undo_stack.redo()
        assert combo.value_at(combo.currentIndex()) is Deinterlace.FIELDS

    def test_each_choice_is_taken_by_the_title_and_by_it_only(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        choose_deinterlace: Choose,
    ) -> None:
        other = doc.project.titles[1]
        panel = make_panel()
        for choice in (Deinterlace.ON, Deinterlace.FIELDS, Deinterlace.OFF, Deinterlace.AUTO):
            choose_deinterlace(panel, choice)
            assert film.deinterlace is choice
            assert other.deinterlace is Deinterlace.AUTO

    def test_the_choice_that_is_already_made_pushes_nothing(
        self,
        make_panel: MakePanel,
        doc: ProjectDocument,
        film: Title,
        choose_deinterlace: Choose,
    ) -> None:
        panel = make_panel()
        steps = doc.undo_stack.count()
        choose_deinterlace(panel, Deinterlace.AUTO)
        assert doc.undo_stack.count() == steps and not doc.is_modified
        choose_deinterlace(panel, Deinterlace.ON)
        choose_deinterlace(panel, Deinterlace.ON)
        assert doc.undo_stack.count() == steps + 1

    def test_a_choice_changes_neither_the_video_handling_nor_the_end(
        self,
        make_panel: MakePanel,
        film: Title,
        choose_deinterlace: Choose,
    ) -> None:
        panel = make_panel()
        before = (film.encoding, film.end_action, film.name)
        choose_deinterlace(panel, Deinterlace.ON)
        assert (film.encoding, film.end_action, film.name) == before

    def test_a_change_made_elsewhere_is_shown(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        panel = make_panel()
        film.deinterlace = Deinterlace.ON
        doc.titleChanged.emit(film.id)  # what an undo, a new analysis or the Android editor does
        combo = panel.deinterlace_combo
        assert combo.value_at(combo.currentIndex()) is Deinterlace.ON
        assert combo.toolTip() == deinterlace_option(Deinterlace.ON).tooltip


# --------------------------------------------------------------------------- #
# The words, in five languages
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", LANGUAGES)
class TestLanguages:
    def test_the_row_the_entries_and_the_undo_step_are_in_the_language(
        self,
        name: str,
        language: None,
        make_panel: MakePanel,
        doc: ProjectDocument,
        choose_deinterlace: Choose,
    ) -> None:
        assert i18n.install(name) == name
        panel = make_panel()
        combo = panel.deinterlace_combo
        group = combo.parentWidget()
        assert group is not None
        form = group.layout()
        assert isinstance(form, QFormLayout)
        label = form.labelForField(combo)
        assert isinstance(label, QLabel)
        assert label.text() == tr("Désentrelacement")
        assert texts(combo) == [option.name for option in DEINTERLACE_OPTIONS]
        assert all(combo.itemData(i, Qt.ItemDataRole.ToolTipRole) for i in range(combo.count()))
        choose_deinterlace(panel, Deinterlace.ON)
        assert doc.undo_stack.undoText() == tr("Désentrelacement")
        if name != "fr":  # nothing of the French source is left in what is shown
            assert label.text() != "Désentrelacement"
            source = [option.label for option in DEINTERLACE_OPTIONS]
            assert not set(texts(combo)) & set(source)
            assert doc.undo_stack.undoText() != "Désentrelacement"

    def test_no_name_is_wider_than_the_widest_of_the_video_list(
        self, name: str, language: None, make_panel: MakePanel
    ) -> None:
        # so that neither the width of the list nor the one of its popup is the new list's doing,
        # and a longer name than the video list's own would be seen at once
        assert i18n.install(name) == name
        panel = make_panel()
        metrics = QFontMetrics(panel.deinterlace_combo.font())

        def widest(combo: QComboBox) -> int:
            return max(metrics.horizontalAdvance(text) for text in texts(combo))

        assert widest(panel.deinterlace_combo) <= widest(panel.encoding_combo)

    def test_the_new_row_adds_nothing_to_the_width_that_the_group_asks(
        self, name: str, language: None, make_panel: MakePanel
    ) -> None:
        """The name of the row (the longest of the group in every language) stands above its
        list: the group asks what its widest list asks, as a group of those lists alone does.
        """
        assert i18n.install(name) == name
        panel = make_panel()
        box = panel.deinterlace_combo.parentWidget()
        assert isinstance(box, QGroupBox)
        reference = QGroupBox(box.title())
        layout = QVBoxLayout(reference)
        for combo in (panel.end_combo, panel.encoding_combo):
            stand_in = QComboBox()
            stand_in.addItems(texts(combo))
            layout.addWidget(stand_in)
        assert box.minimumSizeHint().width() <= reference.minimumSizeHint().width()


# --------------------------------------------------------------------------- #
# The two windows
# --------------------------------------------------------------------------- #
@pytest.fixture(params=["legacy", "modern"])
def window(
    request: pytest.FixtureRequest, qapp: QApplication, sample_project: Project, tmp_path: Path
) -> MainWindow:
    """The legacy window, then the modern one (which inherits the panel), shown on the sample."""
    document = ProjectDocument(sample_project)
    if request.param == "legacy":
        win: MainWindow = MainWindow(document, restore_state=False)
    else:
        store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
        win = ModernWindow(document, restore_state=False, settings=store)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.resize(1400, 850)
    win.show()
    qapp.processEvents()
    return win


class TestWindows:
    def test_a_title_shown_in_the_window_has_the_list_and_a_choice_reaches_the_project(
        self, window: MainWindow, choose_deinterlace: Choose
    ) -> None:
        film = window.document.project.titles[0]
        window.show_title(film.id)
        panel = window._title_panel
        assert panel.title_id == film.id
        assert texts(panel.deinterlace_combo) == [option.name for option in DEINTERLACE_OPTIONS]
        choose_deinterlace(panel, Deinterlace.OFF)
        assert film.deinterlace is Deinterlace.OFF
        assert window.document.is_modified
        assert window.document.undo_stack.undoText() == "Désentrelacement"

    def test_the_choice_is_undone_and_redone_from_the_window(
        self, window: MainWindow, choose_deinterlace: Choose
    ) -> None:
        film = window.document.project.titles[0]
        window.show_title(film.id)
        panel = window._title_panel
        choose_deinterlace(panel, Deinterlace.ON)
        window.document.undo_stack.undo()
        assert film.deinterlace is Deinterlace.AUTO
        assert panel.deinterlace_combo.value_at(panel.deinterlace_combo.currentIndex()) is (
            Deinterlace.AUTO
        )
        window.document.undo_stack.redo()
        assert film.deinterlace is Deinterlace.ON
        assert panel.deinterlace_combo.value_at(panel.deinterlace_combo.currentIndex()) is (
            Deinterlace.ON
        )

    def test_the_second_title_has_a_choice_of_its_own(
        self, window: MainWindow, choose_deinterlace: Choose
    ) -> None:
        first, second = window.document.project.titles[:2]
        window.show_title(first.id)
        choose_deinterlace(window._title_panel, Deinterlace.OFF)
        window.show_title(second.id)
        combo = window._title_panel.deinterlace_combo
        assert combo.value_at(combo.currentIndex()) is Deinterlace.AUTO
        window.show_title(first.id)
        assert combo.value_at(combo.currentIndex()) is Deinterlace.OFF
