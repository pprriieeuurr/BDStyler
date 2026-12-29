"""A chapter chosen outside its movie is reached through the title of the movie
(:mod:`bdstyler.bdmv.chapter_jumps`), on the navigation of the real ``bdmvkit``: no video is read
nor written, only PlayLists.

What the movie objects do is found by running their commands (:func:`run`): the objects written
with and without the context must play the same PlayList, from the same mark, with the same
settings, for every value of the registers that the disc uses.
"""

from __future__ import annotations

import itertools
from collections.abc import Mapping
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.chapter_jumps import CHAPTER_REGISTER, chapters_in_their_title
from bdstyler.bdmv.stream_memory import (
    AUDIO_REGISTER,
    SUBTITLE_REGISTER,
    SUBTITLES_OFF,
    remembered_streams,
)
from bdstyler.diagnostics import bdparse

from .test_stream_memory import folder_of

hdmv = pytest.importorskip("bdmvkit.hdmv")
kit_nav = pytest.importorskip("bdmvkit.nav")
kit_program = pytest.importorskip("bdmvkit.program")

BUTTONS = {
    "play": "title:1",
    "c1": "chapter:1:1",
    "c2": "chapter:1:2",
    "c3": "chapter:1:3",
    "other": "chapter:2:3",
    "sound": "audio:2",
    "off": "subtitle:off",
}


def program(*, first_play: str = "menu:main", buttons: Mapping[str, str] = BUTTONS) -> Any:
    """Two movies of three chapters, with three subtitle tracks, the second one shown at start,
    and two sounds; the first goes on at the second chapter of the second, which goes back to the
    menu, whose buttons choose tracks and chapters of both.
    """
    titles = [
        kit_program.Title(
            str(number),
            "clip.m2ts",
            chapters=[0.0, 5.0, 10.0],
            audio=[kit_program.Audio(0x81, 2, "eng")] * 2,
            subtitles=[kit_program.Subtitle("fra", track == 2) for track in (1, 2, 3)],
            end="chapter:2:2" if number == 1 else "menu:main",
        )
        for number in (1, 2)
    ]
    found = [
        kit_program.Button(name, action, subtitle=3 if name == "other" else None)
        for name, action in buttons.items()
    ]
    menu = kit_program.Menu("main", "menu.m2ts", found)
    return kit_program.Program(titles, [], [menu], first_play=first_play)


@dataclass
class Written:
    """What the navigation writes for a program."""

    navigation: Any
    buttons: dict[str, list[bytes]]
    objects: list[list[bytes]]


def written(source: Any, root: Path, *, through_titles: bool = True) -> Written:
    folder = folder_of(source, root)
    jumps = chapters_in_their_title() if through_titles else nullcontext()
    with remembered_streams(folder), jumps:
        navigation = kit_nav.Navigation(source)
        buttons = {button.id: navigation.button(button) for button in source.buttons()}
        return Written(navigation, buttons, navigation.objects())


def run(
    objects: list[list[bytes]], index: int, registers: Mapping[int, int]
) -> tuple[int, int | None, list[Any], dict[int, int]]:
    """Runs movie object ``index`` with ``registers``, following the jumps to other objects, until
    it plays: the PlayList, the mark from 0 (``None``: from the start), the stream settings made and
    the registers left.
    """
    values = dict(registers)
    commands, position = objects[index], 0
    settings = []
    for _ in range(300):
        command = commands[position]
        words = (
            int.from_bytes(command[0:4], "big"),
            int.from_bytes(command[4:8], "big"),
            int.from_bytes(command[8:12], "big"),
        )
        instruction = bdparse.Instruction.decode(words[0])
        if instruction.group == 1:  # the comparisons that the objects make: equal to, at least
            value = values.get(words[1], 0)
            holds = {2: value == words[2], 4: value >= words[2]}[instruction.compare_option]
            position += 1 if holds else 2
        elif instruction.name == "GOTO":
            assert words[1] < len(commands), "a jump out of the object"
            position = words[1]
        elif instruction.name == "JUMP_OBJECT":
            commands, position = objects[words[1]], 0
        elif instruction.name in ("PLAY_PL", "PLAY_PL_PM"):
            mark = words[2] if instruction.name == "PLAY_PL_PM" else None
            return words[1], mark, settings, values
        else:
            if instruction.name == "MOVE":
                values[words[1]] = words[2]
            setting = bdparse.stream_setting(words)
            if setting is not None:
                settings.append(setting)
            position += 1
    raise AssertionError("no PlayList played")


def states() -> list[dict[int, int]]:
    """Every state that the registers of the disc may be in as a movie starts."""
    subtitles = (0, 1, 2, 3, SUBTITLES_OFF)
    return [
        {SUBTITLE_REGISTER: subtitle, AUDIO_REGISTER: sound, kit_nav.STREAMS_REG: chose}
        for subtitle, sound, chose in itertools.product(subtitles, (0, 1, 2), (0, 1))
    ]


class TestButtons:
    def test_a_chapter_is_written_in_a_register_and_the_title_of_its_movie_jumped_to(
        self, tmp_path: Path
    ) -> None:
        found = written(program(), tmp_path).buttons
        assert found["c2"] == [hdmv.move(CHAPTER_REGISTER, 2), hdmv.jump_title(1)]
        assert found["c3"] == [hdmv.move(CHAPTER_REGISTER, 3), hdmv.jump_title(1)]
        # after the settings of the button, which the disc keeps
        assert found["other"][-2:] == [hdmv.move(CHAPTER_REGISTER, 3), hdmv.jump_title(2)]

    def test_the_first_chapter_and_the_rest_are_as_before(self, tmp_path: Path) -> None:
        before = written(program(), tmp_path / "before", through_titles=False).buttons
        after = written(program(), tmp_path / "after").buttons
        for name in ("play", "c1", "sound", "off"):
            assert after[name] == before[name], name

    def test_no_button_jumps_to_the_object_of_a_chapter(self, tmp_path: Path) -> None:
        for commands in written(program(), tmp_path).buttons.values():
            assert all(command[:4] != hdmv.jump_object(0)[:4] for command in commands)


class TestObjects:
    def test_the_title_goes_to_the_chapter_that_the_register_names(self, tmp_path: Path) -> None:
        disc = written(program(), tmp_path)
        numbers = disc.navigation.numbers
        chapters = disc.navigation.chapter_objects
        assert len(chapters) == 5  # 1:1, 1:2, 1:3, 2:2 (the end of the first movie) and 2:3
        for (movie, chapter), index in chapters.items():
            title = numbers[f"title:{movie}"] - 1
            if chapter == 1:
                continue
            asked = {CHAPTER_REGISTER: chapter}
            playlist, mark, _, left = run(disc.objects, title, asked)
            assert mark == chapter - 1
            assert left[CHAPTER_REGISTER] == 0  # taken once
            assert disc.objects[index][0] == hdmv.move(CHAPTER_REGISTER, 0)
            # the next time, the movie starts at its beginning
            again, mark, _, _ = run(disc.objects, title, left)
            assert (again, mark) == (playlist, None)

    @pytest.mark.parametrize("movie", [1, 2])
    def test_the_same_is_played_as_before_whatever_the_menus_chose(
        self, tmp_path: Path, movie: int
    ) -> None:
        before = written(program(), tmp_path / "before", through_titles=False)
        after = written(program(), tmp_path / "after")
        title = before.navigation.numbers[f"title:{movie}"] - 1
        chapters = [
            (chapter, index)
            for (ident, chapter), index in before.navigation.chapter_objects.items()
            if ident == str(movie) and chapter > 1
        ]
        assert chapters
        for registers in states():
            # from its beginning, by the object of the title
            old = run(before.objects, title, registers)
            new = run(after.objects, title, registers)
            assert new == old, registers
            # at a chapter: by the object of the chapter, which the title now goes to
            for chapter, index in chapters:
                old = run(before.objects, index, registers)
                new = run(after.objects, title, registers | {CHAPTER_REGISTER: chapter})
                expected = old[3] | {CHAPTER_REGISTER: 0}
                assert (*new[:3], new[3]) == (*old[:3], expected), (chapter, registers)

    def test_first_play_and_the_end_of_a_movie_take_the_same_way(self, tmp_path: Path) -> None:
        disc = written(program(first_play="chapter:1:3"), tmp_path)
        first = disc.objects[disc.navigation.first_play]
        assert first[-2:] == [hdmv.move(CHAPTER_REGISTER, 3), hdmv.jump_title(1)]
        first_movie = disc.objects[disc.navigation.numbers["title:1"] - 1]
        assert first_movie[-2:] == [hdmv.move(CHAPTER_REGISTER, 2), hdmv.jump_title(2)]

    def test_a_disc_that_names_no_chapter_is_written_as_before(self, tmp_path: Path) -> None:
        buttons = {"play": "title:1", "sound": "audio:2", "off": "subtitle:off"}

        def of(root: Path, *, through_titles: bool) -> Written:
            source = program(buttons=buttons)
            for title in source.titles:
                title.end = "menu:main"
            return written(source, root, through_titles=through_titles)

        before = of(tmp_path / "before", through_titles=False)
        after = of(tmp_path / "after", through_titles=True)
        assert (after.buttons, after.objects) == (before.buttons, before.objects)


def test_the_methods_of_bdmvkit_are_restored() -> None:
    navigation = kit_nav.Navigation
    before = navigation.go, navigation.objects
    with chapters_in_their_title():
        assert (navigation.go, navigation.objects) != before
    assert (navigation.go, navigation.objects) == before
    # and when the writing of a disc fails
    with pytest.raises(RuntimeError), chapters_in_their_title():
        raise RuntimeError("stop")
    assert (navigation.go, navigation.objects) == before
