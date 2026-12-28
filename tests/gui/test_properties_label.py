"""The inspector places the label of a video button apart from its picture, and back: the check
box, the four places, the fields of its box and those of the picture it follows, for one button
and for several (issue #47).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from PySide6.QtWidgets import QApplication, QCheckBox, QPushButton, QSpinBox

from bdstyler.core.project_io import project_from_dict, project_to_dict
from bdstyler.gui import operations as ops
from bdstyler.gui.commands import SetFieldCommand
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.properties_panel import PropertiesPanel, ValueCombo
from bdstyler.i18n import tr
from bdstyler.models import Button, Rect, validate_project

#: A video button of 640 × 360, in the middle of the menu: large enough for every place to split
#: its box.
PICTURE = Rect(640, 360, 640, 360)
#: Too low for a plate under or above it, or too narrow for one beside it: a label apart makes
#: the button cover more.
SMALL = {"low": Rect(760, 495, 400, 90), "narrow": Rect(800, 450, 320, 180)}


def button_of(doc: ProjectDocument, element_id: str = "btn-play") -> Button:
    element = doc.require_element(doc.project.menus[0].id, element_id)
    assert isinstance(element, Button)
    return element


@pytest.fixture
def video(doc: ProjectDocument) -> Button:
    """``btn-play`` shows the film, on the box ``PICTURE``."""
    button = button_of(doc)
    button.rect = PICTURE
    button.thumbnail_title_id = doc.project.titles[0].id
    return button


@pytest.fixture
def panel(qapp: QApplication, doc: ProjectDocument) -> Iterator[PropertiesPanel]:
    panel = PropertiesPanel()
    doc.elementChanged.connect(panel.on_element_changed)
    doc.menuChanged.connect(panel.on_menu_changed)
    yield panel
    panel.set_context(None, None, [])
    panel.deleteLater()


def show(panel: PropertiesPanel, doc: ProjectDocument, *ids: str) -> None:
    panel.set_context(doc, doc.project.menus[0].id, ids)


def box(panel: PropertiesPanel) -> QCheckBox:
    (found,) = [
        b for b in panel.findChildren(QCheckBox) if b.text() == tr("Texte séparé de l'image")
    ]
    return found


def place(panel: PropertiesPanel, placement: str) -> QPushButton:
    (found,) = panel.findChildren(QPushButton, f"labelPlace-{placement}")
    return found


def spin(panel: PropertiesPanel, name: str) -> QSpinBox:
    (found,) = [s for s in panel.findChildren(QSpinBox) if s.accessibleName() == tr(name)]
    return found


def label_fields(panel: PropertiesPanel) -> list[QSpinBox]:
    return [
        spin(panel, name)
        for name in (
            "Position horizontale du texte",
            "Position verticale du texte",
            "Largeur du texte",
            "Hauteur du texte",
        )
    ]


def fields_hidden(panel: PropertiesPanel) -> bool:
    return all(field.parentWidget().isHidden() for field in label_fields(panel))


class TestOneButton:
    def test_checking_places_the_label_under_the_picture(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button
    ) -> None:
        show(panel, doc, video.id)
        assert not box(panel).isChecked() and fields_hidden(panel)
        box(panel).setChecked(True)
        label = video.active_label()
        assert label is not None and label.y >= video.rect.bottom
        assert video.footprint() == PICTURE  # what it covers stays
        assert not fields_hidden(panel)
        assert [f.value() for f in label_fields(panel)] == [
            label.x,
            label.y,
            label.width,
            label.height,
        ]
        assert doc.undo_stack.count() == 1
        box(panel).setChecked(False)
        assert video.rect == PICTURE and video.label_rect is None and fields_hidden(panel)
        doc.undo_stack.undo()
        assert box(panel).isChecked() and video.footprint() == PICTURE

    @pytest.mark.parametrize("placement", ["below", "above", "right", "left"])
    def test_each_place(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button, placement: str
    ) -> None:
        show(panel, doc, video.id)
        place(panel, placement).click()
        label = video.active_label()
        assert label is not None and video.footprint() == PICTURE
        assert {
            "below": label.y >= video.rect.bottom,
            "above": label.bottom <= video.rect.y,
            "right": label.x >= video.rect.right,
            "left": label.right <= video.rect.x,
        }[placement]
        place(panel, placement).click()  # the same again: nothing to undo
        assert doc.undo_stack.count() == 1

    def test_a_plate_too_narrow_beside_goes_outside_the_box(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button
    ) -> None:
        video.rect = Rect(800, 450, 320, 180)  # 45 % of it is under four letters high
        show(panel, doc, video.id)
        place(panel, "right").click()
        assert video.rect == Rect(800, 450, 320, 180)  # the picture keeps its box
        assert video.active_label() == Rect(1128, 450, 160, 180)
        box(panel).setChecked(False)  # beside it, yet the button gets its box back
        assert video.rect == Rect(800, 450, 320, 180) and video.label_rect is None

    def test_a_label_far_away_is_only_dropped(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button
    ) -> None:
        video.label_rect = Rect(0, 600, 640, 60)
        show(panel, doc, video.id)
        box(panel).setChecked(False)
        assert video.rect == PICTURE and video.label_rect is None

    def test_the_controls_wait_for_a_video(
        self, doc: ProjectDocument, panel: PropertiesPanel
    ) -> None:
        show(panel, doc, "btn-play")
        assert box(panel).isHidden() and place(panel, "below").parentWidget().isHidden()
        assert fields_hidden(panel)

    def test_the_fields_of_the_label_move_and_resize_it_alone(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button
    ) -> None:
        show(panel, doc, video.id)
        place(panel, "below").click()
        picture, before = video.rect, video.label_rect
        x, _y, width, _height = label_fields(panel)
        for value in (7, 70, 700):
            x.setValue(value)
        width.setValue(100)
        assert video.rect == picture
        label = video.active_label()
        assert label is not None and (label.x, label.width) == (700, 100)
        assert doc.undo_stack.count() == 2  # the placement, then the fields
        doc.undo_stack.undo()
        assert video.label_rect == before

    @pytest.mark.parametrize(
        "label, followed",
        [
            (Rect(648, 0, 200, 360), Rect(998, 0, 200, 360)),  # beside: with the right edge
            (Rect(0, 368, 640, 60), Rect(0, 368, 990, 60)),  # below, as wide: stays as wide
            # over the picture: followed from where it was, not from the sizes being typed
            (Rect(100, 100, 100, 40), Rect(100, 100, 100, 40)),
        ],
    )
    def test_the_label_follows_the_picture_as_typed_from_the_start(
        self,
        doc: ProjectDocument,
        panel: PropertiesPanel,
        video: Button,
        label: Rect,
        followed: Rect,
    ) -> None:
        video.label_rect = label
        show(panel, doc, video.id)
        width = spin(panel, "Largeur")
        for value in (9, 99, 990):
            width.setValue(value)
        assert video.rect == Rect(640, 360, 990, 360) and video.label_rect == followed
        assert doc.undo_stack.count() == 1
        active = video.active_label()
        assert active is not None
        assert [f.value() for f in label_fields(panel)] == [
            active.x,
            active.y,
            active.width,
            active.height,
        ]
        doc.undo_stack.undo()
        assert video.rect == PICTURE and video.label_rect == label

    def test_a_position_typed_moves_both(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button
    ) -> None:
        video.label_rect = Rect(0, 368, 640, 60)
        show(panel, doc, video.id)
        spin(panel, "Position horizontale").setValue(100)
        assert video.rect.x == 100 and video.label_rect == Rect(0, 368, 640, 60)

    def test_choosing_a_video_shows_the_rows(
        self, doc: ProjectDocument, panel: PropertiesPanel
    ) -> None:
        button = button_of(doc)
        button.rect, button.label_rect = PICTURE, Rect(0, 368, 640, 60)
        show(panel, doc, button.id)
        assert box(panel).isHidden() and fields_hidden(panel)
        titles = [
            c
            for c in panel.findChildren(ValueCombo)
            if c.itemText(0) == tr("(aucune — texte seul)")
        ]
        (title_combo,) = titles
        title_combo.setCurrentIndex(1)
        title_combo.activated.emit(1)
        assert button.thumbnail_title_id is not None
        assert not box(panel).isHidden() and not place(panel, "below").parentWidget().isHidden()
        assert box(panel).isChecked() and not fields_hidden(panel)


class TestARunOfPlacements:
    """Placing the label here and there, then inside, leaves the button the box it had (#47)."""

    @pytest.mark.parametrize("name", SMALL)
    def test_checking_and_unchecking_keeps_the_box(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button, name: str
    ) -> None:
        video.rect = SMALL[name]
        show(panel, doc, video.id)
        box(panel).setChecked(True)
        box(panel).setChecked(False)
        assert (video.rect, video.label_rect) == (SMALL[name], None)
        doc.undo_stack.undo()
        doc.undo_stack.undo()
        assert (video.rect, video.label_rect) == (SMALL[name], None)
        doc.undo_stack.redo()
        doc.undo_stack.redo()
        assert (video.rect, video.label_rect) == (SMALL[name], None)

    @pytest.mark.parametrize("name", SMALL)
    @pytest.mark.parametrize("side", ["below", "above", "right", "left"])
    def test_each_side_then_inside(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button, name: str, side: str
    ) -> None:
        video.rect = SMALL[name]
        show(panel, doc, video.id)
        place(panel, side).click()
        box(panel).setChecked(False)
        assert (video.rect, video.label_rect) == (SMALL[name], None)

    @pytest.mark.parametrize("side", ["right", "left"])
    def test_the_same_side_twice_changes_nothing_more(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button, side: str
    ) -> None:
        video.rect = SMALL["narrow"]
        show(panel, doc, video.id)
        place(panel, side).click()
        placed = (video.rect, video.label_rect)
        place(panel, side).click()
        assert (video.rect, video.label_rect) == placed
        assert doc.undo_stack.count() == 1
        box(panel).setChecked(False)
        assert (video.rect, video.label_rect) == (SMALL["narrow"], None)

    def test_a_button_moved_meanwhile_keeps_its_size(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button
    ) -> None:
        video.rect = SMALL["narrow"]
        show(panel, doc, video.id)
        place(panel, "right").click()
        spin(panel, "Position horizontale").setValue(100)
        box(panel).setChecked(False)
        assert (video.rect, video.label_rect) == (Rect(100, 450, 320, 180), None)

    def test_a_label_moved_alone_is_taken_as_it_is(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button
    ) -> None:
        video.rect = SMALL["low"]
        show(panel, doc, video.id)
        place(panel, "below").click()
        y = label_fields(panel)[1]
        y.setValue(y.value() + 4)
        box(panel).setChecked(False)
        assert (video.rect, video.label_rect) == (Rect(760, 495, 400, 158), None)

    def test_placements_after_an_undo_still_start_from_the_box(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button
    ) -> None:
        video.rect = SMALL["narrow"]
        show(panel, doc, video.id)
        place(panel, "right").click()
        place(panel, "below").click()
        doc.undo_stack.undo()  # back to the label at its right
        box(panel).setChecked(False)
        assert (video.rect, video.label_rect) == (SMALL["narrow"], None)
        doc.undo_stack.undo()
        doc.undo_stack.undo()
        assert (video.rect, video.label_rect) == (SMALL["narrow"], None)
        place(panel, "left").click()
        box(panel).setChecked(False)
        assert (video.rect, video.label_rect) == (SMALL["narrow"], None)

    def test_another_document_has_no_memory_of_the_run(
        self, doc: ProjectDocument, video: Button
    ) -> None:
        video.rect = SMALL["low"]
        menu_id = doc.project.menus[0].id
        ops.place_labels(doc, menu_id, [video.id], "below")
        opened = ProjectDocument(project_from_dict(project_to_dict(doc.project)))
        ops.place_labels(opened, menu_id, [video.id], "inside")
        assert button_of(opened).rect == Rect(760, 495, 400, 154)  # what it covered
        ops.place_labels(doc, menu_id, [video.id], "inside")
        assert video.rect == SMALL["low"]


class TestSeveral:
    def test_four_buttons_in_a_row_get_their_boxes_back(
        self, doc: ProjectDocument, panel: PropertiesPanel
    ) -> None:
        film = doc.project.titles[0].id
        menu = doc.project.menus[0]
        menu.elements[:] = [
            Button(
                id=f"b{i}",
                label=f"Chapitre {i + 1}",
                rect=Rect(240 + 360 * i, 450, 320, 180),
                thumbnail_title_id=film,
            )
            for i in range(4)
        ]
        ids = [element.id for element in menu.elements]
        boxes = [element.rect for element in menu.elements]
        show(panel, doc, *ids)
        place(panel, "right").click()
        place(panel, "inside").click()
        assert [button_of(doc, i).rect for i in ids] == boxes
        assert all(button_of(doc, i).label_rect is None for i in ids)
        assert not [i for i in validate_project(doc.project) if "overlap" in i.code]

    def test_the_places_apply_to_every_video_button_in_one_step(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button
    ) -> None:
        other = button_of(doc, "btn-scenes")
        other.rect = Rect(0, 0, 640, 300)
        other.thumbnail_title_id = doc.project.titles[0].id
        show(panel, doc, video.id, other.id, "btn-extras")
        place(panel, "right").click()
        for button in (video, other):
            label = button.active_label()
            assert label is not None and label.x >= button.rect.right
        assert button_of(doc, "btn-extras").label_rect is None
        assert doc.undo_stack.count() == 1
        place(panel, "inside").click()
        assert video.rect == PICTURE and video.label_rect is None and other.label_rect is None

    @pytest.mark.parametrize("locked_first", [False, True])
    def test_the_places_follow_the_locks(
        self, doc: ProjectDocument, panel: PropertiesPanel, video: Button, locked_first: bool
    ) -> None:
        """A locked button keeps its text where it is: the places show while one is not."""
        other = button_of(doc, "btn-scenes")
        other.thumbnail_title_id = doc.project.titles[0].id
        menu_id = doc.project.menus[0].id

        def lock(locked: bool) -> None:
            for each in (video, other):
                doc.undo_stack.push(
                    SetFieldCommand.for_element(doc, menu_id, each.id, "locked", locked, "Verrou")
                )

        if locked_first:
            lock(True)
        show(panel, doc, video.id, other.id)
        if not locked_first:
            assert not place(panel, "right").parentWidget().isHidden()
            lock(True)
        section = place(panel, "right").parentWidget().parentWidget()
        assert section.isHidden()
        lock(False)
        assert not section.isHidden()

    def test_none_without_a_video_button(
        self, doc: ProjectDocument, panel: PropertiesPanel
    ) -> None:
        show(panel, doc, "btn-play", "btn-scenes")
        assert not panel.findChildren(QPushButton, "labelPlace-right")
