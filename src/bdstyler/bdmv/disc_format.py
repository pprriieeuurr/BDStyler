"""What the plan says of the video format of the disc (1080 or 720), apart from the frame itself.

A 720 disc (:class:`~bdstyler.models.VideoFormat`, 1280 × 720 progressive at 23.976, 50 or 59.94
pictures a second) is EXPERIMENTAL: no player has been tried on one. The plan therefore carries
its frame (:attr:`~bdstyler.bdmv.plan.DiscPlan.frame_size`) and a sentence that the plan, the
report of the analysis and the tests read from here: :func:`format_note`, the warning that comes
with every 720 disc (a 1080 disc has none).

What a copy takes onto a 720 disc is not said here but by the table of the formats that a video
can be copied in (:mod:`bdstyler.bdmv.copy_rules`, 1280 × 720 progressive at the rate of the disc),
which :func:`~bdstyler.bdmv.compliance.check_copy` reads for the format of the disc: the copy of
a 1280 × 720 video is EXPERIMENTAL too, and a video of another size is refused there for its size.

No Qt and no ``bdmvkit`` here, as the plan that reads this module.
"""

from __future__ import annotations

from bdstyler.i18n import tr
from bdstyler.models import VideoFormat

__all__ = ["VIDEO_FORMAT_EXPERIMENTAL", "format_note"]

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
        "Disque 720p : expérimental, essayé en partie sur une seule platine, à 50 i/s (1280×720 "
        "progressif à 23.976, 50 ou 59.94 i/s, menus en 1280×720). Une source entrelacée est "
        "désentrelacée image par image : son mouvement garde sa cadence d'origine, il ne devient "
        "pas du 50p."
    )
