"""The project of the qualification disc made with ``--thumbnails``
(``core/qualification_thumbnails.py``): which five buttons show a video, at what instant, how the
project holds it, and where the box of a picture is, pinned to the geometry of the application.

The judge is in ``test_qualification_thumbnails_judge.py``, the tool and the sheet in
``test_qualification_thumbnails_sheet.py``; what needs ffmpeg is in
``tests/integration/test_qualification_thumbnails.py``. Nothing here says what a player does with a
picture burned in a menu and a hole in a button: none was tried (checklist T).
"""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path

import pytest

from bdstyler.core import qualification as q
from bdstyler.core import qualification_thumbnails as shots
from bdstyler.core.thumbnail_area import layout_of, thumbnail_layout
from bdstyler.core.thumbnails import thumbnail_warnings, wanted_thumbnails
from bdstyler.models import (
    AudioMode,
    ButtonState,
    ButtonStyle,
    EncodingMode,
    FontStyle,
    Project,
    VideoFormat,
)

from .qualification_support import normalized
from .qualification_thumbnails_support import project_of, sources_in

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "src" / "bdstyler" / "core" / "qualification_thumbnails.py"


@pytest.fixture
def sources(tmp_path: Path) -> q.QualificationSources:
    return sources_in(tmp_path)


def shown(project: Project) -> list[tuple[int, int]]:
    """The (menu, position) of the buttons of the project that show a video."""
    return [
        (number, place)
        for number, menu in enumerate(project.menus)
        for place, button in enumerate(menu.buttons())
        if button.thumbnail_title_id is not None
    ]


# --------------------------------------------------------------------------- #
# The five buttons
# --------------------------------------------------------------------------- #
class TestTheRoster:
    def test_five_buttons_show_a_video_the_four_chapters_and_the_bonus(self) -> None:
        wanted = (
            shots.Spot(1, 0, "film", 1),
            shots.Spot(1, 1, "film", 2),
            shots.Spot(1, 2, "film", 3),
            shots.Spot(1, 3, "film", 4),
            shots.Spot(0, 3, "bonus", None),
        )
        assert wanted == shots.SPOTS
        assert (shots.MAIN, shots.CHAPTERS) == (0, 1)
        assert shots.BUTTONS == {0: 6, 1: 5}

    def test_the_instant_is_a_second_into_the_chapter_and_five_into_the_bonus(self) -> None:
        quick = [shots.instant_s(spot, q.QUICK.film_chapters) for spot in shots.SPOTS]
        assert quick == [1, 11, 21, 31, 5]
        full = [shots.instant_s(spot, q.FULL.film_chapters) for spot in shots.SPOTS]
        assert full == [1, 61, 121, 181, 5]
        assert (shots.AFTER_START_S, shots.BONUS_S) == (1, 5)

    def test_every_instant_is_inside_its_chapter_and_its_video(self) -> None:
        for spec, film_end, bonus_end in ((q.QUICK, 40, 20), (q.FULL, 240, 185)):
            starts = [*spec.film_chapters, film_end]
            for spot in shots.SPOTS[:4]:
                at = shots.instant_s(spot, spec.film_chapters)
                assert starts[spot.chapter - 1] < at < starts[spot.chapter]  # type: ignore[operator]
            assert 0 < shots.instant_s(shots.SPOTS[4], spec.film_chapters) < bonus_end

    def test_the_bands_are_four_far_apart_colors_one_for_each_chapter(self) -> None:
        assert len(shots.BAND_COLOURS) == len(q.QUICK.film_chapters) == len(q.FULL.film_chapters)
        assert len(set(shots.BAND_COLOURS)) == 4
        for left in range(4):
            for right in range(left + 1, 4):
                gap = sum(
                    abs(a - b)
                    for a, b in zip(
                        shots.BAND_COLOURS[left], shots.BAND_COLOURS[right], strict=True
                    )
                )
                assert gap / 3 >= 2 * shots.APART, (left, right)  # far over what the judge asks

    def test_the_band_holds_the_strip_that_a_button_shows(self) -> None:
        """The strip is the middle of the picture, covered: 63 rows of the box over 604 columns
        of 1920, that is 200 rows of 1080 around row 540."""
        width, height = shots.BOX_SIZE
        rows = height * 1920 / width
        first, last = 540 - rows / 2, 540 + rows / 2
        top, extent = shots.BAND_ROWS
        assert top <= first and last <= top + extent <= 1080


class TestConfigure:
    def test_it_makes_the_five_buttons_show_their_video_and_no_other(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        assert shown(project) == [(0, 3), (1, 0), (1, 1), (1, 2), (1, 3)]
        film, bonus = project.titles
        main = project.menus[0].buttons()
        chapters = project.menus[1].buttons()
        assert main[3].thumbnail_title_id == bonus.id and main[3].thumbnail_time_ms == 5000
        for place, seconds in enumerate((1, 61, 121, 181)):  # the media of these tests: 4 minutes
            assert chapters[place].thumbnail_title_id == film.id
            assert chapters[place].thumbnail_time_ms == 1000 * seconds
        assert chapters[4].label == "Retour au menu" and chapters[4].thumbnail_title_id is None

    def test_the_instant_follows_the_chapters_of_the_movie_of_the_project(
        self, sources: q.QualificationSources
    ) -> None:
        project = project_of(sources)
        starts = [chapter.time_ms // 1000 for chapter in project.titles[0].chapters]
        assert starts == list(q.FULL.film_chapters)
        expected = [shots.instant_s(spot, starts) for spot in shots.SPOTS]
        found = [
            project.menus[spot.menu].buttons()[spot.button].thumbnail_time_ms // 1000
            for spot in shots.SPOTS
        ]
        assert found == expected

    def test_the_five_labels_are_smaller_so_that_they_stand_under_the_picture(
        self, sources: q.QualificationSources
    ) -> None:
        plain = project_of(sources, configured=False)
        project = project_of(sources)
        assert shots.LABEL_SIZE == 28
        for menu, before in zip(project.menus, plain.menus, strict=True):
            for button, old in zip(menu.buttons(), before.buttons(), strict=True):
                if button.thumbnail_title_id is None:
                    assert button.font == old.font, button.label
                else:
                    assert button.font == FontStyle(**{**old.font.__dict__, "size": 28})
                    assert button.font.bold == old.font.bold

    def test_nothing_else_of_the_project_changes(self, sources: q.QualificationSources) -> None:
        """The disc is the plain one: with the five buttons given back what they had, the project
        is the plain project, to the last field."""
        configured = project_of(sources)
        plain = project_of(sources, configured=False)
        for menu, before in zip(configured.menus, plain.menus, strict=True):
            for button, old in zip(menu.buttons(), before.buttons(), strict=True):
                button.thumbnail_title_id, button.thumbnail_time_ms = None, 0
                button.font = old.font
        assert normalized(configured) == normalized(plain)

    def test_the_project_without_it_has_no_video_in_any_button(
        self, sources: q.QualificationSources
    ) -> None:
        plain = project_of(sources, configured=False)
        assert shown(plain) == []
        assert thumbnail_warnings(plain) == ()
        assert all(layout_of(button) is None for menu in plain.menus for button in menu.buttons())

    def test_the_compilation_announces_the_experiment_once(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        (tmp_path / "film.mkv").write_bytes(b"x")
        (tmp_path / "bonus.mkv").write_bytes(b"x")
        project = project_of(sources)
        said = thumbnail_warnings(project)
        assert len(said) == 1 and "expérimentale" in said[0]
        asked = wanted_thumbnails(project)
        assert [(request.menu_id, request.button_id) for request in asked] == [
            (project.menus[spot.menu].id, project.menus[spot.menu].buttons()[spot.button].id)
            for spot in sorted(shots.SPOTS, key=lambda spot: spot.menu)
        ]

    def test_each_picture_is_asked_for_in_the_size_of_the_box(
        self, sources: q.QualificationSources, tmp_path: Path
    ) -> None:
        (tmp_path / "film.mkv").write_bytes(b"x")
        (tmp_path / "bonus.mkv").write_bytes(b"x")
        for request in wanted_thumbnails(project_of(sources)):
            assert (request.key.width, request.key.height) == shots.BOX_SIZE

    @pytest.mark.parametrize("spot", shots.SPOTS)
    def test_the_box_of_each_button_is_the_one_the_judge_looks_in(
        self, sources: q.QualificationSources, spot: shots.Spot
    ) -> None:
        button = project_of(sources).menus[spot.menu].buttons()[spot.button]
        layout = layout_of(button)
        assert layout is not None
        assert layout.box == shots.BOX and layout.size == shots.BOX_SIZE
        assert (button.rect.width, button.rect.height) == shots.SIZE


class TestRefusals:
    """The project is the plain disc: anything else is refused, with one sentence, and unchanged."""

    @staticmethod
    def plain(sources: q.QualificationSources) -> Project:
        return project_of(sources, configured=False)

    def refused(self, project: Project, match: str) -> None:
        before = normalized(project)
        with pytest.raises(ValueError, match=match):
            shots.configure(project)
        assert normalized(project) == before
        assert shown(project) == []

    def test_a_project_with_a_music_in_the_main_menu(self, sources: q.QualificationSources) -> None:
        project = self.plain(sources)
        project.menus[0].music = Path("musique.wav")
        self.refused(project, "does not go with")

    def test_a_disc_of_another_video_format(self, sources: q.QualificationSources) -> None:
        project = self.plain(sources)
        project.disc.video_format = VideoFormat.HD_720
        self.refused(project, "does not go with")

    def test_a_loudness_setting_or_a_subtitle_box(self, sources: q.QualificationSources) -> None:
        project = self.plain(sources)
        project.disc.normalize_loudness = True
        self.refused(project, "does not go with")
        project = self.plain(sources)
        project.disc.subtitle_box = True
        self.refused(project, "does not go with")

    def test_a_copy_or_a_kept_sound(self, sources: q.QualificationSources) -> None:
        project = self.plain(sources)
        project.titles[1].encoding = EncodingMode.REMUX
        self.refused(project, "does not go with")
        project = self.plain(sources)
        project.titles[0].audio_tracks[0].audio_mode = AudioMode.KEEP
        self.refused(project, "does not go with")

    def test_a_movie_with_other_subtitle_tracks(self, sources: q.QualificationSources) -> None:
        project = self.plain(sources)
        project.titles[0].subtitle_tracks.pop()
        self.refused(project, "does not go with")

    def test_one_title_only(self, sources: q.QualificationSources) -> None:
        project = self.plain(sources)
        project.titles.pop()
        self.refused(project, "does not go with")

    def test_menus_that_are_not_the_tools(self, sources: q.QualificationSources) -> None:
        project = self.plain(sources)
        last = project.menus[1].buttons()[4]
        last.rect = replace(last.rect, width=600)
        self.refused(project, "needs menus of 6 and 5 buttons of 620 × 110")
        project = self.plain(sources)
        project.menus[0].elements.remove(project.menus[0].buttons()[5])
        self.refused(project, "needs menus of 6 and 5 buttons of 620 × 110")

    def test_a_movie_with_fewer_than_four_chapters(self, sources: q.QualificationSources) -> None:
        project = self.plain(sources)
        del project.titles[0].chapters[3:]
        self.refused(project, "the four chapters")


# --------------------------------------------------------------------------- #
# The geometry that the judge writes out
# --------------------------------------------------------------------------- #
class TestTheBoxIsThatOfTheApplication:
    def test_the_box_is_the_top_part_of_the_content_of_a_default_button(self) -> None:
        layout = thumbnail_layout(*shots.SIZE, ButtonStyle())
        assert layout.box == shots.BOX == (8, 4, 612, 67)
        assert layout.size == shots.BOX_SIZE == (604, 63)

    def test_the_corner_leaves_the_border_of_a_thick_state_its_place(self) -> None:
        """A border of 4 pixels and a radius of 12: the inner outline is a corner of radius 8 that
        begins at 4 pixels in; the box (8, 4) comes into it, and nothing farther than 8 pixels."""
        style = ButtonStyle()
        thickest = max(style.for_state(state).border_width for state in ButtonState)
        inner = style.corner_radius - thickest
        assert thickest == 4 and inner == 8
        assert inner == shots.CORNER  # the arc ends 8 pixels from the corner of the box

    def test_the_label_stands_under_the_picture_with_room_for_its_text(self) -> None:
        layout = thumbnail_layout(*shots.SIZE, ButtonStyle())
        room = layout.label.bottom - layout.label_top
        assert room >= 34  # 35 px: a text of 28 px has its line
        assert room >= shots.LABEL_SIZE


class TestTheModuleIsPure:
    #: What the judge must not import: Qt, a process, the writer, the generator and the code of
    #: the application that it judges (the geometry is written out in it, and pinned above).
    PREFIXES = (
        "PySide6",
        "subprocess",
        "bdmvkit",
        "bdstyler.gui",
        "bdstyler.bdmv",
        "bdstyler.raster",
        "bdstyler.encoders",
    )
    NAMES = (
        "bdstyler.core.qualification",
        "bdstyler.core.pipeline",
        "bdstyler.core.thumbnails",
        "bdstyler.core.thumbnail_area",
    )

    def test_it_imports_neither_qt_nor_a_process_nor_the_writer_nor_the_generator(self) -> None:
        names: set[str] = set()
        for node in ast.walk(ast.parse(CORE.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                names |= {node.module, *(f"{node.module}.{a.name}" for a in node.names)}
        found = {n for n in names if n.startswith(self.PREFIXES) or n in self.NAMES}
        assert not found, found
        assert "bdstyler.core.qualification_buttons" in names  # the one judge that it shares

    def test_it_is_short_enough_to_read(self) -> None:
        assert len(CORE.read_text(encoding="utf-8").splitlines()) < 500
