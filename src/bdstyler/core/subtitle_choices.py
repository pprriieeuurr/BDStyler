"""The look that one subtitle track may have of its own (release 1.5.0): the lists that the title
panel of the desktop and the editor of the Android application offer for its color and its size,
with their words, and the short sentence that says it in the "On the disc" column.

A track that is drawn from a text has the look of the disc (``DiscSettings.subtitle_color`` and
``subtitle_size``, chosen in the Compile dialog) unless it has a color or a size of its own: its
``SubtitleTrack.color`` and ``size`` then take the place of the disc's, each separately. The
first entry of each list is therefore "like the disc", the value ``None``, kept as the empty text
by the places that keep a value as text (the Android editor); the others are the values of the
disc's own lists (:data:`~bdstyler.core.disc_choices.SUBTITLE_COLOR` and ``SUBTITLE_SIZE``), with
the same names. Nothing else of the look is chosen per track: the outline, the margin, the box and
the font are the disc's.

The texts are French, marked with :func:`~bdstyler.i18n.tr_noop` here and translated where they
are shown, as in :mod:`bdstyler.core.audio_choices`, which this module follows.

No Qt here: the Android application imports this module.
"""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.core.disc_choices import SUBTITLE_COLOR, SUBTITLE_SIZE
from bdstyler.i18n import tr, tr_noop
from bdstyler.models import SubtitleColor, SubtitleSize

__all__ = [
    "SUBTITLE_TRACK_COLORS",
    "SUBTITLE_TRACK_SIZES",
    "TrackLookOption",
    "look_summary",
    "track_look_option",
]


@dataclass(frozen=True, slots=True)
class TrackLookOption:
    """One value that the color or the size of a subtitle track offers."""

    #: The value of ``SubtitleTrack.color`` or ``size``: ``None`` is "like the disc".
    value: SubtitleColor | SubtitleSize | None
    #: Its name in the lists (translated when displayed).
    label: str
    #: What it does, for the tooltip of its entry; empty: nothing to add (translated when
    #: displayed).
    hint: str = ""

    @property
    def key(self) -> str:
        """What the lists keep of the value: the text of the project file, and the empty text for
        "like the disc".
        """
        return "" if self.value is None else self.value.value

    @property
    def name(self) -> str:
        """Its name, in the language of the interface."""
        return tr(self.label)

    @property
    def tooltip(self) -> str:
        """What it does, in the language of the interface; empty if it does not say."""
        return tr(self.hint) if self.hint else ""


#: The colors of a track, in the order of the lists: the disc's, then those of the disc's list.
SUBTITLE_TRACK_COLORS: tuple[TrackLookOption, ...] = (
    TrackLookOption(
        None,
        tr_noop("Comme le disque"),
        tr_noop("La couleur choisie pour tout le disque, dans la fenêtre de compilation"),
    ),
    *(TrackLookOption(SubtitleColor(each.key), each.label) for each in SUBTITLE_COLOR.options),
)
#: The sizes of a track, in the order of the lists: the disc's, then those of the disc's list.
SUBTITLE_TRACK_SIZES: tuple[TrackLookOption, ...] = (
    TrackLookOption(
        None,
        tr_noop("Comme le disque"),
        tr_noop("La taille choisie pour tout le disque, dans la fenêtre de compilation"),
    ),
    *(TrackLookOption(SubtitleSize(each.key), each.label) for each in SUBTITLE_SIZE.options),
)

#: How the "On the disc" column names a color and a size of its own: they qualify a *track*, so
#: unlike the names of the lists (those of the subtitles, in the plural) they are singular.
_COLOR_WORDS = {SubtitleColor.WHITE: tr_noop("blanche"), SubtitleColor.YELLOW: tr_noop("jaune")}
_SIZE_WORDS = {
    SubtitleSize.SMALL: tr_noop("petite"),
    SubtitleSize.NORMAL: tr_noop("normale"),
    SubtitleSize.LARGE: tr_noop("grande"),
}


def track_look_option(
    options: tuple[TrackLookOption, ...], value: SubtitleColor | SubtitleSize | None
) -> TrackLookOption:
    """The entry of ``options`` that holds ``value`` (``None``: "like the disc")."""
    return next(option for option in options if option.value is value)


def look_summary(color: SubtitleColor | None, size: SubtitleSize | None) -> str:
    """What a track has of its own, in the words of the "On the disc" column and of its tooltip
    (``"jaune, grande"``), in the language of the interface; empty when it has the look of the
    disc.
    """
    words = []
    if color is not None:
        words.append(tr(_COLOR_WORDS[color]))
    if size is not None:
        words.append(tr(_SIZE_WORDS[size]))
    return ", ".join(words)
