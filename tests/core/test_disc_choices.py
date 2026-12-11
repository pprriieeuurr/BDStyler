"""The table of the choices of the disc and of its encoding: complete, translated, without Qt."""

from __future__ import annotations

import dataclasses
import re
import subprocess
import sys
import typing
from collections.abc import Iterator

import pytest

from bdstyler import i18n
from bdstyler.core.disc_choices import (
    DISC_RATES,
    DISC_SETTINGS,
    DISC_TYPE,
    FRAME_RATE,
    SUBTITLE_COLOR,
    SUBTITLE_SIZE,
    VIDEO_QUALITY,
    DiscOption,
    DiscSetting,
    DiscValue,
    frame_rate_key,
    frame_rate_name,
    setting,
)
from bdstyler.i18n import tr
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    DiscSettings,
    DiscType,
    FrameRate,
    SubtitleColor,
    SubtitleSize,
    VideoQuality,
)

#: What each setting offers, in the order of the lists.
EXPECTED = {
    "disc_type": [DiscType.BD25, DiscType.BD50],
    "video_quality": [VideoQuality.STANDARD, VideoQuality.HIGH, VideoQuality.FIT],
    "subtitle_size": [SubtitleSize.SMALL, SubtitleSize.NORMAL, SubtitleSize.LARGE],
    "subtitle_color": [SubtitleColor.WHITE, SubtitleColor.YELLOW],
    "frame_rate": [FPS_23_976, FPS_25, FPS_29_97],
}
#: What the lists keep of each frame rate: its fraction, as the Android editor always did.
RATE_KEYS = ["24000/1001", "25/1", "30000/1001"]
#: What only French writes (accents of the source, « » quotes): a text that is neither the
#: source nor translated shows through. German, Spanish and Italian have accents of their own.
FRENCH = re.compile(r"[àâçéèêëîïôûùüÿœæ«»]| [:;?!%](?=\s|$)")
FRENCH_ONLY = re.compile(r"[çâêîôûëïÿœæ«»]| [:;?!%](?=\s|$)")
LANGUAGES = ("en", "de", "es", "it")


def texts(each: DiscSetting) -> Iterator[tuple[str, str]]:
    """Every text that a setting shows, with what it is."""
    yield f"{each.field} title", each.title
    for option in each.options:
        yield f"{each.field}/{option.key} label", option.label
        if option.hint:
            yield f"{each.field}/{option.key} hint", option.hint


class TestTable:
    def test_the_settings_are_in_the_order_of_the_table(self) -> None:
        assert [each.field for each in DISC_SETTINGS] == list(EXPECTED)
        assert DISC_SETTINGS == (
            DISC_TYPE,
            VIDEO_QUALITY,
            SUBTITLE_SIZE,
            SUBTITLE_COLOR,
            FRAME_RATE,
        )

    @pytest.mark.parametrize("each", DISC_SETTINGS, ids=lambda each: each.field)
    def test_every_value_is_offered_once_in_a_stable_order(self, each: DiscSetting) -> None:
        values = [option.value for option in each.options]
        assert values == EXPECTED[each.field]
        # nothing is missing if a member is added to the enumeration or to the rates of a disc,
        # nothing is offered twice
        everything = list(DISC_RATES) if isinstance(values[0], FrameRate) else list(type(values[0]))
        assert values == everything

    @pytest.mark.parametrize("each", DISC_SETTINGS, ids=lambda each: each.field)
    def test_the_keys_are_the_values_of_the_project_file(self, each: DiscSetting) -> None:
        keys = [option.key for option in each.options]
        assert len(set(keys)) == len(keys)
        for option in each.options:
            value = option.value
            if isinstance(value, FrameRate):  # a fraction, which the rate reads back
                assert FrameRate.parse(option.key) == value
            else:
                assert option.key == value.value
                assert type(value)(option.key) is value  # what the lists give back

    def test_the_keys_of_the_rates_are_their_fractions(self) -> None:
        # a float (FrameRate.value) would give "23.976023976023978"; the Android editor keeps
        # these texts, and Kotlin sends them back
        assert [option.key for option in FRAME_RATE.options] == RATE_KEYS
        assert [frame_rate_key(rate) for rate in DISC_RATES] == RATE_KEYS
        assert frame_rate_key(FPS_24) == "24/1" and frame_rate_key(FPS_59_94) == "60000/1001"
        assert [FrameRate.parse(key) for key in RATE_KEYS] == list(DISC_RATES)

    @pytest.mark.parametrize("each", DISC_SETTINGS, ids=lambda each: each.field)
    def test_fields_exist_and_defaults_are_offered(self, each: DiscSetting) -> None:
        assert each.field in {field.name for field in dataclasses.fields(DiscSettings)}
        assert getattr(DiscSettings(), each.field) in [option.value for option in each.options]

    def test_the_fields_are_distinct(self) -> None:
        fields = [each.field for each in DISC_SETTINGS]
        assert len(set(fields)) == len(fields)

    def test_the_values_belong_to_the_union(self) -> None:
        kinds = typing.get_args(DiscValue)
        assert set(kinds) == {DiscType, VideoQuality, SubtitleSize, SubtitleColor, FrameRate}
        for each in DISC_SETTINGS:
            for option in each.options:
                assert isinstance(option.value, kinds)

    def test_the_gauge_offers_the_settings_that_change_the_size(self) -> None:
        # pinned: a later setting that changes the size (AC-3 rate, disc format) sets the flag
        # and the gauge menu, built from this selection, follows
        sized = [each.field for each in DISC_SETTINGS if each.affects_size]
        assert sized == ["disc_type", "video_quality"]
        assert not SUBTITLE_SIZE.affects_size and not SUBTITLE_COLOR.affects_size
        assert not FRAME_RATE.affects_size  # the video is fitted to the disc at any rate

    def test_only_the_qualities_and_the_rates_say_what_they_do(self) -> None:
        for each in DISC_SETTINGS:
            for option in each.options:
                says = each in (VIDEO_QUALITY, FRAME_RATE)
                assert bool(option.hint) is says, (each.field, option.key)

    def test_the_rates_of_a_disc_are_the_three_the_writer_and_bdmvkit_have(self) -> None:
        assert DISC_RATES == (FPS_23_976, FPS_25, FPS_29_97)
        assert [option.value for option in FRAME_RATE.options] == list(DISC_RATES)
        for other in (FPS_24, FPS_50, FPS_59_94, FrameRate(30)):
            assert other not in DISC_RATES

    def test_the_table_cannot_be_changed(self) -> None:
        with pytest.raises(dataclasses.FrozenInstanceError):
            DISC_TYPE.field = "other"  # type: ignore[misc]
        with pytest.raises(dataclasses.FrozenInstanceError):
            DISC_TYPE.options[0].label = "other"  # type: ignore[misc]


class TestLookup:
    def test_a_setting_is_found_by_its_field(self) -> None:
        assert setting("disc_type") is DISC_TYPE
        assert [setting(each.field) for each in DISC_SETTINGS] == list(DISC_SETTINGS)

    def test_an_unknown_field_is_refused(self) -> None:
        for field in ("nope", "volume_label", "menu_resolution", ""):
            with pytest.raises(KeyError):
                setting(field)

    def test_an_option_is_found_by_its_value(self) -> None:
        assert VIDEO_QUALITY.option(VideoQuality.FIT).label == "Ajustée au disque"
        assert DISC_TYPE.option(DiscType.BD50).key == "bd50"

    def test_a_rate_is_found_and_one_that_is_not_offered_is_refused(self) -> None:
        assert setting("frame_rate") is FRAME_RATE
        assert FRAME_RATE.option(FPS_25).key == "25/1"
        for rate in (FPS_24, FPS_50, FPS_59_94):  # what the writer refuses
            with pytest.raises(KeyError):
                FRAME_RATE.option(rate)

    def test_a_rate_is_named_as_the_lists_say_it_and_any_other_with_its_unit(self) -> None:
        assert [frame_rate_name(rate) for rate in DISC_RATES] == [
            "23.976 i/s",
            "25 i/s",
            "29.97 i/s",
        ]
        # what the lists do not offer is said as it is, never refused: a project file can hold it
        assert [frame_rate_name(rate) for rate in (FPS_24, FPS_50, FrameRate(30))] == [
            "24 i/s",
            "50 i/s",
            "30.000 i/s",
        ]

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_a_rate_is_named_in_the_language_of_the_interface(
        self, name: str, language: None
    ) -> None:
        i18n.install(name)
        assert [frame_rate_name(rate) for rate in (*DISC_RATES, FPS_24)] == [
            "23.976 fps",
            "25 fps",
            "29.97 fps",
            "24 fps",
        ]

    def test_a_value_that_is_not_offered_is_refused(self) -> None:
        with pytest.raises(KeyError):
            DISC_TYPE.option(VideoQuality.FIT)
        with pytest.raises(KeyError):
            SUBTITLE_COLOR.option(SubtitleSize.SMALL)
        with pytest.raises(KeyError):
            DiscSetting("disc_type", "x", ()).option(DiscType.BD25)
        assert DiscOption(DiscType.BD25, "x").hint == ""  # a hint is optional


class TestTexts:
    def test_the_source_texts_are_the_ones_of_the_interface(self) -> None:
        assert [option.label for option in DISC_TYPE.options] == [
            "BD-25 (25 Go, une couche)",
            "BD-50 (50 Go, deux couches)",
        ]
        assert [option.label for option in VIDEO_QUALITY.options] == [
            "Qualité standard (CRF 19)",
            "Haute qualité (CRF 17)",
            "Ajustée au disque",
        ]
        assert [option.label for option in SUBTITLE_SIZE.options] == ["Petits", "Normaux", "Grands"]
        assert [option.label for option in SUBTITLE_COLOR.options] == ["Blancs", "Jaunes"]
        assert [option.label for option in FRAME_RATE.options] == [
            "23.976 i/s",
            "25 i/s",
            "29.97 i/s",
        ]
        assert [each.title for each in DISC_SETTINGS] == [
            "Type de disque",
            "Qualité de la vidéo",
            "Taille des sous-titres",
            "Couleur des sous-titres",
            "Cadence du disque",
        ]

    def test_the_texts_are_not_translated_at_import(self, language: None) -> None:
        # the tables are built once: they keep the source text, which tr() translates when shown
        i18n.install("en")
        assert DISC_TYPE.title == "Type de disque"
        assert tr(DISC_TYPE.title) == "Disc type"

    @pytest.mark.parametrize("name", ["fr", *LANGUAGES])
    def test_the_texts_are_given_in_the_language_of_the_interface(
        self, name: str, language: None
    ) -> None:
        i18n.install(name)
        for each in DISC_SETTINGS:
            assert each.heading == tr(each.title)
            for option in each.options:
                assert option.name == tr(option.label)
                assert option.tooltip == (tr(option.hint) if option.hint else "")
        i18n.install("en")  # the table follows a change of language
        assert VIDEO_QUALITY.heading == "Video quality"
        assert VIDEO_QUALITY.option(VideoQuality.FIT).name == "Fitted to the disc"
        assert DISC_TYPE.option(DiscType.BD25).tooltip == ""

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_strings_are_translated_in_every_catalog(self, name: str, language: None) -> None:
        assert i18n.install(name) == name
        leftover = FRENCH if name == "en" else FRENCH_ONLY
        for each in DISC_SETTINGS:
            for what, source in texts(each):
                shown = tr(source)
                assert shown != source, f"{name}: {what} is not translated"
                assert not leftover.search(shown), f"{name}: {what} is still French: {shown}"

    def test_the_english_names(self, language: None) -> None:
        i18n.install("en")
        assert [tr(option.label) for option in VIDEO_QUALITY.options] == [
            "Standard quality (CRF 19)",
            "High quality (CRF 17)",
            "Fitted to the disc",
        ]
        assert [tr(each.title) for each in DISC_SETTINGS] == [
            "Disc type",
            "Video quality",
            "Subtitle size",
            "Subtitle color",
            "Disc frame rate",
        ]
        assert [tr(option.label) for option in FRAME_RATE.options] == [
            "23.976 fps",
            "25 fps",
            "29.97 fps",
        ]


def test_the_table_imports_without_qt() -> None:
    # the Android application reads it, and it has neither Qt nor the disc writer
    code = (
        "import sys\n"
        "import bdstyler.core.disc_choices\n"
        "print(','.join(m for m in ('PySide6', 'shiboken6', 'bdmvkit', 'udfkit') "
        "if m in sys.modules))\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == ""
