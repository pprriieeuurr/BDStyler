"""Templates and video slots in the interface: the start page and the New page of the File view,
with the variants they offer; filling, choosing, removing slots.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
)

from bdstyler import i18n
from bdstyler.core import media_import
from bdstyler.core.project_io import project_to_dict, save_project
from bdstyler.core.templates import BLANK, build_template, templates
from bdstyler.gui import operations as ops
from bdstyler.gui import project_files
from bdstyler.gui.design.tokens import current as theme
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_raster import render_menu_preview
from bdstyler.gui.properties_panel import ActionsEditor, PropertiesPanel
from bdstyler.gui.shell.file_view import HOME, NEW, FileView
from bdstyler.gui.shell.project_menu import fill_context_menu
from bdstyler.gui.shell.sidebar import _DETAIL, _SLOT, _SYMBOL
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    AudioStreamInfo,
    MediaInfo,
    Project,
    Severity,
    VideoStreamInfo,
    validate_project,
)


def conformant(path: Path) -> MediaInfo:
    """What ffprobe would say of a video already in Blu-ray format (10 minutes, no chapters)."""
    return MediaInfo(
        path=path,
        container="matroska,webm",
        duration_ms=600_000,
        video=VideoStreamInfo(
            index=0,
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_23_976,
            pixel_format="yuv420p",
        ),
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000, language="fre")],
    )


@pytest.fixture(autouse=True)
def fake_ffprobe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(media_import, "probe_media", conformant)


def window_on(qapp: QApplication, key: str) -> MainWindow:
    win = MainWindow(ProjectDocument(build_template(key)), restore_state=False)
    win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    win.ask_save_changes = lambda: pytest.fail("saving the changes was asked")
    return win


def close(window: MainWindow) -> None:
    """Closes a window that the test showed, its changes given up."""
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard
    assert window.close()


def snapshot(project: Project) -> dict[str, object]:
    return project_to_dict(project)


def title_rows(window: MainWindow) -> list[QListWidgetItem]:
    """The titles of the panel on the left (internal detail of the window)."""
    listing = window._navigation.video_list
    return [listing.item(row) for row in range(listing.count())]


def title_dot(window: MainWindow, row: int) -> str:
    """The color of the dot that the panel draws before the title of ``row``."""
    listing = window._navigation.video_list
    area = listing.visualItemRect(listing.item(row))
    shot = listing.viewport().grab().toImage()
    ratio = shot.devicePixelRatio()
    return shot.pixelColor(int((area.left() + 12) * ratio), int(area.center().y() * ratio)).name()


def new_page(window: MainWindow) -> FileView:
    """File → New: the templates, on the New page of the File view."""
    window.act_new.trigger()
    view = window._backstage
    assert window._backstage_open() and view.current_page == NEW
    return view


def choose(view: FileView, key: str) -> None:
    """Chooses the card of the template ``key`` on the New page."""
    view.gallery.setCurrentRow(view.gallery.values().index(key))


def create(view: FileView, key: str, variant: str | None = None) -> None:
    """Creates a project from the template ``key`` on the New page, in the colors ``variant``."""
    choose(view, key)
    if variant is not None:
        view.variants.select_variant(variant)
    view.create_button.click()


def click_item(listing: QListWidget, row: int) -> None:
    center = listing.visualItemRect(listing.item(row)).center()
    QTest.mouseClick(listing.viewport(), Qt.MouseButton.LeftButton, pos=center)


@pytest.fixture
def started(qapp: QApplication) -> Iterator[MainWindow]:
    """The window as startup leaves it without a project to open: on the start page."""
    window = window_on(qapp, BLANK)
    window.resize(1280, 800)
    window.show()
    window.show_startup()
    qapp.processEvents()
    assert window._backstage_open() and window._backstage.current_page == HOME
    yield window
    close(window)


class TestStartPage:
    """The templates and recent projects of the File view, which replaces the start dialog."""

    def test_it_offers_the_first_templates(self, started: MainWindow) -> None:
        view = started._backstage
        assert view.home_gallery.values() == [template.key for template in templates()][:4]
        assert view.home_recent.isHidden()  # no recent project: no list

    def test_a_click_on_a_template_creates_it(self, started: MainWindow) -> None:
        view = started._backstage
        key = view.home_gallery.values()[1]
        click_item(view.home_gallery, 1)
        assert not started._backstage_open()
        assert [title.name for title in started.document.project.titles] == [
            title.name for title in build_template(key).titles
        ]

    @pytest.mark.parametrize("by_key", [False, True])
    def test_a_recent_project_opens_from_it(
        self, qapp: QApplication, tmp_path: Path, by_key: bool
    ) -> None:
        window = window_on(qapp, BLANK)
        targets = [tmp_path / "a.bdstyler", tmp_path / "b.bdstyler"]
        for target in targets:
            assert window.save_to(target)
        window.set_document(ProjectDocument(build_template("concert")))
        window.ask_missing_folder = lambda missing, note: None
        window.resize(1280, 800)
        window.show()
        window.show_start_dialog()
        qapp.processEvents()
        recent = window._backstage.home_recent
        assert recent.values() == [str(targets[1]), str(targets[0])]  # the latest first
        if by_key:
            recent.setCurrentRow(1)
            QTest.keyClick(recent, Qt.Key.Key_Return)
        else:
            click_item(recent, 1)
        assert window.document.path == targets[0] and not window._backstage_open()
        close(window)

    def test_a_project_of_the_computer_opens_from_it(
        self, started: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        target = tmp_path / "p.bdstyler"
        save_project(build_template("movie"), target)
        asked: list[str] = []

        def pick(parent: object, caption: str, start: str, filters: str) -> tuple[str, str]:
            asked.append(caption)
            return str(target), ""

        monkeypatch.setattr(project_files.QFileDialog, "getOpenFileName", pick)
        started.ask_missing_folder = lambda missing, note: None
        (button,) = [
            b
            for b in started._backstage.findChildren(QPushButton)
            if b.text() == "Ouvrir un projet…" and b.isVisible()
        ]
        button.click()
        assert asked == ["Ouvrir un projet"]
        assert started.document.path == target and not started._backstage_open()


class TestNewPage:
    """The New page of the File view, where the start dialog of 1.x showed the templates."""

    def test_every_template_is_shown_the_empty_project_first(self, started: MainWindow) -> None:
        view = new_page(started)
        assert view.gallery.values() == [template.key for template in templates()]
        assert view.gallery.current_value() == BLANK
        icon = view.gallery.item(1).icon()
        assert not icon.isNull() and not icon.availableSizes()[0].isEmpty()
        assert view.variants.isHidden() and view.variants.count() == 0  # none for the empty one
        view.create_button.click()
        assert not started._backstage_open()
        assert started.document.project.titles == []

    def test_the_details_say_what_the_template_holds(self, started: MainWindow) -> None:
        view = new_page(started)
        choose(view, "movie-bonuses")
        assert view.details_title.text() == "Film et bonus"
        text = view.details.text()
        assert "dans un cadre élégant" in text
        assert "4 emplacements vidéo : Film ; Bonus 1 ; Bonus 2 ; Bonus 3" in text
        assert "3 menus : Menu principal ; Chapitres ; Bonus" in text
        choose(view, "memories")
        assert "8 emplacements vidéo : de « Vidéo 1 » à « Vidéo 8 »" in view.details.text()

    def test_the_variants_of_a_template_are_previewed_beside_it(self, started: MainWindow) -> None:
        view = new_page(started)
        choose(view, "movie")
        picker = view.variants
        assert not picker.isHidden() and picker.variant_keys() == ["red", "gold", "midnight"]
        assert [picker.item(row).text() for row in range(3)] == ["Rouge", "Or", "Bleu nuit"]
        assert picker.current_variant() == "red"
        for row, variant in enumerate(picker.variant_keys()):
            icon = picker.item(row).icon()
            size = icon.availableSizes()[0]
            picture = icon.pixmap(size).toImage()
            background = build_template("movie", variant).menus[0].background.color
            assert picture.pixelColor(10, size.height() // 2).name() == background[:7].lower()
            # the chosen one keeps its colors: no tint over it
            assert icon.pixmap(size, icon.Mode.Selected).toImage() == picture

    def test_another_template_starts_with_its_usual_colors(self, started: MainWindow) -> None:
        view = new_page(started)
        choose(view, "movie")
        view.variants.select_variant("gold")
        choose(view, "series")
        assert view.variants.current_variant() == "teal"
        with pytest.raises(KeyError):
            view.variants.select_variant("gold")

    def test_a_click_beside_the_variants_keeps_the_chosen_one(self, started: MainWindow) -> None:
        view = new_page(started)
        choose(view, "movie")
        picker = view.variants
        picker.select_variant("gold")
        QApplication.processEvents()
        beside = QPoint(picker.viewport().width() - 1, picker.viewport().height() - 1)
        assert not picker.indexAt(beside).isValid()
        QTest.mouseClick(picker.viewport(), Qt.MouseButton.LeftButton, pos=beside)
        chosen = picker.item(1)
        assert picker.current_variant() == "gold" and picker.selectedItems() == [chosen]
        control = Qt.KeyboardModifier.ControlModifier
        middle = picker.visualItemRect(chosen).center()
        QTest.mouseClick(picker.viewport(), Qt.MouseButton.LeftButton, control, middle)
        assert picker.selectedItems() == [chosen]

    @pytest.mark.parametrize("by_key", [False, True])
    def test_a_variant_double_clicked_or_entered_creates(
        self, started: MainWindow, by_key: bool
    ) -> None:
        view = new_page(started)
        choose(view, "concert")
        picker = view.variants
        if by_key:
            picker.select_variant("embers")
            QTest.keyClick(picker, Qt.Key.Key_Return)
        else:
            picker.itemDoubleClicked.emit(picker.item(2))
        assert not started._backstage_open()
        chosen = build_template("concert", "embers").menus[0].background.color
        assert chosen != build_template("concert").menus[0].background.color
        assert started.document.project.menus[0].background.color == chosen


class TestNewProject:
    def test_file_new_builds_the_chosen_template(self, qapp: QApplication) -> None:
        window = window_on(qapp, BLANK)
        create(new_page(window), "series")
        assert not window._backstage_open()  # back to the new project
        project = window.document.project
        assert [title.name for title in project.titles][:2] == ["Épisode 1", "Épisode 2"]
        assert not window.document.is_modified
        assert window.open_menu_ids() == [project.menus[0].id]
        assert (
            window.statusBar()
            .currentMessage()
            .startswith("Modèle « Série » : 6 emplacements vidéo à remplir.")
        )
        assert window.act_remove_slots.isEnabled()

    def test_the_chosen_variant_colors_the_new_project(self, qapp: QApplication) -> None:
        window = window_on(qapp, BLANK)
        create(new_page(window), "series", "amber")
        assert window.document.project.menus[0].background.color == "#1C1917FF"

    def test_cancelling_keeps_the_project(self, qapp: QApplication) -> None:
        window = window_on(qapp, "memories")
        window.show()
        qapp.processEvents()  # the shortcuts answer the active window
        before = window.document
        view = new_page(window)
        view.setFocus()
        QTest.keyClick(view, Qt.Key.Key_Escape)
        assert not window._backstage_open()
        assert window.document is before
        close(window)

    def test_unsaved_changes_are_asked_about_after_the_choice(self, qapp: QApplication) -> None:
        window = window_on(qapp, "memories")
        window.document.mark_modified()
        asked: list[str] = []

        def ask() -> QMessageBox.StandardButton:
            asked.append("asked")
            return QMessageBox.StandardButton.Cancel

        window.ask_save_changes = ask
        view = new_page(window)
        assert asked == []  # the page only shows the templates
        create(view, "movie")
        assert asked == ["asked"]
        assert window.document.project.titles[0].name == "Vidéo 1"  # cancelled: still there


class TestFillingSlots:
    def test_videos_fill_the_slots_in_the_order_of_their_names(self, qapp: QApplication) -> None:
        window = window_on(qapp, "series")
        before = snapshot(window.document.project)
        window.add_title_paths([Path("ep10.mkv"), Path("ep2.mkv"), Path("ep1.mkv")])
        titles = window.document.project.titles
        assert [title.source_path for title in titles[:3]] == [
            Path("ep1.mkv"),
            Path("ep2.mkv"),
            Path("ep10.mkv"),
        ]
        assert [title.name for title in titles[:3]] == ["Épisode 1", "Épisode 2", "Épisode 3"]
        assert len(titles) == 6  # nothing added: the buttons already lead to them
        assert window.statusBar().currentMessage() == "3 emplacements remplis — 3 conformes"
        window.document.undo_stack.undo()  # a single step
        assert snapshot(window.document.project) == before

    def test_the_videos_left_over_become_new_titles(self, qapp: QApplication) -> None:
        window = window_on(qapp, "movie")
        window.add_title_paths([Path("a.mkv"), Path("b.mkv")])
        titles = window.document.project.titles
        assert [title.name for title in titles] == ["Film", "b"]
        assert window.statusBar().currentMessage() == (
            "1 emplacement rempli, 1 titre ajouté — 2 conformes"
        )
        assert not window.act_remove_slots.isEnabled()

    def test_choosing_the_video_of_a_slot(self, qapp: QApplication) -> None:
        window = window_on(qapp, "movie")
        film = window.document.project.titles[0]
        asked: list[str] = []

        def choose(name: str) -> Path:
            asked.append(name)
            return Path("mon film.mkv")

        window.choose_video = choose
        window.choose_title_video(film.id)
        assert asked == ["Film"]
        assert film.source_path == Path("mon film.mkv") and film.name == "Film"
        assert len(film.chapters) == 6  # one per button of the chapter menu
        assert validate_project(window.document.project) == []
        assert window.statusBar().currentMessage() == "« Film » : mon film.mkv — ✓ conforme"
        assert window._title_panel.title_id == film.id  # its panel is shown
        window.document.undo_stack.undo()
        assert film.source_path is None and film.chapters == []

    def test_the_pictures_of_the_chapter_cards_follow_the_chapters(
        self, qapp: QApplication
    ) -> None:
        doc = ProjectDocument(build_template("movie"))
        film = doc.project.titles[0]
        path = Path("film.mkv")
        ops.assign_video(doc, film.id, media_import.Analysis(path, conformant(path)))

        def pictures() -> list[int]:
            return [
                button.thumbnail_time_ms
                for menu in doc.project.menus
                for button in menu.buttons()
                if button.thumbnail_title_id == film.id
            ]

        first = pictures()
        assert first == [n * 100_000 + 1000 for n in range(6)]  # six chapters of 100 s
        before = snapshot(doc.project)
        ops.update_chapter(doc, film.id, 1, time_ms=30_000)
        assert pictures() == [first[0], 31_000, *first[2:]]
        doc.undo_stack.undo()  # a single step
        assert snapshot(doc.project) == before
        ops.auto_chapter_title(doc, film.id, 1)  # one a minute
        assert pictures() == [n * 60_000 + 1000 for n in range(6)]
        doc.undo_stack.undo()
        shorter = conformant(path)
        shorter.duration_ms = 420_000  # analyzed again, shorter: chapter 6 starts past its end
        ops.apply_analysis(doc, film.id, shorter)
        assert max(pictures()[:5]) < 420_000 and pictures()[:5] == first[:5]

    def test_the_arrow_of_a_card_chapter_can_be_held(
        self, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        doc = ProjectDocument(build_template("movie"))
        film = doc.project.titles[0]
        path = Path("film.mkv")
        ops.assign_video(doc, film.id, media_import.Analysis(path, conformant(path)))
        menu = doc.project.menus[1]
        [card] = [b for b in menu.buttons() if b.label == "Chapitre 2"]
        panel = PropertiesPanel()
        doc.elementChanged.connect(panel.on_element_changed)
        panel.set_context(doc, menu.id, [card.id])
        editor = panel.findChild(ActionsEditor)
        assert editor is not None
        ranges: list[tuple[int, int]] = []
        # a range set again, even the same one, stops the arrow of the spin box repeating
        monkeypatch.setattr(editor._number, "setRange", lambda *r: ranges.append(r))
        editor._number.setValue(3)  # a step of the arrow; the picture follows
        assert (card.actions[0].chapter_number, card.thumbnail_time_ms) == (3, 201_000)
        assert ranges == []
        shiboken6.delete(panel)

    def test_the_picture_of_a_card_follows_the_chapter_that_it_is_given(
        self, qapp: QApplication
    ) -> None:
        doc = ProjectDocument(build_template("movie"))
        film = doc.project.titles[0]
        path = Path("film.mkv")
        ops.assign_video(doc, film.id, media_import.Analysis(path, conformant(path)))
        menu = doc.project.menus[1]
        [card] = [b for b in menu.buttons() if b.label == "Chapitre 2"]
        panel = PropertiesPanel()
        doc.elementChanged.connect(panel.on_element_changed)
        panel.set_context(doc, menu.id, [card.id])
        editor = panel.findChild(ActionsEditor)
        assert editor is not None
        before = snapshot(doc.project)
        fifth = Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=5)
        editor.changed.emit([fifth])
        assert (card.actions, card.thumbnail_time_ms) == ([fifth], 401_000)
        doc.undo_stack.undo()  # a single step
        assert snapshot(doc.project) == before
        shiboken6.delete(panel)

    def test_chapter_buttons_beyond_the_video_are_reported(
        self, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def short(path: Path) -> MediaInfo:
            info = conformant(path)
            info.duration_ms = 4_000  # too short to cut into ten songs
            return info

        monkeypatch.setattr(media_import, "probe_media", short)
        window = window_on(qapp, "concert")
        window.choose_video = lambda name: Path("court.mkv")
        window.choose_title_video(window.document.project.titles[0].id)
        assert (
            window.statusBar()
            .currentMessage()
            .endswith("des boutons mènent au chapitre 10, la vidéo n'en a que 1")
        )

    def test_cancelling_the_file_dialog_changes_nothing(self, qapp: QApplication) -> None:
        window = window_on(qapp, "movie")
        window.choose_video = lambda name: None
        window.choose_title_video(window.document.project.titles[0].id)
        assert window.document.undo_stack.count() == 0


class TestRemovingSlots:
    def test_unused_slots_and_their_buttons_go_away(self, qapp: QApplication) -> None:
        window = window_on(qapp, "series")
        window.add_title_paths([Path("e1.mkv"), Path("e2.mkv")])
        before = snapshot(window.document.project)
        window.remove_empty_slots()
        project = window.document.project
        assert [title.name for title in project.titles] == ["Épisode 1", "Épisode 2"]
        menu = project.menus[0]
        assert [button.label for button in menu.buttons()] == [
            "Tout lire",
            "Épisode 1",
            "Épisode 2",
        ]
        assert project.titles[1].end_action.kind is ActionKind.JUMP_MENU
        assert [i for i in validate_project(project) if i.severity is Severity.ERROR] == []
        keys = window.act_undo.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        assert keys  # no Edit menu to point to: the message gives the shortcut
        assert window.statusBar().currentMessage() == (
            f"4 emplacements vides retirés, avec 4 boutons qui y menaient ({keys} pour revenir "
            "en arrière)."
        )
        assert not window.act_remove_slots.isEnabled()
        window.document.undo_stack.undo()  # a single step
        assert snapshot(window.document.project) == before

    def test_the_default_button_moves_to_a_button_kept(self, qapp: QApplication) -> None:
        window = window_on(qapp, "series")
        doc = window.document
        menu = doc.project.menus[0]
        menu.default_button_id = next(b.id for b in menu.buttons() if b.label == "Épisode 1")
        for episode in doc.project.titles[1:]:  # episode 1 stays empty
            path = Path(f"{episode.name}.mkv")
            ops.assign_video(doc, episode.id, media_import.Analysis(path, conformant(path)))
        window.remove_empty_slots()
        menu = doc.project.menus[0]
        # "Play all" keeps the episodes that have a video; the button of episode 1 goes
        play_all, *cards = menu.buttons()
        assert [button.label for button in [play_all, *cards]] == [
            "Tout lire",
            *(f"Épisode {number}" for number in range(2, 7)),
        ]
        assert play_all.actions[0].title_ids == [title.id for title in doc.project.titles]
        assert menu.default_button() is play_all

    def test_a_page_left_without_a_video_goes_too(self, qapp: QApplication) -> None:
        window = window_on(qapp, "double-feature")
        window.add_title_paths([Path("film.mkv")])
        before = snapshot(window.document.project)
        window.remove_empty_slots()
        project = window.document.project
        assert [menu.name for menu in project.menus] == ["Menu principal", "Chapitres du film 1"]
        assert [i for i in validate_project(project) if i.severity is Severity.ERROR] == []
        message = window.statusBar().currentMessage()
        # seven buttons led to the second film and its chapters, those of the page included
        assert "avec 7 boutons qui y menaient" in message
        assert "1 menu resté sans vidéo" in message
        window.document.undo_stack.undo()  # a single step
        assert snapshot(window.document.project) == before

    def test_a_menu_can_lose_all_its_buttons(self, qapp: QApplication) -> None:
        window = window_on(qapp, "direct-play")
        project = window.document.project
        window.remove_empty_slots()
        assert project.titles == [] and project.menus[0].buttons() == []
        assert project.menus[0].default_button_id is None
        assert project.first_play.kind is ActionKind.JUMP_MENU  # the movie started the disc
        window.document.undo_stack.undo()
        assert project.first_play.kind is ActionKind.JUMP_TITLE

    def test_nothing_to_remove(self, qapp: QApplication) -> None:
        window = window_on(qapp, BLANK)
        assert not window.act_remove_slots.isEnabled()
        window.remove_empty_slots()
        assert window.statusBar().currentMessage() == "Aucun emplacement vide à retirer."
        assert window.document.undo_stack.count() == 0


class TestAddingSlots:
    """A slot added by hand, to compose a template with more videos than one has."""

    def test_the_button_of_the_titles_adds_a_slot_and_shows_it(self, qapp: QApplication) -> None:
        window = window_on(qapp, "movie")
        before = snapshot(window.document.project)
        sidebar = window._navigation
        sidebar.add_slot_button.click()
        _film, slot = window.document.project.titles
        assert (slot.name, slot.source_path, slot.slideshow) == ("Vidéo 2", None, None)
        assert window._title_panel.title_id == slot.id  # shown, to name it
        assert title_rows(window)[1].data(_SYMBOL) == "○"  # a slot, as those of the templates
        assert sidebar.slots_label.text() == "2 emplacements libres"
        assert window.statusBar().currentMessage().startswith("Emplacement « Vidéo 2 » ajouté")
        window.document.undo_stack.undo()  # a single step
        assert snapshot(window.document.project) == before
        window.document.undo_stack.redo()
        assert window.document.project.titles[1].id == slot.id

    def test_the_videos_added_afterwards_fill_it(self, qapp: QApplication) -> None:
        window = window_on(qapp, BLANK)
        assert window._navigation.remove_slots_button.isHidden()
        window.act_add_slot.trigger()
        window.act_add_slot.trigger()
        assert not window._navigation.remove_slots_button.isHidden()
        slots = [title.id for title in window.document.project.titles]
        window.add_title_paths([Path("b.mkv"), Path("a.mkv")])
        titles = window.document.project.titles
        assert [title.id for title in titles] == slots  # no title added beside them
        assert [(title.name, title.source_path) for title in titles] == [
            ("Vidéo 1", Path("a.mkv")),
            ("Vidéo 2", Path("b.mkv")),
        ]

    @pytest.mark.parametrize("kind", ["titles", ""])  # beside the titles, and beside everything
    def test_the_right_click_beside_the_lists_offers_it(
        self, qapp: QApplication, kind: str
    ) -> None:
        window = window_on(qapp, BLANK)
        menu = QMenu(window)
        fill_context_menu(menu, window._navigation, window.document, kind, "")
        [action] = [a for a in menu.actions() if a.text() == "Ajouter un emplacement vide"]
        action.trigger()
        assert [title.name for title in window.document.project.titles] == ["Vidéo 1"]

    def test_what_is_typed_is_entered_before_the_slot_is_added(self, qapp: QApplication) -> None:
        window = window_on(qapp, "movie")
        window.choose_video = lambda name: Path("film.mkv")
        film = window.document.project.titles[0]
        window.choose_title_video(film.id)
        window.resize(1280, 800)
        window.show()
        window.activateWindow()
        qapp.processEvents()
        table = window._title_panel.chapters.table
        table.setFocus()
        table.setCurrentCell(1, 1)
        table.editItem(table.item(1, 1))
        editor = table.indexWidget(table.currentIndex())
        assert isinstance(editor, QLineEdit)
        editor.selectAll()
        QTest.keyClicks(editor, "Departure")  # QTest types ASCII only
        assert film.chapters[1].name != "Departure"  # not entered yet
        window.add_slot()
        assert film.chapters[1].name == "Departure"
        window.document.undo_stack.undo()  # the slot, not the name
        assert len(window.document.project.titles) == 1
        assert film.chapters[1].name == "Departure"
        close(window)


class TestTreeAndPanel:
    def test_slots_are_marked_in_the_list_of_titles(self, qapp: QApplication) -> None:
        window = window_on(qapp, "movie-bonuses")
        window.add_title_paths([Path("film.mkv")])
        window.resize(1280, 800)
        window.show()
        qapp.processEvents()
        rows = title_rows(window)
        assert [row.data(_SYMBOL) for row in rows] == ["✓", "○", "○", "○"]
        assert [bool(row.data(_SLOT)) for row in rows] == [False, True, True, True]
        assert rows[1].data(_DETAIL) == "menu pop-up · (à choisir)" != rows[0].data(_DETAIL)
        assert "Emplacement libre" in rows[1].toolTip()
        # the dot: what is ready, then the next slot to fill, then the others
        colors = theme()
        assert [title_dot(window, row) for row in range(3)] == [
            colors.success,
            colors.warning,
            colors.faint,
        ]
        sidebar = window._navigation
        assert sidebar.titles_label.text() == "TITRES & VIDÉOS (4)"
        assert not sidebar.slots_label.isHidden()
        assert sidebar.slots_label.text() == "3 emplacements libres"
        assert not sidebar.remove_slots_button.isHidden()
        close(window)

    @pytest.mark.parametrize("language_name", i18n.available_languages())
    def test_the_heading_of_the_titles_is_whole_beside_its_buttons(
        self, qapp: QApplication, language: None, language_name: str, wider_font: None
    ) -> None:
        """With free slots it has four buttons, and the narrowest window cut the count of the
        videos, in Spanish, French and English.
        """
        assert i18n.install(language_name) == language_name
        window = window_on(qapp, "movie-bonuses")
        window.add_title_paths([Path("film.mkv")])
        window.show()
        window.resize(window.minimumSizeHint())
        qapp.processEvents()
        sidebar = window._navigation
        assert not sidebar.remove_slots_button.isHidden()
        label = sidebar.titles_label
        flags = Qt.TextFlag.TextWordWrap.value if label.wordWrap() else 0
        room = label.contentsRect()
        area = QRect(0, 0, room.width(), 1000)
        needed = label.fontMetrics().boundingRect(area, flags, label.text())
        assert needed.width() <= room.width() and needed.height() <= room.height(), (
            label.text(),
            needed.size(),
            room.size(),
        )
        close(window)

    def test_a_double_click_on_a_slot_asks_for_its_video(self, qapp: QApplication) -> None:
        window = window_on(qapp, "memories")
        window.choose_video = lambda name: Path(f"{name}.mkv")
        listing = window._navigation.video_list
        listing.itemDoubleClicked.emit(listing.item(2))
        assert window.document.project.titles[2].source_path == Path("Vidéo 3.mkv")
        # a title that has its video only shows its panel
        window.choose_video = lambda name: pytest.fail("no file dialog expected")
        listing.itemDoubleClicked.emit(listing.item(2))

    def test_the_title_panel_chooses_or_replaces_the_video(self, qapp: QApplication) -> None:
        window = window_on(qapp, "movie")
        film = window.document.project.titles[0]
        window.show_title(film.id)
        panel = window._title_panel
        assert panel.video_button.text() == "Choisir la vidéo…"
        assert panel.source_label.text() == "aucun pour l'instant"
        assert panel.status_label.text() == "○ vidéo à choisir"
        assert not panel.report_button.isEnabled() and not panel.analyze_button.isEnabled()
        window.choose_video = lambda name: Path("film.mkv")
        panel.video_button.click()
        assert film.source_path == Path("film.mkv")
        assert panel.video_button.text() == "Remplacer la vidéo…"
        assert panel.report_button.isEnabled()


def test_menu_preview_shows_the_default_button_selected(qapp: QApplication) -> None:
    menu = build_template("memories").menus[0]
    full = render_menu_preview(menu)
    assert (full.width(), full.height()) == (1920, 1080)
    small = render_menu_preview(menu, 480)
    assert (small.width(), small.height()) == (480, 270)
    first, second = menu.buttons()[:2]  # the first one is the default: coral when selected
    inside = 40, first.rect.height - 8  # under the picture that the card shows
    assert full.pixelColor(first.rect.x + inside[0], first.rect.y + inside[1]).name() == "#e07a5f"
    second_inside = full.pixelColor(second.rect.x + inside[0], second.rect.y + inside[1])
    assert second_inside.name() != "#e07a5f"


def test_a_template_opens_unmodified(qapp: QApplication) -> None:
    window = window_on(qapp, "concert")
    assert not window.document.is_modified
    assert "Nouveau projet" in window.windowTitle()
