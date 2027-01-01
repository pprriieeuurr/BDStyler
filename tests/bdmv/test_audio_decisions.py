"""What a source sound can stay as on the disc: the rules of ``bdstyler.bdmv.audio_chain`` for the
LPCM tracks (lossless sources), the DTS and the TrueHD ones, their rates, their ffmpeg arguments,
their words.
"""

from __future__ import annotations

import importlib
from typing import Any

import pytest

from bdstyler.bdmv import audio_chain
from bdstyler.bdmv.audio_chain import (
    DtsChoice,
    LpcmChoice,
    Refusal,
    TrueHdChoice,
    audio_bps,
    changed_sound,
    core_bps,
    core_channels,
    declared_track,
    describe,
    describe_briefly,
    dts_bps,
    dts_coding,
    dts_decision,
    dts_rates,
    is_dts_ma,
    keep_choice,
    lpcm_args,
    lpcm_bps,
    lpcm_decision,
    lpcm_slots,
    sound_name,
    truehd_bps,
    truehd_decision,
)
from bdstyler.bdmv.plan import AudioPlan, audio_decision
from bdstyler.bdmv.truehd import truehd_tracks
from bdstyler.models import AudioMode, AudioStreamInfo


def lossless(**changes: Any) -> AudioStreamInfo:
    """A FLAC 5.1 of 24 bits at 48 kHz, by default."""
    fields: dict[str, Any] = {
        "index": 1,
        "codec": "flac",
        "channels": 6,
        "sample_rate": 48_000,
        "bit_depth": 24,
        "channel_layout": "5.1(side)",
    }
    return AudioStreamInfo(**{**fields, **changes})


def dts(profile: str | None = "DTS", **changes: Any) -> AudioStreamInfo:
    """A DTS 5.1 at 48 kHz, by default."""
    fields: dict[str, Any] = {
        "index": 1,
        "codec": "dts",
        "profile": profile,
        "channels": 6,
        "sample_rate": 48_000,
    }
    return AudioStreamInfo(**{**fields, **changes})


def chosen(stream: AudioStreamInfo) -> LpcmChoice:
    choice = lpcm_decision(stream)
    assert isinstance(choice, LpcmChoice), choice
    return choice


def refused(stream: AudioStreamInfo) -> str:
    choice = lpcm_decision(stream)
    assert isinstance(choice, Refusal), choice
    return choice.reason


#: Every arrangement of channels that ffmpeg's ``pcm_bluray`` writes exactly (the measure is in
#: ``tests/integration/test_audio_keep.py``): ffprobe's name and its number of channels.
ACCEPTED_LAYOUTS = [
    ("stereo", 2),
    ("3.0", 3),
    ("3.0(back)", 3),
    ("4.0", 4),
    ("quad", 4),
    ("quad(side)", 4),
    ("5.0(side)", 5),
    ("5.1", 6),
    ("5.1(side)", 6),
    ("7.0", 7),
    ("7.1", 8),
]
#: Those it loses a channel of, remixes, or heads with an assignment that is not the track's:
#: ffprobe's names, from the layouts that ffmpeg 6.1.1 knows.
REFUSED_LAYOUTS = [
    ("mono", 1),
    ("2.1", 3),
    ("3.1", 4),
    ("4.1", 5),
    ("5.0", 5),  # the one with the back channels: ffmpeg has no "5.0(back)"
    ("6.0", 6),
    ("6.0(front)", 6),
    ("hexagonal", 6),
    ("6.1", 7),
    ("6.1(back)", 7),
    ("6.1(front)", 7),
    ("7.0(front)", 7),
    ("7.1(wide)", 8),
    ("7.1(wide-side)", 8),
    ("5.1.2", 8),
]


class TestLpcmChannels:
    @pytest.mark.parametrize(("layout", "channels"), ACCEPTED_LAYOUTS)
    @pytest.mark.parametrize("rate", [48_000, 96_000])
    @pytest.mark.parametrize("depth", [16, 24])
    def test_the_layouts_that_pcm_bluray_writes_exactly_are_kept(
        self, layout: str, channels: int, rate: int, depth: int
    ) -> None:
        stream = lossless(
            channel_layout=layout, channels=channels, sample_rate=rate, bit_depth=depth
        )
        if (channels, depth) == (8, 24):  # the one refusal of the table: TestLpcmDepth
            assert isinstance(lpcm_decision(stream), Refusal)
        else:
            assert chosen(stream) == LpcmChoice(channels, rate, depth)

    @pytest.mark.parametrize(("layout", "channels"), REFUSED_LAYOUTS)
    def test_the_other_layouts_are_refused_whatever_their_number_of_channels(
        self, layout: str, channels: int
    ) -> None:
        reason = refused(lossless(channel_layout=layout, channels=channels, bit_depth=16))
        assert f"« {layout} »" in reason or "mono" in reason

    def test_mono_is_refused_because_the_disc_would_call_it_stereo(self) -> None:
        for layout in ("mono", None):
            assert "mono" in refused(lossless(channels=1, channel_layout=layout, bit_depth=16))

    @pytest.mark.parametrize("channels", [2, 6, 8])
    def test_a_file_that_names_no_layout_is_kept_for_the_counts_that_have_one_usual_layout(
        self, channels: int
    ) -> None:
        stream = lossless(channels=channels, channel_layout=None, bit_depth=16)
        assert chosen(stream) == LpcmChoice(channels, 48_000, 16)

    @pytest.mark.parametrize("channels", [3, 4, 5, 7])
    def test_it_is_refused_for_the_counts_that_ffmpeg_would_guess(self, channels: int) -> None:
        reason = refused(lossless(channels=channels, channel_layout=None, bit_depth=16))
        assert f"{channels} canaux sans disposition connue" in reason


class TestLpcmRate:
    @pytest.mark.parametrize("rate", [48_000, 96_000, 192_000])
    def test_the_rates_of_the_disc_are_kept_as_they_are(self, rate: int) -> None:
        assert chosen(lossless(sample_rate=rate)).rate == rate

    @pytest.mark.parametrize("rate", [8_000, 32_000, 44_100, 88_200, 176_400, 384_000])
    def test_the_others_are_refused_not_resampled(self, rate: int) -> None:
        assert f"{rate / 1000:g} kHz" in refused(lossless(sample_rate=rate))

    def test_six_slots_at_192_khz_and_24_bits_are_the_most_the_disc_carries(self) -> None:
        stream = lossless(sample_rate=192_000, bit_depth=24)
        assert chosen(stream) == LpcmChoice(6, 192_000, 24)
        assert lpcm_bps(6, 192_000, 24) == 27_648_000  # the Blu-ray limit, exactly

    @pytest.mark.parametrize(("layout", "channels"), [("7.0", 7), ("7.1", 8)])
    def test_eight_slots_at_192_khz_are_refused(self, layout: str, channels: int) -> None:
        stream = lossless(
            channel_layout=layout, channels=channels, sample_rate=192_000, bit_depth=16
        )
        assert "192 kHz" in refused(stream) and "6 au plus" in refused(stream)

    def test_on_a_dvd_the_sound_is_written_at_48_khz_where_the_limit_does_not_apply(self) -> None:
        stream = lossless(channel_layout="7.1", channels=8, sample_rate=192_000, bit_depth=16)
        on_dvd = audio_decision(stream, "fre", 1, AudioMode.KEEP, avchd=True)
        assert on_dvd.reason is None
        assert (on_dvd.plan.codec, on_dvd.plan.channels, on_dvd.plan.sample_rate) == (
            "lpcm",
            8,
            48_000,
        )
        assert changed_sound(on_dvd.plan, stream, avchd=True) is None
        on_blu_ray = audio_decision(stream, "fre", 1, AudioMode.KEEP)
        assert on_blu_ray.plan.codec == "ac3" and on_blu_ray.reason is not None

    def test_odd_counts_take_the_slot_of_the_even_one(self) -> None:
        """3 and 5 channels have 4 and 6 slots: 5.0(side) at 192 kHz is within 6 slots."""
        assert chosen(lossless(channel_layout="5.0(side)", channels=5, sample_rate=192_000))
        assert "192 kHz" in refused(
            lossless(channel_layout="7.0", channels=7, sample_rate=192_000, bit_depth=16)
        )

    def test_every_track_that_is_kept_fits_in_the_limit_of_the_disc(self) -> None:
        for layout, channels in ACCEPTED_LAYOUTS:
            for rate in audio_chain.LPCM_RATES:
                for depth in (16, 24):
                    stream = lossless(
                        channel_layout=layout, channels=channels, sample_rate=rate, bit_depth=depth
                    )
                    choice = lpcm_decision(stream)
                    if isinstance(choice, LpcmChoice):
                        assert lpcm_bps(choice.channels, choice.rate, choice.depth) <= 27_648_000


class TestLpcmDepth:
    @pytest.mark.parametrize(
        ("bits", "depth"), [(8, 16), (12, 16), (16, 16), (17, 24), (20, 24), (24, 24)]
    )
    def test_the_depth_is_16_up_to_16_bits_and_24_above(self, bits: int, depth: int) -> None:
        assert chosen(lossless(bit_depth=bits)).depth == depth

    @pytest.mark.parametrize("bits", [25, 32])
    def test_more_than_24_bits_is_refused(self, bits: int) -> None:
        assert f"{bits} bits" in refused(lossless(bit_depth=bits))

    def test_a_depth_the_file_does_not_say_is_refused_with_the_way_out(self) -> None:
        assert "analysez de nouveau" in refused(lossless(bit_depth=None))

    @pytest.mark.parametrize("bits", [None, 32])  # ffprobe says 32 for pcm_f32le
    def test_floating_point_samples_are_refused_for_what_they_are(self, bits: int | None) -> None:
        reason = refused(lossless(codec="pcm_f32le", bit_depth=bits))
        assert "virgule flottante" in reason and "analysez" not in reason

    def test_seven_one_at_24_bits_is_refused_because_ffmpeg_writes_wrong_samples(self) -> None:
        stream = lossless(channel_layout="7.1", channels=8)
        assert "pcm_bluray" in refused(stream) and "7.1 en 24 bits" in refused(stream)
        for bits in (17, 20):  # it is the depth of the track, not the depth of the source
            assert "7.1 en 24 bits" in refused(
                lossless(channel_layout="7.1", channels=8, bit_depth=bits)
            )

    def test_seven_one_at_16_bits_is_kept(self) -> None:
        stream = lossless(channel_layout="7.1", channels=8, bit_depth=16, sample_rate=96_000)
        assert chosen(stream) == LpcmChoice(8, 96_000, 16)

    def test_seven_zero_at_24_bits_is_kept(self) -> None:
        """Its 7 channels are written correctly: the encoder's fault is the 8-channel path."""
        assert chosen(lossless(channel_layout="7.0", channels=7)) == LpcmChoice(7, 48_000, 24)


class TestLpcmNumbers:
    @pytest.mark.parametrize(
        ("channels", "slots"), [(1, 2), (2, 2), (3, 4), (4, 4), (5, 6), (6, 6), (7, 8), (8, 8)]
    )
    def test_the_slots_are_the_channels_rounded_up_to_even(self, channels: int, slots: int) -> None:
        assert lpcm_slots(channels) == slots

    def test_the_rate_of_a_track_is_its_slots_by_its_rate_by_its_depth(self) -> None:
        assert lpcm_bps(6, 48_000, 24) == 6_912_000
        assert lpcm_bps(3, 48_000, 24) == 4_608_000  # 3 channels count for 4 slots
        assert lpcm_bps(2, 48_000, 16) == 1_536_000  # the stereo that bdmvkit writes

    def test_the_arguments_of_ffmpeg_for_16_and_24_bits_do_not_ask_for_channels(self) -> None:
        assert lpcm_args(0, 16, 48_000) == [
            "-c:a:0", "pcm_bluray", "-sample_fmt:a:0", "s16", "-ar:a:0", "48000",
        ]  # fmt: skip
        assert lpcm_args(2, 24, 96_000) == [
            "-c:a:2", "pcm_bluray", "-sample_fmt:a:2", "s32", "-ar:a:2", "96000",
        ]  # fmt: skip
        assert not any(arg.startswith("-ac") for arg in lpcm_args(1, 24, 192_000))


class TestDts:
    @pytest.mark.parametrize(
        ("profile", "codec"),
        [
            ("DTS", "dts"),
            ("DTS-ES", "dts"),
            ("DTS-HD HRA", "dtshd"),
            ("DTS-HD MA", "dtshd_ma"),
            ("DTS-HD MA + DTS:X", "dtshd_ma"),
            ("DTS-HD MA + DTS:X IMAX", "dtshd_ma"),
        ],
    )
    def test_each_profile_is_declared_as_its_own_codec(self, profile: str, codec: str) -> None:
        assert dts_coding(profile) == codec
        assert dts_decision(dts(profile)) == DtsChoice(codec, 6, 48_000)

    @pytest.mark.parametrize("profile", [None, "DTS Express", "DTS 96/24", "DTS-HD", "dts", ""])
    def test_what_the_disc_cannot_declare_has_no_codec(self, profile: str | None) -> None:
        assert dts_coding(profile) is None

    def test_a_profile_that_ffprobe_does_not_give_asks_for_a_new_analysis(self) -> None:
        choice = dts_decision(dts(None))
        assert isinstance(choice, Refusal) and "analysez de nouveau" in choice.reason

    @pytest.mark.parametrize(
        ("profile", "fragment"),
        [("DTS Express", "DTS Express"), ("DTS 96/24", "DTS 96/24"), ("DTS-HD", "« DTS-HD »")],
    )
    def test_express_and_the_unknown_are_refused_by_name(self, profile: str, fragment: str) -> None:
        choice = dts_decision(dts(profile))
        assert isinstance(choice, Refusal) and fragment in choice.reason

    @pytest.mark.parametrize("rate", [96_000, 192_000, 44_100])
    @pytest.mark.parametrize("profile", ["DTS", "DTS-ES"])
    def test_a_dts_without_extension_stays_at_48_khz(self, profile: str, rate: int) -> None:
        choice = dts_decision(dts(profile, sample_rate=rate))
        assert isinstance(choice, Refusal) and f"{rate / 1000:g} kHz" in choice.reason
        assert dts_rates(profile) == frozenset({48_000})

    @pytest.mark.parametrize("rate", [48_000, 96_000, 192_000])
    @pytest.mark.parametrize("profile", ["DTS-HD HRA", "DTS-HD MA"])
    def test_dts_hd_goes_to_96_and_192_khz(self, profile: str, rate: int) -> None:
        choice = dts_decision(dts(profile, sample_rate=rate))
        assert isinstance(choice, DtsChoice) and choice.rate == rate

    def test_dts_hd_at_another_rate_is_refused(self) -> None:
        choice = dts_decision(dts("DTS-HD MA", sample_rate=44_100))
        assert isinstance(choice, Refusal) and "48, 96 ou 192 kHz" in choice.reason

    def test_eight_channels_are_the_most(self) -> None:
        assert isinstance(dts_decision(dts("DTS-HD MA", channels=8)), DtsChoice)
        choice = dts_decision(dts("DTS-HD MA", channels=9))
        assert isinstance(choice, Refusal) and "9 canaux" in choice.reason

    def test_master_audio_is_one_predicate_for_every_part_of_the_plan(self) -> None:
        names = ["DTS-HD MA", "DTS-HD MA + DTS:X", "DTS-HD MA + DTS:X IMAX"]
        assert [is_dts_ma(name) for name in names] == [True] * 3
        assert [
            is_dts_ma(name) for name in ("DTS-HD HRA", "DTS", "DTS-ES", "DTS Express", None)
        ] == [False] * 5

    def test_what_a_copy_counts_for_on_the_disc(self) -> None:
        assert dts_bps("dts") == 1_536_000
        assert dts_bps("dtshd") == 6_000_000
        assert dts_bps("dtshd_ma") == 24_500_000  # the bound, when the file gives no rate
        assert dts_bps("dtshd_ma", 3_000_000) == 4_500_000  # its average, and a peak above it
        assert dts_bps("dtshd_ma", 20_000_000) == 24_500_000  # never above the bound
        assert dts_bps("dts", 768_000) == 1_536_000 and dts_bps("dtshd", 1_000_000) == 6_000_000

    def test_a_dts_plan_takes_the_room_of_its_codec(self) -> None:
        plan = AudioPlan(codec="dtshd_ma", channels=8, copy=True, source_bps=2_000_000)
        assert audio_chain.audio_bps(plan) == 3_000_000


def truehd(**changes: Any) -> AudioStreamInfo:
    """A TrueHD 5.1 of 24 bits at 48 kHz, by default."""
    return lossless(codec="truehd", **changes)


class TestTrueHd:
    """A TrueHD is copied with its AC-3 core (EXPERIMENTAL), or written as LPCM where it cannot."""

    @pytest.mark.parametrize(
        ("channels", "rate"),
        [(2, 48_000), (6, 48_000), (8, 48_000), (8, 96_000), (6, 192_000), (2, 192_000)],
    )
    def test_what_a_blu_ray_takes_is_copied(self, channels: int, rate: int) -> None:
        stream = truehd(channels=channels, sample_rate=rate)
        assert truehd_decision(stream) == TrueHdChoice(channels, rate)
        assert keep_choice(stream) == TrueHdChoice(channels, rate)

    @pytest.mark.parametrize(
        ("changes", "fragment"),
        [
            ({"channels": 1, "channel_layout": "mono"}, "mono"),
            ({"channels": 9, "channel_layout": None}, "9 canaux"),
            ({"sample_rate": 44_100}, "44.1 kHz"),
            ({"channels": 8, "sample_rate": 192_000, "channel_layout": "7.1"}, "192 kHz"),
        ],
    )
    def test_the_rest_is_not_copied_and_lpcm_says_why(
        self, changes: dict[str, Any], fragment: str
    ) -> None:
        stream = truehd(**changes)
        assert truehd_decision(stream) is None
        choice = keep_choice(stream)
        assert isinstance(choice, Refusal) and fragment in choice.reason

    def test_what_cannot_be_copied_goes_through_the_lpcm_rules(self) -> None:
        # a DVD takes no TrueHD: it is written as LPCM
        assert keep_choice(truehd(), avchd=True) == keep_choice(lossless(), avchd=True)
        assert isinstance(keep_choice(truehd(), avchd=True), LpcmChoice)
        # what neither takes says what LPCM refuses
        assert keep_choice(truehd(sample_rate=44_100)) == lpcm_decision(truehd(sample_rate=44_100))

    def test_the_plan_copies_it_with_the_rate_asked_for_its_core(self) -> None:
        stream = truehd(channels=8, sample_rate=96_000, bit_rate=4_000_000)
        decision = audio_decision(stream, "eng", 1, AudioMode.KEEP, 448_000)
        assert decision.plan == AudioPlan(
            codec="truehd",
            channels=8,
            language="eng",
            stream_index=1,
            copy=True,
            bit_rate=448_000,
            sample_rate=96_000,
            source_bps=4_000_000,
        )
        assert decision.reason is None and not decision.reencoded

    def test_the_plan_converts_it_unless_asked_to_keep_it(self) -> None:
        plan = audio_decision(truehd(), "eng", 1, AudioMode.AUTO).plan
        assert (plan.codec, plan.channels, plan.copy) == ("ac3", 6, False)

    def test_on_a_dvd_the_plan_writes_it_as_lpcm(self) -> None:
        plan = audio_decision(truehd(sample_rate=96_000), "eng", 1, AudioMode.KEEP, avchd=True).plan
        assert (plan.codec, plan.sample_rate, plan.copy) == ("lpcm", 48_000, False)

    @pytest.mark.parametrize(
        "fields",
        [
            {"copy": False},
            {"copy": True, "sample_rate": 44_100},
        ],
    )
    def test_a_plan_of_a_truehd_is_a_copy_at_a_rate_of_the_disc(
        self, fields: dict[str, Any]
    ) -> None:
        with pytest.raises(ValueError, match="TrueHD"):
            AudioPlan(codec="truehd", channels=6, **fields)

    def test_its_core_is_in_five_one_from_six_channels(self) -> None:
        assert [core_channels(n) for n in (2, 3, 4, 5, 6, 7, 8)] == [2, 2, 2, 2, 6, 6, 6]
        assert core_bps(8) == 640_000 and core_bps(2) == 192_000
        assert core_bps(8, 384_000) == 384_000 and core_bps(2, 224_000) == 224_000

    def test_what_it_takes_of_the_disc(self) -> None:
        packing = 1_200 * 192 * 8  # a packet that an access unit does not fill, 1 200 a second
        # its average, and a peak above it
        assert truehd_bps(8, 48_000, 3_000_000) == 4_500_000 + packing
        assert truehd_bps(8, 48_000, 16_000_000) == 18_000_000 + packing  # the most of a Blu-ray
        # no average: what the samples take unpacked, and no more than a Blu-ray takes
        assert truehd_bps(8, 48_000) == 9_216_000 + packing
        assert truehd_bps(2, 48_000) == 2_304_000 + packing
        assert truehd_bps(8, 96_000) == 18_000_000 + packing
        plan = AudioPlan(codec="truehd", channels=8, copy=True, source_bps=3_000_000)
        assert audio_bps(plan) == 4_500_000 + 1_843_200 + 640_000
        stereo = AudioPlan(codec="truehd", channels=2, copy=True, bit_rate=224_000)
        assert audio_bps(stereo) == 2_304_000 + 1_843_200 + 224_000

    def test_its_words(self) -> None:
        plan = AudioPlan(codec="truehd", channels=8, language="eng", copy=True, sample_rate=96_000)
        assert sound_name(plan) == "TrueHD 7.1"
        assert describe(plan) == "TrueHD 7.1 copiée"
        assert describe_briefly(plan) == "TrueHD"
        assert declared_track(plan) == ("truehd", 8, "eng", 96_000)

    def test_a_track_that_changed_in_the_file_is_caught(self) -> None:
        plan = AudioPlan(codec="truehd", channels=6, copy=True, stream_index=1)
        assert changed_sound(plan, truehd()) is None
        assert changed_sound(plan, truehd(channels=8, channel_layout="7.1")) is not None
        assert changed_sound(plan, truehd(sample_rate=96_000)) is not None
        assert changed_sound(plan, lossless()) is not None  # it became a FLAC


class TestWhatIsKept:
    @pytest.mark.parametrize("codec", ["mlp", "flac", "alac", "pcm_s16le", "pcm_s24le"])
    def test_a_lossless_source_goes_through_the_lpcm_rules(self, codec: str) -> None:
        assert isinstance(keep_choice(lossless(codec=codec)), LpcmChoice)
        assert isinstance(keep_choice(lossless(codec=codec, channels=1)), Refusal)

    def test_dts_goes_through_the_dts_rules(self) -> None:
        assert keep_choice(dts("DTS-HD MA")) == DtsChoice("dtshd_ma", 6, 48_000)
        assert isinstance(keep_choice(dts("DTS Express")), Refusal)

    @pytest.mark.parametrize("codec", ["ac3", "eac3", "aac", "mp3", "opus", "vorbis"])
    def test_the_rest_has_no_kept_form(self, codec: str) -> None:
        assert keep_choice(lossless(codec=codec)) is None


class TestAgreementWithBdmvkit:
    """What the rules keep is what ``bdmvkit`` takes (it declares the track, and re-types a DTS
    one): the rates it accepts, and the ones it refuses.
    """

    @pytest.fixture
    def formats(self) -> Any:
        return pytest.importorskip("bdmvkit.formats")

    def test_every_rate_that_is_kept_has_a_code_in_the_attributes(self, formats: Any) -> None:
        for rate in audio_chain.LPCM_RATES:
            assert formats.rate_code(formats.CODING_LPCM, rate) == formats.RATE_CODES[rate]
            for profile in ("DTS-HD HRA", "DTS-HD MA"):
                codec = dts_coding(profile)
                assert formats.rate_code(formats.CODECS[codec or ""], rate)

    @pytest.mark.parametrize("rate", [96_000, 192_000])
    def test_a_dts_core_above_48_khz_is_what_bdmvkit_refuses(self, formats: Any, rate: int) -> None:
        kit = importlib.import_module("bdmvkit")
        with pytest.raises(kit.BdmvError, match="only LPCM and DTS-HD"):
            formats.rate_code(formats.CODING_DTS, rate)
        assert isinstance(dts_decision(dts("DTS", sample_rate=rate)), Refusal)

    def test_the_codecs_of_the_chain_are_those_of_bdmvkit(self, formats: Any) -> None:
        with truehd_tracks():  # bdmvkit knows TrueHD only as the writer teaches it
            assert set(audio_chain.CODECS) == set(formats.CODECS)
        assert set(audio_chain.DTS_CODECS) == {"dts", "dtshd", "dtshd_ma"}

    def test_an_lpcm_track_is_declared_multichannel_from_three_channels(self) -> None:
        """What ``bdmvkit.playlist._audio_attr`` writes: the format nibble is 6 from 3 channels,
        3 for one or two — which is why a mono track is not kept.
        """
        playlist = pytest.importorskip("bdmvkit.playlist")
        formats = pytest.importorskip("bdmvkit.formats")
        lpcm = formats.CODING_LPCM
        stereo = playlist._audio_attr((lpcm, 2, "eng"))
        surround = playlist._audio_attr((lpcm, 6, "eng", 96_000))
        assert (stereo[1] >> 4, surround[1] >> 4) == (3, 6)
        assert playlist._audio_attr((lpcm, 1, "eng"))[1] >> 4 == 3  # mono is declared stereo


class TestDeclaredTrack:
    def test_a_track_at_48_khz_is_declared_as_it_always_was(self) -> None:
        assert declared_track(AudioPlan(channels=2, language="eng")) == ("ac3", 2, "eng")
        assert declared_track(AudioPlan(channels=6, language="fre", copy=True)) == ("ac3", 6, "fre")
        assert declared_track(AudioPlan(codec="dts", channels=6, language="eng", copy=True)) == (
            "dts",
            6,
            "eng",
        )

    def test_a_track_at_another_rate_gives_its_rate(self) -> None:
        plan = AudioPlan(codec="lpcm", channels=6, language="eng", sample_rate=96_000, bit_depth=24)
        assert declared_track(plan) == ("lpcm", 6, "eng", 96_000)
        hd = AudioPlan(codec="dtshd_ma", channels=8, language="fre", sample_rate=192_000, copy=True)
        assert declared_track(hd) == ("dtshd_ma", 8, "fre", 192_000)


class TestWords:
    def test_a_track_is_named_by_its_codec_and_its_layout(self) -> None:
        assert sound_name(AudioPlan(channels=6)) == "AC-3 5.1"
        assert sound_name(AudioPlan(codec="dts", channels=6, copy=True)) == "DTS 5.1"
        assert sound_name(AudioPlan(codec="dtshd", channels=8, copy=True)) == "DTS-HD HRA 7.1"
        assert sound_name(AudioPlan(codec="dtshd_ma", channels=6, copy=True)) == "DTS-HD MA 5.1"
        lpcm = AudioPlan(codec="lpcm", channels=6, bit_depth=24, sample_rate=96_000)
        assert sound_name(lpcm) == "LPCM 5.1 24 bits 96 kHz"

    def test_the_two_texts_of_a_default_disc_stay_what_they_were(self) -> None:
        assert describe(AudioPlan(channels=2, copy=True)) == "copiée"
        assert describe(AudioPlan(channels=6, copy=True)) == "copiée"
        assert describe(AudioPlan(channels=6)) == "AC-3 5.1"
        assert describe(AudioPlan(channels=2)) == "AC-3 stéréo"

    def test_a_kept_sound_says_what_it_is(self) -> None:
        assert describe(AudioPlan(codec="dts", channels=6, copy=True)) == "DTS 5.1 copiée"
        lpcm = AudioPlan(codec="lpcm", channels=6, bit_depth=24)
        assert describe(lpcm) == "LPCM 5.1 24 bits 48 kHz"

    def test_an_encoded_track_says_its_rate_when_the_plan_asks_for_one(self) -> None:
        assert describe(AudioPlan(channels=6, bit_rate=384_000)) == "AC-3 5.1 384 kb/s"

    def test_the_column_of_the_narrow_panel_says_it_in_a_few_words(self) -> None:
        """The title panel is 310 px wide at its narrowest: the layout of a DTS track, the depth
        and the rate of an LPCM one are in the tooltip of the cell (``sound_name``), not in it.
        """
        assert describe_briefly(AudioPlan(channels=2, copy=True)) == "copiée"
        assert describe_briefly(AudioPlan(channels=6)) == "AC-3 5.1"
        assert describe_briefly(AudioPlan(channels=2)) == "AC-3 stéréo"
        # a DTS track is copied: like the AC-3 one that is copied, it says nothing of its layout
        assert describe_briefly(AudioPlan(codec="dts", channels=6, copy=True)) == "DTS"
        assert describe_briefly(AudioPlan(codec="dtshd", channels=8, copy=True)) == "DTS-HD HRA"
        assert describe_briefly(AudioPlan(codec="dtshd_ma", channels=8, copy=True)) == "DTS-HD MA"
        lpcm = AudioPlan(codec="lpcm", channels=6, bit_depth=24, sample_rate=96_000)
        assert describe_briefly(lpcm) == "LPCM 5.1"
        assert describe_briefly(AudioPlan(codec="lpcm", channels=2, bit_depth=16)) == "LPCM stéréo"

    def test_that_text_does_not_carry_the_bit_rate_of_the_disc(self) -> None:
        assert describe_briefly(AudioPlan(channels=6, bit_rate=384_000)) == "AC-3 5.1"
        assert describe(AudioPlan(channels=6, bit_rate=384_000)) == "AC-3 5.1 384 kb/s"

    def test_an_ac3_that_is_encoded_again_for_the_volume_says_so_in_the_long_text_only(
        self,
    ) -> None:
        """Since 1.3.0: an AC-3 that would be copied is encoded again when the volume of the disc
        is set. The narrow column says what any encoded track says ("AC-3 5.1", no longer
        "copiée": no room for more in every language); the long text, of the Android editor, keeps
        the sound and its rate, and says why.
        """
        stereo = AudioPlan(channels=2)
        assert describe_briefly(stereo) == "AC-3 stéréo"
        assert describe_briefly(AudioPlan(channels=6)) == "AC-3 5.1"
        assert describe(stereo, True) == "AC-3 stéréo, ré-encodée pour en régler le volume"
        assert describe(AudioPlan(channels=6, bit_rate=384_000), True) == (
            "AC-3 5.1 384 kb/s, ré-encodée pour en régler le volume"
        )

    def test_the_flag_changes_nothing_for_a_track_that_is_copied_or_not_encoded_again(self) -> None:
        # the default (no flag) is what every disc had; the flag is the decision's, never a guess
        for plan in (
            AudioPlan(channels=2, copy=True),
            AudioPlan(codec="dts", channels=6, copy=True),
            AudioPlan(codec="lpcm", channels=6, bit_depth=24),
        ):
            assert describe(plan, False) == describe(plan)
        assert describe(AudioPlan(channels=2, copy=True), True) == "copiée"
        assert describe(AudioPlan(codec="dts", channels=6, copy=True), True) == "DTS 5.1 copiée"


class TestWhatTheFileSaysNow:
    """``changed_sound``: a kept track must still be the one the plan was made from."""

    def kept_dts(self) -> AudioPlan:
        return AudioPlan(codec="dtshd_ma", channels=6, copy=True, stream_index=1)

    def kept_lpcm(self) -> AudioPlan:
        return AudioPlan(codec="lpcm", channels=6, sample_rate=96_000, bit_depth=24, stream_index=1)

    def test_a_track_that_is_still_the_same_is_fine(self) -> None:
        assert changed_sound(self.kept_dts(), dts("DTS-HD MA")) is None
        assert changed_sound(self.kept_lpcm(), lossless(sample_rate=96_000)) is None

    def test_a_dts_that_became_ac3_is_caught(self) -> None:
        reason = changed_sound(self.kept_dts(), lossless(codec="ac3"))
        assert reason is not None and "AC3" in reason

    @pytest.mark.parametrize(
        "now",
        [dts("DTS-HD HRA"), dts("DTS-HD MA", channels=8), dts("DTS-HD MA", sample_rate=96_000)],
    )
    def test_a_dts_that_changed_kind_channels_or_rate_is_caught(self, now: AudioStreamInfo) -> None:
        assert changed_sound(self.kept_dts(), now) is not None

    @pytest.mark.parametrize(
        "now",
        [
            lossless(sample_rate=96_000, bit_depth=16),
            lossless(sample_rate=48_000),
            lossless(sample_rate=96_000, channel_layout="7.1", channels=8, bit_depth=16),
            lossless(sample_rate=96_000, codec="aac"),
            dts("DTS-HD MA"),
        ],
    )
    def test_an_lpcm_track_whose_source_changed_is_caught(self, now: AudioStreamInfo) -> None:
        assert changed_sound(self.kept_lpcm(), now) is not None

    def test_a_track_that_is_gone_is_caught(self) -> None:
        assert "n'existe plus" in (changed_sound(self.kept_dts(), None) or "")

    def test_a_copied_ac3_is_the_same_or_caught(self) -> None:
        """Asked of the files whose sounds start late (``_check_sound``)."""
        kept = AudioPlan(codec="ac3", channels=2, copy=True, stream_index=1)
        assert changed_sound(kept, AudioStreamInfo(index=1, codec="ac3", channels=2)) is None
        six = changed_sound(kept, AudioStreamInfo(index=1, codec="ac3", channels=6))
        assert six is not None and "AC3 5.1" in six
        other = changed_sound(kept, AudioStreamInfo(index=1, codec="eac3", channels=2))
        assert other is not None and "EAC3" in other
