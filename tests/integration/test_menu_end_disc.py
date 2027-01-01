"""Real discs whose menus end (``Menu.end_action``, EXPERIMENTAL), 1080 and 720, with and without
titles played in a row ("Play all") and a button that resumes (real ffmpeg, x264 and ``bdmvkit``,
the draft preset), read back by the independent judges of ``bdstyler.diagnostics``: they run each
menu past its PlayList and compare where it leads, and must fail the disc once its navigation is
spoiled.

Nothing has been tried on a player.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv import title_sequences
from bdstyler.core.video_format import apply_video_format
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.bdparse import immediate_operands
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    BackgroundKind,
    Button,
    Menu,
    MenuMusic,
    Navigation,
    Project,
    Rect,
    VideoFormat,
)

from .copy_support import has_libx264
from .popup_disc_support import PopupDisc, movie, title_of, write_disc

pytest.importorskip("bdmvkit")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.usefixtures("real_tools"),
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

Disc = dict[str, Any]
BREAK = (0x00020000, 0, 0)
# The BD titles: the film and the bonus, then the menus in their order.
MAIN, TIMED, CHAPTERS, BACK, VIDEO = 3, 4, 5, 6, 7


def _column(menu: Menu, actions: list[Action]) -> None:
    buttons = [
        Button(
            id=f"{menu.id}-{place}",
            label=f"B{place}",
            rect=Rect(240, 150 + 100 * place, 640, 80),
            actions=[action],
        )
        for place, action in enumerate(actions)
    ]
    for place, button in enumerate(buttons):
        button.navigation = Navigation(
            up=buttons[place - 1].id, down=buttons[(place + 1) % len(buttons)].id
        )
    menu.elements.extend(buttons)


def _go(menu_id: str | None) -> Action:
    return Action(kind=ActionKind.JUMP_MENU, menu_id=menu_id)


def _project(root: Path, *, play_all: bool, resume: bool) -> Project:
    """A still main menu that stops, a menu with music that plays the film, a still menu that
    starts one of its chapters, one that goes back to the main menu and a menu with a video that
    goes to the menu with music.
    """
    project = Project.new("Fin des menus")
    project.disc.frame_rate = FPS_23_976
    film = title_of("Film", movie(root / "film.mkv", 4), 1, (0, 2))
    film.id = "film"
    bonus = title_of("Bonus", movie(root / "bonus.mkv", 3), 1, (0,))
    bonus.id = "bonus"
    for title in (film, bonus):
        project.add_title(title)
    main = project.menus[0]
    main.id = project.top_menu_id = "main"
    listed = Action(kind=ActionKind.PLAY_TITLES, title_ids=[film.id, bonus.id])
    actions = [
        Action(kind=ActionKind.JUMP_TITLE, title_id=film.id),
        listed if play_all else Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id),
        _go("timed"),
        _go("chapters"),
        _go("back"),
        _go("video"),
    ]
    if resume:
        actions.append(Action(kind=ActionKind.RESUME))
    _column(main, actions)
    main.end_action = Action(kind=ActionKind.NONE)  # after 60 s
    timed = Menu(id="timed", name="Musique")
    sound = movie(root / "sound.mkv", 3)
    timed.music = MenuMusic(path=sound, duration_ms=3000)
    timed.clip_duration_ms = 6000
    timed.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
    chapters = Menu(id="chapters", name="Chapitre")
    chapters.clip_duration_ms = 5000
    chapters.end_action = Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)
    back = Menu(id="back", name="Retour")
    back.clip_duration_ms = 1000  # only a file written by hand: its picture is held 2 s
    back.end_action = _go(None)
    video = Menu(id="video", name="Vidéo")
    video.background.kind = BackgroundKind.VIDEO
    video.background.video_path = film.source_path
    video.background.video_duration_ms = 4000
    video.clip_duration_ms = 5000
    video.end_action = _go("timed")
    for menu in (timed, chapters, back, video):
        project.menus.append(menu)
        _column(menu, [_go(None)])
    return project


CASES = {  # play all, resume, format
    "1080": (True, False, VideoFormat.HD_1080),
    "1080-resume": (True, True, VideoFormat.HD_1080),
    "720-resume": (True, True, VideoFormat.HD_720),
    "720-alone": (False, False, VideoFormat.HD_720),
}


@pytest.fixture(scope="module", params=list(CASES))
def disc(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory, qapp: QApplication
) -> PopupDisc:
    play_all, resume, video_format = CASES[request.param]
    root = tmp_path_factory.mktemp(f"menu-end-{request.param}")
    project = _project(root, play_all=play_all, resume=resume)
    apply_video_format(project, video_format)
    return write_disc(project, root / "disc")


@pytest.fixture(scope="module")
def read(disc: PopupDisc) -> Disc:
    return bdparse.read_disc(disc.folder)


def judged(disc: PopupDisc, read: Disc) -> list[semantics.Check]:
    return semantics.check_disc(expectations_from_plan(disc.plan), read)


def menu_commands(read: Disc, title: int) -> list[tuple[int, int, int]]:
    number = read["index"]["titles"][title - 1]["movie_object"]
    commands: list[tuple[int, int, int]] = read["mobj"]["objects"][number]["commands"]
    return commands


def playlist(read: Disc, title: int) -> dict[str, Any]:
    found: dict[str, Any] = read["playlists"][f"{title:05d}"]
    return found


def test_it_does_what_its_plan_asks(disc: PopupDisc, read: Disc) -> None:
    assert [menu.end is not None for menu in disc.plan.menus] == [True] * 5
    checks = judged(disc, read)
    assert semantics.failures(checks) == []
    ends = [check.text for check in checks if "once it has played" in check.text]
    assert len(ends) == 5, ends
    listed = any("once it has ended" in check.text for check in checks)  # after a list
    assert listed == bool(disc.plan.sequences)
    assert any(warning.code == "menu.end_experimental" for warning in disc.plan.warnings)


def test_a_still_menu_holds_its_picture_for_its_time(read: Disc) -> None:
    stills = {
        title: (playlist(read, title)["items"][0]["still_mode"],
                playlist(read, title)["items"][0]["still_time"])
        for title in (MAIN, TIMED, CHAPTERS, BACK, VIDEO)
    }  # fmt: skip
    # held after a clip of one second; the menus that move play their clip instead
    assert stills == {MAIN: (1, 59), TIMED: (0, 0), CHAPTERS: (1, 4), BACK: (1, 1), VIDEO: (0, 0)}
    for title in stills:  # next, search and fast forward are off
        mask = int(playlist(read, title)["uo_mask"], 16)
        assert all(mask & 1 << (63 - bit) for bit in (1, 2, 3, 4, 11)), title


def test_the_objects_of_the_menus(disc: PopupDisc, read: Disc) -> None:
    listed = bool(disc.plan.sequences)
    assert menu_commands(read, MAIN)[-1] == BREAK  # stop: its GOTO lands on a command

    # a menu that plays a video forgets a "Play all" before its jump; one that goes to a menu
    # or stops does not
    def clears(command: tuple[int, int, int]) -> bool:
        return (immediate_operands(command)[0], command[1], command[2]) == (
            "MOVE",
            title_sequences.SEQUENCE_REGISTER,
            0,
        )

    for title in (TIMED, CHAPTERS):
        assert clears(menu_commands(read, title)[-2]) == listed, title
    for title in (MAIN, BACK, VIDEO):
        assert not any(map(clears, menu_commands(read, title))), title


def test_a_spoiled_end_fails(disc: PopupDisc, read: Disc) -> None:
    spoiled = copy.deepcopy(read)
    playlist(spoiled, CHAPTERS)["items"][0]["still_time"] = 5
    assert any("picture held" in text for text in semantics.failures(judged(disc, spoiled)))

    if disc.plan.sequences:
        spoiled = copy.deepcopy(read)
        menu_commands(spoiled, TIMED)[-2] = (0, 0, 0)  # NOP: a "Play all" left is not forgotten
        failed = semantics.failures(judged(disc, spoiled))
        assert any("menu Musique: once it has ended" in text for text in failed), failed

    spoiled = copy.deepcopy(read)
    menu_commands(spoiled, MAIN)[-1] = menu_commands(spoiled, TIMED)[-1]  # plays the film
    assert any("once it has played" in text for text in semantics.failures(judged(disc, spoiled)))
