"""The font of the subtitles in the "Compile disc" dialog (release 1.5): the list of the families of
the machine, a family that the project names and the machine lacks (kept, announced in the checks,
never a reason to refuse the compilation), and the choice of another, which is one undo step.

The machine is a fake list of families given to the dialog (``installed_fonts``), never the fonts of
the computer that runs the tests, except in the one test that reads the list of the window as it
comes (it takes whatever the first family is).
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest
from PySide6.QtWidgets import QApplication, QLabel

from bdstyler import i18n
from bdstyler.core.project_io import load_project, save_project
from bdstyler.core.subtitle_look import font_note
from bdstyler.gui import compile_dialog
from bdstyler.gui.compile_dialog import CompileDialog, DiscChoice
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.main_window import MainWindow
from bdstyler.i18n import tr
from bdstyler.models import Project, SubtitleTrack

if TYPE_CHECKING:
    from conftest import DialogReading

# The sample project cites videos: they must exist to be assessed.
pytestmark = pytest.mark.usefixtures("sample_media")

MACHINE = ["Liberation Sans", "Arial", "DejaVu Sans"]
#: A family that is not on the machine of the tests.
MISSING = "Garamond Premier Pro"


class Machine:
    """The fonts of a machine, asked for by the dialog: remembers how often."""

    def __init__(self, families: Collection[str] = tuple(MACHINE)) -> None:
        self.families = list(families)
        self.asked = 0

    def __call__(self) -> list[str]:
        self.asked += 1
        return self.families


@pytest.fixture
def srt(tmp_path: Path) -> Path:
    path = tmp_path / "film.fr.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n", encoding="utf-8")
    return path


@pytest.fixture
def drawn(sample_project: Project, srt: Path) -> Project:
    """The sample project, with a subtitle track drawn from a text."""
    sample_project.titles[0].subtitle_tracks = [SubtitleTrack(path=srt, language="fre")]
    return sample_project


@pytest.fixture
def open_dialog(
    qapp: QApplication, tmp_path: Path, writers: SimpleNamespace
) -> Callable[..., CompileDialog]:
    """``open_dialog(project, machine, set_disc_field=None)``: the dialog, shown, on a machine."""

    def make(
        project: Project,
        machine: Callable[[], list[str]] | None = None,
        set_disc_field: Callable[[str, DiscChoice], None] | None = None,
    ) -> CompileDialog:
        dialog = CompileDialog(
            project,
            base_dir=tmp_path,
            writer=writers.refusing(),
            iso_backend=None,
            set_disc_field=set_disc_field,
            installed_fonts=machine or Machine(),
        )
        dialog.show()
        return dialog

    return make


def listed(dialog: CompileDialog) -> list[tuple[str, Any]]:
    combo = dialog.subtitle_font_combo
    return [(combo.itemText(i), combo.itemData(i)) for i in range(combo.count())]


def about_the_font(reading: type[DialogReading], dialog: CompileDialog) -> list[str]:
    return [line for line in reading.lines(dialog) if MISSING in line]


class TestTheList:
    def test_the_dialog_lists_the_families_of_the_machine_it_is_given(
        self, open_dialog: Callable[..., CompileDialog], drawn: Project
    ) -> None:
        dialog = open_dialog(drawn)
        assert [data for _, data in listed(dialog)] == [
            "",
            "Arial",
            "DejaVu Sans",
            "Liberation Sans",
        ]
        assert dialog.subtitle_font_combo is dialog.subtitle_look.font_choice.combo

    def test_it_starts_on_the_font_of_the_project(
        self, open_dialog: Callable[..., CompileDialog], drawn: Project
    ) -> None:
        assert open_dialog(drawn).subtitle_font_combo.currentData() == ""
        drawn.disc.subtitle_font = "DejaVu Sans"
        assert open_dialog(drawn).subtitle_font_combo.currentData() == "DejaVu Sans"

    def test_the_machine_is_asked_once_whatever_is_chosen(
        self, open_dialog: Callable[..., CompileDialog], drawn: Project
    ) -> None:
        drawn.disc.subtitle_font = MISSING
        machine = Machine()
        dialog = open_dialog(drawn, machine)
        dialog.ac3_combo.setCurrentIndex(1)  # everything is checked again
        dialog.subtitle_font_combo.setCurrentIndex(dialog.subtitle_font_combo.findData("Arial"))
        dialog.subtitle_size_combo.setCurrentIndex(0)
        assert machine.asked == 1

    def test_the_font_row_has_its_label_and_the_preview_shows_the_font(
        self, open_dialog: Callable[..., CompileDialog], drawn: Project
    ) -> None:
        drawn.disc.subtitle_font = "Arial"
        group = open_dialog(drawn).subtitle_look
        shown = group.preview.shown_style
        assert shown is not None and shown.font_family == "Arial"
        assert tr("Police :") in [label.text() for label in group.findChildren(QLabel)]


class TestAFontThatTheMachineLacks:
    def test_the_project_value_is_kept_in_the_list_and_chosen(
        self, open_dialog: Callable[..., CompileDialog], drawn: Project
    ) -> None:
        drawn.disc.subtitle_font = MISSING
        dialog = open_dialog(drawn)
        assert listed(dialog)[0] == (tr("{font} (absente)").format(font=MISSING), MISSING)
        assert dialog.subtitle_font_combo.currentData() == MISSING

    def test_it_is_announced_in_the_checks_and_does_not_block_the_compilation(
        self,
        open_dialog: Callable[..., CompileDialog],
        drawn: Project,
        reading: type[DialogReading],
    ) -> None:
        drawn.disc.subtitle_font = MISSING
        dialog = open_dialog(drawn)
        note = font_note(MISSING, True, Machine())
        assert note is not None
        assert f"⚠  {note}" in reading.lines(dialog)
        assert dialog.compile_button.isEnabled()  # a warning, not a refusal

    def test_nothing_is_announced_for_a_font_that_the_machine_has(
        self,
        open_dialog: Callable[..., CompileDialog],
        drawn: Project,
        reading: type[DialogReading],
    ) -> None:
        drawn.disc.subtitle_font = "Arial"
        assert not [line for line in reading.lines(open_dialog(drawn)) if "Arial" in line]

    def test_nothing_is_announced_when_no_subtitle_is_drawn_from_a_text(
        self,
        open_dialog: Callable[..., CompileDialog],
        sample_project: Project,
        reading: type[DialogReading],
    ) -> None:
        sample_project.disc.subtitle_font = MISSING
        assert about_the_font(reading, open_dialog(sample_project)) == []

    def test_choosing_another_font_takes_the_warning_away_and_choosing_none_too(
        self,
        open_dialog: Callable[..., CompileDialog],
        drawn: Project,
        reading: type[DialogReading],
    ) -> None:
        drawn.disc.subtitle_font = MISSING
        dialog = open_dialog(drawn)
        assert about_the_font(reading, dialog) != []
        dialog.subtitle_font_combo.setCurrentIndex(dialog.subtitle_font_combo.findData("Arial"))
        assert drawn.disc.subtitle_font == "Arial"
        assert about_the_font(reading, dialog) == []
        assert MISSING not in [data for _, data in listed(dialog)]  # the family is gone from it
        drawn.disc.subtitle_font = MISSING  # the project may change under the dialog (an undo)
        dialog.ac3_combo.setCurrentIndex(1)
        assert about_the_font(reading, dialog) != []
        dialog.subtitle_font_combo.setCurrentIndex(dialog.subtitle_font_combo.findData(""))
        assert drawn.disc.subtitle_font == "" and about_the_font(reading, dialog) == []

    def test_the_warning_is_in_the_language_of_the_interface(
        self,
        open_dialog: Callable[..., CompileDialog],
        drawn: Project,
        reading: type[DialogReading],
        language: None,
    ) -> None:
        drawn.disc.subtitle_font = MISSING
        i18n.install("en")
        dialog = open_dialog(drawn)
        (line,) = about_the_font(reading, dialog)
        assert "is not installed on this device" in line

    def test_the_project_keeps_its_font_whatever_else_is_chosen_and_saved(
        self, open_dialog: Callable[..., CompileDialog], drawn: Project, tmp_path: Path
    ) -> None:
        """A project moved to a computer that lacks the font keeps it, and says so."""
        drawn.disc.subtitle_font = MISSING
        dialog = open_dialog(drawn)
        dialog.subtitle_size_combo.setCurrentIndex(0)
        dialog.ac3_combo.setCurrentIndex(1)
        assert drawn.disc.subtitle_font == MISSING
        path = tmp_path / "moved.bdstyler"
        save_project(drawn, path)
        assert load_project(path).disc.subtitle_font == MISSING


class TestWhatIsChosen:
    def test_a_family_goes_into_the_project_once_as_a_text(
        self, open_dialog: Callable[..., CompileDialog], drawn: Project
    ) -> None:
        asked: list[tuple[str, DiscChoice]] = []

        def ask(name: str, value: DiscChoice) -> None:
            asked.append((name, value))
            setattr(drawn.disc, name, value)

        dialog = open_dialog(drawn, set_disc_field=ask)
        dialog.subtitle_font_combo.setCurrentIndex(dialog.subtitle_font_combo.findData("Arial"))
        assert asked == [("subtitle_font", "Arial")] and type(asked[0][1]) is str

    def test_the_default_font_is_the_empty_text(
        self, open_dialog: Callable[..., CompileDialog], drawn: Project
    ) -> None:
        drawn.disc.subtitle_font = "Arial"
        dialog = open_dialog(drawn)
        dialog.subtitle_font_combo.setCurrentIndex(0)
        assert drawn.disc.subtitle_font == ""

    def test_the_preview_follows_the_font(
        self, open_dialog: Callable[..., CompileDialog], drawn: Project
    ) -> None:
        dialog = open_dialog(drawn)
        preview = dialog.subtitle_look.preview
        assert preview.shown_style is not None and preview.shown_style.font_family == ""
        dialog.subtitle_font_combo.setCurrentIndex(dialog.subtitle_font_combo.findData("Arial"))
        assert preview.shown_style is not None and preview.shown_style.font_family == "Arial"

    def test_the_font_cannot_be_changed_once_the_compilation_has_started(
        self, qapp: QApplication, drawn: Project, tmp_path: Path, writers: SimpleNamespace
    ) -> None:
        dialog = CompileDialog(
            drawn,
            base_dir=tmp_path,
            writer=writers.empty_disc(),
            iso_backend=None,
            installed_fonts=Machine(),
        )
        dialog.show()
        assert dialog.start()
        assert not dialog.subtitle_font_combo.isEnabled()
        assert dialog.wait()


class TestTheCompilationKnowsTheMachineToo:
    def test_the_dialog_gives_the_fonts_of_the_machine_to_the_preparation(
        self,
        open_dialog: Callable[..., CompileDialog],
        drawn: Project,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        drawn.disc.subtitle_font = MISSING
        seen: dict[str, Any] = {}

        def prepare(*args: Any, **kwargs: Any) -> Any:
            seen.update(kwargs)
            raise compile_dialog.PipelineError(["stop"])

        monkeypatch.setattr(compile_dialog, "prepare", prepare)
        dialog = open_dialog(drawn)
        assert not dialog.start()
        assert list(seen["fonts"]()) == MACHINE


class TestInTheMainWindow:
    def test_a_choice_is_one_step_that_can_be_undone(
        self, qapp: QApplication, sample_project: Project, tmp_path: Path, language: None
    ) -> None:
        window = MainWindow(
            ProjectDocument(sample_project, tmp_path / "demo.bdstyler"), restore_state=False
        )
        window.report_error = lambda title, text: pytest.fail(f"{title}: {text}")
        window.show()
        disc, stack = window.document.project.disc, window.document.undo_stack
        dialog = window.compile_disc()
        combo = dialog.subtitle_font_combo
        assert (
            combo.count() > 1
        )  # the usual font and the families of this machine, whatever they are
        family = combo.itemData(1)
        combo.setCurrentIndex(1)
        assert disc.subtitle_font == family
        assert [stack.text(i) for i in range(stack.count())] == ["Police des sous-titres"]
        dialog.reject()
        window.act_undo.trigger()
        assert disc.subtitle_font == "" and not window.document.is_modified
        window.act_redo.trigger()
        assert disc.subtitle_font == family
