"""The button chosen in a menu with music, kept when its music starts again: a complement to the
navigation of ``bdmvkit``.

``bdmvkit`` plays a menu with music again and again: once the music has ended, the object of the
menu plays its PlayList again. A PlayList played again starts its IG stream again, and the player
selects a button anew. When the page names a default button, the player takes that one:
libbluray takes "the default button of the page, if it is valid" before anything else
(``_find_selected_button_id``), and a set-top player (an LG BD350, see docs/QUALIFICATION.md §5,
test H2) went back to it each time the music started again, whatever button had been chosen.

A page whose default button is "none" (0xFFFF) leaves the choice to the register of the selected
button (PSR 10), which holds the button chosen last; a SET_BUTTON_PAGE command of a movie object
writes that register. ``bdmvkit`` writes such pages for the menus that a link opens on a
particular button, the object of the menu selecting that button, or else the default one, before
it plays (``Navigation._entry``). BDStyler does the same for every menu whose object plays its
PlayList more than once (a menu with music): the object selects the default button as the menu
opens, once, then plays the PlayList again and again, and the button chosen stays chosen. A menu
played once, then left for its end action (:mod:`bdstyler.bdmv.menu_end`), keeps the page of its
default button.

``bdmvkit`` has no option for this, and its pinned version is left as it is: while a disc is
written, two methods of ``bdmvkit.nav.Navigation`` are completed (:func:`kept_selection`).
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

__all__ = ["kept_selection"]

#: Two discs written at once must not restore each other's methods.
_LOCK = threading.Lock()


def _plays_again(menu: Any) -> bool:
    """Whether the object of ``menu`` (a ``bdmvkit.program.Menu``) plays its PlayList more than
    once (``Navigation.objects``): a menu with music or a video without a loop count, or one
    played more than once.
    """
    if menu.loop is None:
        return not menu.still
    return bool(menu.loop > 1)


@contextmanager
def kept_selection() -> Iterator[None]:
    """Within this context, the menus whose object plays their PlayList again keep the button
    chosen when it does (see the module).

    ``bdmvkit`` makes the IG streams of the menus (``Disc.write``) and the movie objects
    (``nav.write_program``) from two instances of one class: completing the class covers both.
    """
    hdmv: Any = importlib.import_module("bdmvkit.hdmv")
    navigation: Any = importlib.import_module("bdmvkit.nav").Navigation
    with _LOCK:
        entry, follows = navigation._entry, navigation.follows_selection

        def selecting(self: Any, menu: Any) -> list[bytes]:
            commands: list[bytes] = entry(self, menu)
            if commands or not _plays_again(menu):
                return commands  # bdmvkit selects a button already, or the page does
            ids = [button.id for button in menu.buttons]
            return [hdmv.set_button(ids.index(menu.default) if menu.default else 0)]

        def following(self: Any, menu_id: str) -> bool:
            return bool(follows(self, menu_id)) or _plays_again(self.program.menu(menu_id))

        navigation._entry, navigation.follows_selection = selecting, following
        try:
            yield
        finally:
            navigation._entry, navigation.follows_selection = entry, follows
