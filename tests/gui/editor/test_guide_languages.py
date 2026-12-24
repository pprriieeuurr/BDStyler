"""The rulers and the guides speak the language of the person: the two commands, their tips, the
undo of each gesture, and what the list of view options and the search show, in each of the five
languages.

The texts are written out here, not looked up in the catalogs, so that a catalog that lost a
translation, or kept the French of the source, fails these tests.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from bdstyler import i18n
from bdstyler.gui import guide_ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.shell.commands import plain_text
from bdstyler.gui.shell.status_bar import ViewButton
from bdstyler.models import GuideOrientation, Project

from .conftest import closed, shown

#: Per language: the rulers (text, tip), the command that clears the guides (text, tip) and the
#: undo texts of making, moving, removing and clearing guides.
TEXTS = {
    "fr": (
        ("Règl&es et repères", "Afficher les règles ; tirer un repère hors d'une règle, le"),
        ("Effa&cer les repères", "Enlever tous les repères du menu affiché"),
        ("Ajouter un repère", "Déplacer un repère", "Supprimer un repère", "Effacer les repères"),
    ),
    "en": (
        ("R&ulers and guides", "Show the rulers; drag a guide out of a ruler, move it, or drag"),
        ("&Clear guides", "Remove all the guides of the menu shown"),
        ("Add guide", "Move guide", "Delete guide", "Clear guides"),
    ),
    "de": (
        ("Lineale und &Hilfslinien", "Lineale anzeigen; eine Hilfslinie aus einem Lineal ziehen"),
        ("Hilfslinien lös&chen", "Alle Hilfslinien des angezeigten Menüs entfernen"),
        (
            "Hilfslinie hinzufügen",
            "Hilfslinie verschieben",
            "Hilfslinie löschen",
            "Hilfslinien löschen",
        ),
    ),
    "es": (
        ("&Reglas y guías", "Mostrar las reglas; arrastrar una guía fuera de una regla, moverla"),
        ("&Borrar guías", "Quitar todas las guías del menú mostrado"),
        ("Añadir guía", "Mover guía", "Eliminar guía", "Borrar guías"),
    ),
    "it": (
        ("Rig&helli e guide", "Mostra i righelli; trascina una guida fuori da un righello"),
        ("Cancella g&uide", "Rimuovi tutte le guide del menu mostrato"),
        ("Aggiungi guida", "Sposta guida", "Elimina guida", "Cancella guide"),
    ),
    "pl": (
        ("&Linijki i prowadnice", "Pokaż linijki; wyciągnij prowadnicę z linijki"),
        ("Wyczyść p&rowadnice", "Usuń wszystkie prowadnice z wyświetlanego menu"),
        ("Dodaj prowadnicę", "Przesuń prowadnicę", "Usuń prowadnicę", "Wyczyść prowadnice"),
    ),
}
#: The list of view options and the search say "Rulers and guides", without the access key.
RULERS_NAME = {
    "fr": "Règles et repères",
    "en": "Rulers and guides",
    "de": "Lineale und Hilfslinien",
    "es": "Reglas y guías",
    "it": "Righelli e guide",
    "pl": "Linijki i prowadnice",
}
CLEAR_NAME = {
    "fr": "Effacer les repères",
    "en": "Clear guides",
    "de": "Hilfslinien löschen",
    "es": "Borrar guías",
    "it": "Cancella guide",
    "pl": "Wyczyść prowadnice",
}
LANGUAGES = pytest.mark.parametrize("lang", list(TEXTS))


@LANGUAGES
class TestTheCommands:
    def test_the_texts_and_the_tips(
        self, qapp: QApplication, named_project: Project, language: None, lang: str
    ) -> None:
        assert i18n.install(lang) == lang
        (rulers, rulers_tip), (clear, clear_tip), _ = TEXTS[lang]
        window = shown(MainWindow(ProjectDocument(named_project), restore_state=False))
        try:
            assert window.act_rulers.text() == rulers
            assert window.act_rulers.statusTip().startswith(rulers_tip)
            assert window.act_clear_guides.text() == clear
            assert window.act_clear_guides.statusTip() == clear_tip
        finally:
            closed(window)

    def test_the_undo_of_each_gesture(
        self, qapp: QApplication, named_project: Project, language: None, lang: str
    ) -> None:
        assert i18n.install(lang) == lang
        adding, moving, removing, clearing = TEXTS[lang][2]
        window = shown(MainWindow(ProjectDocument(named_project), restore_state=False))
        doc, menu_id = window.document, named_project.menus[0].id
        try:
            guide_ops.add_guide(doc, menu_id, GuideOrientation.HORIZONTAL, 500)
            assert doc.undo_stack.undoText() == adding
            guide_ops.move_guide(doc, menu_id, 0, 600)
            assert doc.undo_stack.undoText() == moving
            guide_ops.remove_guide(doc, menu_id, 0)
            assert doc.undo_stack.undoText() == removing
            guide_ops.add_guide(doc, menu_id, GuideOrientation.VERTICAL, 800)
            guide_ops.clear_guides(doc, menu_id)
            assert doc.undo_stack.undoText() == clearing
            # and the entry of the Edit menu says the same, with the verb of the language
            assert clearing in window.act_undo.text()
        finally:
            closed(window)

    def test_the_view_options_and_the_search_say_it_too(
        self, qapp: QApplication, named_project: Project, language: None, lang: str
    ) -> None:
        assert i18n.install(lang) == lang
        window = shown(MainWindow(ProjectDocument(named_project), restore_state=False))
        try:
            # the two are entries of "View" in the status bar, where the rulers are ticked
            (view_options,) = window.statusBar().findChildren(ViewButton)
            entries = [plain_text(action.text()) for action in view_options.menu().actions()]
            assert RULERS_NAME[lang] in entries and CLEAR_NAME[lang] in entries
            # and the search of commands finds them by those names
            search = window._header.search
            assert RULERS_NAME[lang] in search.search(RULERS_NAME[lang])
            doc, menu_id = window.document, named_project.menus[0].id
            guide_ops.add_guide(doc, menu_id, GuideOrientation.HORIZONTAL, 500)  # to clear
            assert CLEAR_NAME[lang] in search.search(CLEAR_NAME[lang])
        finally:
            closed(window)


def test_every_language_says_something_else_than_the_french_source() -> None:
    french = TEXTS["fr"]
    for lang, texts in TEXTS.items():
        if lang == "fr":
            continue
        for ours, source in zip(texts, french, strict=True):
            assert all(a != b for a, b in zip(ours, source, strict=True)), lang
