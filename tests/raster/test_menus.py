"""The menus drawn without Qt against those that Qt draws: files, sizes, places and colors."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QBitmap, QColor, QImage, QLinearGradient, QPainter, QRegion

from bdstyler.bdmv.menu_palette import MAX_COLORS, color_count
from bdstyler.bdmv.plan import compile_project
from bdstyler.core.standard_popup import standard_popup
from bdstyler.core.templates import build_template
from bdstyler.core.thumbnail_area import ProjectFrames, layout_of
from bdstyler.core.video_format import apply_video_format
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.gui import menu_raster
from bdstyler.models import (
    RGBA,
    TRANSPARENT,
    Action,
    ActionKind,
    Background,
    BackgroundKind,
    Button,
    ButtonState,
    ButtonStyle,
    FitMode,
    FontStyle,
    ImageElement,
    Menu,
    MenuElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    StateStyle,
    TextAlign,
    TextElement,
    Title,
    TrackSelection,
    VideoFormat,
)
from bdstyler.raster import RasterError, menus
from bdstyler.tasks import BackendUnavailableError

from .picture_support import flat as flat_picture
from .picture_support import style_of

#: The same picture drawn by Qt, then without it.
Pair = tuple[QImage, QImage]
NEEDS_FFMPEG = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required")


def project_with(*elements: MenuElement, background: Background | None = None) -> Project:
    """A project with a single menu, made of these elements; its buttons play the film."""
    project = Project.new("Dessin")
    film = Title(name="Film", source_path=Path("film.mkv"))
    project.add_title(film)
    menu = project.menus[0]
    menu.background = background or Background(color="#203040")
    menu.elements = list(elements)
    if not menu.buttons():
        menu.elements.append(Button(label="Lire"))
    for button in menu.buttons():
        button.actions = [Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)]
    return project


def draw(
    project: Project, folder: Path, fonts: Path, *, frames: ProjectFrames | None = None
) -> list[Pair]:
    """The pictures of the menus: the background first, then the three of each button; ``frames``:
    the pictures of the videos that the buttons show, which both renderers are given.
    """
    plan = compile_project(project)
    theirs = menu_raster.render_menu_assets(project, plan, folder / "qt", frames=frames)
    ours = menus.render_menu_assets(project, plan, folder / "ours", fonts, frames=frames)
    names = [path.relative_to(folder / "qt") for path in theirs]
    assert [path.relative_to(folder / "ours") for path in ours] == names
    pairs = [(QImage(str(qt)), QImage(str(our))) for qt, our in zip(theirs, ours, strict=True)]
    for qt, our in pairs:
        assert our.size() == qt.size()
        assert our.hasAlphaChannel() == qt.hasAlphaChannel()
    return pairs


def difference(pair: Pair, levels: int) -> float:
    """Share of the channels further apart than that, the colors multiplied by the opacity."""
    qt, our = (image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied) for image in pair)
    channels = zip(bytes(qt.constBits()), bytes(our.constBits()), strict=True)
    return sum(abs(a - b) > levels for a, b in channels if a != b) / qt.sizeInBytes()


def box(image: QImage, color: str, *, other: bool = False) -> tuple[int, int, int, int]:
    """Left, top, right and bottom of what has this opaque color, or of what has another one."""
    mode = Qt.MaskMode.MaskInColor if other else Qt.MaskMode.MaskOutColor
    mask = image.createMaskFromColor(QColor(*RGBA.from_hex(color)).rgba(), mode)
    region = QRegion(QBitmap.fromImage(mask))
    assert not region.isEmpty()
    return region.boundingRect().getCoords()


def test_shapes_borders_and_colors(tmp_path: Path, fonts: Path) -> None:
    border = {"stroke_color": "#FFFFFF80", "stroke_width": 20}
    ellipse = ShapeKind.ELLIPSE
    thick = StateStyle(fill="#FF000080", border_color="#00FF00", border_width=25)
    project = project_with(
        ShapeElement(rect=Rect(50, 50, 300, 100), fill="#FF8800CC", **border),
        ShapeElement(rect=Rect(400, 50, 300, 100), fill="#FF8800CC", corner_radius=30, **border),
        ShapeElement(rect=Rect(750, 50, 300, 100), fill="#FF8800", corner_radius=200),
        ShapeElement(shape=ellipse, rect=Rect(50, 250, 500, 120), fill="#FF8800CC", **border),
        ShapeElement(rect=Rect(600, 250, 300, 300), fill="#FFFFFF", visible=False),
        Button(label="", rect=Rect(50, 600, 400, 90), style=ButtonStyle(corner_radius=36)),
        Button(label="", rect=Rect(500, 600, 400, 90), style=ButtonStyle(corner_radius=0)),
        Button(label="", rect=Rect(950, 600, 400, 90), style=ButtonStyle(normal=thick)),
        Button(label="", rect=Rect(50, 750, 320, 240)),
    )
    project.menus[0].buttons()[-1].thumbnail_title_id = project.titles[0].id
    for number, pair in enumerate(draw(project, tmp_path, fonts)):
        assert difference(pair, 1) < 0.02, number


def test_the_menu_over_a_video_is_drawn_on_a_transparent_picture(
    tmp_path: Path, fonts: Path
) -> None:
    """Since 2.8.0: the video and the color are under it, in the clip of the menu."""
    video = tmp_path / "loop.mp4"
    video.write_bytes(b"x")
    background = Background(kind=BackgroundKind.VIDEO, video_path=video, color="#FF0000FF")
    project = project_with(
        ShapeElement(rect=Rect(100, 100, 400, 200), fill="#00FF0080"),
        ShapeElement(rect=Rect(600, 100, 300, 300), fill="#0000FF", visible=False),
        Button(label="", rect=Rect(160, 800, 320, 240)),
        background=background,
    )
    project.menus[0].buttons()[0].thumbnail_title_id = project.titles[0].id
    under, *states = draw(project, tmp_path, fonts)
    assert difference(under, 2) < 0.001 and len(states) == 3
    for image in under:
        assert image.hasAlphaChannel()
        assert image.pixelColor(20, 20).alpha() == 0  # no color, no video: transparent
        assert image.pixelColor(700, 200).alpha() == 0  # hidden
        assert image.pixelColor(300, 200).getRgb() == (0, 255, 0, 128)


@pytest.mark.parametrize(
    ("width", "height", "border"),
    [(15, 7, 0), (47, 23, 20), (30, 20, 40), (28, 33, 47), (100, 50, 50), (107, 53, 50)],
)
def test_a_button_too_small_for_the_sign_of_its_video(
    tmp_path: Path, fonts: Path, width: int, height: int, border: int
) -> None:
    """Narrower than its two margins and lower than one of them: the sign that plays the video is
    asked for in a box whose right side is before its left one and whose bottom is above its top.
    Qt draws there the ellipse that the box would hold the right way round, and so do we.
    """
    normal, selected, activated = (
        StateStyle(fill="#1F2937CC", border_color="#4B5563", border_width=border) for _ in range(3)
    )
    style = ButtonStyle(normal=normal, selected=selected, activated=activated, corner_radius=0)
    project = project_with(Button(label="", rect=Rect(300, 300, width, height), style=style))
    project.menus[0].buttons()[0].thumbnail_title_id = project.titles[0].id
    _background, *states = draw(project, tmp_path, fonts)
    assert len(states) == 3
    for state in states:
        assert difference(state, 1) < 0.03
        assert difference(state, 12) == 0


@pytest.mark.parametrize("rotation", [0, 90, 180, 270, 30, 135])
def test_every_shape(tmp_path: Path, fonts: Path, rotation: int) -> None:
    """The polygonal shapes, with a translucent color and a stroke, turned every way."""
    shapes = [
        ShapeElement(
            shape=kind,
            rect=Rect(40 + 370 * (number % 5), 40 + 340 * (number // 5), 330, 260),
            fill="#FF8800CC",
            stroke_color="#FFFFFF80",
            stroke_width=18,
            corner_radius=30,
            rotation=rotation,
        )
        for number, kind in enumerate(ShapeKind)
    ]
    background, *_states = draw(project_with(*shapes), tmp_path, fonts)
    assert difference(background, 1) < 0.02


@pytest.mark.skipif(
    sys.platform == "darwin",
    reason="Qt lays text out through Core Text on macOS: other line heights than on Windows "
    "and Linux, which the phone follows",
)
def test_texts_are_at_the_same_place(tmp_path: Path, fonts: Path) -> None:
    def text(color: str, area: Rect, text: str, size: int, **style: bool) -> TextElement:
        font = FontStyle(family="Liberation Sans", size=size, **style)
        return TextElement(rect=area, text=text, color=color, font=font)

    long = "Un texte assez long pour être coupé en plusieurs lignes, avec un porte-avions."
    texts = [
        text("#FF0000", Rect(50, 50, 480, 300), long, 40),
        text("#00FF00", Rect(700, 50, 510, 300), long, 40, bold=True),
        text("#0000FF", Rect(1350, 50, 480, 300), long, 40, italic=True),
        text("#FFFF00", Rect(50, 450, 310, 100), long, 40),  # too long: cut at the bottom
        text("#FF00FF", Rect(700, 450, 300, 60), "Anticonstitutionnellement", 50),  # cut as well
        text("#00FFFF", Rect(50, 800, 900, 250), "Trois\nlignes\n\nici", 50),
        text("#FFFFFF", Rect(1000, 600, 900, 200), "AVATAR Łódź 100 !", 90, bold=True, italic=True),
        text("#FF8000", Rect(1300, 430, 560, 90), "Entouré, ombré", 64, bold=True),
    ]
    texts[1].align = texts[5].align = TextAlign.CENTER
    texts[2].align = TextAlign.RIGHT
    outlined = texts[7]
    outlined.outline_width, outlined.outline_color = 4, "#8000FF"
    outlined.shadow, outlined.shadow_color, outlined.shadow_blur = True, "#008080", 0
    outlined.shadow_dx, outlined.shadow_dy = 12, 9
    font = FontStyle(family="Liberation Sans", size=40, bold=True)
    button = Button(label="Sur deux\nlignes", rect=Rect(1000, 900, 480, 130), font=font)
    background, *states = draw(project_with(*texts, button), tmp_path, fonts)
    colors = [(background, element.color) for element in texts]
    colors += [(background, outlined.outline_color), (background, outlined.shadow_color)]
    colors += [
        (pair, button.style.for_state(state).text_color)
        for pair, state in zip(states, ButtonState, strict=True)
    ]
    for (qt, our), color in colors:
        assert box(our, color) == pytest.approx(box(qt, color), abs=2), color


def test_the_buttons_of_a_menu_share_one_palette_their_flat_areas_exact(
    tmp_path: Path, fonts: Path
) -> None:
    project = build_template("series")  # two button styles, seven buttons: many shades
    for number, title in enumerate(project.titles, 1):
        title.source_path = Path(f"episode{number}.mkv")
        title.popup = None  # a pop-up menu has a palette of its own
    _, *states = draw(project, tmp_path, fonts)
    ours = [our.convertToFormat(QImage.Format.Format_RGBA8888) for _, our in states]
    assert color_count([bytes(image.constBits()) for image in ours]) <= MAX_COLORS
    for qt, our in states:
        left, middle = 20, qt.height() // 2  # inside the fill, left of the text
        assert our.pixelColor(left, middle).getRgb() == pytest.approx(
            qt.pixelColor(left, middle).getRgb(), abs=1
        )


@pytest.mark.integration
@NEEDS_FFMPEG
@pytest.mark.parametrize("fit", FitMode)
def test_pictures(fit: FitMode, tmp_path: Path, fonts: Path) -> None:
    picture = QImage(400, 300, QImage.Format.Format_ARGB32)
    gradient = QLinearGradient(0, 0, 400, 300)
    gradient.setColorAt(0, QColor("red"))
    gradient.setColorAt(1, QColor("blue"))
    painter = QPainter(picture)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    painter.fillRect(picture.rect(), gradient)
    painter.fillRect(100, 100, 200, 100, QColor(0, 255, 0, 100))
    painter.end()
    path = tmp_path / "image 100 %.png"
    assert picture.save(str(path))
    project = project_with(
        ImageElement(rect=Rect(50, 50, 500, 200), path=path, fit=fit),
        ImageElement(rect=Rect(700, 50, 500, 200), path=path, fit=fit, opacity=40),
        background=Background(kind=BackgroundKind.IMAGE, image_path=path, fit=fit, color="#203040"),
    )
    assert difference(draw(project, tmp_path, fonts)[0], 8) < 0.01


@pytest.mark.parametrize(
    ("content", "opacity"),
    [
        (None, 100),
        (None, 0),
        pytest.param("pas une image", 100, marks=[pytest.mark.integration, NEEDS_FFMPEG]),
    ],
    ids=["missing", "missing, at no opacity", "unreadable"],
)
def test_a_marker_takes_the_place_of_a_picture(
    content: str | None, opacity: int, tmp_path: Path, fonts: Path
) -> None:
    """The marker is not the picture and is never dimmed with it: at opacity 0, where the picture
    would not be drawn at all, it still tells that the file is missing.
    """
    path = tmp_path / "image.png"
    if content:
        path.write_text(content)
    project = project_with(ImageElement(rect=Rect(600, 400, 300, 120), path=path, opacity=opacity))
    for image in draw(project, tmp_path, fonts)[0]:
        assert box(image, "#203040", other=True) == pytest.approx((600, 400, 900, 520), abs=1)


def test_pictures_need_ffmpeg(tmp_path: Path, fonts: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "image.png"
    path.write_bytes(b"")
    project = project_with(ImageElement(path=path))
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(BackendUnavailableError, match="ffmpeg"):
        menus.render_menu_assets(project, compile_project(project), tmp_path, fonts)


def test_a_project_changed_after_compilation_is_refused(tmp_path: Path, fonts: Path) -> None:
    project = project_with()
    plan = compile_project(project)
    button = project.menus[0].buttons()[0]
    button.rect = Rect(0, 0, 100, 100)
    with pytest.raises(RasterError, match="Le bouton « Lire » a changé"):
        menus.render_menu_assets(project, plan, tmp_path, fonts)
    project.menus.clear()
    with pytest.raises(RasterError, match="Le menu « Menu principal » a changé"):
        menus.render_menu_assets(project, plan, tmp_path, fonts)


def test_the_menus_of_a_720_disc_are_drawn_at_1280x720(tmp_path: Path, fonts: Path) -> None:
    """EXPERIMENTAL format: the background of a menu is as large as the picture of the disc, and
    the pictures of a button are the size of the button (as scaled by the change of format), with
    and without Qt.
    """
    project = project_with(Button(label="Lire", rect=Rect(240, 360, 480, 90)))
    apply_video_format(project, VideoFormat.HD_720)
    plan = compile_project(project)
    assert plan.frame_size == (1280, 720)
    pairs = draw(project, tmp_path, fonts)
    assert len(pairs) == 1 + 3
    for image in pairs[0]:  # the background, drawn by Qt then without it
        assert image.size() == QSize(1280, 720)
    (button,) = plan.menus[0].buttons
    assert button.rect == Rect(160, 240, 320, 60)  # 1920×1080 scaled by 2/3
    for pair in pairs[1:]:
        for image in pair:
            assert image.size() == QSize(320, 60)


def test_a_plan_of_a_1080_menu_is_refused_once_the_project_is_720(
    tmp_path: Path, fonts: Path
) -> None:
    project = project_with()
    plan = compile_project(project)
    assert plan.menus[0].width == 1920
    apply_video_format(project, VideoFormat.HD_720)
    with pytest.raises(RasterError, match="Le menu « Menu principal » a changé"):
        menus.render_menu_assets(project, plan, tmp_path, fonts)


# --------------------------------------------------------------------------- #
# The pop-up menu of a title: a panel with holes, and buttons that hold what is behind them
# --------------------------------------------------------------------------- #
#: A bar at the bottom of the screen, as the standard menu has.
BAR = Rect(0, 800, 1920, 280)


def with_popup(*elements: MenuElement) -> Project:
    """A project whose title has a pop-up menu made of these elements; its buttons close it."""
    project = project_with()
    project.titles[0].popup = Menu(elements=list(elements))
    return project


def popup_pictures(project: Project, folder: Path, fonts: Path) -> list[Pair]:
    """The pictures of the only pop-up menu: its panel, then the three of each button."""
    return draw(project, folder, fonts)[1 + 3 * len(project.menus[0].buttons()) :]


def flat(rect: Rect, fill: str, text: str = "") -> Button:
    """A button of one color in all its states, without a border nor round corners."""
    states = (StateStyle(fill=fill, border_width=0, border_color=TRANSPARENT) for _ in range(3))
    normal, selected, activated = states
    style = ButtonStyle(normal=normal, selected=selected, activated=activated, corner_radius=0)
    return Button(label=text, rect=rect, style=style)


def rgba(image: QImage) -> bytes:
    """The pixels of a picture, each with its opacity."""
    held = image.convertToFormat(QImage.Format.Format_RGBA8888)  # what the bytes are read from
    return bytes(held.constBits())


def pixels(image: QImage, rect: Rect) -> set[tuple[int, ...]]:
    """The colors of a part of a picture, each with its opacity."""
    data = rgba(image.copy(rect.x, rect.y, rect.width, rect.height))
    return {tuple(data[k : k + 4]) for k in range(0, len(data), 4)}


def test_the_panel_of_a_popup_menu_has_a_hole_in_the_place_of_each_button(
    tmp_path: Path, fonts: Path
) -> None:
    """Exactly the button, to the pixel: the pictures of a page do not overlap, and a pixel that
    neither has would show the movie through the bar."""
    places = [Rect(100, 850, 301, 77), Rect(401, 850, 200, 77), Rect(1700, 1003, 220, 77)]
    bar = ShapeElement(rect=BAR, fill="#204060")
    hidden = flat(Rect(900, 850, 100, 77), "#FFFFFF")
    hidden.visible = False
    buttons = [flat(place, "#112233") for place in places]
    panel, *states = popup_pictures(with_popup(bar, *buttons, hidden), tmp_path, fonts)
    assert len(states) == 3 * len(buttons)  # none for the hidden one, which has no hole either
    blue, nothing = (0x20, 0x40, 0x60, 255), (0, 0, 0, 0)
    for image in panel:
        assert (image.width(), image.height()) == (1920, 1080)
        assert pixels(image, Rect(0, 0, 1920, 800)) == {nothing}  # the movie
        for place in places:
            assert pixels(image, place) == {nothing}
        # what is left of the bar: between, above, below and beside
        assert pixels(image, Rect(0, 800, 1920, 50)) == {blue}
        assert (
            pixels(image, Rect(0, 850, 100, 77)) == pixels(image, Rect(0, 927, 1920, 76)) == {blue}
        )
        assert pixels(image, Rect(601, 850, 1319, 77)) == {blue}
        assert pixels(image, Rect(0, 1003, 1700, 77)) == {blue}
    for pair in states:
        for image in pair:
            assert pixels(image, Rect(0, 0, image.width(), image.height())) == {
                (0x11, 0x22, 0x33, 255)
            }


def test_a_button_of_a_popup_menu_is_drawn_over_what_the_panel_shows_in_its_place(
    tmp_path: Path, fonts: Path
) -> None:
    """Half a white over the blue of the bar, and over the movie where the bar stops: there the
    picture of the button keeps its own opacity. Opaque there, it would show a black box."""
    bar = ShapeElement(rect=BAR, fill="#204060")
    button = flat(Rect(200, 780, 300, 60), "#FFFFFF80")  # 20 rows above the bar, 40 on it
    _panel, *states = popup_pictures(with_popup(bar, button), tmp_path, fonts)
    over_bar = tuple(round(own + (255 - own) * 0x80 / 255) for own in (0x20, 0x40, 0x60))
    for pair in states:
        for image in pair:
            above, below = image.pixelColor(150, 10), image.pixelColor(150, 40)
            assert above.getRgb() == pytest.approx((255, 255, 255, 0x80), abs=1)
            assert below.getRgb() == pytest.approx((*over_bar, 255), abs=1)


def test_without_qt_a_popup_menu_is_drawn_as_with_it(tmp_path: Path, fonts: Path) -> None:
    """The one of the phone is the one of the desktop: translucent bar, shadow, border, round
    corners, text, a button half out of the bar and one over nothing."""
    bar = ShapeElement(
        rect=Rect(60, 780, 1800, 250), fill="#0B1220D0", stroke_color="#4B5563", stroke_width=4
    )
    bar.corner_radius = 24
    mark = ShapeElement(shape=ShapeKind.ELLIPSE, rect=Rect(1500, 830, 90, 90), fill="#E11D48")
    title = TextElement(rect=Rect(100, 790, 600, 60), text="Film")
    title.font = FontStyle(family="Liberation Sans", size=40)
    buttons = [
        Button(label="", rect=Rect(100, 870, 360, 70)),
        Button(label="", rect=Rect(500, 870, 360, 70), style=ButtonStyle(corner_radius=35)),
        Button(label="", rect=Rect(1480, 900, 200, 160)),  # over the mark, and out of the bar
        Button(label="", rect=Rect(100, 100, 300, 80)),  # over the movie
    ]
    panel, *states = popup_pictures(with_popup(bar, mark, title, *buttons), tmp_path, fonts)
    assert len(states) == 3 * len(buttons)
    assert difference(panel, 1) < 0.01
    for number, pair in enumerate(states):
        assert difference(pair, 6) < 0.02, number
        # the corners of a round button show what is behind it: the bar, or the movie
        corners = [(0, 0), (pair[0].width() - 1, 0), (0, pair[0].height() - 1)]
        for x, y in corners:
            qt, our = (image.pixelColor(x, y).getRgb() for image in pair)
            assert our == pytest.approx(qt, abs=3), (number, x, y)


def test_all_the_pictures_of_a_popup_menu_share_one_palette(tmp_path: Path, fonts: Path) -> None:
    """The format has one palette for a page: the panel and the buttons are on the screen
    together. A gradient alone has more colors than it holds."""
    bar = ShapeElement(rect=BAR, fill="#0B1220", gradient=True, gradient_color="#E11D48A0")
    label = {"font": FontStyle(family="Liberation Sans", size=36)}
    colors = ["#1D4ED8", "#15803D", "#B45309", "#7E22CE", "#0E7490", "#F59E0B80"]
    buttons = [
        Button(label=f"Bouton {k}", rect=Rect(60 + 300 * k, 850, 260, 90), **label)
        for k in range(len(colors))
    ]
    for button, color in zip(buttons, colors, strict=True):
        button.style.normal.fill = color
    project = with_popup(bar, *buttons)
    other = Title(name="Bonus", source_path=Path("bonus.mkv"))
    other.popup = Menu(elements=[flat(Rect(0, 0, 100, 60), "#010203")])
    project.add_title(other)
    pictures = popup_pictures(project, tmp_path, fonts)
    mine, others = pictures[: 1 + 3 * len(buttons)], pictures[1 + 3 * len(buttons) :]
    assert len(others) == 1 + 3
    for which in range(2):  # with Qt, then without it
        raw = [rgba(pair[which]) for pair in mine]
        assert 200 < color_count(raw) <= MAX_COLORS
        for pair in others[1:]:  # another menu, another palette: this one was not reduced
            assert pixels(pair[which], Rect(0, 0, 100, 60)) == {(1, 2, 3, 255)}


def test_the_popup_menu_of_a_720_disc_is_drawn_at_1280x720(tmp_path: Path, fonts: Path) -> None:
    project = with_popup(ShapeElement(rect=BAR), flat(Rect(300, 900, 600, 90), "#FF0000"))
    apply_video_format(project, VideoFormat.HD_720)
    panel, *states = popup_pictures(project, tmp_path, fonts)
    assert {(image.width(), image.height()) for image in panel} == {(1280, 720)}
    assert {(image.width(), image.height()) for pair in states for image in pair} == {(400, 60)}
    for image in panel:
        assert pixels(image, Rect(200, 600, 400, 60)) == {(0, 0, 0, 0)}
        assert (0, 0, 0, 0) not in pixels(image, Rect(200, 660, 400, 1))


@pytest.mark.parametrize("video_format", list(VideoFormat), ids=lambda each: each.value)
def test_the_caption_of_a_row_is_on_the_line_of_its_buttons(
    video_format: VideoFormat, tmp_path: Path, fonts: Path
) -> None:
    """In the standard menu: a text is drawn from the top of its box, a label in the middle of its
    button. Neither "Son" nor "Deutsch" has a letter that goes below the line."""
    project = with_popup()
    apply_video_format(project, video_format)
    title = project.titles[0]
    title.audio_tracks = [
        TrackSelection(stream_index=number, language=language)
        for number, language in enumerate(("ger", "ita"), 1)
    ]
    title.popup = standard_popup(project, title)
    caption = next(e for e in title.popup.elements if isinstance(e, TextElement))
    button = title.popup.buttons()[0]
    assert (caption.text, button.label) == ("Son", "Deutsch")

    def foot(picture: QImage, box: Rect) -> int:
        """The last row of ``box`` where a letter is seen."""
        columns = range(box.x, box.right)
        return max(
            y
            for y in range(box.y, box.bottom)
            if any(picture.pixelColor(x, y).lightness() > 150 for x in columns)
        )

    panel, normal, *_others = popup_pictures(project, tmp_path, fonts)
    inside = Rect(0, 0, button.rect.width, button.rect.height)
    for whole, label in zip(panel, normal, strict=True):  # by Qt, then without it
        there = button.rect.y + foot(label, inside)
        assert abs(foot(whole, caption.rect) - there) <= 1


def test_a_popup_menu_changed_after_compilation_is_refused(tmp_path: Path, fonts: Path) -> None:
    """Its pictures would not be those of the plan: a button drawn for another place."""
    project = with_popup(flat(Rect(0, 0, 100, 60), "#FF0000", "Fermer"))
    plan = compile_project(project)
    popup = project.titles[0].popup
    assert popup is not None
    popup.buttons()[0].rect = Rect(10, 0, 100, 60)
    with pytest.raises(RasterError, match="Le bouton « Fermer » a changé"):
        menus.render_menu_assets(project, plan, tmp_path, fonts)
    project.titles[0].popup = None
    with pytest.raises(RasterError, match="Menu pop-up de « Film »"):
        menus.render_menu_assets(project, plan, tmp_path, fonts)


def popup_of_every_kind(folder: Path) -> tuple[Project, Button]:
    """A project whose pop-up menu has, on its bar, a button in the shape of an ellipse, one that
    shows a picture and one that shows the video of the film (given with it).
    """
    picture = flat_picture(folder / "picture.png", 200, 100, "#FF00FF")
    look = style_of("#112233", shape=ShapeKind.ELLIPSE)
    shaped = Button(label="", rect=Rect(100, 850, 300, 120), style=look)
    pictured = Button(label="", rect=Rect(500, 850, 300, 120), style=style_of(image_path=picture))
    video = Button(label="", rect=Rect(900, 850, 300, 120), style=style_of("#112233"))
    project = with_popup(ShapeElement(rect=BAR, fill="#204060"), shaped, pictured, video)
    video.thumbnail_title_id = project.titles[0].id
    return project, video


def green_frame(width: int, height: int) -> Frame:
    """The picture of a video, of one color."""
    return Frame(width, height, bytes((0, 255, 0, 255)) * (width * height))


@pytest.mark.usefixtures("fake_ffmpeg")
def test_the_shapes_and_pictures_of_the_buttons_of_a_popup_menu_are_over_its_panel(
    tmp_path: Path, fonts: Path
) -> None:
    """Outside the outline of such a button, its three pictures hold what the panel has there; both
    renderers draw them alike.
    """
    project, _video = popup_of_every_kind(tmp_path)
    panel, *states = popup_pictures(project, tmp_path / "menu", fonts)
    assert len(states) == 3 * 3
    assert difference(panel, 1) < 0.01
    for number, pair in enumerate(states):
        assert difference(pair, 8) < 0.02, number
    for pair in states[:6]:  # the ellipse, then the picture: their corners are the bar
        for image in pair:
            assert image.pixelColor(0, 0).getRgb() == (0x20, 0x40, 0x60, 255)
    for pair in states[3:6]:
        for image in pair:
            assert image.pixelColor(150, 60).getRgb() == (255, 0, 255, 255)


@pytest.mark.usefixtures("fake_ffmpeg")
def test_a_button_of_a_popup_menu_keeps_the_play_sign_of_its_video(
    tmp_path: Path, fonts: Path
) -> None:
    """The menu has no background to hold the picture of a video: given one, neither renderer
    draws it, and neither makes a hole for it.
    """
    project, video = popup_of_every_kind(tmp_path)
    popup, layout = project.titles[0].popup, layout_of(video)
    assert popup is not None and layout is not None
    assert layout.box is not None and layout.size is not None
    frames = {(popup.id, video.id): green_frame(*layout.size)}
    bare = popup_pictures(project, tmp_path / "bare", fonts)
    framed = draw(project, tmp_path / "framed", fonts, frames=frames)[-len(bare) :]
    for before, after in zip(bare, framed, strict=True):
        assert [rgba(image) for image in after] == [rgba(image) for image in before]
    left, top, right, bottom = layout.box
    for pair in bare[-3:]:  # the three pictures of the button of the video
        for image in pair:
            middle = image.pixelColor((left + right) // 2, (top + bottom) // 2)
            assert middle.alpha() == 255 and middle.lightness() > 150  # the triangle of the sign


def test_a_menu_of_the_disc_keeps_the_picture_of_its_video_beside_a_popup_menu(
    tmp_path: Path, fonts: Path
) -> None:
    """The picture is in the background of the menu of the disc and its button has a hole there,
    in a project whose film has a pop-up menu too.
    """
    close = flat(Rect(300, 900, 600, 90), "#FF0000")
    project = with_popup(ShapeElement(rect=BAR, fill="#204060"), close)
    menu = project.menus[0]
    (button,) = menu.buttons()
    button.thumbnail_title_id = project.titles[0].id
    layout = layout_of(button)
    assert layout is not None and layout.box is not None and layout.size is not None
    frames = {(menu.id, button.id): green_frame(*layout.size)}
    pictures = draw(project, tmp_path, fonts, frames=frames)
    assert len(pictures) == (1 + 3) + (1 + 3)  # the menu of the disc, then the pop-up menu
    background, *states = pictures[:4]
    left, top, right, bottom = layout.box
    x, y = (left + right) // 2, (top + bottom) // 2
    for image in background:
        assert image.pixelColor(button.rect.x + x, button.rect.y + y).getRgb() == (0, 255, 0, 255)
    for pair in states:
        for image in pair:
            assert image.pixelColor(x, y).alpha() == 0
