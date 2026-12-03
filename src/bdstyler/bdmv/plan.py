"""Plan de disque : le projet traduit en numéros, destinations et images de format Blu-ray.

:func:`compile_project` est la *frontière* entre l'application (modèles, éditeur, rasterisation
Qt) et les écrivains de disque (``bdmvkit`` aujourd'hui, un écrivain natif demain). Le plan ne
contient que des données simples — numéros, destinations typées, chemins *relatifs* d'images —,
sérialisables en JSON, sans aucun import de Qt ni d'une bibliothèque de disque.

Conventions de numérotation, communes à tous les écrivains :

* les **films** sont numérotés de 1 à n dans l'ordre du projet ;
* les **menus** sont numérotés de 1 à m, le menu principal en premier ; sur le disque ce sont des
  titres interactifs placés *après* les films (:meth:`DiscPlan.menu_title_number`) ;
* les **chapitres** sont numérotés à partir de 1 dans l'ordre chronologique. Un chapitre à 0 s
  existe toujours sur le disque : si le projet n'en place pas un au tout début, il est ajouté
  et les numéros demandés par les actions sont décalés d'autant (le plan s'en charge).
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from bdstyler.bdmv.compliance import (
    SubtitleFormat,
    Verdict,
    check_audio,
    check_video,
    describe_audio,
    describe_subtitle,
    is_lossless,
    subtitle_format,
)
from bdstyler.i18n import join_list, tr, trn
from bdstyler.models import (
    Action,
    ActionKind,
    AudioStreamInfo,
    BackgroundKind,
    Button,
    ButtonState,
    EncodingMode,
    FrameRate,
    Issue,
    MediaInfo,
    Menu,
    Project,
    Rect,
    ScanType,
    Severity,
    SubtitleTrack,
    Title,
    from_jsonable,
    to_jsonable,
    validate_project,
)

__all__ = [
    "MAX_SUBTITLE_TRACKS",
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
    "SubtitlePlan",
    "SubtitleSource",
    "TitlePlan",
    "audio_plan_for",
    "compile_project",
    "normalize_volume_label",
    "plan_from_json",
    "plan_to_json",
    "subtitle_source_for",
]

#: Nombre maximal de canaux qu'on demande à l'encodeur AC-3 (5.1) ; au-delà : mixage descendant.
_AC3_SURROUND = 6
#: Pistes de sous-titres gravées au plus par titre (les disques du commerce en ont rarement plus).
MAX_SUBTITLE_TRACKS = 32
#: Taille d'image pour laquelle un flux PGS de la source est fait, seule recopiable telle quelle.
_PGS_FRAME = (1920, 1080)
_STYLED_TEXT = frozenset({"ass", "ssa"})


# --------------------------------------------------------------------------- #
# Données du plan
# --------------------------------------------------------------------------- #
class DestinationKind(StrEnum):
    STOP = "stop"  # rien ne suit : le lecteur s'arrête
    TITLE = "title"  # un film, depuis le début
    CHAPTER = "chapter"  # un film, depuis un chapitre
    MENU = "menu"  # un menu


@dataclass(frozen=True, slots=True, kw_only=True)
class Destination:
    """Où va la lecture : un film (``number``), un chapitre de film, un menu ou nulle part.

    ``number`` est le numéro de *film* ou de *menu* selon ``kind`` ; ``chapter`` ne sert qu'à
    ``CHAPTER`` et compte à partir de 1 (chapitre à 0 s compris, voir le module).
    """

    kind: DestinationKind = DestinationKind.STOP
    number: int = 0
    chapter: int = 1

    def __post_init__(self) -> None:
        if self.kind is not DestinationKind.STOP and self.number < 1:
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


@dataclass(frozen=True, slots=True, kw_only=True)
class AudioPlan:
    """Une piste audio du disque.

    ``stream_index`` est l'index ffprobe *absolu* du flux dans le fichier source (celui de
    ``TrackSelection.stream_index``) ; ``None`` = premier flux audio du fichier. ``codec`` est le
    codec *sur le disque* (toujours de l'AC-3 pour l'instant) ; ``copy`` dit si le flux source est
    repris tel quel (AC-3 déjà conforme, voir :mod:`bdstyler.bdmv.compliance`) ou encodé.
    """

    codec: str = "ac3"
    channels: int = 2
    language: str = "und"  # ISO 639-2
    stream_index: int | None = None
    copy: bool = False

    def __post_init__(self) -> None:
        if self.channels < 1:
            raise ValueError(tr("AudioPlan : au moins un canal"))


class SubtitleSource(StrEnum):
    """D'où viennent les images d'une piste de sous-titres du disque."""

    FILE = "file"  # fichier SRT à part, rendu en images PGS
    TEXT = "text"  # flux texte de la source (SRT, ASS…), extrait puis rendu en images PGS
    PGS = "pgs"  # flux PGS de la source, repris tel quel


@dataclass(frozen=True, slots=True, kw_only=True)
class SubtitlePlan:
    """Une piste de sous-titres du disque (sa place dans ``TitlePlan.subtitles`` = son numéro).

    ``FILE`` : ``path`` ; ``TEXT`` et ``PGS`` : ``stream_index``, index ffprobe *absolu* du flux
    dans la source. ``asset`` (``FILE`` et ``TEXT``) : nom, relatif au dossier des images, du flux
    PGS que la compilation produit avant d'écrire le disque (``core.pipeline``), comme elle
    produit les images des menus.
    """

    source: SubtitleSource
    language: str = "und"  # ISO 639-2
    path: Path | None = None
    stream_index: int | None = None
    asset: str | None = None

    @property
    def rendered(self) -> bool:
        """Vrai si la piste est du texte à rendre en images (et non un flux PGS à recopier)."""
        return self.source is not SubtitleSource.PGS


@dataclass(frozen=True, slots=True, kw_only=True)
class TitlePlan:
    """Un film du disque : source, chapitres, pistes audio et sous-titres, ce qui suit sa fin."""

    number: int
    source_id: str  # ``Title.id`` d'origine
    name: str
    source: Path
    #: Débuts de chapitres en secondes, croissants ; commence toujours par 0.0.
    chapters: tuple[float, ...]
    audio: tuple[AudioPlan, ...]
    end: Destination = STOP
    subtitles: tuple[SubtitlePlan, ...] = ()
    #: Piste de sous-titres affichée dès le lancement (numéro, à partir de 1) ; ``None`` : aucune.
    default_subtitle: int | None = None
    #: Durée connue de la source (s), d'après l'analyse ; ``None`` si le titre n'est pas analysé.
    duration_s: float | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ButtonImages:
    """Chemins (relatifs au dossier d'images) des trois états rasterisés d'un bouton."""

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
    """Boutons voisins (identifiants) ; ``None`` = la touche ne déplace pas la sélection."""

    up: str | None = None
    down: str | None = None
    left: str | None = None
    right: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ButtonPlan:
    """Un bouton : position, images, voisins et ce qu'il déclenche.

    ``jump`` : destination (``None`` = le bouton reste dans le menu). ``audio`` et ``subtitle``
    sont des réglages exécutés *avant* le saut : ``audio`` = numéro de piste (à partir de 1) ;
    ``subtitle`` = numéro de piste, ``0`` pour désactiver, ``None`` pour ne rien changer.
    """

    id: str  # ``Button.id`` d'origine
    label: str
    rect: Rect
    images: ButtonImages
    neighbors: NeighborsPlan
    jump: Destination | None = None
    audio: int | None = None
    subtitle: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class MenuPlan:
    """Un menu : un fond rasterisé et ses boutons, prêts pour un flux IG."""

    number: int
    #: Identifiant court stable (« m1 »…) que les écrivains emploient dans leurs actions.
    slug: str
    source_id: str  # ``Menu.id`` d'origine
    name: str
    width: int
    height: int
    background: str  # chemin relatif de l'image de fond
    default_button: str  # identifiant du bouton sélectionné à l'ouverture
    buttons: tuple[ButtonPlan, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class DiscPlan:
    """Tout ce qu'un écrivain de disque doit savoir, et rien d'autre."""

    name: str
    volume_label: str
    frame_rate: FrameRate
    first_play: Destination
    #: Cible de la touche « Menu » de la télécommande ; ``None`` s'il n'y a aucun menu.
    top_menu: Destination | None
    titles: tuple[TitlePlan, ...]
    menus: tuple[MenuPlan, ...]
    #: Ce qui sera dégradé ou ignoré (jamais bloquant) ; voir ``Issue.code``.
    warnings: tuple[Issue, ...] = ()

    def menu_title_number(self, menu_number: int) -> int:
        """Numéro de *titre BD* du menu ``menu_number`` : les films d'abord, puis les menus."""
        return len(self.titles) + menu_number


class PlanError(ValueError):
    """Le projet ne peut pas être compilé ; ``issues`` détaille les erreurs bloquantes."""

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
# Sérialisation (débogage, tests, export du plan)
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
#: Anomalies de ``validate_project`` que la compilation traite en *erreurs* (sous le même code).
_PROMOTED_CODES = frozenset({"project.no_title", "title.no_source", "menu.no_buttons"})
_LABEL_FALLBACK = "BDSTYLER"


def normalize_volume_label(text: str, fallback: str = _LABEL_FALLBACK) -> str:
    """Nom de volume sûr pour UDF : A–Z, 0–9 et ``_`` seulement, 32 caractères au plus."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Z0-9_]+", "_", ascii_text.upper()).strip("_")[:32].rstrip("_")
    return cleaned or fallback


def compile_project(project: Project) -> DiscPlan:
    """Traduit ``project`` en :class:`DiscPlan` ; lève :class:`PlanError` si c'est impossible.

    Aucun fichier n'est lu ni écrit : les images sont seulement *nommées* (voir
    ``gui.menu_raster.render_menu_assets`` qui les produit) et les sources seulement *citées*.
    """
    issues = validate_project(project)
    blocking = [i for i in issues if i.severity is Severity.ERROR] + _blocking_issues(project)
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

    title_plans: list[TitlePlan] = []
    for title in project.titles:
        assert title.source_path is not None  # garanti par _blocking_issues
        audio, audio_notes = _audio_plans(title)
        subtitles, default_subtitle, subtitle_notes = _subtitle_plans(title, films[title.id])
        end, end_notes = _follow_up(
            numbering,
            title.end_action,
            tr("Fin du titre « {name} »").format(name=title.name),
            title.id,
        )
        warnings += audio_notes + subtitle_notes + end_notes
        warnings += _title_notes(title, project.disc.frame_rate)
        title_plans.append(
            TitlePlan(
                number=films[title.id],
                source_id=title.id,
                name=title.name,
                source=title.source_path,
                chapters=_chapter_times(title),
                audio=audio,
                end=end,
                subtitles=subtitles,
                default_subtitle=default_subtitle,
                duration_s=_duration_s(title),
            )
        )
    subtitle_counts = {plan.number: len(plan.subtitles) for plan in title_plans}

    menu_plans: list[MenuPlan] = []
    for menu in ordered:
        plan, notes = _menu_plan(menu, menu_numbers[menu.id], numbering, subtitle_counts)
        menu_plans.append(plan)
        warnings += notes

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
    return DiscPlan(
        name=project.name,
        volume_label=label,
        frame_rate=project.disc.frame_rate,
        first_play=first_play,
        top_menu=Destination.to_menu(menu_numbers[main.id]) if main is not None else None,
        titles=tuple(title_plans),
        menus=tuple(menu_plans),
        warnings=tuple(warnings),
    )


def _blocking_issues(project: Project) -> list[Issue]:
    """Ce que ``validate_project`` tolère dans un brouillon mais qu'on ne peut pas graver."""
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
        if title.source_path is None:
            found.append(
                Issue(
                    Severity.ERROR,
                    "title.no_source",
                    tr("Le titre « {name} » n'a pas de fichier source.").format(name=title.name),
                    title_id=title.id,
                )
            )
        if title.media is not None:  # analysé : on peut vérifier les pistes choisies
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
    """Table de correspondance identifiants du projet → numéros du plan."""

    films: dict[str, int]
    menus: dict[str, int]
    offsets: dict[str, int]  # décalage des numéros de chapitre, par titre
    main_id: str | None

    def destination(self, action: Action) -> Destination | None:
        """Destination d'une action de saut ; ``None`` pour les autres (réglages, « rien »)."""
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
        return None


def _chapter_times(title: Title) -> tuple[float, ...]:
    """Débuts de chapitres en secondes ; un chapitre à 0 s est toujours présent."""
    return tuple(sorted({0.0, *(chapter.time_ms / 1000 for chapter in title.chapters)}))


def _chapter_offset(title: Title) -> int:
    """1 si le chapitre à 0 s a dû être ajouté devant ceux de l'utilisateur, sinon 0."""
    times = sorted(chapter.time_ms for chapter in title.chapters)
    return 1 if times and times[0] > 0 else 0


def _follow_up(
    numbering: _Numbering, action: Action, where: str, title_id: str | None = None
) -> tuple[Destination, list[Issue]]:
    """Destination de fin de titre ou de lancement ; un réglage seul n'a pas de sens ici."""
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


def _title_notes(title: Title, disc_rate: FrameRate) -> list[Issue]:
    notes: list[Issue] = []

    def note(code: str, message: str) -> None:
        text = tr("« {title} » : {message}").format(title=title.name, message=message)
        notes.append(Issue(Severity.WARNING, code, text, title_id=title.id))

    video = title.media.video if title.media is not None else None
    if video is not None:
        if video.frame_rate is not None and video.frame_rate != disc_rate:
            note(
                "title.frame_rate_converted",
                tr(
                    "{source} i/s convertis en {disc} i/s pour le disque (images dupliquées "
                    "ou supprimées : mouvement saccadé possible)."
                ).format(source=video.frame_rate.label, disc=disc_rate.label),
            )
        if video.scan_type is ScanType.INTERLACED:
            note(
                "title.interlaced_source",
                tr("source entrelacée, encodée sans désentrelacement (effet de peigne possible)."),
            )
        if title.encoding is EncodingMode.AUTO and check_video(video).verdict is Verdict.KEEP:
            note(
                "title.video_reencoded",
                tr("vidéo conforme, mais ré-encodée : le remux n'existe pas encore."),
            )
    if title.encoding is EncodingMode.REMUX:
        notes.append(
            Issue(
                Severity.WARNING,
                "title.remux_unsupported",
                tr("« {name} » : le remux n'existe pas encore, la vidéo est ré-encodée.").format(
                    name=title.name
                ),
                title_id=title.id,
            )
        )
    return notes


def _audio_plans(title: Title) -> tuple[tuple[AudioPlan, ...], list[Issue]]:
    """Pistes audio à graver : celles que l'utilisateur a cochées, sinon la première du fichier."""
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
    chosen: list[tuple[AudioStreamInfo | None, str, int | None]]
    if selected:
        chosen = [
            (media_audio.get(track.stream_index), track.language, track.stream_index)
            for track in selected
        ]
    else:  # rien de coché : la première piste audio du fichier (ou un silence, s'il n'en a pas)
        first = title.media.audio[0] if title.media is not None and title.media.audio else None
        chosen = [
            (
                first,
                first.language if first is not None else "und",
                first.index if first is not None else None,
            )
        ]
    plans = []
    for number, (stream, language, index) in enumerate(chosen, 1):
        plan = audio_plan_for(stream, language, index)
        plans.append(plan)
        if stream is not None and not plan.copy and is_lossless(stream):
            notes.append(
                Issue(
                    Severity.WARNING,
                    "title.audio_lossy",
                    tr(
                        "« {name} » : la piste audio {number} ({audio}) sera convertie en AC-3 "
                        "{channels} canaux, avec perte."
                    ).format(
                        name=title.name,
                        number=number,
                        audio=describe_audio(stream),
                        channels=plan.channels,
                    ),
                    title_id=title.id,
                )
            )
    return tuple(plans), notes


def audio_plan_for(stream: AudioStreamInfo | None, language: str, index: int | None) -> AudioPlan:
    """Ce que devient un flux audio source : AC-3 conforme copié tel quel, le reste encodé en
    AC-3 (5.1 pour une source à 6 canaux ou plus, stéréo sinon — y compris source inconnue)."""
    if stream is not None and stream.codec == "ac3" and check_audio(stream).verdict is Verdict.KEEP:
        return AudioPlan(
            codec="ac3", channels=stream.channels, language=language, stream_index=index, copy=True
        )
    return AudioPlan(channels=_ac3_channels(stream), language=language, stream_index=index)


def _ac3_channels(stream: AudioStreamInfo | None) -> int:
    """5.1 pour une source à 6 canaux ou plus, stéréo sinon (y compris source inconnue)."""
    return _AC3_SURROUND if stream is not None and stream.channels >= _AC3_SURROUND else 2


def _duration_s(title: Title) -> float | None:
    """Durée de l'image si l'analyse la donne, sinon celle du fichier ; ``None`` sans analyse."""
    if title.media is None:
        return None
    video = title.media.video
    millis = (video.duration_ms if video is not None else None) or title.media.duration_ms
    return millis / 1000 if millis else None


def subtitle_source_for(track: SubtitleTrack, media: MediaInfo | None) -> SubtitleSource | None:
    """Ce que devient une piste de sous-titres sur le disque ; ``None`` : elle ne peut pas être
    gravée (format non géré, piste inconnue, PGS fait pour une autre taille d'image).

    Règle commune au plan et à l'interface (colonne « Sur le disque » du panneau « Titre »).
    """
    if track.path is not None:
        return SubtitleSource.FILE if track.path.suffix.lower() == ".srt" else None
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
    video = media.video if media is not None else None
    if family is SubtitleFormat.PGS and (
        video is None or (video.width, video.height) == _PGS_FRAME
    ):
        return SubtitleSource.PGS
    return None


def _subtitle_plans(
    title: Title, number: int
) -> tuple[tuple[SubtitlePlan, ...], int | None, list[Issue]]:
    """Pistes de sous-titres cochées → pistes du disque, numérotées dans l'ordre.

    Fichier SRT et flux texte de la source : rendus en images PGS ; flux PGS de la source :
    recopié s'il est fait pour une image 1920×1080 (sinon ses positions seraient fausses). Le
    reste (images DVD/DVB, pistes inconnues d'un titre non analysé) est écarté et signalé.
    """
    notes: list[Issue] = []

    def note(code: str, message: str) -> None:
        text = tr("« {title} » : {message}").format(title=title.name, message=message)
        notes.append(Issue(Severity.WARNING, code, text, title_id=title.id))

    streams = {s.index: s for s in title.media.subtitles} if title.media is not None else {}
    video = title.media.video if title.media is not None else None
    plans: list[SubtitlePlan] = []
    default: int | None = None
    for track in title.subtitle_tracks:
        if not track.enabled:
            continue
        if track.path is not None:
            if track.path.suffix.lower() != ".srt":
                note(
                    "title.subtitle_unsupported",
                    tr(
                        "« {name} » n'est pas un fichier SRT : piste de sous-titres ignorée."
                    ).format(name=track.path.name),
                )
                continue
            source = SubtitleSource.FILE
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
            family = subtitle_format(stream.codec)
            if family is SubtitleFormat.TEXT:
                source = SubtitleSource.TEXT
                if stream.codec in _STYLED_TEXT:
                    note(
                        "title.subtitle_styles_simplified",
                        tr(
                            "sous-titres #{index} ({subtitle}) : couleurs, polices et positions "
                            "ASS ne sont pas reprises (texte, italique, gras, haut ou bas de "
                            "l'image seulement)."
                        ).format(index=stream.index, subtitle=describe_subtitle(stream)),
                    )
            elif family is SubtitleFormat.PGS:
                if video is not None and (video.width, video.height) != _PGS_FRAME:
                    note(
                        "title.subtitle_pgs_resized",
                        tr(
                            "sous-titres PGS #{index} faits pour une image de {width}×{height} : "
                            "non gravés (leur mise à l'échelle n'existe pas encore)."
                        ).format(index=stream.index, width=video.width, height=video.height),
                    )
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
        plans.append(
            SubtitlePlan(
                source=source,
                language=track.language,
                path=track.path,
                stream_index=track.stream_index if track.path is None else None,
                asset=(
                    f"subtitles/t{number:02d}_s{k:02d}.sup"
                    if source is not SubtitleSource.PGS
                    else None
                ),
            )
        )
        if track.default and default is None:
            default = k
    return tuple(plans), default, notes


def _menu_plan(
    menu: Menu, number: int, numbering: _Numbering, subtitle_counts: dict[int, int]
) -> tuple[MenuPlan, list[Issue]]:
    notes: list[Issue] = []
    slug = f"m{number}"
    if menu.background.kind is BackgroundKind.VIDEO:
        notes.append(
            Issue(
                Severity.WARNING,
                "menu.video_background_unsupported",
                tr(
                    "Menu « {name} » : le fond vidéo n'est pas encore gravé, la couleur de "
                    "fond est utilisée."
                ).format(name=menu.name),
                menu_id=menu.id,
            )
        )
    # Un bouton masqué n'est ni gravé ni sélectionnable : on l'écarte, et les voisins qui le
    # visaient deviennent « ne bouge pas ».
    shown = [button for button in menu.buttons() if button.visible]
    shown_ids = {button.id for button in shown}
    for button in menu.buttons():
        if not button.visible:
            notes.append(
                Issue(
                    Severity.WARNING,
                    "button.hidden_skipped",
                    tr("Bouton « {label} » masqué : il n'est ni gravé ni sélectionnable.").format(
                        label=button.label
                    ),
                    menu.id,
                    button.id,
                )
            )

    def neighbor(target: str | None) -> str | None:
        return target if target in shown_ids else None

    buttons: list[ButtonPlan] = []
    for ordinal, button in enumerate(shown, 1):
        jump, audio, subtitle, extra = _resolve_button(button, numbering, menu)
        notes += extra
        notes += _stream_notes(button, menu, jump, audio, subtitle, subtitle_counts)
        stem = f"menus/{slug}/button{ordinal:02d}"
        buttons.append(
            ButtonPlan(
                id=button.id,
                label=button.label,
                rect=button.rect,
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
                jump=jump,
                audio=audio,
                subtitle=subtitle,
            )
        )
    wanted = menu.default_button()
    default = wanted if wanted is not None and wanted.id in shown_ids else shown[0]
    width, height = menu.size
    plan = MenuPlan(
        number=number,
        slug=slug,
        source_id=menu.id,
        name=menu.name,
        width=width,
        height=height,
        background=f"menus/{slug}/background.png",
        default_button=default.id,
        buttons=tuple(buttons),
    )
    return plan, notes


def _stream_notes(
    button: Button,
    menu: Menu,
    jump: Destination | None,
    audio: int | None,
    subtitle: int | None,
    subtitle_counts: dict[int, int],
) -> list[Issue]:
    """Pièges des réglages audio/sous-titres d'un bouton, tels que le disque les exécutera.

    * un titre démarre avec *ses* sous-titres (piste « au lancement », ou aucune) : un choix fait
      dans un menu sans lancer de titre ne tient donc pas (comportement de ``bdmvkit``) ;
    * dans libbluray, un ``SET_STREAM`` qui ne règle que l'audio coupe aussi l'affichage des
      sous-titres (docs/BLURAY_MENUS.md §10.3) ;
    * un numéro de piste au-delà de celles du titre visé ne désigne rien.
    """
    if not any(subtitle_counts.values()):
        return []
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

    plays = jump is not None and jump.kind in (DestinationKind.TITLE, DestinationKind.CHAPTER)
    if subtitle:
        available = (
            subtitle_counts.get(jump.number, 0)
            if plays and jump is not None
            else max(subtitle_counts.values())
        )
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
    if subtitle is not None and not plays:
        note(
            "action.subtitle_choice_reset",
            tr(
                "ce choix de sous-titres ne tient que jusqu'au lancement d'un titre, qui démarre "
                "avec ses propres sous-titres (sa piste « au lancement », ou aucune) ; pour qu'il "
                "tienne, ce bouton doit lancer le titre lui-même."
            ),
        )
    if audio is not None and subtitle is None:
        note(
            "action.audio_clears_subtitles",
            tr(
                "choisir l'audio sans préciser les sous-titres les coupe sur certains lecteurs "
                "(libbluray) ; ajoutez-lui « Choisir les sous-titres »."
            ),
        )
    return notes


def _resolve_button(
    button: Button, numbering: _Numbering, menu: Menu
) -> tuple[Destination | None, int | None, int | None, list[Issue]]:
    """Actions d'un bouton → (saut, audio, sous-titres, avertissements).

    Un bouton de disque exécute *un* saut, précédé de réglages audio/sous-titres : on garde la
    première destination et on signale les suivantes.
    """
    jump: Destination | None = None
    audio: int | None = None
    subtitle: int | None = None
    notes: list[Issue] = []
    for action in button.actions:
        if action.kind is ActionKind.SET_AUDIO:
            audio = action.stream_number
        elif action.kind is ActionKind.SET_SUBTITLE:
            subtitle = action.stream_number or 0
        else:
            destination = numbering.destination(action)
            if destination is None:
                continue
            if jump is None:
                jump = destination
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
    return jump, audio, subtitle, notes
