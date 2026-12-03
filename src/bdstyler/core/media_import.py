"""Import d'une vidéo dans un titre : analyse ffprobe, pistes, chapitres d'origine, conformité.

Pur (sans Qt) : l'interface appelle :func:`analyze`, puis :func:`new_title` (ajout) ou
:func:`refreshed_fields` (nouvelle analyse), et pousse le résultat par des commandes annulables.

L'analyse est rapide pour un fichier local (ffprobe ne décode rien). Elle peut échouer — ffprobe
absent, fichier illisible — sans bloquer l'import : le titre est alors ajouté « non analysé » et
l'erreur est rapportée à l'utilisateur.

Choix par défaut à l'import (modifiables ensuite) :

* **toutes les pistes audio** du fichier sont retenues, la première par défaut ;
* les **sous-titres** gravables (texte, rendu en images PGS, ou PGS) sont cochés, les autres
  (images DVD/DVB) listés mais décochés ; une piste « forcée » du fichier s'affiche au lancement ;
* les **chapitres du fichier** (MKV, MP4…) sont repris si le titre n'en a pas.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from bdstyler.bdmv.compliance import (
    ComplianceReport,
    SubtitleFormat,
    Verdict,
    check_media,
    describe_audio,
    describe_subtitle,
    subtitle_format,
)
from bdstyler.bdmv.plan import audio_plan_for
from bdstyler.encoders.ffprobe import probe_media
from bdstyler.i18n import format_size, join_list, tr, trn
from bdstyler.models import (
    Chapter,
    EncodingMode,
    MediaInfo,
    SubtitleTrack,
    Title,
    TrackSelection,
)
from bdstyler.tasks import ToolError

__all__ = [
    "Analysis",
    "analyze",
    "audio_tracks_for",
    "chapters_for",
    "describe_title",
    "new_title",
    "refreshed_fields",
    "subtitle_tracks_for",
    "summarize",
    "title_status",
]


@dataclass(frozen=True, slots=True)
class Analysis:
    """Résultat de l'analyse d'un fichier : ``info`` si elle a réussi, ``error`` sinon."""

    path: Path
    info: MediaInfo | None = None
    error: str | None = None

    @property
    def report(self) -> ComplianceReport | None:
        return check_media(self.info) if self.info is not None else None


def analyze(path: Path, probe: Callable[[Path], MediaInfo] | None = None) -> Analysis:
    """Analyse ``path`` ; ne lève pas d'exception pour un échec attendu (outil, fichier)."""
    run = probe or probe_media  # résolu à l'appel : les tests peuvent remplacer ``probe_media``
    try:
        return Analysis(path, info=run(path))
    except ToolError as exc:
        return Analysis(path, error=str(exc))


# --------------------------------------------------------------------------- #
# Du média au titre
# --------------------------------------------------------------------------- #
def audio_tracks_for(info: MediaInfo) -> list[TrackSelection]:
    return [
        TrackSelection(
            stream_index=stream.index,
            enabled=True,
            language=stream.language,
            label=stream.title or describe_audio(stream),
            default=position == 0,
        )
        for position, stream in enumerate(info.audio)
    ]


def subtitle_tracks_for(info: MediaInfo) -> list[SubtitleTrack]:
    """Pistes de sous-titres du fichier : cochées si gravables ; la première piste « forcée »
    gravable s'affiche au lancement du titre (c'est le rôle d'une telle piste)."""
    tracks: list[SubtitleTrack] = []
    default_taken = False
    for stream in info.subtitles:
        usable = subtitle_format(stream.codec) in (SubtitleFormat.TEXT, SubtitleFormat.PGS)
        default = usable and stream.forced and not default_taken
        default_taken = default_taken or default
        tracks.append(
            SubtitleTrack(
                stream_index=stream.index,
                enabled=usable,
                language=stream.language,
                label=stream.title or describe_subtitle(stream),
                default=default,
            )
        )
    return tracks


def chapters_for(info: MediaInfo) -> list[Chapter]:
    """Chapitres du fichier, triés, sans doublon, et contenus dans la durée connue."""
    chapters: list[Chapter] = []
    seen: set[int] = set()
    for source in info.chapters:
        if source.time_ms in seen or (info.duration_ms and source.time_ms >= info.duration_ms):
            continue
        seen.add(source.time_ms)
        chapters.append(
            Chapter(
                time_ms=source.time_ms,
                name=source.title or tr("Chapitre {number}").format(number=len(chapters) + 1),
            )
        )
    return chapters


def new_title(path: Path, analysis: Analysis | None = None) -> Title:
    """Titre prêt à ajouter : nom tiré du fichier, et tout ce que l'analyse a appris."""
    title = Title(name=path.stem, source_path=path)
    if analysis is not None and analysis.info is not None:
        info = analysis.info
        title.media = info
        title.audio_tracks = audio_tracks_for(info)
        title.subtitle_tracks = subtitle_tracks_for(info)
        title.chapters = chapters_for(info)
    return title


def refreshed_fields(title: Title, info: MediaInfo) -> dict[str, Any]:
    """Champs à remplacer après une nouvelle analyse de ``title``.

    Les choix de l'utilisateur sont gardés tant qu'ils restent valables : une sélection de pistes
    n'est refaite que si elle est vide ou vise un flux qui n'existe plus, et les chapitres du
    fichier ne sont repris que si le titre n'en a aucun.
    """
    fields: dict[str, Any] = {"media": info}
    audio_ids = {stream.index for stream in info.audio}
    if not title.audio_tracks or any(t.stream_index not in audio_ids for t in title.audio_tracks):
        fields["audio_tracks"] = audio_tracks_for(info)
    subtitle_ids = {stream.index for stream in info.subtitles}
    embedded = [t for t in title.subtitle_tracks if not t.is_file]
    if not embedded or any(t.stream_index not in subtitle_ids for t in embedded):
        # pistes du fichier refaites ; les fichiers SRT ajoutés à la main sont gardés, après
        files = [t for t in title.subtitle_tracks if t.is_file]
        fresh = subtitle_tracks_for(info)
        if any(t.default for t in files):
            for track in fresh:
                track.default = False  # au plus une piste au lancement : celle déjà choisie
        if fresh or embedded:
            fields["subtitle_tracks"] = fresh + files
    if not title.chapters and info.chapters:
        fields["chapters"] = chapters_for(info)
    return fields


# --------------------------------------------------------------------------- #
# Présentation (texte simple : l'interface le met en forme)
# --------------------------------------------------------------------------- #
def title_status(title: Title) -> tuple[str, str]:
    """(symbole, libellé court) : ✓ conforme, ↻ à convertir, ✗ inutilisable, ? non analysé."""
    if title.media is None:
        return "?", tr("non analysé")
    if title.media.video is None:
        return "✗", tr("aucune piste vidéo")
    report = check_media(title.media)
    if report.remux_possible:
        return "✓", tr("conforme")
    return "↻", tr("à convertir")


def _duration(ms: int) -> str:
    seconds = round(ms / 1000)
    return f"{seconds // 3600}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"


def describe_title(title: Title) -> list[str]:
    """Lignes d'un rapport d'analyse : fichier, flux, verdicts et ce qui sera fait."""
    lines = [
        tr("Fichier : {source_path}").format(source_path=title.source_path)
        if title.source_path
        else tr("Aucun fichier source")
    ]
    info = title.media
    if info is None:
        lines.append(tr("Non analysé : relancez l'analyse (clic droit sur le titre)."))
        return lines
    report = check_media(info)
    facts = [info.container or tr("conteneur inconnu")]
    if info.duration_ms:
        facts.append(_duration(info.duration_ms))
    if info.size_bytes:
        facts.append(format_size(info.size_bytes))
    lines.append(" · ".join(facts))
    if report.video is not None:
        check = report.video
        if check.verdict is Verdict.KEEP:
            verdict = tr("conforme")
            if title.encoding is not EncodingMode.TRANSCODE:
                verdict += " — " + tr("ré-encodée quand même : le remux n'existe pas encore")
        else:
            verdict = tr("à convertir : {reasons}").format(reasons=join_list(check.reasons))
        lines.append(
            tr("Vidéo : {description} — {verdict}").format(
                description=check.description, verdict=verdict
            )
        )
    selected = {t.stream_index for t in title.audio_tracks if t.enabled}
    for stream in info.audio:
        audio_check = report.audio_check(stream.index)
        assert audio_check is not None
        if title.audio_tracks and stream.index not in selected:
            action = tr("non retenue")
        else:
            plan = audio_plan_for(stream, stream.language, stream.index)
            action = (
                tr("copiée telle quelle")
                if plan.copy
                else tr("encodée en AC-3 {channels} canaux").format(channels=plan.channels)
            )
        reasons = f" ({join_list(audio_check.reasons)})" if audio_check.reasons else ""
        lines.append(
            tr("Audio #{index} : {description} — {action}{reasons}").format(
                index=stream.index,
                description=audio_check.description,
                action=action,
                reasons=reasons,
            )
        )
    lines.extend(
        tr("Sous-titres #{index} : {description} — pas encore gravés").format(
            index=check.index, description=check.description
        )
        for check in report.subtitles
    )
    if info.chapters:
        lines.append(tr("Chapitres dans le fichier : {count}").format(count=len(info.chapters)))
    lines.extend(tr("Remarque : {note}").format(note=note) for note in report.notes)
    return lines


def summarize(analyses: Sequence[Analysis]) -> str:
    """Bilan d'un import, pour la barre d'état."""
    counts = dict.fromkeys(("✓", "↻", "?", "✗"), 0)  # par symbole : le libellé est traduit
    for analysis in analyses:
        counts[title_status(new_title(analysis.path, analysis))[0]] += 1
    labels = {
        "✓": trn("{count} conforme", "{count} conformes", counts["✓"]),
        "↻": trn("{count} à convertir", "{count} à convertir", counts["↻"]),
        "?": trn("{count} non analysé", "{count} non analysés", counts["?"]),
        "✗": trn("{count} sans piste vidéo", "{count} sans piste vidéo", counts["✗"]),
    }
    added = len(analyses)
    parts = [trn("{count} titre ajouté", "{count} titres ajoutés", added).format(count=added)]
    parts += [labels[symbol].format(count=count) for symbol, count in counts.items() if count]
    errors = [analysis.error for analysis in analyses if analysis.error]
    text = " — ".join([parts[0], ", ".join(parts[1:])]) if len(parts) > 1 else parts[0]
    return f"{text}. {errors[0]}" if errors else text
