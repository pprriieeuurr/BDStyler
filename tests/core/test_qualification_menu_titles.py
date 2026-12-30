"""What libbluray lists of the test disc besides its titles: a menu whose clip lasts minutes (one
with a music, or with a video behind it) is a title to it, so ``tools/make_qualification_disc.py``
asks libbluray for those menus too. What needs ffmpeg is the tool itself, run in full: the quick
tool of the tests skips the libbluray checks.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from bdstyler.core import qualification as q

from .qualification_support import load_tool


@pytest.fixture
def main(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/make_qualification_disc.py``, loaded by its path (it needs Qt to import)."""
    pytest.importorskip("PySide6.QtGui")
    yield from load_tool(monkeypatch, "make_qualification_disc.py")


def menu(
    *,
    music_s: float | None = None,
    video_s: float | None = None,
    video: bool = False,
    length_s: float | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        music=Path("musique.flac") if music_s is not None else None,
        music_s=music_s,
        video=Path("fond.mp4") if video or video_s is not None else None,
        video_s=video_s,
        length_s=length_s,
    )


def plan(*menus: SimpleNamespace, titles: int = 2) -> Any:
    return SimpleNamespace(titles=(None,) * titles, menus=menus)


class TestTheMenusThatLibblurayLists:
    def test_a_menu_with_a_music_is_listed_at_the_length_of_its_clip(
        self, main: ModuleType
    ) -> None:
        assert main.listed_menu_clips(plan(menu(music_s=20.0), menu())) == {"00003": 300.0}

    def test_a_menu_with_a_video_behind_it_is_listed(self, main: ModuleType) -> None:
        loop = 240 * 1001 / 24000  # the video of --video-menu: 10 s
        listed = main.listed_menu_clips(plan(menu(video_s=loop)))
        assert listed == {"00003": pytest.approx(30 * loop)}  # 5 minutes of it
        # a video whose length is not known counts as the longest that a video alone makes
        assert main.listed_menu_clips(plan(menu(video=True))) == {"00003": 600.0}

    def test_the_clips_of_the_menus_follow_those_of_the_titles(self, main: ModuleType) -> None:
        listed = main.listed_menu_clips(plan(menu(), menu(music_s=20.0), titles=3))
        assert list(listed) == ["00005"]

    def test_a_still_menu_and_a_short_clip_are_not_listed(self, main: ModuleType) -> None:
        assert main.listed_menu_clips(plan(menu(), menu(music_s=20.0, length_s=60.0))) == {}


class TestTheCheckOfTheTitles:
    @pytest.mark.parametrize(("with_the_menu", "ok"), [(True, True), (False, False)])
    def test_libbluray_must_list_the_menu_of_five_minutes_with_the_titles(
        self,
        main: ModuleType,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        with_the_menu: bool,
        ok: bool,
    ) -> None:
        listing = (
            "playlist 00001.mpls (0:04:00)\n"
            "playlist 00002.mpls (0:03:05)\n"
            "playlist 00003.mpls (0:05:00)\n"
        )

        def fake_run(command: list[str], **options: Any) -> Any:
            if "-playlist" in command:
                return SimpleNamespace(stdout=json.dumps({"streams": []}), returncode=0)
            return SimpleNamespace(stderr=listing, stdout="", returncode=0)

        monkeypatch.setattr(main, "tool", lambda name: name)
        monkeypatch.setattr(main.subprocess, "run", fake_run)
        (tmp_path / "BDMV" / "PLAYLIST").mkdir(parents=True)
        menus = main.listed_menu_clips(plan(menu(music_s=20.0))) if with_the_menu else {}
        titles, _ = main.check_libbluray(tmp_path, q.FULL, tmp_path, more=menus)
        assert titles.ok is ok, titles.detail
