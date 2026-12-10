"""Guides of a menu: lines that the editor draws and that elements snap to.

A guide belongs to the project, so that it travels with the file, with the templates made from
it and with undo; it is a help for the person who places the elements, nothing of it reaches
the disc (neither the plan nor the pictures of the menus read it).
"""

from __future__ import annotations

from dataclasses import dataclass

from .base import COORDINATE_LIMIT, check_range
from .enums import GuideOrientation


@dataclass(frozen=True, slots=True)
class Guide:
    """A line across a menu, in pixels of the graphics plane.

    Immutable, like :class:`~bdstyler.models.geometry.Rect`: moving a guide replaces it. The
    position is an integer, as the coordinates of an element are; a guide outside the menu is
    kept as it is (the editor neither draws it nor snaps to it).
    """

    orientation: GuideOrientation
    #: ``x`` of a vertical guide, ``y`` of a horizontal one.
    position: int

    def __post_init__(self) -> None:
        check_range("Guide.position", self.position, -COORDINATE_LIMIT, COORDINATE_LIMIT)
