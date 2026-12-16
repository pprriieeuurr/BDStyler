"""Titles of the disc: a source video, its chapters and the choice of its tracks."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from bdstyler.i18n import tr

from .action import Action, ActionKind
from .base import new_id
from .enums import AudioMode, Deinterlace, EncodingMode, SubtitleColor, SubtitleSize
from .media import MediaInfo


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
    """A subtitle track: a stream of the source file, or a separate SRT file.

    Exactly one of the two is set: ``stream_index`` (ffprobe stream of the source) or ``path``
    (external file). The order of the checked tracks gives their number on the disc.
    ``default``: track shown as soon as the title starts (at most one per title); without it, a
    title starts without subtitles. ``color`` and ``size``: the look of the letters of this track
    drawn from a text, in place of the disc's (``DiscSettings.subtitle_color``,
    ``subtitle_size``); ``None``: the disc's. A track that is copied (PGS) keeps the look it has.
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
    #: risk; codec, size, scan type and rate must still be those the disc declares.
    copy_unchecked: bool = False
    #: Deinterlacing of the encoded video (schema 5): by default, when the source is interlaced.
    deinterlace: Deinterlace = Deinterlace.AUTO
    #: What to do at the end of the title; by default, back to the main menu.
    end_action: Action = field(default_factory=lambda: Action(kind=ActionKind.JUMP_MENU))

    @property
    def duration_ms(self) -> int | None:
        """Duration known after analysis, otherwise ``None``."""
        return self.media.duration_ms if self.media is not None else None

    def sorted_chapters(self) -> list[Chapter]:
        return sorted(self.chapters, key=lambda chapter: chapter.time_ms)
