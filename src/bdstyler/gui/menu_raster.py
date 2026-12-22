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
* the buttons of a menu share **one palette** on the disc (254 colors):
  :func:`~bdstyler.bdmv.menu_palette.share_palette` chooses it here, the flat areas exact, so
  that the writer keeps the pictures as they are instead of dropping bits of every channel;
* the **pop-up menu** of a title has no background but the movie, and a player shows the picture
  of a button *in place* of what the menu has there, not over it. Its background is a transparent
  picture of its other elements, with nothing in the places of the buttons, and the pictures
  of a button hold what the menu shows behind it; all of them share the palette of the menu;
* text antialiased in **gray** on every system: everything is painted in
  :data:`~bdstyler.gui.qt_utils.RASTER_FORMAT`, never in a format where Qt uses ClearType
  under Windows (blue and orange edges, made for a computer screen).

To be run in the interface thread: the painters use ``QPixmap``, reserved for that thread,
and a ``QGuiApplication`` is needed (fonts, paint engine).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

from bdstyler.bdmv.menu_palette import share_palette
from bdstyler.bdmv.plan import DiscPlan, MenuPlan
from bdstyler.i18n import tr
from bdstyler.models import BackgroundKind, Button, ButtonState, Menu, Project

from .painting import draw_pixmap_fitted, paint_button, paint_element, paint_movie_place
from .qt_utils import RASTER_FORMAT, load_pixmap, to_qcolor

__all__ = [
    "RasterError",
    "render_background",
    "render_button",
    "render_menu_assets",
    "render_menu_preview",
    "render_panel",
]


class RasterError(RuntimeError):
    """Rasterization impossible (no Qt application, modified project, write refused)."""


def render_background(menu: Menu) -> QImage:
    """Opaque background of the menu: color, image, then the visible non-button elements."""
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
    _paint_around(painter, menu)
    painter.end()
    return image.convertToFormat(QImage.Format.Format_RGB32)  # opaque: no alpha channel


def render_panel(menu: Menu) -> QImage:
    """What a pop-up menu shows besides its buttons, on a transparent image (premultiplied) of its
    size: its visible elements; its own background is the movie.
    """
    image = QImage(*menu.size, RASTER_FORMAT)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    _paint_around(painter, menu)
    painter.end()
    return image


def _over_the_movie(menu: Menu) -> QImage:
    """A pop-up menu without its buttons, on what stands for the movie; opaque."""
    width, height = menu.size
    image = QImage(width, height, RASTER_FORMAT)
    painter = QPainter(image)
    paint_movie_place(painter, QRectF(0, 0, width, height))
    _paint_around(painter, menu)
    painter.end()
    return image.convertToFormat(QImage.Format.Format_RGB32)


def _paint_around(painter: QPainter, menu: Menu) -> None:
    """Paints the visible elements of the menu, except the buttons."""
    for element in menu.elements:
        if isinstance(element, Button) or not element.visible:
            continue
        painter.save()
        painter.translate(element.rect.x, element.rect.y)
        paint_element(painter, element)
        painter.restore()


def render_button(button: Button, state: ButtonState, panel: QImage | None = None) -> QImage:
    """RGBA image (straight alpha) of the size of the button, in the requested state; in a pop-up
    menu, over what its ``panel`` (:func:`render_panel`) shows in its place.
    """
    if panel is None:
        image = QImage(button.rect.width, button.rect.height, RASTER_FORMAT)
        image.fill(Qt.GlobalColor.transparent)
    else:
        image = panel.copy(button.rect.x, button.rect.y, button.rect.width, button.rect.height)
    painter = QPainter(image)
    paint_button(painter, button, state)
    painter.end()
    return image.convertToFormat(QImage.Format.Format_ARGB32)


def render_menu_preview(menu: Menu, width: int | None = None, *, popup: bool = False) -> QImage:
    """The whole menu as it shows on the screen: background, then the visible buttons, the
    default one selected; scaled down to ``width`` pixels if given (the templates' previews). A
    ``popup`` menu has the place of the movie behind it, as in the editor.
    """
    image = _over_the_movie(menu) if popup else render_background(menu)
    default = menu.default_button()
    painter = QPainter(image)
    for button in menu.buttons():
        if button.visible:
            selected = default is not None and button.id == default.id
            state = ButtonState.SELECTED if selected else ButtonState.NORMAL
            painter.drawImage(button.rect.x, button.rect.y, render_button(button, state))
    painter.end()
    if width is None or width >= image.width():
        return image
    return image.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)


def render_menu_assets(project: Project, plan: DiscPlan, directory: Path) -> list[Path]:
    """Writes into ``directory`` all the images that ``plan`` names; returns the written files.

    ``plan`` must have been compiled from the *current* state of ``project``: if a menu or a
    button has disappeared or changed size since, :class:`RasterError` asks to recompile.
    """
    if QGuiApplication.instance() is None:
        raise RasterError(tr("La rasterisation nécessite une QGuiApplication (polices, dessin)."))
    written: list[Path] = []

    def save_shared(pictures: Sequence[tuple[str, QImage]]) -> None:
        """Saves the pictures that share the palette of a menu."""
        shared = _share_palette([picture for _, picture in pictures])
        for (name, _), picture in zip(pictures, shared, strict=True):
            _save(picture, directory / name, written)

    for menu_plan in plan.menus:
        menu = _unchanged(project, menu_plan)
        _save(render_background(menu), directory / menu_plan.background, written)
        save_shared(_states(menu, menu_plan))
    for title in plan.titles:
        if title.popup is None:
            continue
        menu = _unchanged(project, title.popup)
        panel = render_panel(menu)
        states = _states(menu, title.popup, panel)
        _clear(panel, title.popup)
        save_shared([(title.popup.background, panel), *states])
    return written


def _unchanged(project: Project, menu_plan: MenuPlan) -> Menu:
    """The menu that ``menu_plan`` was made from, with its buttons where they were then."""
    menu = project.find_menu(menu_plan.source_id)
    if menu is None or menu.size != (menu_plan.width, menu_plan.height):
        raise RasterError(
            tr("Le menu « {name} » a changé depuis la compilation du plan : recompilez.").format(
                name=menu_plan.name
            )
        )
    for button_plan in menu_plan.buttons:
        button = menu.get_button(button_plan.id)
        if button is None or button.rect != button_plan.rect:
            raise RasterError(
                tr(
                    "Le bouton « {label} » a changé depuis la compilation du plan : recompilez."
                ).format(label=button_plan.label)
            )
    return menu


def _states(
    menu: Menu, menu_plan: MenuPlan, panel: QImage | None = None
) -> list[tuple[str, QImage]]:
    """The three images of each button, by their names in the plan; ``panel``: what a pop-up menu
    shows behind them.
    """
    return [
        (button_plan.images.for_state(state), render_button(button, state, panel))
        for button_plan in menu_plan.buttons
        if (button := menu.get_button(button_plan.id)) is not None
        for state in ButtonState
    ]


def _clear(panel: QImage, menu_plan: MenuPlan) -> None:
    """Empties the places of the buttons: their own images hold what the panel has there."""
    painter = QPainter(panel)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    for button in menu_plan.buttons:
        painter.fillRect(
            button.rect.x, button.rect.y, button.rect.width, button.rect.height,
            Qt.GlobalColor.transparent,
        )  # fmt: skip
    painter.end()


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
