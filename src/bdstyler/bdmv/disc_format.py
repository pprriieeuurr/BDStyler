"""What the plan says of the video format of the disc (1080 or 720), apart from the frame itself.

A 720 disc (:class:`~bdstyler.models.VideoFormat`, 1280 × 720 progressive at 23.976, 50 or 59.94
pictures a second) is EXPERIMENTAL: no player has been tried on one. The plan therefore carries
its frame (:attr:`~bdstyler.bdmv.plan.DiscPlan.frame_size`) and these two sentences, which the
plan, the report of the analysis and the tests read from here:

* :func:`format_note`, the warning that comes with every 720 disc (a 1080 disc has none);
* :func:`copy_refusal`, why a video cannot be copied as it is onto a 720 disc: the copy of a
  1280 × 720 video belongs to a later step, and what :func:`~bdstyler.bdmv.compliance.check_copy`
  says is made for a 1920 × 1080 disc, so it is not asked there.

No Qt and no ``bdmvkit`` here, as the plan that reads this module.
"""

from __future__ import annotations

from bdstyler.i18n import tr
from bdstyler.models import VideoFormat

__all__ = ["VIDEO_FORMAT_EXPERIMENTAL", "copy_refusal", "format_note"]

#: The code of the warning about a 720 disc (``Issue.code``).
VIDEO_FORMAT_EXPERIMENTAL = "disc.video_format_experimental"


def format_note(video_format: VideoFormat) -> tuple[str, str] | None:
    """The warning (code, text) about a disc of ``video_format``; ``None`` for a 1080 disc, which
    is the one that has been played (at 23.976).

    The last sentence is the honest limit of the format as it is written: an interlaced source is
    deinterlaced picture by picture (bwdif, one picture out for each picture in), so it keeps the
    rate of its own pictures and is shown twice per picture at 50 or 59.94; it does not become
    50p.
    """
    if video_format is not VideoFormat.HD_720:
        return None
    return VIDEO_FORMAT_EXPERIMENTAL, tr(
        "Disque 720p : expérimental, non essayé sur une platine (1280×720 progressif à 23.976, "
        "50 ou 59.94 i/s, menus en 1280×720). Une source entrelacée est désentrelacée image par "
        "image : son mouvement garde sa cadence d'origine, il ne devient pas du 50p."
    )


def copy_refusal(video_format: VideoFormat) -> str | None:
    """Why no video is copied as it is onto a disc of ``video_format`` (the first reason of
    :func:`~bdstyler.bdmv.plan.copy_refusals`); ``None``: the format has no objection.
    """
    if video_format is not VideoFormat.HD_720:
        return None
    return tr("la copie sans ré-encodage n'est pas encore gérée sur un disque 720p")
