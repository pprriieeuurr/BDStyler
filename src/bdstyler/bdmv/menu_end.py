"""What a menu does once it has been shown for its length (``MenuPlan.end``, EXPERIMENTAL, tried
on no player): a complement to what ``bdmvkit`` writes.

``bdmvkit`` plays the PlayList of a menu a number of times when the menu has a loop count, then
runs its end action: the writer gives it a count of 1 for a menu that ends (:func:`end_arguments`).
What it does not do is completed here:

* a still menu keeps its clip of one second, whose last picture the player holds for a still time:
  ``bdmvkit`` would hold it for the length of the clip on top of it, so the still time is set to
  what is left of the length of the menu (:func:`hold_still_menus`);
* the keys of the remote that go to the end of the clip (next chapter, fast forward, search) are
  turned off, or they would end the menu at once. The key that ends a still time early ("still
  off", which some players put on Play) has no name in ``bdmvkit`` and is left as it is;
* the object of a menu that stops ends on a GOTO to the command after its last one: a BREAK is
  put there (:func:`stopping_menus`).

The register of a "Play all" is cleared by :mod:`bdstyler.bdmv.title_sequences`, the button chosen
is left to the page by :mod:`bdstyler.bdmv.kept_selection`.
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from bdstyler.bdmv.plan import Destination, DestinationKind, MenuPlan

__all__ = ["end_arguments", "hold_still_menus", "still_time", "stopping_menus"]

#: The keys of ``bdmvkit.uops`` that are turned off while a menu that ends is shown.
PROHIBITED_KEYS = ("next", "fast_forward", "search")
#: BREAK, which ends a movie object: the group "branch", its sub-group "goto", option 2, and no
#: operand (``bdmvkit.hdmv`` does not have it).
_BREAK = bytes((0x00, 0x02, 0x00, 0x00)) + bytes(8)

#: Two discs written at once must not restore each other's methods.
_LOCK = threading.Lock()


def end_arguments(menu: MenuPlan, action: Callable[[Destination], str]) -> dict[str, Any]:
    """What ``bdmvkit.Disc.add_menu`` is given for ``menu`` so that it ends: nothing for a menu
    that does not; ``action``: the action string of a destination.
    """
    if menu.end is None:
        return {}
    return {"loop": 1, "end": action(menu.end), "prohibit": list(PROHIBITED_KEYS)}


def still_time(hold_s: float) -> int:
    """The still time (s) of the PlayList of a still menu that is to be shown for ``hold_s``
    seconds: what is left once its clip of one second has played, and one second at least. A
    length of one second (``--menu-length 1``, or a file written by hand) so holds two; the
    windows offer 5 seconds at least.
    """
    return max(1, int(hold_s + 0.5) - 1)


def hold_still_menus(disc: Any, menus: Sequence[MenuPlan]) -> None:
    """Gives the program of ``disc`` (a ``bdmvkit.Disc``) the still times of the still menus that
    end, each time it is asked for. A disc without such a menu is left as it is.
    """
    held = {menu.slug: still_time(menu.hold_s) for menu in menus if menu.hold_s is not None}
    if not held:
        return
    made = disc.program

    def program(*arguments: Any, **options: Any) -> Any:
        found = made(*arguments, **options)
        for menu in found.menus:
            if menu.id in held:
                menu.still_time = held[menu.id]
        return found

    disc.program = program


@contextmanager
def stopping_menus(menus: Sequence[MenuPlan]) -> Iterator[None]:
    """Within this context, the object of a menu that stops the disc ends on a BREAK (see the
    module). Nothing is changed without such a menu.
    """
    if not any(menu.end is not None and menu.end.kind is DestinationKind.STOP for menu in menus):
        yield
        return
    navigation: Any = importlib.import_module("bdmvkit.nav").Navigation
    with _LOCK:
        objects = navigation.objects

        def stopping(self: Any, menus: Any = None) -> list[list[bytes]]:
            written: list[list[bytes]] = objects(self, menus)
            for number, (kind, ident, _) in enumerate(self.titles, 1):
                if kind != "menu":
                    continue
                menu = self.program.menu(ident)
                if menu.loop is not None and not self.go(menu.end):
                    written[number - 1] = [*written[number - 1], _BREAK]
            return written

        navigation.objects = stopping
        try:
            yield
        finally:
            navigation.objects = objects
