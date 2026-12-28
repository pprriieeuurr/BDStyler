"""A label apart from the video picture of its button (issue #47), away from the window and the
renderers: the layout of its plate, the frame and the other buttons judged on its footprint, the
plan of the disc, another size of menu, the four places, and what a project and the clipboard keep.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from bdstyler.bdmv import compile_project, popup_stream
from bdstyler.core.label_placement import PLACEMENTS, Placement, PlacementMemory, placed_label
from bdstyler.core.menu_scaling import scaled_menu
from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.core.thumbnail_area import (
    Area,
    fits_lines,
    label_font,
    label_plate,
    layout_of,
    plate_height,
    plate_pieces,
    plate_text_area,
    thumbnail_layout,
)
from bdstyler.gui.clipboard import decode_elements, encode_elements
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    ButtonStyle,
    Chapter,
    FontStyle,
    Menu,
    MenuResolution,
    Project,
    Rect,
    Severity,
    ShapeElement,
    StateStyle,
    Title,
    label_after_resize,
    validate_project,
    validation,
)

FRAME = Rect(0, 0, 1920, 1080)
#: A label from the corner of a box of 320 x 180, on each of its sides.
SIDES = {
    "below": Rect(0, 188, 320, 60),
    "above": Rect(0, -68, 320, 60),
    "right": Rect(328, 0, 200, 180),
    "left": Rect(-208, 0, 200, 180),
}
#: The box of the picture whose footprint, with the label of each side, touches the edge of the
#: menu on that side, and one pixel further.
AT_THE_EDGE = {
    "below": (Rect(100, 1080 - 248, 320, 180), (0, 1)),
    "above": (Rect(100, 68, 320, 180), (0, -1)),
    "right": (Rect(1920 - 528, 100, 320, 180), (1, 0)),
    "left": (Rect(208, 100, 320, 180), (-1, 0)),
}


def video(rect: Rect, label: Rect | None = None, *, text: str = "Le départ") -> Button:
    return Button(label=text, rect=rect, thumbnail_title_id="film", label_rect=label)


def project_of(*buttons: Button, popup: bool = False) -> Project:
    """A project whose main menu (or the pop-up menu of its film) has these buttons."""
    project = Project.new("Texte")
    film = Title(name="Film", source_path=Path("film.mkv"), chapters=[Chapter(time_ms=0)])
    project.add_title(film)
    for button in buttons:
        button.actions = [Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)]
        if button.thumbnail_title_id is not None:
            button.thumbnail_title_id = film.id
    if popup:
        film.popup = Menu(name="Pop-up", elements=list(buttons))
        play = Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)
        project.menus[0].elements = [Button(label="Lire", actions=[play])]
    else:
        project.menus[0].elements = list(buttons)
    return project


def codes(project: Project, severity: Severity | None = None) -> list[str]:
    return [i.code for i in validate_project(project) if severity is None or i.severity is severity]


class TestTheLayout:
    def test_the_picture_takes_the_whole_content_of_the_box(self) -> None:
        button = video(Rect(0, 0, 320, 180), SIDES["below"])
        layout = layout_of(button)
        assert layout is not None
        assert layout.sign == Area(8, 4, 312, 176) and layout.box == (8, 4, 312, 176)
        attached = thumbnail_layout(320, 180, button.style)
        assert layout.sign.height > attached.sign.height

    @pytest.mark.parametrize("border, inset", [(2, (8, 4)), (10, (14, 7))])
    def test_the_plate_is_the_label_and_its_text_inside_the_border(
        self, border: int, inset: tuple[int, int]
    ) -> None:
        state = StateStyle(border_width=border)
        style = ButtonStyle(normal=state, selected=state, activated=state)
        button = video(Rect(0, 0, 320, 180), SIDES["right"])
        button.style = style
        plate = label_plate(button)
        assert plate is not None and plate.box == Area(328, 0, 528, 180)
        across, down = inset
        assert plate.text == Area(328 + across, down, 528 - across, 180 - down)
        assert plate_text_area(button) == plate.text

    def test_no_plate_without_a_text_or_a_video(self) -> None:
        assert label_plate(video(Rect(0, 0, 320, 180), SIDES["below"], text="")) is None
        button = Button(rect=Rect(0, 0, 320, 180), label="x", label_rect=SIDES["below"])
        assert label_plate(button) is None and plate_text_area(button) is None

    @pytest.mark.parametrize(
        "size, expected",
        [
            (40, "shrunk"),  # a long name in a small plate
            (16, "kept"),  # holds as it is
            (10, "kept"),  # already small: never made smaller
        ],
    )
    def test_the_letters_are_shrunk_so_that_the_lines_fit(self, size: int, expected: str) -> None:
        text = "Le grand voyage jusqu'au bout du fjord"
        button = video(Rect(0, 0, 320, 180), Rect(0, 188, 320, 60), text=text)
        button.font = FontStyle(size=size)
        found = label_font(button).size
        if expected == "kept":
            assert found == size
        else:
            assert 12 <= found < size

    def test_the_letters_are_not_shrunk_below_twelve(self) -> None:
        button = video(Rect(0, 0, 320, 180), Rect(0, 188, 40, 20), text="Anticonstitutionnellement")
        button.font = FontStyle(size=48)
        assert label_font(button).size == 12

    def test_fits_lines_as_the_renderers_wrap(self) -> None:
        def measure(text: str) -> float:
            return 10.0 * len(text)

        assert fits_lines("aaa bbb", 70, 1, measure)
        assert not fits_lines("aaa bbb", 40, 1, measure) and fits_lines("aaa bbb", 40, 2, measure)
        assert not fits_lines("aaaaaaa", 40, 5, measure)  # a word wider than the width
        assert fits_lines("a\nb", 10, 2, measure) and not fits_lines("a\nb", 10, 1, measure)
        # Chinese and Japanese are cut between their characters, Korean only at its spaces
        assert fits_lines("我们的家庭旅行", 40, 2, measure)
        assert fits_lines("おもいでアルバム", 40, 2, measure)
        assert not fits_lines("가족여행에서", 40, 9, measure)
        assert fits_lines("가족 여행에서", 40, 2, measure)
        assert not fits_lines("ㅋㅋㅋㅋㅋㅋ", 40, 9, measure)

    @pytest.mark.parametrize(
        "text, pieces",
        [
            # Qt wraps after any space, even before the marks that French writes after one
            ("La mer ! Le phare ?", ["La ", "mer ", "! ", "Le ", "phare ", "?"]),
            ("x « Der » y", ["x ", "« ", "Der ", "» ", "y"]),
            # German closes a quotation with "“"
            ("„Der Tag“ am Meer", ["„Der ", "Tag“ ", "am ", "Meer"]),
            ("rock ’n roll", ["rock ", "’n ", "roll"]),
            # Chinese: not before a closing mark, nor after an opening bracket
            ("好（旅行），完！", ["好", "（旅", "行），", "完！"]),
            ("中——中", ["中", "——", "中"]),
            # Thai: only a space ends a line next to its letters (Linux uses a dictionary)
            ("中ไทย ไทย", ["中ไทย ", "ไทย"]),
            # Chinese: before an opening quote too, between two of its characters
            ("和“新年", ["和", "“新", "年"]),
            # nor after a full stop, where Qt cuts neither side of the quote
            ("中。“中", ["中。“中"]),
            # Hebrew writes a hyphen after a letter, with the word that follows
            ("ה-DVD", ["ה-DVD"]),
            ("ה\u200f–DVD", ["ה\u200f–DVD"]),
            # Japanese: not before a small kana or the long vowel mark
            ("ちょっとコーヒー", ["ちょっ", "と", "コー", "ヒー"]),
        ],
    )
    def test_the_pieces_of_a_plate_are_those_that_qt_wraps(
        self, text: str, pieces: list[str]
    ) -> None:
        assert plate_pieces(text) == pieces

    @pytest.mark.parametrize("radius, drawn", [(4, 4), (16, 16), (45, 16)])
    def test_the_corners_of_a_plate_are_no_rounder_than_16(self, radius: int, drawn: int) -> None:
        button = video(Rect(0, 0, 320, 180), SIDES["right"])
        button.style = ButtonStyle(corner_radius=radius)
        plate = label_plate(button)
        assert plate is not None and plate.radius == drawn

    def test_the_height_of_a_plate_of_some_lines(self) -> None:
        button = video(Rect(0, 0, 320, 180), SIDES["below"])
        button.font = FontStyle(size=40)
        padding = 8.0  # the least one
        assert plate_height(button, 1) == int(48 + padding)
        assert plate_height(button, 2) == int(96 + padding)


class TestTheFrame:
    @pytest.mark.parametrize("side", SIDES)
    def test_the_footprint_is_judged_at_each_edge(self, side: str) -> None:
        rect, (dx, dy) = AT_THE_EDGE[side]
        button = video(rect, SIDES[side])
        assert FRAME.contains(button.footprint()) and button.in_frame(rect, FRAME)
        assert codes(project_of(button), Severity.ERROR) == []
        button.rect = rect.moved(dx, dy)
        assert not button.in_frame(button.rect, FRAME) and FRAME.contains(button.rect)
        assert codes(project_of(button), Severity.ERROR) == ["element.outside"]
        assert button.kept_inside(button.rect, FRAME) == rect

    @pytest.mark.parametrize("side", SIDES)
    def test_without_a_video_only_the_box_counts(self, side: str) -> None:
        rect, (dx, dy) = AT_THE_EDGE[side]
        button = video(rect.moved(dx, dy), SIDES[side])
        button.thumbnail_title_id = None
        assert button.in_frame(button.rect, FRAME) and button.footprint() == button.rect


class TestOtherButtons:
    @pytest.mark.parametrize("side", SIDES)
    def test_a_label_over_another_button_is_an_error_of_a_disc_menu(self, side: str) -> None:
        button = video(Rect(600, 400, 320, 180), SIDES[side], text="Vidéo")
        label = button.active_label()
        assert label is not None
        other = Button(label="Autre", rect=Rect(label.x + 1, label.y + 1, 10, 10))
        issues = [
            issue
            for issue in validate_project(project_of(button, other))
            if issue.code == "button.label_overlap"
        ]
        (issue,) = issues
        assert issue.severity is Severity.ERROR and issue.element_id == button.id
        assert "« Vidéo »" in issue.message and "« Autre »" in issue.message

    def test_buttons_without_a_label_apart_may_overlap_as_before(self) -> None:
        first = Button(label="a", rect=Rect(0, 0, 100, 50))
        second = Button(label="b", rect=Rect(0, 0, 100, 50))
        assert "button.label_overlap" not in codes(project_of(first, second))

    def test_one_issue_for_a_pair_of_labels(self) -> None:
        first = video(Rect(100, 400, 320, 180), SIDES["right"])
        second = video(Rect(500, 400, 320, 180), SIDES["left"])
        assert codes(project_of(first, second)).count("button.label_overlap") == 1

    def test_a_hidden_button_is_not_covered(self) -> None:
        button = video(Rect(600, 400, 320, 180), SIDES["below"])
        hidden = Button(label="b", rect=Rect(600, 600, 100, 50), visible=False)
        assert "button.label_overlap" not in codes(project_of(button, hidden))

    def test_a_menu_whose_pictures_hold_too_much_is_an_error(self) -> None:
        def screens() -> list[Button]:  # buttons of the whole menu, one over another
            return [Button(label="b", rect=Rect(0, 0, 1920, 1080)) for _ in range(3)]

        apart = video(Rect(0, 0, 320, 180), Rect(0, 188, 320, 60))
        assert "menu.pictures_too_large" not in codes(project_of(apart))
        assert "menu.pictures_too_large" in codes(project_of(apart, *screens()))
        # a menu without a label apart is judged as before
        assert "menu.pictures_too_large" not in codes(project_of(*screens()))

    def test_the_limit_is_that_of_pop_up_menus(self) -> None:
        assert validation._MAX_DECODED == popup_stream.MAX_DECODED

    @pytest.mark.parametrize("side", SIDES)
    def test_a_pop_up_judges_the_footprints(self, side: str) -> None:
        button = video(Rect(600, 400, 320, 180), SIDES[side])
        label = button.active_label()
        assert label is not None
        other = Button(label="b", rect=Rect(label.x + 1, label.y + 1, 10, 10))
        issues = [
            issue
            for issue in validate_project(project_of(button, other, popup=True))
            if issue.code == "popup.buttons_overlap"
        ]
        (issue,) = issues
        assert "réunit son image et son texte" in issue.message

    def test_a_pop_up_button_is_as_large_as_its_footprint(self) -> None:
        narrow = video(Rect(0, 0, 320, 4), Rect(0, 8, 320, 60))
        assert "popup.button_small" not in codes(project_of(narrow, popup=True))


class TestThePlan:
    @pytest.mark.parametrize("side", SIDES)
    def test_the_button_of_the_disc_is_its_footprint(self, side: str) -> None:
        button = video(Rect(600, 400, 320, 180), SIDES[side])
        for popup in (False, True):
            plan = compile_project(project_of(button, popup=popup))
            (planned,) = plan.titles[0].popup.buttons if popup else plan.menus[0].buttons
            assert planned.rect == button.footprint()

    def test_a_place_left_empty_beside_a_label_is_said(self) -> None:
        button = video(Rect(400, 700, 200, 100), Rect(0, 108, 200, 40))
        under = Button(label="B", rect=Rect(400, 852, 200, 40))  # 4 pixels under the label
        project = project_of(button, under, popup=True)
        popup = project.titles[0].popup
        assert popup is not None
        popup.elements.insert(0, ShapeElement(rect=Rect(100, 600, 1700, 400)))
        notes = compile_project(project).warnings
        assert "popup.empty_places" in [issue.code for issue in notes]


class TestAnotherSizeOfMenu:
    @pytest.mark.parametrize("side", SIDES)
    def test_the_label_is_scaled_where_it_is_on_the_menu(self, side: str) -> None:
        rect, _ = AT_THE_EDGE[side]  # flush with an edge of the menu
        button = video(rect, SIDES[side])
        menu = Menu(elements=[button])
        (small,) = scaled_menu(menu, MenuResolution.HD_720).elements
        assert isinstance(small, Button)
        assert Rect(0, 0, 1280, 720).contains(small.footprint())
        label, before = small.active_label(), button.active_label()
        assert label is not None and before is not None
        for found, was in zip(
            (label.x, label.y, label.right, label.bottom),
            (before.x, before.y, before.right, before.bottom),
            strict=True,
        ):
            assert abs(found - was * 2 / 3) <= 1
        small_menu = scaled_menu(menu, MenuResolution.HD_720)
        (back,) = scaled_menu(small_menu, MenuResolution.HD_1080).elements
        assert isinstance(back, Button) and FRAME.contains(back.footprint())


class TestThePlaces:
    BOUNDS = FRAME

    def placed(self, button: Button, placement: Placement) -> Button:
        rect, label = placed_label(button, placement, self.BOUNDS)
        return video(rect, label, text=button.label)

    @pytest.mark.parametrize("placement", [p for p in PLACEMENTS if p != "inside"])
    def test_each_place_splits_a_box_large_enough(self, placement: Placement) -> None:
        button = video(Rect(600, 300, 640, 360))
        made = self.placed(button, placement)
        label = made.active_label()
        assert label is not None and made.footprint() == button.rect
        assert {
            "below": label.y >= made.rect.bottom,
            "above": label.bottom <= made.rect.y,
            "right": label.x >= made.rect.right,
            "left": label.right <= made.rect.x,
        }[placement]
        back = self.placed(made, "inside")
        assert back.rect == button.rect and back.label_rect is None

    @pytest.mark.parametrize("placement", [p for p in PLACEMENTS if p != "inside"])
    @pytest.mark.parametrize(
        "corner", [(0, 0), (1600, 0), (0, 900), (1600, 900)], ids=["tl", "tr", "bl", "br"]
    )
    def test_a_box_too_small_keeps_its_picture_and_stays_in_the_menu(
        self, placement: Placement, corner: tuple[int, int]
    ) -> None:
        button = video(Rect(*corner, 320, 180))
        button.font = FontStyle(size=72)
        made = self.placed(button, placement)
        assert FRAME.contains(made.footprint())
        assert (made.rect.width, made.rect.height) == (320, 180)
        assert not made.rect.intersects(made.active_label() or made.rect.moved(2000, 0))

    def test_a_label_far_from_its_picture_only_moves(self) -> None:
        button = video(Rect(600, 300, 320, 180), Rect(0, 500, 320, 60))
        rect, label = placed_label(button, "right", FRAME)
        assert rect == button.rect and label is not None


def put(
    memory: PlacementMemory, button: Button, placement: Placement, menu_id: str = "menu"
) -> None:
    """Places the label of ``button`` as a front end does: with what the memory gives."""
    button.rect, button.label_rect = memory.place(menu_id, button, placement, FRAME)


class TestARunOfPlacements:
    """Placements one after another start from the box that the button had before the first of
    them, whatever their plates add to what it covers meanwhile.
    """

    #: Too low for a plate under or above it, or too narrow for one beside it.
    SMALL = {"low": Rect(760, 495, 400, 90), "narrow": Rect(800, 450, 320, 180)}
    APART: tuple[Placement, ...] = ("below", "right", "left", "above")

    @pytest.mark.parametrize("box", SMALL.values(), ids=SMALL)
    @pytest.mark.parametrize("side", APART)
    def test_inside_gives_the_box_back(self, box: Rect, side: Placement) -> None:
        button, memory = video(box), PlacementMemory()
        put(memory, button, side)
        put(memory, button, "inside")
        assert (button.rect, button.label_rect) == (box, None)

    @pytest.mark.parametrize("box", SMALL.values(), ids=SMALL)
    def test_every_side_in_turn_splits_the_box_of_before_the_first(self, box: Rect) -> None:
        button, memory = video(box), PlacementMemory()
        for side in (*self.APART, "below", "below", "right", "right"):
            put(memory, button, side)
            assert (button.rect, button.label_rect) == placed_label(video(box), side, FRAME)
        put(memory, button, "inside")
        assert (button.rect, button.label_rect) == (box, None)

    @pytest.mark.parametrize("box", SMALL.values(), ids=SMALL)
    @pytest.mark.parametrize("side", APART)
    def test_the_box_moves_with_the_button(self, box: Rect, side: Placement) -> None:
        button, memory = video(box), PlacementMemory()
        put(memory, button, side)
        button.rect = button.rect.moved(-300, 120)
        put(memory, button, "inside")
        assert (button.rect, button.label_rect) == (box.moved(-300, 120), None)

    @pytest.mark.parametrize(
        ("side", "box"),
        [
            ("below", Rect(760, 990, 400, 90)),
            ("above", Rect(760, 0, 400, 90)),
            ("right", Rect(1600, 450, 320, 180)),
            ("left", Rect(0, 450, 320, 180)),
        ],
    )
    def test_a_box_pushed_from_the_edge_by_its_plate_comes_back(
        self, side: Placement, box: Rect
    ) -> None:
        button, memory = video(box), PlacementMemory()
        put(memory, button, side)
        assert button.rect != box  # the plate needed the room
        put(memory, button, "inside")
        assert (button.rect, button.label_rect) == (box, None)

    @pytest.mark.parametrize(
        ("side", "box", "move"),
        [
            ("below", Rect(760, 990, 400, 90), (0, -400)),
            ("above", Rect(760, 0, 400, 90), (0, 400)),
            ("right", Rect(1600, 450, 320, 180), (-600, 0)),
            ("left", Rect(0, 450, 320, 180), (600, 0)),
        ],
    )
    def test_a_button_pushed_then_moved_stays_where_it_was_put(
        self, side: Placement, box: Rect, move: tuple[int, int]
    ) -> None:
        button, memory = video(box), PlacementMemory()
        put(memory, button, side)
        button.rect = button.rect.moved(*move)
        put_there = (button.rect, button.label_rect)
        put(memory, button, side)  # the place it has already
        assert (button.rect, button.label_rect) == put_there
        put(memory, button, "inside")
        assert (button.rect, button.label_rect) == (put_there[0], None)
        put(memory, button, side)
        assert (button.rect, button.label_rect) == put_there

    @pytest.mark.parametrize(
        ("side", "box", "move"),
        [
            ("below", Rect(760, 990, 400, 90), (-300, 0)),
            ("above", Rect(760, 0, 400, 90), (300, 0)),
            ("right", Rect(1600, 450, 320, 180), (0, -200)),
            ("left", Rect(0, 450, 320, 180), (0, 200)),
        ],
    )
    def test_a_move_along_the_other_axis_leaves_the_push_to_take_back(
        self, side: Placement, box: Rect, move: tuple[int, int]
    ) -> None:
        """A row pushed up from the bottom edge, then spread out again, say."""
        button, memory = video(box), PlacementMemory()
        put(memory, button, side)
        button.rect = button.rect.moved(*move)
        put(memory, button, "inside")
        assert (button.rect, button.label_rect) == (box.moved(*move), None)

    @pytest.mark.parametrize("side", APART)
    def test_the_side_that_a_label_already_has_keeps_the_boxes(self, side: Placement) -> None:
        """A button made with its label apart (a chapter menu, a project opened again): choosing
        that side does not cut its picture again, nor after other sides."""
        button, memory = video(Rect(800, 450, 320, 180), SIDES[side]), PlacementMemory()
        made = (button.rect, button.label_rect)
        put(memory, button, side)
        assert (button.rect, button.label_rect) == made
        for other in self.APART:
            put(memory, button, other)
        put(memory, button, side)
        assert (button.rect, button.label_rect) == made

    def test_a_label_moved_alone_starts_from_what_the_button_covers(self) -> None:
        button, memory = video(self.SMALL["low"]), PlacementMemory()
        put(memory, button, "below")
        assert button.label_rect is not None
        button.label_rect = button.label_rect.moved(0, 4)
        covered = button.footprint()
        put(memory, button, "inside")
        assert (button.rect, button.label_rect) == (covered, None)

    def test_a_button_resized_starts_from_what_it_covers(self) -> None:
        button, memory = video(self.SMALL["narrow"]), PlacementMemory()
        put(memory, button, "right")
        assert button.label_rect is not None
        wider = replace(button.rect, width=340)
        button.label_rect = label_after_resize(button.rect, wider, button.label_rect)
        button.rect = wider
        covered = button.footprint()
        put(memory, button, "inside")
        assert (button.rect, button.label_rect) == (covered, None)

    def test_a_state_come_back_to_starts_from_the_box_of_its_own_run(self) -> None:
        box = self.SMALL["narrow"]
        button, memory = video(box), PlacementMemory()
        put(memory, button, "right")
        at_the_right = (button.rect, button.label_rect)
        put(memory, button, "below")
        button.rect, button.label_rect = Rect(100, 100, 640, 360), None
        put(memory, button, "below")  # another run, from another box
        button.rect, button.label_rect = at_the_right  # undone back to
        put(memory, button, "inside")
        assert (button.rect, button.label_rect) == (box, None)

    def test_an_undo_gets_the_box_of_its_own_place(self) -> None:
        """A run from a place that needed no push, one from another place that did, then an undo
        back to the first: the push of the second is not taken back from it."""
        box = Rect(300, 926, 400, 90)
        button, memory = video(box), PlacementMemory()
        put(memory, button, "below")
        assert button.rect == box  # at the edge of the menu already
        first = (button.rect, button.label_rect)
        put(memory, button, "inside")
        button.rect = Rect(760, 990, 400, 90)
        put(memory, button, "below")
        assert button.rect.y == 926  # pushed up
        button.rect, button.label_rect = first  # undone back to
        put(memory, button, "inside")
        assert (button.rect, button.label_rect) == (box, None)

    def test_a_box_with_its_label_inside_is_its_own_start(self) -> None:
        button, memory = video(Rect(1800, 450, 320, 180)), PlacementMemory()  # typed too far
        put(memory, button, "inside")
        assert button.rect == Rect(1600, 450, 320, 180)
        button.rect = Rect(400, 450, 320, 180)
        put(memory, button, "inside")
        assert button.rect == Rect(400, 450, 320, 180)

    def test_a_start_typed_past_the_edge_is_kept_inside_the_menu(self) -> None:
        button, memory = video(Rect(1800, 495, 400, 90)), PlacementMemory()
        put(memory, button, "below")
        assert button.rect.x == 1520
        button.rect = button.rect.moved(-1000, 0)
        put(memory, button, "inside")
        assert button.rect == Rect(520, 495, 400, 90)

    def test_a_start_is_of_one_button_of_one_menu(self) -> None:
        button, memory = video(self.SMALL["low"]), PlacementMemory()
        put(memory, button, "below", menu_id="a")
        own = (button.rect, button.label_rect)
        assert memory.start("b", button) == own
        assert memory.start("a", replace(button, id="a copy")) == own
        assert memory.start("a", button) != own


class TestWhatIsKept:
    def test_a_project_keeps_the_label(self) -> None:
        button = video(Rect(600, 300, 320, 180), SIDES["left"])
        read = project_from_dict(project_to_dict(project_of(button)))
        (found,) = read.menus[0].buttons()
        assert found.label_rect == SIDES["left"]

    def test_the_clipboard_keeps_it(self) -> None:
        button = video(Rect(600, 300, 320, 180), SIDES["above"])
        (found,) = decode_elements(encode_elements([button]))
        assert isinstance(found, Button) and found.label_rect == SIDES["above"]
