"""The subtitle files that a title takes, and how each one is read.

Leaf module, like the readers it dispatches to: the suffixes and the reading of a file are in one
place, so that the plan, the file dialog, the panel and the compilation cannot disagree on what a
subtitle file is. SRT (:func:`~bdstyler.subtitles.read_srt`), ASS and SSA
(:func:`~bdstyler.subtitle_ass.read_ass`) and WebVTT (:func:`~bdstyler.subtitle_vtt.read_vtt`) are
read into the same cues; the text subtitles of a video (embedded streams) are not files of this
kind: ffmpeg extracts them as SRT, and that SRT file is what is read.
"""

from __future__ import annotations

from pathlib import Path

from bdstyler.i18n import tr
from bdstyler.subtitle_ass import read_ass
from bdstyler.subtitle_vtt import read_vtt
from bdstyler.subtitles import ParsedSubtitles, SubtitleError, read_srt

__all__ = [
    "STYLED_FILE_SUFFIXES",
    "SUBTITLE_FILE_SUFFIXES",
    "dialog_patterns",
    "is_styled_file",
    "is_subtitle_file",
    "read_subtitle_file",
]

#: The suffixes of the subtitle files a title takes (compared without regard to case).
SUBTITLE_FILE_SUFFIXES = (".srt", ".ass", ".ssa", ".vtt")
#: Those of them that are SubStation Alpha files, with colors, fonts and positions of their own.
STYLED_FILE_SUFFIXES = (".ass", ".ssa")


def is_subtitle_file(path: Path) -> bool:
    """Whether the suffix of ``path`` is one of a subtitle file that a title takes."""
    return path.suffix.lower() in SUBTITLE_FILE_SUFFIXES


def is_styled_file(path: Path) -> bool:
    """Whether ``path`` is an ASS or an SSA file."""
    return path.suffix.lower() in STYLED_FILE_SUFFIXES


def dialog_patterns() -> str:
    """The patterns of the subtitle files for a file dialog: ``*.srt *.ass *.ssa *.vtt``."""
    return " ".join(f"*{suffix}" for suffix in SUBTITLE_FILE_SUFFIXES)


def read_subtitle_file(
    path: Path, *, keep_styles: bool = False, language: str = "und"
) -> ParsedSubtitles:
    """Reads the subtitle file ``path`` with the reader of its suffix; raises
    :class:`~bdstyler.subtitles.SubtitleError` if the suffix is none of a subtitle file, if the
    file cannot be read or if it holds no subtitle. ``keep_styles`` (EXPERIMENTAL) is for the files
    of SubStation Alpha only, which then keep the colors and the places they say; the other
    formats have none. ``language`` is that of the track, for a file that is not Unicode.
    """
    suffix = path.suffix.lower()
    if suffix == ".srt":
        return read_srt(path, language=language)
    if suffix in STYLED_FILE_SUFFIXES:
        return read_ass(path, keep_styles=keep_styles, language=language)
    if suffix == ".vtt":
        return read_vtt(path, language=language)
    raise SubtitleError(
        tr(
            "« {name} » n'est pas un fichier de sous-titres reconnu (SRT, ASS, SSA ou WebVTT)."
        ).format(name=path.name)
    )
