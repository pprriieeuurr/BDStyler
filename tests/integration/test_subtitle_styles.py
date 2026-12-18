"""A disc whose ASS track keeps the colors and the places of its file (since 1.5.0, EXPERIMENTAL),
compiled for real: the Qt renderer, the real ffmpeg for the extraction of an ASS stream and for
reading the clip, the writer of the disc, and ``bdmvkit.pgs.decode`` (and the inverse of the color
matrix of ``diagnostics``) for reading back what each track shows.

What the real tools say that the simulated ones of the unit tests cannot:

* the colors that the file gives are the colors of the palette of the stream (a palette of its own
  for each screen, not the two-color palette of every text track), for a file and for an ASS
  stream of a video that ffmpeg extracts as it is;
* the pictures are where the file puts them, on a 1080 disc and on a 720 one: a margin and a point
  of a script that is 640 × 360 land at the same share of the picture of either disc;
* ffmpeg's own decoder shows each cue at its time and nothing between them;
* a track that does not keep its styles, in the same project, is written as it always was.

That a project that keeps nothing writes the same disc files and streams as before is proved by
``work/wp1-09/identity.py`` (the plan and the streams of a disc, on ``git archive`` of the commit
before this release and on the tree), which this repository does not keep. Nothing here says what a
player does with these streams: none was tried.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.core import media_import
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.core.video_format import apply_video_format
from bdstyler.diagnostics.ig_pictures import ycrcb_to_rgb
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Project,
    Rect,
    SubtitleTrack,
    VideoFormat,
)

from .subtitle_support import FFMPEG, FFPROBE, changed, pgs_stream, run

kit = pytest.importorskip("bdmvkit.pgs")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (FFMPEG and FFPROBE), reason="ffmpeg and ffprobe required"),
]

STYLE_FORMAT = (
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
    "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
    "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
)
#: A script made for a 640 × 360 picture: a style of its own colors at the bottom, one at the top
#: left with margins of its own, and a cue put at a point.
ASS = "\n".join(
    [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 640",
        "PlayResY: 360",
        "",
        "[V4+ Styles]",
        STYLE_FORMAT,
        "Style: Default,Arial,20,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,"
        "1,2,2,2,10,10,10,1",
        "Style: Yellow,Arial,20,&H0000FFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,"
        "1,2,2,2,10,10,10,1",
        "Style: Left,Arial,20,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,"
        "1,2,2,7,160,10,100,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        r"Dialogue: 0,0:00:01.00,0:00:02.50,Default,,0,0,0,,{\c&H0000FF&}Red {\c&H00FF00&}green",
        "Dialogue: 0,0:00:03.00,0:00:04.50,Yellow,,0,0,0,,All yellow by its style",
        "Dialogue: 0,0:00:05.00,0:00:06.50,Left,,0,0,0,,Left margin and top margin",
        r"Dialogue: 0,0:00:07.00,0:00:07.90,Default,,0,0,0,,{\an5\pos(160,90)}Centre",
        "",
    ]
)
CUES = [(1.0, 2.5), (3.0, 4.5), (5.0, 6.5), (7.0, 7.9)]
TICK = 1 / 90_000


@pytest.fixture(scope="module")
def material(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("styles")


def movie(material: Path, size: str, *, with_ass: bool = False) -> Path:
    """An 8 s movie of the picture size ``size``; ``with_ass``: the script is a stream of it."""
    assert FFMPEG is not None
    name = f"film-{size}{'-ass' if with_ass else ''}.mkv"
    path = material / name
    script = material / "script.ass"
    script.write_text(ASS, encoding="utf-8")
    command = [
        FFMPEG, "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-i", f"color=c=0x203040:size={size}:rate=24000/1001:duration=8",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=8",
    ]  # fmt: skip
    if with_ass:
        command += ["-i", str(script)]
    command += ["-map", "0:v", "-map", "1:a"] + (["-map", "2"] if with_ass else [])
    command += ["-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac"]
    command += ["-c:s", "ass", str(path)] if with_ass else [str(path)]
    run(*command)
    return path


def compiled(
    material: Path, size: str, tracks: list[SubtitleTrack], *, with_ass: bool = False
) -> tuple[Path, dict[int, bytes], tuple[str, ...]]:
    """A disc of one movie with ``tracks``: the clip, the stream of each track, the warnings."""
    film = movie(material, size, with_ass=with_ass)
    title = media_import.new_title(film, media_import.analyze(film))
    title.name = "Film"
    title.subtitle_tracks = tracks
    project = Project.new("Styles")
    project.add_title(title)
    hd = size == "1280x720"
    if hd:
        apply_video_format(project, VideoFormat.HD_720)
    width, height = (1280, 720) if hd else (1920, 1080)
    project.menus[0].elements.append(
        Button(
            id="play", label="Lire", rect=Rect(width // 8, height // 3, width // 4, height // 12),
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)],
        )
    )  # fmt: skip
    folder = material / f"disc-{size}-{len(list(material.glob('disc-*')))}"
    job = prepare(
        project,
        CompileSettings(folder, None, draft=True),
        render_assets=render_menu_assets,
        writer=BdmvkitWriter(),
        render_subtitles=render_screen,
    )
    report = execute(job)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    clip = folder / "BDMV" / "STREAM" / "00001.m2ts"
    streams = {
        track: pgs_stream(clip, 0x1200 + track - 1, material / f"{folder.name}-{track}.sup")
        for track in range(1, len(tracks) + 1)
    }
    return clip, streams, report.warnings


@pytest.fixture(scope="module")
def disc_1080(material: Path, qapp: QApplication) -> tuple[Path, dict[int, bytes], tuple[str, ...]]:
    """The script as a file that keeps its styles (track 1) and as a file that keeps nothing
    (track 2)."""
    ass = material / "film.fr.ass"
    ass.write_text(ASS, encoding="utf-8")
    kept = subtitle_file_track(ass)
    kept.keep_styles = True
    return compiled(material, "1920x1080", [kept, subtitle_file_track(ass)])


@pytest.fixture(scope="module")
def disc_720(material: Path, qapp: QApplication) -> tuple[Path, dict[int, bytes], tuple[str, ...]]:
    ass = material / "film.fr.ass"
    ass.write_text(ASS, encoding="utf-8")
    kept = subtitle_file_track(ass)
    kept.keep_styles = True
    return compiled(material, "1280x720", [kept, subtitle_file_track(ass)])


@pytest.fixture(scope="module")
def disc_stream(
    material: Path, qapp: QApplication
) -> tuple[Path, dict[int, bytes], tuple[str, ...]]:
    """The script as an ASS stream of the video (track 1, kept) beside the same stream whose
    styles are not kept (track 2): ffmpeg writes the first one back as an ASS file."""
    film = movie(material, "1920x1080", with_ass=True)
    info = media_import.analyze(film).info
    assert info is not None
    stream = info.subtitles[0].index
    kept = SubtitleTrack(stream_index=stream, language="fre", keep_styles=True)
    plain = SubtitleTrack(stream_index=stream, language="eng")
    return compiled(material, "1920x1080", [kept, plain], with_ass=True)


def screens(stream: bytes) -> list[tuple[float, list[tuple[int, int, int, int, bytes]], dict]]:
    return [(pts / 90_000, pictures, pal) for pts, pictures, pal in kit.decode(stream) if pictures]


def colors(stream: bytes, cue: int) -> set[tuple[int, int, int]]:
    """The opaque colors of the picture of a cue, by the independent inverse of the color matrix."""
    _, pictures, palette = screens(stream)[cue]
    pixels = pictures[0][4]
    return {ycrcb_to_rgb(*palette[k][:3]) for k in set(pixels) if palette[k][3] >= 250}


def moved(kept: bytes, plain: bytes, cue: int) -> tuple[int, int]:
    """How far the picture of ``cue`` of ``kept`` is (right, down) from the same cue of ``plain``,
    the same text drawn at the margins of the disc: the font cancels out."""
    one, other = screens(kept)[cue][1][0], screens(plain)[cue][1][0]
    assert (one[2], one[3]) == (other[2], other[3])  # the same text: the same picture size
    return one[0] - other[0], one[1] - other[1]


def near(
    found: set[tuple[int, int, int]], wanted: tuple[int, int, int], tolerance: int = 8
) -> bool:
    return any(all(abs(a - b) <= tolerance for a, b in zip(c, wanted, strict=True)) for c in found)


class TestAFileThatKeepsItsStyles:
    def test_each_cue_is_shown_at_its_time(
        self, disc_1080: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, streams, _ = disc_1080
        shown = screens(streams[1])
        assert len(shown) == len(CUES)
        for (start, _, _), (want, _) in zip(shown, CUES, strict=True):
            assert start == pytest.approx(want, abs=2 * TICK)

    def test_the_colors_of_the_file_are_those_of_the_palette(
        self, disc_1080: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, streams, _ = disc_1080
        first = colors(streams[1], 0)
        assert near(first, (255, 0, 0)) and near(first, (0, 255, 0))  # red then green
        assert near(first, (0, 0, 0))  # the outline stays black
        assert not near(first, (255, 255, 255)) and not near(first, (255, 255, 0))
        second = colors(streams[1], 1)  # the style says yellow, no tag
        assert near(second, (255, 255, 0)) and not near(second, (255, 0, 0))
        assert near(colors(streams[1], 2), (255, 255, 255))  # a white style

    def test_every_screen_has_a_palette_of_its_own_with_more_than_two_colors(
        self, disc_1080: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, streams, _ = disc_1080
        palettes = [palette for _, _, palette in screens(streams[1])]
        assert all(100 < len(palette) <= 255 and max(palette) <= 254 for palette in palettes)
        assert len({tuple(sorted(p.items())) for p in palettes}) == len(palettes)

    def test_the_pictures_are_where_the_file_puts_them_on_a_1080_disc(
        self, disc_1080: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, streams, _ = disc_1080
        kept, plain = streams[1], streams[2]  # the same cues, the second at the disc's margins
        # the bottom ones: the margins of the file are under those of the disc, which win
        assert moved(kept, plain, 0) == pytest.approx((0, 0), abs=2)
        assert moved(kept, plain, 1) == pytest.approx((0, 0), abs=2)
        # the style "Left": 160 and 100 of a 640 × 360 picture, against the disc's 96 and 72
        assert moved(kept, plain, 2) == pytest.approx((480 - 96, 300 - 72), abs=3)
        # {\an5\pos(160,90)}: a quarter of the picture each way; the plain one is at the middle
        assert moved(kept, plain, 3) == pytest.approx((480 - 960, 270 - 540), abs=3)
        bottom = screens(kept)[0][1][0]
        assert bottom[1] + bottom[3] > 990 and abs(bottom[0] + bottom[2] / 2 - 960) < 6

    def test_ffmpegs_decoder_shows_a_cue_at_its_time_and_nothing_between_them(
        self, disc_1080: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        clip, _, _ = disc_1080
        for start, end in CUES:
            assert changed(clip, (start + end) / 2, 1) > 0, start
        for between in (0.5, 2.9, 4.8, 6.8):
            assert changed(clip, between, 1) == 0, between

    def test_the_plan_says_so_once_in_the_report(
        self, disc_1080: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, _, warnings = disc_1080
        experimental = [w for w in warnings if "garde les styles de son fichier ASS" in w]
        assert len(experimental) == 1, warnings
        assert "la piste de sous-titres 1 garde" in experimental[0]
        simplified = [w for w in warnings if "couleurs, polices et positions" in w]
        assert len(simplified) == 1 and "film.fr.ass" in simplified[0]  # track 2 keeps nothing


class TestTheSameFileThatKeepsNothing:
    def test_it_is_white_at_the_bottom_with_the_palette_of_every_text_track(
        self, disc_1080: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, streams, _ = disc_1080
        shown = screens(streams[2])
        assert [len(palette) for _, _, palette in shown] == [241] * len(CUES)
        for index in range(len(CUES)):
            used = colors(streams[2], index)
            assert near(used, (255, 255, 255)) and not near(used, (255, 0, 0))
        left = shown[2][1][0]  # the top-left style: at the margins of the disc, not of the file
        assert left[0] < 96 + 24 and left[1] < 72 + 30  # near them, whatever the font


class TestADisc720:
    def test_the_same_shares_of_the_picture_land_on_the_smaller_one(
        self, disc_720: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, streams, _ = disc_720
        kept, plain = streams[1], streams[2]
        bottom = screens(kept)[0][1][0]
        assert bottom[1] + bottom[3] <= 720 and bottom[0] + bottom[2] <= 1280
        # 160 and 100 of 640 × 360 are 320 and 200 of 1280 × 720, against the margins of the disc
        assert moved(kept, plain, 2) == pytest.approx((320 - 64, 200 - 48), abs=3)
        assert moved(kept, plain, 3) == pytest.approx((320 - 640, 180 - 360), abs=3)
        assert near(colors(streams[1], 0), (255, 0, 0)) and near(colors(streams[1], 0), (0, 255, 0))


class TestAnAssStreamOfTheVideo:
    def test_the_stream_that_keeps_its_styles_has_the_colors_and_the_places_of_its_script(
        self, disc_stream: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, streams, _ = disc_stream
        first = colors(streams[1], 0)
        assert near(first, (255, 0, 0)) and near(first, (0, 255, 0))
        assert near(colors(streams[1], 1), (255, 255, 0))
        assert moved(streams[1], streams[2], 2) == pytest.approx((480 - 96, 300 - 72), abs=3)
        assert moved(streams[1], streams[2], 3) == pytest.approx((480 - 960, 270 - 540), abs=3)

    def test_the_same_stream_that_keeps_nothing_is_the_text_that_ffmpeg_converts(
        self, disc_stream: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, streams, _ = disc_stream
        shown = screens(streams[2])
        assert [len(palette) for _, _, palette in shown] == [241] * len(CUES)
        assert not near(colors(streams[2], 0), (255, 0, 0))
        assert shown[0][1][0][1] > 900  # the bottom of the picture: no place is kept

    def test_both_ways_show_the_same_cues_at_the_same_times(
        self, disc_stream: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        """Within a millisecond: the muxer of the clip stamps each stream on its own."""
        _, streams, _ = disc_stream
        kept = [t for t, _, _ in screens(streams[1])]
        plain = [t for t, _, _ in screens(streams[2])]
        assert len(kept) == len(plain) == len(CUES)
        assert kept == pytest.approx(plain, abs=0.002)

    def test_the_plan_names_the_stream_that_keeps_its_styles_and_the_one_that_does_not(
        self, disc_stream: tuple[Path, dict[int, bytes], tuple[str, ...]]
    ) -> None:
        _, _, warnings = disc_stream
        assert len([w for w in warnings if "la piste de sous-titres 1 garde" in w]) == 1
        assert len([w for w in warnings if "ASS ne sont pas reprises" in w]) == 1
