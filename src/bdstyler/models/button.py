"""Interactive Blu-ray menu button: three visual states, navigation, actions."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

from bdstyler.i18n import tr

from .action import Action
from .base import COORDINATE_LIMIT, OUTLINE_LIMIT, STROKE_LIMIT, check_range
from .color import BLACK, SHADOW, WHITE, normalize_color
from .elements import ElementBase, FontStyle, check_shadow
from .enums import ButtonState, Direction, ElementKind, FitMode, ShapeKind
from .geometry import Rect, clamped_rect


@dataclass(kw_only=True)
class StateStyle:
    """Appearance of a button in *one* state (background, border, text color, picture)."""

    fill: str = "#00000000"
    border_color: str = WHITE
    border_width: int = 0
    text_color: str = WHITE
    #: The picture of this state, which takes the place of the one that the three states share
    #: (:attr:`ButtonStyle.image_path`); ``None``: the state shows the shared one, if there is
    #: one. Optional since 2.2.0.
    image_path: Path | None = None

    def __post_init__(self) -> None:
        self.fill = normalize_color(self.fill)
        self.border_color = normalize_color(self.border_color)
        self.text_color = normalize_color(self.text_color)
        if self.border_width < 0:
            raise ValueError(tr("StateStyle : l'épaisseur de bordure doit être ≥ 0"))
        check_range("StateStyle.border_width", self.border_width, 0, STROKE_LIMIT)


@dataclass(kw_only=True)
class ButtonStyle:
    """The three mandatory appearances of a Blu-ray button (normal / selected / activated).

    At compile time each state is rasterized into a separate graphics object (ODS) of the IGS
    stream; the three share the palette (≤ 254 colors + transparency) of the menu page.

    Since 2.2.0 a button may show a picture: one that the three states share
    (:attr:`image_path`), or one of its own for a state (:attr:`StateStyle.image_path`), which
    wins for that state. The fill of a state stays behind its picture, so that a picture with
    transparent parts shows it, and the border is drawn over the picture.

    A button has one :attr:`shape` for its three states, which the fill, the picture, the border
    and the picture of a video follow (:func:`bdstyler.models.shapes.button_figure`).

    The label may have an outline and a shadow, as a text element does (schema 16). They are the
    same in the three states, whose letters keep their own colors, and they are named ``text_``
    and then as the settings of a text.
    """

    normal: StateStyle = field(
        default_factory=lambda: StateStyle(
            fill="#1F2937CC", border_color="#4B5563FF", border_width=2, text_color="#E5E7EBFF"
        )
    )
    selected: StateStyle = field(
        default_factory=lambda: StateStyle(
            fill="#2563EBE6", border_color="#FBBF24FF", border_width=4, text_color="#FFFFFFFF"
        )
    )
    activated: StateStyle = field(
        default_factory=lambda: StateStyle(
            fill="#F59E0BF2", border_color="#FFFFFFFF", border_width=4, text_color="#111827FF"
        )
    )
    corner_radius: int = 12
    #: The picture that the states without one of their own show; ``None``: no picture, the box
    #: of the fill and the border, which every button was until 2.2.0.
    image_path: Path | None = None
    #: How a picture fills the whole button (a picture of the size of the button is not changed,
    #: whatever the mode).
    image_fit: FitMode = FitMode.COVER
    #: The outline of the button in its three states: one of the shapes of the shape elements,
    #: a rectangle by default, which every button was before shapes. ``corner_radius`` counts for
    #: a rectangle and a speech bubble only.
    shape: ShapeKind = ShapeKind.RECTANGLE
    #: The outline of the letters of the label, drawn outside them; 0 = none.
    text_outline_color: str = BLACK
    text_outline_width: int = 0
    #: The shadow of the label (:func:`bdstyler.core.effects.label_underlays`), blurred by
    #: ``text_shadow_blur``; like the outline, it is kept inside the pictures of the button.
    text_shadow: bool = False
    text_shadow_color: str = SHADOW
    text_shadow_dx: int = 4
    text_shadow_dy: int = 4
    text_shadow_blur: int = 6

    def __post_init__(self) -> None:
        if self.corner_radius < 0:
            raise ValueError(tr("ButtonStyle : le rayon de coin doit être ≥ 0"))
        check_range("ButtonStyle.corner_radius", self.corner_radius, 0, COORDINATE_LIMIT)
        self.text_outline_color = normalize_color(self.text_outline_color)
        check_range("ButtonStyle.text_outline_width", self.text_outline_width, 0, OUTLINE_LIMIT)
        check_shadow(self, "text_")

    def for_state(self, state: ButtonState) -> StateStyle:
        if state is ButtonState.SELECTED:
            return self.selected
        if state is ButtonState.ACTIVATED:
            return self.activated
        return self.normal

    def image_for(self, state: ButtonState) -> Path | None:
        """The picture that the button shows in ``state``: that of the state, else the one that
        the three share, else ``None`` (no picture).
        """
        own = self.for_state(state).image_path
        return own if own is not None else self.image_path

    def image_carriers(self) -> tuple[ButtonStyle | StateStyle, ...]:
        """The objects that hold the path of a picture: this style (the shared one) and the
        style of each state. The one place that says where the pictures of a button are, for
        what walks the files of a button by hand (the user templates).
        """
        return (self, self.normal, self.selected, self.activated)


@dataclass(kw_only=True)
class Navigation:
    """Directional neighbors of a button (identifiers of buttons of the *same* menu).

    Matches ``neighbor_info`` of an IGS button (``upper/lower/left/right_button_id_ref``).
    ``None`` = the corresponding key does not move the selection.
    """

    up: str | None = None
    down: str | None = None
    left: str | None = None
    right: str | None = None

    def get(self, direction: Direction) -> str | None:
        return getattr(self, direction.value)  # type: ignore[no-any-return]

    def set(self, direction: Direction, button_id: str | None) -> None:
        setattr(self, direction.value, button_id)

    def targets(self) -> list[str]:
        """Non-null target identifiers (in the order up, down, left, right)."""
        return [t for t in (self.up, self.down, self.left, self.right) if t is not None]

    def clear_target(self, button_id: str) -> bool:
        """Removes any reference to ``button_id``; ``True`` if something changed."""
        changed = False
        for direction in Direction:
            if self.get(direction) == button_id:
                self.set(direction, None)
                changed = True
        return changed


@dataclass(kw_only=True)
class Button(ElementBase):
    """Button: text and/or video thumbnail, three states, navigation and actions."""

    KIND: ClassVar[ElementKind] = ElementKind.BUTTON

    rect: Rect = field(default_factory=lambda: Rect(0, 0, 360, 90))
    label: str = "Bouton"
    font: FontStyle = field(default_factory=lambda: FontStyle(size=40, bold=True))
    style: ButtonStyle = field(default_factory=ButtonStyle)
    navigation: Navigation = field(default_factory=Navigation)
    actions: list[Action] = field(default_factory=list)
    #: Video thumbnail: title from which a frame is extracted (when the disc is compiled, and
    #: for the editor, which shows it) at ``thumbnail_time_ms``, snapped to a picture of the
    #: video, and burned into the menu background where the button's thumbnail box is (since
    #: 2.2.0; experimental, not tried on a player yet).
    thumbnail_title_id: str | None = None
    thumbnail_time_ms: int = 0
    #: The title whose name the label shows: renamed, the video renames the label too
    #: (:mod:`bdstyler.core.title_names`). ``None``: a label of its own.
    name_title_id: str | None = None
    #: The box of the label placed apart from the video picture (since 2.8.0), relative to the
    #: top-left corner of ``rect``, which is then the box of the picture; ``None``: the label is
    #: under the picture, inside ``rect``. Only a button that shows a video has one
    #: (:meth:`active_label`); it is kept, but not used, otherwise.
    label_rect: Rect | None = None

    def __post_init__(self) -> None:
        if self.thumbnail_time_ms < 0:
            raise ValueError(tr("Button : le temps de vignette ne peut pas être négatif"))

    def active_label(self, rect: Rect | None = None) -> Rect | None:
        """The box of the label placed apart from the picture, in menu coordinates, for the
        picture box ``rect`` (the button's without it); ``None`` for a button whose label is
        inside its box: one without :attr:`label_rect`, or that shows no video.

        A ``rect`` of another size than the button's is the button as it would be resized: the
        label is where :func:`label_after_resize` puts it, as whatever resizes the button writes
        it.
        """
        if self.label_rect is None or self.thumbnail_title_id is None:
            return None
        base = self.rect if rect is None else rect
        label = self.label_rect
        if (base.width, base.height) != (self.rect.width, self.rect.height):
            label = label_after_resize(self.rect, base, label)
        return clamped_rect(base.x + label.x, base.y + label.y, label.width, label.height)

    def footprint(self, rect: Rect | None = None) -> Rect:
        """Everything that the button covers on the screen for the picture box ``rect`` (the
        button's without it): that box, with the box of a label placed apart. On the disc, the
        pictures of the button have this size.
        """
        base = self.rect if rect is None else rect
        label = self.active_label(base)
        return base if label is None else base.united(label)


def label_after_resize(old: Rect, new: Rect, label: Rect) -> Rect:
    """``label``, relative to the corner of a picture box, once that box has gone from the size
    of ``old`` to the size of ``new`` (positions do not matter: the label follows the corner).

    A label beside the box (wholly right of it and level with it) moves with its right edge, one
    under it (wholly below and across it) with its bottom edge; a label as wide or as high as the
    box, from the same corner, stays so. A label left of the box or above it follows the corner
    anyway. The rule gives the same label whether the new size is reached at once or through any
    other sizes, so that it can be applied at every keystroke.
    """
    x, y, width, height = label.x, label.y, label.width, label.height
    level = y < old.height and y + height > 0
    across = x < old.width and x + width > 0
    if x == 0 and width == old.width:
        width = new.width
    elif x >= old.width and level:
        x += new.width - old.width
    if y == 0 and height == old.height:
        height = new.height
    elif y >= old.height and across:
        y += new.height - old.height
    return clamped_rect(x, y, width, height)
