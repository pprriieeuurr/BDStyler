"""The choices of the video of a title, with their texts: one table, read by the title panel on
the desktop and by the editor of the Android application, so that both offer the same values, in
the same order, with the same words.

A :class:`VideoOption` holds a value of the field, its name and the sentence that says what it
does. The texts are French, marked with :func:`~bdstyler.i18n.tr_noop` here and translated where
they are shown: ``option.name`` and ``option.tooltip`` give them in the language of the
interface (the Android editor takes the names so, its own texts being all literal).

Today the one choice is the deinterlacing (:class:`~bdstyler.models.Deinterlace`). Its hints say
only what the encoding does, as :mod:`bdstyler.bdmv.plan` decides it (``deinterlace_for``, and
:mod:`bdstyler.bdmv.field_coding` for the EXPERIMENTAL choice that writes real fields, kept from
an interlaced source or built from a progressive one).

No Qt here: the Android application imports this module.
"""

from __future__ import annotations

from dataclasses import dataclass

from bdstyler.i18n import tr, tr_noop
from bdstyler.models import Deinterlace

__all__ = ["DEINTERLACE_OPTIONS", "VideoOption", "deinterlace_option"]


@dataclass(frozen=True, slots=True)
class VideoOption:
    """One value that a choice of the video offers."""

    value: Deinterlace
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


#: The deinterlacing of a title, in the order of the lists. The hints state the limits of the
#: filter: the order of the fields (read from the stream, else the top field first), the
#: telecined sources, which are not recognised, and the progressive pictures that are stored as
#: fields (PsF), which the analysis calls interlaced.
DEINTERLACE_OPTIONS: tuple[VideoOption, ...] = (
    VideoOption(
        Deinterlace.AUTO,
        tr_noop("Automatique (selon l'analyse)"),
        tr_noop(
            "Désentrelace les vidéos que l'analyse annonce entrelacées (caméscope, capture de "
            "télévision ou de DVD) et laisse les autres telles quelles. L'ordre des trames est lu "
            "dans le flux ; à défaut, la trame du haut passe pour la première. Une source "
            "télécinée (pull-down) n'est pas reconnue ; une vidéo progressive enregistrée dans un "
            "flux entrelacé (PsF) est désentrelacée pour rien : « Ne pas désentrelacer » la laisse "
            "intacte."
        ),
    ),
    VideoOption(
        Deinterlace.OFF,
        tr_noop("Ne pas désentrelacer"),
        tr_noop(
            "La vidéo est encodée telle qu'elle est : une source entrelacée garde son effet de "
            "peigne sur les mouvements."
        ),
    ),
    VideoOption(
        Deinterlace.ON,
        tr_noop("Toujours désentrelacer"),
        tr_noop(
            "Désentrelace aussi une vidéo annoncée progressive, pour un fichier mal étiqueté qui "
            "montre un effet de peigne. Sur une vraie vidéo progressive, l'image perd un peu de "
            "netteté verticale."
        ),
    ),
    VideoOption(
        Deinterlace.FIELDS,
        tr_noop("1080i natif (expérimental)"),
        tr_noop(
            "EXPÉRIMENTAL. Les trames gardées d'une source entrelacée ont été essayées en partie "
            "sur une seule platine, à 25 i/s ; les trames faites d'images, pas encore. Écrit un "
            "vrai 1080i, fait de trames : celles d'une source entrelacée, gardées au lieu d'être "
            "désentrelacées, ou, pour une source progressive deux fois plus rapide que le disque "
            "(50 i/s sur 25, 59.94 ou 60 sur 29.97), des trames faites de ses images, qui gardent "
            "tout le mouvement. Il faut un "
            "disque 1080 à 25 ou 29.97 i/s (réglages « Format vidéo » et « Cadence » de la "
            "fenêtre de compilation) : un disque 720p n'a pas de 1080i. Une source entrelacée "
            "doit être en 1920×1080, de même cadence que le disque, en 4:2:0, avec l'ordre des "
            "trames lu dans le flux. Sinon, le titre est traité comme en mode automatique et le "
            "plan dit pourquoi."
        ),
    ),
)


def deinterlace_option(value: Deinterlace) -> VideoOption:
    """The option of ``value``; ``KeyError`` if the table does not offer it."""
    for option in DEINTERLACE_OPTIONS:
        if option.value is value:
            return option
    raise KeyError(value)
