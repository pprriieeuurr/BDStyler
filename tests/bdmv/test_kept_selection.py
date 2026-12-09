"""The button chosen in a menu with music, kept when its music starts again
(:mod:`bdstyler.bdmv.kept_selection`), on the navigation of the real ``bdmvkit``: the object of
the menu selects its default button once, then plays its PlayList again and again, and the page
of its IG stream leaves the selection to the player.
"""

from __future__ import annotations

from typing import Any

import pytest

from bdstyler.bdmv.kept_selection import kept_selection
from bdstyler.diagnostics import bdparse

hdmv = pytest.importorskip("bdmvkit.hdmv")
kit_nav = pytest.importorskip("bdmvkit.nav")
kit_program = pytest.importorskip("bdmvkit.program")

#: BD titles of the program: the movie, then the menu "main", then the menu "other".
MAIN, OTHER = 2, 3


def program(*, music: bool = True, default: str | None = "second", back: str = "menu:main") -> Any:
    """A movie, the menu "main" of three buttons (with music, or a picture held), and the menu
    "other" whose button goes ``back``.
    """
    movie = kit_program.Title(
        "1",
        "clip.m2ts",
        chapters=[0.0],
        audio=[kit_program.Audio(0x81, 2, "eng")],
        subtitles=[],
        end="menu:main",
    )
    buttons = [kit_program.Button(name, "title:1") for name in ("first", "second", "third")]
    main = kit_program.Menu(
        "main", "main.m2ts", buttons, default=default, still=not music, music=music
    )
    other = kit_program.Menu("other", "other.m2ts", [kit_program.Button("back", back)])
    return kit_program.Program([movie], [], [main, other], first_play="menu:main")


def objects(source: Any) -> list[list[bytes]]:
    """The movie objects as the current navigation writes them (as ``write_program`` asks:
    whether each menu holds its picture, and its loop point)."""
    menus = {menu.id: (menu.still, 0) for menu in source.menus}
    written: list[list[bytes]] = kit_nav.Navigation(source).objects(menus)
    return written


def test_a_menu_with_music_selects_its_default_button_once_then_plays_again() -> None:
    source = program()
    with kept_selection():
        main = objects(source)[MAIN - 1]
        assert kit_nav.Navigation(source).follows_selection("main")
    assert main == [
        hdmv.set_button(1),  # "second", as the menu opens
        hdmv.move(kit_nav.LAST_MENU_REG, MAIN),
        hdmv.play_pl(MAIN),
        hdmv.play_pl_mark(MAIN, 0),
        hdmv.goto(3),  # back to the play above: not to the selection
    ]


def test_without_a_default_button_the_first_one_is_selected() -> None:
    with kept_selection():
        main = objects(program(default=None))[MAIN - 1]
    assert main[0] == hdmv.set_button(0)


def test_a_menu_that_holds_its_picture_is_left_as_bdmvkit_writes_it() -> None:
    source = program(music=False)
    before = objects(source)
    with kept_selection():
        assert objects(source) == before
        navigation = kit_nav.Navigation(source)
        assert not navigation.follows_selection("main")
        assert not navigation.follows_selection("other")
    assert before[MAIN - 1] == [hdmv.move(kit_nav.LAST_MENU_REG, MAIN), hdmv.play_pl(MAIN)]


def test_a_link_that_opens_the_menu_on_a_button_keeps_bdmvkit_s_own_selection() -> None:
    source = program(back="menu:main:third")
    before = objects(source)
    with kept_selection():
        assert objects(source) == before  # bdmvkit selects that button, or else the default one
        assert kit_nav.Navigation(source).follows_selection("main")
    assert hdmv.set_button(1) in before[MAIN - 1]


def test_bdmvkit_is_left_as_it_was_even_after_an_error() -> None:
    source = program()
    entry, follows = kit_nav.Navigation._entry, kit_nav.Navigation.follows_selection
    with pytest.raises(RuntimeError), kept_selection():
        raise RuntimeError("the writing failed")
    assert (kit_nav.Navigation._entry, kit_nav.Navigation.follows_selection) == (entry, follows)
    assert not kit_nav.Navigation(source).follows_selection("main")
    assert objects(source)[MAIN - 1][0] == hdmv.move(kit_nav.LAST_MENU_REG, MAIN)


def test_the_judges_read_the_selection_as_bdmvkit_writes_it() -> None:
    command = hdmv.set_button(2)
    words = (
        int.from_bytes(command[0:4], "big"),
        int.from_bytes(command[4:8], "big"),
        int.from_bytes(command[8:12], "big"),
    )
    assert bdparse.immediate_operands(words) == ("SET_BUTTON_PAGE", 0x80000002, 0)
