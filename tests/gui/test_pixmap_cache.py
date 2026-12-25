"""The cache of the pictures that the editor draws: a real LRU, bounded by count and by bytes.

A menu of twelve buttons with a picture for each state draws thirty-six pictures, and a photograph
of 4000 by 3000 pixels is 48 MB once decoded: the cache used to be cleared whole when it was full,
so that thirty-seven pictures read the files again at every repaint, and it had no bound in bytes.
The limits are replaced here by small ones, the pictures are of 10 by 10 pixels (400 bytes).
"""

from __future__ import annotations

import os
from collections import OrderedDict
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import QApplication

from bdstyler.gui import qt_utils
from bdstyler.gui.qt_utils import load_pixmap

Cache = OrderedDict[tuple[str, int, int], QPixmap]
SMALL = 10 * 10 * 4  # the bytes of a picture of 10 by 10 pixels, decoded


@pytest.fixture
def cache(qapp: QApplication, monkeypatch: pytest.MonkeyPatch) -> Iterator[Cache]:
    """An empty cache, the one of the application back in its place after the test."""
    fresh: Cache = OrderedDict()
    monkeypatch.setattr(qt_utils, "_PIXMAP_CACHE", fresh)
    yield fresh


def picture(folder: Path, name: str, side: int = 10, color: str = "#336699") -> Path:
    """A square picture of one color; ``side`` and ``color`` make the file differ."""
    path = folder / name
    image = QImage(side, side, QImage.Format.Format_RGB32)
    image.fill(QColor(color))
    assert image.save(str(path), "PNG")
    return path


def names(cache: Cache) -> list[str]:
    """The pictures held, the one used least recently first."""
    return [Path(key[0]).name for key in cache]


def held_bytes(cache: Cache) -> int:
    return sum(pixmap.width() * pixmap.height() * 4 for pixmap in cache.values())


def limits(monkeypatch: pytest.MonkeyPatch, *, count: int = 100, size: int = 10**9) -> None:
    monkeypatch.setattr(qt_utils, "_PIXMAP_CACHE_LIMIT", count)
    monkeypatch.setattr(qt_utils, "_PIXMAP_CACHE_BYTES", size)


class TestTheLimitsOfTheApplication:
    def test_it_keeps_sixty_four_pictures_and_the_room_of_a_photograph(self) -> None:
        # a menu of twelve buttons with a picture in each of three states: thirty-six pictures
        assert qt_utils._PIXMAP_CACHE_LIMIT == 64
        assert qt_utils._PIXMAP_CACHE_BYTES >= 4000 * 3000 * 4  # one picture of 12 million pixels

    def test_it_is_ordered_by_use(self) -> None:
        assert isinstance(qt_utils._PIXMAP_CACHE, OrderedDict)


class TestLoading:
    def test_a_picture_is_decoded_once(self, cache: Cache, tmp_path: Path) -> None:
        path = picture(tmp_path, "a.png")
        first = load_pixmap(path)
        assert first is not None and (first.width(), first.height()) == (10, 10)
        assert load_pixmap(path) is first
        assert names(cache) == ["a.png"]

    def test_no_path_is_no_picture(self, cache: Cache) -> None:
        assert load_pixmap(None) is None
        assert not cache

    def test_a_missing_file_is_none_and_is_not_kept(
        self,
        cache: Cache,
        tmp_path: Path,
    ) -> None:
        assert load_pixmap(tmp_path / "absent.png") is None
        assert not cache

    def test_a_name_that_cannot_be_one_is_none_and_is_not_kept(
        self, cache: Cache, tmp_path: Path
    ) -> None:
        """A project file can hold a null character in a path; it names no file."""
        assert load_pixmap(tmp_path / "ab\0sent.png") is None
        assert not cache

    @pytest.mark.parametrize("content", [b"", b"not a picture", b"\x89PNG\r\n\x1a\ncut"])
    def test_a_file_that_is_not_a_picture_is_none_and_is_not_kept(
        self,
        cache: Cache,
        tmp_path: Path,
        content: bytes,
    ) -> None:
        path = tmp_path / "bad.png"
        path.write_bytes(content)
        assert load_pixmap(path) is None
        assert not cache

    def test_a_folder_is_none(self, cache: Cache, tmp_path: Path) -> None:
        assert load_pixmap(tmp_path) is None
        assert not cache


class TestTheCount:
    def test_the_one_used_longest_ago_goes_and_the_others_stay(
        self,
        cache: Cache,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        limits(monkeypatch, count=3)
        paths = [picture(tmp_path, f"{index}.png") for index in range(5)]
        for path in paths[:3]:
            load_pixmap(path)
        assert names(cache) == ["0.png", "1.png", "2.png"]  # at the limit: nothing goes
        load_pixmap(paths[3])
        assert names(cache) == ["1.png", "2.png", "3.png"]  # one went, not all of them
        load_pixmap(paths[4])
        assert names(cache) == ["2.png", "3.png", "4.png"]

    def test_a_picture_that_is_drawn_again_is_the_last_to_go(
        self,
        cache: Cache,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        limits(monkeypatch, count=3)
        paths = [picture(tmp_path, f"{index}.png") for index in range(4)]
        for path in paths[:3]:
            load_pixmap(path)
        load_pixmap(paths[0])  # a hit: the oldest becomes the newest
        assert names(cache) == ["1.png", "2.png", "0.png"]
        load_pixmap(paths[3])
        assert names(cache) == ["2.png", "0.png", "3.png"]

    def test_more_pictures_than_the_limit_drawn_in_turn_are_not_all_read_again(
        self,
        cache: Cache,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The twelve buttons of a menu, three pictures each, where the limit is a little lower:
        what is kept from one repaint to the next is most of them, not none."""
        limits(monkeypatch, count=30)
        paths = [picture(tmp_path, f"{index}.png") for index in range(36)]
        decoded = [load_pixmap(path) for path in paths]
        again = [load_pixmap(path) for path in paths[-30:]]  # the last thirty are still there
        assert all(new is old for new, old in zip(again, decoded[-30:], strict=True))
        assert len(cache) == 30


class TestTheBytes:
    def test_a_picture_counts_four_bytes_a_pixel(
        self,
        cache: Cache,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        paths = [picture(tmp_path, f"{index}.png") for index in range(3)]
        limits(monkeypatch, size=2 * SMALL)  # room for two, to the byte
        for path in paths[:2]:
            load_pixmap(path)
        assert names(cache) == ["0.png", "1.png"]
        load_pixmap(paths[2])
        assert names(cache) == ["1.png", "2.png"]
        cache.clear()
        limits(monkeypatch, size=2 * SMALL - 1)  # one byte short: one fits
        load_pixmap(paths[0])
        load_pixmap(paths[1])
        assert names(cache) == ["1.png"]

    def test_the_bytes_held_stay_under_the_budget_while_more_than_one_picture_is_held(
        self,
        cache: Cache,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        limits(monkeypatch, size=5 * SMALL)
        for index in range(20):
            load_pixmap(picture(tmp_path, f"{index}.png", side=10 + index % 4))
            assert len(cache) == 1 or held_bytes(cache) <= 5 * SMALL, index
        assert len(cache) > 1

    def test_a_picture_is_evicted_one_at_a_time_and_only_as_far_as_it_takes(
        self,
        cache: Cache,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        limits(monkeypatch, size=5 * SMALL)
        for index in range(4):
            load_pixmap(picture(tmp_path, f"{index}.png"))  # four small ones: 4 of the 5 rooms
        load_pixmap(picture(tmp_path, "wide.png", side=16))  # 1024 bytes: two of the four go
        assert names(cache) == ["2.png", "3.png", "wide.png"]  # the two oldest went, no more
        assert held_bytes(cache) <= 5 * SMALL

    def test_a_picture_over_the_whole_budget_is_returned_and_kept_alone(
        self,
        cache: Cache,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        limits(monkeypatch, size=3 * SMALL)
        for index in range(2):
            load_pixmap(picture(tmp_path, f"{index}.png"))
        big = load_pixmap(picture(tmp_path, "big.png", side=40))  # 6400 bytes
        assert big is not None and big.width() == 40
        assert names(cache) == ["big.png"]
        assert load_pixmap(tmp_path / "big.png") is big  # and it is a hit
        small = load_pixmap(tmp_path / "0.png")  # the next one evicts the big one, not itself
        assert small is not None and names(cache) == ["0.png"]


class TestAFileThatIsWrittenAgain:
    def test_a_picture_of_another_size_is_read_again(
        self,
        cache: Cache,
        tmp_path: Path,
    ) -> None:
        path = picture(tmp_path, "a.png", side=10)
        before = os.stat(path)
        first = load_pixmap(path)
        picture(tmp_path, "a.png", side=24)
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))  # the date does not change
        again = load_pixmap(path)
        assert first is not None and again is not None
        assert (first.width(), again.width()) == (10, 24)

    def test_a_picture_of_the_same_size_written_later_is_read_again(
        self,
        cache: Cache,
        tmp_path: Path,
    ) -> None:
        path = picture(tmp_path, "a.png")
        first = load_pixmap(path)
        stamp = os.stat(path).st_mtime_ns
        os.utime(path, ns=(stamp + 5_000_000_000, stamp + 5_000_000_000))  # the same bytes, later
        again = load_pixmap(path)
        assert first is not None and again is not None and again is not first
        assert names(cache) == ["a.png"]

    def test_the_new_picture_is_the_one_that_is_drawn(
        self,
        cache: Cache,
        tmp_path: Path,
    ) -> None:
        path = picture(tmp_path, "a.png", color="#ff0000")
        first = load_pixmap(path)
        picture(tmp_path, "a.png", color="#0000ff")
        stamp = os.stat(path).st_mtime_ns
        os.utime(path, ns=(stamp + 5_000_000_000, stamp + 5_000_000_000))
        again = load_pixmap(path)
        assert first is not None and again is not None
        assert again.toImage().pixelColor(5, 5).name() == "#0000ff"
        assert first.toImage().pixelColor(5, 5).name() == "#ff0000"

    def test_the_old_version_does_not_stay_in_the_cache(
        self,
        cache: Cache,
        tmp_path: Path,
    ) -> None:
        path = picture(tmp_path, "a.png", side=10)
        other = picture(tmp_path, "b.png", side=10)
        load_pixmap(path)
        load_pixmap(other)
        picture(tmp_path, "a.png", side=30)
        load_pixmap(path)
        assert sorted(names(cache)) == ["a.png", "b.png"]
        assert held_bytes(cache) == SMALL + 30 * 30 * 4

    def test_a_picture_that_goes_missing_or_bad_is_none_and_the_others_stay(
        self,
        cache: Cache,
        tmp_path: Path,
    ) -> None:
        path = picture(tmp_path, "a.png")
        other = picture(tmp_path, "b.png")
        load_pixmap(path)
        kept = load_pixmap(other)
        path.unlink()
        assert load_pixmap(path) is None
        assert load_pixmap(other) is kept
        path.write_bytes(b"not a picture")
        assert load_pixmap(path) is None
        assert load_pixmap(other) is kept
