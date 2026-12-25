"""The parts of ``tools/qualification_thumbnails.py`` that need neither ffmpeg nor Qt: the band
of the movie, the pictures that ffmpeg is asked for, the clips as they are read, the batch, the
renderer of the menus and the checks that the tool adds to a disc made with ``--thumbnails``.

The options and the sheet are in ``test_qualification_thumbnails_sheet.py``; the project and the
judge are in ``test_qualification_thumbnails.py`` and ``test_qualification_thumbnails_judge.py``;
what needs ffmpeg and Qt is in ``tests/integration/test_qualification_thumbnails.py``.
"""

from __future__ import annotations

import dataclasses
import functools
import importlib
import re
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv.plan import DiscPlan, compile_project
from bdstyler.core import qualification as q
from bdstyler.core import qualification_thumbnails as shots
from bdstyler.core.thumbnails import ThumbnailBatch, thumbnail_warnings
from bdstyler.diagnostics import bdparse
from bdstyler.models.enums import VideoFormat

from .qualification_support import load_tool
from .qualification_thumbnails_support import (
    BACKGROUND,
    frame_of,
    ideal_reading,
    pages_of,
    project_of,
    sources_in,
    spot_frames,
)

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_thumbnails.py``, loaded by its path; nothing stays in ``sys.modules``
    afterwards."""
    yield from load_tool(monkeypatch, "qualification_thumbnails.py")


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return sources_in(tmp_path)


# --------------------------------------------------------------------------- #
# The band across the movie
# --------------------------------------------------------------------------- #
GRAPH = "testsrc2=size=1920x1080:rate=24000/1001:duration=40,drawtext=text=a,drawtext=text=b"


class TestTheBand:
    def test_a_box_of_each_color_is_drawn_for_each_chapter_right_after_the_source(
        self, tool: ModuleType
    ) -> None:
        graph = tool.with_bands(GRAPH, (0, 10, 20, 30), 40)
        source, *filters = graph.split(",drawbox")
        assert source == "testsrc2=size=1920x1080:rate=24000/1001:duration=40"
        assert len(filters) == 4
        assert filters[-1].endswith(",drawtext=text=a,drawtext=text=b")  # the texts stay on top
        top, extent = shots.BAND_ROWS
        for (red, green, blue), (start, end), found in zip(
            shots.BAND_COLOURS, ((0, 10), (10, 20), (20, 30), (30, 40)), filters, strict=True
        ):
            assert found.startswith(
                f"=x=0:y={top}:w=iw:h={extent}:color=0x{red:02X}{green:02X}{blue:02X}:t=fill"
            )
            assert f":enable='between(t,{start},{end})'" in found

    def test_the_chapters_of_the_full_disc_are_followed_too(self, tool: ModuleType) -> None:
        graph = tool.with_bands(GRAPH, q.FULL.film_chapters, q.FULL.film_seconds)
        found = re.findall(r"between\(t,(\d+),(\d+)\)", graph)
        assert found == [("0", "60"), ("60", "120"), ("120", "180"), ("180", "240")]

    def test_the_graph_that_the_tool_makes_for_the_movie_is_given_its_bands_under_its_texts(
        self, tool: ModuleType, tmp_path: Path
    ) -> None:
        """The source of the movie, as ``picture`` builds it, ends at its first comma, and the
        band goes between it and the first text (the texts stay legible on it)."""
        picture = importlib.import_module("qualification_support").picture
        graph = picture(tmp_path, "testsrc2", 40, "TITRE", q.QUICK.film_chapters, "film")
        banded = tool.with_bands(graph, q.QUICK.film_chapters, 40)
        source = graph.split(",")[0]
        assert source.startswith("testsrc2=size=1920x1080:rate=")
        assert banded.startswith(f"{source},drawbox=")
        assert banded.count(",drawbox=") == 4
        assert banded.count(",drawtext=") == graph.count(",drawtext=")  # all the texts are there
        assert banded.rindex(",drawbox=") < banded.index(",drawtext=")  # and over the bands

    def test_only_a_movie_of_four_chapters_is_given_bands(self, tool: ModuleType) -> None:
        with pytest.raises(ValueError):
            tool.with_bands(GRAPH, (0, 10, 20), 40)

    def test_the_band_colors_are_those_of_the_judge_and_the_sheet(self) -> None:
        text = " ".join(GRID.read_text(encoding="utf-8").split())
        for name in ("red", "green", "blue", "yellow"):
            assert f"**{name}** for chapter" in text, name


# --------------------------------------------------------------------------- #
# What is cut, and what is read of a clip
# --------------------------------------------------------------------------- #
class Ran:
    """A stand-in for ``subprocess.run`` that records the command and answers."""

    def __init__(self, stdout: bytes = b"", code: int = 0, stderr: bytes = b"") -> None:
        self.stdout, self.code, self.stderr = stdout, code, stderr
        self.commands: list[list[str]] = []

    def __call__(self, command: list[str], **options: Any) -> SimpleNamespace:
        self.commands.append(command)
        assert options["capture_output"] is True and options["check"] is False
        assert options["timeout"] > 0
        return SimpleNamespace(returncode=self.code, stdout=self.stdout, stderr=self.stderr)


@pytest.fixture
def ffmpeg(tool: ModuleType, monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    monkeypatch.setattr(tool, "tool", lambda name: name)
    yield tool


class TestTheFramesAreCutByFfmpeg:
    def test_the_picture_of_a_box_is_one_frame_of_the_video_covered_and_cropped(
        self, ffmpeg: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ran = Ran(bytes(604 * 63 * 4))
        monkeypatch.setattr(ffmpeg.subprocess, "run", ran)
        picture = ffmpeg.expected_picture(Path("media/film.mkv"), 11)
        assert (picture.width, picture.height) == (604, 63) and len(picture.rgba) == 604 * 63 * 4
        (command,) = ran.commands
        assert command[:5] == ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error"]
        assert command[5:9] == ["-ss", "11", "-i", str(Path("media/film.mkv"))]
        assert command[9:11] == [
            "-vf",
            "scale=604:63:force_original_aspect_ratio=increase,crop=604:63",
        ]
        assert command[11:] == ["-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-"]

    def test_the_first_picture_of_a_clip_is_decoded_at_its_own_size(
        self, ffmpeg: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ran = Ran(bytes(1920 * 1080 * 4))
        monkeypatch.setattr(ffmpeg.subprocess, "run", ran)
        picture = ffmpeg.first_picture(Path("00003.m2ts"), (1920, 1080))
        assert (picture.width, picture.height) == (1920, 1080)
        assert ran.commands[0][5:] == [
            "-i", "00003.m2ts", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-"
        ]  # fmt: skip

    def test_a_picture_of_the_wrong_size_or_a_failure_is_an_error_with_what_ffmpeg_said(
        self, ffmpeg: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(ffmpeg.subprocess, "run", Ran(bytes(10)))
        with pytest.raises(ffmpeg.QualificationError, match=r"did not give film.mkv: wrong size"):
            ffmpeg.expected_picture(Path("film.mkv"), 1)
        monkeypatch.setattr(ffmpeg.subprocess, "run", Ran(b"", 1, b"  Invalid data found\n"))
        with pytest.raises(ffmpeg.QualificationError, match=r"film.mkv: Invalid data found$"):
            ffmpeg.expected_picture(Path("film.mkv"), 1)
        monkeypatch.setattr(ffmpeg.subprocess, "run", Ran(bytes(604 * 63 * 4 + 4)))
        with pytest.raises(ffmpeg.QualificationError):
            ffmpeg.expected_picture(Path("film.mkv"), 1)


def fake_clip(
    monkeypatch: pytest.MonkeyPatch, tool: ModuleType, page: shots.Page, asked: list[object]
) -> None:
    """The clip of a menu whose page holds ``page``, as ``bdstyler.diagnostics`` hands it over:
    the summary of the page, the pictures by object id, the palettes."""
    pictures: dict[int, SimpleNamespace] = {}
    groups = []
    for number, button in enumerate(page.buttons):
        ids: dict[str, Any] = {"x": button.x, "y": button.y}
        for state, name in enumerate(("normal", "selected", "activated")):
            identifier = 100 * number + state
            picture = button.pictures[state]
            pictures[identifier] = SimpleNamespace(
                width=picture.width, height=picture.height, rgba=picture.rgba
            )
            ids[name] = {"start": identifier}
        groups.append({"buttons": [ids]})
    summary = {
        "ics": {"pages": [{"palette_id": 7, "bogs": groups}]},
        "palettes": [
            {"entries": 12, "max_index": 11},
            {"entries": page.entries, "max_index": page.highest},
            {"entries": 3, "max_index": None},
        ],
    }

    def shown(segments: object, palette_id: int) -> dict[int, SimpleNamespace]:
        asked.append((segments, palette_id))
        return pictures

    def read(clip: Path) -> dict[str, object]:
        asked.append(("clip", clip))
        return {"ig_segments": "segments"}

    monkeypatch.setattr(tool.bdparse, "read_m2ts", read)
    monkeypatch.setattr(tool.bdparse, "summarize_ig", lambda segments: summary)
    monkeypatch.setattr(tool.ig_pictures, "pictures", shown)
    monkeypatch.setattr(tool, "first_picture", lambda clip, size: page.background)


class TestReadingAClip:
    def test_the_buttons_come_in_the_order_of_the_page_with_their_place_and_their_states(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        page = ideal_reading().pages[1]
        asked: list[object] = []
        fake_clip(monkeypatch, tool, page, asked)
        found = tool.read_page(Path("00004.m2ts"), (1920, 1080))
        assert found == page
        assert [(button.x, button.y) for button in found.buttons] == [
            (240, 330), (240, 480), (240, 630), (1060, 330), (1060, 480)
        ]  # fmt: skip
        # the clip that is asked for, then the palette that the page names
        assert asked == [("clip", Path("00004.m2ts")), ("segments", 7)]

    def test_the_first_picture_is_the_size_of_the_screen_that_is_asked(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        page = ideal_reading().pages[0]
        fake_clip(monkeypatch, tool, page, [])
        sizes: list[tuple[int, int]] = []

        def first(clip: Path, size: tuple[int, int]) -> shots.Picture:
            sizes.append(size)
            return page.background

        monkeypatch.setattr(tool, "first_picture", first)
        tool.read_page(Path("00003.m2ts"), (1280, 720))
        assert sizes == [(1280, 720)]

    def test_the_most_entries_and_the_highest_entry_of_the_palettes_of_the_stream_are_read(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        fake_clip(monkeypatch, tool, ideal_reading().pages[0], [])
        found = tool.read_page(Path("00003.m2ts"), (1920, 1080))
        assert (found.entries, found.highest) == (255, 254)  # not the first palette, not the last

    @pytest.mark.parametrize(
        "error",
        [
            OSError("no such clip"),
            KeyError("ig_segments"),
            ValueError("bad palette"),
            IndexError("no page"),
            TypeError("no entries"),
            bdparse.ParseError("not a stream"),
        ],
        ids=lambda error: type(error).__name__,
    )
    def test_a_clip_that_cannot_be_read_fails_with_its_name_and_what_went_wrong(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch, error: Exception
    ) -> None:
        def broken(clip: Path) -> dict[str, object]:
            raise error

        monkeypatch.setattr(tool.bdparse, "read_m2ts", broken)
        with pytest.raises(tool.QualificationError, match=r"the menu stream of 00004.m2ts cannot"):
            tool.read_page(Path("00004.m2ts"), (1920, 1080))

    def test_a_page_with_no_pictures_fails_the_same_way(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(tool.bdparse, "read_m2ts", lambda clip: {"ig_segments": []})
        monkeypatch.setattr(tool.bdparse, "summarize_ig", lambda segments: {"ics": {"pages": []}})
        with pytest.raises(tool.QualificationError, match=r"cannot be read"):
            tool.read_page(Path("00004.m2ts"), (1920, 1080))


# --------------------------------------------------------------------------- #
# The batch, the renderer and the checks
# --------------------------------------------------------------------------- #
def batch_of(count: int = 5, kept: int = 0, warnings: tuple[str, ...] = ()) -> ThumbnailBatch:
    frames: dict[tuple[str, str], Any] = {("menu", f"button{n}"): object() for n in range(count)}
    return ThumbnailBatch(frames=frames, kept=kept, warnings=warnings)


class TestTheBatch:
    def test_five_pictures_and_nothing_else_pass(self, tool: ModuleType) -> None:
        check = tool.check_batch(batch_of())
        assert check.ok and check.detail == "5 got, 0 kept with the play sign, 0 warning(s)"

    @pytest.mark.parametrize(
        ("batch", "detail"),
        [
            (batch_of(4, 1), "4 got, 1 kept with the play sign, 0 warning(s)"),
            (batch_of(6), "6 got, 0 kept with the play sign, 0 warning(s)"),
            (batch_of(5, 0, ("a sentence",)), "5 got, 0 kept with the play sign, 1 warning(s)"),
            (batch_of(5, 1), "5 got, 1 kept with the play sign, 0 warning(s)"),
            (batch_of(0), "0 got, 0 kept with the play sign, 0 warning(s)"),
            (None, "0 got, 0 kept with the play sign, 0 warning(s)"),
        ],
    )
    def test_anything_else_fails(
        self, tool: ModuleType, batch: ThumbnailBatch | None, detail: str
    ) -> None:
        check = tool.check_batch(batch)
        assert not check.ok and check.detail == detail


class TestAnnounced:
    @pytest.fixture
    def project(self, sources: q.QualificationSources, tmp_path: Path) -> Any:
        (tmp_path / "film.mkv").write_bytes(b"x")
        (tmp_path / "bonus.mkv").write_bytes(b"x")
        return project_of(sources)

    def test_the_compilation_says_once_that_the_thumbnails_are_experimental(
        self, tool: ModuleType, project: Any
    ) -> None:
        said = thumbnail_warnings(project)
        check = tool.check_announced(project, ["another sentence", *said])
        assert check.ok
        assert check.detail == "1 sentence(s) about the thumbnails, 1 in the compilation's warnings"

    def test_a_compilation_that_says_nothing_fails(self, tool: ModuleType, project: Any) -> None:
        check = tool.check_announced(project, ["another sentence"])
        assert not check.ok and "0 in the compilation's warnings" in check.detail

    def test_a_compilation_that_says_it_twice_fails(self, tool: ModuleType, project: Any) -> None:
        said = thumbnail_warnings(project)
        check = tool.check_announced(project, [*said, *said])
        assert not check.ok and "2 in the compilation's warnings" in check.detail

    def test_a_project_without_the_thumbnails_has_nothing_to_announce_and_fails(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        plain = project_of(sources, configured=False)
        check = tool.check_announced(plain, [])
        assert not check.ok and check.detail.startswith("0 sentence(s) about the thumbnails")


class TestBurned:
    def test_a_disc_that_asks_for_no_frame_keeps_its_renderer_and_makes_no_batch(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        def render(*args: object) -> None:
            raise AssertionError("not called")

        project = project_of(sources, configured=False)
        assert tool.burned(project, render, False) == (render, None)

    def test_the_frames_are_cut_before_and_handed_to_the_renderer_by_name(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        project = project_of(sources)
        batch = batch_of(5, 0, ("Une phrase.",))
        calls: list[Any] = []

        def extract(found: Any, *, context: Any) -> ThumbnailBatch:
            calls.append(found)
            context.report("Extraction des vignettes…", 0.5)
            return batch

        monkeypatch.setattr(tool, "extract_thumbnails", extract)

        def render(*args: object, **kwargs: object) -> None:
            raise AssertionError("not called")

        renderer, found = tool.burned(project, render, True)
        assert calls == [project] and found is batch
        assert isinstance(renderer, functools.partial) and renderer.func is render
        assert renderer.keywords == {"frames": batch.frames}  # the pictures, by name
        out = capsys.readouterr().out
        assert "   50.0%  Extraction des vignettes…" in out
        assert "  ⚠ Une phrase." in out and "Vignettes vidéo : 5 extraites." in out

    def test_a_batch_without_a_picture_leaves_the_renderer_as_it_is(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(tool, "extract_thumbnails", lambda project, *, context: batch_of(0))

        def render(*args: object) -> None:
            raise AssertionError("not called")

        renderer, _ = tool.burned(project_of(sources), render, True)
        assert renderer is render


class TestConfigure:
    def test_the_five_buttons_are_given_their_video(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources, configured=False)
        tool.configure(project)
        assert project.menus[1].buttons()[0].thumbnail_title_id == project.titles[0].id

    def test_a_project_that_is_not_the_plain_disc_is_a_failure_of_the_tool(
        self, tool: ModuleType, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources, configured=False)
        project.titles.pop()
        with pytest.raises(tool.QualificationError, match="does not go with music"):
            tool.configure(project)


class TestChecks:
    def plan(self, project: Any) -> DiscPlan:
        return compile_project(project)

    @pytest.fixture
    def project(self, sources: q.QualificationSources, tmp_path: Path) -> Any:
        (tmp_path / "film.mkv").write_bytes(b"x")
        (tmp_path / "bonus.mkv").write_bytes(b"x")
        return project_of(sources)

    def stand_in(
        self, tool: ModuleType, monkeypatch: pytest.MonkeyPatch, pages: tuple[shots.Page, ...]
    ) -> tuple[list[tuple[Path, tuple[int, int]]], list[tuple[Path, int]]]:
        clips: list[tuple[Path, tuple[int, int]]] = []
        cut: list[tuple[Path, int]] = []
        order = iter(pages)

        def read(clip: Path, size: tuple[int, int]) -> shots.Page:
            clips.append((clip, size))
            return next(order)

        frames = iter(spot_frames())

        def expected(video: Path, second: int) -> shots.Picture:
            cut.append((video, second))
            return next(frames)

        monkeypatch.setattr(tool, "read_page", read)
        monkeypatch.setattr(tool, "expected_picture", expected)
        return clips, cut

    def test_a_disc_made_right_passes_every_check_the_tool_adds(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        project: Any,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        plan = self.plan(project)
        clips, cut = self.stand_in(tool, monkeypatch, pages_of(spot_frames()))
        found = tool.checks(
            plan, thumbnail_warnings(project), tmp_path, sources, q.FULL, batch_of(), project
        )
        assert [check.ok for check in found] == [True] * 11
        assert found[2].name == "the menus are read back"
        assert found[2].detail == "6 and 5 buttons"
        assert [check.name for check in found[3:]] == [v.name for v in shots.judge(ideal_reading())]
        main, chapters = (
            tmp_path / f"{plan.menu_title_number(plan.menus[number].number):05d}.m2ts"
            for number in (0, 1)
        )
        assert clips == [(main, plan.frame_size), (chapters, plan.frame_size)]
        # the frames come straight from the videos, at the second each button shows
        film, bonus = sources.film, sources.bonus
        assert cut == [(film, 1), (film, 61), (film, 121), (film, 181), (bonus, 5)]

    def test_the_menus_are_read_at_the_size_of_the_frame_of_the_plan(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        project: Any,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        plan = dataclasses.replace(self.plan(project), video_format=VideoFormat.HD_720)
        clips, _ = self.stand_in(tool, monkeypatch, pages_of(spot_frames()))
        tool.checks(plan, [], tmp_path, sources, q.FULL, batch_of(), project)
        assert [size for _, size in clips] == [(1280, 720)] * 2

    def test_the_quick_disc_cuts_its_frames_at_its_own_chapters(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        project: Any,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        _, cut = self.stand_in(tool, monkeypatch, pages_of(spot_frames()))
        tool.checks(self.plan(project), (), tmp_path, sources, q.QUICK, batch_of(), project)
        assert [second for _, second in cut] == [1, 11, 21, 31, 5]

    def test_a_clip_that_cannot_be_read_fails_the_third_check_and_keeps_the_first_two(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        project: Any,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def broken(clip: Path, size: tuple[int, int]) -> shots.Page:
            raise tool.QualificationError("the menu stream of 00003.m2ts cannot be read: boom")

        monkeypatch.setattr(tool, "read_page", broken)
        monkeypatch.setattr(tool, "expected_picture", lambda video, second: spot_frames()[0])
        found = tool.checks(
            self.plan(project), thumbnail_warnings(project), tmp_path, sources, q.FULL,
            batch_of(), project,
        )  # fmt: skip
        assert [check.ok for check in found] == [True, True, False]
        assert found[2].detail.endswith("boom")

    def test_a_frame_that_cannot_be_cut_fails_the_same_way(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        project: Any,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def broken(video: Path, second: int) -> shots.Picture:
            raise tool.QualificationError("ffmpeg did not give film.mkv: boom")

        pages = iter(pages_of(spot_frames()))
        monkeypatch.setattr(tool, "read_page", lambda clip, size: next(pages))
        monkeypatch.setattr(tool, "expected_picture", broken)
        found = tool.checks(self.plan(project), (), tmp_path, sources, q.FULL, batch_of(), project)
        assert [check.ok for check in found] == [True, False, False]
        assert found[2].name == "the menus are read back" and found[2].detail.endswith("boom")

    def test_the_checks_of_a_disc_made_without_the_frames_fail(
        self,
        tool: ModuleType,
        sources: q.QualificationSources,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """No hole, nothing in the boxes, no batch, and a project that says nothing."""
        project = project_of(sources, configured=False)
        blank = tuple(frame_of(BACKGROUND[:3]) for _ in spot_frames())
        self.stand_in(tool, monkeypatch, pages_of(blank, holes=False))
        found = tool.checks(self.plan(project), (), tmp_path, sources, q.FULL, None, project)
        bad = [check.name for check in found if not check.ok]
        assert [check.ok for check in found[:3]] == [False, False, True]  # read back all the same
        assert bad[0].startswith("the pictures of the 5 videos were got")
        assert bad[1].startswith("the compilation says once")
        assert [name.split(": ", 1)[1].split(" ", 4)[:4] for name in bad[2:]] == [
            ["the", "box", "of", "each"], ["and", "not", "the", "picture"],
            ["the", "three", "pictures", "of"],
        ]  # fmt: skip
