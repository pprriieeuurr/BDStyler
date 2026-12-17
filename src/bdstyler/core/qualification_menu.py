"""What the main menu of the qualification disc shows below its buttons: the star and the word
that test A4 looks at, drawn with the graphic effects of the menu elements, and the stamp of the
disc.

The star is turned by 15 degrees, filled with a gradient from gold to orange, over a blurred
shadow; under it, a word with an outline. They stand in the middle of the menu, away from the
stamp, which is at its right: both are here so that they are laid out together. They are laid
out for 1920 x 1080: a 720 disc has them converted with the rest of its menus, the lengths of
their effects included (:mod:`bdstyler.core.menu_scaling`). Pure data: neither Qt nor processes.
"""

from __future__ import annotations

from bdstyler.models import FontStyle, Rect, ShapeElement, ShapeKind, TextAlign, TextElement

__all__ = ["EFFECTS_WORD", "below_the_buttons", "effects"]

#: Word of the main menu that is drawn with an outline, under the star (test A4).
EFFECTS_WORD = "EFFETS"


def below_the_buttons(stamp: str) -> list[ShapeElement | TextElement]:
    """What goes below the buttons of the main menu: the stamp of the disc (``stamp``; none when
    it is empty), then the star and the word of test A4.
    """
    elements: list[ShapeElement | TextElement] = []
    if stamp:
        elements.append(
            TextElement(
                name="repère",
                rect=Rect(1180, 960, 620, 50),
                text=stamp,
                font=FontStyle(size=28),
                color="#94A3B8FF",
                align=TextAlign.RIGHT,
            )
        )
    return elements + effects()


def effects() -> list[ShapeElement | TextElement]:
    """What the main menu shows of the graphic effects of the menu elements (test A4): a star
    turned by 15 degrees, filled with a gradient from gold to orange, over a blurred shadow; under
    it, a word with an outline.

    They stand below the buttons, in the middle of the menu, away from the stamp. The shadow is
    pale: a dark one would not show on the dark background of the menu.
    """
    star = ShapeElement(
        name="étoile",
        rect=Rect(880, 752, 160, 160),
        shape=ShapeKind.STAR,
        rotation=15,
        fill="#FFD700FF",
        gradient=True,
        gradient_color="#FF8C00FF",
        gradient_angle=90,
        shadow=True,
        shadow_color="#93C5FD99",
        shadow_dx=8,
        shadow_dy=8,
        shadow_blur=10,
    )
    word = TextElement(
        name="effets",
        rect=Rect(760, 960, 400, 56),
        text=EFFECTS_WORD,
        font=FontStyle(size=44, bold=True),
        align=TextAlign.CENTER,
        outline_color="#C2410CFF",
        outline_width=4,
    )
    return [star, word]
