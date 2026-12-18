"""What the plan says of the picture subtitles of a DVD or a TV recording (since 1.5.0).

The picture tracks of a source (``dvd_subtitle``, the VobSub of a DVD, and ``dvb_subtitle``) are
**converted** to Blu-ray PGS when the disc is compiled: ffmpeg decodes them and puts them where
the video picture lands (:mod:`bdstyler.encoders.sub2video`), their pictures are quantized to a
palette of their own and written as a ``.sup`` stream (:mod:`bdstyler.bdmv.pgs_bitmap`). The plan
only knows that the track is of a kind that is converted (``SubtitleSource.BITMAP``): what the
conversion needs of the source (the canvas, the size and shape of the picture, the start of the
streams) is read when it runs, so the plan has no field for it.

That conversion is EXPERIMENTAL. Its pictures are bigger than the ones of a subtitle drawn from a
text (they are scaled up from 480 or 576 lines), with several colors each, and it was tried on
streams made by ffmpeg's own encoders, not on real DVDs or recordings; no player has played what
it writes. The plan therefore carries a sentence that the report of the compilation, the checks
of the Compile dialog and the tests read from here: :func:`converted_note`, once for each movie
that has such a track.

No Qt and no ``bdmvkit`` here, as the plan that reads this module.
"""

from __future__ import annotations

from collections.abc import Sequence

from bdstyler.i18n import trn

__all__ = ["SUBTITLE_CONVERTED", "converted_note"]

#: The code of the warning about the picture tracks that are converted (``Issue.code``).
SUBTITLE_CONVERTED = "title.subtitle_converted_experimental"


def converted_note(numbers: Sequence[int]) -> tuple[str, str]:
    """The warning (code, text) about the tracks of a movie, ``numbers`` (from 1, in the order of
    the disc), that are converted from pictures of a DVD or a DVB recording. The plan puts the
    title in front of it.
    """
    text = trn(
        "la piste de sous-titres image {numbers} (DVD ou DVB) est convertie en PGS à la "
        "compilation : expérimental, jamais essayé sur une platine (images agrandies, plusieurs "
        "couleurs par image).",
        "les pistes de sous-titres image {numbers} (DVD ou DVB) sont converties en PGS à la "
        "compilation : expérimental, jamais essayé sur une platine (images agrandies, plusieurs "
        "couleurs par image).",
        len(numbers),
    )
    return SUBTITLE_CONVERTED, text.format(numbers=", ".join(str(number) for number in numbers))
