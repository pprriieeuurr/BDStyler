"""The video format of a disc (1080 or 720) and what changing it does to a project: the frame
rates that each format offers, the rate that suits a video, and the menus taken to the new size.

* **1080** (the default): 23.976 (1080p), 25 and 29.97 (the pictures are coded as 1080i).
* **720** (EXPERIMENTAL, never tried on a player): 23.976, 50 and 59.94, all progressive. There is
  no 24 in it (``bdmvkit`` has none), and a video at 25 or 29.97 goes onto it at twice its rate,
  each picture shown twice, as :func:`disc_rate` says (it is ``bdmvkit.formats.disc_rate``).

Changing the format moves the frame rate of the disc to the one of the new table that a video of
that cadence has (:func:`nearest_rate`: 25 becomes 50, 50 becomes 25, 23.976 stays) and converts
every menu that has the other size (:mod:`bdstyler.core.menu_scaling`):
:func:`plan_format_change` says what changes, :func:`apply_video_format` makes the change in a
project (the command line, the Android editor, the templates), and the desktop turns the same plan
into one undo step (``gui/operations.py``).

No Qt here: the Android application imports this module.
"""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    DiscSettings,
    FrameRate,
    Project,
    VideoFormat,
)

from .menu_scaling import MenuChange, apply_menu_changes, scaling_changes

__all__ = [
    "RATES",
    "FormatChange",
    "MenuConversion",
    "apply_format_change",
    "apply_video_format",
    "cadence",
    "disc_rate",
    "nearest_rate",
    "picture_name",
    "plan_format_change",
    "rates_of",
]

#: The frame rates that a disc of each format can have, in the order of the lists.
RATES: dict[VideoFormat, tuple[FrameRate, ...]] = {
    VideoFormat.HD_1080: (FPS_23_976, FPS_25, FPS_29_97),
    VideoFormat.HD_720: (FPS_23_976, FPS_50, FPS_59_94),
}

#: A video above this many pictures a second is taken for one at half its rate: 50 and 60 are the
#: cadences of 25 and 30, 100 and 120 those of 50 and 60.
_HALVED_ABOVE = 40


def picture_name(disc: DiscSettings) -> str:
    """The pictures of the disc, such as "1080p": 1080 lines at 25 or 29.97 pictures a second are
    interlaced (1080i). The size gauge of the window, the Compile dialog and the Android editor
    say it the same way.
    """
    if disc.video_format is VideoFormat.HD_720:
        return "720p"
    return "1080i" if disc.frame_rate in (FPS_25, FPS_29_97) else "1080p"


def rates_of(video_format: VideoFormat) -> tuple[FrameRate, ...]:
    """The frame rates that a disc of ``video_format`` can have."""
    return RATES[video_format]


def cadence(rate: FrameRate) -> FrameRate:
    """The rate of the 1080 table that a video at ``rate`` has the cadence of: the nearest one,
    after halving ``rate`` for as long as it is above 40 (50 and 60 count as 25 and 30, 100 as 25);
    on a tie, the lower.
    """
    value = rate.value
    while value > _HALVED_ABOVE:
        value /= 2
    return min(RATES[VideoFormat.HD_1080], key=lambda each: abs(each.value - value))


def disc_rate(source: FrameRate, video_format: VideoFormat) -> FrameRate:
    """The rate that pictures at ``source`` go onto a disc of ``video_format`` at: on a 720 disc,
    25 and 29.97 go at 50 and 59.94 (a whole-ratio repeat, each picture twice); any other rate,
    and every rate on a 1080 disc, as it is.
    """
    if video_format is VideoFormat.HD_720 and source in (FPS_25, FPS_29_97):
        return FrameRate(2 * source.numerator, source.denominator)
    return source


def nearest_rate(rate: FrameRate, video_format: VideoFormat) -> FrameRate:
    """The rate of ``video_format`` that a disc at ``rate`` takes when it changes to that format:
    the rate of the same cadence (25 becomes 50 and 50 becomes 25, 29.97 and 59.94 likewise, 24
    becomes 23.976, 30 and 60 go to 29.97 or 59.94 as the format has it); a rate that the format
    has is not moved (so that going there and back gives the rate back), whatever it is.
    """
    return disc_rate(cadence(rate), video_format)


@dataclass(frozen=True, slots=True)
class MenuConversion:
    """What taking one menu to the size of the disc changes."""

    menu_id: str
    changes: tuple[MenuChange, ...]


@dataclass(frozen=True, slots=True)
class FormatChange:
    """What changing the video format of a project does; empty (``video_format`` is ``None``)
    when the project already has that format.
    """

    #: The format the disc takes; ``None``: nothing changes.
    video_format: VideoFormat | None = None
    #: The frame rate the disc takes; ``None``: it keeps its own (it is in the new table).
    frame_rate: FrameRate | None = None
    #: The menus that have the other size, those of the pop-up key too, taken to the new one.
    conversions: tuple[MenuConversion, ...] = ()

    @property
    def empty(self) -> bool:
        return self.video_format is None


def plan_format_change(project: Project, target: VideoFormat) -> FormatChange:
    """What changing the disc of ``project`` to ``target`` does (the project is not changed)."""
    if project.disc.video_format is target:
        return FormatChange()
    rate = nearest_rate(project.disc.frame_rate, target)
    conversions = []
    for menu in project.every_menu():
        changes = scaling_changes(menu, target.menu_resolution)
        if changes:
            conversions.append(MenuConversion(menu.id, tuple(changes)))
    return FormatChange(
        target, None if rate == project.disc.frame_rate else rate, tuple(conversions)
    )


def apply_format_change(project: Project, change: FormatChange) -> None:
    """Makes ``change`` in ``project`` itself."""
    if change.video_format is None:
        return
    for conversion in change.conversions:
        menu = project.find_menu(conversion.menu_id)
        assert menu is not None
        apply_menu_changes(menu, list(conversion.changes))
    project.disc.video_format = change.video_format
    if change.frame_rate is not None:
        project.disc.frame_rate = change.frame_rate


def apply_video_format(project: Project, target: VideoFormat) -> FormatChange:
    """Changes the disc of ``project`` to ``target``, with its frame rate and its menus; returns
    what changed (empty if the disc already had that format, and then nothing is touched).
    """
    change = plan_format_change(project, target)
    apply_format_change(project, change)
    return change
