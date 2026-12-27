"""Actions of the main window (``bdstyler.gui.actions``) and where the window offers them."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QPoint, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QStyleOptionMenuItem, QToolButton

from bdstyler import __version__, i18n
from bdstyler.core.settings import ACCENT_COLORS
from bdstyler.gui.actions import zoom_text
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell.file_view import HELP
from bdstyler.gui.shell.status_bar import ViewButton
from bdstyler.models import Project


@pytest.fixture
def window(qapp: QApplication, sample_project: Project) -> Iterator[MainWindow]:
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    yield win
    win.close()


@pytest.fixture
def mac_window(
    qapp: QApplication, sample_project: Project, monkeypatch: pytest.MonkeyPatch
) -> Iterator[MainWindow]:
    """The window as on macOS, which fills the menu bar of the system."""
    monkeypatch.setattr(MainWindow, "_uses_system_menu_bar", lambda self: True)
    win = MainWindow(ProjectDocument(sample_project), restore_state=False)
    yield win
    win.close()


def our_actions(window: MainWindow) -> dict[str, QAction]:
    """The actions BDStyler creates (Qt adds internal ones of its own)."""
    ours = {name: a for name, a in vars(window).items() if name.startswith("act_")}
    ours.update({f"state_{s.value}": a for s, a in window.state_actions.items()})
    ours.update({f"align_{mode}": a for mode, a in window.align_actions.items()})
    ours.update({f"distribute_{axis}": a for axis, a in window.distribute_actions.items()})
    ours.update({f"shape_{kind.value}": a for kind, a in window.shape_actions.items()})
    ours.update({f"accent_{key}": a for key, a in window.accent_actions.items()})
    ours.update({f"appearance_{key}": a for key, a in window.appearance_actions.items()})
    ours.update({f"grid_step_{step}": a for step, a in window.grid_step_actions.items()})
    return ours


def in_menus(menu: QMenu) -> Iterator[QAction]:
    for action in menu.actions():
        yield action
        if action.menu() is not None:
            yield from in_menus(action.menu())


def offered(window: MainWindow) -> set[QAction]:
    """What the window offers without a menu bar: in its title bar, toolbar, File view and
    status bar, and in the search of the commands.
    """
    view_button = window.statusBar().findChild(ViewButton)
    assert view_button is not None
    file_view = window._backstage
    assert file_view is not None
    buttons = [
        *window._header.findChildren(QToolButton),
        *window._toolbar.buttons.values(),
        *window._zoom_controls.findChildren(QToolButton),
    ]
    shown = [button.defaultAction() for button in buttons]
    shown += [action for _button, action in file_view.command_buttons + file_view.help_buttons]
    shown += window._toolbar.burn_button.menu().actions()
    shown += in_menus(view_button.menu())
    found = set(window._searchable_commands())
    for action in shown:
        if action is not None:
            found.add(action)
            if action.menu() is not None:
                found.update(in_menus(action.menu()))
    return found


def test_every_action_is_in_the_menu_bar_of_macos(mac_window: MainWindow) -> None:
    reachable: set[QAction] = set()
    for entry in mac_window.menuBar().actions():
        reachable.update(in_menus(entry.menu()))
    ours = our_actions(mac_window)
    assert len(ours) > 30
    assert sorted(name for name, action in ours.items() if action not in reachable) == []
    titles = [entry.text() for entry in mac_window.menuBar().actions()]
    assert titles == ["&Fichier", "&Édition", "&Menu", "&Titres", "&Affichage", "A&ide"]


@pytest.fixture
def without_keys_in_right_clicks() -> Iterator[None]:
    """The application as Qt sets it up on macOS: its context menus leave the shortcuts out."""
    attribute = Qt.ApplicationAttribute.AA_DontShowShortcutsInContextMenus
    before = QCoreApplication.testAttribute(attribute)
    QCoreApplication.setAttribute(attribute, True)
    yield
    QCoreApplication.setAttribute(attribute, before)


def test_a_right_click_on_the_elements_says_their_keys_on_macos(
    qapp: QApplication, without_keys_in_right_clicks: None, window: MainWindow
) -> None:
    """The menus of the canvas and of the layers said none there, unlike those of the lists."""
    view = window.current_view()
    assert view is not None
    canvas = window.context_menu(view, QPoint(0, 0))
    layers = window.layers_context_menu()
    keys = {
        action: action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        for action in our_actions(window).values()
    }
    for menu in (canvas, layers):
        assert menu is not None
        said = {}
        for action in menu.actions():
            painted = QStyleOptionMenuItem()
            menu.initStyleOption(painted, action)
            if keys.get(action):
                said[action] = painted.text.partition("\t")[2]
        assert window.act_cut in said and window.act_back in said
        assert said == {action: keys[action] for action in said}


def test_the_keys_of_the_elements_do_not_wait_for_a_right_click_on_macos(
    qapp: QApplication, without_keys_in_right_clicks: None, window: MainWindow
) -> None:
    """The actions are those of the folded menus of the toolbar too, which said their keys only
    once a right click on the elements had asked for them.
    """
    for action in (window.act_cut, window.act_group, window.act_ungroup, window.act_back):
        assert action.isShortcutVisibleInContextMenu(), action.text()


def test_without_a_menu_bar_every_action_has_its_place(window: MainWindow) -> None:
    assert window.menuWidget() is None  # Windows and Linux: no menu bar
    found = offered(window)
    ours = our_actions(window)
    assert len(ours) > 30
    assert sorted(name for name, action in ours.items() if action not in found) == [
        "act_clear_recent",
        "act_search",
    ]
    # The search itself has its key, and the list of the recent projects is cleared from the
    # "Open" page of the File view.
    assert window.act_search.shortcut().toString() == "Alt+Q"
    cleared: list[bool] = []
    window.act_clear_recent.triggered.connect(lambda: cleared.append(True))
    assert window._backstage is not None
    window._backstage.clear_button.click()
    assert cleared == [True]


def test_the_search_of_the_commands_lists_every_command(window: MainWindow) -> None:
    searched = set(window._searchable_commands())
    elsewhere = ["act_accent", "act_appearance", "act_clear_recent", "act_search"]  # lists, search
    elsewhere += [f"accent_{key}" for key in ACCENT_COLORS]  # in the list of the View button
    ours = our_actions(window)
    assert sorted(n for n, a in ours.items() if a not in searched) == sorted(elsewhere)


def test_no_two_actions_share_a_shortcut(window: MainWindow) -> None:
    # Qt triggers none of two actions with the same keys ("ambiguous shortcut").
    seen: dict[str, str] = {}
    for name, action in our_actions(window).items():
        for sequence in action.shortcuts():
            keys = sequence.toString()
            assert keys not in seen, f"{name} and {seen[keys]}: {keys}"
            seen[keys] = name
    assert len(seen) > 20


def test_the_window_holds_the_shortcuts_without_a_menu_bar(window: MainWindow) -> None:
    held = window.actions()
    ours = our_actions(window)
    assert sorted(n for n, a in ours.items() if a.shortcuts() and a not in held) == [
        "act_copy",  # these three act in the menu editor only
        "act_cut",
        "act_paste",
    ]
    assert {window.act_cut, window.act_copy, window.act_paste} <= set(window._tabs.actions())


def test_the_toolbar_names_its_commands_and_opens_the_lists(window: MainWindow) -> None:
    assert window.toolbar_commands() == [
        "Texte",
        "Image",
        "Forme",
        "Bouton",
        "Ajouter vidéos",
        "Nouveau menu",
        "Aligner",
        "Premier plan",
        "Arrière-plan",
        "Avancer",
        "Reculer",
        "Grouper",
        "Dissocier",
    ]
    buttons = window._toolbar.buttons
    instant = QToolButton.ToolButtonPopupMode.InstantPopup
    assert [n for n, b in buttons.items() if b.popupMode() is instant] == ["Forme", "Aligner"]
    align = buttons["Aligner"].defaultAction().menu()
    assert align is not None
    assert {*window.align_actions.values(), *window.distribute_actions.values()} <= set(
        align.actions()
    )
    burn = window._toolbar.burn_button.menu()
    assert burn.actions() == [window.act_burn, window.act_burn_folder]


def test_the_commands_of_the_toolbars_of_1x_are_one_click_away(
    window: MainWindow, qapp: QApplication
) -> None:
    """The toolbars of 1.x (File, Edit, Elements, View): new and open are now in the File view,
    the rest in the title bar, the toolbar and the status bar.
    """
    window.resize(1400, 850)  # wide enough for every label
    window.show()
    qapp.processEvents()
    header, zoom = window._header, window._zoom_controls
    assert header.save_button.defaultAction() is window.act_save
    assert header.undo_button.defaultAction() is window.act_undo
    assert header.redo_button.defaultAction() is window.act_redo
    held = {name: button.defaultAction() for name, button in window._toolbar.buttons.items()}
    assert [held[n] for n in ("Ajouter vidéos", "Texte", "Image", "Forme", "Bouton")] == [
        window.act_add_title,
        window.act_add_text,
        window.act_add_image,
        window.act_add_shape,
        window.act_add_button,
    ]
    assert window._toolbar.compile_button.text() == "Compiler"
    view_button = window.statusBar().findChild(ViewButton)
    assert view_button is not None
    assert set(window.state_actions.values()) <= set(view_button.menu().actions())
    view = window.current_view()
    assert view is not None
    window.zoom_100()
    zoom.zoom_in_button.click()
    assert view.zoom == pytest.approx(1.25)
    zoom.zoom_out_button.click()
    zoom.zoom_out_button.click()
    assert view.zoom == pytest.approx(0.8)


def test_view_actions_start_from_the_view_settings(window: MainWindow) -> None:
    assert window.act_snap.isChecked() and window.act_badges.isChecked()
    assert not window.act_grid.isChecked() and not window.act_safe.isChecked()
    assert not window.act_rulers.isChecked()  # the rulers are there when asked for
    assert [a.isChecked() for a in window.state_actions.values()] == [True, False, False]


def test_zoom_text() -> None:
    assert zoom_text(0.314) == "31 %"
    assert zoom_text(1.0) == "100 %"


class TestHelpMenu:
    def test_the_menu_goes_from_the_documentation_to_the_about_boxes(
        self, mac_window: MainWindow
    ) -> None:
        menu = mac_window.menuBar().actions()[-1].menu()
        assert menu.title() == "A&ide"
        assert [action.text() for action in menu.actions()] == [
            "&Documentation en ligne",
            "Dernière &version en ligne",
            "",
            "&Signaler un problème…",
            "Ouvrir le dossier du &journal",
            "",
            "À &propos de BDStyler",
            "À propos de &Qt",
        ]
        assert all(action.statusTip() for action in menu.actions()[:5] if action.text())

    def test_the_help_page_of_the_file_view_offers_them(
        self, window: MainWindow, opened_outside: list[str | Path]
    ) -> None:
        window.open_backstage(HELP)
        file_view = window._backstage
        assert file_view is not None
        assert [button.text() for button, _action in file_view.help_buttons] == [
            "Documentation en ligne",
            "Dernière version en ligne",
            "Signaler un problème…",
            "Ouvrir le dossier du journal",
            "À propos de Qt",
        ]
        assert all(action.statusTip() for _button, action in file_view.help_buttons[:4])
        # What "About BDStyler" says is written on the page itself.
        assert any(__version__ in each.text() for each in file_view.findChildren(QLabel))
        for button, _action in file_view.help_buttons[:3]:
            button.click()
        assert opened_outside == [
            "https://pprriieeuurr.github.io/BDStyler/fr/docs/",
            "https://github.com/pprriieeuurr/BDStyler/releases/latest",
            "https://github.com/pprriieeuurr/BDStyler/issues/new/choose",
        ]

    def test_the_pages_of_the_project_open_in_the_browser(
        self, window: MainWindow, opened_outside: list[str | Path]
    ) -> None:
        window.act_documentation.trigger()
        window.act_releases.trigger()
        window.act_report_problem.trigger()
        assert opened_outside == [
            "https://pprriieeuurr.github.io/BDStyler/fr/docs/",
            "https://github.com/pprriieeuurr/BDStyler/releases/latest",
            "https://github.com/pprriieeuurr/BDStyler/issues/new/choose",
        ]

    @pytest.mark.parametrize(
        ("spoken", "page"),
        [
            ("de", "de/docs/"),
            ("en", "docs/"),  # English is at the root of the site
            ("es", "es/docs/"),
            ("fr", "fr/docs/"),
            ("it", "it/docs/"),
        ],
    )
    def test_the_documentation_opens_in_the_language_of_the_interface(
        self,
        qapp: QApplication,
        sample_project: Project,
        opened_outside: list[str | Path],
        language: None,
        spoken: str,
        page: str,
    ) -> None:
        assert i18n.install(spoken) == spoken  # before the window is made, as at startup
        win = MainWindow(ProjectDocument(sample_project), restore_state=False)
        try:
            win.act_documentation.trigger()
            assert opened_outside == [f"https://pprriieeuurr.github.io/BDStyler/{page}"]
        finally:
            win.close()

    def test_a_language_that_the_site_does_not_have_opens_the_documentation_in_english(
        self,
        window: MainWindow,
        tmp_path: Path,
        opened_outside: list[str | Path],
        language: None,
    ) -> None:
        # A catalog added to the interface before the site is translated: /pt/docs/ is not a page.
        catalog = 'msgid ""\nmsgstr "Content-Type: text/plain; charset=UTF-8\\n"\n'
        (tmp_path / "pt.po").write_text(catalog, encoding="utf-8")
        assert i18n.install("pt", tmp_path) == "pt"
        window.act_documentation.trigger()
        assert opened_outside == ["https://pprriieeuurr.github.io/BDStyler/docs/"]

    def test_the_folder_of_the_journal_is_made_then_shown(
        self,
        qapp: QApplication,
        sample_project: Project,
        tmp_path: Path,
        opened_outside: list[str | Path],
    ) -> None:
        folder = tmp_path / "config" / "logs"  # nothing was logged yet: it does not exist
        win = MainWindow(ProjectDocument(sample_project), restore_state=False, log_dir=folder)
        try:
            win.act_log_folder.trigger()
            assert folder.is_dir() and opened_outside == [folder]
        finally:
            win.close()

    def test_a_window_without_a_journal_says_so(
        self, window: MainWindow, opened_outside: list[str | Path]
    ) -> None:
        told: list[tuple[str, str]] = []
        window.show_information = lambda title, text: told.append((title, text))
        window.act_log_folder.trigger()
        assert told == [("Journal", "Aucun journal n'est tenu pour cette fenêtre.")]
        assert opened_outside == []

    def test_a_journal_folder_that_cannot_be_made_is_reported(
        self,
        qapp: QApplication,
        sample_project: Project,
        tmp_path: Path,
        opened_outside: list[str | Path],
    ) -> None:
        blocker = tmp_path / "file"
        blocker.write_text("not a folder", encoding="utf-8")
        win = MainWindow(
            ProjectDocument(sample_project), restore_state=False, log_dir=blocker / "logs"
        )
        errors: list[tuple[str, str]] = []
        win.report_error = lambda title, text: errors.append((title, text))
        try:
            win.act_log_folder.trigger()
            ((title, text),) = errors
            assert title == "Journal" and text.startswith(str(blocker / "logs"))
            assert opened_outside == []
        finally:
            win.close()


class TestTheChapterMenuCommand:
    """The command of the chapter menu of a title (issue 16, since 2.2.0): in the "Titles" menu of
    the menu bar of macOS, found by the search, with an icon and no keys of its own; its text and
    state are those of the right click and of the button (``test_chapter_menu_window.py``).
    """

    def test_it_is_in_the_titles_menu_before_the_start_of_the_disc(
        self, mac_window: MainWindow
    ) -> None:
        [titles] = [e.menu() for e in mac_window.menuBar().actions() if e.text() == "&Titres"]
        entries = [a for a in titles.actions() if not a.isSeparator()]
        names = [a.text() for a in entries]
        assert names.index(mac_window.act_title_chapter_menu.text()) == (
            names.index(mac_window.act_title_start.text()) - 1
        )

    def test_the_search_offers_it_and_it_has_an_icon_but_no_keys(self, window: MainWindow) -> None:
        command = window.act_title_chapter_menu
        assert command in window._searchable_commands()
        assert not command.icon().isNull()
        assert command.shortcuts() == []
        assert len(window._toolbar.buttons) == 13  # no tool of the toolbar for it

    def test_it_says_what_the_title_shown_allows(self, window: MainWindow) -> None:
        command = window.act_title_chapter_menu
        film = window.document.project.titles[0]
        window.show_title(film.id)
        assert (command.text(), command.isEnabled()) == ("Générer le menu de chapitres…", True)
        assert "un bouton par chapitre" in command.statusTip()
        bonus = window.document.project.titles[1]  # no chapter
        window.show_title(bonus.id)
        assert (command.text(), command.isEnabled()) == ("Générer le menu de chapitres…", False)
        assert "au moins deux chapitres" in command.statusTip()

    @pytest.mark.parametrize("name", i18n.available_languages())
    def test_its_text_has_no_access_key_in_any_language(
        self, mac_window: MainWindow, language: None, name: str
    ) -> None:
        """The text comes from the title shown, as the button and the right click say it: no "&",
        which the button and the entry of the right click do not have either."""
        i18n.install(name)
        mac_window.show_title(mac_window.document.project.titles[0].id)
        assert "&" not in mac_window.act_title_chapter_menu.text()
