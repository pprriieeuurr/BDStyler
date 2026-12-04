"""The interface in English: every displayed text comes from the catalog, with no French left.

The real windows (main window and its panels, preferences, compilation) are walked through
with English installed, on a project with English names: an accented letter, « » quotes, a
space before a double punctuation mark or a common French word betray a text that ``tr()``
did not mark (or an incomplete catalog).
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtGui import QAction, QClipboard
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QDockWidget,
    QDoubleSpinBox,
    QFontComboBox,
    QGroupBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSpinBox,
    QTabBar,
    QTableWidget,
    QToolBar,
    QTreeWidget,
    QTreeWidgetItemIterator,
    QWidget,
)

from bdstyler import i18n
from bdstyler.bdmv import DiscPlan, WriteResult
from bdstyler.core import media_import
from bdstyler.core.settings import SettingsStore
from bdstyler.core.templates import templates
from bdstyler.encoders.tools import ToolInfo, inspect_tool
from bdstyler.gui.compile_dialog import CompileDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.template_dialog import StartChoice, TemplateDialog
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    AudioStreamInfo,
    Button,
    MediaInfo,
    Project,
    Rect,
    ShapeElement,
    SourceChapter,
    SubtitleStreamInfo,
    TextElement,
    VideoStreamInfo,
)

#: What is not written in English: French accented letters, « » quotes, a space before
#: a double punctuation mark or a "%", and common French words without an accent (a label
#: such as "(aucun)" would get through otherwise).
FRENCH = re.compile(
    r"[àâçéèêëîïôûùüÿœæ«»]| [:;?!%](?=\s|$)"
    r"|\b(?:aucune?|introuvable|fichiers?|dossiers?|boutons?|titres?|pistes?|chapitres?"
    r"|avec|dans|une|des|les|sur|projet|disque|langue)\b",
    re.IGNORECASE,
)


@pytest.fixture
def english() -> Iterator[None]:
    previous = i18n.current_language()
    assert i18n.install("en") == "en"
    yield
    i18n.install(previous)


def french_leftovers(texts: Sequence[str], *, allowed: Sequence[str] = ()) -> list[str]:
    return sorted({text for text in texts if FRENCH.search(text) and text not in allowed})


def texts(root: QWidget) -> list[str]:
    """The texts that ``root`` and its children display: labels, tooltips, menus, lists…"""
    found = [root.windowTitle()]
    if isinstance(root, QMainWindow):
        found.append(root.statusBar().currentMessage())
    for widget in [root, *root.findChildren(QWidget)]:
        found.append(widget.toolTip())
        if isinstance(widget, (QLabel, QAbstractButton)):
            found.append(widget.text())
        if isinstance(widget, QGroupBox):
            found.append(widget.title())
        if isinstance(widget, QLineEdit):
            found += [widget.text(), widget.placeholderText()]
        if isinstance(widget, QComboBox) and not isinstance(widget, QFontComboBox):
            found += [widget.itemText(i) for i in range(widget.count())]
        if isinstance(widget, (QSpinBox, QDoubleSpinBox)):
            found += [widget.prefix(), widget.suffix()]
        if isinstance(widget, QTabBar):
            for i in range(widget.count()):
                found += [widget.tabText(i), widget.tabToolTip(i)]
        if isinstance(widget, (QDockWidget, QToolBar)):
            found.append(widget.windowTitle())
        if isinstance(widget, QMenu):
            found.append(widget.title())
        if isinstance(widget, QTableWidget):
            found += _table_texts(widget)
        if isinstance(widget, QListWidget):
            for i in range(widget.count()):
                found += [widget.item(i).text(), widget.item(i).toolTip()]
        if isinstance(widget, QTreeWidget):
            found += _tree_texts(widget)
    for action in root.findChildren(QAction):
        found += [action.text(), action.toolTip(), action.statusTip()]
    return [text for text in found if text]


def _table_texts(table: QTableWidget) -> list[str]:
    found = []
    for column in range(table.columnCount()):
        header = table.horizontalHeaderItem(column)
        if header is not None:
            found.append(header.text())
    for row in range(table.rowCount()):
        for column in range(table.columnCount()):
            item = table.item(row, column)
            if item is not None:
                found += [item.text(), item.toolTip()]
    return found


def _tree_texts(tree: QTreeWidget) -> list[str]:
    header = tree.headerItem()
    found = [header.text(column) for column in range(tree.columnCount())]
    iterator = QTreeWidgetItemIterator(tree)
    while (item := iterator.value()) is not None:
        for column in range(tree.columnCount()):
            found += [item.text(column), item.toolTip(column)]
        iterator += 1
    return found


def movie_media(path: Path) -> MediaInfo:
    """One hour of movie: AC-3 5.1, TrueHD 7.1 (to convert), PGS and text subtitles."""
    return MediaInfo(
        path=path,
        duration_ms=3_600_000,
        video=VideoStreamInfo(
            index=0,
            codec="h264",
            profile="High",
            level="4.1",
            width=1920,
            height=1080,
            frame_rate=FPS_23_976,
            pixel_format="yuv420p",
        ),
        audio=[
            AudioStreamInfo(index=1, codec="ac3", channels=6, bit_rate=448_000, language="eng"),
            AudioStreamInfo(index=2, codec="truehd", channels=8, language="eng"),
        ],
        subtitles=[
            SubtitleStreamInfo(index=3, codec="hdmv_pgs_subtitle", language="eng"),
            SubtitleStreamInfo(index=4, codec="subrip", language="spa"),
        ],
        chapters=[SourceChapter(time_ms=0, title="Opening"), SourceChapter(time_ms=300_000)],
    )


@pytest.fixture
def project(english: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    """Project created in English: one analyzed movie (file present), a menu with three items."""
    monkeypatch.chdir(tmp_path)
    Path("movie.mkv").write_bytes(b"dummy")
    analysis = media_import.analyze(Path("movie.mkv"), probe=movie_media)
    assert media_import.summarize([analysis]).startswith("1 title added — ")
    movie = media_import.new_title(Path("movie.mkv"), analysis)
    movie.name = "Movie"
    project = Project.new()
    project.add_title(movie)
    play = Button(
        id="btn-play",
        label="Play",
        rect=Rect(160, 400, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=movie.id)],
    )
    main = project.menus[0]
    main.elements.extend(
        [
            ShapeElement(id="band", name="band", rect=Rect(0, 0, 1920, 220)),
            TextElement(id="heading", name="heading", rect=Rect(160, 60, 1200, 120), text="Hi"),
            play,
        ]
    )
    main.default_button_id = play.id
    return project


def test_a_new_project_is_named_in_english(project: Project) -> None:
    assert project.name == "New project"
    assert project.menus[0].name == "Main menu"
    assert [chapter.name for chapter in project.titles[0].chapters] == ["Opening", "Chapter 2"]


def test_numbers_sizes_and_lists_follow_english_conventions(english: None) -> None:
    assert i18n.format_size(4_370_000_000, 2) == "4.37 GB"
    assert i18n.format_size(812_000_000) == "812 MB"
    assert i18n.join_list(["a", "b"]) == "a; b"


def test_the_title_report_is_in_english(project: Project) -> None:
    lines = media_import.describe_title(project.titles[0])
    assert french_leftovers(lines) == []
    assert media_import.title_status(project.titles[0])[1] == "needs conversion"


def test_the_main_window_is_in_english(qapp: QApplication, project: Project) -> None:
    lost = Button(
        id="btn-lost",
        label="Lost",
        rect=Rect(160, 520, 480, 90),
        actions=[Action(kind=ActionKind.JUMP_TITLE, title_id="gone")],  # broken reference
    )
    project.menus[0].elements.append(lost)
    window = MainWindow(ProjectDocument(project), restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.resize(1400, 850)
    window.show()
    qapp.processEvents()
    seen = texts(window)  # form of the menu (nothing selected)
    scene = window.current_scene()
    assert scene is not None
    for element_id in ("band", "heading", "btn-play", "btn-lost"):  # form of each kind of item
        scene.select_ids([element_id])
        qapp.processEvents()
        seen += texts(window)
    scene.select_ids(["band", "heading"])  # multiple selection
    qapp.processEvents()
    seen += texts(window)
    scene.select_ids(["btn-play"])
    window.duplicate_selection()  # "&Undo Duplicate"
    window.show_title(project.titles[0].id)  # panel of the title: chapters, tracks, playback
    qapp.processEvents()
    seen += texts(window)
    # The forms were indeed built (menu, button, multiple selection, title), with the
    # placeholders of the lists: no navigation neighbor, target of a broken action.
    built = {"Default button", "Content", "Source title", "Audio tracks", "&Undo Duplicate"}
    assert built | {"(none)", "(not found)"} <= set(seen)
    assert "2 items selected.\nUse the Edit menu to manage them together." in seen
    assert french_leftovers(seen) == []
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard  # no modal dialog
    assert window.close()


def test_copy_paste_and_alignment_are_in_english(
    qapp: QApplication, offscreen_clipboard: QClipboard, project: Project
) -> None:
    window = MainWindow(ProjectDocument(project), restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    scene, view = window.current_scene(), window.current_view()
    assert scene is not None and view is not None
    scene.select_ids(["band", "heading"])
    assert window.copy_selection() == 2
    seen = [window.statusBar().currentMessage()]
    window.paste()
    seen.append(window.act_undo.text())
    scene.select_ids(["band", "heading"])
    window.align("left")
    seen.append(window.act_undo.text())
    window.align("left")
    seen.append(window.statusBar().currentMessage())
    assert seen == ["2 items copied", "&Undo Paste", "&Undo Align left", "Nothing to move"]
    menu = window.context_menu(view, QPoint(0, 0))
    assert menu is not None
    seen += [action.text() for action in menu.actions()]
    seen += [action.statusTip() for action in window.align_actions.values()]
    seen += [action.statusTip() for action in window.distribute_actions.values()]
    assert {"Cu&t", "&Copy", "&Paste", "Ali&gn"} <= set(seen)
    assert french_leftovers(seen) == []
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard  # no modal dialog
    assert window.close()


def test_the_start_dialog_is_in_english(qapp: QApplication, english: None) -> None:
    dialog = TemplateDialog(startup=True, recent=[Path("trip.bdstyler")])
    seen = texts(dialog)
    for key in dialog.template_keys():  # details of each template
        dialog.select_template(key)
        seen += texts(dialog)
    assert "Welcome to BDStyler" in seen and "Create the project" in seen
    assert any("4 video slots: Movie; Extra 1; Extra 2; Extra 3" in text for text in seen)
    assert french_leftovers(seen) == []


def test_the_templates_are_in_english(qapp: QApplication, english: None) -> None:
    for template in templates():
        project = template.build()
        seen = [project.name, *(title.name for title in project.titles)]
        for menu in project.menus:
            seen.append(menu.name)
            for element in menu.elements:
                seen.append(element.name)
                if isinstance(element, TextElement):
                    seen.append(element.text)
                if isinstance(element, Button):
                    seen.append(element.label)
        assert french_leftovers(seen) == [], template.key
    labels = [b.label for b in templates()[1].build().menus[0].buttons()]
    assert labels == ["Play", "Chapters"]


def test_a_template_in_the_main_window_is_in_english(qapp: QApplication, english: None) -> None:
    window = MainWindow(restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.choose_start = lambda startup: StartChoice(template="movie-bonuses")
    window.new_project()
    window.show_title(window.document.project.titles[1].id)  # a free slot
    seen = texts(window)
    message = window.statusBar().currentMessage()
    assert message.startswith("Template “Movie and extras”: 4 video slots to fill.")
    assert "○ Extra 1" in seen and "Choose the video…" in seen
    assert french_leftovers(seen) == []


def test_the_preferences_are_in_english(qapp: QApplication, english: None, tmp_path: Path) -> None:
    def inspect(folder: Path | None) -> list[ToolInfo]:
        return [
            ToolInfo("ffmpeg", Path("tools") / "ffmpeg", "7.1", libx264=True),
            inspect_tool("ffprobe", tmp_path, environ={"PATH": ""}),  # really looked for
        ]

    dialog = PreferencesDialog(SettingsStore(environ={"PATH": ""}), inspect=inspect)
    assert dialog.status_label.text() == (
        f"✓ ffmpeg 7.1, with libx264 — {Path('tools') / 'ffmpeg'}\n✗ ffprobe: not found"
    )
    # The name of each language is written in that language: "Français" stays in French.
    assert french_leftovers(texts(dialog), allowed=[i18n.language_name("fr")]) == []


@dataclass
class IdleWriter:
    """Dummy writer: nothing is missing, nothing is written (the dialog is not started)."""

    name: str = "test"

    def missing_requirements(self) -> list[str]:
        return []

    def unsupported(self, plan: DiscPlan) -> list[str]:
        return []

    def size_bound(self, plan: DiscPlan) -> int | None:
        return 30_000_000_000  # more than a BD-25 may hold: the line says so

    def write(self, *args: object, **kwargs: object) -> WriteResult:
        raise AssertionError("no compilation in this test")


def test_the_compile_dialog_is_in_english(
    qapp: QApplication, project: Project, tmp_path: Path
) -> None:
    dialog = CompileDialog(project, base_dir=tmp_path, writer=IdleWriter(), iso_backend=None)
    dialog.show()
    qapp.processEvents()
    seen = texts(dialog)
    assert any(text.startswith("✓  Ready: 1 title, 1 menu, volume “") for text in seen)
    assert any(text.startswith("✓  Size: 30.00 GB at most") for text in seen)
    assert french_leftovers(seen) == []
    dialog.close()
