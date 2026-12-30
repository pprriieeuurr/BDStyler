"""The dialog that asks how the chapter menu of a title is made (issue 16, since 2.2.0): what it
offers and starts from, the sentence that says what the grid makes, the warning about a page with
many buttons, what it returns, how the window runs and frees it, and that it holds on a small
screen in every language. The pages themselves: ``tests/core/test_chapter_menus*.py``.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QRect
from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QLabel, QWidget

from bdstyler import i18n
from bdstyler.core.chapter_menu_update import plan_update
from bdstyler.core.chapter_menus import ChapterMenuOptions
from bdstyler.core.chapter_series import apply_generation, plan_generation
from bdstyler.core.menu_scaling import scaled_menu
from bdstyler.core.thumbnail_area import label_font
from bdstyler.gui import operations as ops
from bdstyler.gui import screen_fit
from bdstyler.gui.chapter_menu_dialog import PLAYED_BUTTONS, ChapterMenuDialog, most_buttons
from bdstyler.gui.chapter_menu_ops import qt_measure
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.models import (
    MAX_COLUMNS,
    MAX_ROWS,
    Background,
    BackgroundKind,
    Button,
    MenuResolution,
    Project,
    Title,
    VideoFormat,
    pages_of,
    reading_order,
)

from ..core.chapter_menus_support import chapter_buttons, film, project_of

Make = Callable[..., ChapterMenuDialog]
LANGUAGES = i18n.available_languages()
#: The entry of "Retour mène à" for pages that are the disc's menu.
NONE = "Aucun : les pages sont le menu du disque"
#: Where the names can go.
PLACES = ["inside", "below", "right", "left", "above"]


def world(chapters: int = 13, *, first_ms: int = 0, extra_menus: int = 0) -> tuple[Project, Title]:
    """A project of a film of ``chapters`` chapters, the first at ``first_ms``."""
    title = film(chapters, first_ms=first_ms, duration_ms=2_000_000)
    return project_of(title, extra_menus=extra_menus), title


@pytest.fixture
def make(qapp: QApplication) -> Iterator[Make]:
    """``make(chapters, first_ms=0, extra_menus=0)``: the dialog on a project of a film."""
    made: list[ChapterMenuDialog] = []

    def build(chapters: int = 13, **kwargs: int) -> ChapterMenuDialog:
        project, title = world(chapters, **kwargs)
        dialog = ChapterMenuDialog(project, title)
        made.append(dialog)
        return dialog

    yield build
    for dialog in made:
        if shiboken6.isValid(dialog):
            shiboken6.delete(dialog)


def shown(dialog: ChapterMenuDialog) -> ChapterMenuDialog:
    """``dialog``, shown, with the events of its layout handled."""
    dialog.show()
    for _ in range(10):
        QApplication.processEvents()
    return dialog


def seen(dialog: ChapterMenuDialog, label: QLabel) -> bool:
    """Whether ``label`` shows in ``dialog``."""
    return label.isVisibleTo(dialog)


def choose(dialog: ChapterMenuDialog, place: str) -> None:
    """Pictures on the buttons, and their names at ``place``."""
    dialog.thumbnails.setChecked(True)
    dialog.labels.setCurrentIndex(dialog.labels.findData(place))


def widen_borders(project: Project, width: int = 20) -> None:
    """The buttons of the main menu get a border ``width`` pixels wide: with 20 of them, a grid of
    5 by 4 leaves no room for names apart from their pictures.
    """
    main = project.main_menu()
    assert main is not None
    for button in main.buttons():
        for state in (button.style.normal, button.style.selected, button.style.activated):
            state.border_width = width


class TestWhereTheNamesGo:
    def test_the_choice_waits_for_the_pictures(self, make: Make) -> None:
        dialog = make()
        [caption] = [one for one in dialog.findChildren(QLabel) if one.buddy() is dialog.labels]
        assert not dialog.labels.isEnabled() and not caption.isEnabled()
        assert dialog.options().label_place == "inside"
        dialog.thumbnails.setChecked(True)
        assert dialog.labels.isEnabled() and caption.isEnabled()
        assert dialog.options().label_place == "inside"  # what it starts with
        dialog.labels.setCurrentIndex(dialog.labels.findData("below"))
        assert dialog.options().label_place == "below"
        dialog.thumbnails.setChecked(False)  # the choice stays, and says nothing without them
        assert not dialog.labels.isEnabled() and not caption.isEnabled()
        assert dialog.options().label_place == "inside"
        dialog.thumbnails.setChecked(True)
        assert dialog.options().label_place == "below"

    def test_it_lists_inside_the_button_first_then_each_side(self, make: Make) -> None:
        box = make().labels
        assert [(box.itemText(i), box.itemData(i)) for i in range(box.count())] == [
            ("Dans le bouton", "inside"),
            ("Dessous", "below"),
            ("À droite", "right"),
            ("À gauche", "left"),
            ("Au-dessus", "above"),
        ]

    @pytest.mark.parametrize("place", PLACES)
    def test_each_entry_is_what_the_pages_are_made_with(self, make: Make, place: str) -> None:
        dialog = make()
        choose(dialog, place)
        expected = ChapterMenuOptions(thumbnails=True, label_place=place)  # type: ignore[arg-type]
        assert dialog.options() == expected

    def test_it_says_when_there_is_no_room_for_the_names(self, qapp: QApplication) -> None:
        project, title = world()
        widen_borders(project)
        dialog = ChapterMenuDialog(project, title)
        try:
            dialog.columns.setValue(5)
            dialog.rows.setValue(4)
            assert not seen(dialog, dialog.no_room)  # nothing asked apart yet
            choose(dialog, "below")
            assert seen(dialog, dialog.no_room)
            dialog.columns.setValue(2)
            dialog.rows.setValue(1)  # high cells: there is room
            assert not seen(dialog, dialog.no_room)
            dialog.rows.setValue(4)
            assert seen(dialog, dialog.no_room)
            dialog.thumbnails.setChecked(False)
            assert not seen(dialog, dialog.no_room)
            choose(dialog, "inside")
            assert not seen(dialog, dialog.no_room)
            assert len(project.menus) == 1  # asking makes no page
        finally:
            shiboken6.delete(dialog)


class TestWhatItOffers:
    def test_it_starts_from_the_grid_of_the_templates_and_the_main_menu(self, make: Make) -> None:
        dialog = make(13, extra_menus=2)
        assert (dialog.columns.value(), dialog.rows.value()) == (3, 2)
        assert dialog.back.currentIndex() == 0 and dialog.back.itemText(0) == "Menu principal"
        assert not dialog.thumbnails.isChecked()
        assert dialog.options() == ChapterMenuOptions()

    def test_the_grid_cannot_go_beyond_what_the_generator_takes(self, make: Make) -> None:
        dialog = make()
        dialog.columns.setValue(99)
        dialog.rows.setValue(99)
        assert (dialog.columns.value(), dialog.rows.value()) == (MAX_COLUMNS, MAX_ROWS)
        dialog.columns.setValue(-4)
        dialog.rows.setValue(0)
        assert (dialog.columns.value(), dialog.rows.value()) == (1, 1)
        assert dialog.options() == ChapterMenuOptions(columns=1, rows=1)

    def test_the_menus_to_go_back_to_are_the_main_menu_then_each_menu(
        self, qapp: QApplication
    ) -> None:
        project, title = world(13, extra_menus=2)
        dialog = ChapterMenuDialog(project, title)
        try:
            listed = [dialog.back.itemText(i) for i in range(dialog.back.count())]
            assert listed == ["Menu principal", *[menu.name for menu in project.menus], NONE]
            assert [menu.name for menu in project.menus] == ["Menu principal", "Menu 2", "Menu 3"]
        finally:
            shiboken6.delete(dialog)

    def test_the_menu_chosen_is_the_one_that_back_leads_to(self, qapp: QApplication) -> None:
        project, title = world(13, extra_menus=2)
        dialog = ChapterMenuDialog(project, title)
        try:
            assert dialog.options().back_menu_id is None
            dialog.back.setCurrentIndex(3)
            assert dialog.options().back_menu_id == project.menus[2].id
            dialog.back.setCurrentIndex(1)  # the main menu, named
            assert dialog.options().back_menu_id == project.menus[0].id
            dialog.back.setCurrentIndex(0)  # the main menu, whichever it is
            assert dialog.options().back_menu_id is None
        finally:
            shiboken6.delete(dialog)

    def test_the_options_are_those_of_the_grid_the_menu_and_the_pictures(self, make: Make) -> None:
        dialog = make(13)
        dialog.columns.setValue(2)
        dialog.rows.setValue(3)
        dialog.thumbnails.setChecked(True)
        assert dialog.options() == ChapterMenuOptions(columns=2, rows=3, thumbnails=True)

    def test_what_it_returns_cannot_be_changed(self, make: Make) -> None:
        options = make().options()
        with pytest.raises(dataclasses.FrozenInstanceError):
            options.columns = 4  # type: ignore[misc]

    def test_it_has_no_choice_of_the_menu_to_take_the_look_from(self, make: Make) -> None:
        assert make().options().style_from is None


def stand_alone(dialog: ChapterMenuDialog) -> ChapterMenuDialog:
    """``dialog`` with the pages that are the disc's menu chosen."""
    dialog.back.setCurrentIndex(dialog.back.count() - 1)
    assert dialog.standalone
    return dialog


class TestPagesThatAreTheDiscsMenu:
    def test_the_choice_gives_stand_alone_pages(self, make: Make) -> None:
        dialog = stand_alone(make(13))
        assert dialog.back.currentText() == NONE
        assert dialog.options() == ChapterMenuOptions(standalone=True)

    def test_it_is_chosen_to_start_with_when_the_main_menu_is_a_chapter_page(
        self, qapp: QApplication
    ) -> None:
        first, second = film(7, name="A"), film(7, name="B")
        project = project_of(first, second)
        apply_generation(
            project, plan_generation(project, first.id, ChapterMenuOptions(standalone=True))
        )
        dialog = ChapterMenuDialog(project, second)
        try:
            assert dialog.back.currentText() == NONE
            assert dialog.options() == ChapterMenuOptions(standalone=True)
            assert not dialog.kept_menu.isVisibleTo(dialog)
        finally:
            shiboken6.delete(dialog)

    def test_it_says_that_the_main_menu_stays_and_that_nothing_will_lead_to_it(
        self, make: Make
    ) -> None:
        dialog = shown(make(13))
        assert not seen(dialog, dialog.kept_menu)
        stand_alone(dialog)
        assert seen(dialog, dialog.kept_menu)
        assert "« Menu principal »" in dialog.kept_menu.text()
        assert "plus rien n'y mènera" in dialog.kept_menu.text()
        assert "aucun bouton n'est à placer" in dialog.notes.text()
        dialog.back.setCurrentIndex(0)
        assert not seen(dialog, dialog.kept_menu)
        assert "Aucun bouton ne mène encore" in dialog.notes.text()

    def test_an_empty_main_menu_is_not_warned_about(self, qapp: QApplication) -> None:
        title = film(13)
        project = Project.new()  # its main menu is empty: it goes
        project.add_title(title)
        dialog = shown(ChapterMenuDialog(project, title))
        try:
            stand_alone(dialog)
            assert not seen(dialog, dialog.kept_menu)
        finally:
            shiboken6.delete(dialog)

    def test_a_project_without_a_menu_offers_only_the_disc_menu(self, qapp: QApplication) -> None:
        title = film(13)
        project = project_of(title)
        project.menus.clear()
        project.top_menu_id = None
        dialog = ChapterMenuDialog(project, title)
        try:
            assert [dialog.back.itemText(i) for i in range(dialog.back.count())] == [NONE]
            assert dialog.options() == ChapterMenuOptions(standalone=True)
        finally:
            shiboken6.delete(dialog)

    def test_the_warning_counts_no_retour(self, make: Make) -> None:
        dialog = shown(make(40))
        dialog.columns.setValue(3)
        dialog.rows.setValue(4)  # 12 chapter buttons, "Précédent" and "Suivant": 14
        stand_alone(dialog)
        assert seen(dialog, dialog.warning) and "14 boutons" in dialog.warning.text()

    def test_most_buttons_counts_what_the_pages_have(self) -> None:
        assert most_buttons(4, 6, back=False) == 4
        assert most_buttons(7, 6, back=False) == 7  # 6 and "Suivant"
        assert most_buttons(13, 6, back=False) == 8  # the middle page: 6 and the two
        assert most_buttons(4, 6, back=False, before=True) == 5  # "Précédent" to another title
        assert most_buttons(4, 6, back=False, before=True, after=True) == 6


class TestWhatItSays:
    def test_the_sentence_says_how_many_pages_the_grid_makes(self, make: Make) -> None:
        dialog = make(13)
        assert dialog.summary.text() == (
            "13 chapitres : 3 pages, avec 6 boutons de chapitre au plus chacune."
        )
        dialog.columns.setValue(2)
        dialog.rows.setValue(2)
        assert dialog.pages == 4 and "4 pages" in dialog.summary.text()
        dialog.columns.setValue(5)
        dialog.rows.setValue(4)
        assert dialog.pages == 1
        assert dialog.summary.text() == (
            "13 chapitres : 1 page, avec 20 boutons de chapitre au plus."
        )

    def test_the_start_of_the_title_counts_as_a_button_of_the_grid(self, make: Make) -> None:
        late = shown(make(6, first_ms=4_000))  # 6 chapters and the start: 7 buttons
        assert late.pages == 2
        assert seen(late, late.start_note) and "Depuis le début" in late.start_note.text()
        from_start = shown(make(6))
        assert from_start.pages == 1
        assert not seen(from_start, from_start.start_note)

    def test_it_says_that_nothing_leads_to_the_pages_yet(self, make: Make) -> None:
        text = make().notes.text()
        assert "Aucun bouton ne mène encore" in text and "Aller à un menu" in text

    def test_the_pictures_of_the_video_are_said_not_to_be_tried_on_a_player(
        self, make: Make
    ) -> None:
        dialog = make()
        assert dialog.thumbnails.text().replace("&", "") == (
            "Une image de la vidéo sur chaque bouton (expérimental)"
        )
        assert "pas encore essayé sur un lecteur" in dialog.thumbnails.toolTip()

    def test_a_page_with_more_buttons_than_a_player_was_tried_with_is_warned(
        self, make: Make
    ) -> None:
        dialog = shown(make(40))
        assert PLAYED_BUTTONS == 12
        assert not seen(dialog, dialog.warning)  # 3 x 2 and the three buttons of navigation
        dialog.columns.setValue(3)
        dialog.rows.setValue(3)  # 9 and 3: 12, the number that was played
        assert not seen(dialog, dialog.warning)
        dialog.rows.setValue(4)  # 12 and 3
        assert seen(dialog, dialog.warning)
        assert "15 boutons" in dialog.warning.text() and "12" in dialog.warning.text()
        dialog.columns.setValue(1)
        assert not seen(dialog, dialog.warning)

    def test_a_page_alone_is_judged_by_its_own_buttons(self, make: Make) -> None:
        dialog = shown(make(4))
        dialog.columns.setValue(5)
        dialog.rows.setValue(4)  # 20 places, but 4 chapters on one page, and "Retour"
        assert not seen(dialog, dialog.warning)

    def test_most_buttons_counts_the_navigation_of_the_fullest_page(self) -> None:
        assert most_buttons(4, 6) == 5  # the chapters and "Retour"
        assert most_buttons(6, 6) == 7
        assert most_buttons(7, 6) == 8  # the first page: 6, "Suivant" and "Retour"
        assert most_buttons(13, 6) == 9  # the page in the middle has the three of navigation
        assert most_buttons(12, 6) == 8  # two pages: none has both neighbors
        assert most_buttons(2, 20) == 3
        assert most_buttons(100, 20) == 23


class TestTheKeys:
    @pytest.mark.parametrize("name", LANGUAGES)
    def test_no_two_fields_share_an_access_key(self, make: Make, language: None, name: str) -> None:
        i18n.install(name)
        dialog = make(13)
        texts = [label.text() for label in dialog.findChildren(QLabel)]
        texts += [box.text() for box in dialog.findChildren(QCheckBox)]
        texts.append(dialog.accept_button.text())
        keys = [text[text.index("&") + 1].lower() for text in texts if "&" in text]
        assert len(keys) >= 5, (name, texts)
        assert len(keys) == len(set(keys)), (name, keys)


class TestInTheWindow:
    @pytest.fixture
    def window(self, qapp: QApplication) -> MainWindow:
        title = film(13, duration_ms=2_000_000)
        win = MainWindow(ProjectDocument(project_of(title)), restore_state=False)
        win.resize(1400, 850)
        win.show()
        qapp.processEvents()
        return win

    def ask(
        self,
        window: MainWindow,
        monkeypatch: pytest.MonkeyPatch,
        result: QDialog.DialogCode,
        edit: Callable[[ChapterMenuDialog], None] = lambda dialog: None,
    ) -> tuple[ChapterMenuOptions | None, list[ChapterMenuDialog]]:
        """What ``ask_chapter_menu`` answers when the dialog is closed with ``result``, and the
        dialogs that it ran (none of them is really run)."""
        ran: list[ChapterMenuDialog] = []

        def run(dialog: ChapterMenuDialog) -> QDialog.DialogCode:
            ran.append(dialog)
            edit(dialog)
            return result

        monkeypatch.setattr(ChapterMenuDialog, "exec", run)
        title = window.document.project.titles[0]
        return window.ask_chapter_menu(window.document.project, title), ran

    @staticmethod
    def freed(dialog: ChapterMenuDialog) -> bool:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        return not shiboken6.isValid(dialog)

    def test_ok_gives_what_was_chosen_and_the_dialog_is_freed(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def edit(dialog: ChapterMenuDialog) -> None:
            dialog.columns.setValue(2)
            dialog.thumbnails.setChecked(True)

        options, ran = self.ask(window, monkeypatch, QDialog.DialogCode.Accepted, edit)
        assert options == ChapterMenuOptions(columns=2, thumbnails=True)
        [dialog] = ran
        assert self.freed(dialog)

    def test_cancel_gives_nothing_and_the_dialog_is_freed(
        self, window: MainWindow, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        options, ran = self.ask(window, monkeypatch, QDialog.DialogCode.Rejected)
        assert options is None
        [dialog] = ran
        assert self.freed(dialog)

    def test_the_window_asks_through_a_function_that_a_test_replaces(
        self, window: MainWindow
    ) -> None:
        asked: list[Title] = []

        def answer(project: Project, title: Title) -> ChapterMenuOptions:
            asked.append(title)
            return ChapterMenuOptions(columns=1, rows=1)

        window.ask_chapter_menu = answer
        title = window.document.project.titles[0]
        window.request_chapter_menu(title.id)
        assert asked == [title]
        assert len(window.document.project.menus) == 1 + 13  # a page for each chapter


def side(button: Button) -> str:
    """Where the name of ``button`` is, from its picture."""
    label = button.active_label()
    if label is None:
        return "inside"
    if label.y >= button.rect.bottom:
        return "below"
    if label.bottom <= button.rect.y:
        return "above"
    return "right" if label.x >= button.rect.right else "left"


class TestThroughTheWindow:
    @pytest.mark.parametrize("resolution", list(MenuResolution))
    @pytest.mark.parametrize("place", PLACES)
    def test_the_names_go_where_they_were_asked_and_stay_there_after_an_update(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        place: str,
        resolution: MenuResolution,
    ) -> None:
        title = film(13, duration_ms=2_000_000, names=("Le début", "Arrivée à Lisbonne"))
        project = project_of(title)
        if resolution is MenuResolution.HD_720:
            project.disc.video_format = VideoFormat.HD_720
            project.menus = [scaled_menu(menu, resolution) for menu in project.menus]
        window = MainWindow(ProjectDocument(project), restore_state=False)
        window.resize(1400, 850)
        window.show()
        qapp.processEvents()

        def run(dialog: ChapterMenuDialog) -> QDialog.DialogCode:
            choose(dialog, place)
            return QDialog.DialogCode.Accepted

        monkeypatch.setattr(ChapterMenuDialog, "exec", run)

        def chapter_buttons_of_the_pages() -> list[Button]:
            pages = reading_order(pages_of(window.document.project, title.id))
            assert all(page.resolution is resolution for page in pages)
            return [button for page in pages for button in chapter_buttons(page)]

        window.request_chapter_menu(title.id)  # asks, and makes the pages
        made = chapter_buttons_of_the_pages()
        assert len(made) == 13 and {side(button) for button in made} == {place}
        if place != "inside":  # its plates hold the letters: none is drawn smaller
            assert [label_font(b).size for b in made] == [b.font.size for b in made]
        ops.add_chapter(window.document, title.id, 1_990_000)
        window.request_chapter_menu(title.id)  # an update, which asks nothing
        found = chapter_buttons_of_the_pages()
        assert len(found) == 14 and {side(button) for button in found} == {place}
        assert found[-1].label_rect == found[0].label_rect
        assert plan_update(window.document.project, title.id, measure=qt_measure()).is_empty


class TestOnASmallScreen:
    @pytest.mark.parametrize("name", LANGUAGES)
    def test_it_holds_in_every_language(
        self,
        make: Make,
        language: None,
        on_screen: Callable[[QRect], None],
        name: str,
    ) -> None:
        i18n.install(name)
        small = QRect(0, 0, 1024, 536)
        on_screen(small)
        dialog = make(13, first_ms=4_000)
        dialog.columns.setValue(5)
        dialog.rows.setValue(4)  # the warning shows too: the most the dialog says
        shown(dialog)
        allowed = screen_fit.room(small)
        assert dialog.width() <= allowed.width() and dialog.height() <= allowed.height()
        assert dialog.minimumSizeHint().height() <= allowed.height()
        assert small.contains(dialog.frameGeometry())

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_nothing_is_cut_off(
        self, make: Make, language: None, on_screen: Callable[[QRect], None], name: str
    ) -> None:
        i18n.install(name)
        on_screen(QRect(0, 0, 1920, 1040))
        dialog = make(13, first_ms=4_000)
        dialog.columns.setValue(5)
        dialog.rows.setValue(4)
        shown(dialog)
        for label in (dialog.summary, dialog.warning, dialog.start_note, dialog.notes):
            assert seen(dialog, label), label.text()
            assert label.heightForWidth(label.width()) <= label.height(), label.text()
        for widget in (dialog.columns, dialog.rows, dialog.back, dialog.thumbnails, dialog.labels):
            assert inside(widget, dialog), widget
            assert widget.height() >= widget.minimumSizeHint().height(), widget  # not squeezed

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_pages_that_are_the_disc_menu_fit_in_every_language(
        self,
        make: Make,
        language: None,
        on_screen: Callable[[QRect], None],
        name: str,
    ) -> None:
        i18n.install(name)
        small = QRect(0, 0, 1024, 536)
        on_screen(small)
        dialog = shown(make(13, first_ms=4_000))
        dialog.columns.setValue(5)
        dialog.rows.setValue(4)
        stand_alone(dialog)  # the warnings and both notes: the most the dialog says
        for _ in range(5):
            QApplication.processEvents()
        allowed = screen_fit.room(small)
        assert dialog.width() <= allowed.width() and dialog.height() <= allowed.height()
        assert dialog.minimumSizeHint().height() <= allowed.height()
        labels = (dialog.summary, dialog.warning, dialog.kept_menu, dialog.start_note, dialog.notes)
        for label in labels:
            assert seen(dialog, label), label.text()
            assert label.heightForWidth(label.width()) <= label.height(), label.text()

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_dialog_grows_to_hold_the_note_of_no_room(
        self,
        qapp: QApplication,
        language: None,
        on_screen: Callable[[QRect], None],
        name: str,
    ) -> None:
        i18n.install(name)
        on_screen(QRect(0, 0, 1920, 1040))
        project, title = world(13, first_ms=4_000)
        widen_borders(project)
        dialog = ChapterMenuDialog(project, title)
        try:
            shown(dialog)
            dialog.columns.setValue(5)
            dialog.rows.setValue(4)
            for _ in range(5):
                QApplication.processEvents()
            before = dialog.height()
            choose(dialog, "below")
            for _ in range(5):
                QApplication.processEvents()
            assert seen(dialog, dialog.no_room) and dialog.height() > before
            for label in (dialog.summary, dialog.warning, dialog.no_room, dialog.notes):
                assert label.heightForWidth(label.width()) <= label.height(), label.text()
            for widget in (dialog.columns, dialog.rows, dialog.back, dialog.labels):
                assert widget.height() >= widget.minimumSizeHint().height(), widget
        finally:
            shiboken6.delete(dialog)

    @pytest.mark.parametrize("name", LANGUAGES)
    @pytest.mark.parametrize("pages", ["led back from", "the disc menu"])
    def test_the_boxes_keep_their_height_when_the_texts_do_not_fit(
        self,
        qapp: QApplication,
        language: None,
        on_screen: Callable[[QRect], None],
        name: str,
        pages: str,
    ) -> None:
        """With a video behind the main menu, the dialog says more than a small screen holds:
        it scrolls, its boxes keep their height."""
        i18n.install(name)
        small = QRect(0, 0, 1024, 536)
        on_screen(small)
        project, title = world(13, first_ms=4_000)
        project.menus[0].background = Background(
            kind=BackgroundKind.VIDEO, video_path=Path("loop.mp4"), video_duration_ms=30_000
        )
        dialog = ChapterMenuDialog(project, title)
        try:
            shown(dialog)
            dialog.columns.setValue(5)
            dialog.rows.setValue(4)
            if pages == "the disc menu":
                stand_alone(dialog)
            for _ in range(10):
                QApplication.processEvents()
            assert seen(dialog, dialog.video_note)
            allowed = screen_fit.room(small)
            assert dialog.height() <= allowed.height() and dialog.width() <= allowed.width()
            for widget in (
                dialog.columns,
                dialog.rows,
                dialog.back,
                dialog.thumbnails,
                dialog.labels,
            ):
                assert widget.height() >= widget.minimumSizeHint().height(), widget
            for label in (dialog.summary, dialog.warning, dialog.video_note, dialog.notes):
                assert label.heightForWidth(label.width()) <= label.height(), label.text()
        finally:
            shiboken6.delete(dialog)

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_dialog_grows_when_the_warning_comes(
        self, make: Make, language: None, on_screen: Callable[[QRect], None], name: str
    ) -> None:
        i18n.install(name)
        on_screen(QRect(0, 0, 1920, 1040))
        dialog = shown(make(13))
        before = dialog.height()
        dialog.columns.setValue(5)
        dialog.rows.setValue(4)
        for _ in range(5):
            QApplication.processEvents()
        assert seen(dialog, dialog.warning)
        assert dialog.height() > before
        for widget in (dialog.columns, dialog.rows, dialog.back, dialog.thumbnails, dialog.labels):
            assert widget.height() >= widget.minimumSizeHint().height(), widget
        assert dialog.warning.heightForWidth(dialog.warning.width()) <= dialog.warning.height()

    @pytest.mark.parametrize("name", LANGUAGES)
    @pytest.mark.parametrize("behind", [False, True], ids=["plain", "video behind"])
    def test_the_dialog_opens_no_higher_than_what_it_says(
        self,
        qapp: QApplication,
        language: None,
        on_screen: Callable[[QRect], None],
        behind: bool,
        name: str,
    ) -> None:
        """No empty band above the buttons: the texts are measured at the width they are
        given, not at the narrower width that the scrolling part would prefer."""
        i18n.install(name)
        on_screen(QRect(0, 0, 1920, 1040))
        project, title = world(13)
        if behind:
            project.menus[0].background = Background(
                kind=BackgroundKind.VIDEO, video_path=Path("loop.mp4"), video_duration_ms=30_000
            )
        dialog = ChapterMenuDialog(project, title)
        try:
            shown(dialog)
            content = dialog.scroll_area.widget()
            assert content.height() <= content.heightForWidth(content.width()) + 1
        finally:
            shiboken6.delete(dialog)

    def test_the_dialog_is_not_wider_than_it_asks_for(
        self, make: Make, on_screen: Callable[[QRect], None]
    ) -> None:
        on_screen(QRect(0, 0, 1920, 1040))
        dialog = shown(make(13))
        assert dialog.width() == max(dialog.minimumWidth(), dialog.sizeHint().width())


def inside(widget: QWidget, dialog: QWidget) -> bool:
    """The whole of ``widget`` is inside ``dialog``."""
    top_left = widget.mapTo(dialog, QPoint(0, 0))
    return dialog.rect().contains(QRect(top_left, widget.size()))
