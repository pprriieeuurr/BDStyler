"""Structural validation of a project."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    Action,
    ActionKind,
    Button,
    Chapter,
    FrameRate,
    MediaInfo,
    MenuResolution,
    Project,
    Rect,
    Severity,
    TextElement,
    Title,
    VideoFormat,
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


def mutate_chapters_too_close(project: Project) -> None:
    project.titles[0].chapters.append(Chapter(time_ms=600_020, name="une image après Milieu"))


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
        (mutate_chapters_too_close, "title.chapters_too_close"),
        (mutate_chapter_beyond, "title.chapter_beyond_duration"),
        (mutate_menu_720, "menu.resolution_mismatch"),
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


def test_a_menu_of_the_other_size_says_what_to_do(sample_project: Project) -> None:
    mutate_menu_720(sample_project)
    menu = sample_project.menus[1]
    found = [i for i in validate_project(sample_project) if i.code == "menu.resolution_mismatch"]
    assert [(i.severity, i.message, i.menu_id) for i in found] == [
        (
            Severity.ERROR,
            f"Le menu « {menu.name} » est en 1280 × 720, le disque en 1920 × 1080 : "
            "convertissez-le au format du disque (ses éléments sont déplacés et redimensionnés).",
            menu.id,
        )
    ]
    assert "element.outside" not in codes(sample_project)  # judged against its own bounds


def mismatches(project: Project) -> list[str]:
    return [
        i.menu_id or "" for i in validate_project(project) if i.code == "menu.resolution_mismatch"
    ]


class TestMenusFollowTheDisc:
    def test_a_menu_of_the_size_of_the_disc_is_fine(self, sample_project: Project) -> None:
        assert mismatches(sample_project) == []
        sample_project.disc.video_format = VideoFormat.HD_720
        for menu in sample_project.menus:
            menu.resolution = MenuResolution.HD_720
            menu.elements.clear()  # the sample is laid out for 1920 × 1080
            menu.default_button_id = None
        assert mismatches(sample_project) == []
        assert "element.outside" not in codes(sample_project)

    def test_a_1080_menu_on_a_720_disc_is_refused_naming_both_sizes(
        self, sample_project: Project
    ) -> None:
        sample_project.disc.video_format = VideoFormat.HD_720
        assert mismatches(sample_project) == [menu.id for menu in sample_project.menus]
        message = next(i.message for i in validate_project(sample_project) if i.menu_id is not None)
        assert "1920 × 1080" in message and "1280 × 720" in message
        assert message.index("1920 × 1080") < message.index("1280 × 720")  # the menu, then the disc

    def test_a_720_menu_on_a_1080_disc_is_refused(self, sample_project: Project) -> None:
        mutate_menu_720(sample_project)
        assert mismatches(sample_project) == [sample_project.menus[1].id]
        assert "menu.resolution_mismatch" in codes(sample_project, Severity.ERROR)

    def test_an_element_is_judged_against_the_bounds_of_its_own_menu(
        self, sample_project: Project
    ) -> None:
        menu = sample_project.menus[1]
        menu.resolution = MenuResolution.HD_720
        sample_project.disc.video_format = VideoFormat.HD_720
        menu.elements.clear()
        menu.elements.append(TextElement(rect=Rect(1000, 600, 280, 120)))  # to the corner
        assert "element.outside" not in codes(sample_project)
        menu.elements.append(TextElement(rect=Rect(1000, 600, 281, 120)))  # one pixel too wide
        outside = [i for i in validate_project(sample_project) if i.code == "element.outside"]
        assert len(outside) == 1 and "1280×720" in outside[0].message

    def test_the_old_code_is_gone(self, sample_project: Project) -> None:
        mutate_menu_720(sample_project)
        assert "menu.resolution_unsupported" not in codes(sample_project)


def test_new_title_is_valid_without_chapters() -> None:
    project = Project.new()
    project.add_title(Title(name="X", source_path=Path("x.mkv")))
    assert codes(project, Severity.ERROR) == []


class TestChaptersTooClose:
    """Two chapters less than two pictures of the disc apart can get the same mark on the disc:
    it then keeps one of them, and the chapter buttons aim one chapter off (or the writing of the
    disc fails, after the whole encoding)."""

    def messages(self, project: Project) -> list[str]:
        return [
            issue.message
            for issue in validate_project(project)
            if issue.code == "title.chapters_too_close"
        ]

    def chapters(self, project: Project, *times: int) -> None:
        project.titles[0].chapters = [Chapter(time_ms=time, name="") for time in times]

    @pytest.mark.parametrize(
        ("rate", "close", "apart"),
        [
            pytest.param(FPS_23_976, 2083, 2084, id="23.976: 83.4 ms"),
            pytest.param(FPS_25, 2079, 2080, id="25: 80 ms"),
            pytest.param(FPS_29_97, 2066, 2067, id="29.97: 66.7 ms"),
        ],
    )
    def test_two_pictures_of_the_disc_apart_is_enough(
        self, sample_project: Project, rate: FrameRate, close: int, apart: int
    ) -> None:
        sample_project.disc.frame_rate = rate
        self.chapters(sample_project, 0, 2000, apart, 600_000)
        assert self.messages(sample_project) == []
        self.chapters(sample_project, 0, 2000, close, 600_000)
        (message,) = self.messages(sample_project)
        assert "00:00:02.000" in message and f"00:00:0{close / 1000:.3f}" in message
        assert "title.chapters_too_close" in codes(sample_project, Severity.ERROR)

    def test_the_start_of_the_video_counts_as_a_chapter(self, sample_project: Project) -> None:
        self.chapters(sample_project, 10, 2000, 4000)
        (message,) = self.messages(sample_project)
        assert "00:00:00.010" in message and "00:00:02.000" not in message
        self.chapters(sample_project, 84, 2000, 4000)  # two pictures after the start: its own
        assert self.messages(sample_project) == []

    def test_one_message_for_a_title_however_many_are_close(self, sample_project: Project) -> None:
        self.chapters(sample_project, 0, 1000, 1001, 1002, 5000, 5001)
        assert len(self.messages(sample_project)) == 1

    def test_a_title_without_chapters_or_with_one_has_nothing_to_say(
        self, sample_project: Project
    ) -> None:
        for times in ((), (0,), (5000,)):
            self.chapters(sample_project, *times)
            assert self.messages(sample_project) == []


def test_a_title_of_unknown_duration_may_have_chapters(sample_project: Project) -> None:
    """The analysis gives a duration of 0 to a video whose length it cannot read (a raw H.264
    stream): 0 is "unknown" everywhere else, and no chapter is beyond it, not even the one at
    0 ms that every title has."""
    title = sample_project.titles[0]
    title.media = MediaInfo(path=Path("film.h264"), duration_ms=0)
    assert title.chapters and title.duration_ms == 0
    assert "title.chapter_beyond_duration" not in codes(sample_project)
    title.media = MediaInfo(path=Path("film.mkv"), duration_ms=1)
    assert "title.chapter_beyond_duration" in codes(sample_project, Severity.ERROR)
