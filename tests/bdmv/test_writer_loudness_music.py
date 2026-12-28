"""The music of a menu and the loudness of the disc (since 1.3.0): ``bdmvkit`` encodes the clip of
a menu from a sound file and has no gain to give, so the writer writes the gain into that file —
a FLAC of its working folder, made even when one play of the music is long enough. Without a gain
the file is what it always was. The meter and ffmpeg are simulated (``fake_loudness`` and
``fake_kit``).
"""

from __future__ import annotations

import dataclasses
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan, MenuPlan
from bdstyler.encoders.loudness import Loudness, LoudnessError
from bdstyler.encoders.tools import SOUND_INPUT
from bdstyler.tasks import TaskContext

from .writer_support import FakeDisc, FakeLoudness, Prepared, media

GAIN = "volume=11.24dB"
#: The filters that give the music of a menu as the disc plays it, before its gain.
AS_PLAYED = "asetpts=N/SR/TB,aresample=48000"
MENU = "Menu principal"


@pytest.fixture
def work(tmp_path: Path) -> Path:
    folder = tmp_path / "work"
    folder.mkdir()
    return folder


def menu_with(seconds: float | None, gain: float | None = None) -> MenuPlan:
    """A menu whose music of ``seconds`` has the ``gain`` that its measure gave it."""
    return MenuPlan(
        number=1,
        slug="m1",
        source_id="m",
        name=MENU,
        width=1920,
        height=1080,
        background="bg.png",
        default_button="b",
        buttons=(),
        music=Path("theme.flac"),
        music_s=seconds,
        music_gain_db=gain,
    )


def filter_graph(command: list[str]) -> str:
    return command[command.index("-af") + 1]


def looped(menu: MenuPlan, work: Path) -> Path:
    """What the writer hands to ``bdmvkit`` as the sound file of ``menu``."""
    return BdmvkitWriter()._looped_music("ffmpeg", menu, Path("theme.flac"), work, TaskContext())


class TestTheFileOfTheMusic:
    def test_with_a_gain_one_play_is_written_as_a_flac_with_the_gain(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        file = looped(menu_with(400.0, 11.24), work)
        assert file == work / "menu01-music.flac"
        (call,) = fake_kit.encodes
        assert call["command"] == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y",
            "-stream_loop", "0", *SOUND_INPUT, "-i", "theme.flac",
            "-map", "0:a:0", "-af", f"{AS_PLAYED},{GAIN}", "-c:a", "flac", str(file),
        ]  # fmt: skip
        assert call["duration_s"] == 400.0
        assert file.is_file()

    def test_with_a_gain_three_plays_are_written_with_the_gain(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        file = looped(menu_with(100.0, -3.5), work)
        play, repeat = fake_kit.encodes
        assert play["command"] == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y",
            *SOUND_INPUT, "-i", "theme.flac", "-map", "0:a:0",
            "-af", "asetpts=N/SR/TB,aresample=48000,volume=-3.50dB",
            "-c:a", "pcm_s24le", "-rf64", "auto", str(work / "menu01-play.wav"),
        ]  # fmt: skip
        assert repeat["command"] == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y",
            "-stream_loop", "2", *SOUND_INPUT, "-i", str(work / "menu01-play.wav"),
            "-map", "0:a:0", "-c:a", "flac", str(file),
        ]  # fmt: skip
        assert repeat["duration_s"] == 300.0  # three plays of 100 s

    def test_without_a_gain_one_play_is_the_music_itself(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        assert looped(menu_with(400.0), work) == Path("theme.flac")
        assert fake_kit.encodes == [] and list(work.iterdir()) == []

    def test_a_music_of_an_unknown_length_is_the_music_itself_without_a_gain(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        assert looped(menu_with(None), work) == Path("theme.flac")
        assert fake_kit.encodes == []

    def test_without_a_gain_three_plays_are_written_from_one_decoded_play(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        file = looped(menu_with(100.0), work)
        play, repeat = fake_kit.encodes
        assert play["command"][-1] == str(work / "menu01-play.wav")
        assert "-stream_loop" not in play["command"]
        assert filter_graph(play["command"]) == AS_PLAYED
        assert repeat["command"] == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y",
            "-stream_loop", "2", *SOUND_INPUT, "-i", str(work / "menu01-play.wav"),
            "-map", "0:a:0", "-c:a", "flac", str(file),
        ]  # fmt: skip
        assert repeat["duration_s"] == 300.0

    def test_a_music_of_an_unknown_length_with_a_gain_is_written_once_with_it(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        file = looped(menu_with(None, -4.0), work)
        assert file == work / "menu01-music.flac"
        (call,) = fake_kit.encodes
        assert call["command"] == [
            "ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y",
            "-stream_loop", "0", *SOUND_INPUT, "-i", "theme.flac",
            "-map", "0:a:0", "-af", f"{AS_PLAYED},volume=-4.00dB", "-c:a", "flac", str(file),
        ]  # fmt: skip
        assert call["duration_s"] == 0.0  # no length to follow the progress by

    def test_no_gain_is_not_a_gain_of_zero(self, fake_kit: SimpleNamespace, work: Path) -> None:
        """``None`` is "none"; a ``0.0`` is a gain like another, written as it is given."""
        file = looped(menu_with(400.0, 0.0), work)
        assert file == work / "menu01-music.flac"
        assert filter_graph(fake_kit.encodes[0]["command"]) == f"{AS_PLAYED},volume=0.00dB"

    @pytest.mark.parametrize("seconds", [10.0, 95.0, 150.0, 299.0, 300.0, 301.0, 3600.0])
    def test_the_gain_is_written_whatever_the_number_of_plays(
        self, fake_kit: SimpleNamespace, work: Path, seconds: float
    ) -> None:
        assert looped(menu_with(seconds, 2.0), work) == work / "menu01-music.flac"
        assert filter_graph(fake_kit.encodes[0]["command"]) == f"{AS_PLAYED},volume=2.00dB"


@pytest.fixture
def sung(fake_kit: SimpleNamespace, prepared: Prepared) -> DiscPlan:
    """The plan whose two menus play a music (the same file, 95 s long, unless the test changes
    it): measured, it is stereo, from its first audio stream.
    """
    music = prepared.out.parent / "media" / "theme.flac"
    music.write_bytes(b"x")
    fake_kit.media["theme.flac"] = media(music, seconds=95.0, audio=(0,), video=None)
    menus = tuple(dataclasses.replace(menu, music=music) for menu in prepared.plan.menus)
    return dataclasses.replace(prepared.plan, menus=menus, normalize_loudness=True)


def first_only(plan: DiscPlan) -> DiscPlan:
    """``plan`` whose second menu plays no music."""
    first, second = plan.menus
    return dataclasses.replace(plan, menus=(first, dataclasses.replace(second, music=None)))


def write(plan: DiscPlan, prepared: Prepared) -> tuple[str, ...]:
    return BdmvkitWriter().write(plan, prepared.assets, prepared.out).warnings


class TestTheMusicInTheWriter:
    def test_each_music_is_measured_as_stereo_from_its_first_stream_once_per_file(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        sung: DiscPlan,
    ) -> None:
        write(sung, prepared)
        music = [c for c in fake_loudness.calls if c.source.name == "theme.flac"]
        assert [(c.stream, c.channels, c.duration_s) for c in music] == [(None, 2, 95.0)]

    def test_both_menus_that_share_a_music_have_its_gain_in_their_own_file(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        sung: DiscPlan,
    ) -> None:
        write(sung, prepared)
        files = [menu["music"] for menu in FakeDisc.instances[0].menus]
        assert [Path(file).name for file in files] == ["menu01-music.flac", "menu02-music.flac"]
        plays = [c["command"] for c in fake_kit.encodes if c["out"].suffix == ".wav"]
        loops = [c["command"] for c in fake_kit.encodes if c["out"].suffix == ".flac"]
        assert len(plays) == len(loops) == 2
        for command in plays:
            assert filter_graph(command) == f"{AS_PLAYED},{GAIN}"
        for command in loops:
            assert "-af" not in command
            assert command[command.index("-stream_loop") + 1] == "3"  # 4 plays of 95 s

    def test_a_music_shared_by_two_menus_is_announced_under_the_first_of_them(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        sung: DiscPlan,
    ) -> None:
        seen: list[str] = []
        BdmvkitWriter().write(
            sung, prepared.assets, prepared.out, progress=lambda message, _: seen.append(message)
        )
        measures = [m for m in dict.fromkeys(seen) if m.startswith("Mesure du volume sonore")]
        music = [m for m in measures if "musique" in m]
        assert music == ["Mesure du volume sonore de la musique du menu « Menu principal »"]

    def test_a_music_long_enough_for_one_play_is_still_written_with_its_gain(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        sung: DiscPlan,
    ) -> None:
        fake_kit.media["theme.flac"] = media(
            Path("theme.flac"), seconds=400.0, audio=(0,), video=None
        )
        write(sung, prepared)
        (first, _) = FakeDisc.instances[0].menus
        assert Path(first["music"]).name == "menu01-music.flac"  # not the file of the user
        (command, _) = [c["command"] for c in fake_kit.encodes if c["out"].suffix == ".flac"]
        assert command[command.index("-stream_loop") + 1] == "0"
        assert filter_graph(command) == f"{AS_PLAYED},{GAIN}"

    def test_without_the_setting_a_long_music_is_the_file_of_the_user(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        sung: DiscPlan,
    ) -> None:
        fake_kit.media["theme.flac"] = media(
            Path("theme.flac"), seconds=400.0, audio=(0,), video=None
        )
        write(dataclasses.replace(sung, normalize_loudness=False), prepared)
        assert fake_loudness.calls == []
        assert [Path(m["music"]).name for m in FakeDisc.instances[0].menus] == ["theme.flac"] * 2
        assert [c for c in fake_kit.encodes if c["out"].suffix == ".flac"] == []

    def test_a_music_that_cannot_be_measured_is_left_as_it_is_and_the_menu_is_named(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        sung: DiscPlan,
    ) -> None:
        fake_loudness.answers["theme.flac"] = Loudness(-70.0, -math.inf, 0.0)
        warnings = write(sung, prepared)
        assert [w for w in warnings if "musique" in w] == [
            f"Le volume de la musique du menu « {MENU} » n'est pas réglé : elle est muette, ou "
            "trop faible ou trop courte pour être mesurée ; le son est encodé sans réglage, à "
            "son niveau d'origine.",
            "Le volume de la musique du menu « Chapitres » n'est pas réglé : elle est muette, ou "
            "trop faible ou trop courte pour être mesurée ; le son est encodé sans réglage, à "
            "son niveau d'origine.",
        ]
        loops = [c["command"] for c in fake_kit.encodes if c["out"].suffix == ".flac"]
        assert len(loops) == 2 and all("-af" not in command for command in loops)  # as it was

    def test_a_music_that_ffmpeg_cannot_read_says_why(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        sung: DiscPlan,
    ) -> None:
        fake_loudness.answers["theme.flac"] = LoudnessError("illisible")
        warnings = write(first_only(sung), prepared)
        assert warnings == (
            f"Le volume de la musique du menu « {MENU} » n'est pas réglé : illisible ; le son "
            "est encodé sans réglage, à son niveau d'origine.",
        )

    def test_a_music_brought_as_far_as_its_peak_allows_is_said(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        sung: DiscPlan,
    ) -> None:
        fake_loudness.answers["theme.flac"] = Loudness(-29.05, -5.99, 3.0)
        warnings = write(first_only(sung), prepared)
        assert warnings == (
            f"Le volume de la musique du menu « {MENU} » est réglé à -25.1 LUFS et non à -23 : "
            "un gain plus grand ferait dépasser -2 dBTP à ses crêtes.",
        )
        (command,) = [c["command"] for c in fake_kit.encodes if c["out"].suffix == ".wav"]
        assert filter_graph(command) == f"{AS_PLAYED},volume=3.99dB"

    def test_a_menu_without_music_is_not_measured(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        write(dataclasses.replace(prepared.plan, normalize_loudness=True), prepared)
        assert [c.source.name for c in fake_loudness.calls] == ["film.mkv", "bonus.mkv"]
        assert all("music" not in menu for menu in FakeDisc.instances[0].menus)
