"""Templates of a new project: varied, valid, wired to their video slots, and burnable once
their videos are chosen — in every variant, the same project in other colors.
"""

from __future__ import annotations

import itertools
from pathlib import Path

import pytest

from bdstyler.bdmv.plan import compile_project
from bdstyler.core.media_import import Analysis
from bdstyler.core.palette import color_uses
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.core.slots import chapters_needed, empty_slots, video_fields
from bdstyler.core.standard_popup import popups_follow, standard_popup, standard_titles
from bdstyler.core.templates import BLANK, build_template, get_template, templates
from bdstyler.i18n import in_language
from bdstyler.models import (
    FPS_23_976,
    ActionKind,
    AudioStreamInfo,
    Button,
    MediaInfo,
    Project,
    ShapeElement,
    TextElement,
    VideoFormat,
    VideoStreamInfo,
    validate_project,
)

KEYS = [template.key for template in templates()]
FILLED = [key for key in KEYS if key != BLANK]
VARIANTS = [(template.key, look.key) for template in templates() for look in template.variants]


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


def content(project: Project) -> list[object]:
    """The menus without their colors: what stands where, what it says and where it leads."""
    return [
        (
            menu.name,
            [
                (
                    type(element).__name__,
                    element.rect,
                    element.text if isinstance(element, TextElement) else None,
                    element.label if isinstance(element, Button) else None,
                    len(element.actions) if isinstance(element, Button) else 0,
                )
                for element in menu.elements
            ],
        )
        for menu in project.menus
    ]


def colors(project: Project) -> str:
    """Every color of the menus."""
    found: list[str] = []
    for menu in project.menus:
        found.append(menu.background.color)
        for element in menu.elements:
            if isinstance(element, TextElement):
                found.append(element.color)
            elif isinstance(element, ShapeElement):
                found += [element.fill, element.stroke_color]
            elif isinstance(element, Button):
                found.append(repr(element.style))
    return " ".join(found)


class TestCatalog:
    def test_the_empty_project_comes_first_then_the_templates(self) -> None:
        assert KEYS == [
            BLANK,
            "movie",
            "movie-bonuses",
            "series",
            "memories",
            "direct-play",
            "concert",
            "wedding",
            "birthday",
            "travel",
            "sport",
            "show",
            "double-feature",
            "gallery",
            "christmas",
            "baby",
        ]
        names = [template.name for template in templates()]
        assert len(set(names)) == len(names)
        assert all(template.description for template in templates())

    def test_each_template_has_three_variants_the_empty_project_none(self) -> None:
        for template in templates():
            keys = [look.key for look in template.variants]
            if template.key == BLANK:
                assert keys == []
            else:
                names = [look.name for look in template.variants]
                assert len(set(keys)) == len(set(names)) == len(keys) == 3
        assert [look.key for look in get_template("movie").variants] == ["red", "gold", "midnight"]
        assert [look.name for look in get_template("wedding").variants] == [
            "Ivoire",
            "Rose poudré",
            "Sauge",
        ]

    def test_the_looks_differ(self) -> None:
        backgrounds = {build_template(key).menus[0].background.color for key in FILLED}
        assert len(backgrounds) == len(FILLED)

    def test_a_template_is_found_by_its_key(self) -> None:
        assert get_template("series").name == "Série"
        with pytest.raises(KeyError):
            build_template("nope")
        with pytest.raises(KeyError):
            build_template("series", "nope")
        with pytest.raises(KeyError):
            build_template(BLANK, "red")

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
def test_the_variants_keep_the_content_and_change_the_colors(key: str) -> None:
    template = get_template(key)
    usual, *others = (template.build(look.key) for look in template.variants)
    assert content(template.build()) == content(usual) and colors(template.build()) == colors(usual)
    assert all(content(other) == content(usual) for other in others)
    assert len({colors(project) for project in (usual, *others)}) == 1 + len(others)


@pytest.mark.parametrize(("key", "variant"), VARIANTS)
class TestEachTemplate:
    def test_valid_as_it_is_only_the_videos_are_missing(self, key: str, variant: str) -> None:
        project = build_template(key, variant)
        codes = {issue.code for issue in validate_project(project)}
        assert codes == {"title.no_source"}  # no other error or warning: bounds, navigation…

    def test_every_title_is_a_slot_that_the_disc_reaches(self, key: str, variant: str) -> None:
        project = build_template(key, variant)
        assert project.titles and empty_slots(project) == project.titles
        assert title_targets(project) == {title.id for title in project.titles}

    def test_every_menu_has_a_default_button_and_texts_named_after_their_content(
        self, key: str, variant: str
    ) -> None:
        for menu in build_template(key, variant).menus:
            assert menu.default_button() is menu.buttons()[0]
            texts = [element for element in menu.elements if isinstance(element, TextElement)]
            assert all(text.name == text.text for text in texts)
            decor = [element for element in menu.elements if isinstance(element, ShapeElement)]
            assert all(shape.locked for shape in decor)  # does not move with the buttons

    def test_saved_and_read_back(self, key: str, variant: str) -> None:
        project = build_template(key, variant)
        assert project_from_dict(project_to_dict(project)) == project

    def test_burnable_once_the_videos_are_chosen(self, key: str, variant: str) -> None:
        project = fill(build_template(key, variant))
        assert validate_project(project) == []
        plan = compile_project(project)
        assert len(plan.titles) == len(project.titles)
        assert len(plan.menus) == len(project.menus)

    def test_chapter_buttons_get_their_chapters(self, key: str, variant: str) -> None:
        project = fill(build_template(key, variant))
        for title in project.titles:
            assert len(title.chapters) >= chapters_needed(project, title.id)


@pytest.mark.parametrize("video_format", VideoFormat, ids=lambda each: each.value)
@pytest.mark.parametrize("key", FILLED)
def test_every_title_can_have_its_standard_popup(key: str, video_format: VideoFormat) -> None:
    """Asked for once the videos are chosen, or before: nothing is said against the project but
    what is always said, and the disc has the menus.
    """
    project = fill(build_template(key, None, video_format))
    for title in project.titles:
        title.popup = None
    before = {warning.code for warning in compile_project(project).warnings}
    for title in project.titles:
        title.popup = standard_popup(project, title)
    assert validate_project(project) == []
    plan = compile_project(project)
    assert all(title.popup is not None for title in plan.titles)
    assert {warning.code for warning in plan.warnings} - before == {"popup.experimental"}
    empty = build_template(key, None, video_format)
    for title in empty.titles:
        title.popup = standard_popup(empty, title)
    assert {issue.code for issue in validate_project(empty)} == {"title.no_source"}


@pytest.mark.parametrize(("key", "variant"), VARIANTS)
def test_every_title_has_its_standard_popup(key: str, variant: str) -> None:
    project = build_template(key, variant)
    assert set(standard_titles(project)) == {title.id for title in project.titles}
    with popups_follow(project):
        fill(project)
    assert set(standard_titles(project)) == {title.id for title in project.titles}


#: The buttons of each template that show a picture of the video that they play; the others that
#: play one are words ("Play", "Play all"…).
CARDS = {
    "movie": 6, "movie-bonuses": 7, "series": 6, "memories": 8, "direct-play": 0, "concert": 0,
    "wedding": 4, "birthday": 4, "travel": 4, "sport": 6, "show": 4, "double-feature": 14,
    "gallery": 12, "christmas": 4, "baby": 4,
}  # fmt: skip


def test_the_cards_of_the_templates_show_their_video() -> None:
    assert set(CARDS) == set(FILLED)
    for key, count in CARDS.items():
        buttons = [button for menu in build_template(key).menus for button in menu.buttons()]
        assert sum(button.thumbnail_title_id is not None for button in buttons) == count, key


def test_a_video_button_of_a_template_shows_the_video_it_plays() -> None:
    for key in FILLED:
        for menu in build_template(key).menus:
            for button in menu.buttons():
                if button.thumbnail_title_id is not None:
                    assert button.actions[0].title_id == button.thumbnail_title_id


def test_the_pages_of_the_gallery_are_turned_by_words_not_by_keys() -> None:
    """ "Page suivante" alone is also the key "Page Down" of the keyboard."""
    with in_language("en"):
        gallery = build_template("gallery")
    labels = {button.label for menu in gallery.menus for button in menu.buttons()}
    assert {"Next page", "Previous page"} <= labels


def test_direct_play_starts_the_movie() -> None:
    project = build_template("direct-play")
    assert project.first_play.kind is ActionKind.JUMP_TITLE
    assert project.first_play.title_id == project.titles[0].id


@pytest.mark.parametrize("key", ["series", "wedding", "travel", "baby"])
def test_the_titles_follow_one_another_then_the_menu(key: str) -> None:
    titles = build_template(key).titles
    for title, following in itertools.pairwise(titles):
        assert title.end_action.kind is ActionKind.JUMP_TITLE
        assert title.end_action.title_id == following.id
    assert titles[-1].end_action.kind is ActionKind.JUMP_MENU


def test_after_a_bonus_comes_the_menu_of_the_bonuses() -> None:
    project = build_template("movie-bonuses")
    bonuses = project.menus[2]
    assert [title.end_action.menu_id for title in project.titles[1:]] == [bonuses.id] * 3
    assert project.titles[0].end_action.kind is ActionKind.JUMP_MENU


@pytest.mark.parametrize(("key", "variant"), VARIANTS)
class TestOnA720Disc:
    """The templates are drawn in 1080 coordinates and come out right on a 720 disc."""

    def test_the_disc_and_every_menu_are_720(self, key: str, variant: str) -> None:
        project = build_template(key, variant, VideoFormat.HD_720)
        assert project.disc.video_format is VideoFormat.HD_720
        assert [menu.size for menu in project.menus] == [(1280, 720)] * len(project.menus)

    def test_valid_as_it_is_only_the_videos_are_missing(self, key: str, variant: str) -> None:
        project = build_template(key, variant, VideoFormat.HD_720)
        assert {issue.code for issue in validate_project(project)} == {"title.no_source"}

    def test_the_same_content_as_the_1080_build(self, key: str, variant: str) -> None:
        small = build_template(key, variant, VideoFormat.HD_720)
        usual = build_template(key, variant)
        assert [len(menu.elements) for menu in small.menus] == [
            len(menu.elements) for menu in usual.menus
        ]
        assert [len(menu.buttons()) for menu in small.menus] == [
            len(menu.buttons()) for menu in usual.menus
        ]
        assert [[type(e) for e in m.elements] for m in small.menus] == [
            [type(e) for e in m.elements] for m in usual.menus
        ]
        assert [[e.name for e in m.elements] for m in small.menus] == [
            [e.name for e in m.elements] for m in usual.menus
        ]
        assert len(small.titles) == len(usual.titles)

    def test_the_colors_and_how_they_follow_the_variants_are_the_same(
        self, key: str, variant: str
    ) -> None:
        small = build_template(key, variant, VideoFormat.HD_720)
        usual = build_template(key, variant)
        assert [(use.kind, use.color) for use in color_uses(small)] == [
            (use.kind, use.color) for use in color_uses(usual)
        ]
        assert small.coloring is not None and usual.coloring is not None
        assert [(slot.colors, slot.current, len(slot.uses)) for slot in small.coloring.slots] == [
            (slot.colors, slot.current, len(slot.uses)) for slot in usual.coloring.slots
        ]

    def test_burnable_once_the_videos_are_chosen(self, key: str, variant: str) -> None:
        project = fill(build_template(key, variant, VideoFormat.HD_720))
        assert validate_project(project) == []


@pytest.mark.parametrize(("key", "variant"), VARIANTS)
def test_the_format_1080_is_the_build_without_a_format(key: str, variant: str) -> None:
    """Nothing changes for what was built before: the default is the 1080 disc."""
    without = build_template(key, variant)
    explicit = build_template(key, variant, VideoFormat.HD_1080)
    assert without.disc == explicit.disc and without.disc.video_format is VideoFormat.HD_1080
    assert content(without) == content(explicit) and colors(without) == colors(explicit)
    assert [menu.size for menu in without.menus] == [(1920, 1080)] * len(without.menus)


def test_a_build_for_720_does_not_change_the_catalog() -> None:
    build_template("movie", None, VideoFormat.HD_720)
    assert [menu.size for menu in build_template("movie").menus] == [(1920, 1080)] * 2


def test_the_empty_project_on_a_720_disc_has_a_720_menu() -> None:
    project = build_template(BLANK, None, VideoFormat.HD_720)
    assert project.disc.video_format is VideoFormat.HD_720
    assert [menu.size for menu in project.menus] == [(1280, 720)]
    assert project.menus[0].elements == []


def test_a_variant_that_does_not_exist_is_refused_on_a_720_disc_too() -> None:
    with pytest.raises(KeyError):
        build_template("movie", "nope", VideoFormat.HD_720)
