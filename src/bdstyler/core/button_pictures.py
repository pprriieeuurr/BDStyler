"""The pictures of the buttons that the disc would be burned without.

A button shows the picture of its style (``ButtonStyle.image_for``, since 2.2.0). One that is
missing, or that cannot be read, is not drawn: the button is burned as a plain box — its fill,
its border and its text, as every button was before pictures — so that it stays usable; and the
user is told before the disc is made, as for the other pictures of the menus
(``core.pipeline``). The buttons of the pop-up menu of a title are told of by their title.

Nothing here opens a file: only whether it is there, and what ``readable`` says of it (the
reading that will draw it, ``gui.qt_utils.picture_readable``), as for the background and the
images of the menus.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from bdstyler.i18n import tr
from bdstyler.models import Button, ButtonState, Menu, Project, Title

__all__ = ["button_name", "missing_button_pictures"]


def missing_button_pictures(
    project: Project, readable: Callable[[Path], bool] | None
) -> tuple[str, ...]:
    """One sentence for each picture of a visible button that is missing, or that ``readable``
    refuses (``None``: only the missing ones are announced), menu after menu, button after button
    (a hidden one is not burned), the pictures of a button in the order of its states. A picture
    that several states show is announced once for the button: it is the file that is missing.
    The menus of the disc come first, then the pop-up menus of the titles.
    """
    menus: list[tuple[Menu, Title | None]] = [(menu, None) for menu in project.menus]
    menus += [(title.popup, title) for title in project.titles if title.popup is not None]
    found: list[str] = []
    for menu, owner in menus:
        place = {"menu": menu.name} if owner is None else {"title": owner.name}
        number = 0
        for button in menu.buttons():
            if not button.visible:
                continue
            number += 1
            for path in _shown(button):
                if not path.is_file():
                    text = (
                        tr(
                            "Menu « {menu} » : l'image « {image} » du bouton « {button} » est "
                            "introuvable ; le bouton sera gravé sans elle (couleur de fond, "
                            "bordure et texte)."
                        )
                        if owner is None
                        else tr(
                            "« {title} » : l'image « {image} » du bouton « {button} » de son menu "
                            "pop-up est introuvable ; le bouton sera gravé sans elle (couleur de "
                            "fond, bordure et texte)."
                        )
                    )
                elif readable is not None and not readable(path):
                    text = (
                        tr(
                            "Menu « {menu} » : l'image « {image} » du bouton « {button} » ne peut "
                            "pas être lue (fichier abîmé ou format inconnu) ; le bouton sera "
                            "gravé sans elle (couleur de fond, bordure et texte)."
                        )
                        if owner is None
                        else tr(
                            "« {title} » : l'image « {image} » du bouton « {button} » de son menu "
                            "pop-up ne peut pas être lue (fichier abîmé ou format inconnu) ; le "
                            "bouton sera gravé sans elle (couleur de fond, bordure et texte)."
                        )
                    )
                else:
                    continue
                name = button_name(button, number)
                found.append(text.format(**place, image=path.name, button=name))
    return tuple(found)


def _shown(button: Button) -> list[Path]:
    """The files that the three states of a button show, each once, in the order of the states."""
    shown: list[Path] = []
    for state in ButtonState:
        path = button.style.image_for(state)
        if path is not None and path not in shown:
            shown.append(path)
    return shown


def button_name(button: Button, number: int) -> str:
    """How a message calls a button: its text, else its name, else its number among the buttons
    that are burned (the one of the pictures of the plan, ``button01_normal.png``).
    """
    return button.label.strip() or button.name.strip() or tr("n° {number}").format(number=number)
