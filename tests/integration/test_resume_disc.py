"""A real disc with buttons that resume the film left for the menus (EXPERIMENTAL), read back by the
independent judges of ``bdstyler.diagnostics``, which must pass it, and must fail it once its
navigation is spoiled. ``test_resume_libbluray.py`` plays it with libbluray.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.bdparse import Command, immediate_operands
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.diagnostics.popup import menu_clip_of

from .copy_support import has_libx264
from .popup_disc_support import PopupDisc

pytest.importorskip("bdmvkit")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.usefixtures("real_tools"),
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

Disc = dict[str, Any]
NOTHING: Command = (0, 0, 0)  # NOP
# The movie objects of the disc: those of its titles (the film, the bonus video, the two menus),
# then First Playback, "Top Menu", the chapter objects and the one that resumes.
FILM, MAIN, FIRST_PLAY, TOP = 0, 2, 4, 5
# The buttons of the main menu (resume_disc_support.MAIN_MENU) and of the pop-up menu.
RESUME_BUTTON, SCENES_BUTTON, POPUP_SCENES_BUTTON = 2, 3, 2


@pytest.fixture(scope="module")
def read(resume_disc: PopupDisc) -> Disc:
    return bdparse.read_disc(resume_disc.folder)


def judged(disc: PopupDisc, read: Disc) -> list[semantics.Check]:
    return semantics.check_disc(expectations_from_plan(disc.plan), read)


def test_it_does_what_its_plan_asks(resume_disc: PopupDisc, read: Disc) -> None:
    checks = judged(resume_disc, read)
    assert semantics.failures(checks) == []
    resume = [check.text for check in checks if check.text.startswith("resume:")]
    # the flags and the jumps, then two checks for each of the three buttons that resume
    assert len(resume) == 8, resume


def named(commands: list[Command], name: str) -> list[int]:
    return [place for place, each in enumerate(commands) if immediate_operands(each)[0] == name]


def movie_object(read: Disc, number: int) -> list[Command]:
    commands: list[Command] = read["mobj"]["objects"][number]["commands"]
    return commands


def button(read: Disc, clip: str, place: int) -> list[Command]:
    """The commands of a button of the IG stream of ``clip``, which a test may spoil."""
    page = read["streams"][clip]["ig"]["ics"]["pages"][0]
    buttons = [each for group in page["bogs"] for each in group["buttons"]]
    commands: list[Command] = buttons[place]["commands"]
    return commands


def main_button(read: Disc, place: int) -> list[Command]:
    return button(read, read["playlists"]["00003"]["items"][0]["clip"], place)


def popup_clips(read: Disc) -> list[str]:
    clips = [menu_clip_of(playlist) for playlist in read["playlists"].values()]
    return [clip for clip in clips if clip is not None]


def menu_flagged(read: Disc) -> None:
    read["mobj"]["objects"][MAIN]["resume_intention"] = True


def film_not_flagged(read: Disc) -> None:
    read["mobj"]["objects"][FILM]["resume_intention"] = False


def submenu_by_its_title(read: Disc) -> None:
    """The button "Scènes" of the main menu goes to its title, which forgets the film left."""
    commands = main_button(read, SCENES_BUTTON)
    (place,) = named(commands, "JUMP_OBJECT")
    jump_title = movie_object(read, FIRST_PLAY)[-1][0]  # First Playback ends with one
    commands[place] = (jump_title, commands[place][1] + 1, 0)


def subtitles_not_saved(read: Disc) -> None:
    """ "Top Menu" keeps the sound and not the subtitles."""
    commands = movie_object(read, TOP)
    del commands[named(commands, "MOVE")[1]]
    commands[1] = (commands[1][0], commands[1][1] - 1, 0)  # its GOTO


def tracks_not_given_back(read: Disc) -> None:
    commands = read["mobj"]["objects"][-1]["commands"]
    assert named(commands, "RESUME")
    for place in named(commands, "SET_STREAM"):
        commands[place] = NOTHING


def resumes_without_a_film(read: Disc) -> None:
    main_button(read, RESUME_BUTTON)[0] = NOTHING  # the comparison


def film_said_to_play_after_its_end(read: Disc) -> None:
    for number in range(FILM, MAIN):
        commands = movie_object(read, number)
        for place in named(commands, "PLAY_PL"):
            commands[place + 1] = NOTHING


def popup_leaves_by_a_jump(read: Disc) -> None:
    """A button of the pop-up menu jumps to the menu rather than calling it."""
    scenes = main_button(read, SCENES_BUTTON)
    jump_object = scenes[named(scenes, "JUMP_OBJECT")[0]][0]
    for clip in popup_clips(read):
        commands = button(read, clip, POPUP_SCENES_BUTTON)
        (place,) = named(commands, "CALL_OBJECT")
        commands[place] = (jump_object, commands[place][1], 0)


@pytest.mark.parametrize(
    ("spoil", "expected"),
    [
        (menu_flagged, "ask to be suspended"),
        (film_not_flagged, "ask to be suspended"),
        (submenu_by_its_title, "the jumps to a menu keep"),
        (subtitles_not_saved, "goes back to the movie left"),
        (tracks_not_given_back, "goes back to the movie left"),
        (resumes_without_a_film, "does nothing with no movie left"),
        (film_said_to_play_after_its_end, "does nothing with no movie left"),
        (popup_leaves_by_a_jump, "goes back to the movie left"),
    ],
)
def test_it_fails_a_spoiled_navigation(
    resume_disc: PopupDisc, read: Disc, spoil: Callable[[Disc], None], expected: str
) -> None:
    spoiled = copy.deepcopy(read)
    spoil(spoiled)
    failed = semantics.failures(judged(resume_disc, spoiled))
    assert any(expected in text for text in failed), failed
