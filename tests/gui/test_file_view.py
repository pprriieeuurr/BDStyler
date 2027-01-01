"""The File view on its own: its pages, the templates and their search, the recent projects,
the information on the project and the commands of the rail.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
)

from bdstyler import i18n
from bdstyler.core.templates import BLANK, build_template, templates
from bdstyler.core.user_templates import TemplateStore
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.shell.file_view import HELP, HOME, INFO, NEW, OPEN, FileView, _Gallery
from bdstyler.models import Project

BUILT_IN = [template.key for template in templates()]


class Actions(NamedTuple):
    save: QAction
    compile: QAction
    preferences: QAction
    quit: QAction
    documentation: QAction
    clear_recent: QAction


class Heard:
    """What the view asked for."""

    def __init__(self, view: FileView) -> None:
        self.asked: list[tuple[object, ...]] = []
        for name in (
            "backRequested",
            "pageChanged",
            "templateChosen",
            "importRequested",
            "exportRequested",
            "renameRequested",
            "deleteRequested",
            "recentChosen",
            "browseRequested",
            "dvdstylerRequested",
            "folderRequested",
        ):
            getattr(view, name).connect(lambda *args, name=name: self.asked.append((name, *args)))

    def take(self) -> list[tuple[object, ...]]:
        asked, self.asked = self.asked, []
        return asked


class Built(NamedTuple):
    view: FileView
    actions: Actions
    heard: Heard


def build(
    qapp: QApplication, store: TemplateStore | None = None, extra: tuple[str, ...] = ()
) -> Built:
    """A view with its actions, and commands of the texts ``extra``."""
    actions = Actions(
        *(
            QAction(text, qapp)
            for text in (
                "&Enregistrer",
                "&Compiler le disque…",
                "&Préférences…",
                "&Quitter",
                "&Documentation en ligne",
                "&Vider la liste",
            )
        )
    )
    view = FileView(
        commands=[actions.save, actions.compile, *(QAction(text, qapp) for text in extra)],
        compile_action=actions.compile,
        save_action=actions.save,
        preferences=actions.preferences,
        quit_action=actions.quit,
        help_actions=[actions.documentation],
        clear_recent=actions.clear_recent,
        about="<b>BDStyler</b>",
        store=store,
    )
    view.resize(1280, 704)
    view.show()
    qapp.processEvents()
    return Built(view, actions, Heard(view))


@pytest.fixture
def built(qapp: QApplication) -> Iterator[Built]:
    result = build(qapp)
    yield result
    result.view.deleteLater()


@pytest.fixture
def store(tmp_path: Path) -> TemplateStore:
    return TemplateStore(tmp_path / "config")


def click_item(widget: object, row: int) -> None:
    item = widget.item(row)  # type: ignore[attr-defined]
    QTest.mouseClick(
        widget.viewport(),  # type: ignore[attr-defined]
        Qt.MouseButton.LeftButton,
        pos=widget.visualItemRect(item).center(),  # type: ignore[attr-defined]
    )


class TestPages:
    def test_it_opens_on_the_home_page(self, built: Built) -> None:
        view = built.view
        assert view.current_page == HOME
        assert view.page_buttons[HOME].isChecked()
        assert view.home_gallery.values() == BUILT_IN[:4]

    def test_the_rail_shows_each_page(self, built: Built) -> None:
        view, heard = built.view, built.heard
        for key in (NEW, OPEN, INFO, HELP, HOME):
            view.page_buttons[key].click()
            assert view.current_page == key
            assert heard.take() == [("pageChanged", key)]
        view.show_page(HOME)  # the same page: nothing to say
        assert heard.take() == []

    def test_all_the_templates_is_the_new_page(self, built: Built) -> None:
        built.view.more_button.click()
        assert built.view.current_page == NEW

    def test_escape_goes_back(self, built: Built) -> None:
        built.view.setFocus()
        QTest.keyClick(built.view, Qt.Key.Key_Escape)
        assert built.heard.take() == [("backRequested",)]

    def test_the_tab_key_stops_only_on_what_shows_it(
        self, built: Built, qapp: QApplication
    ) -> None:
        """The view and its two areas that scroll took the focus without a sign of it."""
        view = built.view
        view.activateWindow()
        qapp.processEvents()
        for page in (HOME, NEW, OPEN, INFO, HELP):
            view.show_page(page)
            view.setFocus()  # as the window does when it opens the view
            reached = []
            for _ in range(30):
                QTest.keyClick(qapp.focusWidget(), Qt.Key.Key_Tab)
                reached.append(qapp.focusWidget())
            assert view.page_buttons[HOME] in reached, page  # the rail is gone through
            assert view not in reached
            assert not [widget for widget in reached if isinstance(widget, QScrollArea)], page


class TestTemplates:
    def test_the_new_page_offers_every_template(self, built: Built) -> None:
        view = built.view
        view.show_page(NEW)
        assert view.gallery.values() == BUILT_IN
        assert view.gallery.current_value() == BLANK
        assert view.create_button.isEnabled()
        assert view.details_title.text() == "Projet vide"
        assert view.variants.isHidden()
        assert view.ready_label.text() == "Prêt à modifier"
        assert view.import_button.isHidden()  # no store

    def test_the_new_page_fits_a_small_window(self, built: Built, qapp: QApplication) -> None:
        view = built.view
        view.show_page(NEW)
        view.gallery.setCurrentRow(BUILT_IN.index("series"))
        qapp.processEvents()
        assert view.stack.currentWidget().verticalScrollBar().maximum() == 0  # type: ignore[attr-defined]
        assert view.gallery.verticalScrollBar().maximum() > 0  # the cards scroll instead
        for widget in (view.details, view.variants, view.create_button):
            assert widget.isVisible() and not widget.visibleRegion().isEmpty()

    @pytest.mark.parametrize("name", ["fr", "it", "es"])  # the longest words of the page
    def test_the_list_of_names_takes_no_room_from_the_new_page(
        self, qapp: QApplication, store: TemplateStore, tmp_path: Path, language: None, name: str
    ) -> None:
        """Ticked, with a long path: at 1024 x 536 the page must not grow sideways, and the
        button that creates the project stays in it."""
        i18n.install(name)
        built = build(qapp, store)  # with a store, the header has "Importer un modèle…" too
        view = built.view
        view.resize(1024, 488)  # what is left of 1024 x 536 under the title bar
        view.set_names_list(tmp_path / ("a long folder " * 4) / "names.txt", True)
        view.show_page(NEW)
        view.gallery.setCurrentRow(BUILT_IN.index("series"))
        for _ in range(3):
            qapp.processEvents()
        page = view.stack.currentWidget()
        assert page.horizontalScrollBar().maximum() == 0  # type: ignore[attr-defined]
        row = view.names_row
        assert row.isVisible() and row.visibleRegion().boundingRect() == row.rect()
        assert not view.create_button.visibleRegion().isEmpty()
        view.deleteLater()

    def test_a_template_is_created_in_the_colors_chosen(self, built: Built) -> None:
        view, heard = built.view, built.heard
        view.show_page(NEW)
        view.gallery.setCurrentRow(BUILT_IN.index("travel"))
        assert view.variants.variant_keys() == ["sand", "ocean", "forest"]
        assert view.ready_label.text().startswith("Prêt à modifier • Coloris ")
        assert "emplacements vidéo" in view.details.text()
        heard.take()
        view.create_button.click()
        assert heard.take() == [("templateChosen", "travel", "sand")]
        view.variants.select_variant("forest")
        view.create_button.click()
        assert heard.take() == [("templateChosen", "travel", "forest")]

    def test_enter_and_a_double_click_create_the_project(self, built: Built) -> None:
        view, heard = built.view, built.heard
        view.show_page(NEW)
        view.gallery.setCurrentRow(BUILT_IN.index("movie"))
        heard.take()
        QTest.keyClick(view.gallery, Qt.Key.Key_Return)
        assert [asked[:2] for asked in heard.take()] == [("templateChosen", "movie")]
        row = BUILT_IN.index("movie")
        click_item(view.gallery, row)
        assert heard.take() == []  # one click only chooses
        QTest.mouseDClick(
            view.gallery.viewport(),
            Qt.MouseButton.LeftButton,
            pos=view.gallery.visualItemRect(view.gallery.item(row)).center(),
        )
        assert [asked[:2] for asked in heard.take()] == [("templateChosen", "movie")]

    def test_a_click_on_the_home_page_creates_at_once(self, built: Built) -> None:
        click_item(built.view.home_gallery, 1)
        assert built.heard.take() == [("templateChosen", BUILT_IN[1], "")]

    def test_the_search_shows_the_matching_templates(self, built: Built) -> None:
        view = built.view
        view.show_page(NEW)
        view.set_template_filter("SERIE")  # no case, no accent
        shown = [
            key
            for row, key in enumerate(view.gallery.values())
            if not view.gallery.item(row).isHidden()
        ]
        assert shown and "series" in shown and "movie" not in shown
        assert view.gallery.current_value() in shown
        assert view.details_title.text() == view.gallery.currentItem().text()

        view.set_template_filter("zzz")
        assert view.gallery.isHidden() and not view.no_match.isHidden()
        assert "zzz" in view.no_match.text()
        assert not view.create_button.isEnabled()
        QTest.keyClick(view.gallery, Qt.Key.Key_Return)
        assert built.heard.take()[1:] == []  # only the page change

        view.set_template_filter("")
        assert view.gallery.isVisible() and view.no_match.isHidden()
        assert view.create_button.isEnabled()
        assert not any(view.gallery.item(row).isHidden() for row in range(view.gallery.count()))

    def test_only_a_card_cut_by_the_bottom_fades(self, qapp: QApplication) -> None:
        """The fade used to veil the names of the last row whole in view."""
        gallery = _Gallery(single_click=False, scrolls=True)
        for number in range(12):
            gallery.addItem(QListWidgetItem(f"Modèle {number}"))
        gallery.resize(900, 600)
        gallery.show()
        qapp.processEvents()
        cell = gallery.gridSize().height()
        fade = gallery._fade
        assert fade is not None

        def fitted(height: int) -> None:
            gallery.resize(900, height)
            qapp.processEvents()

        fitted(2 * cell - 5)  # two rows whole, the third one out of view
        assert gallery.verticalScrollBar().maximum() > 0 and fade.isHidden()
        fitted(2 * cell + 20)  # the third one begins: it alone fades
        assert fade.isVisible() and fade.geometry().top() >= 2 * cell
        fitted(cell + cell // 2)  # the second one is cut in the middle
        assert fade.isVisible() and fade.height() == 36
        gallery.scrollToBottom()
        assert fade.isHidden()
        gallery.close()


class TestUserTemplates:
    def test_they_are_managed_on_the_new_page(
        self, qapp: QApplication, store: TemplateStore
    ) -> None:
        mine = store.add(build_template("series"), "Mien")
        view, _actions, heard = build(qapp, store)
        view.show_page(NEW)
        assert view.gallery.values() == [BLANK, mine.key, *BUILT_IN[1:]]
        assert view.home_gallery.values()[1] == mine.key
        assert not view.import_button.isHidden()

        panel = view.details_panel
        view.gallery.setCurrentRow(1)
        assert view.variants.isHidden() and not panel.export_button.isHidden()
        heard.take()
        view.create_button.click()
        assert heard.take() == [("templateChosen", mine.key, "")]
        panel.export_button.click()
        assert heard.take() == [("exportRequested", mine.key)]

        view.renameRequested.connect(
            lambda key: store.rename(store.get(key), "Autre", "")  # done when it returns
        )
        panel.rename_button.click()
        assert view.gallery.currentItem().text() == "Autre"

        view.deleteRequested.connect(lambda key: store.delete(store.get(key)))
        panel.delete_button.click()
        assert view.gallery.values() == BUILT_IN
        view.deleteLater()

    def test_an_imported_template_is_chosen(self, qapp: QApplication, store: TemplateStore) -> None:
        view, _actions, _heard = build(qapp, store)
        view.show_page(NEW)
        view.importRequested.connect(lambda: store.add(build_template("movie"), "Reçu"))
        view.import_button.click()
        assert view.gallery.currentItem().text() == "Reçu"
        view.deleteLater()


class TestProjects:
    def test_the_recent_projects(self, built: Built, tmp_path: Path) -> None:
        view, actions, heard = built
        cleared: list[bool] = []
        actions.clear_recent.triggered.connect(lambda: cleared.append(True))
        paths = [tmp_path / "a.bdstyler", tmp_path / "b.bdstyler"]
        view.set_recent(paths)
        assert view.recent_list.values() == view.home_recent.values() == [str(p) for p in paths]
        assert view.no_recent.isHidden() and view.home_no_recent.isHidden()
        view.show_page(OPEN)
        heard.take()
        click_item(view.recent_list, 1)
        assert heard.take() == [("recentChosen", str(paths[1]))]
        view.browse_button.click()
        assert heard.take() == [("browseRequested",)]
        view.dvdstyler_button.click()
        assert heard.take() == [("dvdstylerRequested",)]
        view.clear_button.click()
        assert cleared == [True]

        view.set_recent([])
        assert view.clear_button.isHidden() and view.recent_list.isHidden()
        assert not view.no_recent.isHidden() and not view.home_no_recent.isHidden()

    def test_the_information_on_the_project(self, built: Built, tmp_path: Path) -> None:
        view, _actions, heard = built
        document = ProjectDocument(build_template("movie"))
        view.set_info(document)
        view.show_page(INFO)
        assert view.info_name.text() == document.display_name()
        assert view.info_values["location"].text() == "—"
        assert "1 emplacement libre" in view.info_values["titles"].text()
        assert not view.folder_button.isEnabled()

        document = ProjectDocument(Project.new(), tmp_path / "p.bdstyler")
        view.set_info(document)
        heard.take()
        view.folder_button.click()
        assert heard.take() == [("folderRequested", str(tmp_path))]


class TestCommands:
    def test_what_makes_the_disc_has_a_caption_of_its_own(self, built: Built) -> None:
        view = built.view
        scroll = view._rail.findChild(QScrollArea)
        assert scroll is not None
        layout = scroll.widget().layout()
        widgets = [layout.itemAt(i).widget() for i in range(layout.count())]
        texts = [w.text() for w in widgets if isinstance(w, (QLabel, QPushButton))]
        assert texts[texts.index("Compiler le disque") - 1] == "Disque"
        assert texts.index("Projet & disque") < texts.index("Enregistrer") < texts.index("Disque")

    def test_a_command_of_the_rail_goes_back_first(self, built: Built) -> None:
        view, actions, heard = built
        order: list[str] = []
        view.backRequested.connect(lambda: order.append("back"))
        actions.save.triggered.connect(lambda: order.append("save"))
        button = next(b for b, a in view.command_buttons if a is actions.save)
        assert button.text() == "Enregistrer"
        button.click()
        assert order == ["back", "save"]
        assert ("backRequested",) in heard.take()

    def test_the_commands_follow_their_actions(self, built: Built) -> None:
        view, actions, _heard = built
        buttons = [b for b, a in view.command_buttons if a is actions.compile]
        assert len(buttons) == 2  # the rail and the Information page
        actions.compile.setEnabled(False)
        view.show_page(INFO)
        assert not any(button.isEnabled() for button in buttons)

    def test_the_help_page_stays(self, built: Built) -> None:
        view, actions, heard = built
        done: list[bool] = []
        actions.documentation.triggered.connect(lambda: done.append(True))
        view.show_page(HELP)
        heard.take()
        button, action = view.help_buttons[0]
        assert action is actions.documentation
        button.click()
        assert done == [True] and heard.take() == []


@pytest.mark.parametrize("code", ["fr", "de", "es", "it"])
def test_the_names_of_the_rail_are_whole(qapp: QApplication, language: None, code: str) -> None:
    i18n.install(code)
    longest = (i18n.tr("Graver un dossier de d&isque…"), i18n.tr("Enregistrer comme &modèle…"))
    view, _actions, _heard = build(qapp, extra=longest)
    rail = [button for button, _action in view.command_buttons] + list(view.page_buttons.values())
    for button in rail:
        if button.isVisible():
            assert button.width() >= button.sizeHint().width(), button.text()
    view.deleteLater()
