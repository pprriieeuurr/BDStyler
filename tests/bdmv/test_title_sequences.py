"""Titles played one after the other by a button (:mod:`bdstyler.bdmv.title_sequences`), on the
navigation of the real ``bdmvkit``: no video is read nor written.

What the disc does is found by running its movie objects (:class:`Player`) as a player would,
from a button and on past the end of each movie, with its general registers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.stream_memory import remembered_streams
from bdstyler.bdmv.title_sequences import (
    SEQUENCE_REGISTER,
    SequenceStart,
    played_in_turn,
    starting,
)
from bdstyler.diagnostics import bdparse

hdmv = pytest.importorskip("bdmvkit.hdmv")
kit_nav = pytest.importorskip("bdmvkit.nav")
kit_program = pytest.importorskip("bdmvkit.program")
kit_playlist = pytest.importorskip("bdmvkit.playlist")

#: Titles of the disc under test; the menu comes after them in the index.
TITLES = 4
MENU = TITLES + 1


def program(buttons: list[Any], *, ends: dict[int, str] | None = None, menu: bool = True) -> Any:
    """``TITLES`` titles with two chapters and two subtitle tracks, each ending on the menu
    unless ``ends`` says otherwise (number -> action), and a menu with ``buttons``.
    """
    titles = [
        kit_program.Title(
            str(number),
            "clip.m2ts",
            chapters=[0.0, 5.0],
            audio=[kit_program.Audio(0x81, 2, "eng")],
            subtitles=[kit_program.Subtitle("fra", False), kit_program.Subtitle("eng", False)],
            end=(ends or {}).get(number, "menu:main" if menu else "stop"),
        )
        for number in range(1, TITLES + 1)
    ]
    menus = [kit_program.Menu("main", "menu.m2ts", buttons)] if menu else []
    return kit_program.Program(titles, [], menus, first_play="menu:main" if menu else "title:2")


def button(name: str, action: str, sequence: int | None = None, **kwargs: Any) -> Any:
    return kit_program.Button(name, starting(action, sequence), **kwargs)


def words(command: bytes) -> bdparse.Command:
    return (
        int.from_bytes(command[0:4], "big"),
        int.from_bytes(command[4:8], "big"),
        int.from_bytes(command[8:12], "big"),
    )


@dataclass
class Written:
    """The commands of every button and the movie objects of a disc, and its folder."""

    buttons: list[list[bytes]]
    objects: list[list[bytes]]
    root: Path

    def title_of(self, playlist: int) -> int:
        """The title that ``playlist`` plays, by its clip."""
        data = (self.root / "BDMV" / "PLAYLIST" / f"{playlist:05d}.mpls").read_bytes()
        return int(bdparse.parse_mpls(data)["items"][0]["clip"])


@dataclass
class Player:
    """The general registers of a player, running the commands of a disc."""

    disc: Written
    registers: dict[int, int] = field(default_factory=dict)
    #: Where the last movie object that played a PlayList goes on once it has played.
    after: tuple[list[bytes], int] | None = None

    def run(self, commands: list[bytes], position: int = 0) -> tuple[str, int, int]:
        """Runs ``commands`` up to the next PlayList played, title jumped to, or the end."""
        for _ in range(1000):
            if position >= len(commands):
                return "END", 0, 0
            command = words(commands[position])
            insn = bdparse.Instruction.decode(command[0])
            if insn.group == 1:  # equal to, at least
                value, wanted = self.registers.get(command[1], 0), command[2]
                holds = {2: value == wanted, 4: value >= wanted}[insn.compare_option]
                position += 1 if holds else 2
                continue
            if insn.name == "GOTO":
                position = command[1]
                continue
            if insn.name in ("PLAY_PL", "PLAY_PL_PM"):
                self.after = commands, position + 1
                return insn.name, command[1], command[2]
            if insn.name == "JUMP_OBJECT":
                commands, position = self.disc.objects[command[1]], 0
                continue
            if insn.name == "JUMP_TITLE":
                return insn.name, command[1], 0
            if insn.name == "MOVE":
                self.registers[command[1]] = command[2]
            position += 1
        raise AssertionError("endless commands")

    def title(self, number: int) -> tuple[str, int, int]:
        """The object of BD title ``number`` (the movies and the menu come in this order)."""
        return self.run(self.disc.objects[number - 1])

    def press(self, commands: list[bytes]) -> list[int]:
        """Presses a button and lets the movies play to the end: the titles played, then the
        menu (``MENU``), 0 for a stop.
        """
        played: list[int] = []
        outcome = self.run(commands)
        for _ in range(20):
            name, number, _ = outcome
            if name == "JUMP_TITLE":
                if number > TITLES:
                    return [*played, number]
                outcome = self.title(number)
                continue
            if name in ("PLAY_PL", "PLAY_PL_PM"):
                played.append(self.disc.title_of(number))
                assert self.after is not None
                outcome = self.run(*self.after)
                continue
            return [*played, 0]
        raise AssertionError(f"the movies never end: {played}")


def folder_of(source: Any, root: Path) -> Path:
    """A disc folder holding the PlayLists that ``bdmvkit`` would write for the titles."""
    for folder in ("BDMV/PLAYLIST", "BDMV/BACKUP/PLAYLIST"):
        (root / folder).mkdir(parents=True, exist_ok=True)
        for number, title in enumerate(source.titles, 1):
            pg = ["fra"] * len(title.subtitles)
            audio = [(0x81, 2, "eng")] * len(title.audio)
            item = (f"{number:05d}", 0, 450_000, 6, 4, audio, pg, False, 0)
            data = kit_playlist.mpls([item], [(0, 0), (0, 225_000)])
            (root / folder / f"{number:05d}.mpls").write_bytes(data)
    return root


def written(source: Any, sequences: tuple[tuple[int, ...], ...], tmp_path: Path) -> Written:
    """The disc of ``source`` as the writer makes it."""
    root = folder_of(source, tmp_path / "disc")
    with played_in_turn(sequences), remembered_streams(root):
        navigation = kit_nav.Navigation(source)
        buttons = [navigation.button(b) for b in source.buttons()]
        return Written(buttons, navigation.objects(), root)


def plain(source: Any) -> tuple[list[list[bytes]], list[list[bytes]]]:
    navigation = kit_nav.Navigation(source)
    return [navigation.button(b) for b in source.buttons()], navigation.objects()


BUTTONS = [
    button("all", "title:1", 1),
    button("others", "title:3", 2),
    button("one", "title:2"),
    button("third", "title:3"),
    button("chapter", "chapter:2:2"),
    button("subtitled", "title:1", 1, subtitle=2),
]
SEQUENCES = ((1, 2, 3, 4), (3, 1))


@pytest.fixture
def disc(tmp_path: Path) -> Written:
    return written(program(BUTTONS), SEQUENCES, tmp_path)


def commands_of(disc: Written, name: str) -> list[bytes]:
    return disc.buttons[[each.id for each in BUTTONS].index(name)]


def pressed(disc: Written, name: str, player: Player | None = None) -> list[int]:
    return (player or Player(disc)).press(commands_of(disc, name))


class TestSequences:
    def test_the_titles_of_a_list_play_one_after_the_other(self, disc: Written) -> None:
        assert pressed(disc, "all") == [1, 2, 3, 4, MENU]
        assert pressed(disc, "others") == [3, 1, MENU]

    def test_a_title_started_alone_ends_as_its_end_says(self, disc: Written) -> None:
        player = Player(disc)
        for name in ("one", "third", "chapter"):
            assert pressed(disc, name, player) == pressed(disc, name)
        assert pressed(disc, "one") == [2, MENU]
        assert pressed(disc, "chapter") == [2, MENU]

    def test_a_title_started_alone_after_a_list_still_ends_as_its_end_says(
        self, disc: Written
    ) -> None:
        """The register holds the list of the button pressed last (the user went back to the
        menu in the middle of it, with the Top Menu key).
        """
        player = Player(disc)
        player.run(commands_of(disc, "all"))  # the register holds its list
        assert player.registers[SEQUENCE_REGISTER] == 1
        for name, title in (("one", 2), ("third", 3), ("chapter", 2)):
            assert pressed(disc, name, Player(disc, dict(player.registers))) == [title, MENU]

    def test_the_end_of_the_last_title_applies_and_does_not_start_the_list_again(
        self, tmp_path: Path
    ) -> None:
        """The last title of the list leads to another of its titles, which then plays alone."""
        source = program(BUTTONS, ends={4: "title:1", 1: "menu:main"})
        disc = written(source, SEQUENCES, tmp_path)
        assert pressed(disc, "all") == [1, 2, 3, 4, 1, MENU]

    def test_the_start_of_the_disc_clears_the_register(self, disc: Written) -> None:
        first_play = disc.objects[TITLES + 1]
        player = Player(disc, {SEQUENCE_REGISTER: 1})
        assert player.press(first_play) == [MENU]
        assert player.registers[SEQUENCE_REGISTER] == 0

    def test_without_a_menu_the_top_menu_key_plays_the_first_title_alone(
        self, tmp_path: Path
    ) -> None:
        disc = written(program([], menu=False), ((1, 2),), tmp_path)
        for index in (TITLES, TITLES + 1):  # First Playback, Top Menu
            player = Player(disc, {SEQUENCE_REGISTER: 1})
            assert player.press(disc.objects[index])[-1] == 0
            assert player.registers[SEQUENCE_REGISTER] == 0

    def test_with_tracks_that_are_kept(self, disc: Written) -> None:
        """The list goes on whatever PlayList the kept subtitles make each title play: the
        chosen track is listed first by another one.
        """
        player = Player(disc)
        played: list[int] = []
        outcome = player.run(commands_of(disc, "subtitled"))
        while outcome[0] == "JUMP_TITLE" and outcome[1] <= TITLES:
            name, playlist, _ = player.title(outcome[1])
            assert name == "PLAY_PL" and playlist > TITLES  # a copy
            played.append(disc.title_of(playlist))
            assert player.after is not None
            outcome = player.run(*player.after)
        assert (played, outcome[:2]) == ([1, 2, 3, 4], ("JUMP_TITLE", MENU))

    def test_a_button_writes_the_list_it_starts(self, disc: Written) -> None:
        assert commands_of(disc, "all")[-2:] == [
            hdmv.move(SEQUENCE_REGISTER, 1),
            hdmv.jump_title(1),
        ]
        assert commands_of(disc, "one")[-2:] == [
            hdmv.move(SEQUENCE_REGISTER, 0),
            hdmv.jump_title(2),
        ]


class TestWithoutAList:
    def test_the_disc_is_written_as_before(self, tmp_path: Path) -> None:
        source = program([button("one", "title:2"), button("menu", "menu:main")])
        before = plain(source)
        root = folder_of(source, tmp_path / "disc")
        with played_in_turn(()), remembered_streams(root):
            navigation = kit_nav.Navigation(source)
            after = [navigation.button(b) for b in source.buttons()], navigation.objects()
        assert after == before

    def test_the_library_is_left_as_it_was(self, tmp_path: Path) -> None:
        methods = kit_nav.Navigation.link, kit_nav.Navigation.objects
        written(program(BUTTONS), SEQUENCES, tmp_path)
        assert (kit_nav.Navigation.link, kit_nav.Navigation.objects) == methods

    def test_an_action_that_starts_a_list_is_that_of_its_first_title(self) -> None:
        import copy

        start = starting("title:3", 2)
        assert isinstance(start, SequenceStart) and start == "title:3" and start.sequence == 2
        assert starting("title:3", None) == "title:3"
        assert copy.deepcopy(start).sequence == 2
        assert kit_program.parse_action(start) == ("title", "3", None)
