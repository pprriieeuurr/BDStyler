"""Orchestration of the compilation: project → disc folder (``BDMV/``) → ISO image.

This is the interface's only door to ``bdmv`` and ``encoders`` for compiling. Three stages,
because the rasterization of the menus goes through Qt (interface thread) while the encoding
must run in a worker thread:

1. :func:`assess` (when the "Compile" dialog opens, instantaneous): can the project be
   burned, what is missing, what will be degraded, how much room may it take, at what rate is
   the video fitted to the disc? :func:`suggest_outputs` and :func:`check_outputs` propose and
   check the output paths, :func:`check_space` their free space, :func:`video_outlook` says how
   the movies will be encoded and :func:`size_outlook` whether the disc chosen holds them;
   :func:`disc_usage` is the light form of it for the size gauge of the main window: the same
   sizes, taken from the plan alone (no tool, no file is looked at), with the words of
   :func:`usage_lines`;
2. :func:`prepare` (interface thread, fast): checks everything again, translates the project
   into a plan and has the menu images produced by the ``render_assets`` callback
   (``gui.menu_raster``) in a temporary folder. The resulting :class:`CompileJob` only
   contains immutable data: the project can be modified afterwards without affecting the
   compilation in progress;
3. :func:`execute` (worker thread, long): produces the PGS subtitle streams (extraction of
   the video's text tracks, reading of the subtitle files, rendering of the screens by the
   ``render_subtitles`` callback — ``gui.subtitle_raster``, usable outside the interface
   thread —, writing by ``bdmv.pgs``), writes the disc folder then, if requested, the ISO
   image, reporting its progress and stopping on request.

:func:`execute` does not raise for expected failures (tool error, cancellation, disk full):
it returns a :class:`CompileReport` whose message is addressed to the user. It **cleans up
what it created**: nothing remains of a failed or canceled disc write, nor of an unfinished
ISO image, folders marked "read-only" included (:mod:`bdstyler.files`). What cannot be erased
all the same (a file still open…) is named in the message, never passed over in silence. An
ISO image that fails *after* a complete folder leaves that folder in place —
hours of encoding are never thrown away for an image problem; an image that would not find
room enough is not even started. No file that does not come from it is ever deleted. Once
the folder is written, its real size is compared with the disc chosen, and with a BD-50.
"""

from __future__ import annotations

import contextlib
import shutil
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path

from bdstyler.bdmv import (
    BdmvWriter,
    DiscPlan,
    PlanError,
    WriteOptions,
    compile_project,
    normalize_volume_label,
)
from bdstyler.bdmv.audio_chain import audio_bps
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter, fold_room, max_video_bps
from bdstyler.bdmv.capacity import (
    BD25_BYTES,
    BD50_BYTES,
    DVD5_BYTES,
    DVD9_BYTES,
    Content,
    image_size,
    measure,
)
from bdstyler.bdmv.pgs import Display, PgsError
from bdstyler.bdmv.plan import SubtitlePlan, SubtitleSource, TitlePlan
from bdstyler.bdmv.slideshow_clip import work_bytes
from bdstyler.core.bitmap_subtitles import produce as produce_bitmap_subtitles
from bdstyler.core.button_pictures import missing_button_pictures
from bdstyler.core.subtitle_look import InstalledFonts, font_note, subtitle_style
from bdstyler.core.subtitle_reading import track_cues
from bdstyler.core.subtitle_streams import not_drawn, write_displays
from bdstyler.core.thumbnails import thumbnail_warnings
from bdstyler.encoders.ffmpeg import extract_text_subtitles
from bdstyler.encoders.ffprobe import PictureDelay, probe_delay
from bdstyler.encoders.iso import IsoBackend, IsoResult, UdfkitBackend
from bdstyler.files import remove_all, remove_empty_folder, remove_tree
from bdstyler.i18n import format_rate, format_size, join_list, tr, trn
from bdstyler.models import (
    BackgroundKind,
    DiscSettings,
    DiscType,
    ImageElement,
    Project,
    VideoQuality,
)
from bdstyler.subtitles import Block, Picture, SubtitleError, SubtitleStyle, screens
from bdstyler.tasks import CancelCheck, OperationCancelled, ProgressCallback, TaskContext, ToolError

__all__ = [
    "Assessment",
    "BdmvWriter",  # re-exported: the interface only knows this module
    "CompileJob",
    "CompileReport",
    "CompileSettings",
    "DiscUsage",
    "InstalledFonts",  # re-exported with ``subtitle_style``: the look of the subtitles is theirs
    "IsoBackend",
    "IsoResult",
    "Outcome",
    "PipelineError",
    "ReadablePicture",
    "RenderAssets",
    "RenderSubtitles",
    "UsageLevel",
    "assess",
    "capacity_caution",
    "check_outputs",
    "check_space",
    "default_iso_backend",
    "default_writer",
    "disc_label",
    "disc_usage",
    "execute",
    "format_duration",
    "prepare",
    "size_outlook",
    "subtitle_style",
    "suggest_outputs",
    "usage_lines",
    "video_outlook",
]

#: Produces the menu images the plan names, in the given folder (Qt: interface thread).
RenderAssets = Callable[[Project, DiscPlan, Path], object]
#: Renders a subtitle screen as an image; called from the worker thread (see the module).
RenderSubtitles = Callable[[Sequence[Block], SubtitleStyle], Picture | None]
#: Says whether a picture of the menus can be read by what will draw it (``gui.qt_utils``):
#: one that cannot is announced, as a missing one is, instead of a disc burned without it.
ReadablePicture = Callable[[Path], bool]

#: Share of the progress reserved for the disc folder when an ISO image follows.
_WRITE_SHARE = 0.90
#: Share of the progress for subtitles to render (extraction, rendering, PGS writing), if any.
_SUBTITLE_SHARE = 0.05
#: Rendering: one report (hence one cancellation point) every N screens.
_REPORT_EVERY = 10
#: Files and folders that a disc write creates in the output folder.
_DISC_ENTRIES = ("BDMV", "CERTIFICATE")
_WORK_PREFIX = ".bdstyler-work"
#: Files that an ISO image leaves next to it (``udfkit``: checksum and manifest).
_ISO_SIDECARS = (".sha256", ".manifest.json")
#: Room for those two files (a checksum, a line for each file of the disc).
_ISO_SIDECAR_BYTES = 1_000_000
_MAX_SUGGESTIONS = 999
#: Room of each disc, its sectors to the byte: what the size of the disc is compared with.
_DISC_ROOM = {
    DiscType.BD25: BD25_BYTES,
    DiscType.BD50: BD50_BYTES,
    DiscType.DVD5: DVD5_BYTES,
    DiscType.DVD9: DVD9_BYTES,
}
#: The disc of the same kind that holds more, to propose when a disc of one layer is too small.
_BIGGER = {DiscType.BD25: DiscType.BD50, DiscType.DVD5: DiscType.DVD9}
#: Below it, a high definition picture visibly suffers: the quality floor of ``bdmvkit.plan``.
_FLOOR_BPS = 6_000_000
#: Share of the room of the disc past which the gauge turns to caution. It is where the display
#: changes, not a safety margin: a disc filled to its capacity has never been burned.
_TIGHT = 0.90


def default_writer() -> BdmvWriter:
    """Default BDMV folder writer (``bdmvkit``, only imported when writing)."""
    return BdmvkitWriter()


def default_iso_backend() -> IsoBackend:
    """Default ISO image maker (``udfkit``: UDF 2.50 with metadata, read back)."""
    return UdfkitBackend()


# --------------------------------------------------------------------------- #
# Before compiling
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Assessment:
    """What is known about a project before compiling it."""

    plan: DiscPlan | None  # ``None``: the project cannot be compiled
    errors: tuple[str, ...]  # blocking for the disc
    warnings: tuple[str, ...]  # announced degradations (never blocking), however encoded
    iso_errors: tuple[str, ...] = ()  # blocking only if an ISO image is requested
    #: Most room the disc may take (bytes, file system included); ``None``: unknown.
    size_bound: int | None = None
    #: Average video rate of each movie when the video is fitted to the disc; ``None``: constant
    #: quality, or a length still unknown (the writing measures it).
    video_rates: tuple[int, ...] | None = None
    #: ``size_bound`` of a draft, which is encoded at constant quality whatever the plan asks.
    draft_bound: int | None = None
    #: Warnings about the video fitted to the disc, which a draft does not encode as such.
    video_warnings: tuple[str, ...] = ()

    def ready(self, *, iso: bool) -> bool:
        return self.plan is not None and not self.errors and not (iso and self.iso_errors)

    def bound(self, *, draft: bool) -> int | None:
        """Most room the disc may take, as a draft or as the plan asks."""
        return self.draft_bound if draft else self.size_bound

    def all_warnings(self, *, draft: bool) -> tuple[str, ...]:
        """Every announced degradation, as a draft or as the plan asks."""
        return self.warnings if draft else (*self.warnings, *self.video_warnings)


@dataclass(frozen=True, slots=True)
class CompileSettings:
    #: Root of the disc (will contain ``BDMV/`` and ``CERTIFICATE/``): empty or absent.
    disc_dir: Path
    #: ISO image to write in addition to the folder, or ``None``.
    iso_path: Path | None = None
    #: Fast **non-compliant** encoding (trials): see ``WriteOptions.draft``.
    draft: bool = False


class PipelineError(ToolError):
    """The compilation cannot start; ``problems`` says why."""

    def __init__(self, problems: Sequence[str]) -> None:
        self.problems = tuple(problems)
        super().__init__(
            tr("Compilation impossible : {problems}").format(problems=join_list(self.problems))
        )


def assess(
    project: Project,
    *,
    writer: BdmvWriter,
    iso_backend: IsoBackend | None = None,
    readable: ReadablePicture | None = None,
    fonts: InstalledFonts | None = None,
) -> Assessment:
    """Can the project be burned? What the writer lacks or does not handle, what gets degraded.

    ``readable``: whether a picture of the menus can be read where it will be drawn; ``None``:
    only the missing ones are announced. ``fonts``: the font families of the machine, to announce
    a font of the subtitles that it lacks (the project names one, and a track is drawn from a
    text); ``None``: the machine cannot say, nothing is announced. It is only called when needed.

    Nothing is extracted here: the thumbnails of the buttons are said by what the model and one
    ``stat`` of each video tell (``core.thumbnails.thumbnail_warnings``, last), and the callers
    that compile get the pictures before :func:`prepare`. The only process that the writer may
    run here asks ffmpeg which encoders it has, once for a given executable.
    """
    try:
        plan = compile_project(project)
    except PlanError as exc:
        return Assessment(None, tuple(issue.message for issue in exc.issues), ())
    errors = [tr("Il manque {item}.").format(item=item) for item in writer.missing_requirements()]
    errors += [_sentence(problem) for problem in writer.unsupported(plan)]
    errors += _missing_videos(plan)
    iso_errors = (
        tuple(
            tr("Il manque {item}.").format(item=item) for item in iso_backend.missing_requirements()
        )
        if iso_backend is not None
        else ()
    )
    warnings = (
        tuple(issue.message for issue in plan.warnings)
        + _missing_pictures(project, readable)
        + _missing_font(project, plan, fonts)
        + thumbnail_warnings(project)  # last: what is said of the thumbnails closes the list
    )
    bound, rates = _sizes(plan, writer)
    draft_bound = (
        writer.size_bound(replace(plan, video_quality=VideoQuality.STANDARD))
        if plan.video_quality is VideoQuality.FIT
        else bound
    )
    return Assessment(
        plan,
        tuple(errors),
        warnings,
        iso_errors,
        size_bound=bound,
        video_rates=rates,
        draft_bound=draft_bound,
        video_warnings=_floor_notes(plan, rates),
    )


def _encoded_rates(plan: DiscPlan, rates: tuple[int, ...] | None) -> list[int]:
    """The rates of the movies whose video is encoded (a copied video is not fitted)."""
    if rates is None:
        return []
    return [rate for title, rate in zip(plan.titles, rates, strict=True) if not title.copy_video]


def _sizes(plan: DiscPlan, writer: BdmvWriter) -> tuple[int | None, tuple[int, ...] | None]:
    """Most room the disc may take and the video rate of each movie (``Assessment.size_bound``
    and ``video_rates``), as the writer counts them: plain arithmetic on the plan. The only door
    to these two numbers, for :func:`assess` and for :func:`disc_usage`, so that they agree.
    """
    return writer.size_bound(plan), writer.video_rates(plan)


def _below_floor(plan: DiscPlan, rates: tuple[int, ...] | None) -> bool:
    """Whether the video fitted to the disc falls below the quality floor (a copy is not fitted)."""
    encoded = _encoded_rates(plan, rates)
    return bool(encoded) and min(encoded) < _FLOOR_BPS


def _kept_sound_note(plan: DiscPlan, rates: tuple[int, ...] | None) -> str:
    """What to add to the quality floor warning when the movie that gets the least video also
    keeps the original sound of some tracks (EXPERIMENTAL, ``AudioMode.KEEP``): what they take of
    the disc, and the way out. Empty for the movies whose sound is AC-3 only: such a warning is
    the same as ever. A DTS-HD Master Audio track counts at the most it can take (an estimate
    from above), so the gauge may say "too much" of a disc that holds it.
    """
    if rates is None:
        return ""
    rated = [
        (rate, title)
        for title, rate in zip(plan.titles, rates, strict=True)
        if not title.copy_video
    ]
    if not rated:
        return ""
    _, lowest = min(rated, key=lambda pair: pair[0])
    kept = sum(audio_bps(audio) for audio in lowest.audio if audio.codec != "ac3")
    if not kept:
        return ""
    return " " + tr(
        "Le son d'origine gardé de « {name} » en prend {rate} : repassez ces pistes en AC-3 dans "
        "le panneau du titre pour laisser plus de place à l'image."
    ).format(name=lowest.name, rate=format_rate(kept))


def _held_by_the_stream(plan: DiscPlan, rates: tuple[int, ...] | None) -> bool:
    """Whether every movie below the floor already gets all that the transport stream leaves it
    beside its sound (on a DVD, with a sound kept in LPCM): a bigger disc, or fewer titles,
    would not give its picture more. A rate lower than that is held by the room of the disc."""
    if rates is None:
        return False
    return all(
        rate >= max_video_bps(title, plan.disc_type)
        for rate, title in zip(rates, plan.titles, strict=True)
        if not title.copy_video and rate < _FLOOR_BPS
    )


def _floor_notes(plan: DiscPlan, rates: tuple[int, ...] | None) -> tuple[str, ...]:
    """A warning when the video fitted to the disc falls below the quality floor."""
    if not _below_floor(plan, rates):
        return ()
    rate, floor = format_rate(min(_encoded_rates(plan, rates))), format_rate(_FLOOR_BPS)
    kept = _kept_sound_note(plan, rates)
    disc, bigger = plan.disc_type, _BIGGER.get(plan.disc_type)
    if _held_by_the_stream(plan, rates):  # no other disc would give the picture more
        return (
            tr(
                "Vidéo ajustée au {disc} : {rate} en moyenne, sous les {floor} conseillés pour la "
                "haute définition. L'image sera dégradée."
            ).format(disc=disc.label, rate=rate, floor=floor)
            + kept,
        )
    if bigger is not None:
        return (
            tr(
                "Vidéo ajustée au {disc} : {rate} en moyenne, sous les {floor} conseillés pour la "
                "haute définition. L'image sera dégradée : choisissez un {bigger}, ou répartissez "
                "les titres sur plusieurs disques."
            ).format(disc=disc.label, rate=rate, floor=floor, bigger=bigger.label)
            + kept,
        )
    return (
        tr(
            "Vidéo ajustée au {disc} : {rate} en moyenne, sous les {floor} conseillés pour la "
            "haute définition. L'image sera dégradée : répartissez les titres sur plusieurs "
            "disques."
        ).format(disc=disc.label, rate=rate, floor=floor)
        + kept,
    )


class UsageLevel(StrEnum):
    """How a :class:`DiscUsage` reads, from the least to the most worrying."""

    UNKNOWN = "unknown"  # the length of a title or of a menu music is not known yet
    INCOMPLETE = "incomplete"  # the project cannot be compiled yet: no plan, no size
    FITS = "fits"  # the disc chosen holds it, with room to spare
    TIGHT = "tight"  # the disc chosen holds it, but nearly full (past ``_TIGHT`` of its room)
    MAY_EXCEED = "may_exceed"  # may be more than the disc chosen holds; two layers would hold it
    EXCEEDS = "exceeds"  # may be more than even a disc of two layers of its kind holds


@dataclass(frozen=True, slots=True)
class DiscUsage:
    """How full the disc may get, from the plan alone: what the size gauge shows.

    The sizes are those of :func:`assess` for the same project, not an estimate of its own, and
    those of a disc written as the project asks (a draft has its own bound). ``size_bound`` is the
    *most* the disc may take: at constant quality every movie counts at the peak rate, so it says
    "up to", never "about".
    """

    disc_type: DiscType
    video_quality: VideoQuality
    #: ``Assessment.size_bound``; ``None``: unknown (no plan, or a length not known yet).
    size_bound: int | None = None
    #: ``Assessment.video_rates``; ``None``: constant quality, or a length not known yet.
    video_rates: tuple[int, ...] | None = None
    #: Whether the video fitted to the disc falls below the quality floor (a warning of
    #: ``Assessment.video_warnings``).
    below_floor: bool = False
    #: What "fitted to the disc" would give, when the quality chosen is a constant one and the size
    #: is known; ``None`` too when nothing would be left for the picture.
    fit_rates: tuple[int, ...] | None = None
    #: First reason why the project cannot be compiled yet; empty when it can.
    problem: str = ""
    #: The plan the numbers come from, to word them; ``None`` exactly when ``problem`` is set.
    plan: DiscPlan | None = field(default=None, compare=False, repr=False)

    @property
    def room(self) -> int:
        """What the disc chosen holds (bytes, file system included)."""
        return _DISC_ROOM[self.disc_type]

    @property
    def fraction(self) -> float | None:
        """``size_bound`` as a share of the room, not capped (``2.0``: twice the disc)."""
        return None if self.size_bound is None else self.size_bound / self.room

    @property
    def fits(self) -> bool | None:
        """Whether the disc chosen holds ``size_bound`` (as :func:`size_outlook` says)."""
        return None if self.size_bound is None else self.size_bound <= self.room

    @property
    def fitted(self) -> bool:
        """Whether the video is fitted to the disc, its rates known."""
        return self.video_rates is not None

    @property
    def no_room(self) -> bool:
        """The video is to be fitted to the disc but nothing is left for the picture."""
        return (
            self.video_quality is VideoQuality.FIT
            and self.size_bound is not None
            and self.video_rates is None
        )

    @property
    def level(self) -> UsageLevel:
        bound = self.size_bound
        if self.plan is None:
            return UsageLevel.INCOMPLETE
        if bound is None:
            return UsageLevel.UNKNOWN
        if self.no_room:
            return UsageLevel.EXCEEDS
        if bound <= self.room:
            return UsageLevel.TIGHT if _nearly_full(bound, self.disc_type) else UsageLevel.FITS
        bigger = _BIGGER.get(self.disc_type)
        if bigger is not None and bound <= _DISC_ROOM[bigger]:
            return UsageLevel.MAY_EXCEED
        return UsageLevel.EXCEEDS


def _nearly_full(size_bound: int, disc: DiscType) -> bool:
    """Whether ``disc`` holds ``size_bound`` but past ``_TIGHT`` of its room."""
    room = _DISC_ROOM[disc]
    return size_bound <= room and size_bound / room > _TIGHT


def _encodes_video(plan: DiscPlan) -> bool:
    """Whether the video of some movie is encoded (a copied video is not, whatever the quality)."""
    return any(not title.copy_video for title in plan.titles)


def disc_usage(project: Project, *, writer: BdmvWriter) -> DiscUsage:
    """How full the disc chosen may get, as :func:`assess` counts it, but light enough to be
    asked after every edit: only the plan and the arithmetic of the writer (``size_bound``,
    ``video_rates``) are used; the tools, the videos and the pictures are never looked at, and
    nothing is raised for a project that cannot be compiled (``DiscUsage.problem`` says why).
    """
    try:
        plan = compile_project(project)
    except PlanError as exc:
        disc = project.disc
        return DiscUsage(disc.disc_type, disc.video_quality, problem=exc.issues[0].message)
    bound, rates = _sizes(plan, writer)
    fit_rates = None
    if plan.video_quality is not VideoQuality.FIT and bound is not None and _encodes_video(plan):
        fit_rates = writer.video_rates(replace(plan, video_quality=VideoQuality.FIT))
    return DiscUsage(
        plan.disc_type,
        plan.video_quality,
        size_bound=bound,
        video_rates=rates,
        below_floor=_below_floor(plan, rates),
        fit_rates=fit_rates,
        plan=plan,
    )


def _missing_videos(plan: DiscPlan) -> list[str]:
    """Missing videos, of the movies and behind the menus, and missing files of the slideshows:
    the compilation would fail, maybe after hours of encoding.
    """
    missing = [
        tr(
            "La vidéo du titre « {name} » est introuvable ({source}) : rouvrez le "
            "projet pour la chercher dans un dossier."
        ).format(name=title.name, source=title.source)
        for title in plan.titles
        if title.slideshow is None and not title.source.is_file()
    ]
    for title in plan.titles:
        missing += _missing_slideshow_files(title)
    missing += [
        tr(
            "La vidéo de fond du menu « {name} » est introuvable ({source}) : rouvrez le "
            "projet pour la chercher dans un dossier."
        ).format(name=menu.name, source=menu.video)
        for menu in plan.menus
        if menu.video is not None and not menu.video.is_file()
    ]
    return missing


def _missing_pictures(project: Project, readable: ReadablePicture | None) -> tuple[str, ...]:
    """Menu images missing, or that cannot be read (``readable``): the disc would be burned
    without them: those of the menus of the disc, then those of the pop-up menus of the titles.
    The pictures of the buttons come last (:mod:`bdstyler.core.button_pictures`).
    """
    found: list[str] = []
    for menu in project.menus:
        background = menu.background
        path = background.image_path
        if background.kind is BackgroundKind.IMAGE and path is not None:
            if not path.is_file():
                found.append(
                    tr(
                        "Menu « {menu} » : l'image de fond « {image} » est introuvable ; le fond "
                        "sera de couleur unie."
                    ).format(menu=menu.name, image=path.name)
                )
            elif readable is not None and not readable(path):
                found.append(
                    tr(
                        "Menu « {menu} » : l'image de fond « {image} » ne peut pas être lue "
                        "(fichier abîmé ou format inconnu) ; le fond sera de couleur unie."
                    ).format(menu=menu.name, image=path.name)
                )
        for element in menu.elements:
            if not isinstance(element, ImageElement) or not element.visible or element.path is None:
                continue
            if not element.path.is_file():
                found.append(
                    tr(
                        "Menu « {menu} » : l'image « {image} » est introuvable ; un repère "
                        "« Image introuvable » sera gravé à sa place."
                    ).format(menu=menu.name, image=element.path.name)
                )
            elif readable is not None and not readable(element.path):
                found.append(
                    tr(
                        "Menu « {menu} » : l'image « {image} » ne peut pas être lue (fichier "
                        "abîmé ou format inconnu) ; un repère « Image introuvable » sera gravé à "
                        "sa place."
                    ).format(menu=menu.name, image=element.path.name)
                )
    for title in project.titles:
        for element in () if title.popup is None else title.popup.elements:
            if not isinstance(element, ImageElement) or not element.visible or element.path is None:
                continue
            if not element.path.is_file():
                found.append(
                    tr(
                        "« {title} » : l'image « {image} » de son menu pop-up est introuvable ; un "
                        "repère « Image introuvable » sera gravé à sa place."
                    ).format(title=title.name, image=element.path.name)
                )
            elif readable is not None and not readable(element.path):
                found.append(
                    tr(
                        "« {title} » : l'image « {image} » de son menu pop-up ne peut pas être lue "
                        "(fichier abîmé ou format inconnu) ; un repère « Image introuvable » sera "
                        "gravé à sa place."
                    ).format(title=title.name, image=element.path.name)
                )
    return tuple(found) + missing_button_pictures(project, readable)


def _missing_font(
    project: Project, plan: DiscPlan, fonts: InstalledFonts | None
) -> tuple[str, ...]:
    """The font of the subtitles that the machine lacks: the text subtitles would be drawn with
    the usual font instead (at most one sentence, for the disc).
    """
    note = font_note(project.disc.subtitle_font, _rendered(plan), fonts)
    return () if note is None else (note,)


def disc_label(project: Project) -> str:
    """Volume name of the disc, as the plan will write it (A–Z, 0–9, ``_``)."""
    return normalize_volume_label(project.disc.volume_label)


def suggest_outputs(base: Path, label: str) -> tuple[Path, Path]:
    """Free disc folder and ISO image in ``base``: ``LABEL``, otherwise ``LABEL_2``…"""
    for number in range(1, _MAX_SUGGESTIONS + 1):
        name = label if number == 1 else f"{label}_{number}"
        disc_dir, iso_path = base / name, base / f"{name}.iso"
        if _usable_folder(disc_dir) and not _iso_files(iso_path):
            return disc_dir, iso_path
    return base / label, base / f"{label}.iso"  # everything is taken: check_outputs will say so


def check_outputs(settings: CompileSettings) -> list[str]:
    """Problems of the output paths (empty list: writing is possible)."""
    problems: list[str] = []
    disc_dir = settings.disc_dir
    if not disc_dir.is_absolute():
        problems.append(
            tr("Le dossier du disque doit être un chemin complet : « {disc_dir} ».").format(
                disc_dir=disc_dir
            )
        )
    elif disc_dir.exists() and not disc_dir.is_dir():
        problems.append(
            tr("« {disc_dir} » est un fichier, pas un dossier.").format(disc_dir=disc_dir)
        )
    elif not _usable_folder(disc_dir):
        problems.append(
            tr(
                "Le dossier « {disc_dir} » n'est pas vide : choisissez un dossier vide ou absent."
            ).format(disc_dir=disc_dir)
        )
    elif not disc_dir.exists():
        # a drive that is not there is said now, not once the writing has begun
        problems += _folder_obstacles(disc_dir.parent)
    iso_path = settings.iso_path
    if iso_path is not None:
        if not iso_path.is_absolute():
            problems.append(
                tr("L'image ISO doit être un chemin complet : « {iso_path} ».").format(
                    iso_path=iso_path
                )
            )
        elif iso_path.exists():
            problems.append(tr("L'image « {iso_path} » existe déjà.").format(iso_path=iso_path))
        elif _iso_files(iso_path):
            problems.append(
                tr("Des fichiers de l'image « {name} » existent déjà à côté.").format(
                    name=iso_path.name
                )
            )
        else:
            # Said now: the image is written last, once everything is encoded.
            problems += _folder_obstacles(iso_path.parent)
        if _inside(iso_path, disc_dir):
            problems.append(tr("L'image ISO ne peut pas être écrite dans le dossier du disque."))
    return list(dict.fromkeys(problems))  # the disc and its image may miss the same folder


def _missing_slideshow_files(title: TitlePlan) -> list[str]:
    """The files of the slideshow of ``title`` that are no longer there, in words."""
    show = title.slideshow
    if show is None:
        return []
    missing: list[str] = []
    lost = [slide.path for slide in show.slides if not slide.path.is_file()]
    if lost:
        message = trn(
            "« {name} » : une photo du diaporama est introuvable ({path}) : rouvrez le projet "
            "pour la chercher dans un dossier.",
            "« {name} » : {count} photos du diaporama sont introuvables, dont {path} : rouvrez "
            "le projet pour les chercher dans un dossier.",
            len(lost),
        )
        missing.append(message.format(name=title.name, count=len(lost), path=lost[0]))
    if show.music is not None and not show.music.is_file():
        missing.append(
            tr(
                "« {name} » : la musique du diaporama est introuvable ({path}) : rouvrez le "
                "projet pour la chercher dans un dossier."
            ).format(name=title.name, path=show.music)
        )
    return missing


def check_space(
    settings: CompileSettings, size_bound: int | None, plan: DiscPlan | None = None
) -> list[str]:
    """Volumes of the outputs that may run out of room: warnings, the bound being pessimistic.

    The disc folder and the ISO image add up when they share a volume. ``plan``: the plan of
    the disc, whose slideshows are made into videos in the disc folder while it is written, and
    whose movies that keep a TrueHD are written twice in it for a while (:func:`fold_room`).
    """
    if size_bound is None:
        return []
    made = 0 if plan is None else work_bytes(plan)
    folded = 0
    if plan is not None:
        # a draft is not fitted to the disc: as its bound says (``Assessment.draft_bound``)
        if settings.draft and plan.video_quality is VideoQuality.FIT:
            plan = replace(plan, video_quality=VideoQuality.STANDARD)
        # done before the image is made: the room of the image holds it, on a volume shared with it
        folded = min(size_bound, fold_room(plan))
    wanted = [(settings.disc_dir, size_bound + made)]
    if settings.iso_path is not None:
        wanted.append((settings.iso_path, size_bound + _ISO_SIDECAR_BYTES))
    volumes: dict[int, tuple[Path, int, int]] = {}  # volume → first output on it, free, needed
    for path, needed in wanted:
        room = _room(path)
        if room is not None:
            volume, free = room
            first, _, before = volumes.get(volume, (path, free, 0))
            volumes[volume] = (first, free, before + needed)
    disc_room = _room(settings.disc_dir)
    if folded and disc_room is not None:
        volume, _ = disc_room
        first, free, needed = volumes[volume]
        volumes[volume] = (first, free, max(needed, size_bound + made + folded))
    return [
        tr(
            "Le volume de « {path} » n'a que {free} de libre ; selon l'encodage, la compilation "
            "peut demander jusqu'à {needed}."
        ).format(path=path, free=format_size(free, 2), needed=format_size(needed, 2))
        for path, free, needed in volumes.values()
        if free < needed
    ]


def size_outlook(size_bound: int, plan: DiscPlan) -> tuple[bool, str]:
    """Whether the disc chosen in ``plan`` holds it for sure (``True``), and the line that
    says so; when it may not, the encoding that is computed to fit, unless it is the one asked.
    """
    size, disc = format_size(size_bound, 2), plan.disc_type
    if size_bound <= _DISC_ROOM[disc]:
        return True, tr("Taille : {size} au plus, de quoi tenir sur un {disc}.").format(
            size=size, disc=disc.label
        )
    bigger = _BIGGER.get(disc)
    if bigger is not None and size_bound <= _DISC_ROOM[bigger]:
        text = tr(
            "Taille : jusqu'à {size} selon l'encodage, peut-être plus qu'un {disc} n'en contient "
            "(un {bigger} suffira) ; la taille réelle sera vérifiée à la fin."
        ).format(size=size, disc=disc.label, bigger=bigger.label)
    else:
        text = tr(
            "Taille : jusqu'à {size} selon l'encodage, peut-être plus qu'un {disc} n'en contient ; "
            "la taille réelle sera vérifiée à la fin."
        ).format(size=size, disc=disc.label)
    if plan.video_quality is not VideoQuality.FIT:
        fit = tr("La vidéo « Ajustée au disque » est calculée pour tenir sur un {disc}.")
        text = f"{text} {fit.format(disc=disc.label)}"
    return False, text


def video_outlook(plan: DiscPlan, rates: tuple[int, ...] | None) -> str:
    """How the movies will be encoded, in words; ``rates``: ``Assessment.video_rates``."""
    if plan.titles and all(title.copy_video for title in plan.titles):
        return tr("Vidéo : copiée telle quelle, sans ré-encodage (expérimental).")
    if plan.video_quality is VideoQuality.STANDARD:
        return tr("Vidéo : qualité standard, constante (CRF 19) ; la taille dépend des images.")
    if plan.video_quality is VideoQuality.HIGH:
        return tr(
            "Vidéo : haute qualité, constante (CRF 17) ; la taille dépend des images, plus "
            "grande qu'en qualité standard."
        )
    disc = plan.disc_type.label
    if rates is None:
        return tr(
            "Vidéo ajustée au {disc} : son débit sera calculé à l'écriture, une fois les vidéos "
            "mesurées."
        ).format(disc=disc)
    encoded = _encoded_rates(plan, rates)
    low, high = min(encoded), max(encoded)
    if low == high:
        return tr("Vidéo ajustée au {disc} : {rate} en moyenne.").format(
            disc=disc, rate=format_rate(low)
        )
    return tr("Vidéo ajustée au {disc} : de {low} à {high} en moyenne selon le film.").format(
        disc=disc, low=format_rate(low), high=format_rate(high)
    )


def usage_lines(usage: DiscUsage) -> tuple[str, ...]:
    """What to say about a :class:`DiscUsage`, one sentence a line: the size, how the movies will
    be encoded, what fitting them to the disc would give when the size may be too much, the
    quality floor, and, when the disc is nearly full, that such a disc has never been burned.
    The sentences are those of the Compile dialog (:func:`size_outlook`, :func:`video_outlook`).
    """
    plan = usage.plan
    if plan is None:
        return (
            tr(
                "La taille est inconnue : le projet ne peut pas encore être compilé. {problem}"
            ).format(problem=usage.problem),
        )
    bound = usage.size_bound
    if bound is None:
        return (
            tr(
                "La taille est inconnue : la durée d'un titre ou d'une musique de menu n'est pas "
                "encore connue. Analysez les vidéos."
            ),
            video_outlook(plan, None),
        )
    lines = [size_outlook(bound, plan)[1]]
    if usage.no_room:
        lines.append(
            tr(
                "Il ne reste rien pour la vidéo « Ajustée au disque » : tout le reste (son, "
                "sous-titres, menus, vidéos copiées) remplit déjà un {disc}."
            ).format(disc=plan.disc_type.label)
        )
    else:
        lines.append(video_outlook(plan, usage.video_rates))
    if usage.fits is False and usage.fit_rates is not None:
        fit_plan = replace(plan, video_quality=VideoQuality.FIT)
        lines.extend(
            _floor_notes(fit_plan, usage.fit_rates) or (video_outlook(fit_plan, usage.fit_rates),)
        )
    if usage.below_floor:
        lines.extend(_floor_notes(plan, usage.video_rates))
    if usage.level is UsageLevel.TIGHT:
        lines.append(capacity_caution(bound, plan))
    return tuple(lines)


def capacity_caution(size_bound: int, plan: DiscPlan) -> str:
    """The caution for a size that fills the disc chosen nearly to its capacity (past ``_TIGHT`` of
    its room), ``""`` for any other: the Compile dialog and the size gauge give the same.
    """
    if not _nearly_full(size_bound, plan.disc_type):
        return ""
    # This sentence is the qualification history (docs/ARCHITECTURE.md: a disc filled to its
    # capacity has never been burned): revise it the day such a disc has been.
    return tr(
        "Aucun disque rempli presque à sa capacité n'a encore été gravé : gardez de la marge."
    )


# --------------------------------------------------------------------------- #
# Preparation (interface thread)
# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class CompileJob:
    """Compilation ready to start: plan, menu images and settings (consumed once)."""

    plan: DiscPlan
    settings: CompileSettings
    assets_dir: Path  # temporary folder of the images; deleted by ``execute`` or ``discard``
    writer: BdmvWriter
    iso_backend: IsoBackend | None
    warnings: tuple[str, ...] = field(default=())
    render_subtitles: RenderSubtitles | None = None
    #: The disc settings that the look of the subtitles is read from, a copy taken when the job was
    #: prepared (an edit made while the worker runs does not reach it): one style per track.
    subtitle_disc: DiscSettings = field(default_factory=DiscSettings)
    #: Most room the disc may take, as these settings encode it (``Assessment.bound``).
    size_bound: int | None = None
    #: Average video rate of each movie, fitted to the disc (never for a draft).
    video_rates: tuple[int, ...] | None = None

    def discard(self) -> None:
        """Abandons the compilation without starting it (deletes the prepared images)."""
        _remove_temporary(self.assets_dir)


def prepare(
    project: Project,
    settings: CompileSettings,
    *,
    render_assets: RenderAssets,
    writer: BdmvWriter,
    iso_backend: IsoBackend | None = None,
    render_subtitles: RenderSubtitles | None = None,
    readable: ReadablePicture | None = None,
    fonts: InstalledFonts | None = None,
) -> CompileJob:
    """Checks everything, translates the project and produces the menu images; raises
    :class:`PipelineError` if the compilation cannot start. ``readable`` and ``fonts``: see
    :func:`assess`.
    """
    if settings.iso_path is not None and iso_backend is None:
        raise PipelineError([tr("aucun outil d'image ISO n'est configuré")])
    assessment = assess(
        project, writer=writer, iso_backend=iso_backend, readable=readable, fonts=fonts
    )
    problems = list(assessment.errors)
    if settings.iso_path is not None:
        problems += assessment.iso_errors
    problems += check_outputs(settings)
    if assessment.plan is not None and render_subtitles is None and _rendered(assessment.plan):
        problems.append(tr("aucun moteur de rendu n'est fourni pour les sous-titres texte"))
    if assessment.plan is None or problems:
        raise PipelineError(problems)
    assets_dir = Path(tempfile.mkdtemp(prefix="bdstyler-menus-"))
    try:
        render_assets(project, assessment.plan, assets_dir)
    except Exception as exc:  # Qt rendering: any error becomes a refusal to start
        _remove_temporary(assets_dir)
        # An error without a message (``StopIteration``, ``AssertionError``…) is named by its
        # type: the reason given to the user is never empty.
        error = str(exc) or type(exc).__name__
        raise PipelineError(
            [tr("rendu des menus impossible : {error}").format(error=error)]
        ) from exc
    return CompileJob(
        plan=assessment.plan,
        settings=settings,
        assets_dir=assets_dir,
        writer=writer,
        iso_backend=iso_backend if settings.iso_path is not None else None,
        warnings=assessment.all_warnings(draft=settings.draft),
        render_subtitles=render_subtitles,
        subtitle_disc=replace(project.disc),
        size_bound=assessment.bound(draft=settings.draft),
        video_rates=None if settings.draft else assessment.video_rates,
    )


# --------------------------------------------------------------------------- #
# Execution (worker thread)
# --------------------------------------------------------------------------- #
class Outcome(StrEnum):
    SUCCEEDED = "succeeded"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class CompileReport:
    outcome: Outcome
    message: str  # summary for the user
    #: **Complete** disc folder kept (``None`` if it does not exist or was removed).
    disc_dir: Path | None = None
    iso: IsoResult | None = None
    #: Warnings of the plan and of the writer (degradations, draft mode…).
    warnings: tuple[str, ...] = ()
    elapsed_s: float = 0.0


def execute(
    job: CompileJob,
    *,
    progress: ProgressCallback | None = None,
    cancel: CancelCheck | None = None,
) -> CompileReport:
    """Writes the disc then the ISO image; see the module for the cleanup on failure.

    *Unexpected* errors (program defects) are propagated, after cleanup.
    """
    clock = _Clock()
    try:
        return _run(job, TaskContext(progress, cancel), clock)
    finally:
        job.discard()


def _run(job: CompileJob, context: TaskContext, clock: _Clock) -> CompileReport:
    settings = job.settings
    disc_dir, iso_path = settings.disc_dir, settings.iso_path
    # snapshot before writing: only a folder that was empty or absent will be cleaned up
    created = not disc_dir.exists()
    cleanable = _usable_folder(disc_dir)
    share = _WRITE_SHARE if job.iso_backend is not None and iso_path is not None else 1.0
    subtitles = _SUBTITLE_SHARE * share if _produced(job.plan) else 0.0
    try:
        context.check()
        subtitle_notes = _produce_subtitles(job, context.scaled(0.0, subtitles))
    except BaseException as exc:
        if isinstance(exc, OperationCancelled):
            return clock.report(
                Outcome.CANCELLED, tr("Compilation annulée : rien n'a été conservé.")
            )
        if isinstance(exc, (ToolError, OSError, SubtitleError, PgsError)):
            return clock.report(
                Outcome.FAILED, tr("Sous-titres impossibles à préparer : {error}").format(error=exc)
            )
        raise
    try:
        context.check()
        write = context.scaled(subtitles, share)
        result = job.writer.write(
            job.plan,
            job.assets_dir,
            disc_dir,
            options=WriteOptions(draft=settings.draft),
            progress=write.progress,
            cancel=write.cancel,
        )
    except BaseException as exc:
        left = _remove_disc_output(disc_dir, created=created) if cleanable else []
        if isinstance(exc, OperationCancelled):
            message = (
                _with_leftovers(tr("Compilation annulée."), left)
                if left
                else tr("Compilation annulée : rien n'a été conservé.")
            )
            return clock.report(Outcome.CANCELLED, message)
        if isinstance(exc, (ToolError, OSError)):
            message = tr("La compilation a échoué : {error}").format(error=exc)
            return clock.report(Outcome.FAILED, _with_leftovers(message, left))
        raise
    content = _content(disc_dir)
    disc = job.plan.disc_type
    notes = _capacity_notes(image_size(content), disc) if content is not None else ()
    warnings = (*job.warnings, *subtitle_notes, *result.warnings)
    done = tr("Disque compilé en {duration} : {disc_dir}").format(
        duration=format_duration(clock.elapsed()), disc_dir=disc_dir
    )
    if job.iso_backend is None or iso_path is None:
        return clock.report(
            Outcome.SUCCEEDED, done, disc_dir=disc_dir, warnings=(*warnings, *notes)
        )

    kept = tr("Le dossier du disque, complet, est conservé : {disc_dir}").format(disc_dir=disc_dir)
    room = _room(iso_path)
    needed = image_size(content) + _ISO_SIDECAR_BYTES if content is not None else 0
    if room is not None and room[1] < needed:  # fails now rather than once the disk is full
        error = tr(
            "il faut {needed} sur le volume de « {path} », qui n'a que {free} de libre"
        ).format(needed=format_size(needed, 2), path=iso_path, free=format_size(room[1], 2))
        message = tr("L'image ISO n'a pas pu être créée : {error} — {kept}").format(
            error=error, kept=kept
        )
        return clock.report(
            Outcome.FAILED, message, disc_dir=disc_dir, warnings=(*warnings, *notes)
        )
    preexisting = set(_iso_files(iso_path))  # never deleted, even on failure
    try:
        build = context.scaled(share, 1.0)
        # Like the disc folder, the folder of the image is made if it is missing.
        iso_path.parent.mkdir(parents=True, exist_ok=True)
        iso = job.iso_backend.build(
            disc_dir,
            job.plan.volume_label,
            iso_path,
            progress=build.progress,
            cancel=build.cancel,
        )
    except BaseException as exc:
        left = _remove_iso_output(iso_path, keep=preexisting)
        if isinstance(exc, OperationCancelled):
            message = _with_leftovers(tr("Image ISO annulée. {kept}").format(kept=kept), left)
            return clock.report(
                Outcome.CANCELLED, message, disc_dir=disc_dir, warnings=(*warnings, *notes)
            )
        if isinstance(exc, (ToolError, OSError)):
            message = tr("L'image ISO n'a pas pu être créée : {error} — {kept}").format(
                error=exc, kept=kept
            )
            return clock.report(
                Outcome.FAILED,
                _with_leftovers(message, left),
                disc_dir=disc_dir,
                warnings=(*warnings, *notes),
            )
        raise
    image = tr("{path} ({size}, relue et vérifiée)") if iso.verified else tr("{path} ({size})")
    done = tr("Disque compilé en {duration} : {disc_dir} — image ISO : {image}").format(
        duration=format_duration(clock.elapsed()),
        disc_dir=disc_dir,
        image=image.format(path=iso.path, size=format_size(iso.size_bytes, 2)),
    )
    notes = _capacity_notes(iso.size_bytes, disc)  # the image itself, to the byte
    return clock.report(
        Outcome.SUCCEEDED, done, disc_dir=disc_dir, iso=iso, warnings=(*warnings, *notes)
    )


@dataclass(slots=True)
class _Clock:
    """Measures the duration of the compilation and dates each report."""

    started: float = field(default_factory=time.monotonic)

    def elapsed(self) -> float:
        return time.monotonic() - self.started

    def report(
        self,
        outcome: Outcome,
        message: str,
        *,
        disc_dir: Path | None = None,
        iso: IsoResult | None = None,
        warnings: tuple[str, ...] = (),
    ) -> CompileReport:
        return CompileReport(
            outcome, message, disc_dir=disc_dir, iso=iso, warnings=warnings,
            elapsed_s=self.elapsed(),
        )  # fmt: skip


def format_duration(seconds: float) -> str:
    """Readable duration: ``0:42``, ``12:05``, ``1:02:03``."""
    total = max(0, round(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


# --------------------------------------------------------------------------- #
# Subtitles (worker thread)
# --------------------------------------------------------------------------- #
def _rendered(plan: DiscPlan) -> bool:
    """True if at least one subtitle track is text to render as images."""
    return any(sub.rendered for title in plan.titles for sub in title.subtitles)


def _produced(plan: DiscPlan) -> bool:
    """True if a PGS stream is made for at least one subtitle track before the disc is written
    (text rendered as images, picture subtitles converted)."""
    return any(sub.produced for title in plan.titles for sub in title.subtitles)


def _produce_subtitles(job: CompileJob, context: TaskContext) -> tuple[str, ...]:
    """Writes, in the images folder, the PGS stream of each subtitle track that is not copied;
    returns the warnings of the conversion of the picture tracks (``core.bitmap_subtitles``).

    The text tracks (:func:`_render_subtitles`) and the picture tracks (converted, one read of
    the source for the tracks of a movie) share the progress in proportion to their number.
    """
    tasks = [
        (title, number, sub)
        for title in job.plan.titles
        for number, sub in enumerate(title.subtitles, 1)
        if sub.produced and sub.asset is not None
    ]
    if not tasks:
        return ()
    text = [task for task in tasks if task[2].rendered]
    converted = [task for task in tasks if not task[2].rendered]
    middle = len(text) / len(tasks)
    notes: list[str] = []
    if text:
        notes += _render_subtitles(job, text, context.scaled(0.0, middle) if converted else context)
    if converted:
        folder = job.assets_dir / "subtitles"
        folder.mkdir(parents=True, exist_ok=True)
        notes += produce_bitmap_subtitles(job, converted, folder, context.scaled(middle, 1.0))
    context.report(tr("Sous-titres prêts"), 1.0)
    return tuple(notes)


def _render_subtitles(
    job: CompileJob,
    tasks: Sequence[tuple[TitlePlan, int, SubtitlePlan]],
    context: TaskContext,
) -> list[str]:
    """Writes the PGS stream of each text subtitle track of ``tasks``; returns the warnings of
    the screens that the offset of a track took out of the video (none for a track that is not
    shifted).

    The video's text tracks are first extracted to SRT (one read per source file, all tracks
    together), then each track is read and shifted by its offset (:func:`track_cues`), flattened
    into screens (:func:`screens`), rendered screen by screen and written as ``.sup`` under the
    name the plan gives it.
    """
    render = job.render_subtitles
    if render is None:  # guaranteed by prepare; safeguard
        raise PipelineError([tr("aucun moteur de rendu n'est fourni pour les sous-titres texte")])
    folder = job.assets_dir / "subtitles"
    folder.mkdir(parents=True, exist_ok=True)

    sources: dict[Path, list[tuple[TitlePlan, SubtitlePlan]]] = {}
    for title, _, sub in tasks:
        if sub.source is SubtitleSource.TEXT:
            sources.setdefault(title.source, []).append((title, sub))
    steps = len(sources) + len(tasks)
    step = 0
    #: What ffmpeg wrote: (source, stream, keeps the styles) -> the file. A stream is written once
    #: as SRT and once as ASS if two tracks ask for both; a track that keeps nothing never gets
    #: the ASS, so the extraction of a disc that keeps no styles is what it has always been.
    extracted: dict[tuple[Path, int, bool], Path] = {}
    notes: list[str] = []
    for source, items in sources.items():
        outputs: dict[int, Path] = {}
        styled: dict[int, Path] = {}
        for _, sub in items:
            assert sub.stream_index is not None  # text track of the source: known stream
            wanted = styled if sub.keep_styles else outputs
            if sub.stream_index not in wanted:
                made = len(extracted) + len(outputs) + len(styled) + 1
                wanted[sub.stream_index] = (
                    folder / f"extrait{made:02d}.{'ass' if wanted is styled else 'srt'}"
                )
        duration = max((title.duration_s or 0.0) for title, _ in items) or 1.0
        extract_text_subtitles(
            source,
            outputs,
            styled=styled,
            duration_s=duration,
            on_fraction=context.window(
                step / steps,
                (step + 1) / steps,
                tr("Extraction des sous-titres de {name}").format(name=source.name),
            ),
            cancel=context.cancel,
        )
        extracted.update({(source, index, False): path for index, path in outputs.items()})
        extracted.update({(source, index, True): path for index, path in styled.items()})
        step += 1

    rate = job.plan.frame_rate.numerator / job.plan.frame_rate.denominator
    #: Title number -> where its video ends on the clock of its clip.
    ends: dict[int, float | None] = {}
    for title, number, sub in tasks:
        if title.number not in ends:
            ends[title.number] = _video_end_s(title, rate)
        end_s = ends[title.number]
        style = subtitle_style(job.subtitle_disc, sub)  # the track's own color and size, if any
        name = tr("Sous-titres du film {film}, piste {track} ({language})").format(
            film=title.number, track=number, language=sub.language
        )
        message = name
        if sub.offset_ms:  # said only when there is one: the message of a track is what it was
            message = tr("{name}, décalage de {offset:+d} ms").format(
                name=name, offset=sub.offset_ms
            )
        context.report(message, step / steps)
        if sub.source is SubtitleSource.FILE:
            assert sub.path is not None
            text_file = sub.path
        else:
            assert sub.stream_index is not None
            text_file = extracted[(title.source, sub.stream_index, sub.keep_styles)]
        found = track_cues(
            text_file,
            sub.offset_ms,
            duration=end_s,
            label=name,
            keep_styles=sub.keep_styles,
        )
        notes += found.notes
        shots = screens(found.cues, duration=end_s)
        displays: list[Display] = []
        for k, shot in enumerate(shots):
            if k % _REPORT_EVERY == 0:
                context.report(message, (step + k / max(1, len(shots))) / steps)
            else:
                context.check()  # cancellation takes effect from the next screen
            picture = render(shot.blocks, style)
            if picture is None:  # a screen always has text: nothing drawn = rendering broken
                raise not_drawn(shot.start)
            displays.append(Display(shot.start, shot.end, picture))
        assert sub.asset is not None
        target = job.assets_dir / sub.asset
        target.parent.mkdir(parents=True, exist_ok=True)
        write_displays(target, displays, style, forced=sub.forced, true_colors=sub.keep_styles)
        step += 1
    return notes


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #
def _video_end_s(title: TitlePlan, rate: float) -> float | None:
    """Where the video of the clip of ``title`` ends, on the clock of the clip, on a disc at
    ``rate`` pictures a second: a picture that comes after the start of the sound makes the clip
    longer than the video (:meth:`~bdstyler.encoders.ffprobe.PictureDelay.video_end_s`). A file
    that ffprobe cannot read is refused by the writer, which reads it too and says why: the
    subtitles do not stop for it, and are cut at the length of the video.
    """
    if title.duration_s is None:
        return None
    if title.slideshow is not None:  # a video made by the writer: its picture starts it
        return title.duration_s
    sounds = [sound.stream_index for sound in title.audio if sound.stream_index is not None]
    try:
        delay = probe_delay(title.source, sounds)
    except (ToolError, OSError):
        delay = PictureDelay()
    return delay.video_end_s(title.duration_s, rate, built=title.fields_built)


def _sentence(text: str) -> str:
    text = text.strip()
    if not text:
        return text
    return text[0].upper() + text[1:] + ("" if text.endswith(".") else ".")


def _usable_folder(path: Path) -> bool:
    """Absent, or an empty folder (an unreadable folder cannot be used)."""
    try:
        if not path.exists():
            return True
        return path.is_dir() and not any(path.iterdir())
    except OSError:
        return False


def _folder_obstacles(folder: Path) -> list[str]:
    """Why ``folder`` (a complete path) could not be made if it is missing: a file stands where
    one of the folders above it should be, or its volume is not there. Empty: it exists, or the
    first thing that exists above it is a folder (whether it can be written in is not looked at).
    """
    for above in (folder, *folder.parents):
        if above.is_dir():
            return []
        if above.exists():
            return [tr("« {disc_dir} » est un fichier, pas un dossier.").format(disc_dir=above)]
    return [tr("« {path} » est introuvable.").format(path=folder.anchor or folder)]


def _iso_files(iso_path: Path) -> list[Path]:
    """The image and its companion files that already exist."""
    candidates = [iso_path, *(iso_path.with_name(iso_path.name + s) for s in _ISO_SIDECARS)]
    return [path for path in candidates if path.exists()]


def _inside(path: Path, folder: Path) -> bool:
    try:
        path.resolve().relative_to(folder.resolve())
    except ValueError:
        return False
    return True


def _room(path: Path) -> tuple[int, int] | None:
    """Volume (device number) and free bytes where ``path`` goes; ``None``: unknown."""
    for folder in (path, *path.parents):
        try:
            if folder.is_dir():
                return folder.stat().st_dev, shutil.disk_usage(folder).free
        except OSError:
            return None
    return None


def _content(disc_dir: Path) -> Content | None:
    """What the written folder puts in an image; ``None`` if it cannot be read."""
    try:
        return measure(disc_dir)
    except OSError:
        return None


def _capacity_notes(size: int, disc: DiscType) -> tuple[str, ...]:
    """A warning when the disc (its image: ``size`` bytes) exceeds the disc chosen, or even the
    disc of two layers of its kind.
    """
    biggest = _BIGGER.get(disc, disc)
    if size > _DISC_ROOM[biggest]:
        return (
            tr("Le disque occupe {size}, {excess} de plus qu'un {disc} n'en contient.").format(
                size=format_size(size, 2),
                excess=format_size(size - _DISC_ROOM[biggest], 2),
                disc=biggest.label,
            ),
        )
    if size > _DISC_ROOM[disc]:  # one layer, then
        return (
            tr(
                "Le disque occupe {size}, {excess} de plus qu'un {disc} n'en contient : gravez-le "
                "sur un {bigger}."
            ).format(
                size=format_size(size, 2),
                excess=format_size(size - _DISC_ROOM[disc], 2),
                disc=disc.label,
                bigger=biggest.label,
            ),
        )
    return ()


def _remove_disc_output(disc_dir: Path, *, created: bool) -> list[Path]:
    """Removes what a disc write may have created — and only that; returns what stays of it,
    in name order: the same message on every system, whatever order it lists the folder in.
    """
    try:
        if not disc_dir.is_dir():
            return []
        ours = sorted(
            entry
            for entry in disc_dir.iterdir()
            if entry.name in _DISC_ENTRIES or entry.name.startswith(_WORK_PREFIX)
        )
    except OSError:  # unreadable folder: what it holds is unknown
        return [disc_dir]
    left = remove_all(ours)
    if created and not left:
        try:
            if not any(disc_dir.iterdir()):  # never what someone put there meanwhile
                remove_empty_folder(disc_dir)
        except OSError:
            left.append(disc_dir)
    return left


def _remove_iso_output(iso_path: Path, *, keep: set[Path]) -> list[Path]:
    """Removes an unfinished or refused image and its companion files (except ``keep``);
    returns those that stay.
    """
    candidates = (iso_path, *(iso_path.with_name(iso_path.name + s) for s in _ISO_SIDECARS))
    # files only: a folder of that name is not ours (the image and its companions are files)
    return remove_all(path for path in candidates if path not in keep and not path.is_dir())


def _remove_temporary(folder: Path) -> None:
    """Erases a temporary folder of the compilation; one that stays is left to the system."""
    with contextlib.suppress(OSError):
        remove_tree(folder)


def _with_leftovers(message: str, left: Sequence[Path]) -> str:
    """``message``, then what could not be erased, if anything: named in full, since the user
    has to erase it.
    """
    if not left:
        return message
    paths = join_list([tr("« {name} »").format(name=path) for path in left])
    erase = trn(
        "Impossible d'effacer {paths} : supprimez-le vous-même.",
        "Impossible d'effacer {paths} : supprimez-les vous-même.",
        len(left),
    ).format(paths=paths)
    return f"{_sentence(message)} {erase}"
