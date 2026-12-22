"""The templates of the user: saved from the project, offered with the others on the New page of
the File view, imported, exported, renamed, deleted, and dropped on the window.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMessageBox

from bdstyler.core.templates import BLANK, build_template, templates
from bdstyler.core.user_templates import TemplateStore, UserTemplate, write_template
from bdstyler.gui import template_files
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell.file_view import HOME, NEW, FileView
from bdstyler.gui.template_form import RenameTemplateDialog, SaveTemplateDialog, TemplateForm
from bdstyler.models import ImageElement, Project


@pytest.fixture
def store(tmp_path: Path) -> TemplateStore:
    return TemplateStore(tmp_path / "config")


def make_window(store: TemplateStore | None, project: Project) -> MainWindow:
    """A window on ``project`` that asks nothing: each question fails the test."""
    window = MainWindow(ProjectDocument(project), restore_state=False, template_store=store)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.show_information = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
    window.ask_new_template = lambda project: pytest.fail("asked to name a template")
    window.confirm_delete_template = lambda name: pytest.fail("asked to delete")
    window.choose_template_file = lambda: pytest.fail("asked for a template file")
    window.choose_template_destination = lambda name: pytest.fail("asked where to export")
    return window


@pytest.fixture
def window(qapp: QApplication, store: TemplateStore) -> MainWindow:
    return make_window(store, build_template("series"))


@pytest.fixture
def shown(window: MainWindow) -> Iterator[MainWindow]:
    window.resize(1300, 800)
    window.show()
    QApplication.processEvents()
    yield window
    window.close()


def form(name: str, description: str = "", slots: tuple[str, ...] = ()) -> TemplateForm:
    return TemplateForm(name=name, description=description, slot_names=slots)


def new_page(window: MainWindow) -> FileView:
    """File → New: the templates, on the New page of the File view."""
    window.new_project()
    view = window._backstage
    assert window._backstage_open() and view.current_page == NEW
    return view


def choose(view: FileView, key: str) -> None:
    """Chooses the card of the template ``key`` on the New page."""
    view.gallery.setCurrentRow(view.gallery.values().index(key))


# --------------------------------------------------------------------------- #
# Saving the project as a template
# --------------------------------------------------------------------------- #
def test_the_command_needs_a_folder_for_the_templates(qapp: QApplication) -> None:
    window = make_window(None, build_template("movie"))
    assert not window.act_save_template.isEnabled()
    window.save_as_template()  # does nothing, asks nothing
    assert window.import_template(Path("nothing.bdtemplate")) is None


def test_the_command_is_in_the_file_view(window: MainWindow) -> None:
    assert window.act_save_template.isEnabled()
    commands = [action for _button, action in window._backstage.command_buttons]
    assert commands.index(window.act_save_template) == commands.index(window.act_save_as) + 1


def test_the_command_is_in_the_menu_bar_of_macos(
    qapp: QApplication, store: TemplateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(MainWindow, "_uses_system_menu_bar", lambda self: True)
    window = make_window(store, build_template("series"))
    menu = window.menuBar().actions()[0].menu()
    assert menu is not None
    actions = menu.actions()
    assert actions.index(window.act_save_template) == actions.index(window.act_save_as) + 1


def test_the_project_is_saved_as_a_template(window: MainWindow, store: TemplateStore) -> None:
    project = window.document.project
    names = [title.name for title in project.titles]
    asked: list[Project] = []

    def ask(given: Project) -> TemplateForm:
        asked.append(given)
        slots = ("Pilote", "", *names[2:])  # a name left empty keeps the one it had
        return form("Ma série", "Pour mes épisodes", slots)

    window.ask_new_template = ask
    window.act_save_template.trigger()
    assert asked == [project]
    [template] = store.templates()
    assert (template.name, template.description) == ("Ma série", "Pour mes épisodes")
    made = template.build()
    assert [title.name for title in made.titles] == ["Pilote", *names[1:]]
    assert [title.name for title in project.titles] == names  # the project is left alone
    assert not window.document.is_modified
    assert "Ma série" in window.statusBar().currentMessage()


def test_the_same_name_replaces_the_template(window: MainWindow, store: TemplateStore) -> None:
    first = store.add(build_template("movie"), "Mien")
    window.ask_new_template = lambda project: form(
        "mien ", slots=tuple(title.name for title in project.titles)
    )
    window.save_as_template()
    [template] = store.templates()
    assert template.key == first.key and template.name == "mien"
    assert len(template.build().titles) == len(window.document.project.titles)


def test_nothing_is_saved_when_the_question_is_cancelled(
    window: MainWindow, store: TemplateStore
) -> None:
    window.ask_new_template = lambda project: None
    window.save_as_template()
    assert store.templates() == []


def test_a_missing_picture_is_reported(
    window: MainWindow, store: TemplateStore, tmp_path: Path
) -> None:
    menu = window.document.project.menus[0]
    menu.elements.append(ImageElement(path=tmp_path / "gone.png"))
    errors: list[tuple[str, str]] = []
    window.report_error = lambda title, text: errors.append((title, text))
    window.ask_new_template = lambda project: form(
        "x", slots=tuple(title.name for title in project.titles)
    )
    window.save_as_template()
    assert store.templates() == []
    [(title, text)] = errors
    assert title == "Modèle non enregistré" and "gone.png" in text


# --------------------------------------------------------------------------- #
# The dialogs
# --------------------------------------------------------------------------- #
def test_the_save_dialog_proposes_the_name_and_the_slots(qapp: QApplication) -> None:
    project = build_template("series")
    assert project.name == "Nouveau projet"
    dialog = SaveTemplateDialog(project)
    assert dialog.name_edit.text() == "" and not dialog.accept_button.isEnabled()
    dialog.accept()  # not without a name
    assert dialog.result() != QDialog.DialogCode.Accepted
    assert [edit.text() for edit in dialog.slot_edits] == [t.name for t in project.titles]
    dialog.name_edit.setText("  Ma   série ")
    dialog.description_edit.setPlainText(" Mes épisodes \n")
    dialog.slot_edits[0].setText(" Pilote ")
    assert dialog.accept_button.isEnabled() and dialog.warning.isHidden()
    given = dialog.form()
    assert (given.name, given.description) == ("Ma série", "Mes épisodes")
    assert given.slot_names == ("Pilote", *(t.name for t in project.titles[1:]))
    dialog.accept()
    assert dialog.result() == QDialog.DialogCode.Accepted

    project.name = "Vacances"
    assert SaveTemplateDialog(project).name_edit.text() == "Vacances"
    assert SaveTemplateDialog(Project()).slots_box.isHidden()


def test_it_says_what_a_template_does_not_keep(qapp: QApplication) -> None:
    """Before it is saved: a pop-up menu drawn by hand would not come back."""
    dialog = SaveTemplateDialog(Project())
    notes = [each.text() for each in dialog.findChildren(QLabel)]
    assert any("les chapitres et les menus pop-up n'en font pas partie" in text for text in notes)


@pytest.mark.parametrize("name", ["", "Vacances"])  # without, or with a name proposed
def test_enter_saves_and_never_cancels(qapp: QApplication, name: str) -> None:
    project = build_template("movie")
    project.name = name or project.name
    for dialog in (
        SaveTemplateDialog(project),
        RenameTemplateDialog(name, "", others=[]),
    ):
        dialog.show()
        QApplication.processEvents()
        if not name:
            QTest.keyClick(dialog.name_edit, Qt.Key.Key_Return)
            assert dialog.isVisible()  # nothing happens without a name
        dialog.name_edit.setText("Mon modèle")
        assert dialog.accept_button.isDefault()
        QTest.keyClick(dialog.name_edit, Qt.Key.Key_Return)
        assert dialog.result() == QDialog.DialogCode.Accepted and not dialog.isVisible()


def test_the_save_dialog_says_what_it_replaces(qapp: QApplication) -> None:
    dialog = SaveTemplateDialog(build_template("movie"), taken=["Film du soir"])
    dialog.name_edit.setText("film du  SOIR")
    assert not dialog.warning.isHidden() and "remplacé" in dialog.warning.text()
    assert dialog.accept_button.text() == "Remplacer" and dialog.accept_button.isEnabled()
    dialog.name_edit.setText("Film du matin")
    assert dialog.warning.isHidden() and dialog.accept_button.text() == "Enregistrer le modèle"


def test_the_rename_dialog_refuses_a_taken_name(qapp: QApplication) -> None:
    dialog = RenameTemplateDialog("Mien", "Une description", others=["Autre"])
    assert dialog.values() == ("Mien", "Une description") and dialog.accept_button.isEnabled()
    dialog.name_edit.setText("AUTRE")
    assert not dialog.accept_button.isEnabled() and not dialog.warning.isHidden()
    dialog.name_edit.setText("   ")
    assert not dialog.accept_button.isEnabled() and dialog.warning.isHidden()
    dialog.name_edit.setText("Nouveau nom")
    assert dialog.accept_button.isEnabled()


def test_the_window_asks_with_these_dialogs(
    qapp: QApplication, store: TemplateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    store.add(build_template("movie"), "Autre")
    window = MainWindow(
        ProjectDocument(build_template("series")), restore_state=False, template_store=store
    )

    def fill(dialog: SaveTemplateDialog) -> int:
        dialog.name_edit.setText("autre")
        assert dialog.accept_button.text() == "Remplacer"  # the names taken are known
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(SaveTemplateDialog, "exec", fill)
    given = window._ask_new_template_box(window.document.project)
    assert given is not None and given.name == "autre"

    mine = store.add(build_template("series"), "Mien")

    def rename(dialog: RenameTemplateDialog) -> int:
        dialog.name_edit.setText("Autre")
        assert not dialog.accept_button.isEnabled()
        dialog.name_edit.setText("Mien aussi")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(RenameTemplateDialog, "exec", rename)
    assert window._ask_template_name_box(mine) == ("Mien aussi", "")
    monkeypatch.setattr(RenameTemplateDialog, "exec", lambda dialog: 0)
    assert window._ask_template_name_box(mine) is None


@pytest.mark.parametrize("confirm", [True, False])
def test_deleting_is_confirmed(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch, confirm: bool
) -> None:
    window = MainWindow(restore_state=False)
    shown: list[str] = []

    def answer(box: QMessageBox) -> int:
        shown.append(box.text())
        assert box.textFormat() == Qt.TextFormat.PlainText
        assert box.defaultButton() is box.button(QMessageBox.StandardButton.Cancel)
        wanted = QMessageBox.ButtonRole.DestructiveRole if confirm else None
        for button in box.buttons():
            if (box.buttonRole(button) == wanted) == confirm:
                button.click()
                break
        return 0

    monkeypatch.setattr(QMessageBox, "exec", answer)
    assert window._confirm_delete_template_box("<b>Mien</b>") is confirm
    assert "<b>Mien</b>" in shown[0]


def test_the_files_are_chosen_with_the_filter_of_templates(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    window = MainWindow(restore_state=False)
    asked: list[tuple[str, str]] = []

    def opening(_parent: object, title: str, _folder: str, wanted: str) -> tuple[str, str]:
        asked.append((title, wanted))
        return str(tmp_path / "a.bdtemplate"), wanted

    monkeypatch.setattr(template_files.QFileDialog, "getOpenFileName", opening)
    assert window._choose_template_file_box() == tmp_path / "a.bdtemplate"
    monkeypatch.setattr(template_files.QFileDialog, "getSaveFileName", lambda *args: ("", ""))
    assert window._choose_template_destination_box("a.bdtemplate") is None
    assert asked == [
        ("Importer un modèle", "Modèles BDStyler (*.bdtemplate);;Tous les fichiers (*)")
    ]


# --------------------------------------------------------------------------- #
# The New page of the File view
# --------------------------------------------------------------------------- #
def test_the_templates_of_the_user_come_after_the_empty_project(
    window: MainWindow, store: TemplateStore
) -> None:
    zoo = store.add(build_template("movie"), "Zoo")
    alps = store.add(build_template("series"), "Alpes", "Nos randonnées <en été>")
    view = new_page(window)
    built_in = [template.key for template in templates()]
    assert view.gallery.values() == [BLANK, alps.key, zoo.key, *built_in[1:]]
    assert not view.import_button.isHidden()

    panel = view.details_panel
    assert panel.export_button.isHidden()  # the empty project
    choose(view, alps.key)
    assert not panel.export_button.isHidden() and not panel.delete_button.isHidden()
    assert panel.variants.isHidden()
    assert "Nos randonnées <en été>" in view.details.text()
    assert "6 emplacements vidéo" in view.details.text()
    item = view.gallery.currentItem()
    assert item.toolTip() == "<qt>Nos randonnées &lt;en été&gt;</qt>"  # never read as HTML
    choose(view, zoo.key)
    assert view.gallery.currentItem().toolTip() == "<qt>Un de vos modèles</qt>"
    choose(view, "movie")
    assert panel.export_button.isHidden() and panel.rename_button.isHidden()


def test_a_long_description_is_shortened(window: MainWindow, store: TemplateStore) -> None:
    long = "mot " * 200
    template = store.add(Project.new(), "Bavard", long)
    view = new_page(window)
    choose(view, template.key)
    first = view.details.text().splitlines()[0]
    assert len(first) <= 200 and first.endswith("…")
    assert view.details.toolTip().count("mot") == 200


def test_without_a_folder_there_is_nothing_to_manage(qapp: QApplication) -> None:
    for store in (None, TemplateStore(None)):
        view = new_page(make_window(store, build_template("movie")))
        assert view.import_button.isHidden()
        assert view.gallery.values() == [template.key for template in templates()]


def test_a_template_that_cannot_be_built_is_left_out(
    window: MainWindow, store: TemplateStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    good = store.add(Project.new(), "Bon")
    bad = store.add(Project.new(), "Mauvais")
    build = UserTemplate.build

    def failing(template: UserTemplate, variant: str | None = None) -> Project:
        if template.key == bad.key:
            raise template_files.TemplateError("disque plein")
        return build(template, variant)

    monkeypatch.setattr(UserTemplate, "build", failing)
    view = new_page(window)
    assert view.gallery.values()[:2] == [BLANK, good.key]
    assert bad.key not in view.gallery.values()
    assert bad.key not in view.home_gallery.values()


def test_the_new_page_manages_the_templates_through_the_window(
    qapp: QApplication, store: TemplateStore, tmp_path: Path
) -> None:
    mine = store.add(build_template("movie"), "Mien")
    shared = tmp_path / "Reçu.bdtemplate"
    write_template(shared, build_template("series"), "Reçu")
    window = make_window(store, build_template("movie"))
    window.choose_template_file = lambda: shared
    window.choose_template_destination = lambda name: (
        tmp_path / "export" / name.removesuffix(".bdtemplate")
    )
    window.ask_template_name = lambda template: ("Renommé", "Neuf")
    window.confirm_delete_template = lambda name: name == "Renommé"

    view = new_page(window)
    view.import_button.click()
    received = view.gallery.current_value()  # the new one is chosen
    assert store.get(received).name == "Reçu"
    choose(view, mine.key)
    view.details_panel.export_button.click()
    assert (tmp_path / "export" / "Mien.bdtemplate").is_file()  # the extension is added
    view.details_panel.rename_button.click()
    assert view.gallery.current_value() == mine.key
    assert view.gallery.currentItem().text() == "Renommé"
    view.details_panel.delete_button.click()
    assert mine.key not in view.gallery.values() and view.gallery.current_value() == BLANK
    choose(view, received)
    view.create_button.click()
    assert not window._backstage_open()
    assert [t.name for t in store.templates()] == ["Reçu"]
    assert [t.name for t in window.document.project.titles] == [
        t.name for t in build_template("series").titles
    ]


def test_a_project_is_made_from_a_template_of_the_user(
    window: MainWindow, store: TemplateStore
) -> None:
    template = store.add(build_template("movie-bonuses"), "Mes bonus")
    view = new_page(window)
    choose(view, template.key)
    view.create_button.click()
    assert not window._backstage_open()
    project = window.document.project
    assert project.name == "Nouveau projet"
    assert len(project.menus) == len(build_template("movie-bonuses").menus)
    assert window.document.path is None and not window.document.is_modified
    assert "Mes bonus" in window.statusBar().currentMessage()


def test_a_template_deleted_meanwhile_is_said_to_be_gone(
    window: MainWindow, store: TemplateStore
) -> None:
    template = store.add(build_template("movie"), "Parti")
    store.delete(template)
    errors: list[tuple[str, str]] = []
    window.report_error = lambda title, text: errors.append((title, text))
    before = window.document
    window.new_from_template(template.key)
    window.export_template(template.key)
    window.rename_template(template.key)
    window.delete_template(template.key)
    assert window.document is before
    assert errors == [("Modèle introuvable", "Ce modèle n'existe plus.")] * 4


def test_a_name_taken_meanwhile_is_refused(window: MainWindow, store: TemplateStore) -> None:
    mine = store.add(build_template("movie"), "Mien")
    store.add(build_template("movie"), "Autre")
    errors: list[str] = []
    window.report_error = lambda title, text: errors.append(text)
    window.ask_template_name = lambda template: ("autre", "")
    window.rename_template(mine.key)
    assert errors == ["Un autre modèle porte déjà ce nom."]
    assert sorted(t.name for t in store.templates()) == ["Autre", "Mien"]


def test_deleting_can_be_declined(window: MainWindow, store: TemplateStore) -> None:
    mine = store.add(build_template("movie"), "Mien")
    window.confirm_delete_template = lambda name: False
    window.delete_template(mine.key)
    assert [t.key for t in store.templates()] == [mine.key]


def test_the_file_view_offers_the_templates_of_the_user(
    shown: MainWindow, store: TemplateStore
) -> None:
    shown.open_backstage(HOME)
    backstage = shown._backstage
    built_in = [template.key for template in templates()]
    assert backstage.gallery.values() == built_in
    shown.close_backstage()

    # saved from the project: offered at once, and chosen
    shown.ask_new_template = lambda project: form(
        "Ma série", slots=tuple(title.name for title in project.titles)
    )
    shown.save_as_template()
    shown.open_backstage(NEW)
    [mine] = store.templates()
    assert backstage.gallery.values() == [BLANK, mine.key, *built_in[1:]]
    assert backstage.home_gallery.values() == [BLANK, mine.key, *built_in[1:3]]
    assert backstage.gallery.current_value() == mine.key
    assert not backstage.details_panel.export_button.isHidden()
    assert not backstage.import_button.isHidden()

    backstage.create_button.click()
    assert not shown._backstage_open()
    assert [t.name for t in shown.document.project.titles] == [
        t.name for t in build_template("series").titles
    ]


def test_deleting_the_last_template_brings_back_those_of_bdstyler(
    shown: MainWindow, store: TemplateStore, tmp_path: Path
) -> None:
    shared = tmp_path / "Reçu.bdtemplate"
    write_template(shared, build_template("movie"), "Reçu")
    shown.choose_template_file = lambda: shared
    shown.choose_template_destination = lambda name: tmp_path / "export" / name
    shown.ask_template_name = lambda template: ("Renommé", "")
    shown.confirm_delete_template = lambda name: True
    shown.open_backstage(NEW)
    backstage = shown._backstage

    backstage.import_button.click()
    [received] = store.templates()
    assert backstage.gallery.current_value() == received.key
    backstage.details_panel.export_button.click()
    assert (tmp_path / "export" / "Reçu.bdtemplate").read_bytes() == received.path.read_bytes()
    backstage.details_panel.rename_button.click()
    assert backstage.gallery.currentItem().text() == "Renommé"
    backstage.details_panel.delete_button.click()
    assert store.templates() == [] and received.key not in backstage.gallery.values()
    assert backstage.gallery.current_value() == BLANK
    assert backstage.home_gallery.values() == [t.key for t in templates()[:4]]


# --------------------------------------------------------------------------- #
# Files dropped on the window, or handed by the system
# --------------------------------------------------------------------------- #
@pytest.fixture
def dropped() -> Callable[[Path], QDropEvent]:
    carried: list[QMimeData] = []  # an event does not own what it carries: kept for the test

    def make(path: Path) -> QDropEvent:
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path))])
        carried.append(mime)
        return QDropEvent(
            QPointF(10, 10),
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )

    return make


def test_a_template_dropped_on_the_window_is_added(
    window: MainWindow,
    store: TemplateStore,
    tmp_path: Path,
    dropped: Callable[[Path], QDropEvent],
) -> None:
    shared = tmp_path / "Reçu.bdtemplate"
    write_template(shared, build_template("movie"), "Reçu")
    said: list[tuple[str, str]] = []
    window.show_information = lambda title, text: said.append((title, text))
    before = window.document
    event = dropped(shared)
    window.dropEvent(event)
    assert event.isAccepted()
    QApplication.processEvents()
    assert window.document is before and [t.name for t in store.templates()] == ["Reçu"]
    assert [title for title, _text in said] == ["Modèle importé"]
    # again: it is already there
    assert window.open_file(shared)
    assert [title for title, _text in said] == ["Modèle importé", "Modèle déjà présent"]
    assert len(store.templates()) == 1
    # dropped on the File view, which gives way to the project
    window.open_backstage(NEW)
    window.dropEvent(dropped(shared))
    assert not window._backstage_open()
    QApplication.processEvents()
    assert [title for title, _text in said][2:] == ["Modèle déjà présent"]
    assert len(store.templates()) == 1


def test_a_file_that_is_no_template_is_reported(
    window: MainWindow, store: TemplateStore, tmp_path: Path
) -> None:
    broken = tmp_path / "broken.bdtemplate"
    broken.write_bytes(b"not a zip")
    errors: list[tuple[str, str]] = []
    window.report_error = lambda title, text: errors.append((title, text))
    assert not window.open_file(broken)
    [(title, text)] = errors
    assert title == "Import impossible" and text.startswith("broken.bdtemplate\n\n")
    assert store.templates() == []
