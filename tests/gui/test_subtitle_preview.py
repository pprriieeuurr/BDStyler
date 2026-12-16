"""The preview of the look of the subtitles (``gui/subtitle_preview.py``): a sample of two lines
drawn with the look of the disc, over a picture that stands for a film.

What is checked is relative, never the colour of one antialiased pixel (the fonts differ from a
machine to another): the extent of the pixels that differ from the background, how many are
yellow, how many are dark around the letters.
"""

from __future__ import annotations

import threading
from collections.abc import Sequence

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.core.subtitle_look import subtitle_style
from bdstyler.gui import subtitle_preview
from bdstyler.gui.subtitle_preview import PREVIEW_WIDTH, SubtitlePreview, preview_image
from bdstyler.gui.subtitle_raster import RasterError
from bdstyler.models import (
    DiscSettings,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    VideoFormat,
)
from bdstyler.subtitles import Block, Picture, SubtitleStyle

#: The dark half of the picture of the preview (its colors are those of the module).
DARK = QColor("#2f3b4a")


@pytest.fixture(autouse=True)
def _app(qapp: QApplication) -> None:
    """A Qt application (and a font: see ``tests/conftest.py``) for each test."""


def look(video_format: VideoFormat = VideoFormat.HD_1080, **fields: object) -> DiscSettings:
    return DiscSettings(video_format=video_format, **fields)  # type: ignore[arg-type]


def pixels(image: QImage, columns: range | None = None, rows: range | None = None) -> list[QColor]:
    columns = columns or range(image.width())
    rows = rows or range(image.height())
    return [image.pixelColor(x, y) for y in rows for x in columns]


def distance(color: QColor, other: QColor) -> int:
    return (
        abs(color.red() - other.red())
        + abs(color.green() - other.green())
        + abs(color.blue() - other.blue())
    )


def text_rows(image: QImage) -> tuple[int, int]:
    """First and last row of the dark half where something other than the background is drawn,
    out of the dotted line of the safe area (a few rows and columns at the edges).
    """
    columns = range(round(0.15 * image.width()), image.width() // 2)
    rows = range(round(0.06 * image.height()), round(0.94 * image.height()))
    found = [y for y in rows if any(distance(image.pixelColor(x, y), DARK) > 40 for x in columns)]
    assert found, "nothing drawn on the dark half"
    return found[0], found[-1]


def yellow(image: QImage) -> int:
    """How many pixels are yellow (the light half of the picture is blue-gray, never yellow)."""
    return sum(c.red() > 180 and c.green() > 150 and c.blue() < 90 for c in pixels(image))


def white(image: QImage) -> int:
    """How many pixels are white or nearly (the letters, on the dark half)."""
    return sum(min(c.red(), c.green(), c.blue()) > 200 for c in pixels(image))


def dark_on_the_light_half(image: QImage) -> int:
    """The pixels of the black outline, over the light half of the picture."""
    columns = range(image.width() // 2, image.width() - round(0.1 * image.width()))
    rows = range(round(0.06 * image.height()), round(0.94 * image.height()))
    return sum(max(c.red(), c.green(), c.blue()) < 90 for c in pixels(image, columns, rows))


class TestThePicture:
    def test_it_is_a_16_by_9_picture_of_the_width_asked_for(self) -> None:
        image = preview_image(look(), 384)
        assert (image.width(), image.height()) == (384, 216)

    def test_a_720_disc_has_the_same_shape(self) -> None:
        image = preview_image(look(VideoFormat.HD_720), 384)
        assert (image.width(), image.height()) == (384, 216)

    def test_it_is_drawn_at_the_resolution_of_the_screen(self) -> None:
        image = preview_image(look(), 384, ratio=2.0)
        assert (image.width(), image.height()) == (768, 432)
        assert image.devicePixelRatio() == 2.0

    def test_it_has_a_dark_half_and_a_light_half(self) -> None:
        image = preview_image(look(), 384)
        left, right = image.pixelColor(30, 100), image.pixelColor(350, 100)
        assert left.lightness() < 90 and right.lightness() > 150

    def test_the_sample_is_in_the_language_of_the_interface(self, language: None) -> None:
        shown = {}
        for name in ("fr", "en"):
            i18n.install(name)
            shown[name] = [
                (block.alignment, block.lines) for block in subtitle_preview.sample_blocks()
            ]
        assert shown["fr"] != shown["en"]

    def test_the_sample_has_two_lines_and_one_italic_word(self) -> None:
        (block,) = subtitle_preview.sample_blocks()
        assert block.alignment == 2 and len(block.lines) == 2
        assert [span.italic for line in block.lines for span in line] == [False, False, True, False]


class TestItFollowsTheLook:
    def test_the_size_of_the_letters(self) -> None:
        heights = []
        for size in SubtitleSize:
            first, last = text_rows(preview_image(look(subtitle_size=size), 384))
            heights.append(last - first)
        assert heights == sorted(heights) and len(set(heights)) == 3

    def test_the_margin_moves_the_text_up(self) -> None:
        tops = {}
        for margin in SubtitleMargin:
            tops[margin], _ = text_rows(preview_image(look(subtitle_margin=margin), 384))
        assert tops[SubtitleMargin.LOW] > tops[SubtitleMargin.NORMAL] > tops[SubtitleMargin.HIGH]
        # the room between the lowest and the highest margin, in the scale of the picture
        assert tops[SubtitleMargin.LOW] - tops[SubtitleMargin.HIGH] == pytest.approx(
            (120 - 60) * 384 / 1920, abs=3
        )

    def test_the_color_is_the_one_of_the_stream_palette(self) -> None:
        plain, yellowed = (
            preview_image(look(subtitle_color=color), 384)
            for color in (SubtitleColor.WHITE, SubtitleColor.YELLOW)
        )
        assert yellow(plain) == 0 and white(plain) > 20
        assert yellow(yellowed) > 20 and white(yellowed) == 0

    def test_the_outline(self) -> None:
        dark = [
            dark_on_the_light_half(preview_image(look(subtitle_outline=outline), 384))
            for outline in SubtitleOutline
        ]
        assert dark == sorted(dark) and dark[0] < dark[1] < dark[2]

    def test_the_box_darkens_the_light_half_behind_the_text(self) -> None:
        """The black of the box, 60 % opaque, is seen over the light half of the picture, where
        the outline alone is only a thin dark line round the letters.
        """
        for video_format in VideoFormat:
            plain = dark_on_the_light_half(preview_image(look(video_format), 384))
            boxed = dark_on_the_light_half(
                preview_image(look(video_format, subtitle_box=True), 384)
            )
            assert boxed > 3 * plain

    def test_a_720_disc_is_drawn_for_its_own_picture(self) -> None:
        """The letters take the same share of the picture, whichever the format."""
        wide = text_rows(preview_image(look(), 384))
        narrow = text_rows(preview_image(look(VideoFormat.HD_720), 384))
        assert narrow == pytest.approx(wide, abs=2)

    def test_two_looks_make_two_pictures(self) -> None:
        a = preview_image(look(), 384)
        b = preview_image(look(subtitle_outline=SubtitleOutline.THICK), 384)
        assert a != b
        assert preview_image(look(), 384) == a  # and the same look the same picture


class TestItIsDrawnWithTheStyleOfTheDisc:
    """The renderer is given the very style that the compilation computes for the disc, every
    field of it (the box and the font have no other check than this one: the box is a few pixels
    and the font is that of the machine).
    """

    @staticmethod
    def spy(monkeypatch: pytest.MonkeyPatch) -> list[SubtitleStyle]:
        styles: list[SubtitleStyle] = []

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            styles.append(style)
            return None  # nothing to draw: the style is what is looked at

        monkeypatch.setattr(subtitle_preview, "render_screen", render)
        return styles

    def test_the_box_and_the_font_reach_the_renderer(self, monkeypatch: pytest.MonkeyPatch) -> None:
        styles = self.spy(monkeypatch)
        disc = look(subtitle_box=True, subtitle_font="Imaginary Sans")
        preview_image(disc, 384)
        (style,) = styles
        assert style.box > 0
        assert style.font_family == "Imaginary Sans"
        assert style == subtitle_style(disc)

    def test_every_field_of_the_look_reaches_the_renderer(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        styles = self.spy(monkeypatch)
        disc = look(
            VideoFormat.HD_720,
            subtitle_size=SubtitleSize.LARGE,
            subtitle_color=SubtitleColor.YELLOW,
            subtitle_outline=SubtitleOutline.THICK,
            subtitle_margin=SubtitleMargin.HIGH,
            subtitle_box=True,
            subtitle_font="Imaginary Sans",
        )
        preview_image(disc, 384)
        assert styles == [subtitle_style(disc)]
        assert styles[0].frame_height == 720

    def test_the_widget_draws_with_the_style_that_it_states(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        styles = self.spy(monkeypatch)
        disc = look(subtitle_box=True, subtitle_font="Imaginary Sans")
        preview = SubtitlePreview(disc)
        assert styles == [preview.shown_style] and styles[0] is not None
        assert styles[0].box > 0 and styles[0].font_family == "Imaginary Sans"


class TestTheWidget:
    def test_it_shows_the_look_of_the_disc(self) -> None:
        preview = SubtitlePreview(look(subtitle_size=SubtitleSize.LARGE))
        assert preview.shown_style == subtitle_style(look(subtitle_size=SubtitleSize.LARGE))
        assert preview.pixmap().width() == PREVIEW_WIDTH
        preview.show_look(look(VideoFormat.HD_720))
        assert preview.shown_style == subtitle_style(look(VideoFormat.HD_720))
        assert (preview.shown_style.frame_width, preview.shown_style.frame_height) == (1280, 720)

    def test_it_changes_with_the_look(self) -> None:
        preview = SubtitlePreview(look())
        before = preview.pixmap().toImage()
        preview.show_look(look(subtitle_color=SubtitleColor.YELLOW))
        assert preview.pixmap().toImage() != before

    def test_its_size_is_that_of_the_picture(self) -> None:
        preview = SubtitlePreview(look())
        preview.show()
        picture = preview.pixmap()
        assert preview.width() >= picture.width() and preview.height() >= picture.height()
        assert preview.sizeHint().width() == preview.width() == preview.minimumWidth()

    def test_it_is_drawn_in_the_interface_thread(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """About 3 to 8 ms: no worker is started for it."""
        seen: list[int] = []
        threads = threading.active_count()
        real = subtitle_preview.render_screen

        def render(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            seen.append(threading.get_ident())
            return real(blocks, style)

        monkeypatch.setattr(subtitle_preview, "render_screen", render)
        preview = SubtitlePreview(look())
        preview.show_look(look(subtitle_color=SubtitleColor.YELLOW))
        assert seen == [threading.get_ident()] * 2
        assert threading.active_count() == threads

    def test_a_machine_without_a_font_gets_a_sentence_and_no_failure(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            raise RasterError("Aucune police n'est disponible")

        monkeypatch.setattr(subtitle_preview, "render_screen", refuse)
        preview = SubtitlePreview(look())  # the dialog is not to fail for a preview
        assert preview.shown_style is None and preview.pixmap().isNull()
        assert "Aperçu indisponible" in preview.text() and "Aucune police" in preview.text()
        monkeypatch.undo()
        preview.show_look(look())  # and it recovers when the font is there
        assert preview.shown_style is not None and not preview.pixmap().isNull()
        assert preview.text() == ""
