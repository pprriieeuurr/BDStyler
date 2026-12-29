"""Real discs with pop-up menus (EXPERIMENTAL), read back in two ways: by the independent judges of
``bdstyler.diagnostics``, and by the readers of the tests (``tests/bdmv/popup_support.py``), which
run the buttons on a simulated player and look, by their PIDs, at the tracks that it then plays.

Nothing here says what a player does with such a disc: ``test_popup_libbluray.py`` plays them with
libbluray, and one set-top player has been tried (docs/QUALIFICATION.md, checklist W and §5). It
leaves the commands of a button sooner than libbluray does: the simulated player here does as it,
then as libbluray, and both have to come to the same.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv.chapter_jumps import CHAPTER_REGISTER
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.models import FPS_50, VideoFormat

from ..bdmv.popup_support import Player, ReadGroup, read_composition, shown
from .copy_support import framemd5, has_libx264
from .popup_disc_support import (
    GRAPHICS_PID,
    SOUND_PID,
    TEXT_PID,
    PopupDisc,
    disc_of_one_movie,
    write_disc,
)

pytest.importorskip("bdmvkit")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.usefixtures("real_tools"),
    pytest.mark.skipif(not has_libx264(), reason="ffmpeg with libx264 required"),
]


def judged(disc: PopupDisc) -> list[str]:
    """What the judges have checked of the disc: none of it may fail."""
    wanted = expectations_from_plan(disc.plan)
    checks = semantics.check_disc(wanted, bdparse.read_disc(disc.folder))
    assert semantics.failures(checks) == []
    return [check.text for check in checks]


def groups_of(disc: PopupDisc, playlist: int, title: int) -> dict[str, ReadGroup]:
    """The buttons of the pop-up menu of ``title`` in ``playlist``, by their identifiers in the
    project, each with its relay."""
    (page,) = read_composition(disc.menu_stream(playlist)[0].payload).pages
    # the buttons of the menu come first, then the parts of what is around them
    buttons = disc.popup(title).buttons
    return {button.id: group for button, group in zip(buttons, page.groups, strict=False)}


def pixels_of(path: Path) -> tuple[int, int, bytes]:
    """A picture file: its size, then red, green, blue and opacity of each pixel."""
    image = QImage(str(path)).convertToFormat(QImage.Format.Format_RGBA8888)
    assert not image.isNull(), path
    return image.width(), image.height(), bytes(image.constBits())


def assert_shows_what_was_drawn(disc: PopupDisc, title: int, folder: Path) -> None:
    """The screen of a player with the menu of ``title`` open is, pixel for pixel, the pictures that
    were drawn: the panel, and each button in its place, the first one selected."""
    popup = disc.popup(title)
    render_menu_assets(disc.project, disc.plan, folder)
    width, height, panel = pixels_of(folder / popup.background)
    assert (width, height) == (popup.width, popup.height)
    drawn = bytearray(panel)
    for button in popup.buttons:
        chosen = button.id == popup.default_button
        name = button.images.selected if chosen else button.images.normal
        across, down, pixels = pixels_of(folder / name)
        assert (across, down) == (button.rect.width, button.rect.height)
        for row in range(down):
            at = 4 * ((button.rect.y + row) * width + button.rect.x)
            drawn[at : at + 4 * across] = pixels[4 * row * across : 4 * (row + 1) * across]
    stream = disc.menu_stream(title)  # the PlayList that comes with a title has its number
    (page,) = read_composition(stream[0].payload).pages
    seen = shown(stream, page.selected)
    wanted = zip(*(iter(drawn),) * 4, strict=True)
    # each pair of colors once: a menu has a few hundred of them, and two million pixels
    pairs = Counter(zip(seen, wanted, strict=True))
    assert len(pairs) > 20
    for (luma, cr, cb, opacity), (red, green, blue, alpha) in pairs:
        assert opacity == alpha
        if not alpha:
            continue
        # BT.709, studio range: what the format says of the colors of a high definition disc
        y = 0.2126 * red + 0.7152 * green + 0.0722 * blue
        expected = (
            16 + 219 * y / 255,
            128 + 224 * (red - y) / 1.5748 / 255,
            128 + 224 * (blue - y) / 1.8556 / 255,
        )
        assert (luma, cr, cb) == pytest.approx(expected, abs=1.01), (red, green, blue)


class TestThreeMovies:
    """1080p at 23.976: « Film » with the standard menu, « Bonus » with one made by hand, « Court »
    without any, and a main menu that chooses tracks too."""

    def test_it_does_what_its_plan_asks(self, popup_disc: PopupDisc) -> None:
        said = judged(popup_disc)
        assert len(said) > 300
        # the judges looked at both menus, in every PlayList, and found none on the third movie
        for title in (1, 2):
            assert any(text.startswith(f"pop-up menu of title {title}") for text in said)
        assert "title 3: no pop-up menu" in said

    def test_each_playlist_of_a_movie_has_its_menu(self, popup_disc: PopupDisc) -> None:
        numbers = list(popup_disc.playlists)
        movies = {number: popup_disc.movie_clip(number) for number in numbers}
        assert [movies[number] for number in range(1, 5)] == ["00001", "00002", "00003", "00004"]
        # a player only plays the first track that a PlayList lists: « Film » has one for each of
        # its three sounds with each of its two subtitle tracks, « Bonus » one for each sound
        assert Counter(movies.values()) == {"00001": 6, "00002": 2, "00003": 1, "00004": 1}
        menus = {number: popup_disc.menu_clip(number) for number in numbers}
        assert [number for number in numbers if menus[number] is None] == [3, 4]
        clips = [clip for clip in menus.values() if clip is not None]
        # their buttons do not run the same: each PlayList has a clip of its own, after the others
        assert sorted(clips) == [f"{number:05d}" for number in range(5, 13)]
        assert sorted(path.stem for path in popup_disc.streams.iterdir()) == [
            f"{number:05d}" for number in range(1, 13)
        ]
        for number, playlist in popup_disc.playlists.items():
            (item,) = playlist["items"]
            graphics = [
                (stream["entry_type"], stream["pid"])
                for stream in item["streams"]
                if stream["kind"] == "ig"
            ]
            # out of a sub-path for a movie, in its own clip for a menu of the disc
            own = {3: [], 4: [(1, GRAPHICS_PID)]}
            assert graphics == own.get(number, [(2, GRAPHICS_PID)])

    def test_the_menus_are_not_in_the_clips_of_the_movies(self, popup_disc: PopupDisc) -> None:
        for number in range(1, 13):
            clip = bdparse.read_m2ts(popup_disc.streams / f"{number:05d}.m2ts")
            pids = {int(pid, 16) for pid in clip["pid_packets"]}
            # the fourth clip is that of the main menu: its picture and its buttons
            assert (0x1011 in pids) == (number <= 4), (number, pids)
            assert (GRAPHICS_PID in pids) == (number >= 4), (number, pids)
            assert (SOUND_PID in pids) == (number <= 3), (number, pids)

    def test_a_button_plays_the_track_that_it_names(self, popup_disc: PopupDisc) -> None:
        """Whatever the order in which the PlayList that plays lists the tracks of the movie."""
        buttons = popup_disc.popup(1).buttons
        assert {button.audio for button in buttons} == {None, 1, 2, 3}
        assert {button.subtitle for button in buttons} == {None, 0, 1, 2}
        orders = set()
        for number in popup_disc.playlists:
            if popup_disc.movie_clip(number) != "00001":
                continue
            sounds, texts = popup_disc.pids(number, "audio"), popup_disc.pids(number, "pg")
            assert sorted(sounds) == [SOUND_PID, SOUND_PID + 1, SOUND_PID + 2]
            assert sorted(texts) == [TEXT_PID, TEXT_PID + 1]
            orders.add((sounds[0], texts[0]))
            groups = groups_of(popup_disc, number, 1)
            for button in buttons:
                player = Player(sound=9, subtitle=1, subtitles_shown=True).press(groups[button.id])
                assert player.closed or player.went is not None
                if button.audio is not None:
                    assert sounds[player.sound - 1] == SOUND_PID + button.audio - 1
                    assert (player.subtitle, player.subtitles_shown) == (1, True)
                if button.subtitle == 0:
                    assert (player.sound, player.subtitles_shown) == (9, False)
                elif button.subtitle is not None:
                    assert texts[player.subtitle - 1] == TEXT_PID + button.subtitle - 1
                    assert (player.sound, player.subtitles_shown) == (9, True)
        assert len(orders) == 6  # each choice has a PlayList that lists it first

    def test_where_the_buttons_lead(self, popup_disc: PopupDisc) -> None:
        """The chapters of the movie are marks of the PlayList that plays, and so is "From the
        start". Elsewhere, the movie ends: the other two movies, and the main menu, whose title
        comes after those of the three movies."""
        groups = groups_of(popup_disc, 1, 1)
        went = [
            Player().press(groups[button.id]).went
            for button in popup_disc.popup(1).buttons
            if button.audio is None and button.subtitle is None
        ]
        chapters = [("mark", 0), ("mark", 1), ("mark", 2)]
        videos = [("title", 2), ("title", 3)]  # « Bonus » and « Court »
        # the main menu, from the start, close
        assert went == [*chapters, *videos, ("title", 4), ("mark", 0), None]
        buttons = popup_disc.popup(2).buttons
        assert "Caché" not in [button.label for button in buttons]
        groups = groups_of(popup_disc, 2, 2)
        scene, film, menu, nothing = (Player().press(groups[button.id]) for button in buttons)
        assert (scene.closed, scene.went, scene.sound) == (True, ("mark", 1), 2)
        # a chapter of another movie: through its title, which goes on to the chapter
        assert (film.went, film.registers[CHAPTER_REGISTER]) == (("title", 1), 3)
        assert (menu.went, menu.sound) == (("title", 4), 2)
        assert (nothing.closed, nothing.went) == (True, None)

    @pytest.mark.parametrize("title", [1, 2])
    def test_the_screen_shows_what_was_drawn(
        self, popup_disc: PopupDisc, tmp_path: Path, title: int
    ) -> None:
        assert_shows_what_was_drawn(popup_disc, title, tmp_path)

    def test_the_backup_holds_the_same_files(self, popup_disc: PopupDisc) -> None:
        folder = popup_disc.folder / "BDMV"
        for kind in ("PLAYLIST", "CLIPINF"):
            files = {path.name: path.read_bytes() for path in (folder / kind).iterdir()}
            backup = folder / "BACKUP" / kind
            assert files == {path.name: path.read_bytes() for path in backup.iterdir()}


def assert_is_a_720_disc(disc: PopupDisc, code: int) -> None:
    """The menu is on a plane of the size of the pictures, and says their rate: ``code``."""
    assert any(text.startswith("pop-up menu of title 1") for text in judged(disc))
    assert disc.menu_clip(2) is None  # the main menu
    for number in disc.playlists:
        if number != 2:
            composition = read_composition(disc.menu_stream(number)[0].payload)
            assert (composition.size, composition.rate) == ((1280, 720), code)
            assert composition.preloaded and composition.popup


def test_a_720_disc_at_59_94(popup_disc_720: PopupDisc, tmp_path: Path) -> None:
    assert_is_a_720_disc(popup_disc_720, 7)
    assert_shows_what_was_drawn(popup_disc_720, 1, tmp_path)


def test_a_720_disc_at_50(tmp_path: Path, qapp: QApplication) -> None:
    project = disc_of_one_movie(tmp_path, VideoFormat.HD_720, FPS_50)
    assert_is_a_720_disc(write_disc(project, tmp_path / "disc"), 6)


def test_a_movie_that_is_copied_and_starts_the_disc(
    copied_popup_disc: PopupDisc, tmp_path: Path
) -> None:
    """No main menu to come from: the pop-up menu is that of the first thing that the disc plays.
    Its movie has a single PlayList, and its video is the one of the file."""
    disc = copied_popup_disc
    assert disc.plan.titles[0].copy_video and not disc.plan.menus
    judged(disc)
    assert framemd5(disc.streams / "00001.m2ts") == framemd5(disc.plan.titles[0].source)
    assert {number: disc.menu_clip(number) for number in disc.playlists} == {1: "00002"}
    assert sorted(path.stem for path in disc.streams.iterdir()) == ["00001", "00002"]
    scene, close = (Player().press(group) for group in groups_of(disc, 1, 1).values())
    assert (scene.closed, scene.went) == (True, ("mark", 1))
    assert (close.closed, close.went) == (True, None)
    assert_shows_what_was_drawn(disc, 1, tmp_path)
