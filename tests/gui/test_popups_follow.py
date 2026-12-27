"""The standard pop-up menus in the window: the commands that change a title or the titles of the
disc make them again, undo puts back the ones that were there, and the screens are told.

What a standard menu is, and what "made again" keeps: ``tests/core/test_standard_popup.py``.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.core.media_import import Analysis
from bdstyler.core.standard_popup import popups_follow, standard_popup, standard_titles
from bdstyler.core.templates import build_template
from bdstyler.gui import commands
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.models import (
    AudioMode,
    AudioStreamInfo,
    Button,
    DiscType,
    MediaInfo,
    Menu,
    Project,
    TextElement,
    Title,
    VideoFormat,
    VideoStreamInfo,
    to_jsonable,
)


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    """The sample, its two titles with the standard pop-up menu."""
    for title in sample_project.titles:
        title.popup = standard_popup(sample_project, title)
    return ProjectDocument(sample_project)


def popup_of(title: Title) -> Menu:
    assert title.popup is not None
    return title.popup


def videos(title: Title) -> list[str]:
    """The names of the other videos, as the buttons of the line "Vidéos" say them."""
    popup = popup_of(title)
    captions = sorted(
        ((each.rect.y, each.text) for each in popup.elements if isinstance(each, TextElement)),
        reverse=True,
    )
    last = max(button.rect.y for button in popup.buttons())
    return [
        button.label
        for button in popup.buttons()
        if button.rect.y != last
        and next(text for y, text in captions if y < button.rect.bottom) == "Vidéos"
    ]


def rename(doc: ProjectDocument, title: Title, name: str, **kwargs: object) -> None:
    doc.undo_stack.push(SetFieldCommand.for_title(doc, title.id, "name", name, "Nom", **kwargs))


def analysis(name: str) -> Analysis:
    path = Path(name)
    info = MediaInfo(
        path=path,
        duration_ms=600_000,
        video=VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=None),
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=2, language="eng")],
    )
    return Analysis(path, info)


class TestARename:
    def test_the_other_menus_follow_and_undo_puts_them_back(self, doc: ProjectDocument) -> None:
        film, bonus = doc.project.titles
        popup, before = popup_of(film), to_jsonable(doc.project)
        assert videos(film) == ["Bonus"]
        rename(doc, bonus, "Making of")
        assert videos(film) == ["Making of"]
        assert popup_of(film) is popup  # the same menu, which the editor may be showing
        assert set(standard_titles(doc.project)) == {film.id, bonus.id}
        after = to_jsonable(doc.project)
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before
        doc.undo_stack.redo()
        assert to_jsonable(doc.project) == after

    def test_a_name_typed_letter_by_letter_is_one_step(self, doc: ProjectDocument) -> None:
        film, bonus = doc.project.titles
        before = to_jsonable(doc.project)
        for name in ("M", "Ma", "Mak"):
            rename(doc, bonus, name, mergeable=True, merge_key=("p", 0))
        assert doc.undo_stack.count() == 1
        assert videos(film) == ["Mak"]
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before
        doc.undo_stack.redo()
        assert videos(film) == ["Mak"]

    def test_a_color_undone_stays_undone_around_a_name_typed(self, doc: ProjectDocument) -> None:
        film, bonus = doc.project.titles
        rename(doc, bonus, "Making of")
        popup = popup_of(film)
        button = next(each for each in popup.buttons() if each.label == "Making of")
        color = "style.normal.fill"
        doc.undo_stack.push(
            SetFieldCommand.for_element(doc, popup.id, button.id, color, "#FF0000FF", "Fond")
        )
        for name in ("Making of!", "Making of"):
            rename(doc, bonus, name, mergeable=True, merge_key=("p", 0))
        for _ in range(3):  # the letters, the color, the name
            doc.undo_stack.undo()
        doc.undo_stack.redo()  # the name alone
        assert videos(film) == ["Making of"]
        now = popup.get_button(button.id)
        assert now is not None and now.style.normal.fill != "#FF0000FF"
        assert set(standard_titles(doc.project)) == {film.id, bonus.id}

    def test_the_sounds_leveled_are_told_by_their_buttons(self, doc: ProjectDocument) -> None:
        film = doc.project.titles[0]
        read = analysis("Film")
        read.info.audio = [
            AudioStreamInfo(index=index, codec="ac3", channels=channels, language="eng")
            for index, channels in ((1, 6), (2, 1))  # leveled, the mono is made stereo
        ]
        ops.assign_video(doc, film.id, read)
        before = to_jsonable(doc.project)
        sounds = [button.label for button in popup_of(film).buttons()[:2]]
        doc.undo_stack.push(
            SetFieldCommand.for_project(doc, "disc.normalize_loudness", True, "Niveau")
        )
        assert [button.label for button in popup_of(film).buttons()[:2]] != sounds
        assert film.id in standard_titles(doc.project)
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before

    def test_the_sounds_a_dvd_converts_are_told_by_their_buttons(
        self, doc: ProjectDocument
    ) -> None:
        film = doc.project.titles[0]
        read = analysis("Film")
        read.info.audio = [
            AudioStreamInfo(index=1, codec="dts", profile="DTS-HD MA", channels=8, language="eng"),
            AudioStreamInfo(index=2, codec="ac3", channels=2, language="eng"),
        ]
        ops.assign_video(doc, film.id, read)
        tracks = copy.deepcopy(film.audio_tracks)
        tracks[0].audio_mode = AudioMode.KEEP
        doc.undo_stack.push(SetFieldCommand.for_title(doc, film.id, "audio_tracks", tracks, "Son"))
        before = to_jsonable(doc.project)
        sounds = [button.label for button in popup_of(film).buttons()[:2]]
        doc.undo_stack.push(
            SetFieldCommand.for_project(doc, "disc.disc_type", DiscType.DVD5, "Disque")
        )
        assert [button.label for button in popup_of(film).buttons()[:2]] != sounds
        assert film.id in standard_titles(doc.project)
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before

    def test_a_menu_edited_by_hand_is_left_alone(self, doc: ProjectDocument) -> None:
        film, bonus = doc.project.titles
        popup_of(film).buttons()[0].label = "Changé à la main"
        kept = to_jsonable(popup_of(film))
        rename(doc, bonus, "Making of")
        assert to_jsonable(popup_of(film)) == kept
        doc.undo_stack.undo()
        assert to_jsonable(popup_of(film)) == kept

    def test_the_screens_are_told(self, doc: ProjectDocument) -> None:
        film, bonus = doc.project.titles
        said: list[tuple[str, str]] = []

        def note(signal: str) -> Callable[[str], None]:
            return lambda identifier: said.append((signal, identifier))

        def element(signal: str) -> Callable[[str, str], None]:
            return lambda menu_id, element_id: said.append((signal, element_id))

        doc.elementRemoved.connect(element("removed"))
        doc.elementAdded.connect(element("added"))
        doc.menuChanged.connect(note("menu"))
        doc.titleChanged.connect(note("title"))
        before = {element.id: element for element in popup_of(film).elements}
        rename(doc, bonus, "Making of")
        after = popup_of(film).elements
        assert [element.id for element in after] == list(before)  # the same elements
        changed = [element.id for element in after if before[element.id] is not element]
        assert 0 < len(changed) < len(before)  # only those that differ are told of
        assert [i for signal, i in said if signal == "removed"] == changed
        assert [i for signal, i in said if signal == "added"] == changed
        assert ("menu", popup_of(film).id) in said and ("title", film.id) not in said

    def test_typing_a_name_looks_for_the_standard_menus_once(
        self, doc: ProjectDocument, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film, bonus = doc.project.titles
        looked: list[Project] = []
        real = commands.standard_titles

        def standard(project: Project) -> dict[str, str]:
            looked.append(project)
            return real(project)

        monkeypatch.setattr(commands, "standard_titles", standard)
        for name in ("M", "Ma", "Mak"):
            rename(doc, bonus, name, mergeable=True, merge_key=("p", 0))
        assert len(looked) == 1 and videos(film) == ["Mak"]

    def test_videos_added_make_the_menus_again_once(
        self, doc: ProjectDocument, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        film = doc.project.titles[0]
        made: list[Project] = []
        real = commands.remade_popups

        def remade(project: Project, standard: Mapping[str, str]) -> dict[str, Menu]:
            made.append(project)
            return real(project, standard)

        monkeypatch.setattr(commands, "remade_popups", remade)
        before = to_jsonable(doc.project)
        ops.add_videos(doc, [analysis("Coulisses"), analysis("Bande-annonce")])
        assert len(made) == 1 and doc.undo_stack.count() == 1
        assert videos(film) == ["Bonus", "Coulisses", "Bande-annonce"]
        after = to_jsonable(doc.project)
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before
        doc.undo_stack.redo()
        assert to_jsonable(doc.project) == after

    def test_the_menus_follow_the_format_of_the_disc(self, doc: ProjectDocument) -> None:
        before = to_jsonable(doc.project)
        assert ops.set_video_format(doc, VideoFormat.HD_720) is not None
        for title in doc.project.titles:
            fresh = standard_popup(doc.project, title)
            assert [e.rect for e in popup_of(title).elements] == [e.rect for e in fresh.elements]
        assert set(standard_titles(doc.project)) == {title.id for title in doc.project.titles}
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before

    def test_the_menus_follow_the_last_menu_of_the_disc(self, doc: ProjectDocument) -> None:
        film = doc.project.titles[0]

        def main_button() -> bool:
            return "Menu principal" in [button.label for button in popup_of(film).buttons()]

        assert main_button()
        for menu in [*doc.project.menus]:
            ops.delete_menu(doc, menu.id)
        assert not main_button()
        assert film.id in standard_titles(doc.project)
        ops.add_menu(doc)
        assert main_button()
        doc.undo_stack.undo()
        assert not main_button()
        doc.undo_stack.undo()
        assert main_button()


class TestTheTitlesOfTheDisc:
    def test_a_title_added_is_offered_and_undone(self, doc: ProjectDocument) -> None:
        film = doc.project.titles[0]
        before = to_jsonable(doc.project)
        ops.add_title(doc, Path("videos/Coulisses.mkv"))
        assert videos(film) == ["Bonus", "Coulisses"]
        assert doc.undo_stack.count() == 1
        after = to_jsonable(doc.project)
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before
        doc.undo_stack.redo()
        assert to_jsonable(doc.project) == after

    def test_a_title_removed_is_offered_no_more_and_undone(self, doc: ProjectDocument) -> None:
        film, bonus = doc.project.titles
        before = to_jsonable(doc.project)
        ops.delete_title(doc, bonus.id)
        assert videos(film) == []
        after = to_jsonable(doc.project)
        doc.undo_stack.undo()
        assert to_jsonable(doc.project) == before
        doc.undo_stack.redo()
        assert to_jsonable(doc.project) == after

    def test_a_video_chosen_for_a_slot_gives_the_menu_its_tracks_and_chapters(
        self, qapp: QApplication
    ) -> None:
        project = build_template("movie-bonuses")
        with popups_follow(project):
            pass
        doc = ProjectDocument(project)
        film = project.titles[0]
        before = to_jsonable(project)
        ops.assign_video(doc, film.id, analysis("film.mkv"))
        assert set(standard_titles(project)) == {title.id for title in project.titles}
        buttons = [b for b in popup_of(film).buttons() if b.label.isdigit()]
        assert len(buttons) == len(film.chapters) > 1
        assert doc.undo_stack.count() == 1
        doc.undo_stack.undo()
        assert to_jsonable(project) == before

    def test_its_cards_take_their_pictures_after_the_black_of_the_first_one(
        self, qapp: QApplication
    ) -> None:
        project = build_template("movie")
        doc = ProjectDocument(project)
        before = to_jsonable(project)
        ops.assign_video(doc, project.titles[0].id, analysis("film.mkv"))
        cards: list[Button] = [
            b for m in project.menus for b in m.buttons() if b.thumbnail_title_id
        ]
        assert [b.thumbnail_time_ms for b in cards] == [1000 + n * 100_000 for n in range(6)]
        doc.undo_stack.undo()
        assert to_jsonable(project) == before
