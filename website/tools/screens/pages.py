"""The pictures of the first page, of the page of the templates and of the disc being made."""

from __future__ import annotations

from typing import Any

from .stage import STEP, Stage, file_page, select, widen


def _actions(window: Any) -> tuple[float, float, float, float]:
    """The panel on the right from the list of the actions of the selected button down to the
    title that it plays under it, as wide for its height as the other steps of the first page."""
    from PySide6.QtCore import QPoint

    from bdstyler.gui.properties_panel import ActionsEditor

    (editor,) = window._props.findChildren(ActionsEditor)
    left = window._props.mapTo(window, QPoint(0, 0)).x()
    top = editor._list.mapTo(window, QPoint(0, 0)).y() - 3
    width = window._props.width()
    return left, top, width, width * 480 / 864


def home(stage: Stage) -> None:
    """The window in its two looks, and the pieces of it that the first page shows."""
    disc = stage.holiday_disc()
    for look in ("dark", "light"):
        window = stage.open_disc(disc, look)
        select(window, 1)
        stage.shoot(window, f"window-{look}", width=1400)
        if look == "dark":
            widen(window, 330)
            stage.shoot(window, "step-menus", (0, 356, 330, 183.5), 864)
            widen(window, 0)
            stage.shoot(window, "step-canvas", (305, 273, 770, 428), 864)
            widen(window, 0, 390)  # each name of a row stands beside its list in every language
            stage.settle()
            stage.shoot(window, "step-button", _actions(window), 864)
            widen(window, 0)
            window.resize(1440, 860)
            window.new_project()
            gallery = window._backstage.gallery
            gallery.setCurrentRow(gallery.values().index("concert"))
            stage.shoot(window, "crop-templates", file_page(window, 42, 539, 911), 784)
            window.close_backstage()
            select(window, 0)
            window.act_simulation.setChecked(True)
            for pane in (window.act_navigation_pane, window.act_format_pane):
                pane.setChecked(False)
            window.zoom_fit()
            stage.shoot(window, "crop-simulation-wide", (0, 0, 1440, 852), 784)
            stage.shoot(window, "first-disc-simulation", (0, 0, 1440, 852), STEP)
            stage.shoot(window, "step-simulation", (322, 387, 741, 412), 864)
        window.close()


def templates(stage: Stage) -> None:
    """The first menu of every template, in each of its three schemes."""
    from PySide6.QtCore import Qt

    from bdstyler.core.templates import BLANK
    from bdstyler.core.templates import templates as catalogue
    from bdstyler.gui.menu_raster import render_menu_preview

    for template in catalogue():
        if template.key == BLANK:
            continue
        for variant in template.variants:
            project = template.build(variant.key)
            menu = project.main_menu() or project.menus[0]
            picture = render_menu_preview(menu, 1696)
            name = f"template-{template.key}-{variant.key}"
            smooth = Qt.TransformationMode.SmoothTransformation
            stage.save(picture.scaledToWidth(848, smooth), name)
            stage.save(picture.scaledToWidth(424, smooth), f"{name}-small")


def output(stage: Stage) -> None:
    """The disc being compiled, then burned on a drive that exists in memory only."""
    from bdstyler.gui.compile_dialog import Phase

    window = stage.open_disc(stage.holiday_disc())
    dialog = window.compile_disc()
    stage.settle()
    assert dialog.start(), "the compilation did not start"
    bar = dialog.progress_bar

    def advanced() -> bool:
        return bool(bar.maximum()) and bar.value() > 0.45 * bar.maximum()

    stage.wait(advanced, "the middle of the compilation", 900)
    w = dialog.width()
    stage.shoot(dialog, "step-compile", (0.0135 * w, 0.615 * w, 0.4154 * w, 0.2308 * w), 864)
    stage.wait(lambda: dialog.phase is Phase.FINISHED, "the end of the compilation", 1800)

    class Shooter:
        app = stage.app

        @staticmethod
        def shoot(widget: object, _name: str) -> None:
            w = widget.width()
            stage.shoot(widget, "step-burn", (0.0174 * w, 0.512 * w, 0.5373 * w, 0.2985 * w), 864)

    stage.tools.shoot_burn_dialog(Shooter, dialog)
    dialog.close()
    window.close()
