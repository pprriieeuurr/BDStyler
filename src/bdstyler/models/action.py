"""Navigation actions: what happens when a button is activated.

An :class:`Action` is the "project" form (references by identifier) of an HDMV navigation
command. At compile time, each action is translated into one or more 12-byte commands
stored in the button of the IGS stream (``JUMP_TITLE``, ``PLAY_PL_PM``, ``SET_STREAM``…).
A button carries a *list* of actions, executed in order, like the ``navigation_command``
of an IGS button: for example "choose audio 2" then "go back to the main menu".
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, field
from enum import StrEnum

from bdstyler.i18n import tr


class ActionKind(StrEnum):
    NONE = "none"  # the button does nothing
    JUMP_TITLE = "jump_title"  # play a title from the start
    JUMP_MENU = "jump_menu"  # show a menu (None = main menu)
    PLAY_CHAPTER = "play_chapter"  # play a title from a chapter
    SET_AUDIO = "set_audio"  # choose the audio track (1-based number)
    SET_SUBTITLE = "set_subtitle"  # choose the subtitles (None = disabled)
    PLAY_TITLES = "play_titles"  # play several titles one after the other ("Play all")
    RESUME = "resume"  # go back to the film that was left with Top Menu ("Resume")


@dataclass(kw_only=True)
class Action:
    """A navigation action.

    Depending on ``kind``, only some fields are meaningful:

    ================  ==================================================
    ``JUMP_TITLE``    ``title_id``
    ``JUMP_MENU``     ``menu_id`` (``None`` → main menu of the project)
    ``PLAY_CHAPTER``  ``title_id`` + ``chapter_number`` (1 = first)
    ``SET_AUDIO``     ``stream_number`` (1 = first audio track) or ``language``
    ``SET_SUBTITLE``  ``stream_number`` (``None`` → subtitles off) or ``language``
    ``PLAY_TITLES``   ``title_ids``, in the order of play
    ``RESUME``        none
    ================  ==================================================

    ``RESUME`` is an action of the buttons of the menus of the disc only (not of the pop-up
    menus): it goes back to the video that was left for the menus, with the Top Menu key or a
    button of its pop-up menu, at the position and with the sound and the subtitles that it had.
    With nothing to resume, the button does nothing.

    ``PLAY_TITLES`` is an action of buttons only (of the menus and of the pop-up menus): each
    of the titles goes on to the next one, and the last one then does what its own end action
    says. A title started by any other button does what its own end action says.

    ``language`` (ISO 639-2, such as "fre" or "eng") chooses the sound or the subtitles by
    their language instead of their number, ``stream_number`` being ``None``: every title
    played afterwards takes its first track of that language, whatever the order of its
    tracks; a title without it plays its first sound track, and shows what its own setting
    "at start" says.
    """

    kind: ActionKind = ActionKind.NONE
    title_id: str | None = None
    menu_id: str | None = None
    chapter_number: int = 1
    stream_number: int | None = None
    title_ids: list[str] = field(default_factory=list)
    language: str | None = None

    def played_titles(self) -> tuple[str, ...]:
        """The titles that the action plays, in order: none for an action that plays none."""
        if self.kind is ActionKind.PLAY_TITLES:
            return tuple(self.title_ids)
        if self.kind in (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER) and self.title_id:
            return (self.title_id,)
        return ()

    def leads_only_to(self, titles: Collection[str]) -> bool:
        """Whether the action plays videos, all of them of ``titles``."""
        played = self.played_titles()
        return bool(played) and all(title_id in titles for title_id in played)

    def __post_init__(self) -> None:
        if self.chapter_number < 1:
            raise ValueError(tr("Action : le numéro de chapitre commence à 1"))
        if self.stream_number is not None and self.stream_number < 1:
            raise ValueError(tr("Action : le numéro de piste commence à 1"))
