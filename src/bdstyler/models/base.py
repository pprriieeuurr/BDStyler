"""Building blocks shared by the data models."""

from __future__ import annotations

import uuid

from bdstyler.i18n import tr

#: Largest coordinate, width or height of an element (pixels). A menu is 1920 × 1080: nothing
#: comes near, but a project file corrected by hand, or damaged, can hold any number, and Qt
#: counts in 32 bits: a size of billions made the editor crash instead of being refused.
COORDINATE_LIMIT = 1_000_000
#: Largest font size (pixels); the editor offers up to 600.
FONT_SIZE_LIMIT = 2_000
#: Largest width of an outline or of a border (pixels); the editor offers up to 100.
STROKE_LIMIT = 1_000
#: Widest outline of a text (pixels); the editors offer up to :data:`OUTLINE_OFFERED`.
OUTLINE_LIMIT = 100
#: Furthest a shadow is moved, each way (pixels); the editors offer up to
#: :data:`SHADOW_OFFSET_OFFERED`.
SHADOW_OFFSET_LIMIT = 500
#: Largest blur of a shadow (pixels); the editors offer up to :data:`BLUR_OFFERED`.
BLUR_LIMIT = 100
#: What the properties of the desktop and of the phone offer of the outline, of the offset of a
#: shadow (each way) and of its blur: the pixels of the effects are counted for these
#: (``core/effects.py``), and a menu taken to another size keeps its effects within them.
OUTLINE_OFFERED = 50
SHADOW_OFFSET_OFFERED = 200
BLUR_OFFERED = 50


def check_range(name: str, value: int, low: int, high: int) -> None:
    """``ValueError`` unless ``low <= value <= high``; ``name`` says which field, as its class
    writes it ("FontStyle.size").
    """
    if not low <= value <= high:
        raise ValueError(
            tr("{name} : valeur {value} hors limites (de {low} à {high})").format(
                name=name, value=value, low=low, high=high
            )
        )


def new_id() -> str:
    """Generates an opaque and stable identifier (32 hexadecimal characters).

    References between objects of the project (target of an action, navigation neighbor,
    default button…) go through these identifiers rather than list indexes: they survive
    insertions, deletions and reorderings. The numbers imposed by the Blu-ray format (title
    number, 16-bit ``button_id``, PlayList number…) are computed at compile time and never
    stored in the project.
    """
    return uuid.uuid4().hex
