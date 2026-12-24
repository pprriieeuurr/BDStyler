"""The "Subtitles" group of the "Compile disc" dialog: the four lists of the look of the subtitles
and their preview, what a choice does to the project, to the preview and to the undo stack of the
main window, and where the group sits so that the dialog stays as high as it was.

The group alone is tested here and in ``test_subtitle_preview.py``; the rest of the dialog in
``test_compile_dialog.py``.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QGroupBox, QLabel, QWidget

from bdstyler import i18n
from bdstyler.core.disc_choices import (
    SUBTITLE_BOX,
    SUBTITLE_COLOR,
    SUBTITLE_MARGIN,
    SUBTITLE_OUTLINE,
    SUBTITLE_SIZE,
    DiscSetting,
)
from bdstyler.core.subtitle_look import subtitle_style
from bdstyler.gui import subtitle_preview
from bdstyler.gui.compile_dialog import MIN_WIDTH, CompileDialog, DiscChoice, Phase
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.gui.subtitle_raster import RasterError
from bdstyler.gui.toggle_box import ToggleBox
from bdstyler.i18n import tr
from bdstyler.models import (
    DiscSettings,
    Project,
    SubtitleColor,
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    SubtitleTrack,
    VideoFormat,
)
from bdstyler.subtitles import Block, Picture, SubtitleStyle

if TYPE_CHECKING:
    from conftest import DialogReading

# The sample project cites videos: they must exist to be assessed.
pytestmark = pytest.mark.usefixtures("sample_media")

LANGUAGES = ("fr", "en", "de", "es", "it", "pl")
#: The four lists of the group: the setting of the table, the combo of the group and the label.
LISTS = [
    (SUBTITLE_SIZE, "size_combo", "Taille :"),
    (SUBTITLE_COLOR, "color_combo", "Couleur :"),
    (SUBTITLE_OUTLINE, "outline_combo", "Contour :"),
    (SUBTITLE_MARGIN, "margin_combo", "Marge :"),
]
#: A value of each list that the sample project does not have.
OTHER = {
    "subtitle_size": SubtitleSize.LARGE,
    "subtitle_color": SubtitleColor.YELLOW,
    "subtitle_outline": SubtitleOutline.THICK,
    "subtitle_margin": SubtitleMargin.HIGH,
}


LIST_IDS = [setting.field for setting, _, _ in LISTS]


def box_of(widget: QWidget) -> QGroupBox:
    """The group box that ``widget`` is in."""
    parent = widget.parentWidget()
    while parent is not None and not isinstance(parent, QGroupBox):
        parent = parent.parentWidget()
    assert parent is not None
    return parent


def section_of(dialog: CompileDialog, widget: QWidget) -> QWidget:
    """The section of the settings that ``widget`` is in (the output, or the encoding): the child
    of the settings that holds it."""
    holder = dialog.subtitle_look.parentWidget()
    section = widget
    while section.parentWidget() is not holder:
        parent = section.parentWidget()
        assert parent is not None
        section = parent
    return section


def group_labels(group: QGroupBox) -> list[str]:
    return [label.text() for label in group.findChildren(QLabel) if label.text().endswith(":")]


class TestTheGroup:
    @pytest.mark.parametrize("name", LANGUAGES)
    def test_it_holds_the_four_lists_and_the_font_with_their_labels(
        self, make_dialog: Callable[..., CompileDialog], language: None, name: str
    ) -> None:
        i18n.install(name)
        group = make_dialog().subtitle_look
        assert group.title() == tr("Sous-titres")
        assert group_labels(group) == [tr(label) for _, _, label in LISTS] + [tr("Police :")]
        assert group.findChildren(QComboBox) == [
            *(getattr(group, each) for _, each, _ in LISTS),
            group.font_choice.combo,  # the font list: see test_compile_dialog_font.py
        ]

    @pytest.mark.parametrize("name", ["fr", "en", "de"])
    @pytest.mark.parametrize(("setting", "attribute", "_"), LISTS, ids=LIST_IDS)
    def test_each_list_is_the_one_of_the_core_table(
        self,
        make_dialog: Callable[..., CompileDialog],
        language: None,
        setting: DiscSetting,
        attribute: str,
        _: str,
        name: str,
    ) -> None:
        i18n.install(name)
        combo = getattr(make_dialog().subtitle_look, attribute)
        assert [combo.itemText(i) for i in range(combo.count())] == [
            option.name for option in setting.options
        ]
        assert [combo.itemData(i) for i in range(combo.count())] == [
            option.key for option in setting.options
        ]

    def test_the_dialog_keeps_the_attributes_it_always_had(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        group = dialog.subtitle_look
        assert dialog.subtitle_size_combo is group.size_combo
        assert dialog.subtitle_color_combo is group.color_combo
        assert dialog.subtitle_outline_combo is group.outline_combo
        assert dialog.subtitle_margin_combo is group.margin_combo

    def test_the_closed_list_says_what_the_option_chosen_does(
        self, make_dialog: Callable[..., CompileDialog], language: None
    ) -> None:
        i18n.install("en")
        group = make_dialog().subtitle_look
        for combo, setting in (
            (group.outline_combo, SUBTITLE_OUTLINE),
            (group.margin_combo, SUBTITLE_MARGIN),
        ):
            for index, option in enumerate(setting.options):
                combo.setCurrentIndex(index)
                assert combo.toolTip() == option.tooltip != ""
        # the size and the color say nothing of their own: the tooltip of the group does
        assert group.size_combo.toolTip() == ""
        assert "PGS track copied from a video keeps its own" in group.toolTip()
        assert "outline, margin, box and font" in group.toolTip()

    def test_it_starts_on_the_look_of_the_project(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        for field, value in OTHER.items():
            setattr(sample_project.disc, field, value)
        group = make_dialog().subtitle_look
        assert [getattr(group, each).currentData() for _, each, _ in LISTS] == [
            value.value for value in OTHER.values()
        ]
        assert group.preview.shown_style == subtitle_style(sample_project.disc)


class TestTheLayout:
    """The group stands at the right of the encoding: the dialog is as high as it was before
    (nothing in it is higher than the output and the encoding together), so that it fits a
    screen of 768 lines, or of 720 once the system scales it.
    """

    def test_it_is_in_a_column_of_its_own(self, make_dialog: Callable[..., CompileDialog]) -> None:
        dialog = make_dialog()
        encoding = section_of(dialog, dialog.disc_combo)
        group = dialog.subtitle_look
        assert group.geometry().left() >= encoding.geometry().right()
        assert group.geometry().top() <= encoding.geometry().top() + 2  # next to the output
        checks_top = dialog.checks_list.mapTo(dialog, QPoint(0, 0)).y()
        assert checks_top > group.geometry().bottom()

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_it_is_no_higher_than_the_column_of_the_output_and_the_encoding(
        self, make_dialog: Callable[..., CompileDialog], language: None, name: str
    ) -> None:
        i18n.install(name)
        dialog = make_dialog()
        rows = dialog._settings_box.layout()
        assert rows is not None
        columns = rows.itemAt(0).layout()
        assert columns is not None and columns.count() == 2
        output_and_encoding, subtitles = columns.itemAt(0), columns.itemAt(1)
        assert subtitles.minimumSize().height() <= output_and_encoding.minimumSize().height()

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_the_dialog_is_no_higher_for_it(
        self, make_dialog: Callable[..., CompileDialog], language: None, name: str
    ) -> None:
        i18n.install(name)
        dialog = make_dialog()
        with_group = dialog.minimumSizeHint().height()
        dialog.subtitle_look.hide()
        assert dialog.minimumSizeHint().height() >= with_group  # it costs no height at all

    @pytest.mark.parametrize("name", LANGUAGES)
    @pytest.mark.usefixtures("roomy_screen")
    def test_the_dialog_keeps_its_minimum_width(
        self, make_dialog: Callable[..., CompileDialog], language: None, name: str
    ) -> None:
        i18n.install(name)
        dialog = make_dialog()
        assert dialog.minimumSizeHint().width() <= dialog.minimumWidth() == MIN_WIDTH
        group = dialog.subtitle_look
        # nothing of the group is cut off: the labels, the lists and the preview have their room
        for label in group.findChildren(QLabel):
            assert label.width() >= label.minimumSizeHint().width()
        assert group.preview.width() >= group.preview.sizeHint().width()

    def test_the_preview_is_not_cut_off_at_the_minimum_size(
        self, make_dialog: Callable[..., CompileDialog], qapp: QApplication
    ) -> None:
        dialog = make_dialog()
        dialog.resize(dialog.minimumSizeHint())
        qapp.processEvents()
        preview = dialog.subtitle_look.preview
        assert preview.width() >= preview.pixmap().width()
        assert preview.height() >= preview.pixmap().height()


class TestAChoice:
    @pytest.mark.parametrize(("setting", "attribute", "_"), LISTS, ids=LIST_IDS)
    def test_it_goes_into_the_project_once(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        setting: DiscSetting,
        attribute: str,
        _: str,
    ) -> None:
        asked: list[tuple[str, DiscChoice]] = []

        def ask(name: str, value: DiscChoice) -> None:
            asked.append((name, value))
            setattr(sample_project.disc, name, value)

        dialog = make_dialog(set_disc_field=ask)
        combo: QComboBox = getattr(dialog.subtitle_look, attribute)
        combo.setCurrentIndex(combo.findData(OTHER[setting.field].value))
        assert asked == [(setting.field, OTHER[setting.field])]
        assert type(asked[0][1]) is type(OTHER[setting.field])  # the enumeration, not its text
        assert getattr(sample_project.disc, setting.field) == OTHER[setting.field]

    def test_without_a_window_the_dialog_sets_the_project_itself(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        dialog = make_dialog()
        group = dialog.subtitle_look
        group.outline_combo.setCurrentIndex(group.outline_combo.findData("thick"))
        group.margin_combo.setCurrentIndex(group.margin_combo.findData("low"))
        assert sample_project.disc.subtitle_outline is SubtitleOutline.THICK
        assert sample_project.disc.subtitle_margin is SubtitleMargin.LOW

    def test_it_changes_none_of_the_checks(
        self, make_dialog: Callable[..., CompileDialog], reading: type[DialogReading]
    ) -> None:
        dialog = make_dialog()
        before = reading.lines(dialog)
        group = dialog.subtitle_look
        group.outline_combo.setCurrentIndex(group.outline_combo.findData("thick"))
        group.margin_combo.setCurrentIndex(group.margin_combo.findData("high"))
        assert reading.lines(dialog) == before

    def test_the_preview_follows_every_choice(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        dialog = make_dialog()
        group = dialog.subtitle_look
        seen = [group.preview.pixmap().toImage()]
        for setting, attribute, _ in LISTS:
            combo: QComboBox = getattr(group, attribute)
            combo.setCurrentIndex(combo.findData(OTHER[setting.field].value))
            assert group.preview.shown_style == subtitle_style(sample_project.disc)
            seen.append(group.preview.pixmap().toImage())
        assert all(a != b for a, b in itertools.pairwise(seen))  # each one shows

    def test_the_format_of_the_disc_redraws_the_preview(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        before = dialog.subtitle_look.preview.shown_style
        assert before is not None and before.frame_height == 1080
        dialog.format_combo.setCurrentIndex(dialog.format_combo.findData("720"))
        after = dialog.subtitle_look.preview.shown_style
        assert after is not None and (after.frame_width, after.frame_height) == (1280, 720)
        assert after.size_px == 36 != before.size_px  # the letters of a 720 picture

    def test_any_choice_of_the_dialog_shows_the_look_that_the_project_has(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        """The project may have changed under the dialog (an undo of the window): the next choice
        draws what it holds now, in the lists as in the preview.
        """
        dialog = make_dialog()
        sample_project.disc.subtitle_size = SubtitleSize.LARGE
        sample_project.disc.subtitle_color = SubtitleColor.YELLOW
        dialog.ac3_combo.setCurrentIndex(1)
        group = dialog.subtitle_look
        assert (group.size_combo.currentData(), group.color_combo.currentData()) == (
            "large",
            "yellow",
        )
        shown = group.preview.shown_style
        assert shown is not None and shown.size_px == 65 and shown.fill == "#FFE600"

    def test_a_machine_without_a_font_still_has_its_dialog(
        self, make_dialog: Callable[..., CompileDialog], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def refuse(blocks: Sequence[Block], style: SubtitleStyle) -> Picture | None:
            raise RasterError("Aucune police n'est disponible")

        monkeypatch.setattr(subtitle_preview, "render_screen", refuse)
        dialog = make_dialog()  # the preview is not worth a failed dialog
        assert "Aperçu indisponible" in dialog.subtitle_look.preview.text()
        group = dialog.subtitle_look
        group.outline_combo.setCurrentIndex(group.outline_combo.findData("thick"))
        assert dialog.compile_button.isEnabled() is dialog._assessment.ready(iso=False)

    def test_it_cannot_be_changed_once_the_compilation_has_started(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        writers: SimpleNamespace,
    ) -> None:
        dialog = make_dialog(writer=writers.empty_disc())
        assert dialog.subtitle_look.isEnabled()
        assert dialog.start()
        assert dialog.phase is Phase.RUNNING
        assert not dialog.subtitle_look.isEnabled()
        assert not any(combo.isEnabled() for combo in dialog.subtitle_look.findChildren(QComboBox))
        assert dialog.wait()
        assert not dialog.subtitle_look.isEnabled()  # a finished compilation is not set again
        assert sample_project.disc.subtitle_outline is SubtitleOutline.NORMAL


class TestInTheMainWindow:
    @pytest.fixture
    def window(self, qapp: QApplication, sample_project: Project, tmp_path: Path) -> MainWindow:
        win = MainWindow(
            ProjectDocument(sample_project, tmp_path / "demo.bdstyler"), restore_state=False
        )
        win.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        win.show()
        qapp.processEvents()
        return win

    @pytest.mark.parametrize(("setting", "attribute", "_"), LISTS, ids=LIST_IDS)
    def test_a_choice_is_one_step_that_can_be_undone(
        self, window: MainWindow, setting: DiscSetting, attribute: str, _: str
    ) -> None:
        disc, stack = window.document.project.disc, window.document.undo_stack
        before = getattr(disc, setting.field)
        dialog = window.compile_disc()
        combo: QComboBox = getattr(dialog.subtitle_look, attribute)
        combo.setCurrentIndex(combo.findData(OTHER[setting.field].value))
        assert getattr(disc, setting.field) == OTHER[setting.field]
        assert [stack.text(i) for i in range(stack.count())] == [setting.title]  # one step
        dialog.reject()
        window.act_undo.trigger()
        assert getattr(disc, setting.field) == before and not window.document.is_modified
        window.act_redo.trigger()
        assert getattr(disc, setting.field) == OTHER[setting.field]

    def test_the_dialog_that_is_opened_again_shows_the_look_of_the_project(
        self, window: MainWindow
    ) -> None:
        disc = window.document.project.disc
        dialog = window.compile_disc()
        dialog.subtitle_look.outline_combo.setCurrentIndex(2)
        dialog.reject()
        window.act_undo.trigger()
        disc.subtitle_margin = SubtitleMargin.LOW
        reopened = window.compile_disc()
        group = reopened.subtitle_look
        assert (group.outline_combo.currentData(), group.margin_combo.currentData()) == (
            "normal",
            "low",
        )
        assert group.preview.shown_style == subtitle_style(disc)
        reopened.reject()

    def test_the_format_of_the_disc_and_the_look_are_each_one_step(
        self, window: MainWindow
    ) -> None:
        stack = window.document.undo_stack
        dialog = window.compile_disc()
        dialog.format_combo.setCurrentIndex(dialog.format_combo.findData("720"))
        dialog.subtitle_look.margin_combo.setCurrentIndex(0)
        assert stack.count() == 2
        shown = dialog.subtitle_look.preview.shown_style
        assert shown is not None and shown.frame_height == 720 and shown.margin_bottom == 40
        assert window.document.project.disc.video_format is VideoFormat.HD_720
        dialog.reject()


class TestTheBoxBehindTheText:
    """The check box of the box behind the subtitles (EXPERIMENTAL): in the group, under the lists,
    labelled experimental, one undo step, drawn in the preview, and a warning in the checks.
    """

    @pytest.fixture
    def srt(self, tmp_path: Path) -> Path:
        path = tmp_path / "film.fr.srt"
        path.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
        return path

    def test_it_is_in_the_group_and_the_dialog_names_it(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        dialog = make_dialog()
        group = dialog.subtitle_look
        assert (
            isinstance(group.box_check, ToggleBox) and group.box_check.description is SUBTITLE_BOX
        )
        assert dialog.subtitle_box_check is group.box_check
        assert box_of(group.box_check) is group
        assert group.box_check.isEnabled() and not group.box_check.isChecked()  # off by default

    @pytest.mark.parametrize("name", LANGUAGES)
    def test_it_is_labelled_experimental_in_every_language_and_says_what_it_is(
        self, make_dialog: Callable[..., CompileDialog], language: None, name: str
    ) -> None:
        i18n.install(name)
        box = make_dialog().subtitle_look.box_check
        said = {
            "fr": "expérimental",
            "en": "experimental",
            "de": "experimentell",
            "es": "experimental",
            "it": "sperimentale",
            "pl": "eksperymentaln",
        }[name]
        assert box.text() == SUBTITLE_BOX.name and said in box.text()
        assert said in box.toolTip().lower()
        assert box.toolTip().startswith("<qt>")  # plain text that Qt wraps

    @pytest.mark.parametrize("value", [False, True])
    def test_it_starts_on_the_value_of_the_project(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project, value: bool
    ) -> None:
        sample_project.disc.subtitle_box = value
        group = make_dialog().subtitle_look
        assert group.box_check.isChecked() is value
        shown = group.preview.shown_style
        assert shown is not None and (shown.box > 0) is value

    def test_a_choice_goes_into_the_project_once_as_a_bool(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        asked: list[tuple[str, DiscChoice]] = []

        def ask(name: str, value: DiscChoice) -> None:
            asked.append((name, value))
            setattr(sample_project.disc, name, value)

        dialog = make_dialog(set_disc_field=ask)
        QTest.mouseClick(dialog.subtitle_box_check, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        assert asked == [("subtitle_box", True)] and type(asked[0][1]) is bool
        assert sample_project.disc.subtitle_box is True

    def test_without_a_window_the_dialog_sets_the_project_itself(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        dialog = make_dialog()
        QTest.mouseClick(dialog.subtitle_box_check, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        assert sample_project.disc.subtitle_box is True

    def test_the_preview_shows_the_box_and_the_text_moves_up(
        self, make_dialog: Callable[..., CompileDialog]
    ) -> None:
        group = make_dialog().subtitle_look
        before = group.preview.pixmap().toImage()
        assert group.preview.shown_style is not None and group.preview.shown_style.box == 0
        QTest.mouseClick(group.box_check, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        shown = group.preview.shown_style
        assert shown is not None and shown.box == 16 and shown.margin_bottom == 72 + 16
        assert group.preview.pixmap().toImage() != before
        QTest.mouseClick(group.box_check, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        assert group.preview.shown_style == subtitle_style(DiscSettings())  # and back
        assert group.preview.pixmap().toImage() == before

    def test_the_preview_follows_the_format_of_the_disc_with_the_box(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        sample_project.disc.subtitle_box = True
        dialog = make_dialog()
        dialog.format_combo.setCurrentIndex(dialog.format_combo.findData("720"))
        shown = dialog.subtitle_look.preview.shown_style
        assert shown is not None and shown.box == 11 and shown.margin_bottom == 48 + 11

    def test_the_box_adds_a_warning_to_the_checks_and_the_choice_takes_it_away(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        reading: type[DialogReading],
        srt: Path,
    ) -> None:
        """Unlike the other looks, it changes the checks: the plan warns about it."""
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        dialog = make_dialog()
        box = dialog.subtitle_look.box_check

        def warned() -> list[str]:
            return [line for line in reading.lines(dialog) if "Fond derrière" in line]

        assert warned() == []
        QTest.mouseClick(box, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        (line,) = warned()
        assert "expérimental" in line and "jamais essayé sur une platine" in line
        QTest.mouseClick(box, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        assert warned() == []

    def test_a_disc_with_nothing_to_draw_has_no_warning_for_it(
        self, make_dialog: Callable[..., CompileDialog], reading: type[DialogReading]
    ) -> None:
        dialog = make_dialog()
        QTest.mouseClick(dialog.subtitle_box_check, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        assert not [line for line in reading.lines(dialog) if "Fond derrière" in line]

    def test_any_choice_of_the_dialog_shows_the_box_that_the_project_has(
        self, make_dialog: Callable[..., CompileDialog], sample_project: Project
    ) -> None:
        """The project may have changed under the dialog (an undo of the window): the next choice
        draws what it holds now, the check box as the preview.
        """
        dialog = make_dialog()
        sample_project.disc.subtitle_box = True
        dialog.ac3_combo.setCurrentIndex(1)
        group = dialog.subtitle_look
        assert group.box_check.isChecked()
        shown = group.preview.shown_style
        assert shown is not None and shown.box > 0

    def test_the_other_looks_still_change_none_of_the_checks(
        self,
        make_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        reading: type[DialogReading],
        srt: Path,
    ) -> None:
        sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
        sample_project.disc.subtitle_box = True
        dialog = make_dialog()
        before = reading.lines(dialog)
        assert any("Fond derrière" in line for line in before)
        dialog.subtitle_look.outline_combo.setCurrentIndex(2)
        assert reading.lines(dialog) == before

    def test_it_cannot_be_changed_once_the_compilation_has_started(
        self, make_dialog: Callable[..., CompileDialog], writers: SimpleNamespace
    ) -> None:
        dialog = make_dialog(writer=writers.empty_disc())
        assert dialog.start()
        assert not dialog.subtitle_box_check.isEnabled()
        assert dialog.wait()

    def test_in_the_main_window_the_choice_is_one_step_that_can_be_undone(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path, language: None
    ) -> None:
        window = MainWindow(
            ProjectDocument(sample_project, tmp_path / "demo.bdstyler"), restore_state=False
        )
        window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        window.show()
        disc, stack = window.document.project.disc, window.document.undo_stack
        dialog = window.compile_disc()
        QTest.mouseClick(dialog.subtitle_box_check, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        assert disc.subtitle_box is True
        assert [stack.text(i) for i in range(stack.count())] == ["Fond des sous-titres"]
        dialog.reject()
        window.act_undo.trigger()
        assert disc.subtitle_box is False and not window.document.is_modified
        window.act_redo.trigger()
        assert disc.subtitle_box is True
        i18n.install("en")
        assert SUBTITLE_BOX.heading == "Subtitle background"
