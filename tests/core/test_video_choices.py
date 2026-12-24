"""The table of the choices of the video of a title: complete, translated, without Qt."""

from __future__ import annotations

import subprocess
import sys

import pytest

from bdstyler import i18n
from bdstyler.core.disc_choices import VIDEO_FORMAT
from bdstyler.core.video_choices import DEINTERLACE_OPTIONS, VideoOption, deinterlace_option
from bdstyler.i18n import tr
from bdstyler.models import Deinterlace

LANGUAGES = ("en", "de", "es", "it", "pl")


class TestTable:
    def test_there_is_one_option_per_value_in_the_order_of_the_enumeration(self) -> None:
        assert [option.value for option in DEINTERLACE_OPTIONS] == list(Deinterlace)
        assert [option.value for option in DEINTERLACE_OPTIONS] == [
            Deinterlace.AUTO,
            Deinterlace.OFF,
            Deinterlace.ON,
            Deinterlace.FIELDS,
        ]

    def test_each_option_has_a_name_and_says_what_it_does(self) -> None:
        for option in DEINTERLACE_OPTIONS:
            assert option.label.strip() and option.hint.strip(), option.value
        assert len({option.label for option in DEINTERLACE_OPTIONS}) == len(DEINTERLACE_OPTIONS)
        assert len({option.hint for option in DEINTERLACE_OPTIONS}) == len(DEINTERLACE_OPTIONS)

    def test_an_option_is_found_by_its_value(self) -> None:
        for option in DEINTERLACE_OPTIONS:
            assert deinterlace_option(option.value) is option
        assert deinterlace_option(Deinterlace.OFF).label == "Ne pas désentrelacer"

    def test_a_value_that_is_not_offered_is_refused(self) -> None:
        with pytest.raises(KeyError):
            deinterlace_option("yadif")  # type: ignore[arg-type]
        with pytest.raises(KeyError):
            deinterlace_option("off")  # type: ignore[arg-type]  # the text, not the member

    def test_an_option_is_a_value_that_cannot_change(self) -> None:
        option = VideoOption(Deinterlace.AUTO, "a", "b")
        with pytest.raises(AttributeError):
            option.label = "c"  # type: ignore[misc]


class TestTexts:
    def test_the_source_texts_are_the_ones_of_the_interface(self) -> None:
        assert [option.label for option in DEINTERLACE_OPTIONS] == [
            "Automatique (selon l'analyse)",
            "Ne pas désentrelacer",
            "Toujours désentrelacer",
            "1080i natif (expérimental)",
        ]

    def test_the_hints_say_what_each_choice_does_and_where_it_stops(self) -> None:
        # the honest tooltips of the issue: what the analysis decides, the comb risk without the
        # filter, the softening of a progressive video, the order of the fields, the telecine, and
        # the progressive pictures stored as fields (PsF): the way out is the second choice
        auto, off, on, fields = (option.hint for option in DEINTERLACE_OPTIONS)
        assert "l'analyse" in auto and "télécinée" in auto and "trame du haut" in auto
        assert "PsF" in auto and f"« {DEINTERLACE_OPTIONS[1].label} »" in auto
        assert "peigne" in off
        assert "progressive" in on and "netteté" in on
        # the experimental choice says so, what it needs, and what happens when it cannot
        assert "EXPÉRIMENTAL" in fields and "essayées en partie sur une seule platine" in fields
        assert "à 25 i/s ; les trames faites d'images, pas encore" in fields
        assert "25 ou 29.97 i/s" in fields and "1920×1080" in fields and "4:2:0" in fields
        assert "mode automatique" in fields
        # the two ways to the fields, and where the rate of the disc is chosen (the compile window)
        assert "gardées" in fields and "progressive deux fois plus rapide" in fields
        assert "50 i/s sur 25" in fields and "59.94 ou 60 sur 29.97" in fields
        assert "« Cadence »" in fields and "guide avancé" not in fields

    def test_the_texts_are_not_translated_at_import(self, language: None) -> None:
        # the table is built once: it keeps the source text, which tr() translates when shown
        i18n.install("en")
        assert DEINTERLACE_OPTIONS[1].label == "Ne pas désentrelacer"
        assert tr(DEINTERLACE_OPTIONS[1].label) == "Do not deinterlace"

    @pytest.mark.parametrize("name", ["fr", *LANGUAGES])
    def test_the_texts_are_given_in_the_language_of_the_interface(
        self, name: str, language: None
    ) -> None:
        i18n.install(name)
        for option in DEINTERLACE_OPTIONS:
            assert option.name == tr(option.label)
            assert option.tooltip == tr(option.hint)
        i18n.install("en")  # the table follows a change of language
        assert deinterlace_option(Deinterlace.ON).name == "Always deinterlace"
        assert deinterlace_option(Deinterlace.AUTO).name == "Automatic (from the analysis)"

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_every_text_is_translated_in_every_catalog(self, name: str, language: None) -> None:
        assert i18n.install(name) == name
        for option in DEINTERLACE_OPTIONS:
            assert option.name.strip() and option.name != option.label, f"{name}: {option.value}"
            assert option.tooltip.strip() and option.tooltip != option.hint, (
                f"{name}: {option.value}"
            )


@pytest.mark.parametrize(
    ("name", "word"),
    [
        ("fr", "expérimental"),
        ("en", "experimental"),
        ("de", "experimentell"),
        ("es", "experimental"),
        ("it", "sperimentale"),
        ("pl", "eksperymentaln"),
    ],
)
def test_the_choice_that_keeps_the_fields_says_in_every_language_that_it_is_experimental(
    name: str, word: str, language: None
) -> None:
    assert i18n.install(name) == name
    option = deinterlace_option(Deinterlace.FIELDS)
    assert word in option.name.lower()
    assert word in option.tooltip.lower()
    # the others are not: only what has not been tried on a player carries the word
    for other in DEINTERLACE_OPTIONS:
        if other is not option:
            assert word not in (other.name + other.tooltip).lower(), (name, other.value)


@pytest.mark.parametrize("name", ["fr", *LANGUAGES])
def test_the_hint_of_the_fields_names_the_setting_of_the_rate_as_the_window_shows_it(
    name: str, language: None
) -> None:
    # the tooltip sends to the "frame rate" row of the compile window: the name must be the same
    # (the window itself is checked in tests/gui/test_compile_dialog_rate.py)
    assert i18n.install(name) == name
    setting = tr("Cadence :").rstrip(" :")
    assert setting != "Cadence" or name == "fr"
    tooltip = deinterlace_option(Deinterlace.FIELDS).tooltip
    assert any(
        quote.format(setting) in tooltip for quote in ("«{}»", "« {} »", "“{}”", "„{}“", "„{}”")
    )


def test_the_hint_of_the_fields_says_that_a_720p_disc_has_none() -> None:
    hint = deinterlace_option(Deinterlace.FIELDS).hint
    assert "disque 1080" in hint and "un disque 720p n'a pas de 1080i" in hint
    # the others do not speak of the format: only the choice that a 720 disc refuses does
    for other in DEINTERLACE_OPTIONS:
        if other.value is not Deinterlace.FIELDS:
            assert "720" not in other.hint, other.value


@pytest.mark.parametrize("name", ["fr", *LANGUAGES])
def test_the_hint_of_the_fields_names_the_setting_of_the_format_as_the_disc_settings_show_it(
    name: str, language: None
) -> None:
    # the tooltip sends to the "video format" setting of the disc: the name must be the same
    assert i18n.install(name) == name
    setting = tr(VIDEO_FORMAT.title)
    assert setting != VIDEO_FORMAT.title or name == "fr"
    tooltip = deinterlace_option(Deinterlace.FIELDS).tooltip
    assert any(
        quote.format(setting) in tooltip for quote in ("«{}»", "« {} »", "“{}”", "„{}“", "„{}”")
    )


def test_the_table_imports_without_qt() -> None:
    # the Android application reads it, and it has neither Qt nor the disc writer
    code = (
        "import sys\n"
        "import bdstyler.core.video_choices\n"
        "print(','.join(m for m in ('PySide6', 'shiboken6', 'bdmvkit', 'udfkit') "
        "if m in sys.modules))\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == ""
