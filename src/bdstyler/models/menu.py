"""Interactive menu: background, stacked elements, default button."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from bdstyler.i18n import tr

from .action import Action, ActionKind
from .base import new_id
from .button import Button
from .chapter_pages import ChapterPages
from .color import normalize_color
from .elements import ImageElement, ShapeElement, TextElement
from .enums import BackgroundKind, FitMode, MenuResolution
from .geometry import Rect
from .guides import Guide

#: The length of the clip of a menu that moves, and how long a still menu with an end action is
#: shown, in ms (:attr:`Menu.clip_duration_ms`).
CLIP_MS_MIN = 1_000
CLIP_MS_MAX = 3_600_000
#: The shortest length that the properties of the desktop and of the phone offer (s; 0 being
#: automatic).
CLIP_OFFERED_S = 5
#: The longest fade of the music of a menu, in ms.
FADE_MS_MAX = 60_000
#: How long a still menu with an end action is shown when no length was chosen, in ms.
DEFAULT_END_AFTER_MS = 60_000
#: The shortest automatic length of a menu that moves, in ms (the writer's ``MUSIC_AT_LEAST_S``).
AUTOMATIC_END_AFTER_MS = 300_000
#: The kinds of action that the disc can make of the end of a menu (:attr:`Menu.end_action`).
END_ACTION_KINDS = frozenset(
    {ActionKind.NONE, ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER, ActionKind.JUMP_MENU}
)

#: Everything that can be placed on a menu. The JSON ``kind`` field discriminates the type.
MenuElement = TextElement | ImageElement | ShapeElement | Button


@dataclass(kw_only=True)
class Background:
    """Background of the menu: solid color, still image or looping video."""

    kind: BackgroundKind = BackgroundKind.COLOR
    color: str = "#0B1220FF"
    image_path: Path | None = None
    video_path: Path | None = None
    fit: FitMode = FitMode.COVER
    #: Length of the video of ``video_path`` (ms), from its analysis; ``None``: not analyzed.
    #: Since 2.8.0: the size of the disc is estimated from it before the video is read again.
    video_duration_ms: int | None = None

    def __post_init__(self) -> None:
        self.color = normalize_color(self.color)

    @property
    def video(self) -> Path | None:
        """The video that plays behind the menu; ``None``: another kind, or no file chosen."""
        return self.video_path if self.kind is BackgroundKind.VIDEO else None


@dataclass(kw_only=True)
class MenuMusic:
    """Sound file played while the menu is shown, again and again from its start."""

    path: Path
    #: Length of the file (ms), from its analysis; ``None``: not analyzed (ffprobe was missing).
    duration_ms: int | None = None
    #: Fade of the sound at the start and at the end of the clip of the menu (ms), 0 for none;
    #: once for the clip, not at each repetition of the file. Since 2.8.0.
    fade_in_ms: int = 0
    fade_out_ms: int = 0


@dataclass(kw_only=True)
class Menu:
    """A menu = an IGS page (buttons) + its background (video/image) in a dedicated clip.

    The pop-up menu of a title (:attr:`~bdstyler.models.title.Title.popup`) is one too, shown over
    the movie: neither its background nor its music is used, nor its name shown.
    """

    id: str = field(default_factory=new_id)
    name: str = "Menu"
    resolution: MenuResolution = MenuResolution.HD_1080
    background: Background = field(default_factory=Background)
    #: Music of the menu; ``None``: a silent menu, its picture held.
    music: MenuMusic | None = None
    #: Length of the clip of a menu that moves (music or video background), in ms: without an
    #: :attr:`end_action`, the player shows the menu again from its start when the clip ends.
    #: ``None``: automatic, long enough that this is rare (at least 5 minutes). Since 2.8.0.
    #: For a still menu with an end action, how long it is shown, ``None`` being
    #: :data:`DEFAULT_END_AFTER_MS` (since 2.13.0); ignored for a still menu without one.
    clip_duration_ms: int | None = None
    #: What the disc does once the menu has been shown for that length, counted from the moment
    #: it appears (a key of the remote does not start the count again): stop, play a title or a
    #: chapter, or go to another menu. ``None``: nothing of that, a still menu stays and a menu
    #: that moves starts over. Not used for a pop-up menu. EXPERIMENTAL, tried on no player.
    #: Since 2.13.0, schema 16.
    end_action: Action | None = None
    #: Stacking order: the last element is in the foreground.
    elements: list[MenuElement] = field(default_factory=list)
    #: Button selected when the menu is shown (``None`` → first button).
    default_button_id: str | None = None
    #: Guides of the editor, in the order they were drawn: neither shown nor burned on the disc.
    guides: list[Guide] = field(default_factory=list)
    #: Set on a page that BDStyler generated from the chapters of a title: which title and which
    #: grid (:mod:`bdstyler.models.chapter_pages`); ``None`` for every other menu. Since 2.2.0,
    #: schema 9, optional: a version that does not know it ignores it, and the page is then an
    #: ordinary menu.
    chapter_pages: ChapterPages | None = None

    @property
    def size(self) -> tuple[int, int]:
        return self.resolution.size

    @property
    def bounds(self) -> Rect:
        width, height = self.size
        return Rect(0, 0, width, height)

    @property
    def moves(self) -> bool:
        """Whether the disc shows it as a clip, which its length (:attr:`clip_duration_ms`) is
        about: a menu with a music or a video background. The clip plays again and again, or once
        when the menu has an :attr:`end_action`. A still menu holds one picture.
        """
        return self.music is not None or self.background.video is not None

    # -- access ---------------------------------------------------------------
    def buttons(self) -> list[Button]:
        return [e for e in self.elements if isinstance(e, Button)]

    def get_element(self, element_id: str) -> MenuElement | None:
        for element in self.elements:
            if element.id == element_id:
                return element
        return None

    def get_button(self, button_id: str | None) -> Button | None:
        element = self.get_element(button_id) if button_id is not None else None
        return element if isinstance(element, Button) else None

    def index_of(self, element_id: str) -> int:
        """Position in the stacking order; ``ValueError`` if absent."""
        for index, element in enumerate(self.elements):
            if element.id == element_id:
                return index
        raise ValueError(tr("Élément introuvable : {element_id}").format(element_id=element_id))

    def default_button(self) -> Button | None:
        """Button actually selected on opening (the first one if none is designated)."""
        explicit = self.get_button(self.default_button_id)
        if explicit is not None:
            return explicit
        buttons = self.buttons()
        return buttons[0] if buttons else None

    def reachable_buttons(self) -> set[str]:
        """Buttons reachable with the remote from the default button."""
        start = self.default_button()
        if start is None:
            return set()
        by_id = {button.id: button for button in self.buttons()}
        seen = {start.id}
        pending = [start.id]
        while pending:
            current = by_id[pending.pop()]
            for target in current.navigation.targets():
                if target in by_id and target not in seen:
                    seen.add(target)
                    pending.append(target)
        return seen
