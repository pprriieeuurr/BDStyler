"""Buttons that play several titles one after the other ("Play all"): a complement to the
navigation of ``bdmvkit``.

``bdmvkit`` plays the title that a button jumps to, then does what the end action of that title
says, whatever button started it. So that a list of titles plays in turn while each of them,
started on its own, goes where its own end action says, BDStyler keeps the list being played in
a general register of the player (:data:`SEQUENCE_REGISTER`) and completes the commands that
``bdmvkit`` writes:

* a button that starts a movie writes the register: the number of its list (from 1,
  ``DiscPlan.sequences``), or 0 when it plays one title;
* each title of a list, once it has played, looks at the register: while it holds its list, the
  title goes on to the next one; after the last one it clears the register, then does what its
  own end action says;
* the start of the disc clears the register: a player may keep its registers when it starts
  again; so does "Top Menu" on a disc without a menu, where it plays the first movie;
* a menu that ends by playing a video (:mod:`bdstyler.bdmv.menu_end`) clears it before its jump,
  which no button writes: a list left for the menus does not go on with that video.

A register is zero when a disc is loaded. A disc without such a button is written as before,
byte for byte.

``bdmvkit`` has no option for this, and its pinned version is left as it is: while a disc is
written, two methods of ``bdmvkit.nav.Navigation`` are completed (:func:`played_in_turn`).
:mod:`bdstyler.bdmv.stream_memory` completes the same ones: entered after this module, it works
on what this one wrote, and keeps the commands added here after the movie that they follow.
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

__all__ = ["SEQUENCE_REGISTER", "SequenceStart", "played_in_turn", "starting"]

#: General register that holds the list of titles being played (its number, from 1), 0 for
#: none. ``bdmvkit`` keeps its own state in the first ones (``bdmvkit.nav.*_REG``), and
#: :mod:`bdstyler.bdmv.stream_memory` uses 100 to 102.
SEQUENCE_REGISTER = 103

#: Two discs written at once must not restore each other's methods.
_LOCK = threading.Lock()


class SequenceStart(str):
    """The action of a button that starts the list of titles ``sequence`` (from 1): the action
    of its first title, which ``bdmvkit`` reads as any other, with the number of the list, which
    it does not know.
    """

    sequence: int

    def __new__(cls, action: str, sequence: int) -> SequenceStart:
        made = super().__new__(cls, action)
        made.sequence = sequence
        return made

    def __reduce__(self) -> tuple[type[SequenceStart], tuple[str, int]]:  # copies keep the number
        return SequenceStart, (str(self), self.sequence)


def starting(action: str, sequence: int | None) -> str:
    """``action``, the jump of a button, carrying the number of the list of titles that it
    starts if it starts one (``ButtonPlan.sequence``).
    """
    return action if sequence is None else SequenceStart(action, sequence)


@contextmanager
def played_in_turn(sequences: Sequence[Sequence[int]]) -> Iterator[None]:
    """Within this context, the navigation that ``bdmvkit`` writes plays in turn the titles of
    each list of ``sequences`` (movies by number, ``DiscPlan.sequences``) that a button starts.
    Nothing is changed without a list.

    To be entered before :func:`~bdstyler.bdmv.stream_memory.remembered_streams`.
    """
    if not sequences:
        yield
        return
    hdmv: Any = importlib.import_module("bdmvkit.hdmv")
    program: Any = importlib.import_module("bdmvkit.program")
    kit_nav: Any = importlib.import_module("bdmvkit.nav")
    navigation: Any = kit_nav.Navigation

    with _LOCK:
        link, objects = navigation.link, navigation.objects

        def linking(
            self: Any,
            action: str | None,
            override: str | None = None,
            audio: int | None = None,
            subtitle: int | None = None,
        ) -> list[bytes]:
            commands: list[bytes] = link(self, action, override, audio, subtitle)
            if program.parse_action(action or "stop")[0] in kit_nav.PLAYS and commands:
                number = getattr(action, "sequence", 0)
                # before the jump, the last command
                commands.insert(len(commands) - 1, hdmv.move(SEQUENCE_REGISTER, number))
            return commands

        def in_turn(self: Any, menus: Any = None) -> list[list[bytes]]:
            written: list[list[bytes]] = objects(self, menus)
            numbers = {
                ident: number
                for number, (kind, ident, _) in enumerate(self.titles, 1)
                if kind == "title"
            }
            #: What follows the movie of each BD title, by its number.
            added: dict[int, list[bytes]] = {}
            for key, movies in enumerate(sequences, 1):
                played = [numbers[str(movie)] for movie in movies]
                for number, following in zip(played, [*played[1:], None], strict=True):
                    then: bytes = (
                        hdmv.move(SEQUENCE_REGISTER, 0)
                        if following is None
                        else hdmv.jump_title(following)
                    )
                    added.setdefault(number, []).extend(
                        [hdmv.if_equal(SEQUENCE_REGISTER, key), then]
                    )
            for number, commands in added.items():
                # the object of a title has its number: it plays the PlayList of its number,
                # then comes what bdmvkit writes for its end
                title_object = written[number - 1]
                after = title_object.index(hdmv.play_pl(number)) + 1
                title_object[after:after] = commands
            clear = hdmv.move(SEQUENCE_REGISTER, 0)
            # a menu that ends by playing a video: before its jump, the last command, which the
            # GOTOs of its loop stay right with
            for number, (kind, ident, _) in enumerate(self.titles, 1):
                if kind != "menu":
                    continue
                menu = self.program.menu(ident)
                if menu.loop is None or program.parse_action(menu.end or "stop")[0] not in (
                    kit_nav.PLAYS
                ):
                    continue
                written[number - 1].insert(len(written[number - 1]) - 1, clear)
            # First Playback, then Top Menu, which plays the first movie on a disc without menu
            alone = (
                [self.first_play] if self.program.menus else [self.first_play, self.first_play + 1]
            )
            for index in alone:
                written[index] = [clear, *written[index]]
            return written

        navigation.link, navigation.objects = linking, in_turn
        try:
            yield
        finally:
            navigation.link, navigation.objects = link, objects
