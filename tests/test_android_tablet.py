"""The tablet window of the Android application keeps what it shares with the window of 2.0 of
the computer: the looks that the user can choose, the sizes of the panels, the levels of the gauge
of the disc. ``test_android_glyphs.py`` holds the colors and the icons,
``test_android_editor_kotlin.py`` the changes asked of the editor. The documents that say when the
window shows up say it as the code does.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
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
    # The window has the one of the computer until the user chooses: the system's.
    default = next(name for name, key in declared if key == settings.DEFAULT_APPEARANCE)
    assert default == "SYSTEM"
    assert f"?: {default}" in source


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


def function(source: str, name: str) -> str:
    """A function of a Kotlin file, from its declaration to the brace that closes it."""
    start = source.index(f"fun {name}(")
    return source[start : source.index("\n}\n", start)]


def number(pattern: str, source: str) -> int:
    found = re.search(pattern, source)
    assert found is not None, pattern
    return int(found[1])


def test_the_names_of_the_groups_of_the_toolbar_have_the_room_they_ask_for() -> None:
    """A text that gives its size alone has the line of the theme, 24 sp: a button of the toolbar
    (its icon, its name) and the name of its group were 80 dp tall in a toolbar of 72, and the name
    of the group, which comes last, was cut at its foot. Each line is now given, the whole fits
    the toolbar of the desktop, and the toolbar grows with a larger font in place of cutting."""
    widgets, bars = kotlin("TabletWidgets.kt"), kotlin("TabletBars.kt")
    button, caption, toolbar = (
        function(widgets, "ToolButton"),
        function(widgets, "CaptionText"),
        function(bars, "TabletToolbar"),
    )
    assert "lineHeight = TOOL_LABEL_LINE" in button
    assert "lineHeight = CAPTION_LINE" in caption
    label = number(r"val TOOL_LABEL_LINE = (\d+)\.sp", widgets)
    name = number(r"val CAPTION_LINE = (\d+)\.sp", widgets)
    icon = number(r"GlyphIcon\(icon, tint = color, size = (\d+)\.dp\)", button)
    between = number(r"spacedBy\((\d+)\.dp\)", button)
    inside = number(r"padding\(horizontal = \d+\.dp, vertical = (\d+)\.dp\)", button)
    around = number(r"padding\(horizontal = \d+\.dp, vertical = (\d+)\.dp\)", toolbar)
    group = 2 * around + 2 * inside + icon + between + label + name
    assert group <= tokens.COMPACT.toolbar_height == tokens.COMFORTABLE.toolbar_height
    assert "heightIn(min = metrics.toolbarHeight)" in toolbar
    assert ".height(metrics.toolbarHeight)" not in toolbar


def test_the_two_lines_of_the_title_of_the_project_fit_the_title_bar() -> None:
    """The name of the project and its state, one over the other, gave their size alone: each had
    the line of the theme, 24 sp, and the two asked for 48 dp in a bar of 52 (more with a larger
    font, and then they went over the toolbar). Each line is now given."""
    bars = kotlin("TabletBars.kt")
    title = function(bars, "TabletTitleBar")
    assert "lineHeight = NAME_LINE" in title and "lineHeight = STATE_LINE" in title
    lines = number(r"val NAME_LINE = (\d+)\.sp", bars) + number(r"val STATE_LINE = (\d+)\.sp", bars)
    smallest = min(metrics(kotlin("Theme.kt"), name)[0] for name in ("COMFORTABLE", "COMPACT"))
    assert lines <= smallest


def test_the_list_of_videos_is_not_hidden_behind_the_window_of_the_compilation() -> None:
    """The list of the videos is drawn in the screen of the activity, and a dialog is a window of
    its own, above it: the Choose of a missing video, in the Compile window of the tablet, opened
    the list behind it. The window steps aside while the list is shown."""
    assert re.search(r"if \(compile && !covered\) \{\s*CompileDialog\(", kotlin("TabletEditor.kt"))
    assert "covered = videos != null" in kotlin("EditorScreen.kt")
    # What was chosen in the window survives its stepping aside: the draft is held above it.
    editor = kotlin("TabletEditor.kt")
    assert editor.index("val draft = rememberSaveable") < editor.index("if (compile && !covered)")
    assert "DiscTab(editor, busy, draft, jump)" in editor
    assert "var draft by rememberSaveable" not in kotlin("DiscTab.kt")


def test_the_tablet_says_why_an_element_is_not_drawn() -> None:
    """The phone writes it under the menu; the tablet showed the hatched box alone."""
    canvas = function(kotlin("TabletCanvas.kt"), "CanvasViewport")
    assert "pictures.values.mapNotNull { it.error }.distinct()" in canvas
    assert "for (error in errors) ErrorText(error)" in canvas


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


#: The sentence that lists what the tablet window lacks, in each document that does: its language
#: and the words it starts with (in the lower case and on one line).
LIMIT_SENTENCES = (
    ("README.md", "en", "not there, compared with the computer"),
    ("CHANGELOG.md", "en", "not there, compared with the computer"),
    (
        "docs/advanced-guide/11-android.md",
        "en",
        "not in the tablet window, compared with the computer",
    ),
    ("docs/user-guide/en/12-android.md", "en", "not there yet, compared with the computer"),
    ("docs/user-guide/fr/12-android.md", "fr", "pas encore là, par rapport à l'ordinateur"),
    ("docs/user-guide/de/12-android.md", "de", "noch nicht dabei, verglichen mit dem computer"),
    ("docs/user-guide/es/12-android.md", "es", "todavía no están, respecto al ordenador"),
    ("docs/user-guide/it/12-android.md", "it", "non ancora presenti, rispetto al computer"),
)
#: The nine things that the tablet window lacks, in the words of each language: the same nine, in
#: the same order, in every document. The names are those of the computer's guide.
LIMITS = {
    "en": (
        "selecting several elements",
        "copy and paste between menus",
        "your own templates",
        "the grid and the safe areas",
        "the rulers and guides",
        "grouping and distributing elements",
        "the simulation",
        "burning",
        "a main color other than blue",
    ),
    "fr": (
        "sélectionner plusieurs éléments",
        "copier et coller d'un menu à l'autre",
        "vos propres modèles",
        "la grille et les zones de sécurité",
        "les règles et les repères",
        "le groupement et la répartition des éléments",
        "la simulation",
        "la gravure",
        "une couleur principale autre que le bleu",
    ),
    "de": (
        "mehrere elemente auswählen",
        "zwischen menüs kopieren und einfügen",
        "eigene vorlagen",
        "das raster und die sicherheitsbereiche",
        "die lineale und hilfslinien",
        "das gruppieren und verteilen von elementen",
        "die simulation",
        "das brennen",
        "eine andere akzentfarbe als blau",
    ),
    "es": (
        "seleccionar varios elementos",
        "copiar y pegar de un menú a otro",
        "tus propias plantillas",
        "la cuadrícula y las zonas seguras",
        "las reglas y las guías",
        "agrupar y distribuir elementos",
        "la simulación",
        "la grabación",
        "un color principal distinto del azul",
    ),
    "it": (
        "selezionare più elementi",
        "copiare e incollare da un menu all'altro",
        "i tuoi modelli",
        "la griglia e le zone di sicurezza",
        "i righelli e le guide",
        "il raggruppamento e la distribuzione degli elementi",
        "la simulazione",
        "la masterizzazione",
        "un colore principale diverso dal blu",
    ),
}


def test_the_documents_give_one_list_of_what_the_tablet_window_lacks() -> None:
    """The window makes the changes of the phone's editor and has the other limits of the
    computer's: every document that lists them lists the same nine, in its own words, in the one
    sentence that does (the same words occur elsewhere in these documents, for the phone)."""
    assert set(LIMITS) == set(LANGUAGES)
    for name, language, marker in LIMIT_SENTENCES:
        text = " ".join((ROOT / name).read_text(encoding="utf-8").replace("*", "").lower().split())
        assert marker in text, name
        sentence = text[text.index(marker) :]
        last = LIMITS[language][-1]
        assert last in sentence, name
        sentence = sentence[: sentence.index(last) + len(last)]
        for limit in LIMITS[language]:
            assert limit in sentence, (name, limit)


def test_each_language_of_the_guide_says_that_a_tablet_has_shown_the_window_only_once() -> None:
    # The start of the warning that ends its section on tablets, in each language: a tablet has
    # shown the window once (the third beta), and no whole project has been edited on one.
    words = {
        "en": "A tablet has shown this window once",
        "fr": "Une tablette a affiché cette fenêtre une fois",
        "de": "Ein Tablet hat dieses Fenster einmal gezeigt",
        "es": "Una tableta ha mostrado esta ventana una vez",
        "it": "Un tablet ha mostrato questa finestra una volta",
    }
    assert set(words) == set(LANGUAGES)
    for language, said in words.items():
        text = (ROOT / "docs" / "user-guide" / language / "12-android.md").read_text(
            encoding="utf-8"
        )
        assert said in text, language


def test_the_tablet_says_over_which_title_a_pop_up_menu_is_shown() -> None:
    """A pop-up menu (issue #13) is not among the menus of the side panel: the row of its title is
    marked there while it is on the canvas, and the status bar names the title in place of "Menu 1
    of 2"."""
    window = function(kotlin("TabletEditor.kt"), "TabletEditor")
    assert "val markedTitle = titleId ?: project.popupOwner(menuId)?.id\n" in window
    sidebar = window[window.index("TabletSidebar(") : window.index("showTitle = {")]
    assert "markedTitle," in sidebar
    # and the Title tab of the inspector shows that title, not an invitation to choose one
    assert "val title = project.title(markedTitle)\n" in window
    status = " ".join(function(kotlin("TabletBars.kt"), "TabletStatusBar").split())
    assert (
        "if (owner == null) { stringResource(R.string.status_menu, number, project.menus.size) } "
        "else { stringResource(R.string.menu_popup_of, owner.name) }" in status
    )


def test_each_language_of_the_guide_names_the_commands_of_a_pop_up_menu_as_they_read() -> None:
    commands = (
        "title_popup_create",
        "title_popup_edit",
        "title_popup_again",
        "title_popup_remove",
        "popup_close",
    )
    for language in LANGUAGES:
        folder = "values" if language == "en" else f"values-{language}"
        file = ROOT / "android" / "app" / "src" / "main" / "res" / folder / "strings.xml"
        shown = {each.get("name"): each.text or "" for each in ET.parse(file).getroot()}
        path = ROOT / "docs" / "user-guide" / language / "12-android.md"
        text = " ".join(path.read_text(encoding="utf-8").split())
        for name in commands:
            assert f"**{shown[name]}**" in text, (language, name)
        before, _, _ = shown["menu_popup_of"].partition("%1$s")  # then the name of a title
        assert text.count(f"**{before}") == 2, language  # on the phone, and on a tablet
