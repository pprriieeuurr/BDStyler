"""Chapters, automatic navigation and project files."""

from __future__ import annotations

import codecs
import json
from pathlib import Path

import pytest

import bdstyler
from bdstyler.core.chapters import (
    MAX_TIMECODE_MS,
    auto_chapters,
    format_timecode,
    parse_timecode,
)
from bdstyler.core.locations import map_paths
from bdstyler.core.navigation import auto_navigation
from bdstyler.core.project_io import (
    FILE_EXTENSION,
    ProjectFormatError,
    load_project,
    project_to_dict,
    save_project,
)
from bdstyler.models import (
    Action,
    ActionKind,
    AudioStreamInfo,
    Button,
    Chapter,
    Direction,
    DiscType,
    MediaInfo,
    MenuMusic,
    Navigation,
    Project,
    Rect,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    Title,
    VideoQuality,
)

# --------------------------------------------------------------------------- #
# Chapters
# --------------------------------------------------------------------------- #


class TestTimecode:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("00:00:00.000", 0),
            ("01:02:03.456", 3_723_456),
            ("1:02:03", 3_723_000),
            ("12:34.5", 754_500),  # 12 min 34.5 s
            ("00:00:01,25", 1_250),
            ("  00:10:00.000  ", 600_000),
            ("120:00", 7_200_000),  # minutes > 59 allowed without hours
        ],
    )
    def test_parse(self, text: str, expected: int) -> None:
        assert parse_timecode(text) == expected

    @pytest.mark.parametrize(
        "bad", ["", "abc", "1:2:3:4", "00:00:60", "01:60:00", "00:00:00.1234", "-1:00"]
    )
    def test_parse_rejects(self, bad: str) -> None:
        with pytest.raises(ValueError):
            parse_timecode(bad)

    @pytest.mark.parametrize("ms", [0, 1, 999, 1_000, 61_001, 3_723_456, 86_400_000])
    def test_format_parse_roundtrip(self, ms: int) -> None:
        assert parse_timecode(format_timecode(ms)) == ms

    def test_the_latest_timecode_is_the_last_one_of_two_digits_of_hours(self) -> None:
        assert MAX_TIMECODE_MS == 359_999_999
        assert parse_timecode("99:59:59.999") == MAX_TIMECODE_MS
        assert format_timecode(MAX_TIMECODE_MS) == "99:59:59.999"
        assert parse_timecode("999:59") == 59_999_000  # minutes alone stay below it

    @pytest.mark.parametrize(
        ("text", "refusal"),
        [
            ("100:00:00", "Timecode hors limites"),
            ("999:59:59.999", "Timecode hors limites"),
            ("1000:00:00", "Timecode invalide"),
            # 2**53 ms is passed: saved, the project could not be opened again
            ("9999999999:00:00", "Timecode invalide"),
            ("99999999999:00:00", "Timecode invalide"),
            # more digits than Python turns into an integer
            ("9" * 5000 + ":00:00", "Timecode invalide"),
        ],
    )
    def test_a_number_of_hours_without_end_is_refused(self, text: str, refusal: str) -> None:
        with pytest.raises(ValueError, match=refusal):
            parse_timecode(text)

    def test_a_chapter_at_the_latest_timecode_is_saved_in_a_project_that_opens(
        self, tmp_path: Path
    ) -> None:
        project = Project.new("Démo")
        title = Title(name="Film", source_path=tmp_path / "film.mkv")
        project.add_title(title)
        title.chapters = [Chapter(time_ms=0), Chapter(time_ms=parse_timecode("99:59:59.999"))]
        target = tmp_path / f"demo{FILE_EXTENSION}"
        save_project(project, target)
        chapters = load_project(target).titles[0].chapters
        assert [chapter.time_ms for chapter in chapters] == [0, MAX_TIMECODE_MS]

    def test_format(self) -> None:
        assert format_timecode(3_723_456) == "01:02:03.456"
        with pytest.raises(ValueError):
            format_timecode(-1)


class TestAutoChapters:
    def test_every_five_minutes(self) -> None:
        chapters = auto_chapters(23 * 60_000, 5)
        assert [c.time_ms for c in chapters] == [0, 300_000, 600_000, 900_000, 1_200_000]
        assert chapters[1].name == "Chapitre 2"

    def test_last_chapter_starts_before_the_end(self) -> None:
        assert [c.time_ms for c in auto_chapters(600_000, 5)] == [
            0,
            300_000,
        ]  # no chapter at 600,000

    def test_empty_duration_gives_no_chapter(self) -> None:
        assert auto_chapters(0, 5) == []

    @pytest.mark.parametrize("interval", [0, -1, 0.001])
    def test_rejects_unreasonable_interval(self, interval: float) -> None:
        with pytest.raises(ValueError):
            auto_chapters(60_000, interval)


# --------------------------------------------------------------------------- #
# Automatic navigation
# --------------------------------------------------------------------------- #


def _button(label: str, x: int, y: int, w: int = 200, h: int = 80) -> Button:
    return Button(id=label, label=label, rect=Rect(x, y, w, h))


def _link_button(label: str, x: int, y: int, w: int = 300, h: int = 90) -> Button:
    """A button that leads to a menu, as those of the pages do."""
    button = _button(label, x, y, w, h)
    button.actions = [Action(kind=ActionKind.JUMP_MENU)]
    return button


def _all_reached(navigation: dict[str, Navigation], start: str) -> set[str]:
    """The buttons that the arrows lead to from ``start``, itself included."""
    seen, todo = {start}, [start]
    while todo:
        new = [target for target in navigation[todo.pop()].targets() if target not in seen]
        seen.update(new)
        todo.extend(new)
    return seen


class TestAutoNavigation:
    def test_vertical_list(self) -> None:
        a, b, c = _button("a", 100, 100), _button("b", 100, 200), _button("c", 100, 300)
        nav = auto_navigation([a, b, c])
        assert nav["a"].down == "b" and nav["a"].up is None
        assert nav["b"].up == "a" and nav["b"].down == "c"
        assert nav["c"].down is None
        assert nav["b"].left is None and nav["b"].right is None  # same column: no lateral neighbor

    def test_two_by_two_grid(self) -> None:
        a, b = _button("a", 0, 0), _button("b", 300, 0)
        c, d = _button("c", 0, 200), _button("d", 300, 200)
        nav = auto_navigation([a, b, c, d])
        assert (nav["a"].right, nav["a"].down) == ("b", "c")
        assert (nav["d"].left, nav["d"].up) == ("c", "b")

    def test_prefers_aligned_button_over_slightly_closer_diagonal(self) -> None:
        source = _button("s", 0, 0)
        aligned = _button("aligned", 400, 0)
        diagonal = _button("diag", 300, 150)
        assert auto_navigation([source, aligned, diagonal])["s"].right == "aligned"

    @pytest.mark.parametrize("dx, dy", [(0, 600), (600, 0), (-600, -600), (0, 20), (25, 0)])
    def test_a_name_far_from_its_picture_does_not_move_the_button_off_its_row(
        self, dx: int, dy: int
    ) -> None:
        # three pictures on a row, the name of the middle one dragged away, or a little
        left, middle = _button("left", 100, 200, 320, 180), _button("middle", 500, 200, 320, 180)
        right = _button("right", 900, 200, 320, 180)
        middle.thumbnail_title_id = "film"
        middle.label_rect = Rect(dx, 188 + dy, 320, 60)
        nav = auto_navigation([left, middle, right])
        assert (nav["left"].right, nav["right"].left) == ("middle", "middle")

    def test_left_and_right_stay_on_the_row(self) -> None:
        # a chapter page without "Retour": "Suivant" at the other end of the row of "Précédent",
        # a chapter button nearer, above them
        card = _button("card", 160, 330, 480, 150)
        previous = _button("previous", 160, 830, 300, 90)
        following = _button("next", 1460, 830, 300, 90)
        nav = auto_navigation([card, previous, following])
        assert nav["previous"].right == "next"
        assert nav["next"].left == "previous"
        assert nav["previous"].up == "card"
        assert nav["card"].right == "next"  # nothing is beside it: the nearest one that way

    def test_a_row_is_taken_within_half_the_height_of_the_button(self) -> None:
        source = _button("s", 0, 100, h=100)
        beside = _button("beside", 900, 149, h=100)  # centers 49 apart
        below = _button("below", 300, 151, h=100)  # 51 apart
        assert auto_navigation([source, beside, below])["s"].right == "beside"
        assert auto_navigation([source, below])["s"].right == "below"

    def test_the_rows_leave_no_button_out_of_the_arrows(self) -> None:
        # "a" between the rows: on the rows, left and right would pass it by, and no other arrow
        # leads there from the buttons below it
        buttons = [
            _button("a", 810, 350, 300, 96),
            _button("b", 500, 650, 300, 96),
            _button("c", 1100, 250, 300, 96),
            _button("d", 1100, 800, 300, 96),
            _button("e", 500, 250, 300, 96),
        ]
        nav = auto_navigation(buttons)
        assert nav["c"].left == "a"  # geometry alone, for the whole menu
        for button in buttons:
            assert _all_reached(nav, button.id) == {"a", "b", "c", "d", "e"}

    def test_the_end_of_a_row_leads_to_the_start_of_the_next_one(self) -> None:
        # a chapter page: twelve chapters on three rows, "Back" centered below them
        buttons = [
            _button(str(n + 1), 120 + 440 * (n % 4), 200 + 260 * (n // 4), 400, 225)
            for n in range(12)
        ]
        buttons.append(_link_button("back", 810, 980, 300, 70))
        nav = auto_navigation(buttons)
        order = [str(n + 1) for n in range(12)] + ["back"]
        for button_id, after in zip(order, order[1:] + order[:1], strict=True):
            assert nav[button_id].right == after
            assert nav[after].left == button_id
        # up and down stay in the column
        assert (nav["5"].up, nav["5"].down) == ("1", "9")
        assert (nav["10"].down, nav["back"].up) == ("back", "10")

    def test_the_buttons_of_the_pages_are_still_where_they_were(self) -> None:
        # a second page: six chapters on two rows, "Previous", "Back" and "Next" at the bottom
        buttons = [
            _button(str(n + 7), 160 + 560 * (n % 3), 200 + 260 * (n // 3), 480, 225)
            for n in range(6)
        ]
        buttons += [
            _link_button("previous", 160, 850),
            _link_button("back", 810, 850),
            _link_button("next", 1460, 850),
        ]
        nav = auto_navigation(buttons)
        assert (nav["9"].right, nav["10"].left) == ("10", "9")  # from row to row
        assert nav["7"].left == "previous" and nav["12"].right == "next"
        # the buttons of the bottom row go on to the grid
        assert (nav["previous"].left, nav["next"].right) == ("12", "7")

    def test_a_single_row_of_buttons_does_not_go_round(self) -> None:
        buttons = [_button("play", 100, 500), _button("chapters", 500, 500)]
        buttons.append(_button("bonus", 900, 500))
        nav = auto_navigation(buttons)
        assert nav["play"].left is None and nav["bonus"].right is None
        buttons.append(_link_button("back", 500, 900))  # nor with a link to a menu below
        nav = auto_navigation(buttons)
        assert nav["play"].left is None and nav["bonus"].right is None

    def test_a_button_alone_on_its_row_is_part_of_the_reading_of_a_grid(self) -> None:
        buttons = [_button("all", 810, 100)]
        buttons += [
            _button(f"e{n + 1}", 320 + 500 * (n % 3), 400 + 200 * (n // 3)) for n in range(6)
        ]
        nav = auto_navigation(buttons)
        assert (nav["all"].right, nav["e1"].left) == ("e1", "all")
        assert (nav["e3"].right, nav["e4"].left) == ("e4", "e3")
        assert (nav["e6"].right, nav["all"].left) == ("all", "e6")

    def test_previous_and_next_stay_at_the_ends_of_a_page_of_five_columns(self) -> None:
        # "Previous" and "Next" are almost under the first and last chapters: left of the first
        # one still goes to "Previous", right of the last one to "Next"
        buttons = [
            _button(str(n + 1), 160 + 328 * (n % 5), 320 + 260 * (n // 5), 288, 220)
            for n in range(10)
        ]
        buttons += [_link_button("previous", 160, 830), _link_button("back", 810, 830)]
        buttons.append(_link_button("next", 1460, 830))
        nav = auto_navigation(buttons)
        assert (nav["1"].left, nav["10"].right) == ("previous", "next")
        assert (nav["previous"].left, nav["next"].right) == ("10", "1")
        assert (nav["5"].right, nav["6"].left) == ("6", "5")

    def test_rows_placed_by_hand_are_linked_too(self) -> None:
        # the last button two pixels to the right of the one above it
        buttons = [_button("1", 300, 200, 400, 225), _button("2", 1000, 200, 400, 225)]
        buttons += [_button("3", 300, 600, 400, 225), _button("4", 1002, 600, 400, 225)]
        nav = auto_navigation(buttons)
        assert [nav[b].right for b in ("1", "2", "3", "4")] == ["2", "3", "4", "1"]
        assert [nav[b].left for b in ("1", "2", "3", "4")] == ["4", "1", "2", "3"]

    def test_a_second_row_of_one_button_is_linked(self) -> None:
        # five chapters on four columns: 4 and 5 are linked, and "Back" is read after them
        buttons = [
            _button(str(n + 1), 160 + 400 * (n % 4), 320 + 170 * (n // 4), 360, 150)
            for n in range(5)
        ]
        buttons.append(_link_button("back", 810, 830))
        nav = auto_navigation(buttons)
        assert (nav["4"].right, nav["5"].left) == ("5", "4")
        assert (nav["5"].right, nav["1"].left) == ("back", "back")
        assert (nav["back"].left, nav["back"].right) == ("5", "1")

    @pytest.mark.parametrize("chapters", [4, 7])
    def test_the_way_round_goes_straight_up_from_a_last_button_under_the_first(
        self, chapters: int
    ) -> None:
        # rows of three, one button on the last one: with the neighbor of geometry, Right went
        # round the last buttons and never came back to the first
        buttons = [
            _button(str(n + 1), 160 + 560 * (n % 3), 200 + 260 * (n // 3), 480, 225)
            for n in range(chapters)
        ]
        nav = auto_navigation(buttons)
        order = [str(n + 1) for n in range(chapters)]
        for button_id, after in zip(order, order[1:] + order[:1], strict=True):
            assert (nav[button_id].right, nav[after].left) == (after, button_id)

    def test_back_under_the_last_chapter_does_not_make_a_round_of_the_others(self) -> None:
        # five chapters on three columns, "Back" centered right under the last one: left from
        # "Back" went to chapter 4, and round 4, 3, 2, 1 and "Back" without ever reaching 5
        buttons = [
            _button(str(n + 1), 160 + 560 * (n % 3), 320 + 260 * (n // 3), 480, 225)
            for n in range(5)
        ]
        buttons.append(_link_button("back", 810, 850))
        nav = auto_navigation(buttons)
        order = ["1", "2", "3", "4", "5", "back"]
        for button_id, after in zip(order, order[1:] + order[:1], strict=True):
            assert (nav[button_id].right, nav[after].left) == (after, button_id)

    def test_arrows_never_go_round_a_few_buttons_of_a_grid(self) -> None:
        # seven films filled column after column on three columns, "Previous" under them: linked
        # row after row, right went round two films and "Previous" alone
        buttons = [
            _button(str(n + 1), 100 + 420 * (n // 3), 250 + 220 * (n % 3), 300, 150)
            for n in range(7)
        ]
        buttons.append(_link_button("previous", 100, 950, 200, 70))
        nav = auto_navigation(buttons)
        for direction in (Direction.LEFT, Direction.RIGHT):
            for start in (str(n + 1) for n in range(7)):
                path = [start]
                while (target := nav[path[-1]].get(direction)) is not None and target not in path:
                    path.append(target)
                assert target is None or set(path[path.index(target) :]) >= {
                    str(n + 1) for n in range(7)
                }

    def test_no_arrow_goes_to_a_hidden_button(self) -> None:
        buttons = [_button(str(n + 1), 300 + 460 * (n % 3), 300 + 200 * (n // 3)) for n in range(6)]
        buttons[2].visible = False  # the end of the first row
        nav = auto_navigation(buttons)
        assert (nav["2"].right, nav["4"].left) == ("4", "2")

    def test_a_list_filled_by_columns_gets_no_arrow_straight_up(self) -> None:
        # three buttons on the left, one on the right with "Back" under it
        buttons = [_button(str(n + 1), 400, 300 + 120 * n, 500, 100) for n in range(3)]
        buttons.append(_button("4", 1000, 300, 500, 100))
        buttons.append(_link_button("back", 1000, 420, 500, 100))
        nav = auto_navigation(buttons)
        assert nav["3"].right == "back"  # as before: not back to "1", straight above it
        assert nav["1"].left is None
        assert (nav["4"].right, nav["2"].left) == ("2", "4")

    def test_links_to_menus_under_the_titles_are_not_a_grid(self) -> None:
        # two films, each with a button to its chapters under it: a single row of films
        buttons = [_button("a", 300, 300, 500, 280), _button("b", 1100, 300, 500, 280)]
        buttons += [_link_button("ca", 400, 640), _link_button("cb", 1200, 640)]
        nav = auto_navigation(buttons)
        assert nav["a"].left is None and nav["b"].right is None

    def test_a_button_above_a_grid_is_read_before_it(self) -> None:
        # "Play all" above six episodes: left of the first one goes to it, as before
        buttons = [_button("all", 760, 100, 400, 90)]
        buttons += [
            _button(f"e{n + 1}", 320 + 500 * (n % 3), 300 + 200 * (n // 3)) for n in range(6)
        ]
        nav = auto_navigation(buttons)
        assert (nav["e1"].left, nav["all"].right) == ("all", "e1")
        assert (nav["e6"].right, nav["all"].left) == ("all", "e6")

    def test_a_button_beside_a_row_keeps_its_arrow(self) -> None:
        # a tall button to the right of both rows of a grid: the end of a row leads to it, not to
        # the next row
        buttons = [
            _button("a", 100, 100, 300, 100),
            _button("b", 500, 100, 300, 100),
            _button("c", 100, 260, 300, 100),
            _button("d", 500, 260, 300, 100),
            _button("tall", 900, 120, 300, 220),
        ]
        nav = auto_navigation(buttons)
        assert nav["b"].right == "tall" and nav["d"].right == "tall"

    def test_result_covers_every_button_and_is_deterministic(self) -> None:
        buttons = [_button(str(i), 100 * (i % 3), 150 * (i // 3)) for i in range(7)]
        first = auto_navigation(buttons)
        assert set(first) == {b.id for b in buttons}
        assert first == auto_navigation(buttons)

    def test_never_points_to_itself(self) -> None:
        buttons = [_button(str(i), 120 * i, 90 * i) for i in range(5)]
        for button_id, navigation in auto_navigation(buttons).items():
            assert button_id not in navigation.targets()

    def test_single_button_has_no_neighbours(self) -> None:
        only = _button("only", 10, 10)
        assert auto_navigation([only])["only"].targets() == []

    def test_all_directions_are_assigned_by_enum(self) -> None:
        a, b = _button("a", 0, 0), _button("b", 500, 0)
        nav = auto_navigation([a, b])["a"]
        assert nav.get(Direction.RIGHT) == "b"
        assert nav.get(Direction.LEFT) is None


# --------------------------------------------------------------------------- #
# Project files
# --------------------------------------------------------------------------- #


class TestProjectIO:
    def test_save_then_load_is_lossless(self, sample_project: Project, tmp_path: Path) -> None:
        # The relative paths of a project start from its folder (core/locations.py): once saved,
        # the example's paths therefore designate files next to the project.
        path = tmp_path / f"demo{FILE_EXTENSION}"
        save_project(sample_project, path)
        expected = map_paths(sample_project, lambda p: tmp_path / p)
        assert load_project(path) == expected
        save_project(expected, path)
        assert load_project(path) == expected

    def test_file_is_readable_json_with_envelope(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "demo.bdstyler"
        save_project(sample_project, path)
        text = path.read_text(encoding="utf-8")
        assert text.endswith("\n")
        data = json.loads(text)
        assert data["format"] == "bdstyler-project"
        assert data["schema_version"] == Project.SCHEMA_VERSION
        assert data["app_version"] == bdstyler.__version__
        assert "Démo" in text  # UTF-8 kept, no é escaping

    def test_save_leaves_no_temporary_file_and_creates_folders(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "sous" / "dossier" / "p.bdstyler"
        save_project(sample_project, path)
        assert [p.name for p in path.parent.iterdir()] == ["p.bdstyler"]

    def test_failed_save_keeps_previous_version(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        before = path.read_bytes()
        sample_project.titles[0].source_path = object()  # type: ignore[assignment]  # not serializable
        with pytest.raises(TypeError):
            save_project(sample_project, path)
        assert path.read_bytes() == before
        assert [p.name for p in tmp_path.iterdir()] == ["p.bdstyler"]

    def test_rejects_foreign_json(self, tmp_path: Path) -> None:
        path = tmp_path / "x.bdstyler"
        path.write_text('{"hello": "world"}', encoding="utf-8")
        with pytest.raises(ProjectFormatError, match="pas un projet"):
            load_project(path)

    def test_rejects_invalid_json(self, tmp_path: Path) -> None:
        path = tmp_path / "x.bdstyler"
        path.write_text("{ pas du json", encoding="utf-8")
        with pytest.raises(ProjectFormatError, match="JSON invalide"):
            load_project(path)

    def test_rejects_binary_garbage(self, tmp_path: Path) -> None:
        path = tmp_path / "x.bdstyler"
        path.write_bytes(b"\xff\xfe\x00\x01")
        with pytest.raises(ProjectFormatError):
            load_project(path)

    def test_a_byte_order_mark_is_accepted(self, sample_project: Project, tmp_path: Path) -> None:
        """A project saved again by a text editor that marks its UTF-8 files (Notepad)."""
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        expected = load_project(path)
        path.write_bytes(codecs.BOM_UTF8 + path.read_bytes())
        assert load_project(path) == expected and expected.name == sample_project.name

    @pytest.mark.parametrize("opening", ["[", '{"a":'])
    def test_rejects_brackets_nested_without_end(self, opening: str, tmp_path: Path) -> None:
        path = tmp_path / "x.bdstyler"
        path.write_text(opening * 200_000, encoding="utf-8")
        with pytest.raises(ProjectFormatError, match="JSON invalide"):
            load_project(path)

    def test_rejects_an_integer_of_thousands_of_digits(self, tmp_path: Path) -> None:
        """Python refuses to read it, with an error that is not the one of a bad JSON text."""
        path = tmp_path / "x.bdstyler"
        path.write_text('{"schema_version": ' + "9" * 5000 + "}", encoding="utf-8")
        with pytest.raises(ProjectFormatError, match="JSON invalide"):
            load_project(path)

    def test_the_look_of_the_subtitles_and_the_music_of_a_menu_are_kept(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        sample_project.disc.subtitle_size = SubtitleSize.LARGE
        sample_project.disc.subtitle_color = SubtitleColor.YELLOW
        sample_project.disc.subtitle_outline = SubtitleOutline.THICK
        sample_project.disc.subtitle_margin = SubtitleMargin.LOW
        music = tmp_path / "theme.mp3"
        music.write_bytes(b"mp3")
        sample_project.menus[0].music = MenuMusic(path=music, duration_ms=95_500)
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        saved = json.loads(path.read_text(encoding="utf-8"))["project"]
        assert (saved["disc"]["subtitle_size"], saved["disc"]["subtitle_color"]) == (
            "large",
            "yellow",
        )
        assert (saved["disc"]["subtitle_outline"], saved["disc"]["subtitle_margin"]) == (
            "thick",
            "low",
        )
        assert saved["menus"][0]["music"] == {
            "path": "theme.mp3",
            "duration_ms": 95_500,
            "fade_in_ms": 0,
            "fade_out_ms": 0,
        }
        assert saved["menus"][1]["music"] is None
        loaded = load_project(path)
        assert loaded.disc.subtitle_size is SubtitleSize.LARGE
        assert loaded.disc.subtitle_color is SubtitleColor.YELLOW
        assert loaded.disc.subtitle_outline is SubtitleOutline.THICK
        assert loaded.disc.subtitle_margin is SubtitleMargin.LOW
        assert loaded.menus[0].music == MenuMusic(path=music, duration_ms=95_500)

    def test_a_project_of_an_earlier_version_gets_the_usual_look_and_silent_menus(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        data = json.loads(path.read_text(encoding="utf-8"))
        for key in ("subtitle_size", "subtitle_color", "subtitle_outline", "subtitle_margin"):
            del data["project"]["disc"][key]
        for menu in data["project"]["menus"]:
            del menu["music"]
        path.write_text(json.dumps(data), encoding="utf-8")
        loaded = load_project(path)
        assert loaded.disc.subtitle_size is SubtitleSize.NORMAL
        assert loaded.disc.subtitle_color is SubtitleColor.WHITE
        assert loaded.disc.subtitle_outline is SubtitleOutline.NORMAL
        assert loaded.disc.subtitle_margin is SubtitleMargin.NORMAL
        assert [menu.music for menu in loaded.menus] == [None, None]

    def test_the_music_of_a_menu_follows_a_project_moved_with_its_files(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        before, after = tmp_path / "avant", tmp_path / "après"
        (before / "sons").mkdir(parents=True)
        (before / "sons" / "theme.mp3").write_bytes(b"mp3")
        sample_project.menus[0].music = MenuMusic(path=before / "sons" / "theme.mp3")
        save_project(sample_project, before / "p.bdstyler")
        before.rename(after)
        music = load_project(after / "p.bdstyler").menus[0].music
        assert music is not None and music.path == after / "sons" / "theme.mp3"

    def test_the_disc_choices_are_kept(self, sample_project: Project, tmp_path: Path) -> None:
        sample_project.disc.disc_type = DiscType.BD50
        sample_project.disc.video_quality = VideoQuality.FIT
        path = tmp_path / "p.bdstyler"
        save_project(sample_project, path)
        disc = json.loads(path.read_text(encoding="utf-8"))["project"]["disc"]
        assert (disc["disc_type"], disc["video_quality"]) == ("bd50", "fit")
        loaded = load_project(path).disc
        assert (loaded.disc_type, loaded.video_quality) == (DiscType.BD50, VideoQuality.FIT)

    def test_a_new_project_is_a_bd25_in_standard_quality(self) -> None:
        disc = Project.new().disc
        assert (disc.disc_type, disc.video_quality) == (DiscType.BD25, VideoQuality.STANDARD)

    @pytest.mark.parametrize(
        "disc",
        [
            {"volume_label": "VIEUX"},
            # names that meant nothing to schema 2: what it did is what counts
            {"volume_label": "VIEUX", "disc_type": "bd50", "video_quality": "fit"},
        ],
    )
    def test_a_schema_2_project_keeps_the_encoding_it_was_made_with(
        self, sample_project: Project, tmp_path: Path, disc: dict[str, str]
    ) -> None:
        data = project_to_dict(sample_project)
        data["schema_version"] = 2
        data["project"]["disc"] = disc
        path = tmp_path / "ancien.bdstyler"
        path.write_text(json.dumps(data), encoding="utf-8")
        loaded = load_project(path).disc
        assert loaded.volume_label == "VIEUX"
        assert (loaded.disc_type, loaded.video_quality) == (DiscType.BD25, VideoQuality.STANDARD)

    def test_a_schema_2_project_without_disc_settings_opens(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        data = project_to_dict(sample_project)
        data["schema_version"] = 2
        del data["project"]["disc"]
        path = tmp_path / "ancien.bdstyler"
        path.write_text(json.dumps(data), encoding="utf-8")
        loaded = load_project(path).disc
        assert (loaded.disc_type, loaded.video_quality) == (DiscType.BD25, VideoQuality.STANDARD)

    def test_an_unknown_video_quality_is_reported(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["disc"]["video_quality"] = "turbo"
        path = tmp_path / "x.bdstyler"
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(ProjectFormatError, match=r"disc\.video_quality"):
            load_project(path)

    def test_rejects_newer_schema(self, sample_project: Project, tmp_path: Path) -> None:
        data = project_to_dict(sample_project)
        data["schema_version"] = Project.SCHEMA_VERSION + 1
        path = tmp_path / "x.bdstyler"
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(ProjectFormatError, match="plus récente"):
            load_project(path)

    def test_invalid_content_reports_the_field(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        data = project_to_dict(sample_project)
        data["project"]["menus"][0]["elements"][1]["rect"]["width"] = "large"
        path = tmp_path / "x.bdstyler"
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(ProjectFormatError, match=r"menus\[0\]\.elements\[1\]\.rect\.width"):
            load_project(path)

    def test_a_number_out_of_all_proportion_is_an_invalid_project(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        # Found by feeding damaged files to the editor: a font of 2**63 pixels was accepted,
        # then killed the window when Qt was given it; zero channels stopped the compilation.
        path = tmp_path / "x.bdstyler"
        data = project_to_dict(sample_project)
        data["project"]["menus"][0]["elements"][1]["font"]["size"] = 2**63
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(ProjectFormatError, match=r"elements\[1\]\.font\.size.*démesuré"):
            load_project(path)
        data["project"]["menus"][0]["elements"][1]["font"]["size"] = 50_000
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(ProjectFormatError, match=r"FontStyle\.size.*hors limites"):
            load_project(path)

    def test_an_audio_stream_without_channels_is_an_invalid_project(
        self, sample_project: Project, tmp_path: Path
    ) -> None:
        sample_project.titles[0].media = MediaInfo(
            path=Path("films/demo.mkv"),
            duration_ms=60_000,
            audio=[AudioStreamInfo(index=1, codec="ac3")],
        )
        data = project_to_dict(sample_project)
        data["project"]["titles"][0]["media"]["audio"][0]["channels"] = 0
        path = tmp_path / "x.bdstyler"
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(ProjectFormatError, match=r"titles\[0\]\.media\.audio\[0\]"):
            load_project(path)

    def test_missing_file_raises_oserror(self, tmp_path: Path) -> None:
        with pytest.raises(OSError):
            load_project(tmp_path / "absent.bdstyler")
