"""Rasterization of the menus: a background and three images per button, as PNG.

This is the "Qt" half of going from the project to the disc: it produces the files that the
plan (:class:`~bdstyler.bdmv.plan.DiscPlan`) *names* and that the disc writer then turns into
IG graphics objects. It reuses the painters of :mod:`bdstyler.gui.painting` — those of the
editor — so what is seen in the editor is exactly what is burned.

Rasterization choices:

* the **background** = color or image of the menu + all the *visible* elements that are not
  buttons, flattened in stacking order (an IG stream only carries buttons); opaque PNG;
* each **button** = three RGBA images (normal, selected, activated) of the exact size of the
  button, drawn by ``paint_button``; hidden buttons are absent from the plan;
* the picture of a **video** that a button shows (extracted beforehand: nothing here runs ffmpeg)
  is laid in the background, where the button is, and the same area of the three pictures of the
  button is made transparent: the picture is in the menu video, so it takes none of the 254
  colors of the buttons (experimental, since 2.2.0);
* the buttons of a menu share **one palette** on the disc (254 colors):
  :func:`~bdstyler.bdmv.menu_palette.share_palette` chooses it here, the flat areas exact, so
  that the writer keeps the pictures as they are instead of dropping bits of every channel;
* text antialiased in **gray** on every system: everything is painted in
  :data:`~bdstyler.gui.qt_utils.RASTER_FORMAT`, never in a format where Qt uses ClearType
  under Windows (blue and orange edges, made for a computer screen).

To be run in the interface thread: the painters use ``QPixmap``, reserved for that thread,
and a ``QGuiApplication`` is needed (fonts, paint engine).
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

from bdstyler.bdmv.menu_palette import share_palette
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core.thumbnail_area import MenuFrames, ProjectFrames, frame_box, frames_of
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.i18n import tr
from bdstyler.models import BackgroundKind, Button, ButtonState, Menu, Project

from .painting import draw_pixmap_fitted, paint_button, paint_element
from .qt_utils import RASTER_FORMAT, load_pixmap, to_qcolor
from .thumbnail_painting import paint_frame

__all__ = [
    "RasterError",
    "render_background",
    "render_button",
    "render_menu_assets",
    "render_menu_preview",
]


class RasterError(RuntimeError):
    """Rasterization impossible (no Qt application, modified project, write refused)."""


def render_background(menu: Menu, *, frames: MenuFrames | None = None) -> QImage:
    """Opaque background of the menu: color, image, then the visible elements. A button is there
    only by the picture of its video, if ``frames`` (by the id of the button) has one for it, at
    its place among the others: what is over the button stays over its picture.
    """
    width, height = menu.size
    image = QImage(width, height, RASTER_FORMAT)
    painter = QPainter(image)
    painter.fillRect(
        0, 0, width, height, QColor("black")
    )  # a translucent color is composed over black
    background = menu.background
    painter.fillRect(0, 0, width, height, to_qcolor(background.color))
    if background.kind is BackgroundKind.IMAGE:
        pixmap = load_pixmap(background.image_path)
        if pixmap is not None:
            draw_pixmap_fitted(painter, pixmap, QRectF(0, 0, width, height), background.fit)
    for element in menu.elements:
        if not element.visible:
            continue
        painter.save()
        painter.translate(element.rect.x, element.rect.y)
        if isinstance(element, Button):
            _paint_video(painter, element, frames)
        else:
            paint_element(painter, element)
        painter.restore()
    painter.end()
    return image.convertToFormat(QImage.Format.Format_RGB32)  # opaque: no alpha channel


def _paint_video(painter: QPainter, button: Button, frames: MenuFrames | None) -> None:
    """The picture of the video of ``button``, in its box, if ``frames`` has the one for it."""
    frame = frames.get(button.id) if frames else None
    box = frame_box(button, frame)
    if frame is not None and box is not None:
        paint_frame(painter, button, frame, box)


def render_button(
    button: Button, state: ButtonState, *, frame: Frame | None = None, hole: bool = False
) -> QImage:
    """RGBA image (straight alpha) of the size of the button, in the requested state.

    The area of a video: the play sign, or its picture ``frame``, or, with ``hole``, nothing
    (what the disc has, the picture being in the background); see ``paint_button``.
    """
    image = QImage(button.rect.width, button.rect.height, RASTER_FORMAT)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        paint_button(painter, button, state, frame=frame, hole=hole)
    finally:
        painter.end()  # a painter that is still on a picture when it goes takes the process down
    return image.convertToFormat(QImage.Format.Format_ARGB32)


def render_menu_preview(
    menu: Menu, width: int | None = None, *, frames: Mapping[str, Frame] | None = None
) -> QImage:
    """The whole menu as it shows on the screen: background, then the visible buttons, the
    default one selected; scaled down to ``width`` pixels if given (the templates' previews).

    ``frames``: the pictures of the videos that buttons show, by the id of the button, which are
    drawn in their buttons instead of the play sign. Only those that the caller has: this never
    asks for one.
    """
    image = render_background(menu)
    default = menu.default_button()
    painter = QPainter(image)
    for button in menu.buttons():
        if button.visible:
            selected = default is not None and button.id == default.id
            state = ButtonState.SELECTED if selected else ButtonState.NORMAL
            frame = frames.get(button.id) if frames else None
            painter.drawImage(
                button.rect.x, button.rect.y, render_button(button, state, frame=frame)
            )
    painter.end()
    if width is None or width >= image.width():
        return image
    return image.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)


def render_menu_assets(
    project: Project, plan: DiscPlan, directory: Path, *, frames: ProjectFrames | None = None
) -> list[Path]:
    """Writes into ``directory`` all the images that ``plan`` names; returns the written files.

    ``plan`` must have been compiled from the *current* state of ``project``: if a menu or a
    button has disappeared or changed size since, :class:`RasterError` asks to recompile.

    ``frames``: the picture of the video of some buttons, by the id of their menu and of the
    button, each one of the size of its box (:func:`~bdstyler.core.thumbnail_area.frame_box`).
    Such a button has its picture in the background of its menu and a transparent hole where it
    is in each of its three pictures; one that has none (or one of another size) keeps the play
    sign. Without ``frames`` every picture is what it always was.
    """
    if QGuiApplication.instance() is None:
        raise RasterError(tr("La rasterisation nécessite une QGuiApplication (polices, dessin)."))
    written: list[Path] = []
    for menu_plan in plan.menus:
        menu = project.get_menu(menu_plan.source_id)
        if menu is None or menu.size != (menu_plan.width, menu_plan.height):
            raise RasterError(
                tr(
                    "Le menu « {name} » a changé depuis la compilation du plan : recompilez."
                ).format(name=menu_plan.name)
            )
        shown = frames_of(frames, menu.id, (button.id for button in menu_plan.buttons))
        _save(render_background(menu, frames=shown), directory / menu_plan.background, written)
        paths: list[Path] = []
        pictures: list[QImage] = []
        for button_plan in menu_plan.buttons:
            button = menu.get_button(button_plan.id)
            if button is None or button.rect != button_plan.rect:
                raise RasterError(
                    tr(
                        "Le bouton « {label} » a changé depuis la compilation du plan : recompilez."
                    ).format(label=button_plan.label)
                )
            hole = frame_box(button, shown.get(button.id)) is not None
            for state in ButtonState:
                paths.append(directory / button_plan.images.for_state(state))
                pictures.append(render_button(button, state, hole=hole))
        for path, picture in zip(paths, _share_palette(pictures), strict=True):
            _save(picture, path, written)
    return written


def _share_palette(pictures: list[QImage]) -> list[QImage]:
    """The button pictures of a menu drawn again with the palette they share on the disc."""
    rgba = QImage.Format.Format_RGBA8888  # straight alpha, bytes R, G, B, A
    images = [picture.convertToFormat(rgba) for picture in pictures]
    shared = share_palette([_rgba_bytes(image) for image in images])
    return [
        QImage(data, image.width(), image.height(), 4 * image.width(), rgba).copy()
        for data, image in zip(shared, images, strict=True)
    ]


def _rgba_bytes(image: QImage) -> bytes:
    """Pixels of an RGBA8888 image, 4 bytes each, lines end to end."""
    width, height, stride = image.width(), image.height(), image.bytesPerLine()
    data = bytes(image.constBits())
    if stride != width * 4:  # lines possibly padded: tighten them
        data = b"".join(data[row * stride : row * stride + width * 4] for row in range(height))
    return data[: width * height * 4]


def _save(image: QImage, path: Path, written: list[Path]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # The PySide6 6.12 stubs want the format as bytes, but Qt only accepts it as text.
    if not image.save(str(path), "PNG"):  # type: ignore[call-overload]
        raise RasterError(tr("Impossible d'écrire l'image « {path} ».").format(path=path))
    written.append(path)
