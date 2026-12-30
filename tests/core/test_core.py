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
    AudioStreamInfo,
    Button,
    Chapter,
    Direction,
    DiscType,
    MediaInfo,
    MenuMusic,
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
        # "chapters" between two rows of two buttons: on the rows, left and right would pass it
        # by, and no other arrow leads there
        buttons = [
            _button("a", 160, 350, 300, 96),
            _button("b", 1460, 350, 300, 96),
            _button("all", 160, 800, 300, 96),
            _button("bonus", 1460, 800, 300, 96),
            _button("chapters", 810, 650, 300, 96),
        ]
        nav = auto_navigation(buttons)
        assert nav["all"].right == "chapters"  # geometry alone, for the whole menu
        for button in buttons:
            seen, todo = {button.id}, [button.id]
            while todo:
                new = [target for target in nav[todo.pop()].targets() if target not in seen]
                seen.update(new)
                todo.extend(new)
            assert seen == {"a", "b", "all", "bonus", "chapters"}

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
