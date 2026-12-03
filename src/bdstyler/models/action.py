"""Actions de navigation : ce qui se passe quand on valide un bouton.

Une :class:`Action` est la forme « projet » (références par identifiant) d'une
commande de navigation HDMV. À la compilation, chaque action est traduite en
une ou plusieurs commandes de 12 octets stockées dans le bouton du flux IGS
(``JUMP_TITLE``, ``PLAY_PL_PM``, ``SET_STREAM``…). Un bouton porte une *liste*
d'actions, exécutées dans l'ordre, comme les ``navigation_command`` d'un bouton
IGS : par exemple « choisir l'audio 2 » puis « retourner au menu principal ».
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from bdstyler.i18n import tr


class ActionKind(StrEnum):
    NONE = "none"  # le bouton ne fait rien
    JUMP_TITLE = "jump_title"  # lire un titre depuis le début
    JUMP_MENU = "jump_menu"  # afficher un menu (None = menu principal)
    PLAY_CHAPTER = "play_chapter"  # lire un titre à partir d'un chapitre
    SET_AUDIO = "set_audio"  # choisir la piste audio (numéro 1-based)
    SET_SUBTITLE = "set_subtitle"  # choisir les sous-titres (None = désactivés)


@dataclass(kw_only=True)
class Action:
    """Une action de navigation.

    Selon ``kind``, seuls certains champs sont significatifs :

    ================  ==================================================
    ``JUMP_TITLE``    ``title_id``
    ``JUMP_MENU``     ``menu_id`` (``None`` → menu principal du projet)
    ``PLAY_CHAPTER``  ``title_id`` + ``chapter_number`` (1 = premier)
    ``SET_AUDIO``     ``stream_number`` (1 = première piste audio)
    ``SET_SUBTITLE``  ``stream_number`` (``None`` → sous-titres coupés)
    ================  ==================================================
    """

    kind: ActionKind = ActionKind.NONE
    title_id: str | None = None
    menu_id: str | None = None
    chapter_number: int = 1
    stream_number: int | None = None

    def __post_init__(self) -> None:
        if self.chapter_number < 1:
            raise ValueError(tr("Action : le numéro de chapitre commence à 1"))
        if self.stream_number is not None and self.stream_number < 1:
            raise ValueError(tr("Action : le numéro de piste commence à 1"))
