"""What a sound track takes of the disc: the rates of ``bdstyler.bdmv.audio_chain``, and the AC-3
bit rate that the disc settings ask of the encoder.
"""

from __future__ import annotations

import subprocess
import sys

import pytest

from bdstyler.bdmv import audio_chain
from bdstyler.bdmv.audio_chain import (
    AC3_STEREO_BPS,
    AC3_SURROUND_BPS,
    MAX_AC3_BIT_RATE,
    ac3_bps,
    audio_bps,
)
from bdstyler.bdmv.compliance import MAX_AC3_BIT_RATE as COMPLIANCE_LIMIT
from bdstyler.bdmv.plan import AudioPlan
from bdstyler.models import Ac3BitRate

from .writer_support import option

#: The rates that the AC-3 standard has between 192 and 640 kbit/s (ATSC A/52 table of frame sizes).
STANDARD_RATES = (192, 224, 256, 320, 384, 448, 512, 576, 640)


class TestTheSetting:
    """``Ac3BitRate`` (the model cannot import the disc layer): its values are checked here."""

    def test_the_first_choice_is_automatic_then_the_standard_rates_in_order(self) -> None:
        assert [rate.value for rate in Ac3BitRate] == ["auto", *map(str, STANDARD_RATES)]

    def test_automatic_has_no_rate_of_its_own(self) -> None:
        assert Ac3BitRate.AUTO.bits_per_second is None

    @pytest.mark.parametrize("rate", [r for r in Ac3BitRate if r is not Ac3BitRate.AUTO])
    def test_a_rate_is_its_value_in_kbit_per_second(self, rate: Ac3BitRate) -> None:
        assert rate.bits_per_second == int(rate.value) * 1000

    def test_no_choice_is_above_the_limit_of_a_disc(self) -> None:
        assert MAX_AC3_BIT_RATE == 640_000
        rates = [r.bits_per_second for r in Ac3BitRate if r.bits_per_second is not None]
        assert max(rates) == MAX_AC3_BIT_RATE
        assert min(rates) == AC3_STEREO_BPS  # the first one is what a stereo track always had

    @pytest.mark.parametrize("rate", [r for r in Ac3BitRate if r is not Ac3BitRate.AUTO])
    @pytest.mark.parametrize("channels", [2, 6])
    def test_the_encoder_of_bdmvkit_takes_each_rate(self, rate: Ac3BitRate, channels: int) -> None:
        encode = pytest.importorskip("bdmvkit.encode")
        args = encode.audio_args("ac3", channels, 0, bitrate=rate.bits_per_second)
        assert option(args, "-b:a:0") == str(rate.bits_per_second)


class TestTheDefaults:
    def test_they_are_those_of_bdmvkit(self) -> None:
        encode = pytest.importorskip("bdmvkit.encode")
        rates = [int(option(encode.audio_args("ac3", n, 0), "-b:a:0")) for n in (1, 2, 3, 6, 8)]
        assert rates == [ac3_bps(n) for n in (1, 2, 3, 6, 8)]
        assert (AC3_STEREO_BPS, AC3_SURROUND_BPS) == (192_000, 448_000)

    @pytest.mark.parametrize(
        ("channels", "expected"), [(1, 192_000), (2, 192_000), (3, 448_000), (6, 448_000)]
    )
    def test_stereo_gets_192_and_more_channels_448(self, channels: int, expected: int) -> None:
        assert ac3_bps(channels, None) == expected

    @pytest.mark.parametrize("channels", [2, 6])
    def test_a_rate_asked_for_is_the_rate(self, channels: int) -> None:
        assert ac3_bps(channels, 384_000) == 384_000
        assert ac3_bps(channels, MAX_AC3_BIT_RATE) == MAX_AC3_BIT_RATE


class TestWhatATrackTakes:
    def test_an_encoded_track_takes_the_default_of_its_channels(self) -> None:
        assert audio_bps(AudioPlan(channels=2)) == 192_000
        assert audio_bps(AudioPlan(channels=6)) == 448_000

    @pytest.mark.parametrize("channels", [2, 6])
    def test_an_encoded_track_takes_the_rate_it_is_encoded_at(self, channels: int) -> None:
        assert audio_bps(AudioPlan(channels=channels, bit_rate=384_000)) == 384_000
        assert audio_bps(AudioPlan(channels=channels, bit_rate=640_000)) == 640_000

    @pytest.mark.parametrize("channels", [2, 6])
    def test_a_copied_track_takes_the_most_that_ac3_allows(self, channels: int) -> None:
        assert audio_bps(AudioPlan(channels=channels, copy=True)) == MAX_AC3_BIT_RATE == 640_000

    def test_lpcm_stereo_at_16_bits_is_what_bdmvkit_writes(self) -> None:
        """What ``bdmvkit.encode.audio_args("lpcm")`` makes, which counted 1.536 Mbit/s."""
        assert audio_bps(AudioPlan(codec="lpcm")) == 16 * 48_000 * 2 == 1_536_000


class TestAPlanBoundsItsRate:
    """``AudioPlan.bit_rate`` only exists for what the AC-3 encoder writes, within the limit."""

    @pytest.mark.parametrize("bit_rate", [0, -1, 640_001, 768_000])
    def test_a_rate_out_of_bounds_is_refused(self, bit_rate: int) -> None:
        with pytest.raises(ValueError, match="AC-3 encodé"):
            AudioPlan(bit_rate=bit_rate)

    def test_a_copy_has_no_rate(self) -> None:
        with pytest.raises(ValueError, match="AC-3 encodé"):
            AudioPlan(copy=True, bit_rate=384_000)

    def test_lpcm_has_no_rate(self) -> None:
        with pytest.raises(ValueError, match="AC-3 encodé"):
            AudioPlan(codec="lpcm", bit_rate=384_000)

    def test_the_bounds_themselves_are_accepted(self) -> None:
        assert AudioPlan(bit_rate=1).bit_rate == 1
        assert AudioPlan(bit_rate=640_000).bit_rate == 640_000


class TestImportsStandAlone:
    """The CI does not collect the tests in the order of this machine: each module of the sound
    must import in a fresh interpreter, whichever of them is imported first, and without Qt.
    """

    @pytest.mark.parametrize(
        "module",
        [
            "bdstyler.bdmv.audio_chain",
            "bdstyler.bdmv.compliance",
            "bdstyler.bdmv.plan",
            "bdstyler.bdmv.bdmvkit_writer",
        ],
    )
    def test_a_module_imports_alone_and_without_qt(self, module: str) -> None:
        code = (
            f"import sys, {module}\n"
            "assert not [name for name in sys.modules if name.startswith('PySide6')], 'Qt'\n"
        )
        done = subprocess.run(
            [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, done.stderr

    def test_the_limit_of_compliance_is_the_one_of_the_chain(self) -> None:
        assert COMPLIANCE_LIMIT == audio_chain.MAX_AC3_BIT_RATE
