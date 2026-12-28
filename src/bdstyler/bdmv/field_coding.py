"""Native 1080i, EXPERIMENTAL: the fields of an interlaced source kept, or fields made of the
pictures of a progressive source that is twice as fast as the disc. Not deinterlacing, not
dropping pictures.

A Blu-ray carries 1080 pictures at 25 and 29.97 a second only as interlaced (1080i): that is how
``bdmvkit`` declares the disc, and its x264 settings code the progressive pictures that these
rates are given as *interlaced* (``fake-interlaced``). The choice
:attr:`~bdstyler.models.Deinterlace.FIELDS` writes the clip with real fields instead
(``bdmv.video_chain.coding_args``): real 1080i, as a camera of that standard records it, shown by
the player without the loss of vertical detail that deinterlacing costs. No player has been tried
on it. There are two routes to the fields, told apart by the analysis of the video:

* **kept**: the video is interlaced, at the rate of the disc. The picture goes through the fit
  filter of ``bdmvkit`` (scale, pad, rate of the disc) without anything that knows about fields,
  so they are safe only where that filter changes nothing of the picture: a source of exactly
  the frame of the disc, with its colors in 4:2:0 (a 4:2:2 source is brought to 4:2:0 without
  regard to the fields, which blends the colors of the two). The order of the fields is the one
  of the source.
* **built**: the video is progressive and runs at twice the rate of the disc (50 on 25, 59.94 or
  60 on 29.97). Its pictures are fitted to the frame at that double rate, as whole pictures (no
  size and no colors to ask for: scaling and padding happen before the fields exist), then two
  of them become the two fields of one picture of the disc (``video_chain.post_filters``). Each
  picture of the source is a position of the motion: the disc shows all of them, where the usual
  conversion drops every second one. The top field comes first (:data:`BUILT_ORDER`), the order
  of broadcast 1080i.

Everything else is handled as ``Deinterlace.AUTO`` does (deinterlaced if the analysis says the
video is interlaced, left as it is otherwise), and the plan says why
(:func:`field_coding_problems`).

A disc of the 720 video format (EXPERIMENTAL) is always progressive: it has no fields to keep or
to build, and every function here that judges a title or a disc takes ``video_format`` to say so.

No Qt and no ``bdmvkit`` here, as the plan that reads this module.
"""

from __future__ import annotations

from bdstyler.bdmv.rate_conversion import Kind, Timing, conversion, timing_of
from bdstyler.i18n import tr
from bdstyler.models import (
    FPS_25,
    FPS_29_97,
    Deinterlace,
    FieldOrder,
    FrameRate,
    ScanType,
    Title,
    VideoFormat,
    VideoStreamInfo,
)

__all__ = [
    "BUILT_ORDER",
    "DISC_INTERLACED",
    "FIELD_RATES",
    "disc_note",
    "field_coding_for",
    "field_coding_problems",
    "fields_built",
    "first_field_name",
]

#: The rates of the disc at which the format has 1080 pictures made of fields (it has them
#: progressive at 23.976 only).
FIELD_RATES: tuple[FrameRate, ...] = (FPS_25, FPS_29_97)
#: The order of the fields that are built from the pictures of a progressive video: the top field
#: first, the order of broadcast 1080i (a source has no order to follow).
BUILT_ORDER = FieldOrder.TFF
#: The only size whose fit is not a scaling and not a padding.
_FRAME = (1920, 1080)
#: Pixel formats (and their deeper variants: ``yuv420p10le``) with a color for each 2x2 pixels.
_CHROMA_420 = ("yuv420p", "yuvj420p")


#: The code of the warning about a disc at 25 or 29.97 (``Issue.code``).
DISC_INTERLACED = "disc.frame_rate_interlaced"


def disc_note(
    disc_rate: FrameRate, video_format: VideoFormat = VideoFormat.HD_1080
) -> tuple[str, str] | None:
    """The warning (code, text) about a disc at ``disc_rate`` that is declared as 1080i (every
    title of it, with fields or not: see the module), EXPERIMENTAL; ``None``: the disc is at
    23.976, which is progressive, the rate that discs have been played at, or it is a 720 disc,
    which is progressive at every rate it has.
    """
    if video_format is VideoFormat.HD_720 or disc_rate not in FIELD_RATES:
        return None
    return DISC_INTERLACED, tr(
        "Disque à {rate} i/s : le format le déclare en 1080i (les images entières que BDStyler "
        "encode sont signalées comme entrelacées) ; expérimental, essayé en partie sur une seule "
        "platine."
    ).format(rate=disc_rate.label)


def first_field_name(order: FieldOrder) -> str:
    """The field that comes first, in words (the plan and the report of the analysis say it)."""
    return tr("la trame du haut") if order is FieldOrder.TFF else tr("la trame du bas")


def field_coding_problems(
    title: Title, disc_rate: FrameRate | None, video_format: VideoFormat = VideoFormat.HD_1080
) -> list[str]:
    """Why the fields of ``title`` cannot be kept or built on a disc at ``disc_rate`` (``None``:
    left out, what only the disc decides is not judged, except for a progressive video, whose
    fields depend on the disc entirely): one short French reason for each condition that fails
    (see the module; the route is the one of the analysis). Empty: they can, as far as the
    analysis sees. The choice of the title is not read: this only judges the video.

    On a 720 disc nothing can: the one reason is the format itself, whatever the video.
    """
    if video_format is VideoFormat.HD_720:
        return [tr("disque 720p : le 1080i natif n'existe qu'à 25 ou 29.97 i/s sur un disque 1080")]
    reasons: list[str] = []
    if disc_rate is not None and disc_rate not in FIELD_RATES:
        reasons.append(
            tr("disque à {rate} i/s, il faut 25 ou 29.97 i/s").format(rate=disc_rate.label)
        )
    video = title.media.video if title.media is not None else None
    if video is None:
        return [*reasons, tr("titre non analysé")]
    if video.scan_type is ScanType.INTERLACED:
        return [*reasons, *_kept_problems(video, disc_rate)]
    return [*reasons, *_built_problems(video, disc_rate)]


def _kept_problems(video: VideoStreamInfo, disc_rate: FrameRate | None) -> list[str]:
    """What stands in the way of keeping the fields of an interlaced ``video``."""
    reasons: list[str] = []
    if video.field_order is None:
        reasons.append(tr("ordre des trames inconnu (analysez de nouveau le fichier)"))
    if (video.width, video.height) != _FRAME:
        reasons.append(
            tr("image de {width}×{height}, il faut 1920×1080").format(
                width=video.width, height=video.height
            )
        )
    if disc_rate is not None and video.frame_rate != disc_rate:
        if video.frame_rate is None:
            reasons.append(_unknown_rate(disc_rate))
        else:
            reasons.append(
                tr("source à {source} i/s, le disque est à {disc} i/s").format(
                    source=video.frame_rate.label, disc=disc_rate.label
                )
            )
    if video.pixel_format is None:
        reasons.append(tr("format des couleurs inconnu"))
    elif not video.pixel_format.startswith(_CHROMA_420):
        reasons.append(
            tr("couleurs en {format}, il faut du 4:2:0").format(format=video.pixel_format)
        )
    return reasons


def _built_problems(video: VideoStreamInfo, disc_rate: FrameRate | None) -> list[str]:
    """What stands in the way of building fields from the pictures of a progressive ``video``:
    only its rate against the disc's (the size and the colors do not matter, see the module).
    A disc that cannot have fields has been said already.
    """
    if disc_rate is None:
        return [tr("disque non précisé")]
    if disc_rate not in FIELD_RATES:
        return []
    if video.frame_rate is None:
        return [_unknown_rate(disc_rate)]
    # the pictures are doubled to the rate of the disc before they are woven: they must really
    # come at the rate the file claims (a variable-rate video has fewer, and the fields would be
    # made of the same picture twice)
    timing = timing_of(video)
    if timing is Timing.IRREGULAR:
        assert video.average_frame_rate is not None  # IRREGULAR says so
        return [
            tr(
                "cadence de la source irrégulière ({average} i/s en moyenne pour {rate} annoncées)"
            ).format(average=video.average_frame_rate.label, rate=video.frame_rate.label)
        ]
    found = conversion(video.frame_rate, disc_rate)
    if found is None or found.kind is not Kind.HALF:
        double = FrameRate(disc_rate.numerator * 2, disc_rate.denominator)
        return [
            tr(
                "source à {source} i/s : un disque à {disc} i/s demande une source progressive à "
                "{double} i/s ou entrelacée à {disc} i/s"
            ).format(source=video.frame_rate.label, disc=disc_rate.label, double=double.label)
        ]
    if timing is Timing.UNKNOWN:
        return [tr("cadence moyenne de la source inconnue (analysez de nouveau le fichier)")]
    return []


def _unknown_rate(disc_rate: FrameRate) -> str:
    return tr("cadence de la source inconnue, le disque est à {disc} i/s").format(
        disc=disc_rate.label
    )


def field_coding_for(
    title: Title, disc_rate: FrameRate | None, video_format: VideoFormat = VideoFormat.HD_1080
) -> FieldOrder | None:
    """The order of the fields to write for ``title`` on a disc at ``disc_rate``: the one of its
    video when the title asks for ``FIELDS`` and :func:`field_coding_problems` finds nothing
    against it, :data:`BUILT_ORDER` for fields built from a progressive video; ``None``: the
    video is not coded with fields.
    """
    if title.deinterlace is not Deinterlace.FIELDS or field_coding_problems(
        title, disc_rate, video_format
    ):
        return None
    video = title.media.video if title.media is not None else None
    if video is None:
        return None
    return video.field_order if video.scan_type is ScanType.INTERLACED else BUILT_ORDER


def fields_built(
    title: Title, disc_rate: FrameRate | None, video_format: VideoFormat = VideoFormat.HD_1080
) -> bool:
    """Whether the fields of ``title`` are built from the pictures of a progressive video
    (:func:`field_coding_for` finds an order for a video that is not interlaced) rather than
    kept from an interlaced one.
    """
    video = title.media.video if title.media is not None else None
    return (
        video is not None
        and video.scan_type is not ScanType.INTERLACED
        and field_coding_for(title, disc_rate, video_format) is not None
    )
