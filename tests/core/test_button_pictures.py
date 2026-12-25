"""The pictures of the buttons that the disc would be burned without: announced before it is made.

A missing picture, or one that cannot be read, is not drawn (the button is burned as a plain box):
``assess`` says so after what it says of the background and of the images of the menus. So do the
buttons of the pop-up menu of a title, which are told of by their title.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from bdstyler import i18n
from bdstyler.core.button_pictures import missing_button_pictures
from bdstyler.core.pipeline import CompileSettings, assess, disc_usage, prepare
from bdstyler.models import (
    Background,
    BackgroundKind,
    Button,
    ImageElement,
    Menu,
    Project,
    Rect,
)

from .test_pipeline import _FRENCH, _FRENCH_ONLY, FakeWriter, render

MAIN = "Menu principal"


def button_of(project: Project, button_id: str = "btn-play") -> Button:
    button = project.menus[0].get_button(button_id)
    assert button is not None
    return button


def popup_button(project: Project, number: int = 0, label: str = "Menu") -> Button:
    """The button of a pop-up menu given to the title ``number`` of ``project``."""
    button = Button(id=f"popup-{number}", label=label, rect=Rect(100, 100, 400, 90))
    project.titles[number].popup = Menu(elements=[button])
    return button


def picture(folder: Path, name: str, content: bytes = b"image") -> Path:
    path = folder / name
    path.write_bytes(content)
    return path


def sentence(menu: str, image: str, button: str, what: str = "est introuvable") -> str:
    """What is said of a picture of a button, as the source language says it."""
    tail = (
        "le bouton sera gravé sans elle (couleur de fond, bordure et texte)."
        if what == "est introuvable"
        else "(fichier abîmé ou format inconnu) ; le bouton sera gravé sans elle (couleur de fond, "
        "bordure et texte)."
    )
    middle = "est introuvable ;" if what == "est introuvable" else "ne peut pas être lue"
    return f"Menu « {menu} » : l'image « {image} » du bouton « {button} » {middle} {tail}"


def popup_sentence(title: str, image: str, button: str, what: str = "est introuvable") -> str:
    """What is said of a picture of a button of the pop-up menu of the title ``title``."""
    middle = (
        "est introuvable ;"
        if what == "est introuvable"
        else "ne peut pas être lue (fichier abîmé ou format inconnu) ;"
    )
    return (
        f"« {title} » : l'image « {image} » du bouton « {button} » de son menu pop-up {middle} "
        "le bouton sera gravé sans elle (couleur de fond, bordure et texte)."
    )


class TestWhatIsAnnounced:
    def test_nothing_is_said_of_a_project_without_pictures_on_its_buttons(
        self, sample_project: Project
    ) -> None:
        assert missing_button_pictures(sample_project, None) == ()
        assert missing_button_pictures(sample_project, lambda path: False) == ()

    def test_a_missing_shared_picture_is_said_once_though_three_states_show_it(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        button_of(sample_project).style.image_path = tmp_path / "absent.png"
        assert missing_button_pictures(sample_project, None) == (
            sentence(MAIN, "absent.png", "Lire le film"),
        )

    def test_a_missing_picture_of_one_state_names_its_file_and_not_the_others(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        style = button_of(sample_project).style
        style.image_path = picture(tmp_path, "shared.png")
        style.selected.image_path = tmp_path / "selected.png"
        assert missing_button_pictures(sample_project, None) == (
            sentence(MAIN, "selected.png", "Lire le film"),
        )

    def test_every_missing_file_of_a_button_is_said_in_the_order_of_its_states(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        style = button_of(sample_project).style
        style.activated.image_path = tmp_path / "c.png"
        style.normal.image_path = tmp_path / "a.png"
        style.selected.image_path = tmp_path / "b.png"
        assert missing_button_pictures(sample_project, None) == tuple(
            sentence(MAIN, name, "Lire le film") for name in ("a.png", "b.png", "c.png")
        )

    def test_a_file_that_two_states_show_is_said_once(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        style = button_of(sample_project).style
        style.image_path = tmp_path / "same.png"
        style.normal.image_path = tmp_path / "same.png"  # its own, which is the shared one
        style.activated.image_path = tmp_path / "other.png"
        assert missing_button_pictures(sample_project, None) == (
            sentence(MAIN, "same.png", "Lire le film"),
            sentence(MAIN, "other.png", "Lire le film"),
        )

    def test_a_picture_that_no_state_shows_is_not_said(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        """The three states have a picture of their own: the shared one is never drawn."""
        style = button_of(sample_project).style
        style.image_path = tmp_path / "never_shown.png"
        for number, state in enumerate((style.normal, style.selected, style.activated)):
            state.image_path = picture(tmp_path, f"state{number}.png")
        assert missing_button_pictures(sample_project, lambda path: True) == ()

    def test_a_hidden_button_is_not_burned_so_not_said(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        button = button_of(sample_project)
        button.style.image_path = tmp_path / "absent.png"
        button.visible = False
        assert missing_button_pictures(sample_project, None) == ()

    def test_two_buttons_that_show_the_same_missing_file_are_each_told_of(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        for button_id in ("btn-play", "btn-extras"):
            button_of(sample_project, button_id).style.image_path = tmp_path / "absent.png"
        assert missing_button_pictures(sample_project, None) == (
            sentence(MAIN, "absent.png", "Lire le film"),
            sentence(MAIN, "absent.png", "Bonus"),
        )

    def test_the_menus_come_in_their_order_each_with_its_own_name(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        second = sample_project.menus[1]
        (chapter,) = [b for b in second.buttons() if b.id == "btn-ch1"]
        chapter.style.image_path = tmp_path / "chapter.png"
        button_of(sample_project).style.image_path = tmp_path / "play.png"
        assert missing_button_pictures(sample_project, None) == (
            sentence(MAIN, "play.png", "Lire le film"),
            sentence("Chapitres", "chapter.png", "Début"),
        )

    def test_a_folder_is_not_a_picture(self, sample_project: Project, tmp_path: Path) -> None:
        button_of(sample_project).style.image_path = tmp_path
        assert missing_button_pictures(sample_project, None) == (
            sentence(MAIN, tmp_path.name, "Lire le film"),
        )


class TestWhatCannotBeRead:
    def test_a_file_that_is_there_and_that_the_reading_refuses_is_said_so(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        button_of(sample_project).style.image_path = picture(tmp_path, "abime.png", b"abime")
        assert missing_button_pictures(sample_project, lambda path: False) == (
            sentence(MAIN, "abime.png", "Lire le film", "ne peut pas être lue"),
        )

    def test_a_file_that_is_missing_is_not_given_to_the_reading(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        style = button_of(sample_project).style
        style.normal.image_path = tmp_path / "absent.png"
        style.selected.image_path = picture(tmp_path, "there.png")
        asked: list[Path] = []

        def readable(path: Path) -> bool:
            asked.append(path)
            return True

        assert missing_button_pictures(sample_project, readable) == (
            sentence(MAIN, "absent.png", "Lire le film"),
        )
        assert asked == [tmp_path / "there.png"]

    def test_without_a_reading_only_a_missing_file_is_said(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        """What a phone does: nothing says whether a file that is there can be drawn."""
        button_of(sample_project).style.image_path = picture(tmp_path, "abime.png", b"abime")
        assert missing_button_pictures(sample_project, None) == ()

    def test_the_reading_is_asked_once_for_a_file_that_three_states_show(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        button_of(sample_project).style.image_path = picture(tmp_path, "shared.png")
        asked: list[Path] = []

        def unreadable(path: Path) -> bool:
            asked.append(path)
            return False

        assert len(missing_button_pictures(sample_project, unreadable)) == 1
        assert asked == [tmp_path / "shared.png"]


class TestHowAButtonIsCalled:
    def test_by_its_text(self, sample_project: Project, tmp_path: Path) -> None:
        button = button_of(sample_project)
        button.name = "bouton du haut"
        button.style.image_path = tmp_path / "absent.png"
        (said,) = missing_button_pictures(sample_project, None)
        assert "« Lire le film »" in said and "bouton du haut" not in said

    def test_by_its_name_when_it_has_no_text(self, sample_project: Project, tmp_path: Path) -> None:
        button = button_of(sample_project)
        button.label, button.name = "   ", " bouton du haut "
        button.style.image_path = tmp_path / "absent.png"
        assert missing_button_pictures(sample_project, None) == (
            sentence(MAIN, "absent.png", "bouton du haut"),
        )

    def test_by_its_number_among_the_buttons_that_are_burned_when_it_has_neither(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        """The number of its pictures in the plan (``button02_normal.png``): a hidden button before
        it takes none."""
        hidden = button_of(sample_project)
        hidden.visible = False
        scenes = button_of(sample_project, "btn-scenes")
        scenes.label = ""
        scenes.style.image_path = tmp_path / "absent.png"
        extras = button_of(sample_project, "btn-extras")
        extras.label = ""
        extras.style.image_path = tmp_path / "absent.png"
        assert missing_button_pictures(sample_project, None) == (
            sentence(MAIN, "absent.png", "n° 1"),
            sentence(MAIN, "absent.png", "n° 2"),
        )


class TestThePopUpMenus:
    """A button of the pop-up menu of a title shows a picture as any button does: one that it would
    be burned without is told of, with the title of its menu.
    """

    def test_a_missing_picture_is_said_with_the_title(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        popup_button(sample_project).style.image_path = tmp_path / "absent.png"
        assert missing_button_pictures(sample_project, None) == (
            popup_sentence("Film", "absent.png", "Menu"),
        )

    def test_a_file_that_the_reading_refuses_is_said_so(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        popup_button(sample_project).style.image_path = picture(tmp_path, "abime.png")
        assert missing_button_pictures(sample_project, lambda path: False) == (
            popup_sentence("Film", "abime.png", "Menu", "ne peut pas être lue"),
        )

    def test_they_come_after_the_menus_of_the_disc_in_the_order_of_the_titles(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        popup_button(sample_project, 1, "Retour").style.image_path = tmp_path / "b.png"
        popup_button(sample_project, 0, "Chapitre 2").style.image_path = tmp_path / "a.png"
        button_of(sample_project).style.image_path = tmp_path / "menu.png"
        assert missing_button_pictures(sample_project, None) == (
            sentence(MAIN, "menu.png", "Lire le film"),
            popup_sentence("Film", "a.png", "Chapitre 2"),
            popup_sentence("Bonus", "b.png", "Retour"),
        )

    def test_a_hidden_button_is_not_burned_so_not_said(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        button = popup_button(sample_project)
        button.style.image_path = tmp_path / "absent.png"
        button.visible = False
        assert missing_button_pictures(sample_project, None) == ()

    def test_a_button_that_has_no_text_nor_name_is_called_by_its_number(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        """Its number among the buttons of its menu that are burned."""
        button = popup_button(sample_project, label="")
        button.style.image_path = tmp_path / "absent.png"
        popup = sample_project.titles[0].popup
        assert popup is not None
        popup.elements.insert(0, Button(visible=False, rect=Rect(100, 300, 400, 90)))
        assert missing_button_pictures(sample_project, None) == (
            popup_sentence("Film", "absent.png", "n° 1"),
        )


class TestInTheAssessment:
    """``assess``: the sentences come last, after those of the background and of the images, a
    warning that does not stop the disc."""

    @pytest.fixture
    def unreadable(self, sample_project: Project, sample_media: Path) -> list[Path]:
        """The background, the image of the menu and a picture of a button all unreadable; the
        files that the reading was asked about, in its order."""
        sample_project.menus[0].background = Background(
            kind=BackgroundKind.IMAGE, image_path=picture(sample_media, "fond.png")
        )
        button_of(sample_project).style.image_path = picture(sample_media, "bouton.png")
        return []

    def test_the_sentences_of_the_buttons_come_after_those_of_the_images_of_the_menus(
        self, sample_project: Project, sample_media: Path, unreadable: list[Path]
    ) -> None:
        def readable(path: Path) -> bool:
            unreadable.append(path)
            return False

        result = assess(sample_project, writer=FakeWriter(), readable=readable)
        assert result.ready(iso=False)
        assert result.warnings[-3:] == (
            "Menu « Menu principal » : l'image de fond « fond.png » ne peut pas être lue "
            "(fichier abîmé ou format inconnu) ; le fond sera de couleur unie.",
            "Menu « Menu principal » : l'image « logo.png » ne peut pas être lue (fichier abîmé "
            "ou format inconnu) ; un repère « Image introuvable » sera gravé à sa place.",
            sentence(MAIN, "bouton.png", "Lire le film", "ne peut pas être lue"),
        )
        assert unreadable == [
            sample_media / "fond.png",
            Path("img/logo.png"),
            sample_media / "bouton.png",
        ]  # the order of the readings of the pictures that were already read does not change

    def test_those_of_a_pop_up_menu_come_after_its_images(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        popup_button(sample_project).style.image_path = sample_media / "bouton.png"
        popup = sample_project.titles[0].popup
        assert popup is not None
        image = ImageElement(path=sample_media / "image.png", rect=Rect(600, 100, 90, 90))
        popup.elements.append(image)
        result = assess(sample_project, writer=FakeWriter())
        assert result.ready(iso=False) and result.errors == ()
        assert result.warnings[-2:] == (
            "« Film » : l'image « image.png » de son menu pop-up est introuvable ; un repère "
            "« Image introuvable » sera gravé à sa place.",
            popup_sentence("Film", "bouton.png", "Menu"),
        )

    def test_a_missing_picture_is_a_warning_not_an_error(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        button_of(sample_project).style.image_path = sample_media / "absent.png"
        result = assess(sample_project, writer=FakeWriter())
        assert result.ready(iso=False) and result.errors == ()
        assert result.warnings[-1] == sentence(MAIN, "absent.png", "Lire le film")

    def test_prepare_announces_it_too(self, sample_project: Project, sample_media: Path) -> None:
        button_of(sample_project).style.image_path = sample_media / "absent.png"
        job = prepare(
            sample_project,
            CompileSettings(disc_dir=sample_media / "disc"),
            render_assets=render,
            writer=FakeWriter(),
        )
        job.discard()
        assert job.warnings[-1] == sentence(MAIN, "absent.png", "Lire le film")

    def test_the_gauge_does_not_look_for_the_files(
        self, sample_project: Project, sample_media: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """``disc_usage`` is arithmetic on the plan: no file of a button is looked at."""
        button_of(sample_project).style.image_path = sample_media / "absent.png"
        looked: list[Path] = []
        real = Path.is_file

        def spy(self: Path) -> bool:
            looked.append(self)
            return real(self)

        monkeypatch.setattr(Path, "is_file", spy)
        disc_usage(sample_project, writer=FakeWriter(bound=10**9))
        assert sample_media / "absent.png" not in looked

    def test_the_names_of_the_pictures_of_the_plan_do_not_change(
        self, sample_project: Project, sample_media: Path
    ) -> None:
        before = assess(sample_project, writer=FakeWriter()).plan
        style = button_of(sample_project).style
        style.image_path = sample_media / "absent.png"
        style.selected.image_path = sample_media / "other.png"
        after = assess(sample_project, writer=FakeWriter()).plan
        assert before is not None and after is not None
        names = [b.images for menu in after.menus for b in menu.buttons]
        assert names == [b.images for menu in before.menus for b in menu.buttons]
        assert names[0].normal == "menus/m1/button01_normal.png"


class TestTranslated:
    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("code", ["en", "de", "es", "it"])
    def test_every_sentence_is_translated_with_its_fields_filled(
        self, sample_project: Project, tmp_path: Path, code: str
    ) -> None:
        """A file not found, one that cannot be read, a button that has no text."""
        missing = button_of(sample_project)
        missing.label = "Alpha"  # a word that no language would mistake for a French one
        missing.style.image_path = tmp_path / "absent.png"
        damaged = button_of(sample_project, "btn-scenes")
        damaged.label = "Beta"
        damaged.style.image_path = picture(tmp_path, "abime.png")
        nameless = button_of(sample_project, "btn-extras")
        nameless.label = ""
        nameless.style.image_path = tmp_path / "absent.png"
        french = missing_button_pictures(sample_project, lambda path: path.name != "abime.png")
        assert i18n.install(code) == code
        shown = missing_button_pictures(sample_project, lambda path: path.name != "abime.png")
        leftover = _FRENCH if code == "en" else _FRENCH_ONLY
        assert len(french) == len(shown) == 3
        for source, text in zip(french, shown, strict=True):
            assert text != source and not leftover.search(text), (code, text)
            assert re.findall(r"\{[^}]*\}", text) == []  # every field was filled
        assert "n°" not in shown[2]  # the number of the nameless button is said in the language

    @pytest.mark.usefixtures("language")
    @pytest.mark.parametrize("code", ["en", "de", "es", "it"])
    def test_the_sentences_of_a_pop_up_menu_are_translated_too(
        self, sample_project: Project, tmp_path: Path, code: str
    ) -> None:
        popup_button(sample_project, 0, "Alpha").style.image_path = tmp_path / "absent.png"
        popup_button(sample_project, 1, "Beta").style.image_path = picture(tmp_path, "abime.png")
        french = missing_button_pictures(sample_project, lambda path: path.name != "abime.png")
        assert i18n.install(code) == code
        shown = missing_button_pictures(sample_project, lambda path: path.name != "abime.png")
        leftover = _FRENCH if code == "en" else _FRENCH_ONLY
        assert len(french) == len(shown) == 2
        for source, text in zip(french, shown, strict=True):
            assert text != source and not leftover.search(text), (code, text)
            assert re.findall(r"\{[^}]*\}", text) == []  # every field was filled
