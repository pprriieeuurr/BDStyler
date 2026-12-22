"""Changing the video format of the disc and converting a menu, as undoable operations: the
format, the rate and the menus move together, and in one undo step.
"""

from __future__ import annotations

import copy

import pytest

from bdstyler import i18n
from bdstyler.core.disc_choices import setting
from bdstyler.gui import operations as ops
from bdstyler.gui.document import ProjectDocument
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Guide,
    GuideOrientation,
    Menu,
    MenuResolution,
    Project,
    Rect,
    VideoFormat,
)


def main_menu(doc: ProjectDocument) -> Menu:
    return doc.project.menus[0]


def inside(menu: Menu) -> bool:
    """Whether every element of ``menu`` is inside its plane."""
    width, height = menu.size
    return all(
        element.rect.x >= 0
        and element.rect.y >= 0
        and element.rect.x + element.rect.width <= width
        and element.rect.y + element.rect.height <= height
        for element in menu.elements
    )


class Spy:
    """Every moment a signal of the document is told, whether the menus were still consistent."""

    def __init__(self, doc: ProjectDocument) -> None:
        self.doc, self.heard, self.outside = doc, 0, 0
        for signal in (doc.menuChanged, doc.elementChanged, doc.guidesChanged):
            signal.connect(self._heard)

    def _heard(self, menu_id: str, *_: str) -> None:
        self.heard += 1
        self.outside += not inside(self.doc.require_menu(menu_id))


@pytest.fixture
def at_25(sample_project: Project) -> Project:
    """The sample project as a 1080 disc at 25 pictures a second, with rulers on its main menu."""
    sample_project.disc.frame_rate = FPS_25
    first = sample_project.menus[0]
    first.guides[:] = [
        Guide(GuideOrientation.VERTICAL, 960),
        Guide(GuideOrientation.HORIZONTAL, 540),
    ]
    return sample_project


class TestChangingTheFormat:
    def test_the_format_the_rate_and_every_menu_follow(self, at_25: Project) -> None:
        doc = ProjectDocument(at_25)
        change = ops.set_video_format(doc, VideoFormat.HD_720)
        disc = doc.project.disc
        assert change is not None and change.video_format is VideoFormat.HD_720
        assert (disc.video_format, disc.frame_rate) == (VideoFormat.HD_720, FPS_50)  # 25 -> 50
        assert [m.resolution for m in doc.project.menus] == [MenuResolution.HD_720] * 2
        play = main_menu(doc).get_button("btn-play")
        assert play is not None and play.rect == Rect(107, 267, 320, 60)  # 160, 400, 480, 90 by 2/3
        assert [(g.orientation, g.position) for g in main_menu(doc).guides] == [
            (GuideOrientation.VERTICAL, 640),
            (GuideOrientation.HORIZONTAL, 360),
        ]

    def test_it_is_one_undo_step_that_gives_everything_back(self, at_25: Project) -> None:
        doc = ProjectDocument(at_25)
        before = copy.deepcopy(doc.project)
        assert ops.set_video_format(doc, VideoFormat.HD_720) is not None
        after = copy.deepcopy(doc.project)
        assert after != before
        assert doc.undo_stack.count() == 1  # a format, a rate, two menus, a dozen elements, rulers
        doc.undo_stack.undo()
        assert doc.project == before  # the format, the rate, the sizes, the rectangles, the rulers
        assert not doc.undo_stack.canUndo()
        doc.undo_stack.redo()
        assert doc.project == after

    def test_the_other_way_is_one_step_too(self, at_25: Project) -> None:
        doc = ProjectDocument(at_25)
        ops.set_video_format(doc, VideoFormat.HD_720)
        doc.project.disc.frame_rate = FPS_59_94  # chosen in the list of a 720 disc
        changed = copy.deepcopy(doc.project)
        change = ops.set_video_format(doc, VideoFormat.HD_1080)
        assert change is not None and doc.project.disc.frame_rate == FPS_29_97  # 59.94 -> 29.97
        assert [m.resolution for m in doc.project.menus] == [MenuResolution.HD_1080] * 2
        assert doc.undo_stack.count() == 2  # the first change, this one
        doc.undo_stack.undo()
        assert doc.project == changed
        assert doc.undo_stack.undoText() == setting("video_format").heading

    def test_a_rate_that_the_format_has_is_kept(self, sample_project: Project) -> None:
        doc = ProjectDocument(sample_project)  # 23.976 exists on both
        change = ops.set_video_format(doc, VideoFormat.HD_720)
        assert change is not None and change.frame_rate is None
        assert doc.project.disc.frame_rate == FPS_23_976

    def test_a_disc_of_that_format_records_nothing(self, at_25: Project) -> None:
        doc = ProjectDocument(at_25)
        assert ops.set_video_format(doc, VideoFormat.HD_1080) is None
        assert doc.undo_stack.count() == 0 and not doc.is_modified
        ops.set_video_format(doc, VideoFormat.HD_720)
        assert ops.set_video_format(doc, VideoFormat.HD_720) is None
        assert doc.undo_stack.count() == 1

    def test_the_number_of_steps_does_not_depend_on_the_menus(self, at_25: Project) -> None:
        for number in range(4):  # six menus
            at_25.add_menu(Menu(name=f"Autre {number}"))
        doc = ProjectDocument(at_25)
        ops.set_video_format(doc, VideoFormat.HD_720)
        assert doc.undo_stack.count() == 1
        doc.undo_stack.undo()
        assert {m.resolution for m in doc.project.menus} == {MenuResolution.HD_1080}

    def test_a_menu_that_is_already_the_size_of_the_format_is_left_alone(
        self, at_25: Project
    ) -> None:
        other = at_25.menus[1]
        other.resolution = MenuResolution.HD_720  # a menu made for it, in 720 coordinates
        for element in other.elements:
            assert element.rect.x + element.rect.width <= 1280
        before = copy.deepcopy(other)
        doc = ProjectDocument(at_25)
        change = ops.set_video_format(doc, VideoFormat.HD_720)
        assert change is not None and [c.menu_id for c in change.conversions] == [main_menu(doc).id]
        assert doc.project.menus[1] == before

    def test_the_pop_up_menus_of_the_titles_follow_in_the_same_step(self, at_25: Project) -> None:
        doc = ProjectDocument(at_25)
        film = at_25.titles[0]
        ops.add_popup(doc, film.id)
        popup = film.popup
        assert popup is not None and popup.size == (1920, 1080)
        before = copy.deepcopy(doc.project)
        spy = Spy(doc)
        change = ops.set_video_format(doc, VideoFormat.HD_720)
        assert change is not None and popup.size == (1280, 720)
        assert inside(popup) and spy.outside == 0
        assert ops.describe_format_change(change) == (
            "Disque en 1280 × 720, 3 menus convertis, cadence 50 i/s."
        )
        assert doc.undo_stack.count() == 2  # making it, and this one step
        doc.undo_stack.undo()
        assert doc.project == before
        doc.undo_stack.redo()
        assert popup.size == (1280, 720)

    def test_no_moment_leaves_an_element_outside_its_menu(self, at_25: Project) -> None:
        # a button that fills the plane, and one at its far corner: where rounding would show
        first = at_25.menus[0]
        first.get_button("btn-play").rect = Rect(0, 0, 1920, 1080)  # type: ignore[union-attr]
        first.get_button("btn-extras").rect = Rect(1440, 990, 480, 90)  # type: ignore[union-attr]
        doc = ProjectDocument(at_25)
        spy = Spy(doc)
        ops.set_video_format(doc, VideoFormat.HD_720)
        assert spy.heard > 10 and spy.outside == 0  # shrinking: the elements move first
        doc.undo_stack.undo()
        assert spy.outside == 0  # undoing: the menu is back before the elements are
        doc.undo_stack.redo()
        ops.set_video_format(doc, VideoFormat.HD_1080)
        assert spy.outside == 0  # growing: the menu grows first
        doc.undo_stack.undo()
        assert spy.outside == 0

    def test_the_rulers_are_a_command_of_their_own_that_moves_no_thumbnail(
        self, at_25: Project
    ) -> None:
        doc = ProjectDocument(at_25)
        menu_id = main_menu(doc).id
        told: list[str] = []
        doc.guidesChanged.connect(lambda each: told.append(each))
        ops.set_video_format(doc, VideoFormat.HD_720)
        assert told == [menu_id]
        doc.undo_stack.undo()
        assert told == [menu_id, menu_id]
        assert [g.position for g in main_menu(doc).guides] == [960, 540]

    def test_the_text_of_the_step_is_in_the_language_of_the_interface(
        self, at_25: Project, language: None
    ) -> None:
        doc = ProjectDocument(at_25)
        i18n.install("en")
        ops.set_video_format(doc, VideoFormat.HD_720)
        assert doc.undo_stack.undoText() == "Video format"


class TestWhatItSays:
    def test_it_says_the_format_the_menus_and_the_rate(self, at_25: Project) -> None:
        doc = ProjectDocument(at_25)
        change = ops.set_video_format(doc, VideoFormat.HD_720)
        assert change is not None
        assert ops.describe_format_change(change) == (
            "Disque en 1280 × 720, 2 menus convertis, cadence 50 i/s."
        )

    def test_one_menu_and_no_new_rate(self, sample_project: Project) -> None:
        sample_project.menus[1].resolution = MenuResolution.HD_720
        change = ops.set_video_format(ProjectDocument(sample_project), VideoFormat.HD_720)
        assert change is not None
        assert ops.describe_format_change(change) == "Disque en 1280 × 720, 1 menu converti."

    def test_a_disc_without_menu_to_convert(self, sample_project: Project) -> None:
        sample_project.menus.clear()
        change = ops.set_video_format(ProjectDocument(sample_project), VideoFormat.HD_720)
        assert change is not None and ops.describe_format_change(change) == "Disque en 1280 × 720."

    def test_it_is_in_the_language_of_the_interface(self, at_25: Project, language: None) -> None:
        i18n.install("en")
        change = ops.set_video_format(ProjectDocument(at_25), VideoFormat.HD_720)
        assert change is not None
        assert ops.describe_format_change(change) == (
            "Disc at 1280 × 720, 2 menus converted, frame rate 50 fps."
        )


class TestConvertingAMenu:
    def test_a_menu_takes_the_size_of_the_disc_in_one_step(self, sample_project: Project) -> None:
        sample_project.disc.video_format = VideoFormat.HD_720  # a project of another disc
        doc = ProjectDocument(sample_project)
        before = copy.deepcopy(doc.project)
        menu_id = main_menu(doc).id
        assert ops.convert_menu(doc, menu_id)
        assert main_menu(doc).resolution is MenuResolution.HD_720
        assert doc.project.menus[1].resolution is MenuResolution.HD_1080  # the others: not asked
        assert doc.undo_stack.count() == 1
        assert doc.undo_stack.undoText() == "Convertir au format du disque"
        doc.undo_stack.undo()
        assert doc.project == before

    def test_a_menu_of_the_size_of_the_disc_records_nothing(self, sample_project: Project) -> None:
        doc = ProjectDocument(sample_project)
        assert not ops.convert_menu(doc, main_menu(doc).id)
        assert doc.undo_stack.count() == 0 and not doc.is_modified

    def test_an_unknown_menu_is_refused(self, doc: ProjectDocument) -> None:
        with pytest.raises(KeyError):
            ops.convert_menu(doc, "nulle-part")
        assert doc.undo_stack.count() == 0

    def test_a_menu_goes_up_to_1080_with_its_elements_inside(self, sample_project: Project) -> None:
        menu = sample_project.menus[0]
        doc = ProjectDocument(sample_project)
        ops.set_video_format(doc, VideoFormat.HD_720)
        doc.project.disc.video_format = VideoFormat.HD_1080  # the disc alone goes back
        assert menu.resolution is MenuResolution.HD_720
        spy = Spy(doc)
        assert ops.convert_menu(doc, menu.id)
        assert menu.resolution is MenuResolution.HD_1080 and inside(menu) and spy.outside == 0
        play = menu.get_button("btn-play")
        assert play is not None and abs(play.rect.width - 480) <= 2  # 480 -> 320 -> 480

    def test_a_pop_up_menu_is_converted_alone_too(self, sample_project: Project) -> None:
        doc = ProjectDocument(sample_project)
        film = sample_project.titles[0]
        ops.add_popup(doc, film.id)
        doc.project.disc.video_format = VideoFormat.HD_720  # a project of another disc
        popup = film.popup
        assert popup is not None and ops.convert_menu(doc, popup.id)
        assert popup.size == (1280, 720) and inside(popup)
        assert main_menu(doc).size == (1920, 1080)  # the others: not asked
        doc.undo_stack.undo()
        assert popup.size == (1920, 1080)

    def test_the_text_is_in_the_language_of_the_interface(
        self, sample_project: Project, language: None
    ) -> None:
        sample_project.disc.video_format = VideoFormat.HD_720
        doc = ProjectDocument(sample_project)
        i18n.install("en")
        ops.convert_menu(doc, main_menu(doc).id)
        assert doc.undo_stack.undoText() == "Convert to the disc format"
