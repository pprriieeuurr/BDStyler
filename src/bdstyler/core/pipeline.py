"""Orchestration de la compilation : projet → dossier du disque (``BDMV/``) → image ISO.

C'est la seule porte de l'interface vers ``bdmv`` et ``encoders`` pour compiler. Trois temps,
parce que la rasterisation des menus passe par Qt (fil de l'interface) alors que l'encodage doit
tourner dans un fil de travail :

1. :func:`assess` (à l'ouverture de la boîte « Compiler », instantané) : le projet est-il
   gravable, que manque-t-il, qu'est-ce qui sera dégradé ? :func:`suggest_outputs` et
   :func:`check_outputs` proposent et vérifient les chemins de sortie ;
2. :func:`prepare` (fil de l'interface, rapide) : revérifie tout, traduit le projet en plan et fait
   produire les images des menus par le rappel ``render_assets`` (``gui.menu_raster``) dans un
   dossier temporaire. Le :class:`CompileJob` obtenu ne contient que des données immuables : le
   projet peut être modifié ensuite sans effet sur la compilation en cours ;
3. :func:`execute` (fil de travail, long) : produit les flux de sous-titres PGS (extraction des
   pistes texte de la vidéo, lecture des SRT, rendu des écrans par le rappel ``render_subtitles``
   — ``gui.subtitle_raster``, utilisable hors du fil de l'interface —, écriture ``bdmv.pgs``), écrit
   le dossier du disque puis, si demandé, l'image ISO, en rendant compte de sa progression et en
   s'arrêtant à la demande.

:func:`execute` ne lève pas pour les échecs attendus (outil en erreur, annulation, disque plein) :
il rend un :class:`CompileReport` dont le message s'adresse à l'utilisateur. Il **nettoie ce qu'il a
créé** : rien ne reste d'une écriture du disque échouée ou annulée, ni d'une image ISO inachevée.
Une image ISO qui échoue *après* un dossier complet laisse ce dossier en place — des heures
d'encodage ne sont jamais jetées pour un problème d'image. Aucun fichier qui ne vient pas de lui
n'est jamais supprimé.
"""

from __future__ import annotations

import shutil
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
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
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.pgs import Display, PgsError, write_pgs
from bdstyler.bdmv.plan import SubtitlePlan, SubtitleSource, TitlePlan
from bdstyler.encoders.ffmpeg import extract_text_subtitles
from bdstyler.encoders.iso import IsoBackend, IsoResult, UdfkitBackend
from bdstyler.i18n import format_size, join_list, tr
from bdstyler.models import BackgroundKind, ImageElement, Project
from bdstyler.subtitles import Block, Picture, SubtitleError, SubtitleStyle, read_srt, screens
from bdstyler.tasks import CancelCheck, OperationCancelled, ProgressCallback, TaskContext, ToolError

__all__ = [
    "Assessment",
    "BdmvWriter",  # réexportés : l'interface ne connaît que ce module
    "CompileJob",
    "CompileReport",
    "CompileSettings",
    "IsoBackend",
    "IsoResult",
    "Outcome",
    "PipelineError",
    "RenderAssets",
    "RenderSubtitles",
    "assess",
    "check_outputs",
    "default_iso_backend",
    "default_writer",
    "disc_label",
    "execute",
    "format_duration",
    "prepare",
    "suggest_outputs",
]

#: Produit les images des menus que le plan nomme, dans le dossier donné (Qt : fil de l'interface).
RenderAssets = Callable[[Project, DiscPlan, Path], object]
#: Rend un écran de sous-titres en image ; appelé depuis le fil de travail (voir le module).
RenderSubtitles = Callable[[Sequence[Block], SubtitleStyle], Picture | None]

#: Part de la progression réservée au dossier du disque quand une image ISO suit.
_WRITE_SHARE = 0.90
#: Part de la progression des sous-titres à rendre (extraction, rendu, écriture PGS), s'il y en a.
_SUBTITLE_SHARE = 0.05
#: Rendu : un compte rendu (donc un point d'annulation) tous les N écrans.
_REPORT_EVERY = 10
#: Fichiers et dossiers qu'une écriture du disque crée dans le dossier de sortie.
_DISC_ENTRIES = ("BDMV", "CERTIFICATE")
_WORK_PREFIX = ".bdstyler-work"
#: Fichiers qu'une image ISO laisse à côté d'elle (``udfkit`` : empreinte et manifeste).
_ISO_SIDECARS = (".sha256", ".manifest.json")
_MAX_SUGGESTIONS = 999


def default_writer() -> BdmvWriter:
    """Écrivain du dossier BDMV par défaut (``bdmvkit``, importé seulement à l'écriture)."""
    return BdmvkitWriter()


def default_iso_backend() -> IsoBackend:
    """Fabrique d'image ISO par défaut (``udfkit`` : UDF 2.50 avec métadonnées, relue)."""
    return UdfkitBackend()


# --------------------------------------------------------------------------- #
# Avant de compiler
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Assessment:
    """Ce que l'on sait d'un projet avant de le compiler."""

    plan: DiscPlan | None  # ``None`` : le projet n'est pas compilable
    errors: tuple[str, ...]  # bloquant pour le disque
    warnings: tuple[str, ...]  # dégradations annoncées (jamais bloquant)
    iso_errors: tuple[str, ...] = ()  # bloquant seulement si une image ISO est demandée

    def ready(self, *, iso: bool) -> bool:
        return self.plan is not None and not self.errors and not (iso and self.iso_errors)


@dataclass(frozen=True, slots=True)
class CompileSettings:
    #: Racine du disque (contiendra ``BDMV/`` et ``CERTIFICATE/``) : vide ou absente.
    disc_dir: Path
    #: Image ISO à écrire en plus du dossier, ou ``None``.
    iso_path: Path | None = None
    #: Encodage rapide **non conforme** (essais) : voir ``WriteOptions.draft``.
    draft: bool = False


class PipelineError(ToolError):
    """La compilation ne peut pas commencer ; ``problems`` dit pourquoi."""

    def __init__(self, problems: Sequence[str]) -> None:
        self.problems = tuple(problems)
        super().__init__(
            tr("Compilation impossible : {problems}").format(problems=join_list(self.problems))
        )


def assess(
    project: Project, *, writer: BdmvWriter, iso_backend: IsoBackend | None = None
) -> Assessment:
    """Projet gravable ? Ce qui manque à l'écrivain, ce qu'il ne gère pas, ce qui sera dégradé."""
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
    warnings = tuple(issue.message for issue in plan.warnings) + _missing_pictures(project)
    return Assessment(plan, tuple(errors), warnings, iso_errors)


def _missing_videos(plan: DiscPlan) -> list[str]:
    """Vidéos introuvables : la compilation échouerait, peut-être après des heures d'encodage."""
    return [
        tr(
            "La vidéo du titre « {name} » est introuvable ({source}) : rouvrez le "
            "projet pour la chercher dans un dossier."
        ).format(name=title.name, source=title.source)
        for title in plan.titles
        if not title.source.is_file()
    ]


def _missing_pictures(project: Project) -> tuple[str, ...]:
    """Images de menu introuvables : le disque serait gravé sans elles."""
    found: list[str] = []
    for menu in project.menus:
        background = menu.background
        path = background.image_path
        if background.kind is BackgroundKind.IMAGE and path is not None and not path.is_file():
            found.append(
                tr(
                    "Menu « {menu} » : l'image de fond « {image} » est introuvable ; le fond "
                    "sera de couleur unie."
                ).format(menu=menu.name, image=path.name)
            )
        found.extend(
            tr(
                "Menu « {menu} » : l'image « {image} » est introuvable ; un repère "
                "« Image introuvable » sera gravé à sa place."
            ).format(menu=menu.name, image=element.path.name)
            for element in menu.elements
            if isinstance(element, ImageElement)
            and element.visible
            and element.path is not None
            and not element.path.is_file()
        )
    return tuple(found)


def disc_label(project: Project) -> str:
    """Nom de volume du disque, tel que le plan l'écrira (A–Z, 0–9, ``_``)."""
    return normalize_volume_label(project.disc.volume_label)


def suggest_outputs(base: Path, label: str) -> tuple[Path, Path]:
    """Dossier du disque et image ISO libres dans ``base`` : ``LABEL``, sinon ``LABEL_2``…"""
    for number in range(1, _MAX_SUGGESTIONS + 1):
        name = label if number == 1 else f"{label}_{number}"
        disc_dir, iso_path = base / name, base / f"{name}.iso"
        if _usable_folder(disc_dir) and not _iso_files(iso_path):
            return disc_dir, iso_path
    return base / label, base / f"{label}.iso"  # tout est pris : check_outputs le dira


def check_outputs(settings: CompileSettings) -> list[str]:
    """Problèmes des chemins de sortie (liste vide : on peut écrire)."""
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
        if _inside(iso_path, disc_dir):
            problems.append(tr("L'image ISO ne peut pas être écrite dans le dossier du disque."))
    return problems


# --------------------------------------------------------------------------- #
# Préparation (fil de l'interface)
# --------------------------------------------------------------------------- #
@dataclass(slots=True)
class CompileJob:
    """Compilation prête à lancer : plan, images des menus et réglages (consommée une fois)."""

    plan: DiscPlan
    settings: CompileSettings
    assets_dir: Path  # dossier temporaire des images ; supprimé par ``execute`` ou ``discard``
    writer: BdmvWriter
    iso_backend: IsoBackend | None
    warnings: tuple[str, ...] = field(default=())
    render_subtitles: RenderSubtitles | None = None
    subtitle_style: SubtitleStyle = field(default_factory=SubtitleStyle)

    def discard(self) -> None:
        """Abandonne la compilation sans la lancer (supprime les images préparées)."""
        shutil.rmtree(self.assets_dir, ignore_errors=True)


def prepare(
    project: Project,
    settings: CompileSettings,
    *,
    render_assets: RenderAssets,
    writer: BdmvWriter,
    iso_backend: IsoBackend | None = None,
    render_subtitles: RenderSubtitles | None = None,
) -> CompileJob:
    """Vérifie tout, traduit le projet et produit les images des menus ; lève
    :class:`PipelineError` si la compilation ne peut pas commencer."""
    if settings.iso_path is not None and iso_backend is None:
        raise PipelineError([tr("aucun outil d'image ISO n'est configuré")])
    assessment = assess(project, writer=writer, iso_backend=iso_backend)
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
    except Exception as exc:  # rendu Qt : toute erreur devient un refus de commencer
        shutil.rmtree(assets_dir, ignore_errors=True)
        raise PipelineError([tr("rendu des menus impossible : {error}").format(error=exc)]) from exc
    return CompileJob(
        plan=assessment.plan,
        settings=settings,
        assets_dir=assets_dir,
        writer=writer,
        iso_backend=iso_backend if settings.iso_path is not None else None,
        warnings=assessment.warnings,
        render_subtitles=render_subtitles,
    )


# --------------------------------------------------------------------------- #
# Exécution (fil de travail)
# --------------------------------------------------------------------------- #
class Outcome(StrEnum):
    SUCCEEDED = "succeeded"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class CompileReport:
    outcome: Outcome
    message: str  # résumé pour l'utilisateur
    #: Dossier du disque **complet** conservé (``None`` s'il n'existe pas ou a été retiré).
    disc_dir: Path | None = None
    iso: IsoResult | None = None
    #: Avertissements du plan et de l'écrivain (dégradations, mode brouillon…).
    warnings: tuple[str, ...] = ()
    elapsed_s: float = 0.0


def execute(
    job: CompileJob,
    *,
    progress: ProgressCallback | None = None,
    cancel: CancelCheck | None = None,
) -> CompileReport:
    """Écrit le disque puis l'image ISO ; voir le module pour le nettoyage en cas d'échec.

    Les erreurs *inattendues* (défauts du programme) sont propagées, après nettoyage.
    """
    clock = _Clock()
    try:
        return _run(job, TaskContext(progress, cancel), clock)
    finally:
        job.discard()


def _run(job: CompileJob, context: TaskContext, clock: _Clock) -> CompileReport:
    settings = job.settings
    disc_dir, iso_path = settings.disc_dir, settings.iso_path
    # instantané avant d'écrire : on ne nettoiera qu'un dossier qui était vide ou absent
    created = not disc_dir.exists()
    cleanable = _usable_folder(disc_dir)
    share = _WRITE_SHARE if job.iso_backend is not None and iso_path is not None else 1.0
    subtitles = _SUBTITLE_SHARE * share if _rendered(job.plan) else 0.0
    try:
        context.check()
        _produce_subtitles(job, context.scaled(0.0, subtitles))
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
        if cleanable:
            _remove_disc_output(disc_dir, created=created)
        if isinstance(exc, OperationCancelled):
            return clock.report(
                Outcome.CANCELLED, tr("Compilation annulée : rien n'a été conservé.")
            )
        if isinstance(exc, (ToolError, OSError)):
            return clock.report(
                Outcome.FAILED, tr("La compilation a échoué : {error}").format(error=exc)
            )
        raise
    warnings = (*job.warnings, *result.warnings)
    done = tr("Disque compilé en {duration} : {disc_dir}").format(
        duration=format_duration(clock.elapsed()), disc_dir=disc_dir
    )
    if job.iso_backend is None or iso_path is None:
        return clock.report(Outcome.SUCCEEDED, done, disc_dir=disc_dir, warnings=warnings)

    kept = tr("Le dossier du disque, complet, est conservé : {disc_dir}").format(disc_dir=disc_dir)
    preexisting = set(_iso_files(iso_path))  # jamais supprimés, même en cas d'échec
    try:
        build = context.scaled(share, 1.0)
        iso = job.iso_backend.build(
            disc_dir,
            job.plan.volume_label,
            iso_path,
            progress=build.progress,
            cancel=build.cancel,
        )
    except BaseException as exc:
        _remove_iso_output(iso_path, keep=preexisting)
        if isinstance(exc, OperationCancelled):
            message = tr("Image ISO annulée. {kept}").format(kept=kept)
            return clock.report(Outcome.CANCELLED, message, disc_dir=disc_dir, warnings=warnings)
        if isinstance(exc, (ToolError, OSError)):
            message = tr("L'image ISO n'a pas pu être créée : {error} — {kept}").format(
                error=exc, kept=kept
            )
            return clock.report(Outcome.FAILED, message, disc_dir=disc_dir, warnings=warnings)
        raise
    image = tr("{path} ({size}, relue et vérifiée)") if iso.verified else tr("{path} ({size})")
    done = tr("Disque compilé en {duration} : {disc_dir} — image ISO : {image}").format(
        duration=format_duration(clock.elapsed()),
        disc_dir=disc_dir,
        image=image.format(path=iso.path, size=format_size(iso.size_bytes, 2)),
    )
    return clock.report(Outcome.SUCCEEDED, done, disc_dir=disc_dir, iso=iso, warnings=warnings)


@dataclass(slots=True)
class _Clock:
    """Mesure la durée de la compilation et date chaque compte rendu."""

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
    """Durée lisible : ``0:42``, ``12:05``, ``1:02:03``."""
    total = max(0, round(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


# --------------------------------------------------------------------------- #
# Sous-titres (fil de travail)
# --------------------------------------------------------------------------- #
def _rendered(plan: DiscPlan) -> bool:
    """Vrai si au moins une piste de sous-titres est du texte à rendre en images."""
    return any(sub.rendered for title in plan.titles for sub in title.subtitles)


def _produce_subtitles(job: CompileJob, context: TaskContext) -> None:
    """Écrit, dans le dossier des images, le flux PGS de chaque piste de sous-titres texte.

    Les pistes texte de la vidéo sont d'abord extraites en SRT (une lecture par fichier source,
    toutes pistes ensemble), puis chaque piste est lue, mise à plat en écrans (:func:`screens`),
    rendue écran par écran et écrite en ``.sup`` sous le nom que le plan lui donne.
    """
    tasks = [
        (title, number, sub)
        for title in job.plan.titles
        for number, sub in enumerate(title.subtitles, 1)
        if sub.rendered and sub.asset is not None
    ]
    if not tasks:
        return
    render = job.render_subtitles
    if render is None:  # garanti par prepare ; garde-fou
        raise PipelineError([tr("aucun moteur de rendu n'est fourni pour les sous-titres texte")])
    folder = job.assets_dir / "subtitles"
    folder.mkdir(parents=True, exist_ok=True)

    sources: dict[Path, list[tuple[TitlePlan, SubtitlePlan]]] = {}
    for title, _, sub in tasks:
        if sub.source is SubtitleSource.TEXT:
            sources.setdefault(title.source, []).append((title, sub))
    steps = len(sources) + len(tasks)
    step = 0
    extracted: dict[tuple[Path, int], Path] = {}
    for source, items in sources.items():
        outputs: dict[int, Path] = {}
        for _, sub in items:
            assert sub.stream_index is not None  # piste texte de la source : flux connu
            target = folder / f"extrait{len(extracted) + len(outputs) + 1:02d}.srt"
            outputs.setdefault(sub.stream_index, target)
        duration = max((title.duration_s or 0.0) for title, _ in items) or 1.0
        extract_text_subtitles(
            source,
            outputs,
            duration_s=duration,
            on_fraction=context.window(
                step / steps,
                (step + 1) / steps,
                tr("Extraction des sous-titres de {name}").format(name=source.name),
            ),
            cancel=context.cancel,
        )
        extracted.update({(source, index): path for index, path in outputs.items()})
        step += 1

    style = job.subtitle_style
    for title, number, sub in tasks:
        message = tr("Sous-titres du film {film}, piste {track} ({language})").format(
            film=title.number, track=number, language=sub.language
        )
        context.report(message, step / steps)
        if sub.source is SubtitleSource.FILE:
            assert sub.path is not None
            text_file = sub.path
        else:
            assert sub.stream_index is not None
            text_file = extracted[(title.source, sub.stream_index)]
        shots = screens(read_srt(text_file).cues, duration=title.duration_s)
        displays: list[Display] = []
        for k, shot in enumerate(shots):
            if k % _REPORT_EVERY == 0:
                context.report(message, (step + k / max(1, len(shots))) / steps)
            else:
                context.check()  # l'annulation agit dès l'écran suivant
            picture = render(shot.blocks, style)
            if picture is None:  # un écran a toujours du texte : rien de dessiné = rendu en panne
                raise SubtitleError(
                    tr(
                        "le sous-titre de {start:.3f} s n'a pas pu être dessiné (aucune police "
                        "disponible ?)"
                    ).format(start=shot.start)
                )
            displays.append(Display(shot.start, shot.end, picture))
        assert sub.asset is not None
        target = job.assets_dir / sub.asset
        target.parent.mkdir(parents=True, exist_ok=True)
        write_pgs(
            target,
            displays,
            size=(style.frame_width, style.frame_height),
            fill=style.fill,
            outline=style.outline,
        )
        step += 1
    context.report(tr("Sous-titres prêts"), 1.0)


# --------------------------------------------------------------------------- #
# Rouages
# --------------------------------------------------------------------------- #
def _sentence(text: str) -> str:
    text = text.strip()
    if not text:
        return text
    return text[0].upper() + text[1:] + ("" if text.endswith(".") else ".")


def _usable_folder(path: Path) -> bool:
    """Absent, ou dossier vide (un dossier illisible n'est pas utilisable)."""
    try:
        if not path.exists():
            return True
        return path.is_dir() and not any(path.iterdir())
    except OSError:
        return False


def _iso_files(iso_path: Path) -> list[Path]:
    """L'image et ses fichiers compagnons qui existent déjà."""
    candidates = [iso_path, *(iso_path.with_name(iso_path.name + s) for s in _ISO_SIDECARS)]
    return [path for path in candidates if path.exists()]


def _inside(path: Path, folder: Path) -> bool:
    try:
        path.resolve().relative_to(folder.resolve())
    except ValueError:
        return False
    return True


def _remove_disc_output(disc_dir: Path, *, created: bool) -> None:
    """Retire ce qu'une écriture du disque a pu créer — et seulement cela."""
    if not disc_dir.is_dir():
        return
    for entry in disc_dir.iterdir():
        if entry.name in _DISC_ENTRIES or entry.name.startswith(_WORK_PREFIX):
            if entry.is_dir():
                shutil.rmtree(entry, ignore_errors=True)
            else:
                entry.unlink(missing_ok=True)
    if created and not any(disc_dir.iterdir()):
        disc_dir.rmdir()


def _remove_iso_output(iso_path: Path, *, keep: set[Path]) -> None:
    """Retire une image inachevée ou refusée et ses fichiers compagnons (sauf ``keep``)."""
    for path in (iso_path, *(iso_path.with_name(iso_path.name + s) for s in _ISO_SIDECARS)):
        if path not in keep:
            path.unlink(missing_ok=True)
