"""Chapitrage : timecodes ``HH:MM:SS.mmm``, génération automatique et édition d'une liste.

Les fonctions d'édition (:func:`insert_chapter`, :func:`edit_chapter`, :func:`remove_chapters`)
sont pures : elles rendent une *nouvelle* liste triée sans toucher à celle reçue, et lèvent
:class:`ChapterError` (message destiné à l'utilisateur) pour un doublon ou un instant hors de la
vidéo. L'interface les appelle, puis pousse le résultat par une commande annulable.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Iterable, Sequence

from bdstyler.i18n import tr

from ..models.title import Chapter

_TIMECODE_RE = re.compile(r"^(?:(?P<h>\d+):)?(?P<m>\d{1,3}):(?P<s>\d{1,2})(?:[.,](?P<f>\d{1,3}))?$")

#: Intervalle minimal accepté pour le chapitrage automatique (évite les listes absurdes).
MIN_AUTO_INTERVAL_MS = 1000
#: Écart proposé après le dernier chapitre quand on en ajoute un sans préciser l'instant.
DEFAULT_CHAPTER_STEP_MS = 60_000


class ChapterError(ValueError):
    """Modification de chapitres impossible (doublon, instant hors de la vidéo…)."""


def parse_timecode(text: str) -> int:
    """Convertit ``HH:MM:SS.mmm`` en millisecondes.

    Formes acceptées : ``01:02:03.456``, ``1:02:03``, ``12:34.5`` (minutes:secondes),
    séparateur décimal ``.`` ou ``,``. La partie décimale est lue comme une fraction de
    seconde (``.5`` = 500 ms). ``ValueError`` si le texte est invalide.
    """
    match = _TIMECODE_RE.match(text.strip())
    if match is None:
        raise ValueError(
            tr("Timecode invalide : {text!r} (attendu HH:MM:SS.mmm)").format(text=text)
        )
    hours = int(match["h"] or 0)
    minutes = int(match["m"])
    seconds = int(match["s"])
    if seconds >= 60 or (match["h"] is not None and minutes >= 60):
        raise ValueError(tr("Timecode hors limites : {text!r}").format(text=text))
    fraction = match["f"]
    millis = int(fraction.ljust(3, "0")) if fraction else 0
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis


def format_timecode(milliseconds: int) -> str:
    """Convertit des millisecondes en ``HH:MM:SS.mmm``."""
    if milliseconds < 0:
        raise ValueError(tr("Un timecode ne peut pas être négatif"))
    total_seconds, millis = divmod(milliseconds, 1000)
    total_minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


def auto_chapters(
    duration_ms: int,
    every_minutes: float,
    *,
    name_template: str | None = None,
) -> list[Chapter]:
    """Chapitres régulièrement espacés : un à 0, puis un toutes les ``every_minutes`` minutes.

    ``name_template`` : nom de chacun, ``{number}`` compris ; « Chapitre {number} » par défaut,
    dans la langue de l'interface.

    Le dernier chapitre démarre strictement avant la fin (``< duration_ms``).
    """
    step = round(every_minutes * 60_000)
    if step < MIN_AUTO_INTERVAL_MS:
        raise ValueError(
            tr("L'intervalle de chapitrage automatique doit être d'au moins 1 seconde")
        )
    template = tr("Chapitre {number}") if name_template is None else name_template
    chapters: list[Chapter] = []
    time_ms = 0
    number = 1
    while time_ms < duration_ms:
        chapters.append(Chapter(time_ms=time_ms, name=template.format(number=number)))
        time_ms += step
        number += 1
    return chapters


# --------------------------------------------------------------------------- #
# Édition d'une liste de chapitres
# --------------------------------------------------------------------------- #
def _sorted(chapters: Iterable[Chapter]) -> list[Chapter]:
    return sorted(chapters, key=lambda chapter: chapter.time_ms)


def _check_time(time_ms: int, others: Sequence[Chapter], duration_ms: int | None) -> None:
    if time_ms < 0:
        raise ChapterError(tr("Un chapitre ne peut pas commencer avant le début de la vidéo."))
    if duration_ms and time_ms >= duration_ms:
        raise ChapterError(
            tr("{timecode} est au-delà de la fin de la vidéo ({duration}).").format(
                timecode=format_timecode(time_ms), duration=format_timecode(duration_ms)
            )
        )
    if any(chapter.time_ms == time_ms for chapter in others):
        raise ChapterError(
            tr("Un chapitre commence déjà à {timecode}.").format(timecode=format_timecode(time_ms))
        )


def next_chapter_time(chapters: Sequence[Chapter], duration_ms: int | None = None) -> int:
    """Instant proposé pour un nouveau chapitre : 0 s pour le premier, sinon une minute après le
    dernier — ou à mi-chemin de la fin si la vidéo s'arrête avant."""
    if not chapters:
        return 0
    last = max(chapter.time_ms for chapter in chapters)
    proposed = last + DEFAULT_CHAPTER_STEP_MS
    if duration_ms and proposed >= duration_ms:
        proposed = last + max(1, (duration_ms - last) // 2)
    return proposed


def insert_chapter(
    chapters: Sequence[Chapter], time_ms: int, name: str = "", *, duration_ms: int | None = None
) -> tuple[list[Chapter], int]:
    """Nouvelle liste triée avec un chapitre de plus, et la position de ce chapitre."""
    _check_time(time_ms, chapters, duration_ms)
    added = Chapter(time_ms=time_ms, name=name)
    result = _sorted([*copy.deepcopy(list(chapters)), added])
    return result, next(i for i, c in enumerate(result) if c.time_ms == time_ms)


def edit_chapter(
    chapters: Sequence[Chapter],
    index: int,
    *,
    time_ms: int | None = None,
    name: str | None = None,
    duration_ms: int | None = None,
) -> tuple[list[Chapter], int]:
    """Nouvelle liste où le chapitre ``index`` (dans l'ordre chronologique) a changé ; retourne
    aussi sa nouvelle position (elle change si son instant le fait passer devant un autre)."""
    ordered = copy.deepcopy(_sorted(chapters))
    if not 0 <= index < len(ordered):
        raise IndexError(tr("Chapitre {number} introuvable").format(number=index + 1))
    target = ordered[index]
    if time_ms is not None and time_ms != target.time_ms:
        _check_time(time_ms, ordered[:index] + ordered[index + 1 :], duration_ms)
        target.time_ms = time_ms
    if name is not None:
        target.name = name.strip()
    result = _sorted(ordered)
    return result, result.index(target)


def remove_chapters(chapters: Sequence[Chapter], indices: Iterable[int]) -> list[Chapter]:
    """Nouvelle liste sans les chapitres aux positions données (ordre chronologique)."""
    doomed = set(indices)
    return [c for i, c in enumerate(copy.deepcopy(_sorted(chapters))) if i not in doomed]
