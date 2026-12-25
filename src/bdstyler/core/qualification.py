"""Qualification disc: a project that exercises everything BDStyler burns, for a set-top player.

The content **describes itself**, so that each test of the checklist (``docs/QUALIFICATION.md``)
has an expected result that can be seen or heard with no other tool than the remote:

* the picture carries, burned in, the name of the title, the number of the current chapter with
  its expected start, and the elapsed time;
* each audio track has its own tone (440 Hz continuous, 880 Hz with beeps, 660 Hz, 550 Hz), and
  the two tracks that ``--keep-audio`` adds carry six tones, one in each channel, one after the
  other;
* the music of the main menu, on the discs that have one, is three rising notes then a silence:
  the moment it starts again can be heard;
* the sounds of a disc made with ``--loudness`` sit at very different levels
  (``core/qualification_loudness.py``), so that bringing them to one level can be measured;
* the main menu shows a star and a word drawn with the graphic effects of the menu elements
  (a turn, a gradient, a blurred shadow, an outline), to look at closely
  (``core/qualification_menu.py``);
* each subtitle announces the instant it must appear at ("FR n° 3 — prévu à 0:25"): comparing
  it with the burned-in time is enough to judge the synchronization.

This module only *describes*: subtitle texts, titles, menus, buttons and actions. Making the
media (ffmpeg), compiling and the software checks are the job of
``tools/make_qualification_disc.py``. Pure: neither Qt nor processes.

The disc's own texts (subtitles, menus, buttons) are in French, and the checklist quotes them
verbatim.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from bdstyler.core import media_import, qualification_menu
from bdstyler.core import qualification_bitmap as bitmaps
from bdstyler.core import qualification_buttons as pictures
from bdstyler.core import qualification_formats as formats
from bdstyler.core import qualification_popup as popups
from bdstyler.core import qualification_subtitles as looks
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.qualification_copy import chosen, configure
from bdstyler.core.tracks import subtitle_file_track, with_audio_mode
from bdstyler.core.video_format import apply_video_format
from bdstyler.models import (
    FPS_25,
    FPS_29_97,
    FPS_50,
    Action,
    ActionKind,
    AudioMode,
    Button,
    Chapter,
    Deinterlace,
    EncodingMode,
    FontStyle,
    FrameRate,
    MediaInfo,
    Menu,
    MenuMusic,
    Project,
    Rect,
    ShapeElement,
    TextAlign,
    TextElement,
    Title,
    VideoFormat,
)

__all__ = [
    "CADENCE_DROPPED_NAME",
    "CADENCE_FIELDS_NAME",
    "CADENCE_RATES",
    "CADENCE_TONE",
    "FULL",
    "HD_720_RATE",
    "KEEP_AUDIO_SLOT_S",
    "KEEP_AUDIO_TONES",
    "QUICK",
    "QualificationSources",
    "QualificationSpec",
    "bonus_subtitles_en",
    "bonus_subtitles_fr",
    "build_project",
    "chapter_label",
    "clock",
    "film_subtitles_de",
    "film_subtitles_en",
    "film_subtitles_fr",
]

VOLUME_LABEL = "BDSTYLER_ESSAI"
FILM_NAME = "Film d'essai"
BONUS_NAME = "Bonus"
#: Name of the interlaced title (``--interlaced``) and of the button of the "Langues (essais)" menu
#: that plays it.
INTERLACED_NAME = "Source entrelacée"
#: Names of the two titles of a disc made with ``--cadence`` (a source at twice the rate of the
#: disc, one picture in two dropped, or its fields built) and of the buttons of the "Langues
#: (essais)" menu that play them.
CADENCE_DROPPED_NAME = "Cadence double : images supprimées"
CADENCE_FIELDS_NAME = "Cadence double : trames (1080i)"
#: The discs that ``--cadence`` makes: 1080i exists at these two rates only.
CADENCE_RATES = (FPS_25, FPS_29_97)
#: The rate of the disc that ``--video-format 720`` makes (a 720p disc has 23.976, 50 or 59.94).
HD_720_RATE = FPS_50


@dataclass(frozen=True, slots=True)
class QualificationSpec:
    """Durations and chapters (s). ``FULL``: titles of at least 180 s (libbluray threshold)."""

    film_seconds: int
    film_chapters: tuple[int, ...]
    bonus_seconds: int
    bonus_chapters: tuple[int, ...]
    #: Gap between two numbered subtitles (s).
    cue_every: int = 10
    #: Length of each of the three notes of the menu's music, and of the silence after them (s).
    music_note: int = 5
    #: Length of the interlaced title (``--interlaced``); 180 s at least for libbluray to list it.
    interlaced_seconds: int = 185
    #: Length of the two titles of ``--cadence``, the same source twice; 180 s at least too.
    cadence_seconds: int = 185

    @property
    def music_seconds(self) -> int:
        """Length of the music of the main menu: three notes and a silence."""
        return (len(MUSIC_NOTES) + 1) * self.music_note


FULL = QualificationSpec(
    film_seconds=240,
    film_chapters=(0, 60, 120, 180),
    bonus_seconds=185,
    bonus_chapters=(0, 170),
)
#: Short version, for the automated tests (no libbluray check: titles < 180 s).
QUICK = QualificationSpec(
    film_seconds=40,
    film_chapters=(0, 10, 20, 30),
    bonus_seconds=20,
    bonus_chapters=(0, 15),
    music_note=1,
    interlaced_seconds=20,
    cadence_seconds=20,
)

#: Tones of the audio tracks (Hz), announced in the checklist.
FILM_FRENCH_TONE = 440
FILM_ENGLISH_TONE = 880
BONUS_TONE = 660
INTERLACED_TONE = 550
CADENCE_TONE = 770
#: The two tracks that ``--keep-audio`` adds to the movie, 5.1 both: a DTS and a lossless one that
#: the disc keeps as LPCM (positions 3 and 4 of the movie's sound tracks). Each channel has its own
#: tone (Hz), in the order of the layout: front left, front right, center, LFE, rear left, rear
#: right; the tones play one after the other, ``KEEP_AUDIO_SLOT_S`` seconds each, and start again.
KEEP_AUDIO_TONES = (400, 500, 600, 60, 700, 800)
KEEP_AUDIO_SLOT_S = 2
#: Positions (from 0) of the tracks of the movie that ``--keep-audio`` keeps: the DTS, the LPCM.
KEPT_AUDIO = (2, 3)
#: Notes of the music of the main menu (Hz), one after the other, then a silence.
MUSIC_NOTES = (262, 330, 392)
#: Button of the "Langues (essais)" menu that only a disc with music has (test H7).
AUDIO_THEN_MENU = "Audio 2, puis menu"


@dataclass(frozen=True, slots=True)
class QualificationSources:
    #: video + FR audio (AC-3 2.0) + EN audio (AAC 5.1) + EN subtitles (text), DE (PGS); with
    #: ``--keep-audio``, a DTS 5.1 and a FLAC 5.1 audio track too, after the two others
    film: Path
    bonus: Path  # video + FR audio (AC-3 2.0)
    film_srt: Path  # French subtitles of the movie (separate file)
    bonus_srt: Path  # French subtitles of the bonus (track 1)
    bonus_srt_en: Path  # English subtitles of the bonus (track 2), shown at startup
    music: Path | None = None  # music of the main menu (``--music``): three notes, a silence
    interlaced: Path | None = None  # source coded with fields (``--interlaced``) + AC-3 tone
    cadence: Path | None = None  # progressive source at twice the rate of the disc (``--cadence``)
    formats: tuple[Path, ...] = ()  # the files of ``--subtitle-formats``, as ``formats.TRACKS``
    buttons: Path | None = None  # the folder of the pictures of ``--image-buttons``


# --------------------------------------------------------------------------- #
# Texts
# --------------------------------------------------------------------------- #
def clock(seconds: float) -> str:
    """``m:ss`` (or ``h:mm:ss``), like the time burned into the picture."""
    total = round(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def chapter_label(number: int, start: int) -> str:
    return f"Chapitre {number} · {clock(start)}"


def _timestamp(seconds: float) -> str:
    millis = round(seconds * 1000)
    hours, rest = divmod(millis, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, millis = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _srt(cues: Sequence[tuple[float, float, str]]) -> str:
    blocks = [
        f"{n}\n{_timestamp(start)} --> {_timestamp(end)}\n{text}\n"
        for n, (start, end, text) in enumerate(sorted(cues), 1)
    ]
    return "\n".join(blocks)


def _numbered(spec_seconds: int, every: int, first: int = 5) -> list[tuple[int, int]]:
    """(number, start) of the regular subtitles: at 0:05, 0:15… up to 5 s before the end."""
    return [(k, start) for k, start in enumerate(range(first, spec_seconds - 4, every), 1)]


def film_subtitles_fr(spec: QualificationSpec = FULL) -> str:
    """French track of the movie (separate SRT file): one subtitle every 10 s, and special cases
    for the first numbers — italics, bold, top of the picture, split line, overlap, accents.
    """
    cues: list[tuple[float, float, str]] = []
    for k, start in _numbered(spec.film_seconds, spec.cue_every):
        head = f"FR n° {k} — prévu à {clock(start)}"
        if k == 2:
            text = f"<i>{head}</i>\n<i>(en italique)</i>"
        elif k == 3:
            text = f"{{\\an8}}{head}\n(en haut de l'image)"
        elif k == 4:
            text = (
                f"{head} : une très longue ligne de sous-titre qui ne tient pas dans la zone "
                "de sécurité et doit être coupée en deux lignes centrées"
            )
        elif k == 5:
            text = f"{head}\n(un 2ᵉ sous-titre va s'afficher au-dessus)"
            cues.append((start + 1.5, start + 3.5, f"<b>FR n° {k} bis — chevauchement</b>"))
        elif k == 6:
            text = f"{head}\nÉté, à côté, œuvre, « guillemets » — ça marche ?"
        else:
            text = head
        cues.append((start, start + 4, text))
    return _srt(cues)


def film_subtitles_en(spec: QualificationSpec = FULL) -> str:
    """English track of the movie: a *text* track in the video (extracted then rendered)."""
    return _srt(
        [
            (start, start + 4, f"EN #{k} — due at {clock(start)}")
            for k, start in _numbered(spec.film_seconds, spec.cue_every)
        ]
    )


def film_subtitles_de(spec: QualificationSpec = FULL) -> str:
    """German track of the movie: becomes a *PGS* track embedded in the video, which the writing of
    the disc extracts and writes again (copied as it was up to 1.1.0).
    """
    return _srt(
        [
            (start, start + 4, f"DE Nr. {k} — erwartet um {clock(start)}")
            for k, start in _numbered(spec.film_seconds, spec.cue_every)
        ]
    )


def bonus_subtitles_fr(spec: QualificationSpec = FULL) -> str:
    """French track of the bonus (track 1): only visible if it is chosen."""
    cues = [(1.0, 6.0, "Bonus — sous-titres français (piste 1)\nchoisis à la télécommande")]
    cues += [
        (start, start + 4, f"Bonus FR n° {k} — prévu à {clock(start)}")
        for k, start in _numbered(spec.bonus_seconds, 2 * spec.cue_every, first=10)
    ]
    return _srt(cues)


def bonus_subtitles_en(spec: QualificationSpec = FULL) -> str:
    """English track of the bonus (track 2), "at startup": a title that starts on another track
    than the first — the title's object chooses it before playback (test D3).
    """
    cues = [(1.0, 6.0, "Bonus — English subtitles (track 2)\nshown from the start")]
    cues += [
        (start, start + 4, f"Bonus EN #{k} — due at {clock(start)}")
        for k, start in _numbered(spec.bonus_seconds, 2 * spec.cue_every, first=10)
    ]
    return _srt(cues)


# --------------------------------------------------------------------------- #
# Project
# --------------------------------------------------------------------------- #
def build_project(
    sources: QualificationSources,
    *,
    film_info: MediaInfo | None,
    bonus_info: MediaInfo | None,
    spec: QualificationSpec = FULL,
    stamp: str = "",
    copy_bonus: bool = False,
    music: MenuMusic | None = None,
    interlaced_info: MediaInfo | None = None,
    native_fields: bool = False,
    cadence_rate: FrameRate | None = None,
    cadence_info: MediaInfo | None = None,
    video_format: VideoFormat = VideoFormat.HD_1080,
    keep_audio: bool = False,
    loudness: bool = False,
    copy_variant: str | None = None,
    subtitle_look: str | None = None,
    bitmap_subtitles: bool = False,
    subtitle_formats: bool = False,
    image_buttons: bool = False,
    popup: bool = False,
) -> Project:
    """The disc's project: two titles (three with an interlaced source, four with a source at
    twice the rate of the disc), three menus (main, chapters, language tests).

    ``stamp``: marker written at the bottom right of the main menu (the date it was made, to
    tell two test discs apart in front of the player). ``copy_bonus``: the bonus's video copied
    onto the disc as it is (``EncodingMode.REMUX``, experimental) — its file must then be
    encoded the way a Blu-ray wants it, as ``tools/make_qualification_disc.py --copy`` does.
    ``music``: played by the main menu, again and again (experimental; ``--music`` of the tool);
    the two other menus stay silent, and the "Langues (essais)" menu gets one more button, which
    chooses the second audio track then goes back to the main menu: does the movie still get
    that track once the music has played (test H7)?
    ``sources.interlaced`` (``--interlaced``): a third title, an interlaced source that the plan
    deinterlaces (``Deinterlace.AUTO``, the default), with its button in the "Langues (essais)"
    menu and, at its end, a jump back to that menu (``interlaced_info``: its analysis).
    ``native_fields`` (``--fields``, experimental): that title keeps the fields of its source and
    is written as 1080i (``Deinterlace.FIELDS``) on a disc at 25 frames per second (``FPS_25``:
    the sources made by the tool then run at that rate, the plan converts none).
    ``cadence_rate`` (``--cadence``, experimental): the disc is at 25 or 29.97 frames per second
    (movie and bonus too) and two more titles, a source at twice that rate (``sources.cadence``,
    analysed in ``cadence_info``) played twice with a button each in the "Langues (essais)" menu:
    the plan drops one picture in two of the first (``Deinterlace.AUTO``) and builds real fields
    from the second (``Deinterlace.FIELDS``). Six buttons: no music, no interlaced title, no bonus.
    ``video_format`` (``--video-format 720``, experimental, not tried on a player yet): the same
    disc as a 1280 x 720 disc at 50 pictures a second, its menus converted as the editor converts
    them (``core.menu_scaling``), its media made at that size and rate by the tool; alone too.
    ``keep_audio`` (``--keep-audio``, experimental, not tried on a player yet): the movie has two
    sound tracks more, a DTS 5.1 (track 3) and a lossless 5.1 (track 4), that the disc **keeps**
    (``AudioMode.KEEP``: the DTS copied, the other written as LPCM) instead of converting them to
    AC-3 (``film_info``: the analysis of a movie that has them, in that order). Alone too.
    ``loudness`` (``--loudness``, since 1.3.0, not tried on a player yet): every sound the disc
    encodes is brought to one level (``DiscSettings.normalize_loudness``; the AC-3 tracks that a
    disc copies are encoded again) and the main menu plays ``music``, which the tool makes at a
    level of its own (``qualification_loudness.LOUDNESS_LEVELS``). Alone too.
    ``copy_variant`` (``--copy FORMAT``, since 1.3.0): the bonus copied is of that row of the table
    of the copy (``qualification_copy.KEYS``), and so are the disc and its rate; ``copy_bonus`` is
    the first row (both is an error). The others are tried alone: the first goes on with a music
    and an interlaced source.
    ``subtitle_look``, ``bitmap_subtitles`` and ``subtitle_formats`` (``--subtitle-look low|high``,
    ``--bitmap-subtitles``, ``--subtitle-formats``; since 1.5.0, not tried on a player yet): a look
    of the subtitles, two picture tracks, four subtitle files (``sources.formats``); each alone,
    each in its module (``qualification_subtitles``, ``_bitmap``, ``_formats``).
    ``image_buttons`` (``--image-buttons``, since 2.2.0, not tried on a player yet): the six
    buttons of the main menu show pictures (``sources.buttons``); alone, in its own module.
    ``popup`` (``--popup``, since 2.4.0, experimental, tried on one player): the movie has
    the standard pop-up menu, the bonus none (``qualification_popup``). Alone too, but for 720p.
    """
    alone = any((music, sources.interlaced, cadence_rate, native_fields, keep_audio, loudness))
    copying = chosen(
        copy_bonus, copy_variant, alone=alone or video_format is not VideoFormat.HD_1080
    )
    copy_bonus = copying is not None  # from here on: whether the bonus is copied, of any format
    extras = music is not None or sources.interlaced is not None or copy_bonus
    if native_fields and sources.interlaced is None:
        raise ValueError("native_fields needs an interlaced source")
    if (cadence_rate is None) != (sources.cadence is None):
        raise ValueError("cadence needs the rate of the disc and a source at twice that rate")
    if cadence_rate is not None:
        if cadence_rate not in CADENCE_RATES:
            raise ValueError("cadence is 25 or 29.97 frames per second")
        if extras:
            raise ValueError("cadence does not go with music, an interlaced source or a copy")
    if video_format is VideoFormat.HD_720 and (extras or cadence_rate is not None):
        raise ValueError(
            "a 720p disc does not go with music, an interlaced source, a copy or a cadence"
        )
    if keep_audio:
        _check_keep_audio(film_info)
        if extras or cadence_rate is not None or video_format is VideoFormat.HD_720:
            raise ValueError(
                "a disc with its sound kept does not go with music, an interlaced source, a copy,"
                " a cadence or a 720p disc"
            )
    if loudness:
        if music is None:
            raise ValueError("loudness needs the music of the main menu")
        if (
            sources.interlaced is not None
            or copy_bonus
            or cadence_rate is not None
            or video_format is VideoFormat.HD_720
            or keep_audio
        ):
            raise ValueError(
                "a disc with its loudness set does not go with an interlaced source, a copy,"
                " a cadence, a 720p disc or a kept sound"
            )
    if popup and (
        alone or extras or subtitle_look or bitmap_subtitles or subtitle_formats or image_buttons
    ):
        raise ValueError(popups.REFUSED)
    project = Project.new("Disque d'essai BDStyler")
    project.disc.volume_label = VOLUME_LABEL
    project.disc.normalize_loudness = loudness
    if native_fields or cadence_rate is not None:
        project.disc.frame_rate = cadence_rate or FPS_25  # 1080i keeps 25; a cadence has its own

    film = _title(sources.film, film_info, FILM_NAME, spec.film_chapters)
    film.subtitle_tracks.insert(0, subtitle_file_track(sources.film_srt))  # FR = track 1
    if keep_audio:  # the sound of tracks 3 and 4 is kept as the source has it
        for position in KEPT_AUDIO:
            film.audio_tracks = with_audio_mode(
                film.audio_tracks, film.audio_tracks[position].stream_index, AudioMode.KEEP
            )
    bonus = _title(sources.bonus, bonus_info, BONUS_NAME, spec.bonus_chapters)
    if copy_bonus:
        bonus.encoding = EncodingMode.REMUX
    english = subtitle_file_track(sources.bonus_srt_en)
    english.default = True  # track 2 shown as soon as the bonus starts (test D3)
    bonus.subtitle_tracks = [subtitle_file_track(sources.bonus_srt), english]
    project.add_title(film)
    project.add_title(bonus)
    interlaced = None
    if sources.interlaced is not None:  # no chapter: the picture shows the time only
        interlaced = _title(sources.interlaced, interlaced_info, INTERLACED_NAME, ())
        if native_fields:
            interlaced.deinterlace = Deinterlace.FIELDS
        project.add_title(interlaced)
    doubled: list[Title] = []
    if sources.cadence is not None:  # the same source twice: the pictures dropped, the fields built
        for name in (CADENCE_DROPPED_NAME, CADENCE_FIELDS_NAME):
            doubled.append(_title(sources.cadence, cadence_info, name, ()))
        doubled[1].deinterlace = Deinterlace.FIELDS
        for title in doubled:
            project.add_title(title)

    main = project.menus[0]
    main.music = music
    chapters = Menu(name="Chapitres")
    languages = Menu(name="Langues (essais)")
    project.add_menu(chapters)
    project.add_menu(languages)
    film.end_action = Action(kind=ActionKind.JUMP_MENU)  # main menu
    bonus.end_action = Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)
    if interlaced is not None:
        interlaced.end_action = Action(kind=ActionKind.JUMP_MENU, menu_id=languages.id)
    for title in doubled:
        title.end_action = Action(kind=ActionKind.JUMP_MENU, menu_id=languages.id)

    play = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
    play_bonus = Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)
    to_main = Action(kind=ActionKind.JUMP_MENU)
    _fill_menu(
        main,
        "Disque d'essai BDStyler",
        "Flèches : se déplacer · OK : valider · grille : docs/QUALIFICATION.md",
        [
            ("Lire le film", [play]),
            (
                "Film en VO sous-titrée",
                [
                    Action(kind=ActionKind.SET_AUDIO, stream_number=2),
                    Action(kind=ActionKind.SET_SUBTITLE, stream_number=2),
                    play,
                ],
            ),
            ("Chapitres", [Action(kind=ActionKind.JUMP_MENU, menu_id=chapters.id)]),
            ("Bonus", [play_bonus]),
            ("Bonus sans sous-titres", [Action(kind=ActionKind.SET_SUBTITLE), play_bonus]),
            ("Langues (essais)", [Action(kind=ActionKind.JUMP_MENU, menu_id=languages.id)]),
        ],
    )
    main.elements.extend(qualification_menu.below_the_buttons(stamp))
    _fill_menu(
        chapters,
        "Chapitres du film",
        "Chaque bouton lance le film à ce chapitre : vérifiez le temps incrusté",
        [
            (
                chapter_label(number, start),
                [Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=number)],
            )
            for number, start in enumerate(spec.film_chapters, 1)
        ]
        + [("Retour au menu", [to_main])],
    )
    trials: list[tuple[str, list[Action]]] = [
        # choice made in a menu, then playback started from the main menu: does it hold?
        (
            "Sous-titres FR, puis menu",
            [Action(kind=ActionKind.SET_SUBTITLE, stream_number=1), to_main],
        ),
        ("Sous-titres coupés, puis menu", [Action(kind=ActionKind.SET_SUBTITLE), to_main]),
        # "audio only" before starting the movie: do the current subtitles survive?
        ("Film, audio 2 seul", [Action(kind=ActionKind.SET_AUDIO, stream_number=2), play]),
        ("Retour au menu", [to_main]),
    ]
    if music is not None:  # a track chosen here, then the main menu and its music: does it hold?
        trials.append(
            (AUDIO_THEN_MENU, [Action(kind=ActionKind.SET_AUDIO, stream_number=2), to_main])
        )
    if interlaced is not None:  # the last button of the menu (a sixth with the music)
        trials.append(
            (INTERLACED_NAME, [Action(kind=ActionKind.JUMP_TITLE, title_id=interlaced.id)])
        )
    for title in doubled:  # the last two buttons of the menu: the six it holds
        trials.append((title.name, [Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)]))
    _fill_menu(
        languages,
        "Langues — comportements à observer",
        "Chaque essai est décrit dans la grille (section E) : notez ce que fait la platine",
        trials,
    )
    if video_format is VideoFormat.HD_720:  # the menus were laid out for 1920 x 1080
        apply_video_format(project, video_format)
        project.disc.frame_rate = HD_720_RATE
    if popup:  # of the movie as it is on the disc: its tracks, its chapters, its size
        popups.configure(project)
    if copying is not None:
        configure(project, copying)
    if subtitle_look is not None:
        looks.configure(project, subtitle_look)
    if bitmap_subtitles:
        bitmaps.configure(project)
    if subtitle_formats:
        formats.add_files(project, sources.formats)
    if image_buttons:
        pictures.configure(project, sources.buttons)
    return project


def _check_keep_audio(info: MediaInfo | None) -> None:
    """The movie of ``--keep-audio`` has four sound tracks: the two of every disc, a DTS, a FLAC."""
    if info is None:
        raise ValueError("keep_audio needs the analysis of a movie that has four sound tracks")
    codecs = [stream.codec for stream in info.audio]
    if codecs[2:] != ["dts", "flac"]:
        raise ValueError(
            "keep_audio needs a movie whose sound tracks 3 and 4 are a DTS and a FLAC (found: "
            + (", ".join(codecs) or "none")
            + ")"
        )


def _title(path: Path, info: MediaInfo | None, name: str, chapter_times: Sequence[int]) -> Title:
    analysis = media_import.Analysis(path, info=info) if info is not None else None
    title = media_import.new_title(path, analysis)
    title.name = name
    title.chapters = [
        Chapter(time_ms=start * 1000, name=f"Chapitre {number}")
        for number, start in enumerate(chapter_times, 1)
    ]
    return title


#: Button layout: two columns of three (left/right and up/down arrows).
_COLUMNS = (240, 1060)
_ROWS = (330, 480, 630)
_BUTTON = (620, 110)


def _fill_menu(
    menu: Menu, heading: str, hint: str, buttons: Sequence[tuple[str, list[Action]]]
) -> None:
    menu.elements.append(ShapeElement(name="bandeau", rect=Rect(0, 0, 1920, 230), fill="#111827FF"))
    menu.elements.append(
        TextElement(
            name="titre",
            rect=Rect(120, 50, 1680, 100),
            text=heading,
            font=FontStyle(size=64, bold=True),
            align=TextAlign.CENTER,
        )
    )
    menu.elements.append(
        TextElement(
            name="aide",
            rect=Rect(120, 150, 1680, 56),
            text=hint,
            font=FontStyle(size=30),
            color="#CBD5E1FF",
            align=TextAlign.CENTER,
        )
    )
    if not 0 < len(buttons) <= len(_COLUMNS) * len(_ROWS):
        raise ValueError("A test menu has 1 to 6 buttons.")
    created: list[Button] = []
    for position, (label, actions) in enumerate(buttons):
        column, row = divmod(position, len(_ROWS))
        button = Button(
            name=label,
            label=label,
            rect=Rect(_COLUMNS[column], _ROWS[row], *_BUTTON),
            font=FontStyle(size=38, bold=True),
            actions=actions,
        )
        created.append(button)
    neighbors = auto_navigation(created)  # up/down within a column, left/right between them
    for button in created:
        button.navigation = neighbors[button.id]
    menu.elements.extend(created)
    menu.default_button_id = created[0].id
