"""Navigation actions: what happens when a button is activated.

An :class:`Action` is the "project" form (references by identifier) of an HDMV navigation
command. At compile time, each action is translated into one or more 12-byte commands
stored in the button of the IGS stream (``JUMP_TITLE``, ``PLAY_PL_PM``, ``SET_STREAM``…).
A button carries a *list* of actions, executed in order, like the ``navigation_command``
of an IGS button: for example "choose audio 2" then "go back to the main menu".
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from bdstyler.i18n import tr


class ActionKind(StrEnum):
    NONE = "none"  # the button does nothing
    JUMP_TITLE = "jump_title"  # play a title from the start
    JUMP_MENU = "jump_menu"  # show a menu (None = main menu)
    PLAY_CHAPTER = "play_chapter"  # play a title from a chapter
    SET_AUDIO = "set_audio"  # choose the audio track (1-based number)
    SET_SUBTITLE = "set_subtitle"  # choose the subtitles (None = disabled)


@dataclass(kw_only=True)
class Action:
    """A navigation action.

    Depending on ``kind``, only some fields are meaningful:

    ================  ==================================================
    ``JUMP_TITLE``    ``title_id``
    ``JUMP_MENU``     ``menu_id`` (``None`` → main menu of the project)
    ``PLAY_CHAPTER``  ``title_id`` + ``chapter_number`` (1 = first)
    ``SET_AUDIO``     ``stream_number`` (1 = first audio track)
    ``SET_SUBTITLE``  ``stream_number`` (``None`` → subtitles off)
    ================  ==================================================
    """

    kind: ActionKind = ActionKind.NONE
    title_id: str | None = None
    menu_id: str | None = None
    chapter_number: int = 1
    stream_number: int | None = None

    def __post_init__(self) -> None:
        if self.chapter_number < 1:
            raise ValueError(tr("Action : le numéro de chapitre commence à 1"))
        if self.stream_number is not None and self.stream_number < 1:
            raise ValueError(tr("Action : le numéro de piste commence à 1"))
