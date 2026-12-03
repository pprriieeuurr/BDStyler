"""Flux PGS : palette, quantification, codage par plages, compositions — relus par ``bdmvkit.pgs``.

``bdmvkit.pgs.decode`` / ``unrle`` sont une implémentation indépendante de la nôtre : on s'en sert
de juge. Le décodeur de ffmpeg est exercé par ``tests/integration/test_subtitles_pipeline.py``.
"""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import pytest

from bdstyler.bdmv.pgs import MIN_GAP_S, Display, PgsError, palette, quantize, rle, write_pgs
from bdstyler.subtitles import Picture

kit = pytest.importorskip("bdmvkit.pgs")

WHITE = bytes([255, 255, 255, 255])
BLACK = bytes([0, 0, 0, 255])
CLEAR = bytes([0, 0, 0, 0])


def picture(rows: list[bytes], x: int = 100, y: int = 900) -> Picture:
    """Image RGBA à partir de lignes de pixels (chaque pixel = 4 octets)."""
    width = len(rows[0]) // 4
    return Picture(rgba=b"".join(rows), width=width, height=len(rows), x=x, y=y)


def block(width: int, height: int, pixel: bytes = WHITE, x: int = 100, y: int = 900) -> Picture:
    return picture([pixel * width] * height, x, y)


def noisy(width: int, height: int) -> bytes:
    """Pixels RGBA blancs et noirs en alternance : une plage par pixel, un octet codé chacun."""
    return (WHITE + BLACK) * (width * height // 2)


def segments(data: bytes) -> list[tuple[int, bytes]]:
    """(type, charge) de chaque segment d'un ``.sup`` : « PG », PTS, DTS, type, longueur, charge."""
    return [(kind, payload) for kind, _, _, payload in stamped(data)]


def stamped(data: bytes) -> list[tuple[int, int, int, bytes]]:
    """(type, PTS, DTS, charge) de chaque segment d'un ``.sup``."""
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
        assert [entry[0] for entry in entries] == list(range(241))
        white = entries[-1]  # mélange maximal (texte), opacité maximale
        black = entries[15]  # mélange 0 (contour), opacité maximale
        assert white[1:] == (235, 128, 128, 255) and black[1:] == (16, 128, 128, 255)

    def test_colours_follow_the_style(self) -> None:
        yellow = palette("#FFFF00", "#000000")[-1]
        assert yellow[1] > 200 and yellow[3] < 128  # luminance forte, Cb bas : jaune

    def test_bad_colours(self) -> None:
        with pytest.raises(PgsError, match="RRGGBB"):
            palette("blanc", "#000000")


class TestQuantize:
    def test_crops_to_visible_pixels_and_places_them(self) -> None:
        rows = [CLEAR * 20] * 3 + [CLEAR * 5 + WHITE * 10 + CLEAR * 5] * 9 + [CLEAR * 20] * 2
        indices, width, height, x, y = quantize(picture(rows, x=100, y=900))  # type: ignore[misc]
        assert (width, height, x, y) == (10, 9, 105, 903)
        assert set(indices) == {240}  # blanc opaque : dernier index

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
        assert (width, height) == (8, 8)  # le transparent de droite est recadré
        assert pixels[:8] == bytes([240] * 4 + [15] * 4)
        assert colours[240] == (235, 128, 128, 255) and colours[15] == (16, 128, 128, 255)

    def test_large_objects_are_split_into_several_segments(self, tmp_path: Path) -> None:
        path = tmp_path / "piste.sup"
        write_pgs(path, [Display(1.0, 2.0, Picture(noisy(1800, 120), 1800, 120, 60, 900))])
        objects = [payload for kind, payload in segments(path.read_bytes()) if kind == 0x15]
        assert len(objects) == 4  # 216 000 octets codés : quatre fragments
        flags = [payload[3] for payload in objects]
        assert flags == [0x80, 0x00, 0x00, 0x40]  # premier … dernier de la suite
        (_, pictures, _) = kit.decode(path.read_bytes())[1]
        assert pictures[0][2:4] == (1800, 120)

    def test_every_segment_fits_a_bounded_pes_packet(self, tmp_path: Path) -> None:
        """La longueur d'un PES (16 bits) compte 3 octets d'en-tête, 10 de PTS et DTS, puis le
        segment entier : au-delà, ffmpeg écrit 0, ce qu'une platine a refusé (QUALIFICATION, C9)."""
        path = tmp_path / "piste.sup"
        write_pgs(path, [Display(1.0, 2.0, Picture(noisy(1800, 120), 1800, 120, 60, 900))])
        found = segments(path.read_bytes())
        assert max(3 + 10 + 3 + len(payload) for _, payload in found) <= 0xFFFF
        first = next(payload for kind, payload in found if kind == 0x15)
        assert len(first) == 0xFFEF  # remplis au maximum : 0xFFE4 octets d'image (BDSup2Sub)

    @pytest.mark.parametrize(
        ("width", "height", "decode", "transfer", "lead"),
        [
            # 1691 × 188 (sous-titre FR n° 4 du disque d'essai) : 317 908 pixels, décodés en
            # 1789 tics à 128 Mb/s, transférés en 895 à 256 Mb/s ; avant eux, l'effacement du
            # plan 1920 × 1080 (5832 tics, 64,8 ms) est le plus long.
            (1691, 188, 1789, 895, 5832 + 895),
            # 1800 × 700 : décoder l'objet (7088 tics) prend plus longtemps qu'effacer le plan.
            (1800, 700, 7088, 3544, 7088 + 3544),
        ],
    )
    def test_timestamps_follow_the_decoder_model(
        self, tmp_path: Path, width: int, height: int, decode: int, transfer: int, lead: int
    ) -> None:
        """Comme tsMuxeR : décodage commencé ``lead`` tics avant l'affichage, palette à ce DTS,
        objet prêt après son décodage, fenêtre transférée juste avant ; l'effacement se décode un
        transfert et 1 ms avant son instant. Un DTS égal au précédent avance d'un tic."""
        path = tmp_path / "piste.sup"
        write_pgs(path, [Display(35.0, 39.0, block(width, height, x=60, y=300))])
        start, shown, hidden = 35 * 90_000 - lead, 35 * 90_000, 39 * 90_000
        assert [(kind, pts, dts) for kind, pts, dts, _ in stamped(path.read_bytes())] == [
            (PCS, 0, 0), (WDS, 1, 1), (END, 2, 2),  # ouverture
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
        """DTS strictement croissants (ffmpeg l'exige), PTS jamais avant leur DTS, compositions à
        l'instant prévu — même pour un écran trop tôt pour être décodé à temps, des écrans qui se
        remplacent et un objet en plusieurs segments."""
        path = tmp_path / "piste.sup"
        displays = [
            Display(0.03, 1.0, block(1600, 100)),  # avant 75 ms : décodage dès l'ouverture
            Display(1.1, 2.0, block(40, 20)),  # remplace le précédent sans effacement
            Display(2.5, 3.5, Picture(noisy(1800, 120), 1800, 120, 60, 900)),  # 4 fragments
            Display(3.6, 4.0, block(8, 8)),
        ]
        write_pgs(path, displays)
        found = stamped(path.read_bytes())
        dts = [d for _, _, d, _ in found]
        assert dts[0] == 0 and all(b > a for a, b in pairwise(dts))
        assert all(pts >= d for _, pts, d, _ in found)
        compositions = [pts for kind, pts, _, _ in found if kind == PCS]
        times = [0.0, 0.03, 1.1, 2.0, 2.5, 3.6, 4.0]  # effacements à 2,0 et 4,0 s seulement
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
