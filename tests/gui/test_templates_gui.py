"""Templates and video slots in the interface: start dialog and the variants it offers, filling,
choosing, removing.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QTreeWidgetItem

from bdstyler.core import media_import
from bdstyler.core.project_io import project_to_dict
from bdstyler.core.templates import BLANK, build_template, templates
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.menu_raster import render_menu_preview
from bdstyler.gui.template_dialog import (
    PREVIEW_SIZE,
    VARIANT_SIZE,
    StartChoice,
    TemplateDialog,
)
from bdstyler.models import (
    FPS_23_976,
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
    win.choose_start = lambda startup: pytest.fail("start dialog not expected")
    return win


def snapshot(project: Project) -> dict[str, object]:
    return project_to_dict(project)


def tree_items(window: MainWindow) -> list[QTreeWidgetItem]:
    root = window._tree.topLevelItem(0)  # internal detail of the window: the titles
    assert root is not None
    return [root.child(row) for row in range(root.childCount())]


class TestStartDialog:
    def test_every_template_is_shown_the_empty_project_first(self, qapp: QApplication) -> None:
        dialog = TemplateDialog()
        assert dialog.template_keys() == [template.key for template in templates()]
        assert dialog.current_template() == BLANK
        icon = dialog.gallery.item(1).icon()
        assert not icon.isNull() and icon.availableSizes()[0] == PREVIEW_SIZE
        assert dialog.recent_list is None and dialog.open_button is None
        assert dialog.windowTitle() == "Nouveau projet"

    def test_the_details_say_what_the_template_holds(self, qapp: QApplication) -> None:
        dialog = TemplateDialog()
        dialog.select_template("movie-bonuses")
        assert dialog.details_title.text() == "Film et bonus"
        text = dialog.details.text()
        assert "dans un cadre élégant" in text
        assert "4 emplacements vidéo : Film ; Bonus 1 ; Bonus 2 ; Bonus 3" in text
        assert "3 menus : Menu principal ; Chapitres ; Bonus" in text
        dialog.select_template("memories")
        assert "8 emplacements vidéo : de « Vidéo 1 » à « Vidéo 8 »" in dialog.details.text()
        with pytest.raises(KeyError):
            dialog.select_template("nope")

    def test_create_chooses_the_current_template(self, qapp: QApplication) -> None:
        dialog = TemplateDialog()
        dialog.select_template("series")
        dialog.create_button.click()
        assert dialog.result() == TemplateDialog.DialogCode.Accepted
        assert dialog.choice() == StartChoice(template="series", variant="teal")

    def test_a_double_click_chooses_too(self, qapp: QApplication) -> None:
        dialog = TemplateDialog()
        dialog.gallery.itemDoubleClicked.emit(dialog.gallery.item(2))
        assert dialog.choice() == StartChoice(template=dialog.template_keys()[2], variant="navy")

    def test_the_empty_project_has_no_variant(self, qapp: QApplication) -> None:
        dialog = TemplateDialog()
        assert dialog.variants.isHidden() and dialog.variants.count() == 0
        dialog.create_button.click()
        assert dialog.choice() == StartChoice(template=BLANK)

    def test_the_variants_of_a_template_are_previewed_beside_it(self, qapp: QApplication) -> None:
        dialog = TemplateDialog()
        dialog.select_template("movie")
        picker = dialog.variants
        assert not picker.isHidden() and picker.variant_keys() == ["red", "gold", "midnight"]
        assert [picker.item(row).text() for row in range(3)] == ["Rouge", "Or", "Bleu nuit"]
        assert picker.current_variant() == "red"
        for row, variant in enumerate(picker.variant_keys()):
            icon = picker.item(row).icon()
            assert icon.availableSizes()[0] == VARIANT_SIZE
            picture = icon.pixmap(VARIANT_SIZE).toImage()
            background = build_template("movie", variant).menus[0].background.color
            shown = picture.pixelColor(10, VARIANT_SIZE.height() // 2).name()
            assert shown == background[:7].lower()
            # the chosen one keeps its colors: no tint over it
            chosen = icon.pixmap(VARIANT_SIZE, icon.Mode.Selected).toImage()
            assert chosen == picture

    def test_the_chosen_variant_goes_with_the_choice(self, qapp: QApplication) -> None:
        dialog = TemplateDialog()
        dialog.select_template("wedding")
        dialog.variants.select_variant("sage")
        dialog.create_button.click()
        assert dialog.choice() == StartChoice(template="wedding", variant="sage")

    @pytest.mark.parametrize("by_key", [False, True])
    def test_a_variant_double_clicked_or_entered_creates(
        self, qapp: QApplication, by_key: bool
    ) -> None:
        dialog = TemplateDialog()
        dialog.select_template("concert")
        picker = dialog.variants
        if by_key:
            picker.select_variant("embers")
            QTest.keyClick(picker, Qt.Key.Key_Return)
        else:
            picker.itemDoubleClicked.emit(picker.item(2))
        assert dialog.result() == TemplateDialog.DialogCode.Accepted
        assert dialog.choice() == StartChoice(template="concert", variant="embers")

    def test_another_template_starts_with_its_usual_colors(self, qapp: QApplication) -> None:
        dialog = TemplateDialog()
        dialog.select_template("movie")
        dialog.variants.select_variant("gold")
        dialog.select_template("series")
        assert dialog.variants.current_variant() == "teal"
        with pytest.raises(KeyError):
            dialog.variants.select_variant("gold")

    def test_a_click_beside_the_variants_keeps_the_chosen_one(self, qapp: QApplication) -> None:
        dialog = TemplateDialog()
        dialog.show()
        dialog.select_template("movie")
        picker = dialog.variants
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
        dialog.close()

    def test_at_startup_the_recent_projects_and_opening_come_along(
        self, qapp: QApplication, tmp_path: Path
    ) -> None:
        recent = [tmp_path / "a.bdstyler", tmp_path / "b.bdstyler"]
        dialog = TemplateDialog(startup=True, recent=recent)
        assert dialog.windowTitle() == "Bienvenue dans BDStyler"
        assert dialog.recent_list is not None and dialog.recent_list.count() == 2
        dialog.recent_list.itemActivated.emit(dialog.recent_list.item(1))
        assert dialog.choice() == StartChoice(path=recent[1])
        dialog.create_button.click()  # Enter goes on to the default button: the choice stays
        assert dialog.choice() == StartChoice(path=recent[1])

    def test_the_tooltip_of_a_recent_project_shows_its_path_as_written(
        self, qapp: QApplication
    ) -> None:
        path = Path("<b>Films</b>", "<1>.bdstyler")
        dialog = TemplateDialog(startup=True, recent=[path])
        assert dialog.recent_list is not None
        document = QTextDocument()
        document.setHtml(dialog.recent_list.item(0).toolTip())
        assert document.toPlainText() == str(path)

    def test_open_a_project(self, qapp: QApplication) -> None:
        dialog = TemplateDialog(startup=True)
        assert dialog.recent_list is None  # no recent project: no list
        assert dialog.open_button is not None
        dialog.open_button.click()
        assert dialog.choice() == StartChoice(browse=True)

    def test_cancel_chooses_nothing(self, qapp: QApplication) -> None:
        dialog = TemplateDialog()
        dialog.reject()
        assert dialog.choice() is None


class TestNewProject:
    def test_file_new_builds_the_chosen_template(self, qapp: QApplication) -> None:
        window = window_on(qapp, BLANK)
        asked: list[bool] = []

        def choose(startup: bool) -> StartChoice:
            asked.append(startup)
            return StartChoice(template="series")

        window.choose_start = choose
        window.new_project()
        assert asked == [False]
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
        window.choose_start = lambda startup: StartChoice(template="series", variant="amber")
        window.new_project()
        assert window.document.project.menus[0].background.color == "#1C1917FF"

    def test_cancelling_keeps_the_project(self, qapp: QApplication) -> None:
        window = window_on(qapp, "memories")
        before = window.document
        window.choose_start = lambda startup: None
        window.new_project()
        assert window.document is before

    def test_unsaved_changes_are_asked_about_after_the_choice(self, qapp: QApplication) -> None:
        window = window_on(qapp, "memories")
        window.document.mark_modified()
        window.choose_start = lambda startup: StartChoice(template="movie")
        asked: list[str] = []

        def ask() -> QMessageBox.StandardButton:
            asked.append("asked")
            return QMessageBox.StandardButton.Cancel

        window.ask_save_changes = ask
        window.new_project()
        assert asked == ["asked"]
        assert window.document.project.titles[0].name == "Vidéo 1"  # cancelled: still there

    def test_the_start_dialog_can_open_a_recent_project(
        self, qapp: QApplication, tmp_path: Path
    ) -> None:
        window = window_on(qapp, BLANK)
        target = tmp_path / "p.bdstyler"
        assert window.save_to(target)
        window.set_document(ProjectDocument(build_template("concert")))
        window.ask_missing_folder = lambda missing, note: None
        window.choose_start = lambda startup: StartChoice(path=target)
        window.show_start_dialog()
        assert window.document.path == target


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
        assert window.statusBar().currentMessage() == (
            "4 emplacements vides retirés, avec 4 boutons qui y menaient "
            "(Édition → Annuler pour revenir en arrière)."
        )
        assert not window.act_remove_slots.isEnabled()
        window.document.undo_stack.undo()  # a single step
        assert snapshot(window.document.project) == before

    def test_the_default_button_moves_to_a_button_kept(self, qapp: QApplication) -> None:
        window = window_on(qapp, "series")
        doc = window.document
        for episode in doc.project.titles[1:]:  # episode 1 stays empty
            path = Path(f"{episode.name}.mkv")
            ops.assign_video(doc, episode.id, media_import.Analysis(path, conformant(path)))
        window.remove_empty_slots()
        menu = doc.project.menus[0]
        # "Play all" started the removed episode 1: it goes with it
        assert [button.label for button in menu.buttons()] == [
            f"Épisode {number}" for number in range(2, 7)
        ]
        assert menu.default_button() is menu.buttons()[0]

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


class TestTreeAndPanel:
    def test_slots_are_marked_in_the_tree(self, qapp: QApplication) -> None:
        window = window_on(qapp, "movie-bonuses")
        window.add_title_paths([Path("film.mkv")])
        items = tree_items(window)
        assert [item.text(0)[:2] for item in items] == ["✓ ", "○ ", "○ ", "○ "]
        assert items[1].font(0).italic() and not items[0].font(0).italic()
        assert "Emplacement libre" in items[1].toolTip(0)
        root = window._tree.topLevelItem(0)
        assert root is not None and root.text(0) == "Titres (4) — 3 emplacements libres"

    def test_a_double_click_on_a_slot_asks_for_its_video(self, qapp: QApplication) -> None:
        window = window_on(qapp, "memories")
        window.choose_video = lambda name: Path(f"{name}.mkv")
        window._tree.itemDoubleClicked.emit(tree_items(window)[2], 0)
        assert window.document.project.titles[2].source_path == Path("Vidéo 3.mkv")
        # a title that has its video only shows its panel
        window.choose_video = lambda name: pytest.fail("no file dialog expected")
        window._tree.itemDoubleClicked.emit(tree_items(window)[2], 0)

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
    inside = first.rect.x + 30, first.rect.y + 10
    assert full.pixelColor(*inside).name() == "#e07a5f"
    assert full.pixelColor(second.rect.x + 30, second.rect.y + 10).name() != "#e07a5f"


def test_a_template_opens_unmodified(qapp: QApplication) -> None:
    window = window_on(qapp, "concert")
    assert not window.document.is_modified
    assert "Nouveau projet" in window.windowTitle()
