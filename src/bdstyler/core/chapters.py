"""Chapters: ``HH:MM:SS.mmm`` timecodes, automatic generation and editing of a list.

The editing functions (:func:`insert_chapter`, :func:`edit_chapter`, :func:`remove_chapters`)
are pure: they return a *new* sorted list without touching the one received, and raise
:class:`ChapterError` (message meant for the user) for a duplicate or an instant outside the
video. The interface calls them, then pushes the result through an undoable command.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Iterable, Sequence
from typing import Final

from bdstyler.i18n import tr

from ..models.title import Chapter

_TIMECODE_RE = re.compile(
    r"^(?:(?P<h>\d{1,3}):)?(?P<m>\d{1,3}):(?P<s>\d{1,2})(?:[.,](?P<f>\d{1,3}))?$"
)

#: The latest instant that a timecode names: ``99:59:59.999``, what ``HH:MM:SS.mmm`` holds. No
#: title comes near it (the clock of a Blu-ray playlist, 32 bits at 45 kHz, counts 26.5 hours),
#: and a number of hours without end gave an instant that a project file cannot hold: saved, the
#: project could not be opened again.
MAX_TIMECODE_MS: Final = 100 * 3_600_000 - 1
#: Minimum interval accepted for automatic chapters (avoids absurd lists).
MIN_AUTO_INTERVAL_MS = 1000
#: Gap proposed after the last chapter when one is added without specifying the instant.
DEFAULT_CHAPTER_STEP_MS = 60_000


class ChapterError(ValueError):
    """Chapter change impossible (duplicate, instant outside the video…)."""


def parse_timecode(text: str) -> int:
    """Converts ``HH:MM:SS.mmm`` to milliseconds.

    Accepted forms: ``01:02:03.456``, ``1:02:03``, ``12:34.5`` (minutes:seconds), decimal
    separator ``.`` or ``,``. The decimal part is read as a fraction of a second
    (``.5`` = 500 ms). ``ValueError`` if the text is invalid, or names an instant after
    :data:`MAX_TIMECODE_MS`.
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
    time_ms = ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis
    if time_ms > MAX_TIMECODE_MS:
        raise ValueError(tr("Timecode hors limites : {text!r}").format(text=text))
    return time_ms


def format_timecode(milliseconds: int) -> str:
    """Converts milliseconds to ``HH:MM:SS.mmm``."""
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
    """Evenly spaced chapters: one at 0, then one every ``every_minutes`` minutes.

    ``name_template``: name of each one, ``{number}`` included; "Chapitre {number}" by default,
    in the language of the interface.

    The last chapter starts strictly before the end (``< duration_ms``).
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
# Editing a list of chapters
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
    """Instant proposed for a new chapter: 0 s for the first one, otherwise one minute after the
    last one — or halfway to the end if the video stops before.
    """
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
    """New sorted list with one more chapter, and the position of that chapter."""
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
    """New list where chapter ``index`` (in chronological order) has changed; also returns its
    new position (it changes if its instant moves it before another one).
    """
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
    """New list without the chapters at the given positions (chronological order)."""
    doomed = set(indices)
    return [c for i, c in enumerate(copy.deepcopy(_sorted(chapters))) if i not in doomed]
