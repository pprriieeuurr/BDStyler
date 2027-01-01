"""A TrueHD kept in the writer (EXPERIMENTAL): the copy and the AC-3 core made from it, the TrueHD
of a core that is read from a Blu-ray, and the folding of the cores before the disc gets the clips.
The cores are folded for real in ``tests/integration/test_truehd.py``.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter, _clip_track, _ClipTrack, fold_room
from bdstyler.bdmv.plan import AudioPlan, TitlePlan
from bdstyler.bdmv.truehd import CORE_PID, TrueHdError
from bdstyler.models import AudioStreamInfo, VideoQuality
from bdstyler.tasks import BackendError

from .test_writer_audio import contains
from .writer_support import (
    FakeDisc,
    Prepared,
    copied_video,
    media,
    option,
    real_clip_command,
    sized,
    with_sound,
)

TITLE = TitlePlan(
    number=1, source_id="t", name="Film", source=Path("film.mkv"), chapters=(0.0,), audio=()
)
TRUEHD_7_1 = AudioPlan(codec="truehd", channels=8, stream_index=2, copy=True, language="eng")
TRUEHD_2_0 = AudioPlan(codec="truehd", channels=2, stream_index=3, copy=True, language="ger")
SOURCES = [
    AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000),
    AudioStreamInfo(index=2, codec="truehd", channels=8, sample_rate=48_000),
    AudioStreamInfo(index=3, codec="truehd", channels=2, sample_rate=48_000),
]


class TestTheTrackOfTheClip:
    @pytest.mark.parametrize(
        ("audio", "core"),
        [
            (TRUEHD_7_1, (6, 640_000)),
            (TRUEHD_2_0, (2, 192_000)),
            (AudioPlan(codec="truehd", channels=6, copy=True, bit_rate=448_000), (6, 448_000)),
        ],
    )
    def test_a_truehd_is_copied_with_a_core_of_its_own(
        self, audio: AudioPlan, core: tuple[int, int]
    ) -> None:
        track = _clip_track(TITLE, audio, [1, 2, 3])
        assert (track.codec, track.core, track.bit_rate) == ("copy", core, None)
        assert track.companion is None

    def test_a_core_read_from_a_blu_ray_is_read_with_its_truehd(self) -> None:
        copied = AudioPlan(channels=6, stream_index=3, copy=True)
        assert _clip_track(TITLE, copied, [1, 2, 3], {3: 2}).companion == 2
        assert _clip_track(TITLE, copied, [1, 2, 3], {}).companion is None


class TestTheCommand:
    """With the real ``bdmvkit.encode``."""

    def command(self, *tracks: _ClipTrack) -> list[str]:
        return real_clip_command(tracks)

    def test_the_core_is_encoded_from_the_truehd_on_a_pid_of_its_own(self) -> None:
        command = self.command(
            _ClipTrack(1, "ac3", 6),
            _ClipTrack(2, "copy", 8, core=(6, 640_000)),
            _ClipTrack(3, "copy", 2, core=(2, 192_000)),
        )
        # the start of each core cut by the priming of the AC-3 encoder: it starts with its TrueHD
        assert option(command, "-filter_complex").endswith(
            "[0:1]apad[a0];[0:2]aresample=48000,atrim=start_sample=256[c0];"
            "[0:3]aresample=48000,atrim=start_sample=256[c1]"
        )
        maps = [command[at + 1] for at, word in enumerate(command) if word == "-map"]
        assert maps[1:] == ["[a0]", "0:2", "0:3", "[c0]", "[c1]"]  # after the picture
        assert contains(command, "-c:a:1", "copy") and contains(command, "-c:a:2", "copy")
        assert option(command, "-c:a:3") == option(command, "-c:a:4") == "ac3"
        assert option(command, "-ac:a:3") == "6" and option(command, "-ac:a:4") == "2"
        assert option(command, "-b:a:3").startswith("640")
        # the cores are the last streams, at the PIDs that are folded into their tracks
        assert contains(command, "-streamid", f"4:{CORE_PID + 1}")
        assert contains(command, "-streamid", f"5:{CORE_PID + 2}")
        assert option(command, "-pes_payload_size") == "0"  # one frame of sound a PES
        assert command[-1] == "out.m2ts"

    def test_without_a_truehd_the_command_is_as_it_was(self) -> None:
        command = self.command(_ClipTrack(1, "ac3", 2), _ClipTrack(2, "copy", 6))
        assert "-pes_payload_size" not in command and "null" not in command

    def test_the_truehd_of_a_copied_core_is_read_to_nothing(self) -> None:
        command = self.command(_ClipTrack(3, "copy", 6, companion=2))
        at = command.index("null")
        assert command[at - 7 : at + 2] == [
            "-map", "0:2", "-c", "copy", "-t", "59.500", "-f", "null", "-",
        ]  # fmt: skip
        assert command.index("null") < command.index("-map", at)  # an output of its own
        assert contains(command, "-map", "0:3") and command[-1] == "out.m2ts"

    def test_the_truehd_that_is_on_the_disc_too_is_not_read_twice(self) -> None:
        command = self.command(
            _ClipTrack(2, "copy", 8, core=(6, 640_000)), _ClipTrack(3, "copy", 6, companion=2)
        )
        assert "null" not in command


class TestTheWriter:
    @pytest.fixture
    def folded(
        self, fake_kit: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> list[tuple[str, dict[int, int]]]:
        calls: list[tuple[str, dict[int, int]]] = []

        def interleave(
            clip: Path, cores: Mapping[int, int], on_fraction: Callable[[float], None] | None = None
        ) -> None:
            calls.append((clip.name, dict(cores)))
            if on_fraction is not None:
                on_fraction(1.0)

        monkeypatch.setattr(bdmvkit_writer, "interleave", interleave)
        # the real one completes the real bdmvkit (test_truehd.py)
        monkeypatch.setattr(bdmvkit_writer, "truehd_tracks", nullcontext)
        return calls

    def test_the_cores_are_folded_into_their_tracks_before_the_disc_gets_the_clip(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        folded: list[tuple[str, dict[int, int]]],
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), audio=SOURCES)
        plan = with_sound(prepared, AudioPlan(stream_index=1, channels=2), TRUEHD_7_1, TRUEHD_2_0)
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert folded == [("title01.m2ts", {CORE_PID + 1: 0x1101, CORE_PID + 2: 0x1102})]
        film, _ = FakeDisc.instances[0].titles
        assert film["audio"] == [("ac3", 2, "und"), ("truehd", 8, "eng"), ("truehd", 2, "ger")]

    def test_a_core_of_a_blu_ray_is_read_with_its_truehd(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        monkeypatch: pytest.MonkeyPatch,
        folded: list[tuple[str, dict[int, int]]],
    ) -> None:
        core = AudioStreamInfo(index=4, codec="ac3", channels=6, bit_rate=640_000)
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), audio=[*SOURCES, core])
        monkeypatch.setattr(bdmvkit_writer, "truehd_cores", lambda source, info: {4: 2})
        plan = with_sound(prepared, AudioPlan(channels=6, stream_index=4, copy=True))
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert contains(fake_kit.encodes[0]["command"], "-map", "0:2", "-c", "copy")
        assert folded == []  # no TrueHD on the disc

    @pytest.mark.parametrize("copy", [False, True], ids=["encoded", "video copied"])
    def test_the_bar_goes_forward_through_the_folding(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        folded: list[tuple[str, dict[int, int]]],
        monkeypatch: pytest.MonkeyPatch,
        avc: SimpleNamespace,
        tmp_path: Path,
        copy: bool,
    ) -> None:
        def interleave(clip: Path, cores: Mapping[int, int], on_fraction: object = None) -> None:
            folded.append((clip.name, dict(cores)))
            assert callable(on_fraction)
            for fraction in (0.0, 0.5, 1.0):
                on_fraction(fraction)

        monkeypatch.setattr(bdmvkit_writer, "interleave", interleave)
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=4.0, audio=SOURCES)
        fake_kit.copied_video = copied_video(avc, tmp_path)
        plan = with_sound(prepared, TRUEHD_7_1)
        film, bonus = plan.titles
        film = dataclasses.replace(film, copy_video=copy, chapters=(0.0, 2.1))
        plan = dataclasses.replace(plan, titles=(film, bonus))
        seen: list[tuple[str, float]] = []
        BdmvkitWriter().write(
            plan, prepared.assets, prepared.out, progress=lambda m, f: seen.append((m, f))
        )
        assert folded == [("title01.m2ts", {CORE_PID: 0x1100})]
        fractions = [fraction for _, fraction in seen]
        assert fractions == sorted(fractions)
        fold = [fraction for text, fraction in seen if text.startswith("Assemblage du TrueHD")]
        assert fold[-1] > fold[0]  # the bar moves while the clip is folded

    def test_a_clip_that_cannot_be_folded_says_so(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        monkeypatch: pytest.MonkeyPatch,
        folded: list[tuple[str, dict[int, int]]],
    ) -> None:
        def interleave(clip: Path, cores: Mapping[int, int], on_fraction: object = None) -> None:
            raise TrueHdError("a PES of TrueHD is cut short")

        monkeypatch.setattr(bdmvkit_writer, "interleave", interleave)
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), audio=SOURCES)
        plan = with_sound(prepared, TRUEHD_7_1)
        with pytest.raises(BackendError, match="Assemblage du TrueHD de « Film » impossible"):
            BdmvkitWriter().write(plan, prepared.assets, prepared.out)


class TestTheRoomOfTheFolding:
    """While a clip is folded, it is written a second time beside itself."""

    def test_none_without_a_truehd(self, prepared: Prepared) -> None:
        assert fold_room(sized(prepared.plan, (AudioPlan(stream_index=1),), 3600.0, 600.0)) == 0

    def test_that_of_the_largest_movie_that_keeps_one(self, prepared: Prepared) -> None:
        plan = sized(prepared.plan, (TRUEHD_7_1,), 3600.0, 600.0)
        film, bonus = plan.titles
        quiet = dataclasses.replace(film, audio=(AudioPlan(stream_index=1),))
        short_only = dataclasses.replace(plan, titles=(quiet, bonus))
        assert 0 < fold_room(short_only) < fold_room(plan)
        bound = BdmvkitWriter().size_bound(plan)
        assert bound is not None and fold_room(plan) < bound

    def test_fitted_to_the_disc_the_clip_is_no_bigger_than_the_disc(
        self, prepared: Prepared
    ) -> None:
        plan = sized(prepared.plan, (TRUEHD_7_1,), 3600.0, 3600.0)
        fitted = dataclasses.replace(plan, video_quality=VideoQuality.FIT)
        assert 0 < fold_room(fitted) < fold_room(plan)
        assert fold_room(fitted) < 25_000_000_000
