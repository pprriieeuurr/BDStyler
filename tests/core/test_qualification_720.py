"""Qualification disc at 1280x720, 50 pictures a second (``--video-format 720``): the project, the
plan, the checklist L of ``docs/QUALIFICATION.md`` and the pure parts of the tool's 720p module.

The disc is the usual one converted: the same titles, tracks, buttons and subtitles, its menus
laid out for 1280 x 720 as the editor lays them out, its rate 50. What a player makes of it is
only said as a sentence ("not tried on a player yet"): nothing of it was tried. The measures that
need ffmpeg are in ``tests/integration/test_qualification_720.py``.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import struct
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bdstyler.bdmv.disc_format import VIDEO_FORMAT_EXPERIMENTAL
from bdstyler.bdmv.plan import DestinationKind, DiscPlan, compile_project
from bdstyler.bdmv.popup_clip import PopupClip, clip_information
from bdstyler.core import qualification as q
from bdstyler.core.project_io import project_to_dict
from bdstyler.core.video_format import apply_video_format, rates_of
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_50,
    FieldOrder,
    MenuMusic,
    MenuResolution,
    Project,
    ScanType,
    VideoFormat,
)

from .qualification_support import (
    analysis,
    key_paths,
    load_tool,
    make_sources,
    media,
    normalized,
)

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
TOOLS = ROOT / "tools"
FRAME = (1280, 720)


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_720.py``, loaded by its path; nothing stays in ``sys.modules``."""
    yield from load_tool(monkeypatch, "qualification_720.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return replace(make_sources(tmp_path), cadence=None)


# --------------------------------------------------------------------------- #
# The project of the disc
# --------------------------------------------------------------------------- #
def at_720(sources: q.QualificationSources, **options: Any) -> Project:
    """Project of the disc that the tool makes with ``--video-format 720``: its media are
    1280 x 720 at 50 pictures a second.
    """
    return q.build_project(
        sources,
        **media(sources, FPS_50, size=FRAME),
        video_format=VideoFormat.HD_720,
        **options,
    )


def at_1080(sources: q.QualificationSources, **options: Any) -> Project:
    return q.build_project(sources, **media(sources, FPS_23_976), **options)


def jumps(buttons: Any) -> list[tuple[Any, int] | None]:
    return [(b.jump.kind, b.jump.number) if b.jump else None for b in buttons]


def labels(plan: DiscPlan) -> dict[str, list[str]]:
    return {menu.name: [button.label for button in menu.buttons] for menu in plan.menus}


class TestDisc:
    def test_it_is_a_720p_disc_at_50_pictures_a_second(
        self, sources: q.QualificationSources
    ) -> None:
        project = at_720(sources)
        plan = compile_project(project)
        assert project.disc.video_format is VideoFormat.HD_720
        assert project.disc.frame_rate == q.HD_720_RATE == FPS_50
        assert (plan.video_format, plan.frame_rate) == (VideoFormat.HD_720, FPS_50)

    def test_every_menu_is_1280_by_720_in_the_project_and_in_the_plan(
        self, sources: q.QualificationSources
    ) -> None:
        project = at_720(sources)
        plan = compile_project(project)
        assert len(project.menus) == len(plan.menus) == 3
        assert {menu.resolution for menu in project.menus} == {MenuResolution.HD_720}
        assert {menu.size for menu in project.menus} == {FRAME}
        assert {(menu.width, menu.height) for menu in plan.menus} == {FRAME}

    def test_every_button_is_inside_the_frame(self, sources: q.QualificationSources) -> None:
        plan = compile_project(at_720(sources))
        for menu in plan.menus:
            for button in menu.buttons:
                rect = button.rect
                assert rect.x >= 0 and rect.y >= 0, (menu.name, button.label)
                assert rect.x + rect.width <= FRAME[0], (menu.name, button.label)
                assert rect.y + rect.height <= FRAME[1], (menu.name, button.label)

    def test_the_menus_are_those_of_the_1080_disc_converted_as_the_editor_converts_them(
        self, sources: q.QualificationSources
    ) -> None:
        # nothing else of the project moves: the same analyses, the project of the 1080 disc
        # converted by ``apply_video_format`` then put at 50 pictures a second
        infos = media(sources, FPS_23_976)
        converted = q.build_project(sources, **infos)
        apply_video_format(converted, VideoFormat.HD_720)
        converted.disc.frame_rate = FPS_50
        made = q.build_project(sources, **infos, video_format=VideoFormat.HD_720)
        assert normalized(made) == normalized(converted)

    def test_the_menus_were_really_converted_not_just_declared(
        self, sources: q.QualificationSources
    ) -> None:
        big = compile_project(at_1080(sources))
        small = compile_project(at_720(sources))
        for before, after in zip(big.menus, small.menus, strict=True):
            assert (before.width, before.height) == (1920, 1080)
            assert [b.label for b in before.buttons] == [b.label for b in after.buttons]
            for one, two in zip(before.buttons, after.buttons, strict=True):
                assert two.rect.width < one.rect.width and two.rect.height < one.rect.height

    def test_the_star_and_the_word_of_test_a4_keep_their_effects_in_proportion(
        self, sources: q.QualificationSources
    ) -> None:
        """The lengths of the effects follow the menu, as its boxes do: the outline of the word,
        the offsets and the blur of the shadow of the star by 2/3 to the nearest pixel; the angle
        of the star and of its gradient and every color stay; both stay inside the menu.
        """

        def effects(project: Project) -> dict[str, Any]:
            return {e.name: e for e in project.menus[0].elements if e.name in ("étoile", "effets")}

        big, small = effects(at_1080(sources)), effects(at_720(sources))
        star, word = small["étoile"], small["effets"]
        assert (star.shadow_dx, star.shadow_dy, star.shadow_blur) == (5, 5, 7)  # 8, 8 and 10
        assert word.outline_width == 3  # 4
        assert (star.rotation, star.gradient_angle) == (big["étoile"].rotation, 90)
        assert (star.fill, star.gradient_color, star.shadow_color) == (
            big["étoile"].fill,
            big["étoile"].gradient_color,
            big["étoile"].shadow_color,
        )
        assert word.outline_color == big["effets"].outline_color
        for element in (star, word):
            box = element.rect
            assert box.x >= 0 and box.y >= 0 and box.x + box.width <= FRAME[0]
            assert box.y + box.height <= FRAME[1]

    def test_the_titles_tracks_chapters_and_buttons_are_those_of_the_1080_disc(
        self, sources: q.QualificationSources
    ) -> None:
        big, small = compile_project(at_1080(sources)), compile_project(at_720(sources))
        assert [t.name for t in small.titles] == [q.FILM_NAME, q.BONUS_NAME]
        assert [t.name for t in small.titles] == [t.name for t in big.titles]
        assert labels(small) == labels(big)
        for before, after in zip(big.titles, small.titles, strict=True):
            assert len(before.chapters) == len(after.chapters)
            assert len(before.audio) == len(after.audio)
            assert len(before.subtitles) == len(after.subtitles)
        for before, after in zip(big.menus, small.menus, strict=True):
            jumps = [(b.jump.kind, b.jump.number) if b.jump else None for b in before.buttons]
            assert jumps == [
                (b.jump.kind, b.jump.number) if b.jump else None for b in after.buttons
            ]
        assert any(
            button.jump is not None and button.jump.kind is DestinationKind.TITLE
            for menu in small.menus
            for button in menu.buttons
        )

    def test_the_media_at_50_are_not_converted_by_the_plan(
        self, sources: q.QualificationSources
    ) -> None:
        plan = compile_project(at_720(sources))
        assert [title.frame_pick for title in plan.titles] == [1, 1]
        assert [title.copy_video for title in plan.titles] == [False, False]
        assert not [w for w in plan.warnings if w.code.startswith("title.frame_rate")]
        assert not [w for w in plan.warnings if w.code.startswith("title.fields")]

    def test_the_plan_says_that_it_is_experimental_and_not_tried_on_a_player(
        self, sources: q.QualificationSources
    ) -> None:
        plan = compile_project(at_720(sources))
        (note,) = [w for w in plan.warnings if w.code == VIDEO_FORMAT_EXPERIMENTAL]
        assert "expérimental" in note.message
        assert "essayé en partie sur une seule platine" in note.message
        assert VIDEO_FORMAT_EXPERIMENTAL not in {
            w.code for w in compile_project(at_1080(sources)).warnings
        }

    def test_the_media_at_the_rate_of_a_1080_disc_would_be_converted(
        self, sources: q.QualificationSources
    ) -> None:
        # what the plan does when the tool makes the media at the wrong rate: it says it
        project = q.build_project(
            sources, **media(sources, FPS_23_976, size=FRAME), video_format=VideoFormat.HD_720
        )
        plan = compile_project(project)
        assert project.disc.frame_rate == FPS_50
        assert any(w.code.startswith("title.frame_rate") for w in plan.warnings)


class TestOtherDiscsStayWhatTheyWere:
    def test_the_default_is_the_1080_disc_at_23_976(self, sources: q.QualificationSources) -> None:
        project = at_1080(sources)
        assert project.disc.video_format is VideoFormat.HD_1080
        assert project.disc.frame_rate == FPS_23_976
        assert {menu.size for menu in project.menus} == {(1920, 1080)}
        assert q.build_project.__kwdefaults__["video_format"] is VideoFormat.HD_1080

    def test_the_option_left_out_changes_nothing_in_any_variant(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        song = tmp_path / "musique.flac"
        song.write_bytes(b"fLaC")
        music = MenuMusic(path=song, duration_ms=q.FULL.music_seconds * 1000)
        made = replace(sources, interlaced=tmp_path / "entrelace.mkv")
        info = analysis(tmp_path / "entrelace.mkv", 185, FPS_25)
        assert info.video is not None
        info.video.scan_type, info.video.field_order = ScanType.INTERLACED, FieldOrder.TFF
        variants: list[dict[str, Any]] = [
            {},
            {"copy_bonus": True},
            {"music": music},
            {"stamp": "fabriqué le 03/12/2026 à 15:42"},
            {"interlaced_info": info},
            {"interlaced_info": info, "native_fields": True},
        ]
        for options in variants:
            used = made if "interlaced_info" in options else sources
            infos = media(used, FPS_25 if options.get("native_fields") else FPS_23_976)
            if options.get("copy_bonus"):  # a copy needs a stream that a Blu-ray holds
                assert infos["bonus_info"].video is not None
                infos["bonus_info"].video.profile = "High"
                infos["bonus_info"].video.level = "4.1"
            explicit = q.build_project(used, **infos, **options, video_format=VideoFormat.HD_1080)
            default = q.build_project(used, **infos, **options)
            assert normalized(explicit) == normalized(default), options
            assert explicit.disc.video_format is VideoFormat.HD_1080
            assert {menu.size for menu in explicit.menus} == {(1920, 1080)}

    def test_the_project_keeps_its_schema_and_its_shape(
        self, sources: q.QualificationSources
    ) -> None:
        asked, plain = project_to_dict(at_720(sources)), project_to_dict(at_1080(sources))
        assert asked["schema_version"] == plain["schema_version"] == Project.SCHEMA_VERSION
        assert key_paths(asked["project"]) == key_paths(plain["project"])
        assert asked["project"]["disc"]["video_format"] == "720"
        assert plain["project"]["disc"]["video_format"] == "1080"


class TestRefusals:
    @pytest.mark.parametrize("option", ["music", "interlaced", "copy", "cadence", "fields"])
    def test_what_it_does_not_go_with(self, tmp_path: Path, option: str) -> None:
        made, options = replace(make_sources(tmp_path), cadence=None), {}
        infos = media(made, FPS_50, size=FRAME)
        if option == "music":
            song = tmp_path / "musique.flac"
            song.write_bytes(b"fLaC")
            options["music"] = MenuMusic(path=song, duration_ms=1000)
        elif option in ("interlaced", "fields"):
            made = replace(made, interlaced=tmp_path / "entrelace.mkv", cadence=None)
            options["native_fields"] = option == "fields"
        elif option == "copy":
            options["copy_bonus"] = True
        else:  # a source at twice the rate of the disc, as ``--cadence`` makes
            made = make_sources(tmp_path)
            infos = media(made, FPS_25, FPS_50, FRAME)
            options["cadence_rate"] = FPS_25
        with pytest.raises(ValueError, match="a 720p disc does not go with music"):
            q.build_project(made, **infos, video_format=VideoFormat.HD_720, **options)

    def test_the_other_refusals_keep_their_own_words(self, sources: q.QualificationSources) -> None:
        with pytest.raises(ValueError, match="native_fields needs an interlaced source"):
            q.build_project(
                sources,
                **media(sources, FPS_25),
                native_fields=True,
                video_format=VideoFormat.HD_720,
            )


class TestSpec:
    def test_the_rate_of_the_720p_disc_is_one_of_the_rates_of_that_format(self) -> None:
        assert q.HD_720_RATE in rates_of(VideoFormat.HD_720)
        assert q.HD_720_RATE == FPS_50 and "HD_720_RATE" in q.__all__


# --------------------------------------------------------------------------- #
# The checklist L
# --------------------------------------------------------------------------- #
def block() -> str:
    text = GRID.read_text(encoding="utf-8")
    return text[text.index("<!-- 720p -->") : text.index("<!-- /720p -->")]


class TestGrid:
    def test_the_checklist_follows_the_others_between_its_markers(self) -> None:
        text = GRID.read_text(encoding="utf-8")
        start, end = text.index("<!-- 720p -->"), text.index("<!-- /720p -->")
        assert text.index("<!-- /cadence -->") < start < end < text.index("## 4. After the trials")
        assert text.count("<!-- 720p -->") == text.count("<!-- /720p -->") == 1
        assert "### L. " in text[start:end]

    def test_the_eight_rows_say_that_nothing_is_tried_on_a_player_yet(self) -> None:
        rows = [line for line in block().splitlines() if re.match(r"\| L\d \|", line)]
        assert [row.split("|")[1].strip() for row in rows] == [f"L{k}" for k in range(1, 9)]
        for row in rows:
            assert row.count("|") == 7, row  # six cells, like the other tables
            assert row.split("|")[4].strip().endswith("Not tried on a player yet"), row
        assert "not tried on a player yet" in block()

    def test_the_checklist_says_what_the_disc_is(self) -> None:
        text = " ".join(block().split())
        for wanted in (
            "1280×720 at 50 pictures a second", "video format 5", "rate code 6",
            "a white bar crosses a black lane", "9.6 px", "440 Hz", "experimental",
        ):  # fmt: skip
            assert wanted in text, wanted

    def test_the_introduction_says_how_to_make_the_disc_and_how_not_to(self) -> None:
        intro = " ".join(GRID.read_text(encoding="utf-8").split("<!-- grille -->")[0].split())
        for wanted in (
            "`--video-format 720`", "not tried on a player yet", "50 pictures a second",
            "without `--draft`", "does not go with `--copy`",
        ):  # fmt: skip
            assert wanted in intro, wanted
        after = intro.split("`--video-format 720` does not go with")[1][:250]
        for other in ("`--music`", "`--interlaced`", "`--fields`", "`--cadence`"):
            assert other in after, other

    def test_the_grid_names_every_button_of_the_disc(self, sources: q.QualificationSources) -> None:
        text = GRID.read_text(encoding="utf-8")
        plan = compile_project(at_720(sources))
        names = [b.label for menu in plan.menus for b in menu.buttons]
        assert [x for x in names if x not in text and "Chapitre " not in x] == []

    def test_the_architecture_names_the_files_of_the_720p_disc(self) -> None:
        text = " ".join((ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8").split())
        for wanted in ("tools/qualification_720.py", "tools/qualification_support.py"):
            assert wanted in text, wanted


# --------------------------------------------------------------------------- #
# The pure parts of the tool
# --------------------------------------------------------------------------- #
class TestConstants:
    def test_the_frame_and_the_rate_are_those_of_the_720p_disc(self, tool: ModuleType) -> None:
        assert tool.SIZE == FRAME == VideoFormat.HD_720.size
        assert tool.RATE == "50" and int(tool.RATE) == q.HD_720_RATE.numerator
        assert (tool.FORMAT_CODE, tool.RATE_CODE) == (5, 6)  # the BD-ROM tables: 720p, 50 Hz

    def test_the_lane_holds_the_row_that_is_read_and_the_bar_is_in_it(
        self, tool: ModuleType
    ) -> None:
        top, height, row = tool.LANE_TOP, tool.LANE_HEIGHT, tool.LANE_ROW
        assert top < row < top + height <= FRAME[1]
        assert tool.BAR_TOP <= row < tool.BAR_TOP + tool.BAR_HEIGHT
        assert FRAME[1] >= tool.BAR_TOP + tool.BAR_HEIGHT

    def test_the_bar_goes_across_the_picture_and_starts_again_in_the_time_read(
        self, tool: ModuleType
    ) -> None:
        crossing = (FRAME[0] - tool.BAR_WIDTH) / tool.SPEED  # seconds, left to right
        assert crossing < tool.PICTURES_READ / int(tool.RATE) - 0.5  # the wrap is seen
        assert pytest.approx(9.6) == tool.STEP
        assert tool.MOVED < tool.STEP - tool.TOLERANCE and tool.STEP + tool.TOLERANCE < tool.WRAP

    def test_what_the_sps_must_say(self, tool: ModuleType) -> None:
        assert (tool.PROFILE, tool.LEVEL) == ("High", 41)

    def test_the_markers_of_the_sheet_are_those_of_the_grid(self, tool: ModuleType) -> None:
        assert (tool.START, tool.END) == ("<!-- 720p -->", "<!-- /720p -->")
        text = GRID.read_text(encoding="utf-8")
        assert text.count(tool.START) == text.count(tool.END) == 1

    def test_the_banner_of_the_sheet(self, tool: ModuleType) -> None:
        text = " ".join(tool.banner())
        assert "`--video-format 720`" in text
        assert "experimental, not tried on a player yet" in text
        assert "1280×720 at 50 pictures a second" in text and "checklist L" in text

    def test_the_tools_are_short_enough_to_read(self, tool: ModuleType) -> None:
        assert len((TOOLS / "qualification_720.py").read_text(encoding="utf-8").splitlines()) < 400
        # the main script grew by a few lines for each variant: their parts are in their modules
        # (30 lines for the 720p disc, 40 for the sound that is kept, 30 for the loudness, 30 for
        # the picture subtitle tracks, which hold the five PG tracks of the movie to its checks,
        # 30 for the subtitle files, which hold its seven to them, and 30 for the pictures of the
        # buttons, which hold the main menu to its checks and its judge (20 lines were needed),
        # and 30 for the frames in the buttons, which hold two menus to theirs: the band of the
        # movie, the frames cut before the compilation and the checks (25 lines were needed),
        # and 30 for the chapter menus, which hold the pages to a judge of their own (16 lines
        # were needed: the options, the call that makes the pages and the sheet), and 30 for the
        # pop-up menu of the movie: the option, its checks and its section of the sheet;
        # the copy of the bonus in each format and its judges are in ``qualification_copy.py``,
        # and the check of the copied bonus that the script had left it: it did not grow)
        main = len((TOOLS / "make_qualification_disc.py").read_text(encoding="utf-8").splitlines())
        assert main <= 1123 + 30 + 40 + 30 + 30 + 30 + 30 + 30 + 30 + 30


class TestOptions:
    def parser(self, tool: ModuleType) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(exit_on_error=False)
        for name in ("copy", "music", "interlaced", "fields"):
            parser.add_argument(f"--{name}", action="store_true")
        parser.add_argument("--cadence", default=None)
        tool.add_arguments(parser)
        return parser

    def test_the_default_is_1080(self, tool: ModuleType) -> None:
        args = self.parser(tool).parse_args([])
        assert args.video_format == "1080" and tool.selected(args) is False

    def test_720_is_selected(self, tool: ModuleType) -> None:
        args = self.parser(tool).parse_args(["--video-format", "720"])
        assert tool.selected(args) is True
        assert self.parser(tool).parse_args(["--video-format", "1080"]).video_format == "1080"

    @pytest.mark.parametrize("wrong", ["480", "1080p", "720p", "4k", "", "0"])
    def test_any_other_format_is_refused(self, tool: ModuleType, wrong: str) -> None:
        with pytest.raises(argparse.ArgumentError):
            self.parser(tool).parse_args(["--video-format", wrong])

    def test_nothing_is_refused_without_the_option(self, tool: ModuleType) -> None:
        parser = self.parser(tool)
        assert tool.refusal(parser.parse_args([])) is None
        everything = parser.parse_args(
            ["--copy", "--music", "--interlaced", "--fields", "--cadence", "25"]
        )
        assert tool.refusal(everything) is None  # the others have their own rules

    def test_the_option_alone_is_not_refused(self, tool: ModuleType) -> None:
        assert tool.refusal(self.parser(tool).parse_args(["--video-format", "720"])) is None
        assert (
            tool.refusal(self.parser(tool).parse_args(["--video-format", "1080", "--copy"])) is None
        )

    @pytest.mark.parametrize("other", ["copy", "music", "interlaced", "fields"])
    def test_each_flag_it_does_not_go_with_is_named(self, tool: ModuleType, other: str) -> None:
        args = self.parser(tool).parse_args(["--video-format", "720", f"--{other}"])
        why = tool.refusal(args)
        assert why is not None and why.startswith(
            f"--video-format 720 does not go with --{other}: "
        )
        assert "50 pictures a second" in why

    def test_the_cadence_is_named_too(self, tool: ModuleType) -> None:
        args = self.parser(tool).parse_args(["--video-format", "720", "--cadence", "25"])
        assert "does not go with --cadence:" in (tool.refusal(args) or "")

    def test_the_first_option_found_is_the_one_named(self, tool: ModuleType) -> None:
        args = self.parser(tool).parse_args(
            ["--video-format", "720", "--fields", "--cadence", "25", "--copy"]
        )
        assert "with --copy:" in (tool.refusal(args) or "")


class TestThePicture:
    """The test picture of the movie and of the bonus, at the size of the disc."""

    def graph(self, tool: ModuleType, folder: Path, *size: Any) -> str:
        support = importlib.import_module("qualification_support")  # loaded by the tool
        heading, chapters = "TITRE 1 · FILM D'ESSAI", (0, 10, 20, 30)
        return str(support.picture(folder, "testsrc2", 40, heading, chapters, "film", *size))

    def test_a_1080_picture_is_what_it_always_was(self, tool: ModuleType, tmp_path: Path) -> None:
        graph = self.graph(tool, tmp_path)
        assert graph.startswith("testsrc2=size=1920x1080:rate=24000/1001:duration=40,drawtext=")
        assert graph.count("fontsize=52:") == 2 and graph.count("fontsize=96:") == 4
        assert ":x=60:y=50," in graph and ":x=w-text_w-60:y=50," in graph
        assert graph.count(":y=(h-text_h)/2-80:") == 4

    def test_a_720_picture_has_the_frame_the_rate_and_the_letters_scaled_by_two_thirds(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        graph = self.graph(tool, tmp_path, tool.RATE, tool.SIZE)
        assert graph.startswith("testsrc2=size=1280x720:rate=50:duration=40,drawtext=")
        assert graph.count("fontsize=35:") == 2 and graph.count("fontsize=64:") == 4
        assert ":x=40:y=33," in graph and ":x=w-text_w-40:y=33," in graph
        assert graph.count(":y=(h-text_h)/2-53:") == 4
        assert "1920" not in graph and "1080" not in graph

    def test_the_texts_are_the_same_at_both_sizes(self, tool: ModuleType, tmp_path: Path) -> None:
        big, small = tmp_path / "big", tmp_path / "small"
        big.mkdir()
        small.mkdir()
        self.graph(tool, big)
        self.graph(tool, small, tool.RATE, tool.SIZE)
        names = sorted(path.name for path in big.iterdir())
        assert names == sorted(path.name for path in small.iterdir())
        for name in names:
            assert (big / name).read_text(encoding="utf-8") == (small / name).read_text(
                encoding="utf-8"
            )


class TestMovingBar:
    def test_the_graph_draws_a_lane_and_a_bar_at_50_pictures_a_second(
        self, tool: ModuleType
    ) -> None:
        graph = tool.moving("testsrc2=size=1280x720:rate=50", 7)
        assert graph.startswith("testsrc2=size=1280x720:rate=50,drawbox=")
        assert f"y={tool.LANE_TOP}:w=iw:h={tool.LANE_HEIGHT}" in graph
        assert f"size={tool.BAR_WIDTH}x{tool.BAR_HEIGHT}:rate=50:duration=7" in graph
        assert "mod(t*480,1172)" in graph and f"y={tool.BAR_TOP}" in graph
        assert graph.count("overlay") == 1

    def test_the_lane_is_wide_enough_for_the_bar_to_stay_in_it(self, tool: ModuleType) -> None:
        graph = tool.moving("x", 1)
        assert f"mod(t*{tool.SPEED},{FRAME[0] - tool.BAR_WIDTH})" in graph


class TestMotion:
    """What the judge makes of the positions of the bar, picture after picture (no ffmpeg)."""

    def steady(self, count: int, step: float = 9.6, start: float = 100.0) -> list[float | None]:
        return [start + i * step for i in range(count)]

    def test_a_bar_that_moves_at_every_picture_is_steady(self, tool: ModuleType) -> None:
        seen = tool.pan(self.steady(30))
        assert (len(seen.steps), seen.still, seen.back, seen.wraps) == (29, 0, 0, 0)
        assert seen.steady and seen.size == pytest.approx(9.6)
        assert str(seen) == "29 steps forward (of 9.6 px), 0 still, 0 back"

    def test_a_bar_that_starts_again_is_a_wrap_not_a_step_back(self, tool: ModuleType) -> None:
        positions = [*self.steady(10, 9.6, 1060.0), 8.0, 17.6, 27.2]  # 1147 -> 8
        seen = tool.pan(positions)
        assert (seen.wraps, seen.back, seen.still) == (1, 0, 0)
        assert seen.steady
        assert str(seen).startswith("12 steps forward")  # the wrap counts as one

    def test_a_25_pictures_a_second_movie_shown_twice_is_still_every_other_picture(
        self, tool: ModuleType
    ) -> None:
        positions: list[float | None] = []
        for i in range(15):
            positions += [100.0 + i * 19.2] * 2
        seen = tool.pan(positions)
        assert (len(seen.steps), seen.still, seen.back) == (14, 15, 0)
        assert not seen.steady
        assert seen.size == pytest.approx(19.2)

    def test_a_bar_that_stops_is_not_steady(self, tool: ModuleType) -> None:
        seen = tool.pan([100.0] * 10)
        assert (len(seen.steps), seen.still, seen.back) == (0, 9, 0)
        assert not seen.steady and seen.size == 0.0

    def test_one_picture_shown_twice_in_a_steady_pan_is_found(self, tool: ModuleType) -> None:
        positions = self.steady(20)
        positions.insert(10, positions[9])
        seen = tool.pan(positions)
        assert seen.still == 1 and not seen.steady

    def test_a_bar_that_goes_back_is_found(self, tool: ModuleType) -> None:
        positions = [100.0, 109.6, 119.2, 109.6, 119.2, 128.8, 138.4]
        seen = tool.pan(positions)
        assert seen.back == 1 and not seen.steady

    def test_a_step_off_by_more_than_the_tolerance_is_not_steady(self, tool: ModuleType) -> None:
        positions = [*self.steady(10), 100.0 + 9 * 9.6 + 9.6 + tool.TOLERANCE + 1]
        assert not tool.pan(positions).steady
        near = [*self.steady(10), 100.0 + 9 * 9.6 + 9.6 + tool.TOLERANCE - 1]
        assert tool.pan(near).steady

    def test_the_jitter_of_two_pixels_is_not_a_move(self, tool: ModuleType) -> None:
        seen = tool.pan([100.0, 102.0, 100.0, 101.0, 100.0, 102.0])
        assert (len(seen.steps), seen.still, seen.back) == (0, 5, 0)

    def test_a_picture_without_a_bar_or_too_few_pictures_tell_nothing(
        self, tool: ModuleType
    ) -> None:
        positions = self.steady(10)
        positions[4] = None
        assert tool.pan(positions) is None
        assert tool.pan(self.steady(3)) is None
        assert tool.pan([]) is None

    def test_a_pan_without_a_step_has_no_size(self, tool: ModuleType) -> None:
        assert tool.Pan(steps=(), still=0, back=0, wraps=0).size == 0.0
        assert not tool.Pan(steps=(), still=0, back=0, wraps=0).steady


class TestSizes:
    @staticmethod
    def segment(kind: int, body: bytes) -> bytes:
        return b"PG" + struct.pack(">IIBH", 0, 0, kind, len(body)) + body

    def composition(self, width: int, height: int) -> bytes:
        return self.segment(0x16, struct.pack(">HH", width, height) + b"\x10\x00\x00")

    def test_the_size_of_each_composition_is_read(self, tool: ModuleType) -> None:
        data = (
            self.composition(1280, 720)
            + self.segment(0x14, b"\x00" * 7)  # a palette: not a composition
            + self.segment(0x15, b"\x00" * 30)  # an object
            + self.segment(0x80, b"")  # the end of a display
            + self.composition(1280, 720)
        )
        assert tool.composition_sizes(data) == [FRAME, FRAME]

    def test_a_composition_of_another_size_is_found(self, tool: ModuleType) -> None:
        data = self.composition(1280, 720) + self.composition(1920, 1080)
        assert set(tool.composition_sizes(data)) == {FRAME, (1920, 1080)}

    def test_a_stream_that_is_not_pgs_gives_nothing(self, tool: ModuleType) -> None:
        assert tool.composition_sizes(b"") == []
        assert tool.composition_sizes(b"not a subtitle stream at all") == []
        assert tool.composition_sizes(self.composition(1280, 720)[:12]) == []


def names(checks: list[Any]) -> list[str]:
    return [check.name for check in checks if not check.ok]


class TestJudges:
    def stream(self, **changes: Any) -> dict[str, Any]:
        return {
            "codec_name": "h264", "width": 1280, "height": 720, "r_frame_rate": "50/1",
            "field_order": "progressive", **changes,
        }  # fmt: skip

    def sps(self, tool: ModuleType, **changes: Any) -> Any:
        found: dict[str, Any] = {
            "width": 1280, "height": 720, "frame_mbs_only": True, "level_idc": 41,
            "profile": "High", **changes,
        }  # fmt: skip
        return type("Sps", (), found)

    def judge(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch, stream: dict[str, Any], sps: Any
    ) -> list[Any]:
        monkeypatch.setattr(tool, "streams", lambda clip: [stream])
        monkeypatch.setattr(tool, "scan_video", lambda clip: type("Scan", (), {"sps": sps}))
        return tool.check_picture(Path("00001.m2ts"))

    def test_a_720p_clip_at_50_passes(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        checks = self.judge(tool, monkeypatch, self.stream(), self.sps(tool))
        assert len(checks) == 2 and names(checks) == []

    @pytest.mark.parametrize(
        "changes",
        [
            {"width": 1920, "height": 1080},
            {"r_frame_rate": "25/1"},
            {"r_frame_rate": "50000/1001"},
            {"field_order": "tt"},
            {"field_order": "unknown"},
        ],
    )
    def test_ffprobe_that_says_otherwise_fails_the_first_check(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch, changes: dict[str, Any]
    ) -> None:
        checks = self.judge(tool, monkeypatch, self.stream(**changes), self.sps(tool))
        assert [c.ok for c in checks] == [False, True]

    @pytest.mark.parametrize(
        "changes",
        [
            {"width": 1920, "height": 1088},
            {"frame_mbs_only": False},
            {"level_idc": 40},
            {"profile": "Main"},
        ],
    )
    def test_an_sps_that_says_otherwise_fails_the_second_check(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch, changes: dict[str, Any]
    ) -> None:
        checks = self.judge(tool, monkeypatch, self.stream(), self.sps(tool, **changes))
        assert [c.ok for c in checks] == [True, False]

    def test_a_clip_that_cannot_be_read_fails_without_raising(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(tool, "streams", lambda clip: [])

        def unreadable(clip: Path) -> Any:
            raise tool.VideoCopyError("unreadable")

        monkeypatch.setattr(tool, "scan_video", unreadable)
        checks = tool.check_picture(Path("00001.m2ts"))
        assert [c.ok for c in checks] == [False, False]
        assert "no SPS read" in checks[1].detail

    def test_the_clip_of_a_popup_menu_has_no_picture_to_judge(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """The disc of ``--popup`` has clips that hold nothing but the menu of the movie; its other
        clips, those of the menus of the disc included, are judged as before."""
        of_popup = clip_information(PopupClip(data=bytes(192 * 32), start=0, end=45_000))
        assert of_popup[47] == 5  # the application type, as BDStyler writes it
        types = {"00001": 1, "00002": 1, "00003": 6, "00006": 5, "00007": 5}
        for folder in ("STREAM", "CLIPINF"):
            (tmp_path / "BDMV" / folder).mkdir(parents=True)
        for name, kind in types.items():
            (tmp_path / "BDMV" / "STREAM" / f"{name}.m2ts").write_bytes(b"")
            information = tmp_path / "BDMV" / "CLIPINF" / f"{name}.clpi"
            information.write_bytes(of_popup[:47] + bytes([kind]) + of_popup[48:])
        judged: list[str] = []
        monkeypatch.setattr(tool, "check_picture", lambda clip: judged.append(clip.stem) or [])
        for other in ("check_motion", "check_subtitles"):
            monkeypatch.setattr(tool, other, lambda film: film.stem)
        monkeypatch.setattr(tool, "check_declared", lambda disc: ["declared"])
        assert tool.checks(tmp_path) == ["00001", "00001", "declared"]
        assert judged == ["00001", "00002", "00003"]

    def test_the_motion_judge_wants_a_steady_pan_of_the_right_step(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def positions(step: float, twice: bool = False) -> list[float | None]:
            found: list[float | None] = [0.0]  # the first picture, which the judge skips
            for i in range(60):
                found += [100.0 + i * step] * (2 if twice else 1)
            return found

        def verdict(found: list[float | None]) -> bool:
            monkeypatch.setattr(tool, "bar_positions", lambda clip: found)
            return bool(tool.check_motion(Path("00001.m2ts")).ok)

        assert verdict(positions(9.6))
        assert not verdict(positions(19.2, twice=True))  # 25 a second shown twice
        assert not verdict(positions(19.2))  # a steady pan, but of the wrong step
        assert not verdict(positions(0.0))  # a bar that does not move
        assert not verdict([None, None, None, None, None, None])  # no bar at all

    def test_the_first_picture_is_not_judged(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # ffmpeg's constant frame rate may show the first picture twice: the judge starts after it
        found: list[float | None] = [53.5, 53.5, *[61.5 + i * 9.6 for i in range(60)]]
        monkeypatch.setattr(tool, "bar_positions", lambda clip: found)
        assert tool.check_motion(Path("00001.m2ts")).ok
        found[2:2] = [found[2]]  # a second repeated picture is not forgiven
        assert not tool.check_motion(Path("00001.m2ts")).ok

    def declared(self, **changes: Any) -> dict[str, Any]:
        stream_720 = {"coding": "0x1B", "attr": "56"}
        found: dict[str, Any] = {
            "index": {"app_info": {"video_format": 5, "frame_rate": 6}},
            "clips": {
                f"0000{n}": {"programs": [{"streams": [stream_720, {"coding": "0x80"}]}]}
                for n in range(1, 4)
            },
            "playlists": {"00000": {"items": [{"streams": [{"kind": "video", "attr": "56"}]}]}},
            "streams": {
                "00004": {"ig": {"ics": {"width": 1280, "height": 720, "frame_rate_code": 6}}},
                "00005": {"ig": None},
            },
        }
        found.update(changes)
        return found

    def read(self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch, **changes: Any) -> list[Any]:
        monkeypatch.setattr(tool.bdparse, "read_disc", lambda disc: self.declared(**changes))
        return tool.check_declared(Path("disc"))

    def test_a_disc_that_declares_720p_at_50_passes(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        checks = self.read(tool, monkeypatch)
        assert len(checks) == 2 and names(checks) == []
        assert "3 CLPI, 1 PlayLists" in checks[0].name

    def test_a_1080_declaration_fails_the_first_check(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        for where, value in (
            ("index", {"app_info": {"video_format": 6, "frame_rate": 1}}),
            ("playlists", {"0": {"items": [{"streams": [{"kind": "video", "attr": "61"}]}]}}),
            ("clips", {"1": {"programs": [{"streams": [{"coding": "0x1B", "attr": "61"}]}]}}),
        ):
            checks = self.read(tool, monkeypatch, **{where: value})
            assert [c.ok for c in checks] == [False, True], where

    def test_one_clip_that_declares_1080_among_720p_ones_fails(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        clips = self.declared()["clips"]
        clips["00009"] = {"programs": [{"streams": [{"coding": "0x1B", "attr": "61"}]}]}
        assert [c.ok for c in self.read(tool, monkeypatch, clips=clips)] == [False, True]

    def test_a_menu_drawn_for_1920_by_1080_fails_the_second_check(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        wrong = {"1": {"ig": {"ics": {"width": 1920, "height": 1080, "frame_rate_code": 6}}}}
        assert [c.ok for c in self.read(tool, monkeypatch, streams=wrong)] == [True, False]
        slow = {"1": {"ig": {"ics": {"width": 1280, "height": 720, "frame_rate_code": 1}}}}
        assert [c.ok for c in self.read(tool, monkeypatch, streams=slow)] == [True, False]

    def test_a_disc_without_a_menu_stream_fails_the_second_check(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert [c.ok for c in self.read(tool, monkeypatch, streams={})] == [True, False]

    def test_the_subtitles_are_judged_by_the_size_of_their_compositions(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        for sizes, ok in (
            ([FRAME] * 9, True),
            ([FRAME, (1920, 1080)], False),
            ([(1920, 1080)] * 3, False),
            ([], False),
        ):
            monkeypatch.setattr(tool, "pgs_sizes", lambda clip, track=0, found=sizes: found)
            assert tool.check_subtitles(Path("00001.m2ts")).ok is ok, sizes
