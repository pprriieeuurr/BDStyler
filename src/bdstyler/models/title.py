"""Titles of the disc: a source video (or a slideshow of photos, :mod:`~bdstyler.models.slideshow`),
its chapters and the choice of its tracks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from bdstyler.i18n import tr

from .action import Action, ActionKind
from .base import new_id
from .enums import AudioMode, Deinterlace, EncodingMode, SubtitleColor, SubtitleSize
from .media import MediaInfo
from .menu import Menu
from .slideshow import Slideshow

#: The longest shift (ms), either way, that a subtitle track may be given: an hour is far beyond
#: any real out-of-sync, and keeps the 90 kHz times of the stream far from the end of their range.
MAX_SUBTITLE_OFFSET_MS = 3_600_000


def valid_subtitle_offset(value: object) -> bool:
    """True if ``value`` is a whole number of milliseconds that a track may be shifted by."""
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and abs(value) <= MAX_SUBTITLE_OFFSET_MS
    )


@dataclass(kw_only=True)
class Chapter:
    """Chapter point (a PlayList's "entry mark"), in milliseconds."""

    time_ms: int = 0
    name: str = ""

    def __post_init__(self) -> None:
        if self.time_ms < 0:
            raise ValueError(tr("Chapter : le temps ne peut pas être négatif"))


@dataclass(kw_only=True)
class TrackSelection:
    """Inclusion (or not) of an audio track of the source file."""

    stream_index: int  # ffprobe index of the stream in the source file
    enabled: bool = True
    language: str = "und"  # ISO 639-2
    label: str = ""
    default: bool = False
    #: What the disc does with the sound of this track: converted to AC-3 unless it already is
    #: (``AUTO``, what every disc always did), or kept as the source has it when the Blu-ray
    #: format allows it (``KEEP``, EXPERIMENTAL); schema 5, optional.
    audio_mode: AudioMode = AudioMode.AUTO


@dataclass(kw_only=True)
class SubtitleTrack:
    """A subtitle track: a stream of the source file, or a separate subtitle file (SRT, ASS, SSA or
    WebVTT).

    Exactly one of the two is set: ``stream_index`` (ffprobe stream of the source) or ``path``
    (external file). The order of the checked tracks gives their number on the disc.
    ``default``: track shown as soon as the title starts (at most one per title); without it, a
    title starts without subtitles. ``color`` and ``size``: the look of the letters of this track
    drawn from a text, in place of the disc's (``DiscSettings.subtitle_color``,
    ``subtitle_size``); ``None``: the disc's. A track that is copied (PGS) keeps the look it has.
    ``offset_ms``: how much later (positive) or earlier (negative) than the file or the video says
    the track is shown, in whole milliseconds, whatever kind of track it is. ``forced``: the
    pictures of the track are written flagged as forced subtitles (EXPERIMENTAL); a track that is
    copied (PGS) keeps the flags it has. ``keep_styles``: an ASS or SSA track keeps the colors and
    the places its file or stream says, instead of the look of the disc (EXPERIMENTAL).
    """

    stream_index: int | None = None
    path: Path | None = None
    enabled: bool = True
    language: str = "und"  # ISO 639-2
    label: str = ""
    default: bool = False
    #: The color of the letters of this track, or ``None``: the disc's (schema 6, optional).
    color: SubtitleColor | None = None
    #: The height of the letters of this track, or ``None``: the disc's (schema 6, optional).
    size: SubtitleSize | None = None
    #: A time shift of the whole track, in milliseconds: positive delays it, negative advances it,
    #: at most :data:`MAX_SUBTITLE_OFFSET_MS` either way; 0 shows it as the file or the video says
    #: (since 1.5.0, schema 6, optional).
    offset_ms: int = 0
    #: The pictures of the track are flagged as forced subtitles, the kind a player may show with
    #: the subtitles off: set from the stream, or from a ``forced`` word of a file name (since
    #: 1.5.0, schema 6, optional, EXPERIMENTAL: never tried on a player). A track that is copied
    #: keeps the flags of its own objects, whatever this says.
    forced: bool = False
    #: An ASS or SSA track (a file, or a stream of the video) keeps the colors and the places that
    #: it says, in place of the look of the disc: the colors of its styles and of its ``{\\c}``
    #: tags, its alignments, its margins and its ``{\\pos}`` points; fonts, sizes, animations and
    #: the rest are still dropped (since 1.5.0, schema 6, optional, EXPERIMENTAL: never tried on a
    #: player). Meaningless for any other track, which the plan says.
    keep_styles: bool = False

    def __post_init__(self) -> None:
        if not valid_subtitle_offset(self.offset_ms):
            raise ValueError(
                tr(
                    "Piste de sous-titres : offset_ms doit être un nombre entier de "
                    "millisecondes, de {minimum} à {maximum}"
                ).format(minimum=-MAX_SUBTITLE_OFFSET_MS, maximum=MAX_SUBTITLE_OFFSET_MS)
            )

    @property
    def is_file(self) -> bool:
        return self.path is not None


@dataclass(kw_only=True)
class Title:
    """A title = a main PlayList of the disc (a movie, an episode, a bonus)."""

    id: str = field(default_factory=new_id)
    name: str = "Titre"
    source_path: Path | None = None
    #: Result of the ffprobe analysis; ``None`` as long as the file has not been analyzed.
    media: MediaInfo | None = None
    chapters: list[Chapter] = field(default_factory=list)
    audio_tracks: list[TrackSelection] = field(default_factory=list)
    subtitle_tracks: list[SubtitleTrack] = field(default_factory=list)
    encoding: EncodingMode = EncodingMode.AUTO
    #: With ``REMUX``: the video is copied even if it fails the checks of a copy, at the user's
    #: risk; codec, size, scan type and rate must still be those the disc declares, but for a
    #: progressive 1080p25/29.97 and 50/59.94, outside the standard (``bdmv/copy_rules.py``).
    copy_unchecked: bool = False
    #: Deinterlacing of the encoded video (schema 5): by default, when the source is interlaced.
    deinterlace: Deinterlace = Deinterlace.AUTO
    #: What to do at the end of the title; by default, back to the main menu.
    end_action: Action = field(default_factory=lambda: Action(kind=ActionKind.JUMP_MENU))
    #: The pop-up menu of the title: shown over the picture by the pop-up key of the remote
    #: while the title plays on. It is a menu without a background nor a music: what is behind
    #: it is the video. ``None``: the title has none (since 2.4.0, schema 11, optional,
    #: EXPERIMENTAL; the release candidate 2.2.0rc1 wrote it as schema 8).
    popup: Menu | None = None
    #: A slideshow of photos that the title plays instead of a video (since 2.11.0, schema 15,
    #: optional, EXPERIMENTAL): ``source_path`` and ``media`` are then ``None``, its chapters
    #: follow the photos (:mod:`bdstyler.core.slideshow`). ``None``: the title plays a video.
    slideshow: Slideshow | None = None

    @property
    def duration_ms(self) -> int | None:
        """Duration of the slideshow, else of the video as its analysis gives it; ``None`` if it
        is not known (an empty slideshow, a video not analyzed).
        """
        if self.slideshow is not None:
            return self.slideshow.duration_ms or None
        return self.media.duration_ms if self.media is not None else None

    def sorted_chapters(self) -> list[Chapter]:
        return sorted(self.chapters, key=lambda chapter: chapter.time_ms)
