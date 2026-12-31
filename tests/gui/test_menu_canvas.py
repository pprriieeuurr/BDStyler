"""What the menu editor shows around and over a menu: the canvas of the interface and the shadow
of the menu, the room left around it when it is fitted, the numbers of the buttons, the place of
dragged images, and nothing of the editor in simulation.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, QRect, QRectF, QSizeF, Qt, QUrl
from PySide6.QtGui import QColor, QDragEnterEvent, QDragLeaveEvent, QImage
from PySide6.QtWidgets import QApplication

from bdstyler.core.standard_popup import standard_popup
from bdstyler.gui.design import tokens
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor import items
from bdstyler.gui.menu_editor.scene import MenuScene
from bdstyler.gui.menu_editor.view import MenuView
from bdstyler.models import (
    AudioStreamInfo,
    Background,
    Button,
    Chapter,
    MediaInfo,
    Menu,
    MenuResolution,
    Project,
    Rect,
    Title,
    TrackSelection,
    VideoStreamInfo,
)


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


def test_the_handles_of_a_selected_button_leave_its_number_whole(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A button of a pop-up menu stands close to its neighbors: its number stays inside it, where
    the handles, painted after the button, bit into it.
    """
    languages = ("fre", "eng", "ger")
    film = Title(name="Film", source_path=Path("film.mkv"))
    film.media = MediaInfo(
        path=Path("film.mkv"),
        duration_ms=3_600_000,
        video=VideoStreamInfo(index=0, codec="h264", width=1920, height=1080),
        audio=[
            AudioStreamInfo(index=index, codec="ac3", channels=6, language=language)
            for index, language in enumerate(languages, 1)
        ],
    )
    film.audio_tracks = [
        TrackSelection(stream_index=index, language=language)
        for index, language in enumerate(languages, 1)
    ]
    film.chapters = [Chapter(time_ms=300_000 * number) for number in range(10)]
    project = Project.new("Film")
    project.add_title(film)
    menu = standard_popup(project, film)
    project.menus.append(menu)
    placed: dict[str, tuple[QPointF, float]] = {}
    badge_place = items.badge_place

    def recorded(button: Button, size: QSizeF, zoom: float, **how: bool) -> tuple[QPointF, float]:
        placed[button.id] = badge_place(button, size, zoom, **how)
        return placed[button.id]

    monkeypatch.setattr(items, "badge_place", recorded)
    scene = MenuScene(ProjectDocument(project), menu.id)
    view = MenuView(scene)
    view.resize(1400, 850)
    view.show()
    view.set_zoom(0.3)  # the small buttons are 18 px high on screen
    chapter = next(button for button in menu.buttons() if button.label == "3")
    scene.select_ids([chapter.id])
    with_handles = grabbed(view)

    item = scene.item_for(chapter.id)
    assert isinstance(item, items.ButtonItem)
    place, radius = placed[chapter.id]
    number = view.viewportTransform().map(item.mapToScene(place))
    squares = [
        handle.deviceTransform(view.viewportTransform()).mapRect(handle.boundingRect())
        for handle in item.handles()
        if handle.isVisible()
    ]
    inner = radius - 1
    ratio = with_handles.devicePixelRatio()
    assert any(
        math.dist(
            (number.x(), number.y()),
            (
                min(max(number.x(), square.left()), square.right()),
                min(max(number.y(), square.top()), square.bottom()),
            ),
        )
        < inner
        for square in squares
    )  # a handle stands where the number is

    scene.set_show_badges(False)  # without numbers, the handles are whole
    grabbed(view)
    assert all(item.clear_of_the_number(handle) is None for handle in item.handles())
    scene.set_show_badges(True)

    monkeypatch.setattr(items, "_paint_handle", lambda *_args: None)
    scene.update()
    without_handles = grabbed(view)
    for x in range(int((number.x() - inner) * ratio), int((number.x() + inner) * ratio) + 1):
        for y in range(int((number.y() - inner) * ratio), int((number.y() + inner) * ratio) + 1):
            if math.dist(((x + 0.5) / ratio, (y + 0.5) / ratio), (number.x(), number.y())) < inner:
                assert with_handles.pixel(x, y) == without_handles.pixel(x, y), (x, y)
    view.close()


def test_a_handle_of_a_label_that_stands_on_the_number_stays_whole(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A label laid over the picture near its corner puts a handle of its plate right on the
    number of the button: cut out, it could not be seen, and the mouse would still take it.
    """
    title = Title(name="Film", source_path=Path("film.mkv"))
    project = Project.new("Film")
    project.add_title(title)
    menu = Menu(name="M")
    button = Button(
        rect=Rect(400, 400, 160, 90),
        label="Film",
        thumbnail_title_id=title.id,
        label_rect=Rect(20, 20, 130, 50),
    )
    menu.elements.append(button)
    menu.default_button_id = button.id
    project.menus.append(menu)
    placed: dict[str, tuple[QPointF, float]] = {}
    badge_place = items.badge_place

    def recorded(button: Button, size: QSizeF, zoom: float, **how: bool) -> tuple[QPointF, float]:
        placed[button.id] = badge_place(button, size, zoom, **how)
        return placed[button.id]

    monkeypatch.setattr(items, "badge_place", recorded)
    scene = MenuScene(ProjectDocument(project), menu.id)
    view = MenuView(scene)
    view.resize(1100, 700)
    view.show()
    view.set_zoom(0.6)
    scene.select_ids([button.id])
    scene.select_label(button.id)
    shown = grabbed(view)

    item = scene.item_for(button.id)
    assert isinstance(item, items.ButtonItem)
    place, radius = placed[button.id]
    number = view.viewportTransform().map(item.mapToScene(place))
    (corner,) = [each for each in item.label_parts()[1:] if each.anchor.name == "NW"]
    square = corner.deviceTransform(view.viewportTransform()).mapRect(corner.boundingRect())
    center = square.center()
    assert math.dist((center.x(), center.y()), (number.x(), number.y())) <= radius
    corner.setVisible(False)
    without = grabbed(view)
    ratio = shown.devicePixelRatio()
    area = QRectF(square.topLeft() * ratio, square.size() * ratio).toAlignedRect()
    assert shown.copy(area) != without.copy(area)
    view.close()


def test_a_warm_main_color_keeps_the_number_of_the_default_button_apart(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tokens, "_current", tokens.theme("orange"))
    assert items._badge_color(False).hslSaturation() < 80  # gray, not orange
    monkeypatch.setattr(tokens, "_current", tokens.theme("teal"))
    assert items._badge_color(False) == QColor(tokens.current().accent_strong)
