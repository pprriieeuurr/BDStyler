"""The look of the subtitles drawn from a text: the one mapping from the settings of the disc to a
``SubtitleStyle`` (``core/subtitle_look.py``, re-exported by ``core/pipeline.py``).

The default look is that of every disc made until release 1.5: these tests pin it exactly, the
way the compiled streams are pinned byte for byte by ``tests/core/test_pipeline_subtitle_look.py``
and by the identity run of the work package.
"""

from __future__ import annotations

import dataclasses
import math
import re
from dataclasses import dataclass

import pytest

from bdstyler import i18n
from bdstyler.bdmv.plan import SubtitlePlan, SubtitleSource
from bdstyler.core import pipeline, subtitle_look
from bdstyler.core.disc_choices import SUBTITLE_BOX, SUBTITLE_MARGIN, SUBTITLE_OUTLINE
from bdstyler.core.subtitle_look import subtitle_style
from bdstyler.models import (
    DiscSettings,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    SubtitleTrack,
    VideoFormat,
)
from bdstyler.subtitles import BOX_OPACITY, SubtitleStyle, outline_directions

SIZES_1080 = {SubtitleSize.SMALL: 43, SubtitleSize.NORMAL: 54, SubtitleSize.LARGE: 65}
SIZES_720 = {SubtitleSize.SMALL: 29, SubtitleSize.NORMAL: 36, SubtitleSize.LARGE: 43}
FORMATS = [
    (VideoFormat.HD_1080, SIZES_1080, (1920, 1080)),
    (VideoFormat.HD_720, SIZES_720, (1280, 720)),
]
IDS = ["1080", "720"]


@dataclass(frozen=True)
class Look:
    """What a subtitle track says of its own look (a stand-in for the track and the plan's)."""

    color: SubtitleColor | None = None
    size: SubtitleSize | None = None


def disc(video_format: VideoFormat = VideoFormat.HD_1080, **fields: object) -> DiscSettings:
    return DiscSettings(video_format=video_format, **fields)  # type: ignore[arg-type]


def test_the_mapping_is_the_one_of_the_pipeline() -> None:
    assert pipeline.subtitle_style is subtitle_style
    assert "subtitle_style" in pipeline.__all__


class TestTheDefaultLook:
    def test_a_1080_disc_has_the_style_of_every_earlier_disc(self) -> None:
        assert subtitle_style(DiscSettings()) == SubtitleStyle()

    def test_a_720_disc_has_the_style_it_had(self) -> None:
        assert subtitle_style(disc(VideoFormat.HD_720)) == SubtitleStyle(
            size_px=36,
            outline_px=36 / 18,
            margin_bottom=48,
            margin_top=48,
            margin_side=64,
            frame_width=1280,
            frame_height=720,
        )

    @pytest.mark.parametrize(("video_format", "sizes", "frame"), FORMATS, ids=IDS)
    @pytest.mark.parametrize("color", list(SubtitleColor))
    def test_every_size_and_color_of_the_default_look_keeps_its_numbers(
        self,
        video_format: VideoFormat,
        sizes: dict[SubtitleSize, int],
        frame: tuple[int, int],
        color: SubtitleColor,
    ) -> None:
        for size, pixels in sizes.items():
            style = subtitle_style(disc(video_format, subtitle_size=size, subtitle_color=color))
            assert style.size_px == pixels
            assert style.outline_px == pixels / 18  # exactly: the pictures are the same bytes
            assert (style.frame_width, style.frame_height) == frame
            assert style.fill == {"white": "#FFFFFF", "yellow": "#FFE600"}[color.value]
            assert style.outline == "#000000"
            assert (style.margin_bottom, style.margin_top) == (
                (72, 72) if video_format is VideoFormat.HD_1080 else (48, 48)
            )
            assert style.margin_side == (96 if video_format is VideoFormat.HD_1080 else 64)


class TestTheOutline:
    @pytest.mark.parametrize(("video_format", "sizes", "_"), FORMATS, ids=IDS)
    def test_the_three_widths_are_shares_of_the_height_of_the_letters(
        self, video_format: VideoFormat, sizes: dict[SubtitleSize, int], _: object
    ) -> None:
        for size, pixels in sizes.items():
            for outline, divisor in (
                (SubtitleOutline.THIN, 36),
                (SubtitleOutline.NORMAL, 18),
                (SubtitleOutline.THICK, 10),
            ):
                style = subtitle_style(
                    disc(video_format, subtitle_size=size, subtitle_outline=outline)
                )
                assert style.outline_px == pixels / divisor

    def test_the_divisors_are_the_ones_the_table_documents(self) -> None:
        assert subtitle_look.OUTLINE_DIVISORS == {
            SubtitleOutline.THIN: 36,
            SubtitleOutline.NORMAL: 18,
            SubtitleOutline.THICK: 10,
        }

    def test_the_hints_say_the_share_of_the_height_of_the_letters(self, language: None) -> None:
        for name in ("fr", "en", "de", "es", "it", "pl"):
            i18n.install(name)
            for option in SUBTITLE_OUTLINE.options:
                (share,) = re.findall(r"1/(\d+)", option.tooltip)
                assert int(share) == subtitle_look.OUTLINE_DIVISORS[option.value]  # type: ignore[index]

    @pytest.mark.parametrize(("video_format", "sizes", "_"), FORMATS, ids=IDS)
    def test_the_default_outline_is_drawn_with_sixteen_copies_and_a_thick_one_with_more(
        self, video_format: VideoFormat, sizes: dict[SubtitleSize, int], _: object
    ) -> None:
        for size, pixels in sizes.items():
            normal = subtitle_style(disc(video_format, subtitle_size=size))
            assert outline_directions(normal.outline_px) == 16
            thick = subtitle_style(
                disc(video_format, subtitle_size=size, subtitle_outline=SubtitleOutline.THICK)
            )
            # 32 copies above 4 pixels: every size of a 1080 disc, only the largest of a 720 one
            assert outline_directions(thick.outline_px) == (32 if pixels / 10 > 4.0 else 16)

    def test_thick_letters_of_a_1080_disc_always_get_the_finer_outline(self) -> None:
        for size in SubtitleSize:
            style = subtitle_style(disc(subtitle_size=size, subtitle_outline=SubtitleOutline.THICK))
            assert outline_directions(style.outline_px) == 32

    def test_the_largest_thick_letters_of_a_720_disc_get_it_too_and_the_smaller_ones_not(
        self,
    ) -> None:
        counts = {
            size: outline_directions(
                subtitle_style(
                    disc(
                        VideoFormat.HD_720,
                        subtitle_size=size,
                        subtitle_outline=SubtitleOutline.THICK,
                    )
                ).outline_px
            )
            for size in SubtitleSize
        }
        assert counts == {
            SubtitleSize.SMALL: 16,  # 2.9 pixels
            SubtitleSize.NORMAL: 16,  # 3.6 pixels
            SubtitleSize.LARGE: 32,  # 4.3 pixels
        }

    def test_the_limit_of_the_sixteen_copies(self) -> None:
        assert outline_directions(0.0) == 16
        assert outline_directions(4.0) == 16
        assert outline_directions(4.01) == 32
        # the largest outline that a disc of release 1.4 could have
        assert outline_directions(65 / 18) == 16


class TestTheMargin:
    @pytest.mark.parametrize(
        ("margin", "on_1080", "on_720"),
        [
            (SubtitleMargin.LOW, 60, 40),
            (SubtitleMargin.NORMAL, 72, 48),
            (SubtitleMargin.HIGH, 120, 80),
        ],
    )
    def test_the_three_distances(self, margin: SubtitleMargin, on_1080: int, on_720: int) -> None:
        wide = subtitle_style(disc(subtitle_margin=margin))
        narrow = subtitle_style(disc(VideoFormat.HD_720, subtitle_margin=margin))
        # (the default outline: nothing is added to the margin)
        assert (wide.margin_bottom, wide.margin_top, wide.margin_side) == (on_1080, on_1080, 96)
        assert (narrow.margin_bottom, narrow.margin_top, narrow.margin_side) == (on_720, on_720, 64)
        assert on_720 * 3 == on_1080 * 2  # a 720 disc has two thirds of the 1080 one

    @pytest.mark.parametrize(("video_format", "sizes", "frame"), FORMATS, ids=IDS)
    def test_a_margin_never_leaves_the_title_safe_area(
        self,
        video_format: VideoFormat,
        sizes: dict[SubtitleSize, int],
        frame: tuple[int, int],
    ) -> None:
        """5 % of the height: the lines are inside it (the pixel test is in the raster tests)."""
        for margin in SubtitleMargin:
            for outline in SubtitleOutline:
                for size in sizes:
                    style = subtitle_style(
                        disc(
                            video_format,
                            subtitle_size=size,
                            subtitle_margin=margin,
                            subtitle_outline=outline,
                        )
                    )
                    assert style.margin_bottom == style.margin_top
                    assert style.margin_bottom >= 0.05 * frame[1]

    def test_the_hints_say_the_share_of_the_height_and_the_pixels_of_a_1080_picture(
        self, language: None
    ) -> None:
        for name in ("fr", "en", "de", "es", "it", "pl"):
            i18n.install(name)
            for option in SUBTITLE_MARGIN.options:
                pixels = subtitle_look.MARGINS[option.value]  # type: ignore[index]
                tooltip = option.tooltip.replace(",", ".")
                (share,) = re.findall(r"(\d+\.\d+)[ \u00a0]?%", tooltip)
                assert float(share) == pytest.approx(100 * pixels / 1080, abs=0.05)
                assert re.search(rf"\b{pixels}\b", tooltip)

    def test_the_lowest_margin_says_that_it_stays_in_the_safe_area_with_the_default_font(
        self, language: None
    ) -> None:
        """What a test draws is the default fonts (Liberation Sans, DejaVu Sans): a font of the
        user's own may have taller accents or longer descenders (FreeSans leaves the area at the
        lowest margin), so the text of that margin does not promise more than it knows.
        """
        said = {
            "fr": "police par défaut",
            "en": "default font",
            "de": "Standardschrift",
            "es": "fuente predeterminada",
            "it": "carattere predefinito",
            "pl": "domyślnej czcionce",
        }
        for name, words in said.items():
            i18n.install(name)
            assert words in SUBTITLE_MARGIN.option(SubtitleMargin.LOW).tooltip, name

    def test_the_sides_do_not_move_with_the_margin(self) -> None:
        sides = {
            subtitle_style(disc(subtitle_margin=margin)).margin_side for margin in SubtitleMargin
        }
        assert sides == {96}


class TestAThickerOutlineTakesItsWidthFromTheText:
    """The margin is the distance to the text: an outline wider than the usual one does not eat
    the room that the margin keeps, so the outer edge of the outline stays where the usual
    outline's is (what the title safe area is checked against).
    """

    @pytest.mark.parametrize(
        ("video_format", "sizes", "_"),
        FORMATS,
        ids=IDS,
    )
    def test_the_extra_width_in_whole_pixels_goes_to_the_margins(
        self, video_format: VideoFormat, sizes: dict[SubtitleSize, int], _: object
    ) -> None:
        for size, pixels in sizes.items():
            usual = subtitle_style(disc(video_format, subtitle_size=size))
            thick = subtitle_style(
                disc(video_format, subtitle_size=size, subtitle_outline=SubtitleOutline.THICK)
            )
            extra = math.ceil(pixels / 10 - pixels / 18)
            assert extra >= 1
            assert thick.margin_bottom == usual.margin_bottom + extra
            assert thick.margin_top == usual.margin_top + extra
            assert thick.margin_side == usual.margin_side + extra
            # the outer edge of the outline is not nearer to the edge than the usual one's
            assert thick.margin_bottom - thick.outline_px >= usual.margin_bottom - usual.outline_px

    def test_a_thin_outline_takes_nothing(self) -> None:
        thin = subtitle_style(disc(subtitle_outline=SubtitleOutline.THIN))
        assert (thin.margin_bottom, thin.margin_top, thin.margin_side) == (72, 72, 96)

    def test_the_known_values(self) -> None:
        extras = {
            size: subtitle_style(
                disc(subtitle_size=size, subtitle_outline=SubtitleOutline.THICK)
            ).margin_bottom
            - 72
            for size in SubtitleSize
        }
        assert extras == {SubtitleSize.SMALL: 2, SubtitleSize.NORMAL: 3, SubtitleSize.LARGE: 3}


class TestTheBox:
    """The box behind the text (EXPERIMENTAL): off, nothing changes; on, it grows outward from the
    text, so the margins that the renderers get are the distance to the box plus its padding.
    """

    PADDINGS_1080 = {SubtitleSize.SMALL: 13, SubtitleSize.NORMAL: 16, SubtitleSize.LARGE: 20}
    PADDINGS_720 = {SubtitleSize.SMALL: 9, SubtitleSize.NORMAL: 11, SubtitleSize.LARGE: 13}

    def test_it_is_off_by_default_and_the_default_look_is_still_the_one_of_every_disc(self) -> None:
        assert DiscSettings().subtitle_box is False
        assert subtitle_style(DiscSettings(subtitle_box=False)) == SubtitleStyle()
        assert subtitle_style(DiscSettings()).box == 0

    @pytest.mark.parametrize(("video_format", "sizes", "_"), FORMATS, ids=IDS)
    def test_without_it_the_margins_are_the_nominal_ones(
        self, video_format: VideoFormat, sizes: dict[SubtitleSize, int], _: object
    ) -> None:
        table = (
            subtitle_look.MARGINS
            if video_format is VideoFormat.HD_1080
            else subtitle_look.MARGINS_720
        )
        for margin in SubtitleMargin:
            for size in sizes:
                style = subtitle_style(
                    disc(video_format, subtitle_size=size, subtitle_margin=margin)
                )
                assert style.box == 0
                assert style.margin_bottom == style.margin_top == table[margin]

    @pytest.mark.parametrize(
        ("video_format", "paddings"),
        [(VideoFormat.HD_1080, PADDINGS_1080), (VideoFormat.HD_720, PADDINGS_720)],
        ids=IDS,
    )
    def test_the_padding_is_three_tenths_of_the_height_of_the_letters(
        self, video_format: VideoFormat, paddings: dict[SubtitleSize, int]
    ) -> None:
        sizes = SIZES_1080 if video_format is VideoFormat.HD_1080 else SIZES_720
        for size, padding in paddings.items():
            style = subtitle_style(disc(video_format, subtitle_size=size, subtitle_box=True))
            assert style.box == padding == round(sizes[size] * 0.3)

    @pytest.mark.parametrize(("video_format", "sizes", "_"), FORMATS, ids=IDS)
    def test_the_margins_are_the_distance_to_the_box_so_the_text_is_the_padding_further_in(
        self, video_format: VideoFormat, sizes: dict[SubtitleSize, int], _: object
    ) -> None:
        table = (
            subtitle_look.MARGINS
            if video_format is VideoFormat.HD_1080
            else subtitle_look.MARGINS_720
        )
        side = 96 if video_format is VideoFormat.HD_1080 else 64
        for margin in SubtitleMargin:
            for outline in SubtitleOutline:
                for size in sizes:
                    style = subtitle_style(
                        disc(
                            video_format,
                            subtitle_size=size,
                            subtitle_margin=margin,
                            subtitle_outline=outline,
                            subtitle_box=True,
                        )
                    )
                    assert style.box > 0
                    assert style.margin_bottom == style.margin_top == table[margin] + style.box
                    assert style.margin_side == side + style.box

    @pytest.mark.parametrize(("video_format", "sizes", "_"), FORMATS, ids=IDS)
    def test_the_padding_is_more_than_what_a_thick_outline_has_more_than_the_usual_one(
        self, video_format: VideoFormat, sizes: dict[SubtitleSize, int], _: object
    ) -> None:
        """So the box is what the margins make room for, and the extra of the outline is not
        added again (the outline is inside the box, which is larger than it).
        """
        for size, pixels in sizes.items():
            extra = math.ceil(pixels / 10 - pixels / 18)
            assert round(pixels * 0.3) > extra + 2  # and room for the outline itself
            thick = subtitle_style(
                disc(
                    video_format,
                    subtitle_size=size,
                    subtitle_outline=SubtitleOutline.THICK,
                    subtitle_box=True,
                )
            )
            plain = subtitle_style(disc(video_format, subtitle_size=size, subtitle_box=True))
            assert thick.margin_bottom == plain.margin_bottom
            assert thick.margin_side == plain.margin_side

    def test_it_does_not_touch_the_rest_of_the_look(self) -> None:
        settings = disc(
            subtitle_size=SubtitleSize.LARGE,
            subtitle_color=SubtitleColor.YELLOW,
            subtitle_outline=SubtitleOutline.THIN,
        )
        boxed = dataclasses.replace(settings, subtitle_box=True)
        plain, with_box = subtitle_style(settings), subtitle_style(boxed)
        assert (
            dataclasses.replace(
                with_box,
                box=0,
                margin_bottom=plain.margin_bottom,
                margin_top=plain.margin_top,
                margin_side=plain.margin_side,
            )
            == plain
        )

    def test_a_track_with_a_size_of_its_own_gets_the_padding_of_that_size(self) -> None:
        settings = disc(subtitle_box=True)
        style = subtitle_style(settings, Look(None, SubtitleSize.LARGE))
        assert style.box == 20 and style.margin_bottom == 72 + 20

    def test_the_hint_says_the_opacity_and_the_padding_of_the_renderers(
        self, language: None
    ) -> None:
        for name in ("fr", "en", "de", "es", "it", "pl"):
            i18n.install(name)
            hint = SUBTITLE_BOX.tooltip
            numbers = sorted(int(number) for number in re.findall(r"(\d+)[ \u00a0]?%", hint))
            assert numbers == [30, 60], name
        assert 100 * BOX_OPACITY / 255 == 60
        assert pytest.approx(30) == 100 * subtitle_look.BOX_PADDING


class TestTheOverridesOfATrack:
    """``track``: what a subtitle track says of its own look (``SubtitleTrack.color`` and
    ``size``, which the plan hands on in a ``SubtitlePlan``).
    """

    @pytest.mark.parametrize(("video_format", "_s", "_f"), FORMATS, ids=IDS)
    def test_a_track_that_says_nothing_has_the_look_of_the_disc(
        self, video_format: VideoFormat, _s: object, _f: object
    ) -> None:
        settings = disc(
            video_format,
            subtitle_size=SubtitleSize.LARGE,
            subtitle_color=SubtitleColor.YELLOW,
            subtitle_outline=SubtitleOutline.THICK,
            subtitle_margin=SubtitleMargin.HIGH,
        )
        assert subtitle_style(settings, Look()) == subtitle_style(settings)
        assert subtitle_style(settings, None) == subtitle_style(settings)

    def test_a_color_and_a_size_of_its_own_replace_the_disc_s(self) -> None:
        settings = disc(subtitle_outline=SubtitleOutline.THICK)
        style = subtitle_style(settings, Look(SubtitleColor.YELLOW, SubtitleSize.SMALL))
        assert (style.fill, style.size_px) == ("#FFE600", 43)
        assert style.outline_px == 43 / 10  # the outline of the disc, on the size of the track
        assert style.margin_bottom == 72 + math.ceil(43 / 10 - 43 / 18)

    @pytest.mark.parametrize(("video_format", "_s", "_f"), FORMATS, ids=IDS)
    @pytest.mark.parametrize("color", [None, *SubtitleColor])
    @pytest.mark.parametrize("size", [None, *SubtitleSize])
    def test_a_track_looks_as_the_disc_would_with_the_values_of_the_track(
        self,
        video_format: VideoFormat,
        _s: object,
        _f: object,
        color: SubtitleColor | None,
        size: SubtitleSize | None,
    ) -> None:
        """Whatever the track overrides, the style is that of a disc whose color and size are the
        effective ones: the outline, the box and the margins that go with the size follow it.
        """
        settings = disc(
            video_format,
            subtitle_size=SubtitleSize.SMALL,
            subtitle_color=SubtitleColor.WHITE,
            subtitle_outline=SubtitleOutline.THICK,
            subtitle_margin=SubtitleMargin.HIGH,
            subtitle_box=True,
            subtitle_font="Garamond Premier Pro",
        )
        wanted = dataclasses.replace(
            settings,
            subtitle_color=settings.subtitle_color if color is None else color,
            subtitle_size=settings.subtitle_size if size is None else size,
        )
        assert subtitle_style(settings, Look(color, size)) == subtitle_style(wanted)

    @pytest.mark.parametrize(("video_format", "sizes", "_f"), FORMATS, ids=IDS)
    def test_the_size_of_a_track_recomputes_what_goes_with_it(
        self, video_format: VideoFormat, sizes: dict[SubtitleSize, int], _f: object
    ) -> None:
        settings = disc(video_format, subtitle_box=True, subtitle_outline=SubtitleOutline.THICK)
        for size, pixels in sizes.items():
            style = subtitle_style(settings, Look(size=size))
            assert style.size_px == pixels
            assert style.outline_px == pixels / 10
            assert style.box == round(pixels * subtitle_look.BOX_PADDING)
            nominal = 72 if video_format is VideoFormat.HD_1080 else 48
            assert style.margin_bottom == nominal + style.box  # the box edge sits at the margin

    def test_the_look_of_the_disc_that_a_track_does_not_choose_is_kept(self) -> None:
        settings = disc(
            subtitle_outline=SubtitleOutline.THIN,
            subtitle_margin=SubtitleMargin.LOW,
            subtitle_font="Garamond Premier Pro",
        )
        style = subtitle_style(settings, Look(SubtitleColor.YELLOW, SubtitleSize.LARGE))
        assert style.outline_px == 65 / 36
        assert style.margin_bottom == 60 and style.margin_top == 60
        assert style.font_family == "Garamond Premier Pro"
        assert style.box == 0 and style.fill == "#FFE600"

    def test_the_track_of_the_project_and_the_track_of_the_plan_are_both_accepted(self) -> None:
        """The pipeline hands it the track of the plan; the project's own track serves as well."""
        settings = disc()
        asked = {"color": SubtitleColor.YELLOW, "size": SubtitleSize.LARGE}
        in_the_project = SubtitleTrack(language="fre", **asked)
        in_the_plan = SubtitlePlan(source=SubtitleSource.TEXT, language="fre", **asked)
        assert subtitle_style(settings, in_the_project) == subtitle_style(settings, in_the_plan)
        assert subtitle_style(settings, in_the_plan) == subtitle_style(settings, Look(**asked))
        assert subtitle_style(settings, SubtitleTrack()) == subtitle_style(settings)
        assert subtitle_style(settings, SubtitlePlan(source=SubtitleSource.FILE)) == (
            subtitle_style(settings)
        )

    def test_the_track_is_not_changed_by_the_mapping(self) -> None:
        track = SubtitleTrack(color=SubtitleColor.YELLOW)
        before = dataclasses.replace(track)
        settings = disc()
        subtitle_style(settings, track)
        assert track == before and settings == disc()
