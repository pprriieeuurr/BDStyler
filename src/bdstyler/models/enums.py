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


class SlideTransition(StrEnum):
    """How a slideshow goes from one photo to the next."""

    CUT = "cut"
    FADE = "fade"  # the next photo fades in over the one before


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

    AUTO = "auto"  # the video encoded, the sound as each track's ``AudioMode`` says
    REMUX = "remux"  # the video copied as is if it can go onto the disc (experimental)
    TRANSCODE = "transcode"  # the video always encoded, even compliant (sound as AUTO)


class AudioMode(StrEnum):
    """What a title does with one of its audio tracks (``TrackSelection.audio_mode``)."""

    #: Compliant AC-3 copied as it is, any other sound converted to AC-3: what a disc always did.
    AUTO = "auto"
    #: EXPERIMENTAL, never chosen by ``AUTO``, not tried on a player: keep the original sound when
    #: the Blu-ray format allows it. AC-3 stays copied, DTS and DTS-HD are copied, a TrueHD too
    #: with an AC-3 core (on a DVD it is written as LPCM), other lossless sound (FLAC, ALAC, PCM)
    #: is written as LPCM; any other sound, or a track that does not fit the TrueHD, LPCM or DTS
    #: rules, is converted as in ``AUTO`` and the plan says why.
    KEEP = "keep"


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
    """Recordable disc the project is burned on: a Blu-ray or a DVD, one layer or two."""

    BD25 = "bd25"
    BD50 = "bd50"
    #: EXPERIMENTAL: a DVD, which holds an AVCHD disc (:attr:`avchd`), not tried on a player.
    DVD5 = "dvd5"
    DVD9 = "dvd9"

    @property
    def avchd(self) -> bool:
        """Whether the disc is a DVD, written as an AVCHD disc (:mod:`bdstyler.bdmv.avchd`):
        high definition at no more than 18 Mbit/s, for the Blu-ray players that read it.
        """
        return self in (DiscType.DVD5, DiscType.DVD9)

    @property
    def label(self) -> str:
        """Its usual name, the same in every language: "BD-25", "BD-50", "DVD-5", "DVD-9"."""
        return _DISC_LABELS[self]


_DISC_LABELS = {
    DiscType.BD25: "BD-25",
    DiscType.BD50: "BD-50",
    DiscType.DVD5: "DVD-5",
    DiscType.DVD9: "DVD-9",
}


class VideoQuality(StrEnum):
    """How the movies are encoded (x264, Blu-ray settings in every case)."""

    STANDARD = "standard"  # constant quality, CRF 19 (bdmvkit's): the size follows the pictures
    HIGH = "high"  # constant quality, CRF 17: finer, larger
    FIT = "fit"  # average rate that fills the disc (bdmvkit.plan): the size is known in advance


class Ac3BitRate(StrEnum):
    """Bit rate asked of the AC-3 encoder for the sound that a title gets by conversion (the
    value is in kbit/s): the standard AC-3 rates from 192 up to the 640 of the Blu-ray maximum
    (``compliance.MAX_AC3_BIT_RATE``, checked by a test: a model does not import the disc layer).
    """

    #: What bdmvkit's encoder writes, and what a disc always had: 192 kbit/s in stereo, 448 kbit/s
    #: from 6 channels.
    AUTO = "auto"
    K192 = "192"
    K224 = "224"
    K256 = "256"
    K320 = "320"
    K384 = "384"
    K448 = "448"
    K512 = "512"
    K576 = "576"
    K640 = "640"

    @property
    def bits_per_second(self) -> int | None:
        """The rate in bit/s; ``None`` for ``AUTO`` (the encoder's own)."""
        return None if self is Ac3BitRate.AUTO else int(self.value) * 1000


class SubtitleSize(StrEnum):
    """Height of the letters of the subtitles drawn from a text, against the picture's."""

    SMALL = "small"  # 4 % of the height of the picture
    NORMAL = "normal"  # 5 %
    LARGE = "large"  # 6 %


class SubtitleColor(StrEnum):
    """Color of the letters of the subtitles drawn from a text (their outline stays black)."""

    WHITE = "white"
    YELLOW = "yellow"


class SubtitleOutline(StrEnum):
    """Width of the black outline of the letters of the subtitles drawn from a text, against the
    height of the letters (release 1.5.0): a thin one is a thirty-sixth of it, a normal one an
    eighteenth, the outline that every disc had until then, a thick one a tenth.
    """

    THIN = "thin"
    NORMAL = "normal"
    THICK = "thick"


class SubtitleMargin(StrEnum):
    """Distance from the bottom (and from the top, for the subtitles placed there) of the picture
    to the subtitles drawn from a text (release 1.5.0): 60, 72 and 120 pixels of a 1080-line
    picture, 40, 48 and 80 of a 720-line one. Normal is what every disc had until then; none
    of the three leaves the title safe area, the 5 % of the height that a television may cut off,
    with the fonts that the subtitles are drawn with by default (a font of the user's own may need
    more than the lowest margin).
    """

    LOW = "low"  # close to the edge: 5.6 % of the height of the picture
    NORMAL = "normal"  # 6.7 %
    HIGH = "high"  # far from the edge: 11.1 %


class ScanType(StrEnum):
    PROGRESSIVE = "progressive"
    INTERLACED = "interlaced"


class FieldOrder(StrEnum):
    """Which field of an interlaced picture is shown first (the one that comes first in time)."""

    TFF = "tff"  # the top field first
    BFF = "bff"  # the bottom field first
