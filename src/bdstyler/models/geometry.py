"""Integer geometry of the menu elements (coordinates in pixels of the graphics plane)."""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.i18n import tr

from .base import COORDINATE_LIMIT, check_range


@dataclass(frozen=True, slots=True)
class Rect:
    """Rectangle in pixels; the origin (0, 0) is the top-left corner of the menu.

    Immutable: the rectangle of an element is replaced rather than modified, which simplifies
    undo/redo (the old value is kept as is). The coordinates are integers because
    ``button_horizontal_position`` and ``object_horizontal_position`` of an IGS stream are
    16-bit integers.
    """

    # No default values: a project file missing a coordinate is corrupt and must be reported, not
    # silently "repaired".
    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width < 1 or self.height < 1:
            raise ValueError(
                tr("Rect : dimensions invalides ({width}×{height})").format(
                    width=self.width, height=self.height
                )
            )
        for name in ("x", "y"):
            check_range(f"Rect.{name}", getattr(self, name), -COORDINATE_LIMIT, COORDINATE_LIMIT)
        for name in ("width", "height"):
            check_range(f"Rect.{name}", getattr(self, name), 1, COORDINATE_LIMIT)

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.width / 2, self.y + self.height / 2

    def moved(self, dx: int, dy: int) -> Rect:
        return Rect(self.x + dx, self.y + dy, self.width, self.height)

    def united(self, other: Rect) -> Rect:
        """The smallest rectangle that holds both, held within the limits of the model."""
        left = min(self.x, other.x)
        top = min(self.y, other.y)
        right = max(self.right, other.right)
        bottom = max(self.bottom, other.bottom)
        return clamped_rect(left, top, right - left, bottom - top)

    def contains(self, other: Rect) -> bool:
        """True if ``other`` is entirely inside this rectangle."""
        return (
            other.x >= self.x
            and other.y >= self.y
            and other.right <= self.right
            and other.bottom <= self.bottom
        )

    def intersects(self, other: Rect) -> bool:
        return not (
            other.x >= self.right
            or other.right <= self.x
            or other.y >= self.bottom
            or other.bottom <= self.y
        )

    def clamped_into(self, bounds: Rect) -> Rect:
        """Shifts the rectangle (without resizing it) so that it fits in ``bounds``.

        If the rectangle is larger than ``bounds``, it is aligned on its top-left edge.
        """
        x = min(max(self.x, bounds.x), max(bounds.x, bounds.right - self.width))
        y = min(max(self.y, bounds.y), max(bounds.y, bounds.bottom - self.height))
        return Rect(x, y, self.width, self.height)


def clamped_rect(x: int, y: int, width: int, height: int) -> Rect:
    """A rectangle of these values, each held within the limits of the model (at least 1 × 1):
    for a rectangle worked out from others, which a file written by hand may put near the limits.
    """
    return Rect(
        min(max(x, -COORDINATE_LIMIT), COORDINATE_LIMIT),
        min(max(y, -COORDINATE_LIMIT), COORDINATE_LIMIT),
        min(max(width, 1), COORDINATE_LIMIT),
        min(max(height, 1), COORDINATE_LIMIT),
    )
