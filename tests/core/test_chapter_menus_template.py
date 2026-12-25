"""A template made from a project that has generated chapter menus (issue 16, since 2.2.0): the
pages stay, the titles become slots, and the pages are brought right when a video is put in a slot.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bdstyler.core.chapter_menu_update import apply_update, plan_update
from bdstyler.core.chapter_menus import ChapterMenuError
from bdstyler.core.media_import import Analysis
from bdstyler.core.slots import is_slot, video_fields
from bdstyler.core.user_templates import template_project
from bdstyler.i18n import tr
from bdstyler.models import (
    MediaInfo,
    Project,
    SourceChapter,
    Title,
    VideoStreamInfo,
    pages_of,
    validate_project,
)

from .chapter_menus_support import (
    chapter_buttons,
    film,
    narrow,
    pages_for,
    project_of,
    regenerated,
    shape,
)


def codes(project: Project) -> list[str]:
    return [issue.code for issue in validate_project(project)]


def video_of(path: str, chapters: int, *, minutes: int = 10) -> Analysis:
    """The analysis of a video of ``minutes`` minutes with ``chapters`` chapters of its own."""
    duration = minutes * 60_000
    info = MediaInfo(
        path=Path(path),
        duration_ms=duration,
        video=VideoStreamInfo(width=1920, height=1080),
        chapters=[
            SourceChapter(time_ms=round(n * duration / chapters), title=f"Partie {n + 1}")
            for n in range(chapters)
        ],
    )
    return Analysis(Path(path), info)


@pytest.fixture
def made() -> tuple[Project, Title]:
    title = film(7, step_ms=60_000)
    project = project_of(title)
    pages_for(project, title, measure=narrow)
    return project, title


class TestTheTemplateOfAProjectWithPages:
    def test_the_pages_and_their_mark_are_kept_and_the_title_is_an_empty_slot(
        self, made: tuple[Project, Title]
    ) -> None:
        project, title = made
        kept = template_project(project)
        [slot] = kept.titles
        assert slot.id == title.id and is_slot(slot) and slot.chapters == []
        before, after = pages_of(project, title.id), pages_of(kept, title.id)
        assert [m.id for m in after] == [m.id for m in before]
        assert [m.chapter_pages for m in after] == [m.chapter_pages for m in before]
        assert [[b.label for b in m.buttons()] for m in after] == [
            [b.label for b in m.buttons()] for m in before
        ]

    def test_the_check_says_nothing_of_pages_whose_title_waits_for_its_video(
        self, made: tuple[Project, Title]
    ) -> None:
        kept = template_project(made[0])
        assert "menu.chapters_stale" not in codes(kept)

    def test_there_is_nothing_to_update_before_the_video_is_there(
        self, made: tuple[Project, Title]
    ) -> None:
        kept = template_project(made[0])
        with pytest.raises(ChapterMenuError, match="pas encore de vidéo"):
            plan_update(kept, made[1].id)

    def test_a_video_whose_chapters_are_fewer_than_the_pages_has_its_menu_updated(
        self, made: tuple[Project, Title]
    ) -> None:
        kept = template_project(made[0])
        slot = kept.titles[0]
        for name, value in video_fields(kept, slot, video_of("quatre.mkv", 4)).items():
            setattr(slot, name, value)
        assert [c.name for c in slot.chapters] == [f"Partie {n}" for n in range(1, 5)]
        before = codes(kept)
        assert "menu.chapters_stale" in before and "action.chapter_range" in before
        plan = plan_update(kept, slot.id, measure=narrow)
        assert plan.remove_pages == (pages_of(kept, slot.id)[1].id,)
        apply_update(kept, plan)
        assert "menu.chapters_stale" not in codes(kept) and "action.chapter_range" not in codes(
            kept
        )
        assert [len(chapter_buttons(page)) for page in pages_of(kept, slot.id)] == [4]
        assert shape(kept, slot.id) == regenerated(kept, slot.id)
        assert [b.label for b in chapter_buttons(pages_of(kept, slot.id)[0])] == [
            f"Partie {n}" for n in range(1, 5)
        ]
        assert plan_update(kept, slot.id, measure=narrow).is_empty

    def test_a_video_that_has_more_chapters_gets_more_pages(
        self, made: tuple[Project, Title]
    ) -> None:
        kept = template_project(made[0])
        slot = kept.titles[0]
        for name, value in video_fields(kept, slot, video_of("dix.mkv", 14)).items():
            setattr(slot, name, value)
        assert "menu.chapters_stale" in codes(kept)
        apply_update(kept, plan_update(kept, slot.id, measure=narrow))
        assert [len(chapter_buttons(page)) for page in pages_of(kept, slot.id)] == [6, 6, 2]
        assert "menu.chapters_stale" not in codes(kept)
        assert shape(kept, slot.id) == regenerated(kept, slot.id)

    def test_a_video_without_chapters_gets_the_chapters_that_the_pages_ask_for(
        self, made: tuple[Project, Title]
    ) -> None:
        """The slot is filled with as many even chapters as its buttons go to: the pages that came
        with the template are right as they are, except for the label that the filling wrote.
        """
        kept = template_project(made[0])
        slot = kept.titles[0]
        for name, value in video_fields(kept, slot, video_of("nu.mkv", 0)).items():
            setattr(slot, name, value)
        assert len(slot.chapters) == 7
        assert slot.chapters[1].name == tr("Chapitre {number}").format(number=2)
        assert "menu.chapters_stale" not in codes(kept)
        assert plan_update(kept, slot.id, measure=narrow).is_empty
