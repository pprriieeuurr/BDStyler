"""What the plan says of the look of the subtitles that BDStyler draws from a text.

The background box behind the text (``DiscSettings.subtitle_box``) is EXPERIMENTAL: its object
is bigger than the one of a subtitle without it, and its black is one of the partial opacities
of the palette of the stream, two things that no player has been tried with. The plan therefore
carries a sentence that the report of the compilation, the checks of the Compile dialog and the
tests read from here: :func:`box_note`, the warning that comes with a disc that has a box and
at least one track to draw it on.

The other settings of the look (the size, the color, the outline, the margin, the font) change
pixels inside objects that every disc already has; they have no warning, and the documents say
that they were not tried on a player either.

A subtitle track may have a color and a size of its own (``SubtitleTrack.color`` and ``size``).
They are for the tracks that are drawn from a text: a PGS track of the video is copied, and a
picture track of a DVD or a DVB recording is converted (:mod:`bdstyler.bdmv.subtitle_bitmap`);
both keep the pictures they have, and none of the look of the disc applies to them (the box
behind the text included). The plan then drops what the track asked for and says so
(:func:`look_ignored_note`).

No Qt and no ``bdmvkit`` here, as the plan that reads this module.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from bdstyler.i18n import tr

if TYPE_CHECKING:
    from bdstyler.bdmv.plan import TitlePlan

__all__ = ["SUBTITLE_BOX_EXPERIMENTAL", "SUBTITLE_LOOK_IGNORED", "box_note", "look_ignored_note"]

#: The code of the warning about the box behind the subtitles (``Issue.code``).
SUBTITLE_BOX_EXPERIMENTAL = "disc.subtitle_box_experimental"
#: The code of the warning about the look asked for a track that has its own pictures, copied
#: or converted (``Issue.code``).
SUBTITLE_LOOK_IGNORED = "title.subtitle_look_ignored"


def box_note(box: bool, titles: Iterable[TitlePlan]) -> tuple[str, str] | None:
    """The warning (code, text) about the box behind the subtitles of a disc; ``None`` when the
    disc has no box, or when nothing is drawn from a text (the tracks that are copied or
    converted keep the pictures they have, and a box that is drawn on nothing is not worth a
    sentence).
    """
    if not box or not any(track.rendered for title in titles for track in title.subtitles):
        return None
    return SUBTITLE_BOX_EXPERIMENTAL, tr(
        "Fond derrière les sous-titres : expérimental, jamais essayé sur une platine (l'image de "
        "chaque sous-titre est plus grande et son fond noir utilise une opacité partielle de la "
        "palette du flux)."
    )


def look_ignored_note(number: int, *, converted: bool = False) -> tuple[str, str]:
    """The warning (code, text) about a track of the disc, ``number`` (from 1), that has its own
    pictures and to which the project gives a color or a size of its own: they are not drawn
    again, so nothing of it changes. The track is copied as it is from the video, or, with
    ``converted``, converted from the pictures of a DVD or a DVB recording. The plan puts the
    title in front of it.
    """
    if converted:
        return SUBTITLE_LOOK_IGNORED, tr(
            "la piste de sous-titres {number} est une piste image (DVD ou DVB) convertie en PGS "
            "avec ses propres couleurs : la couleur et la taille choisies pour cette piste ne "
            "servent à rien."
        ).format(number=number)
    return SUBTITLE_LOOK_IGNORED, tr(
        "la piste de sous-titres {number} est une piste PGS reprise telle quelle : elle garde son "
        "aspect, la couleur et la taille choisies pour cette piste ne servent à rien."
    ).format(number=number)
