"""The texts that show the name of a video, and the names of videos read from a list
(``bdstyler.core.title_names``, issue 42)."""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.core import quick_disc, title_names
from bdstyler.core.chapter_menu_update import (
    ChapterMenuUpdate,
    FieldChange,
    PageEdit,
    apply_update,
)
from bdstyler.core.standard_popup import standard_popup, standard_titles
from bdstyler.core.templates import build_template, templates
from bdstyler.core.title_names import (
    NAME_LIMIT,
    NAMES_FILE_LIMIT,
    NamesError,
    apply_names,
    link_names,
    linked_elements,
    name_following_actions,
    names_beyond,
    read_names,
    rename_title,
)
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Menu,
    Project,
    Rect,
    TextElement,
    Title,
)


def element(menu: Menu, name: str) -> Button | TextElement:
    found = next(item for item in menu.elements if item.name == name)
    assert isinstance(found, (Button, TextElement))
    return found


def button(project: Project, label: str, *actions: Action) -> Button:
    """A button of the main menu with this label and these actions."""
    made = Button(name=label, label=label, rect=Rect(0, 0, 200, 80), actions=list(actions))
    project.menus[0].elements.append(made)
    return made


def play(title: Title) -> Action:
    return Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)


class TestRenaming:
    def test_the_texts_that_show_the_name_follow_it(self, sample_project: Project) -> None:
        film, bonus = sample_project.titles
        main = sample_project.menus[0]
        heading, other = element(main, "titre"), button(sample_project, "Extrait", play(bonus))
        assert isinstance(heading, TextElement)
        heading.name_title_id = film.id
        other.name_title_id = bonus.id

        rename_title(sample_project, film, "Vacances")

        assert film.name == "Vacances"
        assert heading.text == "Vacances"
        assert other.label == "Extrait"  # it shows the other video

    def test_the_texts_of_a_popup_follow_too(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        film.popup = standard_popup(sample_project, film)
        label = TextElement(name="nom", rect=Rect(0, 0, 100, 50), name_title_id=film.id)
        film.popup.elements.append(label)

        rename_title(sample_project, film, "Été")

        assert label.text == "Été"
        assert [found for _menu, found in linked_elements(sample_project, film.id)] == [label]


class TestLinking:
    def test_a_button_that_bears_the_name_of_what_it_plays_follows(
        self, sample_project: Project
    ) -> None:
        film, bonus = sample_project.titles
        chapters = sample_project.menus[1]
        named = button(sample_project, "Film", play(film))
        other_label = button(sample_project, "Regarder", play(film))
        first_menu = button(
            sample_project,
            "Film",
            Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id),
            play(film),
        )
        chapter = button(
            sample_project,
            "Film",
            Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=1),
        )

        link_names(sample_project)

        assert named.name_title_id == film.id
        assert other_label.name_title_id is None
        assert first_menu.name_title_id is None  # it shows a menu, it does not play the film
        assert chapter.name_title_id is None
        extras = sample_project.menus[0].get_element("btn-extras")  # "Bonus", plays it
        assert isinstance(extras, Button)
        assert (extras.label, extras.name_title_id) == ("Bonus", bonus.id)

    def test_only_the_videos_asked_for(self, sample_project: Project) -> None:
        film, bonus = sample_project.titles
        named = button(sample_project, "Film", play(film))

        link_names(sample_project, {bonus.id})

        assert named.name_title_id is None

    def test_a_popup_is_not_linked(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        film.popup = standard_popup(sample_project, film)
        inside = Button(label="Film", rect=Rect(0, 0, 200, 80), actions=[play(film)])
        film.popup.elements.append(inside)

        link_names(sample_project)

        assert inside.name_title_id is None


class TestReadNames:
    @pytest.mark.parametrize(
        "data",
        [
            "Été\nNoël\n".encode(),
            b"\xef\xbb\xbf" + "Été\r\nNoël\r\n".encode(),
            "Été\nNoël\n".encode("utf-16"),
            "Été\nNoël".encode("cp1252"),
        ],
    )
    def test_the_usual_encodings(self, tmp_path: Path, data: bytes) -> None:
        path = tmp_path / "noms.txt"
        path.write_bytes(data)
        assert read_names(path) == ["Été", "Noël"]

    def test_lines_are_cleaned_and_the_empty_ones_at_the_end_left_out(self, tmp_path: Path) -> None:
        path = tmp_path / "noms.txt"
        long = "x" * (NAME_LIMIT + 20)
        path.write_text(f"  Un\tdeux  \n\n{long}\n\n   \n", encoding="utf-8")
        assert read_names(path) == ["Un deux", "", "x" * NAME_LIMIT]

    @pytest.mark.parametrize(
        ("data", "message"),
        [
            (b"", "aucun nom"),
            (b"\n\n  \n", "aucun nom"),
            (b"a\x00b\n", "pas un fichier texte"),
            (b"{\\rtf1\\ansi{\\fonttbl}Film}\n", "pas un fichier texte"),
            (b"a\n" * (NAMES_FILE_LIMIT // 2 + 1), "trop grosse"),
        ],
    )
    def test_what_is_not_a_list_of_names(self, tmp_path: Path, data: bytes, message: str) -> None:
        path = tmp_path / "noms.txt"
        path.write_bytes(data)
        with pytest.raises(NamesError, match=message):
            read_names(path)

    def test_a_missing_file(self, tmp_path: Path) -> None:
        with pytest.raises(NamesError, match="illisible"):
            read_names(tmp_path / "absente.txt")


class TestApplyNames:
    def test_the_names_go_to_the_videos_in_their_order(self, sample_project: Project) -> None:
        film, bonus = sample_project.titles
        heading = element(sample_project.menus[0], "titre")
        assert isinstance(heading, TextElement)
        heading.name_title_id = film.id

        assert apply_names(sample_project, ["Mariage", "", "de trop"]) == 1

        assert (film.name, bonus.name) == ("Mariage", "Bonus")
        assert heading.text == "Mariage"

    def test_the_buttons_that_bore_the_old_name_follow(self, sample_project: Project) -> None:
        _film, bonus = sample_project.titles
        extras = sample_project.menus[0].get_element("btn-extras")
        assert isinstance(extras, Button)

        assert apply_names(sample_project, ["Film", "Coulisses"]) == 1  # "Film" is unchanged

        assert (extras.label, extras.name_title_id) == ("Coulisses", bonus.id)

    def test_a_list_that_changes_nothing(self, sample_project: Project) -> None:
        before = [title.name for title in sample_project.titles]
        assert apply_names(sample_project, before) == 0
        assert [title.name for title in sample_project.titles] == before

    def test_the_standard_popups_go_on_following(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        film.popup = standard_popup(sample_project, film)
        assert film.id in standard_titles(sample_project)

        apply_names(sample_project, ["Vacances"])

        assert film.id in standard_titles(sample_project)


class TestTemplates:
    @pytest.mark.parametrize("key", [template.key for template in templates()])
    def test_every_link_of_a_template_is_right(self, key: str) -> None:
        project = build_template(key)
        titles = {title.id: title for title in project.titles}
        for menu in project.menus:
            for item in menu.elements:
                if isinstance(item, (Button, TextElement)) and item.name_title_id is not None:
                    assert item.name_title_id in titles, (key, menu.name, item.name)
        for title in project.titles:
            if title.popup is not None:
                assert all(
                    getattr(item, "name_title_id", None) is None for item in title.popup.elements
                )

    @pytest.mark.parametrize("key", [template.key for template in templates()])
    def test_the_cards_of_a_template_follow_their_videos(self, key: str) -> None:
        project = build_template(key)
        assert list(title_names.buttons_showing_names(project)) == []

    def test_the_heading_of_the_movie_follows_it(self) -> None:
        project = build_template("movie")
        film = project.titles[0]
        rename_title(project, film, "Le Voyage")
        texts = [item.text for item in project.menus[0].elements if isinstance(item, TextElement)]
        assert "Le Voyage" in texts


class TestWhatUnlinks:
    def test_a_text_given_by_the_quick_disc(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        heading = element(sample_project.menus[0], "titre")
        assert isinstance(heading, TextElement)
        heading.name_title_id = film.id

        quick_disc.set_texts(sample_project, {heading.id: "Autre chose"})

        assert (heading.text, heading.name_title_id) == ("Autre chose", None)

    def test_a_label_written_by_a_chapter_menu(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        main = sample_project.menus[0]
        extras = main.get_element("btn-extras")
        assert isinstance(extras, Button)
        extras.name_title_id = film.id
        edit = PageEdit(menu_id=main.id, changes=(FieldChange(extras.id, "label", "Début"),))

        apply_update(sample_project, ChapterMenuUpdate(title_id=film.id, edits=(edit,)))

        assert (extras.label, extras.name_title_id) == ("Début", None)


class TestRetargeting:
    """A button that shows the name of the video that it plays, given another video to play."""

    def card(self, sample_project: Project) -> tuple[Button, Title, Title]:
        film, bonus = sample_project.titles
        made = button(sample_project, film.name, play(film))
        made.name_title_id = film.id
        return made, film, bonus

    def test_a_label_that_showed_the_name_takes_that_of_the_new_video(
        self, sample_project: Project
    ) -> None:
        made, _film, bonus = self.card(sample_project)
        assert name_following_actions(sample_project, made, [play(bonus)]) == {
            "label": bonus.name,
            "name_title_id": bonus.id,
        }

    def test_a_label_of_its_own_lets_the_video_go(self, sample_project: Project) -> None:
        made, _film, bonus = self.card(sample_project)
        made.label = "Regarder"
        assert name_following_actions(sample_project, made, [play(bonus)]) == {
            "name_title_id": None
        }

    def test_the_same_video_no_video_or_a_button_that_follows_none_change_nothing(
        self, sample_project: Project
    ) -> None:
        made, film, bonus = self.card(sample_project)
        assert name_following_actions(sample_project, made, [play(film)]) == {}
        assert name_following_actions(sample_project, made, []) == {}
        made.name_title_id = None
        assert name_following_actions(sample_project, made, [play(bonus)]) == {}


def test_the_empty_lines_are_no_names_beyond_the_videos(sample_project: Project) -> None:
    assert names_beyond(sample_project, ["A", "B", "", "C", ""]) == 1
