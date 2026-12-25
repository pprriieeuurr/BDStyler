"""A button that shows a picture, drawn without Qt: the fill, the picture over it, the border over
both, then the label; the picture fitted to the whole button and cut to its rounded outline; and
the plain box where the file cannot be read.

ffmpeg is a stand-in that reads the pictures with Qt (``picture_support``), so that this holds
where there is no ffmpeg; the same drawing is compared with Qt's, with the real ffmpeg, by
``test_button_pictures_parity``.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from bdstyler.models import (
    Button,
    ButtonState,
    ButtonStyle,
    FitMode,
    FontStyle,
    Rect,
    StateStyle,
)
from bdstyler.raster import menus
from bdstyler.raster.canvas import Canvas, Polygon, clipped
from bdstyler.tasks import BackendUnavailableError

from .picture_support import (
    BLUE,
    CLEAR,
    GREEN,
    RED,
    YELLOW,
    FakeFfmpeg,
    Pixel,
    button_of,
    flat,
    halves,
    near,
    style_of,
)

NORMAL, SELECTED, ACTIVATED = ButtonState


class Shot:
    """A button drawn: what each pixel is (straight colors and opacity)."""

    def __init__(self, canvas: Canvas) -> None:
        self.canvas = canvas
        self.width = canvas.width
        self.height = canvas.height
        self._rgba = canvas.rgba()

    def __getitem__(self, place: tuple[int, int]) -> Pixel:
        x, y = place
        start = 4 * (y * self.width + x)
        red, green, blue, alpha = self._rgba[start : start + 4]
        return red, green, blue, alpha

    def alphas(self) -> bytes:
        return self._rgba[3::4]

    def count(self, pixel: Pixel) -> int:
        return sum(self[x, y] == pixel for x in range(self.width) for y in range(self.height))


def draw(button: Button, state: ButtonState, fonts: Path) -> Shot:
    return Shot(menus.draw_button(button, state, fonts))


#: What the tests of pictures run with, but those of the machines that have no ffmpeg.
stands_in = pytest.mark.usefixtures("fake_ffmpeg")


@stands_in
class TestTheOrderOfWhatIsDrawn:
    def test_the_fill_is_behind_the_picture_and_shows_through_it(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, "#FF000080")
        shot = draw(button_of(style_of(fill=BLUE, image_path=picture)), NORMAL, bundled_fonts)
        assert near(shot[310, 55], (128, 0, 127, 255))

    def test_an_opaque_picture_hides_the_fill(self, tmp_path: Path, bundled_fonts: Path) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        shot = draw(button_of(style_of(fill=BLUE, image_path=picture)), NORMAL, bundled_fonts)
        assert shot[310, 55] == (255, 0, 0, 255)

    def test_a_picture_with_transparent_parts_shows_the_fill_there_only(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        picture = halves(tmp_path / "half.png", 620, 110, CLEAR, RED)
        style = style_of(fill=BLUE, image_path=picture, image_fit=FitMode.STRETCH)
        shot = draw(button_of(style), NORMAL, bundled_fonts)
        assert shot[150, 55] == (0, 0, 255, 255)
        assert shot[450, 55] == (255, 0, 0, 255)

    def test_the_border_is_drawn_over_the_picture(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        style = style_of(fill=BLUE, border=8, corner_radius=0, image_path=picture)
        shot = draw(button_of(style), NORMAL, bundled_fonts)
        assert shot[6, 55] == (0, 255, 0, 255)  # the picture goes to the middle of the border
        assert shot[55, 6] == (0, 255, 0, 255)
        assert shot[20, 55] == (255, 0, 0, 255)

    @pytest.mark.parametrize("border", [1, 2])
    def test_a_thin_border_is_drawn_over_the_picture_too(
        self, border: int, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        style = style_of(fill=BLUE, border=border, corner_radius=0, image_path=picture)
        shot = draw(button_of(style), NORMAL, bundled_fonts)
        assert shot[0, 55] == (0, 255, 0, 255)
        assert shot[55, 0] == (0, 255, 0, 255)
        assert shot[20, 55] == (255, 0, 0, 255)

    def test_a_translucent_border_lets_the_picture_show_through(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        state = StateStyle(fill=CLEAR, border_width=8, border_color="#00FF0080")
        style = ButtonStyle(
            normal=state, selected=state, activated=state, corner_radius=0, image_path=picture
        )
        shot = draw(button_of(style), NORMAL, bundled_fonts)
        assert near(shot[6, 55], (127, 128, 0, 255))  # the border over the picture
        assert shot[1, 55][3] == 128  # beyond the middle of the border: the border alone

    def test_the_label_is_over_the_border_and_the_picture(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        picture = flat(tmp_path / "blue.png", 300, 130, BLUE)
        text = StateStyle(fill=CLEAR, border_width=4, border_color=GREEN, text_color=YELLOW)
        style = ButtonStyle(normal=text, selected=text, activated=text, image_path=picture)
        font = FontStyle(size=90, bold=True)
        size = Rect(0, 0, 300, 130)
        shown = Button(label="M", font=font, rect=size, style=style)
        empty = Button(label="", font=font, rect=size, style=style)
        assert draw(shown, NORMAL, bundled_fonts).count((255, 255, 0, 255)) >= 20
        assert draw(empty, NORMAL, bundled_fonts).count((255, 255, 0, 255)) == 0


@stands_in
class TestTheClipToTheRoundedOutline:
    def test_the_corners_of_a_picture_do_not_poke_out_of_a_round_button(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        round_ = draw(
            button_of(style_of(corner_radius=36, image_path=picture)), NORMAL, bundled_fonts
        )
        square = draw(
            button_of(style_of(corner_radius=0, image_path=picture)), NORMAL, bundled_fonts
        )
        assert round_[0, 0][3] == 0
        assert round_[3, 3][3] == 0
        assert square[0, 0] == (255, 0, 0, 255)

    def test_the_edge_of_the_clip_is_smooth(self, tmp_path: Path, bundled_fonts: Path) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        style = style_of(corner_radius=36, image_path=picture)
        shot = draw(button_of(style), NORMAL, bundled_fonts)
        assert 0 < shot[10, 10][3] < 255
        assert shot[40, 40] == (255, 0, 0, 255)
        edge = [shot[x, 10][3] for x in range(5, 20)]
        assert edge == sorted(edge)

    @pytest.mark.parametrize("radius", [0, 12, 36, 1000])
    @pytest.mark.parametrize("border", [0, 4, 8])
    def test_the_picture_is_cut_as_the_fill_is_by_the_same_coverage(
        self, radius: int, border: int, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        """An opaque picture over nothing has the opacity that an opaque fill has, to the byte:
        the corners, the arcs and the border are those of the box.
        """
        picture = flat(tmp_path / "red.png", 300, 100, RED)
        plain = draw(
            button_of(style_of(fill=RED, border=border, corner_radius=radius), (300, 100)),
            NORMAL,
            bundled_fonts,
        )
        style = style_of(border=border, corner_radius=radius, image_path=picture)
        shown = draw(button_of(style, (300, 100)), NORMAL, bundled_fonts)
        assert shown.alphas() == plain.alphas()


@stands_in
class TestTheFit:
    def two_colors(self, tmp_path: Path) -> Path:
        return halves(tmp_path / "halves.png", 200, 100, RED, BLUE)

    def test_contain_keeps_the_whole_picture_with_bands_at_the_sides(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        style = style_of(
            corner_radius=0, image_path=self.two_colors(tmp_path), image_fit=FitMode.CONTAIN
        )
        shot = draw(button_of(style), NORMAL, bundled_fonts)  # 220 × 110 in the middle
        assert shot[100, 55][3] == 0
        assert shot[500, 55][3] == 0
        assert shot[250, 55] == (255, 0, 0, 255)
        assert shot[370, 55] == (0, 0, 255, 255)

    def test_cover_fills_the_button_and_crops_the_picture(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        style = style_of(
            corner_radius=0, image_path=self.two_colors(tmp_path), image_fit=FitMode.COVER
        )
        shot = draw(button_of(style), NORMAL, bundled_fonts)
        assert set(shot.alphas()) == {255}
        assert shot[100, 55] == (255, 0, 0, 255)
        assert shot[500, 55] == (0, 0, 255, 255)

    def test_stretch_shows_both_halves_over_the_whole_width(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        style = style_of(
            corner_radius=0, image_path=self.two_colors(tmp_path), image_fit=FitMode.STRETCH
        )
        shot = draw(button_of(style), NORMAL, bundled_fonts)
        assert set(shot.alphas()) == {255}
        assert shot[100, 55] == (255, 0, 0, 255)
        assert shot[500, 55] == (0, 0, 255, 255)

    def test_the_picture_is_asked_for_at_the_size_of_the_whole_button(
        self, tmp_path: Path, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        """Not the area inside the padding of the label, not the border: the whole button."""
        style = style_of(border=8, image_path=self.two_colors(tmp_path))
        draw(button_of(style, (310, 90)), NORMAL, bundled_fonts)
        assert [size for *_, size in fake_ffmpeg.runs] == [(310, 90)]


@stands_in
class TestEachState:
    def style_with(self, tmp_path: Path) -> ButtonStyle:
        normal, selected, activated = (
            StateStyle(fill=CLEAR, image_path=flat(tmp_path / f"{name}.png", 620, 110, color))
            for name, color in (("n", RED), ("s", GREEN), ("a", BLUE))
        )
        return ButtonStyle(normal=normal, selected=selected, activated=activated)

    def test_each_state_shows_its_own_picture(self, tmp_path: Path, bundled_fonts: Path) -> None:
        button = button_of(self.style_with(tmp_path))
        centers = [draw(button, state, bundled_fonts)[310, 55] for state in ButtonState]
        assert centers == [(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)]

    def test_the_states_without_a_picture_show_the_shared_one(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        button = button_of(style_of(image_path=flat(tmp_path / "shared.png", 620, 110, YELLOW)))
        for state in ButtonState:
            assert draw(button, state, bundled_fonts)[310, 55] == (255, 255, 0, 255)

    def test_a_picture_of_a_state_wins_for_that_state_only(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        style = style_of(image_path=flat(tmp_path / "shared.png", 620, 110, YELLOW))
        style.selected.image_path = flat(tmp_path / "own.png", 620, 110, RED)
        button = button_of(style)
        centers = [draw(button, state, bundled_fonts)[310, 55] for state in ButtonState]
        assert centers == [(255, 255, 0, 255), (255, 0, 0, 255), (255, 255, 0, 255)]

    def test_the_border_of_a_state_is_over_the_picture_that_the_states_share(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        picture = flat(tmp_path / "shared.png", 620, 110, BLUE)
        quiet = StateStyle(fill=CLEAR, border_width=0)
        loud = StateStyle(fill=CLEAR, border_width=6, border_color=YELLOW)
        style = ButtonStyle(normal=quiet, selected=loud, activated=quiet, image_path=picture)
        button = button_of(style)
        assert draw(button, NORMAL, bundled_fonts)[3, 55][:3] == (0, 0, 255)
        assert draw(button, SELECTED, bundled_fonts)[3, 55] == (255, 255, 0, 255)


@stands_in
class TestAPictureThatCannotBeRead:
    @pytest.fixture(
        params=["missing", "not a picture", "a folder", "empty file", "a null character"]
    )
    def unreadable(self, request: pytest.FixtureRequest, tmp_path: Path) -> Path:
        path = tmp_path / (
            "pic\0ture.png" if request.param == "a null character" else "picture.png"
        )
        if request.param == "not a picture":
            path.write_text("this is not a picture", encoding="utf-8")
        elif request.param == "a folder":
            path.mkdir()
        elif request.param == "empty file":
            path.write_bytes(b"")
        return path

    def test_the_plain_box_is_drawn_and_nothing_is_raised(
        self, unreadable: Path, bundled_fonts: Path
    ) -> None:
        fill = StateStyle(fill="#1F2937CC", border_width=4, border_color=GREEN)
        plain = ButtonStyle(normal=fill, selected=fill, activated=fill)
        with_picture = ButtonStyle(
            normal=fill, selected=fill, activated=fill, image_path=unreadable
        )
        for state in ButtonState:
            expected = menus.draw_button(button_of(plain, label="Lire"), state, bundled_fonts)
            drawn = menus.draw_button(button_of(with_picture, label="Lire"), state, bundled_fonts)
            assert drawn.premultiplied() == expected.premultiplied()

    def test_a_state_that_cannot_read_its_own_picture_does_not_show_the_shared_one(
        self, unreadable: Path, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        style = style_of(fill=BLUE, image_path=flat(tmp_path / "shared.png", 620, 110, RED))
        style.selected.image_path = unreadable
        button = button_of(style)
        assert draw(button, NORMAL, bundled_fonts)[310, 55] == (255, 0, 0, 255)
        assert draw(button, SELECTED, bundled_fonts)[310, 55] == (0, 0, 255, 255)

    def test_the_marker_of_a_missing_picture_is_not_drawn_on_a_button(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        """Burned with a system font over the label of a button that has to stay usable: the
        plain box is what a button without a picture is.
        """
        style = style_of(fill=BLUE, image_path=tmp_path / "nowhere.png")
        shot = draw(button_of(style, label=""), NORMAL, bundled_fonts)
        assert {shot[x, 55] for x in range(20, 600)} == {(0, 0, 255, 255)}

    def test_ffmpeg_that_runs_out_of_time_leaves_the_plain_box(
        self,
        tmp_path: Path,
        bundled_fonts: Path,
        monkeypatch: pytest.MonkeyPatch,
        fake_ffmpeg: FakeFfmpeg,
    ) -> None:
        """A phone draws its menus while nothing else of the application can: ffmpeg is given
        a time to read a picture, and what it does not read in it is a picture it cannot read.
        """
        fake_ffmpeg.hangs.add("slow.png")
        style = style_of(fill=BLUE, image_path=flat(tmp_path / "slow.png", 620, 110, RED))
        shot = draw(button_of(style), NORMAL, bundled_fonts)
        assert shot[310, 55] == (0, 0, 255, 255)
        (options,) = fake_ffmpeg.options
        assert 0 < options["timeout"] <= 120

    @pytest.mark.parametrize(
        ("code", "rows"),
        [(0, 55), (0, 111), (1, 110)],
        ids=["short frame", "long frame", "ffmpeg failed"],
    )
    def test_what_ffmpeg_gives_is_a_picture_only_if_it_succeeded_and_is_whole(
        self,
        code: int,
        rows: int,
        tmp_path: Path,
        bundled_fonts: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def gives(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
            return subprocess.CompletedProcess(
                command, code, bytes((255, 0, 0, 255)) * 620 * rows, b""
            )

        monkeypatch.setattr(subprocess, "run", gives)
        style = style_of(fill=BLUE, image_path=flat(tmp_path / "red.png", 620, 110, RED))
        shot = draw(button_of(style), NORMAL, bundled_fonts)
        assert shot[310, 20] == (0, 0, 255, 255)  # none of it is drawn, not even the part there
        assert shot[310, 100] == (0, 0, 255, 255)


class TestWithoutFfmpeg:
    """The files are what decides: a button whose picture is not there needs nothing."""

    @pytest.fixture(autouse=True)
    def no_ffmpeg(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(shutil, "which", lambda name, *args, **options: None)

    def test_a_picture_that_is_there_cannot_be_drawn(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        picture = flat(tmp_path / "red.png", 620, 110, RED)
        with pytest.raises(BackendUnavailableError, match="ffmpeg"):
            draw(button_of(style_of(image_path=picture)), NORMAL, bundled_fonts)

    def test_a_picture_that_is_not_there_leaves_the_plain_box(
        self, tmp_path: Path, bundled_fonts: Path
    ) -> None:
        style = style_of(fill=BLUE, image_path=tmp_path / "nowhere.png")
        assert draw(button_of(style), NORMAL, bundled_fonts)[310, 55] == (0, 0, 255, 255)

    def test_a_button_without_a_picture_needs_no_ffmpeg(self, bundled_fonts: Path) -> None:
        style = style_of(fill=BLUE)
        assert draw(button_of(style), NORMAL, bundled_fonts)[310, 55] == (0, 0, 255, 255)


@stands_in
class TestWithoutAPicture:
    def test_ffmpeg_is_not_asked_for_anything(
        self, bundled_fonts: Path, fake_ffmpeg: FakeFfmpeg
    ) -> None:
        for state in ButtonState:
            menus.draw_button(
                button_of(style_of(fill=BLUE, border=4), label="Lire"), state, bundled_fonts
            )
        assert fake_ffmpeg.runs == []

    @pytest.mark.parametrize(("radius", "border"), [(0, 0), (12, 4), (36, 8), (1000, 30)])
    def test_the_box_is_the_inside_then_the_ring(
        self, radius: int, border: int, bundled_fonts: Path
    ) -> None:
        """What ``box`` draws is what ``box_shape`` outlines, the inside then the ring."""
        area = menus._Area(0, 0, 200, 80)
        inside, ring = menus._Painter.box_shape(area, radius, border)
        by_box = menus._Painter(200, 80, bundled_fonts)
        by_box.box(area, "#FF0000C0", radius, "#00FF0080", border)
        by_shape = menus._Painter(200, 80, bundled_fonts)
        by_shape.fill(inside, menus.RGBA.from_hex("#FF0000C0"))
        if ring:
            by_shape.fill(ring, menus.RGBA.from_hex("#00FF0080"))
        assert by_box.premultiplied() == by_shape.premultiplied()
        assert bool(ring) == bool(border)


class TestTheCutOfAPicture:
    """``clipped``: the part of a picture that is inside outlines, wherever the picture is."""

    PIXEL = bytes((200, 100, 50, 255))

    def rows(self, cut: bytes, width: int) -> list[list[bytes]]:
        return [
            [cut[4 * (y * width + x) : 4 * (y * width + x) + 4] for x in range(width)]
            for y in range(len(cut) // (4 * width))
        ]

    def square(self, left: float, top: float, right: float, bottom: float) -> Polygon:
        return [(left, top), (right, top), (right, bottom), (left, bottom)]

    def test_what_is_inside_is_kept_and_the_rest_is_not_there(self) -> None:
        cut = clipped(self.PIXEL * 24, 6, [self.square(1, 1, 5, 3)], 0, 0)
        for y, row in enumerate(self.rows(cut, 6)):
            for x, pixel in enumerate(row):
                assert pixel == (self.PIXEL if 1 <= x < 5 and 1 <= y < 3 else bytes(4)), (x, y)

    def test_a_picture_that_is_not_at_the_corner_is_cut_where_it_is(self) -> None:
        cut = clipped(self.PIXEL * 24, 6, [self.square(11, 21, 15, 23)], 10, 20)
        for y, row in enumerate(self.rows(cut, 6)):
            for x, pixel in enumerate(row):
                assert pixel == (self.PIXEL if 1 <= x < 5 and 1 <= y < 3 else bytes(4)), (x, y)

    def test_the_same_cut_wherever_the_picture_is(self) -> None:
        pixels = bytes(range(96))
        outline = [(1.5, 0.5), (5.5, 1.5), (4.5, 3.5), (0.5, 2.5)]
        moved = [(x + 30, y + 70) for x, y in outline]
        assert clipped(pixels, 6, [outline], 0, 0) == clipped(pixels, 6, [moved], 30, 70)

    def test_a_pixel_that_is_half_inside_is_half_there(self) -> None:
        cut = clipped(self.PIXEL * 24, 6, [self.square(1.5, 0, 5, 4)], 0, 0)
        half = self.rows(cut, 6)[1][1]
        assert all(abs(got - want) <= 1 for got, want in zip(half, (100, 50, 25, 128), strict=True))
        assert self.rows(cut, 6)[1][2] == self.PIXEL

    def test_outlines_that_hold_the_whole_picture_leave_it_as_it_is(self) -> None:
        pixels = bytes(range(96))
        assert clipped(pixels, 6, [self.square(-5, -5, 50, 50)], 0, 0) == pixels
