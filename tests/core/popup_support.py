"""What the tests of the pop-up menus of the core share: an analysed title with the tracks and the
chapters asked for, a disc that has it, and how well a text is read on a color.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from bdstyler.core.media_import import audio_tracks_for, subtitle_tracks_for
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    FPS_23_976,
    RGBA,
    Action,
    ActionKind,
    AudioStreamInfo,
    Button,
    Chapter,
    MediaInfo,
    Menu,
    Project,
    Rect,
    SubtitleStreamInfo,
    Title,
    VideoFormat,
    VideoStreamInfo,
    to_jsonable,
)

__all__ = [
    "WHITE_TEXT",
    "contrast",
    "disc_of",
    "film",
    "over",
    "popup_on",
    "without_identifiers",
]

WHITE_TEXT = "#FFFFFFFF"
#: The stream of the first subtitles of :func:`film` in its file, after its sounds.
FIRST_SUBTITLE = 100


def film(
    sounds: Sequence[tuple[str, int]] = (("fre", 6),),
    subtitles: Sequence[str] = (),
    chapters: int = 1,
) -> Title:
    """An analysed title, every track of it checked as the import checks them: its sounds (their
    language and their channels, all AC-3), its subtitles (texts, by their languages) and its
    chapters, one a minute.
    """
    media = MediaInfo(
        path=Path("film.mkv"),
        duration_ms=60_000 * (chapters + 1),
        video=VideoStreamInfo(codec="h264", width=1920, height=1080, frame_rate=FPS_23_976),
        audio=[
            AudioStreamInfo(
                index=index, codec="ac3", channels=channels, language=language, bit_rate=448_000
            )
            for index, (language, channels) in enumerate(sounds, 1)
        ],
        subtitles=[
            SubtitleStreamInfo(index=index, codec="subrip", language=language)
            for index, language in enumerate(subtitles, FIRST_SUBTITLE)
        ],
    )
    return Title(
        name="Film",
        source_path=media.path,
        media=media,
        chapters=[Chapter(time_ms=60_000 * number) for number in range(chapters)],
        audio_tracks=audio_tracks_for(media),
        subtitle_tracks=subtitle_tracks_for(media),
    )


def disc_of(
    title: Title, video_format: VideoFormat = VideoFormat.HD_1080, *, menu: bool = True
) -> Project:
    """A disc whose only movie is ``title``, with a main menu that plays it (or without a menu: it
    starts with the movie), at ``video_format``. Nothing of it is refused.
    """
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
    if menu:
        project = Project.new("Disque")
        project.menus[0].elements.append(
            Button(label="Lire", rect=Rect(160, 400, 480, 90), actions=[play])
        )
    else:
        project = Project(name="Disque", first_play=play)
        title.end_action = Action(kind=ActionKind.NONE)
    project.add_title(title)
    apply_video_format(project, video_format)
    return project


def popup_on(project: Project, title: Title) -> Menu:
    """Gives ``title`` the standard pop-up menu."""
    title.popup = standard_popup(project, title)
    return title.popup


def without_identifiers(menu: Menu) -> object:
    """``menu`` as it is saved, each identifier replaced by the place where it is first met."""
    order: dict[str, str] = {menu.id: "menu"}
    order |= {element.id: f"element {at}" for at, element in enumerate(menu.elements)}

    def plain(value: object) -> object:
        if isinstance(value, dict):
            return {key: plain(each) for key, each in value.items()}
        if isinstance(value, list):
            return [plain(each) for each in value]
        return order.get(value, value) if isinstance(value, str) else value

    return plain(to_jsonable(menu))


# --------------------------------------------------------------------------- #
# How well a text is read
# --------------------------------------------------------------------------- #
def over(front: str, behind: str) -> str:
    """The color seen where ``front``, translucent or not, is painted over ``behind`` (opaque)."""
    above, under = RGBA.from_hex(front), RGBA.from_hex(behind)
    share = above.a / 255
    mixed = (round(a * share + b * (1 - share)) for a, b in zip(above[:3], under[:3], strict=True))
    return RGBA(*mixed).to_hex()


def contrast(first: str, second: str) -> float:
    """The contrast ratio of two opaque colors, as the accessibility guidelines of the W3C (WCAG
    2.2) define it: 1 for the same color, 21 for black on white. A text needs 4.5, a large one 3.
    """
    darker, lighter = sorted((_luminance(first), _luminance(second)))
    return (lighter + 0.05) / (darker + 0.05)


def _luminance(color: str) -> float:
    def linear(value: int) -> float:
        share = value / 255
        return share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4

    red, green, blue, _ = RGBA.from_hex(color)
    return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)
