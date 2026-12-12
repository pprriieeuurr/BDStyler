"""PGS stream: palette, quantization, RLE, compositions — read back by ``bdmvkit.pgs``.

``bdmvkit.pgs.decode`` / ``unrle`` are an implementation independent of ours: we use them as
judge. ffmpeg's decoder is exercised by ``tests/integration/test_subtitles_pipeline.py``.
"""

from __future__ import annotations

import struct
from itertools import pairwise
from pathlib import Path

import pytest

from bdstyler.bdmv.pgs import (
    MIN_GAP_S,
    Display,
    PgsError,
    palette,
    quantize,
    rewrite_pgs,
    rle,
    write_pgs,
)
from bdstyler.subtitles import Picture

kit = pytest.importorskip("bdmvkit.pgs")

WHITE = bytes([255, 255, 255, 255])
BLACK = bytes([0, 0, 0, 255])
CLEAR = bytes([0, 0, 0, 0])


def picture(rows: list[bytes], x: int = 100, y: int = 900) -> Picture:
    """RGBA image from rows of pixels (each pixel = 4 bytes)."""
    width = len(rows[0]) // 4
    return Picture(rgba=b"".join(rows), width=width, height=len(rows), x=x, y=y)


def block(width: int, height: int, pixel: bytes = WHITE, x: int = 100, y: int = 900) -> Picture:
    return picture([pixel * width] * height, x, y)


def noisy(width: int, height: int) -> bytes:
    """Alternating white and black RGBA pixels: one run per pixel, one coded byte each."""
    return (WHITE + BLACK) * (width * height // 2)


def segments(data: bytes) -> list[tuple[int, bytes]]:
    """(type, payload) of each segment of a ``.sup``: "PG", PTS, DTS, type, length, payload."""
    return [(kind, payload) for kind, _, _, payload in stamped(data)]


def stamped(data: bytes) -> list[tuple[int, int, int, bytes]]:
    """(type, PTS, DTS, payload) of each segment of a ``.sup``."""
    found, offset = [], 0
    while offset < len(data):
        assert data[offset : offset + 2] == b"PG"
        pts, dts = (int.from_bytes(data[k : k + 4], "big") for k in (offset + 2, offset + 6))
        size = int.from_bytes(data[offset + 11 : offset + 13], "big")
        found.append((data[offset + 10], pts, dts, data[offset + 13 : offset + 13 + size]))
        offset += 13 + size
    return found


PCS, WDS, PDS, ODS, END = 0x16, 0x17, 0x14, 0x15, 0x80


class TestPalette:
    def test_entries_and_colours(self) -> None:
        entries = palette("#FFFFFF", "#000000")
        assert len(entries) == 241 and entries[0] == (0, 16, 128, 128, 0)
        assert [entry[0] for entry in entries] == list(range(241))  # 255 is left alone: reserved
        white = entries[-1]  # maximum blending (text), maximum opacity
        black = entries[15]  # blending 0 (outline), maximum opacity
        assert white[1:] == (235, 128, 128, 255) and black[1:] == (16, 128, 128, 255)

    def test_colours_follow_the_style(self) -> None:
        yellow = palette("#FFFF00", "#000000")[-1]
        assert yellow[1] > 200 and yellow[3] < 128  # high luminance, low Cb: yellow

    def test_bad_colours(self) -> None:
        with pytest.raises(PgsError, match="RRGGBB"):
            palette("blanc", "#000000")


class TestQuantize:
    def test_crops_to_visible_pixels_and_places_them(self) -> None:
        rows = [CLEAR * 20] * 3 + [CLEAR * 5 + WHITE * 10 + CLEAR * 5] * 9 + [CLEAR * 20] * 2
        indices, width, height, x, y = quantize(picture(rows, x=100, y=900))  # type: ignore[misc]
        assert (width, height, x, y) == (10, 9, 105, 903)
        assert set(indices) == {240}  # opaque white: last index

    def test_outline_and_transparency(self) -> None:
        rows = [BLACK * 4 + CLEAR * 4 + WHITE * 4] * 8
        indices, width, *_ = quantize(picture(rows))  # type: ignore[misc]
        assert width == 12 and indices[:12] == bytes([15] * 4 + [0] * 4 + [240] * 4)

    def test_faint_pixels_are_transparent(self) -> None:
        assert quantize(block(10, 10, bytes([255, 255, 255, 7]))) is None

    def test_small_objects_are_padded_to_8x8(self) -> None:
        indices, width, height, x, y = quantize(block(3, 2))  # type: ignore[misc]
        assert (width, height, x, y) == (8, 8, 100, 900)
        assert indices[:8] == bytes([240] * 3 + [0] * 5) and indices[-8:] == bytes(8)

    def test_inconsistent_pictures_are_refused(self) -> None:
        with pytest.raises(PgsError, match="incohérente"):
            quantize(Picture(rgba=b"\x00" * 10, width=4, height=4, x=0, y=0))


class TestRle:
    @pytest.mark.parametrize(
        "row",
        [
            bytes([5]),
            bytes([5, 5]),
            bytes([5] * 3),
            bytes([7] * 63 + [8] * 64 + [9] * 300),
            bytes([0] * 63 + [0] * 1 + [3]),
            bytes([0] * 1000 + [1, 2, 1, 2]),
            bytes(range(1, 200)),
        ],
    )
    def test_independent_decoding_gives_the_pixels_back(self, row: bytes) -> None:
        width = len(row)
        indices = row * 3
        assert kit.unrle(rle(indices, width, 3), width, 3) == indices

    def test_each_line_ends_with_00_00(self) -> None:
        assert rle(bytes([1, 1, 0, 0]), 2, 2) == bytes([1, 1, 0, 0, 0, 2, 0, 0])


class TestWrite:
    def write(
        self, tmp_path: Path, *displays: Display
    ) -> list[tuple[float, list[tuple[int, ...]]]]:
        path = tmp_path / "piste.sup"
        write_pgs(path, displays)
        return [
            (pts / 90_000, [(x, y, w, h) for x, y, w, h, _ in pictures])
            for pts, pictures, _ in kit.decode(path.read_bytes())
        ]

    def test_the_stream_opens_at_zero_then_shows_and_clears(self, tmp_path: Path) -> None:
        compositions = self.write(
            tmp_path,
            Display(1.0, 2.5, block(40, 20, x=500, y=950)),
            Display(4.0, 5.0, block(30, 10, x=600, y=960)),
        )
        assert compositions == [
            (0.0, []),
            (1.0, [(500, 950, 40, 20)]),
            (2.5, []),
            (4.0, [(600, 960, 30, 10)]),
            (5.0, []),
        ]

    def test_close_screens_replace_each_other_without_a_clear(self, tmp_path: Path) -> None:
        gap = MIN_GAP_S / 2
        compositions = self.write(
            tmp_path,
            Display(1.0, 2.0, block(40, 20)),
            Display(2.0 + gap, 3.0, block(40, 20)),
            Display(3.0, 4.0, block(40, 20)),
        )
        assert [time for time, _ in compositions] == pytest.approx([0.0, 1.0, 2.1, 3.0, 4.0])

    def test_pixels_survive_the_round_trip(self, tmp_path: Path) -> None:
        rows = [WHITE * 4 + BLACK * 4 + CLEAR * 2] * 8
        path = tmp_path / "piste.sup"
        write_pgs(path, [Display(1.0, 2.0, picture(rows))])
        (_, pictures, colours) = kit.decode(path.read_bytes())[1]
        (_, _, width, height, pixels) = pictures[0]
        assert (width, height) == (8, 8)  # the transparent part on the right is cropped
        assert pixels[:8] == bytes([240] * 4 + [15] * 4)
        assert colours[240] == (235, 128, 128, 255) and colours[15] == (16, 128, 128, 255)

    def test_large_objects_are_split_into_several_segments(self, tmp_path: Path) -> None:
        path = tmp_path / "piste.sup"
        write_pgs(path, [Display(1.0, 2.0, Picture(noisy(1800, 120), 1800, 120, 60, 900))])
        objects = [payload for kind, payload in segments(path.read_bytes()) if kind == 0x15]
        assert len(objects) == 4  # 216,000 coded bytes: four fragments
        flags = [payload[3] for payload in objects]
        assert flags == [0x80, 0x00, 0x00, 0x40]  # first … last of the sequence
        (_, pictures, _) = kit.decode(path.read_bytes())[1]
        assert pictures[0][2:4] == (1800, 120)

    def test_every_segment_fits_a_bounded_pes_packet(self, tmp_path: Path) -> None:
        """The length of a PES (16 bits) counts 3 header bytes, 10 of PTS and DTS, then the
        whole segment: beyond that, ffmpeg writes 0, which a player refused (QUALIFICATION, C9).
        """
        path = tmp_path / "piste.sup"
        write_pgs(path, [Display(1.0, 2.0, Picture(noisy(1800, 120), 1800, 120, 60, 900))])
        found = segments(path.read_bytes())
        assert max(3 + 10 + 3 + len(payload) for _, payload in found) <= 0xFFFF
        first = next(payload for kind, payload in found if kind == 0x15)
        assert len(first) == 0xFFEF  # filled to the maximum: 0xFFE4 bytes of image (BDSup2Sub)

    @pytest.mark.parametrize(
        ("width", "height", "decode", "transfer", "lead"),
        [
            # 1691 × 188 (FR subtitle no. 4 of the test disc): 317,908 pixels, decoded in
            # 1789 ticks at 128 Mb/s, transferred in 895 at 256 Mb/s; before them, clearing the
            # 1920 × 1080 plane (5832 ticks, 64.8 ms) is the longest.
            (1691, 188, 1789, 895, 5832 + 895),
            # 1800 × 700: decoding the object (7088 ticks) takes longer than clearing the plane.
            (1800, 700, 7088, 3544, 7088 + 3544),
        ],
    )
    def test_timestamps_follow_the_decoder_model(
        self, tmp_path: Path, width: int, height: int, decode: int, transfer: int, lead: int
    ) -> None:
        """Like tsMuxeR: decoding started ``lead`` ticks before display, palette at that DTS,
        object ready after its decoding, window transferred just before; the clearing is decoded one
        transfer and 1 ms before its instant. A DTS equal to the previous one moves up one tick.
        """
        path = tmp_path / "piste.sup"
        write_pgs(path, [Display(35.0, 39.0, block(width, height, x=60, y=300))])
        start, shown, hidden = 35 * 90_000 - lead, 35 * 90_000, 39 * 90_000
        assert [(kind, pts, dts) for kind, pts, dts, _ in stamped(path.read_bytes())] == [
            (PCS, 0, 0), (WDS, 1, 1), (END, 2, 2),  # opening
            (PCS, shown, start),
            (WDS, shown - transfer, start + 1),
            (PDS, start + 2, start + 2),
            (ODS, start + decode, start + 3),
            (END, start + decode, start + decode),
            (PCS, hidden, hidden - transfer - 90),
            (WDS, hidden - transfer, hidden - transfer - 89),
            (END, hidden - 90, hidden - 90),
        ]  # fmt: skip

    def test_decoding_times_always_move_forward(self, tmp_path: Path) -> None:
        """Strictly increasing DTS (ffmpeg requires it), PTS never before their DTS, compositions at
        the planned instant — even for a screen too early to be decoded in time, screens that
        replace each other and an object in several segments.
        """
        path = tmp_path / "piste.sup"
        displays = [
            Display(0.03, 1.0, block(1600, 100)),  # before 75 ms: decoding from the opening
            Display(1.1, 2.0, block(40, 20)),  # replaces the previous one without clearing
            Display(2.5, 3.5, Picture(noisy(1800, 120), 1800, 120, 60, 900)),  # 4 fragments
            Display(3.6, 4.0, block(8, 8)),
        ]
        write_pgs(path, displays)
        found = stamped(path.read_bytes())
        dts = [d for _, _, d, _ in found]
        assert dts[0] == 0 and all(b > a for a, b in pairwise(dts))
        assert all(pts >= d for _, pts, d, _ in found)
        compositions = [pts for kind, pts, _, _ in found if kind == PCS]
        times = [0.0, 0.03, 1.1, 2.0, 2.5, 3.6, 4.0]  # clearings at 2.0 and 4.0 s only
        assert compositions == [round(t * 90_000) for t in times]

    def test_stats(self, tmp_path: Path) -> None:
        stats = write_pgs(tmp_path / "piste.sup", [Display(1.0, 2.0, block(40, 20))])
        assert (stats.displays, stats.compositions) == (1, 3)
        assert stats.size_bytes == (tmp_path / "piste.sup").stat().st_size

    def test_an_empty_track_is_just_the_opening(self, tmp_path: Path) -> None:
        assert self.write(tmp_path) == [(0.0, [])]

    @pytest.mark.parametrize(
        ("displays", "message"),
        [
            ([Display(1.0, 2.0, block(40, 20, x=1900))], "hors du cadre"),
            ([Display(2.0, 2.0, block(40, 20))], "sans durée"),
            ([Display(1.0, 3.0, block(40, 20)), Display(2.0, 4.0, block(40, 20))], "chevauchent"),
            ([Display(1.0, 1.05, block(4, 4)), Display(1.1, 2.0, block(40, 20))], "rapprochés"),
        ],
    )
    def test_impossible_streams_are_refused(
        self, tmp_path: Path, displays: list[Display], message: str
    ) -> None:
        with pytest.raises(PgsError, match=message):
            write_pgs(tmp_path / "piste.sup", displays)


def as_matroska_keeps_it(data: bytes) -> bytes:
    """A ``.sup`` as ffmpeg extracts it from a Matroska file: every segment of a display set at
    the instant of its composition, PTS and DTS alike, and each object in a single segment.
    """
    out, pts, waiting = bytearray(), 0, bytearray()
    for kind, stamp, _, payload in stamped(data):
        pts = stamp if kind == PCS else pts
        if kind == ODS:
            waiting += payload if payload[3] & 0x80 else payload[4:]
            if not payload[3] & 0x40:
                continue
            payload, waiting = bytes(waiting[:3]) + b"\xc0" + bytes(waiting[4:]), bytearray()
        out += b"PG" + struct.pack(">IIBH", pts, pts, kind, len(payload)) + payload
    return bytes(out)


class TestRewrite:
    """A PGS track that comes from a video, written again the way ``write_pgs`` writes its own:
    ``write_pgs`` itself is the judge.
    """

    DISPLAYS = (
        Display(1.0, 2.0, block(400, 60)),
        Display(2.5, 2.9, block(1691, 188, x=114, y=850)),
    )

    def test_a_track_written_by_bdstyler_comes_back_as_it_is(self, tmp_path: Path) -> None:
        ours, again = tmp_path / "piste.sup", tmp_path / "encore.sup"
        write_pgs(ours, self.DISPLAYS)
        stats = rewrite_pgs(ours, again)
        assert again.read_bytes() == ours.read_bytes()
        assert (stats.displays, stats.compositions) == (2, 5)
        assert stats.size_bytes == again.stat().st_size

    def test_a_track_kept_by_matroska_gets_the_timestamps_of_the_decoder_model(
        self, tmp_path: Path
    ) -> None:
        ours, theirs = tmp_path / "piste.sup", tmp_path / "source.sup"
        write_pgs(ours, self.DISPLAYS)
        theirs.write_bytes(as_matroska_keeps_it(ours.read_bytes()))
        assert theirs.read_bytes() != ours.read_bytes()
        rewrite_pgs(theirs, theirs)  # in place
        assert theirs.read_bytes() == ours.read_bytes()

    def test_an_object_too_long_for_a_bounded_packet_is_split(self, tmp_path: Path) -> None:
        ours, theirs = tmp_path / "piste.sup", tmp_path / "source.sup"
        picture_ = Picture(noisy(1800, 120), 1800, 120, 60, 900)  # ≈ 216 KiB coded
        write_pgs(ours, [Display(1.0, 2.0, picture_)])
        # the same object in segments of the largest size a ``.sup`` can say (0xFFFF)
        found = stamped(ours.read_bytes())
        data = b"".join(payload[4:] for kind, _, _, payload in found if kind == ODS)
        step = 0xFFFF - 4
        pieces = [data[offset : offset + step] for offset in range(0, len(data), step)]
        out = bytearray()
        for kind, pts, _, payload in found:
            if kind != ODS:
                out += b"PG" + struct.pack(">IIBH", pts, pts, kind, len(payload)) + payload
            elif payload[3] & 0x80:
                for k, piece in enumerate(pieces):
                    flags = (0x80 if k == 0 else 0) | (0x40 if k == len(pieces) - 1 else 0)
                    body = struct.pack(">HBB", 0, 0, flags) + piece
                    out += b"PG" + struct.pack(">IIBH", pts, pts, kind, len(body)) + body
        theirs.write_bytes(bytes(out))
        rewrite_pgs(theirs, theirs)
        assert max(len(payload) for _, _, _, payload in stamped(theirs.read_bytes())) <= 0xFFEF
        assert theirs.read_bytes() == ours.read_bytes()

    def test_a_track_that_starts_late_is_opened_at_zero(self, tmp_path: Path) -> None:
        ours, theirs = tmp_path / "piste.sup", tmp_path / "source.sup"
        write_pgs(ours, self.DISPLAYS)
        opening = sum(13 + len(payload) for _, payload in segments(ours.read_bytes())[:3])
        theirs.write_bytes(as_matroska_keeps_it(ours.read_bytes()[opening:]))  # first set at 1 s
        stats = rewrite_pgs(theirs, theirs)
        assert theirs.read_bytes() == ours.read_bytes()
        assert stats.compositions == 5

    def test_a_set_that_brings_objects_into_a_running_epoch_waits_for_its_windows_only(
        self, tmp_path: Path
    ) -> None:
        ours, theirs = tmp_path / "piste.sup", tmp_path / "source.sup"
        write_pgs(ours, [Display(1.0, 2.0, block(400, 60))])
        data = bytearray(as_matroska_keeps_it(ours.read_bytes()))
        shown = [k for k in range(len(data)) if data[k : k + 2] == b"PG" and data[k + 10] == PCS][1]
        assert data[shown + 13 + 7] == 0x80
        data[shown + 13 + 7] = 0x00  # "normal" instead of "epoch start"
        theirs.write_bytes(bytes(data))
        rewrite_pgs(theirs, theirs)
        (composition,) = [
            (pts, dts) for kind, pts, dts, payload in stamped(theirs.read_bytes())[3:]
            if kind == PCS and payload[10]
        ]  # fmt: skip
        transfer, decode = 68, 135  # 400 × 60 pixels at 256 and 128 Mb/s
        assert composition == (90_000, 90_000 - max(transfer, decode) - transfer)

    def test_sets_too_close_keep_their_order(self, tmp_path: Path) -> None:
        ours, theirs = tmp_path / "piste.sup", tmp_path / "source.sup"
        write_pgs(ours, [Display(1.0, 2.0, block(400, 60)), Display(2.25, 3.0, block(400, 60))])
        data = bytearray(as_matroska_keeps_it(ours.read_bytes()))
        moved = round(2.01 * 90_000)  # the second screen 10 ms after the clearing of the first
        for k in range(len(data)):
            if data[k : k + 2] == b"PG" and data[k + 2 : k + 6] == struct.pack(">I", 202_500):
                data[k + 2 : k + 10] = struct.pack(">II", moved, moved)
        theirs.write_bytes(bytes(data))
        rewrite_pgs(theirs, theirs)
        found = stamped(theirs.read_bytes())
        assert [pts for kind, pts, _, _ in found if kind == PCS][2:4] == [180_000, moved]
        dts = [d for _, _, d, _ in found]
        assert all(b > a for a, b in pairwise(dts))
        assert all(pts >= d for _, pts, d, _ in found)

    def test_a_set_cut_short_is_closed(self, tmp_path: Path) -> None:
        ours, theirs = tmp_path / "piste.sup", tmp_path / "source.sup"
        write_pgs(ours, self.DISPLAYS)
        theirs.write_bytes(ours.read_bytes()[:-13])  # the last end segment is missing
        rewrite_pgs(theirs, theirs)
        assert theirs.read_bytes() == ours.read_bytes()

    def test_an_empty_track_becomes_the_opening(self, tmp_path: Path) -> None:
        ours, theirs = tmp_path / "piste.sup", tmp_path / "source.sup"
        write_pgs(ours, [])
        theirs.write_bytes(b"")
        stats = rewrite_pgs(theirs, theirs)
        assert theirs.read_bytes() == ours.read_bytes()
        assert (stats.displays, stats.compositions) == (0, 1)

    def test_an_empty_track_is_opened_at_the_size_of_the_disc(self, tmp_path: Path) -> None:
        ours, theirs = tmp_path / "piste.sup", tmp_path / "source.sup"
        write_pgs(ours, [], size=(1280, 720))
        theirs.write_bytes(b"")
        rewrite_pgs(theirs, theirs, (1280, 720))
        assert theirs.read_bytes() == ours.read_bytes()
        (opening,) = [payload for kind, payload in segments(theirs.read_bytes()) if kind == PCS]
        assert struct.unpack_from(">HH", opening) == (1280, 720)
        # without a size it is a 1080 disc's, as it has been
        other = tmp_path / "autre.sup"
        other.write_bytes(b"")
        rewrite_pgs(other, other)
        (opening,) = [payload for kind, payload in segments(other.read_bytes()) if kind == PCS]
        assert struct.unpack_from(">HH", opening) == (1920, 1080)

    @pytest.mark.parametrize("disc", [(1920, 1080), (1280, 720)], ids=["1080", "720"])
    def test_a_track_with_compositions_keeps_the_picture_size_it_has(
        self, tmp_path: Path, disc: tuple[int, int]
    ) -> None:
        # the plan only keeps a stream made for the picture of the disc: the size is the stream's
        ours, theirs = tmp_path / "piste.sup", tmp_path / "source.sup"
        write_pgs(ours, [Display(1.0, 2.0, block(400, 60, y=600))], size=(1280, 720))
        theirs.write_bytes(as_matroska_keeps_it(ours.read_bytes()))
        rewrite_pgs(theirs, theirs, disc)
        assert theirs.read_bytes() == ours.read_bytes()
        sizes = {
            struct.unpack_from(">HH", payload)
            for kind, payload in segments(theirs.read_bytes())
            if kind == PCS
        }
        assert sizes == {(1280, 720)}

    def test_a_720_track_that_starts_late_is_opened_at_its_own_size(self, tmp_path: Path) -> None:
        ours, theirs = tmp_path / "piste.sup", tmp_path / "source.sup"
        write_pgs(ours, [Display(1.0, 2.0, block(400, 60, y=600))], size=(1280, 720))
        opening = sum(13 + len(payload) for _, payload in segments(ours.read_bytes())[:3])
        theirs.write_bytes(as_matroska_keeps_it(ours.read_bytes()[opening:]))
        rewrite_pgs(theirs, theirs)  # no size: the one of the first composition is used
        assert theirs.read_bytes() == ours.read_bytes()

    @pytest.mark.parametrize(
        ("data", "message"),
        [
            (b"RIFF" + bytes(20), "pas un flux PGS"),
            (b"PG" + bytes(5), "tronqué"),
            (b"PG" + struct.pack(">IIBH", 0, 0, PCS, 11) + bytes(4), "tronqué"),
            (b"PG" + struct.pack(">IIBH", 0, 0, PCS, 4) + bytes(4), "Composition PGS illisible"),
            (
                b"PG" + struct.pack(">IIBH", 0, 0, PCS, 11) + bytes(11)
                + b"PG" + struct.pack(">IIBH", 0, 0, ODS, 6) + bytes(6),
                "Objet PGS illisible",
            ),
            (
                b"PG" + struct.pack(">IIBH", 0, 0, PCS, 11) + bytes(11)
                + b"PG" + struct.pack(">IIBH", 0, 0, WDS, 3) + b"\x02" + bytes(2),
                "Fenêtre PGS illisible",
            ),
        ],
    )  # fmt: skip
    def test_what_is_not_a_pgs_stream_is_refused(
        self, tmp_path: Path, data: bytes, message: str
    ) -> None:
        source = tmp_path / "source.sup"
        source.write_bytes(data)
        with pytest.raises(PgsError, match=message):
            rewrite_pgs(source, tmp_path / "piste.sup")
        assert not (tmp_path / "piste.sup").exists()
