"""The subtitle choice of the menus, kept by the disc: a complement to the navigation of
``bdmvkit``.

``bdmvkit`` starts every title with that title's own "at start" subtitles, or none: a track chosen
in a menu is lost as soon as a title starts, unless the very button that starts it chose it, and
then for that title only. BDStyler completes the commands that ``bdmvkit`` writes:

* a button that chooses subtitles also writes the choice into a general register of the player
  (:data:`SUBTITLE_REGISTER`);
* every title, as it starts (from a button, an end action or a chapter), shows what the register
  holds in place of its own "at start" subtitles: nothing for "subtitles off", the track of that
  number if the title has it, else its own setting as before.

The registers are zero when a disc is loaded: until a button chooses, a disc behaves as before,
and a disc without such a button is written as before. Only the subtitles are kept, not the audio
track.

``bdmvkit`` has no option for this, and its pinned version is left as it is: while a disc is
written, two methods of ``bdmvkit.nav.Navigation`` are completed
(:func:`remembered_subtitles`).
"""

from __future__ import annotations

import importlib
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

__all__ = ["SUBTITLES_OFF", "SUBTITLE_REGISTER", "remembered_subtitles"]

#: General register that holds the choice: 0 while none is made, a track number, or
#: :data:`SUBTITLES_OFF`. ``bdmvkit`` keeps its own state in the first ones (``bdmvkit.nav.*_REG``).
SUBTITLE_REGISTER = 100
#: Value of the register for "subtitles off": above any track number, and without a byte 0xFF.
#: The buttons carry it in the IG stream of their menu, which ffmpeg does not know: with 0xFFFF it
#: took the stream for MPEG audio, and listed a sound track that the disc does not have.
SUBTITLES_OFF = 0x1000

#: Two discs written at once must not restore each other's methods.
_LOCK = threading.Lock()


@contextmanager
def remembered_subtitles() -> Iterator[None]:
    """Within this context, the navigation that ``bdmvkit`` writes keeps the subtitle choice (see
    the module).

    ``bdmvkit`` makes the commands of the menu buttons (``Disc.write``) and the movie objects
    (``nav.write_program``) from two instances of one class: completing the class covers both.
    """
    hdmv: Any = importlib.import_module("bdmvkit.hdmv")
    program: Any = importlib.import_module("bdmvkit.program")
    navigation: Any = importlib.import_module("bdmvkit.nav").Navigation

    def chosen_by(action: str | None, subtitle: int | None) -> int | None:
        """Subtitle track that a button chooses (0: off), ``None`` when it chooses none."""
        kind, _, number = program.parse_action(action or "stop")
        chosen: int | None = number if kind == "subtitle" else subtitle
        return chosen

    with _LOCK:
        link, start = navigation.link, navigation._start

        def linking(
            self: Any,
            action: str | None,
            override: str | None = None,
            audio: int | None = None,
            subtitle: int | None = None,
        ) -> list[bytes]:
            commands: list[bytes] = link(self, action, override, audio, subtitle)
            chosen = chosen_by(action, subtitle)
            if chosen is not None:
                # right after the SET_STREAM: before any jump, which would leave the commands
                commands.insert(1, hdmv.move(SUBTITLE_REGISTER, chosen or SUBTITLES_OFF))
            return commands

        def starting(self: Any, title: Any) -> list[bytes]:
            commands: list[bytes] = start(self, title)
            if not title.subtitles:
                return commands
            choices = (chosen_by(b.action, b.subtitle) for b in self.program.buttons())
            for number in sorted({choice for choice in choices if choice is not None}):
                if number <= len(title.subtitles):  # off (0) is, on every title with subtitles
                    commands += [
                        hdmv.if_equal(SUBTITLE_REGISTER, number or SUBTITLES_OFF),
                        hdmv.set_subtitles(number),
                    ]
            return commands

        navigation.link, navigation._start = linking, starting
        try:
            yield
        finally:
            navigation.link, navigation._start = link, start
