"""The tablet window of the Android application keeps what it shares with the window of 2.0 of
the computer: the looks that the user can choose, the sizes of the panels, the levels of the gauge
of the disc. ``test_android_glyphs.py`` holds the colors and the icons,
``test_android_editor_kotlin.py`` the changes asked of the editor. The documents that say when the
window shows up say it as the code does.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from bdstyler.core import settings
from bdstyler.core.pipeline import UsageLevel
from bdstyler.gui import size_gauge
from bdstyler.gui.design import tokens

ROOT = Path(__file__).resolve().parents[1]
KOTLIN = ROOT / "android" / "app" / "src" / "main" / "kotlin" / "fr" / "pprriieeuurr" / "bdstyler"
LANGUAGES = ("en", "fr", "de", "es", "it")


def kotlin(name: str) -> str:
    return (KOTLIN / name).read_text(encoding="utf-8")


def dp(source: str, name: str) -> int:
    found = re.search(rf"\bval {name} = (\d+)\.dp\b", source)
    assert found is not None, name
    return int(found.group(1))


def test_the_looks_to_choose_from_are_those_of_the_computer() -> None:
    source = kotlin("UiSettings.kt")
    declared = re.findall(r'^\s+([A-Z]+)\("(\w+)"\)', source, re.MULTILINE)
    assert tuple(key for _, key in declared) == settings.APPEARANCES
    # The first of the three is the one that the window has until the user chooses.
    assert declared[0][1] == settings.DEFAULT_APPEARANCE
    assert "?: DARK" in source


def test_a_phone_keeps_the_scheme_of_the_system_and_a_tablet_takes_the_window() -> None:
    theme = kotlin("Theme.kt")
    assert "if (tablet) bdColorScheme(palette) else if (dark) darkColorScheme()" in theme
    assert "val dark = if (tablet) appearance.isDark(system) else system" in theme


def metrics(source: str, name: str) -> list[int]:
    found = re.search(rf"\bval {name} = BdMetrics\((?:true|false)((?:, \d+\.dp){{6}})\)", source)
    assert found is not None, name
    return [int(each) for each in re.findall(r"(\d+)\.dp", found.group(1))]


@pytest.mark.parametrize(
    ("name", "desktop"), [("COMFORTABLE", tokens.COMFORTABLE), ("COMPACT", tokens.COMPACT)]
)
def test_the_panels_have_the_widths_of_the_desktop(name: str, desktop: tokens.Metrics) -> None:
    title, toolbar, status, sidebar, inspector, thumbnail = metrics(kotlin("Theme.kt"), name)
    assert (sidebar, inspector, thumbnail) == (
        desktop.sidebar_width,
        desktop.inspector_width,
        desktop.thumbnail_width,
    )
    assert toolbar == desktop.toolbar_height
    # The bars may be taller than on a computer, for a finger, never shorter.
    assert title >= desktop.title_height
    assert status >= desktop.status_height


def test_a_narrow_window_is_compact_where_the_desktop_says() -> None:
    assert f"COMPACT_BELOW = {tokens._COMPACT_BELOW}.dp" in kotlin("Theme.kt")


def test_the_gauge_draws_each_level_that_the_core_gives() -> None:
    state = kotlin("EditorState.kt")
    documented = re.search(r"`level` is ((?:`\w+`(?:, | or )?)+)", state)
    assert documented is not None
    assert set(re.findall(r"`(\w+)`", documented.group(1))) == {each.value for each in UsageLevel}
    bars = kotlin("TabletBars.kt")
    tones = re.search(r"val tone = when \(usage\?\.level\) \{(.*?)else -> null", bars, re.DOTALL)
    assert tones is not None
    drawn = set(re.findall(r'"(\w+)"', tones.group(1)))
    # What is not known, or not complete, has no color: nothing to say about its size yet.
    assert drawn == {each.value for each in UsageLevel} - {"unknown", "incomplete"}


def test_the_gauge_has_the_color_that_the_window_gives_each_level() -> None:
    # The tone of each level on the computer, and the color of each tone. The success of a disc that
    # fits is the main color (``fits_color``): blue, the only main color of the tablet.
    colors = {"success": "accent", "warning": "warning", "error": "danger"}
    expected = {level.value: colors[tone] for level, tone in size_gauge._TONES.items()}
    assert tokens.fits_color(tokens.DARK) == tokens.DARK.accent
    assert tokens.fits_color(tokens.LIGHT) == tokens.LIGHT.accent
    bars = kotlin("TabletBars.kt")
    tones = re.search(r"val tone = when \(usage\?\.level\) \{(.*?)else -> null", bars, re.DOTALL)
    assert tones is not None
    found: dict[str, str] = {}
    for levels, color in re.findall(r'((?:"\w+"(?:, )?)+) -> bd\.(\w+)', tones.group(1)):
        for level in re.findall(r'"(\w+)"', levels):
            found[level] = color
    assert found == expected


def test_the_size_that_makes_a_window_a_tablet_is_the_one_the_documents_give() -> None:
    theme = kotlin("Theme.kt")
    width = dp(theme, "TABLET_MIN_WIDTH")
    height = dp(theme, "TABLET_MIN_HEIGHT")
    assert (width, height) == (840, 480)
    documents = [
        ROOT / "README.md",
        ROOT / "CHANGELOG.md",
        ROOT / "docs" / "advanced-guide" / "11-android.md",
        *(ROOT / "docs" / "user-guide" / language / "12-android.md" for language in LANGUAGES),
    ]
    for document in documents:
        text = document.read_text(encoding="utf-8")
        assert f"{width} dp" in text, document.name
        assert f"{height} dp" in text, document.name


def test_each_language_of_the_guide_names_the_colors_of_the_gauge_as_it_draws_them() -> None:
    # The main color (blue, the only one of the tablet), amber and red, in the words of each
    # language: the words that the guide of the computer uses for them.
    words = {
        "en": "blue, amber or red",
        "fr": "bleu, ambre ou rouge",
        "de": "Blau, Bernstein oder Rot",
        "es": "azul, ámbar o rojo",
        "it": "blu, ambra o rosso",
    }
    assert set(words) == set(LANGUAGES)
    for language, said in words.items():
        path = ROOT / "docs" / "user-guide" / language / "12-android.md"
        assert said in " ".join(path.read_text(encoding="utf-8").split()), language


def test_the_documents_give_one_list_of_what_the_tablet_window_lacks() -> None:
    """The window makes the changes of the phone's editor and has the rest of the limits of the
    computer's: every document that lists them lists them all."""
    limits = (
        "selecting several elements",
        "copy and paste between menus",
        "the grid and the safe areas",
        "the rulers and guides",
        "grouping and distributing elements",
        "burning",
        "a main color other than blue",
    )
    for document in (
        ROOT / "README.md",
        ROOT / "CHANGELOG.md",
        ROOT / "docs" / "advanced-guide" / "11-android.md",
        ROOT / "docs" / "user-guide" / "en" / "12-android.md",
    ):
        text = " ".join(document.read_text(encoding="utf-8").replace("*", "").lower().split())
        for limit in limits:
            assert limit in text, (document.name, limit)
        assert "simulation" in text, document.name
        assert re.search(r"your own templates|templates of your own", text), document.name


def test_each_language_of_the_guide_says_that_no_tablet_has_run_the_window() -> None:
    # The word of each language for a tablet, in the warning that ends its section on tablets.
    words = {
        "en": "No tablet",
        "fr": "Aucune tablette",
        "de": "Tablet wurde",
        "es": "Ninguna tableta",
        "it": "Nessun tablet",
    }
    assert set(words) == set(LANGUAGES)
    for language, said in words.items():
        text = (ROOT / "docs" / "user-guide" / language / "12-android.md").read_text(
            encoding="utf-8"
        )
        assert said in text, language
