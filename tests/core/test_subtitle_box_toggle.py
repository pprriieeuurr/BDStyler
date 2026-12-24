"""The box behind the subtitles as a choice of the disc: a toggle of the table of choices, in the
five languages, labelled EXPERIMENTAL everywhere it is shown (release 1.5).
"""

from __future__ import annotations

import dataclasses
import re

import pytest

from bdstyler import i18n
from bdstyler.core.disc_choices import (
    DISC_SETTINGS,
    DISC_TOGGLES,
    NORMALIZE_LOUDNESS,
    SUBTITLE_BOX,
    field_heading,
    toggle,
)
from bdstyler.i18n import tr
from bdstyler.models import DiscSettings

LANGUAGES = ("fr", "en", "de", "es", "it", "pl")
#: What says "experimental" in each language (the label of the box and its tooltip).
EXPERIMENTAL = {
    "fr": "expérimental",
    "en": "experimental",
    "de": "experimentell",
    "es": "experimental",
    "it": "sperimentale",
    "pl": "eksperymentaln",
}
#: What says that no player was tried with it.
NOT_TRIED = {
    "fr": "jamais essayé sur une platine",
    "en": "never tried on a player",
    "de": "noch nie auf einem Player ausprobiert",
    "es": "nunca probado en un reproductor",
    "it": "mai provato su un lettore",
    "pl": "nigdy niewypróbowane na odtwarzaczu",
}
#: What only French writes: a text that is neither the source nor translated shows through.
FRENCH_ONLY = re.compile(r"[çâêîôûëïÿœæ«»]| [:;?!](?=\s|$)")


def test_it_is_the_second_toggle_of_the_table_and_not_a_setting() -> None:
    assert DISC_TOGGLES == (NORMALIZE_LOUDNESS, SUBTITLE_BOX)
    assert toggle("subtitle_box") is SUBTITLE_BOX
    assert SUBTITLE_BOX.field not in [each.field for each in DISC_SETTINGS]


def test_its_field_is_a_bool_of_the_project_that_is_off_by_default() -> None:
    fields = {field.name: field for field in dataclasses.fields(DiscSettings)}
    assert SUBTITLE_BOX.field in fields
    assert DiscSettings().subtitle_box is False


def test_the_title_is_the_heading_of_the_undo_step(language: None) -> None:
    assert SUBTITLE_BOX.title == "Fond des sous-titres"
    assert field_heading("subtitle_box") == SUBTITLE_BOX.heading == "Fond des sous-titres"
    i18n.install("en")
    assert field_heading("subtitle_box") == "Subtitle background"


def test_its_values_are_the_keys_that_the_phone_sends_back() -> None:
    assert SUBTITLE_BOX.key(True) == "on" and SUBTITLE_BOX.key(False) == "off"
    assert SUBTITLE_BOX.value("on") is True and SUBTITLE_BOX.value("off") is False
    assert [key for key, _ in SUBTITLE_BOX.options()] == ["off", "on"]  # off first: the default
    with pytest.raises(ValueError):
        SUBTITLE_BOX.value("yes")


@pytest.mark.parametrize("name", LANGUAGES)
class TestEverywhereItIsShownItIsExperimental:
    def test_the_label_of_the_box_says_it(self, name: str, language: None) -> None:
        i18n.install(name)
        assert EXPERIMENTAL[name] in SUBTITLE_BOX.name.lower()

    def test_the_tooltip_says_it_and_that_no_player_was_tried(
        self, name: str, language: None
    ) -> None:
        i18n.install(name)
        assert EXPERIMENTAL[name] in SUBTITLE_BOX.tooltip.lower()
        assert NOT_TRIED[name] in SUBTITLE_BOX.tooltip

    def test_every_text_is_translated(self, name: str, language: None) -> None:
        assert i18n.install(name) == name
        for what, source in (
            ("title", SUBTITLE_BOX.title),
            ("label", SUBTITLE_BOX.label),
            ("hint", SUBTITLE_BOX.hint),
        ):
            shown = tr(source)
            if name == "fr":
                assert shown == source
                continue
            assert shown != source, f"{name}: {what} is not translated"
            assert not FRENCH_ONLY.search(shown), f"{name}: {what} is still French: {shown}"


def test_its_texts_are_not_translated_at_import(language: None) -> None:
    i18n.install("en")
    assert SUBTITLE_BOX.title == "Fond des sous-titres"
    assert SUBTITLE_BOX.name == "Box behind the text (experimental)"
