"""What the plan tells the user about the sound of a title: the track that is converted with a
loss, the track that stays as it is (EXPERIMENTAL, not tried on a player), the track that was to
stay and cannot.

The rules that decide are in :mod:`bdstyler.bdmv.audio_chain` and ``plan.audio_decision``; this
only words them, once per track. No Qt.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from bdstyler.bdmv.audio_chain import DTS_CODECS, sound_name
from bdstyler.bdmv.compliance import describe_audio, is_lossless
from bdstyler.i18n import tr
from bdstyler.models import Issue, Severity

if TYPE_CHECKING:
    from bdstyler.bdmv.plan import AudioPlan
    from bdstyler.models import AudioStreamInfo

__all__ = ["audio_notes"]


def audio_notes(
    title_id: str,
    name: str,
    number: int,
    stream: AudioStreamInfo | None,
    plan: AudioPlan,
    refused: str | None,
) -> list[Issue]:
    """The warnings on track ``number`` of title ``name``: ``stream`` is the source it is made
    from (``None``: unknown), ``plan`` what becomes of it, ``refused`` why its sound could not
    be kept although the user asked (``None``: not asked, or kept).

    * ``title.audio_kept``: a DTS or LPCM track, kept — experimental;
    * ``title.audio_not_kept``: a sound that was to be kept and is converted, and why;
    * ``title.audio_lossy``: a lossless sound that is converted to AC-3 (never one that is kept).
    """
    notes: list[Issue] = []
    text: str | None = None
    if plan.codec == "lpcm":
        text = tr(
            "« {name} » : la piste audio {number} est gardée en {sound} — expérimental, jamais "
            "essayé sur une platine."
        )
    elif plan.codec in DTS_CODECS:
        text = tr(
            "« {name} » : la piste audio {number} est copiée en {sound} — expérimental, jamais "
            "essayé sur une platine. Une copie n'est pas complétée par du silence : si ce son "
            "est plus court que le film, il s'arrête avant la fin."
        )
    if text is not None:
        notes.append(
            Issue(
                Severity.WARNING,
                "title.audio_kept",
                text.format(name=name, number=number, sound=sound_name(plan)),
                title_id=title_id,
            )
        )
    if stream is not None and refused is not None:
        notes.append(
            Issue(
                Severity.WARNING,
                "title.audio_not_kept",
                tr(
                    "« {name} » : la piste audio {number} ({audio}) ne peut pas être gardée "
                    "({reason}) ; elle sera convertie en AC-3 {channels} canaux."
                ).format(
                    name=name,
                    number=number,
                    audio=describe_audio(stream),
                    reason=refused,
                    channels=plan.channels,
                ),
                title_id=title_id,
            )
        )
    if stream is not None and plan.codec == "ac3" and not plan.copy and is_lossless(stream):
        notes.append(
            Issue(
                Severity.WARNING,
                "title.audio_lossy",
                tr(
                    "« {name} » : la piste audio {number} ({audio}) sera convertie en AC-3 "
                    "{channels} canaux, avec perte."
                ).format(
                    name=name,
                    number=number,
                    audio=describe_audio(stream),
                    channels=plan.channels,
                ),
                title_id=title_id,
            )
        )
    return notes
