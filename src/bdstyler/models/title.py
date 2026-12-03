"""Titres du disque : une vidéo source, ses chapitres et le choix de ses pistes."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from bdstyler.i18n import tr

from .action import Action, ActionKind
from .base import new_id
from .enums import EncodingMode
from .media import MediaInfo


@dataclass(kw_only=True)
class Chapter:
    """Point de chapitre (« entry mark » d'une PlayList), en millisecondes."""

    time_ms: int = 0
    name: str = ""

    def __post_init__(self) -> None:
        if self.time_ms < 0:
            raise ValueError(tr("Chapter : le temps ne peut pas être négatif"))


@dataclass(kw_only=True)
class TrackSelection:
    """Inclusion (ou non) d'une piste audio du fichier source."""

    stream_index: int  # index ffprobe du flux dans le fichier source
    enabled: bool = True
    language: str = "und"  # ISO 639-2
    label: str = ""
    default: bool = False


@dataclass(kw_only=True)
class SubtitleTrack:
    """Une piste de sous-titres : un flux du fichier source, ou un fichier SRT à part.

    Exactement l'un des deux est renseigné : ``stream_index`` (flux ffprobe de la source) ou
    ``path`` (fichier externe). L'ordre des pistes cochées fait leur numéro sur le disque.
    ``default`` : piste affichée dès le lancement du titre (au plus une par titre) ; sans elle,
    un titre démarre sans sous-titres.
    """

    stream_index: int | None = None
    path: Path | None = None
    enabled: bool = True
    language: str = "und"  # ISO 639-2
    label: str = ""
    default: bool = False

    @property
    def is_file(self) -> bool:
        return self.path is not None


@dataclass(kw_only=True)
class Title:
    """Un titre = une PlayList principale du disque (un film, un épisode, un bonus)."""

    id: str = field(default_factory=new_id)
    name: str = "Titre"
    source_path: Path | None = None
    #: Résultat de l'analyse ffprobe ; ``None`` tant que le fichier n'a pas été analysé.
    media: MediaInfo | None = None
    chapters: list[Chapter] = field(default_factory=list)
    audio_tracks: list[TrackSelection] = field(default_factory=list)
    subtitle_tracks: list[SubtitleTrack] = field(default_factory=list)
    encoding: EncodingMode = EncodingMode.AUTO
    #: Que faire à la fin du titre ; par défaut retour au menu principal.
    end_action: Action = field(default_factory=lambda: Action(kind=ActionKind.JUMP_MENU))

    @property
    def duration_ms(self) -> int | None:
        """Durée connue après analyse, sinon ``None``."""
        return self.media.duration_ms if self.media is not None else None

    def sorted_chapters(self) -> list[Chapter]:
        return sorted(self.chapters, key=lambda chapter: chapter.time_ms)
