"""Every list and field of the interface has a name for a screen reader.

Qt names a field after the label that is its buddy, and only a label beside it: a field inside a
box, a label made apart from its field or a heading that is a widget of its own name nothing, and
a screen reader then says "edit" or "list" alone. On Windows the name of a list of choices is its
accessible name or its label; on Linux and macOS it is the choice shown, and the label a relation.
:func:`said` reads the first, which says what the field is for on every system.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QHeaderView,
    QLineEdit,
    QPlainTextEdit,
    QSlider,
    QTextEdit,
    QWidget,
)

from bdstyler.core.settings import SettingsStore
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.compile_dialog import CompileDialog
from bdstyler.gui.crash import ErrorDialog
from bdstyler.gui.diagnosis_dialog import DiagnosisDialog
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.layer_delegate import NAME
from bdstyler.gui.layers_panel import LayersPanel
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.palette_dialog import PaletteDialog
from bdstyler.gui.preferences_dialog import PreferencesDialog
from bdstyler.gui.properties_panel import ActionsEditor
from bdstyler.gui.recovery import Recovery, RecoveryDialog
from bdstyler.models import Action, ActionKind, Project, TrackSelection

#: What a user types in or chooses from.
_FIELDS = (
    QAbstractItemView,
    QAbstractSpinBox,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QTextEdit,
    QSlider,
)


def said(widget: QWidget) -> str:
    """What a screen reader calls ``widget``."""
    found = QAccessible.queryAccessibleInterface(widget)
    if isinstance(widget, QComboBox):
        labels = [
            each.text(QAccessible.Text.Name)
            for each, relation in found.relations()
            if relation & QAccessible.RelationFlag.Label
        ]
        # Linux and macOS take the value shown for the name of a list of choices, and what it is
        # for from its label, or its description; Windows takes its name, or its label
        told = next(iter(labels), "") or widget.accessibleDescription()
        return told if widget.accessibleName() or labels else ""
    return str(found.text(QAccessible.Text.Name))


def _part_of_a_control(widget: QWidget) -> bool:
    """Whether ``widget`` is a part of another control, which names it: the headers of a table,
    the field of a number box or of a list of choices, the list that one drops."""
    parent = widget.parentWidget()
    while parent is not None:
        if isinstance(parent, (QComboBox, QAbstractSpinBox)):
            return True
        parent = parent.parentWidget()
    return isinstance(widget, QHeaderView)


def unnamed(top: QWidget) -> list[str]:
    """The lists and fields shown below ``top`` that have no name."""
    return [
        f"{type(widget).__name__} {widget.objectName()!r} in {type(widget.parentWidget()).__name__}"
        for widget in top.findChildren(QWidget)
        if isinstance(widget, _FIELDS)
        and widget.isVisibleTo(top)
        and not _part_of_a_control(widget)
        and not said(widget).strip()
    ]


@pytest.fixture
def window(qapp: QApplication, sample_project: Project, tmp_path: Path) -> MainWindow:
    store = SettingsStore(tmp_path / "settings.json", environ={"PATH": ""})
    window = MainWindow(ProjectDocument(sample_project), restore_state=False, settings=store)
    window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
    window.ask_save_changes = lambda: pytest.fail("asked about unsaved changes")
    window.resize(1400, 850)
    window.show()
    return window


def test_the_fields_of_the_compile_dialog_have_names(
    make_dialog: Callable[..., CompileDialog],
) -> None:
    """The paths of the disc folder and of the image, the video format, the frame rate and the
    font stand in a box with a button or a note: their labels named the boxes."""
    dialog = make_dialog()
    fields = (
        dialog.folder_edit,
        dialog.iso_edit,
        dialog.format_combo,
        dialog.rate_combo,
        dialog.subtitle_font_combo,
        dialog.checks_list,
        dialog.log_view,
    )
    assert [said(field) for field in fields] == [
        "Dossier du disque :",
        "Image ISO :",
        "Format vidéo :",
        "Cadence :",
        "Police :",
        "Vérifications",
        "Journal",
    ]
    assert unnamed(dialog) == []


def test_the_fields_of_the_preferences_have_names(qapp: QApplication) -> None:
    dialog = PreferencesDialog(SettingsStore(environ={"PATH": ""}), inspect=lambda folder: [])
    dialog.show()
    fields = (dialog.folder_edit, dialog.output_edit, dialog.appearance_combo)
    fields += (dialog.language_combo,)
    assert [said(field) for field in fields] == [
        "Dossier de ffmpeg et ffprobe",
        "Dossier proposé pour les nouveaux disques :",
        "Apparence :",
        "Langue de l'interface",
    ]
    assert unnamed(dialog) == []


def test_the_fields_of_the_diagnosis_have_names(qapp: QApplication, tmp_path: Path) -> None:
    dialog = DiagnosisDialog(None, base_dir=tmp_path)
    dialog.show()
    assert [said(dialog.path_edit), said(dialog.report_view)] == ["Disque :", "Vérifications"]
    assert unnamed(dialog) == []


def test_the_fields_of_the_burn_dialog_have_names(
    make_burn_dialog: Callable[..., BurnDialog],
) -> None:
    dialog = make_burn_dialog()
    fields = (dialog.drive_combo, dialog.speed_combo, dialog.copies_spin, dialog.log_view)
    assert [said(field) for field in fields] == ["Graveur :", "Vitesse :", "Copies :", "Journal"]
    assert unnamed(dialog) == []


def test_the_list_of_menus_of_the_palette_has_a_name(
    qapp: QApplication, sample_project: Project
) -> None:
    dialog = PaletteDialog(sample_project)
    dialog.show()
    assert dialog.menu_combo.isVisible() and said(dialog.menu_combo) == "Menu"
    assert unnamed(dialog) == []


def test_the_projects_to_recover_and_the_details_of_an_error_have_names(
    qapp: QApplication, tmp_path: Path
) -> None:
    recovery = RecoveryDialog([Recovery("a", tmp_path / "a.bds", None, None, "Film")])
    error = ErrorDialog(
        "Traceback (most recent call last):",
        log_dir=tmp_path,
        open_url=lambda url: None,
        open_folder=lambda folder: None,
    )
    recovery.show()
    error.show()
    assert said(recovery.list).startswith("BDStyler ne s'est pas fermé normalement.")
    assert said(error.details_view) == "Erreur inattendue"
    assert unnamed(recovery) == unnamed(error) == []


def test_the_search_of_templates_and_the_commands_found_have_names(window: MainWindow) -> None:
    assert said(window._header.template_search) == "Rechercher un modèle"
    search = window._header.search
    assert said(search.completer().popup()) == search.prompt


def test_the_fields_of_the_action_of_a_button_have_names(
    qapp: QApplication, sample_project: Project
) -> None:
    """Their labels are made apart from them, as their words change with the action."""
    film = sample_project.titles[0]
    editor = ActionsEditor()  # not shown: no window to leave behind

    def shown(kind: ActionKind, owner: bool = False) -> list[str]:
        editor.set_data(
            [Action(kind=kind, title_id=film.id)], sample_project, film if owner else None
        )
        assert unnamed(editor) == []
        fields = (editor._target, editor._number, editor._choice)
        return [said(field) for field in fields if field.isVisibleTo(editor)]

    assert shown(ActionKind.PLAY_CHAPTER) == ["Titre", "Chapitre"]
    assert shown(ActionKind.JUMP_MENU) == ["Menu"]
    assert shown(ActionKind.SET_AUDIO) == ["Piste audio"]
    assert shown(ActionKind.SET_SUBTITLE) == ["Sous-titres"]
    # in a pop-up menu, the chapter is chosen in a list of the chapters of its title
    assert shown(ActionKind.PLAY_CHAPTER, owner=True)[-1] == "Chapitre"
    assert editor._choice.isVisibleTo(editor)


def test_a_name_or_a_value_typed_in_place_has_a_name(
    window: MainWindow, sample_project: Project
) -> None:
    """The fields that a row of the layers and a cell of the tables turn into."""

    def typed(view: QAbstractItemView, item: object) -> str:
        view.openPersistentEditor(item)
        editor = view.viewport().findChild(QLineEdit)
        assert editor is not None
        name = said(editor)
        view.closePersistentEditor(item)
        editor.setParent(None)
        return name

    layers = window.findChild(LayersPanel)
    assert layers is not None
    row = layers.element_item("btn-play")
    assert row is not None
    layers.openPersistentEditor(row, NAME)
    editor = layers.viewport().findChild(QLineEdit)
    assert editor is not None and said(editor) == "Nom"
    layers.closePersistentEditor(row, NAME)

    film = sample_project.titles[0]
    film.audio_tracks = [TrackSelection(stream_index=1, language="fre")]
    window.show_title(film.id)
    panel = window._title_panel
    chapters = panel.chapters.table
    assert [typed(chapters, chapters.item(0, column)) for column in (0, 1)] == ["Début", "Nom"]
    tracks = panel.audio_tracks.table
    language = tracks.item(0, 2)
    assert language is not None and language.flags() & Qt.ItemFlag.ItemIsEditable
    assert typed(tracks, language) == "Langue"


def test_no_list_or_field_of_the_window_is_left_without_a_name(
    window: MainWindow, sample_project: Project
) -> None:
    """Every view: the editor with each element selected, and all of them, on each page of the
    inspector, the Title tab and the pages of the File view."""
    scene = window.current_scene()
    assert scene is not None
    found: list[str] = []
    every = [element.id for element in scene.menu().elements]
    selections = [[], *([element_id] for element_id in every), every]
    for selection in selections:
        scene.select_ids(selection)
        for page in ("properties", "style", "navigation"):
            window._show_format_pane(page)
            found += unnamed(window)
    window.show_title(sample_project.titles[0].id)
    window._title_panel.chapters.automatic.header.setChecked(True)
    found += unnamed(window)
    for backstage_page in ("home", "new", "open", "info", "help"):
        window.open_backstage(backstage_page)
        found += unnamed(window)
    assert found == []
