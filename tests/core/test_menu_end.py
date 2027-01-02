"""The end of a menu (``Menu.end_action``): the project, the checks, the plan of the disc, what the
operations on a project do to it, and the simulation. The disc written with it:
``tests/integration/test_menu_end_disc.py``; the window: ``tests/gui/test_menu_end.py``.

Never tried on a player.
"""

from __future__ import annotations

import copy
from pathlib import Path
from types import SimpleNamespace

import pytest

from bdstyler.bdmv import compile_project
from bdstyler.bdmv.kept_selection import _plays_again
from bdstyler.bdmv.menu_end import end_arguments, still_time
from bdstyler.bdmv.plan import STOP, Destination, DiscPlan, MenuPlan
from bdstyler.core.chapter_menu_update import apply_update, plan_update
from bdstyler.core.chapter_series import (
    apply_generation,
    apply_series_removal,
    carried_length,
    plan_generation,
    plan_series_removal,
)
from bdstyler.core.menu_copies import copy_menu
from bdstyler.core.playback import Player, RemoteKey, Screen
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.core.quick_disc import Changes, QuickDiscError, apply_changes, remove_empty_slots
from bdstyler.core.restyle import Restyle, RestyleChoices, restyle
from bdstyler.core.templates import get_template
from bdstyler.core.user_templates import template_project
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    Chapter,
    Menu,
    MenuMusic,
    Project,
    Rect,
    Title,
    pages_of,
    reading_order,
    validate_project,
)

from .chapter_menus_support import film, narrow, pages_for, project_of
from .test_chapter_series import ALONE, disc, generate
from .test_restyle import with_chapter_pages


def stop() -> Action:
    return Action(kind=ActionKind.NONE)


def to_menu(menu: Menu | None = None) -> Action:
    return Action(kind=ActionKind.JUMP_MENU, menu_id=menu.id if menu is not None else None)


def play(title: Title, chapter: int | None = None) -> Action:
    if chapter is None:
        return Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
    return Action(kind=ActionKind.PLAY_CHAPTER, title_id=title.id, chapter_number=chapter)


def two_menus() -> tuple[Project, Title, Menu, Menu]:
    """A film of two chapters, a main menu that plays it and a second menu."""
    project = Project.new("Fin")
    title = Title(
        name="Film",
        source_path=Path("film.mkv"),
        chapters=[Chapter(time_ms=0), Chapter(time_ms=60_000)],
    )
    project.add_title(title)
    main = project.menus[0]
    other = Menu(name="Bonus")
    project.add_menu(other)
    for menu in (main, other):
        button = Button(label="Film", rect=Rect(160, 200, 600, 90), actions=[play(title)])
        menu.elements.append(button)
        menu.default_button_id = button.id
    return project, title, main, other


def codes(project: Project) -> list[str]:
    return [issue.code for issue in validate_project(project)]


def planned(plan: DiscPlan, menu: Menu) -> MenuPlan:
    return next(each for each in plan.menus if each.source_id == menu.id)


# --------------------------------------------------------------------------- #
# The project, its checks
# --------------------------------------------------------------------------- #
def test_the_end_of_a_menu_is_saved_and_read_back() -> None:
    project, title, main, other = two_menus()
    main.end_action, main.clip_duration_ms = play(title, 2), 45_000
    other.end_action = stop()
    read = project_from_dict(project_to_dict(project))
    assert [(menu.end_action, menu.clip_duration_ms) for menu in read.menus] == [
        (play(title, 2), 45_000),
        (stop(), None),
    ]


def test_a_menu_that_would_show_itself_has_no_end() -> None:
    project, _title, main, other = two_menus()
    assert project.end_of_menu(main) is None
    main.end_action = to_menu()  # the main menu: itself
    other.end_action = to_menu(other)
    assert project.end_of_menu(main) is None and project.end_of_menu(other) is None
    other.end_action = to_menu()
    assert project.end_of_menu(other) == to_menu()
    main.end_action = stop()
    assert project.end_of_menu(main) == stop()


def test_what_cannot_follow_a_menu_is_warned_about_and_left_out() -> None:
    project, _title, main, _other = two_menus()
    main.end_action = Action(kind=ActionKind.RESUME)
    assert project.end_of_menu(main) is None
    assert "menu.end_action_ignored" in codes(project)


def test_an_end_that_names_a_title_that_is_gone_is_reported() -> None:
    project, title, main, _other = two_menus()
    before = codes(project)
    main.end_action = Action(kind=ActionKind.JUMP_TITLE, title_id="gone")
    assert len(codes(project)) > len(before)
    main.end_action = play(title)
    assert codes(project) == before


# --------------------------------------------------------------------------- #
# The plan
# --------------------------------------------------------------------------- #
def test_the_plan_says_where_a_menu_ends_and_after_how_long() -> None:
    project, title, main, other = two_menus()
    main.end_action = play(title, 2)
    other.end_action, other.clip_duration_ms = stop(), 5_000
    plan = compile_project(project)
    first, second = planned(plan, main), planned(plan, other)
    assert first.end == Destination.to_chapter(1, 2) and first.hold_s == 60
    assert second.end == STOP and second.hold_s == 5
    assert "menu.end_experimental" in [issue.code for issue in plan.warnings]


def test_a_plan_without_an_end_says_nothing_of_it() -> None:
    project, _title, main, _other = two_menus()
    main.end_action = to_menu()
    plan = compile_project(project)
    assert all(menu.end is None and menu.hold_s is None for menu in plan.menus)
    assert "menu.end_experimental" not in [issue.code for issue in plan.warnings]


@pytest.mark.parametrize(("seconds", "still"), [(1, 1), (2, 1), (5, 4), (60, 59)])
def test_the_still_time_of_a_picture_counts_its_clip(seconds: float, still: int) -> None:
    assert still_time(seconds) == still


def test_a_menu_with_an_end_is_played_once_and_goes_there() -> None:
    project, _title, main, _other = two_menus()
    main.end_action = stop()
    menu = planned(compile_project(project), main)
    arguments = end_arguments(menu, lambda destination: destination.kind.value)
    assert arguments == {"loop": 1, "end": "stop", "prohibit": ["next", "fast_forward", "search"]}
    assert end_arguments(planned(compile_project(project), project.menus[1]), str) == {}


@pytest.mark.parametrize(
    ("loop", "still", "again"),
    [
        (None, True, False),
        (None, False, True),
        (1, True, False),
        (1, False, False),
        (2, False, True),
    ],
)
def test_only_a_menu_that_plays_again_keeps_the_selection(
    loop: int | None, still: bool, again: bool
) -> None:
    assert _plays_again(SimpleNamespace(loop=loop, still=still)) is again


# --------------------------------------------------------------------------- #
# Operations on a project
# --------------------------------------------------------------------------- #
def test_removing_the_empty_slots_takes_the_ends_that_played_them_elsewhere() -> None:
    project, _title, main, other = two_menus()
    slot = Title(name="Vide")
    project.add_title(slot)
    slot.end_action = to_menu(other)
    main.end_action = play(slot)
    other.end_action = play(slot)
    remove_empty_slots(project)
    assert project.get_title(slot.id) is None
    # the main menu would show itself, the other one goes where the slot went on to: itself
    assert main.end_action != play(slot) and other.end_action != play(slot)
    assert project.end_of_menu(other) is None
    assert project.end_of_menu(main) == to_menu(other)


def test_a_copy_that_ended_by_showing_itself_shows_the_copy() -> None:
    other = two_menus()[3]
    other.end_action = to_menu(other)
    clone, _ids = copy_menu(other, "Copie")
    assert clone.end_action == to_menu(clone)


def test_a_template_keeps_the_ends_of_its_menus() -> None:
    project, title, main, other = two_menus()
    main.end_action, main.clip_duration_ms = play(title), 45_000
    other.end_action = stop()
    kept = template_project(project)
    assert [menu.end_action for menu in kept.menus] == [play(title), stop()]
    assert kept.menus[0].clip_duration_ms == 45_000


def paged(chapters: int) -> tuple[Project, Title, list[Menu]]:
    title = film(chapters)
    project = project_of(title)
    return project, title, pages_for(project, title, measure=narrow)


def test_a_new_chapter_page_ends_as_the_last_one_does() -> None:
    project, title, pages = paged(12)
    pages[-1].end_action, pages[-1].clip_duration_ms = to_menu(pages[-1]), 20_000
    title.chapters += [Chapter(time_ms=130_000 + 1000 * n) for n in range(6)]
    plan = plan_update(project, title.id, measure=narrow)
    assert plan.add_pages
    apply_update(project, plan)
    new = plan.add_pages[-1][1]
    added = project.get_menu(new.id)
    assert added is not None
    assert (added.end_action, added.clip_duration_ms) == (to_menu(added), 20_000)


def test_the_ends_that_led_to_a_page_that_goes_show_the_main_menu() -> None:
    project, title, pages = paged(12)
    last = pages[-1]
    other = Menu(name="Bonus")
    project.add_menu(other)
    other.end_action = to_menu(last)
    main = project.main_menu()
    assert main is not None
    main.end_action = to_menu(last)
    del title.chapters[3:]
    plan = plan_update(project, title.id, measure=narrow)
    assert last.id in plan.remove_pages and not plan.is_empty
    apply_update(project, plan)
    assert other.end_action == to_menu() and main.end_action is None


def test_joining_the_series_moves_the_ends_to_the_new_main_menu() -> None:
    project, [first] = disc(4)
    empty = project.main_menu()
    assert empty is not None
    other = Menu(name="Bonus", end_action=to_menu(empty))
    project.add_menu(other)
    plan = plan_generation(project, first.id, ALONE, measure=narrow)
    assert plan.remove_menu_id == empty.id
    apply_generation(project, plan)
    main = project.main_menu()
    assert main is not None and main.id != empty.id
    assert project.end_of_menu(other) == to_menu()


@pytest.mark.parametrize("length", [None, 45_000])
def test_the_end_of_an_empty_main_menu_passes_to_the_pages_that_take_its_place(
    length: int | None,
) -> None:
    project, [first] = disc(4)
    empty = project.main_menu()
    assert empty is not None
    empty.end_action, empty.clip_duration_ms = stop(), length
    apply_generation(project, plan_generation(project, first.id, ALONE, measure=narrow))
    main = project.main_menu()
    assert project.get_menu(empty.id) is None and main is not None
    assert (main.end_action, main.clip_duration_ms) == (stop(), length)
    # a menu left without a button could not be written on a disc
    assert planned(compile_project(project), main).end == STOP


def test_an_end_that_would_show_the_new_main_menu_itself_is_dropped() -> None:
    project, [first, second] = disc(4, 4)
    [[one]] = generate(project, first)
    empty = Menu(name="Vide")
    project.add_menu(empty)
    project.top_menu_id = empty.id
    empty.end_action = to_menu(one)
    apply_generation(project, plan_generation(project, second.id, ALONE, measure=narrow))
    assert project.main_menu() is project.get_menu(one.id)
    assert one.id == project.top_menu_id and project.get_menu(one.id) is not None
    main = project.get_menu(one.id)
    assert main is not None and main.end_action is None


def test_removing_a_title_of_the_series_moves_the_ends_that_showed_its_pages() -> None:
    project, [first, second] = disc(4, 4)
    [[one], [two]] = generate(project, first, second)
    other = Menu(name="Bonus", end_action=to_menu(two))
    project.add_menu(other)
    one.end_action = to_menu(two)
    removal = plan_series_removal(project, [second.id])
    assert two.id in removal.pages
    apply_series_removal(project, removal)
    assert other.end_action == to_menu()
    assert one.end_action is None  # the main menu: it would show itself


def two_series_films() -> tuple[Project, list[Title], list[Menu], list[Menu]]:
    """Two films of two pages of chapters each, the disc's menu."""
    project, titles = disc(9, 9)
    first, second = generate(project, *titles)
    return project, titles, first, second


def remove_first(project: Project, title: Title, slot: bool) -> None:
    """The first film goes, with its pages: deleted, or removed as an empty slot."""
    if slot:
        title.source_path = None
        remove_empty_slots(project, relink_series=True)
    else:
        apply_series_removal(project, plan_series_removal(project, [title.id]))
        project.remove_title(title.id)


@pytest.mark.parametrize("slot", [False, True])
@pytest.mark.parametrize("length", [None, 45_000])
@pytest.mark.parametrize("own", ["none", "back to main", "shows the page that goes"])
def test_the_end_of_a_main_menu_that_goes_follows_the_page_that_takes_its_place(
    slot: bool, length: int | None, own: str
) -> None:
    project, [first, second], [one, _], [new_main, _] = two_series_films()
    one.end_action, one.clip_duration_ms = play(second, 2), length
    new_main.clip_duration_ms = 5_000  # left from an end that it no longer has
    new_main.end_action = {
        "none": None,
        "back to main": to_menu(),
        "shows the page that goes": to_menu(one),
    }[own]
    remove_first(project, first, slot)
    assert project.main_menu() is project.get_menu(new_main.id)
    main = project.main_menu()
    assert main is not None
    assert (main.end_action, main.clip_duration_ms) == (play(second, 2), length)


@pytest.mark.parametrize("length", [None, 45_000])
def test_a_page_that_moves_takes_the_length_of_the_end_that_it_takes_over(
    length: int | None,
) -> None:
    project, [first, _], [one, _], [new_main, _] = two_series_films()
    one.end_action, one.clip_duration_ms = stop(), length
    new_main.music = MenuMusic(path=Path("theme.mp3"), duration_ms=30_000)
    new_main.clip_duration_ms = 20_000
    remove_first(project, first, slot=False)
    main = project.main_menu()
    assert main is not None and main.id == new_main.id
    # a still main menu without a chosen length ended after 60 s: so does the page that moves
    assert (main.end_action, main.clip_duration_ms) == (stop(), length or 60_000)


@pytest.mark.parametrize("slot", [False, True])
def test_the_page_that_takes_the_place_of_the_main_menu_keeps_its_own_end(slot: bool) -> None:
    project, [first, _], [one, _], [new_main, other] = two_series_films()
    one.end_action, one.clip_duration_ms = stop(), 45_000
    new_main.end_action, new_main.clip_duration_ms = to_menu(other), 20_000
    remove_first(project, first, slot)
    main = project.main_menu()
    assert main is not None and main.id == new_main.id
    assert (main.end_action, main.clip_duration_ms) == (to_menu(other), 20_000)


@pytest.mark.parametrize("slot", [False, True])
@pytest.mark.parametrize("end", ["plays the film", "shows a page that goes", "shows the new one"])
def test_an_end_that_cannot_follow_the_main_menu_goes_with_it(slot: bool, end: str) -> None:
    project, [first, _], [one, two], [new_main, _] = two_series_films()
    one.end_action = {
        "plays the film": play(first),
        "shows a page that goes": to_menu(two),
        "shows the new one": to_menu(new_main),
    }[end]
    one.clip_duration_ms = 45_000
    remove_first(project, first, slot)
    main = project.main_menu()
    assert main is not None and main.id == new_main.id
    assert (main.end_action, main.clip_duration_ms) == (None, None)
    assert "action.target_missing" not in codes(project)


# --------------------------------------------------------------------------- #
# Applying a template
# --------------------------------------------------------------------------- #
def restyled(project: Project, **choices: bool) -> Restyle:
    template = get_template("gallery").build(video_format=project.disc.video_format)
    return restyle(project, template, RestyleChoices(**choices))


def test_applying_a_template_keeps_the_end_of_the_main_menu() -> None:
    project, title, main, other = two_menus()
    main.end_action, main.clip_duration_ms = play(title), 45_000
    other.end_action = stop()
    result = restyled(project, keep_music=False)
    new = result.project.main_menu()
    assert new is not None
    assert (new.end_action, new.clip_duration_ms) == (play(title), 45_000)
    assert result.lost_ends == ("Bonus",)


def test_applying_a_template_loses_no_end_when_there_is_none() -> None:
    project, _title, _main, _other = two_menus()
    assert restyled(project).lost_ends == ()


# The menu of the template that has the name of the one that the end shows goes, with the slots
# that it showed or for the chapter pages that take its place.
@pytest.mark.parametrize(
    ("template", "name", "videos"),
    [
        ("movie-bonuses", "Bonus", 1),
        ("double-feature", "Chapitres du film 2", 1),
        ("gallery", "Page 2", 1),
        ("gallery", "Page 2", 2),
    ],
)
def test_a_template_leaves_no_end_that_shows_a_menu_that_is_gone(
    template: str, name: str, videos: int
) -> None:
    project = Project.new("Fin")
    for number in range(videos):
        project.add_title(
            Title(
                name=f"Film {number + 1}",
                source_path=Path(f"film{number}.mkv"),
                chapters=[Chapter(time_ms=0), Chapter(time_ms=60_000)],
            )
        )
    target = Menu(name=name)
    project.add_menu(target)
    main = project.main_menu()
    assert main is not None
    main.end_action = to_menu(target)
    built = get_template(template).build(video_format=project.disc.video_format)
    assert any(menu.name == name for menu in built.menus)  # what the end is first led to

    result = restyle(project, built, RestyleChoices())

    assert "action.target_missing" not in codes(result.project)
    new = result.project.main_menu()
    assert new is not None
    if new.end_action is None:  # it would show itself: said to be lost
        assert main.name in result.lost_ends
    else:
        assert result.project.get_menu(new.end_action.menu_id) is not None


def chapter_pages_of(project: Project) -> list[Menu]:
    return reading_order(pages_of(project, project.titles[0].id))


@pytest.mark.parametrize("end", ["page 2 stops", "page 1 shows page 2", "main shows page 2"])
def test_the_template_of_a_project_loses_no_end_of_its_chapter_pages(end: str) -> None:
    project = with_chapter_pages()
    main = project.main_menu()
    one, two = chapter_pages_of(project)
    assert main is not None
    if end == "page 2 stops":
        two.end_action = stop()
    else:
        (one if end == "page 1 shows page 2" else main).end_action = to_menu(two)

    result = restyle(project, template_project(project), RestyleChoices())

    assert result.lost_ends == ()
    new_main = result.project.main_menu()
    new_one, new_two = chapter_pages_of(result.project)
    assert new_main is not None
    if end == "page 2 stops":
        assert (new_one.end_action, new_two.end_action) == (None, stop())
    else:
        source = new_one if end == "page 1 shows page 2" else new_main
        assert source.end_action == to_menu(new_two)


def test_an_end_that_a_chapter_page_loses_is_said_though_the_first_page_has_it() -> None:
    project = with_chapter_pages()
    one, two = chapter_pages_of(project)
    other = copy.deepcopy(project)
    chapter_pages_of(other)[0].end_action = stop()
    two.end_action = stop()
    assert one.end_action is None

    result = restyle(project, template_project(other), RestyleChoices())

    assert chapter_pages_of(result.project)[1].end_action is None
    assert result.lost_ends == (two.name,)


# Both editors offer "the main menu" and that menu by its name.
@pytest.mark.parametrize("by_name", ["in the project", "in the template"])
def test_the_main_menu_named_or_not_is_the_same_end(by_name: str) -> None:
    project, _title, main, other = two_menus()
    other.end_action = to_menu(main if by_name == "in the project" else None)
    saved = copy.deepcopy(project)
    saved.menus[1].end_action = to_menu(None if by_name == "in the project" else saved.menus[0])

    result = restyle(project, template_project(saved), RestyleChoices())

    assert result.project.end_of_menu(result.project.menus[1]) is not None
    assert result.lost_ends == ()


def test_menus_of_one_name_keep_their_ends_in_their_order() -> None:
    project, title, _main, other = two_menus()
    twin = Menu(name=other.name, elements=copy.deepcopy(other.elements))
    twin.elements[0].id = "twin"
    project.add_menu(twin)
    other.end_action, twin.end_action = stop(), play(title)

    result = restyle(project, template_project(project), RestyleChoices())

    ends = [menu.end_action for menu in result.project.menus[1:]]
    assert [end.kind for end in ends if end is not None] == [ActionKind.NONE, ActionKind.JUMP_TITLE]
    assert result.lost_ends == ()


# The pages of the template bear the name of the video of their place until they are renamed.
def test_an_end_is_not_led_to_the_chapter_page_of_another_video() -> None:
    project = project_of(film(12, name="Alpha"), film(12, name="Beta"))
    alpha, beta = project.titles
    main = project.main_menu()
    assert main is not None
    main.elements = [
        Button(label=title.name, rect=Rect(160, y, 600, 90), actions=[play(title)])
        for title, y in ((alpha, 200), (beta, 400))
    ]
    _one, two = pages_for(project, beta, measure=narrow)[:2]
    main.end_action = to_menu(two)
    assert alpha.popup is None
    alpha.popup = Menu(name="Mon pop-up", resolution=project.disc.menu_resolution)
    alpha.popup.elements = [
        Button(label="Beta", rect=Rect(160, 200, 600, 90), actions=[to_menu(two)])
    ]

    result = restyle(project, template_project(project), RestyleChoices(videos=(beta.id, alpha.id)))

    new = result.project
    assert result.lost == (beta.id,)  # its pages have no place
    new_main = new.main_menu()
    assert new_main is not None and new_main.end_action is None
    assert result.lost_ends == (main.name,)
    popup = new.titles[0].popup
    assert popup is not None and popup.buttons()[0].actions == [to_menu()]


def test_a_template_end_that_asks_for_a_missing_chapter_goes() -> None:
    long, title, main, other = two_menus()
    other.end_action = play(title, 2)
    main.end_action = play(title, 2)
    short = copy.deepcopy(long)
    short.titles[0].chapters = [Chapter(time_ms=0)]
    for menu in short.menus:
        menu.end_action = None

    result = restyle(short, template_project(long), RestyleChoices())

    assert [menu.end_action for menu in result.project.menus] == [None, None]
    assert "action.chapter_range" not in codes(result.project)


# --------------------------------------------------------------------------- #
# The command line
# --------------------------------------------------------------------------- #
def test_a_still_menu_that_ends_takes_a_length() -> None:
    project, _title, main, other = two_menus()
    other.end_action = stop()
    apply_changes(project, Changes(lengths=[("", 30_000)]))
    assert (main.clip_duration_ms, other.clip_duration_ms) == (None, 30_000)
    with pytest.raises(QuickDiscError, match="ne s'anime pas"):
        apply_changes(project, Changes(lengths=[(main.name, 30_000)]))


# --------------------------------------------------------------------------- #
# The simulation
# --------------------------------------------------------------------------- #
def player(project: Project, menu: Menu) -> Player:
    played = Player(compile_project(project))
    played.show_menu(menu.id)
    return played


def test_the_end_key_of_a_menu_goes_where_the_menu_ends() -> None:
    project, title, main, other = two_menus()
    main.end_action = play(title, 2)
    other.end_action = to_menu()
    state = player(project, main).press(RemoteKey.END)
    assert state.screen is Screen.MOVIE and state.chapter == 2 and state.entered
    assert "Fin du menu" in state.message
    state = player(project, other).press(RemoteKey.END)
    assert state.screen is Screen.MENU and state.menu is not None
    assert state.menu.source_id == main.id
    main.end_action = stop()
    assert player(project, main).press(RemoteKey.END).screen is Screen.STOPPED


def test_the_end_key_does_nothing_in_a_menu_without_an_end() -> None:
    project, _title, main, _other = two_menus()
    played = player(project, main)
    before = played.state
    assert played.press(RemoteKey.END) is before


@pytest.mark.parametrize(("chosen", "expected"), [(None, 60_000), (30_000, 30_000)])
def test_keeping_the_music_keeps_when_the_end_of_the_template_comes(
    chosen: int | None, expected: int
) -> None:
    project, _title, main, _other = two_menus()
    main.music = MenuMusic(path=Path("theme.mp3"), duration_ms=200_000)
    template = get_template("gallery").build(video_format=project.disc.video_format)
    top = template.main_menu()
    assert top is not None
    top.end_action, top.clip_duration_ms = play(template.titles[0]), chosen
    result = restyle(project, template, RestyleChoices(keep_music=True))
    new = result.project.main_menu()
    assert new is not None and new.moves
    assert new.end_action is not None and new.clip_duration_ms == expected


@pytest.mark.parametrize("keep_music", [False, True])
def test_a_dropped_end_leaves_the_length_of_the_new_main_menu_alone(keep_music: bool) -> None:
    # the end showed a menu that the template has not: dropped, and no 60 s on a menu that moves
    project, _title, main, _other = two_menus()
    extras = Menu(name="Extras", resolution=main.resolution)
    project.add_menu(extras)
    main.end_action = to_menu(extras)
    template = get_template("gallery").build(video_format=project.disc.video_format)
    top = template.main_menu()
    assert top is not None
    top.music = MenuMusic(path=Path("theme.mp3"), duration_ms=30_000)
    result = restyle(project, template, RestyleChoices(keep_music=keep_music))
    new = result.project.main_menu()
    assert new is not None and new.moves
    assert (new.end_action, new.clip_duration_ms) == (None, None)
    assert main.name in result.lost_ends


@pytest.mark.parametrize(
    ("old_moves", "new_moves", "chosen", "expected"),
    [
        (False, False, None, None),
        (False, True, None, 60_000),
        (True, True, None, None),
        (True, False, None, 300_000),
        (False, True, 45_000, 45_000),
        (True, False, 45_000, 45_000),
    ],
)
def test_a_carried_end_comes_as_long_after_the_menu_appears(
    old_moves: bool, new_moves: bool, chosen: int | None, expected: int | None
) -> None:
    music = MenuMusic(path=Path("theme.mp3"), duration_ms=30_000)
    old = Menu(name="old", music=music if old_moves else None, clip_duration_ms=chosen)
    new = Menu(name="new", music=music if new_moves else None, clip_duration_ms=20_000)
    assert carried_length(old, new) == expected
