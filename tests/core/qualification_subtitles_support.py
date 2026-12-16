"""What the tests of the look of the qualification disc share: the pictures that a disc makes for
the three subtitle tracks of its movie, read back as the tool reads them from a clip, and a few
pictures made up for the thresholds of the judge.
"""

from __future__ import annotations

import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.core import qualification as q
from bdstyler.core import qualification_subtitles as looks
from bdstyler.core.subtitle_look import subtitle_style
from bdstyler.models import (
    DiscSettings,
    SubtitleColor,
    SubtitleOutline,
    SubtitleSize,
    SubtitleTrack,
)
from bdstyler.raster import subtitles as raster
from bdstyler.subtitles import SubtitleStyle, parse_srt, screens

kit = pytest.importorskip("bdmvkit.pgs")

FRAME = (1920, 1080)
YELLOW_LARGE = SubtitleTrack(color=SubtitleColor.YELLOW, size=SubtitleSize.LARGE)
LOW = looks.look_of("low")


def looks_disc(key: str, **changes: Any) -> DiscSettings:
    disc = DiscSettings(
        subtitle_box=True,
        subtitle_outline=SubtitleOutline.THICK,
        subtitle_margin=looks.look_of(key).margin,
    )
    return replace(disc, **changes)


class Studio:
    """The pictures of the three tracks of the movie that a disc makes: drawn by the renderer
    without Qt with the bundled fonts, written by ``write_pgs`` as the writer writes a stream of
    them (the colour and the outline of the palette from the style), read back by
    ``bdmvkit.pgs.decode``, as the tool reads them from the clip.
    """

    TEXTS = {"FR": q.film_subtitles_fr, "EN": q.film_subtitles_en, "DE": q.film_subtitles_de}

    def __init__(self, fonts: Path, spec: q.QualificationSpec = q.QUICK) -> None:
        self.fonts, self.spec = fonts, spec
        self._cache: dict[tuple[Any, ...], looks.Reading] = {}

    def track(
        self, label: str, disc: DiscSettings, track: SubtitleTrack | None = None
    ) -> looks.Reading:
        key = (label, repr(disc), None if track is None else (track.color, track.size))
        if key not in self._cache:
            self._cache[key] = looks.read(self.decode(label, subtitle_style(disc, track)))
        return self._cache[key]

    def write(self, label: str, style: SubtitleStyle, out: Path) -> Path:
        """The ``.sup`` file of a track, as the writer writes one for ``style``."""
        displays = []
        for shot in screens(parse_srt(self.TEXTS[label](self.spec)).cues):
            picture = raster.render_screen(shot.blocks, style, self.fonts)
            assert picture is not None
            displays.append(Display(shot.start, shot.end, picture))
        size = (style.frame_width, style.frame_height)
        write_pgs(out, displays, size=size, fill=style.fill, outline=style.outline)
        return out

    def decode(self, label: str, style: SubtitleStyle) -> Any:
        with tempfile.TemporaryDirectory() as folder:
            return kit.decode(self.write(label, style, Path(folder) / "track.sup").read_bytes())

    def styles(
        self, disc: DiscSettings, english: SubtitleTrack | None = None
    ) -> list[tuple[str, SubtitleStyle]]:
        """The style of each of the three tracks, as ``tracks`` draws them."""
        return [
            ("FR", subtitle_style(disc)),
            ("EN", subtitle_style(disc, english)),
            ("DE", subtitle_style(DiscSettings())),
        ]

    def tracks(
        self, disc: DiscSettings, english: SubtitleTrack | None = None
    ) -> tuple[looks.Reading, looks.Reading, looks.Reading]:
        """French and English as the disc draws them; German as the tool made it: the PGS track
        of the video, drawn with the usual look whatever the project asks."""
        return (
            self.track("FR", disc),
            self.track("EN", disc, english),
            self.track("DE", DiscSettings()),
        )


def shot(**changes: Any) -> looks.Shot:
    """One picture at the bottom of the frame that has what the look makes (a box, the thick
    outline, 60 px from the bottom); the keywords change it.
    """
    values: dict[str, Any] = {
        "x": 500, "y": 900, "width": 900, "height": 120, "box": 0.6, "black": 2200, "light": 1000,
    }  # fmt: skip
    values.update(changes)
    return looks.Shot(**values)


def reading(*shots: looks.Shot, cb: int | None = 128, y: int = 235) -> looks.Reading:
    return looks.Reading(shots, None if cb is None else (y, 128, cb))
