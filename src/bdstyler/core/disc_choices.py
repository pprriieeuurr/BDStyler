"""The choices of the disc and of its encoding, with their texts: one table, read by the
Compile dialog, by the text of the undo steps and by the size gauge of the main window on the
desktop, and by the editor of the Android application.

A *setting* is a field of :class:`~bdstyler.models.DiscSettings` that the user picks from a
short list (the disc, the quality of the video, the size, the color, the outline and the margin of
the subtitles, the video format, the frame rate, the bit rate of the AC-3 sound): a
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

A field that is on or off (``DiscSettings.normalize_loudness``, since 1.3.0, and
``DiscSettings.subtitle_box``, since 1.5.0) is not a setting but a :class:`DiscToggle`: a box in
the dialog, a Yes or No in the information page of the File view, a two-value list in the Android
editor, and the title of its undo step, all from the one description, in :data:`DISC_TOGGLES`. It
stays out of :data:`DISC_SETTINGS`, which holds the lists (the tests of the dialog, of the size
gauge and of the Android parity walk that table and expect an enumeration in each of its entries).
Adding a toggle is one :class:`DiscToggle` constant, put in :data:`DISC_TOGGLES`, one box in the
dialog and one list in ``choices()`` of the Android editor; ``MainWindow._set_disc_field`` already
finds its undo text with :func:`field_heading`. The font of the subtitles
(``DiscSettings.subtitle_font``, a text) is neither: the interface lists the families of the
machine, and the core only gives the title of its undo step (:data:`SUBTITLE_FONT_TITLE`, which
:func:`field_heading` also finds).

:data:`DISC_RATES` is the one list of the frame rates that a 1080 disc can have, read by the dialog,
by the command line (``--frame-rate``), by the Android editor and by the suggestion of
:func:`~bdstyler.core.media_import.suggest_disc_frame_rate`; a test pins it to what the disc
writer and ``bdmvkit`` accept. A 720 disc has its own (:data:`~bdstyler.core.video_format.RATES`,
:func:`frame_rate_setting` gives the choice of each format).

No Qt here: the Android application imports this module.
"""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.bdmv import loudness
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
    SubtitleMargin,
    SubtitleOutline,
    SubtitleSize,
    VideoFormat,
    VideoQuality,
)

from .video_format import RATES

__all__ = [
    "AC3_BIT_RATE",
    "DISC_RATES",
    "DISC_SETTINGS",
    "DISC_TOGGLES",
    "DISC_TYPE",
    "FRAME_RATE",
    "FRAME_RATE_720",
    "KEY_OFF",
    "KEY_ON",
    "NORMALIZE_LOUDNESS",
    "SUBTITLE_BOX",
    "SUBTITLE_COLOR",
    "SUBTITLE_FONT_FIELD",
    "SUBTITLE_FONT_TITLE",
    "SUBTITLE_MARGIN",
    "SUBTITLE_OUTLINE",
    "SUBTITLE_SIZE",
    "VIDEO_FORMAT",
    "VIDEO_QUALITY",
    "DiscOption",
    "DiscSetting",
    "DiscToggle",
    "DiscValue",
    "field_heading",
    "frame_rate_key",
    "frame_rate_name",
    "frame_rate_setting",
    "setting",
    "toggle",
]

#: A value of one of the settings of the disc.
DiscValue = (
    DiscType
    | VideoQuality
    | SubtitleSize
    | SubtitleColor
    | SubtitleOutline
    | SubtitleMargin
    | FrameRate
    | VideoFormat
    | Ac3BitRate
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


#: The two values of a toggle, as the Android editor keeps them.
KEY_ON = "on"
KEY_OFF = "off"


@dataclass(frozen=True, slots=True)
class DiscToggle:
    """A field of the disc settings that is on or off, with its texts: its title (the heading of
    the Info page of the File view, the text of the undo step of its change), the
    label of its box in the Compile dialog, and what it does, for the tooltip of the box and the
    note of the Android editor. The Android editor keeps its value as :data:`KEY_ON` and
    :data:`KEY_OFF` (its lists hold strings).

    The numbers of the loudness are not written in the texts, but filled in when they are shown
    (``{target}``, ``{peak}``, from :mod:`bdstyler.bdmv.loudness`): a text cannot say another
    level than the one the writer reaches.
    """

    #: The field of ``DiscSettings`` (and the name given to ``MainWindow._set_disc_field``).
    field: str
    #: Heading of its row, and text of the undo step of its change (translated when displayed).
    title: str
    #: Label of its box (translated when displayed).
    label: str
    #: What it does, for the tooltip of its box (translated when displayed).
    hint: str
    #: What its two values are called in a list and in a row of the information page.
    on: str = tr_noop("Oui")
    off: str = tr_noop("Non")

    @property
    def heading(self) -> str:
        """Its title, in the language of the interface."""
        return tr(self.title)

    @property
    def name(self) -> str:
        """The label of its box, in the language of the interface."""
        return self._filled(self.label)

    @property
    def tooltip(self) -> str:
        """What it does, in the language of the interface."""
        return self._filled(self.hint)

    def value_name(self, value: bool) -> str:
        """The name of one of its two values, in the language of the interface."""
        return tr(self.on) if value else tr(self.off)

    @staticmethod
    def key(value: bool) -> str:
        """What the Android editor keeps of ``value``."""
        return KEY_ON if value else KEY_OFF

    @staticmethod
    def value(key: str) -> bool:
        """The value that ``key`` stands for; ``ValueError`` if it is neither key."""
        if key not in (KEY_ON, KEY_OFF):
            raise ValueError(key)
        return key == KEY_ON

    def options(self) -> list[tuple[str, str]]:
        """Its two values for a list: ``(key, name)``, off first (what a disc has by default)."""
        return [(self.key(value), self.value_name(value)) for value in (False, True)]

    @staticmethod
    def _filled(text: str) -> str:
        return tr(text).format(target=loudness.TARGET_I, peak=loudness.TARGET_TP)


#: Disc it is burned on: what the size is compared with, and what the fitted video fills.
DISC_TYPE = DiscSetting(
    "disc_type",
    tr_noop("Type de disque"),
    (
        DiscOption(DiscType.BD25, tr_noop("BD-25 (25 Go, une couche)")),
        DiscOption(DiscType.BD50, tr_noop("BD-50 (50 Go, deux couches)")),
        # a DVD holds an AVCHD disc (EXPERIMENTAL, the plan says so)
        DiscOption(DiscType.DVD5, tr_noop("DVD-5 AVCHD (4,7 Go, une couche)")),
        DiscOption(DiscType.DVD9, tr_noop("DVD-9 AVCHD (8,5 Go, deux couches)")),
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
                "Expérimental, essayé en partie sur une seule platine, à 50 i/s : films et menus "
                "en 1280 × 720 progressif, à 23.976, 50 ou 59.94 i/s. Les menus sont convertis, "
                "une vidéo à 25 ou 29.97 i/s passe à 50 ou 59.94 i/s (chaque image deux fois). Pas "
                "de 1080i natif ; la copie sans ré-encodage n'accepte qu'une vidéo déjà en "
                "1280 × 720 progressif au rythme du disque"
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
                "1080i, essayé en partie sur une platine"
            ),
        ),
        DiscOption(
            FPS_29_97,
            tr_noop("29.97 i/s"),
            tr_noop(
                "Téléphones et caméras d'Amérique et du Japon, vidéos à 30 ou 60 i/s : le disque "
                "est en 1080i, essayé en partie sur une platine"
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
                "en 720p50, essayé en partie sur une platine"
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
    "Débit demandé à l'encodeur AC-3 pour chaque piste convertie et pour le cœur AC-3 d'un TrueHD "
    "gardé. Une piste AC-3 copiée garde son débit ; la musique des menus reste à 192 kb/s"
)
_AC3_STEREO_NOTHING = tr_noop(
    "Pour un 5.1 exigeant : une piste stéréo n'y gagne rien au-delà de 448 kb/s et prend de la "
    "place pour rien. Ne concerne que les pistes converties et le cœur AC-3 d'un TrueHD gardé ; "
    "une piste AC-3 copiée garde son débit"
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
                "a toujours écrit. Ne concerne que les pistes converties en AC-3 (le cœur AC-3 "
                "d'un TrueHD gardé est, lui, à 640 kb/s en 5.1) ; une piste AC-3 copiée garde son "
                "débit, la musique des menus reste à 192 kb/s"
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
                "les pistes converties et le cœur AC-3 d'un TrueHD gardé ; une piste AC-3 copiée "
                "garde son débit"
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
#: Width of the black outline of the letters of the subtitles drawn from a text (since 1.5.0). The
#: texts say the share of the height of the letters that each takes, which a test checks against
#: ``subtitle_look.OUTLINE_DIVISORS``; none of the three has been tried on a player.
SUBTITLE_OUTLINE = DiscSetting(
    "subtitle_outline",
    tr_noop("Contour des sous-titres"),
    (
        DiscOption(
            SubtitleOutline.THIN,
            tr_noop("Fin"),
            tr_noop(
                "1/36 de la hauteur des lettres : un trait discret, qui cache moins l'image. Pas "
                "encore essayé sur une platine"
            ),
        ),
        DiscOption(
            SubtitleOutline.NORMAL,
            tr_noop("Normal"),
            tr_noop("1/18 de la hauteur des lettres : le contour de tous les disques jusqu'ici"),
        ),
        DiscOption(
            SubtitleOutline.THICK,
            tr_noop("Épais"),
            tr_noop(
                "1/10 de la hauteur des lettres : reste lisible sur les images claires. Pas "
                "encore essayé sur une platine"
            ),
        ),
    ),
)
#: Distance from the bottom edge of the picture to the subtitles, and from the top edge to those
#: placed at the top (since 1.5.0). The texts say it as a share of the height and in pixels of a
#: 1080-line picture (a 720-line one has two thirds of them), which a test checks against
#: ``subtitle_look.MARGINS``; the three stay inside the title safe area with the usual fonts (a
#: font of the user's own may need a larger margin: the text of the lowest says so).
SUBTITLE_MARGIN = DiscSetting(
    "subtitle_margin",
    tr_noop("Marge des sous-titres"),
    (
        DiscOption(
            SubtitleMargin.LOW,
            tr_noop("Réduite"),
            tr_noop(
                "5,6 % de la hauteur de l'image (60 pixels sur 1080 lignes) : plus près du bord, "
                "dans la zone sûre des titres avec la police par défaut (avec une autre police, "
                "prenez une marge plus grande si ses accents ou ses lettres descendantes en "
                "sortent). Une télévision qui rogne l'image peut en couper un peu. Pas encore "
                "essayé sur une platine"
            ),
        ),
        DiscOption(
            SubtitleMargin.NORMAL,
            tr_noop("Normale"),
            tr_noop(
                "6,7 % de la hauteur de l'image (72 pixels sur 1080 lignes) : la marge de tous les "
                "disques jusqu'ici"
            ),
        ),
        DiscOption(
            SubtitleMargin.HIGH,
            tr_noop("Grande"),
            tr_noop(
                "11,1 % de la hauteur de l'image (120 pixels sur 1080 lignes) : bien à l'abri du "
                "bord de l'image. Pas encore essayé sur une platine"
            ),
        ),
    ),
)

#: Every sound that BDStyler encodes brought to the same level (since 1.3.0): a box of the Compile
#: dialog. Its text says what it does to the sounds that are copied or kept, that the level is
#: measured by the software and that no player has been tried, the three things that the user
#: cannot see from the box.
NORMALIZE_LOUDNESS = DiscToggle(
    "normalize_loudness",
    tr_noop("Normalisation du volume"),
    tr_noop("Normaliser le volume (EBU R128, {target:g} LUFS)"),
    tr_noop(
        "Amène au même niveau, {target:g} LUFS (EBU R128), chaque son que BDStyler encode (l'AC-3 "
        "des films, la musique des menus), avec des crêtes sous {peak:g} dBTP : le son est d'abord "
        "mesuré en entier, puis écrit avec un gain constant, sans toucher à sa dynamique. Une "
        "piste AC-3 qui serait copiée est ré-encodée, avec une petite perte ; un son dont vous "
        "gardez l'original (DTS, TrueHD, LPCM, AC-3 gardé) n'est jamais touché, et le disque "
        "n'est alors pas uniforme pour lui. La compilation est plus longue. Niveau vérifié par "
        "une mesure logicielle (ebur128, environ 1 LU), jamais essayé sur une platine : ce qu'on "
        "entend dépend du mixage stéréo, du contrôle de dynamique et du volume de la platine."
    ),
)

#: A black box behind the text of the subtitles that are drawn from a text (since 1.5.0): a box of
#: the Compile dialog, in the group of the subtitles. EXPERIMENTAL, and its text says why: the
#: object of each subtitle is bigger and its black is a partial opacity of the palette of the
#: stream, two things that no player has been tried with (the other looks only change pixels inside
#: an object that every disc already has). The two numbers are those of the renderers.
SUBTITLE_BOX = DiscToggle(
    "subtitle_box",
    tr_noop("Fond des sous-titres"),
    tr_noop("Fond derrière le texte (expérimental)"),
    tr_noop(
        "EXPÉRIMENTAL, jamais essayé sur une platine : dessine derrière chaque ligne des "
        "sous-titres tirés d'un texte un fond noir opaque à 60 %, plus large que la ligne de 30 % "
        "de la hauteur des lettres. L'image de chaque sous-titre devient plus grande et utilise "
        "une opacité partielle de la palette du flux : aucune platine n'a été essayée là-dessus. "
        "Le texte monte de cette largeur, le fond restant à la marge choisie. Les pistes PGS "
        "copiées d'une vidéo ne sont pas touchées."
    ),
)

#: The one field of the disc that is a free text, the family of the font of the subtitles drawn
#: from a text (since 1.5.0): it has no list of options in the core (the font families are those of
#: the machine, which only the interface can ask for), only the title of its undo step.
SUBTITLE_FONT_FIELD = "subtitle_font"
SUBTITLE_FONT_TITLE = tr_noop("Police des sous-titres")
#: The titles of the fields of the disc that are a text: field -> title, to translate when shown.
_TEXT_HEADINGS = {SUBTITLE_FONT_FIELD: SUBTITLE_FONT_TITLE}

#: Every setting of the disc. The video format comes before the frame rate: it decides which rates
#: the disc can have, and choosing it moves the rate (and the menus) in the same step.
DISC_SETTINGS = (
    DISC_TYPE,
    VIDEO_QUALITY,
    SUBTITLE_SIZE,
    SUBTITLE_COLOR,
    SUBTITLE_OUTLINE,
    SUBTITLE_MARGIN,
    VIDEO_FORMAT,
    FRAME_RATE,
    AC3_BIT_RATE,
)


#: Every field of the disc that is on or off.
DISC_TOGGLES = (NORMALIZE_LOUDNESS, SUBTITLE_BOX)


def setting(field: str) -> DiscSetting:
    """The setting of the field ``field`` of the disc settings; ``KeyError`` if it has none."""
    for each in DISC_SETTINGS:
        if each.field == field:
            return each
    raise KeyError(field)


def toggle(field: str) -> DiscToggle:
    """The toggle of the field ``field`` of the disc settings; ``KeyError`` if it has none."""
    for each in DISC_TOGGLES:
        if each.field == field:
            return each
    raise KeyError(field)


def field_heading(field: str) -> str:
    """The title of a field of the disc that the user chooses, a setting, a toggle or the font of
    the subtitles (a text), in the language of the interface: the text of the undo step of its
    change. ``KeyError`` if the field is none of them (the volume label is not chosen here).
    """
    try:
        return setting(field).heading
    except KeyError:
        pass
    try:
        return toggle(field).heading
    except KeyError:
        return tr(_TEXT_HEADINGS[field])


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
