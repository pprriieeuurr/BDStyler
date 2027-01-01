"""A DVDStyler project (``.dvds``) turned into a BDStyler project (EXPERIMENTAL, issue #27).

:func:`import_dvdstyler` reads the file (:mod:`bdstyler.core.dvdstyler_format`) and makes an
ordinary project, without a path: the titles (their video files and chapters), the menus (their
background, music, texts, pictures, shapes and buttons, drawn by
:mod:`bdstyler.core.dvdstyler_menus`) and where the buttons, the titles and the start of the disc
lead. :func:`apply_analyses` then gives the titles what the analysis of their videos says.
Everything that cannot be converted is listed in :attr:`DvdStylerImport.notes`; nothing is
dropped silently, and nothing of the file is run.

The structure of a DVD, as DVDStyler saves it: a ``vmgm`` (the menus of the whole disc) and
``titleset`` blocks, each with its menus and its titles; a title is a program chain (``pgc``) of
one video file or more (``vob``). A menu button says where it goes with the attributes of its
``action`` (``pgci``: even numbers are the menus of a domain, odd numbers its titles) or with
dvdauthor commands.
"""

from __future__ import annotations

import ntpath
import os
import posixpath
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final
from xml.etree import ElementTree

from bdstyler.bdmv.plan import normalize_volume_label
from bdstyler.core import media_import
from bdstyler.core.dvdstyler_format import (
    IMAGE_SUFFIXES,
    Command,
    CommandKind,
    DvdStylerError,
    integer,
    is_file,
    parse_commands,
    parse_time,
    read_document,
)
from bdstyler.core.dvdstyler_menus import DrawnButton, MenuDrawer, canvas_of
from bdstyler.core.languages import UNDETERMINED, guess_language, language_code
from bdstyler.core.locations import missing_files
from bdstyler.core.navigation import auto_navigation
from bdstyler.i18n import tr, trn
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    Action,
    ActionKind,
    Button,
    Chapter,
    DiscSettings,
    Menu,
    MenuMusic,
    Project,
    Rect,
    Severity,
    SubtitleTrack,
    Title,
    validate_project,
)
from bdstyler.subtitle_files import is_subtitle_file
from bdstyler.tasks import ToolError

__all__ = [
    "DVDSTYLER_BACKGROUNDS",
    "DvdStylerError",
    "DvdStylerImport",
    "apply_analyses",
    "import_dvdstyler",
    "video_paths",
]

#: Where DVDStyler keeps the backgrounds that it ships with, which a project names without a
#: folder.
DVDSTYLER_BACKGROUNDS: tuple[Path, ...] = (
    Path("C:/Program Files/DVDStyler/backgrounds"),
    Path("C:/Program Files (x86)/DVDStyler/backgrounds"),
    Path("/usr/share/dvdstyler/backgrounds"),
    Path("/usr/local/share/dvdstyler/backgrounds"),
    Path("/Applications/DVDStyler.app/Contents/share/dvdstyler/backgrounds"),
    Path("/Applications/DVDStyler.app/Contents/Resources/backgrounds"),
)

# What a project may hold at most: far beyond what a DVD can (99 titlesets and 99 titles).
_MAX_TITLESETS: Final = 99
_MAX_DVD_TITLES: Final = 999
_MAX_TITLES: Final = 500
_MAX_MENUS: Final = 200
_MAX_CHAPTERS: Final = 999
_MAX_NAME: Final = 200
_MAX_NOTES: Final = 500
#: Chapters closer than this are one.
_CHAPTER_GAP_MS: Final = 100
#: A start of the video this late or later is kept as a chapter (the DVD skipped what precedes).
_TRIM_MS: Final = 500
#: The protocols of ffmpeg: what names one is no file.
_PROTOCOLS: Final = frozenset(
    {"async", "bluray", "cache", "concat", "crypto", "data", "dvd", "fd", "file", "ftp", "gopher",
     "hls", "http", "https", "mmsh", "mmst", "pipe", "rtmp", "rtp", "rtsp", "sftp", "smb", "srt",
     "subfile", "tcp", "tls", "udp", "unix"}
)  # fmt: skip
_YES: Final = ("1", "on", "yes", "true")
#: The settings of the DVD that have no sense for a Blu-ray.
_DVD_SETTINGS: Final = ("audioFormat", "videoBitrate", "audioBitrate", "capacity")


@dataclass(kw_only=True)
class DvdStylerImport:
    """The project made from a DVDStyler project, and what could not be converted."""

    source: Path
    project: Project
    notes: list[str] = field(default_factory=list)
    #: The languages that the DVD gave the audio and the subtitle tracks of its titles, in their
    #: order, by title id: for the tracks that the videos do not name (:func:`apply_analyses`).
    audio_languages: dict[str, tuple[str, ...]] = field(default_factory=dict)
    subtitle_languages: dict[str, tuple[str, ...]] = field(default_factory=dict)
    #: The number (from 0) that each subtitle file of a title has among those that the DVD had for
    #: its video, those left out counted, by title id: ``subtitle_languages`` gives the files the
    #: languages that follow those of the subtitles of the video.
    subtitle_files: dict[str, tuple[int, ...]] = field(default_factory=dict)

    @property
    def is_empty(self) -> bool:
        """Nothing was found to import: neither a video nor a menu."""
        return not self.project.titles and not self.project.menus


def video_paths(project: Project) -> list[Path]:
    """The videos of the titles of ``project`` to analyze: those that are there, once each."""
    found = (title.source_path for title in project.titles)
    return list(dict.fromkeys(path for path in found if path is not None and is_file(path)))


def apply_analyses(imported: DvdStylerImport, analyses: Sequence[media_import.Analysis]) -> None:
    """Gives the titles of ``imported`` what the analyses of their videos (``analyses``, of
    :func:`video_paths`) say, measures the music and the videos of its menus, chooses the frame
    rate of the disc, and lists in the notes what does not fit: missing files, tracks, chapters,
    and the errors of the check of the project. ``imported.project`` may be replaced.
    """
    project = imported.project
    noted = set(imported.notes)

    def note(message: str) -> None:
        if message not in noted:
            noted.add(message)
            imported.notes.append(message)

    if any(analysis.tool_missing for analysis in analyses):
        note(
            tr(
                "ffprobe est introuvable : les vidéos n'ont pas été analysées. Indiquez son "
                "dossier dans les Préférences, puis analysez chaque vidéo."
            )
        )
    by_path = {analysis.path: analysis for analysis in analyses}
    for title in project.titles:
        source = title.source_path
        if source is None:
            continue
        if not is_file(source):
            message = tr("« {name} » : vidéo introuvable ({path}).")
            note(message.format(name=title.name, path=source))
            continue
        analysis = by_path.get(source)
        if analysis is None or analysis.info is None:
            if analysis is not None and not analysis.tool_missing:
                message = tr("« {name} » : analyse impossible ({error}).")
                note(message.format(name=title.name, error=analysis.error))
            continue
        for name, value in media_import.refreshed_fields(title, analysis.info).items():
            setattr(title, name, value)
        if removed := _drop_late_chapters(project, title):
            note(
                trn(
                    "« {name} » : {count} chapitre après la fin de la vidéo n'est pas repris.",
                    "« {name} » : {count} chapitres après la fin de la vidéo ne sont pas repris.",
                    removed,
                ).format(name=title.name, count=removed)
            )
    for title in project.titles:  # the subtitle files of a video not analyzed too
        _set_languages(
            title,
            imported.audio_languages.get(title.id, ()),
            imported.subtitle_languages.get(title.id, ()),
            imported.subtitle_files.get(title.id, ()),
        )
    videos = {title.source_path for title in project.titles}
    for path in missing_files(project):
        if path not in videos:
            note(tr("Fichier introuvable : {path}").format(path=path))
    _measure_menus(imported, note)
    project = imported.project
    rate = media_import.suggest_disc_frame_rate(project.titles, project.disc.video_format)
    if rate is not None:
        project.disc.frame_rate = rate
    if any(
        action.kind in (ActionKind.SET_AUDIO, ActionKind.SET_SUBTITLE)
        for menu in project.menus
        for button in menu.buttons()
        for action in button.actions
    ):
        note(
            tr(
                "Vérifiez les boutons qui choisissent le son ou les sous-titres : leurs numéros "
                "suivent l'ordre des pistes des vidéos."
            )
        )
    for issue in validate_project(project):
        if issue.severity is Severity.ERROR:
            note(issue.message)
    _trim_notes(imported.notes)


def _set_languages(
    title: Title, audio: Sequence[str], subtitles: Sequence[str], files: Sequence[int]
) -> None:
    """Gives the tracks that nothing names the languages of the DVD, in order. The DVD numbers
    the subtitle files after the subtitles of the video; ``files`` are their numbers among the
    files, from 0.
    """
    for track, language in zip(title.audio_tracks, audio, strict=False):
        if track.language == UNDETERMINED and (code := language_code(language)):
            track.language = code
    embedded = [track for track in title.subtitle_tracks if not track.is_file]
    external = [track for track in title.subtitle_tracks if track.is_file]
    numbers = [*range(len(embedded)), *(len(embedded) + number for number in files)]
    for number, subtitle in zip(numbers, [*embedded, *external], strict=False):
        language = subtitles[number] if number < len(subtitles) else ""
        if subtitle.language == UNDETERMINED and (code := language_code(language)):
            subtitle.language = code


def _drop_late_chapters(project: Project, title: Title) -> int:
    """Removes the chapters of ``title`` at or after its end, now that its length is known; a
    button that asked for one plays the title from its start. Returns how many were removed.
    """
    duration = title.duration_ms
    if not duration:
        return 0
    kept = [chapter for chapter in title.chapters if chapter.time_ms < duration]
    removed = len(title.chapters) - len(kept)
    if not removed:
        return 0
    title.chapters = kept
    actions = [project.first_play, *(each.end_action for each in project.titles)]
    actions += [a for menu in project.menus for button in menu.buttons() for a in button.actions]
    for action in actions:
        if (
            action.kind is ActionKind.PLAY_CHAPTER
            and action.title_id == title.id
            and action.chapter_number > len(kept)
        ):
            action.kind, action.chapter_number = ActionKind.JUMP_TITLE, 1
    return removed


def _measure_menus(imported: DvdStylerImport, note: Callable[[str], None]) -> None:
    """The length of the music and of the videos behind the menus."""
    project = imported.project
    for menu in project.menus:
        music = menu.music
        if music is None or not is_file(music.path):
            continue
        try:
            menu.music = media_import.keeping_fades(media_import.menu_music(music.path), music)
        except ToolError as exc:
            note(tr("« {menu} » : musique illisible ({error}).").format(menu=menu.name, error=exc))
    videos = [menu.background.video for menu in project.menus]
    imported.project = media_import.remeasured_videos(
        project, [video for video in videos if video is not None and is_file(video)]
    )


def _trim_notes(notes: list[str]) -> None:
    if len(notes) > _MAX_NOTES:
        others = len(notes) - _MAX_NOTES
        del notes[_MAX_NOTES:]
        message = trn("… et {count} autre remarque.", "… et {count} autres remarques.", others)
        notes.append(message.format(count=others))


# --------------------------------------------------------------------------- #
# Where the commands of the DVD lead
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class _MenuRef:
    domain: int  # -1: the VMGM, 0...: a titleset
    index: int


@dataclass(frozen=True, slots=True)
class _TitleRef:
    domain: int  # -1: the titles are numbered across all the titlesets
    index: int
    chapter: int = 0  # from 0, of the DVD title


@dataclass(frozen=True, slots=True)
class _PlayAll:
    domain: int  # -1: the titles are numbered across all the titlesets
    start: int = 0
    every: bool = False  # goes on with the titlesets after that of ``domain``


_Jump = _MenuRef | _TitleRef | _PlayAll


@dataclass(slots=True)
class _DvdTitle:
    """A title of the DVD (a program chain) and the titles that BDStyler makes of it, one a
    video file.
    """

    domain: int
    parts: list[Title] = field(default_factory=list)
    #: Where each chapter of the DVD title is: the part, and the chapter of that part (both from
    #: 0); ``None`` for a chapter of a video that was not converted.
    chapters: list[tuple[int, int] | None] = field(default_factory=list)
    #: The parts that start at a chapter of their own, the DVD skipping what precedes.
    trimmed: set[str] = field(default_factory=set)
    post: str | None = None
    name: str = ""


@dataclass(slots=True)
class _DvdButton:
    button: Button
    #: Its name in the project of DVDStyler, for the notes.
    ident: str
    settings: list[Action]
    jump: _Jump | None
    #: The label was "<title>": the name of the video that the button plays.
    names_title: bool = False


@dataclass(slots=True)
class _DvdMenu:
    domain: int
    entries: tuple[str, ...]
    element: ElementTree.Element | None  # its <menu>
    music: str  # of its video object, as written
    pre: list[Command]
    post: list[Command]
    pause: str
    has_buttons: bool
    onward: _Jump | None = None
    menu: Menu | None = None
    buttons: list[_DvdButton] = field(default_factory=list)


@dataclass(slots=True)
class _Domain:
    menus: list[_DvdMenu] = field(default_factory=list)
    titles: list[_DvdTitle] = field(default_factory=list)
    menu_aspect: str = ""


def import_dvdstyler(path: Path) -> DvdStylerImport:
    """The BDStyler project of the DVDStyler project ``path``; raises :class:`DvdStylerError`
    for a file that cannot be read or is not one. Its videos are not analyzed
    (:func:`apply_analyses`).
    """
    root = read_document(path)
    return _Importer(path.absolute(), root).run()


class _Importer:
    def __init__(self, source: Path, root: ElementTree.Element) -> None:
        self.source = source
        self.folder = source.parent
        self.root = root
        self.notes: list[str] = []
        self._noted: set[str] = set()
        #: -1: the VMGM, 0...: the titlesets.
        self.domains: dict[int, _Domain] = {}
        #: The titles of the DVD, of all titlesets in order, and what BDStyler makes of them.
        self.titles: list[_DvdTitle] = []
        self.parts: list[Title] = []
        self.names: set[str] = set()
        #: The title made of each video file, for the pictures of the buttons.
        self.sources: dict[Path, str] = {}
        self.audio_languages: dict[str, tuple[str, ...]] = {}
        self.subtitle_languages: dict[str, tuple[str, ...]] = {}
        self.subtitle_files: dict[str, tuple[int, ...]] = {}
        #: The main menu of the disc.
        self.top: _DvdMenu | None = None
        self.name = (root.get("name") or "").strip()[:_MAX_NAME] or source.stem

    def note(self, message: str) -> None:
        if message not in self._noted:
            self._noted.add(message)
            self.notes.append(message)

    def run(self) -> DvdStylerImport:
        vmgm = self.root.find("vmgm")
        titlesets = self.root.findall("titleset")
        if len(titlesets) > _MAX_TITLESETS:
            self.note(
                tr("Seuls les {limit} premiers titlesets sont repris.").format(limit=_MAX_TITLESETS)
            )
            del titlesets[_MAX_TITLESETS:]
        for index, titleset in enumerate(titlesets):
            self.domains[index] = _Domain()
            self._read_titles(index, titleset)
        for index, element in [(-1, vmgm), *enumerate(titlesets)]:
            self._read_menus(index, self.domains.setdefault(index, _Domain()), element)
        if any(self.root.get(name) for name in _DVD_SETTINGS):
            self.note(
                tr(
                    "Les réglages d'encodage du DVD (formats, débits, capacité) ne sont pas "
                    "repris : le projet a ceux de BDStyler, pour un Blu-ray."
                )
            )
        self._read_onward()
        self._choose_top()
        kept = self._kept_menus()
        self._name_menus(kept)
        drawer = MenuDrawer(
            self.name, note=self.note, find_file=self._menu_file, thumbnails=self.sources
        )
        for item in kept:
            self._convert_menu(item, drawer)
        self._resolve_buttons(kept)
        self._end_actions()
        first_play = self._first_play(vmgm)
        project = self._project(kept, first_play)
        if project.menus and not project.titles:
            self.note(tr("Aucune vidéo n'a été reprise : ajoutez-en avant de compiler le disque."))
        _trim_notes(self.notes)
        return DvdStylerImport(
            source=self.source,
            project=project,
            notes=self.notes,
            audio_languages=self.audio_languages,
            subtitle_languages=self.subtitle_languages,
            subtitle_files=self.subtitle_files,
        )

    def _project(self, kept: Sequence[_DvdMenu], first_play: Action) -> Project:
        menus = [item.menu for item in kept if item.menu is not None]
        top = self.top.menu if self.top is not None else None
        if top is not None:
            menus.remove(top)
            menus.insert(0, top)
        frame_rate = {"pal": FPS_25, "ntsc": FPS_29_97}.get(self._television_system(), FPS_23_976)
        return Project(
            name=self.name,
            disc=DiscSettings(
                volume_label=normalize_volume_label(self.name), frame_rate=frame_rate
            ),
            titles=list(self.parts),
            menus=menus,
            top_menu_id=top.id if top is not None else None,
            first_play=first_play,
        )

    def _television_system(self) -> str:
        """``pal`` or ``ntsc``, of the videos of the disc; "" when nothing says it."""
        for video in self.root.iter("video"):
            if (system := (video.get("format") or "").lower()) in ("pal", "ntsc"):
                return system
        for menu in self.root.iter("menu"):
            if (system := (menu.get("videoFormat") or "").lower()) in ("pal", "ntsc"):
                return system
        # the number of the format, which the versions 2 and 3 of the file stored lower
        value = integer(self.root.get("videoFormat"))
        if value is None:
            return ""
        value += {2: 2, 3: 1}.get(integer(self.root.get("format")) or 0, 0)
        return {2: "pal", 3: "ntsc"}.get(value, "")

    # -- titles ----------------------------------------------------------------
    def _read_titles(self, index: int, titleset: ElementTree.Element) -> None:
        titles = titleset.find("titles")
        if titles is None:
            return
        audio = tuple(each.get("lang", "") for each in titles.findall("audio"))
        subtitles = tuple(each.get("lang", "") for each in titles.findall("subpicture"))
        for number, pgc in enumerate(titles.findall("pgc"), start=1):
            if len(self.titles) >= _MAX_DVD_TITLES:
                self.note(
                    tr("Seuls les {limit} premiers titres sont repris.").format(
                        limit=_MAX_DVD_TITLES
                    )
                )
                return
            where = tr("Titre {number} du titleset {set}").format(number=number, set=index + 1)
            title = _DvdTitle(index)
            self.titles.append(title)
            self.domains[index].titles.append(title)
            self._read_title(title, pgc, where)
            for part in title.parts:
                if audio:
                    self.audio_languages[part.id] = audio
                if subtitles:
                    self.subtitle_languages[part.id] = subtitles

    def _read_title(self, title: _DvdTitle, pgc: ElementTree.Element, where: str) -> None:
        post = pgc.find("post")
        title.post = None if post is None else (post.text or "")
        for number, vob in enumerate(pgc.findall("vob")):
            self._read_vob(title, vob, first=number == 0, where=where)
        if not title.parts:
            self.note(tr("{where} : aucune vidéo, ce titre n'est pas repris.").format(where=where))
            return
        title.name = title.parts[0].name
        if len(title.parts) > 1:
            self.note(
                tr(
                    "« {name} » réunissait plusieurs vidéos : chacune devient un titre, qui "
                    "enchaîne sur le suivant."
                ).format(name=title.name)
            )
        for pre in pgc.findall("pre"):
            if command := " ".join((pre.text or "").split()):
                self.note(
                    tr(
                        "« {name} » : ses commandes avant la lecture ne sont pas reprises "
                        "({command})."
                    ).format(name=title.name, command=command[:80])
                )

    def _read_vob(
        self, title: _DvdTitle, vob: ElementTree.Element, *, first: bool, where: str
    ) -> None:
        times, explicit = self._chapter_times(vob, first=first, where=where)
        source = self._video_source(vob, where)
        if source is not None and len(self.parts) >= _MAX_TITLES:
            self.note(
                tr("Seules les {limit} premières vidéos sont reprises.").format(limit=_MAX_TITLES)
            )
            source = None
        if source is None:
            title.chapters.extend([None] * len(times))
            return
        part = Title(name=self._title_name(source.stem), source_path=source)
        self.sources.setdefault(source, part.id)
        self._title_settings(part, vob)
        self._title_subtitles(part, vob)
        start = parse_time(vob.get("startTime") or "0") or 0
        if 0 < start < _TRIM_MS:
            self._cut_not_applied(part.name)
            start = 0
        local = [0] if times else []
        if explicit or start:
            part.chapters, local = self._chapters(part.name, [start + time for time in times])
            if start and not part.chapters:
                part.chapters = [_chapter(1, start)]
        if start:
            if times and times[0] >= _CHAPTER_GAP_MS:  # a later video: no chapter of it at the cut
                self._cut_not_applied(part.name)  # so it is played whole
            else:
                title.trimmed.add(part.id)  # played from its first chapter, at the cut
                self.note(
                    tr(
                        "« {name} » : le DVD commençait à {time} ; la vidéo entière est gravée, "
                        "avec un chapitre à cet instant où mènent les boutons."
                    ).format(name=part.name, time=_clock(start))
                )
        index = len(title.parts)
        title.parts.append(part)
        self.parts.append(part)
        title.chapters.extend((index, each) for each in local)

    def _cut_not_applied(self, name: str) -> None:
        self.note(
            tr(
                "« {name} » : la coupe du début faite pour le DVD n'est pas appliquée ; la "
                "vidéo entière est gravée."
            ).format(name=name)
        )

    def _video_source(self, vob: ElementTree.Element, where: str) -> Path | None:
        """The video file of a ``vob``; ``None``, noted, when it is not one."""
        video = vob.find("video")
        written = vob.get("file") or (video.text if video is not None else "") or ""
        source = self._resolve(written, where=where)
        if vob.find("slideshow") is not None:
            self.note(tr("{where} : les diaporamas ne sont pas repris.").format(where=where))
            return None
        if source is None:
            self.note(tr("{where} : pas de vidéo utilisable.").format(where=where))
        elif source.suffix.lower() in IMAGE_SUFFIXES:
            self.note(
                tr("{where} : l'image fixe « {name} » n'est pas reprise comme vidéo.").format(
                    where=where, name=source.name
                )
            )
            return None
        return source

    def _title_name(self, stem: str) -> str:
        """``stem``, numbered if another title has it already."""
        base = stem.strip()[:_MAX_NAME] or tr("Titre")
        name, number = base, 2
        while name in self.names:
            name, number = f"{base} ({number})", number + 1
        self.names.add(name)
        return name

    def _chapter_times(
        self, vob: ElementTree.Element, *, first: bool, where: str
    ) -> tuple[list[int], bool]:
        """The starts of the DVD chapters of a video (ms, from its start), and whether the
        project listed any. The start of the first video of a title is always one.
        """
        cells = vob.findall("cell")
        if cells:
            written = [
                cell.get("start") or "0"
                for cell in cells
                if (cell.get("chapter") or "").lower() in _YES
            ]
        else:
            written = [each for each in (vob.get("chapters") or "").split(",") if each.strip()]
        times = [parse_time(each) for each in written[: _MAX_CHAPTERS * 2]]
        if any(time is None for time in times) or len(written) > _MAX_CHAPTERS * 2:
            self.note(tr("{where} : chapitres illisibles ignorés.").format(where=where))
        found = sorted(time for time in times if time is not None)
        if first and (not found or found[0] > 0):
            found.insert(0, 0)
        return found, bool(written)

    def _chapters(self, name: str, times: Sequence[int]) -> tuple[list[Chapter], list[int]]:
        """The chapters at ``times`` (sorted), those too close to another merged into it, and
        for each of ``times`` the number (from 0) of the chapter that it became.
        """
        kept: list[int] = []
        places: list[int] = []
        for time in times:
            time = 0 if time < _CHAPTER_GAP_MS else time
            if not kept or time - kept[-1] >= _CHAPTER_GAP_MS:
                if len(kept) < _MAX_CHAPTERS:
                    kept.append(time)
                else:
                    self.note(
                        tr("« {name} » : chapitres au-delà du {limit}e ignorés.").format(
                            name=name, limit=_MAX_CHAPTERS
                        )
                    )
            places.append(max(len(kept) - 1, 0))
        return [_chapter(number, time) for number, time in enumerate(kept, start=1)], places

    def _title_settings(self, part: Title, vob: ElementTree.Element) -> None:
        """Notes the settings of a video that BDStyler has no equivalent of."""
        cells = vob.findall("cell")
        lost = []
        if (parse_time(vob.get("recordingTime") or "0") or 0) > 0:
            lost.append(tr("la coupe de la fin"))
        if any((parse_time(vob.get(name) or "0") or 0) > 0 for name in ("fadeIn", "fadeOut")):
            lost.append(tr("les fondus"))
        if vob.find("crop") is not None or vob.find("pad") is not None:
            lost.append(tr("le recadrage et les bandes"))
        if (vob.get("videoFilters") or "").strip():
            lost.append(tr("les filtres vidéo"))
        if (vob.get("doNotTranscode") or "").lower() in _YES:
            lost.append(tr("la copie sans ré-encodage (BDStyler décide seul)"))
        if any((each.get("pause") or "").strip() not in ("", "0") for each in (vob, *cells)):
            lost.append(tr("les pauses"))
        if any((cell.text or "").strip() for cell in cells):
            lost.append(tr("les commandes attachées aux chapitres"))
        if lost:
            self.note(
                tr("« {name} » : réglages non repris : {settings}.").format(
                    name=part.name, settings=", ".join(lost)
                )
            )
        if any((audio.text or "").strip() for audio in vob.findall("audio")):
            self.note(
                tr(
                    "« {name} » : les pistes son venant d'un autre fichier ne sont pas reprises."
                ).format(name=part.name)
            )

    def _title_subtitles(self, part: Title, vob: ElementTree.Element) -> None:
        taken = []  # the numbers of the files taken, among all those of the video
        for number, textsub in enumerate(vob.findall("textsub")):
            written = textsub.get("filename") or (textsub.text or "")
            path = self._resolve(written, where=part.name)
            if path is None:
                continue
            if not is_subtitle_file(path):
                self.note(
                    tr(
                        "« {name} » : sous-titres « {file} » non repris (seuls les fichiers SRT, "
                        "ASS, SSA et WebVTT le sont)."
                    ).format(name=part.name, file=path.name)
                )
                continue
            forced = (textsub.get("force") or "").lower() in _YES
            part.subtitle_tracks.append(
                SubtitleTrack(
                    path=path,
                    language=guess_language(path),
                    label=path.name,
                    default=forced and not any(t.default for t in part.subtitle_tracks),
                    forced=forced,
                )
            )
            taken.append(number)
            if textsub.get("fontFamily") or textsub.get("fontsize"):
                self.note(
                    tr(
                        "La police des sous-titres de DVDStyler n'est pas reprise : réglez leur "
                        "apparence dans les paramètres du disque."
                    )
                )
        self.subtitle_files[part.id] = tuple(taken)

    # -- files -----------------------------------------------------------------
    def _resolve(self, written: str, *, where: str) -> Path | None:
        """The file that the project calls ``written``: as it is, from the folder of the
        project, or of the same name beside it (a project moved with its files).
        """
        text = written.strip()
        if text.lower().startswith("concat:"):
            text = text[len("concat:") :].split("|")[0].strip()
            self.note(
                tr(
                    "{where} : plusieurs fichiers mis bout à bout (concat) : seul le premier "
                    "est repris."
                ).format(where=where)
            )
        if not text:
            return None
        scheme = text.split(":", 1)[0].lower() if ":" in text else ""
        if "://" in text or scheme in _PROTOCOLS:
            self.note(
                tr("{where} : « {path} » est une adresse, pas un fichier : non repris.").format(
                    where=where, path=text[:_MAX_NAME]
                )
            )
            return None
        return self._locate(text)

    def _locate(self, text: str) -> Path:
        drive, rest = ntpath.splitdrive(text)
        if drive and rest[:1] in ("/", "\\"):  # a path of Windows, maybe read elsewhere
            path = Path(text) if os.name == "nt" else Path(text.replace("\\", "/"))
            name = ntpath.basename(text)
        elif text.startswith("/"):
            path, name = Path(text), posixpath.basename(text)
        else:
            path = self.folder / text
            if "\\" in text and not is_file(path):
                path = self.folder / text.replace("\\", "/")
            name = posixpath.basename(text.replace("\\", "/"))
        if not is_file(path) and name and is_file(self.folder / name):
            return self.folder / name
        return Path(os.path.normpath(path))

    def _menu_file(self, written: str, where: str) -> Path | None:
        """A picture, a video or a music of a menu; a bare name may be one of the backgrounds
        that DVDStyler ships with.
        """
        path = self._resolve(written, where=where)
        text = written.strip()
        if path is None or is_file(path) or not text or "/" in text or "\\" in text:
            return path
        for folder in DVDSTYLER_BACKGROUNDS:
            if is_file(folder / text):
                self.note(
                    tr(
                        "« {name} » est pris dans le dossier de DVDStyler : copiez-le à côté de "
                        "votre projet si vous désinstallez DVDStyler."
                    ).format(name=text)
                )
                return folder / text
        return path

    # -- menus -----------------------------------------------------------------
    def _read_menus(self, index: int, domain: _Domain, element: ElementTree.Element | None) -> None:
        menus = element.find("menus") if element is not None else None
        if menus is None:
            return
        video = menus.find("video")
        domain.menu_aspect = (video.get("aspect") or "") if video is not None else ""
        for pgc in menus.findall("pgc"):
            if sum(len(each.menus) for each in self.domains.values()) >= _MAX_MENUS:
                self.note(
                    tr("Seuls les {limit} premiers menus sont repris.").format(limit=_MAX_MENUS)
                )
                return
            domain.menus.append(self._read_menu(index, pgc))

    def _read_menu(self, index: int, pgc: ElementTree.Element) -> _DvdMenu:
        found: ElementTree.Element | None = None
        music = pause = ""
        pages = 0
        for vob in pgc.findall("vob"):
            menu = next(vob.iter("menu"), None)
            written = vob.get("file") or (vob.findtext("video") or "").strip()
            # a video of the menu that its drawing does not hold: an introduction, or an old one
            drawn = menu is not None and (
                menu.find("svg") is not None or written == menu.get("bgFile")
            )
            if written and not drawn:
                self.note(
                    tr("La vidéo « {path} » d'un menu n'est pas reprise.").format(
                        path=written[:_MAX_NAME]
                    )
                )
            if menu is None:
                continue
            pages += 1
            if found is None:
                found = menu
                pause = (vob.get("pause") or "").strip()
                audio = vob.find("audio")
                music = (audio.text or "") if audio is not None else ""
        if pages > 1:
            self.note(tr("Un menu en plusieurs pages vidéo : seule la première est reprise."))
        pre = parse_commands(pgc.findtext("pre") or "")
        post = parse_commands(pgc.findtext("post") or "")
        has_buttons = found is not None and found.find("button") is not None
        entries = tuple(
            entry.strip().lower() for entry in (pgc.get("entry") or "").split(",") if entry.strip()
        )
        return _DvdMenu(index, entries, found, music, pre, post, pause, has_buttons)

    def _read_onward(self) -> None:
        """Where the menus without a button lead, once all the menus are read."""
        for item in self._all_menus():
            if item.has_buttons:
                continue
            for command in (*item.post, *item.pre):
                if command.kind in (CommandKind.MENU, CommandKind.TITLE):
                    item.onward = self._command_ref(command, item.domain)
                    break

    def _menu_at(self, ref: _MenuRef) -> _DvdMenu | None:
        domain = self.domains.get(ref.domain)
        if domain is None or not 0 <= ref.index < len(domain.menus):
            return None
        return domain.menus[ref.index]

    def _entry(self, domain: int, entry: str) -> _MenuRef:
        """The menu of a domain that has the entry ``entry``, else its first one; the title menu
        for a titleset without menus.
        """
        if entry == "title" or (domain in self.domains and not self.domains[domain].menus):
            domain, entry = -1, "title"
        menus = self.domains[domain].menus if domain in self.domains else []
        index = next((i for i, menu in enumerate(menus) if entry in menu.entries), 0)
        return _MenuRef(domain, index)

    def _all_menus(self) -> list[_DvdMenu]:
        return [menu for index in sorted(self.domains) for menu in self.domains[index].menus]

    def _follow(self, menu: _DvdMenu) -> _DvdMenu | _Jump:
        """Where a jump to ``menu`` leads: a menu without a button is left out for what it
        leads to.
        """
        seen: set[int] = set()
        while not menu.has_buttons and menu.onward is not None and id(menu) not in seen:
            seen.add(id(menu))
            if not isinstance(menu.onward, _MenuRef):
                return menu.onward
            target = self._menu_at(menu.onward)
            if target is None:
                break
            menu = target
        return menu

    def _choose_top(self) -> None:
        """The main menu: the title menu of the VMGM, else its first menu, else the root menu
        of a titleset, else the first menu; one that leads elsewhere gives its place to the menu
        it leads to.
        """
        vmgm = self.domains[-1].menus
        titlesets = [menu for menu in self._all_menus() if menu.domain >= 0]
        preferred = [
            *(menu for menu in vmgm if "title" in menu.entries),
            *vmgm,
            *(menu for menu in titlesets if "root" in menu.entries),
            *titlesets,
        ]
        if not preferred:
            return
        followed = self._follow(preferred[0])
        if isinstance(followed, _DvdMenu):
            self.top = followed
        else:  # the first menu leads to a video: the next one that stays is the main menu
            self.top = next((menu for menu in preferred if self._follow(menu) is menu), None)

    def _kept_menus(self) -> list[_DvdMenu]:
        kept = []
        for menu in self._all_menus():
            if self._follow(menu) is menu:
                kept.append(menu)
            else:
                self.note(
                    tr(
                        "Un menu sans bouton (une introduction, par exemple) n'est pas repris : "
                        "ce qui y menait va directement à sa suite."
                    )
                )
        return kept

    def _name_menus(self, kept: Sequence[_DvdMenu]) -> None:
        number = 1
        for item in kept:
            if item is self.top:
                name = tr("Menu principal")
            else:
                number += 1
                name = tr("Menu {number}").format(number=number)
            item.menu = Menu(name=name)

    def _convert_menu(self, item: _DvdMenu, drawer: MenuDrawer) -> None:
        menu = item.menu
        assert menu is not None
        self._menu_commands(item)
        if item.element is not None:
            aspects = (self.domains[item.domain].menu_aspect, self.root.get("aspectRatio"))
            canvas = canvas_of(item.element, aspects, self._television_system())
            self._wire(item, drawer.draw(menu, item.element, canvas))
        if item.music.strip():
            path = self._menu_file(item.music, menu.name)
            if path is not None:
                menu.music = MenuMusic(path=path)
        if not item.buttons:
            self._add_way_out(item)

    def _menu_commands(self, item: _DvdMenu) -> None:
        name = item.menu.name if item.menu is not None else ""
        lost = [
            command.text
            for command in item.pre
            if command.kind not in (CommandKind.BUTTON, CommandKind.CELL)
        ]
        if lost:
            self.note(
                tr("« {menu} » : commandes du menu non reprises ({commands}).").format(
                    menu=name, commands="; ".join(lost)[:200]
                )
            )
        if any(command.kind is not CommandKind.CELL for command in item.post):
            self.note(
                tr("« {menu} » : l'enchaînement à la fin du menu n'est pas repris.").format(
                    menu=name
                )
            )
        if item.pause and item.pause.lower() != "inf" and (parse_time(item.pause) or 0) > 0:
            self.note(
                tr("« {menu} » : la durée d'affichage limitée du menu n'est pas reprise.").format(
                    menu=name
                )
            )

    def _wire(self, item: _DvdMenu, drawn: Sequence[DrawnButton]) -> None:
        """Gives the buttons of a menu what they do, their arrow keys, and the menu its default
        button.
        """
        menu = item.menu
        assert menu is not None
        ids: dict[str, str] = {}
        for each in drawn:
            if each.button is None:
                continue
            ident = each.element.get("id", "")
            where = tr("« {menu} », bouton « {name} »").format(menu=menu.name, name=ident)
            settings, jump = self._action(each.element.find("action"), item, where)
            item.buttons.append(_DvdButton(each.button, ident, settings, jump, each.names_title))
            ids[ident] = each.button.id
        navigation = auto_navigation([each.button for each in item.buttons])
        for each in drawn:
            button = each.button
            if button is None:
                continue
            button.navigation = navigation[button.id]
            direction = each.element.find("direction")
            if direction is None:
                continue
            for side in ("up", "down", "left", "right"):
                written = (direction.get(side) or "").strip()
                if not written:
                    continue
                target = ids.get(written)
                if target is None:
                    self.note(
                        tr(
                            "« {menu} » : une touche fléchée menait à un bouton absent ; "
                            "BDStyler calcule sa destination à la place."
                        ).format(menu=menu.name)
                    )
                    continue
                setattr(button.navigation, side, None if target == button.id else target)
        # "button = n * 1024" before the menu chooses the n-th button, in the order of the DVD
        chosen = next(
            (
                command.number // 1024
                for command in item.pre
                if command.kind is CommandKind.BUTTON and command.number is not None
            ),
            0,
        )
        default = drawn[chosen - 1].button if 0 < chosen <= len(drawn) else None
        if default is None and item.buttons:
            default = item.buttons[0].button
        menu.default_button_id = default.id if default is not None else None

    def _add_way_out(self, item: _DvdMenu) -> None:
        """A menu without a button cannot be compiled: it gets one."""
        menu = item.menu
        assert menu is not None
        first = next((title for title in self.titles if title.parts), None)
        button = Button(rect=Rect(780, 900, 360, 90))
        if item is self.top and first is not None:
            button.label = tr("Lire")
            added = _DvdButton(button, "", [], _TitleRef(-1, self._global_index(first)))
        else:
            button.label = tr("Retour")
            added = _DvdButton(button, "", [Action(kind=ActionKind.JUMP_MENU)], None)
        item.buttons.append(added)
        menu.elements.append(button)
        menu.default_button_id = button.id
        self.note(
            tr("« {menu} » n'avait pas de bouton : BDStyler en ajoute un (« {label} »).").format(
                menu=menu.name, label=button.label
            )
        )

    def _global_index(self, title: _DvdTitle) -> int:
        return next(i for i, each in enumerate(self.titles) if each is title)

    # -- what the buttons do ---------------------------------------------------
    def _action(
        self, action: ElementTree.Element | None, item: _DvdMenu, where: str
    ) -> tuple[list[Action], _Jump | None]:
        """The tracks that a button chooses, and where it goes (``None``: nowhere)."""
        if action is None:
            return [], self._current(item)
        settings: list[Action] = []
        audio = integer(action.get("audio"))
        if audio is not None and 0 <= audio < 32:
            settings.append(Action(kind=ActionKind.SET_AUDIO, stream_number=audio + 1))
        subtitle = integer(action.get("subtitle"))
        if subtitle is not None and 0 <= subtitle <= 32:
            settings.append(Action(kind=ActionKind.SET_SUBTITLE, stream_number=subtitle or None))
        commands = parse_commands(action.text)
        if commands:
            return self._command_action(commands, settings, item.domain, where)
        domain = integer(action.get("tsi"))
        domain = item.domain if domain is None else domain
        pgci = integer(action.get("pgci"))
        if pgci is not None and pgci >= 0:
            if pgci % 2:
                # DVDStyler writes its two flags apart: playAllTitlesets only widens playAll
                if (action.get("playAll") or "").lower() in _YES:
                    every = (action.get("playAllTitlesets") or "").lower() in _YES
                    return settings, _PlayAll(domain, pgci // 2, every)
                chapter = integer(action.get("chapter")) or 0
                return settings, _TitleRef(domain, pgci // 2, max(chapter, 0))
            return settings, _MenuRef(domain, pgci // 2)
        entry = (action.get("entry") or "").strip().lower()
        if entry:
            return settings, self._entry(domain, entry)
        if action.get("tsi") is not None:
            return settings, self._entry(domain, "title" if domain < 0 else "root")
        # nothing said: the menu starts again, unless the button only chooses tracks
        return settings, None if settings else self._current(item)

    def _current(self, item: _DvdMenu) -> _MenuRef:
        menus = self.domains[item.domain].menus
        return _MenuRef(item.domain, next(i for i, menu in enumerate(menus) if menu is item))

    def _command_action(
        self, commands: Sequence[Command], settings: list[Action], domain: int, where: str
    ) -> tuple[list[Action], _Jump | None]:
        jump: _Jump | None = None
        lost = []
        resumes = []
        for command in commands:
            value = command.number
            if command.kind is CommandKind.AUDIO and value is not None and value < 32:
                settings.append(Action(kind=ActionKind.SET_AUDIO, stream_number=value + 1))
            elif command.kind is CommandKind.SUBTITLE and value is not None and value < 96:
                track = value - 63 if value >= 64 else None
                settings.append(Action(kind=ActionKind.SET_SUBTITLE, stream_number=track))
            elif command.kind in (CommandKind.TITLE, CommandKind.MENU) and jump is None:
                jump = self._command_ref(command, domain)
            elif command.kind is CommandKind.RESUME:
                resumes.append(command.text)
            else:
                lost.append(command.text)
        if jump is None and resumes:  # where the button goes, when it goes nowhere else
            settings.append(Action(kind=ActionKind.RESUME))
        else:
            lost.extend(resumes)
        if lost:
            self.note(
                tr("{where} : commandes non reprises ({commands}).").format(
                    where=where, commands="; ".join(lost)[:200]
                )
            )
        return settings, jump

    def _command_ref(self, command: Command, domain: int) -> _Jump:
        """Where a ``jump`` or ``call`` command to a title or a menu goes, from ``domain``."""
        target = domain if command.domain is None else command.domain
        if command.kind is CommandKind.TITLE:
            chapter = max((command.chapter or 1) - 1, 0)
            return _TitleRef(target, max((command.number or 1) - 1, 0), chapter)
        if command.entry:
            return self._entry(target, command.entry)
        if command.number is None:
            return self._entry(target, "title" if target < 0 else "root")
        return _MenuRef(target, max(command.number - 1, 0))

    # -- targets ---------------------------------------------------------------
    def _titles_of(self, domain: int) -> list[_DvdTitle]:
        """The titles that a titleset numbers; -1: those of the whole disc."""
        if domain < 0:
            return self.titles
        found = self.domains.get(domain)
        return found.titles if found is not None else []

    def _jump(self, jump: _Jump, where: str) -> Action | None:
        """The action that goes where ``jump`` does; ``None``, noted, when that is missing."""
        if isinstance(jump, _MenuRef):
            item = self._menu_at(jump)
            if item is None:
                self._missing(where)
                return None
            followed = self._follow(item)
            if not isinstance(followed, _DvdMenu):
                return self._jump(followed, where)
            assert followed.menu is not None
            menu_id = None if followed is self.top else followed.menu.id
            return Action(kind=ActionKind.JUMP_MENU, menu_id=menu_id)
        if isinstance(jump, _PlayAll):
            titles = self._play_all(jump)
            if not titles:
                self._missing(where)
                return None
            if len(titles) == 1:  # one title of the DVD: its videos go on to one another already
                return _start(titles[0], 0)
            videos = [(each, part) for each in titles for part in each.parts]
            for each, part in videos:
                if part.id in each.trimmed:  # a list plays each video from its start
                    self.note(
                        tr(
                            "« {name} » : avec « Tout lire », la vidéo est lue depuis son début, "
                            "y compris la partie que le DVD sautait."
                        ).format(name=part.name)
                    )
            return Action(kind=ActionKind.PLAY_TITLES, title_ids=[part.id for _, part in videos])
        titles = self._titles_of(jump.domain)
        title = titles[jump.index] if 0 <= jump.index < len(titles) else None
        if title is None or not title.parts:
            self._missing(where)
            return None
        if jump.chapter == 0:
            return _start(title, 0)
        place = title.chapters[jump.chapter] if jump.chapter < len(title.chapters) else None
        if place is None:
            self.note(
                tr(
                    "{where} : le chapitre {number} de « {title} » n'existe pas ; la lecture part "
                    "du début."
                ).format(where=where, number=jump.chapter + 1, title=title.name)
            )
            return _start(title, 0)
        index, chapter = place
        part = title.parts[index]
        if chapter < len(part.chapters) and part.chapters[chapter].time_ms:
            return Action(
                kind=ActionKind.PLAY_CHAPTER, title_id=part.id, chapter_number=chapter + 1
            )
        return _start(title, index)

    def _missing(self, where: str) -> None:
        self.note(
            tr("{where} : la cible n'existe pas, l'action n'est pas reprise.").format(where=where)
        )

    def _play_all(self, jump: _PlayAll) -> list[_DvdTitle]:
        """From the title targeted to the last one of its titleset, or of the disc."""
        titles, start = self._titles_of(jump.domain), jump.start
        if jump.every and jump.domain >= 0 and start < len(titles):
            titles, start = self.titles, self._global_index(titles[start])
        return [title for title in titles[start:] if title.parts]

    def _resolve_buttons(self, kept: Sequence[_DvdMenu]) -> None:
        parts = {part.id: part for part in self.parts}
        for item in kept:
            menu = item.menu
            assert menu is not None
            for each in item.buttons:
                button = each.button
                actions = list(each.settings)
                if each.jump is not None:
                    where = tr("« {menu} », bouton « {name} »").format(
                        menu=menu.name, name=each.ident or button.label
                    )
                    action = self._jump(each.jump, where)
                    if action is not None:
                        actions.append(action)
                button.actions = actions
                if each.names_title:
                    self._name_after_title(button, parts)

    def _name_after_title(self, button: Button, parts: dict[str, Title]) -> None:
        """A label "<title>" shows the name of the video that the button plays, the first one of
        those that it plays in turn.
        """
        played = next((parts[ids[0]] for a in button.actions if (ids := a.played_titles())), None)
        if played is not None and button.label == "<title>":
            button.name_title_id = played.id
        button.label = button.label.replace("<title>", played.name if played else self.name)

    # -- what follows a title ----------------------------------------------------
    def _end_actions(self) -> None:
        """What follows each title: the next video of its DVD title, then what its ``post``
        says.
        """
        #: The menus with a button that plays each video, by its title id: alone, or in turn
        #: with others ("play all").
        leading: dict[str, list[str]] = {}
        in_turn: dict[str, list[str]] = {}
        for item in self._all_menus():
            if item.menu is None:
                continue
            actions = [a for b in item.menu.buttons() for a in b.actions]
            for title_id in dict.fromkeys(a.title_id for a in actions if a.title_id is not None):
                leading.setdefault(title_id, []).append(item.menu.id)
            for title_id in dict.fromkeys(each for a in actions for each in a.title_ids):
                in_turn.setdefault(title_id, []).append(item.menu.id)
        titles = [title for title in self.titles if title.parts]
        # a "play all" button counts only for the titles that no button of their own plays
        for title in titles:
            if not any(part.id in leading for part in title.parts):
                leading.update((part.id, in_turn.get(part.id, [])) for part in title.parts)
        for position, title in enumerate(titles):
            for index, part in enumerate(title.parts[:-1]):
                part.end_action = _start(title, index + 1)
            following = titles[position + 1] if position + 1 < len(titles) else None
            title.parts[-1].end_action = self._end_of(title, following, leading)

    def _end_of(
        self, title: _DvdTitle, following: _DvdTitle | None, leading: dict[str, list[str]]
    ) -> Action:
        post = title.post
        if post is None:  # the default of the project
            post = {1: "call menu entry root;", 2: "jump next title;"}.get(
                integer(self.root.get("defPostCommand")) or 0, "call last menu;"
            )
        commands = parse_commands(post)
        stop = Action(kind=ActionKind.NONE)
        has_menu = self.top is not None
        where = tr("Fin de « {title} »").format(title=title.name)
        action: Action | None = None
        lost = []
        for command in commands:
            if action is not None:
                lost.append(command.text)
            elif command.kind is CommandKind.LAST_MENU:
                action = self._last_menu(title, leading) if has_menu else stop
            elif command.kind is CommandKind.MENU:
                ref = self._command_ref(command, title.domain)
                action = self._jump(ref, where) if has_menu else stop
            elif command.kind is CommandKind.TITLE:
                action = self._jump(self._command_ref(command, title.domain), where)
            elif command.kind is CommandKind.NEXT_TITLE:
                if following is not None:
                    action = _start(following, 0)
                else:
                    action = Action(kind=ActionKind.JUMP_MENU) if has_menu else stop
            elif command.kind in (CommandKind.CHAPTER, CommandKind.CELL):
                action = _start(title, 0)
            elif command.kind is CommandKind.EXIT:
                action = stop
            else:
                lost.append(command.text)
        if lost:
            self.note(
                tr("{where} : commandes non reprises ({commands}).").format(
                    where=where, commands="; ".join(lost)[:200]
                )
            )
        if action is not None:
            return action
        if commands and has_menu:
            return Action(kind=ActionKind.JUMP_MENU)
        return stop

    def _last_menu(self, title: _DvdTitle, leading: dict[str, list[str]]) -> Action:
        """The DVD goes back to the menu last shown: that which leads to ``title`` when there is
        only one, else the main menu.
        """
        menus = list(
            dict.fromkeys(menu for part in title.parts for menu in leading.get(part.id, ()))
        )
        top = self.top.menu if self.top is not None else None
        if len(menus) == 1 and (top is None or menus[0] != top.id):
            return Action(kind=ActionKind.JUMP_MENU, menu_id=menus[0])
        if len(menus) > 1:
            self.note(
                tr(
                    "Le DVD revient au dernier menu affiché : à la fin d'une vidéo proposée par "
                    "plusieurs menus, le Blu-ray revient au menu principal."
                )
            )
        return Action(kind=ActionKind.JUMP_MENU)

    # -- the start of the disc ---------------------------------------------------
    def _first_play(self, vmgm: ElementTree.Element | None) -> Action:
        fpc = (vmgm.findtext("fpc") or "") if vmgm is not None else ""
        lost = []
        action: Action | None = None
        for command in parse_commands(fpc):
            if action is None and command.kind in (CommandKind.TITLE, CommandKind.MENU):
                action = self._jump(self._command_ref(command, -1), tr("Lancement du disque"))
            else:
                lost.append(command.text)
        if lost:
            self.note(
                tr("Lancement du disque : commandes non reprises ({commands}).").format(
                    commands="; ".join(lost)[:200]
                )
            )
        if action is not None:
            return action
        if self.top is not None:
            return Action(kind=ActionKind.JUMP_MENU)
        first = next((title for title in self.titles if title.parts), None)
        return _start(first, 0) if first is not None else Action(kind=ActionKind.JUMP_MENU)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _start(title: _DvdTitle, index: int) -> Action:
    """Plays the video ``index`` of a DVD title from where the DVD started it."""
    part = title.parts[index]
    if part.id in title.trimmed:
        return Action(kind=ActionKind.PLAY_CHAPTER, title_id=part.id, chapter_number=1)
    return Action(kind=ActionKind.JUMP_TITLE, title_id=part.id)


def _chapter(number: int, time_ms: int) -> Chapter:
    return Chapter(time_ms=time_ms, name=tr("Chapitre {number}").format(number=number))


def _clock(milliseconds: int) -> str:
    """``H:MM:SS``."""
    seconds = milliseconds // 1000
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"
