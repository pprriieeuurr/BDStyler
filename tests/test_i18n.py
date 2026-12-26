"""Interface translation: reading of the catalogs, chosen language, ``tools/i18n.py`` tool, and
complete, up-to-date catalogs in the repository.
"""

from __future__ import annotations

import gettext
import importlib.util
import io
import re
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from xml.etree import ElementTree

import pytest

from bdstyler import i18n
from bdstyler.i18n import Message, PoError, compile_catalog, parse_po

ROOT = Path(__file__).resolve().parents[1]

EN_HEADER = (
    'msgid ""\n'
    'msgstr ""\n'
    '"Language: en\\n"\n'
    '"Content-Type: text/plain; charset=UTF-8\\n"\n'
    '"Plural-Forms: nplurals=2; plural=(n != 1);\\n"\n'
)
SAMPLE = (
    "# Commentaire du traducteur\n"
    + EN_HEADER
    + """
#: bdstyler/gui/a.py bdstyler/gui/b.py
#, python-brace-format
msgid "Titre {number}"
msgstr "Title {number}"

msgctxt "menu"
msgid "Titre"
msgstr "Heading"

msgid "{count} titre"
msgid_plural "{count} titres"
msgstr[0] "{count} title"
msgstr[1] "{count} titles"

#, fuzzy
msgid "Flou"
msgstr "Fuzzy"

msgid "Vide"
msgstr ""

msgid ""
"Deux lignes\\n"
"et des \\"guillemets\\" é"
msgstr ""
"Two lines\\n"
"and \\"quotes\\" e"

#~ msgid "Ancien"
#~ msgstr "Old"
"""
)


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("bdstyler_i18n_tool", ROOT / "tools" / "i18n.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses looks for it there
    spec.loader.exec_module(module)
    return module


tool = load_tool()


@pytest.fixture
def catalogs(tmp_path: Path) -> Iterator[Path]:
    """A catalogs folder with ``en.po``; the source language is restored after the test."""
    (tmp_path / "en.po").write_text(SAMPLE, encoding="utf-8")
    yield tmp_path
    i18n.install(None)


class TestParse:
    def test_entries_fields_and_comments(self) -> None:
        messages = parse_po(SAMPLE)
        header, titled, menu, plural, fuzzy, empty, lines, old = messages
        assert header.is_header and header.comments == ["Commentaire du traducteur"]
        assert i18n.header_fields(messages)["Language"] == "en"
        assert titled.references == ["bdstyler/gui/a.py", "bdstyler/gui/b.py"]
        assert titled.flags == ["python-brace-format"] and titled.translated
        assert (menu.msgctxt, menu.msgid, menu.translations) == ("menu", "Titre", ["Heading"])
        assert plural.msgid_plural == "{count} titres"
        assert plural.translations == ["{count} title", "{count} titles"]
        assert fuzzy.fuzzy and not fuzzy.translated
        assert not empty.translated
        assert lines.msgid == 'Deux lignes\net des "guillemets" é'
        assert lines.translations == ['Two lines\nand "quotes" e']
        assert old.obsolete and old.translations == ["Old"]

    @pytest.mark.parametrize(
        ("text", "line", "reason"),
        [
            ('msgid "a"\nmsgstr "b"\nfoo\n', 3, "unreadable line"),
            ('msgid "a\\"\nmsgstr ""\n', 1, "quote"),
            ('msgid "a"b"\nmsgstr ""\n', 1, "quote"),
            ('msgid "\\q"\nmsgstr ""\n', 1, "unknown sequence"),
            ('msgid "a"\nmsgstr[0] "b"\n', 1, "without msgid_plural"),
            ('msgid "a"\nmsgid_plural "b"\nmsgstr[1] "c"\n', 1, "misnumbered"),
            ('msgstr "a"\n', 1, "without msgid"),
            ('"suite"\n', 1, "without a keyword"),
        ],
    )
    def test_errors_name_the_line(self, text: str, line: int, reason: str) -> None:
        with pytest.raises(PoError, match=rf"^cat\.po:{line}: .*{reason}"):
            parse_po(text, source="cat.po")

    def test_placeholders(self) -> None:
        assert i18n.placeholders("{b} et {a:.1f}, {{littéral}} {a:.1f}") == [
            "{a:.1f}",
            "{a:.1f}",
            "{b}",
        ]


class TestCatalog:
    def translations(self, text: str = SAMPLE) -> gettext.GNUTranslations:
        catalog = gettext.GNUTranslations(io.BytesIO(compile_catalog(parse_po(text))))
        catalog.add_fallback(i18n.SourceTranslations())
        return catalog

    def test_translated_entries(self) -> None:
        catalog = self.translations()
        assert catalog.gettext("Titre {number}") == "Title {number}"
        assert catalog.pgettext("menu", "Titre") == "Heading"
        assert catalog.gettext("Titre") == "Titre"  # without context: another text
        assert catalog.gettext('Deux lignes\net des "guillemets" é') == 'Two lines\nand "quotes" e'

    def test_english_plural_rule(self) -> None:
        catalog = self.translations()
        forms = [catalog.ngettext("{count} titre", "{count} titres", n) for n in (0, 1, 2)]
        assert forms == ["{count} titles", "{count} title", "{count} titles"]

    def test_fuzzy_empty_and_obsolete_entries_stay_in_french(self) -> None:
        catalog = self.translations()
        assert [catalog.gettext(text) for text in ("Flou", "Vide", "Ancien")] == [
            "Flou",
            "Vide",
            "Ancien",
        ]

    def test_source_language_uses_the_french_plural_rule(self) -> None:
        source = i18n.SourceTranslations()
        assert [source.ngettext("titre", "titres", n) for n in (0, 1, 2)] == [
            "titre",
            "titre",
            "titres",
        ]
        # npgettext too: gettext.NullTranslations would apply the English rule (0 → plural).
        assert [source.npgettext("menu", "titre", "titres", n) for n in (0, 1, 2)] == [
            "titre",
            "titre",
            "titres",
        ]

    def test_missing_plural_falls_back_to_french_rule(self) -> None:
        catalog = self.translations(EN_HEADER)
        assert catalog.ngettext("{count} titre", "{count} titres", 0) == "{count} titre"

    def test_a_header_without_charset_still_reads_utf8(self) -> None:
        text = 'msgid ""\nmsgstr "Language: en\\n"\n\nmsgid "Été"\nmsgstr "Summer"\n'
        assert self.translations(text).gettext("Été") == "Summer"


class TestLanguage:
    def test_install_translates_every_marker(self, catalogs: Path) -> None:
        assert i18n.install("en", catalogs) == "en"
        assert i18n.current_language() == "en"
        assert i18n.tr("Titre {number}").format(number=3) == "Title 3"
        assert i18n.trc("menu", "Titre") == "Heading"
        assert i18n.trn("{count} titre", "{count} titres", 1).format(count=1) == "1 title"
        assert i18n.tr_noop("Titre {number}") == "Titre {number}"  # marks only
        assert i18n.tr("Absent du catalogue") == "Absent du catalogue"

    def test_back_to_the_source_language(self, catalogs: Path) -> None:
        i18n.install("en", catalogs)
        assert i18n.install(None) == "fr"
        assert i18n.tr("Titre {number}") == "Titre {number}"
        assert i18n.trn("{count} titre", "{count} titres", 0) == "{count} titre"

    def test_a_missing_or_broken_catalog_keeps_french(self, catalogs: Path) -> None:
        assert i18n.install("pt", catalogs) == "fr"
        (catalogs / "en.po").write_text('msgid "cassé\n', encoding="utf-8")
        assert i18n.install("en", catalogs) == "fr"
        assert i18n.current_language() == "fr"

    def test_decimal_separator_follows_the_language(self, catalogs: Path) -> None:
        assert i18n.format_decimal(1.25, 2) == "1,25"
        (catalogs / "en.po").write_text(
            EN_HEADER + '\nmsgctxt "séparateur décimal"\nmsgid ","\nmsgstr "."\n', encoding="utf-8"
        )
        i18n.install("en", catalogs)
        assert i18n.format_decimal(1.25, 2) == "1.25"

    @pytest.mark.parametrize(
        ("preferred", "system", "expected"),
        [
            ("en", ["fr-FR"], "en"),  # the choice of the Preferences first
            (None, ["fr-FR", "en-US"], "fr"),
            (None, ["pt-PT", "en_GB"], "en"),  # first system language that has a catalog
            (None, ["pt-PT"], "en"),  # none: English, more widespread than French
            ("pt", ["FR"], "fr"),  # saved language whose catalog has disappeared
        ],
    )
    def test_choose_language(self, preferred: str | None, system: list[str], expected: str) -> None:
        assert i18n.choose_language(preferred, system, ("en", "fr")) == expected

    def test_without_any_catalog_french_is_the_only_choice(self, tmp_path: Path) -> None:
        assert i18n.available_languages(tmp_path) == ("fr",)
        assert i18n.choose_language(None, ["pt-PT"], ("fr",)) == "fr"

    @pytest.mark.parametrize(
        ("system", "expected"),
        [
            (["de-AT"], "de"),  # a regional variant takes the catalog of its language
            (["es_MX", "en-US"], "es"),
            (["it-CH"], "it"),
            (["pt-BR", "it-IT"], "it"),  # first system language that has a catalog
            (["pt-BR"], "en"),  # none: English
        ],
    )
    def test_the_system_language_picks_a_catalog_of_the_repository(
        self, system: list[str], expected: str
    ) -> None:
        assert i18n.choose_language(None, system) == expected

    def test_every_language_has_a_name_of_its_own(self) -> None:
        languages = i18n.available_languages()
        assert languages == ("de", "en", "es", "fr", "it")
        assert [i18n.language_name(language) for language in languages] == [
            "Deutsch",
            "English",
            "Español",
            "Français",
            "Italiano",
        ]


class TestTool:
    def write_source(self, root: Path, name: str, code: str) -> None:
        path = root / "bdstyler" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code, encoding="utf-8")

    def test_extraction(self, tmp_path: Path) -> None:
        self.write_source(
            tmp_path,
            "gui/a.py",
            "LABEL = tr_noop('Étiquette')\n"
            "def f(n, x):\n"
            "    tr(LABEL)\n"  # translated when displayed: nothing to extract
            "    tr('Titre {number}').format(number=n)\n"
            "    trn('{count} titre', '{count} titres', n)\n"
            "    trc('menu', 'Titre')\n"
            "    tr(f'Calculé {x}')\n"
            "    trc('menu', x)\n",
        )
        self.write_source(tmp_path, "z.py", "tr('Titre {number}')\n")
        extraction = tool.extract(tmp_path)
        messages = {(m.msgctxt, m.msgid): m for m in extraction.messages}
        assert list(messages) == [
            (None, "Étiquette"),
            (None, "Titre {number}"),
            (None, "{count} titre"),
            ("menu", "Titre"),
        ]
        titled = messages[None, "Titre {number}"]
        assert titled.references == ["bdstyler/gui/a.py", "bdstyler/z.py"]
        assert titled.flags == ["python-brace-format"]
        assert messages[None, "{count} titre"].msgid_plural == "{count} titres"
        assert [problem.split(": ")[0] for problem in extraction.problems] == [
            "bdstyler/gui/a.py:7",
            "bdstyler/gui/a.py:8",
        ]

    def test_written_catalog_reads_back_the_same(self) -> None:
        messages = parse_po(SAMPLE)
        long = Message(
            msgid="Un texte assez long pour être coupé en plusieurs lignes dans le catalogue, "
            "après une espace, sans rien perdre.",
            translations=["A text long enough\nto be cut, \\ kept"],
            references=[f"bdstyler/gui/module_{n}.py" for n in range(8)],
        )
        written = tool.format_po([*messages, long])
        assert max(len(line) for line in written.splitlines()) <= tool.WIDTH
        *current, old = messages
        assert parse_po(written) == [*current, long, old]  # the obsolete entries at the end
        assert tool.format_po(parse_po(written)) == written

    def test_merge_keeps_translations_and_puts_old_ones_aside(self) -> None:
        existing = parse_po(SAMPLE)
        pot = [
            Message(msgid=""),
            Message(msgid="Nouveau"),
            Message(msgid="Titre {number}", references=["bdstyler/c.py"]),
            Message(
                msgid="{count} titre", msgid_plural="{count} titres (changé)", translations=["", ""]
            ),
        ]
        merged = {m.key: m for m in tool.merge(pot, existing)}
        assert merged[None, ""].translations == existing[0].translations  # header kept
        assert merged[None, "Nouveau"].translations == [""]
        assert merged[None, "Titre {number}"].translations == ["Title {number}"]
        assert merged[None, "Titre {number}"].references == ["bdstyler/c.py"]
        changed = merged[None, "{count} titre"]
        assert changed.fuzzy and changed.translations == ["{count} title", "{count} titles"]
        assert merged["menu", "Titre"].obsolete  # gone from the code, translation kept
        assert (None, "Vide") not in merged  # gone and never translated: forgotten

    def test_problems_of_a_catalog(self) -> None:
        pot = [
            Message(msgid=""),
            Message(msgid="Titre {number}"),
            Message(msgid="Absent"),
            Message(msgid="Vide"),
            Message(msgid="Flou"),
        ]
        po = parse_po(SAMPLE.replace('msgstr "Title {number}"', 'msgstr "Title {numero}"'))
        problems = tool.catalog_problems("en", po, pot)
        assert problems == [
            "en: 'Titre {number}': fields ['{numero}'] ≠ ['{number}']",
            "en: 'Absent' missing (tools/i18n.py update)",
            "en: 'Vide': not translated",
            "en: 'Flou': fuzzy translation, to be reviewed",
        ]
        assert tool.catalog_problems("de", po, [Message(msgid="")]) == ["de: header 'Language: en'"]


def test_the_catalogs_of_the_repository_are_up_to_date_and_complete() -> None:
    """Each marked text of the code is translated in every catalog (English, German, Spanish,
    Italian), with the same ``{…}`` fields; otherwise: ``python tools/i18n.py update``, then
    translate in ``src/bdstyler/locale/<language>.po``.
    """
    assert tool.check() == []


# The Spanish and Italian texts address the user as "tú" / "tu" (the German ones as "Sie"): a line
# in the formal register ("usted", "voi") next to the others shows on one dialog. Forms that are
# also words of another kind ("se inserte", "un toque", "copie masterizzate") are looked for where
# an order starts only: a sentence, a line, what follows a colon or is between parentheses.
ORDER_START = r"(?:^|[.:;!?] |[(>])"
FORMAL_REGISTER = {
    "es": (
        r"\b(usted(es)?|retire|abra|saque|sáquelo|repita|grabe|bórrela|borre|compile|compílelo"
        r"|ejecute|marque|compruébelo|compruebe|elija|cierre|detenga|espere|pulse|haga|seleccione"
        r"|guarde|guárdelo|asegúrese|arrástrelo|cópielos|búsquelos|mejor use"
        r"|vuelva a (?:ponerlo|poner|intentarlo|iniciar)|cuyo original conserva)\b",
        r"(?:[Ii]nserte|[Uu]se|[Vv]uelva|[Aa]nalice|[Cc]ree|[Mm]odifique|[Cc]ambie|[Aa]ñada"
        r"|[Tt]oque (?:una?|el|la|los|las))\b",
    ),
    "it": (
        r"\b(voi|avete|inserite|estraete|estraetelo|rimettete|rimettetelo|ripetete|aprite"
        r"|cancellate|cancellatela|compilate|avviate|spuntate|verificatelo|riavviate|scegliete"
        r"|chiudete|attendete|aspettate|premete|controllate|riprovate|di cui conservate)\b",
        r"(?:Masterizzate|Salvate|[Uu]sate|[Rr]iportate)\b",
    ),
}


def formal(language: str, texts: list[tuple[str, str]]) -> list[str]:
    """What is in the formal register among these texts, each with the name that finds it."""
    anywhere = re.compile(FORMAL_REGISTER[language][0], re.IGNORECASE)
    at_the_start = re.compile(ORDER_START + FORMAL_REGISTER[language][1], re.MULTILINE)
    return [
        f"{name!r}: {found.group(0)!r}"
        for name, text in texts
        for found in [anywhere.search(text) or at_the_start.search(text)]
        if found
    ]


@pytest.mark.parametrize("language", sorted(FORMAL_REGISTER))
def test_the_catalogs_address_the_user_in_the_familiar_register(language: str) -> None:
    text = (tool.LOCALE / f"{language}.po").read_text(encoding="utf-8")
    translated = [
        (message.msgid[:50], translation)
        for message in parse_po(text)
        if not message.is_header and not message.obsolete
        for translation in message.translations
    ]
    assert formal(language, translated) == []


@pytest.mark.parametrize("language", sorted(FORMAL_REGISTER))
def test_the_android_application_addresses_the_user_in_the_familiar_register(language: str) -> None:
    resources = ROOT / "android" / "app" / "src" / "main" / "res" / f"values-{language}"
    entries = ElementTree.parse(resources / "strings.xml").getroot()
    shown = [(entry.get("name", ""), "".join(entry.itertext()).strip()) for entry in entries]
    assert len(shown) > 200  # the texts were found
    assert formal(language, shown) == []


# The French sources write a frame rate "i/s" (images par seconde); every translation writes "fps".
# A catalog that keeps "i/s" (Spanish) or reads it as "B/s" (German: bytes per second) is wrong and
# passes every other check, since it is translated and its fields are the same.
@pytest.mark.parametrize("language", ["en", "de", "es", "it"])
def test_a_frame_rate_unit_of_the_sources_is_fps_in_every_catalog(language: str) -> None:
    text = (tool.LOCALE / f"{language}.po").read_text(encoding="utf-8")
    sources = [
        message
        for message in parse_po(text)
        if not message.is_header and not message.obsolete and re.search(r"\bi/s\b", message.msgid)
    ]
    assert sources, "the sources no longer carry a frame rate unit: adapt this test"
    wrong = [
        f"{message.msgid[:50]!r}: {translation[:80]!r}"
        for message in sources
        for translation in message.translations
        if "fps" not in translation or re.search(r"\b[iB]/s\b", translation)
    ]
    assert wrong == []


# The labels of the bar that name a movie of the disc ("… du film {number}/{count} : {name}") say
# *title* in every translation; one that says "movie" ("Film", "película", "film") reads as another
# thing in the same sequence of messages.
TITLE_WORD = {"en": "title", "de": "Titel", "es": "título", "it": "titolo"}


@pytest.mark.parametrize("language", sorted(TITLE_WORD))
def test_the_labels_of_the_bar_name_a_movie_of_the_disc_a_title(language: str) -> None:
    text = (tool.LOCALE / f"{language}.po").read_text(encoding="utf-8")
    labels = [
        message
        for message in parse_po(text)
        if not message.is_header
        and not message.obsolete
        and "du film {number}/{count} : {name}" in message.msgid
    ]
    assert len(labels) > 5, "the sources no longer carry such labels: adapt this test"
    wrong = [
        f"{message.msgid[:50]!r}: {translation[:80]!r}"
        for message in labels
        for translation in message.translations
        if TITLE_WORD[language].lower() not in translation.lower()
    ]
    assert wrong == []


# A French "retirée" (a picture that is dropped from the clip) is "rimossa" in Italian, as in the
# texts of the module that rewrites the first picture, and not "eliminata".
def test_a_dropped_picture_is_rimossa_in_italian_and_not_eliminata() -> None:
    text = (tool.LOCALE / "it.po").read_text(encoding="utf-8")
    wrong = [
        f"{message.msgid[:50]!r}: {translation[:80]!r}"
        for message in parse_po(text)
        if not message.is_header
        and not message.obsolete
        and re.search(r"\bimages? retirées?\b", message.msgid)
        for translation in message.translations
        if "elimin" in translation
    ]
    assert wrong == []


@pytest.mark.usefixtures("language")
def test_in_language_translates_for_one_block_and_one_thread() -> None:
    i18n.install("fr")
    seen: list[str] = []
    with i18n.in_language("en"):
        assert (i18n.tr("Fermer"), i18n.current_language()) == ("Close", "en")
        thread = threading.Thread(target=lambda: seen.append(i18n.tr("Fermer")))
        thread.start()
        thread.join()
        with i18n.in_language("fr"):
            assert i18n.tr("Fermer") == "Fermer"
        assert i18n.tr("Fermer") == "Close"
    assert (i18n.tr("Fermer"), i18n.current_language()) == ("Fermer", "fr")
    assert seen == ["Fermer"]
    with i18n.in_language("xx"):  # no such catalog: nothing changes
        assert i18n.tr("Fermer") == "Fermer"
