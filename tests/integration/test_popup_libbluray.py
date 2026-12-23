"""The pop-up menus of real discs (EXPERIMENTAL), used as somebody with the remote would, in the
libbluray of the machine: the library that reads the discs in VLC, Kodi and mpv.

What is judged is what it does: the events that it gives (the PlayList and the tracks that play, the
seeks, whether a menu shows), and every pixel that it draws of the menus. The tracks are recognized
by their PIDs, not by their numbers, which depend on the PlayList. A set-top player may still
do otherwise: the one that was tried leaves the commands of a button where libbluray goes on, which
nothing here can tell (docs/QUALIFICATION.md §5; ``test_popup_disc.py`` judges that).

Needs libbluray itself (``libbluray.so.2`` comes with the ffmpeg of the Linux distributions), called
in a process apart (``libbluray_player.py``).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import ButtonPlan, DestinationKind, MenuPlan

from ..bdmv.popup_support import screen_of
from .copy_support import has_libx264
from .libbluray_player import Answer, LibblurayPlayer, find_libbluray, playing
from .popup_disc_support import SOUND_PID, TEXT_PID, PopupDisc

pytest.importorskip("bdmvkit")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.usefixtures("real_tools", "libbluray"),
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]

ARROWS = ("up", "down", "left", "right")
Play = Callable[[PopupDisc], AbstractContextManager["Viewer"]]


@pytest.fixture(scope="session")  # before the discs, which would be made for nothing
def libbluray() -> str:
    found = find_libbluray()
    if found is None:
        pytest.skip("libbluray itself required (libbluray.so.2), not only an ffmpeg that has it")
    return found


@pytest.fixture
def play(libbluray: str, tmp_path: Path) -> Play:
    """``play(disc)``: somebody in front of a player that has just been given ``disc``."""

    @contextmanager
    def start(disc: PopupDisc) -> Iterator[Viewer]:
        with playing(libbluray, disc.folder, tmp_path / "player") as player:
            yield Viewer(player, disc)

    return start


class Viewer:
    """Somebody with the remote, who knows what the disc was meant to do: its plan."""

    def __init__(self, player: LibblurayPlayer, disc: PopupDisc) -> None:
        self.player, self.disc = player, disc
        self._screens: dict[tuple[int, str], bytes] = {}

    # ------------------------------------------------------------ what is seen and heard
    @property
    def playlist(self) -> int:
        return self.player.state["PLAYLIST"]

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

    @property
    def menu_shows(self) -> bool:
        """The library says that a menu is on the screen, and there is something on its plane."""
        shows = bool(self.player.state.get("MENU"))
        assert shows == (self.player.screen is not None)
        return shows

    @property
    def has_popup(self) -> bool:
        """The library says that there is a pop-up menu to show."""
        return bool(self.player.state.get("POPUP"))

    @property
    def menu(self) -> MenuPlan:
        """The pop-up menu of the movie that plays."""
        return self.disc.popup(int(self.disc.movie_clip(self.playlist)))

    def assert_selected(self, wanted: str) -> None:
        """The screen shows the menu as it was drawn, the button ``wanted`` selected and no other:
        every pixel is compared."""
        assert self.player.size == (self.menu.width, self.menu.height)
        assert self.menu_shows and self.player.screen is not None
        if self.player.screen == self._screen(wanted):
            return
        labels = {button.id: button.label for button in self.menu.buttons}
        shown = [labels[each] for each in labels if self.player.screen == self._screen(each)]
        found = shown or difference(self.player.screen, self._screen(wanted), self.menu.width)
        pytest.fail(f"« {labels[wanted]} » should be selected on the screen: {found}")

    def _screen(self, selected: str) -> bytes:
        key = (self.playlist, selected)
        if key not in self._screens:
            number = [button.id for button in self.menu.buttons].index(selected)
            self._screens[key] = screen_of(self.disc.menu_stream(self.playlist), number)
        return self._screens[key]

    # ------------------------------------------------------------ what is done
    def wait_for_main_menu(self) -> None:
        """Reads the disc until its main menu is on the screen, all its buttons in their places."""
        answer = self.player.read(1500, until=("MENU", 1))
        (menu,) = self.disc.plan.menus
        assert self.disc.movie_clip(self.playlist) == f"{len(self.disc.plan.titles) + 1:05d}"
        assert set(answer.drawn) == {
            (rect.x, rect.y, rect.width, rect.height)
            for rect in (button.rect for button in menu.buttons)
        }
        assert self.menu_shows and not self.has_popup

    def start(self, button: str, playlist: int) -> None:
        """Presses a button of the main menu that plays a movie: ``playlist``."""
        (menu,) = self.disc.plan.menus
        for _ in range([each.label for each in menu.buttons].index(button)):
            assert self.player.press("down", reads=0).taken
        self.player.press("enter", reads=40, until=("PLAYLIST", playlist))
        assert self.player.read(6).size > 0

    def show_menu(self) -> None:
        """Presses the pop-up key: the menu comes, its first button selected."""
        assert not self.menu_shows
        answer = self.player.press("popup", reads=2)
        assert answer.taken and answer.values("MENU") == [1]
        self.assert_selected(self.menu.default_button)

    def way_to(self, wanted: set[str], start: str) -> list[tuple[str, str]]:
        """The arrows of the shortest way from ``start`` to one of the buttons ``wanted`` of the
        plan, each with the button that it selects."""
        buttons = {button.id: button for button in self.menu.buttons}
        ways: deque[tuple[str, list[tuple[str, str]]]] = deque([(start, [])])
        seen = {start}
        while ways:
            here, way = ways.popleft()
            if here in wanted:
                return way
            for arrow in ARROWS:
                there = getattr(buttons[here].neighbors, arrow)
                if there is not None and there not in seen:
                    seen.add(there)
                    ways.append((there, [*way, (arrow, there)]))
        raise AssertionError(f"no arrows lead from {start} to {wanted}")

    def choose(
        self, button: ButtonPlan, *, reads: int = 8, until: tuple[str, int] | None = None
    ) -> Answer:
        """Shows the menu, goes to ``button`` with the arrows and presses OK, then reads the disc
        ``reads`` times, or until an event comes."""
        self.show_menu()
        for arrow, _ in self.way_to({button.id}, self.menu.default_button):
            assert self.player.press(arrow, reads=0).taken
        self.assert_selected(button.id)
        answer = self.player.press("enter", reads=40 if until else reads, until=until)
        assert answer.taken
        return answer

    def assert_movie_goes_on(self) -> None:
        """No menu on the screen, the movie is read, and the key shows its menu again."""
        assert not self.menu_shows and self.has_popup
        assert self.player.read(4).size > 0
        self.show_menu()


def difference(screen: bytes, wanted: bytes, width: int) -> str:
    """Where two screens differ, and the first pixel that does (Y, Cr, Cb, opacity)."""
    line = 4 * width
    differ = [
        at for at in range(0, len(wanted), line) if screen[at : at + line] != wanted[at : at + line]
    ]
    first = next(
        at for at in range(differ[0], len(wanted), 4) if screen[at : at + 4] != wanted[at : at + 4]
    )
    place = first % line // 4, first // line
    pair = tuple(screen[first : first + 4]), tuple(wanted[first : first + 4])
    lines = f"lines {differ[0] // line} to {differ[-1] // line} differ"
    return f"{lines}; at {place} the library draws {pair[0]}, the disc has {pair[1]}"


def button_of(menu: MenuPlan, kind: str, number: int | None = None) -> ButtonPlan:
    """The button of a standard menu that does one thing: "audio", "subtitle" and "chapter" with
    their numbers, "menu", or "close"."""

    def does(button: ButtonPlan) -> tuple[str, int | None]:
        if button.audio is not None:
            return "audio", button.audio
        if button.subtitle is not None:
            return "subtitle", button.subtitle
        if button.jump is None:
            return "close", None
        if button.jump.kind is DestinationKind.CHAPTER:
            return "chapter", button.jump.chapter
        return button.jump.kind.value, None

    (found,) = (button for button in menu.buttons if does(button) == (kind, number))
    return found


def labelled(menu: MenuPlan, label: str) -> ButtonPlan:
    (found,) = (button for button in menu.buttons if button.label == label)
    return found


def assert_seeks(answer: Answer, seconds: float) -> None:
    """The player went to a time of the movie that plays, once, and stayed in its PlayList."""
    assert len(answer.values("SEEK")) == 1
    assert answer.time == pytest.approx(seconds, abs=0.5)
    assert answer.values("PLAYLIST") == [] and answer.values("END_OF_TITLE") == []


def listing(disc: PopupDisc, sound: int, subtitles: int) -> int:
    """The PlayList of « Film » that lists these tracks first."""
    wanted = SOUND_PID + sound - 1, TEXT_PID + subtitles - 1
    (found,) = (
        number
        for number in disc.playlists
        if disc.movie_clip(number) == "00001"
        and (disc.pids(number, "audio")[0], disc.pids(number, "pg")[0]) == wanted
    )
    return found


@pytest.fixture(params=["usual", "copy"])
def film(request: pytest.FixtureRequest, play: Play, popup_disc: PopupDisc) -> Iterator[Viewer]:
    """« Film » playing, its pop-up menu hidden: in its usual PlayList, that a button of the main
    menu plays without choosing a track, or in the copy that lists its second sound and its second
    subtitles first, for the button that chooses them.
    """
    copy = listing(popup_disc, 2, 2)
    assert copy > 4  # after those of the movies and of the main menu
    with play(popup_disc) as viewer:
        viewer.wait_for_main_menu()
        viewer.start(*{"usual": ("Lire", 1), "copy": ("VOST", copy)}[request.param])
        yield viewer


def test_the_main_menu_comes_first(play: Play, popup_disc: PopupDisc) -> None:
    """Nothing of a pop-up menu yet. This is also what fails first if ``libbluray_player.py`` does
    not understand the library."""
    with play(popup_disc) as viewer:
        viewer.wait_for_main_menu()
        assert viewer.playlist == 4
        assert viewer.player.size == (1920, 1080)
        # it is no pop-up menu: the key does nothing
        answer = viewer.player.press("popup")
        assert not answer.taken and viewer.menu_shows


class TestFilm:
    """The standard menu: three sounds, two subtitle tracks and none, three chapters."""

    def test_the_key_shows_the_menu_and_hides_it(self, film: Viewer) -> None:
        assert film.has_popup and not film.menu_shows
        # nothing but the key shows it
        for key in (*ARROWS, "enter"):
            assert not film.player.press(key).taken
            assert not film.menu_shows
        film.show_menu()
        # the movie goes on behind it, and it stays
        assert film.player.read(20).size > 0
        film.assert_selected(film.menu.default_button)
        answer = film.player.press("popup")
        assert answer.taken and answer.values("MENU") == [0]
        film.assert_movie_goes_on()

    def test_the_arrows_go_where_the_plan_says(self, film: Viewer) -> None:
        """Each arrow of each button, on a walk that never leaves the menu."""
        film.show_menu()
        buttons = {button.id: button for button in film.menu.buttons}
        left = {(button, arrow) for button in buttons for arrow in ARROWS}
        here = film.menu.default_button
        while left:
            arrows = [arrow for arrow in ARROWS if (here, arrow) in left]
            if arrows:
                left.remove((here, arrows[0]))
                steps = [(arrows[0], getattr(buttons[here].neighbors, arrows[0]) or here)]
            else:
                steps = film.way_to({button for button, _ in left}, here)
            for arrow, there in steps:
                film.player.press(arrow, reads=0)
                film.assert_selected(there)
                here = there

    @pytest.mark.parametrize("track", [1, 2, 3])
    def test_a_sound(self, film: Viewer, track: int) -> None:
        subtitles = film.subtitles
        answer = film.choose(button_of(film.menu, "audio", track))
        assert film.sound == SOUND_PID + track - 1
        assert film.subtitles == subtitles  # shown or not, as they were
        assert answer.values("PLAYLIST") == answer.values("SEEK") == []
        film.assert_movie_goes_on()

    @pytest.mark.parametrize("track", [0, 1, 2])
    def test_subtitles(self, film: Viewer, track: int) -> None:
        sound = film.sound
        answer = film.choose(button_of(film.menu, "subtitle", track))
        assert film.subtitles == (TEXT_PID + track - 1 if track else None)
        assert film.sound == sound
        assert answer.values("PLAYLIST") == answer.values("SEEK") == []
        film.assert_movie_goes_on()

    @pytest.mark.parametrize("chapter", [1, 2, 3])
    def test_a_chapter(self, film: Viewer, chapter: int) -> None:
        tracks = film.sound, film.subtitles
        answer = film.choose(button_of(film.menu, "chapter", chapter))
        assert_seeks(answer, [0, 3, 6][chapter - 1])
        assert film.player.state["CHAPTER"] == chapter
        assert (film.sound, film.subtitles) == tracks
        film.assert_movie_goes_on()

    def test_a_key_pressed_before_the_movie_has_jumped(self, film: Viewer) -> None:
        """The library only runs the commands of a button as it reads the disc, and takes the keys
        meanwhile: easy to do while the movie is paused. Another button is then the selected one,
        and the relay of the first never runs."""
        film.choose(button_of(film.menu, "chapter", 3), reads=0)
        film.player.press("left", reads=0)
        assert_seeks(film.player.read(8), 6)
        assert film.player.state["CHAPTER"] == 3
        film.assert_movie_goes_on()

    def test_the_main_menu(self, film: Viewer) -> None:
        film.choose(button_of(film.menu, "menu"), until=("PLAYLIST", 4))
        film.wait_for_main_menu()

    def test_close(self, film: Viewer) -> None:
        tracks = film.sound, film.subtitles
        answer = film.choose(button_of(film.menu, "close"))
        assert (film.sound, film.subtitles) == tracks
        assert answer.values("PLAYLIST") == answer.values("SEEK") == []
        film.assert_movie_goes_on()

    def test_one_choice_after_the_other(self, film: Viewer) -> None:
        """The menu opens again on its first button, and a choice does not undo another. They are
        kept: the main menu, then its button that chooses no track, play the PlayList that lists
        them first."""
        film.choose(button_of(film.menu, "subtitle", 1))
        film.choose(button_of(film.menu, "chapter", 2))
        film.choose(button_of(film.menu, "audio", 3))
        assert (film.sound, film.subtitles) == (SOUND_PID + 2, TEXT_PID)
        film.choose(button_of(film.menu, "menu"), until=("PLAYLIST", 4))
        film.wait_for_main_menu()
        film.start("Lire", listing(film.disc, 3, 1))
        assert (film.sound, film.subtitles) == (SOUND_PID + 2, TEXT_PID)
        film.choose(button_of(film.menu, "subtitle", 0))
        assert (film.sound, film.subtitles) == (SOUND_PID + 2, None)

    def test_the_key_of_the_main_menu_leaves_the_pop_up_menu(self, film: Viewer) -> None:
        film.show_menu()
        film.player.press("root_menu", reads=40, until=("PLAYLIST", 4))
        film.wait_for_main_menu()


class TestTheOthers:
    """« Bonus », whose menu was made by hand, and « Court », which has none."""

    @pytest.fixture
    def bonus(self, play: Play, popup_disc: PopupDisc) -> Iterator[Viewer]:
        with play(popup_disc) as viewer:
            viewer.wait_for_main_menu()
            viewer.start("Bonus", 2)
            assert viewer.has_popup and not viewer.menu_shows
            yield viewer

    def test_a_button_that_does_two_things(self, bonus: Viewer) -> None:
        answer = bonus.choose(labelled(bonus.menu, "Anglais, scène 2"))
        assert bonus.sound == SOUND_PID + 1
        assert_seeks(answer, 2)
        bonus.assert_movie_goes_on()

    def test_a_chapter_of_another_movie(self, bonus: Viewer) -> None:
        bonus.choose(labelled(bonus.menu, "Film, scène 3"), until=("PLAYLIST", 1))
        bonus.player.read(6)
        assert bonus.player.state["CHAPTER"] == 3
        bonus.assert_movie_goes_on()  # and its own menu shows

    def test_a_track_then_the_main_menu(self, bonus: Viewer) -> None:
        """The choice is kept: the movie then plays in its copy that lists this sound first."""
        bonus.choose(labelled(bonus.menu, "Anglais, menu"), until=("PLAYLIST", 4))
        bonus.wait_for_main_menu()
        bonus.start("Bonus", 10)
        assert bonus.disc.pids(10, "audio") == [SOUND_PID + 1, SOUND_PID]
        assert bonus.sound == SOUND_PID + 1

    def test_a_button_that_does_nothing_closes_the_menu(self, bonus: Viewer) -> None:
        bonus.choose(labelled(bonus.menu, "Rien"))
        bonus.assert_movie_goes_on()

    def test_the_movie_ends_with_its_menu_open(self, bonus: Viewer) -> None:
        bonus.show_menu()
        bonus.player.read(1500, until=("PLAYLIST", 4))
        bonus.wait_for_main_menu()

    def test_a_movie_without_a_menu_refuses_the_key(
        self, play: Play, popup_disc: PopupDisc
    ) -> None:
        with play(popup_disc) as viewer:
            viewer.wait_for_main_menu()
            viewer.start("Court", 3)
            assert not viewer.has_popup and not viewer.menu_shows
            assert not viewer.player.press("popup").taken
            assert not viewer.has_popup and not viewer.menu_shows


def test_a_disc_that_starts_with_its_movie(play: Play, copied_popup_disc: PopupDisc) -> None:
    """The first thing that the disc plays has a pop-up menu, and there is no other menu."""
    with play(copied_popup_disc) as viewer:
        viewer.player.read(40, until=("PLAYLIST", 1))
        assert viewer.player.read(6).size > 0
        assert viewer.has_popup and not viewer.menu_shows
        assert_seeks(viewer.choose(labelled(viewer.menu, "Scène 2")), 2)
        viewer.assert_movie_goes_on()
        assert viewer.player.press("popup").taken
        viewer.choose(labelled(viewer.menu, "Fermer"))
        viewer.assert_movie_goes_on()


def test_a_720_disc(play: Play, popup_disc_720: PopupDisc) -> None:
    """At 59.94 pictures a second, the menu on a plane of 1280×720."""
    with play(popup_disc_720) as viewer:
        viewer.wait_for_main_menu()
        viewer.start("Lire", 1)
        viewer.choose(button_of(viewer.menu, "audio", 2))
        assert viewer.sound == SOUND_PID + 1
        viewer.choose(button_of(viewer.menu, "subtitle", 1))
        assert (viewer.sound, viewer.subtitles) == (SOUND_PID + 1, TEXT_PID)
        assert_seeks(viewer.choose(button_of(viewer.menu, "chapter", 2)), 2)
        assert viewer.player.size == (1280, 720)
        viewer.assert_movie_goes_on()
