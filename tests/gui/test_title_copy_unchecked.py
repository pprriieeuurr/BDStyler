"""The "Force the copy" check box of the "Title" panel (issue #30): when it can be ticked, what a
click does to the title, its undo, and the project file that keeps it.

The plan and the writer behind it are tested where they are (``tests/bdmv``,
``tests/integration/test_video_copy_forced.py``).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler.core.project_io import load_project, save_project
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import EncodingMode, Title

MakePanel = Callable[..., TitlePanel]
ChooseEncoding = Callable[[TitlePanel, EncodingMode], None]


@pytest.fixture
def film(doc: ProjectDocument) -> Title:
    return doc.project.titles[0]


class TestWhenItCanBeTicked:
    @pytest.mark.parametrize(
        ("mode", "enabled"),
        [
            (EncodingMode.AUTO, False),
            (EncodingMode.TRANSCODE, False),
            (EncodingMode.REMUX, True),
        ],
    )
    def test_only_a_title_that_is_copied_can_be_forced(
        self, make_panel: MakePanel, film: Title, mode: EncodingMode, enabled: bool
    ) -> None:
        film.encoding = mode
        assert make_panel().unchecked_check.isEnabled() is enabled

    def test_it_is_off_for_a_new_title(self, make_panel: MakePanel, film: Title) -> None:
        assert not film.copy_unchecked
        assert not make_panel().unchecked_check.isChecked()

    def test_it_can_be_ticked_as_soon_as_the_copy_is_chosen(
        self, make_panel: MakePanel, film: Title, choose_encoding: ChooseEncoding
    ) -> None:
        """What the user does: opens the list "Video", picks the copy, then ticks the box, in the
        panel that was showing the title all along (nothing reloads it between the two clicks).
        """
        panel = make_panel()
        assert not panel.unchecked_check.isEnabled()
        choose_encoding(panel, EncodingMode.REMUX)
        assert film.encoding is EncodingMode.REMUX
        assert panel.unchecked_check.isEnabled()
        panel.unchecked_check.click()
        assert film.copy_unchecked

    def test_it_is_greyed_again_when_the_copy_is_given_up(
        self, make_panel: MakePanel, film: Title, choose_encoding: ChooseEncoding
    ) -> None:
        film.encoding = EncodingMode.REMUX
        panel = make_panel()
        assert panel.unchecked_check.isEnabled()
        choose_encoding(panel, EncodingMode.TRANSCODE)
        assert not panel.unchecked_check.isEnabled()
        choose_encoding(panel, EncodingMode.REMUX)
        assert panel.unchecked_check.isEnabled()


class TestWhatAClickDoes:
    def test_it_forces_the_copy_of_the_title_and_one_undo_gives_it_back(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        film.encoding = EncodingMode.REMUX
        panel = make_panel()
        panel.unchecked_check.click()
        assert film.copy_unchecked and panel.unchecked_check.isChecked()
        doc.undo_stack.undo()
        assert not film.copy_unchecked and not panel.unchecked_check.isChecked()
        doc.undo_stack.redo()
        assert film.copy_unchecked and panel.unchecked_check.isChecked()
        panel.unchecked_check.click()
        assert not film.copy_unchecked

    def test_each_title_shows_its_own_choice(
        self, make_panel: MakePanel, doc: ProjectDocument, film: Title
    ) -> None:
        other = doc.project.titles[1]
        film.encoding = other.encoding = EncodingMode.REMUX
        film.copy_unchecked = True
        panel = make_panel()
        assert panel.unchecked_check.isChecked()
        panel.set_context(doc, other.id)
        assert not panel.unchecked_check.isChecked()


class TestInTheProjectFile:
    def test_the_choice_is_kept_by_the_file(
        self, film: Title, doc: ProjectDocument, tmp_path: Path
    ) -> None:
        film.encoding = EncodingMode.REMUX
        film.copy_unchecked = True
        path = tmp_path / "forced.bdstyler"
        save_project(doc.project, path)
        reloaded = load_project(path)
        assert reloaded.titles[0].encoding is EncodingMode.REMUX
        assert reloaded.titles[0].copy_unchecked is True
        assert reloaded.titles[1].copy_unchecked is False
