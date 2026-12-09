"""The choices of the disc and of its encoding, with their texts: one table, read by the
Compile dialog, by the text of the undo steps and by the size gauge of the main window on the
desktop, and by the editor of the Android application.

A *setting* is a field of :class:`~bdstyler.models.DiscSettings` that the user picks from a
short list (the disc, the quality of the video, the size and the color of the subtitles): a
:class:`DiscSetting` holds its field, its title and its ordered :class:`DiscOption` values; an
option holds the value, its name and, if it has one, the sentence that says what it does. The
texts are French, marked with :func:`~bdstyler.i18n.tr_noop` here and translated where they
are shown: ``option.name``, ``option.tooltip`` and ``setting.heading`` give them in the language
of the interface (the Android editor takes them so, its own texts being all literal).

``DiscSetting.affects_size`` marks the settings that change the size of the disc written: the
size gauge offers exactly those (the disc, the quality of the video) in its menu.

Adding a setting (a new field of ``DiscSettings`` taken from a short list) is:

1. one member in :data:`DiscValue`, for the type of its values;
2. one :class:`DiscSetting` constant here, put in :data:`DISC_SETTINGS` (``affects_size=True``
   if it changes the size: the gauge then offers it and nothing else has to change);
3. one ``_combo`` call in the Compile dialog, and one list in ``choices()`` of the Android editor.

The undo text of its change, ``MainWindow._set_disc_field``, is already the title of the
setting. A value that is not an enumeration needs an explicit ``key`` (what the dialog and the
Android editor keep of it) in place of ``value.value``.

No Qt here: the Android application imports this module.
"""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.i18n import tr, tr_noop
from bdstyler.models import DiscType, SubtitleColor, SubtitleSize, VideoQuality

__all__ = [
    "DISC_SETTINGS",
    "DISC_TYPE",
    "SUBTITLE_COLOR",
    "SUBTITLE_SIZE",
    "VIDEO_QUALITY",
    "DiscOption",
    "DiscSetting",
    "DiscValue",
    "setting",
]

#: A value of one of the settings of the disc.
DiscValue = DiscType | VideoQuality | SubtitleSize | SubtitleColor


@dataclass(frozen=True, slots=True)
class DiscOption:
    """One value that a setting offers."""

    value: DiscValue
    #: Its name in the lists (translated when displayed).
    label: str
    #: What it does, for the tooltip of its entry; empty: nothing to add (translated when
    #: displayed).
    hint: str = ""

    @property
    def key(self) -> str:
        """What the lists keep of the value: the text of the project file."""
        return self.value.value

    @property
    def name(self) -> str:
        """Its name, in the language of the interface."""
        return tr(self.label)

    @property
    def tooltip(self) -> str:
        """What it does, in the language of the interface; empty if it does not say."""
        return tr(self.hint) if self.hint else ""


@dataclass(frozen=True, slots=True)
class DiscSetting:
    """A field of the disc settings and the values it offers, in the order of the lists."""

    #: The field of ``DiscSettings`` (and the name given to ``MainWindow._set_disc_field``).
    field: str
    #: Heading of its menu, and text of the undo step of its change (translated when displayed).
    title: str
    options: tuple[DiscOption, ...]
    #: The choice changes the size of the disc written: the size gauge offers it.
    affects_size: bool = False

    @property
    def heading(self) -> str:
        """Its title, in the language of the interface."""
        return tr(self.title)

    def option(self, value: DiscValue) -> DiscOption:
        """The option of ``value``; ``KeyError`` if the setting does not offer it."""
        for option in self.options:
            if option.value == value:
                return option
        raise KeyError(value)


#: Disc it is burned on: what the size is compared with, and what the fitted video fills.
DISC_TYPE = DiscSetting(
    "disc_type",
    tr_noop("Type de disque"),
    (
        DiscOption(DiscType.BD25, tr_noop("BD-25 (25 Go, une couche)")),
        DiscOption(DiscType.BD50, tr_noop("BD-50 (50 Go, deux couches)")),
    ),
    affects_size=True,
)
#: Encodings of the movies: their names, then what they do. No hardware encoder: their
#: Blu-ray compliance is not assured.
VIDEO_QUALITY = DiscSetting(
    "video_quality",
    tr_noop("Qualité de la vidéo"),
    (
        DiscOption(
            VideoQuality.STANDARD,
            tr_noop("Qualité standard (CRF 19)"),
            tr_noop(
                "Qualité constante, avec les réglages Blu-ray de x264 : la taille dépend des images"
            ),
        ),
        DiscOption(
            VideoQuality.HIGH,
            tr_noop("Haute qualité (CRF 17)"),
            tr_noop("Qualité constante plus fine : une image plus fidèle, des fichiers plus gros"),
        ),
        DiscOption(
            VideoQuality.FIT,
            tr_noop("Ajustée au disque"),
            tr_noop(
                "Le débit moyen qui remplit le disque choisi : la taille est connue d'avance, la "
                "qualité dépend de la durée"
            ),
        ),
    ),
    affects_size=True,
)
SUBTITLE_SIZE = DiscSetting(
    "subtitle_size",
    tr_noop("Taille des sous-titres"),
    (
        DiscOption(SubtitleSize.SMALL, tr_noop("Petits")),
        DiscOption(SubtitleSize.NORMAL, tr_noop("Normaux")),
        DiscOption(SubtitleSize.LARGE, tr_noop("Grands")),
    ),
)
SUBTITLE_COLOR = DiscSetting(
    "subtitle_color",
    tr_noop("Couleur des sous-titres"),
    (
        DiscOption(SubtitleColor.WHITE, tr_noop("Blancs")),
        DiscOption(SubtitleColor.YELLOW, tr_noop("Jaunes")),
    ),
)

#: Every setting, in the order of the Compile dialog.
DISC_SETTINGS = (DISC_TYPE, VIDEO_QUALITY, SUBTITLE_SIZE, SUBTITLE_COLOR)


def setting(field: str) -> DiscSetting:
    """The setting of the field ``field`` of the disc settings; ``KeyError`` if it has none."""
    for each in DISC_SETTINGS:
        if each.field == field:
            return each
    raise KeyError(field)
