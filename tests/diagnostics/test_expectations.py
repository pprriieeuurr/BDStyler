"""What the judges expect of a disc, derived from BDStyler's plan (``tests/conftest.py``)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from bdstyler.bdmv import STOP, compile_project
from bdstyler.bdmv.plan import AudioPlan, Destination
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.models import Action, ActionKind, Button, MenuMusic, Project


def test_the_sample_project_as_expectations(sample_project: Project, sample_media: Path) -> None:
    expected = expectations_from_plan(compile_project(sample_project))
    film, bonus = expected.titles
    assert (film.name, film.chapters, film.audio, film.subtitles) == ("Film", 2, 1, 0)
    assert film.default_subtitle is None
    assert film.end == bonus.end == "menu:m1"  # back to the main menu
    assert [menu.id for menu in expected.menus] == ["m1", "m2"]
    main, chapters = expected.menus
    assert (main.default, main.width, main.height) == ("btn-play", 1920, 1080)
    play, scenes, extras = main.buttons
    assert (play.x, play.y, play.width, play.height) == (160, 400, 480, 90)
    assert (play.jump, scenes.jump, extras.jump) == ("title:1", "menu:m2", "title:2")
    assert play.neighbors == {"down": "btn-scenes"}  # elsewhere, the selection stays
    assert scenes.neighbors == {"up": "btn-play", "down": "btn-extras"}
    assert [button.jump for button in chapters.buttons] == ["chapter:1:1", "chapter:1:2"]
    assert expected.first_play == expected.top_menu == "menu:m1"


def test_stream_settings_and_a_lone_setting(sample_project: Project, sample_media: Path) -> None:
    buttons = {button.id: button for button in sample_project.menus[0].buttons()}
    buttons["btn-extras"].actions = [
        Action(kind=ActionKind.SET_AUDIO, stream_number=2),
        Action(kind=ActionKind.SET_SUBTITLE),  # no track: subtitles off
        Action(kind=ActionKind.JUMP_TITLE, title_id=sample_project.titles[1].id),
    ]
    buttons["btn-scenes"].actions = [Action(kind=ActionKind.SET_AUDIO, stream_number=1)]
    expected = expectations_from_plan(compile_project(sample_project))
    _, scenes, extras = expected.menus[0].buttons
    assert (extras.audio, extras.subtitle, extras.jump) == (2, 0, "title:2")
    assert (scenes.audio, scenes.subtitle, scenes.jump) == (1, None, None)  # stays in the menu


def test_every_kind_of_destination(sample_project: Project, sample_media: Path) -> None:
    plan = compile_project(sample_project)
    film = replace(plan.titles[0], end=Destination.to_chapter(1, 2))
    plan = replace(plan, titles=(film, *plan.titles[1:]), first_play=STOP)
    expected = expectations_from_plan(plan)
    assert expected.titles[0].end == "chapter:1:2"
    assert (expected.first_play, expected.top_menu) == ("stop", "menu:m1")


def test_without_a_menu_the_top_menu_key_plays_the_first_movie(
    sample_project: Project, sample_media: Path
) -> None:
    """The plan of such a project names no menu for the key; the disc plays its first movie
    (docs/advanced-guide/01-how-a-disc-is-built.md), and a judge that expected no jump found a
    fault on every disc without a menu.
    """
    film, bonus = sample_project.titles
    sample_project.menus.clear()
    sample_project.top_menu_id = None
    sample_project.first_play = Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)
    film.end_action = bonus.end_action = Action(kind=ActionKind.NONE)
    plan = compile_project(sample_project)
    assert plan.top_menu is None
    expected = expectations_from_plan(plan)
    assert (expected.menus, expected.first_play, expected.top_menu) == ((), "title:2", "title:1")
    assert [title.end for title in expected.titles] == ["stop", "stop"]


def test_a_default_plan_expects_no_sound_to_be_judged(
    sample_project: Project, sample_media: Path
) -> None:
    expected = expectations_from_plan(compile_project(sample_project))
    assert [title.sounds for title in expected.titles] == [(), ()]
    assert [title.audio for title in expected.titles] == [1, 1]  # the count stays the count


def test_a_movie_that_keeps_a_dts_or_writes_lpcm_expects_each_sound_to_be_declared(
    sample_project: Project, sample_media: Path
) -> None:
    plan = compile_project(sample_project)
    sounds = (
        AudioPlan(codec="ac3", channels=2),
        AudioPlan(codec="dts", channels=6, copy=True),
        AudioPlan(codec="lpcm", channels=6, sample_rate=96_000, bit_depth=24),
    )
    kept = replace(plan.titles[0], audio=sounds)
    expected = expectations_from_plan(replace(plan, titles=(kept, *plan.titles[1:])))
    film, bonus = expected.titles
    assert film.audio == 3
    assert [(s.coding, s.audio_format, s.rate_code) for s in film.sounds] == [
        (0x81, 3, 1),
        (0x82, 6, 1),
        (0x80, 6, 4),
    ]
    assert bonus.sounds == ()  # the other movie keeps nothing: not judged


def test_menus_are_read_in_the_order_of_their_numbers(
    sample_project: Project, sample_media: Path
) -> None:
    plan = compile_project(sample_project)
    swapped = replace(plan, menus=plan.menus[::-1])
    assert expectations_from_plan(swapped) == expectations_from_plan(plan)
    with pytest.raises(ValueError, match="numbered from 1"):
        expectations_from_plan(replace(plan, menus=plan.menus[1:]))


def test_hidden_buttons_are_not_expected(sample_project: Project, sample_media: Path) -> None:
    main = sample_project.menus[0]
    hidden = next(element for element in main.elements if isinstance(element, Button))
    hidden.visible = False  # the default button: the first one shown replaces it
    expected = expectations_from_plan(compile_project(sample_project))
    assert [button.id for button in expected.menus[0].buttons] == ["btn-scenes", "btn-extras"]
    assert expected.menus[0].default == "btn-scenes"
    assert expected.menus[0].buttons[0].neighbors == {"down": "btn-extras"}


def test_a_menu_with_music_is_expected_to_play_it(
    sample_project: Project, sample_media: Path, tmp_path: Path
) -> None:
    music = tmp_path / "theme.mp3"
    music.write_bytes(b"mp3")
    sample_project.menus[1].music = MenuMusic(path=music)
    main, chapters = expectations_from_plan(compile_project(sample_project)).menus
    assert (main.music, chapters.music) == (False, True)
