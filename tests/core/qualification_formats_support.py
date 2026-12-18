"""What the tests of the subtitle files of the qualification disc (``--subtitle-formats``) share:
the sources of the tool and the project of the disc, and the pictures that a disc holds for its
seven subtitle tracks, made without ffmpeg (every track read as the compilation reads it, drawn by
the renderer without Qt on the bundled fonts, written as the writer writes it, read back by
``bdmvkit.pgs.decode`` and by the flag reader of ``core/qualification_formats``).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.pgs import Display
from bdstyler.core import qualification as q
from bdstyler.core import qualification_formats as formats
from bdstyler.core.subtitle_look import subtitle_style
from bdstyler.core.subtitle_reading import track_cues
from bdstyler.core.subtitle_streams import write_displays
from bdstyler.models import FPS_23_976, Project
from bdstyler.raster.subtitles import render_screen
from bdstyler.subtitles import screens

from .qualification_support import make_sources, media

kit = pytest.importorskip("bdmvkit.pgs")

__all__ = ["Studio", "project_of", "sources_in", "without_options"]

SECONDS = q.QUICK.film_seconds


def sources_in(folder: Path, tool: ModuleType) -> q.QualificationSources:
    """The sources of the tool, the four subtitle files of ``tool`` written beside the others."""
    return replace(make_sources(folder), cadence=None, formats=tool.write_sources(folder))


def project_of(sources: q.QualificationSources, **options: Any) -> Project:
    """The project of the disc of the subtitle files (``options`` change what is asked)."""
    return q.build_project(sources, **media(sources, FPS_23_976), subtitle_formats=True, **options)


def without_options(project: Project) -> Project:
    """The same project as a disc would be made without the options: nothing kept, no delay, no
    flag (the four files are still there, ticked)."""
    for track in project.titles[0].subtitle_tracks[formats.FIRST :]:
        track.keep_styles, track.offset_ms, track.forced = False, 0, False
    return project


class Studio:
    """The seven subtitle tracks of a movie as a disc makes them: ``folder`` is where its streams
    are written, ``fonts`` those the renderer draws with. The English and the German tracks are
    streams of the video: the tool's texts stand for what ffmpeg would extract of them.
    """

    def __init__(self, folder: Path, fonts: Path) -> None:
        self.folder, self.fonts = folder, fonts
        self._texts = {"EN": q.film_subtitles_en(q.QUICK), "DE": q.film_subtitles_de(q.QUICK)}
        #: The stream (``.sup``) of each track of the last ``readings``, by name.
        self.streams: dict[str, bytes] = {}

    def readings(self, project: Project) -> dict[str, formats.Reading]:
        """What the clip would hold of each track of the movie of ``project``, by name."""
        names = [name for _, name in formats.PLAIN] + [track.name for track in formats.TRACKS]
        tracks = project.titles[0].subtitle_tracks
        found: dict[str, formats.Reading] = {}
        for name, track in zip(names, tracks, strict=True):
            path = track.path
            if path is None:  # a stream of the video: the text that ffmpeg would extract
                path = self.folder / f"{name}.srt"
                path.write_text(self._texts[name], encoding="utf-8")
            style = subtitle_style(project.disc, track)
            cues = track_cues(
                path, track.offset_ms, duration=SECONDS, label=name, keep_styles=track.keep_styles
            )
            displays = []
            for shot in screens(cues.cues, duration=SECONDS):
                picture = render_screen(shot.blocks, style, self.fonts)
                assert picture is not None
                displays.append(Display(shot.start, shot.end, picture))
            sup = self.folder / f"{name}-{len(list(self.folder.glob('*.sup')))}.sup"
            write_displays(sup, displays, style, forced=track.forced, true_colors=track.keep_styles)
            stream = sup.read_bytes()
            self.streams[name] = stream
            found[name] = formats.read(kit.decode(stream), stream)
        return found
