"""What the plan says of the subtitles that come from a file.

A subtitle file of SubStation Alpha (``.ass`` or ``.ssa``) is read like the ASS stream of a video
is: what the disc keeps of it is the text, the italic, bold and underline and the alignment
(:mod:`bdstyler.subtitle_ass`); its colors, fonts, sizes and positions are not drawn. The plan
says so once for each such track, with the code that an ASS stream of a video already has
(:func:`styles_simplified_note`). The sentence for a stream stays in the plan, where the stream
is described.

A track that the project marks as forced is written with the flag of a forced subtitle on every
picture; that is new and never tried on a player, so the plan says so once for a movie
(:func:`forced_note`); a copied PGS track keeps the flags it has, and the plan says that the
choice changes nothing for it (:func:`forced_ignored_note`).

An ASS or SSA track that keeps the styles of its file (``keep_styles``) is drawn in the colors and
at the places the file says, which is new and never tried on a player: the plan says so once for a
movie, what is kept and what is not (:func:`styles_experimental_note`), in place of the sentence
that an ASS track that keeps nothing has. A track that is not an ASS or SSA one and asks to keep
styles gets a sentence of its own (:func:`keep_styles_ignored_note`).

No Qt and no ``bdmvkit`` here, as the plan that reads this module.
"""

from __future__ import annotations

from collections.abc import Sequence

from bdstyler.i18n import tr, trn

__all__ = [
    "SUBTITLE_FORCED_EXPERIMENTAL",
    "SUBTITLE_FORCED_IGNORED",
    "SUBTITLE_KEEP_STYLES_IGNORED",
    "SUBTITLE_STYLES_EXPERIMENTAL",
    "SUBTITLE_STYLES_SIMPLIFIED",
    "forced_ignored_note",
    "forced_note",
    "keep_styles_ignored_note",
    "styles_experimental_note",
    "styles_simplified_note",
]

#: The code of the warning about the styles of an ASS or SSA track that are not drawn
#: (``Issue.code``): the same for a file and for a stream of a video.
SUBTITLE_STYLES_SIMPLIFIED = "title.subtitle_styles_simplified"
#: The code of the warning about the tracks of a movie that are written flagged as forced.
SUBTITLE_FORCED_EXPERIMENTAL = "title.subtitle_forced_experimental"
#: The code of the warning about a copied PGS track that was asked to be forced.
SUBTITLE_FORCED_IGNORED = "title.subtitle_forced_ignored"
#: The code of the warning about the ASS or SSA tracks of a movie that keep their colors and places.
SUBTITLE_STYLES_EXPERIMENTAL = "title.subtitle_styles_experimental"
#: The code of the warning about a track that asks to keep styles and is not an ASS or SSA one.
SUBTITLE_KEEP_STYLES_IGNORED = "title.subtitle_keep_styles_ignored"


def styles_simplified_note(name: str) -> tuple[str, str]:
    """The warning (code, text) about the ASS or SSA file ``name``, which is a track of a movie.
    The plan puts the title in front of it.
    """
    return SUBTITLE_STYLES_SIMPLIFIED, tr(
        "fichier de sous-titres « {name} » : couleurs, polices et positions ASS ne sont pas "
        "reprises (texte, italique, gras, haut ou bas de l'image seulement)."
    ).format(name=name)


def forced_note(numbers: Sequence[int]) -> tuple[str, str]:
    """The warning (code, text) about the tracks of a movie, ``numbers`` (from 1, in the order of
    the disc), that are written with the flag of a forced subtitle. The plan puts the title in
    front of it.
    """
    text = trn(
        "la piste de sous-titres {numbers} est marquée comme forcée : expérimental, jamais "
        "essayé sur une platine (un lecteur peut afficher une piste forcée alors que les "
        "sous-titres sont coupés, ou non : cela dépend de la piste qu'il garde sélectionnée, ce "
        "que BDStyler ne commande pas).",
        "les pistes de sous-titres {numbers} sont marquées comme forcées : expérimental, "
        "jamais essayé sur une platine (un lecteur peut afficher une piste forcée alors que les "
        "sous-titres sont coupés, ou non : cela dépend de la piste qu'il garde sélectionnée, ce "
        "que BDStyler ne commande pas).",
        len(numbers),
    )
    return SUBTITLE_FORCED_EXPERIMENTAL, text.format(
        numbers=", ".join(str(number) for number in numbers)
    )


def forced_ignored_note(number: int) -> tuple[str, str]:
    """The warning (code, text) about the track ``number`` (from 1) of a movie, a PGS track that
    is copied as it is and to which the project gives the forced flag: it keeps the flags of its
    own pictures, so nothing changes. The plan puts the title in front of it.
    """
    return SUBTITLE_FORCED_IGNORED, tr(
        "la piste de sous-titres {number} est une piste PGS reprise telle quelle : elle garde "
        "ses propres indicateurs, le choix « forcée » de cette piste ne change rien."
    ).format(number=number)


def styles_experimental_note(numbers: Sequence[int]) -> tuple[str, str]:
    """The warning (code, text) about the tracks of a movie, ``numbers`` (from 1, in the order of
    the disc), that keep the colors and the places of their ASS or SSA file or stream: what is kept
    and what is not. The plan puts the title in front of it.
    """
    text = trn(
        "la piste de sous-titres {numbers} garde les styles de son fichier ASS ou SSA : "
        "expérimental, jamais essayé sur une platine. Gardés : les couleurs du texte, "
        "l'alignement, les marges et les positions, ramenés à l'image du disque et jamais plus "
        "près d'un bord que les marges du disque. Pas gardés : la transparence, les couleurs du "
        "contour et de l'ombre (le contour reste noir : un texte noir ou très foncé s'y perd), "
        "les polices et les tailles, les déplacements, les fondus, le karaoké, les dessins, la "
        "rotation et l'échelle ; l'image du script est étirée sur toute l'image du disque ; la "
        "couleur choisie pour le disque ou pour la piste ne sert plus.",
        "les pistes de sous-titres {numbers} gardent les styles de leur fichier ASS ou SSA : "
        "expérimental, jamais essayé sur une platine. Gardés : les couleurs du texte, "
        "l'alignement, les marges et les positions, ramenés à l'image du disque et jamais plus "
        "près d'un bord que les marges du disque. Pas gardés : la transparence, les couleurs du "
        "contour et de l'ombre (le contour reste noir : un texte noir ou très foncé s'y perd), "
        "les polices et les tailles, les déplacements, les fondus, le karaoké, les dessins, la "
        "rotation et l'échelle ; l'image du script est étirée sur toute l'image du disque ; la "
        "couleur choisie pour le disque ou pour la piste ne sert plus.",
        len(numbers),
    )
    return SUBTITLE_STYLES_EXPERIMENTAL, text.format(
        numbers=", ".join(str(number) for number in numbers)
    )


def keep_styles_ignored_note(number: int) -> tuple[str, str]:
    """The warning (code, text) about the track ``number`` (from 1) of a movie that asks to keep
    the styles of its file and is not an ASS or SSA file or stream: it has none to keep. The plan
    puts the title in front of it.
    """
    return SUBTITLE_KEEP_STYLES_IGNORED, tr(
        "la piste de sous-titres {number} n'est pas un fichier ou un flux ASS ou SSA : le choix "
        "« garder les styles » de cette piste ne change rien."
    ).format(number=number)
