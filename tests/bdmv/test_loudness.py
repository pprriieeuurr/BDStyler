"""The level that the sounds of a disc are brought to, the gain that gets them there, the filter
that applies it and the sentences that say what could not be done.
"""

from __future__ import annotations

import locale
import math

import pytest

from bdstyler.bdmv import loudness
from bdstyler.bdmv.loudness import (
    MAX_BOOST_DB,
    NOTICE_LU,
    TARGET_I,
    TARGET_LRA,
    TARGET_TP,
    Gain,
    gain_for,
    gain_notice,
    menu_subject,
    title_subject,
    volume_filter,
)
from bdstyler.encoders.loudness import Loudness


def measured(integrated: float, peak: float, lra: float = 5.0) -> Loudness:
    return Loudness(integrated, peak, lra)


class TestTheNumbers:
    def test_the_target_is_the_ebu_r128_level_of_broadcast(self) -> None:
        assert (TARGET_I, TARGET_TP, TARGET_LRA) == (-23.0, -2.0, 11.0)

    def test_the_limits_of_the_gain(self) -> None:
        assert (MAX_BOOST_DB, NOTICE_LU) == (30.0, 0.5)


class TestTheGain:
    @pytest.mark.parametrize(
        ("measure", "db", "reached"),
        [
            (measured(-35.1, -21.7), 12.1, -23.0),  # a quiet sound is raised
            (measured(-13.0, -1.0), -10.0, -23.0),  # a loud one is lowered
            (measured(-30.0, -20.0), 7.0, -23.0),
            (measured(-23.5, -9.0), 0.5, -23.0),
            (measured(-22.0, -3.0), -1.0, -23.0),
        ],
    )
    def test_a_sound_is_brought_to_the_target(
        self, measure: Loudness, db: float, reached: float
    ) -> None:
        assert gain_for(measure) == Gain(db, reached, None)

    @pytest.mark.parametrize(
        "measure", [measured(-23.0, -8.0), measured(-22.996, -8.0), measured(-23.004, -8.0)]
    )
    def test_a_sound_on_target_has_no_gain_and_no_filter(self, measure: Loudness) -> None:
        gain = gain_for(measure)
        assert gain.db is None and gain.reason is None
        assert gain.reached == pytest.approx(-23.0, abs=0.005)

    def test_the_gain_is_in_hundredths_of_a_decibel(self) -> None:
        # I = -29.006 asks 6.006 dB, the peak allows 20.2
        assert gain_for(measured(-29.006, -21.8)).db == 6.01
        assert gain_for(measured(-26.994, -21.8)).db == 3.99  # 3.994 rounds down
        assert gain_for(measured(-17.0, -3.0)).db == -6.0

    def test_a_sound_whose_peaks_stop_it_is_set_as_far_as_they_allow(self) -> None:
        """A quiet sound with sharp peaks: -23 would put its peak at +0.1 dBTP, over -2."""
        gain = gain_for(measured(-29.05, -5.99))
        assert gain == Gain(3.99, -25.06, "peak")
        assert -5.99 + gain.db <= TARGET_TP  # type: ignore[operator]

    def test_the_peak_that_is_exactly_at_the_limit_is_still_allowed(self) -> None:
        assert gain_for(measured(-27.0, -6.0)) == Gain(4.0, -23.0, None)

    def test_a_sound_so_faint_that_the_gain_would_be_a_roar_is_not_raised_that_far(self) -> None:
        gain = gain_for(measured(-60.0, -50.0))
        assert gain == Gain(30.0, -30.0, "boost")

    def test_a_small_miss_is_not_announced(self) -> None:
        """Within half a LU of the target there is nothing to say, whichever limit it was."""
        gain = gain_for(measured(-27.0, -5.7))  # the peak allows 3.7 of the 4.0 asked
        assert gain == Gain(3.7, -23.3, None)
        assert gain_for(measured(-27.0, -5.5)) == Gain(3.5, -23.5, None)  # half a LU: not yet
        assert gain_for(measured(-27.0, -5.4)).reason == "peak"

    def test_a_gain_that_the_peak_makes_nothing_still_says_where_the_sound_lands(self) -> None:
        gain = gain_for(measured(-30.0, -2.004))
        assert gain == Gain(None, -30.0, "peak")

    def test_a_sound_that_is_already_too_peaky_is_lowered(self) -> None:
        """The peak limit may take the gain below zero: a click over the limit in a quiet sound."""
        gain = gain_for(measured(-30.0, 1.0))
        assert gain == Gain(-3.0, -33.0, "peak")

    def test_the_boost_and_the_peak_are_told_apart_when_both_would_stop_it(self) -> None:
        assert gain_for(measured(-60.0, -31.0)).reason == "peak"  # 29 dB to the peak, 37 asked
        assert gain_for(measured(-60.0, -33.0)).reason == "boost"  # 31 dB to the peak, 30 allowed

    @pytest.mark.parametrize(
        "measure",
        [
            None,
            measured(-70.0, -math.inf),
            measured(-70.0, -12.0),  # shorter than a block: a peak and no loudness
            measured(-math.inf, -math.inf),
            measured(-30.0, math.nan),
        ],
    )
    def test_what_cannot_be_measured_is_not_set(self, measure: Loudness | None) -> None:
        assert gain_for(measure) == Gain(None, None, "unmeasurable")

    def test_the_gain_never_takes_the_peak_over_the_limit_nor_goes_over_the_boost(self) -> None:
        for integrated in range(-69, 0, 3):
            for peak in range(-60, 4, 3):
                gain = gain_for(measured(float(integrated), float(peak)))
                applied = gain.db or 0.0
                assert applied <= MAX_BOOST_DB
                assert peak + applied <= TARGET_TP + 1e-9
                assert integrated + applied <= TARGET_I + 1e-9


class TestTheFilter:
    @pytest.mark.parametrize(
        ("db", "text"),
        [
            (11.24, "volume=11.24dB"),
            (-10.0, "volume=-10.00dB"),
            (0.01, "volume=0.01dB"),
            (30.0, "volume=30.00dB"),
            (3.994, "volume=3.99dB"),
        ],
    )
    def test_it_is_a_volume_in_decibels_with_a_point(self, db: float, text: str) -> None:
        assert volume_filter(db) == text

    def test_a_decimal_comma_never_reaches_the_command(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """What ``locale.format_string`` would write on a French or German system."""
        comma = {"decimal_point": ",", "thousands_sep": " ", "grouping": [3, 0]}
        monkeypatch.setattr(locale, "localeconv", lambda: comma)
        assert locale.format_string("%.2f", 11.24) == "11,24"  # (the stand-in does what it says)
        assert volume_filter(11.24) == "volume=11.24dB"


class TestTheNotices:
    def test_a_sound_that_reached_the_target_has_nothing_to_say(self) -> None:
        assert gain_notice(title_subject("Film", 1), gain_for(measured(-35.1, -21.7))) is None
        assert gain_notice(title_subject("Film", 1), gain_for(measured(-23.0, -8.0))) is None

    def test_the_subject_names_the_title_and_the_track(self) -> None:
        assert title_subject("Mon film", 2) == "la piste audio 2 de « Mon film »"
        assert menu_subject("Menu principal") == "la musique du menu « Menu principal »"

    def test_a_sound_that_cannot_be_measured_is_announced_as_encoded_without_a_gain(self) -> None:
        text = gain_notice(title_subject("Film", 2), gain_for(None))
        assert text is not None
        assert text.startswith("Le volume de la piste audio 2 de « Film » n'est pas réglé")
        assert text.endswith("le son est encodé sans réglage, à son niveau d'origine.")

    def test_a_measure_that_failed_says_why(self) -> None:
        text = gain_notice(
            title_subject("Film", 1), gain_for(None), "ffmpeg s'est arrêté en erreur (code 1)"
        )
        assert text is not None and "(code 1)" in text and "muette" not in text

    def test_a_sound_that_the_peaks_stop_says_where_it_landed(self) -> None:
        text = gain_notice(menu_subject("Menu"), gain_for(measured(-29.05, -5.99)))
        assert text == (
            "Le volume de la musique du menu « Menu » est réglé à -25.1 LUFS et non à -23 : "
            "un gain plus grand ferait dépasser -2 dBTP à ses crêtes."
        )

    def test_a_sound_that_the_boost_stops_says_where_it_landed(self) -> None:
        text = gain_notice(title_subject("Film", 3), gain_for(measured(-60.0, -50.0)))
        assert text == (
            "Le volume de la piste audio 3 de « Film » est réglé à -30.0 LUFS et non à -23 : "
            "ce son est si faible qu'il ne serait relevé que de 30 dB au plus."
        )

    def test_the_numbers_of_the_sentences_are_the_ones_of_the_constants(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """No level is written in a sentence: change the constants, the texts follow."""
        monkeypatch.setattr(loudness, "TARGET_I", -16.0)
        monkeypatch.setattr(loudness, "TARGET_TP", -1.0)
        monkeypatch.setattr(loudness, "MAX_BOOST_DB", 12.0)
        peaky = gain_notice("x", gain_for(measured(-29.05, -5.99)))
        faint = gain_notice("x", gain_for(measured(-60.0, -50.0)))
        assert peaky is not None and faint is not None
        assert "-16" in peaky and "-1 dBTP" in peaky and "-23" not in peaky and "-2 " not in peaky
        assert "-16" in faint and "12 dB" in faint and "-23" not in faint and "30" not in faint
