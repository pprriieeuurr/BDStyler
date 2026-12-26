"""Qualification disc whose movie has a pop-up menu (``--popup``, since 2.4.0): the project and the
plan.

The menu is the standard one of a title (``core/standard_popup.py``, which has its own tests), as
the application makes it: what is checked here is that the disc has that one and no other, on the
movie and not on the bonus, at the size of the disc, with a button for each thing that checklist W
goes through, and what the option does not go with. The option, the checklist and the judges are in
``test_qualification_popup_sheet.py``; the disc is really made in
``tests/integration/test_qualification_popup.py``. What a player makes of the menu is told in
``docs/QUALIFICATION.md``, §5.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.plan import DestinationKind, DiscPlan, MenuPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core import qualification_popup as popups
from bdstyler.core.standard_popup import standard_popup
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_50,
    AudioStreamInfo,
    Menu,
    MenuMusic,
    MenuResolution,
    Project,
    TextElement,
    VideoFormat,
)
from bdstyler.models.validation import validate_project

from .qualification_support import FRAME_1080, make_sources, media, normalized

FRAME_720 = (1280, 720)


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return replace(make_sources(tmp_path), cadence=None)


def disc(sources: q.QualificationSources, **options: Any) -> Project:
    """Project of the disc that the tool makes with ``--popup``."""
    return q.build_project(sources, **media(sources, FPS_23_976), popup=True, **options)


def disc_720(sources: q.QualificationSources) -> Project:
    """The same with ``--video-format 720``: its media are 1280 x 720 at 50 pictures a second."""
    infos = media(sources, FPS_50, size=FRAME_720)
    return q.build_project(sources, **infos, popup=True, video_format=VideoFormat.HD_720)


def menu_of(project: Project) -> Menu:
    menu = project.titles[0].popup
    assert menu is not None
    return menu


def popup_of(plan: DiscPlan) -> MenuPlan:
    popup = plan.titles[0].popup
    assert popup is not None
    return popup


# --------------------------------------------------------------------------- #
# The menu
# --------------------------------------------------------------------------- #
class TestTheMenu:
    def test_it_is_the_one_that_the_application_makes_and_the_disc_is_the_usual_one_but_for_it(
        self, sources: q.QualificationSources
    ) -> None:
        plain = q.build_project(sources, **media(sources, FPS_23_976))
        plain.titles[0].popup = standard_popup(plain, plain.titles[0])
        assert normalized(disc(sources)) == normalized(plain)

    def test_the_bonus_has_none(self, sources: q.QualificationSources) -> None:
        project = disc(sources)
        assert [title.name for title in project.titles] == [q.FILM_NAME, q.BONUS_NAME]
        assert [title.popup is not None for title in project.titles] == [True, False]
        plan = compile_project(project)
        assert [title.popup is not None for title in plan.titles] == [True, False]

    def test_it_has_a_line_for_each_thing_and_a_button_for_each_track_and_chapter(
        self, sources: q.QualificationSources
    ) -> None:
        menu = menu_of(disc(sources))
        captions = [each.text for each in menu.elements if isinstance(each, TextElement)]
        assert captions == ["Son", "Sous-titres", "Chapitres", "Vidéos"]
        assert [button.label for button in menu.buttons()] == [
            "Français", "English",
            "Aucun", "Français", "English", "Deutsch",
            "1", "2", "3", "4",
            "Bonus",
            "Menu principal", "Depuis le début", "Fermer",
        ]  # fmt: skip
        assert menu.default_button_id == menu.buttons()[0].id

    def test_each_button_does_what_it_says(self, sources: q.QualificationSources) -> None:
        plan = compile_project(disc(sources))
        film, main = plan.titles[0], plan.menus[0]
        found = [
            (each.audio, each.subtitle, each.jump and (each.jump.kind, each.jump.number))
            for each in popup_of(plan).buttons
        ]
        assert found[:2] == [(1, None, None), (2, None, None)]
        assert found[2:6] == [(None, 0, None), (None, 1, None), (None, 2, None), (None, 3, None)]
        assert found[10:] == [
            (None, None, (DestinationKind.TITLE, plan.titles[1].number)),
            (None, None, (DestinationKind.MENU, main.number)),
            (None, None, (DestinationKind.TITLE, film.number)),  # from the start
            (None, None, None),  # "Fermer": every button closes the menu, this one does no more
        ]
        chapters = [each.jump for each in popup_of(plan).buttons[6:10]]
        assert all(jump is not None and jump.number == film.number for jump in chapters)
        assert [jump and jump.chapter for jump in chapters] == [1, 2, 3, 4]
        assert [track.language for track in film.audio] == ["fre", "eng"]
        assert [track.language for track in film.subtitles] == ["fre", "eng", "ger"]
        assert len(film.chapters) == 4

    def test_nothing_of_it_is_left_out_and_the_plan_says_that_it_is_experimental(
        self, sources: q.QualificationSources
    ) -> None:
        project = disc(sources)
        assert validate_project(project) == []
        plan = compile_project(project)
        (note,) = [issue for issue in plan.warnings if issue.code.startswith("popup.")]
        assert (note.code, note.title_id) == ("popup.experimental", project.titles[0].id)
        assert "expérimentale" in note.message
        assert "essayée sur très peu de platines" in note.message


class TestAt720:
    def test_the_menu_has_the_size_of_the_picture(self, sources: q.QualificationSources) -> None:
        project = disc_720(sources)
        assert menu_of(project).resolution is MenuResolution.HD_720
        popup = popup_of(compile_project(project))
        assert (popup.width, popup.height) == FRAME_720
        for button in popup.buttons:
            assert button.rect.right <= FRAME_720[0] and button.rect.bottom <= FRAME_720[1]
        big = popup_of(compile_project(disc(sources)))
        assert (big.width, big.height) == FRAME_1080
        assert [b.label for b in popup.buttons] == [b.label for b in big.buttons]

    def test_it_is_made_once_the_disc_has_its_format(self, sources: q.QualificationSources) -> None:
        """The German subtitles are pictures made for 1280 x 720, which a disc of 1080 lines cannot
        take: a menu made before the disc is a 720p one would have no button for them."""
        project, again = disc_720(sources), disc_720(sources)
        again.titles[0].popup = standard_popup(again, again.titles[0])
        assert normalized(again) == normalized(project)
        assert "Deutsch" in [button.label for button in menu_of(project).buttons()]
        too_early = q.build_project(sources, **media(sources, FPS_50, size=FRAME_720), popup=True)
        assert "Deutsch" not in [button.label for button in menu_of(too_early).buttons()]


# --------------------------------------------------------------------------- #
# The other discs, and what it does not go with
# --------------------------------------------------------------------------- #
class TestTheOtherDiscsStayWhatTheyWere:
    def test_the_option_is_off_by_default_and_changes_nothing_when_it_is_left_out(
        self, sources: q.QualificationSources
    ) -> None:
        assert q.build_project.__kwdefaults__["popup"] is False
        infos = media(sources, FPS_23_976)
        plain = q.build_project(sources, **infos)
        assert [title.popup for title in plain.titles] == [None, None]
        assert normalized(q.build_project(sources, **infos, popup=False)) == normalized(plain)
        assert not [w for w in compile_project(plain).warnings if w.code.startswith("popup.")]


def four_sounds(infos: dict[str, Any]) -> dict[str, Any]:
    """``infos`` with the two sound tracks that ``--keep-audio`` adds to the movie."""
    infos["film_info"].audio += [
        AudioStreamInfo(index=5, codec="dts", channels=6, bit_rate=1_411_200, profile="DTS"),
        AudioStreamInfo(index=6, codec="flac", channels=6, bit_depth=24),
    ]
    return infos


class TestRefusals:
    @pytest.mark.parametrize(
        "option",
        [
            "music",
            "interlaced",
            "fields",
            "copy",
            "copy format",
            "cadence",
            "keep audio",
            "loudness",
            "look",
            "bitmap",
            "formats",
            "image buttons",
        ],
    )
    def test_what_it_does_not_go_with(self, tmp_path: Path, option: str) -> None:
        made, rate = replace(make_sources(tmp_path), cadence=None), FPS_23_976
        infos = media(made, rate)
        music = MenuMusic(path=tmp_path / "musique.flac", duration_ms=1000)
        options: dict[str, Any] = {
            "music": {"music": music},
            "interlaced": {},
            "fields": {"native_fields": True},
            "copy": {"copy_bonus": True},
            "copy format": {"copy_variant": "720p50"},
            "cadence": {"cadence_rate": FPS_25},
            "keep audio": {"keep_audio": True},
            "loudness": {"loudness": True, "music": music},
            "look": {"subtitle_look": "low"},
            "bitmap": {"bitmap_subtitles": True},
            "formats": {"subtitle_formats": True},
            "image buttons": {"image_buttons": True},
        }[option]
        if option in ("interlaced", "fields"):
            made = replace(made, interlaced=tmp_path / "entrelace.mkv")
        elif option == "cadence":  # a source at twice the rate of the disc
            made = make_sources(tmp_path)
            infos = media(made, FPS_25, FPS_50)
        elif option == "keep audio":
            infos = four_sounds(infos)
        with pytest.raises(ValueError, match="a disc with a pop-up menu does not go with music"):
            q.build_project(made, **infos, popup=True, **options)

    def test_the_menu_is_made_of_the_movie_as_it_is_when_the_disc_is_made(
        self, sources: q.QualificationSources
    ) -> None:
        """``configure`` comes last: a track or a chapter that is not there has no button."""
        project = q.build_project(sources, **media(sources, FPS_23_976))
        film = project.titles[0]
        film.audio_tracks[1].enabled = False
        del film.chapters[2:]
        popups.configure(project)
        assert [button.label for button in menu_of(project).buttons()] == [
            "Aucun", "Français", "English", "Deutsch", "1", "2", "Bonus",
            "Menu principal", "Depuis le début", "Fermer",
        ]  # fmt: skip
        assert project.titles[1].popup is None
