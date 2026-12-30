"""The picture of a movie on its way to the encoder: what is done to it before it is fitted, and
after.

The video of a clip goes through one ffmpeg chain, ``[0:N]<before the fit>,<fit filter>,<after the
fit>[v]``: the fit filter (``bdmvkit.encode.fit_filter``: scale, pad, square pixels, rate of the
disc) is bdmvkit's, and what must happen around it is decided per movie, here. The fields of an
interlaced source have to be separated before anything scales the picture or drops pictures, or
the scaling would blend the fields and the change of rate would drop half of one: so the
deinterlacer goes before both. The times of a source whose picture comes late in its clip are
moved first, so that its first picture falls on a whole picture (:func:`_start_on_picture`). A
progressive source at exactly twice the rate of the disc has every
second picture chosen here, before the rate filter of the fit does the rest
(:mod:`bdstyler.bdmv.rate_conversion` says why); or, if the title asks for its fields to be
built (EXPERIMENTAL, :mod:`bdstyler.bdmv.field_coding`), is fitted at twice the rate of the disc
and has its pictures woven into fields after the fit (:func:`fit_rate`, :func:`post_filters`).
:func:`pre_filters`, :func:`fit_rate` and :func:`post_filters` are the one place that lists what
happens around the fit, in order, and :func:`picture_graph` puts them together: the writer calls
it and knows no filter by name.

The coding of that picture is bdmvkit's too (``encode.video_args``: x264 settings of a Blu-ray).
:func:`coding_args` changes the one thing that a title with fields (``TitlePlan.field_coding``,
EXPERIMENTAL) needs different: the fields are coded as such instead of being declared interlaced
over whole pictures.

This module imports no library of the disc (``bdmvkit``) nor Qt, as the plan it reads.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from bdstyler.bdmv.field_coding import BUILT_ORDER
from bdstyler.bdmv.plan import TitlePlan
from bdstyler.encoders.ffmpeg import DEINTERLACE_FILTER
from bdstyler.i18n import tr
from bdstyler.tasks import BackendError

__all__ = ["coding_args", "fit_rate", "picture_graph", "post_filters", "pre_filters", "video_graph"]

#: What ``bdmvkit.encode.video_args`` (0.8.0) adds to the x264 settings of a disc at 25 and 29.97
#: a second: whole pictures flagged as interlaced. What a title with its fields kept has instead.
_DECLARED_INTERLACED = "fake-interlaced=1:pic-struct=1"


def pre_filters(title: TitlePlan, fps: tuple[int, int], late: bool = False) -> tuple[str, ...]:
    """What the decoded picture of ``title`` goes through before it is fitted to the frame of a
    disc at ``fps``, in this order: the move of its times onto whole pictures, for a video whose
    picture comes ``late`` in its clip (:func:`_start_on_picture`); the deinterlacer, for a title
    the plan deinterlaces; the choice of one picture in ``title.frame_pick``, for a title that has
    more than it needs.

    ``fps`` (numerator, denominator) is the rate of the disc.
    """
    filters = list(_start_on_picture(fit_rate(title, fps))) if late else []
    if title.deinterlace:
        filters.append(DEINTERLACE_FILTER)
    if title.frame_pick > 1:
        # the pictures kept keep their times: they fall on those of the disc, which the rate
        # filter alone does not manage for a source that is exactly twice as fast (an MKV)
        filters.append(f"select='not(mod(n\\,{title.frame_pick}))'")
    return tuple(filters)


def _start_on_picture(fit: tuple[int, int]) -> tuple[str, str]:
    """The filters that move the times of a video whose picture comes late, all by as much, so
    that its first picture falls on a whole picture of the fit at ``fit``: the delay rounded to
    one, a half up, as ``PictureDelay.pictures`` counts it (the chapters follow).

    The delay of a capture is often about half a picture, and a Matroska file gives its times in
    whole milliseconds: left as it is, the change of rate would round each picture its own way,
    and drop and double pictures at random all along.
    """
    rate, per = fit[0], fit[1] * 1_000_000
    start = f"floor(floor(STARTPTS*{rate}/{per}+0.5)*{per}/{rate}+0.5)"
    return "settb=AVTB", f"setpts='PTS-STARTPTS+{start}'"  # AVTB: in microseconds


def fit_rate(title: TitlePlan, fps: tuple[int, int]) -> tuple[int, int]:
    """The rate at which the picture of ``title`` is fitted to the frame of a disc at ``fps``:
    that of the disc, or twice that for a title whose fields are built from its pictures (the
    fit then keeps every picture that the fields are made of, see :func:`post_filters`).
    """
    return (fps[0] * 2, fps[1]) if title.fields_built else fps


def post_filters(title: TitlePlan) -> tuple[str, ...]:
    """What the fitted picture of ``title`` goes through before it is encoded: for a title whose
    fields are built, the colors in 4:2:0 (so that the conversion is made on whole pictures, and
    never on one made of two fields: measured with ffmpeg 6.1.1, the clip is the same without it,
    the final conversion of the encoder following the flags of the picture, so this does not
    depend on that) and the weaving of two pictures into one made of their fields, the top one
    of the first picture leading (:data:`~bdstyler.bdmv.field_coding.BUILT_ORDER`); the rate is
    halved. Nothing for the others.
    """
    if not title.fields_built:
        return ()
    return ("format=yuv420p", f"interlace=scan={BUILT_ORDER.value}")


def video_graph(stream: int, before: Sequence[str], fit: str, after: Sequence[str] = ()) -> str:
    """The filter graph that turns the video stream ``stream`` (its absolute index in the
    source) into the picture ``[v]`` to encode: the ``before`` filters, then the ``fit`` one, then
    the ``after`` ones.
    """
    return f"[0:{stream}]{','.join([*before, fit, *after])}[v]"


def square_pixels(frame: tuple[int, int]) -> str:
    """The filter that gives a picture whose pixels are not square the shape it is shown with.

    A 16:9 DVD is 720 × 576 pixels 64:45 wide, HDV 1440 × 1080 pixels 4:3 wide: the picture is
    scaled, in one step, to the size its *display* aspect takes in a frame of ``frame`` pixels
    (1920 × 1080, or 1280 × 720 for a 720 disc), with square pixels, so that the fit filter finds it
    fitted and only pads it. Without it the fit keeps the shape of the pixel grid and declares its
    pixels square. A picture with square pixels, or pixels of an unknown shape (``sar`` is then 1),
    keeps its size: the filter does nothing.
    """
    width, height = frame
    return (
        f"scale=w='if(eq(sar,1),iw,min({width},max(2,2*round({height}*dar/2))))'"
        f":h='if(eq(sar,1),ih,min({height},max(2,2*round({width}/dar/2))))',setsar=1"
    )


def picture_graph(
    stream: int,
    title: TitlePlan,
    fps: tuple[int, int],
    fit_filter: Callable[[tuple[int, int]], str],
    late: bool = False,
) -> str:
    """The whole filter graph of the video of ``title`` (stream ``stream`` of its source) for a
    disc at ``fps``: what comes before the fit (``late``: see :func:`pre_filters`), the fit
    filter of the library (``fit_filter``, asked for the rate that :func:`fit_rate` says), what
    comes after.
    """
    before = pre_filters(title, fps, late)
    return video_graph(stream, before, fit_filter(fit_rate(title, fps)), post_filters(title))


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
