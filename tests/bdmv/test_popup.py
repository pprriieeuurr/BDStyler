"""The pop-up menus of a disc (``bdmv/popup.py``): what their buttons run over each PlayList of
their movie, and the files that they add to a disc.

The navigation is that of the real ``bdmvkit``, completed as when a disc is written; nothing is
encoded. A button is judged by what it does to a player during a movie (``popup_support.Player``),
the tracks being found by their places in the PlayList that plays.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv.bdmvkit_writer import _action, _button_arguments
from bdstyler.bdmv.chapter_jumps import CHAPTER_REGISTER, chapters_in_their_title
from bdstyler.bdmv.plan import (
    STOP,
    AudioPlan,
    ButtonImages,
    ButtonPlan,
    Destination,
    DiscPlan,
    MenuPlan,
    NeighborsPlan,
    SubtitlePlan,
    SubtitleSource,
    TitlePlan,
)
from bdstyler.bdmv.popup import (
    PopupFiles,
    clip_bytes,
    declare_buttons,
    popup_files,
    read_popups,
    write_popups,
)
from bdstyler.bdmv.popup_clip import clip_of, movie_start
from bdstyler.bdmv.popup_stream import PopupPage
from bdstyler.bdmv.stream_memory import (
    AUDIO_REGISTER,
    SUBTITLE_REGISTER,
    SUBTITLES_OFF,
    remembered_streams,
)
from bdstyler.diagnostics import bdparse
from bdstyler.models import FPS_23_976, Rect
from bdstyler.tasks import BackendError

from .popup_support import (
    Player,
    ReadGroup,
    flat,
    packets_of,
    pes_of,
    read_composition,
    read_objects,
    read_palette,
)

kit_nav = pytest.importorskip("bdmvkit.nav")
kit_hdmv = pytest.importorskip("bdmvkit.hdmv")
kit_program = pytest.importorskip("bdmvkit.program")
kit_playlist = pytest.importorskip("bdmvkit.playlist")

#: What the commands do, byte for byte as the format numbers them.
POPUP_OFF = bytes.fromhex("11000007 00000000 00000000")
ENABLE_BUTTON = bytes.fromhex("31800004")
LANGUAGES = ("fra", "eng", "deu", "spa")
#: The rate of the discs of these tests, 23.976 pictures a second, in a PlayList and in a menu.
RATE = 1
START = 27_000_000


# --------------------------------------------------------------------------- #
# A disc to plan and to play
# --------------------------------------------------------------------------- #
def button(
    name: str,
    jump: Destination | None = None,
    *,
    audio: int | None = None,
    subtitle: int | None = None,
    rect: Rect | None = None,
) -> ButtonPlan:
    return ButtonPlan(
        id=name,
        label=name,
        rect=rect or Rect(0, 0, 40, 20),
        images=ButtonImages(normal=f"{name}-n", selected=f"{name}-s", activated=f"{name}-a"),
        neighbors=NeighborsPlan(),
        jump=jump,
        audio=audio,
        subtitle=subtitle,
    )


def menu_of(number: int, slug: str, *buttons: ButtonPlan) -> MenuPlan:
    """A menu whose buttons are side by side."""
    placed = [replace(each, rect=Rect(50 * k, 100, 40, 20)) for k, each in enumerate(buttons)]
    return MenuPlan(
        number=number,
        slug=slug,
        source_id=f"menu-{slug}",
        name=f"Menu {slug}",
        width=480,
        height=200,
        background=f"{slug}-background",
        default_button=buttons[0].id,
        buttons=tuple(placed),
    )


def movie(
    number: int,
    *buttons: ButtonPlan,
    sounds: int = 1,
    subtitles: int = 0,
    shown: int | None = None,
    end: Destination = STOP,
) -> TitlePlan:
    """A movie of three chapters, with a pop-up menu if there are ``buttons``."""
    return TitlePlan(
        number=number,
        source_id=f"title-{number}",
        name=f"Film {number}",
        source=Path("film.mkv"),
        chapters=(0.0, 5.0, 10.0),
        audio=tuple(AudioPlan(language=language) for language in LANGUAGES[:sounds]),
        subtitles=tuple(
            SubtitlePlan(source=SubtitleSource.PGS, stream_index=9, language=language)
            for language in LANGUAGES[:subtitles]
        ),
        default_subtitle=shown,
        end=end,
        popup=menu_of(number, f"p{number}", *buttons) if buttons else None,
    )


def disc_of(*titles: TitlePlan, menu: Sequence[ButtonPlan] = ()) -> DiscPlan:
    """A disc of these movies, with a main menu if ``menu`` gives its buttons."""
    menus = (menu_of(1, "m1", *menu),) if menu else ()
    return DiscPlan(
        name="Disque",
        volume_label="DISQUE",
        frame_rate=FPS_23_976,
        first_play=Destination.to_menu(1) if menu else Destination.to_title(1),
        top_menu=Destination.to_menu(1) if menu else None,
        titles=titles,
        menus=menus,
    )


def paint(path: Path, size: tuple[int, int]) -> bytes:
    """Stands for the reading of a picture file: a picture of one color, that of its state."""
    colors = {"n": (60, 70, 80, 255), "s": (30, 90, 220, 255), "a": (250, 250, 250, 255)}
    return flat(Rect(0, 0, *size), colors.get(path.name[-1], (0, 0, 0, 0)))


def action_of(plan: DiscPlan) -> Callable[[Destination], str]:
    return partial(_action, slugs={menu.number: menu.slug for menu in plan.menus})


def program_of(plan: DiscPlan) -> Any:
    """The program that ``bdmvkit`` makes of the disc: it knows of no pop-up menu yet."""
    action = action_of(plan)
    slugs = {menu.number: menu.slug for menu in plan.menus}
    titles = [
        kit_program.Title(
            str(title.number),
            "clip.m2ts",
            chapters=list(title.chapters),
            audio=[kit_program.Audio(0x81, 2, each.language) for each in title.audio],
            subtitles=[
                kit_program.Subtitle(each.language, title.default_subtitle == place)
                for place, each in enumerate(title.subtitles, 1)
            ],
            end=action(title.end),
        )
        for title in plan.titles
    ]
    menus = [
        kit_program.Menu(
            menu.slug,
            "menu.m2ts",
            [kit_program.Button(each.id, *_button_arguments(each, slugs)) for each in menu.buttons],
        )
        for menu in plan.menus
    ]
    return kit_program.Program(titles, [], menus, first_play=action(plan.first_play))


def folder_of(plan: DiscPlan, root: Path) -> Path:
    """The folder that ``bdmvkit`` has written of the disc, but for the contents of the clips."""
    folder = root / "BDMV"
    for name in ("STREAM", "CLIPINF", "PLAYLIST", "BACKUP/CLIPINF", "BACKUP/PLAYLIST"):
        (folder / name).mkdir(parents=True)
    numbers = range(1, len(plan.titles) + len(plan.menus) + 1)
    for number in numbers:
        (folder / "STREAM" / f"{number:05d}.m2ts").write_bytes(b"clip")
        title = plan.titles[number - 1] if number <= len(plan.titles) else None
        audio = [(0x81, 2, each.language) for each in title.audio] if title else []
        texts = [each.language for each in title.subtitles] if title else []
        # each movie on a clock of its own
        start = START + 1_000 * number
        item = (f"{number:05d}", start, start + 450_000, 6, RATE, audio, texts, title is None, 0)
        data = kit_playlist.mpls([item], [(0, start), (0, start + 225_000)])
        for copy in (folder, folder / "BACKUP"):
            (copy / "PLAYLIST" / f"{number:05d}.mpls").write_bytes(data)
            (copy / "CLIPINF" / f"{number:05d}.clpi").write_bytes(b"information")
    return root


@dataclass
class Made:
    """The menus of a disc once it is written, and what its PlayLists list."""

    plan: DiscPlan
    folder: Path
    popups: list[PopupFiles]
    relisted: dict[int, tuple[int, tuple[int, ...], tuple[int, ...]]]
    objects: list[list[bytes]]
    links: dict[str, list[bytes]]  # what the buttons of the main menu run
    numbers: dict[str, int]  # of the titles and of the chapters on the disc

    def playlists_of(self, title: int) -> list[int]:
        """The PlayLists of a movie: its own, then its copies."""
        return [title, *(n for n, (source, _, _) in self.relisted.items() if source == title)]

    def group(self, playlist: int, name: str) -> ReadGroup:
        """The button ``name`` of the menu of ``playlist``, and its relay, as its stream says."""
        (popup,) = [each for each in self.popups if playlist in each.playlists]
        title = self.plan.titles[self.source(playlist) - 1]
        assert title.popup is not None
        names = [each.id for each in title.popup.buttons]
        (page,) = read_composition(popup.segments[0].payload).pages
        return page.groups[names.index(name)]

    def commands(self, playlist: int, name: str) -> tuple[bytes, ...]:
        """What the button ``name`` runs, all there is in its group."""
        (found,) = self.group(playlist, name).buttons
        return found.commands

    def source(self, playlist: int) -> int:
        return self.relisted[playlist][0] if playlist in self.relisted else playlist

    def press(self, playlist: int, name: str, **state: Any) -> Player:
        """What the button ``name`` does to a player, the page of the menu being then as it was."""
        group = self.group(playlist, name)
        player = Player(**state).press(group)
        assert player.enabled == group.default
        return player

    def sound(self, playlist: int, place: int) -> int:
        """The sound track of the movie that the PlayList lists at ``place``."""
        order = self.relisted.get(playlist, (0, (), ()))[1]
        return order[place - 1] if order else place

    def text(self, playlist: int, place: int) -> int:
        """The same for the subtitles."""
        order = self.relisted.get(playlist, (0, (), ()))[2]
        return order[place - 1] if order else place


def made(plan: DiscPlan, root: Path, *, pages: dict[int, PopupPage] | None = None) -> Made:
    """Takes a disc through the steps of the writer that concern its pop-up menus."""
    folder = folder_of(plan, root)
    pages = read_popups(plan, Path("assets"), paint) if pages is None else pages
    disc = SimpleNamespace(program=lambda *_arguments, **_options: program_of(plan))
    declare_buttons(disc, plan.titles, action_of(plan))
    with remembered_streams(folder) as relisted, chapters_in_their_title():
        navigation = kit_nav.Navigation(disc.program())
        links = {
            each.id: navigation.button(each)
            for menu in navigation.program.menus
            for each in menu.buttons
        }
        objects = navigation.objects()
        popups = popup_files(navigation, plan, pages, relisted, RATE)
    chapters = {f"chapter:{t}:{n}": place for (t, n), place in navigation.chapter_objects.items()}
    return Made(plan, folder, popups, dict(relisted), objects, links, navigation.numbers | chapters)


#: The buttons of a complete menu: each track, no subtitles, a chapter, elsewhere, and "close".
SOUNDS = [button(f"sound {number}", audio=number) for number in (1, 2, 3)]
TEXTS = [button(f"text {number}", subtitle=number) for number in (1, 2)]
OFF = button("no text", subtitle=0)
CHAPTER = button("chapter 3", Destination.to_chapter(1, 3))
CLOSE = button("close")


@pytest.fixture
def complete(tmp_path: Path) -> Made:
    """A movie of three sounds and two subtitle tracks whose pop-up menu chooses them all, and a
    main menu that chooses some of them too: the PlayList of the movie has copies."""
    film = movie(1, *SOUNDS, *TEXTS, OFF, CHAPTER, CLOSE, sounds=3, subtitles=2, shown=2)
    menu = [button("play", Destination.to_title(1), audio=2, subtitle=2)]
    return made(disc_of(film, menu=menu), tmp_path)


# --------------------------------------------------------------------------- #
# The tracks
# --------------------------------------------------------------------------- #
class TestTheTracks:
    def test_the_movie_has_copies_of_its_playlist(self, complete: Made) -> None:
        """What makes the rest worth testing: a set-top player only plays the first track that a
        PlayList lists, so that each choice has a copy that lists it first."""
        orders = [(sound, text) for _, sound, text in complete.relisted.values()]
        assert len(orders) == len(set(orders)) == 5
        assert {sound for sound, _ in orders} == {(), (2, 1, 3), (3, 1, 2)}
        assert {text for _, text in orders} == {(), (2, 1)}

    @pytest.mark.parametrize("track", [1, 2, 3])
    def test_a_sound_is_asked_by_its_place_in_the_playlist_that_plays(
        self, complete: Made, track: int
    ) -> None:
        for playlist in complete.playlists_of(1):
            player = complete.press(playlist, f"sound {track}", sound=9)
            assert complete.sound(playlist, player.sound) == track

    @pytest.mark.parametrize("track", [1, 2])
    def test_so_are_subtitles_which_are_then_shown(self, complete: Made, track: int) -> None:
        for playlist in complete.playlists_of(1):
            player = complete.press(playlist, f"text {track}", subtitle=9, sound=2)
            assert complete.text(playlist, player.subtitle) == track
            assert player.subtitles_shown
            assert player.sound == 2  # left as it was

    def test_no_subtitles(self, complete: Made) -> None:
        for playlist in complete.playlists_of(1):
            player = complete.press(playlist, "no text", subtitles_shown=True, sound=2)
            assert not player.subtitles_shown and player.sound == 2

    @pytest.mark.parametrize("shown", [True, False], ids=["shown", "hidden"])
    @pytest.mark.parametrize("text", [1, 2])
    def test_a_sound_leaves_the_subtitles_as_they_were(
        self, complete: Made, text: int, shown: bool
    ) -> None:
        """The command that chooses a sound also says whether the subtitles are shown: left at
        that, choosing a sound would hide them."""
        for playlist in complete.playlists_of(1):
            for name in ("sound 1", "sound 2", "sound 3"):
                player = complete.press(playlist, name, subtitle=text, subtitles_shown=shown)
                assert (player.subtitle, player.subtitles_shown) == (text, shown)

    def test_the_choice_is_kept_for_the_movies_to_come(self, complete: Made) -> None:
        """The registers hold the number of the track on the disc, not its place."""
        for playlist in complete.playlists_of(1):
            for track in (1, 2, 3):
                player = complete.press(playlist, f"sound {track}")
                assert player.registers == {AUDIO_REGISTER: track}
            for track in (1, 2):
                player = complete.press(playlist, f"text {track}")
                assert player.registers == {SUBTITLE_REGISTER: track}
            player = complete.press(playlist, "no text")
            assert player.registers == {SUBTITLE_REGISTER: SUBTITLES_OFF}
        assert (AUDIO_REGISTER, SUBTITLE_REGISTER) == (102, 100)

    def test_a_movie_without_subtitles_needs_no_question(self, tmp_path: Path) -> None:
        """Nothing to look at: the sound, the register that keeps it, the end of the menu."""
        disc = made(disc_of(movie(1, *SOUNDS[:2], sounds=2)), tmp_path)
        assert disc.commands(1, "sound 2") == (
            bytes.fromhex("51C00001 80020000 00000000"),  # SET_STREAM, sound 2
            bytes.fromhex("50400001 00000066 00000002"),  # MOVE 2 into the register 102
            POPUP_OFF,
        )

    def test_a_sound_and_subtitles_at_once(self, tmp_path: Path) -> None:
        both = button("both", audio=2, subtitle=1)
        neither = button("mute", audio=1, subtitle=0)
        film = movie(1, both, neither, sounds=2, subtitles=2)
        disc = made(disc_of(film), tmp_path)
        assert len(disc.playlists_of(1)) == 2
        for playlist in disc.playlists_of(1):
            player = disc.press(playlist, "both", subtitle=2)
            assert disc.sound(playlist, player.sound) == 2
            assert (player.subtitle, player.subtitles_shown) == (1, True)
            assert player.registers == {AUDIO_REGISTER: 2, SUBTITLE_REGISTER: 1}
            player = disc.press(playlist, "mute", sound=2, subtitle=2, subtitles_shown=True)
            assert disc.sound(playlist, player.sound) == 1
            assert not player.subtitles_shown

    def test_the_popup_menu_alone_makes_the_disc_keep_the_choice(self, tmp_path: Path) -> None:
        """No menu of the disc chooses anything: the copies, the registers and what the movies do of
        them come from the buttons of the pop-up menu."""
        film = movie(1, *SOUNDS[:2], *TEXTS, sounds=2, subtitles=2, end=Destination.to_title(2))
        disc = made(disc_of(film, movie(2, sounds=2, subtitles=2)), tmp_path)
        assert {source for source, _, _ in disc.relisted.values()} == {1, 2}
        chosen = disc.press(1, "sound 2").registers | disc.press(1, "text 2").registers
        # what the second movie plays then: its commands say the register that they look at
        start = b"".join(disc.objects[disc.numbers["title:2"] - 1])
        for register, track in chosen.items():
            assert bytes.fromhex("48400200") + register.to_bytes(4, "big") in start
            assert track == 2

    def test_the_first_sound_chosen_again_over_a_copy(self, tmp_path: Path) -> None:
        """It is number 2 for the player there: the movie to come, which has none of the other
        sounds chosen, asks for its own first one — whichever was chosen, the third too."""
        film = movie(1, SOUNDS[0], SOUNDS[2], sounds=3)
        disc = made(disc_of(film, movie(2, sounds=2)), tmp_path)
        (copy,) = disc.playlists_of(1)[1:]
        player = disc.press(copy, "sound 1")
        assert (player.sound, player.registers) == (2, {AUDIO_REGISTER: 1})
        assert disc.objects[disc.numbers["title:2"] - 1][:2] == [
            bytes.fromhex("48400400 00000066 00000001"),  # if the register 102 is 1 or more
            bytes.fromhex("51C00001 80010000 00000000"),  # SET_STREAM, sound 1
        ]

    @pytest.mark.parametrize("sounds", [1, 32])
    def test_as_many_tracks_as_a_playlist_can_list(self, tmp_path: Path, sounds: int) -> None:
        texts = 32
        last = [button("sound", audio=sounds), button("text", subtitle=texts)]
        film = replace(
            movie(1, *last),
            audio=(AudioPlan(),) * sounds,
            subtitles=(SubtitlePlan(source=SubtitleSource.PGS, stream_index=9),) * texts,
        )
        disc = made(disc_of(film), tmp_path)
        for playlist in disc.playlists_of(1):
            sound = disc.press(playlist, "sound")
            assert disc.sound(playlist, sound.sound) == sounds
            text = disc.press(playlist, "text")
            assert disc.text(playlist, text.subtitle) == texts


# --------------------------------------------------------------------------- #
# The end of the menu, and where a button leads
# --------------------------------------------------------------------------- #
class TestWhereItLeads:
    def test_every_button_closes_the_menu(self, complete: Made) -> None:
        popup = complete.plan.titles[0].popup
        assert popup is not None
        for playlist in complete.playlists_of(1):
            for each in popup.buttons:
                assert complete.press(playlist, each.id).closed

    def test_a_button_that_does_nothing_is_there_to_close(self, complete: Made) -> None:
        for playlist in complete.playlists_of(1):
            assert complete.commands(playlist, "close") == (POPUP_OFF,)

    def test_a_chapter_of_the_movie_is_a_mark_of_the_playlist_that_plays(
        self, complete: Made
    ) -> None:
        """The movie goes on from there: no PlayList starts, and its tracks stay. The marks count
        from 0."""
        for playlist in complete.playlists_of(1):
            player = complete.press(playlist, "chapter 3", sound=3, subtitle=2)
            assert (player.closed, player.went) == (True, ("mark", 2))
            assert (player.sound, player.subtitle, player.registers) == (3, 2, {})

    def test_the_end_of_the_menu_after_a_chapter(self, complete: Made) -> None:
        """A set-top player runs nothing after the link, nor after the end of the menu: when the end
        came first, a Panasonic DP-UB150 closed the menu and stayed in the chapter
        (docs/QUALIFICATION.md §5). The relay is there for it. The button does as much after the
        link, for libbluray, which may never come to the relay."""
        for playlist in complete.playlists_of(1):
            button, relay = complete.group(playlist, "chapter 3").buttons
            back = ENABLE_BUTTON + button.id.to_bytes(4, "big") + bytes(4)
            assert button.commands == (
                ENABLE_BUTTON + relay.id.to_bytes(4, "big") + bytes(4),
                bytes.fromhex("22850000 00000002 00000000"),  # LINK_MK 2
                back,
                POPUP_OFF,
            )
            assert relay.commands == (back, POPUP_OFF)
            assert (button.auto, relay.auto) == (0, 0x80)

    def test_the_others_need_none(self, complete: Made) -> None:
        popup = complete.plan.titles[0].popup
        assert popup is not None
        for playlist in complete.playlists_of(1):
            relayed = [
                each.id
                for each in popup.buttons
                if len(complete.group(playlist, each.id).buttons) > 1
            ]
            assert relayed == ["chapter 3"]

    def test_the_movie_itself_starts_again_from_its_first_mark(self, tmp_path: Path) -> None:
        again = [
            button("again", Destination.to_title(1)),
            button("chapter 1", Destination.to_chapter(1, 1)),
        ]
        disc = made(disc_of(movie(1, *again)), tmp_path)
        relays = set()
        for name in ("again", "chapter 1"):
            player = disc.press(1, name)
            assert (player.closed, player.went) == (True, ("mark", 0))
            relays.add(disc.group(1, name).buttons[1].id)
        assert len(relays) == 2  # each has its own

    def test_tracks_then_a_chapter(self, tmp_path: Path) -> None:
        scene = button("scene", Destination.to_chapter(1, 2), audio=2, subtitle=2)
        disc = made(disc_of(movie(1, scene, sounds=2, subtitles=2)), tmp_path)
        assert len(disc.playlists_of(1)) == 4
        for playlist in disc.playlists_of(1):
            player = disc.press(playlist, "scene")
            assert disc.sound(playlist, player.sound) == 2
            assert disc.text(playlist, player.subtitle) == 2 and player.subtitles_shown
            assert player.registers == {AUDIO_REGISTER: 2, SUBTITLE_REGISTER: 2}
            assert (player.closed, player.went) == (True, ("mark", 1))
            # chosen before the jump, by the button itself: its relay only closes the menu
            _, relay = disc.group(playlist, "scene").buttons
            assert relay.commands[1:] == (POPUP_OFF,)

    def test_elsewhere_is_the_jump_of_a_menu(self, tmp_path: Path) -> None:
        """Another movie, a chapter of another movie, the main menu: the movie ends there, and its
        menu with it."""
        away = [
            button("other", Destination.to_title(2)),
            button("its first chapter", Destination.to_chapter(2, 1)),
            button("its last chapter", Destination.to_chapter(2, 3)),
            button("menu", Destination.to_menu(1)),
        ]
        menu = [button("play", Destination.to_title(1))]
        disc = made(disc_of(movie(1, *away), movie(2), menu=menu), tmp_path)
        assert disc.press(1, "other").went == ("title", 2)
        assert disc.press(1, "its first chapter").went == ("title", 2)
        # through the title of the movie, which goes on to the chapter the register names
        last_chapter = disc.press(1, "its last chapter")
        assert last_chapter.went == ("title", 2)
        assert last_chapter.registers[CHAPTER_REGISTER] == 3
        assert disc.press(1, "menu").went == ("title", 3)  # the menus come after the movies
        # nothing is left to do once the movie has ended: none has a relay
        assert [len(disc.group(1, each.id).buttons) for each in away] == [1] * 4
        # the object of that chapter, to which the title goes, plays the PlayList 2 from its third
        # mark
        title_object = disc.objects[disc.numbers["title:2"] - 1]
        assert title_object[:2] == [
            kit_hdmv.if_equal(CHAPTER_REGISTER, 3),
            kit_hdmv.jump_object(disc.numbers["chapter:2:3"]),
        ]
        last = disc.objects[disc.numbers["chapter:2:3"]]
        assert bytes.fromhex("42C20000 00000002 00000002") in last

    @pytest.mark.parametrize("shown", [True, False], ids=["shown", "hidden"])
    def test_tracks_then_elsewhere(self, tmp_path: Path, shown: bool) -> None:
        """On the PlayList that plays too: the button used to ask for the track by its number on the
        disc, and to hide the subtitles, for the instant before its jump."""
        away = button("menu", Destination.to_menu(1), audio=2)
        play = button("play", Destination.to_title(1))
        film = movie(1, away, sounds=2, subtitles=2)
        disc = made(disc_of(film, menu=[play]), tmp_path)
        assert len(disc.playlists_of(1)) == 2
        for playlist in disc.playlists_of(1):
            player = disc.press(playlist, "menu", subtitle=2, subtitles_shown=shown)
            assert disc.sound(playlist, player.sound) == 2
            assert (player.subtitle, player.subtitles_shown) == (2, shown)
            assert player.registers[AUDIO_REGISTER] == 2
            assert player.went == ("title", 2)

    @pytest.mark.parametrize("chapter", [1, 2], ids=["its start", "a chapter"])
    def test_a_sound_then_another_movie(self, tmp_path: Path, chapter: int) -> None:
        """That movie shows its own subtitles: the register that tells it that the button chose its
        tracks is only for a button that chose subtitles, and asking for a sound hides them."""
        there = Destination.to_chapter(2, chapter)
        buttons = [
            button("sound", there, audio=2),
            button("both", there, audio=2, subtitle=2),
            button("neither", there),
        ]
        film = movie(1, *buttons, sounds=2, subtitles=2)
        disc = made(disc_of(film, movie(2, sounds=2, subtitles=2, shown=2)), tmp_path)
        chose = {kit_nav.STREAMS_REG: 1}
        kept = {CHAPTER_REGISTER: 2} if chapter == 2 else {}  # the chapter to start the movie at
        for playlist in disc.playlists_of(1):
            assert disc.press(playlist, "sound").registers == {AUDIO_REGISTER: 2} | kept
            both = {AUDIO_REGISTER: 2, SUBTITLE_REGISTER: 2}
            assert disc.press(playlist, "both").registers == both | chose | kept
            assert disc.press(playlist, "neither").registers == kept
            assert disc.press(playlist, "sound").went == disc.press(playlist, "neither").went

    def test_a_jump_that_leads_nowhere_only_closes(self, tmp_path: Path) -> None:
        """What the plan makes of a jump to a title that the disc does not have."""
        disc = made(disc_of(movie(1, button("lost", STOP))), tmp_path)
        assert disc.commands(1, "lost") == (POPUP_OFF,)


# --------------------------------------------------------------------------- #
# The PlayLists that share a menu
# --------------------------------------------------------------------------- #
class TestTheClips:
    def test_each_playlist_of_the_movie_has_its_menu_once(self, complete: Made) -> None:
        listed = [number for popup in complete.popups for number in popup.playlists]
        assert sorted(listed) == sorted(complete.playlists_of(1)) and len(listed) == 6

    def test_playlists_whose_buttons_run_the_same_share_a_clip(self, tmp_path: Path) -> None:
        """The main menu alone chooses the sound: the pop-up menu is the same over each copy."""
        menu = [button(name, Destination.to_title(1), audio=n) for n, name in enumerate("abc", 1)]
        film = movie(1, CHAPTER, CLOSE, sounds=3)
        disc = made(disc_of(film, menu=menu), tmp_path)
        assert [popup.playlists for popup in disc.popups] == [tuple(disc.playlists_of(1))]
        assert len(disc.playlists_of(1)) == 3

    def test_the_same_pictures_serve_them_all(self, complete: Made) -> None:
        """Only the composition, which holds the commands, is not the same."""
        first, *others = complete.popups
        assert len(others) >= 2
        for popup in others:
            assert popup.segments[0] != first.segments[0]
            assert popup.segments[1:] == first.segments[1:]

    def test_two_movies_with_a_menu_each(self, tmp_path: Path) -> None:
        one = movie(1, button("a", Destination.to_title(2)), CLOSE)
        two = movie(3, button("b", Destination.to_chapter(3, 2)), CLOSE)
        disc = made(disc_of(one, movie(2), two), tmp_path)
        assert [popup.playlists for popup in disc.popups] == [(1,), (3,)]
        assert disc.press(1, "a").went == ("title", 2)
        assert disc.press(3, "b").went == ("mark", 1)

    def test_buttons_of_two_menus_may_have_the_same_name(self, tmp_path: Path) -> None:
        """Identifiers are those of a menu: a menu copied from a movie to another keeps them."""
        one = movie(1, button("go", Destination.to_chapter(1, 2)))
        two = movie(2, button("go", Destination.to_chapter(2, 3)))
        disc = made(disc_of(one, two), tmp_path)
        assert disc.press(1, "go").went == ("mark", 1)
        assert disc.press(2, "go").went == ("mark", 2)


# --------------------------------------------------------------------------- #
# The files
# --------------------------------------------------------------------------- #
def files_of(folder: Path) -> dict[str, bytes]:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


class TestTheFiles:
    def test_they_are_added_after_those_of_the_disc(self, complete: Made) -> None:
        before = files_of(complete.folder)
        clips = write_popups(complete.folder, complete.popups)
        after = files_of(complete.folder)
        # a movie and a menu: the clips of the pop-up menu take the numbers that follow
        names = [f"{number:05d}" for number in range(3, 3 + len(complete.popups))]
        assert [path.name for path in clips] == [f"{name}.m2ts" for name in names]
        assert set(after) - set(before) == {
            file
            for name in names
            for file in (
                f"BDMV/STREAM/{name}.m2ts",
                f"BDMV/CLIPINF/{name}.clpi",
                f"BDMV/BACKUP/CLIPINF/{name}.clpi",
            )
        }
        lists = {f"{number:05d}.mpls" for number in complete.playlists_of(1)}
        changed = {name for name, data in before.items() if after[name] != data}
        assert changed == {
            f"{folder}/{name}"
            for name in lists
            for folder in ("BDMV/PLAYLIST", "BDMV/BACKUP/PLAYLIST")
        }

    def test_the_backup_is_the_same(self, complete: Made) -> None:
        write_popups(complete.folder, complete.popups)
        folder = complete.folder / "BDMV"
        for kind in ("PLAYLIST", "CLIPINF"):
            assert files_of(folder / kind) == files_of(folder / "BACKUP" / kind)

    def test_each_playlist_plays_the_clip_of_its_own_buttons(self, complete: Made) -> None:
        clips = write_popups(complete.folder, complete.popups)
        for popup, clip in zip(complete.popups, clips, strict=True):
            carried = pes_of(packets_of(clip.read_bytes()), 0x1400)
            composition = popup.segments[0].payload
            assert carried[0].payload[3:] == composition
            for number in popup.playlists:
                playlist = complete.folder / "BDMV" / "PLAYLIST" / f"{number:05d}.mpls"
                data = playlist.read_bytes()
                (path,) = bdparse.parse_mpls(data)["subpaths"]
                assert [played["clip"] for played in path["items"]] == [clip.stem]
                assert carried[0].pts == 2 * movie_start(data)

    def test_each_movie_has_its_menu_on_its_own_clock(self, tmp_path: Path) -> None:
        disc = made(disc_of(movie(1, CLOSE), movie(2, CLOSE)), tmp_path)
        clips = write_popups(disc.folder, disc.popups)
        starts = [pes_of(packets_of(clip.read_bytes()), 0x1400)[0].pts for clip in clips]
        assert starts == [2 * (START + 1_000), 2 * (START + 2_000)]


class TestThePictures:
    def test_each_file_is_read_at_the_size_of_what_it_shows(self) -> None:
        asked: dict[str, tuple[int, int]] = {}

        def read(path: Path, size: tuple[int, int]) -> bytes:
            asked[path.as_posix()] = size
            return paint(path, size)

        film = movie(1, button("a"), button("b"))
        pages = read_popups(disc_of(film, movie(2)), Path("folder"), read)
        assert list(pages) == [1]
        assert asked == {
            "folder/p1-background": (480, 200),
            **{f"folder/{name}-{state}": (40, 20) for name in "ab" for state in "nsa"},
        }

    def test_each_state_of_a_button_is_the_picture_of_its_own_file(self, tmp_path: Path) -> None:
        """The selected state and the activated one swapped, a menu would seem to press its button
        as it opens; no picture of the menu would be missing."""
        grays = {"n": 40, "s": 140, "a": 240}

        def read(path: Path, size: tuple[int, int]) -> bytes:
            gray = grays.get(path.name[-1])
            return flat(Rect(0, 0, *size), (gray, gray, gray, 255) if gray else (0, 0, 0, 0))

        plan = disc_of(movie(1, button("a"), button("b")))
        (popup,) = made(plan, tmp_path, pages=read_popups(plan, Path("folder"), read)).popups
        objects, palette = read_objects(popup.segments), read_palette(popup.segments[1].payload)
        (page,) = read_composition(popup.segments[0].payload).pages
        assert len(page.groups) == 2  # nothing around the buttons: this panel is empty
        for group in page.groups:
            (own,) = group.buttons
            for (first, last), gray in [
                (own.normal, 40),
                (own.selected, 140),
                (own.activated, 240),
            ]:
                assert first == last  # a still picture
                (entry,) = set(objects[first].pixels)
                luma, cr, cb, opacity = palette[entry]
                assert luma == pytest.approx(16 + 219 * gray / 255, abs=1)
                assert (cr, cb, opacity) == (128, 128, 255)

    def test_the_menu_that_cannot_be_written_is_named(self) -> None:
        many = [button(str(k)) for k in range(256)]
        film = movie(1, button("a"))
        assert film.popup is not None
        crowded = replace(
            film,
            popup=replace(
                film.popup,
                name="Menu pop-up de « Film »",
                default_button="0",
                width=1920,
                height=1080,
                buttons=tuple(
                    replace(each, rect=Rect(16 * (k % 100), 16 * (k // 100), 8, 8))
                    for k, each in enumerate(many)
                ),
            ),
        )
        with pytest.raises(
            BackendError, match=r"^Menu pop-up de « Film » : trop de boutons .*\)\.$"
        ):
            read_popups(disc_of(crowded), Path("folder"), paint)


# --------------------------------------------------------------------------- #
# A disc without a pop-up menu
# --------------------------------------------------------------------------- #
class TestWithoutOne:
    MENU = (
        button("play", Destination.to_title(1), audio=2, subtitle=2),
        button("other", Destination.to_chapter(2, 2)),
        button("voice", audio=2),
    )
    MOVIES = (movie(1, sounds=2, subtitles=2, shown=1), movie(2, sounds=2))

    def test_the_program_of_the_disc_is_not_touched(self) -> None:
        disc = SimpleNamespace(program=object())
        before = disc.program
        declare_buttons(disc, self.MOVIES, lambda destination: "")
        assert disc.program is before

    def test_nothing_is_read_and_nothing_is_written(self, tmp_path: Path) -> None:
        plan = disc_of(*self.MOVIES, menu=self.MENU)

        def read(path: Path, size: tuple[int, int]) -> bytes:
            raise AssertionError(path)

        assert read_popups(plan, Path("folder"), read) == {}
        disc = made(plan, tmp_path)
        assert disc.popups == []
        before = files_of(disc.folder)
        assert write_popups(disc.folder, disc.popups) == []
        assert files_of(disc.folder) == before
        assert clip_bytes(plan) == 0

    def test_a_menu_that_chooses_no_track_changes_nothing_of_the_disc(self, tmp_path: Path) -> None:
        """The movie objects, the buttons of the menus and the PlayLists of the disc are, to the
        byte, those of the same disc without it; only its own PlayLists name its clip."""
        first, second = self.MOVIES
        quiet = replace(first, popup=menu_of(1, "p1", CHAPTER, CLOSE))
        without = made(disc_of(first, second, menu=self.MENU), tmp_path / "without")
        with_one = made(disc_of(quiet, second, menu=self.MENU), tmp_path / "with")
        assert with_one.objects == without.objects
        assert with_one.links == without.links
        assert with_one.relisted == without.relisted
        assert files_of(with_one.folder) == files_of(without.folder)
        write_popups(with_one.folder, with_one.popups)
        after, before = files_of(with_one.folder), files_of(without.folder)
        own = {f"{number:05d}.mpls" for number in with_one.playlists_of(1)}
        assert {Path(name).name for name in before if after[name] != before[name]} == own


# --------------------------------------------------------------------------- #
# The room that they take
# --------------------------------------------------------------------------- #
class TestTheRoom:
    def test_it_is_counted_before_anything_is_drawn(self, complete: Made) -> None:
        clips = write_popups(complete.folder, complete.popups)
        assert sum(clip.stat().st_size for clip in clips) <= clip_bytes(complete.plan)

    @pytest.mark.parametrize(("texts", "lists"), [((2,), 7), ((0, 1, 2), 9)])
    def test_even_for_pictures_that_nothing_compresses(
        self, tmp_path: Path, texts: tuple[int, ...], lists: int
    ) -> None:
        """And for as many copies of the PlayList as the choices make: two sounds after the first,
        and as many subtitle tracks, of which one is not chosen by any button but shown as the
        movie starts."""
        chance = random.Random(8)
        colors = [bytes([12 * k, 255 - 12 * k, 90, 255]) for k in range(20)]

        def noise(path: Path, size: tuple[int, int]) -> bytes:
            return b"".join(chance.choice(colors) for _ in range(size[0] * size[1]))

        choices = [button(f"s{n}", audio=n) for n in (1, 2, 3)]
        choices += [button(f"t{n}", subtitle=n) for n in texts]
        plan = disc_of(movie(1, *choices, sounds=3, subtitles=3, shown=3))
        disc = made(plan, tmp_path, pages=read_popups(plan, Path("folder"), noise))
        assert len(disc.popups) == len(disc.playlists_of(1)) == lists
        sizes = [len(clip_of(popup.segments, START).data) for popup in disc.popups]
        assert sum(sizes) <= clip_bytes(plan) < 3 * sum(sizes)

    def test_each_clip_fits_in_its_share(self, tmp_path: Path) -> None:
        """Four large buttons on a panel, pictures without two pixels alike side by side: the
        states count as much as the panel does. Room for two PlayLists is counted, the least that
        any movie with a menu gets; this one has one."""
        chance = random.Random(8)
        colors = [bytes([12 * k, 255 - 12 * k, 90, 255]) for k in range(20)]
        # each pixel is another color than the one before it, the last one than the first
        noise = b"".join(colors[k % 10 + chance.choice((0, 10))] for k in range(4_090))

        def read(path: Path, size: tuple[int, int]) -> bytes:
            length = 4 * size[0] * size[1]
            return (noise * (length // len(noise) + 1))[:length]

        film = movie(1, *(button(name) for name in "abcd"))
        assert film.popup is not None
        large = tuple(
            replace(each, rect=Rect(20 + 310 * k, 300, 300, 120))
            for k, each in enumerate(film.popup.buttons)
        )
        film = replace(film, popup=replace(film.popup, width=1280, height=720, buttons=large))
        plan = disc_of(film)
        disc = made(plan, tmp_path, pages=read_popups(plan, Path("folder"), read))
        (popup,) = disc.popups
        size = len(clip_of(popup.segments, START).data)
        # a byte a pixel at least: the frame, where the buttons have three pictures instead of one
        assert size > 1280 * 720 + 2 * 4 * 300 * 120
        assert size <= clip_bytes(plan) / 2 < 1.2 * size
