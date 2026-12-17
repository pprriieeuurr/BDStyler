"""Pictures with colors of their own as PGS (``bdmv/pgs_bitmap.py``, release 1.5.0, EXPERIMENTAL).

``bdmvkit.pgs`` (an implementation independent of ours) reads the streams back, and its own
``ycbcr`` gives the colors the palette must hold. That a decoder shows them is checked in
``test_pgs_bitmap_decode.py`` (ffmpeg); that a set-top player does has not been tried.
"""

from __future__ import annotations

import hashlib
import os
import random
import subprocess
import sys
import textwrap
from itertools import pairwise
from pathlib import Path

import pytest

from bdstyler.bdmv import pgs
from bdstyler.bdmv.pgs import MIN_GAP_S, Display, PgsError, quantize, rle, write_pgs
from bdstyler.bdmv.pgs_bitmap import (
    MAX_COLORS,
    BitmapDisplay,
    BitmapObject,
    quantize_bitmap,
    write_bitmap_pgs,
)
from bdstyler.subtitles import Picture

from .pgs_bitmap_support import (
    WHITE,
    YELLOW,
    Canvas,
    decoded_over_grey,
    distinct_visible,
    errors,
    gradient,
    lettering,
    noisy,
    pixel_at,
    psnr,
    read,
    source_over_grey,
    vobsub_like,
)
from .test_pgs import ODS, PCS, PDS, block, segments, stamped

kit = pytest.importorskip("bdmvkit.pgs")

TRANSPARENT = (0, 16, 128, 128, 0)


def made(picture: Picture, limit: int = MAX_COLORS) -> BitmapObject:
    obj = quantize_bitmap(picture, limit=limit)
    assert obj is not None
    return obj


def stream(
    tmp_path: Path,
    *shown: tuple[float, float, BitmapObject | None],
    name: str = "piste.sup",
    size: tuple[int, int] = (1920, 1080),
) -> Path:
    path = tmp_path / name
    write_bitmap_pgs(path, [BitmapDisplay(*each) for each in shown], size=size)
    return path


def judged_colour(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """(Y, Cr, Cb) of a color by ``bdmvkit``, not by us."""
    y, cb, cr = kit.ycbcr(rgb)
    return y, cr, cb


class TestAnExactPalette:
    """A DVD subpicture has four colors at four opacities: the palette holds those and nothing
    else, and every pixel goes back to its own color and opacity.
    """

    def test_every_pixel_gives_its_color_and_opacity_back(self, tmp_path: Path) -> None:
        picture = vobsub_like()
        obj = made(picture)
        assert obj.entries[0] == TRANSPARENT
        assert len(obj.entries) == 1 + 16
        (_, shown, colours) = read(stream(tmp_path, (1.0, 2.0, obj)))[1]
        ((x, y, width, height, indices),) = shown
        assert (x, y, width, height) == (110, 906, 40, 32)  # the 7 levels of noise are not in it
        used = set()
        for row in range(height):
            for column in range(width):
                red, green, blue, alpha = pixel_at(
                    picture, x - picture.x + column, y - picture.y + row
                )
                index = indices[row * width + column]
                if alpha < 8:
                    assert index == 0
                else:
                    assert colours[index] == (*judged_colour((red, green, blue)), alpha)
                    used.add(colours[index])
        assert len(used) == 16
        assert {entry for index, entry in colours.items() if index} == used  # nothing else
        assert sorted(colours) == list(range(17))  # one after the other from 1

    def test_the_opacity_of_8_counts_and_that_of_7_does_not(self, tmp_path: Path) -> None:
        canvas = Canvas(24, 12)
        canvas.rect(4, 2, 16, 8, WHITE, 255)
        canvas.set(3, 5, YELLOW, 8)  # the least that counts
        canvas.set(2, 5, YELLOW, 7)  # the most that does not
        obj = made(canvas.picture(0, 0))
        assert (obj.x, obj.visible) == (3, (17, 8))  # the box starts at the pixel of 8
        (_, shown, colours) = read(stream(tmp_path, (1.0, 2.0, obj)))[1]
        ((_, _, width, _, indices),) = shown
        assert colours[indices[3 * width]] == (*judged_colour(YELLOW), 8)

    def test_a_limit_below_the_number_of_colors_merges_them(self) -> None:
        picture = vobsub_like()
        assert len(made(picture, limit=16).entries) == 17
        assert len(made(picture, limit=5).entries) == 6
        assert len(made(picture, limit=1).entries) == 2

    @pytest.mark.parametrize("limit", [0, MAX_COLORS + 1, 255, 256])
    def test_a_limit_the_format_does_not_allow_is_refused(self, limit: int) -> None:
        with pytest.raises(ValueError, match="limit"):
            quantize_bitmap(vobsub_like(), limit=limit)


class TestMoreColorsThanThePaletteHolds:
    def test_a_scaled_up_subpicture_fits_in_254_colors_and_looks_the_same(
        self, tmp_path: Path
    ) -> None:
        picture = lettering()
        assert distinct_visible(picture) > 900  # what ffmpeg's scaler makes of a few colors
        obj = made(picture)
        ids = [entry[0] for entry in obj.entries]
        assert ids == list(range(len(ids)))  # one after the other, from the transparent one
        assert len(ids) == MAX_COLORS + 1 and 255 not in ids
        assert obj.entries[0] == TRANSPARENT
        path = stream(tmp_path, (1.0, 2.0, obj))
        (palette,) = [payload for kind, payload in segments(path.read_bytes()) if kind == PDS]
        assert len(palette) == 2 + 5 * (MAX_COLORS + 1) <= 2 + 5 * 255
        (_, shown, colours) = read(path)[1]
        ((x, y, width, height, indices),) = shown
        expected = source_over_grey(picture, x - picture.x, y - picture.y, width, height)
        found = decoded_over_grey(indices, colours)
        assert psnr(expected, found) >= 40
        assert errors(expected, found)[0] < 1.0  # on average, less than one level of 255

    def test_the_worst_case_has_a_different_color_in_every_pixel(self, tmp_path: Path) -> None:
        picture = gradient()
        assert distinct_visible(picture) > 4000
        obj = made(picture)
        assert len(obj.entries) == MAX_COLORS + 1
        (_, shown, colours) = read(stream(tmp_path, (1.0, 2.0, obj)))[1]
        ((x, y, width, height, indices),) = shown
        expected = source_over_grey(picture, x - picture.x, y - picture.y, width, height)
        assert psnr(expected, decoded_over_grey(indices, colours)) >= 30
        assert max(indices) <= MAX_COLORS

    def test_random_colors_still_give_a_valid_palette(self) -> None:
        obj = made(noisy(60, 40))
        assert [entry[0] for entry in obj.entries] == list(range(MAX_COLORS + 1))
        assert all(entry[4] == 255 for entry in obj.entries[1:])  # opaque in, opaque out

    def test_the_colors_of_many_pixels_are_kept_apart_before_those_of_a_few(self) -> None:
        """Two colors of 1000 pixels each, a little apart, and two of one pixel each, further
        apart: with three entries the first two have one each, whatever the spread of the rest.
        """
        pixels = [(0, 50, 50)] * 1000 + [(40, 50, 50)] * 1000 + [(200, 50, 50), (255, 50, 50)]
        rgba = b"".join(bytes((*pixel, 255)) for pixel in pixels)
        obj = made(Picture(rgba, 77, 26, 0, 0), limit=3)
        found = {entry[1:4] for entry in obj.entries[1:]}
        assert len(found) == 3
        assert {judged_colour((0, 50, 50)), judged_colour((40, 50, 50))} <= found

    def test_a_color_that_nearly_all_pixels_have_keeps_an_entry_of_its_own(self) -> None:
        canvas = Canvas(40, 20)
        canvas.rect(0, 0, 40, 20, WHITE)
        for k in range(30):  # thirty other colors, one pixel each
            canvas.set(k, 0, (k * 8, 255 - k * 8, 7 * k % 256))
        obj = made(canvas.picture(0, 0), limit=4)
        assert len(obj.entries) <= 5
        assert (*judged_colour(WHITE), 255) in [entry[1:] for entry in obj.entries]


class TestDeterminism:
    def test_the_same_picture_gives_the_same_object_and_the_same_bytes(
        self, tmp_path: Path
    ) -> None:
        picture = lettering()
        first, second = made(picture), made(picture)
        assert first == second
        one = stream(tmp_path, (1.0, 2.0, first), name="un.sup").read_bytes()
        two = stream(tmp_path, (1.0, 2.0, second), name="deux.sup").read_bytes()
        assert one == two

    @pytest.mark.parametrize(("count", "limit"), [(300, 40), (200, MAX_COLORS)])
    def test_colors_of_equal_weight_are_ordered_the_same_whatever_the_order_of_the_pixels(
        self, count: int, limit: int
    ) -> None:
        """Colors of one pixel each, twenty of them with the same red, the widest of their
        coordinates: the cut falls among colors that are equal on it, and the palette must not
        depend on where in the picture each color is (nor, with room for all, its order).
        """
        colours = [(k // 20 * 17, k % 20, 0, 255) for k in range(count)]  # 20 colors per red
        assert len(set(colours)) == count
        palettes = []
        for seed in (1, 2, 3):
            shuffled = colours[:]
            random.Random(seed).shuffle(shuffled)
            rgba = b"".join(bytes(pixel) for pixel in shuffled)
            palettes.append(made(Picture(rgba, count // 10, 10, 0, 0), limit=limit).entries)
        assert palettes[0] == palettes[1] == palettes[2]
        assert len(palettes[0]) == min(count, limit) + 1

    def test_interpreters_with_other_hash_seeds_write_the_same_stream(self, tmp_path: Path) -> None:
        script = textwrap.dedent(
            """
            import hashlib, random, sys
            from pathlib import Path
            from bdstyler.bdmv.pgs_bitmap import BitmapDisplay, quantize_bitmap, write_bitmap_pgs
            from bdstyler.subtitles import Picture

            generator = random.Random(7)
            pixels = bytearray()
            for _ in range(90 * 40):
                pixels += bytes((generator.randrange(0, 256, 17), generator.randrange(256),
                                 generator.randrange(0, 256, 5), generator.randrange(8, 256)))
            obj = quantize_bitmap(Picture(bytes(pixels), 90, 40, 20, 30))
            path = Path(sys.argv[1])
            write_bitmap_pgs(path, [BitmapDisplay(1.0, 2.0, obj)])
            print(hashlib.sha256(path.read_bytes()).hexdigest())
            """
        )
        digests = set()
        for seed in ("0", "1", "12345"):
            done = subprocess.run(
                [sys.executable, "-c", script, str(tmp_path / f"{seed}.sup")],
                capture_output=True,
                text=True,
                timeout=120,
                check=True,
                env={**os.environ, "PYTHONHASHSEED": seed},
            )
            digests.add(done.stdout.strip())
        assert len(digests) == 1 and len(digests.pop()) == 64

    def test_one_stream_is_pinned_byte_for_byte(self, tmp_path: Path) -> None:
        """The quantizer and the writer give the same bytes on every machine and from one
        release to the next: a change that shows here is a change of what reaches the disc.
        """
        path = stream(tmp_path, (1.0, 2.0, made(lettering())), (3.0, 4.0, made(vobsub_like())))
        assert (
            hashlib.sha256(path.read_bytes()).hexdigest()
            == "aa99a4eea6394f42fad92e386d52e4d059a952001c95b9062ee0f139ad5bc489"
        )


class TestTheColorsAreTheStraightOnes:
    """The picture carries *straight* opacity: a yellow pixel at one quarter opacity is yellow,
    not a dark yellow; the palette must say yellow with that opacity.
    """

    def test_a_faint_edge_of_a_yellow_letter_is_still_yellow(self, tmp_path: Path) -> None:
        canvas = Canvas(40, 30)
        canvas.rect(5, 4, 20, 12, YELLOW, 64)
        canvas.rect(8, 7, 14, 6, YELLOW, 255)
        for k in range(400):  # enough other colors to need the median cut
            color = (k % 256, (k * 5) % 256, k // 256 * 90)
            canvas.set(k % 40, 17 + k // 40, color, 8 + k % 200)
        picture = canvas.picture(0, 0)
        assert distinct_visible(picture) > MAX_COLORS
        (_, shown, colours) = read(stream(tmp_path, (1.0, 2.0, made(picture))))[1]
        ((x, y, width, _, indices),) = shown
        luma = judged_colour(YELLOW)[0]
        ring = colours[indices[(4 + 2 - y) * width + (5 + 2 - x)]]  # a pixel of the faint ring
        assert pixel_at(picture, 7, 6)[3] == 64
        assert 60 <= ring[3] <= 68  # as faint as it was
        assert abs(ring[0] - luma) < 12  # as light as yellow (not darkened by its opacity)
        assert ring[2] < 60  # and as yellow: low Cb

    def test_an_edge_between_yellow_and_black_stays_between_the_two(self, tmp_path: Path) -> None:
        canvas = Canvas(40, 10)
        for column in range(40):
            mix = column / 39
            canvas.rect(column, 0, 1, 10, (round(255 * mix), round(255 * mix), 0))
        obj = made(canvas.picture(0, 0), limit=6)
        (_, shown, colours) = read(stream(tmp_path, (1.0, 2.0, obj)))[1]
        ((_, _, width, _, indices),) = shown
        lumas = [colours[indices[column]][0] for column in range(width)]
        assert all(16 <= luma <= judged_colour(YELLOW)[0] for luma in lumas)
        assert all(a <= b for a, b in pairwise(lumas))  # the ramp keeps its order

    def test_the_noise_of_a_nearly_transparent_pixel_does_not_move_a_color(self) -> None:
        """Pixels of opacity 8 to 12 whose colors are all over the place must not drag the
        opaque white and the opaque yellow away from themselves.
        """
        canvas = Canvas(40, 40)
        canvas.rect(2, 2, 12, 12, WHITE)
        canvas.rect(20, 2, 12, 12, YELLOW)
        generator = random.Random(5)
        for row in range(20, 40):
            for column in range(40):
                noise = (
                    generator.randrange(256),
                    generator.randrange(256),
                    generator.randrange(256),
                )
                canvas.set(column, row, noise, 8 + generator.randrange(5))
        obj = made(canvas.picture(0, 0), limit=12)
        opaque = {entry[1:4] for entry in obj.entries if entry[4] == 255}
        assert opaque == {judged_colour(WHITE), judged_colour(YELLOW)}


class TestCropAndSize:
    def test_the_object_is_the_box_of_the_visible_pixels_and_keeps_its_place(self) -> None:
        canvas = Canvas(60, 30)
        canvas.rect(10, 5, 20, 12, WHITE)
        canvas.rect(0, 0, 60, 2, WHITE, 7)  # not visible: out of the box
        obj = made(canvas.picture(x=300, y=700))
        assert (obj.width, obj.height, obj.x, obj.y, obj.visible) == (20, 12, 310, 705, (20, 12))

    def test_small_objects_are_padded_to_8_by_8_at_the_right_and_the_bottom(
        self, tmp_path: Path
    ) -> None:
        obj = made(block(3, 2))
        assert (obj.width, obj.height, obj.x, obj.y, obj.visible) == (8, 8, 100, 900, (3, 2))
        (_, shown, _) = read(stream(tmp_path, (1.0, 2.0, obj)))[1]
        ((x, y, width, height, indices),) = shown
        assert (x, y, width, height) == (100, 900, 8, 8)
        assert indices[:8] == bytes([1] * 3 + [0] * 5) and indices[8:16] == bytes([1] * 3 + [0] * 5)
        assert indices[16:] == bytes(48)

    def test_nothing_visible_is_no_object_and_no_screen(self, tmp_path: Path) -> None:
        assert quantize_bitmap(block(10, 10, bytes([255, 255, 255, 7]))) is None
        write_pgs(tmp_path / "vide.sup", [])  # the opening alone
        path = stream(tmp_path, (1.0, 2.0, None))
        assert path.read_bytes() == (tmp_path / "vide.sup").read_bytes()
        assert write_bitmap_pgs(tmp_path / "x.sup", []).compositions == 1

    def test_a_screen_without_object_is_skipped_as_if_it_was_not_there(
        self, tmp_path: Path
    ) -> None:
        obj = made(block(40, 20))
        shown = [BitmapDisplay(1.0, 2.0, obj), BitmapDisplay(4.0, 5.0, obj)]
        stats = write_bitmap_pgs(
            tmp_path / "a.sup", [shown[0], BitmapDisplay(2.0, 3.0, None), shown[1]]
        )
        assert (stats.displays, stats.compositions) == (2, 5)
        assert write_bitmap_pgs(tmp_path / "b.sup", shown) == stats
        assert (tmp_path / "a.sup").read_bytes() == (tmp_path / "b.sup").read_bytes()

    def test_a_whole_frame_with_a_small_object_in_it_is_cropped(self, tmp_path: Path) -> None:
        frame = Canvas(1920, 1080)
        frame.rect(700, 900, 300, 60, YELLOW)
        obj = made(frame.picture(0, 0))
        assert (obj.x, obj.y, obj.width, obj.height) == (700, 900, 300, 60)
        (_, shown, _) = read(stream(tmp_path, (1.0, 2.0, obj)))[1]
        assert shown[0][:4] == (700, 900, 300, 60)

    def test_an_object_padded_past_the_edge_of_the_frame_is_moved_inside_as_the_text_is(
        self, tmp_path: Path
    ) -> None:
        """3 × 2 visible pixels in the last corner: the object (8 × 8) does not fit as it is, and
        what is shown is within the frame: it is the object that is moved, as in ``write_pgs``.
        """
        picture = block(3, 2, x=1917, y=1078)
        obj = made(picture)
        assert (obj.x, obj.y, obj.visible) == (1917, 1078, (3, 2))
        path = stream(tmp_path, (1.0, 2.0, obj))
        (_, shown, _) = read(path)[1]
        assert shown[0][:4] == (1912, 1072, 8, 8)
        write_pgs(tmp_path / "texte.sup", [Display(1.0, 2.0, picture)])
        (_, text_shown, _) = read(tmp_path / "texte.sup")[1]
        assert text_shown[0][:4] == (1912, 1072, 8, 8)  # the same place

    def test_inconsistent_pictures_are_refused(self) -> None:
        with pytest.raises(PgsError, match="incohérente"):
            quantize_bitmap(Picture(rgba=b"\x00" * 10, width=4, height=4, x=0, y=0))

    @pytest.mark.parametrize(
        ("kind", "message"),
        [
            ("right", "hors du cadre"),
            ("bottom", "hors du cadre"),
            ("left", "hors du cadre"),
            ("top", "hors du cadre"),
            ("no time", "sans durée"),
            ("overlap", "chevauchent"),
            ("close", "rapprochés"),
        ],
    )
    def test_impossible_streams_are_refused_as_the_text_path_refuses_them(
        self, tmp_path: Path, kind: str, message: str
    ) -> None:
        def at(x: int, y: int) -> BitmapObject:
            return made(block(40, 20, x=x, y=y))

        plans = {
            "right": [(1.0, 2.0, at(1900, 900))],
            "bottom": [(1.0, 2.0, at(100, 1070))],
            "left": [(1.0, 2.0, at(-5, 900))],
            "top": [(1.0, 2.0, at(100, -5))],
            "no time": [(2.0, 2.0, at(100, 900))],
            "overlap": [(1.0, 3.0, at(100, 900)), (2.0, 4.0, at(100, 900))],
            "close": [(1.0, 1.05, at(100, 900)), (1.1, 2.0, at(100, 900))],
        }
        with pytest.raises(PgsError, match=message) as found:
            stream(tmp_path, *plans[kind])
        # the text path says the same, in the same words, of the same pictures
        text = [
            Display(start, end, block(40, 20, x=obj.x, y=obj.y)) for start, end, obj in plans[kind]
        ]
        with pytest.raises(PgsError) as expected:
            write_pgs(tmp_path / "texte.sup", text)
        assert str(found.value) == str(expected.value)


class TestSegments:
    def test_a_big_object_is_split_into_bounded_segments(self, tmp_path: Path) -> None:
        obj = made(noisy(300, 300))
        assert len(obj.coded) > 65_519  # more than one ODS can hold
        path = stream(tmp_path, (1.0, 2.0, obj))
        found = segments(path.read_bytes())
        parts = [payload for kind, payload in found if kind == ODS]
        assert len(parts) >= 2
        assert [payload[3] for payload in parts] == [0x80] + [0x00] * (len(parts) - 2) + [0x40]
        assert len(parts[0]) == 0xFFEF  # filled to the bound
        assert max(3 + 10 + 3 + len(payload) for _, payload in found) <= 0xFFFF  # bounded PES
        data = b"".join(payload[4:] for payload in parts)
        assert int.from_bytes(data[:3], "big") == len(obj.coded) + 4
        assert len(data) == 3 + 4 + len(obj.coded) and data[7:] == obj.coded
        (_, shown, _) = read(path)[1]
        assert shown[0][2:4] == (300, 300)

    def test_the_stamps_follow_the_decoder_model(self, tmp_path: Path) -> None:
        path = stream(tmp_path, (1.0, 2.0, made(noisy(300, 300))))
        found = stamped(path.read_bytes())
        dts = [d for _, _, d, _ in found]
        assert dts[0] == 0 and all(b > a for a, b in pairwise(dts))  # only the opening is at 0
        assert all(pts >= d for _, pts, d, _ in found)
        # PCS at 1.0 s, decoded from the clearing of the plane (5832 ticks) and the transfer
        # of the window (90,000 pixels at 256 Mb/s: 254 ticks)
        (shown,) = [each for each in found if each[0] == PCS and each[1] == 90_000]
        assert shown[1] - shown[2] == 5832 + 254

    @pytest.mark.parametrize(
        ("frame", "limit"), [((1920, 1080), 0.1944), ((1280, 720), 0.0864)], ids=["1080", "720"]
    )
    def test_whatever_the_size_of_the_object_the_lead_is_less_than_the_gap(
        self, tmp_path: Path, frame: tuple[int, int], limit: float
    ) -> None:
        """The decoder model needs at most 194.4 ms (the whole plane cleared, an object as large
        as the plane decoded and transferred), below the 0.2 s between two screens: no picture
        can make a screen start before the previous one is cleared, so none is ever refused.
        """
        canvas = Canvas(*frame).bands((WHITE, YELLOW, (255, 0, 0), (0, 255, 255)))
        obj = made(canvas.picture(0, 0))
        assert (obj.width, obj.height) == frame
        path = stream(tmp_path, (1.0, 3.0, obj), size=frame)
        (shown,) = [each for each in stamped(path.read_bytes()) if each[0] == PCS and each[1] > 0][
            :1
        ]
        assert (shown[1] - shown[2]) / 90_000 == pytest.approx(limit, abs=3e-5)
        assert (shown[1] - shown[2]) / 90_000 < MIN_GAP_S


class TestOnePalettePerDisplay:
    def test_every_screen_has_its_own_palette_and_starts_an_epoch(self, tmp_path: Path) -> None:
        yellow, white = Canvas(30, 12), Canvas(30, 12)
        yellow.rect(0, 0, 30, 12, YELLOW)
        white.rect(0, 0, 30, 12, WHITE)
        first, second = made(yellow.picture()), made(white.picture())
        path = stream(tmp_path, (1.0, 2.0, first), (4.0, 5.0, second))
        found = stamped(path.read_bytes())
        palettes = [payload for kind, _, _, payload in found if kind == PDS]
        assert len(palettes) == 2 and palettes[0] != palettes[1]
        assert palettes[0][2:] == first.palette and palettes[1][2:] == second.palette
        states = [payload[7] for kind, _, _, payload in found if kind == PCS and payload[10]]
        assert states == [0x80, 0x80]  # both bring an object and start an epoch
        read_back = [colours for _, shown, colours in read(path) if shown]
        assert read_back[0][1] != read_back[1][1]  # the first entry of each palette

    def test_a_screen_that_comes_close_after_another_replaces_it_without_a_clearing(
        self, tmp_path: Path
    ) -> None:
        obj = made(block(40, 20))
        gap = MIN_GAP_S / 2
        close = stream(tmp_path, (1.0, 2.0, obj), (2.0 + gap, 3.0, obj), name="close.sup")
        assert [time for time, _, _ in read(close)] == pytest.approx([0.0, 1.0, 2.0 + gap, 3.0])
        far = stream(tmp_path, (1.0, 2.0, obj), (2.0 + MIN_GAP_S, 3.0, obj), name="far.sup")
        assert [time for time, _, _ in read(far)] == pytest.approx(
            [0.0, 1.0, 2.0, 2.0 + MIN_GAP_S, 3.0]
        )


class TestTheTextPathIsUntouched:
    def test_the_public_names_of_pgs_are_the_ones_the_text_path_uses(self, tmp_path: Path) -> None:
        """A stream of the text path put together from the public names, step by step, is the
        stream that ``write_pgs`` writes: ``show_coded`` and the others are the same functions.
        """
        picture = block(120, 30, x=500, y=950)
        indices, width, height, x, y = quantize(picture)  # type: ignore[misc]
        built = pgs.opening((1920, 1080))
        built += pgs.show_coded(
            pgs.ticks(1.0), (1920, 1080), 1, rle(indices, width, height), width, height, x, y,
            pgs.palette("#FFFFFF", "#000000"),
        )  # fmt: skip
        built += pgs.clear_window(pgs.ticks(2.5), (1920, 1080), 2, (x, y, width, height))
        write_pgs(tmp_path / "texte.sup", [Display(1.0, 2.5, picture)])
        assert pgs.stamp(built) == (tmp_path / "texte.sup").read_bytes()

    def test_the_visible_box_is_what_quantize_crops_to(self) -> None:
        canvas = Canvas(50, 30)
        canvas.rect(10, 4, 20, 10, WHITE)
        picture = canvas.picture(0, 0)
        box = pgs.visible_box(picture)
        assert box is not None
        assert (box.top, box.bottom, box.left, box.right) == (4, 13, 10, 29)
        assert len(box.alpha) == len(box.visible) == 50 * 30
        assert box.visible.count(1) == 200
        assert pgs.visible_box(block(10, 10, bytes([255, 255, 255, 7]))) is None
        assert pgs.VISIBLE_FROM == 8
        assert quantize(picture)[1:] == (20, 10, 10, 4)  # type: ignore[index]

    def test_a_picture_that_does_not_fit_its_size_is_refused_by_both(self) -> None:
        wrong = Picture(rgba=b"\x00" * 10, width=4, height=4, x=0, y=0)
        for function in (pgs.visible_box, quantize):
            with pytest.raises(PgsError, match="incohérente"):
                function(wrong)
