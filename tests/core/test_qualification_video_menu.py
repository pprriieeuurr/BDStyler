"""``--video-menu`` of the qualification tool (since 2.8.0, issue #2): the option, what it does not
go with, the video that the disc plays behind its main menu, the banner and checklist X of the
sheet. The clip is made by the writer, tried in ``tests/integration/test_video_menu_disc.py``.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from types import ModuleType

import pytest

from bdstyler.core import media_import
from bdstyler.core import qualification as q
from bdstyler.encoders.ffprobe import MenuVideo
from bdstyler.models import FPS_23_976, BackgroundKind

from .qualification_support import load_tool, make_sources, media

ROOT = Path(__file__).resolve().parents[2]
GRID = ROOT / "docs" / "QUALIFICATION.md"
ROWS = 8


@pytest.fixture
def tool(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/qualification_video_menu.py``, loaded by its path."""
    pytest.importorskip("PySide6.QtGui")
    yield from load_tool(monkeypatch, "qualification_video_menu.py")


@pytest.fixture
def main(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    pytest.importorskip("PySide6.QtGui")
    yield from load_tool(monkeypatch, "make_qualification_disc.py")


def asked(tool: ModuleType, *arguments: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    for name in tool.NOT_WITH:
        if name not in ("cadence", "subtitle_look"):
            parser.add_argument(f"--{name.replace('_', '-')}", action="store_true")
    parser.add_argument("--cadence")
    parser.add_argument("--subtitle-look")
    parser.add_argument("--music", action="store_true")
    parser.add_argument("--video-format", default="1080")
    tool.add_arguments(parser)
    return parser.parse_args(arguments)


class TestOptions:
    def test_the_default_is_the_disc_that_it_always_was(self, tool: ModuleType) -> None:
        args = asked(tool)
        assert tool.selected(args) is False and tool.refusal(args) is None
        assert tool.refusal(asked(tool, "--copy", "--popup")) is None

    def test_it_goes_with_the_music_only(self, tool: ModuleType) -> None:
        args = asked(tool, "--video-menu", "--music")
        assert tool.selected(args) is True and tool.refusal(args) is None

    @pytest.mark.parametrize(
        ("options", "named"),
        [
            (["--popup"], "--popup"),
            (["--keep-audio"], "--keep-audio"),
            (["--chapter-menus"], "--chapter-menus"),
            (["--cadence", "25"], "--cadence"),
            (["--subtitle-look", "low"], "--subtitle-look"),
            (["--video-format", "720"], "--video-format 720"),
        ],
    )
    def test_each_other_option_is_refused_by_name(
        self, tool: ModuleType, options: list[str], named: str
    ) -> None:
        why = tool.refusal(asked(tool, "--video-menu", *options))
        assert why is not None and why.startswith(f"--video-menu does not go with {named}: ")


def test_the_main_menu_plays_the_video_as_the_application_sets_it(
    tool: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(media_import, "probe_menu_video", lambda _: MenuVideo(0, 10.01))
    sources = replace(make_sources(tmp_path), cadence=None)
    project = q.build_project(sources, **media(sources, FPS_23_976))
    source = tmp_path / "fond_menu.mp4"
    tool.configure(project, source)
    main_menu, *others = project.menus
    background = main_menu.background
    assert (background.kind, background.video_path, background.video_duration_ms) == (
        BackgroundKind.VIDEO,
        source,
        10_010,
    )
    assert all(menu.background.kind is not BackgroundKind.VIDEO for menu in others)


def test_the_banner_of_the_sheet(tool: ModuleType) -> None:
    text = " ".join(tool.banner(q.QUICK, False))
    for wanted in ("`--video-menu`", "since 2.8.0", "experimental", "not tried on a player yet",
                   "a video of 2 s", "without sound", "checklist X"):  # fmt: skip
        assert wanted in text, wanted
    assert "with the music of `--music`" in " ".join(tool.banner(q.QUICK, True))


def test_the_markers_of_the_sheet_are_those_of_the_grid(tool: ModuleType) -> None:
    text = GRID.read_text(encoding="utf-8")
    assert text.count(tool.START) == text.count(tool.END) == 1
    block = text.split(tool.START)[1].split(tool.END)[0]
    rows = [line.split(" | ")[0] for line in block.splitlines() if re.match(r"\| X\d", line)]
    assert rows == [f"| X{k}" for k in range(1, ROWS + 1)]


@pytest.mark.parametrize("video_menu", [False, True])
def test_the_sheet_has_the_checklist_of_the_video_only_with_the_option(
    main: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, video_menu: bool
) -> None:
    monkeypatch.setattr(main, "run", lambda command, **options: "ffmpeg version test\n")
    monkeypatch.setattr(main, "tool", lambda name: name)
    sheet = main.write_sheet(
        tmp_path,
        None,
        [main.Check("a check", True, "ok")],
        q.QUICK,
        draft=False,
        elapsed=3.0,
        made=datetime(2026, 12, 27, 14, 0),
        stamp="marque",
        video_menu=video_menu,
    )
    text = sheet.read_text(encoding="utf-8")
    sections = re.findall(r"^### ([A-Z])\. ", text, flags=re.MULTILINE)
    assert sections == ["A", "B", "C", "D", "E", "F", *(["X"] if video_menu else [])]
    assert ("**Video behind the main menu**" in text) == video_menu
    usage = " ".join((main.__doc__ or "").split())
    assert "[--video-menu]" in usage and "checklist X)" in usage
