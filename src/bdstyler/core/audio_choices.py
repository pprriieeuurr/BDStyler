"""The choice that a title makes for the sound of each of its audio tracks, with its texts: one
table, read by the title panel on the desktop and by the editor of the Android application, so that
both offer the same values, in the same order, with the same words.

An :class:`AudioModeOption` holds a value of :class:`~bdstyler.models.AudioMode`, its name and the
sentence that says what it does. The texts are French, marked with
:func:`~bdstyler.i18n.tr_noop` here and translated where they are shown: ``option.name`` and
``option.tooltip`` give them in the language of the interface (the Android editor takes the names
so, its own texts being all literal).

What ``KEEP`` does for each kind of sound is decided by the plan
(:func:`bdstyler.bdmv.plan.audio_decision`, the rules in :mod:`bdstyler.bdmv.audio_chain`); the
hints only say it, and that it is EXPERIMENTAL: no player has played a disc made with it.

No Qt here: the Android application imports this module.
"""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.i18n import tr, tr_noop
from bdstyler.models import AudioMode

__all__ = ["AUDIO_MODE_OPTIONS", "AudioModeOption", "audio_mode_option"]


@dataclass(frozen=True, slots=True)
class AudioModeOption:
    """One value that the choice of the sound of a track offers."""

    value: AudioMode
    #: Its name in the lists (translated when displayed).
    label: str
    #: What it does, for the tooltip of its entry (translated when displayed).
    hint: str

    @property
    def name(self) -> str:
        """Its name, in the language of the interface."""
        return tr(self.label)

    @property
    def tooltip(self) -> str:
        """What it does, in the language of the interface."""
        return tr(self.hint)


#: The choices of the sound of a track, in the order of the lists. The hint of the second one
#: says what is kept and what is not, what it costs the picture, and that a copied sound is not
#: completed with silence.
AUDIO_MODE_OPTIONS: tuple[AudioModeOption, ...] = (
    AudioModeOption(
        AudioMode.AUTO,
        tr_noop("Convertie en AC-3 si besoin"),
        tr_noop(
            "Un son AC-3 conforme est copié tel quel ; tout autre son (DTS, TrueHD, FLAC, AAC…) "
            "est converti en AC-3, 5.1 à partir de 6 canaux, stéréo sinon. C'est ce que BDStyler "
            "a toujours fait. Le débit de la conversion se règle dans la fenêtre de compilation "
            "(« Débit AC-3 »). Si le volume y est normalisé, un son AC-3 qui serait copié est "
            "ré-encodé (avec une petite perte) : une copie ne peut pas être réglée."
        ),
    ),
    AudioModeOption(
        AudioMode.KEEP,
        tr_noop("Son d'origine (expérimental)"),
        tr_noop(
            "EXPÉRIMENTAL, pas encore essayé sur une platine. Garde le son tel que le fichier "
            "l'a quand le format Blu-ray le permet : un DTS ou un DTS-HD est copié, un TrueHD "
            "aussi (Atmos compris), avec un cœur AC-3 que BDStyler lui ajoute, un autre son sans "
            "perte (FLAC, ALAC, PCM) est écrit en LPCM, un AC-3 reste copié. Sur un DVD (AVCHD), "
            "un DTS est converti en AC-3, un TrueHD est écrit en LPCM quand le LPCM le porte (un "
            "7.1 en 24 bits devient de l'AC-3), et le LPCM à 48 kHz. Ces "
            "pistes prennent beaucoup de place et en laissent moins au film ; la place d'un "
            "DTS-HD MA ou d'un TrueHD est estimée par le haut. Une copie n'est pas complétée par "
            "du silence : si ce son "
            "est plus court que le film, il s'arrête avant la fin. Un son que le format ne "
            "porte pas (mono, 44,1 kHz, E-AC-3, AAC…) est converti en AC-3, et la piste dit "
            "pourquoi. La normalisation du volume (fenêtre de compilation) ne touche pas un son "
            "gardé ; un son converti est normalisé comme les autres."
        ),
    ),
)


def audio_mode_option(value: AudioMode) -> AudioModeOption:
    """The option of ``value``; ``KeyError`` if the table does not offer it."""
    for option in AUDIO_MODE_OPTIONS:
        if option.value is value:
            return option
    raise KeyError(value)
