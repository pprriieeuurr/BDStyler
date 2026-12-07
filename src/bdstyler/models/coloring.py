"""The coloring of a project made from a template: how its colors follow one another from one
variant of the template to the next, so that they can be changed afterwards.

Each *slot* is a color of the template: what it is in each variant, what it is now, and the
fields that it paints (:mod:`bdstyler.core.palette`). A field follows its slot as long as it has
its color; changed by hand to another one, it keeps it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from bdstyler.i18n import tr

from .color import normalize_color


@dataclass(kw_only=True)
class ColorSlot:
    """A color of a template, from one variant to the next."""

    #: Its color in each variant, in the order of :attr:`Coloring.variants`.
    colors: list[str]
    #: Its color now.
    current: str
    #: The fields that it paints: "id of the menu or of the element:field".
    uses: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.colors = [normalize_color(color) for color in self.colors]
        self.current = normalize_color(self.current)


@dataclass(kw_only=True)
class Coloring:
    """The colors of a project made from a template, and those of its variants."""

    #: Key of the template of the catalog that gave the variants.
    template: str
    #: Keys of its variants.
    variants: list[str]
    slots: list[ColorSlot] = field(default_factory=list)

    def __post_init__(self) -> None:
        if any(len(slot.colors) != len(self.variants) for slot in self.slots):
            raise ValueError(tr("Coloring : une couleur par variante est attendue"))
