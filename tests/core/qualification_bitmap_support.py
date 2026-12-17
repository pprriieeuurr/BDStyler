"""What the tests of the picture tracks of the qualification disc share: the project and its plan,
and the pictures that a disc holds for the two tracks, made without ffmpeg (the cues drawn as the
tool draws them, stretched over the frame, quantized and written as the writer writes them, read
back by ``bdmvkit.pgs.decode`` as the tool reads them from a clip).
"""

from __future__ import annotations

import tempfile
from array import array
from dataclasses import replace
from operator import itemgetter
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.pgs_bitmap import BitmapDisplay, quantize_bitmap, write_bitmap_pgs
from bdstyler.core import qualification as q
from bdstyler.core import qualification_bitmap as bitmaps
from bdstyler.models import FPS_23_976, Project, SubtitleStreamInfo
from bdstyler.subtitles import Picture

from .qualification_support import make_sources, media

kit = pytest.importorskip("bdmvkit.pgs")

__all__ = ["Studio", "bitmap_media", "project_of", "sources_in", "stretch"]


def sources_in(folder: Path) -> q.QualificationSources:
    """The sources of the tool (its subtitle files written), without the source of a cadence."""
    return replace(make_sources(folder), cadence=None)


def bitmap_media(sources: q.QualificationSources) -> dict[str, Any]:
    """The analyses that ``build_project`` takes for this disc: the movie has the two picture
    tracks after its three others (streams 5 and 6 of the file)."""
    found = media(sources, FPS_23_976)
    found["film_info"].subtitles += [
        SubtitleStreamInfo(index=5, codec="dvd_subtitle", language="fre"),
        SubtitleStreamInfo(index=6, codec="dvb_subtitle", language="eng"),
    ]
    return found


def project_of(sources: q.QualificationSources, **options: Any) -> Project:
    """The project of the disc of the picture tracks (``options`` change what is asked)."""
    return q.build_project(sources, **bitmap_media(sources), bitmap_subtitles=True, **options)


def stretch(
    picture: Picture, canvas: tuple[int, int], frame: tuple[int, int] = bitmaps.FRAME
) -> Picture:
    """``picture``, drawn for ``canvas``, stretched over the whole ``frame`` with the nearest pixel
    (what ffmpeg does with a smooth filter, without the smoothness: the places are the same)."""
    scale_x, scale_y = frame[0] / canvas[0], frame[1] / canvas[1]
    width, height = round(picture.width * scale_x), round(picture.height * scale_y)
    columns = itemgetter(*(min(picture.width - 1, int(i / scale_x)) for i in range(width)))
    words = array("I")
    words.frombytes(picture.rgba)
    rows: dict[int, bytes] = {}
    stretched = bytearray()
    for j in range(height):
        source = min(picture.height - 1, int(j / scale_y))
        if source not in rows:
            line = words[source * picture.width : (source + 1) * picture.width]
            rows[source] = array("I", columns(line)).tobytes()
        stretched += rows[source]
    return Picture(
        bytes(stretched), width, height, round(picture.x * scale_x), round(picture.y * scale_y)
    )


class Studio:
    """The two picture tracks as a disc makes them: ``tool`` is ``tools/qualification_bitmap.py``
    (it draws the cues and writes the source of each track), ``folder`` where the sources go.
    """

    def __init__(self, tool: ModuleType, folder: Path) -> None:
        self.tool, self.folder = tool, folder
        self._read: dict[tuple[str, str], bitmaps.Reading] = {}

    def source(self, track: bitmaps.Track) -> bitmaps.Reading:
        """What the tool made for ``track``: its ``.sup`` at the canvas of its source, read."""
        key = ("source", track.name)
        if key not in self._read:
            sup = self.tool.write_source(self.folder, track)
            self._read[key] = bitmaps.read(kit.decode(sup.read_bytes()))
        return self._read[key]

    def written(self, track: bitmaps.Track) -> bitmaps.Reading:
        """What the disc holds of ``track``: the cues drawn, stretched over the frame, quantized
        to palettes of their own and written with the stamps of the decoder model, then read."""
        key = ("written", track.name)
        if key not in self._read:
            displays = [
                BitmapDisplay(
                    cue.start,
                    cue.end,
                    quantize_bitmap(stretch(self.tool.draw(track, number, cue), track.canvas)),
                )
                for number, cue in enumerate(bitmaps.CUES, 1)
            ]
            with tempfile.TemporaryDirectory() as folder:
                sup = Path(folder) / "track.sup"
                write_bitmap_pgs(sup, displays, size=bitmaps.FRAME)
                self._read[key] = bitmaps.read(kit.decode(sup.read_bytes()))
        return self._read[key]

    def readings(self) -> dict[str, bitmaps.Reading]:
        return {track.name: self.written(track) for track in bitmaps.TRACKS}

    def sources(self) -> dict[str, bitmaps.Reading]:
        return {track.name: self.source(track) for track in bitmaps.TRACKS}
