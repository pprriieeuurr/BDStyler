"""A slideshow title in the desktop interface: the undoable operations, the chapters that follow
the photos, and what the "Title" panel and the chapter editor offer for it.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QLabel

from bdstyler.core.chapters import ChapterError
from bdstyler.core.slideshow import chapters_locked_text
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.title_panel import TitlePanel
from bdstyler.models import Project, Slide, SlideTransition, Title


@pytest.fixture
def doc(qapp: QApplication, sample_project: Project) -> ProjectDocument:
    return ProjectDocument(sample_project)


def photos(folder: Path, count: int = 3) -> list[Path]:
    paths = [folder / f"{number}.jpg" for number in range(count)]
    for path in paths:
        path.write_bytes(b"photo")
    return paths


def slideshow(doc: ProjectDocument, title_id: str) -> Title:
    title = doc.require_title(title_id)
    assert title.slideshow is not None
    return title


def test_adding_and_changing_a_slideshow(doc: ProjectDocument, tmp_path: Path) -> None:
    title_id = ops.add_slideshow(doc, photos(tmp_path), "Été")
    title = slideshow(doc, title_id)
    assert title.name == "Été" and [c.time_ms for c in title.chapters] == [0, 5000, 9000]

    assert title.slideshow is not None
    cut = replace(title.slideshow, transition=SlideTransition.CUT)
    ops.set_slideshow(doc, title_id, cut)
    assert [c.time_ms for c in slideshow(doc, title_id).chapters] == [0, 5000, 10_000]
    doc.undo_stack.undo()
    assert [c.time_ms for c in slideshow(doc, title_id).chapters] == [0, 5000, 9000]
    before = doc.undo_stack.count()
    ops.set_slideshow(doc, title_id, slideshow(doc, title_id).slideshow)  # nothing changes
    assert doc.undo_stack.count() == before


def test_a_video_made_into_a_slideshow(doc: ProjectDocument, tmp_path: Path) -> None:
    film = doc.project.titles[0]
    show = ops.Slideshow(slides=[Slide(path=path) for path in photos(tmp_path, 2)])
    ops.set_slideshow(doc, film.id, show)
    film = slideshow(doc, film.id)
    assert film.source_path is None and film.audio_tracks == []
    assert [c.time_ms for c in film.chapters] == [0, 5000]
    doc.undo_stack.undo()
    assert doc.project.titles[0].source_path == Path("films/demo.mkv")


def test_only_the_names_of_its_chapters_change_on_their_own(
    doc: ProjectDocument, tmp_path: Path
) -> None:
    title_id = ops.add_slideshow(doc, photos(tmp_path))
    ops.update_chapter(doc, title_id, 1, name="Le port")
    title = slideshow(doc, title_id)
    assert title.slideshow is not None
    assert title.slideshow.slides[1].name == "Le port" and title.chapters[1].name == "Le port"
    for change in (
        lambda: ops.update_chapter(doc, title_id, 1, time_ms=6000),
        lambda: ops.add_chapter(doc, title_id, 2000),
        lambda: ops.delete_chapters(doc, title_id, [1]),
        lambda: ops.auto_chapter_title(doc, title_id, 1.0),
        lambda: ops.import_chapter_file(doc, title_id, tmp_path / "chapters.txt"),
    ):
        with pytest.raises(ChapterError) as refused:
            change()
        assert str(refused.value) == chapters_locked_text()


def test_the_panel_and_its_chapter_editor(
    qapp: QApplication, doc: ProjectDocument, tmp_path: Path
) -> None:
    title_id = ops.add_slideshow(doc, photos(tmp_path))
    panel = TitlePanel()
    panel.set_context(doc, title_id)
    assert "3" in panel.source_label.text()
    assert "diaporama" in panel.audio_tracks.message.text()
    assert not panel.encoding_combo.isEnabled() and not panel.deinterlace_combo.isEnabled()
    chapters = panel.chapters
    assert chapters.table.rowCount() == 3
    for widget in (chapters.time_input, chapters.add_button, chapters.detect_button):
        assert not widget.isEnabled()
    for widget in (chapters.auto_button, chapters.detect_button):
        assert not widget.isEnabled() and widget.toolTip() == chapters_locked_text()
    assert chapters.table.isEnabled()  # the names can change
    chapters.table.selectRow(1)
    assert not chapters.remove_button.isEnabled()
    labels = [label.text() for label in chapters.findChildren(QLabel)]
    assert any(chapters_locked_text() in text for text in labels)
