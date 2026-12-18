"""Choice of a title's tracks: check, order, name the language — audio and subtitles.

The **order** of the checked tracks is that of the disc: the first one is track no. 1 of the
title (the one a player usually starts with, for audio) and it is this number that the
buttons' "Choose audio track n" and "Choose subtitles n" actions target.

Audio tracks are designated by their stream in the source (``stream_index``); subtitle
tracks, which can also be subtitle files without a stream, by their **rank** in the list.

Pure functions: they return a *new* list and raise :class:`TrackError` (message meant for
the user) for an impossible request; the interface then pushes the result through an
undoable command.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Sequence
from pathlib import Path
from typing import TypeVar

from bdstyler.i18n import tr

from ..models.enums import AudioMode, SubtitleColor, SubtitleSize
from ..models.title import (
    MAX_SUBTITLE_OFFSET_MS,
    SubtitleTrack,
    TrackSelection,
    valid_subtitle_offset,
)
from .languages import guess_language, has_forced_token

__all__ = [
    "TrackError",
    "disc_numbers",
    "moved",
    "moved_at",
    "numbering",
    "relabeled_at",
    "subtitle_file_track",
    "toggled_at",
    "with_audio_mode",
    "with_default_at",
    "with_enabled",
    "with_forced_at",
    "with_keep_styles_at",
    "with_language",
    "with_look_at",
    "with_offset_at",
    "without_at",
]

_LANGUAGE_RE = re.compile(r"[a-z]{3}")
_Track = TypeVar("_Track", TrackSelection, SubtitleTrack)


class TrackError(ValueError):
    """Impossible track change."""


# --------------------------------------------------------------------------- #
# By rank (all tracks)
# --------------------------------------------------------------------------- #
def _check_position(tracks: Sequence[object], position: int) -> None:
    if not 0 <= position < len(tracks):
        raise KeyError(tr("Piste {position} absente de la sélection").format(position=position))


def toggled_at(tracks: Sequence[_Track], position: int, enabled: bool) -> list[_Track]:
    """Checks or unchecks the track at rank ``position``; an unchecked track loses "at startup"."""
    _check_position(tracks, position)
    result = copy.deepcopy(list(tracks))
    result[position].enabled = enabled
    if not enabled:
        result[position].default = False
    return result


def moved_at(tracks: Sequence[_Track], position: int, delta: int) -> list[_Track]:
    """Moves a track by ``delta`` ranks (clamped at both ends)."""
    _check_position(tracks, position)
    result = copy.deepcopy(list(tracks))
    target = max(0, min(len(result) - 1, position + delta))
    result.insert(target, result.pop(position))
    return result


def relabeled_at(tracks: Sequence[_Track], position: int, language: str) -> list[_Track]:
    """Changes the language code (ISO 639-2, three letters: "fre", "eng", "und"…)."""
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
    """Number on the disc (from 1) of each track, by rank; ``None`` if unchecked."""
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
# Subtitles
# --------------------------------------------------------------------------- #
def subtitle_file_track(path: Path) -> SubtitleTrack:
    """Track for a subtitle file (SRT, ASS, SSA or WebVTT): checked, language guessed from the
    file name, forced if the name says so (``film.forced.fr.srt``).
    """
    return SubtitleTrack(
        path=path,
        enabled=True,
        language=guess_language(path),
        label=path.name,
        forced=has_forced_token(path),
    )


def without_at(tracks: Sequence[SubtitleTrack], position: int) -> list[SubtitleTrack]:
    """Removes a subtitle file; a track of the source file is only unchecked."""
    _check_position(tracks, position)
    if not tracks[position].is_file:
        raise TrackError(
            tr("Cette piste fait partie du fichier vidéo : décochez-la pour ne pas la graver.")
        )
    result = copy.deepcopy(list(tracks))
    del result[position]
    return result


def with_default_at(tracks: Sequence[SubtitleTrack], position: int | None) -> list[SubtitleTrack]:
    """Track shown when the title starts (``None``: none); it must be checked."""
    if position is not None:
        _check_position(tracks, position)
        if not tracks[position].enabled:
            raise TrackError(tr("Seule une piste cochée peut s'afficher au lancement du titre."))
    result = copy.deepcopy(list(tracks))
    for rank, track in enumerate(result):
        track.default = rank == position
    return result


def with_look_at(
    tracks: Sequence[SubtitleTrack],
    position: int,
    color: SubtitleColor | None,
    size: SubtitleSize | None,
) -> list[SubtitleTrack]:
    """The look of the letters of one subtitle track (release 1.5.0): its ``color`` and its
    ``size`` in place of the disc's, each ``None`` for the disc's. The other tracks, and what the
    track is otherwise (checked, language, at startup), are left as they are.
    """
    _check_position(tracks, position)
    result = copy.deepcopy(list(tracks))
    result[position].color = color
    result[position].size = size
    return result


def with_offset_at(
    tracks: Sequence[SubtitleTrack], position: int, offset_ms: int
) -> list[SubtitleTrack]:
    """The time shift of one subtitle track (release 1.5.0), in whole milliseconds: positive
    delays it, negative advances it, at most :data:`~bdstyler.models.MAX_SUBTITLE_OFFSET_MS` either
    way. The other tracks, and what the track is otherwise, are left as they are.
    """
    _check_position(tracks, position)
    if not valid_subtitle_offset(offset_ms):
        raise TrackError(
            tr(
                "Le décalage d'une piste de sous-titres est un nombre entier de millisecondes, "
                "de {minimum} à {maximum}."
            ).format(minimum=-MAX_SUBTITLE_OFFSET_MS, maximum=MAX_SUBTITLE_OFFSET_MS)
        )
    result = copy.deepcopy(list(tracks))
    result[position].offset_ms = offset_ms
    return result


def with_forced_at(
    tracks: Sequence[SubtitleTrack], position: int, forced: bool
) -> list[SubtitleTrack]:
    """One subtitle track flagged as forced, or not (release 1.5.0, EXPERIMENTAL): the pictures
    it has written are given the flag of a forced subtitle, which is a choice for the tracks that
    are drawn or converted; a copied one keeps the flags it has, and the plan says so. The other
    tracks, and what the track is otherwise, are left as they are.
    """
    _check_position(tracks, position)
    if not isinstance(forced, bool):
        raise TrackError(tr("Une piste de sous-titres est forcée ou ne l'est pas."))
    result = copy.deepcopy(list(tracks))
    result[position].forced = forced
    return result


def with_keep_styles_at(
    tracks: Sequence[SubtitleTrack], position: int, keep_styles: bool
) -> list[SubtitleTrack]:
    """One subtitle track told to keep the colors and the places of its ASS or SSA file or stream,
    or not (release 1.5.0, EXPERIMENTAL). A track that is not an ASS or SSA one can hold the choice
    (nothing draws it), and the plan says so. The other tracks, and what the track is otherwise,
    are left as they are.
    """
    _check_position(tracks, position)
    if not isinstance(keep_styles, bool):
        raise TrackError(tr("Une piste de sous-titres garde les styles de son fichier ou non."))
    result = copy.deepcopy(list(tracks))
    result[position].keep_styles = keep_styles
    return result


# --------------------------------------------------------------------------- #
# Audio (by source stream)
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
    """Checks or unchecks a track; with ``keep_one``, refuses to uncheck the last checked one."""
    position = _index_of(tracks, stream_index)
    target = tracks[position]
    if not enabled and keep_one and target.enabled and sum(t.enabled for t in tracks) == 1:
        raise TrackError(tr("Au moins une piste audio doit rester cochée."))
    result = copy.deepcopy(list(tracks))
    result[position].enabled = enabled
    return result


def with_audio_mode(
    tracks: Sequence[TrackSelection], stream_index: int, mode: AudioMode
) -> list[TrackSelection]:
    """What the disc does with the sound of one track: converted to AC-3 unless it already is, or
    kept as the source has it (EXPERIMENTAL). The other tracks are left as they are; whether the
    source sound can be kept is for the plan to say (it warns when it cannot).
    """
    position = _index_of(tracks, stream_index)
    result = copy.deepcopy(list(tracks))
    result[position].audio_mode = mode
    return result


def moved(tracks: Sequence[TrackSelection], stream_index: int, delta: int) -> list[TrackSelection]:
    """Moves a track by ``delta`` ranks (clamped at both ends)."""
    return moved_at(tracks, _index_of(tracks, stream_index), delta)


def with_language(
    tracks: Sequence[TrackSelection], stream_index: int, language: str
) -> list[TrackSelection]:
    """Changes the language code (ISO 639-2, three letters: "fre", "eng", "und"…)."""
    return relabeled_at(tracks, _index_of(tracks, stream_index), language)


def disc_numbers(tracks: Sequence[TrackSelection]) -> dict[int, int]:
    """Number on the disc (from 1) of each checked track, by stream index."""
    return {
        track.stream_index: number
        for track, number in zip(tracks, numbering(tracks), strict=True)
        if number is not None
    }
