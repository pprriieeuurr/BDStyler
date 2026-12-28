"""The length of the clip of a menu that moves and the fades of its music (since 2.8.0, issue #45):
:func:`~bdstyler.bdmv.bdmvkit_writer.clip_seconds` says how long the clip lasts, the plan carries
what is chosen, the writer hands ``bdmvkit`` a sound file that lasts it, and the sizes and the
loudness count it. ffmpeg and ``bdmvkit`` are simulated (``fake_kit``); the real ones are tried in
tests/integration.
"""

from __future__ import annotations

import dataclasses
import math
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bdstyler.bdmv import bdmvkit_writer, writer_loudness
from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import VIDEO_AT_MOST_S, BdmvkitWriter, clip_seconds
from bdstyler.bdmv.plan import (
    AudioPlan,
    DiscPlan,
    MenuPlan,
    compile_project,
    plan_from_json,
    plan_to_json,
)
from bdstyler.encoders.tools import SOUND_INPUT
from bdstyler.models import MenuMusic, Project, VideoQuality
from bdstyler.tasks import BackendError, TaskContext

from .writer_support import FakeDisc, Prepared, media

#: The command of a sound file, before its inputs and after its name.
COMMAND = ["-hide_banner", "-nostdin", "-v", "error", "-y"]


@pytest.mark.parametrize(
    ("arguments", "seconds"),
    [
        ({"music": False}, None),  # a still menu: one second of picture
        ({"music": False, "chosen_s": 30.0}, None),  # nothing moves: no length to choose
        ({"music": True, "music_s": 95.0}, 380.0),  # four plays: at least 5 minutes
        ({"music": True, "music_s": 300.0}, 300.0),
        ({"music": True, "music_s": 400.0}, 400.0),
        ({"music": True, "music_s": None}, None),  # not analyzed
        ({"music": True, "music_s": 95.0, "chosen_s": 30.0}, 30.0),
        ({"music": True, "music_s": 95.0, "chosen_s": 1800.0}, 1800.0),
        ({"music": True, "music_s": None, "chosen_s": 30.0}, 30.0),
        # with a video: at least as long as it, up to VIDEO_AT_MOST_S, the music played whole
        ({"music": True, "music_s": 95.0, "video_s": 20.0}, 380.0),
        ({"music": True, "music_s": 95.0, "video_s": 400.0}, 475.0),
        ({"music": True, "music_s": 95.0, "video_s": 3600.0}, 665.0),  # 600 s at least
        # a video alone: played whole, or cut at VIDEO_AT_MOST_S
        ({"music": False, "video_s": 90.0}, 360.0),
        ({"music": False, "video_s": 599.0}, 599.0),
        ({"music": False, "video_s": 700.0}, 600.0),
        ({"music": False, "video_s": 0.0}, 600.0),  # not a length: as long as it may be
        ({"music": False, "video_s": VIDEO_AT_MOST_S}, 600.0),  # unknown: the estimate
        ({"music": False, "video_s": 90.0, "chosen_s": 45.0}, 45.0),
        ({"music": True, "music_s": None, "video_s": 90.0}, None),
    ],
)
def test_the_length_of_the_clip_of_a_menu(arguments: dict[str, Any], seconds: float | None) -> None:
    assert clip_seconds(**arguments) == seconds


def test_the_shortest_automatic_length_is_read_when_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bdmvkit_writer, "MUSIC_AT_LEAST_S", 7.0)
    assert clip_seconds(music=True, music_s=3.0) == 9.0
    assert clip_seconds(music=False, video_s=3.0) == 9.0


def test_the_plan_carries_the_length_and_the_fades_of_a_menu_that_moves(
    sample_project: Project, tmp_path: Path
) -> None:
    music = tmp_path / "theme.mp3"
    music.write_bytes(b"mp3")
    main, chapters = sample_project.menus
    main.music = MenuMusic(path=music, duration_ms=95_000, fade_in_ms=1_500, fade_out_ms=2_000)
    main.clip_duration_ms = 45_000
    chapters.clip_duration_ms = 45_000  # a still menu: nothing to choose
    plan = compile_project(sample_project)
    first, second = plan.menus
    assert (first.length_s, first.fade_in_s, first.fade_out_s) == (45.0, 1.5, 2.0)
    assert (second.length_s, second.fade_in_s, second.fade_out_s) == (None, 0.0, 0.0)
    assert plan_from_json(plan_to_json(plan)) == plan


def menu_plan(music_s: float | None = 95.0, **changes: Any) -> MenuPlan:
    menu = MenuPlan(
        number=1,
        slug="m1",
        source_id="m",
        name="Menu principal",
        width=1920,
        height=1080,
        background="bg.png",
        default_button="b",
        buttons=(),
        music=Path("theme.flac"),
        music_s=music_s,
    )
    return dataclasses.replace(menu, **changes)


@pytest.fixture
def work(tmp_path: Path) -> Path:
    folder = tmp_path / "work"
    folder.mkdir()
    return folder


def sound_file(menu: MenuPlan, work: Path) -> Path:
    """What the writer hands to ``bdmvkit`` as the sound file of ``menu``."""
    return BdmvkitWriter()._looped_music("ffmpeg", menu, Path("theme.flac"), work, TaskContext())


#: The filters that give the music of a menu as the disc plays it.
AS_PLAYED = "asetpts=N/SR/TB,aresample=48000"


def filters(command: list[str]) -> list[str]:
    return command[command.index("-af") + 1].split(",") if "-af" in command else []


class TestTheSoundFile:
    @pytest.mark.parametrize(("length", "loops"), [(30.0, "2"), (200.0, "4"), (95.0, "2")])
    def test_a_chosen_length_loops_one_decoded_play_and_cuts_it_there(
        self, fake_kit: SimpleNamespace, work: Path, length: float, loops: str
    ) -> None:
        """One play decoded first, no more of it than the clip takes, then repeated once more
        than the length needs: the cut is made on the samples. The file of the user is never
        looped: one put end to end from several would repeat its first part only."""
        file = sound_file(menu_plan(length_s=length), work)
        assert file == work / "menu01-music.flac"
        play = work / "menu01-play.wav"
        first, second = fake_kit.encodes
        assert first["command"] == [
            "ffmpeg", *COMMAND, *SOUND_INPUT, "-i", "theme.flac", "-map", "0:a:0",
            "-af", AS_PLAYED, "-t", f"{length + 1:.3f}",
            "-c:a", "pcm_s24le", "-rf64", "auto", str(play),
        ]  # fmt: skip
        assert first["duration_s"] == pytest.approx(min(95.0, length + 1))
        assert second["command"] == [
            "ffmpeg", *COMMAND, "-stream_loop", loops, *SOUND_INPUT, "-i", str(play),
            "-map", "0:a:0", "-t", f"{length:.3f}", "-c:a", "flac", str(file),
        ]  # fmt: skip
        assert second["duration_s"] == length
        assert not play.exists() and file.is_file()

    def test_the_fades_come_after_the_gain_once_for_the_clip(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        menu = menu_plan(length_s=30.0, music_gain_db=11.24, fade_in_s=2.0, fade_out_s=3.0)
        sound_file(menu, work)
        first, second = fake_kit.encodes
        assert filters(first["command"]) == [*AS_PLAYED.split(","), "volume=11.24dB"]
        assert filters(second["command"]) == [
            "afade=t=in:st=0:d=2.000",
            "afade=t=out:st=27.000:d=3.000",
        ]

    @pytest.mark.parametrize(
        ("fades", "expected"),
        [
            ({"fade_in_s": 2.0}, ["afade=t=in:st=0:d=2.000"]),
            ({"fade_out_s": 2.0}, ["afade=t=out:st=28.000:d=2.000"]),
            # longer than the clip: cut to it, the fade-in first
            ({"fade_in_s": 60.0, "fade_out_s": 60.0}, ["afade=t=in:st=0:d=30.000"]),
            (
                {"fade_in_s": 20.0, "fade_out_s": 60.0},
                ["afade=t=in:st=0:d=20.000", "afade=t=out:st=20.000:d=10.000"],
            ),
        ],
        ids=["in only", "out only", "longer than the clip", "both, cut to the clip"],
    )
    def test_each_fade_only_when_it_has_a_length(
        self,
        fake_kit: SimpleNamespace,
        work: Path,
        fades: dict[str, float],
        expected: list[str],
    ) -> None:
        sound_file(menu_plan(length_s=30.0, **fades), work)
        first, second = fake_kit.encodes
        assert filters(first["command"]) == AS_PLAYED.split(",")
        assert filters(second["command"]) == expected

    def test_with_the_automatic_length_the_fades_are_made_on_the_whole_plays(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        """One decoded play, whose length is counted, then the plays and their fades: the
        fade-out ends with the last one, whatever the length that the file announced."""
        play = work / "menu01-play.wav"
        fake_kit.decoded[play.name] = 95.005
        file = sound_file(menu_plan(fade_in_s=1.5, fade_out_s=3.0), work)
        assert file == work / "menu01-music.flac"
        first, second = fake_kit.encodes
        assert first["command"] == [
            "ffmpeg", *COMMAND, *SOUND_INPUT, "-i", "theme.flac", "-map", "0:a:0",
            "-af", AS_PLAYED, "-c:a", "pcm_s24le", "-rf64", "auto", str(play),
        ]  # fmt: skip
        assert first["duration_s"] == pytest.approx(95.0)
        assert second["command"] == [
            "ffmpeg", *COMMAND, "-stream_loop", "3", *SOUND_INPUT, "-i", str(play),
            "-map", "0:a:0", "-af",
            "afade=t=in:st=0:d=1.500,afade=t=out:st=377.020:d=3.000", "-c:a", "flac", str(file),
        ]  # fmt: skip
        assert second["duration_s"] == pytest.approx(380.02)
        assert not play.exists() and file.is_file()

    def test_a_music_played_once_without_a_gain_is_written_to_fade(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        play = work / "menu01-play.wav"
        file = sound_file(menu_plan(music_s=400.0, fade_out_s=2.0), work)
        assert file == work / "menu01-music.flac"
        first, second = fake_kit.encodes
        assert first["command"][-1] == str(play)
        assert filters(first["command"]) == AS_PLAYED.split(",")
        assert filters(second["command"]) == ["afade=t=out:st=398.000:d=2.000"]

    def test_the_plays_of_a_short_music_are_counted_to_the_sample(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        """Its length of 99.5 ms is rounded to 100 ms in the plan: 6 000 plays of that would leave
        the clip 3 s short."""
        fake_kit.decoded["menu01-play.wav"] = 4_388 / 44_100
        sound_file(menu_plan(music_s=0.1, length_s=600.0), work)
        _first, second = fake_kit.encodes
        command = second["command"]
        assert int(command[command.index("-stream_loop") + 1]) == 6_032

    def test_a_play_that_holds_no_sound_is_refused(
        self, fake_kit: SimpleNamespace, work: Path
    ) -> None:
        fake_kit.decoded["menu01-play.wav"] = 0.0
        with pytest.raises(BackendError, match=r"durée de theme\.flac inconnue"):
            sound_file(menu_plan(length_s=30.0), work)


def with_music(plan: DiscPlan, music: Path, seconds: float | None, **changes: Any) -> DiscPlan:
    """``plan``, its first menu (the main one) with ``music``."""
    main, *others = plan.menus
    main = dataclasses.replace(main, music=music, music_s=seconds, **changes)
    return dataclasses.replace(plan, menus=(main, *others))


@pytest.fixture
def music(tmp_path: Path, fake_kit: SimpleNamespace) -> Path:
    """A sound file of 95 s."""
    path = tmp_path / "theme.mp3"
    path.write_bytes(b"mp3")
    fake_kit.media[path.name] = media(path, seconds=95.0, audio=(0,), video=None)
    return path


class TestTheDisc:
    @pytest.fixture(autouse=True)
    def _pgs_of_bdmvkit(self) -> None:
        """The writer cuts the pictures of the menus with the real ``bdmvkit.pgs``: imported
        before ``fake_kit`` takes the place of ``bdmvkit``, or a test run alone does not find it.
        """
        pytest.importorskip("bdmvkit.pgs")

    def test_a_chosen_length_is_that_of_the_menu_of_bdmvkit(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        music: Path,
        tmp_path: Path,
    ) -> None:
        work = tmp_path / "work"
        plan = with_music(prepared.plan, music, 95.0, length_s=30.0, fade_out_s=2.0)
        BdmvkitWriter().write(
            plan, prepared.assets, prepared.out, options=WriteOptions(work_dir=work)
        )
        main, chapters = FakeDisc.instances[0].menus
        assert (main["music"], main["seconds"]) == (str(work / "menu01-music.flac"), 30.0)
        assert "music" not in chapters and "seconds" not in chapters

    def test_fades_alone_leave_the_length_to_bdmvkit(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        music: Path,
    ) -> None:
        """It takes that of the faded file, which is that of its whole plays."""
        BdmvkitWriter().write(
            with_music(prepared.plan, music, 95.0, fade_in_s=1.0), prepared.assets, prepared.out
        )
        main, _ = FakeDisc.instances[0].menus
        assert Path(main["music"]).name == "menu01-music.flac" and "seconds" not in main


def fitted(plan: DiscPlan) -> DiscPlan:
    """``plan`` fitted to its disc, its movies 60 and 10 minutes long, one stereo AC-3 track."""
    titles = tuple(
        dataclasses.replace(title, duration_s=seconds, audio=(AudioPlan(),), subtitles=())
        for title, seconds in zip(plan.titles, (3600.0, 600.0), strict=True)
    )
    return dataclasses.replace(plan, titles=titles, video_quality=VideoQuality.FIT)


class TestTheSizes:
    def test_the_room_of_a_menu_is_that_of_the_length_of_its_clip(self) -> None:
        bits = bdmvkit_writer._MENU_PICTURE_BPS + bdmvkit_writer.AC3_STEREO_BPS
        room = math.ceil(bits * 30 / 8 * bdmvkit_writer._MUX_OVERHEAD)
        menu = menu_plan(music_s=95.0, length_s=30.0)
        assert bdmvkit_writer._menu_bytes(menu) == bdmvkit_writer._MENU_BYTES + room

    def test_the_bound_counts_the_chosen_length(self, prepared: Prepared) -> None:
        writer = BdmvkitWriter()
        plan = dataclasses.replace(fitted(prepared.plan), video_quality=VideoQuality.STANDARD)
        short = writer.size_bound(with_music(plan, Path("theme.mp3"), 95.0, length_s=30.0))
        long = writer.size_bound(with_music(plan, Path("theme.mp3"), 95.0, length_s=630.0))
        assert short is not None and long is not None
        bits = bdmvkit_writer._MENU_PICTURE_BPS + bdmvkit_writer.AC3_STEREO_BPS
        assert long - short == pytest.approx(bits * 600 / 8 * bdmvkit_writer._MUX_OVERHEAD, abs=2)

    def test_a_chosen_length_is_counted_while_that_of_the_music_is_unknown(
        self, prepared: Prepared
    ) -> None:
        plan = with_music(fitted(prepared.plan), Path("theme.mp3"), None, length_s=60.0)
        writer = BdmvkitWriter()
        assert writer.size_bound(plan) is not None and writer.video_rates(plan) is not None


@pytest.mark.parametrize(
    ("music_s", "length_s", "heard"),
    [(95.0, None, 95.0), (95.0, 30.0, 30.0), (95.0, 300.0, 95.0), (None, 30.0, 30.0)],
)
def test_the_loudness_of_a_music_is_measured_as_far_as_it_is_heard(
    music_s: float | None, length_s: float | None, heard: float
) -> None:
    menu = menu_plan(music_s=music_s, length_s=length_s, fade_in_s=5.0)  # without the fades
    assert writer_loudness._music_of(menu).seconds == heard
