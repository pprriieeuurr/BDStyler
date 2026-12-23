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
from bdstyler.core.templates import build_template
from bdstyler.core.thumbnail_area import ProjectFrames
from bdstyler.core.video_format import apply_video_format
from bdstyler.gui import menu_raster
from bdstyler.models import (
    RGBA,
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
    MenuElement,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    StateStyle,
    TextAlign,
    TextElement,
    Title,
    VideoFormat,
)
from bdstyler.raster import RasterError, menus
from bdstyler.tasks import BackendUnavailableError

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
