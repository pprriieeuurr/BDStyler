"""Structural validation of a project."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    MediaInfo,
    MenuResolution,
    Project,
    Rect,
    Severity,
    TextElement,
    Title,
    validate_project,
)


def codes(project: Project, severity: Severity | None = None) -> list[str]:
    return [i.code for i in validate_project(project) if severity is None or i.severity is severity]


def test_sample_project_has_no_errors(sample_project: Project) -> None:
    assert codes(sample_project, Severity.ERROR) == []


def test_empty_project_only_warns() -> None:
    project = Project.new()
    assert codes(project, Severity.ERROR) == []
    assert set(codes(project)) == {"project.no_title", "menu.no_buttons"}


def _button(project: Project) -> Button:
    button = project.menus[0].get_button("btn-play")
    assert button is not None
    return button


def mutate_outside(project: Project) -> None:
    project.menus[0].elements.append(TextElement(rect=Rect(1800, 1000, 400, 200)))


def mutate_default_missing(project: Project) -> None:
    project.menus[0].default_button_id = "fantome"


def mutate_nav_missing(project: Project) -> None:
    _button(project).navigation.right = "fantome"


def mutate_nav_to_other_menu(project: Project) -> None:
    _button(project).navigation.right = "btn-ch1"  # exists, but in another menu


def mutate_title_missing(project: Project) -> None:
    _button(project).actions = [Action(kind=ActionKind.JUMP_TITLE, title_id="fantome")]


def mutate_menu_missing(project: Project) -> None:
    _button(project).actions = [Action(kind=ActionKind.JUMP_MENU, menu_id="fantome")]


def mutate_chapter_range(project: Project) -> None:
    _button(project).actions = [
        Action(kind=ActionKind.PLAY_CHAPTER, title_id=project.titles[0].id, chapter_number=9)
    ]


def mutate_audio_without_number(project: Project) -> None:
    _button(project).actions = [Action(kind=ActionKind.SET_AUDIO)]


def mutate_thumbnail(project: Project) -> None:
    _button(project).thumbnail_title_id = "fantome"


def mutate_duplicate_id(project: Project) -> None:
    project.menus[0].elements.append(TextElement(id="btn-play"))


def mutate_top_menu(project: Project) -> None:
    project.top_menu_id = "fantome"


def mutate_chapter_duplicate(project: Project) -> None:
    project.titles[0].chapters.append(Chapter(time_ms=0, name="doublon"))


def mutate_menu_720(project: Project) -> None:
    project.menus[1].resolution = MenuResolution.HD_720


def mutate_chapter_beyond(project: Project) -> None:
    title = project.titles[0]
    title.media = MediaInfo(
        path=Path("x.mkv"), duration_ms=300_000
    )  # the "Milieu" chapter is at 600 s


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (mutate_outside, "element.outside"),
        (mutate_default_missing, "menu.default_button_missing"),
        (mutate_nav_missing, "button.nav_target_missing"),
        (mutate_nav_to_other_menu, "button.nav_target_missing"),
        (mutate_title_missing, "action.target_missing"),
        (mutate_menu_missing, "action.target_missing"),
        (mutate_chapter_range, "action.chapter_range"),
        (mutate_audio_without_number, "action.stream_invalid"),
        (mutate_thumbnail, "button.thumbnail_title_missing"),
        (mutate_duplicate_id, "menu.duplicate_id"),
        (mutate_top_menu, "project.top_menu_missing"),
        (mutate_chapter_duplicate, "title.chapters_duplicate"),
        (mutate_chapter_beyond, "title.chapter_beyond_duration"),
        (mutate_menu_720, "menu.resolution_unsupported"),
    ],
)
def test_detects_errors(
    sample_project: Project, mutate: Callable[[Project], None], code: str
) -> None:
    mutate(sample_project)
    assert code in codes(sample_project, Severity.ERROR)


def test_warns_about_unreachable_button(sample_project: Project) -> None:
    extras = sample_project.menus[0].get_button("btn-extras")
    assert extras is not None
    extras.navigation.up = None
    scenes = sample_project.menus[0].get_button("btn-scenes")
    assert scenes is not None
    scenes.navigation.down = None  # no path to "Bonus" anymore
    assert "button.unreachable" in codes(sample_project, Severity.WARNING)


def test_warns_about_missing_source_and_unsorted_chapters(sample_project: Project) -> None:
    sample_project.titles[1].source_path = None
    sample_project.titles[0].chapters.reverse()
    found = codes(sample_project, Severity.WARNING)
    assert "title.no_source" in found
    assert "title.chapters_unsorted" in found


def test_a_title_without_its_video_yet_takes_any_chapter_button(
    sample_project: Project,
) -> None:
    """A slot of a template gets its chapters with its video: only its video is missing."""
    mutate_chapter_range(sample_project)
    sample_project.titles[0].source_path = None
    issues = validate_project(sample_project)
    assert "action.chapter_range" not in {issue.code for issue in issues}
    missing = [issue for issue in issues if issue.code == "title.no_source"]
    assert [issue.message for issue in missing] == [
        "« Film » n'a pas encore de vidéo : choisissez-en une ou retirez ce titre."
    ]


def test_a_720p_menu_says_how_to_burn_it(sample_project: Project) -> None:
    mutate_menu_720(sample_project)
    menu = sample_project.menus[1]
    found = [i for i in validate_project(sample_project) if i.code == "menu.resolution_unsupported"]
    assert [(i.message, i.menu_id) for i in found] == [
        (
            f"Le menu « {menu.name} » est en 1280 × 720 : seuls les menus 1920 × 1080 peuvent "
            "être gravés. Choisissez 1920 × 1080 dans ses propriétés, puis replacez ses éléments.",
            menu.id,
        )
    ]


def test_new_title_is_valid_without_chapters() -> None:
    project = Project.new()
    project.add_title(Title(name="X", source_path=Path("x.mkv")))
    assert codes(project, Severity.ERROR) == []
