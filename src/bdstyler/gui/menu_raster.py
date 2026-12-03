"""Rasterisation des menus : un fond et trois images par bouton, en PNG.

C'est la moitié « Qt » du passage du projet au disque : elle produit les fichiers que le plan
(:class:`~bdstyler.bdmv.plan.DiscPlan`) *nomme* et que l'écrivain de disque quantifie ensuite en
objets graphiques IG. Elle réutilise les peintres de :mod:`bdstyler.gui.painting` — ceux de
l'éditeur — si bien que ce qu'on voit dans l'éditeur est exactement ce qui est gravé.

Choix de rasterisation :

* le **fond** = couleur ou image du menu + tous les éléments *visibles* qui ne sont pas des
  boutons, aplatis dans l'ordre d'empilement (un flux IG ne porte que des boutons) ; PNG opaque ;
* chaque **bouton** = trois images RGBA (normal, sélectionné, activé) de la taille exacte du
  bouton, dessinées par ``paint_button`` ; les boutons masqués sont absents du plan.

À exécuter dans le thread de l'interface : les peintres emploient ``QPixmap``, réservé à ce
thread, et il faut une ``QGuiApplication`` (polices, moteur de dessin).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.i18n import tr
from bdstyler.models import BackgroundKind, Button, ButtonState, Menu, Project

from .painting import draw_pixmap_fitted, paint_button, paint_element
from .qt_utils import load_pixmap, to_qcolor

__all__ = ["RasterError", "render_background", "render_button", "render_menu_assets"]


class RasterError(RuntimeError):
    """Rasterisation impossible (pas d'application Qt, projet modifié, écriture refusée)."""


def render_background(menu: Menu) -> QImage:
    """Fond opaque du menu : couleur, image, puis les éléments visibles non-boutons."""
    width, height = menu.size
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    painter.fillRect(
        0, 0, width, height, QColor("black")
    )  # une couleur translucide se compose sur noir
    background = menu.background
    painter.fillRect(0, 0, width, height, to_qcolor(background.color))
    if background.kind is BackgroundKind.IMAGE:
        pixmap = load_pixmap(background.image_path)
        if pixmap is not None:
            draw_pixmap_fitted(painter, pixmap, QRectF(0, 0, width, height), background.fit)
    for element in menu.elements:
        if isinstance(element, Button) or not element.visible:
            continue
        painter.save()
        painter.translate(element.rect.x, element.rect.y)
        paint_element(painter, element)
        painter.restore()
    painter.end()
    return image.convertToFormat(QImage.Format.Format_RGB32)  # opaque : pas de canal alpha


def render_button(button: Button, state: ButtonState) -> QImage:
    """Image RGBA (alpha droit) de la taille du bouton, dans l'état demandé."""
    image = QImage(button.rect.width, button.rect.height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    paint_button(painter, button, state)
    painter.end()
    return image.convertToFormat(QImage.Format.Format_ARGB32)


def render_menu_assets(project: Project, plan: DiscPlan, directory: Path) -> list[Path]:
    """Écrit dans ``directory`` toutes les images que ``plan`` nomme ; retourne les fichiers écrits.

    ``plan`` doit avoir été compilé depuis l'état *actuel* de ``project`` : si un menu ou un
    bouton a disparu ou changé de taille depuis, :class:`RasterError` demande de recompiler.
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
        _save(render_background(menu), directory / menu_plan.background, written)
        for button_plan in menu_plan.buttons:
            button = menu.get_button(button_plan.id)
            if button is None or button.rect != button_plan.rect:
                raise RasterError(
                    tr(
                        "Le bouton « {label} » a changé depuis la compilation du plan : recompilez."
                    ).format(label=button_plan.label)
                )
            for state in ButtonState:
                path = directory / button_plan.images.for_state(state)
                _save(render_button(button, state), path, written)
    return written


def _save(image: QImage, path: Path, written: list[Path]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Les stubs de PySide6 6.12 veulent le format en octets, mais Qt ne l'accepte qu'en texte.
    if not image.save(str(path), "PNG"):  # type: ignore[call-overload]
        raise RasterError(tr("Impossible d'écrire l'image « {path} ».").format(path=path))
    written.append(path)
