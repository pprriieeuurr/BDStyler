"""Écrivain de dossier BDMV fondé sur la bibliothèque facultative ``bdmvkit``.

``bdmvkit`` (LGPL-3.0-or-later, Python pur, sans dépendance) est jeune et son API est déclarée
expérimentale : ce module est le **seul** endroit qui la connaît, et il l'importe *à la demande*
(le reste de l'application tourne sans). Les résultats du spike qui a validé ce choix, ses
limites et les risques matériels sont dans docs/SPIKE_BDMVKIT.md.

Déroulement de :meth:`BdmvkitWriter.write` :

1. contrôles préalables (prérequis, plan pris en charge, sources et images présentes, sortie vide)
   et analyse des sources (``ffprobe`` : flux vidéo et audio, durée de l'image) ;
2. encodage de chaque film en clip ``.m2ts`` conforme (ffmpeg + x264 « bluray-compat ») ;
3. ajout des films et des menus à ``bdmvkit.Disc`` puis écriture du dossier (listes de lecture,
   infos de clips, ``index.bdmv``, ``MovieObject.bdmv``, flux IG des menus) ;
4. **correction des ATS** de chaque clip (:mod:`bdstyler.bdmv.ats`) : ffmpeg écrit des
   horodatages d'arrivée sans rapport avec le temps.

L'étape 2 n'appelle pas ``bdmvkit.encode.encode_clip`` (un ``subprocess.run`` bloquant, sans
progression) : :func:`_clip_command` construit **la même commande** — mêmes filtres, réglages x264
et PID, à partir des fonctions de ``bdmvkit.encode`` ; un test le vérifie sur la version épinglée —
et :func:`~bdstyler.encoders.ffmpeg.run_ffmpeg` la lance : progression réelle de chaque film et
arrêt immédiat de ffmpeg à l'annulation. Seule différence voulue : les flux sont désignés par leur
index absolu (``0:2``, celui de l'analyse) et non par leur rang (``0:a:1``), ce qui écarte les
images de couverture.

Sous-titres : chaque piste du plan arrive soit en flux PGS déjà produit (``.sup`` du dossier des
images, rendu à partir d'un texte par ``core.pipeline``), soit en flux PGS de la source, recopié ;
les deux sont multiplexés tels quels (``-c:s copy``) avec le PID que les listes de lecture leur
donnent.

L'écriture du dossier (étape 3 : encodage des menus, lecture des clips) reste un appel bloquant de
``bdmvkit`` : une annulation demandée pendant cette étape prend effet à sa fin.

Limites connues de ``bdmvkit`` 0.8.0, signalées par :meth:`BdmvkitWriter.unsupported` : disque 1080
uniquement (cadences 23.976, 25 et 29.97 ; menus 1920×1080).
"""

from __future__ import annotations

import importlib
import shutil
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from bdstyler.bdmv.ats import AtsError, rewrite_ats
from bdstyler.bdmv.backend import WriteOptions, WriteResult
from bdstyler.bdmv.plan import (
    AudioPlan,
    ButtonPlan,
    Destination,
    DestinationKind,
    DiscPlan,
    SubtitlePlan,
    TitlePlan,
)
from bdstyler.encoders.ffmpeg import FfmpegError, run_ffmpeg
from bdstyler.encoders.ffprobe import ProbeError, probe_media
from bdstyler.encoders.tools import TOOL_HINT
from bdstyler.i18n import join_list, tr, tr_noop, trn
from bdstyler.models import MediaInfo
from bdstyler.tasks import (
    BackendError,
    BackendUnavailableError,
    CancelCheck,
    ProgressCallback,
    TaskContext,
    UnsupportedPlanError,
)

__all__ = ["BdmvkitWriter"]

#: Cadences acceptées par ``Disc.add_title`` de bdmvkit 0.8.0 (disque 1080 seulement).
_SUPPORTED_RATES = frozenset({(24000, 1001), (25, 1), (30000, 1001)})
_MENU_SIZE = (1920, 1080)
#: Parts de la progression globale : encodage des films (au prorata de leur durée), puis écriture
#: du dossier, puis correction des ATS.
_ENCODE_SHARE = 0.80
_DISC_SHARE = 0.92
#: Source de silence : piste demandée pour un fichier sans son (comme ``encode_clip``).
_SILENCE = ("-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000")
_DRAFT_WARNING = tr_noop(
    "Mode brouillon : vidéo encodée en profil Baseline, NON conforme Blu-ray — ne pas graver."
)


def _action(destination: Destination, slugs: dict[int, str]) -> str:
    """Destination du plan → chaîne d'action de bdmvkit (``title:1``, ``menu:m1``…)."""
    if destination.kind is DestinationKind.TITLE:
        return f"title:{destination.number}"
    if destination.kind is DestinationKind.CHAPTER:
        return f"chapter:{destination.number}:{destination.chapter}"
    if destination.kind is DestinationKind.MENU:
        return f"menu:{slugs[destination.number]}"
    return "stop"


def _button_arguments(
    button: ButtonPlan, slugs: dict[int, str]
) -> tuple[str | None, int | None, int | None]:
    """(action, audio, sous-titres) d'un ``MenuButton`` : bdmvkit exécute *un* saut, précédé des
    réglages ; sans saut, un réglage devient lui-même l'action (le bouton reste dans le menu)."""
    if button.jump is not None:
        return _action(button.jump, slugs), button.audio, button.subtitle
    if button.audio is not None:
        return f"audio:{button.audio}", None, button.subtitle
    if button.subtitle is not None:
        return (
            ("subtitle:off" if button.subtitle == 0 else f"subtitle:{button.subtitle}"),
            None,
            None,
        )
    return None, None, None


def _navigation(button: ButtonPlan) -> dict[str, str]:
    """Voisins d'un bouton ; « ne bouge pas » s'écrit en désignant le bouton lui-même."""
    neighbors = button.neighbors
    return {
        "up": neighbors.up or button.id,
        "down": neighbors.down or button.id,
        "left": neighbors.left or button.id,
        "right": neighbors.right or button.id,
    }


@dataclass(frozen=True, slots=True)
class _ClipTrack:
    """Piste audio d'un clip : flux source (index absolu ; ``None`` : silence), codec, canaux."""

    stream: int | None
    codec: str  # « ac3 », « lpcm » ou « copy » (flux repris tel quel)
    channels: int


@dataclass(frozen=True, slots=True)
class _ClipSubtitle:
    """Piste de sous-titres d'un clip : flux ``.sup`` produit, ou flux PGS de la source."""

    sup: Path | None = None
    stream: int | None = None


@dataclass(frozen=True, slots=True)
class _ClipJob:
    """Ce que l'analyse des sources apprend pour encoder un film."""

    title: TitlePlan
    video_stream: int  # index absolu du flux vidéo (jamais une image de couverture)
    tracks: tuple[_ClipTrack, ...]
    duration_s: float  # durée de l'image : elle fixe la fin du clip
    subtitles: tuple[_ClipSubtitle, ...] = ()


def _clip_command(
    encode: Any,
    formats: Any,
    ffmpeg: str,
    job: _ClipJob,
    out: Path,
    *,
    fps: tuple[int, int],
    draft: bool,
) -> list[str]:
    """Commande ffmpeg du clip d'un film : celle de ``bdmvkit.encode.encode_clip`` (0.8.0).

    L'image est ajustée au cadre 1920×1080 ; le son encodé est complété de silence pour que
    l'image seule décide de la fin (``-t`` : sa durée) ; une piste sans flux source devient du
    silence ; les débuts de chapitres deviennent des images clés ; chaque flux reçoit le PID que
    les listes de lecture citent.
    """
    title = job.title
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(title.source)]
    graph = [f"[0:{job.video_stream}]{encode.fit_filter(fps)}[v]"]
    sound: list[str] = []
    codecs: list[str] = []
    silence: int | None = None  # numéro de l'entrée « silence », ajoutée une seule fois
    for k, track in enumerate(job.tracks):
        if track.stream is None:
            if silence is None:
                silence = command.count("-i")
                command += _SILENCE
            sound += ["-map", f"{silence}:a:0"]
        elif track.codec == "copy":
            sound += ["-map", f"0:{track.stream}"]
        else:
            graph.append(f"[0:{track.stream}]apad[a{k}]")
            sound += ["-map", f"[a{k}]"]
        codecs += encode.audio_args(track.codec, track.channels, k)
    subtitles: list[str] = []
    for subtitle in job.subtitles:  # flux .sup produits : entrées après le son (comme bdmvkit)
        if subtitle.sup is not None:
            subtitles += ["-map", f"{command.count('-i')}:s:0"]
            command += ["-i", str(subtitle.sup)]
        else:
            subtitles += ["-map", f"0:{subtitle.stream}"]
    keys = [time for time in title.chapters if time > 0]
    command += ["-filter_complex", ";".join(graph), "-map", "[v]", *sound, *subtitles]
    command += [*encode.video_args(fps, formats.MAX_VIDEO_BPS, draft, keys), *codecs]
    if job.subtitles:
        command += ["-c:s", "copy"]
    command += ["-streamid", f"0:{formats.VIDEO_PID}"]
    for k in range(len(job.tracks)):
        command += ["-streamid", f"{1 + k}:{formats.AUDIO_PID + k}"]
    for k in range(len(job.subtitles)):
        command += ["-streamid", f"{1 + len(job.tracks) + k}:{formats.PG_PID + k}"]
    command += [
        "-t", f"{job.duration_s:.3f}", "-f", "mpegts", "-mpegts_m2ts_mode", "1",
        "-mpegts_pmt_start_pid", str(formats.PMT_PID), str(out),
    ]  # fmt: skip
    return command


def _clip_track(title: TitlePlan, audio: AudioPlan, audio_streams: Sequence[int]) -> _ClipTrack:
    """Piste du clip pour ``audio`` ; ``audio_streams`` : index des flux audio du fichier.

    Sans flux désigné, c'est le premier flux audio du fichier — ou du silence s'il n'en a pas.
    """
    stream = audio.stream_index
    if stream is None:
        stream = audio_streams[0] if audio_streams else None
    elif stream not in audio_streams:
        raise BackendError(
            tr("« {title} » : le flux {stream} n'est pas une piste audio de {file}").format(
                title=title.name, stream=stream, file=title.source.name
            )
        )
    codec = "copy" if audio.copy else audio.codec
    if stream is None and codec == "copy":
        raise BackendError(
            tr("« {title} » : aucune piste audio à copier dans {file}").format(
                title=title.name, file=title.source.name
            )
        )
    return _ClipTrack(stream=stream, codec=codec, channels=audio.channels)


def _clip_subtitle(
    title: TitlePlan, subtitle: SubtitlePlan, info: MediaInfo, assets_dir: Path
) -> _ClipSubtitle:
    """Piste de sous-titres du clip ; un flux PGS de la source doit encore y être."""
    if subtitle.asset is not None:
        return _ClipSubtitle(sup=(assets_dir / subtitle.asset).resolve())
    pgs = {s.index for s in info.subtitles if s.codec == "hdmv_pgs_subtitle"}
    if subtitle.stream_index not in pgs:
        raise BackendError(
            tr(
                "« {title} » : le flux {stream} n'est pas une piste de sous-titres PGS de {file}"
            ).format(title=title.name, stream=subtitle.stream_index, file=title.source.name)
        )
    return _ClipSubtitle(stream=subtitle.stream_index)


def _import_kit() -> tuple[Any, Any, Any]:
    """``bdmvkit``, ``bdmvkit.encode`` et ``bdmvkit.formats``, importés à la demande."""
    try:
        return (
            importlib.import_module("bdmvkit"),
            importlib.import_module("bdmvkit.encode"),
            importlib.import_module("bdmvkit.formats"),
        )
    except ImportError as exc:
        raise BackendUnavailableError(
            tr(
                "La bibliothèque « bdmvkit » n'est pas installée "
                '(pip install "bdstyler[bdmvkit]").'
            )
        ) from exc


class BdmvkitWriter:
    """Écrit un dossier BDMV avec ``bdmvkit`` (voir le module pour le déroulement)."""

    name = "bdmvkit"

    # ------------------------------------------------------------------ contrat
    def missing_requirements(self) -> list[str]:
        missing: list[str] = []
        try:
            importlib.import_module("bdmvkit")
        except ImportError:
            missing.append(
                tr('la bibliothèque Python « bdmvkit » (pip install "bdstyler[bdmvkit]")')
            )
        missing.extend(
            tr("« {tool} » ({hint})").format(tool=tool, hint=tr(TOOL_HINT))
            for tool in ("ffmpeg", "ffprobe")
            if shutil.which(tool) is None
        )
        return missing

    def unsupported(self, plan: DiscPlan) -> list[str]:
        problems: list[str] = []
        if not plan.titles:
            problems.append(tr("au moins un titre est nécessaire"))
        rate = (plan.frame_rate.numerator, plan.frame_rate.denominator)
        if rate not in _SUPPORTED_RATES:
            problems.append(
                tr(
                    "cadence de {label} i/s non prise en charge (23.976, 25 ou 29.97 seulement)"
                ).format(label=plan.frame_rate.label)
            )
        problems.extend(
            tr("menu « {name} » en {width}×{height} : seul 1920×1080 est géré").format(
                name=menu.name, width=menu.width, height=menu.height
            )
            for menu in plan.menus
            if (menu.width, menu.height) != _MENU_SIZE
        )
        return problems

    def write(
        self,
        plan: DiscPlan,
        assets_dir: Path,
        out_dir: Path,
        *,
        options: WriteOptions | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> WriteResult:
        options = options or WriteOptions()
        context = TaskContext(progress, cancel)
        missing = self.missing_requirements()
        if missing:
            raise BackendUnavailableError(
                tr("Éléments manquants : {items}").format(items=join_list(missing))
            )
        problems = self.unsupported(plan)
        if problems:
            raise UnsupportedPlanError(problems)
        self._preflight(plan, assets_dir, out_dir)
        kit, encode, formats = _import_kit()
        context.report(tr("Analyse des sources"), 0.0)
        jobs = self._clip_jobs(plan, assets_dir, context)  # avant d'écrire quoi que ce soit

        out_dir.mkdir(parents=True, exist_ok=True)
        owns_work_dir = options.work_dir is None
        work_dir = options.work_dir or Path(tempfile.mkdtemp(prefix=".bdstyler-work-", dir=out_dir))
        work_dir.mkdir(parents=True, exist_ok=True)
        try:
            disc = self._build_disc(
                kit, encode, formats, plan, jobs, assets_dir.resolve(), work_dir, options, context
            )
            context.report(
                tr("Écriture du disque : listes de lecture, menus, index…"), _ENCODE_SHARE
            )
            try:
                disc.write(str(out_dir), move=True, play_all=False, fast=options.draft)
            except kit.BdmvError as exc:
                raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
            clips = self._fix_ats(out_dir, context)
        finally:
            if owns_work_dir and not options.keep_work_dir:
                shutil.rmtree(work_dir, ignore_errors=True)
        context.report(tr("Dossier BDMV terminé"), 1.0)
        return WriteResult(
            disc_dir=out_dir,
            clips=tuple(clips),
            warnings=(tr(_DRAFT_WARNING),) if options.draft else (),
        )

    # ------------------------------------------------------------------ étapes
    def _preflight(self, plan: DiscPlan, assets_dir: Path, out_dir: Path) -> None:
        problems = [
            tr("source introuvable : {source}").format(source=title.source)
            for title in plan.titles
            if not title.source.is_file()
        ]
        problems += [
            tr("sous-titres manquants : {asset}").format(asset=subtitle.asset)
            for title in plan.titles
            for subtitle in title.subtitles
            if subtitle.asset is not None and not (assets_dir / subtitle.asset).is_file()
        ]
        for menu in plan.menus:
            wanted = [menu.background]
            for button in menu.buttons:
                wanted += [button.images.normal, button.images.selected, button.images.activated]
            problems += [
                tr("image manquante : {name}").format(name=name)
                for name in wanted
                if not (assets_dir / name).is_file()
            ]
        if problems:
            shown = join_list(problems[:5])
            others = len(problems) - 5
            more = (
                trn(" (+ {count} autre)", " (+ {count} autres)", others).format(count=others)
                if others > 0
                else ""
            )
            raise BackendError(
                tr("Préparation impossible : {shown}{more}").format(shown=shown, more=more)
            )
        if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
            raise BackendError(
                tr("Le dossier de sortie « {out_dir} » doit être vide ou absent.").format(
                    out_dir=out_dir
                )
            )

    def _clip_jobs(self, plan: DiscPlan, assets_dir: Path, context: TaskContext) -> list[_ClipJob]:
        """Analyse chaque source (une fois par fichier) : flux vidéo, pistes, durée."""
        infos: dict[Path, MediaInfo] = {}
        jobs: list[_ClipJob] = []
        for title in plan.titles:
            context.check()
            if title.source not in infos:
                infos[title.source] = self._probe(title.source)
            info = infos[title.source]
            if info.video is None:
                raise BackendError(
                    tr("« {title} » : {file} ne contient aucune piste vidéo.").format(
                        title=title.name, file=title.source.name
                    )
                )
            duration_ms = info.video.duration_ms or info.duration_ms
            if duration_ms <= 0:
                raise BackendError(
                    tr("« {title} » : durée de {file} inconnue.").format(
                        title=title.name, file=title.source.name
                    )
                )
            audio_streams = [stream.index for stream in info.audio]
            jobs.append(
                _ClipJob(
                    title=title,
                    video_stream=info.video.index,
                    tracks=tuple(_clip_track(title, audio, audio_streams) for audio in title.audio),
                    duration_s=duration_ms / 1000,
                    subtitles=tuple(
                        _clip_subtitle(title, subtitle, info, assets_dir)
                        for subtitle in title.subtitles
                    ),
                )
            )
        return jobs

    def _build_disc(
        self,
        kit: Any,
        encode: Any,
        formats: Any,
        plan: DiscPlan,
        jobs: Sequence[_ClipJob],
        assets_dir: Path,
        work_dir: Path,
        options: WriteOptions,
        context: TaskContext,
    ) -> Any:
        """Encode les films puis remplit un ``bdmvkit.Disc`` (films d'abord : leurs numéros)."""
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:  # déjà contrôlé par missing_requirements ; garde-fou
            raise BackendUnavailableError(
                tr("« ffmpeg » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
            )
        fps = (plan.frame_rate.numerator, plan.frame_rate.denominator)
        slugs = {menu.number: menu.slug for menu in plan.menus}
        disc = kit.Disc(
            first_play=_action(plan.first_play, slugs),
            title_key=_action(plan.top_menu, slugs) if plan.top_menu is not None else None,
        )
        total = sum(job.duration_s for job in jobs)
        elapsed = 0.0
        for job in jobs:
            title = job.title
            # chaque film occupe une part de la progression proportionnelle à sa durée
            start = _ENCODE_SHARE * elapsed / total
            elapsed += job.duration_s
            end = _ENCODE_SHARE * elapsed / total
            message = tr("Encodage du film {number}/{count} : {name}").format(
                number=title.number, count=len(jobs), name=title.name
            )
            context.report(message, start)
            clip = work_dir / f"title{title.number:02d}.m2ts"
            command = _clip_command(
                encode, formats, ffmpeg, job, clip, fps=fps, draft=options.draft
            )
            try:
                run_ffmpeg(
                    command,
                    duration_s=job.duration_s,
                    on_fraction=context.window(start, end, message),
                    cancel=context.cancel,
                )
            except FfmpegError as exc:
                clip.unlink(missing_ok=True)
                raise BackendError(
                    tr("Encodage de « {name} » impossible — {error}").format(
                        name=title.name, error=exc
                    )
                ) from exc
            except BaseException:
                clip.unlink(missing_ok=True)  # clip partiel d'un encodage annulé
                raise
            try:
                number = disc.add_title(
                    str(clip),
                    fps=fps,
                    chapters=list(title.chapters),
                    audio=[(a.codec, a.channels, a.language) for a in title.audio],
                    subtitles=[subtitle.language for subtitle in title.subtitles],
                    default_subtitle=title.default_subtitle,
                    end=_action(title.end, slugs),
                )
            except kit.BdmvError as exc:
                raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
            if number != title.number:  # invariant : films numérotés dans l'ordre du plan
                raise BackendError(
                    tr("Numérotation incohérente : film {planned} → {written}").format(
                        planned=title.number, written=number
                    )
                )
        for menu in plan.menus:
            context.check()
            buttons = []
            for button in menu.buttons:
                action, audio, subtitle = _button_arguments(button, slugs)
                buttons.append(
                    kit.MenuButton(
                        button.id,
                        button.rect.x,
                        button.rect.y,
                        str(assets_dir / button.images.selected),
                        activated=str(assets_dir / button.images.activated),
                        normal=str(assets_dir / button.images.normal),
                        action=action,
                        nav=_navigation(button),
                        audio=audio,
                        subtitle=subtitle,
                    )
                )
            try:
                disc.add_menu(
                    menu.slug,
                    str(assets_dir / menu.background),
                    buttons,
                    fps=fps,
                    default=menu.default_button,
                )
            except kit.BdmvError as exc:
                raise BackendError(tr("bdmvkit : {error}").format(error=exc)) from exc
        return disc

    def _fix_ats(self, out_dir: Path, context: TaskContext) -> list[Path]:
        clips = sorted((out_dir / "BDMV" / "STREAM").glob("*.m2ts"))
        span = 1.0 - _DISC_SHARE
        for position, clip in enumerate(clips):
            sub = context.scaled(
                _DISC_SHARE + span * position / len(clips),
                _DISC_SHARE + span * (position + 1) / len(clips),
            )
            try:
                rewrite_ats(clip, context=sub)
            except AtsError as exc:
                raise BackendError(
                    tr("Correction des ATS impossible pour {name} : {error}").format(
                        name=clip.name, error=exc
                    )
                ) from exc
        return clips

    # ------------------------------------------------------------------ analyse
    def _probe(self, source: Path) -> MediaInfo:
        try:
            return probe_media(source)
        except ProbeError as exc:
            raise BackendError(str(exc)) from exc
