"""A short disc for the integration tests of the subtitle tracks that a video brings or that a file
adds: the test movie (1920x1080, 8 s, a flat dark picture, with a SubRip text track and a PGS track
that the disc copies) and the compilation, through ``core.pipeline`` in draft mode, of a title made
from it. The tests read what each track wrote with ``subtitle_support``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.core import media_import
from bdstyler.core.pipeline import (
    CompileJob,
    CompileReport,
    CompileSettings,
    Outcome,
    execute,
    prepare,
)
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import Action, ActionKind, Button, Project, Rect, SubtitleTrack, Title
from bdstyler.subtitles import Picture

from .subtitle_support import FFMPEG, pgs_stream, run

__all__ = ["PGS_SCREENS", "bar", "compile_title", "make_film", "streams_of"]

#: The screens of the PGS track of the test movie, a white bar each.
PGS_SCREENS = ((1.0, 2.0), (4.0, 5.0), (6.0, 7.0))


def bar() -> Picture:
    """The picture of every screen of the PGS track: a white bar."""
    return Picture(bytes([255, 255, 255, 255]) * (600 * 60), 600, 60, 660, 900)


def make_film(root: Path, embedded_srt: str, *, forced: bool = False) -> Path:
    """The test movie in ``root``: the video, then a SubRip text track (English, ``embedded_srt``)
    and a PGS track (French, one white bar for each of :data:`PGS_SCREENS`). ``forced``: the video
    says that its text track is forced and the PGS track is written with the forced flag."""
    assert FFMPEG is not None
    video, embedded, copied = root / "image.mkv", root / "integree.srt", root / "piste.sup"
    embedded.write_text(embedded_srt, encoding="utf-8")
    write_pgs(copied, [Display(start, end, bar()) for start, end in PGS_SCREENS], forced=forced)
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x203040:size=1920x1080:rate=24000/1001:duration=8",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=8",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(video),
    )  # fmt: skip
    movie = root / "film.mkv"
    run(
        FFMPEG, "-hide_banner", "-v", "error", "-y", "-i", str(video), "-i", str(embedded),
        "-i", str(copied), "-map", "0", "-map", "1", "-map", "2", "-c", "copy", "-c:s:0", "srt",
        "-metadata:s:s:0", "language=eng", "-metadata:s:s:1", "language=fre",
        *(("-disposition:s:0", "forced") if forced else ()), str(movie),
    )  # fmt: skip
    return movie


def compile_title(
    film: Path,
    root: Path,
    name: str,
    *,
    files: Sequence[Path] = (),
    tweak: Callable[[list[SubtitleTrack]], None] | None = None,
    tweak_title: Callable[[Title], None] | None = None,
) -> tuple[CompileJob, CompileReport, Path]:
    """Compiles, in ``root / name``, a disc of one title made from ``film`` and played by a button:
    its job, its report and its clip. ``files`` are subtitle files added in front of the tracks of
    the video, in this order; ``tweak`` then sets what it wants on the tracks of the title."""
    title = media_import.new_title(film, media_import.analyze(film))
    title.name = "Film"
    title.subtitle_tracks[0:0] = [subtitle_file_track(path) for path in files]
    if tweak is not None:
        tweak(title.subtitle_tracks)
    if tweak_title is not None:
        tweak_title(title)
    project = Project.new("Sous-titres")
    project.add_title(title)
    project.menus[0].elements.append(
        Button(
            id="play", label="Lire", rect=Rect(160, 300, 480, 90),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
    )  # fmt: skip
    folder = root / name
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return job, report, folder / "BDMV" / "STREAM" / "00001.m2ts"


def streams_of(clip: Path, root: Path, name: str, tracks: Sequence[int]) -> dict[int, bytes]:
    """The PGS stream of each track of ``tracks`` (from 1, in the order of the disc) of ``clip``."""
    return {
        track: pgs_stream(clip, 0x1200 + track - 1, root / f"{name}-{track}.sup")
        for track in tracks
    }
