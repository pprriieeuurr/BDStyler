"""A kept sound in the writer (EXPERIMENTAL): the ffmpeg arguments of an LPCM track and of a DTS
copy, what the disc is told, the room that the sound takes from the picture and from the disc,
and the sources that changed since the analysis.
"""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv import bdmvkit_writer
from bdstyler.bdmv.audio_chain import lpcm_bps
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter, _ClipTrack
from bdstyler.bdmv.plan import AudioPlan
from bdstyler.models import AudioStreamInfo, VideoFormat, VideoQuality
from bdstyler.tasks import BackendError

from .test_writer_audio import contains
from .writer_support import FakeDisc, Prepared, media, option, real_clip_command, sized, with_sound

#: The peak rate of a transport stream, less its mux overhead: what a picture shares with its sound.
STREAM_BPS = int(48_000_000 / 1.08)

LPCM_5_1 = AudioPlan(
    codec="lpcm", channels=6, stream_index=3, sample_rate=96_000, bit_depth=24, language="eng"
)
DTS_MA = AudioPlan(
    codec="dtshd_ma", channels=6, stream_index=2, copy=True, source_bps=4_000_000, language="eng"
)
SOURCES = [
    AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000),
    AudioStreamInfo(index=2, codec="dts", profile="DTS-HD MA", channels=6, bit_rate=4_000_000),
    AudioStreamInfo(
        index=3,
        codec="flac",
        channels=6,
        sample_rate=96_000,
        bit_depth=24,
        channel_layout="5.1(side)",
    ),
]


class TestCommandOfAKeptTrack:
    """With the real ``bdmvkit.encode``: the sound goes through it, or around it."""

    def test_an_lpcm_track_is_padded_and_written_by_pcm_bluray_at_its_rate_and_depth(self) -> None:
        command = real_clip_command((_ClipTrack(3, "lpcm", 6, None, 96_000, 24),))
        assert option(command, "-filter_complex").endswith("[0:3]apad[a0]")
        assert contains(command, "-map", "[a0]")
        assert contains(
            command, "-c:a:0", "pcm_bluray", "-sample_fmt:a:0", "s32", "-ar:a:0", "96000"
        )

    def test_a_16_bit_track_has_16_bit_samples(self) -> None:
        command = real_clip_command((_ClipTrack(1, "lpcm", 2, None, 48_000, 16),))
        assert contains(
            command, "-c:a:0", "pcm_bluray", "-sample_fmt:a:0", "s16", "-ar:a:0", "48000"
        )

    @pytest.mark.parametrize("channels", [2, 4, 6, 8])
    def test_no_channel_count_is_forced_on_ffmpeg(self, channels: int) -> None:
        """ffmpeg picks the layout of the output: a count would remix or drop a channel."""
        command = real_clip_command((_ClipTrack(1, "lpcm", channels, None, 48_000, 16),))
        assert not [argument for argument in command if argument.startswith("-ac")]

    def test_a_copied_dts_has_no_filter_no_padding_and_no_rate(self) -> None:
        command = real_clip_command((_ClipTrack(2, "copy", 6),))
        assert "-filter_complex" in command  # the picture's: the sound has none of its own
        assert "apad" not in option(command, "-filter_complex")
        assert contains(command, "-map", "0:2") and contains(command, "-c:a:0", "copy")
        assert not {"-b:a:0", "-ar:a:0", "-sample_fmt:a:0"} & set(command)

    def test_the_tracks_go_in_the_order_of_the_plan_each_on_its_pid(self) -> None:
        command = real_clip_command(
            (
                _ClipTrack(1, "ac3", 2),
                _ClipTrack(2, "copy", 6),
                _ClipTrack(3, "lpcm", 6, None, 96_000, 24),
            )
        )
        assert option(command, "-filter_complex").endswith("[0:1]apad[a0];[0:3]apad[a2]")
        assert command[command.index("-map", command.index("-map") + 2) :][:6] == [
            "-map", "[a0]", "-map", "0:2", "-map", "[a2]",
        ]  # fmt: skip
        sound = command[command.index("-c:a:0") : command.index("-streamid")]
        assert sound == [
            "-c:a:0", "ac3", "-b:a:0", "192000", "-ar:a:0", "48000", "-ac:a:0", "2",
            "-c:a:1", "copy",
            "-c:a:2", "pcm_bluray", "-sample_fmt:a:2", "s32", "-ar:a:2", "96000",
        ]  # fmt: skip
        pids = [command[i + 1] for i, argument in enumerate(command) if argument == "-streamid"]
        assert pids == ["0:4113", "1:4352", "2:4353", "3:4354"]

    def test_silence_beside_a_kept_track_is_still_ac3(self) -> None:
        command = real_clip_command(
            (_ClipTrack(3, "lpcm", 6, None, 48_000, 24), _ClipTrack(None, "ac3", 2))
        )
        assert contains(
            command, "-c:a:1", "ac3", "-b:a:1", "192000", "-ar:a:1", "48000", "-ac:a:1", "2"
        )


class TestPeakOfThePicture:
    """The picture shares the stream with the sound: a kept sound that is heavy lowers its peak."""

    def maxrate(self, *audio: AudioPlan, **options: object) -> int:
        tracks = tuple(_ClipTrack(1, "ac3", 2) for _ in audio)
        return int(option(real_clip_command(tracks, audio=audio, **options), "-maxrate"))  # type: ignore[arg-type]

    def test_a_default_disc_asks_the_peak_it_always_did(self) -> None:
        assert self.maxrate(AudioPlan(), AudioPlan(channels=6)) == 40_000_000
        assert self.maxrate(AudioPlan(channels=6, copy=True), AudioPlan(bit_rate=640_000)) == (
            40_000_000
        )

    def test_a_title_without_sound_in_its_plan_asks_it_too(self) -> None:
        assert self.maxrate() == 40_000_000

    def test_an_lpcm_track_takes_its_rate_from_the_stream(self) -> None:
        assert self.maxrate(LPCM_5_1) == STREAM_BPS - lpcm_bps(6, 96_000, 24) == 30_620_444

    def test_it_counts_every_track_of_the_title(self) -> None:
        assert self.maxrate(LPCM_5_1, AudioPlan(channels=6)) == 30_620_444 - 448_000

    def test_a_dts_core_leaves_the_forty_and_master_audio_does_not(self) -> None:
        core = AudioPlan(codec="dts", channels=6, copy=True)
        assert self.maxrate(core) == 40_000_000  # 1.536 Mbit/s: 42.9 Mbit/s are left
        assert self.maxrate(DTS_MA) == min(40_000_000, STREAM_BPS - 6_000_000)  # 4 Mbit/s: 1.5x
        heavy = dataclasses.replace(DTS_MA, source_bps=None)  # unknown: counted at the bound
        assert self.maxrate(heavy) == STREAM_BPS - 24_500_000

    def test_a_720_disc_follows_the_same_rule(self) -> None:
        tracks = (_ClipTrack(3, "lpcm", 6, None, 96_000, 24),)
        command = real_clip_command(
            tracks,
            audio=(LPCM_5_1,),
            fps=(60000, 1001),
            video_format=VideoFormat.HD_720,
        )
        assert option(command, "-maxrate") == "30620444"

    def test_the_bit_rate_of_a_fitted_picture_may_not_pass_it(self) -> None:
        """bdmvkit refuses a video rate above the peak it is given: the plan asks for none above."""
        tracks = (_ClipTrack(3, "lpcm", 6, None, 96_000, 24),)
        command = real_clip_command(tracks, audio=(LPCM_5_1,), video_bps=30_000_000)
        assert option(command, "-b:v") == "30000000"
        kit = pytest.importorskip("bdmvkit")
        with pytest.raises(kit.BdmvError, match="30620444"):
            real_clip_command(tracks, audio=(LPCM_5_1,), video_bps=31_000_000)


class TestWhatTheDiscIsTold:
    @pytest.fixture
    def written(self, fake_kit: SimpleNamespace, prepared: Prepared) -> SimpleNamespace:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=1800.0, audio=SOURCES)
        plan = with_sound(
            prepared,
            AudioPlan(stream_index=1, channels=2, language="fre"),
            DTS_MA,
            LPCM_5_1,
        )
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        return fake_kit

    def test_each_track_is_declared_as_its_codec_with_its_rate_if_it_is_not_48_khz(
        self, written: SimpleNamespace
    ) -> None:
        film, bonus = FakeDisc.instances[0].titles
        assert film["audio"] == [
            ("ac3", 2, "fre"),
            ("dtshd_ma", 6, "eng"),
            ("lpcm", 6, "eng", 96_000),
        ]
        assert bonus["audio"] == [("ac3", 2, "und")]  # a default title: as it always was

    def test_each_track_is_made_as_the_plan_says(self, written: SimpleNamespace) -> None:
        command = written.encodes[0]["command"]
        assert contains(command, "-map", "0:2") and contains(command, "-c:a:1", "copy")
        assert contains(
            command, "-c:a:2", "pcm_bluray", "-sample_fmt:a:2", "s32", "-ar:a:2", "96000"
        )
        # the AC-3 at 192 kbit/s (its packets), the DTS-HD MA at 1.5 x 4 Mbit/s, the LPCM
        sound = 222_223 + 6_000_000 + 13_824_000
        assert option(command, "-maxrate") == str(STREAM_BPS - sound)
        bonus = written.encodes[1]["command"]
        assert option(bonus, "-maxrate") == "40000000" and "pcm_bluray" not in bonus

    def test_a_title_that_keeps_nothing_is_the_same_as_before(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        BdmvkitWriter().write(prepared.plan, prepared.assets, prepared.out)
        for call in fake_kit.encodes:
            assert option(call["command"], "-maxrate") == "40000000"
            assert not {"pcm_bluray", "-sample_fmt:a:0"} & set(call["command"])


class TestTheDiscCountsTheKeptSound:
    def test_a_kept_track_counts_at_its_rate(self, prepared: Prepared) -> None:
        film = sized(prepared.plan, (LPCM_5_1, DTS_MA), 100.0, 100.0).titles[0]
        assert bdmvkit_writer._other_bps(film) == 13_824_000 + 6_000_000

    def test_the_size_of_the_disc_grows_by_what_the_heavier_sound_and_peak_add(
        self, prepared: Prepared
    ) -> None:
        """At the peak, the stream is full: its sound and its picture take STREAM_BPS together."""
        seconds = (3600.0, 600.0)
        auto = BdmvkitWriter().size_bound(
            sized(prepared.plan, (AudioPlan(), AudioPlan(channels=6)), *seconds)
        )
        kept = BdmvkitWriter().size_bound(sized(prepared.plan, (LPCM_5_1,), *seconds))
        assert auto is not None and kept is not None
        before = 40_000_000 + 222_223 + 448_000  # the 192 kbit/s of the stereo: its packets
        assert kept - auto == pytest.approx((STREAM_BPS - before) * sum(seconds) / 8 * 1.08, abs=3)

    def test_fit_to_disc_leaves_the_picture_what_the_sound_leaves_of_the_stream(
        self, prepared: Prepared
    ) -> None:
        fit = dataclasses.replace(prepared.plan, video_quality=VideoQuality.FIT)
        rates = BdmvkitWriter().video_rates(sized(fit, (LPCM_5_1,), 60.0, 60.0))
        assert rates == (STREAM_BPS - 13_824_000,) * 2

    def test_a_title_that_cannot_leave_room_for_its_picture_is_refused_with_its_name(
        self, prepared: Prepared
    ) -> None:
        crowded = (dataclasses.replace(LPCM_5_1, sample_rate=192_000), LPCM_5_1)
        problems = BdmvkitWriter().unsupported(with_sound(prepared, *crowded))
        assert problems == [
            "« Film » : le son gardé laisse moins de 4 Mbit/s à l'image (le flux d'un disque en "
            "porte 48)"
        ]

    def test_the_floor_is_four_mbit_of_picture(self, prepared: Prepared) -> None:
        most = dataclasses.replace(LPCM_5_1, sample_rate=192_000)  # 6 slots: 27.648 Mbit/s
        core = AudioPlan(codec="dts", channels=6, copy=True, stream_index=2)
        assert lpcm_bps(6, 192_000, 24) == 27_648_000
        for sound in ((most,), (most, core), (LPCM_5_1, LPCM_5_1)):
            assert BdmvkitWriter().unsupported(with_sound(prepared, *sound)) == []
        # 27.648 + 13.824 = 41.472 Mbit/s of sound leave 2.97 Mbit/s of the stream
        film = sized(prepared.plan, (most, LPCM_5_1), 1.0, 1.0).titles[0]
        assert bdmvkit_writer.max_video_bps(film) == STREAM_BPS - 41_472_000 < 4_000_000
        assert len(BdmvkitWriter().unsupported(with_sound(prepared, most, LPCM_5_1))) == 1

    def test_ac3_sounds_of_more_than_5_76_mbit_leave_their_rates_to_the_picture(
        self, prepared: Prepared
    ) -> None:
        heavy = AudioPlan(bit_rate=640_000)
        surround = AudioPlan(bit_rate=448_000)
        copied = AudioPlan(codec="ac3", copy=True, stream_index=2)  # counted at 640 kbit/s

        def peak(*sound: AudioPlan) -> int:
            title = sized(prepared.plan, sound, 1.0, 1.0).titles[0]
            return bdmvkit_writer.max_video_bps(title)

        assert peak(*(heavy,) * 9) == peak(*(surround,) * 12) == 40_000_000
        assert peak(*(heavy,) * 10) == STREAM_BPS - 6_400_000 < 40_000_000
        assert peak(*(surround,) * 13) == STREAM_BPS - 13 * 448_000
        assert peak(*(copied,) * 32) == STREAM_BPS - 32 * 640_000
        # light sounds leave the picture its 40 Mbit/s even when they are many: 25 of 192 kbit/s,
        # which count for their packets (222 kbit/s); one more and the picture has less
        stereo = AudioPlan(bit_rate=192_000)
        assert peak(*(stereo,) * 25) == 40_000_000
        assert peak(*(stereo,) * 26) == STREAM_BPS - 26 * 222_223 < 40_000_000

    def test_the_floor_is_asked_of_each_title_that_keeps_a_sound_only(
        self, prepared: Prepared
    ) -> None:
        """A default disc, with the heaviest AC-3 tracks of the format, never meets the floor."""
        loud = (AudioPlan(bit_rate=640_000),) * 8
        assert BdmvkitWriter().unsupported(with_sound(prepared, *loud)) == []


class TestASourceThatChangedSinceTheAnalysis:
    """The plan is made from an analysis; the writer reads the file again before it encodes."""

    def write(
        self, fake_kit: SimpleNamespace, prepared: Prepared, *sources: AudioStreamInfo
    ) -> None:
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=1800.0, audio=sources)
        plan = with_sound(prepared, AudioPlan(stream_index=1, channels=2), DTS_MA, LPCM_5_1)
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)

    def test_the_sources_as_analyzed_are_written(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        self.write(fake_kit, prepared, *SOURCES)
        assert len(fake_kit.encodes) == 2

    @pytest.mark.parametrize(
        ("changes", "fragment"),
        [
            ({"codec": "ac3", "profile": None}, "AC3"),
            ({"profile": "DTS-HD HRA"}, "DTS-HD HRA 5.1 48 kHz"),
            ({"channels": 8}, "DTS-HD MA 7.1 48 kHz"),
            ({"sample_rate": 96_000}, "DTS-HD MA 5.1 96 kHz"),
        ],
    )
    def test_a_dts_that_became_something_else_stops_everything_before_any_encoding(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        changes: dict[str, object],
        fragment: str,
    ) -> None:
        sources = [SOURCES[0], dataclasses.replace(SOURCES[1], **changes), SOURCES[2]]
        with pytest.raises(BackendError, match=re.escape("la piste audio 2 de film.mkv")) as raised:
            self.write(fake_kit, prepared, *sources)
        assert fragment in str(raised.value) and "Analysez à nouveau le titre" in str(raised.value)
        assert "« Film »" in str(raised.value)
        assert fake_kit.encodes == []

    @pytest.mark.parametrize(
        "changes",
        [{"bit_depth": 16}, {"sample_rate": 48_000}, {"channel_layout": "7.1", "channels": 8}],
    )
    def test_an_lpcm_whose_source_changed_is_stopped_too(
        self,
        fake_kit: SimpleNamespace,
        prepared: Prepared,
        changes: dict[str, object],
    ) -> None:
        sources = [SOURCES[0], SOURCES[1], dataclasses.replace(SOURCES[2], **changes)]
        with pytest.raises(BackendError, match=re.escape("la piste audio 3 de film.mkv")):
            self.write(fake_kit, prepared, *sources)
        assert fake_kit.encodes == []

    def test_a_track_that_is_gone_is_the_error_it_always_was(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        with pytest.raises(BackendError, match="n'existe plus"):
            self.write(fake_kit, prepared, SOURCES[0], SOURCES[1])

    def test_an_ac3_track_is_not_asked_anything(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        """What is encoded does not need the source to be what it was: as it always was."""
        fake_kit.media["film.mkv"] = media(Path("film.mkv"), seconds=1800.0, audio=(1, 2))
        plan = with_sound(prepared, AudioPlan(stream_index=1), AudioPlan(stream_index=2, copy=True))
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        assert len(fake_kit.encodes) == 2
