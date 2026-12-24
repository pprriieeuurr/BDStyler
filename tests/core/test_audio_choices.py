"""The table of what a title does with the sound of a track: complete, translated, without Qt."""

from __future__ import annotations

import re
import subprocess
import sys

import pytest

from bdstyler import i18n
from bdstyler.core.audio_choices import AUDIO_MODE_OPTIONS, AudioModeOption, audio_mode_option
from bdstyler.i18n import tr
from bdstyler.models import AudioMode

LANGUAGES = ("en", "de", "es", "it", "pl")
#: What only French writes (the accents of the source, a space before ":" or "?"): a text that is
#: neither the source nor translated shows through. German, Spanish and Italian have accents of
#: their own, and Spanish and Italian quote with « » as French does.
FRENCH_ONLY = re.compile(r"[çâêîôûëïÿœæ]| [:;?!%](?=\s|$)")
#: What English never writes: more accents, and the quotes of French and of the others.
FRENCH = re.compile(r"[àâçéèêëîïôûùüÿœæ«»]| [:;?!%](?=\s|$)")
#: How each language says "experimental" (the capital of the hint, or not).
EXPERIMENTAL = {
    "fr": "xpérimental",
    "en": "xperimental",
    "de": "xperimentell",
    "es": "xperimental",
    "it": "perimentale",
    "pl": "ksperymentaln",
}


class TestTable:
    def test_it_offers_every_value_of_the_enumeration_once_in_its_order(self) -> None:
        assert [option.value for option in AUDIO_MODE_OPTIONS] == list(AudioMode)
        assert [option.value for option in AUDIO_MODE_OPTIONS] == [AudioMode.AUTO, AudioMode.KEEP]

    def test_the_first_is_what_a_track_always_had(self) -> None:
        assert AUDIO_MODE_OPTIONS[0].value is AudioMode.AUTO
        assert "C'est ce que BDStyler a toujours fait" in AUDIO_MODE_OPTIONS[0].hint

    def test_the_second_says_that_it_is_experimental_and_what_it_costs(self) -> None:
        keep = audio_mode_option(AudioMode.KEEP)
        assert "(expérimental)" in keep.label
        assert keep.hint.startswith("EXPÉRIMENTAL, pas encore essayé sur une platine")
        assert "beaucoup de place" in keep.hint  # the picture gets less
        assert "pas complétée par du silence" in keep.hint  # a copy that is short stops short
        assert "converti en AC-3, et la piste dit pourquoi" in keep.hint  # what cannot be kept
        assert "xpérimental" not in audio_mode_option(AudioMode.AUTO).label

    def test_the_first_says_that_a_copy_is_encoded_again_when_the_volume_is_normalized(
        self,
    ) -> None:
        # the copy is what a disc always had: the hint says so, and the one exception
        auto = audio_mode_option(AudioMode.AUTO).hint
        assert "Un son AC-3 conforme est copié tel quel" in auto
        assert "Si le volume y est normalisé, un son AC-3 qui serait copié est ré-encodé" in auto
        assert "(avec une petite perte)" in auto

    def test_the_second_says_that_the_normalization_does_not_touch_a_kept_sound(self) -> None:
        keep = audio_mode_option(AudioMode.KEEP).hint
        assert "ne touche pas un son gardé" in keep
        # a sound that the format cannot keep is converted, and then normalized like any other
        assert "un son converti est normalisé comme les autres" in keep

    def test_the_names_are_short_enough_for_a_narrow_list(self) -> None:
        # the list is as wide as its longest name, in a panel that has no room to spare
        assert max(len(option.label) for option in AUDIO_MODE_OPTIONS) <= 32

    def test_an_option_is_found_by_its_value(self) -> None:
        for option in AUDIO_MODE_OPTIONS:
            assert audio_mode_option(option.value) is option

    def test_a_value_that_is_not_offered_is_refused(self) -> None:
        for other in ("keep", "auto", None, 1):
            with pytest.raises(KeyError):
                audio_mode_option(other)  # type: ignore[arg-type]

    def test_the_options_are_values(self) -> None:
        with pytest.raises(AttributeError):
            AUDIO_MODE_OPTIONS[0].label = "autre"  # type: ignore[misc]
        assert AudioModeOption(AudioMode.AUTO, "x", "y") == AudioModeOption(
            AudioMode.AUTO, "x", "y"
        )


class TestTexts:
    @pytest.mark.parametrize("name", ["fr", *LANGUAGES])
    def test_the_texts_are_given_in_the_language_of_the_interface(
        self, name: str, language: None
    ) -> None:
        i18n.install(name)
        for option in AUDIO_MODE_OPTIONS:
            assert option.name == tr(option.label)
            assert option.tooltip == tr(option.hint)

    def test_the_texts_are_not_translated_at_import(self, language: None) -> None:
        # the table is built once: it keeps the source text, which tr() translates when shown
        i18n.install("en")
        assert AUDIO_MODE_OPTIONS[1].label == "Son d'origine (expérimental)"
        assert tr(AUDIO_MODE_OPTIONS[1].label) == "Original sound (experimental)"

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_every_text_is_translated_in_every_catalog(self, name: str, language: None) -> None:
        assert i18n.install(name) == name
        leftover = FRENCH if name == "en" else FRENCH_ONLY
        for option in AUDIO_MODE_OPTIONS:
            for what, source in (("label", option.label), ("hint", option.hint)):
                shown = tr(source)
                assert shown != source, f"{name}: {option.value} {what} is not translated"
                assert not leftover.search(shown), f"{name}: {option.value} {what}: {shown}"

    @pytest.mark.parametrize("name", ["fr", *LANGUAGES])
    def test_every_translation_says_that_the_original_sound_is_experimental(
        self, name: str, language: None
    ) -> None:
        i18n.install(name)
        keep = audio_mode_option(AudioMode.KEEP)
        said = EXPERIMENTAL[name]
        assert said in keep.name
        assert said in keep.tooltip.lower()  # the hint says it in capitals
        assert said not in audio_mode_option(AudioMode.AUTO).name

    @pytest.mark.parametrize(
        ("name", "auto", "keep"),
        [
            ("en", "encoded again (with a small loss)", "does not touch a kept sound"),
            ("de", "erneut kodiert (mit geringem Verlust)", "fasst einen behaltenen Ton nicht an"),
            (
                "es",
                "se codifica de nuevo (con una pequeña pérdida)",
                "no toca un sonido conservado",
            ),
            ("it", "viene codificato di nuovo (con una piccola perdita)", "non tocca un audio man"),
            (
                "pl",
                "jest kodowany ponownie (z niewielką stratą jakości)",
                "nie zmienia zachowanego dźwięku",
            ),
        ],
    )
    def test_every_translation_keeps_the_exception_of_the_normalization(
        self, name: str, auto: str, keep: str, language: None
    ) -> None:
        i18n.install(name)
        assert auto in audio_mode_option(AudioMode.AUTO).tooltip
        assert keep in audio_mode_option(AudioMode.KEEP).tooltip

    def test_the_english_names(self, language: None) -> None:
        i18n.install("en")
        assert [option.name for option in AUDIO_MODE_OPTIONS] == [
            "Converted to AC-3 if needed",
            "Original sound (experimental)",
        ]


def test_the_table_imports_without_qt() -> None:
    # the Android application reads it, and it has neither Qt nor the disc writer
    code = (
        "import sys\n"
        "import bdstyler.core.audio_choices\n"
        "print(','.join(m for m in ('PySide6', 'shiboken6', 'bdmvkit', 'udfkit') "
        "if m in sys.modules))\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == ""
