"""BDStyler project: disc settings, titles, menus and entry point."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar

from bdstyler.i18n import tr

from .action import Action, ActionKind
from .coloring import Coloring
from .enums import (
    Ac3BitRate,
    DiscType,
    MenuResolution,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    VideoFormat,
    VideoQuality,
)
from .media import FPS_23_976, FrameRate
from .menu import END_ACTION_KINDS, Menu
from .title import Title


@dataclass(kw_only=True)
class DiscSettings:
    """Global settings of the disc."""

    volume_label: str = "BDSTYLER"
    #: Frame rate of the menu clips and of the transcoded video.
    frame_rate: FrameRate = FPS_23_976
    #: Size of the pictures of the disc: its titles, its menus and its subtitles. 1080 unless the
    #: user chooses 720 (EXPERIMENTAL, never tried on a player); schema 5, optional.
    video_format: VideoFormat = VideoFormat.HD_1080
    #: Disc it is burned on: what "fit to disc" fills, what the size is compared with.
    disc_type: DiscType = DiscType.BD25
    #: Encoding of the movies.
    video_quality: VideoQuality = VideoQuality.STANDARD
    #: Bit rate of the AC-3 sound that the movies get by conversion (a copied AC-3 track keeps its
    #: own, the music of a menu stays at 192 kbit/s): automatic is what a disc always had, 192
    #: kbit/s in stereo and 448 kbit/s from 6 channels; schema 5, optional.
    ac3_bit_rate: Ac3BitRate = Ac3BitRate.AUTO
    #: Every sound that BDStyler writes by encoding (the AC-3 of the movies, the music of the menus)
    #: is brought to the same level, -23 LUFS (EBU R128): measured by a first pass and written with
    #: a constant gain. Off by default, which is the disc that was always made; a sound that the
    #: user keeps as it is (a DTS or LPCM track) is never touched, and an AC-3 track that would be
    #: copied is encoded again for it. Never tried on a player; schema 5, optional.
    normalize_loudness: bool = False
    #: Look of the subtitles drawn from a text (a PGS track copied from a video keeps its own).
    subtitle_size: SubtitleSize = SubtitleSize.NORMAL
    subtitle_color: SubtitleColor = SubtitleColor.WHITE
    #: Width of their black outline, and their distance from the edge of the picture. The normal
    #: ones are what every disc always had; never tried on a player; schema 6, optional.
    subtitle_outline: SubtitleOutline = SubtitleOutline.NORMAL
    subtitle_margin: SubtitleMargin = SubtitleMargin.NORMAL
    #: A black box behind the text, in a partial opacity of the palette of the stream (EXPERIMENTAL:
    #: a bigger object and a palette entry that no player has been tried with). Off by default,
    #: which is the disc that was always made; schema 6, optional.
    subtitle_box: bool = False
    #: Family of the font of the subtitles drawn on a computer (the Android application draws with
    #: Liberation Sans and keeps the value); empty: the usual sans-serif of the machine, which is
    #: what every disc was made with. A family that the machine lacks is announced and the usual
    #: font is used; never tried on a player; schema 6, optional.
    subtitle_font: str = ""

    @property
    def menu_resolution(self) -> MenuResolution:
        """Resolution of the menus of the disc: that of its video format (read only: older
        projects held it as a field of its own, which is no longer read).
        """
        return self.video_format.menu_resolution


@dataclass(kw_only=True)
class Project:
    """Root of the model; this is what the ``.bdstyler`` file serializes."""

    #: JSON schema version; to be incremented (with a migration) at each incompatible change.
    #: 2: paths relative to the project folder; 3: disc type and video quality; 4: menu guides and
    #: element groups; 5: the deinterlacing of a title and the field order of its video (the one
    #: bump of release 1.3.0: the other fields it adds, all with a default, reuse it, such as
    #: the video format of the disc, the AC-3 bit rate of the disc, the loudness normalisation of
    #: the disc and the sound of each track); 6: the look of the subtitles drawn from a text (the
    #: one bump of release 1.5.0: the other fields it adds, all with a default, reuse it, such as
    #: the outline and the margin of the subtitles of the disc); 7: the graphic effects of the menu
    #: elements (outline and shadow of a text, opacity of an image, gradient and shadow of a shape)
    #: and shapes turned by any angle, about the centre of their box; 8: the pop-up menu of a title,
    #: which the release candidate 2.2.0rc1 wrote (its number stays taken, so that a file of that
    #: candidate is not taken for one of release 2.2.0); 9: the pictures of the buttons (the one
    #: bump of release 2.2.0: the other fields that release adds, all with a default, reuse it);
    #: 10: the shape of the buttons; 11: the pop-up menu of a title, in a release (2.4.0): a file
    #: of schema 8 keeps its pop-up menus; 12: the DVD disc types (AVCHD), which earlier versions
    #: do not know; 13: the texts that show the name of a title; 14: the length and the fades of a
    #: menu that moves, the length of its video background and a button label apart from its
    #: video picture; 15: the button that plays several titles in a row, the button that resumes a
    #: film, the sound and subtitles chosen by their language and the photo slideshow of a title;
    #: 16: the outline and the shadow of the label of a button and what the disc does once a menu
    #: has been shown for its length.
    SCHEMA_VERSION: ClassVar[int] = 16

    name: str = "Nouveau projet"
    disc: DiscSettings = field(default_factory=DiscSettings)
    titles: list[Title] = field(default_factory=list)
    menus: list[Menu] = field(default_factory=list)
    #: Main menu (the index's "Top Menu"); ``None`` → first menu of the list.
    top_menu_id: str | None = None
    #: What is started when the disc is inserted (the index's "First Playback");
    #: ``JUMP_MENU`` without a target = main menu.
    first_play: Action = field(default_factory=lambda: Action(kind=ActionKind.JUMP_MENU))
    #: How the colors of a project made from a template follow its variants; ``None``: unknown.
    #: An earlier version of BDStyler ignores it.
    coloring: Coloring | None = None

    # -- factory ------------------------------------------------------------
    @classmethod
    def new(cls, name: str | None = None) -> Project:
        """Empty project containing a main menu without elements; ``name``: "Nouveau projet" by
        default, in the language of the interface.
        """
        project = cls(name=tr("Nouveau projet") if name is None else name)
        main = Menu(name=tr("Menu principal"), resolution=project.disc.menu_resolution)
        project.menus.append(main)
        project.top_menu_id = main.id
        return project

    # -- access ---------------------------------------------------------------
    def get_title(self, title_id: str | None) -> Title | None:
        return next((t for t in self.titles if t.id == title_id), None) if title_id else None

    def get_menu(self, menu_id: str | None) -> Menu | None:
        """The menu of that identifier among those that the disc can go to: never a pop-up menu,
        which only shows over its title (:meth:`find_menu` finds both).
        """
        return next((m for m in self.menus if m.id == menu_id), None) if menu_id else None

    def find_menu(self, menu_id: str | None) -> Menu | None:
        """The menu of that identifier, be it a menu of the disc or the pop-up menu of a title:
        what an editor works on.
        """
        found = self.get_menu(menu_id)
        if found is not None:
            return found
        owner = self.popup_owner(menu_id)
        return owner.popup if owner is not None else None

    def popup_owner(self, menu_id: str | None) -> Title | None:
        """The title whose pop-up menu has that identifier; ``None`` for any other menu."""
        if not menu_id:
            return None
        return next((t for t in self.titles if t.popup is not None and t.popup.id == menu_id), None)

    def every_menu(self) -> list[Menu]:
        """The menus of the disc, then the pop-up menus of its titles, in their order."""
        return [*self.menus, *(t.popup for t in self.titles if t.popup is not None)]

    def main_menu(self) -> Menu | None:
        """Effective main menu: the designated one, otherwise the first one."""
        return self.get_menu(self.top_menu_id) or (self.menus[0] if self.menus else None)

    def end_of_menu(self, menu: Menu) -> Action | None:
        """What the disc does once ``menu`` has been shown for its length: its
        :attr:`~bdstyler.models.menu.Menu.end_action`, when the disc can write it. ``None`` for a
        menu that has none, for a pop-up menu, for a kind outside
        :data:`~bdstyler.models.menu.END_ACTION_KINDS`, and for an action that shows this same
        menu, which is what a menu without one does. A target that does not exist is not looked
        for: the checks report it.
        """
        action = menu.end_action
        if action is None or action.kind not in END_ACTION_KINDS:
            return None
        if self.get_menu(menu.id) is None:  # a pop-up menu
            return None
        if action.kind is ActionKind.JUMP_MENU:
            main = self.main_menu()
            if (action.menu_id or (main.id if main is not None else None)) == menu.id:
                return None
        return action

    # -- structure editing (no undo: see gui/commands.py) ----
    def add_title(self, title: Title, index: int | None = None) -> None:
        self.titles.insert(len(self.titles) if index is None else index, title)

    def remove_title(self, title_id: str) -> Title:
        for index, title in enumerate(self.titles):
            if title.id == title_id:
                return self.titles.pop(index)
        raise KeyError(title_id)

    def add_menu(self, menu: Menu, index: int | None = None) -> None:
        self.menus.insert(len(self.menus) if index is None else index, menu)
        if self.top_menu_id is None:
            self.top_menu_id = menu.id

    def remove_menu(self, menu_id: str) -> Menu:
        for index, menu in enumerate(self.menus):
            if menu.id == menu_id:
                return self.menus.pop(index)
        raise KeyError(menu_id)
