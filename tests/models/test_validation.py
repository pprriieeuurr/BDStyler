"""Structural validation of a project."""

from __future__ import annotations

import random
from collections.abc import Callable
from pathlib import Path

import pytest

from bdstyler.bdmv import PlanError, compile_project
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    Action,
    ActionKind,
    Button,
    Chapter,
    FrameRate,
    ImageElement,
    Issue,
    MediaInfo,
    Menu,
    MenuElement,
    MenuResolution,
    Navigation,
    Project,
    Rect,
    Severity,
    ShapeElement,
    ShapeKind,
    TextElement,
    Title,
    VideoFormat,
    shapes,
    to_jsonable,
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


#: The frame of a menu, and the angles that a shape is given in these tests: a quarter turn, one
#: degree off it, and the others.
FRAME = Rect(0, 0, 1920, 1080)
ANGLES = (0, 45, 90, 91, 180, 270)


class TestTurnedShapes:
    """A shape may go beyond its menu, where it is cut: it is in the frame as long as some of the
    box it is made in, or of the box that it fills at a quarter turn, is in the menu. Only a shape
    that is wholly outside is refused, and its angle changes nothing to that. A text, an image and
    a button must lie inside the menu, as they always did.
    """

    def outside(self, project: Project) -> list[str | None]:
        found = [issue for issue in validate_project(project) if issue.code == "element.outside"]
        assert all(issue.severity is Severity.ERROR for issue in found)
        return [issue.element_id for issue in found]

    @pytest.mark.parametrize(
        "box",
        [
            Rect(-150, 500, 300, 100),
            Rect(1770, 500, 300, 100),
            Rect(800, -50, 300, 100),
            Rect(800, 1030, 300, 100),
            Rect(-150, -50, 300, 100),
            Rect(1770, -50, 300, 100),
            Rect(-150, 1030, 300, 100),
            Rect(1770, 1030, 300, 100),
            Rect(1919, 1079, 301, 100),  # one pixel of it, in the corner
            Rect(-600, -400, 3000, 2000),  # the menu is inside it
        ],
        ids=[
            "left", "right", "top", "bottom", "top left", "top right", "bottom left",
            "bottom right", "a pixel", "around",
        ],
    )  # fmt: skip
    @pytest.mark.parametrize("rotation", ANGLES)
    def test_a_shape_that_goes_beyond_the_menu_is_in_the_frame_at_any_angle(
        self, sample_project: Project, rotation: int, box: Rect
    ) -> None:
        """Across an edge or a corner of the menu, which cuts it: the disc is made."""
        shape = ShapeElement(id="across", shape=ShapeKind.ARROW, rect=box, rotation=rotation)
        sample_project.menus[0].elements.append(shape)
        assert FRAME.intersects(box) and not FRAME.contains(box)
        assert self.outside(sample_project) == []
        assert compile_project(sample_project).menus

    @pytest.mark.parametrize(
        "box",
        [
            Rect(2500, 400, 300, 100),  # far from the menu, lying and standing
            Rect(-3000, -3000, 100, 300),
            # Lying, it only shares an edge of the menu, or its corner; standing, it is further.
            Rect(1920, 500, 300, 100),
            Rect(-300, 500, 300, 100),
            Rect(1920, 1080, 300, 100),
            # Standing, it only shares an edge of the menu; lying, it is further.
            Rect(800, -200, 300, 100),
            Rect(800, 1180, 300, 100),
            # A square is the same box lying and standing.
            Rect(900, -100, 100, 100),
            Rect(900, 1080, 100, 100),
            Rect(-100, 500, 100, 100),
            Rect(1920, 500, 100, 100),
        ],
    )
    @pytest.mark.parametrize("rotation", ANGLES)
    def test_a_shape_with_no_pixel_in_the_menu_is_refused(
        self, sample_project: Project, rotation: int, box: Rect
    ) -> None:
        """Neither its box nor the one that it fills at a quarter turn has a part in the menu:
        two boxes that share an edge, or a corner, have nothing in common.
        """
        shape = ShapeElement(id="astray", shape=ShapeKind.ARROW, rect=box, rotation=rotation)
        sample_project.menus[0].elements.append(shape)
        standing = shapes.extent(box, 90)
        assert not FRAME.intersects(box) and not FRAME.intersects(standing)
        assert self.outside(sample_project) == ["astray"]
        with pytest.raises(PlanError, match="dépasse du cadre 1920×1080"):
            compile_project(sample_project)

    @pytest.mark.parametrize(
        ("box", "by_its_own_box"),
        [
            # Lying, it is above, below or left of the menu; standing, it has a row or a column
            # of pixels in it: (900, -299, 100, 300), (900, 1079, 100, 300), (-300, 600, 301, 100).
            (Rect(800, -199, 300, 100), False),
            (Rect(800, 1179, 300, 100), False),
            (Rect(-199, 500, 100, 301), False),
            # Lying, it has a column or a row of pixels in the menu; standing, it is beside it.
            (Rect(1919, 500, 300, 100), True),
            (Rect(-299, 500, 300, 100), True),
            (Rect(800, 1079, 100, 300), True),
        ],
    )
    @pytest.mark.parametrize("rotation", ANGLES)
    def test_one_of_the_two_boxes_of_a_shape_in_the_menu_is_enough(
        self, sample_project: Project, rotation: int, box: Rect, by_its_own_box: bool
    ) -> None:
        """Whichever of the two the shape fills at its angle; a pixel further, both are out."""
        shape = ShapeElement(id="shape", rect=box, rotation=rotation)
        sample_project.menus[0].elements.append(shape)
        assert FRAME.intersects(box) is by_its_own_box
        assert FRAME.intersects(shapes.extent(box, 90)) is not by_its_own_box
        assert self.outside(sample_project) == []
        assert compile_project(sample_project).menus
        beside = [box.moved(dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        out = [
            moved
            for moved in beside
            if not FRAME.intersects(moved) and not FRAME.intersects(shapes.extent(moved, 90))
        ]
        assert len(out) == 1  # one step away from the menu
        shape.rect = out[0]
        assert self.outside(sample_project) == ["shape"]
        with pytest.raises(PlanError, match="dépasse du cadre 1920×1080"):
            compile_project(sample_project)

    def test_the_angle_of_a_shape_never_changes_what_is_said_of_it(
        self, sample_project: Project
    ) -> None:
        """Two thousand boxes around a menu, each at every kind of angle: one answer, the one
        that its two boxes give.
        """
        rng = random.Random(1912)
        shape = ShapeElement(id="shape", shape=ShapeKind.ARROW)
        sample_project.menus[0].elements.append(shape)
        refused = 0
        for _ in range(2000):
            width, height = rng.randint(1, 900), rng.randint(1, 900)
            box = Rect(rng.randint(-1000, 2100), rng.randint(-1000, 1300), width, height)
            answers = set()
            for rotation in (*ANGLES, 89, 271, 359, rng.randrange(360)):
                shape.rect, shape.rotation = box, rotation
                answers.add(self.outside(sample_project) == [])
            in_the_menu = FRAME.intersects(box) or FRAME.intersects(shapes.extent(box, 90))
            assert answers == {in_the_menu}, box
            refused += not in_the_menu
        assert 300 < refused < 1700  # both answers were given, many times

    @pytest.mark.parametrize("kind", [TextElement, ImageElement, Button])
    def test_what_is_not_a_shape_must_lie_inside_the_menu_as_it_always_did(
        self, sample_project: Project, kind: type[TextElement | ImageElement | Button]
    ) -> None:
        """Two thousand boxes, many of them across an edge of the menu: each is in the frame when
        the menu holds the whole of it, and only then.
        """
        rng = random.Random(1912)
        element = kind(id="element")
        sample_project.menus[0].elements.append(element)
        inside = 0
        for _ in range(2000):
            width, height = rng.randint(1, 900), rng.randint(1, 600)
            x = rng.choice((0, 1920 - width, rng.randint(-200, 2000)))
            y = rng.choice((0, 1080 - height, rng.randint(-200, 1200)))
            element.rect = Rect(x, y, width, height)
            assert (self.outside(sample_project) == []) is FRAME.contains(element.rect)
            inside += FRAME.contains(element.rect)
        assert 300 < inside < 1700

    @pytest.mark.parametrize(
        ("shape", "drawn", "rotation"),
        [
            ("star", Rect(0, 0, 301, 100), 90),
            ("star", Rect(0, 0, 301, 100), 270),
            ("arrow", Rect(8, 300, 33, 170), 90),
            ("arrow", Rect(1887, 910, 33, 170), 270),
        ],
    )
    @pytest.mark.parametrize("schema", [4, 5])
    def test_a_shape_that_an_earlier_version_turned_along_an_edge_is_still_inside(
        self, sample_project: Project, shape: str, drawn: Rect, rotation: int, schema: int
    ) -> None:
        """Versions 1.2 (schema 4) and 1.3 (schema 5) made it fill ``drawn``, inside the frame.
        The box that this version turns sticks out of it; the shape does not, and the disc is
        still made.
        """
        document = project_to_dict(sample_project)
        document["schema_version"] = schema
        turned = {"kind": "shape", "shape": shape, "rotation": rotation, "rect": to_jsonable(drawn)}
        document["project"]["menus"][0]["elements"].append(turned)
        project = project_from_dict(document)
        menu = project.menus[0]
        read = menu.elements[-1]
        assert isinstance(read, ShapeElement) and read.rotation == rotation
        assert read.extent == drawn and not menu.bounds.contains(read.rect)
        assert self.outside(project) == []
        assert compile_project(project).menus

    @pytest.mark.parametrize(
        ("lying", "standing"),
        [
            (Rect(-100, 100, 300, 100), Rect(0, 0, 100, 300)),
            (Rect(-100, 101, 301, 100), Rect(0, 0, 100, 301)),
            (Rect(1720, 880, 300, 100), Rect(1820, 780, 100, 300)),
            (Rect(1720, 880, 301, 100), Rect(1820, 779, 100, 301)),
        ],
    )
    def test_a_shape_that_stands_in_the_frame_is_inside_though_its_box_is_not(
        self, sample_project: Project, lying: Rect, standing: Rect
    ) -> None:
        """Its box lies across an edge of the frame; turned a quarter turn, the shape stands in a
        corner of it. Turned further, it is still in the frame, which cuts what it then draws
        beyond it: no angle makes a project that can no longer be burned.
        """
        shape = ShapeElement(id="arrow", shape=ShapeKind.ARROW, rect=lying)
        menu = sample_project.menus[0]
        menu.elements.append(shape)
        assert menu.bounds.contains(standing) and not menu.bounds.contains(lying)
        for rotation in (90, 270):
            shape.rotation = rotation
            assert shape.extent == standing
            assert self.outside(sample_project) == []
            assert compile_project(sample_project).menus
        for rotation in (0, 30, 89, 91, 180, 271):
            shape.rotation = rotation
            assert shape.extent == lying
            assert self.outside(sample_project) == []
        assert compile_project(sample_project).menus

    @pytest.mark.parametrize("rotation", [90, 91, 45, 0, 180, 270])
    def test_a_shape_that_stands_at_an_edge_is_in_the_frame_at_any_angle(
        self, sample_project: Project, rotation: int
    ) -> None:
        """An arrow of 60 × 800 against the left edge, as versions 1.2 and 1.3 made it and as this
        one reads it: its box lies 370 pixels beyond that edge. One step of the Rotation field away
        from the quarter turn, the disc is still made.
        """
        box = Rect(-370, 470, 800, 60)
        shape = ShapeElement(id="arrow", shape=ShapeKind.ARROW, rect=box, rotation=rotation)
        menu = sample_project.menus[0]
        menu.elements.append(shape)
        assert not menu.bounds.contains(box)
        assert shapes.extent(box, 90) == Rect(0, 100, 60, 800)
        assert self.outside(sample_project) == []
        assert compile_project(sample_project).menus

    @pytest.mark.parametrize(
        "box",
        [
            Rect(-700, 700, 1500, 100),  # it stands in (0, 0, 100, 1500)
            Rect(1120, 700, 1500, 100),  # in (1820, 0, 100, 1500)
            Rect(-1, 850, 1920, 220),  # as wide as the menu: in (849, 0, 220, 1920)
        ],
    )
    def test_a_standing_shape_taller_than_the_menu_is_in_the_frame_where_the_editor_keeps_it(
        self, sample_project: Project, box: Rect
    ) -> None:
        """A band wider than the menu is high, turned a quarter turn: no place holds what it
        fills, and every move of the editor puts the top of it at the top of the menu, its box
        across an edge. It is in the frame there, and the disc is made.
        """
        band = ShapeElement(id="band", rect=box, rotation=90)
        menu = sample_project.menus[0]
        menu.elements.append(band)
        assert band.extent.height > menu.bounds.height and band.extent.y == 0
        assert not menu.bounds.contains(box) and not menu.bounds.contains(band.extent)
        assert band.kept_inside(box, menu.bounds) == box
        for rotation in (90, 270, 91, 0):
            band.rotation = rotation
            assert self.outside(sample_project) == []
        band.rotation = 90
        assert compile_project(sample_project).menus

    @pytest.mark.parametrize(
        "box",
        [
            Rect(-700, 701, 1500, 100),  # it stands in (0, 1, 100, 1500): one pixel lower
            Rect(-700, 699, 1500, 100),  # in (0, -1, 100, 1500): one pixel higher
            Rect(-701, 700, 1500, 100),  # in (-1, 0, 100, 1500): beyond the left edge
            Rect(1121, 700, 1500, 100),  # in (1821, 0, 100, 1500): beyond the right edge
        ],
    )
    @pytest.mark.parametrize("rotation", [90, 270, 91, 0])
    def test_a_standing_shape_taller_than_the_menu_is_in_the_frame_a_pixel_from_there_too(
        self, sample_project: Project, rotation: int, box: Rect
    ) -> None:
        """Where a handle or a field of the editor may leave it, and where no move would: the
        menu cuts a little more of it, or a little less, and the disc is made.
        """
        band = ShapeElement(id="band", rect=box, rotation=rotation)
        menu = sample_project.menus[0]
        menu.elements.append(band)
        standing = ShapeElement(rect=box, rotation=90)
        assert standing.kept_inside(box, menu.bounds) != box  # a move would put it elsewhere
        assert self.outside(sample_project) == []
        assert compile_project(sample_project).menus

    @pytest.mark.parametrize(
        "box",
        [
            Rect(-370, 470, 800, 60),
            Rect(-700, 700, 1500, 100),
            Rect(1620, 500, 301, 100),  # one pixel beyond the right edge
            Rect(500, -1, 300, 100),
        ],
    )
    def test_only_a_shape_may_go_beyond_the_menu(self, sample_project: Project, box: Rect) -> None:
        """A button is an object of the disc, which must fit in the graphics plane, and a text or
        an image is judged as one. In the place of a shape that passes, each of them is refused
        as it always was.
        """
        menu = sample_project.menus[0]
        menu.elements += [
            ShapeElement(id="shape", rect=box),
            TextElement(id="text", rect=box),
            ImageElement(id="image", rect=box),
            Button(id="button", label="Lire", rect=box),
        ]
        assert self.outside(sample_project) == ["text", "image", "button"]
        with pytest.raises(PlanError, match="dépasse du cadre 1920×1080"):
            compile_project(sample_project)

    @pytest.mark.parametrize(
        ("lying", "standing"),
        [
            (Rect(100, 10, 300, 100), Rect(200, -90, 100, 300)),
            (Rect(100, 10, 301, 100), Rect(200, -91, 100, 301)),
        ],
    )
    @pytest.mark.parametrize("rotation", [90, 270])
    def test_a_shape_turned_in_the_editor_next_to_an_edge_still_makes_a_disc(
        self, sample_project: Project, rotation: int, lying: Rect, standing: Rect
    ) -> None:
        """Lying near the top of the menu, it is inside. The editor turns it and leaves its box
        where it was: standing, it goes beyond the top edge, which cuts it as it would one
        degree earlier, and the project is burned all the same.
        """
        shape = ShapeElement(id="turned", shape=ShapeKind.ARROW, rect=lying)
        menu = sample_project.menus[0]
        menu.elements.append(shape)
        for angle in (0, rotation - 1, rotation, rotation + 1, 180):
            shape.rotation = angle
            assert self.outside(sample_project) == []
        shape.rotation = rotation
        assert shape.rect == lying and shape.extent == standing
        assert menu.bounds.contains(lying) and not menu.bounds.contains(standing)
        assert compile_project(sample_project).menus

    @pytest.mark.parametrize("width", [300, 301])
    @pytest.mark.parametrize("rotation", [0, 30, 90, 180, 270])
    def test_a_shape_that_neither_box_holds_in_the_frame_is_cut_and_not_refused(
        self, sample_project: Project, rotation: int, width: int
    ) -> None:
        """Across the right edge whether it lies or stands."""
        box = Rect(1750, 400, width, 100)
        shape = ShapeElement(id="across", shape=ShapeKind.ARROW, rect=box, rotation=rotation)
        menu = sample_project.menus[0]
        menu.elements.append(shape)
        standing = shapes.extent(box, 90)
        assert not menu.bounds.contains(box) and not menu.bounds.contains(standing)
        assert shape.extent == (standing if rotation in (90, 270) else box)
        assert self.outside(sample_project) == []
        assert compile_project(sample_project).menus

    def test_the_boxes_of_a_shape_count_and_never_what_it_draws(
        self, sample_project: Project
    ) -> None:
        """A band as wide as the menu may lean: its ends are cut. A diamond whose box has a
        corner in the menu is in the frame, though it draws nothing in that corner; a square
        beside the menu is not, though a corner of it comes into the menu once it is turned.
        """
        band = ShapeElement(id="band", rect=Rect(0, 500, 1920, 80))
        sample_project.menus[0].elements.append(band)
        for rotation in (1, 30, 45, 179, 181, 359):
            band.rotation = rotation
            assert self.outside(sample_project) == []
        assert compile_project(sample_project).menus
        diamond = ShapeElement(
            id="diamond", shape=ShapeKind.DIAMOND, rect=Rect(1900, 1060, 100, 100)
        )
        sample_project.menus[0].elements.append(diamond)
        assert self.outside(sample_project) == []
        assert compile_project(sample_project).menus
        square = ShapeElement(id="square", rect=Rect(1930, 500, 100, 100))
        sample_project.menus[0].elements.append(square)
        for rotation in (0, 30, 45, 90):
            square.rotation = rotation
            assert self.outside(sample_project) == ["square"]
        # turned an eighth of a turn, its left corner is 21 pixels before its box: in the menu
        (left, _), *_ = sorted(shapes.corners(100, 100, 45))
        assert square.rect.x + left < 1920 - 10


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


@pytest.mark.parametrize(
    ("element", "called"),
    [
        (Button(name="Lecture", label="Lire"), "Lecture"),
        (Button(label="Lire"), "Lire"),
        (Button(label=" "), "Button"),
        (TextElement(text="\n Mon film \nla suite"), "Mon film"),
        (TextElement(text=""), "TextElement"),
        (ImageElement(path=Path("photos/plage.png")), "plage.png"),
        (ImageElement(), "ImageElement"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_an_element_without_a_name_is_called_by_what_it_shows(
    sample_project: Project, element: MenuElement, called: str
) -> None:
    """As in the lists of the window, where it is to be found."""
    element.rect = Rect(1900, 0, 100, 50)
    sample_project.menus[0].elements.append(element)
    (issue,) = [i for i in validate_project(sample_project) if i.code == "element.outside"]
    assert issue.element_id == element.id
    assert issue.message.startswith(f"« {called} » dépasse du cadre 1920×1080")


# --------------------------------------------------------------------------- #
# The pop-up menu of a title
# --------------------------------------------------------------------------- #
def popup_of(project: Project, *buttons: Button) -> Menu:
    """Gives the first title of ``project`` a pop-up menu of these buttons, and returns it."""
    title = project.titles[0]
    title.popup = Menu(name="Sans titre", elements=list(buttons))
    return title.popup


def small(name: str, x: int, y: int = 0, *actions: Action, **fields: object) -> Button:
    """A button of 100 × 50 pixels, its name its identifier and its label."""
    button = Button(id=name, label=name, rect=Rect(x, y, 100, 50), actions=list(actions))
    for field, value in fields.items():
        setattr(button, field, value)
    return button


def found_in_popup(project: Project) -> list[Issue]:
    popup = project.titles[0].popup
    assert popup is not None
    return [issue for issue in validate_project(project) if issue.menu_id == popup.id]


#: What may be wrong in any menu: how a pop-up menu gets it (called with the project and the menu),
#: the code of the issue, its severity and the element that it is about.
POPUP_FAULTS: dict[str, tuple[Callable[[Project, Menu], None], str, Severity, str | None]] = {
    "two elements of one identifier": (
        lambda project, menu: menu.elements.append(TextElement(id="a", rect=Rect(0, 500, 50, 50))),
        "menu.duplicate_id",
        Severity.ERROR,
        "a",
    ),
    "no such default button": (
        lambda project, menu: setattr(menu, "default_button_id", "gone"),
        "menu.default_button_missing",
        Severity.ERROR,
        None,
    ),
    "the size of another disc": (
        lambda project, menu: setattr(menu, "resolution", MenuResolution.HD_720),
        "menu.resolution_mismatch",
        Severity.ERROR,
        None,
    ),
    "an element out of the frame": (
        lambda project, menu: menu.elements.append(
            TextElement(id="far", rect=Rect(1900, 0, 100, 50))
        ),
        "element.outside",
        Severity.ERROR,
        "far",
    ),
    "a button that no arrow leads to": (
        lambda project, menu: menu.elements.append(small("alone", 500)),
        "button.unreachable",
        Severity.WARNING,
        "alone",
    ),
    "an arrow to a button of another menu": (
        lambda project, menu: setattr(menu.buttons()[0], "navigation", Navigation(down="btn-play")),
        "button.nav_target_missing",
        Severity.ERROR,
        "a",
    ),
    "an arrow to itself": (
        lambda project, menu: setattr(menu.buttons()[0], "navigation", Navigation(down="a")),
        "button.nav_self",
        Severity.WARNING,
        "a",
    ),
    "the picture of a title that is gone": (
        lambda project, menu: setattr(menu.buttons()[0], "thumbnail_title_id", "gone"),
        "button.thumbnail_title_missing",
        Severity.ERROR,
        "a",
    ),
    "a title that is gone": (
        lambda project, menu: menu.buttons()[0].actions.append(
            Action(kind=ActionKind.JUMP_TITLE, title_id="gone")
        ),
        "action.target_missing",
        Severity.ERROR,
        "a",
    ),
    "a chapter too many": (
        lambda project, menu: menu.buttons()[0].actions.append(
            Action(kind=ActionKind.PLAY_CHAPTER, title_id=project.titles[0].id, chapter_number=3)
        ),
        "action.chapter_range",
        Severity.ERROR,
        "a",
    ),
    "two buttons on the same place": (
        lambda project, menu: menu.elements.append(small("over", 50, 20)),
        "popup.buttons_overlap",
        Severity.ERROR,
        "over",
    ),
    "a button thinner than any picture": (
        lambda project, menu: menu.elements.append(small("line", 0, 500, rect=Rect(0, 500, 90, 7))),
        "popup.button_small",
        Severity.WARNING,
        "line",
    ),
}


class TestPopupMenus:
    """The menu that a title shows over its video: checked as any menu, and as its own title."""

    def test_a_fine_one_says_nothing(self, sample_project: Project) -> None:
        film = sample_project.titles[0]
        scene = Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=2)
        menu = popup_of(
            sample_project,
            small("a", 0, 0, scene, navigation=Navigation(right="b")),
            small("b", 200, 0, Action(kind=ActionKind.JUMP_MENU), navigation=Navigation(left="a")),
        )
        menu.default_button_id = "b"
        assert found_in_popup(sample_project) == []
        assert codes(sample_project, Severity.ERROR) == []

    @pytest.mark.parametrize("fault", POPUP_FAULTS)
    def test_what_is_wrong_is_found_with_its_title_and_its_menu(
        self, sample_project: Project, fault: str
    ) -> None:
        """Both identifiers: the window opens the menu, and the list of titles knows whose it is.
        The words too: the menus made for the titles of a disc all have a button of that name."""
        spoil, code, severity, element = POPUP_FAULTS[fault]
        menu = popup_of(sample_project, small("a", 0))
        spoil(sample_project, menu)
        issue = next(issue for issue in found_in_popup(sample_project) if issue.code == code)
        assert (issue.severity, issue.element_id) == (severity, element)
        assert issue.title_id == sample_project.titles[0].id
        # what is said of a menu names it by its title: "Sans titre" names no menu of the disc
        assert menu.name not in issue.message
        assert issue.message.startswith(
            ("Menu pop-up de « Film » : ", "Menu pop-up de « Film » — ")
        )
        assert issue.message.count("Menu pop-up") == 1

    def test_the_menus_of_the_disc_are_said_as_they_were(self, sample_project: Project) -> None:
        """The pop-up menu of a title changes nothing to what is said of the others."""
        mutate_outside(sample_project)
        mutate_default_missing(sample_project)
        before = validate_project(sample_project)
        popup_of(sample_project, small("a", 0))
        assert validate_project(sample_project) == before

    def test_an_empty_one_is_no_fault(self, sample_project: Project) -> None:
        """A menu of the disc that has no button stops the player; here the key does nothing. The
        plan of the disc says that it will not be there."""
        popup_of(sample_project)
        assert found_in_popup(sample_project) == []

    def test_no_action_leads_to_one(self, sample_project: Project) -> None:
        """It is only shown by the key of the remote, over its video."""
        menu = popup_of(sample_project, small("a", 0))
        _button(sample_project).actions = [Action(kind=ActionKind.JUMP_MENU, menu_id=menu.id)]
        assert "action.target_missing" in codes(sample_project, Severity.ERROR)

    def test_a_button_may_have_the_name_of_one_of_another_menu(
        self, sample_project: Project
    ) -> None:
        popup_of(sample_project, small("btn-play", 0))
        sample_project.titles[1].popup = Menu(elements=[small("btn-play", 0)])
        assert codes(sample_project) == []


class TestButtonsThatOverlap:
    """Everything that a pop-up menu shows is on the screen at once, each picture in a place of its
    own: the format has no picture over another."""

    def overlapping(self, project: Project, *buttons: Button) -> list[str | None]:
        popup_of(project, *buttons)
        return [
            issue.element_id
            for issue in validate_project(project)
            if issue.code == "popup.buttons_overlap"
        ]

    @pytest.mark.parametrize(
        ("x", "y"),
        [(200, 100), (0, 100), (100, 150), (100, 50), (200, 150), (0, 50)],
        ids=["right", "left", "below", "above", "corner", "other corner"],
    )
    def test_buttons_that_touch_do_not(self, sample_project: Project, x: int, y: int) -> None:
        assert self.overlapping(sample_project, small("a", 100, 100), small("b", x, y)) == []

    @pytest.mark.parametrize(
        ("x", "y"),
        [(199, 100), (1, 100), (100, 149), (100, 51), (199, 149), (100, 100), (130, 110)],
    )
    def test_a_pixel_in_common_is_enough(self, sample_project: Project, x: int, y: int) -> None:
        assert self.overlapping(sample_project, small("a", 100, 100), small("b", x, y)) == ["b"]

    def test_a_button_inside_another(self, sample_project: Project) -> None:
        inside = small("b", 110, 110, rect=Rect(110, 110, 10, 10))
        assert self.overlapping(sample_project, small("a", 100, 100), inside) == ["b"]
        assert self.overlapping(sample_project, inside, small("a", 100, 100)) == ["a"]

    def test_a_hidden_button_is_on_nobodys_place(self, sample_project: Project) -> None:
        hidden = small("hidden", 100, 100, visible=False)
        assert self.overlapping(sample_project, small("a", 100, 100), hidden) == []
        assert self.overlapping(sample_project, hidden, small("a", 100, 100)) == []

    def test_a_drawing_under_a_button_is_fine(self, sample_project: Project) -> None:
        """The panel is one picture, cut around the buttons."""
        menu = popup_of(sample_project, small("a", 100, 100))
        menu.elements.insert(0, ShapeElement(id="panel", rect=Rect(0, 0, 1000, 400)))
        menu.elements.append(TextElement(id="over it", rect=Rect(90, 90, 200, 60)))
        assert found_in_popup(sample_project) == []

    def test_one_issue_for_each_button(self, sample_project: Project) -> None:
        """A whole menu on one place: the first button is where it was, each of the others is on
        top of it. As many messages as there are pairs would hide the rest."""
        pile = [small(f"b{k}", 100, 100) for k in range(12)]
        assert self.overlapping(sample_project, *pile) == [f"b{k}" for k in range(1, 12)]

    def test_both_buttons_are_named(self, sample_project: Project) -> None:
        popup_of(sample_project, small("Français", 0), small("Anglais", 99))
        (issue,) = [
            issue
            for issue in found_in_popup(sample_project)
            if issue.code == "popup.buttons_overlap"
        ]
        assert "les boutons « Français » et « Anglais » se chevauchent" in issue.message

    def test_in_a_menu_of_the_disc_they_may(self, sample_project: Project) -> None:
        """Its buttons are selected one at a time, and drawn over its background."""
        first, second, *_ = sample_project.menus[0].buttons()
        second.rect = first.rect
        assert "popup.buttons_overlap" not in codes(sample_project)


class TestButtonsTooSmall:
    """No authoring tool takes a picture less than 8 pixels wide or high; what a player does with
    one is not known. Those of the ordinary menus are left as they always were."""

    @pytest.mark.parametrize(
        ("width", "height", "fine"),
        [(8, 8, True), (7, 300, False), (300, 7, False), (1, 1, False), (300, 8, True)],
    )
    def test_from_eight_pixels_on(
        self, sample_project: Project, width: int, height: int, fine: bool
    ) -> None:
        line = small("line", 0, 0, rect=Rect(100, 100, width, height))
        popup_of(sample_project, line)
        found = [i.element_id for i in found_in_popup(sample_project)]
        assert found == ([] if fine else ["line"])
        line.visible = False  # it is not on the disc
        assert found_in_popup(sample_project) == []

    def test_what_is_said(self, sample_project: Project) -> None:
        popup_of(sample_project, small("Trait", 0, 0, rect=Rect(100, 157, 100, 6)))
        (issue,) = found_in_popup(sample_project)
        assert issue.message == (
            "Menu pop-up de « Film » : le bouton « Trait » fait 100 × 6 pixels ; une platine peut "
            "ne pas afficher une image de moins de 8 × 8."
        )
        assert codes(sample_project, Severity.ERROR) == []

    def test_one_of_a_menu_of_the_disc_is_not_judged(self, sample_project: Project) -> None:
        first, *_ = sample_project.menus[0].buttons()
        first.rect = Rect(100, 100, 100, 6)
        assert "popup.button_small" not in codes(sample_project)
