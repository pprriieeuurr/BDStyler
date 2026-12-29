"""A chapter chosen outside its movie plays in the movie's own title.

``bdmvkit`` sends a button, an end action or First Play that names a chapter after the first of a
movie to a movie object of its own, with a *Jump Object*: the movie then plays while the player
stays in the title that made the jump, a menu's on most discs. A player says that it plays that
title, and lists the chapters of the movie under it or not at all: PowerDVD 19 showed them greyed
under "title 3", the chapter menu of a disc of one movie (reported by a tester; the mechanism is
checked with libbluray, PowerDVD was not run here).

BDStyler goes there through the title of the movie instead. The button writes the chapter in a
general register (:data:`CHAPTER_REGISTER`) and jumps to the title; the object of the title, before
anything else, goes to the object of that chapter, which empties the register as it starts, then
plays as before. The objects are those of ``bdmvkit``, completed as :mod:`.stream_memory`
completes them: only the way to them changes, and each command on it was on the discs already.

Not tried on a set-top player yet (docs/QUALIFICATION.md).

``bdmvkit`` has no option for this, and its pinned version is left as it is: while a disc is
written, two methods of ``bdmvkit.nav.Navigation`` are completed
(:func:`chapters_in_their_title`).
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

__all__ = ["CHAPTER_REGISTER", "chapters_in_their_title"]

#: General register that holds the chapter to start a movie at, 0 while none is asked for. The
#: others that BDStyler uses are those of :mod:`.stream_memory`; ``bdmvkit`` keeps its own state
#: in the first ones.
CHAPTER_REGISTER = 103
#: How a *Go To* starts: what it names is the position of a command of the same object.
_GOTO = b"\x20\x81"

#: Two discs written at once must not restore each other's methods.
_LOCK = threading.Lock()


@contextmanager
def chapters_in_their_title() -> Iterator[None]:
    """Within this context, the navigation that ``bdmvkit`` writes reaches a chapter of a movie
    through the title of the movie (see the module).

    To be entered inside :func:`~bdstyler.bdmv.stream_memory.remembered_streams`: the objects that
    are completed here are then those of the titles and of the chapters as the disc gets them.
    """
    hdmv: Any = importlib.import_module("bdmvkit.hdmv")
    program: Any = importlib.import_module("bdmvkit.program")
    navigation: Any = importlib.import_module("bdmvkit.nav").Navigation

    with _LOCK:
        go, objects = navigation.go, navigation.objects

        def going(self: Any, action: str | None) -> list[bytes]:
            kind, ident, chapter = program.parse_action(action or "stop")
            # the first chapter of a movie is its title, and bdmvkit refuses a chapter that has
            # no object
            if kind != "chapter" or chapter == 1 or (ident, chapter) not in self.chapter_objects:
                commands: list[bytes] = go(self, action)
                return commands
            return [
                hdmv.move(CHAPTER_REGISTER, chapter),
                hdmv.jump_title(self.numbers[f"title:{ident}"]),
            ]

        def through_titles(self: Any, menus: Any = None) -> list[list[bytes]]:
            written: list[list[bytes]] = objects(self, menus)
            ways: dict[str, list[bytes]] = {}  # movie -> what leads from its title to a chapter
            for (ident, chapter), index in self.chapter_objects.items():
                if chapter > 1:
                    ways.setdefault(ident, []).extend(
                        (hdmv.if_equal(CHAPTER_REGISTER, chapter), hdmv.jump_object(index))
                    )
                    taken = [hdmv.move(CHAPTER_REGISTER, 0)]
                    written[index] = _preceded(hdmv, taken, written[index])
            for number, (kind, ident, _) in enumerate(self.titles, 1):
                if kind == "title" and ident in ways:
                    written[number - 1] = _preceded(hdmv, ways[ident], written[number - 1])
            return written

        navigation.go, navigation.objects = going, through_titles
        try:
            yield
        finally:
            navigation.go, navigation.objects = go, objects


def _preceded(hdmv: Any, first: list[bytes], commands: list[bytes]) -> list[bytes]:
    """The object made of ``first`` then ``commands``: the jumps that ``commands`` make within their
    object move with them.
    """
    moved = len(first)
    return [
        *first,
        *(
            hdmv.goto(int.from_bytes(command[4:8], "big") + moved)
            if command[:2] == _GOTO
            else command
            for command in commands
        ),
    ]
