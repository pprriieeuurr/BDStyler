"""The box behind the subtitles in the PGS stream (release 1.5, EXPERIMENTAL): its black is an entry
of the palette that the stream already has, the object is bigger and the decoder model accepts it.

``bdmvkit.pgs.decode`` is the judge (an implementation independent of ours); the pictures come from
the renderer without Qt with the bundled fonts. That a real decoder shows the box as expected is
checked by ``tests/integration/test_subtitles_pipeline.py`` (ffmpeg) and, on a disc, by the
qualification disc (``docs/QUALIFICATION.md``, sheet O): nothing here has been played.
"""

from __future__ import annotations

from collections import Counter
from itertools import pairwise
from pathlib import Path

import pytest

from bdstyler.bdmv.pgs import MIN_GAP_S, Display, PgsError, palette, quantize, write_pgs
from bdstyler.core.subtitle_look import subtitle_style
from bdstyler.models import DiscSettings, SubtitleColor, SubtitleSize, VideoFormat
from bdstyler.raster import subtitles
from bdstyler.subtitles import BOX_OPACITY, Block, Picture, Span, SubtitleStyle

from .test_pgs import PCS, stamped

kit = pytest.importorskip("bdmvkit.pgs")

#: The palette entry of the box: the first blend (the outline color), the ninth of the fifteen
#: opacities.
BOX_INDEX = 9
BLACK_BOX = (16, 128, 128, BOX_OPACITY)  # Y, Cr, Cb, alpha of black at the opacity of the box


def blocks(*lines: str) -> list[Block]:
    return [Block(2, tuple((Span(line),) for line in lines))]


def render(fonts: Path, style: SubtitleStyle, *lines: str) -> Picture:
    picture = subtitles.render_screen(
        blocks(*(lines or ("Bonjour, tout le monde !", "Où êtes-vous ?"))), style, fonts
    )
    assert picture is not None
    return picture


def boxed_style(**fields: object) -> SubtitleStyle:
    return subtitle_style(DiscSettings(subtitle_box=True, **fields))  # type: ignore[arg-type]


class TestTheBlackOfTheBoxIsAnEntryOfThePalette:
    def test_the_opacity_of_the_box_is_the_alpha_of_the_ninth_level(self) -> None:
        entries = palette("#FFFFFF", "#000000")
        assert entries[BOX_INDEX] == (BOX_INDEX, *BLACK_BOX)

    @pytest.mark.parametrize("fill", ["#FFFFFF", "#FFE600"])
    def test_the_color_of_the_text_does_not_move_it(self, fill: str) -> None:
        assert palette(fill, "#000000")[BOX_INDEX] == (BOX_INDEX, *BLACK_BOX)

    def test_a_black_pixel_at_that_opacity_quantizes_to_it(self) -> None:
        pixel = bytes([0, 0, 0, BOX_OPACITY])
        picture = Picture(rgba=pixel * 100, width=10, height=10, x=300, y=900)
        indices, *_ = quantize(picture)  # type: ignore[misc]
        assert set(indices) == {BOX_INDEX}

    def test_the_opacities_next_to_it_have_other_entries(self) -> None:
        """The opacity is not by chance in the middle of a rounding interval: each level is a
        step of 17, and the box is exactly on one of them.
        """
        for alpha, index in ((BOX_OPACITY - 17, 8), (BOX_OPACITY, 9), (BOX_OPACITY + 17, 10)):
            picture = Picture(rgba=bytes([0, 0, 0, alpha]) * 100, width=10, height=10, x=0, y=0)
            indices, *_ = quantize(picture)  # type: ignore[misc]
            assert set(indices) == {index}, alpha


class TestABoxedPicture:
    def test_the_box_is_the_commonest_entry_of_the_object(self, bundled_fonts: Path) -> None:
        picture = render(bundled_fonts, boxed_style())
        indices, width, height, *_ = quantize(picture)  # type: ignore[misc]
        counts = Counter(indices)
        assert counts.most_common(1)[0][0] == BOX_INDEX
        assert counts[BOX_INDEX] > 0.4 * width * height  # a box is the larger part of the object
        assert counts[0] > 0  # the corners of the staircase are transparent
        assert counts[15] > 0 and counts[240] > 0  # the outline (opaque black) and the text

    def test_the_stream_gives_it_back_with_the_same_palette(
        self, bundled_fonts: Path, tmp_path: Path
    ) -> None:
        picture = render(bundled_fonts, boxed_style())
        indices, width, height, x, y = quantize(picture)  # type: ignore[misc]
        path = tmp_path / "boxed.sup"
        write_pgs(path, [Display(1.0, 3.0, picture)])
        (_, shown, colours) = kit.decode(path.read_bytes())[1]
        ((read_x, read_y, read_width, read_height, pixels),) = shown
        assert (read_x, read_y, read_width, read_height) == (x, y, width, height)
        assert pixels == indices
        assert colours[BOX_INDEX] == BLACK_BOX
        assert Counter(pixels).most_common(1)[0][0] == BOX_INDEX

    def test_a_yellow_text_keeps_the_box_black(self, bundled_fonts: Path, tmp_path: Path) -> None:
        style = boxed_style(subtitle_color=SubtitleColor.YELLOW)
        path = tmp_path / "yellow.sup"
        write_pgs(
            path,
            [Display(1.0, 3.0, render(bundled_fonts, style))],
            fill=style.fill,
            outline="#000000",
        )
        (_, _, colours) = kit.decode(path.read_bytes())[1]
        assert colours[BOX_INDEX] == BLACK_BOX
        assert colours[240][3] == 255 and colours[240][2] < 100  # opaque, low Cb: yellow
        assert colours[15] == (16, 128, 128, 255)  # the outline stays opaque black

    def test_a_box_makes_a_larger_object_and_a_stream_not_much_larger(
        self, bundled_fonts: Path, tmp_path: Path
    ) -> None:
        """The issue feared a heavier stream: the box is long runs of one index, which the
        run-length coding of the stream holds in a few bytes.
        """
        plain, boxed = DiscSettings(), DiscSettings(subtitle_box=True)
        sizes = {}
        for name, disc in (("plain", plain), ("boxed", boxed)):
            style = subtitle_style(disc)
            picture = render(bundled_fonts, style)
            path = tmp_path / f"{name}.sup"
            write_pgs(path, [Display(1.0, 3.0, picture)])
            sizes[name] = (quantize(picture)[1] * quantize(picture)[2], path.stat().st_size)  # type: ignore[index]
        assert sizes["boxed"][0] > 1.2 * sizes["plain"][0]  # the object is larger
        assert sizes["boxed"][1] < 1.15 * sizes["plain"][1]  # the stream is not

    @pytest.mark.parametrize("size", list(SubtitleSize))
    @pytest.mark.parametrize("video_format", list(VideoFormat), ids=lambda each: each.value)
    def test_it_is_written_inside_the_frame_of_every_format(
        self, bundled_fonts: Path, tmp_path: Path, video_format: VideoFormat, size: SubtitleSize
    ) -> None:
        style = boxed_style(video_format=video_format, subtitle_size=size)
        frame = (style.frame_width, style.frame_height)
        path = tmp_path / "frame.sup"
        write_pgs(path, [Display(1.0, 3.0, render(bundled_fonts, style))], size=frame)
        (_, shown, _) = kit.decode(path.read_bytes())[1]
        ((x, y, width, height, _),) = shown
        assert x >= 0 and y >= 0 and x + width <= frame[0] and y + height <= frame[1]


class TestTheDecoderModelStillAcceptsIt:
    """The time to decode an object and to transfer it grows with its area, and so does the
    pre-roll of a screen. For ANY picture inside the frame it is at most 194.4 ms, below the gap
    of 0.2 s that the writer keeps between two screens: a box cannot make a screen start before
    the one that comes before it is cleared, whatever its size. (If someone lowers the gap or the
    rates, this fails loudly.)
    """

    @staticmethod
    def pre_roll(data: bytes) -> float:
        """Seconds between the decoding of the first screen and its presentation."""
        (_, pts, dts, _) = next(each for each in stamped(data) if each[0] == PCS and each[1] > 0)
        return (pts - dts) / 90_000

    @pytest.mark.parametrize(
        ("frame", "limit"), [((1920, 1080), 0.1944), ((1280, 720), 0.0864)], ids=["1080", "720"]
    )
    def test_the_whole_frame_is_the_worst_case_and_still_fits_the_gap(
        self, tmp_path: Path, frame: tuple[int, int], limit: float
    ) -> None:
        whole = Picture(
            rgba=bytes([0, 0, 0, BOX_OPACITY]) * (frame[0] * frame[1]),
            width=frame[0],
            height=frame[1],
            x=0,
            y=0,
        )
        path = tmp_path / "whole.sup"
        write_pgs(path, [Display(1.0, 3.0, whole)], size=frame)
        pre_roll = self.pre_roll(path.read_bytes())
        assert pre_roll == pytest.approx(limit, abs=3e-5)
        assert pre_roll < MIN_GAP_S

    def test_the_heaviest_boxed_cue_is_written_decoded_and_timed(
        self, bundled_fonts: Path, tmp_path: Path
    ) -> None:
        """Eight lines of the widest letters, at the largest size, with a box: the largest object
        that a cue can give in practice (more than a million pixels).
        """
        style = boxed_style(subtitle_size=SubtitleSize.LARGE)
        picture = render(bundled_fonts, style, *["W" * 27] * 8)
        assert picture.width * picture.height > 1_000_000
        path = tmp_path / "heavy.sup"
        write_pgs(path, [Display(1.0, 3.0, picture), Display(3.2, 5.0, picture)])
        data = path.read_bytes()
        assert 0 < self.pre_roll(data) < MIN_GAP_S
        times = [dts for _, _, dts, _ in stamped(data)]
        assert all(later > earlier for earlier, later in pairwise(times[1:]))  # strictly increasing
        shown = [pictures for _, pictures, _ in kit.decode(data) if pictures]
        assert len(shown) == 2
        assert shown[0][0][2:4] == (picture.width, picture.height)

    def test_two_screens_closer_than_the_gap_are_still_refused_with_the_reason(
        self, bundled_fonts: Path, tmp_path: Path
    ) -> None:
        picture = render(bundled_fonts, boxed_style())
        with pytest.raises(PgsError, match="trop rapprochés"):
            write_pgs(
                tmp_path / "close.sup",
                [Display(1.0, 1.05, picture), Display(1.0 + MIN_GAP_S / 2, 2.0, picture)],
            )
