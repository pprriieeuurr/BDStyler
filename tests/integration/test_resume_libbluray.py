"""The "Resume" button of a real disc (EXPERIMENTAL), used as somebody with the remote would, in
the libbluray of the machine: a film left with Top Menu, or by its pop-up menu, comes back where it
was, with the sound and the subtitles it had.

What is judged is what the library does: the PlayList that plays, its position, and the tracks,
recognized by their PIDs. A set-top player may do otherwise: none was tried with this navigation,
and nothing here can tell.

Needs libbluray itself (``libbluray.so.2`` comes with the ffmpeg of the Linux distributions), called
in a process apart (``libbluray_player.py``).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

import pytest

from .copy_support import has_libx264
from .libbluray_player import LibblurayPlayer, find_libbluray, playing
from .popup_disc_support import SOUND_PID, TEXT_PID, PopupDisc
from .resume_disc_support import CHAPTERS_MENU, MAIN_MENU, POPUP

pytest.importorskip("bdmvkit")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.usefixtures("real_tools", "libbluray"),
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

#: The PlayLists of the disc: the film, the bonus, then the menus (the copies of the film that list
#: other tracks first have the numbers that follow).
FILM, BONUS, MAIN, SCENES = 1, 2, 3, 4
#: How far from where it was left a film may resume: it starts at a key picture.
CLOSE_S = 2.5
#: Reads that are enough to play the film to its end (about 3 600 of them, as encoded here).
TO_THE_END = 10_000
Play = Callable[[], AbstractContextManager["Viewer"]]


@pytest.fixture(scope="session")  # before the disc, which would be made for nothing
def libbluray() -> str:
    found = find_libbluray()
    if found is None:
        pytest.skip("libbluray itself required (libbluray.so.2), not only an ffmpeg that has it")
    return found


@pytest.fixture
def play(libbluray: str, resume_disc: PopupDisc, tmp_path: Path) -> Play:
    """``play()``: somebody in front of a player that has just been given the disc, its main menu
    on the screen.
    """

    @contextmanager
    def start() -> Iterator[Viewer]:
        with playing(libbluray, resume_disc.folder, tmp_path / "player") as player:
            viewer = Viewer(player, resume_disc)
            viewer.wait_for_menu(MAIN)
            yield viewer

    return start


class Viewer:
    """Somebody with the remote."""

    def __init__(self, player: LibblurayPlayer, disc: PopupDisc) -> None:
        self.player, self.disc = player, disc

    # ------------------------------------------------------------ what is seen and heard
    @property
    def playlist(self) -> int:
        return self.player.state["PLAYLIST"]

    @property
    def clip(self) -> str:
        """The clip that plays: a film's, or a menu's, whatever copy of the PlayList plays it."""
        return self.disc.movie_clip(self.playlist)

    @property
    def sound(self) -> int | None:
        """The PID of the sound that plays; ``None``: the library left the choice to the player."""
        return self._track("audio", "AUDIO_STREAM")

    @property
    def subtitles(self) -> int | None:
        """The PID of the subtitles on the screen; ``None``: there are none."""
        shown = self.player.state.get("PG_TEXTST")
        return self._track("pg", "PG_TEXTST_STREAM") if shown else None

    def _track(self, kind: str, event: str) -> int | None:
        place, pids = self.player.state.get(event, 0), self.disc.pids(self.playlist, kind)
        return pids[place - 1] if 1 <= place <= len(pids) else None

    # ------------------------------------------------------------ what is done
    def wait_for_menu(self, playlist: int) -> None:
        """Reads until the menu that the PlayList ``playlist`` plays shows."""
        if self.player.state.get("PLAYLIST") != playlist:
            self.player.read(1500, until=("PLAYLIST", playlist))
        if not self.player.state.get("MENU"):
            self.player.read(1500, until=("MENU", 1))
        assert self.clip == f"{playlist:05d}" and self.player.screen is not None

    def watch(self, seconds: float) -> float:
        """Reads the film until it is ``seconds`` further; where it is, in seconds."""
        start = self.player.read(1).time
        for _ in range(3000):
            answer = self.player.read(20)
            if answer.time >= start + seconds:
                return answer.time
        raise AssertionError(f"the film does not go on: at {answer.time:.3f} s")

    def top_menu(self) -> None:
        assert self.player.press("root_menu", reads=40, until=("PLAYLIST", MAIN)).taken
        self.wait_for_menu(MAIN)

    def choose(self, menu: tuple[str, ...], label: str, *, until: tuple[str, int] | None) -> None:
        """Selects the button ``label`` of the menu on the screen, whose buttons are ``menu``, and
        presses OK: up and down stop at the ends.
        """
        for _ in menu:
            assert self.player.press("up", reads=0).taken
        for _ in range(menu.index(label)):
            assert self.player.press("down", reads=0).taken
        answer = self.player.press("enter", reads=40 if until else 8, until=until)
        assert answer.taken

    def press_popup(self, label: str, *, until: tuple[str, int] | None) -> None:
        """Shows the pop-up menu of the film and presses its button ``label``."""
        assert self.player.press("popup", reads=2).values("MENU") == [1]
        self.choose(POPUP, label, until=until)

    def assert_resumed(self, left_s: float) -> None:
        """The film plays again, from where it was left."""
        assert self.clip == f"{FILM:05d}"
        now = self.player.read(4).time
        assert abs(now - left_s) <= CLOSE_S, f"left at {left_s:.3f} s, resumed at {now:.3f} s"

    def start_film(self) -> None:
        """Starts the film from the main menu, on a copy of its PlayList once tracks are chosen."""
        self.choose(MAIN_MENU, "Lire", until=("PLAYMARK", 0))
        assert self.clip == f"{FILM:05d}"


def test_top_menu_then_resume_goes_back_to_the_film(play: Play) -> None:
    with play() as viewer:
        viewer.start_film()
        left = viewer.watch(5)
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", FILM))
        viewer.assert_resumed(left)
        # and again, twice in a row, further in the film
        left = viewer.watch(4)
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", FILM))
        viewer.assert_resumed(left)


def test_resume_after_browsing_the_menus_and_a_second_top_menu(play: Play) -> None:
    with play() as viewer:
        viewer.start_film()
        left = viewer.watch(6)
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Scènes", until=("PLAYLIST", SCENES))
        viewer.wait_for_menu(SCENES)
        viewer.top_menu()  # a second time, from a menu of the menus
        viewer.choose(MAIN_MENU, "Scènes", until=("PLAYLIST", SCENES))
        viewer.wait_for_menu(SCENES)
        viewer.choose(CHAPTERS_MENU, "Retour", until=("PLAYLIST", MAIN))
        viewer.wait_for_menu(MAIN)
        viewer.choose(MAIN_MENU, "Scènes", until=("PLAYLIST", SCENES))
        viewer.wait_for_menu(SCENES)
        viewer.choose(CHAPTERS_MENU, "Reprendre", until=("PLAYLIST", FILM))
        viewer.assert_resumed(left)


def test_resume_does_nothing_without_a_film_to_resume(play: Play) -> None:
    with play() as viewer:
        for _ in range(2):
            viewer.choose(MAIN_MENU, "Reprendre", until=None)
            assert viewer.clip == f"{MAIN:05d}" and viewer.player.state.get("MENU")
        viewer.top_menu()  # nothing plays: nothing is kept either
        viewer.choose(MAIN_MENU, "Reprendre", until=None)
        assert viewer.clip == f"{MAIN:05d}"
        # the bonus to its end, then its end action brings the menu back: nothing to resume
        viewer.choose(MAIN_MENU, "Bonus", until=("PLAYLIST", BONUS))
        viewer.wait_for_menu(MAIN)
        viewer.choose(MAIN_MENU, "Reprendre", until=None)
        assert viewer.clip == f"{MAIN:05d}"
        # nor after the film that was resumed has ended
        viewer.start_film()
        viewer.watch(2)
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", FILM))
        viewer.player.read(TO_THE_END, until=("PLAYLIST", MAIN))
        viewer.wait_for_menu(MAIN)
        viewer.choose(MAIN_MENU, "Reprendre", until=None)
        assert viewer.clip == f"{MAIN:05d}"


def test_a_film_started_from_the_menus_replaces_the_one_left(play: Play) -> None:
    with play() as viewer:
        viewer.start_film()
        viewer.watch(3)
        viewer.top_menu()
        # the third chapter, from the other menu: the resume point is then this one
        viewer.choose(MAIN_MENU, "Scènes", until=("PLAYLIST", SCENES))
        viewer.wait_for_menu(SCENES)
        viewer.choose(CHAPTERS_MENU, "Scène 3", until=("PLAYLIST", FILM))
        left = viewer.watch(3)
        assert left > 16
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", FILM))
        viewer.assert_resumed(left)
        # the bonus, once left, is what is resumed
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Bonus", until=("PLAYLIST", BONUS))
        left = viewer.watch(1)
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", BONUS))
        assert viewer.clip == f"{BONUS:05d}" and abs(viewer.player.read(2).time - left) <= CLOSE_S


def test_the_tracks_of_the_film_come_back_and_a_choice_in_the_menus_is_for_the_next_film(
    play: Play,
) -> None:
    sounds, texts = [SOUND_PID, SOUND_PID + 1], [TEXT_PID, TEXT_PID + 1]
    with play() as viewer:
        viewer.start_film()
        viewer.watch(2)
        assert (viewer.sound, viewer.subtitles) == (sounds[0], None)
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "VO sous-titrée", until=None)  # a choice alone
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", FILM))
        viewer.watch(1)
        assert (viewer.sound, viewer.subtitles) == (sounds[0], None)  # as the film was left
        viewer.top_menu()
        viewer.start_film()  # the film started now takes the choice
        viewer.watch(1)
        assert (viewer.sound, viewer.subtitles) == (sounds[1], texts[1])


def test_a_button_that_resumes_and_chooses_brings_the_film_back_with_its_own_tracks(
    play: Play,
) -> None:
    sounds, texts = [SOUND_PID, SOUND_PID + 1], [TEXT_PID, TEXT_PID + 1]
    with play() as viewer:

        def scenes() -> None:
            viewer.choose(MAIN_MENU, "Scènes", until=("PLAYLIST", SCENES))
            viewer.wait_for_menu(SCENES)

        # nothing to resume: the choice alone is made, for the film started afterwards
        scenes()
        viewer.choose(CHAPTERS_MENU, "Reprendre en VO", until=None)
        assert viewer.clip == f"{SCENES:05d}"
        viewer.choose(CHAPTERS_MENU, "Retour", until=("PLAYLIST", MAIN))
        viewer.wait_for_menu(MAIN)
        viewer.start_film()
        viewer.watch(1)
        assert (viewer.sound, viewer.subtitles) == (sounds[1], texts[1])
        # a film in French, left and resumed by that button, stays in French
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Français, sans sous-titres", until=None)
        viewer.start_film()
        left = viewer.watch(3)
        assert (viewer.sound, viewer.subtitles) == (sounds[0], None)
        viewer.top_menu()
        scenes()
        viewer.choose(CHAPTERS_MENU, "Reprendre en VO", until=("PLAYLIST", FILM))
        viewer.assert_resumed(left)
        viewer.watch(1)
        assert (viewer.sound, viewer.subtitles) == (sounds[0], None)
        # the choice of that button is for the film started next
        viewer.top_menu()
        viewer.start_film()
        viewer.watch(1)
        assert (viewer.sound, viewer.subtitles) == (sounds[1], texts[1])


def test_a_film_that_a_button_starts_with_its_tracks_comes_back_with_them(play: Play) -> None:
    sounds, texts = [SOUND_PID, SOUND_PID + 1], [TEXT_PID, TEXT_PID + 1]
    with play() as viewer:
        # the button lists the tracks first: the film plays a copy of its PlayList
        viewer.choose(MAIN_MENU, "Film en VO sous-titrée", until=("PLAYMARK", 0))
        assert viewer.playlist != FILM and viewer.clip == f"{FILM:05d}"
        copy = viewer.playlist
        left = viewer.watch(3)
        assert (viewer.sound, viewer.subtitles) == (sounds[1], texts[1])
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Français, sans sous-titres", until=None)
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", copy))
        viewer.assert_resumed(left)
        viewer.watch(1)
        assert (viewer.sound, viewer.subtitles) == (sounds[1], texts[1])


def test_the_pop_up_menu_suspends_the_film_and_resume_brings_back_its_tracks(play: Play) -> None:
    sounds, texts = [SOUND_PID, SOUND_PID + 1], [TEXT_PID, TEXT_PID + 1]
    with play() as viewer:
        viewer.start_film()
        viewer.watch(2)
        assert (viewer.sound, viewer.subtitles) == (sounds[0], None)
        viewer.press_popup("VO sous-titrée", until=None)
        viewer.watch(1)
        assert (viewer.sound, viewer.subtitles) == (sounds[1], texts[1])
        left = viewer.watch(3)
        viewer.press_popup("Menu principal", until=("PLAYLIST", MAIN))
        viewer.wait_for_menu(MAIN)
        # a choice made in the menu is for the films started afterwards
        viewer.choose(MAIN_MENU, "Français, sans sous-titres", until=None)
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", FILM))
        viewer.assert_resumed(left)
        viewer.watch(1)
        assert (viewer.sound, viewer.subtitles) == (sounds[1], texts[1])
        # the pop-up to another menu, and back to the film from there
        left = viewer.watch(2)
        viewer.press_popup("Scènes", until=("PLAYLIST", SCENES))
        viewer.wait_for_menu(SCENES)
        viewer.choose(CHAPTERS_MENU, "Retour", until=("PLAYLIST", MAIN))
        viewer.wait_for_menu(MAIN)
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", FILM))
        viewer.assert_resumed(left)
        viewer.watch(1)
        assert (viewer.sound, viewer.subtitles) == (sounds[1], texts[1])
        # a film started from the menu takes the choice made there
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Français, sans sous-titres", until=None)
        viewer.start_film()
        viewer.watch(1)
        assert (viewer.sound, viewer.subtitles) == (sounds[0], None)
        # a film left by its pop-up menu and resumed goes on to its end, and then to its menu
        viewer.press_popup("Menu principal", until=("PLAYLIST", MAIN))
        viewer.wait_for_menu(MAIN)
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", FILM))
        viewer.player.read(TO_THE_END, until=("PLAYLIST", MAIN))
        viewer.wait_for_menu(MAIN)
        viewer.choose(MAIN_MENU, "Reprendre", until=None)
        assert viewer.clip == f"{MAIN:05d}"


def test_a_film_of_a_list_resumed_goes_on_with_the_list(play: Play) -> None:
    with play() as viewer:
        viewer.choose(MAIN_MENU, "Scènes", until=("PLAYLIST", SCENES))
        viewer.wait_for_menu(SCENES)
        viewer.choose(CHAPTERS_MENU, "Tout lire", until=("PLAYMARK", 0))
        assert viewer.clip == f"{FILM:05d}"
        left = viewer.watch(5)
        viewer.top_menu()
        viewer.choose(MAIN_MENU, "Reprendre", until=("PLAYLIST", FILM))
        viewer.assert_resumed(left)
        # the bonus comes next, then the menu, with nothing left to resume
        viewer.player.read(TO_THE_END, until=("PLAYLIST", BONUS))
        viewer.player.read(TO_THE_END, until=("PLAYLIST", MAIN))
        viewer.wait_for_menu(MAIN)
        viewer.choose(MAIN_MENU, "Reprendre", until=None)
        assert viewer.clip == f"{MAIN:05d}"
