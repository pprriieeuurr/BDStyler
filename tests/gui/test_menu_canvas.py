"""What the menu editor shows around and over a menu: the canvas of the interface and the shadow
of the menu, the room left around it when it is fitted, the numbers of the buttons, the place of
dragged images, and nothing of the editor in simulation.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, QRect, QSizeF, Qt, QUrl
from PySide6.QtGui import QColor, QDragEnterEvent, QDragLeaveEvent, QImage
from PySide6.QtWidgets import QApplication

from bdstyler.gui import operations as ops
from bdstyler.gui.design import tokens
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor import items
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import Background, Button, MenuResolution, Rect


@pytest.fixture
def scene(doc: ProjectDocument) -> MenuScene:
    return MenuScene(doc, doc.project.menus[0].id)


@pytest.fixture
def view(qapp: QApplication, scene: MenuScene) -> Iterator[MenuView]:
    view = MenuView(scene)
    view.resize(1100, 700)
    view.show()
    qapp.processEvents()
    yield view
    view.close()


def grabbed(view: MenuView) -> QImage:
    QApplication.processEvents()
    return view.viewport().grab().toImage()


def board(view: MenuView) -> QRect:
    """Where the menu is in the viewport."""
    return view.mapFromScene(view.menu_scene.sceneRect()).boundingRect()


def test_the_menu_is_fitted_with_room_around_it(view: MenuView) -> None:
    area, shown = view.viewport().rect(), board(view)
    margins = (
        shown.left() - area.left(),
        shown.top() - area.top(),
        area.right() - shown.right(),
        area.bottom() - shown.bottom(),
    )
    assert min(margins) >= 45  # 7 % of the smaller side of the view, to the pixel
    assert min(margins) <= 52


def test_the_menu_is_fitted_again_when_its_size_changes(
    view: MenuView, doc: ProjectDocument
) -> None:
    zoom = view.zoom
    doc.apply_menu_field(view.menu_scene.menu_id, "resolution", MenuResolution.HD_720)
    QApplication.processEvents()
    assert view.zoom == pytest.approx(zoom * 1.5, rel=0.01)  # the same room on screen


def test_a_zoom_chosen_by_hand_stays_when_the_size_changes(
    view: MenuView, doc: ProjectDocument
) -> None:
    view.set_zoom(0.25)
    doc.apply_menu_field(view.menu_scene.menu_id, "resolution", MenuResolution.HD_720)
    QApplication.processEvents()
    assert view.zoom == 0.25


@pytest.mark.parametrize("color", ["#336699", "#33669980"])
def test_the_menu_casts_a_shadow_around_it_and_not_over_it(
    view: MenuView, doc: ProjectDocument, color: str
) -> None:
    doc.require_menu(view.menu_scene.menu_id).background = Background(color=color)
    view.menu_scene.update()
    image, shown = grabbed(view), board(view)
    canvas = QColor(tokens.current().canvas)
    assert image.pixelColor(2, 2) == canvas  # far from the menu
    below = image.pixelColor(shown.center().x(), shown.bottom() + 8)
    assert below.lightness() < canvas.lightness()
    free = view.mapFromScene(QPointF(1500, 900))  # no element of the sample menu there
    # inside the menu, near an edge as far from the edges: the same color, without shadow
    edge = QPoint(free.x(), shown.bottom() - 4)
    assert image.pixelColor(edge) == image.pixelColor(free)


def test_simulation_shows_none_of_the_lines_of_the_editor(view: MenuView) -> None:
    scene = view.menu_scene
    view.set_zoom(1.0)  # the grid is drawn
    plain = grabbed(view)
    scene.set_show_grid(True)
    scene.set_show_safe_area(True)
    assert grabbed(view) != plain
    scene.set_simulation(True)
    played = grabbed(view)
    scene.set_show_grid(False)
    scene.set_show_safe_area(False)
    assert grabbed(view) == played


def test_dragged_images_are_shown_where_they_go(
    view: MenuView, tmp_path: Path, qapp: QApplication
) -> None:
    picture = tmp_path / "logo.png"
    image = QImage(4, 4, QImage.Format.Format_ARGB32)
    image.fill(0xFF00AA00)
    assert image.save(str(picture))
    mime = QMimeData()  # the event does not own it
    mime.setUrls([QUrl.fromLocalFile(str(picture))])
    before = grabbed(view)
    event = QDragEnterEvent(
        QPoint(200, 150),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    view.dragEnterEvent(event)
    assert event.isAccepted()
    assert grabbed(view) != before
    view.dragLeaveEvent(QDragLeaveEvent())
    assert grabbed(view) == before


@pytest.mark.parametrize(
    ("button", "beside"),
    [
        (Button(rect=Rect(0, 0, 740, 100), label="Vidéo 1"), True),  # a wide one
        (Button(rect=Rect(0, 0, 90, 90), label="1"), False),  # a small square one
        (Button(rect=Rect(0, 0, 360, 90), label="A label as wide as the button"), False),
        (Button(rect=Rect(0, 0, 740, 300), label="Film", thumbnail_title_id="t"), False),
    ],
)
def test_the_number_of_a_button_is_beside_its_label_or_in_its_corner(
    qapp: QApplication, button: Button, beside: bool
) -> None:
    size = QSizeF(button.rect.width, button.rect.height)
    zoom = 0.35
    place, radius = items.badge_place(button, size, zoom)
    assert 6.5 <= radius <= 14
    if beside:
        assert place.y() == size.height() / 2
        assert place.x() * zoom - radius >= 0
    else:
        assert place.x() == place.y()  # the top-left corner
        assert radius <= 11


def test_the_number_of_a_small_button_stands_astride_its_corner(qapp: QApplication) -> None:
    """Inside the corner, it hid the button; on the corner of a selected one, its handle hid it."""
    button = Button(rect=Rect(0, 0, 90, 90), label="1")
    size = QSizeF(90, 90)
    place, radius = items.badge_place(button, size, 0.35)  # 31 px on screen
    assert place == QPointF(0, 0)
    place, radius = items.badge_place(button, size, 0.35, handled=True)
    assert place.x() == place.y() < 0
    handle_corner = -4.5  # the handle is a square of 9 px on the corner of the button
    assert math.hypot(place.x() * 0.35 - handle_corner, place.y() * 0.35 - handle_corner) > radius
    place, radius = items.badge_place(button, size, 1.0)  # large enough: inside, as it was
    assert place.x() - radius == 3


def test_a_button_too_small_on_screen_has_no_number(view: MenuView) -> None:
    scene = view.menu_scene
    view.set_zoom(0.2)  # the buttons of the sample menu are 18 px high
    without = grabbed(view)
    scene.set_show_badges(False)
    assert grabbed(view) == without
    view.set_zoom(0.3)  # 27 px
    scene.set_show_badges(True)
    numbered = grabbed(view)
    scene.set_show_badges(False)
    assert grabbed(view) != numbered


def test_a_warm_main_color_keeps_the_number_of_the_default_button_apart(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tokens, "_current", tokens.theme("orange"))
    assert items._badge_color(False).hslSaturation() < 80  # gray, not orange
    monkeypatch.setattr(tokens, "_current", tokens.theme("teal"))
    assert items._badge_color(False) == QColor(tokens.current().accent_strong)


def test_an_empty_menu_says_how_to_fill_it(view: MenuView, doc: ProjectDocument) -> None:
    """In the middle of the menu, on a pill that shows on any background; not in simulation."""
    scene = view.menu_scene
    middle = board(view).center()
    pill = QColor(tokens.current().panel)
    drawn = grabbed(view)
    assert drawn.pixelColor(middle) != pill  # the sample menu has its elements
    ids = [element.id for element in doc.require_menu(scene.menu_id).elements]
    ops.delete_elements(doc, scene.menu_id, ids)
    hinted = grabbed(view)

    def has_pill(image: QImage) -> bool:  # beside the words, which are in the middle
        return any(image.pixelColor(middle.x() + x, middle.y()) == pill for x in range(-180, 181))

    assert has_pill(hinted) and not has_pill(drawn)
    scene.set_simulation(True)
    assert not has_pill(grabbed(view))
