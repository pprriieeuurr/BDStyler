"""The navigation of a disc with a button that resumes (:mod:`bdstyler.bdmv.resume`), on that of the
real ``bdmvkit``: no video is read nor written. ``tests/integration/test_resume_libbluray.py``
plays such a disc.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.resume import STATE_REGISTER, disc_resumes, over_a_movie, resumable
from bdstyler.bdmv.stream_memory import remembered_streams
from bdstyler.bdmv.title_sequences import played_in_turn, starting
from bdstyler.diagnostics import bdparse

hdmv = pytest.importorskip("bdmvkit.hdmv")
kit_nav = pytest.importorskip("bdmvkit.nav")
kit_program = pytest.importorskip("bdmvkit.program")
kit_playlist = pytest.importorskip("bdmvkit.playlist")


def button(name: str, action: str, **kwargs: Any) -> Any:
    return kit_program.Button(name, action, **kwargs)


def program(*, resumes: bool = True, first: str = "menu:main") -> Any:
    """A film with two sounds, two subtitle tracks and three chapters, and a pop-up menu; a bonus
    video; a main menu and a menu of scenes, with a button that resumes unless not ``resumes``.
    """
    audio = [kit_program.Audio(0x81, 2, "fra"), kit_program.Audio(0x81, 2, "eng")]
    film = kit_program.Title(
        "1",
        "clip.m2ts",
        chapters=[0.0, 5.0, 10.0],
        audio=audio,
        subtitles=[kit_program.Subtitle("fra", True), kit_program.Subtitle("eng")],
        end="menu:main",
    )
    bonus = kit_program.Title("2", "clip.m2ts", audio=audio[:1], end="menu:main")
    film.popup_buttons = [
        button("pop-main", "menu:main"),
        button("pop-scenes", "menu:scenes", audio=2),
        button("pop-bonus", "title:2"),
    ]
    main = kit_program.Menu(
        "main",
        "menu.m2ts",
        [
            button("play", "title:1"),
            button("chapter", "chapter:1:2"),
            button("again", "resume" if resumes else "title:2"),
            button("scenes", "menu:scenes"),
            button("english", "stop", audio=2, subtitle=2),
        ],
    )
    scenes = kit_program.Menu(
        "scenes",
        "menu.m2ts",
        [button("back", "menu:main"), button("third", "chapter:1:3")],
    )
    return kit_program.Program([film, bonus], [], [main, scenes], first_play=first)


def playlists(source: Any, root: Path) -> Path:
    """A disc folder with the PlayLists that ``bdmvkit`` would write for the titles."""
    for folder in ("BDMV/PLAYLIST", "BDMV/BACKUP/PLAYLIST"):
        (root / folder).mkdir(parents=True, exist_ok=True)
        for number, title in enumerate(source.titles, 1):
            audio = [(0x81, 2, each.lang) for each in title.audio]
            item = (f"{number:05d}", 0, 450_000, 6, 4, audio, ["fra", "eng"], False, 0)
            data = kit_playlist.mpls([item], [(0, 0), (0, 225_000)])
            (root / folder / f"{number:05d}.mpls").write_bytes(data)
    return root


def words(command: bytes) -> bdparse.Command:
    return (
        int.from_bytes(command[0:4], "big"),
        int.from_bytes(command[4:8], "big"),
        int.from_bytes(command[8:12], "big"),
    )


def asm(commands: list[bytes]) -> list[str]:
    return [bdparse.disasm(words(command)) for command in commands]


def written(source: Any) -> tuple[dict[str, list[bytes]], list[list[bytes]], bytes]:
    """The commands of the buttons of the menus and of the pop-up menu, by name, the movie objects
    and MovieObject.bdmv, as the navigation writes them.
    """
    navigation = kit_nav.Navigation(source)
    menus = {b.id: navigation.button(b) for m in source.menus for b in m.buttons}
    popup = over_a_movie(kit_nav.Navigation(source))
    menus |= {b.id: popup.button(b) for b in source.titles[0].popup_buttons}
    objects = navigation.objects()
    return menus, objects, kit_nav.movie_objects(objects)


def flags(data: bytes) -> list[bool]:
    return [each["resume_intention"] for each in bdparse.parse_mobj(data)["objects"]]


def is_play(command: bytes) -> bool:
    return bdparse.disasm(words(command)).startswith("PLAY_PL")


def without_state(commands: list[bytes]) -> list[bytes]:
    """``commands`` less those that say whether a film plays, their GOTOs moved back."""
    added = (hdmv.move(STATE_REGISTER, 1), hdmv.move(STATE_REGISTER, 0))
    kept_before = [0]  # how many of the others come before each command
    for command in commands:
        kept_before.append(kept_before[-1] + (command not in added))
    return [
        hdmv.goto(kept_before[words(command)[1]])
        if bdparse.disasm(words(command)).startswith("GOTO")
        else command
        for command in commands
        if command not in added
    ]


class TestADiscWithoutIt:
    def test_it_is_written_as_before(self) -> None:
        plain = written(program(resumes=False))
        with resumable():
            completed = written(program(resumes=False))
        assert completed == plain
        assert all(flags(plain[2]))  # bdmvkit asks to resume every object

    def test_the_methods_are_put_back(self) -> None:
        before = (kit_nav.Navigation.link, kit_nav.Navigation.objects, kit_nav.movie_objects)
        with resumable():
            pass
        after = (kit_nav.Navigation.link, kit_nav.Navigation.objects, kit_nav.movie_objects)
        assert after == before


class TestADiscWithIt:
    def test_it_is_known_to_resume(self) -> None:
        assert disc_resumes(program())
        assert not disc_resumes(program(resumes=False))

    def test_the_objects(self) -> None:
        source = program()
        plain = kit_nav.Navigation(source)
        before = plain.objects()
        with resumable():
            _, objects, data = written(source)
        # those of bdmvkit (the titles, First Play, Top Menu, the chapters), then one that resumes
        assert len(objects) == len(before) + 1
        movies = [0, 1, *plain.chapter_objects.values()]
        assert flags(data) == [number in movies for number in range(len(objects))]
        # First Play: nothing to resume yet
        assert asm(objects[plain.first_play])[0] == f"MOVE GPR[{STATE_REGISTER}], #0"
        # Top Menu: a film that plays is suspended, its tracks kept, then the menu without
        # leaving the title
        assert asm(objects[plain.top_menu]) == [
            "IF GPR[104] != #1  (the next command is conditional)",
            "GOTO #5",
            "MOVE GPR[105], PSR[1]",
            "MOVE GPR[106], PSR[2]",
            "MOVE GPR[104], #2",
            "JUMP_OBJECT #2",
        ]
        assert asm(objects[-1]) == [
            "IF GPR[106] >= #2147483648  (the next command is conditional)",
            "GOTO #5",
            "AND GPR[106], #4095",
            "SET_STREAM audio=GPR[105] pg=GPR[106] pg_displayed=False"
            "   [dst=0x8069806A src=0x00000000]",
            "GOTO #7",
            "AND GPR[106], #4095",
            "SET_STREAM audio=GPR[105] pg=GPR[106] pg_displayed=True"
            "   [dst=0x8069C06A src=0x00000000]",
            "MOVE GPR[104], #1",
            "RESUME",
            "MOVE GPR[104], #0",
            "JUMP_TITLE GPR[1]",
        ]

    def test_the_films_say_while_they_play(self) -> None:
        source = program()
        plain = kit_nav.Navigation(source)
        before = plain.objects()
        with resumable():
            _, objects, _ = written(source)
        for number in [0, 1, *plain.chapter_objects.values()]:
            woven = objects[number]
            plays = [index for index, command in enumerate(woven) if is_play(command)]
            assert plays
            for index in plays:
                assert asm(woven)[index - 1] == f"MOVE GPR[{STATE_REGISTER}], #1"
                assert asm(woven)[index + 1] == f"MOVE GPR[{STATE_REGISTER}], #0"
            # nothing else changes: the same commands, the jumps of the ends included
            assert without_state(woven) == before[number]

    def test_the_menus_are_reached_without_leaving_the_title(self) -> None:
        with resumable():
            buttons, _, _ = written(program())
        assert asm(buttons["scenes"]) == ["JUMP_OBJECT #3"]
        assert asm(buttons["back"]) == ["JUMP_OBJECT #2"]
        assert asm(buttons["play"]) == ["JUMP_TITLE #1"]  # a film forgets the one left

    def test_the_button_resumes_only_with_a_film_left(self) -> None:
        with resumable():
            buttons, objects, _ = written(program())
        assert asm(buttons["again"]) == [
            "IF GPR[104] == #2  (the next command is conditional)",
            f"JUMP_OBJECT #{len(objects) - 1}",
        ]

    def test_the_pop_up_menu_suspends_the_film(self) -> None:
        with resumable():
            buttons, _, _ = written(program())
        # the Top Menu object keeps the tracks itself
        assert asm(buttons["pop-main"]) == ["CALL_TITLE #0"]
        assert asm(buttons["pop-scenes"])[1:] == [
            "MOVE GPR[105], PSR[1]",
            "MOVE GPR[106], PSR[2]",
            "MOVE GPR[104], #2",
            "CALL_OBJECT #3",
        ]
        assert asm(buttons["pop-scenes"])[0].startswith("SET_STREAM audio=2")
        assert asm(buttons["pop-bonus"]) == ["JUMP_TITLE #2"]

    @pytest.mark.parametrize("sequence", [False, True])
    def test_with_the_other_complements(self, tmp_path: Path, sequence: bool) -> None:
        """The track memory and the lists of titles change the same objects, with jumps inside
        them, which have to land where they did.
        """
        source = program()
        if sequence:
            source.menus[0].buttons[0].action = starting("title:1", 1)
        root = playlists(source, tmp_path / "disc")
        sequences = [(1, 2)] if sequence else []
        with played_in_turn(sequences), remembered_streams(root):
            before = kit_nav.Navigation(source).objects()
        with played_in_turn(sequences), remembered_streams(root), resumable():
            plain = kit_nav.Navigation(source)
            after = plain.objects()
        movies = [0, 1, *plain.chapter_objects.values()]
        for number in movies:
            assert without_state(after[number]) == before[number]
        assert any(bdparse.disasm(words(c)).startswith("GOTO") for c in after[0])
