"""The subtitle choice of the menus kept by the disc (:mod:`bdstyler.bdmv.subtitle_memory`),
on the navigation of the real ``bdmvkit``: no file is read nor written.
"""

from __future__ import annotations

from typing import Any

import pytest

from bdstyler.bdmv.subtitle_memory import (
    SUBTITLE_REGISTER,
    SUBTITLES_OFF,
    remembered_subtitles,
)

hdmv = pytest.importorskip("bdmvkit.hdmv")
kit_nav = pytest.importorskip("bdmvkit.nav")
kit_program = pytest.importorskip("bdmvkit.program")


def button(name: str, action: str, **kwargs: Any) -> Any:
    return kit_program.Button(name, action, **kwargs)


def program(buttons: list[Any], *, tracks: tuple[int, ...] = (4, 2, 0)) -> Any:
    """Titles with that many subtitle tracks each (the first one shows its second track at
    start), then a menu with ``buttons``.
    """
    titles = [
        kit_program.Title(
            str(number),
            "clip.m2ts",
            chapters=[0.0, 5.0],
            subtitles=[
                kit_program.Subtitle("fra", number == 1 and k == 2) for k in range(1, n + 1)
            ],
            end=f"title:{number + 1}" if number < len(tracks) else "menu:main",
        )
        for number, n in enumerate(tracks, 1)
    ]
    menu = kit_program.Menu("main", "menu.m2ts", buttons)
    return kit_program.Program(titles, [], [menu], first_play="menu:main")


def written(source: Any) -> tuple[list[list[bytes]], list[list[bytes]]]:
    """The commands of every button, and the movie objects, as the current navigation writes
    them.
    """
    navigation = kit_nav.Navigation(source)
    return [navigation.button(b) for b in source.buttons()], navigation.objects()


def remembered(chosen: int) -> bytes:
    return hdmv.move(SUBTITLE_REGISTER, chosen or SUBTITLES_OFF)


def applied(number: int) -> list[bytes]:
    """What a title runs for one of the choices: only if the register holds it."""
    condition = hdmv.if_equal(SUBTITLE_REGISTER, number or SUBTITLES_OFF)
    return [condition, hdmv.set_subtitles(number)]


SETUP = [
    button("french", "menu:main", subtitle=4),
    button("english", "subtitle:2"),
    button("none", "subtitle:off"),
    button("play", "title:1"),
]


class TestButtons:
    def test_a_choice_is_written_into_the_register_before_the_button_leaves(self) -> None:
        source = program(SETUP)
        before, _ = written(source)
        with remembered_subtitles():
            after, _ = written(source)

        # the SET_STREAM first, as before, then the register, then the rest
        assert after[0] == [before[0][0], remembered(4), *before[0][1:]]
        assert after[1] == [*before[1], remembered(2)]
        assert after[2] == [*before[2], remembered(0)]
        assert after[3] == before[3]  # a button without a choice is untouched

    def test_a_button_that_chooses_and_plays(self) -> None:
        source = program([button("vost", "title:1", audio=2, subtitle=1)])
        with remembered_subtitles():
            (commands,), _ = written(source)
        assert commands[:2] == [hdmv.set_streams(2, 1), remembered(1)]
        assert commands[-1] == hdmv.jump_title(1)

    def test_an_audio_button_with_a_choice_and_one_without(self) -> None:
        source = program(
            [button("both", "audio:2", subtitle=0), button("audio", "title:1", audio=2)]
        )
        before, _ = written(source)
        with remembered_subtitles():
            after, _ = written(source)
        assert after[0] == [before[0][0], remembered(0)]
        assert after[1] == before[1]


class TestTitles:
    def test_each_title_shows_the_choice_if_it_has_that_track(self) -> None:
        source = program(SETUP)
        _, before = written(source)
        with remembered_subtitles():
            _, after = written(source)

        def started(index: int) -> list[bytes]:
            """The commands added to object ``index``, before it plays."""
            own = before[index]
            assert after[index][-len(own) + 1 :] == own[1:]  # the rest as before
            return after[index][1 : len(after[index]) - len(own) + 1]

        # the choices of the disc, in order: off, track 2, track 4
        assert started(0) == applied(0) + applied(2) + applied(4)  # four tracks
        assert started(1) == applied(0) + applied(2)  # two tracks: no track 4 here
        assert after[0][0] == before[0][0] == hdmv.set_subtitles(2)  # its own, set first
        assert after[2] == before[2]  # no subtitles at all
        assert after[3] == before[3]  # the menu

    def test_a_chapter_starts_with_the_choice_too(self) -> None:
        source = program([*SETUP, button("chapter", "chapter:1:2")])
        with remembered_subtitles():
            navigation = kit_nav.Navigation(source)
            chapter = navigation.objects()[navigation.chapter_objects[("1", 2)]]
        play = next(i for i, command in enumerate(chapter) if command[0] == 0x42)  # PLAY_PL_PM
        assert chapter[play - 6 : play] == applied(0) + applied(2) + applied(4)

    def test_after_a_link_that_chose_the_streams(self) -> None:
        """``bdmvkit`` then leaves the title's own subtitles aside; the register comes after."""
        source = program([button("vost", "title:1", subtitle=1)], tracks=(2,))
        _, before = written(source)
        with remembered_subtitles():
            _, after = written(source)
        own = [
            hdmv.if_equal(kit_nav.STREAMS_REG, 0),
            hdmv.set_subtitles(2),
            hdmv.move(kit_nav.STREAMS_REG, 0),
        ]
        assert before[0][:3] == own
        assert after[0] == own + applied(1) + before[0][3:]


def test_off_is_no_track_number_and_has_no_byte_of_ones() -> None:
    """The buttons write it into the IG stream of their menu, which ffmpeg does not know: with
    0xFFFF it took the stream for MPEG audio, and found a sound track that is not there (the
    qualification disc with music, whose check then read it).
    """
    assert SUBTITLES_OFF > 255
    assert 0xFF not in SUBTITLES_OFF.to_bytes(4, "big")


class TestAsBefore:
    def test_a_disc_whose_buttons_choose_no_subtitle(self) -> None:
        source = program([button("play", "title:1"), button("audio", "audio:2")])
        before = written(source)
        with remembered_subtitles():
            assert written(source) == before

    def test_bdmvkit_is_restored_even_after_an_error(self) -> None:
        link, start = kit_nav.Navigation.link, kit_nav.Navigation._start
        with remembered_subtitles():
            assert kit_nav.Navigation.link is not link
        assert (kit_nav.Navigation.link, kit_nav.Navigation._start) == (link, start)
        with pytest.raises(RuntimeError), remembered_subtitles():
            raise RuntimeError("write failed")
        assert (kit_nav.Navigation.link, kit_nav.Navigation._start) == (link, start)

    def test_the_register_is_not_one_that_bdmvkit_uses(self) -> None:
        registers = {name: getattr(kit_nav, name) for name in dir(kit_nav) if name.endswith("_REG")}
        assert registers  # the names have not changed
        assert max(registers.values()) < SUBTITLE_REGISTER < 4096

    def test_disc_writes_its_navigation_with_the_completed_class(self) -> None:
        """``bdmvkit.disc`` imports the class by name: the same class, completed in place."""
        disc = pytest.importorskip("bdmvkit.disc")
        assert disc.Navigation is kit_nav.Navigation
