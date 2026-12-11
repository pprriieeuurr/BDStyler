"""The choices of the disc and of its encoding, with their texts: one table, read by the
Compile dialog, by the text of the undo steps and by the size gauge of the main window on the
desktop, and by the editor of the Android application.

A *setting* is a field of :class:`~bdstyler.models.DiscSettings` that the user picks from a
short list (the disc, the quality of the video, the size and the color of the subtitles, the video
format, the frame rate, the bit rate of the AC-3 sound): a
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
3. one ``option_combo`` call in the Compile dialog, and one list in ``choices()`` of the Android
   editor.

The undo text of its change, ``MainWindow._set_disc_field``, is already the title of the
setting. A value that is not an enumeration has its own ``key`` (what the dialog and the Android
editor keep of it) in place of ``value.value``: that of a frame rate is its fraction.

:data:`DISC_RATES` is the one list of the frame rates that a 1080 disc can have, read by the dialog,
by the command line (``--frame-rate``), by the Android editor and by the suggestion of
:func:`~bdstyler.core.media_import.suggest_disc_frame_rate`; a test pins it to what the disc
writer and ``bdmvkit`` accept. A 720 disc has its own (:data:`~bdstyler.core.video_format.RATES`,
:func:`frame_rate_setting` gives the choice of each format).

No Qt here: the Android application imports this module.
"""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.i18n import tr, tr_noop
from bdstyler.models import (
    FPS_23_976,
    FPS_25,
    FPS_29_97,
    FPS_50,
    FPS_59_94,
    Ac3BitRate,
    DiscType,
    FrameRate,
    SubtitleColor,
    SubtitleSize,
    VideoFormat,
    VideoQuality,
)

from .video_format import RATES

__all__ = [
    "AC3_BIT_RATE",
    "DISC_RATES",
    "DISC_SETTINGS",
    "DISC_TYPE",
    "FRAME_RATE",
    "FRAME_RATE_720",
    "SUBTITLE_COLOR",
    "SUBTITLE_SIZE",
    "VIDEO_FORMAT",
    "VIDEO_QUALITY",
    "DiscOption",
    "DiscSetting",
    "DiscValue",
    "frame_rate_key",
    "frame_rate_name",
    "frame_rate_setting",
    "setting",
]

#: A value of one of the settings of the disc.
DiscValue = (
    DiscType | VideoQuality | SubtitleSize | SubtitleColor | FrameRate | VideoFormat | Ac3BitRate
)

#: The frame rates of a 1080 disc: 1080p at 23.976, 1080i at 25 and 29.97 (the only 1080 formats
#: that the disc writer and ``bdmvkit`` have). A video at another rate is converted to one of
#: them.
DISC_RATES = RATES[VideoFormat.HD_1080]


def frame_rate_key(rate: FrameRate) -> str:
    """The fraction of a frame rate as the lists and the Android editor keep it: ``"24000/1001"``,
    ``"25/1"`` (what :meth:`FrameRate.parse` reads back).
    """
    return f"{rate.numerator}/{rate.denominator}"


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
        """What the lists keep of the value: the text of the project file, or for a frame rate
        its fraction (:func:`frame_rate_key`).
        """
        value = self.value
        return frame_rate_key(value) if isinstance(value, FrameRate) else value.value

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
#: Size of the pictures of the disc: of its movies, of its menus and of its subtitles. 720p is
#: EXPERIMENTAL: the text of its entry says so, and what it cannot do.
VIDEO_FORMAT = DiscSetting(
    "video_format",
    tr_noop("Format vidéo"),
    (
        DiscOption(
            VideoFormat.HD_1080,
            tr_noop("1080 (1920 × 1080)"),
            tr_noop(
                "Le format des disques Blu-ray : 23.976 i/s en 1080p, 25 et 29.97 i/s en 1080i"
            ),
        ),
        DiscOption(
            VideoFormat.HD_720,
            tr_noop("720p (1280 × 720), expérimental"),
            tr_noop(
                "Expérimental, pas encore essayé sur une platine : films et menus en 1280 × 720 "
                "progressif, à 23.976, 50 ou 59.94 i/s. Les menus sont convertis, une vidéo à 25 "
                "ou 29.97 i/s passe à 50 ou 59.94 i/s (chaque image deux fois). Ni 1080i natif, ni "
                "copie sans ré-encodage"
            ),
        ),
    ),
)
#: Frame rate of a 1080 disc: the one of the menus and of the video that is encoded. Its names
#: are the rates, said in the unit of the interface (frames per second).
FRAME_RATE = DiscSetting(
    "frame_rate",
    tr_noop("Cadence du disque"),
    (
        DiscOption(
            FPS_23_976,
            tr_noop("23.976 i/s"),
            tr_noop("Films et séries : 1080p, la cadence du cinéma"),
        ),
        DiscOption(
            FPS_25,
            tr_noop("25 i/s"),
            tr_noop(
                "Télévision européenne, caméscopes, vidéos à 25 ou 50 i/s : le disque est en "
                "1080i, pas encore essayé sur une platine"
            ),
        ),
        DiscOption(
            FPS_29_97,
            tr_noop("29.97 i/s"),
            tr_noop(
                "Téléphones et caméras d'Amérique et du Japon, vidéos à 30 ou 60 i/s : le disque "
                "est en 1080i, pas encore essayé sur une platine"
            ),
        ),
    ),
)
#: Frame rate of a 720 disc: progressive, and only these three (``bdmvkit`` has no 720p24).
FRAME_RATE_720 = DiscSetting(
    "frame_rate",
    tr_noop("Cadence du disque"),
    (
        DiscOption(
            FPS_23_976,
            tr_noop("23.976 i/s"),
            tr_noop("Films et séries : 720p, pas encore essayé sur une platine"),
        ),
        DiscOption(
            FPS_50,
            tr_noop("50 i/s"),
            tr_noop(
                "Caméscopes, télévision européenne, sport, vidéos à 25 ou 50 i/s : le disque est "
                "en 720p50, pas encore essayé sur une platine"
            ),
        ),
        DiscOption(
            FPS_59_94,
            tr_noop("59.94 i/s"),
            tr_noop(
                "Téléphones, caméras d'Amérique et du Japon, vidéos à 30 ou 60 i/s : le disque "
                "est en 720p59.94, pas encore essayé sur une platine"
            ),
        ),
    ),
)
_AC3_CONVERTED = tr_noop(
    "Débit demandé à l'encodeur AC-3 pour chaque piste convertie. Une piste AC-3 copiée garde son "
    "débit ; la musique des menus reste à 192 kb/s"
)
_AC3_STEREO_NOTHING = tr_noop(
    "Pour un 5.1 exigeant : une piste stéréo n'y gagne rien au-delà de 448 kb/s et prend de la "
    "place pour rien. Ne concerne que les pistes converties ; une piste AC-3 copiée garde son "
    "débit"
)
#: What the encoder is asked for each track that the disc gets by conversion to AC-3: the rates of
#: the standard, up to the 640 kb/s that a Blu-ray allows. The first, ``AUTO``, is the 192 / 448
#: kb/s that every disc always had. Not offered by the size gauge (``affects_size`` stays false,
#: as for the video format and the rate): the gauge computes the size of the disc again after any
#: change of the project, and so takes this one into account.
AC3_BIT_RATE = DiscSetting(
    "ac3_bit_rate",
    tr_noop("Débit AC-3"),
    (
        DiscOption(
            Ac3BitRate.AUTO,
            tr_noop("Automatique (192 / 448 kb/s)"),
            tr_noop(
                "192 kb/s pour une piste stéréo, 448 kb/s à partir de 6 canaux : ce que BDStyler "
                "a toujours écrit. Ne concerne que les pistes converties en AC-3 ; une piste "
                "AC-3 copiée garde son débit, la musique des menus reste à 192 kb/s"
            ),
        ),
        DiscOption(Ac3BitRate.K192, tr_noop("192 kb/s"), _AC3_CONVERTED),
        DiscOption(Ac3BitRate.K224, tr_noop("224 kb/s"), _AC3_CONVERTED),
        DiscOption(Ac3BitRate.K256, tr_noop("256 kb/s"), _AC3_CONVERTED),
        DiscOption(Ac3BitRate.K320, tr_noop("320 kb/s"), _AC3_CONVERTED),
        DiscOption(Ac3BitRate.K384, tr_noop("384 kb/s"), _AC3_CONVERTED),
        DiscOption(Ac3BitRate.K448, tr_noop("448 kb/s"), _AC3_CONVERTED),
        DiscOption(Ac3BitRate.K512, tr_noop("512 kb/s"), _AC3_STEREO_NOTHING),
        DiscOption(Ac3BitRate.K576, tr_noop("576 kb/s"), _AC3_STEREO_NOTHING),
        DiscOption(
            Ac3BitRate.K640,
            tr_noop("640 kb/s"),
            tr_noop(
                "Le maximum d'un AC-3 sur Blu-ray, pour un 5.1 exigeant : une piste stéréo n'y "
                "gagne rien au-delà de 448 kb/s et prend de la place pour rien. Ne concerne que "
                "les pistes converties ; une piste AC-3 copiée garde son débit"
            ),
        ),
    ),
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

#: Every setting of the disc. The video format comes before the frame rate: it decides which rates
#: the disc can have, and choosing it moves the rate (and the menus) in the same step.
DISC_SETTINGS = (
    DISC_TYPE,
    VIDEO_QUALITY,
    SUBTITLE_SIZE,
    SUBTITLE_COLOR,
    VIDEO_FORMAT,
    FRAME_RATE,
    AC3_BIT_RATE,
)


def setting(field: str) -> DiscSetting:
    """The setting of the field ``field`` of the disc settings; ``KeyError`` if it has none."""
    for each in DISC_SETTINGS:
        if each.field == field:
            return each
    raise KeyError(field)


def frame_rate_setting(video_format: VideoFormat) -> DiscSetting:
    """The choice of the frame rate of a disc of ``video_format``: the rates that it can have."""
    return FRAME_RATE_720 if video_format is VideoFormat.HD_720 else FRAME_RATE


def frame_rate_name(rate: FrameRate) -> str:
    """A frame rate as the lists say it, in the language of the interface ("25 i/s"); one that
    a disc cannot have (24, 30...) is said with the same unit, as it is, which is how the list of
    a 720 disc says 50 and 59.94 (its options are named alike).
    """
    for option in FRAME_RATE.options:
        if option.value == rate:
            return option.name
    return tr("{rate} i/s").format(rate=rate.label)
