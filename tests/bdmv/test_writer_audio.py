"""The AC-3 bit rate in the writer: from the plan to the ffmpeg command, to the room the sound takes
on the disc (size, fit to disc), and what a default disc keeps of what it always asked.
"""

from __future__ import annotations

import dataclasses
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv import audio_chain, bdmvkit_writer
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter, _ClipTrack
from bdstyler.bdmv.plan import AudioPlan, SubtitlePlan, SubtitleSource, TitlePlan
from bdstyler.models import Ac3BitRate, VideoQuality

from .clip_support import SQUARE_1080
from .writer_support import FakeDisc, Prepared, option, real_clip_command, sized, with_sound

RATES = [rate for rate in Ac3BitRate if rate is not Ac3BitRate.AUTO]

#: The command of a clip of 59.5 s with a stereo AC-3 track encoded, a 5.1 one encoded, and a third
#: one copied, as the writer made it before the bit rate could be chosen (recorded from the tree
#: that precedes it, ffmpeg arguments of bdmvkit 0.8.0): a default disc must still ask for this.
#: Its picture starts with the filter of release 1.2.1, which gives square pixels to a picture
#: that has others (and does nothing to one that has square pixels); its last options before
#: ``-t`` give the times, the sound packets and the service name of the clips of a disc (issue #41).
GOLDEN_COMMAND = (
    "ffmpeg -hide_banner -nostdin -v error -y -i film.mkv -filter_complex "
    f"[0:0]{SQUARE_1080},"
    "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
    "setsar=1,fps=24000/1001[v];[0:1]apad[a0];[0:2]apad[a1] -map [v] -map [a0] -map [a1] "
    "-map 0:3 -c:v libx264 -preset medium -crf 19 -profile:v high -level 4.1 -maxrate 40000000 "
    "-bufsize 30000000 -x264-params "
    "bluray-compat=1:slices=4:aud=1:nal-hrd=vbr:keyint=24:min-keyint=1:force-cfr=1 "
    "-r 24000/1001 -pix_fmt yuv420p -aspect 16:9 -color_primaries bt709 -color_trc bt709 "
    "-colorspace bt709 -forced-idr 1 -force_key_frames 600.000000 "
    "-c:a:0 ac3 -b:a:0 192000 -ar:a:0 48000 -ac:a:0 2 "
    "-c:a:1 ac3 -b:a:1 448000 -ar:a:1 48000 -ac:a:1 6 -c:a:2 copy "
    "-streamid 0:4113 -streamid 1:4352 -streamid 2:4353 -streamid 3:4354 "
    "-muxdelay 0.5 -pcr_period 60 -pes_payload_size 0 -output_ts_offset 599 "
    "-metadata service_name=BDStyler "
    "-t 59.500 -f mpegts "
    "-mpegts_m2ts_mode 1 -mpegts_pmt_start_pid 256 out.m2ts"
)


def contains(command: list[str], *arguments: str) -> bool:
    """True if ``arguments`` stand next to each other in ``command``."""
    size = len(arguments)
    return any(command[i : i + size] == list(arguments) for i in range(len(command) - size + 1))


class TestADefaultDiscAsksForWhatItAlwaysDid:
    def test_the_whole_command_of_a_clip_is_unchanged(self) -> None:
        tracks = (_ClipTrack(1, "ac3", 2), _ClipTrack(2, "ac3", 6), _ClipTrack(3, "copy", 6))
        assert real_clip_command(tracks) == GOLDEN_COMMAND.split()

    def test_a_stereo_track_is_192_kbit_a_second(self) -> None:
        command = real_clip_command((_ClipTrack(1, "ac3", 2),))
        assert contains(
            command, "-c:a:0", "ac3", "-b:a:0", "192000", "-ar:a:0", "48000", "-ac:a:0", "2"
        )

    def test_a_5_1_track_is_448_kbit_a_second(self) -> None:
        command = real_clip_command((_ClipTrack(1, "ac3", 6),))
        assert contains(
            command, "-c:a:0", "ac3", "-b:a:0", "448000", "-ar:a:0", "48000", "-ac:a:0", "6"
        )

    def test_a_copied_track_has_no_rate_and_no_filter(self) -> None:
        command = real_clip_command((_ClipTrack(1, "copy", 6),))
        assert contains(command, "-c:a:0", "copy")
        assert "-b:a:0" not in command and "[0:1]apad[a0]" not in " ".join(command)

    def test_the_peak_rate_of_the_picture_does_not_depend_on_the_sound(self) -> None:
        for tracks in ((_ClipTrack(1, "ac3", 2),), (_ClipTrack(1, "ac3", 6, 640_000),) * 3):
            assert option(real_clip_command(tracks), "-maxrate") == "40000000"


class TestTheRateOfThePlanIsTheRateOfTheCommand:
    @pytest.mark.parametrize("rate", RATES)
    @pytest.mark.parametrize("channels", [2, 6])
    def test_every_choice_reaches_ffmpeg(self, rate: Ac3BitRate, channels: int) -> None:
        command = real_clip_command((_ClipTrack(1, "ac3", channels, rate.bits_per_second),))
        assert option(command, "-b:a:0") == str(int(rate.value) * 1000)
        assert option(command, "-ac:a:0") == str(channels)  # the channels are the plan's

    @pytest.mark.parametrize("channels", [2, 6])
    def test_no_rate_is_the_command_of_the_default(self, channels: int) -> None:
        asked = real_clip_command((_ClipTrack(1, "ac3", channels, None),))
        assert asked == real_clip_command((_ClipTrack(1, "ac3", channels),))
        assert option(asked, "-b:a:0") == ("448000" if channels == 6 else "192000")

    @pytest.mark.parametrize(("channels", "rate"), [(2, Ac3BitRate.K192), (6, Ac3BitRate.K448)])
    def test_choosing_the_default_rate_changes_nothing(
        self, channels: int, rate: Ac3BitRate
    ) -> None:
        explicit = real_clip_command((_ClipTrack(1, "ac3", channels, rate.bits_per_second),))
        assert explicit == real_clip_command((_ClipTrack(1, "ac3", channels),))

    def test_each_track_has_its_own_rate_by_its_own_number(self) -> None:
        tracks = (
            _ClipTrack(1, "ac3", 2),
            _ClipTrack(2, "ac3", 6, 384_000),
            _ClipTrack(3, "copy", 6),
            _ClipTrack(4, "ac3", 2, 640_000),
        )
        command = real_clip_command(tracks)
        assert option(command, "-b:a:0") == "192000"
        assert option(command, "-b:a:1") == "384000"
        assert "-b:a:2" not in command and option(command, "-c:a:2") == "copy"
        assert option(command, "-b:a:3") == "640000"

    def test_silence_is_encoded_at_the_rate_too(self) -> None:
        command = real_clip_command((_ClipTrack(None, "ac3", 2, 256_000),))
        assert option(command, "-b:a:0") == "256000"

    def test_the_rest_of_the_command_does_not_move(self) -> None:
        plain = real_clip_command((_ClipTrack(1, "ac3", 2), _ClipTrack(2, "ac3", 6)))
        rated = real_clip_command(
            (_ClipTrack(1, "ac3", 2, 384_000), _ClipTrack(2, "ac3", 6, 384_000))
        )
        differing = [(a, b) for a, b in zip(plain, rated, strict=True) if a != b]
        assert differing == [("192000", "384000"), ("448000", "384000")]


class TestTheWriterPassesTheRateOn:
    """The whole writer, with a simulated bdmvkit that writes ``-b:a:k`` as the real one does."""

    def test_a_converted_track_is_asked_at_its_rate_and_a_copied_one_is_not(
        self, fake_kit: SimpleNamespace, prepared: Prepared
    ) -> None:
        plan = with_sound(
            prepared,
            AudioPlan(stream_index=1, channels=2, bit_rate=384_000),
            AudioPlan(stream_index=2, channels=6, copy=True),
            AudioPlan(stream_index=2, channels=6, bit_rate=384_000),
        )
        BdmvkitWriter().write(plan, prepared.assets, prepared.out)
        command = fake_kit.encodes[0]["command"]
        assert option(command, "-b:a:0") == "384000" and option(command, "-b:a:2") == "384000"
        assert "-b:a:1" not in command and option(command, "-c:a:1") == "copy"
        bonus = fake_kit.encodes[1]["command"]
        assert "-b:a:0" not in bonus  # its sound has no rate of its own: bdmvkit's default

    def test_what_the_disc_is_told_does_not_depend_on_the_rate(
        self, fake_kit: SimpleNamespace, prepared: Prepared, tmp_path: Path
    ) -> None:
        declared = []
        for number, rate in enumerate((None, 640_000)):
            plan = with_sound(prepared, AudioPlan(channels=6, bit_rate=rate))
            BdmvkitWriter().write(plan, prepared.assets, tmp_path / f"disc{number}")
            titles = FakeDisc.instances[-1].titles
            declared.append([{k: v for k, v in title.items() if k != "clip"} for title in titles])
        assert declared[0] == declared[1]
        assert declared[0][0]["audio"] == [("ac3", 6, "und")]

    def test_the_menus_and_their_music_do_not_depend_on_the_rate(
        self, fake_kit: SimpleNamespace, prepared: Prepared, tmp_path: Path
    ) -> None:
        menus = []
        for number, rate in enumerate((None, 640_000)):
            plan = with_sound(prepared, AudioPlan(bit_rate=rate))
            BdmvkitWriter().write(plan, prepared.assets, tmp_path / f"disc{number}")
            menus.append(FakeDisc.instances[-1].menus)
        assert menus[0] == menus[1] and menus[0]

    def test_the_room_of_a_music_is_counted_at_the_192_kbit_of_bdmvkit(
        self, prepared: Prepared
    ) -> None:
        """Whatever the setting: the menu encoder of bdmvkit takes no rate. 95 s played 4 times
        in a row (300 s at least): the picture and a stereo sound for 380 s."""
        music = dataclasses.replace(prepared.plan.menus[0], music=Path("theme.flac"), music_s=95.0)
        room = bdmvkit_writer._menu_bytes(music) - bdmvkit_writer._MENU_BYTES
        assert room == math.ceil((bdmvkit_writer._MENU_PICTURE_BPS + 192_000) * 380 / 8 * 1.08)


def surround(rate: int | None) -> tuple[AudioPlan, ...]:
    return (AudioPlan(channels=2, bit_rate=rate), AudioPlan(channels=6, bit_rate=rate))


class TestTheDiscCountsTheRealRate:
    def test_a_movie_counts_the_sound_it_asks_for(self, prepared: Prepared) -> None:
        film = sized(prepared.plan, surround(384_000), 100.0, 100.0).titles[0]
        auto = sized(prepared.plan, surround(None), 100.0, 100.0).titles[0]
        assert bdmvkit_writer._other_bps(auto) == 222_223 + 448_000  # 192 kbit/s: its packets
        assert bdmvkit_writer._other_bps(film) == 384_000 * 2

    def test_a_stereo_track_at_the_most_counts_the_most(self, prepared: Prepared) -> None:
        film = sized(prepared.plan, (AudioPlan(bit_rate=640_000),), 100.0, 100.0).titles[0]
        assert bdmvkit_writer._other_bps(film) == 640_000

    @pytest.mark.parametrize(
        ("rate", "counted"),
        [
            (192_000, 222_223),  # 5 packets a frame of 768 bytes: 240 kbit/s of the stream
            (224_000, 224_000),
            (256_000, 256_000),
            (320_000, 355_556),  # 8 packets a frame of 1280 bytes: 384 kbit/s
            (384_000, 384_000),
            (448_000, 448_000),
            (640_000, 640_000),
        ],
    )
    def test_an_encoded_track_counts_its_packets_where_one_frame_each_costs_more(
        self, prepared: Prepared, rate: int, counted: int
    ) -> None:
        film = sized(prepared.plan, (AudioPlan(bit_rate=rate),), 100.0, 100.0).titles[0]
        assert bdmvkit_writer._other_bps(film) == counted

    def test_a_copied_track_still_counts_the_most_that_ac3_allows(self, prepared: Prepared) -> None:
        film = sized(prepared.plan, (AudioPlan(channels=6, copy=True),), 100.0, 100.0).titles[0]
        assert bdmvkit_writer._other_bps(film) == audio_chain.MAX_AC3_BIT_RATE

    def test_the_size_of_the_disc_grows_by_exactly_what_the_sound_adds(
        self, prepared: Prepared
    ) -> None:
        seconds = (3600.0, 600.0)
        auto = BdmvkitWriter().size_bound(sized(prepared.plan, surround(None), *seconds))
        rated = BdmvkitWriter().size_bound(sized(prepared.plan, surround(384_000), *seconds))
        assert auto is not None and rated is not None
        added = (2 * 384_000 - (222_223 + 448_000)) * sum(seconds)  # bits, in the stream
        assert rated - auto == pytest.approx(added / 8 * 1.08, abs=3)

    def test_the_default_rate_asked_for_gives_the_size_of_the_default(
        self, prepared: Prepared
    ) -> None:
        stereo = (AudioPlan(channels=2, bit_rate=192_000), AudioPlan(channels=6, bit_rate=448_000))
        explicit = BdmvkitWriter().size_bound(sized(prepared.plan, stereo, 3600.0, 600.0))
        assert explicit == BdmvkitWriter().size_bound(
            sized(prepared.plan, surround(None), 3600.0, 600.0)
        )

    def test_fit_to_disc_leaves_the_picture_what_the_sound_leaves(self, prepared: Prepared) -> None:
        """The same disc, fitted: the picture gets, to the bit/s, what the larger sound takes."""
        durations = (5400.0, 1800.0)
        fit = dataclasses.replace(prepared.plan, video_quality=VideoQuality.FIT)
        auto = BdmvkitWriter().video_rates(sized(fit, surround(None), *durations))
        rated = BdmvkitWriter().video_rates(sized(fit, surround(384_000), *durations))
        assert auto is not None and rated is not None
        taken = 2 * 384_000 - (222_223 + 448_000)  # about 98 kbit/s more of sound, every second
        assert [a - b for a, b in zip(auto, rated, strict=True)] == pytest.approx(
            [taken, taken], abs=1
        )
        assert all(rate < 40_000_000 for rate in rated)  # the disc is full: not the peak rate

    def test_a_peak_picture_makes_room_for_the_larger_sound_in_the_stream(
        self, prepared: Prepared
    ) -> None:
        """A short movie is at the peak rate of the stream less its sound: 8 tracks at 640 take it
        below the 40 Mbit/s of a picture."""
        fit = dataclasses.replace(prepared.plan, video_quality=VideoQuality.FIT)
        loud = (AudioPlan(bit_rate=640_000),) * 8
        title = sized(fit, loud, 60.0, 60.0).titles[0]
        rates = BdmvkitWriter().video_rates(sized(fit, loud, 60.0, 60.0))
        assert rates is not None
        assert rates[0] == int(48_000_000 / 1.08 - bdmvkit_writer._other_bps(title))
        assert rates[0] == int(48_000_000 / 1.08 - 8 * 640_000) < 40_000_000

    def test_a_title_with_subtitles_counts_both(self, prepared: Prepared) -> None:
        film = dataclasses.replace(
            sized(prepared.plan, (AudioPlan(bit_rate=256_000),), 60.0, 60.0).titles[0],
            subtitles=(SubtitlePlan(source=SubtitleSource.PGS, stream_index=4),),
        )
        assert isinstance(film, TitlePlan)
        assert bdmvkit_writer._other_bps(film) == 256_000 + 256_000
