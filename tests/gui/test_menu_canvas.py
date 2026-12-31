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
from PySide6.QtGui import QColor, QDragEnterEvent, QDragLeaveEvent, QImage, QPainter
from PySide6.QtWidgets import QApplication

from bdstyler.core.standard_popup import standard_popup
from bdstyler.gui import operations as ops
from bdstyler.gui.design import tokens
from bdstyler.gui.document import ProjectDocument
from bdstyler.gui.menu_editor import items
from bdstyler.gui.menu_editor.group_handles import GroupHandles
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
    TextElement,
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
    view.set_zoom(0.15)  # the buttons of the sample menu are 13 px high
    without = grabbed(view)
    scene.set_show_badges(False)
    assert grabbed(view) == without
    view.set_zoom(0.2)  # 18 px: a small window shows a button of a template at this height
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


@pytest.mark.parametrize("what", ["several items", "a text above"])
def test_no_handle_stands_on_the_number_of_a_small_button(
    qapp: QApplication, doc: ProjectDocument, monkeypatch: pytest.MonkeyPatch, what: str
) -> None:
    """The handles around several items and those of a text apart stand on the corner of a
    button too: its number moves outside then, as for its own handles.
    """
    menu = doc.project.menus[0]
    play, scenes = menu.get_button("btn-play"), menu.get_button("btn-scenes")
    assert play is not None and scenes is not None
    play.rect, scenes.rect = Rect(160, 400, 160, 90), Rect(160, 520, 160, 90)
    if what == "a text above":
        play.thumbnail_title_id = doc.project.titles[0].id
        play.label_rect = Rect(0, -60, 160, 60)  # from the corner of the picture
    placed: dict[str, tuple[QPointF, float]] = {}
    badge_place = items.badge_place

    def recorded(button: Button, size: QSizeF, zoom: float, **how: bool) -> tuple[QPointF, float]:
        placed[button.id] = badge_place(button, size, zoom, **how)
        return placed[button.id]

    monkeypatch.setattr(items, "badge_place", recorded)
    scene = MenuScene(doc, menu.id)
    view = MenuView(scene)
    view.resize(1100, 700)
    view.show()
    view.set_zoom(0.35)  # the buttons are 31 px high on screen
    if what == "a text above":
        scene.select_ids([play.id])
        scene.select_label(play.id)
        parts = scene.item_for(play.id)
        assert isinstance(parts, items.ButtonItem)
        handles = parts.label_parts()[1:]  # without the plate itself
    else:
        scene.select_ids([play.id, scenes.id])
        handles = scene.group_handles()
    grabbed(view)

    place, radius = placed[play.id]
    item = scene.item_for(play.id)
    assert item is not None
    number = view.mapFromScene(item.mapToScene(place))
    shown = [handle for handle in handles if handle.isVisible()]
    assert shown
    for handle in shown:
        square = handle.deviceTransform(view.viewportTransform()).mapRect(handle.boundingRect())
        nearest = QPointF(
            min(max(number.x(), square.left()), square.right()),
            min(max(number.y(), square.top()), square.bottom()),
        )
        apart = math.hypot(nearest.x() - number.x(), nearest.y() - number.y())
        assert apart > radius - 2, handle
    view.close()


@pytest.mark.parametrize("selected", [False, True])
@pytest.mark.parametrize("neighbor", ["a button", "a text"])
def test_the_number_of_a_button_never_goes_onto_a_neighbor(
    qapp: QApplication,
    doc: ProjectDocument,
    monkeypatch: pytest.MonkeyPatch,
    neighbor: str,
    selected: bool,
) -> None:
    """Outside its button (astride its corner, or clear of its handles), the number of a button
    that stands close under another one, or under a title, would be read as theirs and hide their
    words: it stays in its own button then.
    """
    menu = doc.project.menus[0]
    play, scenes = menu.get_button("btn-play"), menu.get_button("btn-scenes")
    assert play is not None and scenes is not None
    scenes.rect = Rect(160, 492, 160, 90)
    if neighbor == "a button":
        play.rect = Rect(60, 400, 200, 90)  # 2 menu pixels above, and further left
    else:
        play.rect = Rect(800, 400, 160, 90)
        title = next(element for element in menu.elements if isinstance(element, TextElement))
        title.rect = Rect(0, 436, 640, 90)  # its words, at the top of its box, end at the button
    placed: dict[str, tuple[QPointF, float]] = {}
    badge_place = items.badge_place

    def recorded(button: Button, size: QSizeF, zoom: float, **how: bool) -> tuple[QPointF, float]:
        placed[button.id] = badge_place(button, size, zoom, **how)
        return placed[button.id]

    monkeypatch.setattr(items, "badge_place", recorded)
    scene = MenuScene(doc, menu.id)
    view = MenuView(scene)
    view.resize(1100, 700)
    view.show()
    view.set_zoom(0.35)  # the buttons are 31 px high on screen
    if selected:
        scene.select_ids([scenes.id])
    grabbed(view)

    place, radius = placed[scenes.id]
    assert place.x() * 0.35 - radius >= 0 and place.y() * 0.35 - radius >= 0
    view.close()


@pytest.mark.parametrize("zoom", [0.35, 0.45])
def test_the_numbers_of_a_pop_up_menu_stay_off_its_labels(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch, zoom: float
) -> None:
    """Its buttons are 14 menu pixels apart, less than the radius of a number seen from afar: each
    number took the next button, or the empty end of the caption of its row, for something to keep
    off, went into its own small button and hid its label.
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
    view = MenuView(MenuScene(ProjectDocument(project), menu.id))
    view.resize(1400, 850)
    view.show()
    view.set_zoom(zoom)
    grabbed(view)

    assert len(placed) == len(menu.buttons()) > 10
    for button in menu.buttons():
        size = QSizeF(button.rect.width, button.rect.height)
        place, radius = placed[button.id]
        usual, usual_radius = badge_place(button, size, zoom)
        assert (place.x(), place.y(), radius) == pytest.approx(
            (usual.x(), usual.y(), usual_radius), abs=0.01
        ), button.label
    view.close()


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


def test_the_number_of_a_wide_button_stays_beside_a_label_that_leaves_little_room(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Astride the corner of a button that shows no box, its number stood apart from it."""
    button = Button(rect=Rect(0, 0, 360, 54), label="Reproducir")  # 126 x 19 px on screen
    size = QSizeF(360, 54)
    monkeypatch.setattr(items, "_label_start", lambda *_args: 15 / 0.35)  # 13 px of room
    place, radius = items.badge_place(button, size, 0.35)
    assert place.y() == size.height() / 2
    assert place.x() * 0.35 + radius == pytest.approx(13)  # just before the label
    assert place.x() > 0
    monkeypatch.setattr(items, "_label_start", lambda *_args: 6 / 0.35)  # none
    place, radius = items.badge_place(button, size, 0.35)
    assert place == QPointF(0, 0)  # astride the corner


def test_the_number_beside_a_label_is_clear_of_the_handle_of_its_side(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The handle in the middle of the left side of a selected button stood on its number."""
    button = Button(rect=Rect(0, 0, 360, 60), label="Lire")  # 126 x 21 px on screen
    size = QSizeF(360, 60)
    reach = items._ResizeHandle.SIZE / 2 + 0.75  # half of its border goes past the square
    for room in (60, 25):  # px on screen, left of the label
        monkeypatch.setattr(items, "_label_start", lambda *_args, room=room: room / 0.35)
        place, radius = items.badge_place(button, size, 0.35, handled=True)
        assert place.y() == size.height() / 2
        assert reach < place.x() * 0.35 - radius
        assert place.x() * 0.35 + radius <= room


def test_the_frame_of_a_selection_is_as_thin_on_a_dense_screen(view: MenuView) -> None:
    scene = view.menu_scene
    scene.select_ids([button.id for button in scene.menu().buttons()][:2])
    box = scene._group.box()
    assert box is not None

    def thickness(ratio: int) -> int:
        """Pixels of the screen across the left side of the frame."""
        image = QImage(960 * ratio, 540 * ratio, QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(ratio)
        image.fill(0)
        painter = QPainter(image)
        painter.scale(0.5, 0.5)
        scene._group.paint_frame(painter)
        painter.end()
        scale = 0.5 * ratio
        middle = round(box.center().x() * scale)
        rows = range(round((box.top() + 40) * scale), round((box.bottom() - 40) * scale))
        return max(sum(image.pixelColor(x, y).alpha() > 0 for x in range(middle)) for y in rows)

    assert thickness(1) == thickness(2) == 1


def test_the_frame_of_a_selection_stops_at_its_handles(
    view: MenuView, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scene paints it over the items: its dashes crossed the squares of the handles."""
    scene = view.menu_scene
    scene.select_ids([button.id for button in scene.menu().buttons()][:2])
    framed = grabbed(view)
    squares = [
        handle.deviceTransform(view.viewportTransform()).mapRect(handle.boundingRect())
        for handle in scene.group_handles()
    ]
    monkeypatch.setattr(GroupHandles, "paint_frame", lambda *_args: None)
    scene.update()
    bare = grabbed(view)
    assert len(squares) == 8 and framed != bare  # the frame shows
    for square in squares:
        assert framed.copy(square.toAlignedRect()) == bare.copy(square.toAlignedRect())
