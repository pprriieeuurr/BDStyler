"""The interface in each language: every displayed text comes from the catalog, with no French
left.

The real windows (main window of each interface and its panels, start dialog, color palette,
templates of the user, preferences, compilation, diagnosis) are walked through in each language
of the catalogs, on a project with English names. In English, an accented letter, « » quotes, a
space before a double punctuation mark or a common French word betray a text that ``tr()`` did
not mark (or an incomplete catalog).
German, Spanish and Italian have accents and quotes of their own: there, a line written as in
the source catalog gives such a text away, as does a mark that only French uses.
"""

from __future__ import annotations

import contextlib
import functools
import html
import re
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QAction, QClipboard, QKeyEvent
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
    QToolButton,
    QTreeWidget,
    QTreeWidgetItemIterator,
    QWidget,
)

from bdstyler import i18n
from bdstyler.bdmv import DiscPlan, WriteResult
from bdstyler.bdmv.plan import compile_project
from bdstyler.burn.engine import MmcBackend
from bdstyler.burn.simulator import SimulatedDrive
from bdstyler.core import diagnosis, media_import
from bdstyler.core.diagnosis import Libbluray, Stream
from bdstyler.core.playback import Player, screen_lines, tracks_line
from bdstyler.core.recovery import Recovery
from bdstyler.core.settings import SettingsStore
from bdstyler.core.templates import Template, get_template, infer_coloring, templates
from bdstyler.core.user_templates import TemplateStore
from bdstyler.encoders.tools import ToolInfo, inspect_tool
from bdstyler.gui import layer_ops
from bdstyler.gui import operations as ops
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.compile_dialog import CompileDialog
from bdstyler.gui.crash import ErrorDialog
from bdstyler.gui.diagnosis_dialog import DiagnosisDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.modern import navigation
from bdstyler.gui.modern.backstage import HELP, HOME, INFO, NEW, OPEN
from bdstyler.gui.modern.window import ModernWindow
from bdstyler.gui.palette_dialog import PaletteDialog
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.recovery import RecoveryDialog
from bdstyler.gui.template_dialog import StartChoice, TemplateDialog
from bdstyler.gui.template_files import template_filter
from bdstyler.gui.template_form import RenameTemplateDialog, SaveTemplateDialog, TemplateForm
from bdstyler.i18n import tr
from bdstyler.models import (
    FPS_23_976,
    Action,
    ActionKind,
    AudioStreamInfo,
    Button,
    ImageElement,
    MediaInfo,
    Project,
    Rect,
    ShapeElement,
    SourceChapter,
    SubtitleStreamInfo,
    TextElement,
    Title,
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
#: What only French writes: letters that German, Spanish and Italian do not use, a space
#: before a double punctuation mark.
FRENCH_ONLY = re.compile(r"[çâêîôûëïÿœæ]| [:;?!](?=\s|$)", re.IGNORECASE)
#: A ``{…}`` field of a catalog text, and a word (outside the fields).
FIELD = re.compile(r"\{[^{}]*\}")
WORD = re.compile(r"[^\W\d_]{2,}")
#: The letter after a single "&": the access key of a menu or of one of its entries.
ACCESS_KEY = re.compile(r"&([^&])")
#: The languages that have a catalog; besides English, each one is walked through like it.
CATALOG_LANGUAGES = [
    language for language in i18n.available_languages() if language != i18n.SOURCE_LANGUAGE
]
TRANSLATED = [language for language in CATALOG_LANGUAGES if language != "en"]
#: A size in gigabytes, one in megabytes and a list, in each language of the interface.
CONVENTIONS = {
    "de": ("4,37 GB", "812 MB", "17,8 Mbit/s", "a; b"),
    "en": ("4.37 GB", "812 MB", "17.8 Mbit/s", "a; b"),
    "es": ("4,37 GB", "812 MB", "17,8 Mbit/s", "a; b"),
    "fr": ("4,37 Go", "812 Mo", "17,8 Mbit/s", "a ; b"),
    "it": ("4,37 GB", "812 MB", "17,8 Mbit/s", "a; b"),
}


@contextlib.contextmanager
def installed(language: str) -> Iterator[None]:
    """The texts made in the block are in ``language``; those made after it, in the previous
    language again.
    """
    previous = i18n.current_language()
    assert i18n.install(language) == language
    try:
        yield
    finally:
        i18n.install(previous)


@pytest.fixture
def english() -> Iterator[None]:
    with installed("en"):
        yield


@pytest.fixture(params=TRANSLATED)
def language(request: pytest.FixtureRequest) -> Iterator[str]:
    """Each language translated besides English, installed for the test."""
    name: str = request.param
    with installed(name):
        yield name


def french_leftovers(texts: Sequence[str], *, allowed: Sequence[str] = ()) -> list[str]:
    return sorted({text for text in texts if FRENCH.search(text) and text not in allowed})


def _line_pattern(lines: set[str]) -> re.Pattern[str]:
    """One of ``lines`` that has a word, its fields (``{}``) matching any text."""
    patterns = [
        ".+".join(map(re.escape, line.split("{}")))
        for line in sorted(lines)
        if WORD.search(line.replace("{}", ""))  # not only fields and signs
    ]
    return re.compile("|".join(patterns))


@functools.cache
def catalog_lines(language: str) -> tuple[re.Pattern[str], re.Pattern[str]]:
    """A line of the source catalog that the translation into ``language`` changes, and a line
    of that translation.
    """
    path = i18n.LOCALE_DIR / f"{language}.po"
    source: set[str] = set()
    translated: set[str] = set()

    def lines(*texts: str | None) -> set[str]:
        return {
            FIELD.sub("{}", line).strip() for text in texts if text for line in text.split("\n")
        }

    for message in i18n.parse_po(path.read_text(encoding="utf-8")):
        if not message.is_header and not message.obsolete:
            source |= lines(message.msgid, message.msgid_plural)
            translated |= lines(*message.translations)
    return _line_pattern(source - translated), _line_pattern(translated)


def untranslated(texts: Sequence[str], language: str, *, allowed: Sequence[str] = ()) -> list[str]:
    """The lines of ``texts`` left in French in ``language``: a mark that only French uses, or
    a line of the source catalog that no line of the translation explains (otherwise, "{count}
    film" would take the Italian "Titolo del film" for French).
    """
    french, translation = catalog_lines(language)
    lines = {line.strip() for text in texts if text not in allowed for line in text.split("\n")}
    return sorted(
        line
        for line in lines
        if FRENCH_ONLY.search(line) or (french.fullmatch(line) and not translation.fullmatch(line))
    )


def repeated_keys(texts: Sequence[str]) -> list[str]:
    """The access keys that several of ``texts`` share."""
    keys = [
        found.group(1).lower()
        for text in texts
        if (found := ACCESS_KEY.search(text.replace("&&", ""))) is not None
    ]
    return sorted({key for key in keys if keys.count(key) > 1})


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
            tip = Qt.ItemDataRole.ToolTipRole
            found += [widget.itemData(i, tip) or "" for i in range(widget.count())]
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


def new_project(folder: Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    """Project created in the language of the moment: one analyzed movie (file present in
    ``folder``, which becomes the current folder), a menu with four items, one of each kind (the
    image has no file yet). The names that the user typed are in English.
    """
    monkeypatch.chdir(folder)
    Path("movie.mkv").write_bytes(b"dummy")
    analysis = media_import.analyze(Path("movie.mkv"), probe=movie_media)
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
            ImageElement(id="picture", name="picture", rect=Rect(1500, 60, 300, 120)),
            play,
        ]
    )
    main.default_button_id = play.id
    return project


@pytest.fixture
def project(english: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    """The project of :func:`new_project`, created in English."""
    return new_project(tmp_path, monkeypatch)


@pytest.fixture
def translated_project(language: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    """The project of :func:`new_project`, created in each translated language."""
    return new_project(tmp_path, monkeypatch)


def main_window_texts(qapp: QApplication, project: Project) -> list[str]:
    """What the main window shows: the form of the menu, of each kind of item (a button with a
    broken action among them), of a multiple selection and of the title, and the undo of a
    duplication.
    """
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
    # form of each kind of item
    for element_id in ("band", "heading", "picture", "btn-play", "btn-lost"):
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
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard  # no modal dialog
    assert window.close()
    return seen


def modern_texts(window: ModernWindow) -> list[str]:
    """:func:`texts`, with the names that the icon buttons give to a screen reader and the
    second line of the titles in the left pane, which the pane paints itself. The labels of the
    ribbon are read on one line, without the arrow of those that open a list.
    """
    labels = {
        button.text(): " ".join(button.text().removesuffix(" ▾").split("\n"))
        for button in window.findChildren(QToolButton)
    }
    found = [labels.get(text, text) for text in texts(window)]
    for widget in window.findChildren(QWidget):
        found.append(widget.accessibleName())
        if isinstance(widget, QListWidget):
            for row in range(widget.count()):
                detail = widget.item(row).data(navigation._DETAIL)
                found.append(detail if isinstance(detail, str) else "")
    return [text for text in found if text]


def modern_window_texts(qapp: QApplication, project: Project) -> list[str]:
    """What the modern window shows: its header, ribbon, panes and status bar over a button, a
    multiple selection and a title, the commands that its search lists, then each page of its
    File view, with a recent project and the details of each template. The paths of this
    machine are left out.
    """
    window = ModernWindow(ProjectDocument(project), restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.resize(1400, 850)
    window.show()
    qapp.processEvents()
    seen = modern_texts(window)
    scene = window.current_scene()
    assert scene is not None
    for ids in (["band", "heading"], ["btn-play"]):  # multiple selection, then a button
        scene.select_ids(ids)
        qapp.processEvents()
        seen += modern_texts(window)
    window.duplicate_selection()  # the undo of a duplication
    window.show_title(project.titles[0].id)
    qapp.processEvents()
    seen += modern_texts(window)
    seen += window._header.search.search("a")  # the commands that the search lists
    recent = Path("trip.bdstyler").resolve()
    recent.write_bytes(b"")
    window.settings_store.remember(recent)
    for page in (HOME, OPEN, INFO, HELP, NEW):
        window.open_backstage(page)
        qapp.processEvents()
        seen += modern_texts(window)
    gallery = window._backstage.gallery
    for row in range(gallery.count()):
        gallery.setCurrentRow(row)
        seen += modern_texts(window)
    window.close_backstage()
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard  # no modal dialog
    assert window.close()
    return [text for text in seen if str(recent.parent) not in text]


def modern_parts() -> set[str]:
    """One text of each part of the modern window, to tell that the walk reached it."""
    return {
        tr("Presse-papiers"),  # a group of the ribbon
        tr("Rechercher une commande (Alt+Q)"),  # the header
        tr("Menus ({count})").format(count=1),  # the left pane
        tr(
            "{count} éléments sélectionnés.\nUtilisez l'onglet Accueil du ruban pour les gérer "
            "ensemble."
        ).format(count=2),
        tr("Tous les modèles"),  # the Home page of the File view
        tr("Créer le projet"),  # its New page
        tr("Ouvrir le dossier du projet"),  # its Information page
    }


def copy_paste_texts(project: Project) -> list[str]:
    """The message of a copy, the undo of a paste and of an alignment, the message of an
    alignment that moves nothing; then the context menu and the tips of the alignments.
    """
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
    menu = window.context_menu(view, QPoint(0, 0))
    assert menu is not None
    seen += [action.text() for action in menu.actions()]
    seen += [action.statusTip() for action in window.align_actions.values()]
    seen += [action.statusTip() for action in window.distribute_actions.values()]
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard  # no modal dialog
    assert window.close()
    return seen


def grouping_texts(project: Project) -> tuple[list[str], list[str]]:
    """The undo of a grouping, the message of an ungrouping and the ones of what cannot be done,
    then the entries of the context menu and the tips of the two commands; and, apart, the
    entries of the context menu.
    """
    window = MainWindow(ProjectDocument(project), restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    scene, view = window.current_scene(), window.current_view()
    assert scene is not None and view is not None
    scene.select_ids(["band", "heading"])
    assert window.group_selection() is not None
    seen = [window.act_undo.text()]
    assert window.ungroup_selection() == 2
    seen.append(window.statusBar().currentMessage())
    seen.append(window.act_undo.text())
    assert window.ungroup_selection() == 0
    seen.append(window.statusBar().currentMessage())
    scene.select_ids(["band"])
    assert window.group_selection() is None
    seen.append(window.statusBar().currentMessage())
    menu = window.context_menu(view, QPoint(0, 0))
    assert menu is not None
    entries = [action.text() for action in menu.actions()]
    seen += [*entries, window.act_group.statusTip(), window.act_ungroup.statusTip()]
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard  # no modal dialog
    assert window.close()
    return seen, entries


def plain(text: str) -> list[str]:
    """The lines of a rich text tip (``<qt>`` and ``<br>``), without the marks."""
    return [html.unescape(line) for line in re.sub(r"<[^>]*>", "\n", text).split("\n") if line]


def layers_texts(project: Project) -> list[str]:
    """What the layers panel says in the main window: its title, the tip of each state of an
    eye and of a lock (an element, a group half hidden and half locked), the name of a group
    and the tip of a hidden element, the undo of each change that it makes, and what it says
    in the place of the rows of an empty menu, then of no menu.
    """
    window = MainWindow(ProjectDocument(project), restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    scene, doc = window.current_scene(), window.document
    assert scene is not None
    menu_id = scene.menu_id
    scene.select_ids(["band", "heading"])
    assert window.group_selection() is not None
    seen: list[str] = []

    def look() -> None:
        window._layers.flush()
        seen.extend(line for text in texts(window) for line in plain(text))
        seen.append(window.act_undo.text())

    look()
    for ids, field, value in (
        (["btn-play"], "visible", False),  # a hidden element: Show, and what it says of itself
        (["band"], "visible", False),  # half the group: Hide all
        (["btn-play"], "locked", True),
        (["btn-play"], "locked", False),
        (["band"], "locked", True),  # half the group: Lock all
        (["band"], "visible", True),
    ):
        layer_ops.set_flag(doc, menu_id, ids, field, value)  # type: ignore[arg-type]
        look()
    layer_ops.rename_element(doc, menu_id, "btn-play", "Start")
    look()
    layer_ops.reorder_layers(doc, menu_id, ["btn-play", "band", "heading", "picture"])
    look()
    ops.delete_elements(doc, menu_id, [element.id for element in doc.project.menus[0].elements])
    seen.append(window._layers.empty_text())
    for tab in window.open_menu_ids():
        window._discard_tab(tab)
    seen.append(window._layers.empty_text())
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard  # no modal dialog
    assert window.close()
    return seen


def modern_layers_texts(project: Project) -> list[str]:
    """What the modern window says of the layers: the pane, its heading and the ribbon toggle."""
    window = ModernWindow(ProjectDocument(project), restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.resize(1400, 850)
    window.show()
    QApplication.processEvents()
    layer_ops.set_flag(
        window.document, window.document.project.menus[0].id, ["btn-play"], "visible", False
    )
    window._layers.flush()
    seen = [line for text in modern_texts(window) for line in plain(text)]
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard  # no modal dialog
    assert window.close()
    return seen


def start_dialog_texts() -> list[str]:
    """The start dialog, with the details of each template."""
    dialog = TemplateDialog(startup=True, recent=[Path("trip.bdstyler")])
    seen = texts(dialog)
    for key in dialog.template_keys():
        dialog.select_template(key)
        seen += texts(dialog)
    return seen


def template_texts(template: Template) -> list[str]:
    """The names and texts of the project that ``template`` builds."""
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
    return seen


def template_window() -> MainWindow:
    """Main window of a new project made from the "movie and extras" template, on a free slot."""
    window = MainWindow(restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.choose_start = lambda startup: StartChoice(template="movie-bonuses")
    window.new_project()
    window.show_title(window.document.project.titles[1].id)  # a free slot
    return window


def preferences(folder: Path) -> PreferencesDialog:
    """The Preferences, with ffmpeg found and ffprobe really looked for (in vain) in ``folder``."""

    def inspect(tools_dir: Path | None) -> list[ToolInfo]:
        return [
            ToolInfo("ffmpeg", Path("tools") / "ffmpeg", "7.1", libx264=True),
            inspect_tool("ffprobe", folder, environ={"PATH": ""}),
        ]

    return PreferencesDialog(SettingsStore(environ={"PATH": ""}), inspect=inspect)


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

    def video_rates(self, plan: DiscPlan) -> tuple[int, ...] | None:
        return None

    def write(self, *args: object, **kwargs: object) -> WriteResult:
        raise AssertionError("no compilation in this test")


def compile_dialog_texts(qapp: QApplication, project: Project, folder: Path) -> list[str]:
    """The compilation dialog of ``project``, its checks done."""
    dialog = CompileDialog(project, base_dir=folder, writer=IdleWriter(), iso_backend=None)
    dialog.show()
    qapp.processEvents()
    seen = texts(dialog)
    dialog.close()
    return seen


def burn_dialog_texts(
    burner_on: Callable[[SimulatedDrive], MmcBackend], folder: Path
) -> tuple[list[str], str]:
    """The burn dialog on a drive that holds a blank BD-R, before the burn then after it: its
    texts and its log line by line, without the stamp of each line. With them, the path of
    the image, which the dialog shows as it is.
    """
    image = folder / "film.iso"
    image.write_bytes(bytes(2048 * 40))
    dialog = BurnDialog(image, backend=burner_on(SimulatedDrive(settle_polls=0)))
    dialog.show()
    assert dialog.wait()
    seen = texts(dialog)
    assert dialog.start() and dialog.wait()
    seen += texts(dialog)
    seen += [line.split("] ", 1)[-1] for line in dialog.log_view.toPlainText().splitlines()]
    dialog.stop_looking()
    dialog.close()
    return seen, str(image)


@pytest.fixture
def libbluray_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    """libbluray opens every disc and reads a title of 3 minutes 5 seconds."""
    streams = (
        Stream("video", "h264", 1920, 1080),
        Stream("audio", "ac3", language="eng"),
        Stream("subtitle", "hdmv_pgs_subtitle", language="eng"),
    )
    found = Libbluray(opened=True, playlists=(("00001", 185),), streams=streams)
    monkeypatch.setattr(diagnosis, "probe_libbluray", lambda target, **kwargs: found)


def diagnosis_dialog_texts(qapp: QApplication, project: Project, folder: Path) -> list[str]:
    """The diagnosis dialog before, then after diagnosing a disc whose index cannot be read:
    its texts, then its report line by line.
    """
    disc = folder / "DISC"
    (disc / "BDMV").mkdir(parents=True)
    (disc / "BDMV" / "index.bdmv").write_bytes(b"INDY0200" + bytes(100))
    dialog = DiagnosisDialog(project, base_dir=folder, path=disc)
    dialog.show()
    qapp.processEvents()
    seen = [*texts(dialog), dialog.report_view.placeholderText()]
    dialog.start()
    seen += texts(dialog) + dialog.report_view.toPlainText().splitlines()
    dialog.close()
    return seen


def simulation_texts(project: Project) -> list[str]:
    """The simulation in the main window: its keys, a movie over the menu, its next chapter
    and the stop, then a disc that cannot be made yet (a menu without a button).
    """
    project.titles[0].end_action = Action(kind=ActionKind.NONE)
    window = MainWindow(ProjectDocument(project), restore_state=False)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.act_simulation.setChecked(True)
    scene = window.current_scene()
    assert scene is not None
    seen = [window.statusBar().currentMessage()]
    scene.simulate_click("btn-play")
    seen += [window.statusBar().currentMessage(), *scene.playback_texts()]
    for key in (Qt.Key.Key_PageDown, Qt.Key.Key_End):
        scene.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier))
        seen += [window.statusBar().currentMessage(), *scene.playback_texts()]
    ops.add_menu(window.document, "Empty")  # its tab opens: the disc cannot be made any more
    seen.append(window.statusBar().currentMessage())
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard  # no modal dialog
    assert window.close()
    return seen


def playback_texts(project: Project) -> list[str]:
    """What the simulation of the disc says (``core/playback.py``): a menu, a hidden button, one
    that only chooses tracks, a movie chapter by chapter until its end and the stop, "Top Menu",
    then a slot of a template, without its video nor its chapters.
    """
    movie = project.titles[0]
    movie.end_action = Action(kind=ActionKind.NONE)
    slot = Title(name="Slot")
    project.add_title(slot)
    main = project.menus[0]
    main.elements += [
        Button(
            id="btn-hidden",
            label="Hidden",
            rect=Rect(160, 520, 480, 90),
            visible=False,
            actions=[Action(kind=ActionKind.JUMP_TITLE, title_id=movie.id)],
        ),
        Button(
            id="btn-tracks",
            label="Tracks",
            rect=Rect(160, 640, 480, 90),
            actions=[
                Action(kind=ActionKind.SET_AUDIO, stream_number=2),
                Action(kind=ActionKind.SET_SUBTITLE, stream_number=1),
            ],
        ),
        Button(
            id="btn-scene",
            label="Scene",
            rect=Rect(160, 760, 480, 90),
            actions=[
                Action(kind=ActionKind.SET_SUBTITLE, stream_number=1),
                Action(kind=ActionKind.PLAY_CHAPTER, title_id=slot.id, chapter_number=3),
            ],
        ),
    ]
    player = Player(compile_project(project, slots=True))
    states = [player.show_menu(main.id), player.activate("btn-hidden")]
    states += [player.activate("btn-tracks"), player.activate("btn-play")]
    states += [player.next_chapter(), player.next_chapter(), player.end_of_title()]
    states += [player.top_menu(), player.activate("btn-tracks"), player.activate("btn-scene")]
    seen: list[str] = []
    for state in states:
        seen += [state.message, *state.notes, *screen_lines(state), tracks_line(state)]
    return seen


# --------------------------------------------------------------------------- every language
@pytest.mark.parametrize("interface_language", i18n.available_languages())
def test_numbers_sizes_and_lists_follow_the_conventions_of_each_language(
    interface_language: str,
) -> None:
    assert interface_language in CONVENTIONS, "conventions of the new language to add"
    with installed(interface_language):
        found = (
            i18n.format_size(4_370_000_000, 2),
            i18n.format_size(812_000_000),
            i18n.format_rate(17_840_000),
            i18n.join_list(["a", "b"]),
        )
    assert found == CONVENTIONS[interface_language]


@pytest.mark.parametrize("interface_language", i18n.available_languages())
def test_an_access_key_leads_to_a_single_entry_of_each_menu(
    qapp: QApplication, interface_language: str
) -> None:
    """In the menu bar and in each menu, the letters after "&" differ (Alt+letter, then the
    letter, opens the menu or triggers the entry at once).
    """
    with installed(interface_language):
        window = MainWindow(restore_state=False)
    menus = [("menu bar", window.menuBar().actions())]
    menus += [(menu.title(), menu.actions()) for menu in window.findChildren(QMenu)]
    repeated: dict[str, list[str]] = {}
    for title, actions in menus:
        shown = [action.text() for action in actions if action.isVisible()]
        if keys := repeated_keys(shown):
            repeated[title] = keys
    assert repeated == {}


# --------------------------------------------------------------------------- English
def test_a_new_project_is_named_in_english(project: Project) -> None:
    assert project.name == "New project"
    assert project.menus[0].name == "Main menu"
    assert [chapter.name for chapter in project.titles[0].chapters] == ["Opening", "Chapter 2"]
    analysis = media_import.analyze(Path("movie.mkv"), probe=movie_media)
    assert media_import.summarize([analysis]).startswith("1 title added — ")


def test_the_title_report_is_in_english(project: Project) -> None:
    lines = media_import.describe_title(project.titles[0])
    assert french_leftovers(lines) == []
    assert media_import.title_status(project.titles[0])[1] == "needs conversion"


def test_the_simulation_in_the_main_window_is_in_english(
    qapp: QApplication, project: Project
) -> None:
    seen = simulation_texts(project)
    assert seen[0].startswith("Simulation: arrows and Enter in the menus, Home for the Top Menu")
    assert {
        "“Play” → “Movie”, chapter 1",
        "Chapter 2 of 2 · 5:00",
        "PgUp / PgDn: chapters · End: end of the title · Home: Top Menu",
        "End of “Movie” → playback stops",
        "Playback stopped",
        "Home: Top Menu",
    } <= set(seen)
    assert seen[-1].startswith("Simulation of the menus only, the disc cannot be made yet: ")
    assert french_leftovers(seen) == []


def test_the_simulation_of_the_disc_is_in_english(project: Project) -> None:
    seen = playback_texts(project)
    assert {
        "This button is not on the disc.",
        "“Movie” has no other chapter after this one.",
        "End of “Movie” → playback stops",
        "Playback stopped",
        "Top Menu → menu “Main menu”",
        "“Scene” → “Slot”, chapter 1",
        "“Slot” has only one chapter: playback starts from it.",
        "Audio: track 2, not in this title · Subtitles: track 1, not in this title",
    } <= set(seen)
    assert french_leftovers(seen) == []


def test_the_main_window_is_in_english(qapp: QApplication, project: Project) -> None:
    seen = main_window_texts(qapp, project)
    # The forms were indeed built (menu, image, button, multiple selection, title), with the
    # placeholders of the lists: no navigation neighbor, target of a broken action.
    built = {"Default button", "Opacity", "Content", "Source title", "Audio tracks"}
    assert built | {"&Undo Duplicate", "(none)", "(not found)"} <= set(seen)
    assert "2 items selected.\nUse the Edit menu to manage them together." in seen
    assert french_leftovers(seen) == []


def test_the_modern_window_is_in_english(qapp: QApplication, project: Project) -> None:
    seen = modern_window_texts(qapp, project)
    assert modern_parts() <= set(seen)
    assert french_leftovers(seen) == []


def test_copy_paste_and_alignment_are_in_english(
    qapp: QApplication, offscreen_clipboard: QClipboard, project: Project
) -> None:
    seen = copy_paste_texts(project)
    assert seen[:4] == ["2 items copied", "&Undo Paste", "&Undo Align left", "Nothing to move"]
    assert {"Cu&t", "&Copy", "&Paste", "Ali&gn"} <= set(seen)
    assert french_leftovers(seen) == []


def test_grouping_is_in_english(qapp: QApplication, project: Project) -> None:
    seen, _ = grouping_texts(project)
    assert seen[:5] == [
        "&Undo Group",
        "2 items ungrouped",
        "&Undo Ungroup",
        "Nothing to ungroup",
        "Nothing to group",
    ]
    assert {"Gr&oup", "Ungroup"} <= set(seen)
    assert french_leftovers(seen) == []


def test_the_layers_are_in_english(qapp: QApplication, project: Project) -> None:
    seen = layers_texts(project)
    assert {
        "Layers",
        "Hide",
        "Show",
        "Lock",
        "Unlock",
        "Hide all",
        "Lock all",
        "Group (2)",
        "Hidden: it cannot be selected in the menu.",
        "This menu has no elements.",
        "No menu open.",
    } <= set(seen)
    assert {"&Undo Hide", "&Undo Show", "&Undo Lock", "&Undo Unlock", "&Undo Rename"} <= set(seen)
    assert "&Undo Reorder layers" in seen
    assert french_leftovers(seen) == []


def test_the_layers_of_the_modern_window_are_in_english(
    qapp: QApplication, project: Project
) -> None:
    seen = modern_layers_texts(project)
    assert {"Layers", "&Layers pane", "Show"} <= set(seen)
    assert french_leftovers(seen) == []


def test_the_start_dialog_is_in_english(qapp: QApplication, english: None) -> None:
    seen = start_dialog_texts()
    assert "Welcome to BDStyler" in seen and "Create the project" in seen
    assert any("4 video slots: Movie; Extra 1; Extra 2; Extra 3" in text for text in seen)
    assert french_leftovers(seen) == []


def test_the_templates_are_in_english(qapp: QApplication, english: None) -> None:
    for template in templates():
        assert french_leftovers(template_texts(template)) == [], template.key
    labels = [b.label for b in templates()[1].build().menus[0].buttons()]
    assert labels == ["Play", "Chapters"]


def test_a_template_in_the_main_window_is_in_english(qapp: QApplication, english: None) -> None:
    window = template_window()
    seen = texts(window)
    message = window.statusBar().currentMessage()
    assert message.startswith("Template “Movie and extras”: 4 video slots to fill.")
    assert "○ Extra 1" in seen and "Choose the video…" in seen
    assert french_leftovers(seen) == []


def test_the_preferences_are_in_english(qapp: QApplication, english: None, tmp_path: Path) -> None:
    dialog = preferences(tmp_path)
    assert dialog.status_label.text() == (
        f"✓ ffmpeg 7.1, with libx264 — {Path('tools') / 'ffmpeg'}\n✗ ffprobe: not found"
    )
    # The name of each language is written in that language: "Français" stays in French.
    assert french_leftovers(texts(dialog), allowed=[i18n.language_name("fr")]) == []


def test_the_compile_dialog_is_in_english(
    qapp: QApplication, project: Project, tmp_path: Path
) -> None:
    seen = compile_dialog_texts(qapp, project, tmp_path)
    assert any(text.startswith("✓  Ready: 1 title, 1 menu, volume “") for text in seen)
    assert any(text.startswith("⚠  Size: up to 30.00 GB") for text in seen)
    assert (
        "•  Video: standard quality, constant (CRF 19); the size depends on the pictures." in seen
    )
    assert "Encoding" in seen and "BD-50 (50 GB, two layers)" in seen
    assert "Fitted to the disc" in seen
    assert french_leftovers(seen) == []


def test_the_burn_dialog_is_in_english(
    qapp: QApplication,
    english: None,
    burner_on: Callable[[SimulatedDrive], MmcBackend],
    tmp_path: Path,
) -> None:
    seen, image = burn_dialog_texts(burner_on, tmp_path)
    assert {
        "Burn the disc — film.iso",
        "Burner",
        "Refresh",
        "Blank BD-R, 25.0 GB (BDSTYL-SIM-000)",
        "Automatic (2×)",
        "Verify the disc after the burn",
        "System tool…",
        "Burn another disc",
        "Done.",
    } <= set(seen)
    assert f"Burn started: {image} on S: — BDSTYLER SIMULATED BD-R" in seen
    assert "Speed: Automatic (2×) — verification: yes — ejection: yes" in seen
    assert any(
        text.startswith("✓  Disc burned and verified: it is identical to the image.\nDuration: ")
        and text.endswith("\nThe disc was ejected.")
        for text in seen
    )
    # the path of the image is the machine's own business
    assert french_leftovers([text for text in seen if image not in text]) == []


@pytest.mark.usefixtures("libbluray_reads")
def test_the_diagnosis_dialog_is_in_english(
    qapp: QApplication, project: Project, tmp_path: Path
) -> None:
    seen = diagnosis_dialog_texts(qapp, project, tmp_path)
    assert "Diagnose a disc" in seen and "Independent judges" in seen
    assert any(text.startswith("✗  1 problem found.") for text in seen)
    assert french_leftovers(seen) == []


# --------------------------------------------------------------------------- German, Spanish…
def test_a_new_project_is_named_in_each_language(
    language: str, translated_project: Project
) -> None:
    chapters = translated_project.titles[0].chapters
    assert chapters[1].name == tr("Chapitre {number}").format(number=2)
    analysis = media_import.analyze(Path("movie.mkv"), probe=movie_media)
    names = [translated_project.name, translated_project.menus[0].name, chapters[1].name]
    assert untranslated([*names, media_import.summarize([analysis])], language) == []


def test_the_title_report_is_translated(language: str, translated_project: Project) -> None:
    title = translated_project.titles[0]
    lines = [*media_import.describe_title(title), media_import.title_status(title)[1]]
    assert untranslated(lines, language) == []


def test_the_simulation_in_the_main_window_is_translated(
    qapp: QApplication, language: str, translated_project: Project
) -> None:
    assert untranslated(simulation_texts(translated_project), language) == []


def test_the_simulation_of_the_disc_is_translated(
    language: str, translated_project: Project
) -> None:
    assert untranslated(playback_texts(translated_project), language) == []


def test_the_main_window_is_translated(
    qapp: QApplication, language: str, translated_project: Project
) -> None:
    seen = main_window_texts(qapp, translated_project)
    built = {tr("Bouton par défaut"), tr("Contenu"), tr("Titre source"), tr("Pistes audio")}
    built |= {tr("Opacité"), tr("(aucun)"), tr("(introuvable)")}
    built.add(tr("&Annuler {action}").format(action=tr("Dupliquer")))
    assert built <= set(seen)
    assert untranslated(seen, language) == []


def test_the_modern_window_is_translated(
    qapp: QApplication, language: str, translated_project: Project
) -> None:
    seen = modern_window_texts(qapp, translated_project)
    assert modern_parts() <= set(seen)
    assert untranslated(seen, language) == []


def test_copy_paste_and_alignment_are_translated(
    qapp: QApplication,
    offscreen_clipboard: QClipboard,
    language: str,
    translated_project: Project,
) -> None:
    seen = copy_paste_texts(translated_project)
    assert {tr("Co&uper"), tr("&Copier"), tr("C&oller"), tr("Ali&gner")} <= set(seen)
    assert untranslated(seen, language) == []


def test_grouping_is_translated(
    qapp: QApplication, language: str, translated_project: Project
) -> None:
    seen, entries = grouping_texts(translated_project)
    assert {tr("Group&er"), tr("Dissoc&ier")} <= set(seen)
    assert untranslated(seen, language) == []
    assert repeated_keys(entries) == []  # an access key leads to one entry of the context menu


def test_the_layers_are_translated(
    qapp: QApplication, language: str, translated_project: Project
) -> None:
    seen = layers_texts(translated_project)
    for source in (
        "Calques",
        "Masquer",
        "Afficher",
        "Verrouiller",
        "Déverrouiller",
        "Masquer tout",
        "Verrouiller tout",
        "Masqué : il ne peut pas être sélectionné dans le menu.",
        "Aucun élément dans ce menu.",
        "Aucun menu ouvert.",
    ):
        assert tr(source) in seen, source
    assert tr("Groupe ({count})").format(count=2) in seen
    assert untranslated(seen, language) == []


def test_the_layers_of_the_modern_window_are_translated(
    qapp: QApplication, language: str, translated_project: Project
) -> None:
    seen = modern_layers_texts(translated_project)
    assert {tr("Calques"), tr("Volet des &calques"), tr("Afficher")} <= set(seen)
    assert untranslated(seen, language) == []


def test_the_start_dialog_is_translated(qapp: QApplication, language: str) -> None:
    seen = start_dialog_texts()
    assert {tr("Bienvenue dans BDStyler"), tr("Créer le projet")} <= set(seen)
    assert untranslated(seen, language) == []


def test_the_templates_are_translated(qapp: QApplication, language: str) -> None:
    for template in templates():
        assert untranslated(template_texts(template), language) == [], template.key


def test_a_template_in_the_main_window_is_translated(qapp: QApplication, language: str) -> None:
    seen = texts(template_window())
    assert tr("Choisir la vidéo…") in seen
    assert untranslated(seen, language) == []


def test_the_preferences_are_translated(qapp: QApplication, language: str, tmp_path: Path) -> None:
    seen = texts(preferences(tmp_path))
    names = [i18n.language_name(name) for name in i18n.available_languages()]
    assert set(names) <= set(seen)  # each one in its own language, "Français" included
    assert untranslated(seen, language, allowed=[i18n.language_name("fr")]) == []


def test_the_compile_dialog_is_translated(
    qapp: QApplication, language: str, translated_project: Project, tmp_path: Path
) -> None:
    seen = compile_dialog_texts(qapp, translated_project, tmp_path)
    assert any(text.startswith("✓  ") for text in seen)  # the checks were made
    assert untranslated(seen, language) == []


def test_the_burn_dialog_is_translated(
    qapp: QApplication,
    language: str,
    burner_on: Callable[[SimulatedDrive], MmcBackend],
    tmp_path: Path,
) -> None:
    seen, image = burn_dialog_texts(burner_on, tmp_path)
    assert any(text.startswith("✓  ") for text in seen)  # the disc was burned
    assert {tr("Graver un autre disque"), tr("Outil du système…"), tr("Terminé.")} <= set(seen)
    assert untranslated([text for text in seen if image not in text], language) == []


@pytest.mark.usefixtures("libbluray_reads")
def test_the_diagnosis_dialog_is_translated(
    qapp: QApplication, language: str, translated_project: Project, tmp_path: Path
) -> None:
    seen = diagnosis_dialog_texts(qapp, translated_project, tmp_path)
    assert any(text.startswith("✗  ") for text in seen)  # the disc was diagnosed
    assert untranslated(seen, language) == []


# --------------------------------------------------------- color palette, templates of the user
def palette_texts() -> list[str]:
    """The color palette of a project made from the "series" template: its colorings, its colors
    and the names that these give to a screen reader.
    """
    project = get_template("series").build()
    dialog = PaletteDialog(project, coloring=project.coloring or infer_coloring(project))
    return texts(dialog) + [button.accessibleName() for button in dialog.color_buttons.values()]


def user_template_texts(folder: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """What the templates of the user add: the start dialog and the File view over one of them,
    the dialogs that name it and the one that confirms its deletion, then what the window says as
    one is saved, exported, deleted, imported, imported again and refused. The names that the
    user typed are in English; the folders of this machine are left out.
    """
    store = TemplateStore(folder / "config")
    own = store.add(get_template("series").build(), "Trip")
    seen: list[str] = [template_filter()]

    dialog = TemplateDialog(startup=False, store=store)
    for key in (own.key, "movie"):
        dialog.select_template(key)
        seen += texts(dialog)

    modern = ModernWindow(restore_state=False, template_store=store)
    modern.open_backstage(NEW)
    gallery = modern._backstage.gallery
    gallery.setCurrentRow(gallery.values().index(own.key))
    seen += modern_texts(modern)
    assert modern.close()

    save = SaveTemplateDialog(get_template("series").build(), taken=["Trip"])
    seen += texts(save)
    save.name_edit.setText("Trip")  # it will take the place of that one
    seen += texts(save)
    rename = RenameTemplateDialog("Mine", "", others=["Trip"])
    rename.name_edit.setText("Trip")  # refused
    seen += texts(rename)

    def say(title: str, text: str) -> None:
        seen.extend([title, *text.split("\n")])

    def shown(box: QMessageBox) -> int:
        seen.extend([box.windowTitle(), box.text(), *(b.text() for b in box.buttons())])
        return 0  # no button clicked: the template stays

    monkeypatch.setattr(QMessageBox, "exec", shown)
    window = MainWindow(
        ProjectDocument(get_template("series").build()),
        restore_state=False,
        template_store=store,
    )
    window.report_error = window.show_information = say
    assert not window._confirm_delete_template_box("Trip")
    window.ask_new_template = lambda project: TemplateForm(
        name="Mine", description="", slot_names=tuple(title.name for title in project.titles)
    )
    window.save_as_template()
    seen.append(window.statusBar().currentMessage())
    shared = folder / "shared.bdtemplate"
    window.choose_template_destination = lambda name: shared
    window.export_template(own.key)
    seen.append(window.statusBar().currentMessage())
    window.confirm_delete_template = lambda name: True
    window.delete_template(own.key)
    seen.append(window.statusBar().currentMessage())
    window.choose_template_file = lambda: shared
    window.import_template()  # added
    seen.append(window.statusBar().currentMessage())
    window.import_template(shared)  # already there
    broken = folder / "notes.bdtemplate"
    broken.write_bytes(b"not a template")
    window.import_template(broken)
    window.ask_save_changes = lambda: QMessageBox.StandardButton.Discard  # no modal dialog
    assert window.close()
    return [text.replace(str(folder), "") for text in seen if text]


def test_the_color_palette_is_in_english(qapp: QApplication, english: None) -> None:
    seen = palette_texts()
    assert {
        "Color palette",
        "Change a color: it changes everywhere it is used.",
        "Color schemes of the “Series” template",
        "Choose another color",
    } <= set(seen)
    assert any(text.startswith("Menu backgrounds") for text in seen)
    assert french_leftovers(seen) == []


def test_the_color_palette_is_translated(qapp: QApplication, language: str) -> None:
    seen = palette_texts()
    assert {tr("Palette de couleurs"), tr("Choisir une autre couleur")} <= set(seen)
    assert untranslated(seen, language) == []


def test_the_templates_of_the_user_are_in_english(
    qapp: QApplication, english: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = user_template_texts(tmp_path, monkeypatch)
    assert {
        "BDStyler templates (*.bdtemplate);;All files (*)",
        "Your template",
        "Export…",
        "Import a template…",
        "Save as template",
        "A template already has this name: it will be replaced.",
        "Replace",
        "Another template already has this name.",
        "Delete the template “Trip”? The projects made from it do not change.",
        "Template “Mine” saved: File → New offers it.",
        "Template “Trip” deleted.",
        "Template “Trip” added: File → New offers it.",
        "Template already there",
        "Cannot import",
        "This file is not a BDStyler template.",
    } <= set(seen)
    assert french_leftovers(seen) == []


def test_the_templates_of_the_user_are_translated(
    qapp: QApplication, language: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = user_template_texts(tmp_path, monkeypatch)
    wanted = {tr("Votre modèle"), tr("Exporter…"), tr("Remplacer")}
    wanted |= {tr("Modèle déjà présent"), tr("Import impossible")}
    assert wanted <= set(seen)
    assert untranslated(seen, language) == []


# ------------------------------------------------- unexpected error, recovery of projects
def error_dialog() -> ErrorDialog:
    return ErrorDialog(
        "what runs, then the trace", log_dir=Path("logs"), open_url=str, open_folder=str
    )


def error_dialog_texts() -> list[str]:
    """The dialog of an unexpected error, and what its first button says once clicked."""
    return [*texts(error_dialog()), tr("Détails &copiés")]


def recovery_dialog(count: int) -> RecoveryDialog:
    """The copies of ``count`` projects: the first never saved, the others with their file."""
    moment = datetime(2026, 12, 6, 14, 3)
    copies = [
        Recovery(
            f"s{number}",
            Path(f"s{number}.recovery.json"),
            moment,
            Path(f"Trip {number}.bdstyler") if number else None,
            f"Trip {number}",
        )
        for number in range(count)
    ]
    return RecoveryDialog(copies)


def test_the_error_dialog_is_in_english(qapp: QApplication, english: None) -> None:
    seen = error_dialog_texts()
    assert {"Unexpected error", "&Copy details", "Details &copied"} <= set(seen)
    assert any("(File → Save as…)" in text for text in seen)  # the menu, as it is named
    assert french_leftovers(seen) == []


def test_the_recovery_dialog_is_in_english(qapp: QApplication, english: None) -> None:
    seen = texts(recovery_dialog(2))
    assert {"Project recovery", "&Recover", "&Delete the copy", "&Later"} <= set(seen)
    assert any(text.endswith("of these projects were kept:") for text in seen)
    assert any(text.endswith("\nProject never saved") for text in seen)
    assert french_leftovers(seen) == []
    assert any(text.endswith("of this project were kept:") for text in texts(recovery_dialog(1)))


def test_the_error_dialog_is_translated(qapp: QApplication, language: str) -> None:
    seen = error_dialog_texts()
    assert {tr("Erreur inattendue"), tr("&Copier les détails")} <= set(seen)
    assert untranslated(seen, language) == []


def test_the_recovery_dialog_is_translated(qapp: QApplication, language: str) -> None:
    for count in (1, 2):
        seen = texts(recovery_dialog(count))
        assert {tr("Récupération de projets"), tr("&Récupérer")} <= set(seen)
        assert untranslated(seen, language) == []


@pytest.mark.parametrize("interface_language", i18n.available_languages())
def test_the_buttons_of_these_dialogs_have_their_own_access_key(
    qapp: QApplication, interface_language: str
) -> None:
    with installed(interface_language):
        error, recovery = error_dialog(), recovery_dialog(2)
        copied = tr("Détails &copiés")
        # The note of the recovery dialog names two of its buttons: as they are written.
        note = recovery.findChildren(QLabel)[-1].text()
    for dialog in (error, recovery):
        buttons = [button.text() for button in dialog.findChildren(QAbstractButton)]
        assert len(buttons) >= 3 and repeated_keys(buttons) == [], buttons
    assert repeated_keys([copied, error.report_button.text(), error.folder_button.text()]) == []
    for button in (recovery.open_button, recovery.later_button):
        assert button.text().replace("&", "") in note
