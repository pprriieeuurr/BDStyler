"""The picture of a movie on its way to the encoder: what is done to it before it is fitted.

The video of a clip goes through one ffmpeg chain, ``[0:N]<before the fit>,<fit filter>[v]``:
the fit filter (``bdmvkit.encode.fit_filter``: scale, pad, square pixels, rate of the disc) is
bdmvkit's, and what must happen *before* it is decided per movie, here. The fields of an
interlaced source have to be separated before anything scales the picture or drops pictures,
or the scaling would blend the fields and the change of rate would drop half of one: so the
deinterlacer goes first. :func:`pre_filters` is the one place that lists what comes before the
fit, in order, and :func:`video_graph` joins it to the fit filter: the writer calls them and
knows no filter by name.

The coding of that picture is bdmvkit's too (``encode.video_args``: x264 settings of a Blu-ray).
:func:`coding_args` changes the one thing that a title with the fields of its source kept
(``TitlePlan.field_coding``, EXPERIMENTAL) needs different: the fields are coded as such instead
of being declared interlaced over whole pictures.

This module imports no library of the disc (``bdmvkit``) nor Qt, as the plan it reads.
"""

from __future__ import annotations

from collections.abc import Sequence

from bdstyler.bdmv.plan import TitlePlan
from bdstyler.encoders.ffmpeg import DEINTERLACE_FILTER
from bdstyler.i18n import tr
from bdstyler.tasks import BackendError

__all__ = ["coding_args", "pre_filters", "video_graph"]

#: What ``bdmvkit.encode.video_args`` (0.8.0) adds to the x264 settings of a disc at 25 and 29.97
#: a second: whole pictures flagged as interlaced. What a title with its fields kept has instead.
_DECLARED_INTERLACED = "fake-interlaced=1:pic-struct=1"


def pre_filters(title: TitlePlan, fps: tuple[int, int]) -> tuple[str, ...]:
    """What the decoded picture of ``title`` goes through before it is fitted to the frame of a
    disc at ``fps``, in this order: the deinterlacer, for a title the plan deinterlaces.

    ``fps`` (numerator, denominator) is the rate of the disc; no filter depends on it yet.
    """
    return (DEINTERLACE_FILTER,) if title.deinterlace else ()


def video_graph(stream: int, before: Sequence[str], fit: str) -> str:
    """The filter graph that turns the video stream ``stream`` (its absolute index in the
    source) into the picture ``[v]`` to encode: the ``before`` filters, then the ``fit`` one.
    """
    return f"[0:{stream}]{','.join([*before, fit])}[v]"


def coding_args(video: list[str], title: TitlePlan) -> list[str]:
    """The options of ``bdmvkit.encode.video_args`` for ``title``: as they are, unless its fields
    are kept (``title.field_coding``): then the x264 settings code the fields, the one of the
    source that comes first leading (``tff=1`` or ``bff=1``), and nothing else changes.

    Raises :class:`~bdstyler.tasks.BackendError` when ``video`` does not declare the pictures
    interlaced as ``bdmvkit`` does at 25 and 29.97 a second: its settings are not the ones this
    was written for (or the disc is at 23.976, which has no fields).
    """
    if title.field_coding is None:
        return video
    params = video.index("-x264-params") + 1 if "-x264-params" in video else len(video)
    if params >= len(video) or _DECLARED_INTERLACED not in video[params]:
        raise BackendError(
            tr(
                "« {title} » : les réglages x264 de la bibliothèque ne déclarent pas d'images "
                "entrelacées à cette cadence, le 1080i natif ne peut pas y être écrit."
            ).format(title=title.name)
        )
    # the names of the orders are those of the x264 options: ``tff=1`` or ``bff=1``
    fields = f"{title.field_coding.value}=1:pic-struct=1"
    return [
        *video[:params],
        video[params].replace(_DECLARED_INTERLACED, fields),
        *video[params + 1 :],
    ]
