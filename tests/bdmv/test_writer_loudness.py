"""The loudness of the disc in the writer (since 1.3.0): which sounds are measured, the gain in the
command of each clip, what is said of a sound that cannot be brought to the level, the cache,
cancellation, and that a disc without the setting is written as it was (the share of the progress
is in ``test_writer_loudness_progress.py``, the music of the menus in
``test_writer_loudness_music.py``).

The meter is simulated (``fake_loudness``) and so is ffmpeg: the commands that the writer builds
are checked as text, a few of them with the real functions of the pinned ``bdmvkit``. The real
disc, measured by a meter of its own, is in ``tests/integration/test_loudness.py``.
"""

from __future__ import annotations

import dataclasses
import math
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.backend import WriteOptions
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter, _ClipTrack
from bdstyler.bdmv.plan import AudioPlan, DiscPlan, audio_plan_for
from bdstyler.bdmv.writer_loudness import measure_share
from bdstyler.core.pipeline import CompileSettings, Outcome, execute, prepare
from bdstyler.encoders.loudness import Loudness, LoudnessError
from bdstyler.models import FPS_25, AudioStreamInfo, FieldOrder, VideoFormat
from bdstyler.tasks import BackendUnavailableError, OperationCancelled

from . import disc_720_support
from .clip_support import FPS, command_for, graph_of
from .test_writer_audio_keep import DTS_MA, LPCM_5_1, SOURCES
from .writer_support import (
    FakeDisc,
    FakeLoudness,
    Prepared,
    copied_video,
    disc_720_of,
    media,
    option,
    real_clip_command,
    with_sound,
)

#: The gain that ``QUIET`` takes to reach -23 LUFS, as the writer writes it.
GAIN = "volume=11.24dB"
FILM, BONUS = "film.mkv", "bonus.mkv"
#: The sound of the second movie of ``prepared`` before anything is changed: its first track.
BONUS_SOUND = AudioPlan(stream_index=None)


def levelled(plan: DiscPlan) -> DiscPlan:
    """``plan`` as a disc whose loudness is brought to the level (``normalize_loudness``)."""
    return dataclasses.replace(plan, normalize_loudness=True)


def write(plan: DiscPlan, prepared: Prepared, **kwargs: object) -> SimpleNamespace:
    """Writes ``plan``; ``warnings`` of the result."""
    result = BdmvkitWriter().write(plan, prepared.assets, prepared.out, **kwargs)  # type: ignore[arg-type]
    return SimpleNamespace(warnings=result.warnings)


def filters(fake_kit: SimpleNamespace) -> list[str]:
    """The ``-filter_complex`` of each command that ran, the audio chains that follow the picture's
    (up to the first ``[v]``): what is padded, and with what gain.
    """
    graphs = [option(call["command"], "-filter_complex") for call in fake_kit.encodes]
    return [graph.split("[v]", 1)[-1].lstrip(";") for graph in graphs]


def calls(meter: FakeLoudness) -> list[tuple[str, int | None, int, float | None]]:
    """What was measured: (file, stream, channels, seconds)."""
    return [(c.source.name, c.stream, c.channels, c.duration_s) for c in meter.calls]


@pytest.fixture
def three(
    fake_kit: SimpleNamespace, prepared: Prepared, avc: SimpleNamespace, tmp_path: Path
) -> DiscPlan:
    """A disc of three movies, with every kind of sound a clip can hold: the copied video of a
    movie (its AC-3 converted, another copied), a movie encoded with an LPCM track and an AC-3 one
    at 384 kbit/s, and a movie whose file has no sound (a silence is made up).
    """
    extra = tmp_path / "media" / "extra.mkv"
    extra.write_bytes(b"x")
    fake_kit.media[FILM] = media(Path(FILM), seconds=4.0, audio=SOURCES)
    fake_kit.media[BONUS] = media(Path(BONUS), seconds=600.0, audio=SOURCES)
    fake_kit.media["extra.mkv"] = media(Path("extra.mkv"), seconds=60.0, audio=())
    fake_kit.copied_video = copied_video(avc, tmp_path)
    film, bonus = prepared.plan.titles
    film = dataclasses.replace(
        film,
        copy_video=True,
        chapters=(0.0, 2.1),
        audio=(AudioPlan(stream_index=1), AudioPlan(codec="ac3", copy=True, stream_index=1)),
    )
    bonus = dataclasses.replace(
        bonus, audio=(LPCM_5_1, AudioPlan(stream_index=1, bit_rate=384_000))
    )
    silent = dataclasses.replace(
        bonus,
        number=3,
        source_id="extra",
        name="Extra",
        source=extra,
        chapters=(0.0,),
        audio=(AudioPlan(),),
    )
    return dataclasses.replace(prepared.plan, titles=(film, bonus, silent))


def text(fake_kit: SimpleNamespace, root: Path) -> list[str]:
    """The ffmpeg commands that ran, as text, the folder of the test written ``<T>``."""
    return [
        " ".join(call["command"]).replace(str(root), "<T>").replace("\\", "/")
        for call in fake_kit.encodes
    ]


# --------------------------------------------------------------------------- #
class TestADiscWithoutTheSettingIsWrittenAsItWas:
    """Pinned as written by the release before the loudness could be set (and compared with the
    real ``bdmvkit`` on 42 runs, byte for byte: the notes of the change)."""

    def test_the_commands_of_a_disc_of_three_movies(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        three: DiscPlan,
        tmp_path: Path,
    ) -> None:
        options = WriteOptions(work_dir=tmp_path / "work", keep_work_dir=True)
        write(three, prepared, options=options)
        square = (
            "scale=w='if(eq(sar,1),iw,min(1920,max(2,2*round(1080*dar/2))))'"
            ":h='if(eq(sar,1),ih,min(1080,max(2,2*round(1920/dar/2))))',setsar=1"
        )
        picture = f"[0:0]{square},fit=24000/1001[v]"
        encoded = (
            "-c:v x264 -preset medium -crf 19 -maxrate {rate} -keys  {sound} -streamid 0:4113 "
            "-streamid 1:4352 {pids}-metadata service_name=BDStyler -t {seconds}.000 -f mpegts "
            "-mpegts_m2ts_mode 1 -mpegts_pmt_start_pid 256 <T>/work/title0{number}.m2ts"
        )
        head = "/fake/ffmpeg -hide_banner -nostdin -v error -y -i <T>/media/"
        assert text(fake_kit, tmp_path) == [
            f"{head}film.mkv -filter_complex [0:1]apad[a0] -map 0:0 -map [a0] -map 0:1 "
            "-c:v copy -c:a:0 ac3 -ac:a:0 2 -c:a:1 copy -ac:a:1 2 -streamid 0:4113 "
            "-streamid 1:4352 -streamid 2:4353 -metadata service_name=BDStyler -t 4.000 "
            "-f mpegts -mpegts_m2ts_mode 1 -mpegts_pmt_start_pid 256 <T>/work/title01.m2ts",
            f"{head}bonus.mkv -filter_complex {picture};[0:3]apad[a0];[0:1]apad[a1] "
            "-map [v] -map [a0] -map [a1] "
            + encoded.format(
                rate=30236444,
                sound="-c:a:0 pcm_bluray -sample_fmt:a:0 s32 -ar:a:0 96000 "
                "-c:a:1 ac3 -b:a:1 384000 -ac:a:1 2",
                pids="-streamid 2:4353 ",
                seconds=600,
                number=2,
            ),
            f"{head}extra.mkv -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=48000 "
            f"-filter_complex {picture} -map [v] -map 1:a:0 "
            + encoded.format(
                rate=40000000, sound="-c:a:0 ac3 -ac:a:0 2", pids="", seconds=60, number=3
            ),
        ]
        assert fake_loudness.calls == []

    def test_a_disc_without_the_setting_never_reads_a_sound(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        write(prepared.plan, prepared, options=WriteOptions(draft=True))
        assert fake_loudness.calls == []
        assert all(
            "volume" not in option(c["command"], "-filter_complex") for c in fake_kit.encodes
        )


class TestTheGainIsInTheCommandOfTheClip:
    """With the real functions of the pinned ``bdmvkit``: the gain stands in front of the padding of
    its own track, and nothing else of the command changes, whatever the picture is made of."""

    def test_the_gain_comes_before_the_padding_of_its_track(self) -> None:
        command = real_clip_command((_ClipTrack(1, "ac3", 2, gain_db=11.24),))
        assert option(command, "-filter_complex").endswith(f"[0:1]{GAIN},apad[a0]")

    def test_no_gain_is_not_a_gain_of_zero(self) -> None:
        """``None`` is "none" (nothing before the padding); ``0.0`` is a gain like another."""
        none = real_clip_command((_ClipTrack(1, "ac3", 2),))
        zero = real_clip_command((_ClipTrack(1, "ac3", 2, gain_db=0.0),))
        assert option(none, "-filter_complex").endswith("[0:1]apad[a0]")
        assert option(zero, "-filter_complex").endswith("[0:1]volume=0.00dB,apad[a0]")

    def test_a_negative_gain_is_written_with_its_sign(self) -> None:
        command = real_clip_command((_ClipTrack(1, "ac3", 2, gain_db=-10.0),))
        assert option(command, "-filter_complex").endswith("[0:1]volume=-10.00dB,apad[a0]")

    def test_each_track_has_the_gain_of_its_own_measure(self) -> None:
        tracks = (
            _ClipTrack(1, "ac3", 2, gain_db=3.5),
            _ClipTrack(2, "ac3", 6),
            _ClipTrack(3, "ac3", 2, gain_db=-4.0),
            _ClipTrack(None, "ac3", 2),
        )
        graph = option(real_clip_command(tracks), "-filter_complex")
        assert graph.endswith(
            "[0:1]volume=3.50dB,apad[a0];[0:2]apad[a1];[0:3]volume=-4.00dB,apad[a2]"
        )

    def test_a_copied_track_is_given_nothing(self) -> None:
        command = real_clip_command((_ClipTrack(1, "copy", 6, gain_db=5.0),))
        assert "volume" not in " ".join(command)

    @pytest.mark.parametrize(
        "picture",
        [
            {},
            {"deinterlace": True},
            {"field_coding": FieldOrder.BFF, "fps": FPS["25"]},
            {"field_coding": FieldOrder.TFF, "fields_built": True, "fps": FPS["29.97"]},
            {"frame_pick": 2},
            {"copy": True},
            {"draft": True},
            {"high": True},
            {"video_bps": 20_000_000},
            {"video_format": VideoFormat.HD_720},
        ],
        ids=lambda picture: ",".join(f"{key}" for key in picture) or "plain",
    )
    def test_nothing_else_of_the_command_changes(self, picture: dict[str, object]) -> None:
        plain = command_for(tracks=(_ClipTrack(1, "ac3", 2), _ClipTrack(2, "ac3", 6)), **picture)  # type: ignore[arg-type]
        gained = command_for(
            tracks=(_ClipTrack(1, "ac3", 2, gain_db=11.24), _ClipTrack(2, "ac3", 6, gain_db=-1.5)),
            **picture,  # type: ignore[arg-type]
        )
        assert graph_of(gained).endswith(f"[0:1]{GAIN},apad[a0];[0:2]volume=-1.50dB,apad[a1]")
        undone = graph_of(gained).replace(f"{GAIN},", "").replace("volume=-1.50dB,", "")
        assert [undone if c == graph_of(gained) else c for c in gained] == plain

    def test_the_gain_does_not_depend_on_the_locale(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import locale

        monkeypatch.setattr(locale, "setlocale", lambda *a: "fr_FR.UTF-8")
        command = real_clip_command((_ClipTrack(1, "ac3", 2, gain_db=1.5),))
        assert option(command, "-filter_complex").endswith("[0:1]volume=1.50dB,apad[a0]")


class TestWhichSoundsAreMeasured:
    def test_only_what_the_clip_encodes_in_ac3_is_measured_and_gained(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_kit.media[FILM] = media(Path(FILM), seconds=1800.0, audio=SOURCES)
        plan = with_sound(
            prepared,
            AudioPlan(stream_index=1),  # converted
            AudioPlan(codec="ac3", copy=True, stream_index=1),  # copied
            DTS_MA,  # kept
            LPCM_5_1,  # kept
            AudioPlan(stream_index=1, channels=6),  # converted to 5.1: its own layout
        )
        write(levelled(plan), prepared)
        assert calls(fake_loudness) == [
            (FILM, 1, 2, 1800.0),
            (FILM, 1, 6, 1800.0),
            (BONUS, 1, 2, 600.0),  # the first track of the file
        ]
        film, bonus = filters(fake_kit)
        assert film == f"[0:1]{GAIN},apad[a0];[0:3]apad[a3];[0:1]{GAIN},apad[a4]"
        assert bonus == f"[0:1]{GAIN},apad[a0]"

    def test_the_core_of_a_truehd_is_measured_with_it(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """The AC-3 core of a Blu-ray stream, read alone, can give nothing to the meter."""
        monkeypatch.setattr(bdmvkit_writer, "truehd_cores", lambda source, info: {2: 1})
        fake_kit.media[FILM] = media(Path(FILM), seconds=1800.0, audio=(1, 2))
        write(levelled(with_sound(prepared, AudioPlan(stream_index=2, channels=6))), prepared)
        measured = [(c.stream, c.companion) for c in fake_loudness.calls if c.source.name == FILM]
        assert measured == [(2, 1)]

    def test_a_silence_made_up_for_a_file_without_sound_is_not(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_kit.media[BONUS] = media(Path(BONUS), seconds=600.0, audio=())
        write(levelled(prepared.plan), prepared)
        assert [name for name, *_ in calls(fake_loudness)] == [FILM]
        assert "volume" not in option(fake_kit.encodes[1]["command"], "-filter_complex")

    def test_the_encoded_sound_of_a_copied_video_is_measured_and_gained(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        three: DiscPlan,
        tmp_path: Path,
    ) -> None:
        write(levelled(three), prepared)
        assert calls(fake_loudness) == [
            (FILM, 1, 2, 4.0),
            (BONUS, 1, 2, 600.0),
        ]
        copy = fake_kit.encodes[0]["command"]
        assert option(copy, "-c:v") == "copy"
        assert option(copy, "-filter_complex") == f"[0:1]{GAIN},apad[a0]"  # the sound alone

    def test_a_copy_of_the_video_that_is_refused_keeps_the_gains_of_its_sound(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        three: DiscPlan,
        avc: SimpleNamespace,
        tmp_path: Path,
    ) -> None:
        fake_kit.copied_video = copied_video(avc, tmp_path, idr=False)
        result = write(levelled(three), prepared)
        copied, encoded = fake_kit.encodes[0]["command"], fake_kit.encodes[1]["command"]
        assert option(copied, "-c:v") == "copy" and option(encoded, "-c:v") == "x264"
        assert option(encoded, "-filter_complex").endswith(f"[0:1]{GAIN},apad[a0]")
        assert len(calls(fake_loudness)) == 2  # not measured again for the second try
        assert "copie de la vidéo refusée" in result.warnings[0]

    @pytest.mark.parametrize(
        ("channels", "written"),
        [(3, 2), (4, 2), (5, 2), (6, 6), (7, 6), (8, 6)],
    )
    def test_a_source_is_measured_as_the_layout_the_disc_writes_it_as(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        channels: int,
        written: int,
    ) -> None:
        source = AudioStreamInfo(index=1, codec="aac", channels=channels)
        sound = audio_plan_for(source, "eng", 1)
        assert sound.channels == written
        write(levelled(with_sound(prepared, sound)), prepared)
        assert calls(fake_loudness)[0] == (FILM, 1, written, 1800.0)
        assert option(fake_kit.encodes[0]["command"], "-ac:a:0") == str(written)

    @pytest.mark.parametrize("channels", [1, 2, 6])
    def test_the_channels_of_the_track_are_the_ones_measured(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        channels: int,
    ) -> None:
        write(
            levelled(with_sound(prepared, AudioPlan(stream_index=1, channels=channels))), prepared
        )
        assert calls(fake_loudness)[0][2] == channels

    def test_a_720_disc_is_measured_and_gained(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        disc_720_support.install(monkeypatch)
        plan = levelled(disc_720_of(prepared.plan))
        write(plan, prepared)
        assert [name for name, *_ in calls(fake_loudness)] == [FILM, BONUS]
        assert all(
            f.endswith(f"[0:{s}]{GAIN},apad[a0]")
            for f, s in zip(filters(fake_kit), (2, 1), strict=True)
        )
        assert FakeDisc.instances[0].titles  # the façade was filled, the disc written below it

    def test_a_title_whose_fields_are_kept_is_measured_and_gained(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # the simulated x264 settings declare no fields: the picture is not what this is about
        monkeypatch.setattr(bdmvkit_writer, "coding_args", lambda video, title: video)
        film, bonus = prepared.plan.titles
        film = dataclasses.replace(film, field_coding=FieldOrder.TFF)
        plan = dataclasses.replace(prepared.plan, frame_rate=FPS_25, titles=(film, bonus))
        write(levelled(plan), prepared)
        assert calls(fake_loudness)[0][0] == FILM
        assert f"{GAIN},apad[a0]" in filters(fake_kit)[0]


class TestEachSoundIsMeasuredOnce:
    def test_two_movies_that_carry_the_same_stream_of_a_file_measure_it_once(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        film, bonus = prepared.plan.titles
        sound = (AudioPlan(stream_index=2),)
        plan = dataclasses.replace(
            prepared.plan,
            titles=(
                dataclasses.replace(film, audio=sound),
                dataclasses.replace(bonus, audio=sound, source=film.source),
            ),
        )
        write(levelled(plan), prepared)
        assert calls(fake_loudness) == [(FILM, 2, 2, 1800.0)]
        assert filters(fake_kit) == [f"[0:2]{GAIN},apad[a0]"] * 2  # both have their gain

    def test_the_measure_of_a_shared_stream_is_announced_under_the_first_movie(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        film, bonus = prepared.plan.titles
        sound = (AudioPlan(stream_index=2),)
        plan = dataclasses.replace(
            prepared.plan,
            titles=(
                dataclasses.replace(film, audio=sound),
                dataclasses.replace(bonus, audio=sound, source=film.source),
            ),
        )
        seen: list[str] = []
        write(levelled(plan), prepared, progress=lambda message, _: seen.append(message))
        measures = [m for m in dict.fromkeys(seen) if m.startswith("Mesure du volume sonore")]
        assert measures == ["Mesure du volume sonore du film 1/2 : Film"]

    def test_the_same_stream_written_as_stereo_and_as_5_1_is_two_measures(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        plan = with_sound(
            prepared, AudioPlan(stream_index=2), AudioPlan(stream_index=2, channels=6)
        )
        write(levelled(plan), prepared)
        assert calls(fake_loudness)[:2] == [(FILM, 2, 2, 1800.0), (FILM, 2, 6, 1800.0)]

    def test_two_tracks_of_one_movie_are_two_measures_with_their_own_gain(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_loudness.answers[(FILM, 1)] = Loudness(-13.0, -1.0, 4.0)  # a loud one: -10 dB
        plan = with_sound(prepared, AudioPlan(stream_index=1), AudioPlan(stream_index=2))
        write(levelled(plan), prepared)
        assert filters(fake_kit)[0] == f"[0:1]volume=-10.00dB,apad[a0];[0:2]{GAIN},apad[a1]"


class TestWhatCannotBeBroughtToTheLevel:
    @pytest.mark.parametrize(
        "silent",
        [
            Loudness(-70.0, -math.inf, 0.0),
            Loudness(-math.inf, -math.inf, 0.0),
            Loudness(-70.0, -4.0, 0),
        ],
        ids=["silence", "no level", "too faint"],
    )
    def test_a_sound_that_cannot_be_measured_is_left_as_it_is_and_the_notice_names_it(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        silent: Loudness,
    ) -> None:
        fake_loudness.answers[(FILM, 2)] = silent
        result = write(levelled(prepared.plan), prepared)
        film, bonus = filters(fake_kit)
        assert film == "[0:2]apad[a0]" and bonus == f"[0:1]{GAIN},apad[a0]"
        assert result.warnings == (
            "Le volume de la piste audio 1 de « Film » n'est pas réglé : elle est muette, ou "
            "trop faible ou trop courte pour être mesurée ; le son est encodé sans réglage, à son "
            "niveau d'origine.",
        )

    def test_an_ac3_that_the_setting_encodes_again_stays_encoded_and_the_notice_says_so(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        """The plan has announced it before the first measure: the copy is replaced by an encoding
        whatever the measure finds, and "written as it is" would have said the copy was kept."""
        fake_kit.media[FILM] = media(Path(FILM), audio=SOURCES)
        forced = audio_plan_for(SOURCES[0], "eng", 1, normalize=True)
        assert not forced.copy and forced.stream_index == 1  # a disc without the setting copies it
        fake_loudness.answers[(FILM, 1)] = Loudness(-70.0, -math.inf, 0.0)
        result = write(levelled(with_sound(prepared, forced)), prepared)
        command = fake_kit.encodes[0]["command"]
        assert filters(fake_kit)[0] == "[0:1]apad[a0]"
        assert option(command, "-c:a:0") == "ac3"  # not "copy"
        assert [c.stream for c in fake_loudness.calls] == [1, 1]  # the film's sound, the bonus's
        (notice,) = result.warnings
        assert "le son est encodé sans réglage" in notice
        assert "tel quel" not in notice

    def test_a_sound_that_ffmpeg_cannot_read_says_why_and_the_disc_is_written(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_loudness.answers[(BONUS, 1)] = LoudnessError(
            "ffmpeg s'est arrêté en erreur (code 1) : Invalid data found"
        )
        result = write(levelled(prepared.plan), prepared)
        assert filters(fake_kit)[1] == "[0:1]apad[a0]"
        assert result.warnings == (
            "Le volume de la piste audio 1 de « Bonus » n'est pas réglé : ffmpeg s'est arrêté "
            "en erreur (code 1) : Invalid data found ; le son est encodé sans réglage, à son "
            "niveau d'origine.",
        )
        assert (prepared.out / "BDMV" / "index.bdmv").is_file()

    def test_a_stream_shared_by_two_movies_that_cannot_be_read_is_said_for_each(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_loudness.default = LoudnessError("illisible")
        film, bonus = prepared.plan.titles
        sound = (AudioPlan(stream_index=2),)
        plan = dataclasses.replace(
            prepared.plan,
            titles=(
                dataclasses.replace(film, audio=sound),
                dataclasses.replace(bonus, audio=sound, source=film.source),
            ),
        )
        result = write(levelled(plan), prepared)
        assert len(fake_loudness.calls) == 1
        assert [("« Film »" in w, "« Bonus »" in w) for w in result.warnings] == [
            (True, False),
            (False, True),
        ]

    def test_a_peak_that_stops_the_gain_is_said_and_the_gain_that_fits_is_written(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_loudness.answers[(FILM, 2)] = Loudness(-29.05, -5.99, 3.0)
        result = write(levelled(prepared.plan), prepared)
        assert filters(fake_kit)[0] == "[0:2]volume=3.99dB,apad[a0]"
        assert result.warnings == (
            "Le volume de la piste audio 1 de « Film » est réglé à -25.1 LUFS et non à -23 : "
            "un gain plus grand ferait dépasser -2 dBTP à ses crêtes.",
        )

    def test_a_sound_too_faint_to_be_raised_to_the_level_is_raised_as_far_as_allowed(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_loudness.answers[(BONUS, 1)] = Loudness(-60.0, -50.0, 1.0)
        result = write(levelled(prepared.plan), prepared)
        assert filters(fake_kit)[1] == "[0:1]volume=30.00dB,apad[a0]"
        assert result.warnings == (
            "Le volume de la piste audio 1 de « Bonus » est réglé à -30.0 LUFS et non à -23 : "
            "ce son est si faible qu'il ne serait relevé que de 30 dB au plus.",
        )

    def test_a_sound_already_at_the_level_has_no_filter_and_no_notice(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_loudness.default = Loudness(-23.002, -9.0, 3.0)
        result = write(levelled(prepared.plan), prepared)
        assert filters(fake_kit) == ["[0:2]apad[a0]", "[0:1]apad[a0]"]
        assert result.warnings == ()

    def test_a_sound_that_is_a_little_off_target_is_gained_without_a_word(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_loudness.default = Loudness(-23.4, -3.0, 3.0)  # the peak leaves 0.4 LU: under 0.5
        result = write(levelled(prepared.plan), prepared)
        assert filters(fake_kit)[0] == "[0:2]volume=0.40dB,apad[a0]"
        assert result.warnings == ()

    def test_the_notices_come_after_the_draft_warning_and_the_notes_of_the_copies(
        self,
        fake_kit: SimpleNamespace,
        fake_loudness: FakeLoudness,
        prepared: Prepared,
        three: DiscPlan,
    ) -> None:
        fake_loudness.answers[(BONUS, 1)] = Loudness(-70.0, -math.inf, 0.0)
        result = write(levelled(three), prepared, options=WriteOptions(draft=True))
        assert [w[:24] for w in result.warnings] == [
            "Mode brouillon : vidéo e",
            "« Film » : vidéo copiée ",
            "Le volume de la piste au",
        ]
        assert "piste audio 2 de « Bonus »" in result.warnings[2]


class TestAMeasureThatStopsTheWriting:
    def test_a_ffmpeg_that_cannot_measure_stops_everything_before_a_clip_is_encoded(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_loudness.default = BackendUnavailableError("le filtre « ebur128 » lui manque")
        with pytest.raises(BackendUnavailableError, match="ebur128"):
            write(levelled(prepared.plan), prepared)
        assert fake_kit.encodes == [] and FakeDisc.instances == []
        assert not prepared.out.exists()

    def test_a_cancellation_in_the_middle_of_a_measure_leaves_nothing(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_loudness.default = OperationCancelled()
        with pytest.raises(OperationCancelled):
            write(levelled(prepared.plan), prepared)
        assert fake_kit.encodes == [] and FakeDisc.instances == [] and not prepared.out.exists()

    def test_the_cancel_check_stops_the_measure_in_progress(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        """What the meter is given is the check of the task, so that ffmpeg is stopped."""
        asked = {"stop": False}
        fake_loudness.after = lambda call: asked.update(stop=True)
        with pytest.raises(OperationCancelled):
            write(levelled(prepared.plan), prepared, cancel=lambda: asked["stop"])
        assert len(fake_loudness.calls) == 1  # the second movie is not measured
        assert fake_kit.encodes == [] and not prepared.out.exists()

    def test_the_meter_runs_the_ffmpeg_of_the_writer_and_is_given_the_check_of_the_task(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        def cancel() -> bool:
            return False

        write(levelled(prepared.plan), prepared, cancel=cancel)
        assert {call.ffmpeg for call in fake_loudness.calls} == {"/fake/ffmpeg"}
        assert len(fake_loudness.calls) == 2
        assert all(call.cancel is not None for call in fake_loudness.calls)
        assert all(call.cancel() is False for call in fake_loudness.calls if call.cancel)

    def test_the_meter_is_given_the_check_and_the_progress_of_the_task(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        seen: list[tuple[str, float]] = []
        write(
            levelled(prepared.plan),
            prepared,
            progress=lambda message, fraction: seen.append((message, fraction)),
        )
        measures = [f for m, f in seen if m.startswith("Mesure du volume")]
        assert len(measures) == 6  # a report at the start of each measure, and the meter's two


def reports(plan: DiscPlan, prepared: Prepared) -> list[tuple[str, float]]:
    """The messages and fractions of the progress while ``plan`` is written, without those of the
    clips' last steps (the analysis of their PCR, the rewriting of their ATS)."""
    seen: list[tuple[str, float]] = []
    write(plan, prepared, progress=lambda message, fraction: seen.append((message, fraction)))
    return [report for report in seen if not report[0].startswith(("Analyse des P", "Réécr"))]


def test_a_copy_still_weighs_a_tenth_of_an_encoding(
    fake_kit: SimpleNamespace,
    fake_loudness: FakeLoudness,
    prepared: Prepared,
    three: DiscPlan,
) -> None:
    seen = reports(levelled(three), prepared)
    lead = measure_share(0.8, 4.0 * 0.1 + 600.0 + 60.0, 4.0 + 600.0)
    copy = [f for m, f in seen if m.startswith(("Copie de la vidéo", "Examen"))]
    assert copy[0] == pytest.approx(lead)
    # 4 s copied at a tenth of the cost, beside 660 s encoded, in what the measure leaves
    assert max(copy) == pytest.approx(lead + (0.8 - lead) * 0.4 / 660.4)
    assert max(f for m, f in seen if m.startswith("Encodage")) == pytest.approx(0.8)


def test_a_refused_copy_is_encoded_in_what_the_measure_and_the_copies_left_of_the_bar(
    fake_kit: SimpleNamespace,
    fake_loudness: FakeLoudness,
    prepared: Prepared,
    three: DiscPlan,
    avc: SimpleNamespace,
    tmp_path: Path,
) -> None:
    """The film's copy is refused once examined. Its encoding was not in the plan of the bar: what
    is left of it, after the measures and the copy, is shared again from there."""
    fake_kit.copied_video = copied_video(avc, tmp_path, idr=False)
    seen = reports(levelled(three), prepared)
    fractions = [f for _, f in seen]
    assert fractions == sorted(fractions) and seen[-1] == ("Dossier BDMV terminé", 1.0)
    lead = measure_share(0.8, 4.0 * 0.1 + 600.0 + 60.0, 4.0 + 600.0)
    refused = lead + (0.8 - lead) * 0.4 / 660.4  # the film's copy, at a tenth of the cost
    # The encodings (the bonus's 600 s, the extra's 60 s and the film's 4 s) and what comes after
    # the clips, at the cost it had in the plan (a fifth of the bar for 660.4), share what is left.
    after = 0.2 * 660.4 / (0.8 - lead)
    scale = (1 - refused) * 664.0 / (664.0 + after)
    film = [f for m, f in seen if m == "Encodage du film 1/3 : Film"]
    assert film == pytest.approx([refused, refused + scale * 2 / 664, refused + scale * 4 / 664])
    end = refused + scale
    assert end > 0.8  # the clips took the 80 % that they had, the encoding needs more
    assert max(f for m, f in seen if m.startswith("Encodage")) == pytest.approx(end)
    (writing,) = [f for m, f in seen if m.startswith("Écriture du disque")]
    assert writing == pytest.approx(end)


class TestThroughThePipeline:
    def test_the_notices_reach_the_report_of_the_compilation(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        fake_loudness.answers[(FILM, 2)] = Loudness(-70.0, -math.inf, 0.0)
        project = prepared.project
        project.disc.normalize_loudness = True
        job = prepare(
            project,
            CompileSettings(disc_dir=prepared.out),
            render_assets=lambda _project, _plan, folder: shutil.copytree(
                prepared.assets, folder, dirs_exist_ok=True
            ),
            writer=BdmvkitWriter(),
        )
        assert job.plan.normalize_loudness
        report = execute(job)
        assert report.outcome is Outcome.SUCCEEDED, report.message
        assert [w for w in report.warnings if "volume" in w] == [
            "Le volume de la piste audio 1 de « Film » n'est pas réglé : elle est muette, ou "
            "trop faible ou trop courte pour être mesurée ; le son est encodé sans réglage, à son "
            "niveau d'origine."
        ]
        assert [c.stream for c in fake_loudness.calls] == [2, 1]

    def test_a_project_without_the_setting_measures_nothing(
        self, fake_kit: SimpleNamespace, fake_loudness: FakeLoudness, prepared: Prepared
    ) -> None:
        job = prepare(
            prepared.project,
            CompileSettings(disc_dir=prepared.out),
            render_assets=lambda _project, _plan, folder: shutil.copytree(
                prepared.assets, folder, dirs_exist_ok=True
            ),
            writer=BdmvkitWriter(),
        )
        assert not job.plan.normalize_loudness
        assert execute(job).outcome is Outcome.SUCCEEDED
        assert fake_loudness.calls == []


def test_the_writer_and_its_measure_phase_import_no_qt() -> None:
    """The phone compiles with the same code: the writer runs without PySide6."""
    code = (
        "import sys\nsys.modules['PySide6'] = None\n"
        "import bdstyler.bdmv.bdmvkit_writer, bdstyler.bdmv.writer_loudness\n"
        "import bdstyler.bdmv.loudness, bdstyler.encoders.loudness\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=False, timeout=120
    )
    assert done.returncode == 0, done.stderr
