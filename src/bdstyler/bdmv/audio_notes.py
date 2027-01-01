"""What the plan tells the user about the sound of a title: the track that is converted with a
loss, the track that stays as it is (EXPERIMENTAL, not tried on a player), the track that was to
stay and cannot, and, when the loudness of the disc is set, the AC-3 that is encoded again for it
and the track that stays as it is and is not normalized.

The rules that decide are in :mod:`bdstyler.bdmv.audio_chain` and ``plan.audio_decision``; this
only words them, once per track. No Qt.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from bdstyler.bdmv import loudness
from bdstyler.bdmv.audio_chain import (
    DTS_CODECS,
    ac3_bps,
    core_channels,
    layout_name,
    sound_name,
)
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
    *,
    normalize: bool = False,
    reencoded: bool = False,
) -> list[Issue]:
    """The warnings on track ``number`` of title ``name``: ``stream`` is the source it is made
    from (``None``: unknown), ``plan`` what becomes of it, ``refused`` why its sound could not
    be kept although the user asked (``None``: not asked, or kept). ``normalize``: the loudness
    of the disc is set (:mod:`bdstyler.bdmv.loudness`); ``reencoded``: this AC-3 was to be copied
    and is encoded again for it.

    * ``title.audio_kept``: a DTS, TrueHD or LPCM track, kept — experimental; a TrueHD one with
      the AC-3 core that it is given;
    * ``title.audio_resampled``: an LPCM track kept at a lower sampling rate than its source's,
      which only a DVD (AVCHD) asks for;
    * ``title.audio_not_kept``: a sound that was to be kept and is converted, and why;
    * ``title.audio_lossy``: a lossless sound that is converted to AC-3 (never one that is kept);
    * ``title.audio_reencoded_loudness``: an AC-3 that a disc without the loudness would copy,
      encoded again to be normalized: with a loss, at the rate said, and in the layout said when
      it is not the source's (a sound of 3 to 5 channels becomes stereo, as every AC-3 that is
      encoded does, the music of a menu included);
    * ``title.audio_not_normalized``: a sound that is kept as it is (a DTS or TrueHD, an LPCM
      track, an AC-3 the user keeps), so that the loudness of the disc does not touch it.
    """
    notes: list[Issue] = []
    text: str | None = None
    core = ""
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
    elif plan.codec == "truehd":
        core = layout_name(core_channels(plan.channels))
        text = tr(
            "« {name} » : la piste audio {number} est copiée en {sound}, avec un cœur AC-3 "
            "{core} que BDStyler lui ajoute — expérimental, jamais essayé sur une platine. Une "
            "copie n'est pas complétée par du silence : si ce son est plus court que le film, il "
            "s'arrête avant la fin."
        )
    if text is not None:
        notes.append(
            Issue(
                Severity.WARNING,
                "title.audio_kept",
                text.format(name=name, number=number, sound=sound_name(plan), core=core),
                title_id=title_id,
            )
        )
    if stream is not None and plan.codec == "lpcm" and plan.sample_rate < stream.sample_rate:
        notes.append(
            Issue(
                Severity.WARNING,
                "title.audio_resampled",
                tr(
                    "« {name} » : la piste audio {number} est ramenée de {source:g} à {disc:g} "
                    "kHz : un disque AVCHD ne porte pas davantage."
                ).format(
                    name=name,
                    number=number,
                    source=stream.sample_rate / 1000,
                    disc=plan.sample_rate / 1000,
                ),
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
    if normalize and reencoded and stream is not None:
        notes.append(_reencoded_note(title_id, name, number, stream, plan))
    if normalize and (plan.copy or plan.codec == "lpcm"):
        notes.append(
            Issue(
                Severity.WARNING,
                "title.audio_not_normalized",
                tr(
                    "« {name} » : le volume de la piste audio {number} ({sound}) n'est pas réglé : "
                    "un son gardé tel quel n'est jamais touché, cette piste garde le niveau de "
                    "son fichier et le disque ne sera pas uniforme pour elle."
                ).format(name=name, number=number, sound=sound_name(plan)),
                title_id=title_id,
            )
        )
    return notes


def _reencoded_note(
    title_id: str, name: str, number: int, stream: AudioStreamInfo, plan: AudioPlan
) -> Issue:
    """The AC-3 track ``stream`` is encoded again as ``plan``, so that its volume can be set."""
    rate = round(ac3_bps(plan.channels, plan.bit_rate) / 1000)
    if stream.channels == plan.channels:
        text = tr(
            "« {name} » : la piste audio {number} ({audio}) serait copiée telle quelle ; pour en "
            "régler le volume à {target:g} LUFS, elle est encodée de nouveau en AC-3 {layout} à "
            "{rate} kb/s, avec une petite perte."
        )
    else:
        text = tr(
            "« {name} » : la piste audio {number} ({audio}) serait copiée telle quelle ; pour en "
            "régler le volume à {target:g} LUFS, elle est encodée de nouveau en AC-3 {layout} à "
            "{rate} kb/s, avec une petite perte ; la disposition de ses canaux passe de {source} "
            "à {layout}."
        )
    return Issue(
        Severity.WARNING,
        "title.audio_reencoded_loudness",
        text.format(
            name=name,
            number=number,
            audio=describe_audio(stream),
            target=loudness.TARGET_I,
            layout=layout_name(plan.channels),
            rate=rate,
            source=layout_name(stream.channels),
        ),
        title_id=title_id,
    )
