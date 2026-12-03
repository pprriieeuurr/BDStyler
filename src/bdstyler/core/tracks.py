"""Choix des pistes d'un titre : cocher, ordonner, nommer la langue — audio et sous-titres.

L'**ordre** des pistes cochées est celui du disque : la première est la piste n° 1 du titre (celle
par laquelle un lecteur commence en général, pour l'audio) et c'est ce numéro que visent les
actions « Choisir la piste audio n » et « Choisir les sous-titres n » des boutons.

Les pistes audio sont désignées par leur flux dans la source (``stream_index``) ; les pistes de
sous-titres, qui peuvent aussi être des fichiers SRT sans flux, par leur **rang** dans la liste.

Fonctions pures : elles rendent une *nouvelle* liste et lèvent :class:`TrackError` (message
destiné à l'utilisateur) pour une demande impossible ; l'interface pousse ensuite le résultat
par une commande annulable.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Sequence
from pathlib import Path
from typing import TypeVar

from bdstyler.i18n import tr

from ..models.title import SubtitleTrack, TrackSelection
from .languages import guess_language

__all__ = [
    "TrackError",
    "disc_numbers",
    "moved",
    "moved_at",
    "numbering",
    "relabeled_at",
    "subtitle_file_track",
    "toggled_at",
    "with_default_at",
    "with_enabled",
    "with_language",
    "without_at",
]

_LANGUAGE_RE = re.compile(r"[a-z]{3}")
_Track = TypeVar("_Track", TrackSelection, SubtitleTrack)


class TrackError(ValueError):
    """Modification de pistes impossible."""


# --------------------------------------------------------------------------- #
# Par rang (toutes pistes)
# --------------------------------------------------------------------------- #
def _check_position(tracks: Sequence[object], position: int) -> None:
    if not 0 <= position < len(tracks):
        raise KeyError(tr("Piste {position} absente de la sélection").format(position=position))


def toggled_at(tracks: Sequence[_Track], position: int, enabled: bool) -> list[_Track]:
    """Coche ou décoche la piste de rang ``position`` ; une piste décochée perd « au lancement »."""
    _check_position(tracks, position)
    result = copy.deepcopy(list(tracks))
    result[position].enabled = enabled
    if not enabled:
        result[position].default = False
    return result


def moved_at(tracks: Sequence[_Track], position: int, delta: int) -> list[_Track]:
    """Déplace une piste de ``delta`` rangs (bornée aux extrémités)."""
    _check_position(tracks, position)
    result = copy.deepcopy(list(tracks))
    target = max(0, min(len(result) - 1, position + delta))
    result.insert(target, result.pop(position))
    return result


def relabeled_at(tracks: Sequence[_Track], position: int, language: str) -> list[_Track]:
    """Change le code de langue (ISO 639-2, trois lettres : « fre », « eng », « und »…)."""
    _check_position(tracks, position)
    code = language.strip().lower()
    if not _LANGUAGE_RE.fullmatch(code):
        raise TrackError(
            tr("« {language} » n'est pas un code de langue à trois lettres (ex. fre).").format(
                language=language
            )
        )
    result = copy.deepcopy(list(tracks))
    result[position].language = code
    return result


def numbering(tracks: Sequence[_Track]) -> list[int | None]:
    """Numéro sur le disque (à partir de 1) de chaque piste, par rang ; ``None`` si décochée."""
    numbers: list[int | None] = []
    count = 0
    for track in tracks:
        if track.enabled:
            count += 1
            numbers.append(count)
        else:
            numbers.append(None)
    return numbers


# --------------------------------------------------------------------------- #
# Sous-titres
# --------------------------------------------------------------------------- #
def subtitle_file_track(path: Path) -> SubtitleTrack:
    """Piste pour un fichier SRT : cochée, langue devinée d'après le nom du fichier."""
    return SubtitleTrack(path=path, enabled=True, language=guess_language(path), label=path.name)


def without_at(tracks: Sequence[SubtitleTrack], position: int) -> list[SubtitleTrack]:
    """Retire un fichier de sous-titres ; une piste du fichier source se décoche seulement."""
    _check_position(tracks, position)
    if not tracks[position].is_file:
        raise TrackError(
            tr("Cette piste fait partie du fichier vidéo : décochez-la pour ne pas la graver.")
        )
    result = copy.deepcopy(list(tracks))
    del result[position]
    return result


def with_default_at(tracks: Sequence[SubtitleTrack], position: int | None) -> list[SubtitleTrack]:
    """Piste affichée au lancement du titre (``None`` : aucune) ; elle doit être cochée."""
    if position is not None:
        _check_position(tracks, position)
        if not tracks[position].enabled:
            raise TrackError(tr("Seule une piste cochée peut s'afficher au lancement du titre."))
    result = copy.deepcopy(list(tracks))
    for rank, track in enumerate(result):
        track.default = rank == position
    return result


# --------------------------------------------------------------------------- #
# Audio (par flux de la source)
# --------------------------------------------------------------------------- #
def _index_of(tracks: Sequence[TrackSelection], stream_index: int) -> int:
    for position, track in enumerate(tracks):
        if track.stream_index == stream_index:
            return position
    raise KeyError(
        tr("Flux {stream_index} absent de la sélection").format(stream_index=stream_index)
    )


def with_enabled(
    tracks: Sequence[TrackSelection], stream_index: int, enabled: bool, *, keep_one: bool = True
) -> list[TrackSelection]:
    """Coche ou décoche une piste ; avec ``keep_one``, refuse de décocher la dernière cochée."""
    position = _index_of(tracks, stream_index)
    target = tracks[position]
    if not enabled and keep_one and target.enabled and sum(t.enabled for t in tracks) == 1:
        raise TrackError(tr("Au moins une piste audio doit rester cochée."))
    result = copy.deepcopy(list(tracks))
    result[position].enabled = enabled
    return result


def moved(tracks: Sequence[TrackSelection], stream_index: int, delta: int) -> list[TrackSelection]:
    """Déplace une piste de ``delta`` rangs (bornée aux extrémités)."""
    return moved_at(tracks, _index_of(tracks, stream_index), delta)


def with_language(
    tracks: Sequence[TrackSelection], stream_index: int, language: str
) -> list[TrackSelection]:
    """Change le code de langue (ISO 639-2, trois lettres : « fre », « eng », « und »…)."""
    return relabeled_at(tracks, _index_of(tracks, stream_index), language)


def disc_numbers(tracks: Sequence[TrackSelection]) -> dict[int, int]:
    """Numéro sur le disque (à partir de 1) de chaque piste cochée, par index de flux."""
    return {
        track.stream_index: number
        for track, number in zip(tracks, numbering(tracks), strict=True)
        if number is not None
    }
