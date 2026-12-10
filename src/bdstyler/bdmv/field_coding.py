"""Native 1080i, EXPERIMENTAL: the fields of an interlaced source kept, not deinterlaced.

A Blu-ray carries 1080 pictures at 25 and 29.97 a second only as interlaced (1080i): that is how
``bdmvkit`` declares the disc, and its x264 settings code the progressive pictures that these
rates are given as *interlaced* (``fake-interlaced``). For a source that really is made of fields
at the rate of the disc, the choice :attr:`~bdstyler.models.Deinterlace.FIELDS` writes the clip
with the order of its fields instead (``bdmv.video_chain.coding_args``): real 1080i, as a camera
of that standard records it, shown by the player without the loss of vertical detail that
deinterlacing costs. No player has been tried on it.

The picture goes through the fit filter of ``bdmvkit`` (scale, pad, rate of the disc) without
anything that knows about fields, so the fields are safe only where that filter changes nothing
of the picture: a source of exactly the frame of the disc, at the rate of the disc, with its
colors in 4:2:0 (a 4:2:2 source is brought to 4:2:0 without regard to the fields, which blends
the colors of the two). Everything else is handled as ``Deinterlace.AUTO`` does (deinterlaced if
the analysis says the video is interlaced, left as it is otherwise), and the plan says why
(:func:`field_coding_problems`).

No Qt and no ``bdmvkit`` here, as the plan that reads this module.
"""

from __future__ import annotations

from bdstyler.i18n import tr
from bdstyler.models import FPS_25, FPS_29_97, Deinterlace, FieldOrder, FrameRate, ScanType, Title

__all__ = ["FIELD_RATES", "field_coding_for", "field_coding_problems", "first_field_name"]

#: The rates of the disc at which the format has 1080 pictures made of fields (it has them
#: progressive at 23.976 only).
FIELD_RATES: tuple[FrameRate, ...] = (FPS_25, FPS_29_97)
#: The only size whose fit is not a scaling and not a padding.
_FRAME = (1920, 1080)
#: Pixel formats (and their deeper variants: ``yuv420p10le``) with a color for each 2x2 pixels.
_CHROMA_420 = ("yuv420p", "yuvj420p")


def first_field_name(order: FieldOrder) -> str:
    """The field that comes first, in words (the plan and the report of the analysis say it)."""
    return tr("la trame du haut") if order is FieldOrder.TFF else tr("la trame du bas")


def field_coding_problems(title: Title, disc_rate: FrameRate | None) -> list[str]:
    """Why the fields of ``title`` cannot be kept on a disc at ``disc_rate`` (``None``: left out,
    what only the disc decides is not judged): one short French reason for each condition that
    fails (see the module). Empty: they can, as far as the analysis sees. The choice of the
    title is not read: this only judges the video.
    """
    reasons: list[str] = []
    if disc_rate is not None and disc_rate not in FIELD_RATES:
        reasons.append(
            tr("disque à {rate} i/s, il faut 25 ou 29.97 i/s").format(rate=disc_rate.label)
        )
    video = title.media.video if title.media is not None else None
    if video is None:
        return [*reasons, tr("titre non analysé")]
    if video.scan_type is not ScanType.INTERLACED:
        reasons.append(tr("source non annoncée entrelacée"))
    elif video.field_order is None:
        reasons.append(tr("ordre des trames inconnu (analysez de nouveau le fichier)"))
    if (video.width, video.height) != _FRAME:
        reasons.append(
            tr("image de {width}×{height}, il faut 1920×1080").format(
                width=video.width, height=video.height
            )
        )
    if disc_rate is not None and video.frame_rate != disc_rate:
        if video.frame_rate is None:
            reasons.append(
                tr("cadence de la source inconnue, le disque est à {disc} i/s").format(
                    disc=disc_rate.label
                )
            )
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


def field_coding_for(title: Title, disc_rate: FrameRate | None) -> FieldOrder | None:
    """The order of the fields to write for ``title`` on a disc at ``disc_rate``: the one of its
    video when the title asks for ``FIELDS`` and :func:`field_coding_problems` finds nothing
    against it; ``None``: the video is not coded with fields.
    """
    if title.deinterlace is not Deinterlace.FIELDS or field_coding_problems(title, disc_rate):
        return None
    video = title.media.video if title.media is not None else None
    return video.field_order if video is not None else None
