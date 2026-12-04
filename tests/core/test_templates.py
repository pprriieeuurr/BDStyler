"""Templates of a new project: varied, valid, wired to their video slots, and burnable once
their videos are chosen.
"""

from __future__ import annotations

import itertools
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import compile_project
from bdstyler.core.media_import import Analysis
from bdstyler.core.slots import chapters_needed, empty_slots, video_fields
from bdstyler.core.templates import BLANK, build_template, get_template, templates
from bdstyler.models import (
    FPS_23_976,
    ActionKind,
    AudioStreamInfo,
    MediaInfo,
    Project,
    ShapeElement,
    TextElement,
    VideoStreamInfo,
    validate_project,
)

KEYS = [template.key for template in templates()]
FILLED = [key for key in KEYS if key != BLANK]


def video(path: Path, duration_ms: int = 1_800_000) -> MediaInfo:
    """A video already in Blu-ray format, without chapters of its own."""
    return MediaInfo(
        path=path,
        container="matroska,webm",
        duration_ms=duration_ms,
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
        audio=[AudioStreamInfo(index=1, codec="ac3", channels=2, bit_rate=192_000, language="fre")],
    )


def fill(project: Project) -> Project:
    """Each slot gets a video, as "Add videos" does."""
    for number, title in enumerate(empty_slots(project), 1):
        path = Path(f"video{number}.mkv")
        for field, value in video_fields(project, title, Analysis(path, video(path))).items():
            setattr(title, field, value)
    return project


def title_targets(project: Project) -> set[str]:
    """Titles that the disc can reach: buttons, end of the titles, startup."""
    actions = [project.first_play, *(title.end_action for title in project.titles)]
    actions += [action for menu in project.menus for b in menu.buttons() for action in b.actions]
    return {
        action.title_id
        for action in actions
        if action.kind in (ActionKind.JUMP_TITLE, ActionKind.PLAY_CHAPTER) and action.title_id
    }


class TestCatalog:
    def test_the_empty_project_comes_first_then_six_varied_templates(self) -> None:
        assert KEYS == [
            BLANK,
            "movie",
            "movie-bonuses",
            "series",
            "memories",
            "direct-play",
            "concert",
        ]
        names = [template.name for template in templates()]
        assert len(set(names)) == len(names)
        assert all(template.description for template in templates())

    def test_the_looks_differ(self) -> None:
        backgrounds = {build_template(key).menus[0].background.color for key in FILLED}
        assert len(backgrounds) == len(FILLED)

    def test_a_template_is_found_by_its_key(self) -> None:
        assert get_template("series").name == "Série"
        with pytest.raises(KeyError):
            build_template("nope")

    def test_each_build_is_a_new_project(self) -> None:
        first, second = build_template("series"), build_template("series")
        assert first.titles[0].id != second.titles[0].id
        first.titles[0].name = "Changé"
        assert second.titles[0].name == "Épisode 1"

    def test_the_empty_project_is_the_usual_one(self) -> None:
        project = build_template(BLANK)
        assert project.titles == [] and len(project.menus) == 1
        assert project.menus[0].elements == []


@pytest.mark.parametrize("key", FILLED)
class TestEachTemplate:
    def test_valid_as_it_is_only_the_videos_are_missing(self, key: str) -> None:
        project = build_template(key)
        codes = {issue.code for issue in validate_project(project)}
        assert codes == {"title.no_source"}  # no other error or warning: bounds, navigation…

    def test_every_title_is_a_slot_that_the_disc_reaches(self, key: str) -> None:
        project = build_template(key)
        assert project.titles and empty_slots(project) == project.titles
        assert title_targets(project) == {title.id for title in project.titles}

    def test_every_menu_has_a_default_button_and_texts_named_after_their_content(
        self, key: str
    ) -> None:
        for menu in build_template(key).menus:
            assert menu.default_button() is menu.buttons()[0]
            texts = [element for element in menu.elements if isinstance(element, TextElement)]
            assert all(text.name == text.text for text in texts)
            decor = [element for element in menu.elements if isinstance(element, ShapeElement)]
            assert all(shape.locked for shape in decor)  # does not move with the buttons

    def test_burnable_once_the_videos_are_chosen(self, key: str) -> None:
        project = fill(build_template(key))
        assert validate_project(project) == []
        plan = compile_project(project)
        assert len(plan.titles) == len(project.titles)
        assert len(plan.menus) == len(project.menus)

    def test_chapter_buttons_get_their_chapters(self, key: str) -> None:
        project = fill(build_template(key))
        for title in project.titles:
            assert len(title.chapters) >= chapters_needed(project, title.id)


def test_direct_play_starts_the_movie() -> None:
    project = build_template("direct-play")
    assert project.first_play.kind is ActionKind.JUMP_TITLE
    assert project.first_play.title_id == project.titles[0].id


def test_the_episodes_follow_one_another_then_the_menu() -> None:
    project = build_template("series")
    episodes = project.titles
    for episode, following in itertools.pairwise(episodes):
        assert episode.end_action.kind is ActionKind.JUMP_TITLE
        assert episode.end_action.title_id == following.id
    assert episodes[-1].end_action.kind is ActionKind.JUMP_MENU


def test_after_a_bonus_comes_the_menu_of_the_bonuses() -> None:
    project = build_template("movie-bonuses")
    bonuses = project.menus[2]
    assert [title.end_action.menu_id for title in project.titles[1:]] == [bonuses.id] * 3
    assert project.titles[0].end_action.kind is ActionKind.JUMP_MENU
