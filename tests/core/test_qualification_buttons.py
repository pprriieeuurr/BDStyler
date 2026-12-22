"""The picture buttons of the qualification disc (``core/qualification_buttons.py``): the six
pictures as formulas, the six looks, and the project of the disc made with ``--image-buttons``.

The judge is in ``test_qualification_buttons_judge.py``, the options, the sheet and the files that
the tool writes in ``test_qualification_buttons_sheet.py``, and what needs ffmpeg and Qt in
``tests/integration/test_qualification_buttons.py``. What a player makes of the pictures is not
said here: nothing of it was tried.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from bdstyler.core import qualification as q
from bdstyler.core import qualification_buttons as buttons
from bdstyler.core import qualification_formats as formats
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    AudioMode,
    ButtonState,
    ButtonStyle,
    EncodingMode,
    MenuMusic,
    Project,
    VideoFormat,
)

from .qualification_buttons_support import project_of, sources_in
from .qualification_support import media, normalized

ROOT = Path(__file__).resolve().parents[2]
WIDTH, HEIGHT = buttons.SIZE
STATES = (ButtonState.NORMAL, ButtonState.SELECTED, ButtonState.ACTIVATED)


def colours(name: str) -> set[tuple[int, int, int, int]]:
    return {buttons.art(name, x, y) for x in range(WIDTH) for y in range(HEIGHT)}


# --------------------------------------------------------------------------- #
# The pictures
# --------------------------------------------------------------------------- #
class TestThePictures:
    def test_six_files_are_made_and_the_seventh_name_is_the_one_that_is_never_written(self) -> None:
        assert buttons.PICTURES == (
            "image-normal.png",
            "image-selected.png",
            "image-activated.png",
            "image-shared.png",
            "image-logo.png",
            "image-smooth.png",
        )
        assert buttons.ABSENT == "image-absent.png" and buttons.ABSENT not in buttons.PICTURES
        with pytest.raises(KeyError):
            buttons.art(buttons.ABSENT, 0, 0)

    def test_each_picture_is_of_the_size_of_the_buttons_so_that_no_fit_changes_it(self) -> None:
        assert buttons.SIZE == (620, 110)
        for name in buttons.PICTURES:
            data = buttons.render(name)
            assert len(data) == WIDTH * HEIGHT * 4
            assert data[:4] == bytes(buttons.art(name, 0, 0))
            last = (HEIGHT * WIDTH - 1) * 4
            assert data[last:] == bytes(buttons.art(name, WIDTH - 1, HEIGHT - 1))

    def test_the_pixels_are_in_the_order_of_the_rows_from_the_top(self) -> None:
        for name in buttons.PICTURES:
            data = buttons.render(name)
            for x, y in ((30, 5), (600, 100), (1, 109)):
                start = (y * WIDTH + x) * 4
                assert data[start : start + 4] == bytes(buttons.art(name, x, y)), (name, x, y)

    def test_each_name_makes_its_own_picture_with_the_colors_written_out_here(self) -> None:
        cells = {  # the first cell, the one beside and below it, the one on the diagonal
            buttons.NORMAL: ((30, 64, 175), (100, 116, 139), (14, 116, 144)),
            buttons.SELECTED: ((21, 128, 61), (132, 204, 22), (13, 148, 136)),
            buttons.ACTIVATED: ((194, 65, 12), (249, 115, 22), (220, 38, 38)),
        }
        for name, (first, beside, diagonal) in cells.items():
            assert buttons.art(name, 0, 0) == (*first, 255)
            assert buttons.art(name, 20, 0) == buttons.art(name, 0, 20) == (*beside, 255)
            assert buttons.art(name, 20, 20) == (*diagonal, 255)
        stripes = ((124, 58, 237), (236, 72, 153), (14, 165, 233), (16, 185, 129))
        for step, color in enumerate(stripes):  # the same color on a line that goes down and left
            assert buttons.art(buttons.SHARED, 20 * step, 0) == (*color, 255)
            assert buttons.art(buttons.SHARED, 0, 20 * step) == (*color, 255)
        assert buttons.art(buttons.LOGO, 0, 0) == (254, 240, 138, 255)
        assert buttons.art(buttons.LOGO, 80, 0) == (125, 211, 252, 255)
        for (x, y), color in {  # none of them within a tenth of a level of a rounding
            (210, 55): (37, 9, 194),
            (450, 20): (237, 9, 12),
            (619, 109): (79, 218, 236),
            (333, 77): (68, 112, 13),
            (555, 3): (185, 8, 24),
        }.items():
            assert buttons.art(buttons.SMOOTH, x, y) == (*color, 255), (x, y)

    def test_a_picture_is_the_same_each_time_it_is_made(self) -> None:
        for name in buttons.PICTURES:
            assert buttons.render(name) == buttons.render(name)

    def test_the_three_pictures_of_the_first_button_are_checkerboards_of_four_flat_colors(
        self,
    ) -> None:
        names = (buttons.NORMAL, buttons.SELECTED, buttons.ACTIVATED)
        palettes = [colours(name) for name in names]
        for palette in palettes:
            assert len(palette) == 4 and {color[3] for color in palette} == {255}
        assert palettes[0].isdisjoint(palettes[1]) and palettes[1].isdisjoint(palettes[2])
        assert palettes[0].isdisjoint(palettes[2])
        for name in names:  # squares of 20 px: the edge between two of them is sharp
            assert buttons.art(name, 19, 0) == buttons.art(name, 0, 0)
            assert buttons.art(name, 20, 0) != buttons.art(name, 19, 0)
            assert buttons.art(name, 0, 20) != buttons.art(name, 0, 19)
            assert buttons.art(name, 20, 20) == buttons.art(name, 40, 0)  # one color a diagonal
            assert buttons.art(name, 80, 0) == buttons.art(name, 0, 0)  # four cells to come back

    def test_the_shared_picture_is_four_diagonal_stripes_and_its_edges_are_sharp(self) -> None:
        assert len(colours(buttons.SHARED)) == 4
        assert {color[3] for color in colours(buttons.SHARED)} == {255}
        for x, y in ((100, 50), (3, 7), (400, 100)):
            assert buttons.art(buttons.SHARED, x, y) == buttons.art(buttons.SHARED, x + 1, y - 1)
            assert buttons.art(buttons.SHARED, x, y) == buttons.art(buttons.SHARED, x + 80, y)
        assert buttons.art(buttons.SHARED, 19, 0) != buttons.art(buttons.SHARED, 20, 0)

    def test_the_logo_has_bars_of_two_colors_and_nothing_between_them_with_no_soft_edge(
        self,
    ) -> None:
        found = colours(buttons.LOGO)
        opaque = {color for color in found if color[3] == 255}
        assert len(opaque) == 2 and found - opaque == {(0, 0, 0, 0)}  # nothing in between
        row = [buttons.art(buttons.LOGO, x, 55) for x in range(WIDTH)]
        assert all(pixel[3] == 255 for pixel in row[0:40])  # a bar 40 px wide
        assert all(pixel == (0, 0, 0, 0) for pixel in row[40:80])  # then 40 px of nothing
        assert row[0] != row[80] and row[0] == row[160]  # the colors alternate every 80 px
        assert all(buttons.art(buttons.LOGO, 7, y) == row[7] for y in range(HEIGHT))  # vertical

    def test_the_smooth_picture_has_far_more_colors_than_a_palette_holds_and_no_edge(self) -> None:
        found = colours(buttons.SMOOTH)
        assert len(found) > 60_000 and len(found) > 200 * 254  # 64,000 measured
        assert {color[3] for color in found} == {255}
        steps = [
            max(
                abs(a - b)
                for a, b in zip(buttons.art(buttons.SMOOTH, x, y)[:3], other[:3], strict=True)
            )
            for x in range(0, WIDTH - 1, 7)
            for y in range(0, HEIGHT - 1, 5)
            for other in (
                buttons.art(buttons.SMOOTH, x + 1, y),
                buttons.art(buttons.SMOOTH, x, y + 1),
            )
        ]
        assert max(steps) <= 6  # it changes slowly: a photograph's sky, not an edge


# --------------------------------------------------------------------------- #
# The six looks
# --------------------------------------------------------------------------- #
class TestTheLooks:
    def test_the_six_buttons_of_the_main_menu_in_its_order(self) -> None:
        assert [look.label for look in buttons.LOOKS] == [
            "Lire le film",
            "Film en VO sous-titrée",
            "Chapitres",
            "Bonus",
            "Bonus sans sous-titres",
            "Langues (essais)",
        ]
        assert len({look.kind for look in buttons.LOOKS}) == 6
        assert (
            buttons.PER_STATE_BUTTON,
            buttons.SHARED_BUTTON,
            buttons.PLATE_BUTTON,
            buttons.SMOOTH_BUTTON,
            buttons.MISSING_BUTTON,
            buttons.PLAIN_BUTTON,
        ) == (0, 1, 2, 3, 4, 5)

    def test_the_picture_of_a_state_comes_before_the_one_that_the_states_share(self) -> None:
        look = buttons.Look("k", "l", shared=buttons.SHARED, own=(buttons.NORMAL, None, None))
        assert [look.picture(state) for state in range(3)] == [
            buttons.NORMAL,
            buttons.SHARED,
            buttons.SHARED,
        ]

    @pytest.mark.parametrize(
        ("number", "named", "drawn"),
        [
            (0, (buttons.NORMAL, buttons.SELECTED, buttons.ACTIVATED), "each its own"),
            (1, (buttons.SHARED,) * 3, "the same"),
            (2, (buttons.LOGO,) * 3, "the same"),
            (3, (buttons.SMOOTH,) * 3, "the same"),
            (4, (buttons.ABSENT,) * 3, "none: the file is not made"),
            (5, (None, None, None), "none"),
        ],
    )
    def test_the_picture_that_each_state_of_each_button_names(
        self, number: int, named: tuple[str | None, ...], drawn: str
    ) -> None:
        look = buttons.LOOKS[number]
        assert tuple(look.picture(state) for state in range(3)) == named
        assert tuple(look.drawn(state) for state in range(3)) == tuple(
            name if name in buttons.PICTURES else None for name in named
        ), drawn

    def test_the_fills_and_the_borders_that_the_looks_do_not_change_are_the_default_ones(
        self,
    ) -> None:
        default = ButtonStyle()
        assert tuple(default.for_state(s).fill for s in STATES) == buttons.DEFAULT_FILLS
        assert (
            tuple(
                (default.for_state(s).border_color, default.for_state(s).border_width)
                for s in STATES
            )
            == buttons.DEFAULT_BORDERS
        )
        for number in (0, 3, 4, 5):
            assert buttons.LOOKS[number].borders == buttons.DEFAULT_BORDERS
        for number in (0, 1, 3, 4, 5):
            assert buttons.LOOKS[number].fills == buttons.DEFAULT_FILLS

    def test_the_second_and_third_buttons_change_only_what_they_try(self) -> None:
        highlight = buttons.LOOKS[buttons.SHARED_BUTTON]
        assert highlight.fills == buttons.DEFAULT_FILLS
        for (colour, width), (default, thin) in zip(
            highlight.borders, buttons.DEFAULT_BORDERS, strict=True
        ):
            assert colour != default and width != thin  # another color and another width
        assert [width for _, width in highlight.borders] == [3, 8, 8]
        plates = buttons.LOOKS[buttons.PLATE_BUTTON].fills
        assert plates == buttons.PLATES
        assert all(plate.endswith("FF") for plate in plates)  # opaque: the page does not show
        assert len(set(plates)) == 3 and not set(plates) & set(buttons.DEFAULT_FILLS)

    def test_what_the_judge_does_not_read_is_wider_than_the_borders_and_the_corners(self) -> None:
        widest = max(width for look in buttons.LOOKS for _, width in look.borders)
        assert widest == 8 <= min(buttons.ROWS) and widest < buttons.COLUMNS[0]
        assert ButtonStyle().corner_radius == 12 and buttons.COLUMNS[0] > 12
        assert buttons.COLUMNS == (24, 596) and WIDTH - 24 == 596
        assert [buttons.ROWS[0], buttons.ROWS[15], buttons.ROWS[16], buttons.ROWS[-1]] == [
            8, 23, 86, 101,
        ]  # fmt: skip
        assert len(buttons.ROWS) == 32 and buttons.ROWS[-1] == HEIGHT - 9
        # the text stands in rows 40 to 75 (measured on the disc, with two sets of fonts)
        assert 23 < 40 and 75 < 86


class TestTheStyle:
    def test_the_first_button_has_a_picture_for_each_state_and_none_shared(self) -> None:
        folder = Path("somewhere")
        made = buttons.style(buttons.LOOKS[0], folder)
        assert made.image_path is None
        assert [made.image_for(state) for state in STATES] == [
            folder / buttons.NORMAL,
            folder / buttons.SELECTED,
            folder / buttons.ACTIVATED,
        ]

    def test_the_others_share_one_picture_between_their_states(self) -> None:
        folder = Path("somewhere")
        for number, name in (
            (1, buttons.SHARED),
            (2, buttons.LOGO),
            (3, buttons.SMOOTH),
            (4, buttons.ABSENT),
        ):
            made = buttons.style(buttons.LOOKS[number], folder)
            assert made.image_path == folder / name
            assert [made.for_state(state).image_path for state in STATES] == [None] * 3
            assert [made.image_for(state) for state in STATES] == [folder / name] * 3

    def test_the_sixth_button_is_the_plain_box_of_the_default_style(self) -> None:
        assert buttons.style(buttons.LOOKS[5], Path("somewhere")) == ButtonStyle()

    def test_the_fills_and_the_borders_of_the_look_are_those_of_the_style(self) -> None:
        for look in buttons.LOOKS:
            made = buttons.style(look, Path("somewhere"))
            assert tuple(made.for_state(s).fill for s in STATES) == look.fills
            assert (
                tuple(
                    (made.for_state(s).border_color, made.for_state(s).border_width) for s in STATES
                )
                == look.borders
            )
            assert made.corner_radius == 12 and made.image_fit == ButtonStyle().image_fit
            assert [made.for_state(s).text_color for s in STATES] == [
                ButtonStyle().for_state(s).text_color for s in STATES
            ]


# --------------------------------------------------------------------------- #
# The project
# --------------------------------------------------------------------------- #
@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return sources_in(tmp_path)


def baseline(sources: q.QualificationSources) -> Any:
    return q.build_project(sources, **media(sources, FPS_23_976))


class TestTheProject:
    def test_the_six_buttons_of_the_main_menu_get_their_looks_and_nothing_else_changes(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        folder = sources.buttons
        assert folder is not None
        main = project.menus[0].buttons()
        assert len(main) == 6
        for button, look in zip(main, buttons.LOOKS, strict=True):
            assert button.label == look.label
            assert button.style == buttons.style(look, folder)
            assert (button.rect.width, button.rect.height) == buttons.SIZE
        for button in main:  # with their styles put back, it is the plain disc
            button.style = ButtonStyle()
        assert normalized(project) == normalized(baseline(sources))

    def test_the_other_two_menus_have_no_picture(self, sources: q.QualificationSources) -> None:
        project = project_of(sources)
        for menu in project.menus[1:]:
            for button in menu.buttons():
                assert not [c for c in button.style.image_carriers() if c.image_path is not None]

    def test_the_disc_without_the_option_has_no_picture_on_any_button(
        self, sources: q.QualificationSources
    ) -> None:
        for menu in baseline(sources).menus:
            for button in menu.buttons():
                assert button.style == ButtonStyle()
        again = q.build_project(sources, **media(sources, FPS_23_976), image_buttons=False)
        assert normalized(again) == normalized(baseline(sources))

    def test_the_pictures_are_in_the_folder_of_the_sources_and_the_fifth_is_not_made(
        self, sources: q.QualificationSources
    ) -> None:
        assert sources.buttons is not None
        paths = {
            carrier.image_path
            for button in project_of(sources).menus[0].buttons()
            for carrier in button.style.image_carriers()
            if carrier.image_path is not None
        }
        assert paths == {sources.buttons / name for name in (*buttons.PICTURES, buttons.ABSENT)}

    def test_a_disc_without_the_folder_of_the_pictures_is_refused(
        self, sources: q.QualificationSources
    ) -> None:
        with pytest.raises(ValueError, match="needs the folder of the pictures"):
            project_of(replace(sources, buttons=None))

    @pytest.mark.parametrize(
        "options",
        [
            {"subtitle_look": "low"},
            {"music": MenuMusic(path=Path("music.ac3"))},
            {"video_format": VideoFormat.HD_720},
            {"copy_bonus": True},
        ],
    )
    def test_the_other_experiments_are_refused_with_a_sentence(
        self, sources: q.QualificationSources, options: dict[str, Any]
    ) -> None:
        found = media(sources, FPS_23_976)
        with pytest.raises(ValueError, match=r"tried alone|does not go with"):
            q.build_project(sources, **found, image_buttons=True, **options)

    def test_the_subtitle_files_do_not_go_with_it_either(
        self, sources: q.QualificationSources
    ) -> None:
        project = baseline(sources)
        formats.add_files(project, [Path(track.file) for track in formats.TRACKS])
        with pytest.raises(ValueError, match=r"does not go with.*tried alone"):
            buttons.configure(project, sources.buttons)

    def test_a_main_menu_that_is_not_the_tools_is_refused(
        self, sources: q.QualificationSources
    ) -> None:
        project = baseline(sources)
        project.menus[0].buttons()[2].label = "Autre chose"
        with pytest.raises(ValueError, match=r"six buttons of 620 × 110"):
            buttons.configure(project, sources.buttons)
        project = baseline(sources)
        project.menus[0].buttons()[0].rect = replace(project.menus[0].buttons()[0].rect, width=500)
        with pytest.raises(ValueError, match=r"six buttons of 620 × 110"):
            buttons.configure(project, sources.buttons)

    @pytest.mark.parametrize(
        "spoil",
        [
            lambda p: setattr(p.disc, "normalize_loudness", True),
            lambda p: setattr(p.disc, "subtitle_box", True),
            lambda p: setattr(p.disc, "video_format", VideoFormat.HD_720),
            lambda p: setattr(p.disc, "frame_rate", FPS_25),
            lambda p: setattr(p.titles[1], "encoding", EncodingMode.REMUX),
            lambda p: setattr(p.titles[0].audio_tracks[0], "audio_mode", AudioMode.KEEP),
            lambda p: setattr(p.menus[0], "music", MenuMusic(path=Path("music.ac3"))),
            lambda p: p.titles.pop(),
            lambda p: p.titles[0].subtitle_tracks.pop(),
            lambda p: p.titles[0].subtitle_tracks.append(p.titles[0].subtitle_tracks[0]),
        ],
        ids=[
            "loudness",
            "box",
            "720p",
            "25 fps",
            "copy",
            "kept sound",
            "music",
            "one title",
            "two subtitle tracks",
            "four subtitle tracks",
        ],
    )
    def test_a_disc_that_is_not_the_plain_one_is_refused_by_the_module_itself(
        self, sources: q.QualificationSources, spoil: Callable[[Project], object]
    ) -> None:
        project = baseline(sources)
        spoil(project)
        with pytest.raises(ValueError, match=r"does not go with music.*tried alone"):
            buttons.configure(project, sources.buttons)


# --------------------------------------------------------------------------- #
# The module
# --------------------------------------------------------------------------- #
def imported(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.add(node.module)
    return found


class TestTheModule:
    def test_it_is_pure_data_and_shares_no_code_with_the_writer_or_the_renderers(self) -> None:
        names = imported(ROOT / "src" / "bdstyler" / "core" / "qualification_buttons.py")
        assert {n for n in names if n.startswith("bdstyler")} == {
            "bdstyler.core.qualification_subtitles",
            "bdstyler.models",
        }
        assert not {
            n for n in names if n.split(".")[0] in {"bdmvkit", "PySide6", "subprocess", "ffmpeg"}
        }

    def test_it_exports_what_the_tool_and_the_tests_use(self) -> None:
        assert set(buttons.__all__) >= {
            "ABSENT", "LOOKS", "PICTURES", "SIZE", "Look", "Picture", "Reading", "Verdict",
            "art", "configure", "judge", "render", "style",
        }  # fmt: skip

    def test_the_main_menu_it_expects_is_the_one_that_the_tool_builds(
        self, sources: q.QualificationSources
    ) -> None:
        labels = [button.label for button in baseline(sources).menus[0].buttons()]
        assert labels == [look.label for look in buttons.LOOKS]
