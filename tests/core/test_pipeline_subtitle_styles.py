"""Compilation: an ASS or SSA track that keeps the styles of its file or stream (release 1.5.0,
EXPERIMENTAL) is drawn in true colors and written with the palettes of the pictures of a DVD; a
track that keeps nothing is written as it always was.

Simulated writer as ``test_pipeline_subtitles.py`` (whose helpers they are), the renderer without Qt
and the fonts that the Android application bundles (so that the pictures are real); the streams
that are produced are read back by ``bdmvkit.pgs.decode`` and by the reader of the compositions of
``tests/bdmv/pgs_flags_support.py``, which share nothing with the writer.
"""

from __future__ import annotations

import dataclasses
import hashlib
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.bdmv.pgs_bitmap import BitmapDisplay, quantize_bitmap, write_bitmap_pgs
from bdstyler.core import pipeline
from bdstyler.core.pipeline import Outcome
from bdstyler.core.subtitle_streams import not_drawn, write_displays
from bdstyler.core.video_format import apply_video_format
from bdstyler.diagnostics.ig_pictures import ycrcb_to_rgb
from bdstyler.models import (
    MediaInfo,
    Project,
    SubtitleColor,
    SubtitleStreamInfo,
    SubtitleTrack,
    VideoFormat,
    VideoStreamInfo,
)
from bdstyler.raster import subtitles
from bdstyler.subtitles import Block, Picture, SubtitleError, SubtitleStyle

from ..bdmv.pgs_flags_support import FORCED, compositions
from .test_pipeline_subtitle_forced import PLAIN_FILE
from .test_pipeline_subtitles import SRT, Writer, box, compile_with, kit

# The sample project cites videos: they must exist to be compiled.
pytestmark = pytest.mark.usefixtures("sample_media")

STYLE_FORMAT = (
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
    "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
    "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
)
ASS = "\n".join(
    [
        "[Script Info]",
        "PlayResX: 640",
        "PlayResY: 360",
        "",
        "[V4+ Styles]",
        STYLE_FORMAT,
        "Style: Default,Arial,20,&H0000FFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,"
        "1,2,2,2,10,10,10,1",
        "Style: Left,Arial,20,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,"
        "1,2,2,7,160,10,100,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        r"Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,{\c&H0000FF&}Red {\c&H00FF00&}green",
        "Dialogue: 0,0:00:03.00,0:00:04.00,Left,,0,0,0,,Top left",
        r"Dialogue: 0,0:00:05.00,0:00:06.00,Default,,0,0,0,,{\an5\pos(320,180)}Centre",
        "",
    ]
)


@pytest.fixture
def ass(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.ass"
    path.write_text(ASS, encoding="utf-8")
    return path


@pytest.fixture
def real(bundled_fonts: Path) -> Callable[[Sequence[Block], SubtitleStyle], Picture | None]:
    """The renderer without Qt, with the bundled fonts, as the Android application has it."""
    return lambda blocks, style: subtitles.render_screen(blocks, style, bundled_fonts)


def compiled(
    project: Project,
    tmp_path: Path,
    render: Callable[[Sequence[Block], SubtitleStyle], Picture | None],
) -> Writer:
    writer = Writer()
    report = compile_with(project, tmp_path, writer, render=render)
    assert report.outcome is Outcome.SUCCEEDED, report.message
    return writer


def rgb_of(palette: dict[int, tuple[int, ...]], index: int) -> tuple[int, int, int]:
    y, cr, cb, _alpha = palette[index]
    return ycrcb_to_rgb(y, cr, cb)


def near(found: tuple[int, int, int], wanted: tuple[int, int, int], tolerance: int = 6) -> bool:
    return all(abs(a - b) <= tolerance for a, b in zip(found, wanted, strict=True))


def shown(data: bytes) -> list[tuple[float, list[tuple[int, int, int, int, bytes]], dict]]:
    return [
        (pts / 90_000, pictures, palette) for pts, pictures, palette in kit.decode(data) if pictures
    ]


def colors_used(data: bytes, index: int) -> set[tuple[int, int, int]]:
    """The opaque colors of the picture ``index`` of a stream: what its palette makes of its
    pixels, by the independent inverse of the color matrix."""
    _, pictures, palette = shown(data)[index]
    (_x, _y, _w, _h, pixels) = pictures[0]
    return {rgb_of(palette, k) for k in set(pixels) if palette[k][3] >= 250}


class TestATrackThatKeepsItsStyles:
    def test_it_is_written_with_the_palettes_of_the_pictures_of_a_dvd(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=ass, keep_styles=True)]
        data = compiled(sample_project, tmp_path, real).streams["t01_s01.sup"]
        screens = shown(data)
        assert [round(t, 3) for t, _, _ in screens] == [1.0, 3.0, 5.0]
        palettes = [palette for _, _, palette in screens]
        # more colors than the 241 entries that the palette of a text track has, and one palette
        # for each screen (the text path writes the same one each time)
        assert all(60 < len(palette) <= 255 for palette in palettes)
        assert all(max(palette) <= 254 for palette in palettes)  # entry 255 is never written
        assert len({tuple(sorted(p.items())) for p in palettes}) == 3

    def test_the_colors_of_the_file_are_in_the_palette(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=ass, keep_styles=True)]
        data = compiled(sample_project, tmp_path, real).streams["t01_s01.sup"]
        first = colors_used(data, 0)  # "Red green" on a yellow style: red and green letters
        assert any(near(c, (255, 0, 0)) for c in first)
        assert any(near(c, (0, 255, 0)) for c in first)
        assert not any(near(c, (255, 255, 0)) for c in first)  # no yellow in this cue
        assert any(near(c, (0, 0, 0)) for c in first)  # the outline
        second = colors_used(data, 1)  # white style
        assert any(near(c, (255, 255, 255)) for c in second)
        assert not any(near(c, (255, 0, 0)) for c in second)

    def test_the_style_of_the_file_is_the_color_of_a_cue_that_has_no_tag(
        self, sample_project: Project, tmp_path: Path, real: Any
    ) -> None:
        text = ASS.replace(
            "Dialogue: 0,0:00:03.00,0:00:04.00,Left", "Dialogue: 0,0:00:03.00,0:00:04.00,Default"
        )
        path = tmp_path / "film.fr.ass"
        path.write_text(text, encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=path, keep_styles=True)]
        data = compiled(sample_project, tmp_path / "out", real).streams["t01_s01.sup"]
        assert any(near(c, (255, 255, 0)) for c in colors_used(data, 1))  # PrimaryColour

    def test_the_places_of_the_file_are_where_the_pictures_are(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=ass, keep_styles=True)]
        data = compiled(sample_project, tmp_path, real).streams["t01_s01.sup"]
        (bottom, left, centre) = [pictures[0] for _, pictures, _ in shown(data)]
        assert bottom[1] > 900  # the bottom center of the default style
        assert abs(bottom[0] + bottom[2] / 2 - 960) < 5
        assert abs(left[0] - 480) < 14  # MarginL 160 of 640: a quarter of 1920
        assert abs(left[1] - 300) < 14  # MarginV 100 of 360, from the top
        assert abs(centre[0] + centre[2] / 2 - 960) < 5  # pos(320,180) of 640 x 360
        assert abs(centre[1] + centre[3] / 2 - 540) < 30

    def test_a_720_disc_has_the_same_places_in_its_own_picture(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        apply_video_format(sample_project, VideoFormat.HD_720)
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=ass, keep_styles=True)]
        data = compiled(sample_project, tmp_path, real).streams["t01_s01.sup"]
        (bottom, left, centre) = [pictures[0] for _, pictures, _ in shown(data)]
        assert bottom[1] + bottom[3] <= 720 and bottom[0] + bottom[2] <= 1280
        assert abs(left[0] - 320) < 12  # a quarter of 1280
        assert abs(left[1] - 200) < 12  # 100 of 360 of 720
        assert abs(centre[0] + centre[2] / 2 - 640) < 5
        assert abs(centre[1] + centre[3] / 2 - 360) < 20

    def test_it_is_forced_too_when_asked(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=ass, keep_styles=True, forced=True)
        ]
        data = compiled(sample_project, tmp_path, real).streams["t01_s01.sup"]
        assert [o.flags for each in compositions(data) for o in each.objects] == [FORCED] * 3

    def test_it_is_shifted_too_when_asked(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=ass, keep_styles=True, offset_ms=1500)
        ]
        data = compiled(sample_project, tmp_path, real).streams["t01_s01.sup"]
        assert [round(t, 3) for t, _, _ in shown(data)] == [2.5, 4.5, 6.5]

    def test_a_top_and_a_bottom_cue_at_once_are_one_object(
        self, sample_project: Project, tmp_path: Path, real: Any
    ) -> None:
        text = ASS.split("[Events]")[0] + (
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: 0,0:00:01.00,0:00:03.00,Default,,0,0,0,,Down\n"
            "Dialogue: 0,0:00:01.00,0:00:03.00,Left,,0,0,0,,Up\n"
        )
        path = tmp_path / "film.fr.ass"
        path.write_text(text, encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=path, keep_styles=True)]
        writer = Writer()
        report = compile_with(sample_project, tmp_path / "out", writer, render=real)
        assert report.outcome is Outcome.SUCCEEDED
        ((_, pictures, _),) = shown(writer.streams["t01_s01.sup"])
        assert len(pictures) == 1  # one object for the display: no composition of two
        _x, y, _w, h, _ = pictures[0]
        assert y < 320 and y + h > 940  # from the top text to the bottom one

    def test_a_cue_list_reports_no_loss_of_screens_for_their_weight(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=ass, keep_styles=True)]
        writer = Writer()
        report = compile_with(sample_project, tmp_path, writer, render=real)
        assert report.outcome is Outcome.SUCCEEDED
        assert not any("repoussé" in w or "n'a pas pu être gravé" in w for w in report.warnings)
        assert len(shown(writer.streams["t01_s01.sup"])) == 3

    def test_the_color_chosen_for_the_track_is_not_what_it_is_drawn_in(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=ass, keep_styles=True, color=SubtitleColor.YELLOW)
        ]
        data = compiled(sample_project, tmp_path, real).streams["t01_s01.sup"]
        second = colors_used(data, 1)  # the second cue is white in the file
        assert any(near(c, (255, 255, 255)) for c in second)
        assert not any(near(c, (255, 255, 0)) for c in second)


class TestATrackThatKeepsNothing:
    def test_an_ass_file_is_written_as_the_srt_of_the_same_screens(
        self, sample_project: Project, ass: Path, tmp_path: Path
    ) -> None:
        """The very bytes: the two-color palette of every text track, and the digest of the SRT
        stream of ``test_pipeline_subtitle_forced.py`` (made before the styles were kept)."""
        srt = tmp_path / "same.srt"
        srt.write_text(
            "1\n00:00:01,000 --> 00:00:02,000\nUn\n\n2\n00:00:03,000 --> 00:00:04,000\nDeux\n\n"
            "3\n00:00:05,000 --> 00:00:06,000\nTrois\n",
            encoding="utf-8",
        )
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=ass)]
        from_ass = compiled(sample_project, tmp_path / "a", box).streams["t01_s01.sup"]
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt)]
        from_srt = compiled(sample_project, tmp_path / "b", box).streams["t01_s01.sup"]
        assert from_ass == from_srt
        assert hashlib.sha256(from_ass).hexdigest() == PLAIN_FILE
        assert len(shown(from_ass)[0][2]) == 241  # the palette of every text track

    def test_the_colors_of_the_file_are_not_drawn(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=ass)]
        data = compiled(sample_project, tmp_path, real).streams["t01_s01.sup"]
        for index in range(3):
            colors = colors_used(data, index)
            assert not any(near(c, (255, 0, 0)) or near(c, (0, 255, 0)) for c in colors)
        assert {len(palette) for _, _, palette in shown(data)} == {241}

    def test_the_margins_and_the_points_of_the_file_are_not_kept_only_its_alignment(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=ass)]
        data = compiled(sample_project, tmp_path, real).streams["t01_s01.sup"]
        (bottom, left, _centre) = [pictures[0] for _, pictures, _ in shown(data)]
        assert bottom[1] > 900  # the bottom center of the disc
        # the style of the second cue is at the top left: there, in the margins of the disc and not
        # in those of the file (a quarter of the width from the left, 300 px from the top)
        assert abs(left[0] - 96) < 14 and abs(left[1] - 72) < 14

    def test_a_track_that_does_not_ask_beside_one_that_does_keeps_the_two_paths_apart(
        self, sample_project: Project, ass: Path, tmp_path: Path, real: Any
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(path=ass, language="fre", keep_styles=True),
            SubtitleTrack(path=ass, language="eng"),
        ]
        writer = compiled(sample_project, tmp_path, real)
        kept, plain = writer.streams["t01_s01.sup"], writer.streams["t01_s02.sup"]
        assert {len(palette) for _, _, palette in shown(plain)} == {241}
        assert all(len(palette) != 241 for _, _, palette in shown(kept))
        assert any(near(c, (255, 0, 0)) for c in colors_used(kept, 0))

    def test_an_srt_file_that_asks_to_keep_its_styles_is_still_an_srt_file(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        """The plan drops the choice of a track that has no styles: nothing is drawn differently."""
        srt = tmp_path / "film.fr.srt"
        srt.write_text(SRT, encoding="utf-8")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, keep_styles=True)]
        data = compiled(sample_project, tmp_path / "out", box).streams["t01_s01.sup"]
        assert len(shown(data)[0][2]) == 241


class TestTheStreamsOfAVideo:
    """The extraction of the text tracks of a video: a track that keeps its styles gets the ASS file
    of its stream, the others the SRT file they have always had."""

    def film(self, project: Project, *codecs: str) -> None:
        film = project.titles[0]
        film.media = MediaInfo(
            path=Path("films/demo.mkv"),
            duration_ms=3_600_000,
            video=VideoStreamInfo(index=0, width=1920, height=1080),
            subtitles=[
                SubtitleStreamInfo(index=3 + k, codec=codec, language="eng")
                for k, codec in enumerate(codecs)
            ],
        )

    def fake_extraction(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> list[tuple[dict[int, Path], dict[int, Path]]]:
        calls: list[tuple[dict[int, Path], dict[int, Path]]] = []

        def extract(
            source: Path, outputs: dict[int, Path], *, styled: Any = None, **kwargs: Any
        ) -> None:
            calls.append((dict(outputs), dict(styled or {})))
            for path in outputs.values():
                path.write_text(SRT, encoding="utf-8")
            for path in (styled or {}).values():
                path.write_text(ASS, encoding="utf-8")

        monkeypatch.setattr(pipeline, "extract_text_subtitles", extract)
        return calls

    def test_the_raw_extraction_is_asked_for_the_tracks_that_keep_their_styles_only(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, real: Any
    ) -> None:
        self.film(sample_project, "ass", "ass", "subrip")
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(stream_index=3, keep_styles=True),
            SubtitleTrack(stream_index=4),
            SubtitleTrack(stream_index=5, keep_styles=True),  # an SRT stream: nothing to keep
        ]
        calls = self.fake_extraction(monkeypatch)
        compiled(sample_project, tmp_path, real)
        ((outputs, styled),) = calls
        assert sorted(outputs) == [4, 5] and sorted(styled) == [3]
        assert styled[3].suffix == ".ass" and all(p.suffix == ".srt" for p in outputs.values())
        assert len({*outputs.values(), *styled.values()}) == 3  # three files, three names

    def test_two_streams_that_keep_their_styles_are_two_files_with_two_names(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, real: Any
    ) -> None:
        self.film(sample_project, "ass", "ass", "ssa")
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(stream_index=3, keep_styles=True),
            SubtitleTrack(stream_index=4, keep_styles=True),
            SubtitleTrack(stream_index=5, keep_styles=True),
        ]
        calls = self.fake_extraction(monkeypatch)
        compiled(sample_project, tmp_path, real)
        ((outputs, styled),) = calls
        assert outputs == {} and sorted(styled) == [3, 4, 5]
        assert sorted(path.name for path in styled.values()) == [
            "extrait01.ass",
            "extrait02.ass",
            "extrait03.ass",
        ]

    def test_a_project_that_keeps_nothing_extracts_what_it_always_did(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, real: Any
    ) -> None:
        self.film(sample_project, "ass", "subrip")
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(stream_index=3),
            SubtitleTrack(stream_index=4),
        ]
        calls = self.fake_extraction(monkeypatch)
        compiled(sample_project, tmp_path, real)
        ((outputs, styled),) = calls
        assert styled == {}
        assert [path.name for path in outputs.values()] == ["extrait01.srt", "extrait02.srt"]

    def test_a_stream_asked_both_ways_is_extracted_both_ways_once_each(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, real: Any
    ) -> None:
        self.film(sample_project, "ass")
        sample_project.titles[0].subtitle_tracks = [
            SubtitleTrack(stream_index=3, keep_styles=True),
            SubtitleTrack(stream_index=3, keep_styles=True),
            SubtitleTrack(stream_index=3),
            SubtitleTrack(stream_index=3),
        ]
        calls = self.fake_extraction(monkeypatch)
        writer = compiled(sample_project, tmp_path, real)
        ((outputs, styled),) = calls
        assert sorted(outputs) == [3] and sorted(styled) == [3]  # cached for each way
        kept = [len(p) for _, _, p in shown(writer.streams["t01_s01.sup"])[:1]]
        plain = [len(p) for _, _, p in shown(writer.streams["t01_s03.sup"])[:1]]
        assert kept != [241] and plain == [241]
        assert writer.streams["t01_s01.sup"] == writer.streams["t01_s02.sup"]
        assert writer.streams["t01_s03.sup"] == writer.streams["t01_s04.sup"]

    def test_the_ass_file_of_a_stream_is_read_with_its_colors(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, real: Any
    ) -> None:
        self.film(sample_project, "ass")
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(stream_index=3, keep_styles=True)]
        self.fake_extraction(monkeypatch)
        data = compiled(sample_project, tmp_path, real).streams["t01_s01.sup"]
        assert any(near(c, (255, 0, 0)) for c in colors_used(data, 0))

    def test_two_films_of_one_source_ask_the_stream_once_for_each_way(
        self, sample_project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, real: Any
    ) -> None:
        self.film(sample_project, "ass")
        first = sample_project.titles[0]
        first.subtitle_tracks = [SubtitleTrack(stream_index=3, keep_styles=True)]
        second = sample_project.titles[1]
        second.source_path = first.source_path
        second.media = first.media
        second.subtitle_tracks = [SubtitleTrack(stream_index=3, keep_styles=True)]
        calls = self.fake_extraction(monkeypatch)
        compiled(sample_project, tmp_path, real)
        assert len(calls) == 1 and sorted(calls[0][1]) == [3]


class TestWriteDisplays:
    def pictures(self) -> list[Display]:
        picture = Picture(
            rgba=bytes([255, 0, 0, 255]) * 100 + bytes([0, 0, 255, 255]) * 100,
            width=20,
            height=10,
            x=100,
            y=900,
        )
        return [Display(1.0, 2.0, picture), Display(3.0, 4.0, picture)]

    def test_without_true_colors_it_is_write_pgs(self, tmp_path: Path) -> None:
        style = SubtitleStyle(fill="#FFFF00")
        displays = self.pictures()
        write_displays(tmp_path / "a.sup", displays, style, forced=True, true_colors=False)
        write_pgs(
            tmp_path / "b.sup", displays, size=(1920, 1080), fill="#FFFF00", outline="#000000",
            forced=True,
        )  # fmt: skip
        assert (tmp_path / "a.sup").read_bytes() == (tmp_path / "b.sup").read_bytes()

    def test_with_true_colors_it_is_the_writer_of_pictures_with_colors_of_their_own(
        self, tmp_path: Path
    ) -> None:
        displays = self.pictures()
        write_displays(tmp_path / "a.sup", displays, SubtitleStyle(), forced=True, true_colors=True)
        kept = [BitmapDisplay(d.start, d.end, quantize_bitmap(d.picture)) for d in displays]
        write_bitmap_pgs(tmp_path / "b.sup", kept, size=(1920, 1080), forced=True)
        assert (tmp_path / "a.sup").read_bytes() == (tmp_path / "b.sup").read_bytes()
        data = (tmp_path / "a.sup").read_bytes()
        ((_, _, palette), *_) = shown(data)
        entries = sorted(rgb_of(palette, k) for k in palette if palette[k][3])
        assert len(entries) == 2
        assert near(entries[0], (0, 0, 255), 2) and near(entries[1], (255, 0, 0), 2)

    def test_the_frame_is_the_one_of_the_style(self, tmp_path: Path) -> None:
        small = dataclasses.replace(SubtitleStyle(), frame_width=1280, frame_height=720)
        picture = Picture(bytes([255, 255, 255, 255]) * 100, 10, 10, 1275, 700)  # past the edge
        with pytest.raises(Exception, match="hors du cadre 1280×720"):
            write_displays(
                tmp_path / "x.sup", [Display(1.0, 2.0, picture)], small, forced=False,
                true_colors=True,
            )  # fmt: skip

    def test_a_picture_with_nothing_to_see_is_a_broken_rendering(self, tmp_path: Path) -> None:
        blank = Picture(bytes(4 * 100), 10, 10, 0, 0)
        with pytest.raises(
            SubtitleError, match=r"le sous-titre de 1\.000 s n'a pas pu être dessiné"
        ):
            write_displays(
                tmp_path / "x.sup", [Display(1.0, 2.0, blank)], SubtitleStyle(), forced=False,
                true_colors=True,
            )  # fmt: skip

    def test_the_error_is_the_one_of_a_screen_that_was_not_drawn(self) -> None:
        assert str(not_drawn(12.5)).startswith("le sous-titre de 12.500 s n'a pas pu être dessiné")
