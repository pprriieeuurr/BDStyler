"""What ``tools/make_qualification_disc.py`` asks of a movie that has the two picture tracks of
``--bitmap-subtitles``: the checks that every disc has, held to its five PG tracks.

The options and the tool's own parts are in ``test_qualification_bitmap_sheet.py``, the project in
``test_qualification_bitmap.py`` and the judge in ``test_qualification_bitmap_judge.py``; what needs
ffmpeg is in ``tests/integration/test_qualification_bitmap.py``. Nothing here says what a player
does with the tracks: none was tried.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, NamedTuple

import pytest

from bdstyler.core import qualification as q

from .qualification_support import load_tool


@pytest.fixture
def main(monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    """``tools/make_qualification_disc.py``, loaded by its path (it needs Qt to import)."""
    pytest.importorskip("PySide6.QtGui")
    yield from load_tool(monkeypatch, "make_qualification_disc.py")


class TestTheMainScript:
    """The checks that every disc has, which this one holds to its five PG tracks: the clip, the
    stamps of the decoder model, the subtitles ffmpeg shows, the languages and libbluray's count.
    """

    def test_the_stamps_of_each_pg_track_that_is_asked_are_judged(
        self, main: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        asked: list[int] = []

        def stamps(clip: Path, pid: int) -> list[Any]:
            asked.append(pid)
            opening = [Stamp(0x16, 0, None), Stamp(0x80, 1, None)]
            shown = [Stamp(kind, 90_000 * k, 90_000 * k - 9_000 if kind == 0x16 else None)
                     for k in (1, 2) for kind in (0x16, 0x80)]  # fmt: skip
            return [*opening, *shown]

        monkeypatch.setattr(main, "pes_stamps", stamps)
        found = main.check_pg_timing(Path("00001.m2ts"), (1920, 1080), {0x1203: "DVD (converted)"})
        assert asked == [0x1203]
        assert [(c.name, c.ok) for c in found] == [
            ("movie: DVD (converted) subtitles timestamped per the decoder model (DTS)", True)
        ]
        asked.clear()
        found = main.check_pg_timing(Path("00001.m2ts"))
        assert asked == [0x1200, 0x1201, 0x1202] and all(c.ok for c in found)  # as it always was

    def test_a_pg_track_that_is_not_in_the_clip_fails_its_check(
        self, main: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(main, "pes_stamps", lambda clip, pid: [])
        (found,) = main.check_pg_timing(Path("00001.m2ts"), (1920, 1080), {0x1204: "DVB"})
        assert not found.ok and "0/0 compositions with DTS" in found.detail

    def test_ffmpeg_s_decoder_is_asked_for_the_picture_tracks_too(
        self, main: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        looked: list[tuple[float, int]] = []

        def visible(clip: Path, at: float, track: int) -> int:
            looked.append((at, track))
            return 0 if (clip.name == "film" and at == 2.0) else 500  # nothing before the first

        monkeypatch.setattr(main, "subtitle_visible", visible)
        found = main.check_subtitles(Path("film"), Path("bonus"), [(3, "DVD (converted)")])
        names = [c.name for c in found]
        assert "movie: DVD (converted) subtitles shown on time" in names
        assert (6.0, 3) in looked and (2.0, 3) in looked and all(c.ok for c in found)
        looked.clear()
        found = main.check_subtitles(Path("film"), Path("bonus"))
        assert {track for _, track in looked if _ in (6.0, 2.0)} >= {0, 1, 2}
        assert not any("converted" in c.name for c in found)  # the usual disc: its three tracks

    def test_a_picture_track_that_the_clip_lacks_fails_its_check_instead_of_stopping_the_tool(
        self, main: ModuleType, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def visible(clip: Path, at: float, track: int) -> int:
            if track == 4:
                raise subprocess.CalledProcessError(1, "ffmpeg")
            return 0 if (clip.name == "film" and at == 2.0) else 500

        monkeypatch.setattr(main, "subtitle_visible", visible)
        found = main.check_subtitles(Path("film"), Path("bonus"), [(3, "DVD"), (4, "DVB")])
        dvb = next(c for c in found if "DVB" in c.name)
        assert not dvb.ok and dvb.detail == "no such track"
        assert next(c for c in found if "DVD" in c.name).ok

    @pytest.mark.parametrize(("count", "ok"), [(5, True), (3, False)])
    def test_libbluray_must_list_the_pg_tracks_that_the_movie_has(
        self,
        main: ModuleType,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        count: int,
        ok: bool,
    ) -> None:
        listing = "playlist 00001.mpls (0:04:00)\nplaylist 00002.mpls (0:03:05)\n"
        tracks = [
            {"id": "0x1011", "codec_name": "h264"},
            {"id": "0x1100", "codec_name": "ac3"},
            {"id": "0x1101", "codec_name": "ac3"},
            *(
                {"id": f"0x{0x1200 + k:04x}", "codec_name": "hdmv_pgs_subtitle"}
                for k in range(count)
            ),
        ]

        def fake_run(command: list[str], **options: Any) -> Any:
            if "-playlist" in command:
                return SimpleNamespace(stdout=json.dumps({"streams": tracks}), returncode=0)
            return SimpleNamespace(stderr=listing, stdout="", returncode=0)

        monkeypatch.setattr(main, "tool", lambda name: name)
        monkeypatch.setattr(main.subprocess, "run", fake_run)
        (tmp_path / "BDMV" / "PLAYLIST").mkdir(parents=True)
        _, found = main.check_libbluray(tmp_path, q.FULL, tmp_path, subtitles=5)
        assert found.ok is ok and found.detail.count("hdmv_pgs_subtitle") == count
        _, usual = main.check_libbluray(tmp_path, q.FULL, tmp_path)  # the usual disc: three
        assert usual.ok is (count == 3)


class Stamp(NamedTuple):
    """What ``pes_stamps`` reads of a packet: where, when it is shown, when it is decoded, and
    the first byte it carries (the type of the segment)."""

    first: int
    pts: int
    dts: int | None
    packet: int = 0
