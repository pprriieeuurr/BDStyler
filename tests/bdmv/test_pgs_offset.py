"""The time offset of a PGS track that is copied from the video (``bdmv/pgs_offset.py`` and the
``offset_ms`` of ``rewrite_pgs``): every screen is shown later or earlier, nothing else changes.

``bdmvkit.pgs.decode`` and ffmpeg's decoder read what is written, and ``write_pgs`` made the
streams: the judges share no code with the offset.
"""

from __future__ import annotations

import hashlib
import re
import struct
import subprocess
from itertools import pairwise
from pathlib import Path

import pytest

from bdstyler.bdmv import pgs
from bdstyler.bdmv.pgs import Display, PgsError, first_time, rewrite_pgs, rle, write_pgs
from bdstyler.bdmv.pgs_offset import (
    TICKS_PER_MS,
    Segment,
    _composed,
    cut_before,
    has_objects,
    is_opening,
    lost_note,
    shift_sets,
    shifted_suffix,
)

from .test_pgs import (
    END,
    ODS,
    PCS,
    PDS,
    WDS,
    as_matroska_keeps_it,
    block,
    stamped,
)

kit = pytest.importorskip("bdmvkit.pgs")

SIZE = (1920, 1080)
EPOCH, ACQUISITION, NORMAL = 0x80, 0x40, 0x00
DISPLAYS = (
    Display(1.0, 2.0, block(400, 60)),
    Display(2.5, 2.9, block(1691, 188, x=114, y=850)),
    Display(6.0, 7.5, block(300, 40, x=300, y=700)),
)
#: sha256 of the stream that ``write_pgs`` made of DISPLAYS before the offset existed, and of the
#: same stream written again by ``rewrite_pgs`` (the two are the same bytes).
UNSHIFTED = "4f42434f2c738ca18bb42ad85569f3580416aa26ce1fb0c9254cdaefa14bc6fe"


def sets_of(data: bytes) -> list[list[Segment]]:
    return pgs._read(data)


def raw(pts: int, kind: int, payload: bytes) -> bytes:
    return b"PG" + struct.pack(">IIBH", pts, pts, kind, len(payload)) + payload


def picture_data(color: int) -> bytes:
    """The data of an object of 8 by 8 pixels of one color."""
    coded = rle(bytes([color]) * 64, 8, 8)
    return (len(coded) + 4).to_bytes(3, "big") + struct.pack(">HH", 8, 8) + coded


def display_set(
    seconds: float, state: int = EPOCH, *, picture: bool = True, color: int = 1
) -> bytes:
    """A display set at ``seconds``, as ffmpeg extracts it (every segment at the same time)."""
    pts = round(seconds * 90_000)
    data = picture_data(color)
    entries = bytes([0, 0]) + bytes([1, 235, 128, 128, 255])
    out = raw(pts, PCS, pgs._composition(SIZE, 1, state, (100, 900) if picture else None))
    out += raw(pts, WDS, pgs._window(100, 900, 8, 8))
    if picture:
        out += raw(pts, PDS, entries)
        out += raw(pts, ODS, struct.pack(">HBB", 0, 0, 0xC0) + data)
    return out + raw(pts, END, b"")


def palette_update(seconds: float, *, listed: bool = True) -> bytes:
    """A display set that only changes the palette (a fade), its object listed or not."""
    pts = round(seconds * 90_000)
    composition = bytearray(pgs._composition(SIZE, 1, NORMAL, (100, 900) if listed else None))
    composition[8] = 0x80  # palette_update_flag
    entries = bytes([0, 0]) + bytes([1, 235, 128, 128, 128])
    return raw(pts, PCS, bytes(composition)) + raw(pts, PDS, entries) + raw(pts, END, b"")


def recomposition(seconds: float) -> bytes:
    """A display set that composes the object again, without defining it: an earlier set did."""
    pts = round(seconds * 90_000)
    out = raw(pts, PCS, pgs._composition(SIZE, 2, NORMAL, (100, 900)))
    return out + raw(pts, WDS, pgs._window(100, 900, 8, 8)) + raw(pts, END, b"")


def preload(seconds: float) -> bytes:
    """An epoch start that defines the object and composes nothing yet: a later set does."""
    pts = round(seconds * 90_000)
    whole = display_set(seconds)
    composed = raw(pts, PCS, pgs._composition(SIZE, 1, EPOCH, (100, 900)))
    assert whole.startswith(composed)
    return raw(pts, PCS, pgs._composition(SIZE, 1, EPOCH, None)) + whole[len(composed) :]


def switch(seconds: float, ident: int) -> bytes:
    """A display set that shows another object, which an earlier set defined."""
    pts = round(seconds * 90_000)
    composition = bytearray(pgs._composition(SIZE, 2, NORMAL, (100, 900)))
    composition[11:13] = ident.to_bytes(2, "big")  # its identifier
    return raw(pts, PCS, bytes(composition)) + raw(pts, END, b"")


def two_objects(seconds: float) -> bytes:
    """An epoch start that shows object 0 and defines object 1, of another picture."""
    pts = round(seconds * 90_000)
    end = raw(pts, END, b"")
    other = raw(pts, ODS, struct.pack(">HBB", 1, 0, 0xC0) + picture_data(2))
    return display_set(seconds).removesuffix(end) + other + end


def stream(*sets: bytes) -> bytes:
    return b"".join(sets)


def shown(path: Path) -> list[tuple[float, int]]:
    """(time in s, number of objects) of each composition of the stream, read by bdmvkit."""
    return [(pts / 90_000, len(pictures)) for pts, pictures, _ in kit.decode(path.read_bytes())]


def written_by(tmp_path: Path, data: bytes, **options: object) -> tuple[Path, pgs.PgsStats]:
    source, out = tmp_path / "source.sup", tmp_path / "shifted.sup"
    source.write_bytes(data)
    stats = rewrite_pgs(source, out, **options)  # type: ignore[arg-type]
    return out, stats


class TestTheCodesAreThoseOfTheStream:
    """``pgs_offset`` does not import ``pgs``: what it reads is pinned here."""

    def test_the_segment_types_and_the_states(self) -> None:
        from bdstyler.bdmv import pgs_offset

        assert (pgs_offset._PCS, pgs_offset._ODS) == (pgs._PCS, pgs._ODS)
        assert (pgs_offset._NORMAL, pgs_offset._EPOCH_START) == (pgs._NORMAL, pgs._EPOCH_START)
        assert pgs_offset._EPOCH_START == 0x80
        assert pgs_offset._FIRST == pgs._FIRST

    def test_the_places_of_the_state_and_of_the_number_of_objects_in_a_composition(self) -> None:
        from bdstyler.bdmv import pgs_offset

        for state in (0x80, 0x40, 0x00):
            one = pgs._composition(SIZE, 3, state, (10, 20))
            none = pgs._composition(SIZE, 3, state, None)
            assert one[pgs_offset._STATE] == none[pgs_offset._STATE] == state
            assert one[pgs_offset._PALETTE_ONLY] == none[pgs_offset._PALETTE_ONLY] == 0
            assert (one[pgs_offset._OBJECTS], none[pgs_offset._OBJECTS]) == (1, 0)

    def test_there_are_90_ticks_in_a_millisecond(self) -> None:
        assert TICKS_PER_MS == 90
        assert pgs.ticks(0.001) == TICKS_PER_MS


class TestShiftSets:
    def sets(self, *times: float, states: tuple[int, ...] = ()) -> list[list[Segment]]:
        found = states or (EPOCH,) * len(times)
        return sets_of(stream(*(display_set(t, s) for t, s in zip(times, found, strict=True))))

    def test_a_shift_of_zero_gives_the_sets_as_they_are_and_counts_nothing(self) -> None:
        sets = self.sets(1, 2, 3)
        result, lost = shift_sets(sets, 0, end_ticks=90_000)
        assert result == sets
        assert lost == 0

    def test_every_segment_moves_by_exactly_the_ticks(self) -> None:
        sets = self.sets(1, 2)
        result, _ = shift_sets(sets, 1500 * TICKS_PER_MS)
        for before, after in zip(sets, result, strict=True):
            assert [(k, pts + 135_000, payload) for k, pts, payload in before] == after

    def test_the_sets_given_are_not_changed(self) -> None:
        sets = self.sets(1, 2)
        copy = [list(each) for each in sets]
        shift_sets(sets, -90_000)
        assert sets == copy

    def test_a_set_that_falls_before_zero_is_dropped_and_counted_once(self) -> None:
        result, lost = shift_sets(self.sets(0.5, 3.0), -1000 * TICKS_PER_MS)
        assert [each[0][1] for each in result] == [round(2.0 * 90_000)]
        assert lost == 1

    def test_a_set_that_falls_at_zero_exactly_is_kept(self) -> None:
        result, lost = shift_sets(self.sets(1.0, 3.0), -1000 * TICKS_PER_MS)
        assert [each[0][1] for each in result] == [0, 180_000]
        assert lost == 0

    def test_the_clearing_of_a_dropped_screen_is_dropped_with_it_and_is_no_screen(self) -> None:
        sets = self.sets(0.5, 1.5, 3.0, 4.0, states=(EPOCH, NORMAL, EPOCH, NORMAL))
        sets[1] = sets_of(display_set(1.5, NORMAL, picture=False))[0]
        sets[3] = sets_of(display_set(4.0, NORMAL, picture=False))[0]
        result, lost = shift_sets(sets, -1000 * TICKS_PER_MS)
        assert [each[0][1] / 90_000 for each in result] == [2.0, 3.0]  # the screen, its clearing
        assert lost == 1  # the screen that went; its clearing carried no object

    def test_the_updates_of_a_dropped_epoch_go_until_a_set_to_start_from(self) -> None:
        sets = [
            sets_of(display_set(0.5, EPOCH))[0],
            sets_of(display_set(1.5, NORMAL, color=2))[0],  # an update of the objects: an orphan
            sets_of(display_set(2.0, NORMAL, color=3))[0],
            sets_of(display_set(2.5, ACQUISITION, color=3))[0],  # a decoder may start here
            sets_of(display_set(3.0, NORMAL, color=4))[0],
        ]
        result, lost = shift_sets(sets, -1000 * TICKS_PER_MS)
        assert [each[0][1] / 90_000 for each in result] == [1.5, 2.0]
        assert lost == 2  # the screens of 0.5 and 1.5 s: the point shows that of 2 s

    def test_a_new_epoch_ends_the_dropping(self) -> None:
        sets = [
            sets_of(display_set(0.5, EPOCH))[0],
            sets_of(display_set(1.2, NORMAL, color=2))[0],
            sets_of(display_set(1.5, EPOCH))[0],
        ]
        result, lost = shift_sets(sets, -1000 * TICKS_PER_MS)
        assert [each[0][1] / 90_000 for each in result] == [0.5]
        assert lost == 2

    def test_a_screen_that_the_shift_brings_back_from_before_zero_is_shown(self) -> None:
        moved = shift_sets(
            self.sets(1.0, 3.0), 1500 * TICKS_PER_MS, base_ticks=-2000 * TICKS_PER_MS
        )
        assert [each[0][1] / 90_000 for each in moved[0]] == [0.5, 2.5]
        assert moved[1] == 0

    def test_only_what_the_shift_takes_out_is_counted_after_a_move(self) -> None:
        # without the shift, the screen of 1 s, cleared at 1.5 s, is already before the video
        sets = sets_of(
            stream(display_set(1.0), display_set(1.5, NORMAL, picture=False), display_set(3.0))
        )
        result, lost = shift_sets(sets, -500 * TICKS_PER_MS, base_ticks=-2000 * TICKS_PER_MS)
        assert [each[0][1] / 90_000 for each in result] == [0.5]
        assert lost == 0
        # still on at 0, it would be shown from 0: the shift takes it out, and says so
        result, lost = shift_sets(
            self.sets(1.0, 3.0), -500 * TICKS_PER_MS, base_ticks=-2000 * TICKS_PER_MS
        )
        assert [each[0][1] / 90_000 for each in result] == [0.5]
        assert lost == 1

    def on_screen(self, *sets: bytes, base: int = -2000, shift: int = 0) -> list[float]:
        result, _ = shift_sets(
            sets_of(stream(*sets)), shift * TICKS_PER_MS, base_ticks=base * TICKS_PER_MS
        )
        return [each[0][1] / 90_000 for each in result]

    def test_the_screen_that_the_video_shows_at_its_first_picture_is_shown_from_0(self) -> None:
        sets = (
            display_set(1.0), display_set(1.5, NORMAL), display_set(3.0, NORMAL, picture=False)
        )  # fmt: skip
        assert self.on_screen(*sets) == [0.0, 0.0, 1.0]
        # a later shift moves what it must, and no more
        assert self.on_screen(*sets, shift=300) == [0.0, 0.0, 1.3]
        assert self.on_screen(*sets, shift=1200) == pytest.approx([0.2, 0.7, 2.2])
        # an earlier one takes it before the video, which loses it whole, as any screen
        result, lost = shift_sets(
            sets_of(stream(*sets)), -100 * TICKS_PER_MS, base_ticks=-2000 * TICKS_PER_MS
        )
        assert (result, lost) == ([], 1)  # one screen at 0, whatever updated it

    def test_a_screen_over_at_the_first_picture_stays_out(self) -> None:
        assert self.on_screen(display_set(1.0), display_set(1.9, NORMAL, picture=False)) == []
        # cleared at 0 exactly (its clearing goes with it), or replaced there by another epoch
        assert self.on_screen(display_set(1.0), display_set(2.0, NORMAL, picture=False)) == []
        assert self.on_screen(display_set(1.0), display_set(2.0)) == [0.0]
        # an update at 0 of what is on keeps it
        assert self.on_screen(display_set(1.0), display_set(2.0, NORMAL)) == [0.0, 0.0]

    def test_a_palette_update_does_not_clear_the_screen(self) -> None:
        for listed in (True, False):
            sets = (display_set(1.0), palette_update(1.5, listed=listed), display_set(3.0))
            assert self.on_screen(*sets) == [0.0, 0.0, 1.0]

    def test_only_from_the_last_set_that_a_decoder_can_start_from(self) -> None:
        sets = (display_set(0.5), display_set(1.0, ACQUISITION), display_set(3.0, NORMAL))
        assert self.on_screen(*sets) == [0.0, 1.0]
        # a stream that starts inside an epoch has no screen to show at 0
        assert self.on_screen(display_set(1.0, NORMAL), display_set(3.0)) == [1.0]

    def composed(
        self, *sets: bytes, base: int = -2000, shift: int = 0
    ) -> list[tuple[float, int, int]]:
        """(time in s, state, number of objects) of each composition that is written."""
        result, _ = shift_sets(
            sets_of(stream(*sets)), shift * TICKS_PER_MS, base_ticks=base * TICKS_PER_MS
        )
        return [(pts / 90_000, each[7], each[10]) for (_, pts, each), *_ in result]

    def test_a_later_screen_of_an_epoch_begun_before_the_video_is_shown(self) -> None:
        # the first screen is over at the first picture: it shows nothing, what it defines stays
        shown_at_0 = (0.0, EPOCH, 0)
        sets = (
            display_set(1.0), display_set(1.5, NORMAL, picture=False), display_set(3.5, NORMAL)
        )  # fmt: skip
        assert self.composed(*sets) == [shown_at_0, (0.0, NORMAL, 0), (1.5, NORMAL, 1)]
        # the same when it is cleared at 0 exactly, or when a later set only composes it again
        sets = (display_set(1.0), display_set(2.0, NORMAL, picture=False), recomposition(3.0))
        assert self.composed(*sets) == [shown_at_0, (0.0, NORMAL, 0), (1.0, NORMAL, 1)]
        # an epoch that shows nothing before the video
        sets = (display_set(1.0, picture=False), display_set(3.0, NORMAL))
        assert self.composed(*sets) == [shown_at_0, (1.0, NORMAL, 1)]
        # nothing later needs it: left out
        sets = (display_set(1.0), display_set(1.5, NORMAL, picture=False), display_set(3.5))
        assert self.composed(*sets) == [(1.5, EPOCH, 1)]

    def test_a_palette_update_at_0_does_not_take_the_screens_place(self) -> None:
        for listed in (True, False):
            sets = (
                display_set(1.0),
                palette_update(2.0, listed=listed),
                display_set(4.0, NORMAL, picture=False),
            )
            assert self.on_screen(*sets) == [0.0, 0.0, 2.0]
            assert self.composed(*sets)[0] == (0.0, EPOCH, 1)

    def test_an_epoch_whose_start_is_left_out_is_started_by_what_is_written(self) -> None:
        clearing = display_set(3.0, NORMAL, picture=False)
        # the screen on at the first picture, from a point to start from: it starts the epoch
        sets = (display_set(0.5), display_set(1.0, ACQUISITION), clearing)
        assert self.composed(*sets) == [(0.0, EPOCH, 1), (1.0, NORMAL, 0)]
        # the same when an offset takes the start of the epoch before the video
        sets = (display_set(0.5), display_set(2.0, ACQUISITION), clearing)
        assert self.composed(*sets, base=0, shift=-1000) == [(1.0, EPOCH, 1), (2.0, NORMAL, 0)]
        # a start that is written keeps the point after it as it was
        sets = (display_set(3.0), display_set(4.0, ACQUISITION))
        assert self.composed(*sets) == [(1.0, EPOCH, 1), (2.0, ACQUISITION, 1)]

    def test_nothing_is_dropped_by_a_positive_shift_without_an_end(self) -> None:
        result, lost = shift_sets(self.sets(1, 2, 3), 10_000 * TICKS_PER_MS)
        assert len(result) == 3
        assert lost == 0

    def test_a_set_pushed_to_the_end_of_the_video_is_dropped_and_counted(self) -> None:
        end = 5 * 90_000
        result, lost = shift_sets(self.sets(1, 3, 4.5), 1000 * TICKS_PER_MS, end_ticks=end)
        assert [each[0][1] / 90_000 for each in result] == [2.0, 4.0]
        assert lost == 1

    def test_a_set_just_before_the_end_stays(self) -> None:
        end = 5 * 90_000
        result, lost = shift_sets(self.sets(3.99), 1000 * TICKS_PER_MS, end_ticks=end)
        assert len(result) == 1
        assert lost == 0

    def test_a_set_that_was_already_past_the_end_is_not_the_shifts_doing(self) -> None:
        result, lost = shift_sets(self.sets(8, 9), 1000 * TICKS_PER_MS, end_ticks=5 * 90_000)
        assert result == []
        assert lost == 0

    def test_a_clearing_past_the_end_is_not_a_lost_screen(self) -> None:
        sets = [
            sets_of(display_set(3.0, EPOCH))[0],
            sets_of(display_set(4.5, NORMAL, picture=False))[0],
        ]
        result, lost = shift_sets(sets, 1000 * TICKS_PER_MS, end_ticks=5 * 90_000)
        assert [each[0][1] / 90_000 for each in result] == [4.0]
        assert lost == 0

    def test_has_objects_and_is_opening(self) -> None:
        (opening,) = sets_of(display_set(0.0, EPOCH, picture=False))
        (screen,) = sets_of(display_set(0.0, EPOCH))
        (late,) = sets_of(display_set(1.0, EPOCH, picture=False))
        (point,) = sets_of(display_set(0.0, ACQUISITION, picture=False))
        assert (has_objects(opening), has_objects(screen)) == (False, True)
        assert (is_opening(opening), is_opening(screen), is_opening(late)) == (True, False, False)
        assert not is_opening(point)  # it starts no epoch


class TestRewriteWithoutAnOffsetIsWhatItWas:
    def as_it_was(self, source: Path, out: Path, size: tuple[int, int] = SIZE) -> None:
        """``rewrite_pgs`` as it was written before the offset existed, to compare with."""
        sets = pgs._read(source.read_bytes())
        segments: list[pgs.Segment] = []
        if not sets:
            segments += pgs._opening(size)
        elif sets[0][0][1] > 0:
            width, height = struct.unpack_from(">HH", sets[0][0][2])
            segments += pgs._opening((width, height))
        for display_set_ in sets:
            segments += pgs._retimed(display_set_)
        out.write_bytes(pgs._stamp(segments))

    def streams(self, tmp_path: Path) -> dict[str, bytes]:
        ours = tmp_path / "ours.sup"
        write_pgs(ours, DISPLAYS)
        own = ours.read_bytes()
        opening = sum(13 + len(payload) for payload in [pgs._composition(SIZE, 0, 0x80, None)])
        return {
            "ours": own,
            "matroska": as_matroska_keeps_it(own),
            "without the opening": as_matroska_keeps_it(own[opening + 13 + 1 + 13 + 0 :]),
            "empty": b"",
            "starts late": stream(display_set(2.0), display_set(3.0, NORMAL, picture=False)),
            "starts at 0": stream(display_set(0.0), display_set(1.0, NORMAL, picture=False)),
            "with updates": stream(
                display_set(0.0, EPOCH, picture=False),
                display_set(1.0, EPOCH),
                display_set(1.5, ACQUISITION),
                display_set(2.0, NORMAL),
                display_set(3.0, NORMAL, picture=False),
            ),
        }

    def test_the_stream_is_the_very_bytes_of_before(self, tmp_path: Path) -> None:
        for name, data in self.streams(tmp_path).items():
            source, now, then = tmp_path / "s.sup", tmp_path / "now.sup", tmp_path / "then.sup"
            source.write_bytes(data)
            rewrite_pgs(source, now)
            self.as_it_was(source, then)
            assert now.read_bytes() == then.read_bytes(), name

    def test_it_makes_no_difference_that_an_end_is_given(self, tmp_path: Path) -> None:
        for name, data in self.streams(tmp_path).items():
            source, now, then = tmp_path / "s.sup", tmp_path / "now.sup", tmp_path / "then.sup"
            source.write_bytes(data)
            stats = rewrite_pgs(source, now, offset_ms=0, end_s=1.0)
            self.as_it_was(source, then)
            assert now.read_bytes() == then.read_bytes(), name
            assert stats.lost == 0, name

    def test_the_stream_of_a_known_track_has_a_known_digest(self, tmp_path: Path) -> None:
        ours, again = tmp_path / "ours.sup", tmp_path / "again.sup"
        write_pgs(ours, DISPLAYS)
        rewrite_pgs(ours, again)
        assert hashlib.sha256(ours.read_bytes()).hexdigest() == UNSHIFTED
        assert hashlib.sha256(again.read_bytes()).hexdigest() == UNSHIFTED

    def test_the_stats_are_what_they_were_and_lose_nothing(self, tmp_path: Path) -> None:
        ours, again = tmp_path / "ours.sup", tmp_path / "again.sup"
        write_pgs(ours, DISPLAYS)
        stats = rewrite_pgs(ours, again)
        assert (stats.displays, stats.compositions, stats.lost) == (3, 7, 0)


class TestRewriteWithAnOffset:
    def ours(self, tmp_path: Path) -> bytes:
        path = tmp_path / "ours.sup"
        write_pgs(path, DISPLAYS)
        return path.read_bytes()

    def test_a_positive_offset_delays_every_screen_and_its_clearing(self, tmp_path: Path) -> None:
        out, stats = written_by(tmp_path, self.ours(tmp_path), offset_ms=1500)
        assert shown(out) == [
            (0.0, 0),
            (1.5, 0),  # the opening of the track, shifted: an empty epoch start
            (2.5, 1),
            (3.5, 0),
            (4.0, 1),
            (4.4, 0),
            (7.5, 1),
            (9.0, 0),
        ]
        assert (stats.displays, stats.lost) == (3, 0)

    @pytest.mark.parametrize(
        ("offset", "seconds"),
        [
            (1, [0, 0.001, 1.001, 2.001, 2.501, 2.901, 6.001, 7.501]),
            (33, [0, 0.033, 1.033, 2.033, 2.533, 2.933, 6.033, 7.533]),
            (40, [0, 0.04, 1.04, 2.04, 2.54, 2.94, 6.04, 7.54]),
            (1500, [0, 1.5, 2.5, 3.5, 4.0, 4.4, 7.5, 9.0]),
            (-400, [0, 0.6, 1.6, 2.1, 2.5, 5.6, 7.1]),
        ],
    )
    def test_the_times_are_exact_to_the_tick(
        self, tmp_path: Path, offset: int, seconds: list[float]
    ) -> None:
        """The source has compositions at 0 (the opening), 1.0, 2.0, 2.5, 2.9, 6.0 and 7.5 s; the
        first time of the result is the opening that a shifted stream gets at 0."""
        out, _ = written_by(tmp_path, self.ours(tmp_path), offset_ms=offset)
        found = [pts for kind, pts, _, _ in stamped(out.read_bytes()) if kind == PCS]
        assert found == [round(each * 90_000) for each in seconds]

    def test_a_negative_offset_advances_and_drops_what_falls_before_zero(
        self, tmp_path: Path
    ) -> None:
        """-1 s: the opening goes (it falls before zero), the screen of 1.0 s falls at 0 exactly
        and stays, with a new opening before it."""
        out, stats = written_by(tmp_path, self.ours(tmp_path), offset_ms=-1000)
        assert [(round(time, 4), count) for time, count in shown(out)] == [
            (0.0, 0),  # the opening
            (0.0, 1),  # the screen of 1.0 s, at 0 (a tick later: its DTS cannot be 0)
            (1.0, 0),
            (1.5, 1),
            (1.9, 0),
            (5.0, 1),
            (6.5, 0),
        ]
        assert (stats.displays, stats.compositions, stats.lost) == (3, 7, 0)

    def test_a_screen_that_starts_before_zero_is_lost_whole_and_counted(
        self, tmp_path: Path
    ) -> None:
        out, stats = written_by(tmp_path, self.ours(tmp_path), offset_ms=-2000)
        assert [time for time, count in shown(out) if count] == [0.5, 4.0]
        assert stats.lost == 1  # the screen of 1.0 s; its clearing carried nothing

    def test_all_of_a_track_can_go(self, tmp_path: Path) -> None:
        out, stats = written_by(tmp_path, self.ours(tmp_path), offset_ms=-30_000)
        assert shown(out) == [(0.0, 0)]
        assert (stats.displays, stats.compositions, stats.lost) == (0, 1, 3)

    def test_what_is_pushed_past_the_end_of_the_video_is_dropped_and_counted(
        self, tmp_path: Path
    ) -> None:
        out, stats = written_by(tmp_path, self.ours(tmp_path), offset_ms=2000, end_s=8.0)
        assert [time for time, count in shown(out) if count] == [3.0, 4.5]
        assert stats.lost == 1  # the screen of 6.0 s, now at 8.0 s

    def test_every_dts_follows_the_one_before_and_no_pts_is_before_its_dts(
        self, tmp_path: Path
    ) -> None:
        for offset in (1500, -1000, -2000, 40):
            out, _ = written_by(tmp_path, self.ours(tmp_path), offset_ms=offset)
            found = stamped(out.read_bytes())
            dts = [each[2] for each in found]
            assert all(later > earlier for earlier, later in pairwise(dts)), offset
            assert all(pts >= dts_ for _, pts, dts_, _ in found), offset
            assert dts[0] == 0, offset

    def test_a_shifted_screen_has_the_timestamps_of_a_screen_drawn_at_that_time(
        self, tmp_path: Path
    ) -> None:
        """After the opening and the empty epoch start that the opening of the source becomes, a
        stream shifted by 1.5 s is the very stream that ``write_pgs`` writes for the same screens
        1.5 s later: the same segments, the same PTS and DTS."""
        shifted_, _ = written_by(tmp_path, self.ours(tmp_path), offset_ms=1500)
        plain = tmp_path / "plain.sup"
        write_pgs(
            plain, [Display(each.start + 1.5, each.end + 1.5, each.picture) for each in DISPLAYS]
        )

        def after_the_openings(data: bytes, openings: int) -> list[tuple[int, int, int, bytes]]:
            found = stamped(data)
            ends = [k for k, each in enumerate(found) if each[0] == END]
            return found[ends[openings - 1] + 1 :]

        assert after_the_openings(shifted_.read_bytes(), 2) == after_the_openings(
            plain.read_bytes(), 1
        )

    def test_a_shifted_stream_is_opened_at_zero(self, tmp_path: Path) -> None:
        out, _ = written_by(
            tmp_path,
            stream(display_set(2.0), display_set(3.0, NORMAL, picture=False)),
            offset_ms=1000,
        )
        first = stamped(out.read_bytes())[0]
        assert (first[0], first[1], first[2]) == (PCS, 0, 0)
        assert shown(out)[:2] == [(0.0, 0), (3.0, 1)]

    def test_a_screen_that_lands_exactly_at_zero_is_opened_too(self, tmp_path: Path) -> None:
        """A first composition at 0 would be read as "not set" by ffmpeg: an opening comes first."""
        source = stream(display_set(1.0), display_set(2.0, NORMAL, picture=False))
        out, stats = written_by(tmp_path, source, offset_ms=-1000)
        times = shown(out)
        assert times[0] == (0.0, 0)  # the opening
        assert times[1][0] == pytest.approx(0.0, abs=1e-4)
        assert times[1][1] == 1  # the screen, at 0
        assert stats.compositions == 3
        assert stats.displays == 1

    def test_a_stream_that_starts_with_its_opening_is_not_opened_twice_at_zero(
        self, tmp_path: Path
    ) -> None:
        source = stream(display_set(0.0, EPOCH, picture=False), display_set(2.0))
        out, _ = written_by(tmp_path, source, offset_ms=0)
        assert [t for t, _ in shown(out)].count(0.0) == 1

    def test_the_picture_size_is_the_one_of_the_stream(self, tmp_path: Path) -> None:
        small = tmp_path / "small.sup"
        write_pgs(small, [Display(1.0, 2.0, block(40, 20, y=600))], size=(1280, 720))
        out, _ = written_by(tmp_path, small.read_bytes(), offset_ms=500)
        sizes = {
            struct.unpack_from(">HH", payload)
            for kind, _, _, payload in stamped(out.read_bytes())
            if kind == PCS
        }
        assert sizes == {(1280, 720)}

    def test_a_track_that_is_all_gone_is_opened_at_the_size_of_the_disc(
        self, tmp_path: Path
    ) -> None:
        out, _ = written_by(tmp_path, self.ours(tmp_path), offset_ms=-30_000, size=(1280, 720))
        (opening,) = [p for kind, _, _, p in stamped(out.read_bytes()) if kind == PCS]
        assert struct.unpack_from(">HH", opening) == (1280, 720)

    def test_the_pictures_are_not_touched(self, tmp_path: Path) -> None:
        source = self.ours(tmp_path)
        everything = [pictures for _, pictures, _ in kit.decode(source) if pictures]
        assert len(everything) == 3
        for offset, kept in ((-1000, everything), (-2000, everything[1:]), (1500, everything)):
            out, _ = written_by(tmp_path, source, offset_ms=offset)
            after = [pictures for _, pictures, _ in kit.decode(out.read_bytes()) if pictures]
            assert after == kept, offset

    def test_the_source_may_be_the_target(self, tmp_path: Path) -> None:
        path = tmp_path / "x.sup"
        path.write_bytes(self.ours(tmp_path))
        stats = rewrite_pgs(path, path, offset_ms=500)
        assert stats.displays == 3

    def test_a_stream_that_is_not_pgs_is_refused_whatever_the_offset(self, tmp_path: Path) -> None:
        path = tmp_path / "x.sup"
        path.write_bytes(b"not a pgs stream at all")
        with pytest.raises(PgsError):
            rewrite_pgs(path, path, offset_ms=500)


class TestAVideoCopiedWithItsPictureLate:
    """``first_s``: a copy starts its playlist at its first picture, and a player drops what is
    timed before it, the palette and the objects of a set included."""

    FIRST = round(0.5 * 90_000) + 1

    def written(self, tmp_path: Path, *sets: bytes, **options: object) -> tuple[list, int]:
        out, stats = written_by(tmp_path, stream(*sets), first_s=0.5, **options)
        return stamped(out.read_bytes()), stats.lost

    def compositions(self, segments: list) -> list[tuple[int, int, int]]:
        """(PTS, state, number of objects) of each composition."""
        return [(pts, body[7], body[10]) for kind, pts, _, body in segments if kind == PCS]

    def test_nothing_but_the_opening_is_timed_before_the_first_picture(
        self, tmp_path: Path
    ) -> None:
        segments, lost = self.written(tmp_path, display_set(0.2), display_set(2.0, NORMAL))
        assert self.compositions(segments) == [
            (0, EPOCH, 0),
            (self.FIRST, EPOCH, 1),
            (180_000, 0, 1),
        ]
        after = segments[3:]  # the opening is a composition, a window and its end
        assert min(min(pts, dts) for _, pts, dts, _ in after) == self.FIRST
        assert lost == 0

    def test_what_later_screens_need_is_kept_without_showing(self, tmp_path: Path) -> None:
        # the screen is over before the first picture: its objects stay, composing nothing
        sets = (display_set(0.1), display_set(0.3, NORMAL, picture=False), recomposition(1.0))
        segments, lost = self.written(tmp_path, *sets)
        assert self.compositions(segments) == [
            (0, EPOCH, 0),
            (self.FIRST, EPOCH, 0),
            (self.FIRST + 5, NORMAL, 0),  # the clearing, after the five segments of the other
            (90_000, NORMAL, 1),
        ]
        assert [kind for kind, *_ in segments].count(ODS) == 1
        assert lost == 0

    def test_screens_that_come_later_are_written_as_without_it(self, tmp_path: Path) -> None:
        sets = (display_set(1.0), display_set(2.0, NORMAL, picture=False))
        out, _ = written_by(tmp_path, stream(*sets), first_s=0.5)
        with_it = out.read_bytes()
        out, _ = written_by(tmp_path, stream(*sets))
        assert with_it == out.read_bytes()

    def test_a_screen_put_on_the_first_picture_stays(self, tmp_path: Path) -> None:
        sets = (display_set(1.0), display_set(3.0, NORMAL, picture=False))
        segments, lost = self.written(tmp_path, *sets, offset_ms=-500)  # to the tick
        assert lost == 0
        assert [pts for pts, _, n in self.compositions(segments) if n] == [45_001]

    def test_an_offset_counts_the_screens_taken_before_the_first_picture(
        self, tmp_path: Path
    ) -> None:
        sets = (display_set(1.0), display_set(1.3, NORMAL, picture=False), display_set(3.0))
        segments, lost = self.written(tmp_path, *sets, offset_ms=-800)
        # at 0.2 to 0.5 s once advanced: gone, and told; the other screen keeps its time
        assert [pts for pts, _, n in self.compositions(segments) if n] == [round(2.2 * 90_000)]
        assert lost == 1

    def test_a_screen_pushed_to_the_end_is_counted_too(self, tmp_path: Path) -> None:
        sets = (display_set(1.0), display_set(4.5))
        segments, lost = self.written(tmp_path, *sets, offset_ms=1000, end_s=5.0)
        assert [pts for pts, _, n in self.compositions(segments) if n] == [180_000]
        assert lost == 1


class TestTheScreensCutBeforeThePicture:
    """A track drawn with a negative offset, for a video whose first picture comes later."""

    def test_those_that_the_offset_took_before_it_are_counted(self) -> None:
        sets = sets_of(
            stream(
                display_set(0.0, picture=False),  # what opens a drawn stream
                display_set(0.2),
                display_set(1.0, NORMAL, picture=False),  # over before the picture, offset or not
                display_set(1.1),
                display_set(1.4, NORMAL, picture=False),
                display_set(3.0),
            )
        )
        picture, offset = 135_000, 45_000  # at 1.5 s, the cues half a second before their time
        assert cut_before(sets, picture, offset) == 1  # that of 1.1 to 1.4 s
        assert cut_before(sets, picture, 2 * offset) == 2  # and that of 0.2 to 1 s
        assert cut_before(sets, 0, offset) == 0

    def test_rewrite_pgs_counts_them_too(self, tmp_path: Path) -> None:
        data = stream(display_set(0.2), display_set(1.0, NORMAL, picture=False), display_set(3.0))
        _, stats = written_by(tmp_path, data, first_s=1.5, drawn_offset_ms=-600)
        assert stats.lost == 1
        _, stats = written_by(tmp_path, data, first_s=1.5)
        assert stats.lost == 0


class TestWhatCountsAsAScreen:
    def lost(self, *sets: bytes, shift: int = -2000) -> int:
        return shift_sets(sets_of(stream(*sets)), shift * TICKS_PER_MS)[1]

    def test_an_object_composed_again_after_a_clearing_is_one(self) -> None:
        clearing = display_set(1.5, NORMAL, picture=False)
        assert self.lost(display_set(1.0), clearing, recomposition(3.0)) == 2
        assert self.lost(display_set(1.0), recomposition(1.5), clearing) == 1  # it moves the one up
        assert self.lost(display_set(1.0), palette_update(1.2), recomposition(1.5)) == 1

    def test_a_screen_defined_ahead_counts_once(self) -> None:
        clearing = display_set(3.0, NORMAL, picture=False)
        assert self.lost(preload(1.0), recomposition(2.0), clearing, shift=-5000) == 1
        assert self.lost(preload(1.0), shift=-5000) == 0  # never shown

    def test_a_screen_sent_again_counts_once(self) -> None:
        sets = (
            display_set(1.0),
            display_set(2.0, ACQUISITION),
            display_set(3.0, NORMAL, picture=False),
        )
        assert self.lost(*sets, shift=-5000) == 1
        # pushed to the end, but for the set that shows it at 4.5 s
        result, lost = shift_sets(sets_of(stream(*sets)), 3500 * TICKS_PER_MS, end_ticks=5 * 90_000)
        assert [each[0][1] / 90_000 for each in result] == [4.5]
        assert lost == 0

    def test_another_object_or_picture_is_another_screen(self) -> None:
        clearing = display_set(10.5, NORMAL, picture=False)
        sets = (two_objects(8.5), switch(9.5, 1), clearing)
        assert self.lost(*sets, shift=-20_000) == 2
        # the second one, pushed past the end of the video
        assert shift_sets(sets_of(stream(*sets)), 1000 * TICKS_PER_MS, end_ticks=900_000)[1] == 1
        update = display_set(1.5, NORMAL, color=2)
        assert self.lost(display_set(1.0), update, shift=-2000) == 2

    def test_the_objects_of_a_composition_are_read_past_a_cropped_one(self) -> None:
        composition = pgs._composition(SIZE, 1, EPOCH, None)[:-1] + bytes([2])
        composition += struct.pack(">HBBHHHHHH", 5, 0, 0x80, 0, 0, 0, 0, 8, 8)
        composition += struct.pack(">HBBHH", 7, 0, 0x40, 0, 0)
        assert _composed(composition) == [b"\x00\x05", b"\x00\x07"]
        assert _composed(composition[:15]) == [b"\x00\x05", b""]  # cut short: no error

    def test_the_screen_on_at_the_first_picture_is_the_one_that_composes_it(self) -> None:
        # the object is defined before it is shown: at the end of the video, only the definition
        # is left of the screen that the first picture showed
        sets = sets_of(stream(preload(0.5), recomposition(1.0)))
        result, lost = shift_sets(
            sets, 3000 * TICKS_PER_MS, end_ticks=162_000, base_ticks=-2000 * TICKS_PER_MS
        )
        assert [(each[0][1], each[0][2][10]) for each in result] == [(135_000, 0)]
        assert lost == 1


class TestTheNotes:
    def test_the_name_of_a_file_says_nothing_for_no_offset_and_tells_the_others_apart(self) -> None:
        names = {shifted_suffix(each) for each in (0, 1500, -1500, 1, -1)}
        assert shifted_suffix(0) == ""
        assert len(names) == 5
        assert all(re.fullmatch(r"(-[pm]\d+)?", each) for each in names)

    def test_the_sentence_names_the_track_the_count_and_the_offset(self) -> None:
        text = lost_note(2, 3, "fre", -1500, 1)
        assert "film 2" in text and "piste 3" in text and "(fre)" in text
        assert "1 écran" in text and "-1500 ms" in text
        plural = lost_note(2, 3, "fre", 2000, 4)
        assert "4 écrans" in plural and "+2000 ms" in plural


@pytest.mark.usefixtures("real_ffmpeg")
class TestFfmpegReadsTheShiftedStream:
    """ffmpeg's decoder, which shares nothing with ours, shows the pictures where they were put."""

    def pictures(self, path: Path) -> list[float]:
        """The instants at which what ffmpeg shows changes to a picture that is not blank."""
        command = [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "info", "-copyts", "-i", str(path),
            "-filter_complex", "[0:s:0]format=rgba,showinfo[s]", "-map", "[s]",
            "-fps_mode", "passthrough", "-f", "null", "-",
        ]  # fmt: skip
        done = subprocess.run(command, capture_output=True, text=True, timeout=120, check=True)
        found = re.findall(r"pts_time:(\S+) .*?checksum:([0-9A-F]{8})", done.stderr)
        changes, previous = [], "00000000"
        for time, checksum in found:
            if checksum not in (previous, "00000000"):
                changes.append(float(time))
            previous = checksum
        return changes

    def test_the_pictures_come_at_the_shifted_times_and_not_before(self, tmp_path: Path) -> None:
        source = tmp_path / "ours.sup"
        write_pgs(source, DISPLAYS)
        for offset in (0, 1500, -800):
            out, _ = written_by(tmp_path, source.read_bytes(), offset_ms=offset)
            times = self.pictures(out)
            wanted = [
                each.start + offset / 1000 for each in DISPLAYS if each.start + offset / 1000 > 0
            ]
            assert times == pytest.approx(wanted, abs=0.001), offset

    def test_a_picture_defined_before_the_video_is_shown_when_it_comes(
        self, tmp_path: Path
    ) -> None:
        sets = stream(
            display_set(30.0), display_set(30.5, NORMAL, picture=False), recomposition(32.5)
        )
        out, _ = written_by(tmp_path, sets, base_ms=-31_000)
        assert self.pictures(out) == pytest.approx([1.5], abs=0.001)


class TestOntoAnotherClock:
    """``base_ms``: the times of an extraction are moved onto the clock of the clip first."""

    def test_the_times_move_and_what_falls_before_is_not_counted(self, tmp_path: Path) -> None:
        source = tmp_path / "source.sup"
        write_pgs(source, [Display(1.0, 2.0, block(40, 20)), Display(3.0, 4.0, block(40, 20))])
        out = tmp_path / "out.sup"
        stats = rewrite_pgs(source, out, base_ms=-2000)
        assert (stats.displays, stats.lost) == (1, 0)
        assert shown(out) == [(0.0, 0), (1.0, 1), (2.0, 0)]  # opened at 0

        # the first screen falls at 0.5 s of the clip: the offset takes it out, and says so
        stats = rewrite_pgs(source, out, base_ms=-500, offset_ms=-600)
        assert stats.lost == 1
        assert shown(out) == [(0.0, 0), (1.9, 1), (2.9, 0)]

        rewrite_pgs(source, out, base_ms=1500)  # later, as the track on its own after the clip's
        assert shown(out) == [(0.0, 0), (1.5, 0), (2.5, 1), (3.5, 0), (4.5, 1), (5.5, 0)]

    def test_a_time_before_zero_as_ffmpeg_writes_it_is_left_out_unless_moved_in(
        self, tmp_path: Path
    ) -> None:
        """ffmpeg writes a time before 0 as 2**32 ticks minus itself (a ``.sup`` has 32 bits)."""
        wrapped = (1 << 32) / 90_000
        source, out = tmp_path / "source.sup", tmp_path / "out.sup"
        source.write_bytes(
            stream(
                display_set(wrapped - 2.0),
                display_set(wrapped - 1.0, NORMAL, picture=False),
                display_set(1.0),
                display_set(2.0, NORMAL, picture=False),
            )
        )
        stats = rewrite_pgs(source, out)
        assert (stats.displays, stats.lost) == (1, 0)
        assert shown(out) == [(0.0, 0), (1.0, 1), (2.0, 0)]

        stats = rewrite_pgs(source, out, base_ms=3000)
        assert (stats.displays, stats.lost) == (2, 0)
        assert shown(out) == [(0.0, 0), (1.0, 1), (2.0, 0), (4.0, 1), (5.0, 0)]

    def test_the_first_time_of_a_file_is_that_of_its_first_segment(self, tmp_path: Path) -> None:
        source = tmp_path / "source.sup"
        wrapped = (1 << 32) / 90_000
        source.write_bytes(stream(display_set(wrapped - 2.0), display_set(1.0)))
        assert first_time(source) == -180_000
        source.write_bytes(stream(display_set(1.5)))
        assert first_time(source) == 135_000
        for nothing in (b"", b"PG", b"not a PGS stream"):
            source.write_bytes(nothing)
            assert first_time(source) is None

    @pytest.mark.parametrize("ago", [0.003, 0.039])
    def test_a_screen_just_before_the_video_is_shown_on_its_first_picture(
        self, ago: float, tmp_path: Path
    ) -> None:
        source, out = tmp_path / "source.sup", tmp_path / "out.sup"
        source.write_bytes(stream(display_set(1.0 - ago), display_set(2.0, NORMAL, picture=False)))
        stats = rewrite_pgs(source, out, base_ms=-1000)
        assert (stats.displays, stats.lost) == (1, 0)
        # one tick after the opening composition, as for any screen at 0
        assert [(round(at, 3), count) for at, count in shown(out)] == [(0.0, 0), (0.0, 1), (1.0, 0)]

    @pytest.mark.parametrize("ago", [0.042, 1.0, 30.0])
    def test_a_screen_on_at_the_first_picture_is_shown_from_0(
        self, ago: float, tmp_path: Path
    ) -> None:
        source, out = tmp_path / "source.sup", tmp_path / "out.sup"
        source.write_bytes(
            stream(display_set(31.0 - ago), display_set(32.0, NORMAL, picture=False))
        )
        stats = rewrite_pgs(source, out, base_ms=-31_000)
        assert (stats.displays, stats.lost) == (1, 0)
        assert [(round(at, 3), count) for at, count in shown(out)] == [(0.0, 0), (0.0, 1), (1.0, 0)]

    def test_a_screen_that_ends_before_the_video_is_left_out(self, tmp_path: Path) -> None:
        source, out = tmp_path / "source.sup", tmp_path / "out.sup"
        source.write_bytes(
            stream(display_set(0.5), display_set(1.0 - 0.001, NORMAL, picture=False))
        )
        assert rewrite_pgs(source, out, base_ms=-1000).displays == 0

    def test_the_screens_after_one_over_before_the_video_are_all_shown(
        self, tmp_path: Path
    ) -> None:
        source, out = tmp_path / "source.sup", tmp_path / "out.sup"
        source.write_bytes(
            stream(
                display_set(30.0),
                display_set(30.5, NORMAL, picture=False),
                display_set(32.5, NORMAL),
                display_set(33.0, NORMAL, picture=False),
                display_set(35.0, NORMAL),
                display_set(36.0, NORMAL, picture=False),
            )
        )
        stats = rewrite_pgs(source, out, base_ms=-31_000)
        assert stats.lost == 0
        assert [(round(at, 3), count) for at, count in shown(out)] == [
            (0.0, 0),  # the start of the epoch, which opens the stream
            (0.0, 0),
            (1.5, 1),
            (2.0, 0),
            (4.0, 1),
            (5.0, 0),
        ]
