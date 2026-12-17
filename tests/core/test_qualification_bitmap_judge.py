"""The judge of the picture tracks of the qualification disc (``core/qualification_bitmap.py``), on
the pictures that the writer makes.

The pictures are the real ones as far as no ffmpeg is needed: the cues drawn as the tool draws
them, stretched over the frame, quantized to palettes of their own and written by the writer of the
PGS streams with its stamps, then read back by ``bdmvkit.pgs.decode`` (an implementation that shares
no code with it). The judge must pass them, fail each of its checks alone when a single thing is
wrong, and fail a disc made without the two tracks, which is its reason to exist. What a player
makes of the tracks is not said here: nothing of it was tried.
"""

from __future__ import annotations

import tempfile
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.core import qualification_bitmap as bitmaps
from bdstyler.raster import subtitles as raster
from bdstyler.subtitles import SubtitleStyle, parse_srt, screens

from ..integration.qualification_tools_support import loaded_tool
from .qualification_bitmap_support import Studio

kit = pytest.importorskip("bdmvkit.pgs")

#: The six checks, by words of their names, in the judge's order.
HEADS = (
    "pictures each, one for each cue",
    "each picture where its source is",
    "the letters of each picture are the color of their cue",
    "palettes of several colors",
    "shown at its cue's start and cleared at its end",
    "palettes of at most 255 entries",
)
COUNTED, PLACED, COLOURED, SEVERAL, TIMED, PALETTES = HEADS
DVD, DVB = (track.name for track in bitmaps.TRACKS)


@pytest.fixture(scope="module")
def tool() -> Iterator[ModuleType]:
    yield from loaded_tool("qualification_bitmap.py")


@pytest.fixture(scope="module")
def studio(tool: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Studio:
    return Studio(tool, tmp_path_factory.mktemp("bitmap-sources"))


def failed(verdicts: list[bitmaps.Verdict]) -> set[str]:
    """The checks that fail, by the words of ``HEADS``."""
    return {head for head, verdict in zip(HEADS, verdicts, strict=True) if not verdict.ok}


def edited(
    readings: dict[str, bitmaps.Reading],
    track: str,
    *,
    picture: Callable[[bitmaps.Picture], bitmaps.Picture] | None = None,
    of: int = 0,
    **changes: object,
) -> dict[str, bitmaps.Reading]:
    """``readings`` with one track changed: its picture number ``of`` made another by ``picture``,
    and the keywords set on its reading."""
    reading = readings[track]
    pictures = list(reading.pictures)
    if picture is not None:
        pictures[of] = picture(pictures[of])
    return {**readings, track: replace(reading, pictures=tuple(pictures), **changes)}


def empty() -> bitmaps.Reading:
    return bitmaps.Reading((), 0, 0, 0)


def moved(side: str, gap: int) -> Callable[[bitmaps.Picture], bitmaps.Picture]:
    """A picture with one of its edges ``gap`` px further out: the left or the top one (``x``,
    ``y``: the other edge stays), the right or the bottom one (``width``, ``height``)."""

    def move(picture: bitmaps.Picture) -> bitmaps.Picture:
        if side in ("x", "y"):
            size = {"x": "width", "y": "height"}[side]
            return picture._replace(
                **{side: getattr(picture, side) - gap, size: getattr(picture, size) + gap}
            )
        return picture._replace(**{side: getattr(picture, side) + gap})

    return move


def tinted(channel: int, gap: int) -> Callable[[bitmaps.Picture], bitmaps.Picture]:
    """A picture whose letters are ``gap`` levels off in Cb (``channel`` 0) or in Cr (1)."""

    def tint(picture: bitmaps.Picture) -> bitmaps.Picture:
        assert picture.fill is not None
        fill = list(picture.fill)
        fill[channel] += gap
        return picture._replace(fill=(fill[0], fill[1]))

    return tint


# --------------------------------------------------------------------------- #
# The disc as the writer makes it
# --------------------------------------------------------------------------- #
class TestTheDiscOfTheTool:
    def test_every_check_passes_on_the_pictures_that_the_writer_makes(self, studio: Studio) -> None:
        verdicts = bitmaps.judge(studio.readings(), studio.sources())
        assert failed(verdicts) == set(), [(v.name, v.detail) for v in verdicts]
        for head, verdict in zip(HEADS, verdicts, strict=True):
            assert head in verdict.name

    def test_the_two_tracks_have_six_pictures_one_for_each_cue_at_its_time(
        self, studio: Studio
    ) -> None:
        for name, reading in studio.readings().items():
            assert len(reading.pictures) == 6, name
            assert [(p.start, p.end) for p in reading.pictures] == [
                (cue.start, cue.end) for cue in bitmaps.CUES
            ]

    def test_the_numbers_it_measured_sit_well_inside_what_it_asks(self, studio: Studio) -> None:
        for track in bitmaps.TRACKS:
            for found, source, cue in zip(
                studio.written(track).pictures,
                studio.source(track).pictures,
                bitmaps.CUES,
                strict=True,
            ):
                wanted = bitmaps.stretched(source, track.canvas)
                got = (found.x, found.y, found.x + found.width, found.y + found.height)
                assert max(abs(a - b) for a, b in zip(got, wanted, strict=True)) < 3
                assert found.fill == bitmaps.chroma(cue.fill)
            assert studio.written(track).highest == bitmaps.MAX_ID
            assert studio.written(track).colours > 20 * bitmaps.SEVERAL

    def test_the_last_cue_is_a_picture_as_big_as_the_canvas_the_others_are_one_line_or_two(
        self, studio: Studio
    ) -> None:
        for track in bitmaps.TRACKS:
            *lines, corners = studio.written(track).pictures
            assert corners.width > 0.9 * bitmaps.FRAME[0]
            assert corners.height > 0.9 * bitmaps.FRAME[1]
            assert all(picture.height < 0.2 * bitmaps.FRAME[1] for picture in lines)

    def test_the_cue_at_the_top_is_in_the_upper_half_and_the_others_in_the_lower_one(
        self, studio: Studio
    ) -> None:
        for track in bitmaps.TRACKS:
            for picture, cue in zip(studio.written(track).pictures, bitmaps.CUES, strict=True):
                middle = picture.y + picture.height / 2
                if cue.where == bitmaps.TOP:
                    assert middle < bitmaps.FRAME[1] / 2
                elif cue.where == bitmaps.BOTTOM:
                    assert middle > bitmaps.FRAME[1] / 2

    def test_the_names_say_what_is_asked_and_the_details_what_was_measured(
        self, studio: Studio
    ) -> None:
        verdicts = bitmaps.judge(studio.readings(), studio.sources())
        assert all(v.name.startswith("movie DVD, DVB: ") for v in verdicts)
        assert verdicts[0].detail == "DVD 6, DVB 6"
        assert "within 24 px" in verdicts[1].name and "px off" in verdicts[1].detail
        assert "Cb and Cr within 30" in verdicts[2].name and "levels off" in verdicts[2].detail
        assert "more than 3 opaque" in verdicts[3].name
        assert "within 0.1 s" in verdicts[4].name and "s off" in verdicts[4].detail
        assert "highest 254" in verdicts[5].detail and "255 entries" in verdicts[5].detail


# --------------------------------------------------------------------------- #
# Every check fails when its thing is wrong, and that one alone
# --------------------------------------------------------------------------- #
class TestEachCheckFailsAlone:
    def test_a_picture_that_is_too_far_fails_the_place_alone(self, studio: Studio) -> None:
        readings = edited(
            studio.readings(), DVD, of=1, picture=lambda p: p._replace(x=p.x + 40, y=p.y - 40)
        )
        assert failed(bitmaps.judge(readings, studio.sources())) == {PLACED}

    def test_a_picture_in_the_wrong_area_of_the_frame_fails_the_place_alone(
        self, studio: Studio
    ) -> None:
        """A 16:9 canvas that was fitted to the 4:3 area, 240 px in on each side."""
        readings = studio.readings()
        for track in bitmaps.TRACKS:
            readings = edited(
                readings,
                track.name,
                of=0,
                picture=lambda p: p._replace(x=p.x + 240, width=p.width - 240),
            )
        assert failed(bitmaps.judge(readings, studio.sources())) == {PLACED}

    def test_a_picture_that_was_not_stretched_at_all_fails_the_place_alone(
        self, studio: Studio
    ) -> None:
        """The bitmap of the DVD where its canvas puts it, at its own size."""
        readings = studio.readings()
        for number, source in enumerate(studio.source(bitmaps.TRACKS[0]).pictures):
            readings = edited(
                readings,
                DVD,
                of=number,
                picture=lambda p, s=source: p._replace(
                    x=s.x, y=s.y, width=s.width, height=s.height
                ),
            )
        assert failed(bitmaps.judge(readings, studio.sources())) == {PLACED}

    @pytest.mark.parametrize("side", ["x", "y", "width", "height"])
    def test_each_edge_of_the_picture_is_judged_and_the_limit_is_about_24_px(
        self, studio: Studio, side: str
    ) -> None:
        for gap, ok in ((22, True), (26, False)):  # the pictures are a px or two off to begin with
            readings = edited(studio.readings(), DVB, of=2, picture=moved(side, gap))
            assert (failed(bitmaps.judge(readings, studio.sources())) == set()) is ok, (side, gap)

    def test_a_missing_picture_fails_the_count_and_what_pairs_the_pictures(
        self, studio: Studio
    ) -> None:
        readings = edited(studio.readings(), DVD)
        readings[DVD] = replace(readings[DVD], pictures=readings[DVD].pictures[:-1])
        found = failed(bitmaps.judge(readings, studio.sources()))
        assert COUNTED in found and PLACED in found and PALETTES not in found

    def test_one_picture_too_many_fails_the_count_and_the_place(self, studio: Studio) -> None:
        readings = studio.readings()
        pictures = readings[DVB].pictures
        readings[DVB] = replace(readings[DVB], pictures=(*pictures, pictures[-1]))
        assert failed(bitmaps.judge(readings, studio.sources())) == {COUNTED, PLACED}

    @pytest.mark.parametrize("channel", [0, 1])
    def test_a_wrong_colour_fails_the_colour_alone_in_either_channel(
        self, studio: Studio, channel: int
    ) -> None:
        readings = edited(studio.readings(), DVB, of=3, picture=tinted(channel, 40))
        assert failed(bitmaps.judge(readings, studio.sources())) == {COLOURED}

    @pytest.mark.parametrize("channel", [0, 1])
    def test_the_colour_may_be_30_levels_off_and_not_31(self, studio: Studio, channel: int) -> None:
        for gap, ok in ((30, True), (31, False), (-30, True), (-31, False)):
            readings = edited(studio.readings(), DVD, of=0, picture=tinted(channel, gap))
            assert (failed(bitmaps.judge(readings, studio.sources())) == set()) is ok, gap

    def test_the_cyan_of_a_cue_that_should_be_yellow_fails_as_well_as_any_wrong_colour(
        self, studio: Studio
    ) -> None:
        cyan = bitmaps.chroma(bitmaps.CYAN)
        readings = edited(studio.readings(), DVD, of=0, picture=lambda p: p._replace(fill=cyan))
        assert failed(bitmaps.judge(readings, studio.sources())) == {COLOURED}

    def test_a_picture_without_letters_fails_the_colour_alone(self, studio: Studio) -> None:
        readings = edited(studio.readings(), DVD, of=4, picture=lambda p: p._replace(fill=None))
        assert failed(bitmaps.judge(readings, studio.sources())) == {COLOURED}

    @pytest.mark.parametrize("which", ["start", "end"])
    def test_a_time_that_is_0_3_s_off_fails_the_time_alone(
        self, studio: Studio, which: str
    ) -> None:
        readings = edited(
            studio.readings(),
            DVD,
            of=2,
            picture=lambda p: p._replace(**{which: getattr(p, which) + 0.3}),
        )
        assert failed(bitmaps.judge(readings, studio.sources())) == {TIMED}

    def test_the_time_may_be_0_09_s_off_and_not_0_11(self, studio: Studio) -> None:
        for gap, ok in ((0.09, True), (0.11, False), (-0.11, False)):
            readings = edited(
                studio.readings(),
                DVB,
                of=1,
                picture=lambda p, g=gap: p._replace(start=p.start + g, end=(p.end or 0) - g),
            )
            assert (failed(bitmaps.judge(readings, studio.sources())) == set()) is ok, gap

    def test_a_picture_that_nothing_clears_fails_the_time_alone(self, studio: Studio) -> None:
        readings = edited(studio.readings(), DVD, of=5, picture=lambda p: p._replace(end=None))
        assert failed(bitmaps.judge(readings, studio.sources())) == {TIMED}

    def test_a_palette_with_the_entry_255_fails_the_palette_alone(self, studio: Studio) -> None:
        for changes in ({"highest": 255}, {"entries": 256}):
            readings = edited(studio.readings(), DVB, **changes)
            assert failed(bitmaps.judge(readings, studio.sources())) == {PALETTES}, changes

    def test_the_palette_may_have_255_entries_and_the_entry_254(self, studio: Studio) -> None:
        readings = edited(studio.readings(), DVD, highest=254, entries=255)
        assert failed(bitmaps.judge(readings, studio.sources())) == set()

    @pytest.mark.parametrize("colours", [0, 1, 3])
    def test_a_track_with_three_colours_or_fewer_fails_the_several_alone(
        self, studio: Studio, colours: int
    ) -> None:
        readings = edited(studio.readings(), DVD, colours=colours)
        assert failed(bitmaps.judge(readings, studio.sources())) == {SEVERAL}

    def test_a_track_with_four_colours_is_several_enough(self, studio: Studio) -> None:
        assert (
            failed(bitmaps.judge(edited(studio.readings(), DVD, colours=4), studio.sources()))
            == set()
        )

    def test_one_track_wrong_in_one_thing_is_named_with_its_number(self, studio: Studio) -> None:
        readings = edited(studio.readings(), DVD, of=1, picture=lambda p: p._replace(x=p.x + 99))
        verdict = bitmaps.judge(readings, studio.sources())[1]
        assert (
            not verdict.ok
            and "DVD up to 99 px off" in verdict.detail
            and "DVB up to " in verdict.detail
        )

    def test_a_source_of_another_number_of_pictures_cannot_be_judged_and_says_so(
        self, studio: Studio
    ) -> None:
        sources = studio.sources()
        sources[DVD] = replace(sources[DVD], pictures=sources[DVD].pictures[:3])
        verdict = bitmaps.judge(studio.readings(), sources)[1]
        assert not verdict.ok and "DVD: 6 pictures against 3 made" in verdict.detail


# --------------------------------------------------------------------------- #
# A disc made without the two tracks
# --------------------------------------------------------------------------- #
def text_path(studio: Studio, track: bitmaps.Track, fonts: Path) -> bitmaps.Reading:
    """What a disc that has the cues of ``track`` as text tracks of its own holds instead: the
    same words drawn by the text path of the writer, white on the 1080 frame."""
    displays = []
    for number, cue in enumerate(bitmaps.CUES, 1):
        text = studio.tool.cue_text(track, number, cue)
        shot = screens(parse_srt(f"1\n00:00:00,000 --> 00:00:04,000\n{text}\n").cues)[0]
        image = raster.render_screen(shot.blocks, SubtitleStyle(), fonts)
        assert image is not None
        displays.append(Display(cue.start, cue.end, image))
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "text.sup"
        write_pgs(out, displays, size=bitmaps.FRAME)
        return bitmaps.read(kit.decode(out.read_bytes()))


class TestADiscMadeWithoutTheTracks:
    def test_a_movie_without_the_two_tracks_fails_what_asks_for_pictures(
        self, studio: Studio
    ) -> None:
        readings = {DVD: empty(), DVB: empty()}
        found = failed(bitmaps.judge(readings, studio.sources()))
        assert found == {COUNTED, PLACED, COLOURED, SEVERAL, TIMED}

    def test_a_movie_whose_tracks_are_text_in_their_place_fails_the_colours_and_the_places(
        self, studio: Studio, bundled_fonts: Path
    ) -> None:
        """The same words as white text tracks: six pictures each, at the right times, and not what
        the tracks should be."""
        readings = {track.name: text_path(studio, track, bundled_fonts) for track in bitmaps.TRACKS}
        found = failed(bitmaps.judge(readings, studio.sources()))
        assert {COLOURED, PLACED} <= found
        assert COUNTED not in found and TIMED not in found  # which a judge of the count cannot see

    def test_the_pictures_that_the_writer_makes_are_not_taken_for_those_of_the_other_track(
        self, studio: Studio
    ) -> None:
        swapped = {DVD: studio.written(bitmaps.TRACKS[1]), DVB: studio.written(bitmaps.TRACKS[0])}
        found = failed(bitmaps.judge(swapped, studio.sources()))
        assert found == {PLACED}  # the DVD track's pictures are narrower than the DVB track's
