"""Rendering of subtitles: placement, styles, line breaking, worker thread."""

from __future__ import annotations

import threading

import pytest
from PySide6.QtGui import QFontDatabase, QFontInfo
from PySide6.QtWidgets import QApplication

from bdstyler.core.pipeline import subtitle_style
from bdstyler.core.subtitle_look import installed
from bdstyler.gui import subtitle_raster
from bdstyler.gui.subtitle_raster import RasterError, render_screen
from bdstyler.models import DiscSettings, SubtitleSize
from bdstyler.subtitles import Block, Picture, Span, SubtitleStyle, parse_srt, screens

STYLE = SubtitleStyle()


def lines(*texts: str, italic: bool = False) -> tuple[tuple[Span, ...], ...]:
    return tuple((Span(text, italic=italic),) for text in texts)


def render(*blocks: Block, style: SubtitleStyle = STYLE) -> Picture:
    picture = render_screen(blocks, style)
    assert picture is not None
    return picture


def centre_x(picture: Picture) -> float:
    return picture.x + picture.width / 2


def ink(picture: Picture) -> int:
    """Light pixels: the white fill of the letters, without their black outline."""
    data = picture.rgba
    return sum(1 for k in range(0, len(data), 4) if data[k] >= 128 and data[k + 3] >= 128)


@pytest.fixture(autouse=True)
def _app(qapp: QApplication) -> None:
    """A Qt application (and a font: see ``tests/conftest.py``) for each test."""


class TestPlacement:
    def test_bottom_centre_by_default(self) -> None:
        picture = render(Block(2, lines("Bonjour")))
        assert abs(centre_x(picture) - STYLE.frame_width / 2) < 3
        bottom = picture.y + picture.height
        assert STYLE.frame_height - STYLE.margin_bottom - 5 < bottom < STYLE.frame_height
        assert len(picture.rgba) == picture.width * picture.height * 4

    def test_top_alignment(self) -> None:
        picture = render(Block(8, lines("En haut")))
        assert STYLE.margin_top - 10 < picture.y < STYLE.margin_top + 10

    def test_left_and_right_alignments(self) -> None:
        left = render(Block(1, lines("Gauche")))
        right = render(Block(3, lines("Droite")))
        assert left.x < STYLE.margin_side
        assert right.x + right.width > STYLE.frame_width - STYLE.margin_side

    def test_two_blocks_make_one_tall_picture(self) -> None:
        picture = render(Block(2, lines("Bas")), Block(8, lines("Haut")))
        assert picture.y < 100 and picture.y + picture.height > 900

    def test_more_lines_take_more_height(self) -> None:
        one = render(Block(2, lines("Une")))
        two = render(Block(2, lines("Une", "Deux")))
        assert two.height > one.height * 1.6
        assert one.y + one.height == pytest.approx(two.y + two.height, abs=3)  # same bottom

    def test_long_lines_are_wrapped_inside_the_safe_area(self) -> None:
        text = " ".join(["mot"] * 80)
        picture = render(Block(2, lines(text)))
        assert picture.width <= STYLE.frame_width - 2 * STYLE.margin_side + 2 * STYLE.outline_px + 6
        assert picture.height > 3 * STYLE.size_px  # several lines

    def test_the_picture_stays_inside_the_frame(self) -> None:
        style = SubtitleStyle(margin_bottom=-30)  # half below the frame: clipped
        picture = render(Block(2, lines("Rogné")), style=style)
        assert picture.y + picture.height <= style.frame_height


class TestLook:
    def test_white_text_with_a_black_outline(self) -> None:
        picture = render(Block(2, lines("H")))
        pixels = {picture.rgba[k : k + 4] for k in range(0, len(picture.rgba), 4)}
        assert bytes([255, 255, 255, 255]) in pixels and bytes([0, 0, 0, 255]) in pixels
        assert all(p[0] == p[1] == p[2] for p in pixels)  # gray levels only

    def test_italic_differs_from_upright(self) -> None:
        upright = render(Block(2, lines("Penché")))
        italic = render(Block(2, lines("Penché", italic=True)))
        assert upright.rgba != italic.rgba

    def test_bold_is_clearly_heavier_than_plain_text(self) -> None:
        # Plain text uses the regular face. A semi-bold would take the bold face of the fonts
        # that have none (Arial, Helvetica, DejaVu Sans): bold no longer showed (ratio 1.0).
        plain = render(Block(2, ((Span("Texte"),),)))
        bold = render(Block(2, ((Span("Texte", bold=True),),)))
        assert ink(bold) > 1.2 * ink(plain)  # ≈ 1.4 to 1.6 with Arial

    def test_underline_changes_the_drawing(self) -> None:
        plain = render(Block(2, ((Span("Texte"),),)))
        bold = render(Block(2, ((Span("Texte", bold=True),),)))
        underlined = render(Block(2, ((Span("Texte", underline=True),),)))
        assert underlined.rgba not in (plain.rgba, bold.rgba)

    def test_nothing_to_draw(self) -> None:
        assert render_screen([], STYLE) is None
        assert render_screen([Block(2, ())], STYLE) is None


class TestWholeFiles:
    def test_every_screen_of_a_file_with_invisible_subtitles_is_drawn(self) -> None:
        """A subtitle made of characters that draw nothing left the renderer without a picture:
        the compilation took that for a rendering without fonts, and failed.
        """
        text = (
            "1\n00:00:01,000 --> 00:00:02,000\n​\n\n"
            "2\n00:00:03,000 --> 00:00:04,000\n‎\n\n"
            "3\n00:00:05,000 --> 00:00:06,000\nVisible​\n"
        )
        shots = screens(parse_srt(text).cues)
        assert [render_screen(shot.blocks, STYLE) is not None for shot in shots] == [True]


class TestThreads:
    def test_a_worker_thread_draws_exactly_the_same_pixels(self) -> None:
        block = Block(2, lines("Rendu dans un fil", "de travail", italic=True))
        reference = render(block)
        results: list[Picture | None] = []
        worker = threading.Thread(target=lambda: results.append(render_screen([block], STYLE)))
        worker.start()
        worker.join(timeout=30)
        assert results == [reference]

    def test_a_worker_thread_draws_the_box_with_the_same_pixels_too(self) -> None:
        """The box is filled with ``QPainter`` on a ``QImage``, as the text: the compilation draws
        it in its worker thread.
        """
        block = Block(2, lines("Rendu dans un fil", "de travail, avec un fond"))
        style = subtitle_style(DiscSettings(subtitle_box=True))
        assert style.box > 0
        reference = render(block, style=style)
        results: list[Picture | None] = []
        worker = threading.Thread(target=lambda: results.append(render_screen([block], style)))
        worker.start()
        worker.join(timeout=30)
        assert results == [reference]
        assert reference != render(block)  # the box is in it


def test_without_any_font_rendering_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(subtitle_raster.QFontDatabase, "families", staticmethod(list))
    with pytest.raises(RasterError, match="Aucune police"):
        render_screen([Block(2, lines("x"))], STYLE)


class TestLookOfTheProject:
    """The sizes that a project may ask for (``DiscSettings.subtitle_size``)."""

    def test_each_size_draws_taller_letters_at_the_same_place(self) -> None:
        pictures = [
            render(
                Block(2, lines("Texte")),
                style=subtitle_style(DiscSettings(subtitle_size=size)),
            )
            for size in (SubtitleSize.SMALL, SubtitleSize.NORMAL, SubtitleSize.LARGE)
        ]
        small, normal, large = (picture.height for picture in pictures)
        assert small < normal < large
        assert small / normal == pytest.approx(43 / 54, abs=0.06)
        assert large / normal == pytest.approx(65 / 54, abs=0.06)
        bottoms = [picture.y + picture.height for picture in pictures]
        assert max(bottoms) - min(bottoms) <= 4  # the same bottom margin, outline aside
        assert normal == render(Block(2, lines("Texte"))).height  # the look of every earlier disc


class TestTheFont:
    """The family that the style names (``DiscSettings.subtitle_font``): Qt takes the first of the
    families it has, so the usual ones follow it, as the fallback of a family that the machine
    lacks. Nothing here depends on the fonts of the machine that runs the tests: the families are
    looked at as Qt resolves them (``QFontInfo``), never as pixels of a given font.
    """

    #: A family that no machine has.
    MISSING = "Garamond Premier Pro Not Installed"

    @staticmethod
    def resolved(family: str) -> str:
        """The family that Qt draws a style that names ``family`` with."""
        style = SubtitleStyle(font_family=family)
        return QFontInfo(subtitle_raster._font(style, Span("x"))).family()

    def test_without_a_family_the_usual_ones_are_tried_in_order(self) -> None:
        font = subtitle_raster._font(STYLE, Span("x"))
        assert font.families() == subtitle_raster._FAMILIES

    def test_the_family_of_the_style_comes_first_then_the_usual_ones(self) -> None:
        font = subtitle_raster._font(SubtitleStyle(font_family="Some Font"), Span("x"))
        assert font.families() == ["Some Font", *subtitle_raster._FAMILIES]

    def test_the_family_applies_to_every_face_of_the_text(self) -> None:
        style = SubtitleStyle(font_family="Some Font")
        for span in (Span("x"), Span("x", italic=True), Span("x", bold=True)):
            assert subtitle_raster._font(style, span).families()[0] == "Some Font"

    def test_a_family_that_the_machine_lacks_resolves_to_the_usual_font(self) -> None:
        assert self.resolved(self.MISSING) == self.resolved("")

    def test_a_family_that_the_machine_lacks_draws_the_pixels_of_the_usual_font(self) -> None:
        missing = render(Block(2, lines("Bonjour")), style=SubtitleStyle(font_family=self.MISSING))
        assert missing == render(Block(2, lines("Bonjour")))

    def test_a_family_that_the_machine_has_is_the_one_that_draws(self) -> None:
        """A family of the machine that can draw Latin letters and is not the usual font: with the
        usual ones behind it, Qt still draws with it. Nothing to check on a machine that has no
        other family.
        """
        usual = self.resolved("")
        Latin = QFontDatabase.WritingSystem.Latin
        others = [
            family
            for family in QFontDatabase.families()
            if not installed(family, [usual])
            and QFontDatabase.isSmoothlyScalable(family)
            and Latin in QFontDatabase.writingSystems(family)
        ]
        if not others:
            pytest.skip("this machine has no font that can draw Latin letters but the usual one")
        assert installed(others[0], [self.resolved(others[0])])

    def test_the_style_font_is_the_one_of_the_project(self) -> None:
        style = subtitle_style(DiscSettings(subtitle_font="Some Font"))
        assert subtitle_raster._font(style, Span("x")).families()[0] == "Some Font"


class TestReadFromTheRight:
    """Arabic and Hebrew: the line was drawn word by word from the left, so its words were in
    the reverse order of the one they are read in."""

    SHORT, LONG = "אב", "גדהוזחטיכל"

    @staticmethod
    def words(picture: Picture) -> list[int]:
        """Widths of the two words of a line, left then right: the widest run of columns
        without white ink is the space between them."""
        inked = [
            any(
                picture.rgba[(y * picture.width + x) * 4] > 128
                and picture.rgba[(y * picture.width + x) * 4 + 3] > 128
                for y in range(picture.height)
            )
            for x in range(picture.width)
        ]
        first, last = inked.index(True), len(inked) - 1 - inked[::-1].index(True)
        gap, gap_start, start = 0, first, None
        for x in range(first, last + 1):
            if inked[x]:
                start = None
                continue
            start = x if start is None else start
            if x - start + 1 > gap:
                gap, gap_start = x - start + 1, start
        return [gap_start - first, last - (gap_start + gap) + 1]

    def test_the_first_word_of_a_hebrew_line_is_at_the_right(self) -> None:
        left, right = self.words(render(Block(2, lines(f"{self.SHORT} {self.LONG}"))))
        assert left > 2 * right  # the long word, written second, is read second: at the left
        left, right = self.words(render(Block(2, lines(f"{self.LONG} {self.SHORT}"))))
        assert right > 2 * left

    def test_a_line_read_from_the_left_is_drawn_as_before(self) -> None:
        left, right = self.words(render(Block(2, lines("ab cdefghijkl"))))
        assert right > 2 * left

    @pytest.mark.parametrize(
        ("written", "from_right", "seen"),
        [
            pytest.param("אב גדה", True, "גדה אב", id="two words"),
            pytest.param("שנת 2024 הגיעה", True, "הגיעה 2024 שנת", id="a number among them"),
            pytest.param(
                "אני Hello World כן", True, "כן Hello World אני", id="latin words keep their order"
            ),
            pytest.param(
                "He said שלום עולם today", False, "He said עולם שלום today", id="a quotation"
            ),
            pytest.param("Call דוד 123", False, "Call 123 דוד", id="a number after the quotation"),
            pytest.param("Room 12 is free", False, "Room 12 is free", id="nothing from the right"),
            pytest.param("12 אב", True, "אב 12", id="a number first"),
        ],
    )
    def test_the_words_are_in_the_order_of_the_unicode_algorithm(
        self, written: str, from_right: bool, seen: str
    ) -> None:
        from bdstyler.gui.subtitle_raster import _reads_from_right, _tokens, visual_order

        tokens = _tokens(written)
        expected = None if written == seen and not from_right else from_right
        assert _reads_from_right(tokens) is expected
        assert "".join(tokens[rank] for rank in visual_order(tokens, from_right)) == seen
