"""What the tests of the subtitle tracks in the "Title" panel share: the movie whose tracks they
select, an SRT file for it, and the cells and tips of the table of tracks.
"""

from __future__ import annotations

from pathlib import Path

from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import (
    FPS_23_976,
    MediaInfo,
    Project,
    SubtitleStreamInfo,
    Title,
    VideoStreamInfo,
)

__all__ = ["analysed_film", "cell", "select", "tip", "written_srt"]

#: The column of the table of tracks that says what the disc does with a track ("On the disc").
ON_THE_DISC = 3


def analysed_film(project: Project, *streams: SubtitleStreamInfo) -> Title:
    """The first movie of ``project``, analysed: a 1080p video of an hour and the subtitle
    ``streams`` (numbered by the caller, from 3, as ffprobe numbers them)."""
    film = project.titles[0]
    film.media = MediaInfo(
        path=Path("films/demo.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0, codec="h264", width=1920, height=1080, frame_rate=FPS_23_976
        ),
        subtitles=list(streams),
    )
    return film


def written_srt(folder: Path, name: str = "film.fr.srt") -> Path:
    """An SRT file of one cue, named ``name``, in ``folder``."""
    path = folder / name
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    return path


def cell(panel: TitlePanel, row: int, column: int = ON_THE_DISC) -> str:
    """The text of a cell of the table of subtitle tracks."""
    item = panel.subtitle_tracks.table.item(row, column)
    assert item is not None
    return item.text()


def tip(panel: TitlePanel, row: int) -> str:
    """The tooltip of the "On the disc" cell of a row."""
    item = panel.subtitle_tracks.table.item(row, ON_THE_DISC)
    assert item is not None
    return item.toolTip()


def select(panel: TitlePanel, row: int) -> None:
    """Selects a row of the table, as a click on it does."""
    panel.subtitle_tracks.table.selectRow(row)
