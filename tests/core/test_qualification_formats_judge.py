"""The judge of the subtitle files of the qualification disc (``--subtitle-formats``) on the
pictures that the writer makes: they pass every check with the options, each check fails for the
one defect it is about and holds its limit on both sides, and a disc made without the options fails
the checks of the colors, the places, the offset and the flag and passes the others.

The pictures are made without ffmpeg (``qualification_formats_support.Studio``: every track read as
the compilation reads it, drawn by the renderer without Qt on the bundled fonts, written, read back
by ``bdmvkit.pgs.decode`` and by the flag reader of the judge). What a real clip gives is in
``tests/integration/test_qualification_formats.py``. Nothing here says what a player does.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler.core import qualification_formats as formats

from ..integration.qualification_tools_support import loaded_tool
from .qualification_formats_support import Studio, project_of, sources_in, without_options

kit = pytest.importorskip("bdmvkit.pgs")

Readings = dict[str, formats.Reading]
#: The checks of the judge, in its order.
COUNTED, COLOURS, PLACES, TOGETHER, SEVERAL, PALETTES, WEB, TIMED, DELAYED, FORCED = range(10)
HEADS = (
    "movie ASS, VTT, OFFSET, FORCED: 6 pictures each, one object for each cue",
    "movie ASS: the colors of the file",
    "movie ASS: each picture where the file puts it",
    "movie ASS: a cue at the top and a cue at the bottom shown together",
    "movie ASS: palettes of several colors",
    "movie ASS, VTT, OFFSET, FORCED: palettes of at most 255 entries",
    "movie VTT: white letters at the bottom centre",
    "movie ASS, VTT, FORCED: each picture shown at its cue's start",
    "movie OFFSET: each picture at the time its cue says",
    "movie FORCED: the flag of a forced subtitle on every object of track 7",
)


@pytest.fixture(scope="module")
def studio_tool() -> Iterator[ModuleType]:
    yield from loaded_tool("qualification_formats.py")


@pytest.fixture(scope="module")
def made(
    studio_tool: ModuleType, tmp_path_factory: pytest.TempPathFactory, bundled_fonts: Path
) -> tuple[Readings, Readings]:
    """What a disc holds of its seven tracks, made with the options and without them."""
    folder = tmp_path_factory.mktemp("formats-judge")
    studio = Studio(folder, bundled_fonts)
    sources = sources_in(folder, studio_tool)
    return (
        studio.readings(project_of(sources)),
        studio.readings(without_options(project_of(sources))),
    )


@pytest.fixture
def good(made: tuple[Readings, Readings]) -> Readings:
    return dict(made[0])


@pytest.fixture
def plain(made: tuple[Readings, Readings]) -> Readings:
    return dict(made[1])


def failed(readings: Readings) -> list[int]:
    """The positions (in the judge's order) of the checks that the readings fail."""
    return [k for k, verdict in enumerate(formats.judge(readings)) if not verdict.ok]


def with_picture(readings: Readings, name: str, number: int, **changes: object) -> Readings:
    """``readings`` with the picture ``number`` (from 0) of the track ``name`` changed."""
    found = readings[name]
    pictures = list(found.pictures)
    pictures[number] = pictures[number]._replace(**changes)
    return {**readings, name: replace(found, pictures=tuple(pictures))}


def with_reading(readings: Readings, name: str, **changes: object) -> Readings:
    return {**readings, name: replace(readings[name], **changes)}


def moved(readings: Readings, name: str, number: int, dx: float = 0, dy: float = 0) -> Readings:
    picture = readings[name].pictures[number]
    return with_picture(readings, name, number, x=picture.x + dx, y=picture.y + dy)


# --------------------------------------------------------------------------- #
# The disc made with the options
# --------------------------------------------------------------------------- #
class TestTheDiscWithTheOptions:
    def test_every_check_passes_on_what_the_writer_makes(self, good: Readings) -> None:
        verdicts = formats.judge(good)
        assert [(v.name, v.detail) for v in verdicts if not v.ok] == []
        assert len(verdicts) == len(HEADS)
        for verdict, head in zip(verdicts, HEADS, strict=True):
            assert verdict.name.startswith(head), verdict.name

    def test_the_seven_tracks_are_the_ones_it_reads(self, good: Readings) -> None:
        assert list(good) == ["FR", "EN", "DE", "ASS", "VTT", "OFFSET", "FORCED"]
        assert [len(good[t.name].pictures) for t in formats.TRACKS] == [6, 6, 6, 6]

    def test_what_it_measured_on_the_writer_sits_well_inside_what_it_asks(
        self, good: Readings
    ) -> None:
        ass = good["ASS"].pictures
        scale = formats.FRAME[0] / formats.SCRIPT[0]
        side = formats.SIDE_TOLERANCE
        assert abs(ass[1].x - formats.LEFT_MARGIN * scale) <= side / 3
        assert abs(ass[2].x + ass[2].width - (1920 - formats.RIGHT_MARGIN * scale)) <= side / 3
        assert abs(ass[3].x + ass[3].width / 2 - formats.POINT_AT[0] * scale) <= side / 3
        assert abs(ass[3].y + ass[3].height / 2 - formats.POINT_AT[1] * scale) <= 10
        for picture in (ass[1], ass[2]):
            assert abs(picture.y - formats.TOP_MARGIN * scale) <= 10
        assert all(abs(p.x + p.width / 2 - 960) <= 10 for p in (ass[0], ass[4], ass[5]))
        assert all(1080 - p.y - p.height - formats.DISC_MARGIN in range(-4, 4) for p in (ass[0],))
        for name in ("ASS", "VTT", "FORCED"):  # on time to the tick
            for picture, cue in zip(good[name].pictures, formats.CUES, strict=True):
                assert abs(picture.start - cue.start) < 0.001 and picture.end is not None
                assert abs(picture.end - cue.end) < 0.001
        for picture, cue in zip(good["OFFSET"].pictures, formats.CUES, strict=True):
            assert abs(picture.start - cue.start) < 0.001  # delayed by 1.5 s from the file
        assert (
            good["ASS"].colours > 100 and good["VTT"].colours == 1
        )  # hues: grey for a white track
        assert (good["ASS"].highest, good["ASS"].entries) == (254, 255)
        assert (good["VTT"].highest, good["VTT"].entries) == (240, 241)  # the text path's palette
        assert (good["FORCED"].objects, good["FORCED"].flagged) == (6, 6)
        assert [good[n].flagged for n in ("FR", "EN", "DE", "ASS", "VTT", "OFFSET")] == [0] * 6

    def test_the_colors_of_the_ass_track_are_each_in_its_picture(self, good: Readings) -> None:
        verdict = formats.judge(good)[COLOURS]
        assert verdict.ok and verdict.detail.count("/") == 2  # two colors in no. 1 and in no. 5
        counts = [
            [int(n) for n in part.split(": ")[1].split("/")] for part in verdict.detail.split("; ")
        ]
        assert [len(c) for c in counts] == [2, 1, 1, 1, 2, 1]
        assert all(n >= formats.MIN_PIXELS * 3 for c in counts for n in c)  # far above the limit


# --------------------------------------------------------------------------- #
# A disc made without them
# --------------------------------------------------------------------------- #
class TestTheDiscWithoutTheOptions:
    def test_it_fails_the_colors_the_places_the_offset_and_the_flag_and_nothing_else(
        self, plain: Readings
    ) -> None:
        assert failed(plain) == [COLOURS, PLACES, SEVERAL, DELAYED, FORCED]

    def test_it_still_has_the_pictures_the_times_and_the_palettes(self, plain: Readings) -> None:
        verdicts = formats.judge(plain)
        for check in (COUNTED, TOGETHER, PALETTES, WEB, TIMED):
            assert verdicts[check].ok, verdicts[check].name
        assert plain["ASS"].colours == 1 and plain["FORCED"].flagged == 0
        shown = [p.start for p in plain["OFFSET"].pictures]
        assert shown == pytest.approx([c.start - formats.EARLY_S for c in formats.CUES], abs=0.001)

    def test_the_places_fail_for_the_cues_that_the_file_moves_and_only_those(
        self, plain: Readings
    ) -> None:
        pairs = zip(plain["ASS"].pictures, formats.CUES, strict=True)
        gaps = [formats._gap(p, cue.where) for p, cue in pairs]
        assert [gap == 0 for gap in gaps] == [True, False, False, False, True, True]

    def test_each_option_alone_is_what_a_check_depends_on(
        self, made: tuple[Readings, Readings]
    ) -> None:
        good, plain = made
        assert failed({**good, "ASS": plain["ASS"]}) == [COLOURS, PLACES, SEVERAL]
        assert failed({**good, "OFFSET": plain["OFFSET"]}) == [DELAYED]
        assert failed({**good, "FORCED": plain["FORCED"]}) == [FORCED]
        assert failed({**good, "VTT": plain["VTT"]}) == []  # nothing is asked of it that it lacks


class TestNothingAtAll:
    def test_empty_readings_fail_every_check(self) -> None:
        assert failed({}) == list(range(len(HEADS)))

    def test_a_track_that_is_missing_fails_the_checks_that_ask_for_it_and_no_others(
        self, good: Readings
    ) -> None:
        for name, expected in (
            ("ASS", [COUNTED, COLOURS, PLACES, TOGETHER, SEVERAL, PALETTES, TIMED]),
            ("VTT", [COUNTED, PALETTES, WEB, TIMED]),
            ("OFFSET", [COUNTED, PALETTES, DELAYED]),
            ("FORCED", [COUNTED, PALETTES, TIMED, FORCED]),
        ):
            assert failed({k: v for k, v in good.items() if k != name}) == expected, name

    def test_the_usual_tracks_may_be_missing(self, good: Readings) -> None:
        assert failed({k: good[k] for k in ("ASS", "VTT", "OFFSET", "FORCED")}) == []


# --------------------------------------------------------------------------- #
# Each check fails for its own defect, with its limit on both sides
# --------------------------------------------------------------------------- #
def red_and_green(good: Readings, cb: int = 0, pixels: int = 5000) -> Readings:
    """The first picture of the ASS track with a red (moved ``cb`` levels) and a green."""
    red, green = formats.chroma(formats.RED), formats.chroma(formats.GREEN)
    colours = ((red[0] + cb, red[1], pixels), (green[0], green[1], 5000))
    return with_picture(good, "ASS", 0, colours=colours)


class TestTheColors:
    @pytest.mark.parametrize(
        ("off", "ok"), [(0, True), (30, True), (31, False), (-30, True), (-31, False)]
    )
    def test_a_color_is_within_thirty_levels_of_cb(
        self, good: Readings, off: int, ok: bool
    ) -> None:
        assert (failed(red_and_green(good, off)) == []) is ok

    @pytest.mark.parametrize(("off", "ok"), [(30, True), (31, False)])
    def test_and_of_cr(self, good: Readings, off: int, ok: bool) -> None:
        red, green = formats.chroma(formats.RED), formats.chroma(formats.GREEN)
        colours = ((red[0], red[1] - off, 5000), (green[0], green[1], 5000))
        assert (failed(with_picture(good, "ASS", 0, colours=colours)) == []) is ok

    @pytest.mark.parametrize(("pixels", "ok"), [(300, True), (299, False)])
    def test_a_color_needs_three_hundred_pixels(
        self, good: Readings, pixels: int, ok: bool
    ) -> None:
        assert (failed(red_and_green(good, 0, pixels)) == []) is ok

    def test_pixels_of_close_colors_add_up_and_far_ones_do_not_count(self, good: Readings) -> None:
        red = formats.chroma(formats.RED)
        near = ((red[0] + 5, red[1], 200), (red[0] - 5, red[1], 200))
        green = formats.chroma(formats.GREEN)
        shown = with_picture(good, "ASS", 0, colours=(*near, (green[0], green[1], 5000)))
        assert failed(shown) == []  # 200 + 200 ≥ 300
        far = ((red[0], red[1], 200), (255, 0, 100000), (green[0], green[1], 5000))
        assert failed(with_picture(good, "ASS", 0, colours=far)) == [COLOURS]

    def test_one_color_missing_from_a_cue_fails_that_check_alone(self, good: Readings) -> None:
        red = formats.chroma(formats.RED)
        assert failed(with_picture(good, "ASS", 0, colours=((red[0], red[1], 9000),))) == [COLOURS]
        grey = ((128, 128, 9000),)  # white letters where a cue is yellow
        assert failed(with_picture(good, "ASS", 1, colours=grey)) == [COLOURS]
        assert failed(with_picture(good, "ASS", 5, colours=())) == [COLOURS]

    def test_a_track_of_a_few_hues_only_is_not_several_colors(self, good: Readings) -> None:
        assert failed(with_reading(good, "ASS", colours=4)) == []
        assert failed(with_reading(good, "ASS", colours=3)) == [SEVERAL]


def placed(readings: Readings, name: str, number: int, **anchors: float) -> Readings:
    """The picture ``number`` of ``name`` moved so that the anchored edges are where ``anchors``
    says (``left``, ``right``, ``top``, ``bottom``, ``cx``, ``cy``), its size kept."""
    picture = readings[name].pictures[number]
    x, y = picture.x, picture.y
    if "left" in anchors:
        x = anchors["left"]
    if "right" in anchors:
        x = anchors["right"] - picture.width
    if "cx" in anchors:
        x = anchors["cx"] - picture.width / 2
    if "top" in anchors:
        y = anchors["top"]
    if "bottom" in anchors:
        y = anchors["bottom"] - picture.height
    if "cy" in anchors:
        y = anchors["cy"] - picture.height / 2
    return with_picture(readings, name, number, x=x, y=y)


LEFT_AT, TOP_AT = 3 * formats.LEFT_MARGIN, 3 * formats.TOP_MARGIN  # 360 and 180
RIGHT_AT = 1920 - 3 * formats.RIGHT_MARGIN  # 1560
POINT_X, POINT_Y = (3 * v for v in formats.POINT_AT)  # 1320 and 360
BOTTOM_AT = 1080 - formats.DISC_MARGIN  # 1008


class TestThePlaces:
    @pytest.mark.parametrize(
        ("cue", "anchor", "at", "dx", "ok"),
        [(1, "left", LEFT_AT, 24, True), (1, "left", LEFT_AT, 25, False),
         (1, "left", LEFT_AT, -24, True), (1, "left", LEFT_AT, -25, False),
         (2, "right", RIGHT_AT, 24, True), (2, "right", RIGHT_AT, 25, False),
         (2, "right", RIGHT_AT, -24, True), (2, "right", RIGHT_AT, -25, False),
         (3, "cx", POINT_X, 24, True), (3, "cx", POINT_X, 25, False),
         (3, "cx", POINT_X, -24, True), (3, "cx", POINT_X, -25, False),
         (0, "cx", 960, 48, True), (0, "cx", 960, 49, False),
         (4, "cx", 960, 48, True), (4, "cx", 960, 49, False),
         (5, "cx", 960, -48, True), (5, "cx", 960, -49, False)],
    )  # fmt: skip
    def test_sideways_it_is_24_pixels_from_the_anchored_edge_and_48_from_the_centre(
        self, good: Readings, cue: int, anchor: str, at: int, dx: int, ok: bool
    ) -> None:
        shown = placed(good, "ASS", cue, **{anchor: at + dx})
        assert (failed(shown) == []) is ok and (ok or failed(shown) == [PLACES])

    @pytest.mark.parametrize(
        ("cue", "anchor", "at", "dy", "ok"),
        [(1, "top", TOP_AT, -12, True), (1, "top", TOP_AT, -13, False),
         (1, "top", TOP_AT, 44, True), (1, "top", TOP_AT, 45, False),
         (2, "top", TOP_AT, -12, True), (2, "top", TOP_AT, -13, False),
         (2, "top", TOP_AT, 44, True), (2, "top", TOP_AT, 45, False),
         (3, "cy", POINT_Y, 56, True), (3, "cy", POINT_Y, 57, False),
         (3, "cy", POINT_Y, -56, True), (3, "cy", POINT_Y, -57, False),
         (0, "bottom", BOTTOM_AT, 12, True), (0, "bottom", BOTTOM_AT, 13, False),
         (0, "bottom", BOTTOM_AT, -44, True), (0, "bottom", BOTTOM_AT, -45, False),
         (5, "bottom", BOTTOM_AT, 12, True), (5, "bottom", BOTTOM_AT, 13, False),
         (5, "bottom", BOTTOM_AT, -44, True), (5, "bottom", BOTTOM_AT, -45, False)],
    )  # fmt: skip
    def test_vertically_it_is_inside_its_window_of_the_line_that_the_margin_gives(
        self, good: Readings, cue: int, anchor: str, at: int, dy: int, ok: bool
    ) -> None:
        shown = placed(good, "ASS", cue, **{anchor: at + dy})
        assert (failed(shown) == []) is ok and (ok or failed(shown) == [PLACES])

    @pytest.mark.parametrize(
        ("top", "bottom", "ok"),
        [(72 - 12, 1008, True), (72 - 13, 1008, False), (72 + 44, 1008, True),
         (72 + 45, 1008, False), (72, 1008 + 12, True), (72, 1008 + 13, False),
         (72, 1008 - 44, True), (72, 1008 - 45, False)],
    )  # fmt: skip
    def test_the_picture_that_covers_both_is_judged_at_both_ends(
        self, good: Readings, top: int, bottom: int, ok: bool
    ) -> None:
        picture = good["ASS"].pictures[4]
        shown = with_picture(good, "ASS", 4, y=top, height=bottom - top)
        assert (failed(shown) == []) is ok, picture
        assert ok or PLACES in failed(shown)

    def test_a_picture_where_the_disc_would_put_it_is_not_where_the_file_puts_it(
        self, good: Readings
    ) -> None:
        """What a disc that keeps no style would give: the margins and the middle of the disc."""
        assert failed(placed(good, "ASS", 1, left=96, top=72)) == [PLACES]
        assert failed(placed(good, "ASS", 2, right=1824, top=72)) == [PLACES]
        assert failed(placed(good, "ASS", 3, cx=960, cy=540)) == [PLACES]

    def test_the_top_and_the_bottom_cues_shown_together_are_one_picture_covering_both(
        self, good: Readings
    ) -> None:
        assert failed(with_picture(good, "ASS", 4, objects=2)) == [COUNTED, TOGETHER]
        low = with_picture(good, "ASS", 4, y=900, height=100)  # only the bottom one is there
        assert failed(low) == [PLACES, TOGETHER]
        high = with_picture(good, "ASS", 4, y=80, height=300)  # only the top one is there
        assert failed(high) == [PLACES, TOGETHER]
        half = 540
        crossing = with_picture(good, "ASS", 4, y=half - 1, height=1000)
        assert formats.judge(crossing)[TOGETHER].ok  # it needs to cross the middle of the frame
        below = with_picture(good, "ASS", 4, y=half, height=300)
        assert not formats.judge(below)[TOGETHER].ok

    def test_a_track_with_a_picture_too_many_or_too_few_fails_the_count(
        self, good: Readings
    ) -> None:
        for name in ("ASS", "VTT", "OFFSET", "FORCED"):
            fewer = with_reading(good, name, pictures=good[name].pictures[:-1])
            assert COUNTED in failed(fewer), name
            more = with_reading(good, name, pictures=(*good[name].pictures, good[name].pictures[0]))
            assert COUNTED in failed(more), name
        multi = with_picture(good, "VTT", 2, objects=2)
        assert failed(multi) == [COUNTED]

    @pytest.mark.parametrize(
        ("anchor", "at", "off", "ok"),
        [("cx", 960, 48, True), ("cx", 960, 49, False), ("cx", 960, -48, True),
         ("cx", 960, -49, False), ("bottom", BOTTOM_AT, 12, True),
         ("bottom", BOTTOM_AT, 13, False), ("bottom", BOTTOM_AT, -44, True),
         ("bottom", BOTTOM_AT, -45, False)],
    )  # fmt: skip
    def test_the_vtt_track_is_at_the_bottom_centre_within_the_same_windows(
        self, good: Readings, anchor: str, at: int, off: int, ok: bool
    ) -> None:
        shown = placed(good, "VTT", 0, **{anchor: at + off})
        assert (failed(shown) == []) is ok and (ok or failed(shown) == [WEB])

    def test_a_vtt_picture_at_the_top_as_the_settings_of_its_file_said_fails(
        self, good: Readings
    ) -> None:
        assert failed(placed(good, "VTT", 0, top=72)) == [WEB]

    @pytest.mark.parametrize(("pixels", "ok"), [(299, True), (300, False)])
    def test_the_vtt_letters_have_no_color_of_their_own(
        self, good: Readings, pixels: int, ok: bool
    ) -> None:
        letters = ((128, 128, 5000), (16, 146, pixels))  # white, and a little yellow
        shown = with_picture(good, "VTT", 2, colours=letters)
        assert (failed(shown) == []) is ok and (ok or failed(shown) == [WEB])

    def test_the_vtt_letters_are_white(self, good: Readings) -> None:
        assert failed(with_picture(good, "VTT", 2, colours=((128, 128, 300),))) == []
        assert failed(with_picture(good, "VTT", 2, colours=((128, 128, 299),))) == [WEB]
        assert failed(with_picture(good, "VTT", 2, colours=())) == [WEB]


class TestTheTimes:
    @pytest.mark.parametrize("name", ["ASS", "VTT", "FORCED"])
    @pytest.mark.parametrize(
        ("late", "ok"), [(0.099, True), (0.101, False), (-0.099, True), (-0.101, False)]
    )
    def test_a_start_is_within_a_tenth_of_a_second(
        self, good: Readings, name: str, late: float, ok: bool
    ) -> None:
        picture = good[name].pictures[2]
        shown = with_picture(good, name, 2, start=picture.start + late)
        assert (failed(shown) == []) is ok and (ok or failed(shown) == [TIMED])

    @pytest.mark.parametrize(
        ("late", "ok"), [(0.099, True), (0.101, False), (-0.099, True), (-0.101, False)]
    )
    def test_and_so_is_an_end(self, good: Readings, late: float, ok: bool) -> None:
        picture = good["ASS"].pictures[2]
        assert picture.end is not None
        shown = with_picture(good, "ASS", 2, end=picture.end + late)
        assert (failed(shown) == []) is ok and (ok or failed(shown) == [TIMED])

    def test_a_picture_that_is_never_cleared_fails_the_time(self, good: Readings) -> None:
        assert failed(with_picture(good, "VTT", 5, end=None)) == [TIMED]

    @pytest.mark.parametrize(
        ("late", "ok"), [(0.099, True), (0.101, False), (-0.099, True), (-0.101, False)]
    )
    def test_the_delayed_track_is_shown_within_a_tenth_of_the_time_its_cue_says(
        self, good: Readings, late: float, ok: bool
    ) -> None:
        picture = good["OFFSET"].pictures[3]
        shown = with_picture(good, "OFFSET", 3, start=picture.start + late)
        assert (failed(shown) == []) is ok and (ok or failed(shown) == [DELAYED])

    def test_a_delayed_track_shown_at_its_file_time_fails_the_offset_alone(
        self, good: Readings
    ) -> None:
        early = with_reading(
            good,
            "OFFSET",
            pictures=tuple(
                p._replace(start=p.start - 1.5, end=(p.end or 0) - 1.5)
                for p in good["OFFSET"].pictures
            ),
        )
        assert failed(early) == [DELAYED]
        verdict = formats.judge(early)[DELAYED]
        assert verdict.detail == "up to 1.500 s from the due time"

    @pytest.mark.parametrize(
        ("late", "ok"), [(0.099, True), (0.101, False), (-0.099, True), (-0.101, False)]
    )
    def test_and_so_is_its_end(self, good: Readings, late: float, ok: bool) -> None:
        picture = good["OFFSET"].pictures[3]
        assert picture.end is not None
        shown = with_picture(good, "OFFSET", 3, end=picture.end + late)
        assert (failed(shown) == []) is ok and (ok or failed(shown) == [DELAYED])

    def test_a_delayed_picture_that_is_never_cleared_fails_the_offset(self, good: Readings) -> None:
        assert failed(with_picture(good, "OFFSET", 3, end=None)) == [DELAYED]


class TestThePalettesAndTheFlag:
    @pytest.mark.parametrize(
        ("changes", "ok"),
        [({"highest": 254}, True), ({"highest": 255}, False), ({"entries": 255}, True),
         ({"entries": 256}, False)],
    )  # fmt: skip
    @pytest.mark.parametrize("name", ["ASS", "VTT", "OFFSET", "FORCED"])
    def test_a_palette_has_at_most_255_entries_and_leaves_the_entry_255_alone(
        self, good: Readings, name: str, changes: dict[str, int], ok: bool
    ) -> None:
        assert (failed(with_reading(good, name, **changes)) == []) is ok

    def test_one_object_without_the_flag_on_the_forced_track_fails_the_flag_alone(
        self, good: Readings
    ) -> None:
        assert failed(with_reading(good, "FORCED", flagged=5)) == [FORCED]
        assert failed(with_reading(good, "FORCED", flagged=0)) == [FORCED]
        assert failed(with_reading(good, "FORCED", flagged=6, objects=6)) == []

    def test_a_flag_on_any_other_track_fails_it_too(self, good: Readings) -> None:
        for name in ("FR", "EN", "DE", "ASS", "VTT", "OFFSET"):
            assert failed(with_reading(good, name, flagged=1)) == [FORCED], name
            assert (
                formats.judge(with_reading(good, name, flagged=1))[FORCED].detail.count(name) == 1
            )

    def test_a_forced_track_with_no_object_has_nothing_to_judge_and_fails(
        self, good: Readings
    ) -> None:
        assert failed(with_reading(good, "FORCED", flagged=0, objects=0)) == [FORCED]
