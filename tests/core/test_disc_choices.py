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
from bdstyler.bdmv import loudness
from bdstyler.core.disc_choices import (
    AC3_BIT_RATE,
    DISC_RATES,
    DISC_SETTINGS,
    DISC_TOGGLES,
    DISC_TYPE,
    FRAME_RATE,
    FRAME_RATE_720,
    KEY_OFF,
    KEY_ON,
    NORMALIZE_LOUDNESS,
    SUBTITLE_BOX,
    SUBTITLE_COLOR,
    SUBTITLE_MARGIN,
    SUBTITLE_OUTLINE,
    SUBTITLE_SIZE,
    VIDEO_FORMAT,
    VIDEO_QUALITY,
    DiscOption,
    DiscSetting,
    DiscToggle,
    DiscValue,
    field_heading,
    frame_rate_key,
    frame_rate_name,
    frame_rate_setting,
    setting,
    toggle,
)
from bdstyler.core.video_format import RATES
from bdstyler.i18n import tr
from bdstyler.models import (
    FPS_23_976,
    FPS_24,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Ac3BitRate,
    DiscSettings,
    DiscType,
    FrameRate,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    VideoFormat,
    VideoQuality,
)

#: What each setting offers, in the order of the lists.
EXPECTED = {
    "disc_type": [DiscType.BD25, DiscType.BD50],
    "video_quality": [VideoQuality.STANDARD, VideoQuality.HIGH, VideoQuality.FIT],
    "subtitle_size": [SubtitleSize.SMALL, SubtitleSize.NORMAL, SubtitleSize.LARGE],
    "subtitle_color": [SubtitleColor.WHITE, SubtitleColor.YELLOW],
    "subtitle_outline": [SubtitleOutline.THIN, SubtitleOutline.NORMAL, SubtitleOutline.THICK],
    "subtitle_margin": [SubtitleMargin.LOW, SubtitleMargin.NORMAL, SubtitleMargin.HIGH],
    "video_format": [VideoFormat.HD_1080, VideoFormat.HD_720],
    "frame_rate": [FPS_23_976, FPS_25, FPS_29_97],
    "ac3_bit_rate": list(Ac3BitRate),
}
#: What the lists keep of each frame rate: its fraction, as the Android editor always did.
RATE_KEYS = ["24000/1001", "25/1", "30000/1001"]
#: What only French writes (accents of the source, « » quotes): a text that is neither the
#: source nor translated shows through. German, Spanish and Italian have accents of their own.
FRENCH = re.compile(r"[àâçéèêëîïôûùüÿœæ«»]| [:;?!%](?=\s|$)")
FRENCH_ONLY = re.compile(r"[çâêîôûëïÿœæ«»]| [:;?!%](?=\s|$)")
LANGUAGES = ("en", "de", "es", "it", "pl")
#: Texts that are the same in every language: sizes in pixels, rates in kb/s (German writes
#: kbit/s: ``TestTheAc3BitRate`` holds it to it).
NEUTRAL = {
    "1080 (1920 × 1080)",
    "Normal",  # the outline: written alike in English, German and Spanish
    "Normale",  # the margin: and in Italian
    "Grande",  # the margin: written alike in Spanish and Italian
    *(f"{rate.value} kb/s" for rate in Ac3BitRate if rate is not Ac3BitRate.AUTO),
}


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
            SUBTITLE_OUTLINE,
            SUBTITLE_MARGIN,
            VIDEO_FORMAT,
            FRAME_RATE,
            AC3_BIT_RATE,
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
        assert set(kinds) == {
            DiscType,
            VideoQuality,
            SubtitleSize,
            SubtitleColor,
            SubtitleOutline,
            SubtitleMargin,
            FrameRate,
            VideoFormat,
            Ac3BitRate,
        }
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

    def test_only_the_qualities_the_formats_and_the_rates_say_what_they_do(self) -> None:
        for each in DISC_SETTINGS:
            for option in each.options:
                says = each in (
                    VIDEO_QUALITY,
                    VIDEO_FORMAT,
                    FRAME_RATE,
                    AC3_BIT_RATE,
                    SUBTITLE_OUTLINE,
                    SUBTITLE_MARGIN,
                )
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
        assert [option.label for option in SUBTITLE_OUTLINE.options] == ["Fin", "Normal", "Épais"]
        assert [option.label for option in SUBTITLE_MARGIN.options] == [
            "Réduite",
            "Normale",
            "Grande",
        ]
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
            "Contour des sous-titres",
            "Marge des sous-titres",
            "Format vidéo",
            "Cadence du disque",
            "Débit AC-3",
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
                assert shown != source or source in NEUTRAL, f"{name}: {what} is not translated"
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
            "Subtitle outline",
            "Subtitle margin",
            "Video format",
            "Disc frame rate",
            "AC-3 bit rate",
        ]
        assert [tr(option.label) for option in FRAME_RATE.options] == [
            "23.976 fps",
            "25 fps",
            "29.97 fps",
        ]


class TestTheVideoFormat:
    """The 720p disc: its own choice of the video format and of the frame rate."""

    def test_the_formats_are_offered_in_the_order_of_the_enumeration(self) -> None:
        assert VIDEO_FORMAT.field == "video_format"
        assert [option.value for option in VIDEO_FORMAT.options] == list(VideoFormat)
        assert [option.key for option in VIDEO_FORMAT.options] == ["1080", "720"]
        for option in VIDEO_FORMAT.options:
            assert VideoFormat(option.key) is option.value  # what the project file keeps

    def test_the_field_exists_and_its_default_is_the_first_choice(self) -> None:
        assert VIDEO_FORMAT.field in {field.name for field in dataclasses.fields(DiscSettings)}
        assert DiscSettings().video_format is VideoFormat.HD_1080
        assert VIDEO_FORMAT.options[0].value is DiscSettings().video_format

    def test_720p_says_that_it_is_experimental_and_what_it_cannot_do(self) -> None:
        full = VIDEO_FORMAT.option(VideoFormat.HD_720)
        assert "expérimental" in full.label
        assert "Expérimental" in full.hint
        assert "essayé en partie sur une seule platine, à 50 i/s" in full.hint
        # what it does not do is said, so that nobody is surprised at the end of a compilation
        assert "Pas de 1080i natif ; la copie sans ré-encodage n'accepte qu'une vidéo déjà en " in (
            full.hint
        )
        assert full.hint.endswith("1280 × 720 progressif au rythme du disque")
        plain = VIDEO_FORMAT.option(VideoFormat.HD_1080)
        assert "xpérimental" not in plain.label + plain.hint
        assert plain.label == "1080 (1920 × 1080)"

    def test_every_format_has_its_sizes_said_in_its_name(self) -> None:
        for option in VIDEO_FORMAT.options:
            width, height = option.value.size
            assert f"{width} × {height}" in option.label

    def test_the_format_is_a_setting_that_does_not_change_the_gauge(self) -> None:
        # the dialog and the editor of the application have a list for every setting of the table;
        # the sizes of the pictures do not change the size of the disc (the bit rates do)
        assert DISC_SETTINGS.index(VIDEO_FORMAT) == DISC_SETTINGS.index(FRAME_RATE) - 1
        assert setting("video_format") is VIDEO_FORMAT
        assert not VIDEO_FORMAT.affects_size

    def test_each_format_has_the_choice_of_its_rates(self) -> None:
        assert frame_rate_setting(VideoFormat.HD_1080) is FRAME_RATE
        assert frame_rate_setting(VideoFormat.HD_720) is FRAME_RATE_720
        for each in VideoFormat:
            assert [option.value for option in frame_rate_setting(each).options] == list(
                RATES[each]
            )

    def test_the_rates_of_a_720_disc_are_progressive_and_not_24_nor_25(self) -> None:
        assert [option.value for option in FRAME_RATE_720.options] == [
            FPS_23_976,
            FPS_50,
            FPS_59_94,
        ]
        assert [option.key for option in FRAME_RATE_720.options] == [
            "24000/1001",
            "50/1",
            "60000/1001",
        ]
        assert [FrameRate.parse(option.key) for option in FRAME_RATE_720.options] == [
            option.value for option in FRAME_RATE_720.options
        ]
        for refused in (FPS_24, FPS_25, FPS_29_97):
            with pytest.raises(KeyError):
                FRAME_RATE_720.option(refused)

    def test_both_choices_are_the_same_setting_of_the_project(self) -> None:
        assert FRAME_RATE_720.field == FRAME_RATE.field == "frame_rate"
        assert FRAME_RATE_720.title == FRAME_RATE.title
        assert not FRAME_RATE_720.affects_size
        assert setting("frame_rate") is FRAME_RATE  # the 1080 one stays the table's entry

    def test_every_rate_of_a_720_disc_says_what_was_tried_on_a_player(self) -> None:
        # 720p at 50 was played in part (a Panasonic DP-UB150, 2026-12-11); the two others were not
        for option in FRAME_RATE_720.options:
            tried = option.value == FPS_50
            needle = "essayé en partie" if tried else "pas encore essayé"
            assert needle in option.hint, option.key

    def test_the_rates_of_both_formats_are_named(self) -> None:
        assert [frame_rate_name(rate) for rate in (FPS_23_976, FPS_50, FPS_59_94)] == [
            "23.976 i/s",
            "50 i/s",
            "59.94 i/s",
        ]
        # one of neither list is still said as it is
        assert frame_rate_name(FPS_24) == "24 i/s"

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_rates_of_a_720_disc_are_named_in_the_language_of_the_interface(
        self, name: str, language: None
    ) -> None:
        i18n.install(name)
        assert [frame_rate_name(rate) for rate in (FPS_23_976, FPS_50, FPS_59_94)] == [
            "23.976 fps",
            "50 fps",
            "59.94 fps",
        ]

    @pytest.mark.parametrize("name", ["fr", *LANGUAGES])
    def test_the_texts_follow_the_language_of_the_interface(
        self, name: str, language: None
    ) -> None:
        i18n.install(name)
        for each in (VIDEO_FORMAT, FRAME_RATE_720):
            assert each.heading == tr(each.title)
            for option in each.options:
                assert option.name == tr(option.label)
                assert option.tooltip == (tr(option.hint) if option.hint else "")

    @pytest.mark.parametrize("name", LANGUAGES)
    @pytest.mark.parametrize("each", [VIDEO_FORMAT, FRAME_RATE_720], ids=lambda each: each.title)
    def test_strings_are_translated_in_every_catalog(
        self, name: str, each: DiscSetting, language: None
    ) -> None:
        assert i18n.install(name) == name
        leftover = FRENCH if name == "en" else FRENCH_ONLY
        for what, source in texts(each):
            shown = tr(source)
            assert shown != source or source in NEUTRAL, f"{name}: {what} is not translated"
            assert not leftover.search(shown), f"{name}: {what} is still French: {shown}"

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_every_translation_says_that_it_is_experimental(
        self, name: str, language: None
    ) -> None:
        i18n.install(name)
        said = {
            "en": "xperimental",
            "de": "xperimentell",
            "es": "xperimental",
            "it": "perimentale",
            "pl": "ksperymentaln",
        }[name]
        assert said in VIDEO_FORMAT.option(VideoFormat.HD_720).name
        assert said in VIDEO_FORMAT.option(VideoFormat.HD_720).tooltip
        assert said not in VIDEO_FORMAT.option(VideoFormat.HD_1080).name

    def test_the_english_names(self, language: None) -> None:
        i18n.install("en")
        assert tr(VIDEO_FORMAT.title) == "Video format"
        assert [tr(option.label) for option in VIDEO_FORMAT.options] == [
            "1080 (1920 × 1080)",
            "720p (1280 × 720), experimental",
        ]
        assert [tr(option.label) for option in FRAME_RATE_720.options] == [
            "23.976 fps",
            "50 fps",
            "59.94 fps",
        ]


class TestTheAc3BitRate:
    """The bit rate of the AC-3 sound that the disc gets by conversion: the last setting."""

    def test_it_is_the_last_setting_and_its_field_is_the_one_of_the_project(self) -> None:
        assert AC3_BIT_RATE.field == "ac3_bit_rate"
        assert DISC_SETTINGS[-1] is AC3_BIT_RATE
        assert setting("ac3_bit_rate") is AC3_BIT_RATE
        assert AC3_BIT_RATE.field in {field.name for field in dataclasses.fields(DiscSettings)}

    def test_it_offers_automatic_first_and_then_the_rates_of_the_enumeration(self) -> None:
        values = [option.value for option in AC3_BIT_RATE.options]
        assert values == list(Ac3BitRate)
        assert values[0] is Ac3BitRate.AUTO is DiscSettings().ac3_bit_rate
        assert [option.key for option in AC3_BIT_RATE.options] == [
            "auto",
            "192",
            "224",
            "256",
            "320",
            "384",
            "448",
            "512",
            "576",
            "640",
        ]
        for option in AC3_BIT_RATE.options[1:]:  # the name of a rate is what the encoder is asked
            assert option.label == f"{option.key} kb/s"

    def test_the_automatic_choice_says_what_a_disc_always_had(self) -> None:
        automatic = AC3_BIT_RATE.option(Ac3BitRate.AUTO)
        assert "192" in automatic.label and "448" in automatic.label
        assert "192 kb/s pour une piste stéréo, 448 kb/s à partir de 6 canaux" in automatic.hint
        assert "a toujours écrit" in automatic.hint

    def test_every_choice_says_that_a_copied_track_keeps_its_rate(self) -> None:
        for option in AC3_BIT_RATE.options:
            assert "garde son débit" in option.hint, option.key
            assert "convertie" in option.hint, option.key  # only the converted ones: say so

    def test_the_rates_above_the_448_say_that_a_stereo_track_gains_nothing(self) -> None:
        for rate in (Ac3BitRate.K512, Ac3BitRate.K576, Ac3BitRate.K640):
            assert "stéréo n'y gagne rien au-delà de 448 kb/s" in AC3_BIT_RATE.option(rate).hint
        assert "stéréo" not in AC3_BIT_RATE.option(Ac3BitRate.K384).hint
        assert "Le maximum d'un AC-3 sur Blu-ray" in AC3_BIT_RATE.option(Ac3BitRate.K640).hint

    def test_it_does_not_change_the_menu_of_the_gauge(self) -> None:
        # the gauge offers the settings that name a size (the disc, the quality); the size that it
        # shows follows the project, so it follows this rate as well (a test of the pipeline,
        # TestDiscUsage, shows it): there is no need to offer it a second time
        assert not AC3_BIT_RATE.affects_size

    def test_a_value_that_is_not_offered_is_refused(self) -> None:
        with pytest.raises(KeyError):
            AC3_BIT_RATE.option(VideoQuality.FIT)

    @pytest.mark.parametrize(
        ("name", "title", "automatic", "rate"),
        [
            ("fr", "Débit AC-3", "Automatique (192 / 448 kb/s)", "384 kb/s"),
            ("en", "AC-3 bit rate", "Automatic (192 / 448 kb/s)", "384 kb/s"),
            ("de", "AC-3-Bitrate", "Automatisch (192 / 448 kbit/s)", "384 kbit/s"),
            ("es", "Tasa de bits AC-3", "Automática (192 / 448 kb/s)", "384 kb/s"),
            ("it", "Bitrate AC-3", "Automatico (192 / 448 kb/s)", "384 kb/s"),
            ("pl", "Przepływność AC-3", "Automatyczna (192 / 448 kb/s)", "384 kb/s"),
        ],
    )
    def test_it_is_named_in_the_language_of_the_interface(
        self, name: str, title: str, automatic: str, rate: str, language: None
    ) -> None:
        i18n.install(name)
        assert AC3_BIT_RATE.heading == title
        assert AC3_BIT_RATE.option(Ac3BitRate.AUTO).name == automatic
        assert AC3_BIT_RATE.option(Ac3BitRate.K384).name == rate


class TestTheLoudnessToggle:
    """The loudness of the disc is on or off: a box, not a list, so it is a toggle of its own and
    stays out of ``DISC_SETTINGS`` (which the tests of the dialog, of the gauge and of the phone
    walk, expecting a list of values in each of its entries).
    """

    def test_it_is_a_toggle_and_not_a_setting(self) -> None:
        assert DISC_TOGGLES == (NORMALIZE_LOUDNESS, SUBTITLE_BOX)  # the box came with 1.5.0
        assert NORMALIZE_LOUDNESS.field == "normalize_loudness"
        assert NORMALIZE_LOUDNESS.field not in [each.field for each in DISC_SETTINGS]
        assert toggle("normalize_loudness") is NORMALIZE_LOUDNESS

    def test_its_field_is_a_bool_of_the_project_that_is_off_by_default(self) -> None:
        fields = {field.name: field for field in dataclasses.fields(DiscSettings)}
        assert NORMALIZE_LOUDNESS.field in fields
        assert DiscSettings().normalize_loudness is False

    def test_the_settings_are_unchanged_by_it(self) -> None:
        assert [each.field for each in DISC_SETTINGS] == list(EXPECTED)  # not one more

    def test_the_title_is_the_heading_of_the_undo_step_for_a_setting_and_for_a_toggle(
        self, language: None
    ) -> None:
        assert field_heading("normalize_loudness") == NORMALIZE_LOUDNESS.heading
        assert NORMALIZE_LOUDNESS.title == "Normalisation du volume"
        assert field_heading("video_quality") == VIDEO_QUALITY.heading
        for each in DISC_SETTINGS:
            assert field_heading(each.field) == each.heading
        i18n.install("en")
        assert field_heading("normalize_loudness") == "Volume normalization"
        assert field_heading("ac3_bit_rate") == "AC-3 bit rate"

    @pytest.mark.parametrize("field", ["volume_label", "name", "", "normalize", "normalize_loud"])
    def test_a_field_that_is_not_a_choice_is_refused(self, field: str) -> None:
        with pytest.raises(KeyError):
            toggle(field)
        with pytest.raises(KeyError):
            field_heading(field)

    def test_a_setting_is_not_a_toggle_and_a_toggle_is_not_a_setting(self) -> None:
        with pytest.raises(KeyError):
            toggle("disc_type")
        with pytest.raises(KeyError):
            setting("normalize_loudness")

    def test_its_two_values_are_keys_that_the_phone_sends_back(self) -> None:
        assert (KEY_OFF, KEY_ON) == ("off", "on")
        assert NORMALIZE_LOUDNESS.key(True) == "on" and NORMALIZE_LOUDNESS.key(False) == "off"
        assert NORMALIZE_LOUDNESS.value("on") is True
        assert NORMALIZE_LOUDNESS.value("off") is False
        for wrong in ("", "ON", "true", "1", "yes", "auto", " on"):
            with pytest.raises(ValueError):
                NORMALIZE_LOUDNESS.value(wrong)

    def test_it_lists_off_first_as_the_disc_has_it_by_default(self, language: None) -> None:
        assert [key for key, _ in NORMALIZE_LOUDNESS.options()] == ["off", "on"]
        assert NORMALIZE_LOUDNESS.options() == [
            ("off", NORMALIZE_LOUDNESS.value_name(False)),
            ("on", NORMALIZE_LOUDNESS.value_name(True)),
        ]
        assert [name for _, name in NORMALIZE_LOUDNESS.options()] == ["Non", "Oui"]

    def test_its_texts_say_the_numbers_of_the_writer(self) -> None:
        # the box cannot announce another level than the one the writer reaches: the numbers are
        # filled in from the module that holds them
        assert f"{loudness.TARGET_I:g} LUFS" in NORMALIZE_LOUDNESS.name
        assert f"{loudness.TARGET_I:g} LUFS" in NORMALIZE_LOUDNESS.tooltip
        assert f"{loudness.TARGET_TP:g} dBTP" in NORMALIZE_LOUDNESS.tooltip
        assert "{" not in NORMALIZE_LOUDNESS.name + NORMALIZE_LOUDNESS.tooltip  # all filled in
        assert "-23 LUFS" in NORMALIZE_LOUDNESS.name
        assert "-2 dBTP" in NORMALIZE_LOUDNESS.tooltip

    def test_its_texts_follow_the_numbers(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(loudness, "TARGET_I", -18.0)
        monkeypatch.setattr(loudness, "TARGET_TP", -1.0)
        assert "-18 LUFS" in NORMALIZE_LOUDNESS.name and "-18 LUFS" in NORMALIZE_LOUDNESS.tooltip
        assert "-1 dBTP" in NORMALIZE_LOUDNESS.tooltip
        assert "-23" not in NORMALIZE_LOUDNESS.name + NORMALIZE_LOUDNESS.tooltip

    def test_its_tooltip_says_what_the_user_cannot_see_from_the_box(self) -> None:
        hint = NORMALIZE_LOUDNESS.hint
        assert "n'est jamais touché" in hint  # a sound that is kept
        assert "(DTS, LPCM, AC-3 gardé)" in hint
        assert "Une piste AC-3 qui serait copiée est ré-encodée, avec une petite perte" in hint
        assert "jamais essayé sur une platine" in hint  # nothing was tried on a player
        assert "mesure logicielle (ebur128, environ 1 LU)" in hint  # how it was verified
        assert "gain constant" in hint and "dynamique" in hint  # not a compressor
        assert "xpérimental" not in hint.lower()  # the sound written is the AC-3 of every disc

    def test_the_texts_are_not_translated_at_import(self, language: None) -> None:
        i18n.install("en")
        assert NORMALIZE_LOUDNESS.title == "Normalisation du volume"
        assert NORMALIZE_LOUDNESS.heading == "Volume normalization"
        assert NORMALIZE_LOUDNESS.name == "Normalize the volume (EBU R128, -23 LUFS)"

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_every_text_is_translated_in_every_catalog(self, name: str, language: None) -> None:
        assert i18n.install(name) == name
        leftover = FRENCH if name == "en" else FRENCH_ONLY
        for what, source in (
            ("title", NORMALIZE_LOUDNESS.title),
            ("label", NORMALIZE_LOUDNESS.label),
            ("hint", NORMALIZE_LOUDNESS.hint),
            ("on", NORMALIZE_LOUDNESS.on),
            ("off", NORMALIZE_LOUDNESS.off),
        ):
            shown = tr(source)
            assert shown != source, f"{name}: {what} is not translated"
            assert not leftover.search(shown), f"{name}: {what} is still French: {shown}"
        # the same fields in every language: a catalog cannot drop a number
        assert "{target:g}" in tr(NORMALIZE_LOUDNESS.label)
        assert "{target:g}" in tr(NORMALIZE_LOUDNESS.hint)
        assert "{peak:g}" in tr(NORMALIZE_LOUDNESS.hint)

    @pytest.mark.parametrize(
        ("name", "title", "yes", "no"),
        [
            ("fr", "Normalisation du volume", "Oui", "Non"),
            ("en", "Volume normalization", "Yes", "No"),
            ("de", "Lautstärkenormalisierung", "Ja", "Nein"),
            ("es", "Normalización del volumen", "Sí", "No"),
            ("it", "Normalizzazione del volume", "Sì", "No"),
            ("pl", "Normalizacja głośności", "Tak", "Nie"),
        ],
    )
    def test_it_is_named_in_the_language_of_the_interface(
        self, name: str, title: str, yes: str, no: str, language: None
    ) -> None:
        i18n.install(name)
        assert NORMALIZE_LOUDNESS.heading == title
        assert NORMALIZE_LOUDNESS.value_name(True) == yes
        assert NORMALIZE_LOUDNESS.value_name(False) == no
        assert "-23 LUFS" in NORMALIZE_LOUDNESS.name  # the number is not translated away
        assert "-23 LUFS" in NORMALIZE_LOUDNESS.tooltip

    @pytest.mark.parametrize("name", ["fr", *LANGUAGES])
    def test_every_language_says_that_nothing_was_tried_on_a_player(
        self, name: str, language: None
    ) -> None:
        i18n.install(name)
        said = {
            "fr": "jamais essayé sur une platine",
            "en": "never tried on a player",
            "de": "nie auf einem Player ausprobiert",
            "es": "nunca probado en un reproductor",
            "it": "mai provato su un lettore",
            "pl": "nigdy na odtwarzaczu",
        }[name]
        assert said in NORMALIZE_LOUDNESS.tooltip

    def test_it_is_a_value(self) -> None:
        with pytest.raises(AttributeError):
            NORMALIZE_LOUDNESS.field = "other"  # type: ignore[misc]
        other = DiscToggle("normalize_loudness", "a", "b", "c")
        assert (other.on, other.off) == ("Oui", "Non")  # the defaults of every toggle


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
