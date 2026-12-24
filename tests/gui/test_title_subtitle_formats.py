"""The "Title" panel and the four formats of subtitle file (SRT, ASS, SSA, WebVTT): the file dialog,
the button and its tooltips, what a track of each format says it becomes, and the room that the
panel takes (it has 310 px, and the button must not widen it)."""

from __future__ import annotations

import fnmatch
import re
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel

from bdstyler import i18n
from bdstyler.bdmv.plan import SubtitleSource, compile_project
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import Project, Title
from bdstyler.subtitle_files import SUBTITLE_FILE_SUFFIXES

from .title_subtitle_support import cell, tip

SRT = "1\n00:00:01,000 --> 00:00:02,000\nBonjour\n"
ASS = "[Events]\nFormat: Start, End, Style, Text\nDialogue: 0:00:01.00,0:00:02.00,Default,Bonjour\n"
VTT = "WEBVTT\n\n00:01.000 --> 00:02.000\nBonjour\n"

#: The button of each language before it named a format: what the panel must not be wider than.
OLD_BUTTON = {
    "fr": "Ajouter SRT…",
    "en": "Add SRT…",
    "de": "SRT hinzufügen…",
    "es": "Añadir SRT…",
    "it": "Aggiungi SRT…",
    "pl": "Dodaj SRT…",
}
BUTTON = {
    "fr": "Ajouter…",
    "en": "Add…",
    "de": "Hinzufügen…",
    "es": "Añadir…",
    "it": "Aggiungi…",
    "pl": "Dodaj…",
}


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    return ProjectDocument(sample_project)


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    return doc.project.titles[0]


@pytest.fixture
def panel(doc: ProjectDocument, film: Title) -> TitlePanel:
    widget = TitlePanel()
    doc.titleChanged.connect(widget.on_title_changed)
    widget.set_context(doc, film.id)
    return widget


def files(tmp_path: Path) -> dict[str, Path]:
    made = {}
    for name, text in (
        ("film.fr.srt", SRT),
        ("film.de.ass", ASS),
        ("film.es.ssa", ASS),
        ("film.en.vtt", VTT),
        ("film.it.txt", SRT),
    ):
        made[name] = tmp_path / name
        made[name].write_text(text, encoding="utf-8")
    return made


def texts(panel: TitlePanel) -> list[str]:
    return [label.text() for label in panel.findChildren(QLabel)]


class TestTheFileDialog:
    def asked(self, panel: TitlePanel, monkeypatch: pytest.MonkeyPatch) -> tuple[str, str]:
        """The title and the filter that the panel gives the file dialog."""
        seen: list[tuple[str, str]] = []

        def fake(parent: object, title: str, start: str, filter: str) -> tuple[list[str], str]:
            seen.append((title, filter))
            return [], ""

        monkeypatch.setattr(QFileDialog, "getOpenFileNames", staticmethod(fake))
        assert panel._choose_subtitle_files_box() == []
        (found,) = seen
        return found

    def test_the_filter_has_the_four_formats_and_all_files(
        self, panel: TitlePanel, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _, filter = self.asked(panel, monkeypatch)
        assert filter == "Sous-titres (*.srt *.ass *.ssa *.vtt);;Tous les fichiers (*)"

    @pytest.mark.parametrize("name", i18n.available_languages())
    def test_the_patterns_are_the_suffixes_of_the_plan_in_every_language(
        self,
        panel: TitlePanel,
        monkeypatch: pytest.MonkeyPatch,
        language: None,
        name: str,
    ) -> None:
        assert i18n.install(name) == name
        _, filter = self.asked(panel, monkeypatch)
        first, second = filter.split(";;")
        (patterns,) = re.findall(r"\(([^)]*)\)", first)
        assert patterns.split() == [f"*{suffix}" for suffix in SUBTITLE_FILE_SUFFIXES]
        assert re.findall(r"\(([^)]*)\)", second) == ["*"]
        assert first != "Sous-titres (*.srt *.ass *.ssa *.vtt)" or name == "fr"  # translated
        for good in ("a.srt", "a.ass", "a.ssa", "a.vtt"):
            assert any(fnmatch.fnmatch(good, pattern) for pattern in patterns.split())
        for other in ("a.txt", "a.sub", "a.sup", "a.idx"):
            assert not any(fnmatch.fnmatch(other, pattern) for pattern in patterns.split())


class TestTheButton:
    @pytest.mark.parametrize("name", i18n.available_languages())
    def test_its_words_and_its_tooltips_in_every_language(
        self, panel: TitlePanel, language: None, name: str
    ) -> None:
        assert i18n.install(name) == name
        widget = TitlePanel()
        assert widget.add_subtitle_button.text() == BUTTON[name]
        add_tip = widget.add_subtitle_button.toolTip()
        assert all(word in add_tip for word in ("SRT", "ASS", "SSA", "WebVTT"))
        assert "SRT" not in widget.remove_subtitle_button.toolTip()  # any file, not an SRT one

    @pytest.mark.parametrize("name", i18n.available_languages())
    def test_the_panel_is_not_wider_than_it_was_with_the_button_that_named_srt(
        self, doc: ProjectDocument, film: Title, language: None, name: str
    ) -> None:
        """The panel has 310 px: the button that says it takes any file takes no more room than
        the one that said SRT, whatever the language or the font."""
        assert i18n.install(name) == name
        widget, reference = TitlePanel(), TitlePanel()
        for each in (widget, reference):
            each.set_context(doc, film.id)
        reference.add_subtitle_button.setText(OLD_BUTTON[name])
        for each in (widget, reference):
            each.show()
        try:
            content, before = widget.widget(), reference.widget()
            assert content is not None and before is not None
            assert content.minimumSizeHint().width() <= before.minimumSizeHint().width()
            assert widget.minimumWidth() == reference.minimumWidth() == 310
            assert (
                widget.add_subtitle_button.sizeHint().width()
                <= reference.add_subtitle_button.sizeHint().width()
            )
        finally:
            widget.close()
            reference.close()

    def test_the_hint_names_the_four_formats(self, panel: TitlePanel) -> None:
        (hint,) = [text for text in texts(panel) if text.startswith("Les pistes texte")]
        assert "fichiers SRT, ASS, SSA ou WebVTT" in hint


class TestAddingFiles:
    def test_each_format_is_a_checked_track_that_is_drawn(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title, tmp_path: Path
    ) -> None:
        made = files(tmp_path)
        panel.choose_subtitle_files = lambda: [
            made[name] for name in ("film.fr.srt", "film.de.ass", "film.es.ssa", "film.en.vtt")
        ]
        panel.add_subtitle_button.click()
        table = panel.subtitle_tracks.table
        assert table.rowCount() == 4
        assert [cell(panel, row, 1) for row in range(4)] == [
            "Fichier · film.fr.srt",
            "Fichier · film.de.ass",
            "Fichier · film.es.ssa",
            "Fichier · film.en.vtt",
        ]
        assert [cell(panel, row, 2) for row in range(4)] == ["fre", "ger", "spa", "eng"]
        assert [cell(panel, row, 3) for row in range(4)] == [f"{k} · rendue" for k in range(1, 5)]
        assert all(track.enabled for track in film.subtitle_tracks)
        assert panel.subtitle_tracks.message.text() == "4 fichiers de sous-titres ajoutés."
        sources = [sub.source for sub in compile_project(doc.project).titles[0].subtitles]
        assert sources == [SubtitleSource.FILE] * 4  # the plan agrees with the column

    def test_the_suffix_may_be_in_capitals(self, panel: TitlePanel, tmp_path: Path) -> None:
        paths = []
        for name in ("A.ASS", "B.Vtt", "C.SRT"):
            paths.append(tmp_path / name)
            paths[-1].write_text(ASS, encoding="utf-8")
        panel.choose_subtitle_files = lambda: paths
        panel.add_subtitle_button.click()
        assert [cell(panel, row, 3) for row in range(3)] == [f"{k} · rendue" for k in (1, 2, 3)]

    def test_another_file_is_listed_as_ignored_and_says_why(
        self, panel: TitlePanel, doc: ProjectDocument, tmp_path: Path
    ) -> None:
        made = files(tmp_path)
        panel.choose_subtitle_files = lambda: [made["film.it.txt"]]
        panel.add_subtitle_button.click()
        assert cell(panel, 0, 3) == "ignorée"
        text = tip(panel, 0)
        assert "fichier de sous-titres inconnu" in text and "fichier autre que SRT" not in text
        plan = compile_project(doc.project)
        assert plan.titles[0].subtitles == ()
        assert "title.subtitle_unsupported" in {issue.code for issue in plan.warnings}

    def test_adding_files_is_one_undo_step_whatever_their_formats(
        self, panel: TitlePanel, doc: ProjectDocument, film: Title, tmp_path: Path
    ) -> None:
        made = files(tmp_path)
        panel.choose_subtitle_files = lambda: [made["film.de.ass"], made["film.en.vtt"]]
        steps = doc.undo_stack.count()
        panel.add_subtitle_button.click()
        assert doc.undo_stack.count() == steps + 1 and len(film.subtitle_tracks) == 2
        doc.undo_stack.undo()
        assert film.subtitle_tracks == []

    def test_each_file_can_be_removed_again(
        self, panel: TitlePanel, film: Title, tmp_path: Path
    ) -> None:
        made = files(tmp_path)
        panel.choose_subtitle_files = lambda: [made["film.de.ass"], made["film.en.vtt"]]
        panel.add_subtitle_button.click()
        panel.subtitle_tracks.table.selectRow(0)
        panel.remove_subtitle_button.click()
        assert [track.path for track in film.subtitle_tracks] == [made["film.en.vtt"]]
