"""The project of the qualification disc made with ``--chapter-menus``
(``core/qualification_chapter_menus.py``): the two pages that take the place of the "Chapitres"
menu, the chapters that carry the labels of its buttons, what leads to the pages, and what is left
of the plain disc.

The judge is in ``test_qualification_chapter_menus_judge.py``, the tool and the sheet in
``test_qualification_chapter_menus_sheet.py``; what needs ffmpeg is in
``tests/integration/test_qualification_chapters.py``. Nothing here says what a player does with a
menu of several pages: none was tried (checklist U).
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pytest

from bdstyler.core import chapter_menus
from bdstyler.core import qualification as q
from bdstyler.core import qualification_chapter_menus as pages
from bdstyler.core.project_io import project_to_dict
from bdstyler.models import (
    FPS_25,
    ActionKind,
    AudioMode,
    Chapter,
    EncodingMode,
    Menu,
    MenuMusic,
    Project,
    Severity,
    VideoFormat,
)
from bdstyler.models.chapter_pages import ChapterPages, pages_of
from bdstyler.models.validation import validate_project

from .qualification_chapter_menus_support import project_of, sources_in
from .qualification_support import normalized, numbered

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "src" / "bdstyler" / "core" / "qualification_chapter_menus.py"


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return sources_in(tmp_path)


def labels(menu: Menu) -> list[str]:
    return [button.label for button in menu.buttons()]


def aims(project: Project) -> list[tuple[str, str | None]]:
    """Every action of the project that jumps to a menu: where it stands, and the menu it aims at
    (``None``: the main menu of the project)."""
    found: list[tuple[str, str | None]] = []
    if project.first_play.kind is ActionKind.JUMP_MENU:
        found.append(("first play", project.first_play.menu_id))
    for title in project.titles:
        if title.end_action.kind is ActionKind.JUMP_MENU:
            found.append((f"end of {title.name}", title.end_action.menu_id))
    for menu in project.menus:
        for button in menu.buttons():
            found += [
                (f"{menu.name}: {button.label}", action.menu_id)
                for action in button.actions
                if action.kind is ActionKind.JUMP_MENU
            ]
    return found


# --------------------------------------------------------------------------- #
# The two pages
# --------------------------------------------------------------------------- #
class TestThePages:
    def test_the_menus_are_the_main_menu_the_two_pages_and_the_languages(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        assert [menu.name for menu in project.menus] == [
            "Menu principal",
            "Page 1 — Film d'essai",
            "Page 2 — Film d'essai",
            "Langues (essais)",
        ]
        assert [menu.chapter_pages is not None for menu in project.menus] == [
            False, True, True, False
        ]  # fmt: skip
        assert project.top_menu_id == project.menus[pages.MAIN].id

    def test_the_two_pages_carry_the_marker_of_the_movie_and_of_their_grid(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        film = project.titles[0]
        assert pages_of(project, film.id) == project.menus[1:3]
        assert pages_of(project, project.titles[1].id) == []
        for page in project.menus[1:3]:
            assert page.chapter_pages == ChapterPages(title_id=film.id, columns=2, rows=1)
        assert (pages.COLUMNS, pages.ROWS, pages.PER_PAGE) == (2, 1, 2)

    @pytest.mark.parametrize("spec", [q.FULL, q.QUICK], ids=["full", "quick"])
    def test_the_chapters_are_named_like_the_buttons_of_the_menu_made_by_hand(
        self, sources: q.QualificationSources, spec: q.QualificationSpec
    ) -> None:
        film = project_of(sources, spec=spec).titles[0]
        chapters = film.sorted_chapters()
        assert [chapter.time_ms // 1000 for chapter in chapters] == list(spec.film_chapters)
        wanted = [q.chapter_label(n, start) for n, start in enumerate(spec.film_chapters, 1)]
        assert [chapter.name for chapter in chapters] == wanted
        by_hand = labels(project_of(sources, spec=spec, configured=False).menus[1])[:4]
        assert [chapter.name for chapter in chapters] == by_hand  # the labels it replaces

    def test_the_full_disc_is_chapter_k_with_its_minute(
        self, sources: q.QualificationSources
    ) -> None:
        film = project_of(sources).titles[0]
        assert [chapter.name for chapter in film.sorted_chapters()] == [
            "Chapitre 1 · 0:00",
            "Chapitre 2 · 1:00",
            "Chapitre 3 · 2:00",
            "Chapitre 4 · 3:00",
        ]

    def test_a_page_has_the_chapters_then_the_buttons_that_the_sheet_says(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        assert labels(project.menus[1]) == [
            "Chapitre 1 · 0:00",
            "Chapitre 2 · 1:00",
            "Retour",
            "Suivant",
        ]
        assert labels(project.menus[2]) == [
            "Chapitre 3 · 2:00",
            "Chapitre 4 · 3:00",
            "Précédent",
            "Retour",
        ]

    @pytest.mark.parametrize("spec", [q.FULL, q.QUICK], ids=["full", "quick"])
    def test_no_label_is_cut_the_pages_say_what_the_sheet_says(
        self, sources: q.QualificationSources, spec: q.QualificationSpec
    ) -> None:
        project = project_of(sources, spec=spec)
        wanted = pages.wanted_pages(spec)
        assert [labels(menu) for menu in project.menus[1:3]] == wanted
        assert not any("…" in label for menu in project.menus[1:3] for label in labels(menu))

    def test_the_two_chapters_of_a_page_stand_side_by_side_and_the_others_under_them(
        self, sources: q.QualificationSources
    ) -> None:
        for page in project_of(sources).menus[1:3]:
            first, second, *rest = page.buttons()
            assert first.rect.y == second.rect.y
            assert first.rect.x + first.rect.width <= second.rect.x  # side by side, not over
            assert first.rect.width == second.rect.width
            for button in rest:
                assert button.rect.y >= first.rect.y + first.rect.height
            assert len({(b.rect.x, b.rect.y) for b in page.buttons()}) == 4  # none over another

    def test_the_chapter_buttons_play_the_chapter_of_their_label(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        film = project.titles[0]
        for page, first in ((project.menus[1], 1), (project.menus[2], 3)):
            for place, button in enumerate(page.buttons()[:2]):
                (action,) = button.actions
                assert action.kind is ActionKind.PLAY_CHAPTER
                assert (action.title_id, action.chapter_number) == (film.id, first + place)

    def test_retour_of_each_page_leads_to_the_main_menu_and_the_others_to_the_other_page(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        main, one, two, _ = project.menus
        aimed = {
            (menu.name, button.label): action.menu_id
            for menu in (one, two)
            for button in menu.buttons()
            for action in button.actions
            if action.kind is ActionKind.JUMP_MENU
        }
        # None is the main menu of the project, which is the first of the menus (the top menu)
        assert aimed == {
            (one.name, "Retour"): None,
            (one.name, "Suivant"): two.id,
            (two.name, "Précédent"): one.id,
            (two.name, "Retour"): None,
        }
        assert project.top_menu_id == main.id


# --------------------------------------------------------------------------- #
# What leads to the pages
# --------------------------------------------------------------------------- #
class TestWhatLeadsToThem:
    def test_the_chapters_button_of_the_main_menu_leads_to_the_first_page(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        (button,) = (b for b in project.menus[0].buttons() if b.label == "Chapitres")
        (action,) = button.actions
        assert (action.kind, action.menu_id) == (ActionKind.JUMP_MENU, project.menus[1].id)

    def test_the_end_of_the_bonus_leads_to_the_first_page_and_the_movie_to_the_main_menu(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        film, bonus = project.titles
        assert bonus.end_action.kind is ActionKind.JUMP_MENU
        assert bonus.end_action.menu_id == project.menus[1].id
        assert film.end_action.kind is ActionKind.JUMP_MENU
        assert film.end_action.menu_id in (None, project.menus[0].id)  # None: the main menu

    def test_nothing_aims_at_the_menu_that_was_replaced(
        self, sources: q.QualificationSources
    ) -> None:
        plain = project_of(sources, configured=False)
        old = plain.menus[1].id
        assert sum(menu_id == old for _, menu_id in aims(plain)) == 2  # the button, the bonus
        project = project_of(sources)
        ids = {menu.id for menu in project.menus}
        assert all(menu_id in ids for _, menu_id in aims(project) if menu_id is not None)
        assert sorted(
            where for where, menu_id in aims(project) if menu_id == project.menus[1].id
        ) == [
            "Menu principal: Chapitres",
            "Page 2 — Film d'essai: Précédent",
            "end of Bonus",
        ]

    def test_the_second_page_is_led_to_by_suivant_alone(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        assert [where for where, menu_id in aims(project) if menu_id == project.menus[2].id] == [
            "Page 1 — Film d'essai: Suivant"
        ]

    def test_the_project_has_no_error(self, sources: q.QualificationSources) -> None:
        errors = [
            issue
            for issue in validate_project(project_of(sources))
            if issue.severity is Severity.ERROR
        ]
        assert errors == []


# --------------------------------------------------------------------------- #
# What is left as it was
# --------------------------------------------------------------------------- #
def parts(project: Project) -> dict[str, Any]:
    found: dict[str, Any] = project_to_dict(project)["project"]
    return found


class TestWhatIsLeftAsItWas:
    def test_the_main_menu_the_languages_and_the_bonus_are_what_they_were(
        self, sources: q.QualificationSources
    ) -> None:
        plain, project = project_of(sources, configured=False), project_of(sources)
        for old, new in ((0, 0), (2, 3)):
            assert numbered(parts(plain)["menus"][old]) == numbered(parts(project)["menus"][new])
        assert numbered(parts(plain)["titles"][1]) == numbered(parts(project)["titles"][1])

    def test_the_movie_has_the_same_chapters_at_the_same_times(
        self, sources: q.QualificationSources
    ) -> None:
        plain, project = project_of(sources, configured=False), project_of(sources)
        times = [[c.time_ms for c in title.sorted_chapters()] for title in project.titles]
        assert times == [[c.time_ms for c in title.sorted_chapters()] for title in plain.titles]
        old = parts(plain)["titles"][0]
        new = parts(project)["titles"][0]
        for chapter in (*old["chapters"], *new["chapters"]):
            chapter["name"] = ""  # the names are the only thing that the option changes of them
        assert numbered(old) == numbered(new)

    def test_the_disc_made_without_the_option_is_the_disc_it_always_was(
        self, sources: q.QualificationSources
    ) -> None:
        """Nothing of the new variant is in a project that is not made with it, whatever was made
        before in the same process (the first and the last of three builds are the same)."""
        before = normalized(project_of(sources, configured=False))
        project_of(sources)  # a disc of pages, made in between
        project = project_of(sources, configured=False)
        assert normalized(project) == before
        assert [menu.name for menu in project.menus] == [
            "Menu principal",
            "Chapitres",
            "Langues (essais)",
        ]
        assert all(menu.chapter_pages is None for menu in project.menus)
        assert [c.name for c in project.titles[0].sorted_chapters()] == [
            f"Chapitre {n}" for n in range(1, 5)
        ]

    def test_two_discs_made_the_same_way_are_the_same(
        self, sources: q.QualificationSources
    ) -> None:
        assert normalized(project_of(sources)) == normalized(project_of(sources))
        assert normalized(project_of(sources, spec=q.QUICK)) == normalized(
            project_of(sources, spec=q.QUICK)
        )

    def test_the_pages_are_laid_out_with_the_estimate_and_not_with_a_font(
        self, sources: q.QualificationSources, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The same pages on every machine: the generator is given its own estimate of the width
        of a text (``measure=estimated_width``), never the measure of a font of the machine."""
        found: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
        real = pages.chapter_pages

        def spy(*args: Any, **kwargs: Any) -> list[Menu]:
            found.append((args, kwargs))
            return real(*args, **kwargs)

        monkeypatch.setattr(pages, "chapter_pages", spy)
        project_of(sources)
        ((args, kwargs),) = found
        assert kwargs == {"measure": chapter_menus.estimated_width}
        assert args[2] == chapter_menus.ChapterMenuOptions(columns=2, rows=1)

    def test_the_core_module_is_pure_data(self) -> None:
        names: set[str] = set()
        for node in ast.walk(ast.parse(CORE.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                names.add(node.module)
        assert not {n for n in names if "PySide6" in n or n.startswith("bdstyler.gui")}
        assert not {n for n in names if n.startswith(("subprocess", "bdmvkit", "bdstyler.raster"))}
        assert len(CORE.read_text(encoding="utf-8").splitlines()) < 600


# --------------------------------------------------------------------------- #
# Any other project is refused
# --------------------------------------------------------------------------- #
def music(project: Project) -> None:
    project.menus[0].music = MenuMusic(path=Path("musique.flac"), duration_ms=1000)


def other_format(project: Project) -> None:
    project.disc.video_format = VideoFormat.HD_720


def other_rate(project: Project) -> None:
    project.disc.frame_rate = FPS_25


def loudness(project: Project) -> None:
    project.disc.normalize_loudness = True


def box(project: Project) -> None:
    project.disc.subtitle_box = True


def copied(project: Project) -> None:
    project.titles[1].encoding = EncodingMode.REMUX


def kept(project: Project) -> None:
    project.titles[0].audio_tracks[0].audio_mode = AudioMode.KEEP


def one_title(project: Project) -> None:
    project.titles.pop()


def no_languages(project: Project) -> None:
    project.menus.pop()


def renamed(project: Project) -> None:
    project.menus[1].name = "Chapitres de l'autre"


def three_chapters(project: Project) -> None:
    project.titles[0].chapters.pop()


def six_chapters(project: Project) -> None:
    project.titles[0].chapters += [Chapter(time_ms=200_000), Chapter(time_ms=210_000)]


REFUSED_PROJECTS = [
    music,
    other_format,
    other_rate,
    loudness,
    box,
    copied,
    kept,
    one_title,
    no_languages,
    renamed,
    three_chapters,
    six_chapters,
]


class TestAnyOtherProjectIsRefused:
    @pytest.mark.parametrize("change", REFUSED_PROJECTS, ids=lambda change: change.__name__)
    def test_a_project_that_is_not_the_plain_disc_is_refused_and_left_as_it_was(
        self, sources: q.QualificationSources, change: Any
    ) -> None:
        project = project_of(sources, configured=False)
        change(project)
        before = normalized(project)
        with pytest.raises(ValueError, match="plain disc of the tool"):
            pages.configure(project)
        assert normalized(project) == before

    def test_the_disc_that_has_its_pages_is_refused_again(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        before = normalized(project)
        with pytest.raises(ValueError, match="tried alone"):
            pages.configure(project)
        assert normalized(project) == before

    def test_the_plain_disc_is_accepted(self, sources: q.QualificationSources) -> None:
        pages.configure(project_of(sources, configured=False))
        pages.configure(project_of(sources, spec=q.QUICK, configured=False))
