"""Enumerations of the models.

The values (``.value``) are written as they are in the project files: never rename them
without a schema migration (see :mod:`bdstyler.core.project_io`).
"""

from __future__ import annotations

from enum import StrEnum


class ButtonState(StrEnum):
    """The three visual states of an IGS button (``Interactive Graphics Stream``).

    Each one matches a separate set of graphics objects in the stream: ``normal_state_info``
    (idle), ``selected_state_info`` (cursor highlight) and ``activated_state_info``
    (activation by the user).
    """

    NORMAL = "normal"
    SELECTED = "selected"
    ACTIVATED = "activated"


class Direction(StrEnum):
    """Navigation direction on the remote (up, down, left, right)."""

    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"


class MenuResolution(StrEnum):
    """Menu resolutions (size of the IG graphics plane).

    A disc has one video format and every menu of it has its size
    (:class:`VideoFormat`): a menu of the other size is converted with its elements
    (:mod:`bdstyler.core.menu_scaling`) before the disc can be written.
    """

    HD_1080 = "1920x1080"
    HD_720 = "1280x720"

    @property
    def size(self) -> tuple[int, int]:
        """Width and height in pixels."""
        width, height = self.value.split("x")
        return int(width), int(height)

    @property
    def video_format(self) -> VideoFormat:
        """The video format of the discs whose menus have this size."""
        return VideoFormat.HD_720 if self is MenuResolution.HD_720 else VideoFormat.HD_1080


class VideoFormat(StrEnum):
    """Size of the pictures of a disc: its titles, its menus and its subtitles.

    One format for the whole disc (``bdmvkit`` writes one per disc): 1080 is the default,
    720 (1280 × 720 progressive, 23.976, 50 or 59.94 pictures a second) is EXPERIMENTAL and has
    never been tried on a player.
    """

    HD_1080 = "1080"
    HD_720 = "720"

    @property
    def size(self) -> tuple[int, int]:
        """Width and height in pixels of the pictures of the disc."""
        return self.menu_resolution.size

    @property
    def menu_resolution(self) -> MenuResolution:
        """The size of the menus of a disc of this format."""
        return MenuResolution.HD_720 if self is VideoFormat.HD_720 else MenuResolution.HD_1080


class BackgroundKind(StrEnum):
    COLOR = "color"
    IMAGE = "image"
    VIDEO = "video"


class FitMode(StrEnum):
    """Fitting of an image to its frame."""

    STRETCH = "stretch"  # distortion allowed
    COVER = "cover"  # fills the frame, crops the excess
    CONTAIN = "contain"  # whole image, margins possible


class ShapeKind(StrEnum):
    """The shapes of a menu (their outlines: :mod:`bdstyler.models.shapes`)."""

    RECTANGLE = "rectangle"  # with an optional corner radius
    ELLIPSE = "ellipse"
    TRIANGLE = "triangle"  # point up
    DIAMOND = "diamond"
    PENTAGON = "pentagon"
    HEXAGON = "hexagon"  # flat at the top and at the bottom
    OCTAGON = "octagon"
    STAR = "star"  # five points
    HEART = "heart"
    ARROW = "arrow"  # pointing right
    CHEVRON = "chevron"  # pointing right
    PARALLELOGRAM = "parallelogram"
    CROSS = "cross"
    BANNER = "banner"  # a ribbon with its ends cut in a V
    SPEECH_BUBBLE = "speech_bubble"  # with an optional corner radius


class TextAlign(StrEnum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class GuideOrientation(StrEnum):
    """Direction of a guide of a menu, the line of the editor that elements snap to."""

    VERTICAL = "vertical"  # a vertical line: its position is an x
    HORIZONTAL = "horizontal"  # a horizontal line: its position is a y


class ElementKind(StrEnum):
    """Discriminant of the menu elements in the JSON (``kind`` field)."""

    TEXT = "text"
    IMAGE = "image"
    SHAPE = "shape"
    BUTTON = "button"


class EncodingMode(StrEnum):
    """Video/audio processing of an imported title."""

    AUTO = "auto"  # the video encoded, compliant AC-3 sound copied (the rest encoded)
    REMUX = "remux"  # the video copied as is if it can go onto the disc (experimental)
    TRANSCODE = "transcode"  # the video always encoded, even compliant (sound as AUTO)


class Deinterlace(StrEnum):
    """What an encoded title does against interlaced video (the picture made of two fields)."""

    AUTO = "auto"  # deinterlaced when the analysis of the source says it is interlaced
    OFF = "off"  # never: the fields are encoded as they come, a comb shows on the motion
    ON = "on"  # always, whatever the analysis says: for a file that is wrongly flagged
    #: EXPERIMENTAL, never chosen by ``AUTO``: write real 1080i, on a disc at 25 or 29.97 pictures
    #: a second only: keep the fields of an interlaced source of the same rate that needs no
    #: scaling, or build them from the pictures of a progressive source at twice that rate; a
    #: title that cannot be written that way is treated as ``AUTO`` and the plan says why.
    FIELDS = "fields"


class DiscType(StrEnum):
    """Recordable disc the project is burned on: one layer or two."""

    BD25 = "bd25"
    BD50 = "bd50"

    @property
    def label(self) -> str:
        """Its usual name, the same in every language: "BD-25", "BD-50"."""
        return f"BD-{self.value[2:]}"


class VideoQuality(StrEnum):
    """How the movies are encoded (x264, Blu-ray settings in every case)."""

    STANDARD = "standard"  # constant quality, CRF 19 (bdmvkit's): the size follows the pictures
    HIGH = "high"  # constant quality, CRF 17: finer, larger
    FIT = "fit"  # average rate that fills the disc (bdmvkit.plan): the size is known in advance


class SubtitleSize(StrEnum):
    """Height of the letters of the subtitles drawn from a text, against the picture's."""

    SMALL = "small"  # 4 % of the height of the picture
    NORMAL = "normal"  # 5 %
    LARGE = "large"  # 6 %


class SubtitleColor(StrEnum):
    """Color of the letters of the subtitles drawn from a text (their outline stays black)."""

    WHITE = "white"
    YELLOW = "yellow"


class ScanType(StrEnum):
    PROGRESSIVE = "progressive"
    INTERLACED = "interlaced"


class FieldOrder(StrEnum):
    """Which field of an interlaced picture is shown first (the one that comes first in time)."""

    TFF = "tff"  # the top field first
    BFF = "bff"  # the bottom field first
