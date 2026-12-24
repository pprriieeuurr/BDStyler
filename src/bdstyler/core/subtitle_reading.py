"""The cues of a subtitle file as the compilation draws them: read, then shifted in time.

Qt-free, like the subtitles it builds on. The compilation of a track drawn from a text asks for
:func:`track_cues` once per track: the file is read with the reader of its format
(:func:`~bdstyler.subtitle_files.read_subtitle_file`: SRT, ASS, SSA or WebVTT; the text subtitles
of a video were extracted as SRT), the offset of the track is applied
(:func:`~bdstyler.subtitle_shift.shifted`), and what the offset took out of the video is turned
into the sentence that the report of the compilation says.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from bdstyler.i18n import tr, trn
from bdstyler.subtitle_files import read_subtitle_file
from bdstyler.subtitle_shift import shifted
from bdstyler.subtitles import Cue

__all__ = ["TrackCues", "track_cues"]


@dataclass(frozen=True, slots=True)
class TrackCues:
    """The cues of a track, shifted, and what must be said about what the shift took away."""

    cues: tuple[Cue, ...]
    #: Warnings for the report of the compilation: empty unless the shift took cues out of the
    #: video (a track shifted by 0 never says anything).
    notes: tuple[str, ...] = ()


def track_cues(
    path: Path,
    offset_ms: int,
    *,
    duration: float | None,
    label: str,
    keep_styles: bool = False,
    language: str = "und",
) -> TrackCues:
    """The cues of the file ``path``, shown ``offset_ms`` milliseconds later (earlier, if
    negative); ``duration``: the end of the video (``None`` if unknown); ``label``: how the
    report names the track; ``keep_styles``: the colors and places of an ASS or SSA file are kept
    (EXPERIMENTAL); ``language``: that of the track, for a file that is not Unicode. Raises
    :class:`~bdstyler.subtitles.SubtitleError` for a file that cannot be read.
    """
    parsed = read_subtitle_file(path, keep_styles=keep_styles, language=language)
    result = shifted(parsed.cues, offset_ms / 1000, duration=duration)
    if not result.lost:
        return TrackCues(result.cues)
    detail = trn(
        "{count} sous-titre repoussé hors de la vidéo par le décalage de {offset:+d} ms : "
        "non gravé",
        "{count} sous-titres repoussés hors de la vidéo par le décalage de {offset:+d} ms : "
        "non gravés",
        result.lost,
    ).format(count=result.lost, offset=offset_ms)
    return TrackCues(result.cues, (tr("{name} : {detail}").format(name=label, detail=detail),))
