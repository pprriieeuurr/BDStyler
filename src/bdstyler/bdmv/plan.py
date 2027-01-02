"""Disc plan: the project translated into numbers, destinations and images in Blu-ray format.

:func:`compile_project` is the *boundary* between the application (models, editor, Qt
rasterization) and the disc writers (``bdmvkit`` today, a native writer tomorrow). The plan
only contains simple data — numbers, typed destinations, *relative* image paths —,
serializable to JSON, without any import of Qt or of a disc library.

Numbering conventions, common to all writers:

* the **movies** are numbered from 1 to n in project order;
* the **menus** are numbered from 1 to m, the main menu first; on the disc they are interactive
  titles placed *after* the movies (:meth:`DiscPlan.menu_title_number`);
* the **chapters** are numbered from 1 in chronological order. A chapter at 0 s always exists
  on the disc: if the project does not place one at the very start, it is added and the
  numbers requested by the actions are shifted accordingly (the plan takes care of it).

The **pop-up menu** of a movie (:attr:`TitlePlan.popup`) is not one of the menus: it has no
number of its own and nothing leads to it. It is shown over the movie by a key of the remote,
and each of its buttons closes it.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from typing import NamedTuple, TypeGuard

from bdstyler.bdmv.audio_chain import (
    CODECS,
    DTS_CODECS,
    LPCM_RATES,
    MAX_AC3_BIT_RATE,
    DtsChoice,
    LpcmChoice,
    TrueHdChoice,
    keep_choice,
)
from bdstyler.bdmv.audio_notes import audio_notes
from bdstyler.bdmv.avchd import AVCHD_LPCM_RATE, AVCHD_VIDEO_BPS, avchd_note
from bdstyler.bdmv.compliance import (
    SubtitleFormat,
    Verdict,
    check_audio,
    check_copy,
    check_video,
    describe_subtitle,
    is_lossless,
    skipped_by_forcing,
    subtitle_format,
)
from bdstyler.bdmv.copy_rules import (
    CopyRule,
    describe_copy,
    describe_disc,
    forced_interlaced_rule,
    off_standard_rule,
    rule_on_some_disc,
)
from bdstyler.bdmv.disc_format import format_note
from bdstyler.bdmv.field_coding import (
    disc_note,
    field_coding_for,
    field_coding_problems,
    fields_built,
    first_field_name,
)
from bdstyler.bdmv.popup_stream import MIN_SIZE, places_left_empty
from bdstyler.bdmv.rate_conversion import Conversion, conversion_of, frame_pick, resample_note
from bdstyler.bdmv.subtitle_bitmap import converted_note
from bdstyler.bdmv.subtitle_look import box_note, look_ignored_note
from bdstyler.bdmv.subtitle_notes import (
    SUBTITLE_STYLES_SIMPLIFIED,
    forced_ignored_note,
    forced_note,
    keep_styles_ignored_note,
    styles_experimental_note,
    styles_simplified_note,
)
from bdstyler.core.languages import language_code, language_label
from bdstyler.i18n import format_size, join_list, tr, trn
from bdstyler.models import (
    DEFAULT_END_AFTER_MS,
    RGBA,
    TERMINOLOGIC_LANGUAGES,
    Action,
    ActionKind,
    AudioMode,
    AudioStreamInfo,
    BackgroundKind,
    Button,
    ButtonState,
    Deinterlace,
    DiscType,
    EncodingMode,
    FieldOrder,
    FitMode,
    FrameRate,
    Issue,
    MediaInfo,
    Menu,
    Project,
    Rect,
    ScanType,
    Severity,
    Slideshow,
    SubtitleColor,
    SubtitleSize,
    SubtitleTrack,
    Title,
    VideoFormat,
    VideoQuality,
    VideoStreamInfo,
    from_jsonable,
    to_jsonable,
    validate_project,
)
from bdstyler.models.validation import in_popup, popup_name
from bdstyler.subtitle_files import is_styled_file, is_subtitle_file

__all__ = [
    "AVCHD_MENU_VIDEO_BPS",
    "FORCEABLE_SOURCES",
    "MAX_AUDIO_TRACKS",
    "MAX_SUBTITLE_TRACKS",
    "MENU_VIDEO_BPS",
    "RESUME",
    "STOP",
    "AudioPlan",
    "ButtonImages",
    "ButtonPlan",
    "Destination",
    "DestinationKind",
    "DiscPlan",
    "MenuPlan",
    "NeighborsPlan",
    "PlanError",
    "SlidePlan",
    "SlideshowPlan",
    "SubtitlePlan",
    "SubtitleSource",
    "TitlePlan",
    "audio_plan_for",
    "avchd_rate_problem",
    "compile_project",
    "copy_refusals",
    "deinterlace_for",
    "disc_language",
    "forced_copy_hint",
    "forced_copy_impossible",
    "normalize_volume_label",
    "plan_from_json",
    "plan_to_json",
    "subtitle_source_for",
    "subtitle_styled",
    "track_languages",
    "without_forced_copy_box",
]

#: Peak rate of the video of the clip of a menu with a video behind it (since 2.8.0), on a
#: Blu-ray disc and on an AVCHD one (bit/s): the clip lasts minutes, and must not take the room of
#: the movies.
MENU_VIDEO_BPS = 10_000_000
AVCHD_MENU_VIDEO_BPS = 8_000_000
#: Maximum number of channels requested from the AC-3 encoder (5.1); beyond that: downmix.
_AC3_SURROUND = 6
#: Maximum number of sound tracks written per title: the PIDs of the primary sounds of a Blu-ray
#: clip go from 0x1100 to 0x111F.
MAX_AUDIO_TRACKS = 32
#: Maximum number of subtitle tracks written per title (commercial discs rarely have more).
MAX_SUBTITLE_TRACKS = 32
#: Picture size of a 1080 disc, what a source PGS stream is made for on most discs.
_FRAME_1080 = VideoFormat.HD_1080.size
_STYLED_TEXT = frozenset({"ass", "ssa"})


def disc_language(code: str | None) -> str | None:
    """The language of ``code`` as the choices of a disc by language compare it: the
    "bibliographic" ISO 639-2 code, in lower case ("fr", "FRE" and "fra" are "fre"). ``None``
    for what names no language: "und", and what is not a code.
    """
    token = (code or "").strip().lower()
    if len(token) not in (2, 3) or not (token.isascii() and token.isalpha()) or token == "und":
        return None
    if len(token) == 2:
        return language_code(token) or token
    return TERMINOLOGIC_LANGUAGES.get(token, token)


def track_languages(project: Project, kind: ActionKind) -> list[str]:
    """The languages by which a button can choose a sound (``SET_AUDIO``) or subtitles
    (``SET_SUBTITLE``): those of the tracks that the titles put on the disc, as the disc names them
    (:func:`disc_language`), in the order of the titles and of their tracks.
    """
    frame = project.disc.video_format.size
    codes: dict[str, None] = {}
    for title in project.titles:
        if kind is ActionKind.SET_AUDIO:
            tracks = [track.language for track in title.audio_tracks if track.enabled]
            del tracks[MAX_AUDIO_TRACKS:]
            if not tracks and title.media is not None and title.media.audio:
                tracks = [title.media.audio[0].language]  # none checked: the file's first one
        else:
            tracks = [
                track.language
                for track in title.subtitle_tracks
                if track.enabled and subtitle_source_for(track, title.media, frame) is not None
            ]
            del tracks[MAX_SUBTITLE_TRACKS:]
        codes.update(dict.fromkeys(code for each in tracks if (code := disc_language(each))))
    return list(codes)


def _first_track(language: str, tracks: Iterable[str]) -> int | None:
    """The number (from 1) of the first of the ``tracks`` (their languages) that is in
    ``language``, ``None`` if none is.
    """
    wanted = disc_language(language)
    if wanted is None:
        return None
    return next(
        (number for number, each in enumerate(tracks, 1) if disc_language(each) == wanted), None
    )


# --------------------------------------------------------------------------- #
# Plan data
# --------------------------------------------------------------------------- #
class DestinationKind(StrEnum):
    STOP = "stop"  # nothing follows: the player stops
    TITLE = "title"  # a movie, from the start
    CHAPTER = "chapter"  # a movie, from a chapter
    MENU = "menu"  # a menu
    RESUME = "resume"  # the movie that was left for the menus, where it was left


@dataclass(frozen=True, slots=True, kw_only=True)
class Destination:
    """Where playback goes: a movie (``number``), a chapter of a movie, a menu, the movie left
    for the menus, or nowhere.

    ``number`` is the *movie* or *menu* number depending on ``kind``; ``chapter`` is only used by
    ``CHAPTER`` and counts from 1 (chapter at 0 s included, see the module).
    """

    kind: DestinationKind = DestinationKind.STOP
    number: int = 0
    chapter: int = 1

    def __post_init__(self) -> None:
        numbered = self.kind not in (DestinationKind.STOP, DestinationKind.RESUME)
        if numbered and self.number < 1:
            raise ValueError(tr("Destination : les numéros commencent à 1"))
        if self.chapter < 1:
            raise ValueError(tr("Destination : les chapitres commencent à 1"))

    @classmethod
    def to_title(cls, number: int) -> Destination:
        return cls(kind=DestinationKind.TITLE, number=number)

    @classmethod
    def to_chapter(cls, number: int, chapter: int) -> Destination:
        return cls(kind=DestinationKind.CHAPTER, number=number, chapter=chapter)

    @classmethod
    def to_menu(cls, number: int) -> Destination:
        return cls(kind=DestinationKind.MENU, number=number)


STOP = Destination()
RESUME = Destination(kind=DestinationKind.RESUME)


@dataclass(frozen=True, slots=True, kw_only=True)
class AudioPlan:
    """An audio track of the disc.

    ``stream_index`` is the *absolute* ffprobe index of the stream in the source file (the one of
    ``TrackSelection.stream_index``); ``None`` = first audio stream of the file. ``codec`` is the
    codec *on the disc*: ``"ac3"``, ``"lpcm"`` (a lossless source kept, EXPERIMENTAL), or ``"dts"``,
    ``"dtshd"`` (DTS-HD High Resolution), ``"dtshd_ma"`` (DTS-HD Master Audio) and ``"truehd"``
    (with an AC-3 core that the writer makes), always copied (EXPERIMENTAL). ``copy`` says whether
    the source stream is kept as is (an AC-3 already compliant, see
    :mod:`bdstyler.bdmv.compliance`, a DTS or a TrueHD) or encoded. ``bit_rate`` is what the AC-3
    encoder is asked for (bit/s, the ``ac3_bit_rate`` setting of the disc), that of a TrueHD for
    its core; ``None``: the encoder's own rate (192 kbit/s in stereo, 448 kbit/s from 6 channels;
    for a core, :func:`~bdstyler.bdmv.audio_chain.core_bps`), always for a copy of the others.
    ``sample_rate`` and ``bit_depth`` are the rate and the depth of an LPCM track (what its source
    has) and the rate of a DTS-HD or a TrueHD one; ``source_bps``, the rate that the source file
    gives of a DTS or TrueHD track (DTS-HD Master Audio and TrueHD: what the room it takes is
    counted from, see :func:`~bdstyler.bdmv.audio_chain.audio_bps`). A plan that predates a field
    loads with its default.
    """

    codec: str = "ac3"
    channels: int = 2
    language: str = "und"  # ISO 639-2
    stream_index: int | None = None
    copy: bool = False
    bit_rate: int | None = None
    sample_rate: int = 48_000
    bit_depth: int = 16
    source_bps: int | None = None

    def __post_init__(self) -> None:
        if self.channels < 1:
            raise ValueError(tr("AudioPlan : au moins un canal"))
        if self.codec not in CODECS:
            raise ValueError(tr("AudioPlan : codec « {codec} » inconnu").format(codec=self.codec))
        encoded = self.codec == "ac3" and not self.copy
        if self.bit_rate is not None and (
            not (encoded or self.codec == "truehd")  # a TrueHD: that of its core
            or not 0 < self.bit_rate <= MAX_AC3_BIT_RATE
        ):
            raise ValueError(
                tr("AudioPlan : un débit n'existe que pour un AC-3 encodé, de 1 à 640 kb/s")
            )
        if (
            (self.codec in (*DTS_CODECS, "truehd") and not self.copy)
            or (self.codec == "truehd" and self.sample_rate not in LPCM_RATES)
            or (
                self.codec == "lpcm"
                and (
                    self.copy
                    or self.bit_depth not in (16, 24)
                    or self.sample_rate not in LPCM_RATES
                )
            )
        ):
            raise ValueError(
                tr(
                    "AudioPlan : un DTS et un TrueHD sont toujours copiés, un LPCM jamais, à 16 "
                    "ou 24 bits et à 48, 96 ou 192 kHz"
                )
            )


class SubtitleSource(StrEnum):
    """Where the images of a disc subtitle track come from."""

    FILE = "file"  # separate SRT, ASS, SSA or WebVTT file, rendered as PGS images
    TEXT = "text"  # text stream of the source (SRT, ASS…), extracted then rendered as PGS images
    PGS = "pgs"  # PGS stream of the source, copied as is
    #: Picture stream of a DVD or a TV recording (VobSub, DVB): decoded, scaled onto the picture
    #: and written again as PGS images when the disc is compiled (since 1.5.0, EXPERIMENTAL).
    BITMAP = "bitmap"


#: The sources whose pictures the compilation writes, so that it can flag them as forced; a copied
#: PGS track keeps the flags of its own pictures. One rule for the plan and the interfaces.
FORCEABLE_SOURCES = (SubtitleSource.FILE, SubtitleSource.TEXT, SubtitleSource.BITMAP)


@dataclass(frozen=True, slots=True, kw_only=True)
class SubtitlePlan:
    """A subtitle track of the disc (its place in ``TitlePlan.subtitles`` = its number).

    ``FILE``: ``path``; ``TEXT``, ``PGS`` and ``BITMAP``: ``stream_index``, *absolute* ffprobe
    index of the stream in the source. ``asset`` (``FILE``, ``TEXT`` and ``BITMAP``): name,
    relative to the images folder, of the PGS stream that the compilation produces before writing
    the disc (``core.pipeline``), as it produces the menu images. ``color`` and ``size`` (``FILE``
    and ``TEXT``): the look of the letters of this track in place of the disc's, ``None`` for the
    disc's; a track that has its own pictures, copied (``PGS``) or converted (``BITMAP``), never
    has them. ``offset_ms``: every screen of the track is shown that many milliseconds later
    (earlier, if negative) than it was, whatever the source (since 1.5.0). ``forced``
    (``FILE``, ``TEXT`` and ``BITMAP``): the pictures of the track are written flagged as forced
    subtitles (since 1.5.0, EXPERIMENTAL); a copied track (``PGS``) keeps its own flags, so it
    never has it. ``keep_styles`` (``FILE`` and ``TEXT`` of an ASS or SSA file or stream): the
    colors and the places that the file says are drawn, in place of the look of the disc (since
    1.5.0, EXPERIMENTAL); the track is then written with the palette of a picture that has colors
    of its own, and the ``color`` it holds is not used.
    """

    source: SubtitleSource
    language: str = "und"  # ISO 639-2
    path: Path | None = None
    stream_index: int | None = None
    asset: str | None = None
    color: SubtitleColor | None = None
    size: SubtitleSize | None = None
    offset_ms: int = 0
    forced: bool = False
    keep_styles: bool = False

    @property
    def produced(self) -> bool:
        """True if a ``.sup`` stream is made for the track before the disc is written (it is
        not a PGS stream to copy): the pipeline reads this to produce it, and to share its
        progress.
        """
        return self.source is not SubtitleSource.PGS

    @property
    def rendered(self) -> bool:
        """True if the track is text drawn by the renderer of the subtitles: the look of the disc
        (font, size, color, outline, margin, box) applies to it, and the compilation needs that
        renderer. A converted picture track (``BITMAP``) is produced but not rendered.
        """
        return self.source in (SubtitleSource.FILE, SubtitleSource.TEXT)


@dataclass(frozen=True, slots=True, kw_only=True)
class SlidePlan:
    """A photo of a slideshow title, and from when it is alone on screen (ms): its chapter."""

    path: Path
    start_ms: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SlideshowPlan:
    """The slideshow of a title, whose video the writer makes before the clip of the title
    (EXPERIMENTAL, :mod:`bdstyler.bdmv.slideshow_clip`): its photos, the fades between them
    (``fade_ms``, 0: cuts), how long it lasts, how a photo fills the picture, and its music
    (``None``: silence). Each photo fades into the next over ``fade_ms`` ms, ending where the
    next one starts.
    """

    slides: tuple[SlidePlan, ...]
    fade_ms: int
    duration_ms: int
    fit: FitMode
    music: Path | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class TitlePlan:
    """A movie of the disc: source, chapters, audio and subtitle tracks, what follows its end."""

    number: int
    source_id: str  # original ``Title.id``
    name: str
    source: Path
    #: Chapter starts in seconds, increasing; always begins with 0.0.
    chapters: tuple[float, ...]
    audio: tuple[AudioPlan, ...]
    end: Destination = STOP
    subtitles: tuple[SubtitlePlan, ...] = ()
    #: Subtitle track shown from the start (number, from 1); ``None``: none.
    default_subtitle: int | None = None
    #: Known duration of the source (s), from the analysis; ``None`` if the title is not analyzed.
    duration_s: float | None = None
    #: The video is copied as it is, not encoded (``EncodingMode.REMUX``, experimental): the
    #: writer examines the clip it makes (:mod:`bdstyler.bdmv.video_copy`), moves the chapters
    #: onto its key pictures, and encodes the video after all if the copy cannot go onto the disc.
    copy_video: bool = False
    #: With ``copy_video``: the copy is forced (``Title.copy_unchecked``).
    copy_unchecked: bool = False
    #: Average rate of the copied video according to the analysis (bit/s; ``None``: unknown, or
    #: not copied): what it takes of the disc.
    copy_bps: int | None = None
    #: EXPERIMENTAL: the rate that the clip and the PlayList of the title declare where it is not
    #: the disc's: that of a forced copy beyond the standard, a 1080p video at 50 or 59.94
    #: (:data:`~bdstyler.bdmv.copy_rules.OFF_STANDARD_RULES`). ``None``: the disc's, as for every
    #: other title; see :meth:`DiscPlan.rate_of`.
    video_rate: FrameRate | None = None
    #: EXPERIMENTAL: the clip and the PlayList of the title declare 1080p at the disc's rate of 25
    #: or 29.97, where the disc declares 1080i: a forced copy of progressive pictures at that rate
    #: (:func:`~bdstyler.bdmv.copy_rules.forced_interlaced_rule`).
    declared_progressive: bool = False
    #: The video is deinterlaced (``bwdif``) before it is fitted to the disc frame, whatever it
    #: is made of (see :func:`deinterlace_for`). Never together with ``field_coding``. A copied
    #: video goes through no filter: with ``copy_video`` this, ``field_coding`` and
    #: ``fields_built`` are what the encoding that replaces the copy does when the examination of
    #: the clip refuses it (the writer ignores them while it copies), the encoding that the title
    #: would have had without the copy.
    deinterlace: bool = False
    #: EXPERIMENTAL: the video is coded as 1080i, ``field_coding`` field first, instead of being
    #: deinterlaced (see :mod:`bdstyler.bdmv.field_coding`). Never together with ``deinterlace``;
    #: with ``copy_video``, the fields that the copy keeps are those of the source and this is what
    #: the encoding that replaces it would code. ``None``: coded as the other titles of the disc.
    field_coding: FieldOrder | None = None
    #: EXPERIMENTAL: the fields of ``field_coding`` are not those of the source but are built
    #: from its pictures, a progressive video at twice the rate of the disc (see
    #: :func:`~bdstyler.bdmv.field_coding.fields_built`). Only with ``field_coding``, and never
    #: with ``copy_video`` (a copy keeps the pictures that its source has).
    fields_built: bool = False
    #: One picture in ``frame_pick`` of the video is kept, before the picture is brought to the
    #: rate of the disc (2: a progressive video at twice that rate, see
    #: :func:`~bdstyler.bdmv.rate_conversion.frame_pick`). Never above 1 for a copied video, nor
    #: for one whose fields are built (it keeps them all).
    frame_pick: int = 1
    #: EXPERIMENTAL: the menu that the pop-up key of the remote shows over the movie while it
    #: plays on (:mod:`bdstyler.bdmv.popup`); ``None``: none. Its ``number`` is that of the movie,
    #: its ``background`` a picture as large as the frame, transparent where the movie is seen,
    #: and it never has a music. A track number that a button chooses is one that the movie has; a
    #: jump to this very movie goes to a chapter of it without starting it again. Every button
    #: closes the menu: one that does nothing else is there for that.
    popup: MenuPlan | None = None
    #: EXPERIMENTAL: the slideshow that the title plays; the writer makes its video, which takes
    #: the place of ``source`` (named after the title until then, and never read). ``None``: the
    #: title plays the video ``source``.
    slideshow: SlideshowPlan | None = None

    def audio_track(self, language: str) -> int | None:
        """The number of the first sound track in ``language`` (:func:`disc_language`), the one
        that a choice of that language plays; ``None`` if the movie has none.
        """
        return _first_track(language, (track.language for track in self.audio))

    def subtitle_track(self, language: str) -> int | None:
        """The number of the first subtitle track in ``language``; ``None`` if the movie has
        none, and then shows what its own setting "at start" says.
        """
        return _first_track(language, (track.language for track in self.subtitles))

    def audio_played(self, language: str) -> int | None:
        """The sound track that the movie plays for a choice of ``language``: its first one of
        that language, else its first one; ``None`` for a movie without sound.
        """
        return (self.audio_track(language) or 1) if self.audio else None

    def subtitle_shown(self, language: str) -> int | None:
        """What the movie shows for a choice of subtitles in ``language``: the number of its
        first track of that language, else its own setting "at start" (0: none); ``None`` for a
        movie without subtitles.
        """
        if not self.subtitles:
            return None
        return self.subtitle_track(language) or self.default_subtitle or 0


@dataclass(frozen=True, slots=True, kw_only=True)
class ButtonImages:
    """Paths (relative to the images folder) of the three rasterized states of a button."""

    normal: str
    selected: str
    activated: str

    def for_state(self, state: ButtonState) -> str:
        if state is ButtonState.SELECTED:
            return self.selected
        if state is ButtonState.ACTIVATED:
            return self.activated
        return self.normal


@dataclass(frozen=True, slots=True, kw_only=True)
class NeighborsPlan:
    """Neighboring buttons (identifiers); ``None`` = the key does not move the selection."""

    up: str | None = None
    down: str | None = None
    left: str | None = None
    right: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ButtonPlan:
    """A button: position, images, neighbors and what it triggers.

    ``jump``: destination (``None`` = the button stays in the menu). ``audio`` and ``subtitle``
    are settings executed *before* the jump: ``audio`` = track number (from 1); ``subtitle`` =
    track number, ``0`` to disable, ``None`` to change nothing. ``sequence``: the movies that the
    button plays one after the other (``DiscPlan.sequences``, from 1), ``jump`` leading to the
    first; ``None`` for a button that plays at most one.

    ``audio_language`` and ``subtitle_language``: the button chooses the track by its language
    (:func:`disc_language`), which the disc keeps for every movie played afterwards. A button of
    a menu then has no number (``audio`` or ``subtitle`` is ``None``); one of a pop-up menu has
    that of the track that its own movie plays or shows for it (its first track of the
    language, else its first sound track, or its own subtitles "at start"; ``None`` for a movie
    without tracks of that kind).
    """

    id: str  # original ``Button.id``
    label: str
    rect: Rect
    images: ButtonImages
    neighbors: NeighborsPlan
    jump: Destination | None = None
    audio: int | None = None
    subtitle: int | None = None
    sequence: int | None = None
    audio_language: str | None = None
    subtitle_language: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class MenuPlan:
    """A menu: a rasterized background and its buttons, ready for an IG stream."""

    number: int
    #: Short stable identifier ("m1"…) that the writers use in their actions.
    slug: str
    source_id: str  # original ``Menu.id``
    name: str
    width: int
    height: int
    background: str  # relative path of the background image
    default_button: str  # identifier of the button selected on opening
    buttons: tuple[ButtonPlan, ...]
    #: Sound file played while the menu is shown, again and again; ``None``: a silent menu.
    music: Path | None = None
    #: Length of the music (s) from its analysis; ``None``: unknown, or no music. The writer
    #: replaces it by the length that the file decodes to.
    music_s: float | None = None
    #: What the header of the file of the music says of its length (s), once the writer has
    #: decoded it: off by minutes for some files, which ``bdmvkit`` would take for its clip;
    #: ``None``: not decoded.
    music_header_s: float | None = None
    #: Gain (dB) that the writer gives the music to bring it to the loudness of the disc (since
    #: 1.3.0, :mod:`bdstyler.bdmv.loudness`), from its measure; ``None``: none, which the plan
    #: leaves it as: it is the writer that measures.
    music_gain_db: float | None = None
    #: Length chosen for the clip of a menu that moves (s); ``None``: automatic
    #: (:func:`~bdstyler.bdmv.bdmvkit_writer.clip_seconds`), or a still menu. Since 2.8.0.
    length_s: float | None = None
    #: Fade of the music at the start and at the end of that clip (s), once for the clip; 0: none.
    #: Since 2.8.0.
    fade_in_s: float = 0.0
    fade_out_s: float = 0.0
    #: Video that plays behind the menu, again and again (since 2.8.0); ``None``: the background
    #: is a picture. With a video, ``background`` names a transparent picture of what the menu
    #: shows over it (its elements, and the pictures of the videos in its buttons).
    video: Path | None = None
    #: Length of that video (s) from its analysis, and the index of its video stream in the file;
    #: ``None``: not known (the writer measures them).
    video_s: float | None = None
    video_stream: int | None = None
    #: How the video fills the frame, and the color around it and behind its transparent parts
    #: (the background color of the menu composed over black, ``#RRGGBB``).
    video_fit: FitMode = FitMode.COVER
    background_color: str = "#000000"
    #: Peak rate of the video of the clip (bit/s).
    video_max_bps: int = MENU_VIDEO_BPS
    #: Where the disc goes once the menu has been shown for its length (``Menu.end_action``), the
    #: clip of a menu that moves then playing once; ``None``: nowhere, a still menu stays and a
    #: menu that moves starts over. Since 2.13.0, EXPERIMENTAL, tried on no player.
    end: Destination | None = None
    #: How long a still menu that has an ``end`` is shown (s); ``None`` for the other menus: the
    #: clip of a menu that moves lasts ``length_s``.
    hold_s: float | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class DiscPlan:
    """Everything a disc writer needs to know, and nothing else."""

    name: str
    volume_label: str
    frame_rate: FrameRate
    first_play: Destination
    #: Target of the remote's "Menu" key; ``None`` if there is no menu.
    top_menu: Destination | None
    titles: tuple[TitlePlan, ...]
    menus: tuple[MenuPlan, ...]
    #: What will be degraded or ignored (never blocking); see ``Issue.code``.
    warnings: tuple[Issue, ...] = ()
    #: Disc it is burned on, and how the movies are encoded: the writer's affair (``VideoQuality``).
    disc_type: DiscType = DiscType.BD25
    video_quality: VideoQuality = VideoQuality.STANDARD
    #: Size of the pictures of the disc, menus and subtitles included (720 is EXPERIMENTAL): the
    #: writer reads it, and so do the judges. A plan that predates it loads as a 1080 disc.
    video_format: VideoFormat = VideoFormat.HD_1080
    #: Every sound that the writer encodes is brought to the same loudness (since 1.3.0, to the
    #: level of :mod:`bdstyler.bdmv.loudness`); a plan that predates it loads as a disc that is not.
    normalize_loudness: bool = False
    #: The movies (by number) that buttons play one after the other ("Play all"), each list once:
    #: ``ButtonPlan.sequence`` names them from 1. Each goes on to the next one of the list, and
    #: the last one then does what its own ``end`` says.
    sequences: tuple[tuple[int, ...], ...] = ()

    @property
    def frame_size(self) -> tuple[int, int]:
        """Width and height of the pictures of the disc."""
        return self.video_format.size

    @property
    def resumes(self) -> bool:
        """Whether a button of a menu goes back to the movie left for the menus."""
        return any(
            button.jump is not None and button.jump.kind is DestinationKind.RESUME
            for menu in self.menus
            for button in menu.buttons
        )

    def rate_of(self, title: TitlePlan) -> FrameRate:
        """The rate of the pictures of ``title`` on the disc: the disc's, or its own
        (``TitlePlan.video_rate``, a copy beyond the standard).
        """
        return title.video_rate or self.frame_rate

    def menu_title_number(self, menu_number: int) -> int:
        """*BD title* number of menu ``menu_number``: the movies first, then the menus."""
        return len(self.titles) + menu_number


class PlanError(ValueError):
    """The project cannot be compiled; ``issues`` details the blocking errors."""

    def __init__(self, issues: Sequence[Issue]) -> None:
        self.issues = tuple(issues)
        shown = join_list(issue.message for issue in self.issues[:3])
        others = len(self.issues) - 3
        more = (
            trn(" (+ {count} autre)", " (+ {count} autres)", others).format(count=others)
            if others > 0
            else ""
        )
        super().__init__(
            tr("Le projet ne peut pas être compilé : {shown}{more}").format(shown=shown, more=more)
        )


# --------------------------------------------------------------------------- #
# Serialization (debugging, tests, plan export)
# --------------------------------------------------------------------------- #
def plan_to_json(plan: DiscPlan) -> str:
    return json.dumps(to_jsonable(plan), indent=2, ensure_ascii=False)


def plan_from_json(text: str) -> DiscPlan:
    plan = from_jsonable(DiscPlan, json.loads(text))
    assert isinstance(plan, DiscPlan)
    return plan


# --------------------------------------------------------------------------- #
# Compilation
# --------------------------------------------------------------------------- #
#: Issues of ``validate_project`` that the compilation treats as *errors* (same code).
_PROMOTED_CODES = frozenset(
    {"project.no_title", "title.no_source", "title.slideshow_empty", "menu.no_buttons"}
)
_LABEL_FALLBACK = "BDSTYLER"


def normalize_volume_label(text: str, fallback: str = _LABEL_FALLBACK) -> str:
    """Safe volume name for UDF: A–Z, 0–9 and ``_`` only, 32 characters at most."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Z0-9_]+", "_", ascii_text.upper()).strip("_")[:32].rstrip("_")
    return cleaned or fallback


def compile_project(project: Project, *, slots: bool = False) -> DiscPlan:
    """Translates ``project`` into a :class:`DiscPlan`; raises :class:`PlanError` if impossible.

    No file is read or written: the images are only *named* (see
    ``gui.menu_raster.render_menu_assets``, which produces them) and the sources only *cited*.

    With ``slots``, a title still without its video (a slot of a template) is planned all the
    same, from a source named after it that does not exist: for the simulation of the disc
    (``core/playback.py``), which reads no video, never for writing one.
    """
    issues = validate_project(project)
    blocking = [i for i in issues if i.severity is Severity.ERROR]
    blocking += _blocking_issues(project, slots=slots)
    if blocking:
        raise PlanError(blocking)
    warnings = [
        i for i in issues if i.severity is Severity.WARNING and i.code not in _PROMOTED_CODES
    ]

    films = {title.id: number for number, title in enumerate(project.titles, 1)}
    main = project.main_menu()
    ordered = ([main] if main is not None else []) + [
        menu for menu in project.menus if main is None or menu.id != main.id
    ]
    menu_numbers = {menu.id: number for number, menu in enumerate(ordered, 1)}
    numbering = _Numbering(
        films=films,
        menus=menu_numbers,
        offsets={title.id: _chapter_offset(title) for title in project.titles},
        main_id=main.id if main is not None else None,
    )

    video_format = project.disc.video_format
    avchd = project.disc.disc_type.avchd  # a DVD: AVCHD's sounds and rates
    title_plans: list[TitlePlan] = []
    voiced: dict[int, tuple[str, tuple[_Burned, ...]]] = {}
    subtitled: dict[int, tuple[str, tuple[_Burned, ...]]] = {}
    for title in project.titles:
        show = title.slideshow
        source = title.source_path
        if source is None:
            # a slot, planned for the simulation (``slots``) and never read, or a slideshow,
            # whose video the writer makes and puts here
            source = Path(f"{title.id}.mkv" if show is None else f"{title.id}.mov")
        if show is None:
            audio, audio_notes = _audio_plans(
                title,
                project.disc.ac3_bit_rate.bits_per_second,
                project.disc.normalize_loudness,
                avchd,
            )
        else:  # the music of the show, or its silence: a sound of which nothing is analyzed
            decision = audio_decision(
                None,
                "und",
                None,
                AudioMode.AUTO,
                project.disc.ac3_bit_rate.bits_per_second,
                project.disc.normalize_loudness,
                avchd,
            )
            audio, audio_notes = (decision.plan,), [_slideshow_note(title)]
        voiced[films[title.id]] = (title.name, _sound_tracks(title, audio))
        subtitles, default_subtitle, subtitle_notes, kept = _subtitle_plans(
            title, films[title.id], video_format.size
        )
        subtitled[films[title.id]] = (title.name, kept)
        end, end_notes = _follow_up(
            numbering,
            title.end_action,
            tr("Fin du titre « {name} »").format(name=title.name),
            title.id,
        )
        warnings += audio_notes + subtitle_notes + end_notes
        if show is not None:  # a video made for the disc: nothing of a source to adapt
            title_plans.append(
                TitlePlan(
                    number=films[title.id],
                    source_id=title.id,
                    name=title.name,
                    source=source,
                    chapters=_chapter_times(title),
                    audio=audio,
                    end=end,
                    subtitles=subtitles,
                    default_subtitle=default_subtitle,
                    duration_s=show.duration_ms / 1000 if show.duration_ms > 0 else None,
                    slideshow=_slideshow_plan(show),
                )
            )
            continue
        copy, copy_notes = _video_copy(title, project.disc.frame_rate, video_format, avchd)
        # what encodes the title if its copy is refused when the clip is examined: the encoding
        # that it would have had without the copy (the writer ignores these while it copies)
        fields = field_coding_for(title, project.disc.frame_rate, video_format)
        built = fields_built(title, project.disc.frame_rate, video_format)
        deinterlaced = deinterlace_for(title) and fields is None
        video = title.media.video if title.media is not None else None
        # a copied video is never converted (the copy check refuses another rate than the disc's)
        resampling = None if copy else conversion_of(video, project.disc.frame_rate)
        warnings += (
            _title_notes(
                title,
                project.disc.frame_rate,
                video_format,
                deinterlaced,
                fields,
                resampling,
                built,
                copy,
                avchd,
            )
            + copy_notes
        )
        title_plans.append(
            TitlePlan(
                number=films[title.id],
                source_id=title.id,
                name=title.name,
                source=source,
                chapters=_chapter_times(title),
                audio=audio,
                end=end,
                subtitles=subtitles,
                default_subtitle=default_subtitle,
                duration_s=_duration_s(title),
                copy_video=copy,
                copy_unchecked=copy and title.copy_unchecked,
                copy_bps=_copy_bps(title, avchd) if copy else None,
                video_rate=_own_rate(title, copy, video_format),
                declared_progressive=(
                    copy
                    and title.copy_unchecked
                    and video is not None
                    and forced_interlaced_rule(video, video_format) is not None
                ),
                deinterlace=deinterlaced,
                field_coding=fields,
                fields_built=built,
                frame_pick=1 if copy or built else frame_pick(video, project.disc.frame_rate),
            )
        )

    menu_plans: list[MenuPlan] = []
    for menu in ordered:
        plan, notes = _menu_plan(
            menu,
            menu_numbers[menu.id],
            numbering,
            voiced,
            subtitled,
            ending=project.end_of_menu(menu),
            avchd=avchd,
        )
        menu_plans.append(plan)
        warnings += notes
    warnings += _end_notes(menu_plans)
    warnings += _music_notes(menu_plans)
    warnings += _video_notes(menu_plans)
    warnings += _resume_notes(menu_plans)
    for index, title in enumerate(project.titles):
        popup, notes = _popup_plan(title, title_plans[index], numbering, voiced, subtitled)
        title_plans[index] = replace(title_plans[index], popup=popup)
        if popup is not None and title_plans[index].copy_video:
            notes += _popup_size_notes(title, popup)
        warnings += notes
    warnings += _popup_notes(title_plans)
    warnings += _language_notes(project.titles, title_plans, menu_plans)

    first_play, first_notes = _follow_up(numbering, project.first_play, tr("Lancement du disque"))
    warnings += first_notes
    label = normalize_volume_label(project.disc.volume_label)
    if label != project.disc.volume_label:
        warnings.append(
            Issue(
                Severity.WARNING,
                "disc.label_normalized",
                tr(
                    "Nom de volume « {volume_label} » remplacé par « {label} » (A–Z, 0–9 et "
                    "_, 32 caractères au plus)."
                ).format(volume_label=project.disc.volume_label, label=label),
            )
        )
    if (declared := disc_note(project.disc.frame_rate, video_format)) is not None:
        warnings.append(Issue(Severity.WARNING, *declared))
    if (experimental := format_note(video_format)) is not None:
        warnings.append(Issue(Severity.WARNING, *experimental))
    if (on_dvd := avchd_note(project.disc.disc_type)) is not None:
        warnings.append(Issue(Severity.WARNING, *on_dvd))
    if (boxed := box_note(project.disc.subtitle_box, title_plans)) is not None:
        warnings.append(Issue(Severity.WARNING, *boxed))
    return DiscPlan(
        name=project.name,
        volume_label=label,
        frame_rate=project.disc.frame_rate,
        first_play=first_play,
        top_menu=Destination.to_menu(menu_numbers[main.id]) if main is not None else None,
        titles=tuple(title_plans),
        menus=tuple(menu_plans),
        warnings=tuple(warnings),
        disc_type=project.disc.disc_type,
        video_quality=project.disc.video_quality,
        video_format=video_format,
        normalize_loudness=project.disc.normalize_loudness,
        sequences=tuple(numbering.sequences),
    )


def _blocking_issues(project: Project, *, slots: bool = False) -> list[Issue]:
    """What ``validate_project`` tolerates in a draft but cannot be burned; with ``slots``, a
    title without its video is tolerated (see :func:`compile_project`).
    """
    found: list[Issue] = []
    if not project.titles:
        found.append(
            Issue(
                Severity.ERROR,
                "project.no_title",
                tr("Le projet ne contient aucun titre à graver."),
            )
        )
    for title in project.titles:
        if title.slideshow is not None and not title.slideshow.slides and not slots:
            found.append(
                Issue(
                    Severity.ERROR,
                    "title.slideshow_empty",
                    tr(
                        "« {name} » : le diaporama n'a aucune photo. Ajoutez-en ou retirez ce "
                        "titre."
                    ).format(name=title.name),
                    title_id=title.id,
                )
            )
        if title.source_path is None and title.slideshow is None and not slots:
            found.append(
                Issue(
                    Severity.ERROR,
                    "title.no_source",
                    tr(
                        "« {name} » n'a pas encore de vidéo : choisissez-en une ou retirez ce "
                        "titre."
                    ).format(name=title.name),
                    title_id=title.id,
                )
            )
        if (
            not slots
            and title.source_path is not None
            and title.copy_unchecked
            and title.encoding is EncodingMode.REMUX
        ):
            # the user forced the copy of this video and the disc cannot take it as it is
            # (another codec, size, scan type or rate, a deinterlacing asked for, no analysis)
            refusals = copy_refusals(
                title,
                project.disc.frame_rate,
                project.disc.video_format,
                avchd=project.disc.disc_type.avchd,
            )
            if refusals:
                found.append(
                    Issue(
                        Severity.ERROR,
                        "title.copy_forced_refused",
                        forced_copy_impossible(title.name, refusals),
                        title_id=title.id,
                    )
                )
        if title.media is not None:  # analyzed: the chosen tracks can be checked
            known = {stream.index for stream in title.media.audio}
            found.extend(
                Issue(
                    Severity.ERROR,
                    "title.audio_stream_missing",
                    tr(
                        "« {name} » : le flux {stream_index} n'est pas une piste audio du "
                        "fichier analysé."
                    ).format(name=title.name, stream_index=track.stream_index),
                    title_id=title.id,
                )
                for track in title.audio_tracks
                if track.enabled and track.stream_index not in known
            )
        found.extend(
            Issue(
                Severity.ERROR,
                "title.subtitle_file_missing",
                tr("« {name} » : le fichier de sous-titres « {path} » est introuvable.").format(
                    name=title.name, path=track.path
                ),
                title_id=title.id,
            )
            for track in title.subtitle_tracks
            if track.enabled and track.path is not None and not track.path.is_file()
        )
    for menu in project.menus:
        music = menu.music
        if music is not None and not slots and not music.path.is_file():
            found.append(
                Issue(
                    Severity.ERROR,
                    "menu.music_file_missing",
                    tr(
                        "Menu « {name} » : le fichier de musique « {path} » est introuvable."
                    ).format(name=menu.name, path=music.path),
                    menu_id=menu.id,
                )
            )
        video = menu.background.video
        if video is not None and not slots and not video.is_file():
            found.append(
                Issue(
                    Severity.ERROR,
                    "menu.video_file_missing",
                    tr(
                        "Menu « {name} » : le fichier de la vidéo de fond « {path} » est "
                        "introuvable."
                    ).format(name=menu.name, path=video),
                    menu_id=menu.id,
                )
            )
        if not any(button.visible for button in menu.buttons()):
            found.append(
                Issue(
                    Severity.ERROR,
                    "menu.no_buttons",
                    tr(
                        "Le menu « {name} » n'a aucun bouton visible : un menu de disque en "
                        "exige un."
                    ).format(name=menu.name),
                    menu_id=menu.id,
                )
            )
    return found


@dataclass(frozen=True, slots=True)
class _Numbering:
    """Mapping from project identifiers to plan numbers."""

    films: dict[str, int]
    menus: dict[str, int]
    offsets: dict[str, int]  # chapter number offset, per title
    main_id: str | None
    #: The sequences of movies of the buttons planned so far (``DiscPlan.sequences``).
    sequences: list[tuple[int, ...]] = field(default_factory=list)

    def in_turn(self, action: Action) -> tuple[int, ...]:
        """The movies that ``action`` plays one after the other; none for another action."""
        if action.kind is not ActionKind.PLAY_TITLES:
            return ()
        return tuple(self.films[title_id] for title_id in action.title_ids)

    def sequence(self, movies: tuple[int, ...]) -> int | None:
        """The number (from 1) of the sequence of ``movies``, added if it is new; ``None`` for
        fewer than two, which a jump plays alone, as it is.
        """
        if len(movies) < 2:
            return None
        if movies not in self.sequences:
            self.sequences.append(movies)
        return self.sequences.index(movies) + 1

    def destination(self, action: Action) -> Destination | None:
        """Destination of a jump action; ``None`` for the others (settings, "nothing")."""
        title_id = action.title_id
        if title_id is not None and title_id in self.films:
            if action.kind is ActionKind.JUMP_TITLE:
                return Destination.to_title(self.films[title_id])
            if action.kind is ActionKind.PLAY_CHAPTER:
                chapter = action.chapter_number + self.offsets[title_id]
                return Destination.to_chapter(self.films[title_id], chapter)
        if action.kind is ActionKind.JUMP_MENU:
            target = action.menu_id or self.main_id
            if target is not None and target in self.menus:
                return Destination.to_menu(self.menus[target])
        if action.kind is ActionKind.RESUME:  # a button of a menu: see validate_project
            return RESUME
        return None


def _chapter_times(title: Title) -> tuple[float, ...]:
    """Chapter starts in seconds; a chapter at 0 s is always present. Those of a slideshow are
    where its photos start, whatever the list of chapters holds.
    """
    if title.slideshow is not None:
        starts = title.slideshow.starts_ms()
    else:
        starts = [chapter.time_ms for chapter in title.chapters]
    return tuple(sorted({0.0, *(start / 1000 for start in starts)}))


def _chapter_offset(title: Title) -> int:
    """1 if the chapter at 0 s had to be added before the user's ones, else 0."""
    if title.slideshow is not None:
        return 0  # its first photo starts the video
    times = sorted(chapter.time_ms for chapter in title.chapters)
    return 1 if times and times[0] > 0 else 0


def _slideshow_note(title: Title) -> Issue:
    message = tr(
        "« {name} » : le diaporama de photos est une fonction expérimentale, jamais essayée sur "
        "une platine."
    ).format(name=title.name)
    return Issue(Severity.WARNING, "title.slideshow_experimental", message, title_id=title.id)


def _slideshow_plan(show: Slideshow) -> SlideshowPlan:
    """The slideshow with the instants of its photos, as the writer makes it."""
    return SlideshowPlan(
        slides=tuple(
            SlidePlan(path=slide.path, start_ms=start)
            for slide, start in zip(show.slides, show.starts_ms(), strict=True)
        ),
        fade_ms=show.fade_ms,
        duration_ms=show.duration_ms,
        fit=show.fit,
        music=show.music,
    )


def _follow_up(
    numbering: _Numbering, action: Action, where: str, title_id: str | None = None
) -> tuple[Destination, list[Issue]]:
    """Destination at the end of a title or at startup; a setting alone makes no sense here."""
    destination = numbering.destination(action)
    if destination is not None:
        return destination, []
    if action.kind in (ActionKind.SET_AUDIO, ActionKind.SET_SUBTITLE):
        note = Issue(
            Severity.WARNING,
            "action.setting_ignored",
            tr(
                "{where} : un réglage audio/sous-titres seul est ignoré (aucune destination)."
            ).format(where=where),
            title_id=title_id,
        )
        return STOP, [note]
    return STOP, []


def deinterlace_for(title: Title) -> bool:
    """Whether the encoding of ``title`` deinterlaces its video: ``ON``, always; ``OFF``, never;
    ``AUTO``, when the analysis says the video is interlaced (a title that is not analysed is
    not: nothing says that it is). ``FIELDS`` is the same as ``AUTO`` here, what the plan falls
    back on when the fields cannot be kept (the plan then cancels it for the title that keeps
    them: :func:`~bdstyler.bdmv.field_coding.field_coding_for`).

    A copy goes through no filter: ``ON`` makes :func:`copy_refusals` refuse the copy, and a
    copied interlaced video (``AUTO`` or ``OFF``) is the one that keeps its fields as they are. What
    this says of a copied title is what its encoding does if the examination of the clip refuses
    the copy (:attr:`TitlePlan.deinterlace`).
    """
    if title.deinterlace in (Deinterlace.OFF, Deinterlace.ON):
        return title.deinterlace is Deinterlace.ON
    video = title.media.video if title.media is not None else None
    return video is not None and video.scan_type is ScanType.INTERLACED


def _title_notes(
    title: Title,
    disc_rate: FrameRate,
    video_format: VideoFormat,
    deinterlaced: bool,
    fields: FieldOrder | None,
    resampling: Conversion | None,
    built: bool,
    copied: bool,
    avchd: bool = False,
) -> list[Issue]:
    """The notes about how the video of ``title`` is handled: its rate (``resampling``), its
    fields (``fields``: kept from the source or ``built`` from its pictures), its deinterlacing
    and its encoding. A video that is ``copied`` is not encoded, nor deinterlaced, nor coded again
    with fields: nothing is said of what it would have been (the note of its copy says that the
    fields of the source are kept).
    """
    notes: list[Issue] = []

    def note(code: str, message: str) -> None:
        text = tr("« {title} » : {message}").format(title=title.name, message=message)
        notes.append(Issue(Severity.WARNING, code, text, title_id=title.id))

    video = title.media.video if title.media is not None else None
    interlaced = video is not None and video.scan_type is ScanType.INTERLACED
    # the fields built from the pictures of a title are told in the note about its rate (it is
    # the one thing that is done to them); a title that could have them says so there
    possible = not field_coding_problems(title, disc_rate, video_format)
    if (resampled := resample_note(resampling, fields=built, fields_possible=possible)) is not None:
        note(*resampled)
    if copied:
        return notes
    if fields is not None:
        if not built:
            note(
                "title.fields_native",
                tr(
                    "1080i natif, les trames de la source sont gardées ({first} en premier) : "
                    "expérimental, essayé en partie sur une seule platine."
                ).format(first=first_field_name(fields)),
            )
    elif title.deinterlace is Deinterlace.FIELDS:  # asked for, and the video says no
        reasons = join_list(field_coding_problems(title, disc_rate, video_format))
        note(
            "title.fields_unavailable",
            tr(
                "1080i natif impossible ({reasons}) : la vidéo est traitée comme en mode "
                "automatique."
            ).format(reasons=reasons),
        )
    if deinterlaced and interlaced:
        note("title.deinterlaced", tr("source entrelacée, désentrelacée à l'encodage (bwdif)."))
    elif deinterlaced:  # asked for a source that is not announced as interlaced (or not analysed)
        note(
            "title.deinterlaced",
            tr(
                "désentrelacement forcé : la source n'est pas annoncée entrelacée (légère perte "
                "de netteté verticale)."
            ),
        )
    elif interlaced and fields is None:
        note(
            "title.interlaced_source",
            tr("source entrelacée, encodée sans désentrelacement (effet de peigne possible)."),
        )
    if (
        video is not None
        and title.encoding is EncodingMode.AUTO
        # a 720 disc has a copy to hint at only for a video that the copy would take
        and (
            (video_format is VideoFormat.HD_1080 and not avchd)
            or not copy_refusals(title, disc_rate, video_format, avchd=avchd)
        )
        and check_video(video).verdict is Verdict.KEEP
    ):
        note(
            "title.video_reencoded",
            tr(
                "vidéo conforme, mais ré-encodée : sa copie telle quelle est une option "
                "expérimentale du titre."
            ),
        )
    return notes


#: An average rate estimated from the size of the file, above which a DVD does not copy it: the
#: margin covers the container, which the estimate counts.
_AVCHD_ESTIMATE_BPS = AVCHD_VIDEO_BPS * 11 // 10
#: What a sound of unknown rate is taken to weigh in the file, on a DVD (:func:`_copy_bps`): a
#: lossless one, a few Mbit/s.
_UNKNOWN_LOSSLESS_BPS, _UNKNOWN_LOSSY_BPS = 4_000_000, 500_000


def avchd_rate_problem(title: Title) -> str | None:
    """Why a DVD does not take the video of ``title`` as it is for its average rate: above the
    AVCHD peak of 16 Mbit/s as the analysis measures it or, when the file says no rate, above
    17.6 Mbit/s as estimated from its size, less its sounds (:func:`_copy_bps`); ``None``
    otherwise, or if neither is known.
    """
    video = title.media.video if title.media is not None else None
    if video is None:
        return None
    if video.bit_rate:
        if video.bit_rate <= AVCHD_VIDEO_BPS:
            return None
        return tr("débit {rate:.1f} Mb/s (16 Mb/s au plus sur un disque AVCHD)").format(
            rate=video.bit_rate / 1_000_000
        )
    estimate = _copy_bps(title, avchd=True)
    if estimate is None or estimate <= _AVCHD_ESTIMATE_BPS:
        return None
    return tr(
        "débit estimé à {rate:.1f} Mb/s d'après la taille du fichier (16 Mb/s au plus sur un "
        "disque AVCHD)"
    ).format(rate=estimate / 1_000_000)


def copy_refusals(
    title: Title,
    disc_rate: FrameRate | None,
    video_format: VideoFormat = VideoFormat.HD_1080,
    forced: bool | None = None,
    avchd: bool = False,
) -> list[str]:
    """Why the video of ``title`` cannot be copied as it is, whatever its encoding says: what the
    analysis finds against a copy onto a disc at ``disc_rate`` (``None``: left out) of
    ``video_format`` (:func:`~bdstyler.bdmv.compliance.check_copy`: the formats of the table of
    :mod:`bdstyler.bdmv.copy_rules`), and an explicit deinterlacing or 1080i coding, which a copy
    cannot do. Empty: nothing stands in the way, as far as the analysis sees. The plan and the
    report of the analysis tell the same story through this. ``forced``: whether the copy is
    judged as one that the user forces (what the disc declares is all that counts); by default,
    as the title says it is.

    ``Deinterlace.FIELDS`` is no objection for an interlaced video: a copy keeps its fields as
    they are, which is the native 1080i that the choice asks for. It is one for a progressive
    video, whose fields only an encoding can make (:func:`~bdstyler.bdmv.field_coding.
    fields_built`), and for a title that is not analysed.

    A video that is the format of another disc than the project's (a 1280×720 video at 50
    pictures a second wants a 720p disc at 50, which is not the 1080 disc that a new project
    has) is told which disc takes it, last: it is what the user has to change. So is a forced
    video beyond the standard on a 720 disc, which a 1080 disc takes.

    ``avchd`` (a DVD): the average rate of the video is at most the AVCHD peak of 16 Mbit/s,
    unless the copy is forced, as for every limit of the stream that forcing skips. A DVD takes
    no video at 50 or 59.94 pictures a second.
    """
    media = title.media
    video = media.video if media is not None else None
    if forced is None:
        # the forced copy is a choice of the copy: a title that is encoded has none to force
        forced = title.copy_unchecked and title.encoding is EncodingMode.REMUX
    reasons: list[str]
    if media is None:
        reasons = [tr("titre non analysé")]
    elif video is None:
        reasons = [tr("aucune piste vidéo")]
    else:
        reasons = list(check_copy(video, disc_rate, video_format, forced, avchd))
        if avchd and not forced and (over := avchd_rate_problem(title)):
            reasons.append(over)
    if title.deinterlace is Deinterlace.ON:  # asked for, and a copy goes through no filter
        reasons.append(tr("désentrelacement demandé"))
    elif title.deinterlace is Deinterlace.FIELDS and (
        video is None or video.disc_scan is not ScanType.INTERLACED
    ):  # asked for, and only an encoding makes the fields of a video that has none
        reasons.append(tr("1080i natif demandé"))
    if reasons and video is not None:
        reasons.extend(_other_disc(video, disc_rate, video_format, forced, avchd))
    return reasons


def _other_disc(
    video: VideoStreamInfo,
    disc_rate: FrameRate | None,
    video_format: VideoFormat,
    forced: bool,
    avchd: bool = False,
) -> list[str]:
    """What to say to a user whose video is the format of a disc that is not the project's: which
    disc takes it, as its settings say it (nothing: no disc takes it, or this one does).
    Progressive pictures at 25 or 29.97, which only a forced copy takes, are told of the 1080 disc
    at their rate, whether or not the copy is forced now, when the analysis finds nothing else
    against it. A video at 50 or 59.94 whose copy is ``forced`` is told of the 1080 disc that
    takes it, whatever its rate: on a DVD (``avchd``), which takes none, that is a Blu-ray disc.
    """
    text = tr("il faut un disque {disc}, à régler dans la fenêtre de compilation")
    rule = rule_on_some_disc(video)
    if rule is None:
        other = VideoFormat.HD_1080
        declared = forced_interlaced_rule(video, other)
        if declared is not None and not check_copy(video, None, other, True):
            if video_format is other and (disc_rate is None or declared.rate == disc_rate):
                return []
            return [text.format(disc=describe_disc(declared))]
        if forced and not check_copy(video, None, other, True):
            if avchd:  # a DVD takes no video at 50 or 59.94: a Blu-ray disc does
                return [text.format(disc="Blu-ray 1080p")]
            if video_format is not other:
                return [text.format(disc="1080p")]
        return []
    if rule.video_format is video_format and (disc_rate is None or rule.rate == disc_rate):
        return []
    return [text.format(disc=describe_disc(rule))]


def _video_copy(
    title: Title, disc_rate: FrameRate, video_format: VideoFormat, avchd: bool = False
) -> tuple[bool, list[Issue]]:
    """Whether the video of ``title`` is copied as is (asked, and possible as far as the analysis
    sees), and what the user must know about it.
    """
    if title.encoding is not EncodingMode.REMUX or title.source_path is None:
        return False, []
    reasons = copy_refusals(title, disc_rate, video_format, avchd=avchd)
    if reasons:
        message = tr(
            "« {title} » : copie de la vidéo impossible ({reasons}), elle sera ré-encodée."
        )
        text = message.format(title=title.name, reasons=join_list(reasons))
        refused = [Issue(Severity.WARNING, "title.copy_refused", text, title_id=title.id)]
        # what stands in the way is what a forced copy lets be: say where to force it (a title
        # whose copy is forced does not come here, but for the simulation of a disc, which plans
        # every title: a compilation stops before, :func:`_blocking_issues`). Not on a DVD above
        # its rate: a player would hardly read that disc
        video = title.media.video if title.media is not None else None
        if (
            not title.copy_unchecked
            and _forcing_would_keep(title, disc_rate, video_format, avchd)
            and not (avchd and avchd_rate_problem(title))
            and (hint := forced_copy_hint(title.name)) is not None
        ):
            refused.append(Issue(Severity.WARNING, "title.copy_forceable", hint, title_id=title.id))
        if video is not None:
            refused += _reanalysis_issues(title, video)
        return False, refused
    video = title.media.video if title.media is not None else None
    assert video is not None  # an analysis that finds nothing against the copy has the video
    if title.copy_unchecked:
        issues = [_forced_copy_issue(title, video, video_format, avchd)]
        # beyond the standard: at 50 or 59.94, or progressive pictures at 25 or 29.97 (which an
        # analysis that did not read the header does not tell from PsF: then both are said)
        beyond = off_standard_rule(video, video_format) or forced_interlaced_rule(
            video, video_format
        )
        if beyond is not None and not video.field_coding_unread:
            issues.append(_off_standard_issue(title, beyond))
        return True, issues + _reanalysis_issues(title, video, beyond)
    if video.scan_type is ScanType.INTERLACED:
        message = tr(
            "« {title} » : vidéo copiée sans ré-encodage ({format}) — expérimental, à vérifier sur "
            "une platine. Les trames de la source sont gardées et ses chapitres iront sur les "
            "images clés les plus proches ; si l'examen de la copie la refuse, elle sera "
            "ré-encodée comme le désentrelacement du titre le demande."
        )
    else:
        message = tr(
            "« {title} » : vidéo copiée sans ré-encodage ({format}) — expérimental, à vérifier sur "
            "une platine. Ses chapitres iront sur les images clés les plus proches ; si l'examen "
            "de la copie la refuse, elle sera ré-encodée."
        )
    text = message.format(title=title.name, format=describe_copy(video, video_format))
    return True, [Issue(Severity.WARNING, "title.video_copied", text, title_id=title.id)]


#: Whether the application has the box « Forcer la copie (à vos risques) » of the title panel, to
#: which the plan and the writer send the user (the desktop interface has it, the Android
#: application has not: :func:`without_forced_copy_box`; the command line keeps the hint, its
#: projects being made in the interface).
_BOX_OFFERED: ContextVar[bool] = ContextVar("bdstyler_forced_copy_box", default=True)


@contextmanager
def without_forced_copy_box() -> Iterator[None]:
    """Within, the plan and the writer do not send the user to the box that forces a copy: the
    application that runs them has none (the Android application, whose editor sets the
    encoding of a title and nothing more). What a compilation says is otherwise the same. The
    command line does not use it: the projects that it compiles are made in the interface, and
    the hint tells where the box is there.
    """
    token = _BOX_OFFERED.set(False)
    try:
        yield
    finally:
        _BOX_OFFERED.reset(token)


def forced_copy_hint(name: str) -> str | None:
    """How to keep a copy that the checks of a copy refuse: the box of the title panel; ``None``
    where the application has none (:func:`without_forced_copy_box`): there is nothing to say.
    """
    if not _BOX_OFFERED.get():
        return None
    return tr(
        "« {name} » : pour garder la copie malgré tout, cochez « {box} » dans le panneau du titre."
    ).format(name=name, box=tr("Forcer la copie (à vos risques)"))


def forced_copy_impossible(name: str, reasons: Sequence[str]) -> str:
    """What stops a compilation when the copy that the user forced cannot go onto the disc: why,
    and what to do — to encode the video all the same is not for BDStyler to decide, it takes
    hours and is the very thing that the user asked not to have. The plan says it before anything
    is made (:func:`_blocking_issues`), the writer when the clip is examined.
    """
    return tr(
        "« {name} » : la copie forcée de la vidéo est impossible ({problems}). Décochez « {box} » "
        "pour que la vidéo soit ré-encodée, ou corrigez ce qui l'en empêche."
    ).format(name=name, problems=join_list(reasons), box=tr("Forcer la copie (à vos risques)"))


def _forced_copy_issue(
    title: Title, video: VideoStreamInfo, video_format: VideoFormat, avchd: bool = False
) -> Issue:
    """What the user must know of a copy that they forced: which checks it skips (those that the
    analysis would have made are named), and that the copy goes through or stops the compilation,
    never to an encoding the user did not want (:meth:`BdmvkitWriter._build_disc`). A copy beyond
    the standard keeps the check of its level, which the message does not say is skipped.
    """
    if off_standard_rule(video, video_format) is None:
        message = tr(
            "« {title} » : copie forcée de la vidéo, sans ré-encodage ({format}) — expérimental, à "
            "vos risques : les contrôles du niveau, des images de référence, du HRD, des tranches "
            "et des images clés sont ignorés, une platine peut la refuser. Ses chapitres iront sur "
            "les images clés les plus proches ; deux chapitres sur la même image clé arrêteront la "
            "compilation."
        )
    else:
        message = tr(
            "« {title} » : copie forcée de la vidéo, sans ré-encodage ({format}) — expérimental, à "
            "vos risques : les contrôles des images de référence, du HRD, des tranches et des "
            "images clés sont ignorés, une platine peut la refuser. Ses chapitres iront sur les "
            "images clés les plus proches ; deux chapitres sur la même image clé arrêteront la "
            "compilation."
        )
    text = message.format(title=title.name, format=describe_copy(video, video_format))
    # what the analysis cannot see (it reads no picture): the compilation does it, or refuses
    text += " " + tr(
        "Si la vidéo commence par une image I qui n'est pas une image IDR, cette image devient "
        "une image IDR sans ré-encodage (les images qui la précèdent à l'écran sont retirées) ; "
        "si c'est impossible, la compilation s'arrête."
    )
    if video.scan_type is ScanType.INTERLACED:
        text += " " + tr("Les trames de la source sont gardées.")
    ignored = skipped_by_forcing(video, video_format, avchd)
    if avchd and (over := avchd_rate_problem(title)):  # forced all the same: said first of all
        ignored = (over, *ignored)
    if ignored:
        text += " " + tr("Contrôles de l'analyse ignorés : {reasons}.").format(
            reasons=join_list(ignored)
        )
    return Issue(Severity.WARNING, "title.video_copied", text, title_id=title.id)


def _off_standard_issue(title: Title, rule: CopyRule) -> Issue:
    """That a forced copy takes the disc beyond the standard (``rule``: one of
    :data:`~bdstyler.bdmv.copy_rules.OFF_STANDARD_RULES`, or the row of
    :func:`~bdstyler.bdmv.copy_rules.forced_interlaced_rule` for progressive pictures at 25 or
    29.97): said on its own, for it is not a check that is skipped but a format that no disc has.
    """
    text = tr(
        "« {title} » : hors de la norme Blu-ray, qui n'a pas de 1080p à {rate} i/s. Les fichiers "
        "de ce titre le déclarent quand même ; les menus et les autres titres gardent le format "
        "et la cadence du disque. Des platines peuvent refuser de le lire : expérimental, jamais "
        "essayé sur une platine."
    ).format(title=title.name, rate=rule.rate.label)
    return Issue(Severity.WARNING, "title.video_off_standard", text, title_id=title.id)


def _forcing_would_keep(
    title: Title, disc_rate: FrameRate, video_format: VideoFormat, avchd: bool
) -> bool:
    """Whether forcing the copy of ``title`` would keep it: on the disc of the project, or, for
    progressive pictures at 25 or 29.97, on a 1080 disc at their rate, which the refusal names
    (:func:`_other_disc`).
    """
    if not copy_refusals(title, disc_rate, video_format, forced=True, avchd=avchd):
        return True
    video = title.media.video if title.media is not None else None
    hd = VideoFormat.HD_1080
    return (
        video is not None
        and forced_interlaced_rule(video, hd) is not None
        and not copy_refusals(title, None, hd, forced=True, avchd=avchd)
    )


def _reanalysis_issues(
    title: Title, video: VideoStreamInfo, forced: CopyRule | None = None
) -> list[Issue]:
    """That the header of the stream of ``video`` was not read although it may be coded as
    interlaced with progressive pictures (PsF): a new analysis tells. Such a stream is copied
    without forcing; a progressive one is forced (``forced``: the row that takes it beyond the
    standard), declared 1080p. The plan cannot tell them apart, so it says both.
    """
    if not video.field_coding_unread:
        return []
    if forced is None:
        message = tr(
            "« {title} » : l'analyse n'a pas lu le codage de ses images, analysez de nouveau le "
            "fichier. Si ses images progressives sont codées comme entrelacées (PsF), la vidéo se "
            "copie sur un disque à sa cadence sans rien forcer, si les autres contrôles d'une "
            "copie l'admettent."
        )
        text = message.format(title=title.name)
    else:
        message = tr(
            "« {title} » : l'analyse n'a pas lu le codage de ses images, analysez de nouveau le "
            "fichier. Si elles sont codées comme entrelacées (PsF), la vidéo est au format du "
            "disque (1080i à {rate} i/s) et la copie ne déclare rien hors de la norme. Si elles "
            "sont progressives, la copie sort de la norme Blu-ray, qui n'a pas de 1080p à {rate} "
            "i/s : les fichiers de ce titre le déclarent quand même et des platines peuvent "
            "refuser de le lire (expérimental, jamais essayé sur une platine)."
        )
        text = message.format(title=title.name, rate=forced.rate.label)
    return [Issue(Severity.WARNING, "title.video_reanalyze", text, title_id=title.id)]


def _own_rate(title: Title, copied: bool, video_format: VideoFormat) -> FrameRate | None:
    """The rate that the files of ``title`` declare where it is not the disc's: that of a forced
    copy beyond the standard (``TitlePlan.video_rate``); ``None``: the disc's.
    """
    video = title.media.video if title.media is not None else None
    if not (copied and title.copy_unchecked) or video is None:
        return None
    rule = off_standard_rule(video, video_format)
    return rule.rate if rule is not None else None


def _copy_bps(title: Title, avchd: bool = False) -> int | None:
    """Average rate of the video to copy: the analysis's, else what the size of the file leaves
    beside its sound (an audio stream of unknown rate counting for nothing: the estimate errs
    on the large side); ``None`` if neither is known. ``avchd`` (a DVD, where a lossless sound
    taken for video would refuse a copy, or fill the disc): a sound of unknown rate counts for
    its usual rate. The writer measures the copy before it encodes anything beside it.
    """
    media = title.media
    if media is None or media.video is None:
        return None
    if media.video.bit_rate:
        return media.video.bit_rate
    seconds = media.duration_ms / 1000
    if not media.size_bytes or seconds <= 0:
        return None
    sound = sum(audio.bit_rate or 0 for audio in media.audio)
    if avchd:
        sound += sum(
            _UNKNOWN_LOSSLESS_BPS if is_lossless(audio) else _UNKNOWN_LOSSY_BPS
            for audio in media.audio
            if not audio.bit_rate
        )
    return max(1, round(media.size_bytes * 8 / seconds) - sound)


def _audio_plans(
    title: Title, bit_rate: int | None, normalize: bool = False, avchd: bool = False
) -> tuple[tuple[AudioPlan, ...], list[Issue]]:
    """Audio tracks to burn: those the user checked, else the first one of the file; the ones
    that are converted to AC-3 at ``bit_rate`` (bit/s, ``None``: the encoder's own), the ones the
    user asked to keep as they are kept if the format allows it. With ``normalize`` (the loudness
    of the disc is set), what is encoded is normalized, so no AC-3 is copied unless it is kept.
    """
    media_audio: dict[int, AudioStreamInfo] = (
        {stream.index: stream for stream in title.media.audio} if title.media is not None else {}
    )
    notes: list[Issue] = []
    if title.media is None:
        notes.append(
            Issue(
                Severity.WARNING,
                "title.audio_not_analyzed",
                tr("« {name} » n'a pas été analysé : l'audio sera encodé en AC-3 stéréo.").format(
                    name=title.name
                ),
                title_id=title.id,
            )
        )
    selected = [track for track in title.audio_tracks if track.enabled]
    chosen: list[tuple[AudioStreamInfo | None, str, int | None, AudioMode]]
    if selected:
        chosen = [
            (
                media_audio.get(track.stream_index),
                track.language,
                track.stream_index,
                track.audio_mode,
            )
            for track in selected
        ]
    else:  # nothing checked: the first audio track of the file (or silence, if it has none)
        first = title.media.audio[0] if title.media is not None and title.media.audio else None
        chosen = [
            (
                first,
                first.language if first is not None else "und",
                first.index if first is not None else None,
                AudioMode.AUTO,
            )
        ]
    if len(chosen) > MAX_AUDIO_TRACKS:
        message = tr("plus de {max_audio_tracks} pistes audio : les suivantes sont ignorées.")
        message = message.format(max_audio_tracks=MAX_AUDIO_TRACKS)
        notes.append(
            Issue(
                Severity.WARNING,
                "title.audio_too_many",
                tr("« {title} » : {message}").format(title=title.name, message=message),
                title_id=title.id,
            )
        )
        del chosen[MAX_AUDIO_TRACKS:]
    plans = []
    for number, (stream, language, index, mode) in enumerate(chosen, 1):
        decision = audio_decision(stream, language, index, mode, bit_rate, normalize, avchd)
        plans.append(decision.plan)
        notes += audio_notes(
            title.id,
            title.name,
            number,
            stream,
            decision.plan,
            decision.reason,
            normalize=normalize,
            reencoded=decision.reencoded,
        )
    return tuple(plans), notes


@dataclass(frozen=True, slots=True)
class AudioDecision:
    """What becomes of a source audio track (:func:`audio_decision`), and, when its sound was to
    be kept and cannot be, why not (a sentence for the user; ``None``: nothing was refused);
    ``reencoded``: an AC-3 that would be copied is encoded again, to be normalized.
    """

    plan: AudioPlan
    reason: str | None = None
    reencoded: bool = False


def audio_decision(
    stream: AudioStreamInfo | None,
    language: str,
    index: int | None,
    mode: AudioMode = AudioMode.AUTO,
    bit_rate: int | None = None,
    normalize: bool = False,
    avchd: bool = False,
) -> AudioDecision:
    """What becomes of a source audio stream: compliant AC-3 copied as is; with ``KEEP``
    (EXPERIMENTAL), a DTS or a TrueHD copied, another lossless sound written as LPCM when the
    format allows it (:func:`~bdstyler.bdmv.audio_chain.keep_choice`); the rest encoded to AC-3
    (5.1 for a source with 6 channels or more, stereo otherwise — unknown source included) at
    ``bit_rate`` (bit/s; ``None``: the encoder's own; a copy has none, but a TrueHD, whose core it
    is the rate of). Asked to keep a sound that is converted, the decision says why.

    With ``normalize`` (the loudness of the disc is set, :mod:`bdstyler.bdmv.loudness`) a sound
    that is encoded is normalized, which a copy cannot be: a compliant AC-3 that was copied is
    encoded again (``reencoded``) — unless the user keeps the original sound (``KEEP``), which is
    never touched.

    ``avchd`` (a DVD): AVCHD takes AC-3 and LPCM only, so a DTS asked to be kept is converted, a
    TrueHD is written as LPCM, and an LPCM track is written at 48 kHz at most — the limit of 6
    channels of the 192 kHz of a Blu-ray does not apply (:mod:`bdstyler.bdmv.avchd`).
    """
    reencoded = False
    if stream is not None and stream.codec == "ac3" and check_audio(stream).verdict is Verdict.KEEP:
        if not (normalize and mode is AudioMode.AUTO):
            return AudioDecision(
                AudioPlan(
                    codec="ac3",
                    channels=stream.channels,
                    language=language,
                    stream_index=index,
                    copy=True,
                )
            )
        reencoded = True  # a copy, but for the loudness: encoded below, like any AC-3 that is not
    reason = None
    if mode is AudioMode.KEEP and stream is not None:
        choice = keep_choice(stream, avchd)
        if isinstance(choice, LpcmChoice):
            rate = min(choice.rate, AVCHD_LPCM_RATE) if avchd else choice.rate
            return AudioDecision(
                AudioPlan(
                    codec="lpcm",
                    channels=choice.channels,
                    language=language,
                    stream_index=index,
                    sample_rate=rate,
                    bit_depth=choice.depth,
                )
            )
        if isinstance(choice, TrueHdChoice):  # never on a DVD (keep_choice)
            return AudioDecision(
                AudioPlan(
                    codec="truehd",
                    channels=choice.channels,
                    language=language,
                    stream_index=index,
                    copy=True,
                    bit_rate=bit_rate,  # of its core
                    sample_rate=choice.rate,
                    source_bps=stream.bit_rate,
                )
            )
        if isinstance(choice, DtsChoice) and not avchd:
            return AudioDecision(
                AudioPlan(
                    codec=choice.codec,
                    channels=choice.channels,
                    language=language,
                    stream_index=index,
                    copy=True,
                    sample_rate=choice.rate,
                    source_bps=stream.bit_rate,
                )
            )
        if isinstance(choice, DtsChoice):  # on a DVD
            reason = tr("un disque AVCHD ne porte pas de DTS")
        else:
            # a sound with no kept form (AAC, E-AC-3, an AC-3 the disc does not take): the
            # analysis says what is wrong with it
            reason = choice.reason if choice is not None else join_list(check_audio(stream).reasons)
    plan = AudioPlan(
        channels=_ac3_channels(stream), language=language, stream_index=index, bit_rate=bit_rate
    )
    return AudioDecision(plan, reason, reencoded)


def audio_plan_for(
    stream: AudioStreamInfo | None,
    language: str,
    index: int | None,
    bit_rate: int | None = None,
    mode: AudioMode = AudioMode.AUTO,
    normalize: bool = False,
    avchd: bool = False,
) -> AudioPlan:
    """What becomes of a source audio stream, as :func:`audio_decision` decides it."""
    return audio_decision(stream, language, index, mode, bit_rate, normalize, avchd).plan


def _ac3_channels(stream: AudioStreamInfo | None) -> int:
    """5.1 for a source with 6 channels or more, stereo otherwise (unknown source included)."""
    return _AC3_SURROUND if stream is not None and stream.channels >= _AC3_SURROUND else 2


def _duration_s(title: Title) -> float | None:
    """Video duration from the analysis, else the file's duration; ``None`` without analysis."""
    if title.media is None:
        return None
    video = title.media.video
    millis = (video.duration_ms if video is not None else None) or title.media.duration_ms
    return millis / 1000 if millis else None


def subtitle_source_for(
    track: SubtitleTrack, media: MediaInfo | None, frame: tuple[int, int] = _FRAME_1080
) -> SubtitleSource | None:
    """What a subtitle track becomes on the disc; ``None``: it cannot be burned (unsupported
    format, unknown track, PGS made for another picture size than the ``frame`` of the disc).
    A picture track of a DVD or a DVB recording is converted (``BITMAP``) whatever the size of
    the video: the converter puts it where the video picture lands.

    Rule shared by the plan and the interface (the "Disc" column of the "Title" panel).
    """
    if track.path is not None:
        return SubtitleSource.FILE if is_subtitle_file(track.path) else None
    stream = next(
        (
            s
            for s in (media.subtitles if media is not None else [])
            if s.index == track.stream_index
        ),
        None,
    )
    if stream is None:
        return None
    family = subtitle_format(stream.codec)
    if family is SubtitleFormat.TEXT:
        return SubtitleSource.TEXT
    if family is SubtitleFormat.BITMAP:
        return SubtitleSource.BITMAP
    video = media.video if media is not None else None
    if family is SubtitleFormat.PGS and (video is None or (video.width, video.height) == frame):
        return SubtitleSource.PGS
    return None


def subtitle_styled(track: SubtitleTrack, media: MediaInfo | None) -> bool:
    """Whether a subtitle track is a SubStation Alpha one, which has colors, fonts and positions
    of its own: an ``.ass`` or ``.ssa`` file, or a stream of the video whose codec is ``ass`` or
    ``ssa``. Rule shared by the plan and the interface, like :func:`subtitle_source_for`.
    """
    if track.path is not None:
        return is_styled_file(track.path)
    streams = media.subtitles if media is not None else []
    return any(s.index == track.stream_index and s.codec in _STYLED_TEXT for s in streams)


@dataclass(frozen=True, slots=True)
class _Burned:
    """A sound or subtitle track of the disc, as the warnings of the buttons compare them."""

    language: str  # as the project gives it, in its "bibliographic" form
    name: str  # the one the source gives it ("French (Canada)"); "" for a file or none given


#: For the warnings of the buttons: per movie of the disc (its number), its name and its sound
#: or subtitle tracks, in their order on the disc.
_PerMovie = Mapping[int, tuple[str, Sequence[_Burned]]]

#: Of those warnings, the ones about what the other movies do of a track chosen in the pop-up
#: menu of a movie: the disc keeps its number, as for a track chosen in a menu.
_KEPT_BY_NUMBER = frozenset(
    {
        "action.audio_track_missing",
        "action.audio_track_differs",
        "action.subtitle_track_missing",
        "action.subtitle_track_differs",
    }
)
#: Those of a track that the title started by the button does not have.
_NOT_IN_THE_TITLE = frozenset({"action.audio_out_of_range", "action.subtitle_out_of_range"})


def _sound_tracks(title: Title, plans: Sequence[AudioPlan]) -> tuple[_Burned, ...]:
    """What each sound track of the disc says of itself: its language, and the name the source
    gives it.
    """
    media = title.media.audio if title.media is not None else []
    names = {stream.index: stream.title.strip() for stream in media}
    return tuple(
        _Burned(
            TERMINOLOGIC_LANGUAGES.get(plan.language, plan.language),
            names.get(plan.stream_index, "") if plan.stream_index is not None else "",
        )
        for plan in plans
    )


def _subtitle_plans(
    title: Title, number: int, frame: tuple[int, int]
) -> tuple[tuple[SubtitlePlan, ...], int | None, list[Issue], tuple[_Burned, ...]]:
    """Checked subtitle tracks → disc tracks, numbered in order; then the one at start, the
    warnings, and what each track says of itself.

    Subtitle file (SRT, ASS, SSA or WebVTT) and text stream of the source: rendered as PGS
    images; picture stream of a DVD or a DVB recording: converted to PGS images when the disc is
    compiled (EXPERIMENTAL, said once for the title); PGS stream of the source: copied if it is
    made for a picture of the size of the disc, ``frame`` (otherwise its positions would be
    wrong). The rest (the other picture formats, the files that are not subtitle files, unknown
    tracks of an unanalyzed title) is discarded and reported.
    """
    notes: list[Issue] = []

    def note(code: str, message: str) -> None:
        text = tr("« {title} » : {message}").format(title=title.name, message=message)
        notes.append(Issue(Severity.WARNING, code, text, title_id=title.id))

    streams = {s.index: s for s in title.media.subtitles} if title.media is not None else {}
    video = title.media.video if title.media is not None else None
    plans: list[SubtitlePlan] = []
    kept: list[_Burned] = []
    default: int | None = None
    for track in title.subtitle_tracks:
        if not track.enabled:
            continue
        name = ""  # of a file, its name: nothing to compare
        if track.path is not None:
            if not is_subtitle_file(track.path):
                note(
                    "title.subtitle_unsupported",
                    tr(
                        "« {name} » n'est pas un fichier de sous-titres reconnu (SRT, ASS, SSA "
                        "ou WebVTT) : piste de sous-titres ignorée."
                    ).format(name=track.path.name),
                )
                continue
            source = SubtitleSource.FILE
            if subtitle_styled(track, title.media) and not track.keep_styles:
                note(*styles_simplified_note(track.path.name))
        else:
            stream = streams.get(track.stream_index) if track.stream_index is not None else None
            if stream is None:
                note(
                    "title.subtitle_unknown",
                    tr(
                        "piste de sous-titres #{stream_index} inconnue (titre à analyser) : "
                        "ignorée."
                    ).format(stream_index=track.stream_index),
                )
                continue
            name = stream.title.strip()
            family = subtitle_format(stream.codec)
            if family is SubtitleFormat.TEXT:
                source = SubtitleSource.TEXT
                if stream.codec in _STYLED_TEXT and not track.keep_styles:
                    note(
                        SUBTITLE_STYLES_SIMPLIFIED,
                        tr(
                            "sous-titres #{index} ({subtitle}) : couleurs, polices et positions "
                            "ASS ne sont pas reprises (texte, italique, gras, haut ou bas de "
                            "l'image seulement)."
                        ).format(index=stream.index, subtitle=describe_subtitle(stream)),
                    )
            elif family is SubtitleFormat.BITMAP:
                source = SubtitleSource.BITMAP
            elif family is SubtitleFormat.PGS:
                if video is not None and (video.width, video.height) != frame:
                    note("title.subtitle_pgs_resized", _resized_text(stream.index, video, frame))
                    continue
                source = SubtitleSource.PGS
            else:
                note(
                    "title.subtitle_unsupported",
                    tr(
                        "sous-titres #{index} ({subtitle}) : ce format n'est pas encore converti "
                        "en PGS, piste ignorée."
                    ).format(index=stream.index, subtitle=describe_subtitle(stream)),
                )
                continue
        if len(plans) == MAX_SUBTITLE_TRACKS:
            note(
                "title.subtitle_too_many",
                tr(
                    "plus de {max_subtitle_tracks} pistes de sous-titres : les suivantes "
                    "sont ignorées."
                ).format(max_subtitle_tracks=MAX_SUBTITLE_TRACKS),
            )
            break
        k = len(plans) + 1
        produced = source is not SubtitleSource.PGS  # a .sup is made for it
        drawn = source in (SubtitleSource.FILE, SubtitleSource.TEXT)  # from a text, with a look
        if not drawn and (track.color is not None or track.size is not None):
            # a picture track, copied or converted, keeps the pictures it has
            note(*look_ignored_note(k, converted=source is SubtitleSource.BITMAP))
        if track.forced and source is SubtitleSource.PGS:
            note(*forced_ignored_note(k))  # a copied track keeps the flags of its own objects
        styled = drawn and subtitle_styled(track, title.media)
        if track.keep_styles and not styled:
            note(*keep_styles_ignored_note(k))  # nothing of an SRT, a picture or a PGS to keep
        plans.append(
            SubtitlePlan(
                source=source,
                language=track.language,
                path=track.path,
                stream_index=track.stream_index if track.path is None else None,
                asset=f"subtitles/t{number:02d}_s{k:02d}.sup" if produced else None,
                color=track.color if drawn else None,
                size=track.size if drawn else None,
                offset_ms=track.offset_ms,
                forced=track.forced and source in FORCEABLE_SOURCES,
                keep_styles=track.keep_styles and styled,
            )
        )
        kept.append(_Burned(TERMINOLOGIC_LANGUAGES.get(track.language, track.language), name))
        if track.default and default is None:
            default = k
    if converted := [k for k, plan in enumerate(plans, 1) if plan.source is SubtitleSource.BITMAP]:
        note(*converted_note(converted))
    if forced := [k for k, plan in enumerate(plans, 1) if plan.forced]:
        note(*forced_note(forced))
    if styled_tracks := [k for k, plan in enumerate(plans, 1) if plan.keep_styles]:
        note(*styles_experimental_note(styled_tracks))
    return tuple(plans), default, notes, tuple(kept)


def _resized_text(index: int, video: VideoStreamInfo, frame: tuple[int, int]) -> str:
    """The note of a PGS track made for another picture size than the disc's: on a 1080 disc the
    sentence that has always been (the disc's size is not named), on another one the two sizes.
    """
    if frame == _FRAME_1080:
        return tr(
            "sous-titres PGS #{index} faits pour une image de {width}×{height} : non gravés (leur "
            "mise à l'échelle n'existe pas encore)."
        ).format(index=index, width=video.width, height=video.height)
    return tr(
        "sous-titres PGS #{index} faits pour une image de {width}×{height}, le disque est en "
        "{disc_width}×{disc_height} : non gravés (leur mise à l'échelle n'existe pas encore)."
    ).format(
        index=index,
        width=video.width,
        height=video.height,
        disc_width=frame[0],
        disc_height=frame[1],
    )


def _menu_plan(
    menu: Menu,
    number: int,
    numbering: _Numbering,
    voiced: _PerMovie,
    subtitled: _PerMovie,
    *,
    ending: Action | None = None,
    avchd: bool = False,
) -> tuple[MenuPlan, list[Issue]]:
    """The plan of ``menu``, the disc going where ``ending`` leads once it has been shown for its
    length (:meth:`Project.end_of_menu`).
    """
    notes: list[Issue] = []
    slug = f"m{number}"
    background = menu.background
    video = background.video
    if background.kind is BackgroundKind.VIDEO and video is None:
        notes.append(
            Issue(
                Severity.WARNING,
                "menu.video_background_empty",
                tr(
                    "Menu « {name} » : aucune vidéo de fond n'est choisie, la couleur de fond "
                    "est utilisée."
                ).format(name=menu.name),
                menu_id=menu.id,
            )
        )
    shown, hidden = _shown_buttons(menu)
    notes += hidden
    buttons: list[ButtonPlan] = []
    for ordinal, button in enumerate(shown, 1):
        asked, extra = _resolve_button(button, numbering, menu)
        notes += extra
        notes += _stream_notes(
            button,
            menu,
            asked.jump,
            asked.audio,
            asked.subtitle,
            voiced,
            subtitled,
            subtitle_language=asked.subtitle_language,
        )
        stem = f"menus/{slug}/button{ordinal:02d}"
        buttons.append(_button_plan(button, shown, stem, asked))
    width, height = menu.size
    music = menu.music
    length_ms = music.duration_ms if music is not None else None
    chosen_ms = menu.clip_duration_ms if menu.moves else None
    end: Destination | None = None
    if ending is not None:  # what _check_end_action reports leads nowhere: no end at all
        end = STOP if ending.kind is ActionKind.NONE else numbering.destination(ending)
    held_ms = None
    if end is not None and not menu.moves:
        held_ms = menu.clip_duration_ms or DEFAULT_END_AFTER_MS
    plan = MenuPlan(
        number=number,
        slug=slug,
        source_id=menu.id,
        name=menu.name,
        width=width,
        height=height,
        background=f"menus/{slug}/background.png",
        default_button=_default_of(menu, shown),
        buttons=tuple(buttons),
        music=music.path if music is not None else None,
        music_s=length_ms / 1000 if length_ms is not None else None,
        length_s=chosen_ms / 1000 if chosen_ms is not None else None,
        fade_in_s=music.fade_in_ms / 1000 if music is not None else 0.0,
        fade_out_s=music.fade_out_ms / 1000 if music is not None else 0.0,
        video=video,
        video_s=(
            None
            if video is None or background.video_duration_ms is None
            else background.video_duration_ms / 1000
        ),
        video_fit=background.fit,
        background_color=_over_black(background.color),
        video_max_bps=AVCHD_MENU_VIDEO_BPS if avchd else MENU_VIDEO_BPS,
        end=end,
        hold_s=held_ms / 1000 if held_ms is not None else None,
    )
    return plan, notes


def _over_black(color: str) -> str:
    """``color`` (``#RRGGBB`` or ``#RRGGBBAA``) composed over black, ``#RRGGBB``."""
    red, green, blue, alpha = RGBA.from_hex(color)
    return "#" + "".join(f"{round(channel * alpha / 255):02X}" for channel in (red, green, blue))


def _shown_buttons(menu: Menu) -> tuple[list[Button], list[Issue]]:
    """The buttons of a menu that go onto the disc, and what to say of the others: a hidden
    button is neither burned nor selectable.
    """
    hidden = [button for button in menu.buttons() if not button.visible]
    notes = [
        Issue(
            Severity.WARNING,
            "button.hidden_skipped",
            tr("Bouton « {label} » masqué : il n'est ni gravé ni sélectionnable.").format(
                label=button.label
            ),
            menu.id,
            button.id,
        )
        for button in hidden
    ]
    return [button for button in menu.buttons() if button.visible], notes


def _button_plan(button: Button, shown: Sequence[Button], stem: str, asked: _Asked) -> ButtonPlan:
    """A button of a menu whose buttons are ``shown``: a neighbor that is not one of them becomes
    "does not move". ``stem``: what the names of its pictures start with.
    """
    ids = {other.id for other in shown}

    def neighbor(target: str | None) -> str | None:
        return target if target in ids else None

    return ButtonPlan(
        id=button.id,
        label=button.label,
        rect=button.footprint(),  # with a label apart from the picture: it is in its pictures
        images=ButtonImages(
            normal=f"{stem}_{ButtonState.NORMAL.value}.png",
            selected=f"{stem}_{ButtonState.SELECTED.value}.png",
            activated=f"{stem}_{ButtonState.ACTIVATED.value}.png",
        ),
        neighbors=NeighborsPlan(
            up=neighbor(button.navigation.up),
            down=neighbor(button.navigation.down),
            left=neighbor(button.navigation.left),
            right=neighbor(button.navigation.right),
        ),
        jump=asked.jump,
        audio=asked.audio,
        subtitle=asked.subtitle,
        sequence=asked.sequence,
        audio_language=asked.audio_language,
        subtitle_language=asked.subtitle_language,
    )


def _default_of(menu: Menu, shown: Sequence[Button]) -> str:
    """The button selected as the menu opens: the one it names, or the first of those shown."""
    wanted = menu.default_button()
    if wanted is not None and any(button.id == wanted.id for button in shown):
        return wanted.id
    return shown[0].id


def _popup_plan(
    title: Title,
    movie: TitlePlan,
    numbering: _Numbering,
    voiced: _PerMovie,
    subtitled: _PerMovie,
) -> tuple[MenuPlan | None, list[Issue]]:
    """The pop-up menu of the ``movie`` of ``title`` (see :attr:`TitlePlan.popup`), and what will
    not be as asked. A menu without a button that shows cannot be on a disc: the movie then has
    none.
    """
    number = movie.number
    menu = title.popup
    if menu is None:
        return None, []
    name = popup_name(title)

    def note(code: str, message: str, button: Button | None = None) -> Issue:
        element = button.id if button is not None else None
        return Issue(Severity.WARNING, code, message, menu.id, element, title.id)

    shown, hidden = _shown_buttons(menu)
    notes = [in_popup(issue, title) for issue in hidden]
    if not shown:
        text = tr("{popup} : il n'a aucun bouton visible, il ne sera pas sur le disque.")
        return None, [*notes, note("popup.no_buttons", text.format(popup=name))]
    if menu.music is not None or menu.background.kind is not BackgroundKind.COLOR:
        text = tr("{popup} : son fond et sa musique sont ignorés, c'est le film qui est derrière.")
        notes.append(note("popup.background_ignored", text.format(popup=name)))
    sounds, texts = len(voiced[number][1]), len(subtitled[number][1])
    slug = f"p{number}"
    buttons: list[ButtonPlan] = []
    others: dict[str, Issue] = {}  # of what the other movies do of a choice, the first of a kind
    for ordinal, button in enumerate(shown, 1):
        asked, extra = _resolve_button(button, numbering, menu)
        jump, audio, subtitle = asked.jump, asked.audio, asked.subtitle
        notes += [in_popup(issue, title) for issue in extra]
        if audio is not None and audio > sounds:
            text = tr(
                "{popup}, bouton « {label} » : piste audio n° {number} demandée, mais ce titre "
                "n'en a que {available} ; le bouton ne la change pas."
            )
            message = text.format(popup=name, label=button.label, number=audio, available=sounds)
            notes.append(note("popup.audio_out_of_range", message, button))
            audio = None
        if subtitle is not None and subtitle > texts:
            text = tr(
                "{popup}, bouton « {label} » : sous-titres n° {number} demandés, mais ce titre "
                "n'en a que {available} ; le bouton ne les change pas."
            )
            message = text.format(popup=name, label=button.label, number=subtitle, available=texts)
            notes.append(note("popup.subtitle_out_of_range", message, button))
            subtitle = None
        # Its own movie goes on, whose tracks were just counted; another one starts, with its own.
        # A sound alone hides no subtitles here, whatever plays then (:mod:`bdstyler.bdmv.popup`).
        starts = jump if _plays_a_movie(jump) and jump.number != number else None
        for issue in _stream_notes(
            button,
            menu,
            starts,
            audio,
            subtitle,
            voiced,
            subtitled,
            subtitle_language=asked.subtitle_language,
        ):
            if issue.code in _KEPT_BY_NUMBER:
                others.setdefault(issue.code, in_popup(issue, title))
            elif issue.code in _NOT_IN_THE_TITLE:
                notes.append(in_popup(issue, title))
        # a choice by language is made on the movie that plays at once, by the number of its track
        if asked.audio_language is not None:
            audio = movie.audio_played(asked.audio_language)
        if asked.subtitle_language is not None:
            subtitle = movie.subtitle_shown(asked.subtitle_language)
        stem = f"popups/{slug}/button{ordinal:02d}"
        chosen = asked._replace(audio=audio, subtitle=subtitle)
        buttons.append(_button_plan(button, shown, stem, chosen))
    width, height = menu.size
    if beside := _beside_empty_places(menu, shown):
        text = tr(
            "{popup} : à côté de {names}, une bande de moins de {least} pixels reste vide sur le "
            "disque, et le film s'y voit à travers le décor. Écartez davantage ces boutons de "
            "leurs voisins et du bord de l'image, alignez-les ou collez-les."
        )
        names = _some_names([button.label for button in beside])
        message = text.format(popup=name, names=names, least=MIN_SIZE)
        notes.append(note("popup.empty_places", message, beside[0]))
    plan = MenuPlan(
        number=number,
        slug=slug,
        source_id=menu.id,
        name=name,
        width=width,
        height=height,
        background=f"popups/{slug}/background.png",
        default_button=_default_of(menu, shown),
        buttons=tuple(buttons),
    )
    return plan, [*notes, *others.values()]


def _beside_empty_places(menu: Menu, buttons: Sequence[Button]) -> list[Button]:
    """Those of the ``buttons`` of a pop-up menu that touch a place too narrow for a picture where
    the menu shows something, which will not be on the disc: judged on the boxes of its elements.
    """
    drawn = [each.rect for each in menu.elements if each.visible and not isinstance(each, Button)]
    empty = [
        place
        for place in places_left_empty(menu.size, [button.footprint() for button in buttons])
        if any(rect.intersects(place) for rect in drawn)
    ]
    around = [Rect(place.x - 1, place.y - 1, place.width + 2, place.height + 2) for place in empty]
    return [
        button for button in buttons if any(button.footprint().intersects(each) for each in around)
    ]


def _popup_size_notes(title: Title, popup: MenuPlan) -> list[Issue]:
    """A pop-up menu over a video that is copied and does not have the size of the disc.

    A menu has the size of the video that it is shown over: players have been seen to show none
    at all, or a distorted one, when it is another. An encoded video always has that of the disc.
    """
    video = title.media.video if title.media is not None else None
    if video is None or (video.width, video.height) == (popup.width, popup.height):
        return []
    text = tr(
        "{popup} : la vidéo de ce titre est copiée en {width} × {height} et le menu fait "
        "{menu_width} × {menu_height} ; une platine peut ne pas l'afficher. Ré-encodez la vidéo "
        "pour qu'ils aient la même taille."
    )
    message = text.format(
        popup=popup.name,
        width=video.width,
        height=video.height,
        menu_width=popup.width,
        menu_height=popup.height,
    )
    code = "popup.video_size"
    return [Issue(Severity.WARNING, code, message, popup.source_id, title_id=title.id)]


def _popup_notes(titles: Sequence[TitlePlan]) -> list[Issue]:
    """What the pop-up menus put at risk; nothing on a disc without any."""
    with_popup = [title for title in titles if title.popup is not None]
    if not with_popup:
        return []
    first = with_popup[0]
    return [
        Issue(
            Severity.WARNING,
            "popup.experimental",
            tr("Menus pop-up : fonction expérimentale, essayée sur très peu de platines."),
            menu_id=first.popup.source_id if first.popup is not None else None,
            title_id=first.source_id,
        )
    ]


def _end_notes(menus: Sequence[MenuPlan]) -> list[Issue]:
    """What the menus that end put at risk; nothing on a disc whose menus only wait."""
    ending = [menu for menu in menus if menu.end is not None]
    if not ending:
        return []
    text = tr("Fin des menus : fonction expérimentale, jamais essayée sur une platine.")
    return [Issue(Severity.WARNING, "menu.end_experimental", text, ending[0].source_id)]


def _music_notes(menus: Sequence[MenuPlan]) -> list[Issue]:
    """What the music of the menus puts at risk; nothing on a disc of silent menus."""
    with_music = [menu for menu in menus if menu.music is not None]
    if not with_music:
        return []
    return [
        Issue(
            Severity.WARNING,
            "menu.music_experimental",
            tr(
                "Musique des menus : fonction expérimentale, relue par des logiciels et "
                "encore peu essayée sur platine."
            ),
            with_music[0].source_id,
        )
    ]


def _video_notes(menus: Sequence[MenuPlan]) -> list[Issue]:
    """What the videos behind the menus put at risk, and the room that their clips may take (each
    menu has its own; no size while the length of a music is not known); nothing on a disc without
    one.
    """
    with_video = [menu for menu in menus if menu.video is not None]
    if not with_video:
        return []
    if any(m.music is not None and m.music_s is None and m.length_s is None for m in with_video):
        message = trn(
            "Menu à fond vidéo : fonction expérimentale, jamais essayée sur une platine.",
            "{count} menus à fond vidéo : fonction expérimentale, jamais essayée sur une platine.",
            len(with_video),
        ).format(count=len(with_video))
    else:
        # imported here: the writer, which counts the room of the clips, imports this module
        from bdstyler.bdmv.bdmvkit_writer import menu_room

        size = format_size(sum(menu_room(menu) for menu in with_video), 1)
        message = trn(
            "Menu à fond vidéo : fonction expérimentale, jamais essayée sur une platine. Son clip "
            "peut prendre au plus environ {size}.",
            "{count} menus à fond vidéo : fonction expérimentale, jamais essayée sur une platine. "
            "Chacun a son clip : ensemble, ils peuvent prendre au plus environ {size}.",
            len(with_video),
        ).format(size=size, count=len(with_video))
    return [Issue(Severity.WARNING, "menu.video_experimental", message, with_video[0].source_id)]


def _resume_notes(menus: Sequence[MenuPlan]) -> list[Issue]:
    """What the buttons that resume the movie put at risk; nothing on a disc without one. The
    movie that they go back to keeps its own tracks, whatever such a button chooses.
    """
    resuming = [
        (menu, button)
        for menu in menus
        for button in menu.buttons
        if button.jump is not None and button.jump.kind is DestinationKind.RESUME
    ]
    if not resuming:
        return []
    menu, button = resuming[0]
    text = tr("« Reprendre la lecture » : fonction expérimentale, jamais essayée sur une platine.")
    notes = [Issue(Severity.WARNING, "button.resume_experimental", text, menu.source_id, button.id)]
    for menu, button in resuming:
        chosen = (
            button.audio,
            button.subtitle,
            button.audio_language,
            button.subtitle_language,
        )
        if any(choice is not None for choice in chosen):
            text = tr(
                "Bouton « {label} » : la lecture reprise garde son son et ses sous-titres ; le "
                "choix de ce bouton vaut pour les vidéos lancées ensuite."
            ).format(label=button.label)
            notes.append(
                Issue(Severity.WARNING, "button.resume_tracks", text, menu.source_id, button.id)
            )
    return notes


def _plays_a_movie(jump: Destination | None) -> TypeGuard[Destination]:
    """Whether a button plays a movie, from its start or a chapter."""
    return jump is not None and jump.kind in (DestinationKind.TITLE, DestinationKind.CHAPTER)


def _stream_notes(
    button: Button,
    menu: Menu,
    jump: Destination | None,
    audio: int | None,
    subtitle: int | None,
    voiced: _PerMovie,
    subtitled: _PerMovie,
    *,
    subtitle_language: str | None = None,
) -> list[Issue]:
    """Pitfalls of a button's audio/subtitle settings, as the disc will execute them.

    * the disc keeps the tracks chosen, and every movie started afterwards plays or shows them by
      their number (:mod:`bdstyler.bdmv.stream_memory`): a movie with fewer tracks plays its
      first sound track, or keeps its own subtitles "at start", and one number may stand for
      different tracks from one movie to the next;
    * in libbluray, a ``SET_STREAM`` that only sets the audio also turns off the subtitle
      display (docs/BLURAY_MENUS.md §10.3);
    * a track number beyond those of the targeted title designates nothing.
    """
    most = max((len(tracks) for _, tracks in subtitled.values()), default=0)
    most_sounds = max((len(tracks) for _, tracks in voiced.values()), default=0)
    notes: list[Issue] = []

    def note(code: str, message: str) -> None:
        notes.append(
            Issue(
                Severity.WARNING,
                code,
                tr("Bouton « {label} » : {message}").format(label=button.label, message=message),
                menu.id,
                button.id,
            )
        )

    plays = _plays_a_movie(jump)
    launched = jump.number if _plays_a_movie(jump) else None
    if audio is not None:
        available = most_sounds if launched is None else len(voiced[launched][1])
        if audio > available:
            if plays:
                text = tr(
                    "piste audio n° {audio} demandée, mais le titre qu'il lance n'en a que "
                    "{available}."
                )
            else:
                text = tr(
                    "piste audio n° {audio} demandée, mais aucun titre n'en a autant "
                    "({available} au plus)."
                )
            note("action.audio_out_of_range", text.format(audio=audio, available=available))
        if audio <= most_sounds:  # some movie has it: the disc will play it there
            # (a movie of one sound track has nothing to choose: it is left out)
            choosing = {number: movie for number, movie in voiced.items() if len(movie[1]) > 1}
            lacking = [
                name
                for number, (name, tracks) in choosing.items()
                if number != launched and len(tracks) < audio
            ]
            if lacking:
                note("action.audio_track_missing", _missing_sound(audio, lacking))
            different = _different_tracks(
                choosing,
                audio,
                tr(
                    "le disque retient le numéro de la piste, pas sa langue, et la piste audio "
                    "n° {number} n'est pas la même partout : « {track} » dans « {movie} », "
                    "« {other} » dans « {other_movie} »."
                ),
            )
            if different is not None:
                note("action.audio_track_differs", different)
    if subtitle and most:
        available = most if launched is None else len(subtitled[launched][1])
        if subtitle > available:
            if plays:
                text = tr(
                    "sous-titres n° {subtitle} demandés, mais le titre qu'il lance n'en a que "
                    "{available}."
                )
            else:
                text = tr(
                    "sous-titres n° {subtitle} demandés, mais aucun titre n'en a autant "
                    "({available} au plus)."
                )
            note(
                "action.subtitle_out_of_range",
                text.format(subtitle=subtitle, available=available),
            )
        if subtitle <= most:  # some movie has it: the disc will show it there
            lacking = [
                name
                for number, (name, tracks) in subtitled.items()
                if number != launched and 0 < len(tracks) < subtitle
            ]
            if lacking:
                note("action.subtitle_track_missing", _missing_track(subtitle, lacking))
            different = _different_tracks(
                subtitled,
                subtitle,
                tr(
                    "le disque retient le numéro de la piste, pas sa langue, et la n° {number} "
                    "n'est pas la même partout : « {track} » dans « {movie} », « {other} » dans "
                    "« {other_movie} »."
                ),
            )
            if different is not None:
                note("action.subtitle_track_differs", different)
    if audio is not None and subtitle is None and subtitle_language is None and most:
        note(
            "action.audio_clears_subtitles",
            tr(
                "choisir l'audio sans préciser les sous-titres les coupe sur certains lecteurs "
                "(libbluray) ; ajoutez-lui « Choisir les sous-titres »."
            ),
        )
    return notes


def _some_names(lacking: Sequence[str]) -> str:
    """The first names of a list, and how many more there are."""
    others = len(lacking) - 3
    names = join_list(tr("« {name} »").format(name=name) for name in lacking[:3])
    if others > 0:
        names += trn(" (+ {count} autre)", " (+ {count} autres)", others).format(count=others)
    return names


def _missing_sound(number: int, lacking: Sequence[str]) -> str:
    """The movies that have several sound tracks, but not as many as the track chosen."""
    text = trn(
        "la piste audio n° {number} n'existe pas dans {names}, qui joue alors sa première piste.",
        "la piste audio n° {number} n'existe pas dans {names}, qui jouent alors leur première "
        "piste.",
        len(lacking),
    )
    return text.format(number=number, names=_some_names(lacking))


def _missing_track(number: int, lacking: Sequence[str]) -> str:
    """The movies that have subtitles, but not as many as the track chosen."""
    text = trn(
        "la piste de sous-titres n° {number} n'existe pas dans {names}, qui garde alors ses "
        "sous-titres « au lancement ».",
        "la piste de sous-titres n° {number} n'existe pas dans {names}, qui gardent alors leurs "
        "sous-titres « au lancement ».",
        len(lacking),
    )
    return text.format(number=number, names=_some_names(lacking))


def _language_name(code: str) -> str:
    """The language as the messages name it: its own name, or its code."""
    return language_label(code) or code


def _missing_sound_language(language: str, lacking: Sequence[str]) -> str:
    """The movies that have sound, but none in the language chosen."""
    text = trn(
        "aucune piste audio « {language} » dans {names}, qui joue alors sa première piste.",
        "aucune piste audio « {language} » dans {names}, qui jouent alors leur première piste.",
        len(lacking),
    )
    return text.format(language=_language_name(language), names=_some_names(lacking))


def _missing_text_language(language: str, lacking: Sequence[str]) -> str:
    """The movies without subtitles in the language chosen."""
    text = trn(
        "aucun sous-titre « {language} » dans {names}, qui garde alors ses sous-titres « au "
        "lancement ».",
        "aucun sous-titre « {language} » dans {names}, qui gardent alors leurs sous-titres « au "
        "lancement ».",
        len(lacking),
    )
    return text.format(language=_language_name(language), names=_some_names(lacking))


def _several_sound_tracks(language: str, several: Sequence[str]) -> str:
    """The movies with several sound tracks of the language chosen."""
    text = trn(
        "plusieurs pistes audio « {language} » dans {names} : la première est prise.",
        "plusieurs pistes audio « {language} » dans {names} : la première de chaque titre est "
        "prise.",
        len(several),
    )
    return text.format(language=_language_name(language), names=_some_names(several))


def _several_text_tracks(language: str, several: Sequence[str], forced: Sequence[str]) -> str:
    """The movies with several subtitle tracks of the language chosen; ``forced``: those of them
    whose first one, which the disc takes, is forced while a full one follows it.
    """
    text = trn(
        "plusieurs pistes de sous-titres « {language} » dans {names} : la première est prise.",
        "plusieurs pistes de sous-titres « {language} » dans {names} : la première de chaque "
        "titre est prise.",
        len(several),
    )
    message = text.format(language=_language_name(language), names=_some_names(several))
    if not forced:
        return message
    text = trn(
        "Dans {names}, c'est la forcée : montez la piste complète au-dessus d'elle, dans la "
        "liste des sous-titres du titre, pour que le disque la prenne.",
        "Dans {names}, c'est la forcée : montez la piste complète au-dessus d'elle, dans la "
        "liste des sous-titres de chaque titre, pour que le disque la prenne.",
        len(forced),
    )
    return f"{message} {text.format(names=_some_names(forced))}"


def _has_sound(title: Title) -> bool:
    """Whether the movie of ``title`` has a sound of its own: neither what a slideshow plays (a
    music of no language, or silence) nor the silence written for a video without sound is one.
    """
    return title.slideshow is None and (title.media is None or bool(title.media.audio))


def _forced_on_disc(title: Title, track: SubtitlePlan) -> bool:
    """Whether the disc has forced subtitles in ``track``: as the plan says, but for a copied
    track (``PGS``), which keeps the flags of its own pictures, as the file says.
    """
    if track.source is not SubtitleSource.PGS or title.media is None:
        return track.forced
    return any(s.forced for s in title.media.subtitles if s.index == track.stream_index)


def _language_notes(
    project_titles: Sequence[Title], titles: Sequence[TitlePlan], menus: Sequence[MenuPlan]
) -> list[Issue]:
    """The warnings of the languages that the buttons of the disc choose, each on the first button
    concerned: the movies that lack a language play their first sound track, or show their own
    subtitles "at start"; of those with several tracks of it, the disc takes the first one. Only
    movies that have sound, or subtitle tracks, are named.
    """
    by_id = {title.id: title for title in project_titles}
    places: list[tuple[MenuPlan, Title | None]] = [(menu, None) for menu in menus]
    places += [(t.popup, by_id[t.source_id]) for t in titles if t.popup is not None]
    sounding = [t for t in titles if _has_sound(by_id[t.source_id])]
    subtitled = [t for t in titles if t.subtitles]
    notes: list[Issue] = []
    told: set[tuple[str, str]] = set()
    for menu, owner in places:
        for button in menu.buttons:
            found: list[tuple[str, str, str]] = []  # the code, the language and the message
            if language := button.audio_language:
                lacking = [t.name for t in sounding if t.audio_track(language) is None]
                if lacking:
                    message = _missing_sound_language(language, lacking)
                    found.append(("action.audio_language_missing", language, message))
                several = [
                    t.name
                    for t in sounding
                    if sum(disc_language(track.language) == language for track in t.audio) > 1
                ]
                if several:
                    message = _several_sound_tracks(language, several)
                    found.append(("action.audio_language_several", language, message))
            if language := button.subtitle_language:
                lacking = [t.name for t in subtitled if t.subtitle_track(language) is None]
                if lacking:
                    message = _missing_text_language(language, lacking)
                    found.append(("action.subtitle_language_missing", language, message))
                several, forced = [], []
                for movie in subtitled:
                    tracks = [
                        track
                        for track in movie.subtitles
                        if disc_language(track.language) == language
                    ]
                    if len(tracks) < 2:
                        continue
                    several.append(movie.name)
                    title = by_id[movie.source_id]
                    first, *others = (_forced_on_disc(title, track) for track in tracks)
                    if first and not all(others):
                        forced.append(movie.name)
                if several:
                    message = _several_text_tracks(language, several, forced)
                    found.append(("action.subtitle_language_several", language, message))
            for code, language, message in found:
                if (code, language) in told:
                    continue
                told.add((code, language))
                text = tr("Bouton « {label} » : {message}")
                text = text.format(label=button.label, message=message)
                issue = Issue(Severity.WARNING, code, text, menu.source_id, button.id)
                notes.append(issue if owner is None else in_popup(issue, owner))
    return notes


def _different_tracks(movies: _PerMovie, number: int, text: str) -> str | None:
    """Two movies whose track ``number`` is not the same, by its name or its language, in the
    words of ``text``; ``None`` when none differ. What a track does not say (no name, language
    unknown) is not held against it.
    """
    having = [
        (movie, tracks[number - 1]) for movie, tracks in movies.values() if len(tracks) >= number
    ]
    for index, (movie, track) in enumerate(having):
        for other_movie, other in having[index + 1 :]:
            names = (track.name, other.name)
            languages = (track.language, other.language)
            if all(names) and names[0].casefold() != names[1].casefold():
                shown = names
            elif "und" not in languages and languages[0] != languages[1]:
                shown = languages
            else:
                continue
            return text.format(
                number=number,
                track=shown[0],
                movie=movie,
                other=shown[1],
                other_movie=other_movie,
            )
    return None


class _Asked(NamedTuple):
    """What a button asks of the disc, as :class:`ButtonPlan` names it."""

    jump: Destination | None = None
    audio: int | None = None
    subtitle: int | None = None
    sequence: int | None = None
    audio_language: str | None = None
    subtitle_language: str | None = None


def _resolve_button(
    button: Button, numbering: _Numbering, menu: Menu
) -> tuple[_Asked, list[Issue]]:
    """Actions of a button → what it asks of the disc, and warnings.

    A disc button executes *one* jump, preceded by audio/subtitle settings: the first
    destination is kept and the following ones are reported. A list of titles to play in turn
    jumps to its first one; the disc goes on with the others (``sequence``). The last setting of
    a kind wins, by number or by language.
    """
    jump: Destination | None = None
    audio: int | None = None
    subtitle: int | None = None
    sequence: int | None = None
    audio_language: str | None = None
    subtitle_language: str | None = None
    notes: list[Issue] = []
    for action in button.actions:
        if action.kind is ActionKind.SET_AUDIO:
            audio_language = disc_language(action.language)
            audio = None if audio_language else action.stream_number
        elif action.kind is ActionKind.SET_SUBTITLE:
            subtitle_language = disc_language(action.language)
            subtitle = None if subtitle_language else action.stream_number or 0
        else:
            movies = numbering.in_turn(action)
            destination = (
                Destination.to_title(movies[0]) if movies else numbering.destination(action)
            )
            if destination is None:
                continue
            if jump is None:
                jump = destination
                sequence = numbering.sequence(movies)
            else:
                notes.append(
                    Issue(
                        Severity.WARNING,
                        "button.extra_jump_ignored",
                        tr(
                            "Bouton « {label} » : seule la première destination est gardée (un "
                            "bouton de disque ne fait qu'un saut)."
                        ).format(label=button.label),
                        menu.id,
                        button.id,
                    )
                )
    asked = _Asked(jump, audio, subtitle, sequence, audio_language, subtitle_language)
    return asked, notes
