"""The level that every encoded sound of a disc is brought to, and the gain that gets it there.

With the ``normalize_loudness`` setting of the disc (since 1.3.0), BDStyler measures each sound
that it encodes (:func:`~bdstyler.encoders.loudness.measure_loudness`) and writes it with one
constant gain, so that its integrated loudness is :data:`TARGET_I` and its true peak stays under
:data:`TARGET_TP`: the EBU R128 level of broadcast. This module holds the numbers, in ONE place
(the plan, the writer, the texts of the interface, the qualification disc and the documents read
them from here), the rule that turns a measure into a gain (:func:`gain_for`), the filter that
applies it (:func:`volume_filter`) and the sentences that say what could not be done.

**A constant gain, not a compressor.** :data:`TARGET_LRA`, the loudness range that EBU R128
allows, is measured and never enforced: a constant gain moves a track up or down without changing
its range, so a film with a wide range keeps its quiet and loud passages as far apart as they
were, and only its average level moves. Reaching a range would take dynamic compression, which
pumps and shifts the level (measured: ``loudnorm`` in dynamic mode landed 2 LU off).

**What the gain never does.** It never raises a sound past :data:`TARGET_TP` (a quiet sound with
sharp peaks stays below the level asked, and the notice says where it landed, rather than clip),
never by more than :data:`MAX_BOOST_DB` (what is not there to hear is not worth 40 dB of noise),
and never gives a gain to a sound that cannot be measured (silence, a sound shorter than 400 ms):
it is encoded as it is, at its own level, and the notice says so. (A sound that a disc without the
setting would copy and that the setting encodes again stays encoded again: the writer does not
go back to the copy, the plan has said so before.)

Verified by a software measurement of the written files (``ebur128``, about 1 LU), never on a
player: what a player, an amplifier or a television makes of the level (its own downmix, its
dynamic range control) is not known. The AC-3 header keeps ffmpeg's dialnorm: the level is fixed
in the samples. No Qt.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from bdstyler.i18n import tr

if TYPE_CHECKING:
    from bdstyler.encoders.loudness import Loudness

__all__ = [
    "MAX_BOOST_DB",
    "NOTICE_LU",
    "TARGET_I",
    "TARGET_LRA",
    "TARGET_TP",
    "Gain",
    "gain_for",
    "gain_notice",
    "menu_subject",
    "title_subject",
    "volume_filter",
]

#: Integrated loudness (LUFS) that the sound of a disc is brought to: EBU R128, the level of
#: European broadcast.
TARGET_I: Final = -23.0
#: The true peak (dBTP) that the gain never lets a sound go over: 2 dB of room for the AC-3 encoder.
TARGET_TP: Final = -2.0
#: The loudness range (LU) of EBU R128, which the documents and the qualification quote; never
#: enforced (see the module).
TARGET_LRA: Final = 11.0
#: The most that a sound is raised by (dB).
MAX_BOOST_DB: Final = 30.0
#: A sound that lands further than this (LU) from :data:`TARGET_I` is announced.
NOTICE_LU: Final = 0.5


@dataclass(frozen=True, slots=True)
class Gain:
    """What to do to a sound: ``db``, the gain to write, ``None`` for none (the sound is already
    on target, or cannot be measured); ``reached``, the loudness (LUFS) it will have, ``None``
    if it has not been measured; ``reason``, why the target is not reached, when it is not:
    ``"unmeasurable"`` (silent or too short), ``"peak"`` (the gain that would reach it would
    take the true peak over :data:`TARGET_TP`) or ``"boost"`` (it would take more than
    :data:`MAX_BOOST_DB`); ``None``: it is, within :data:`NOTICE_LU`.
    """

    db: float | None
    reached: float | None
    reason: str | None


def gain_for(measure: Loudness | None) -> Gain:
    """The gain that brings ``measure`` to the target (``None``: it could not be measured).

    ``min(TARGET_I - I, TARGET_TP - peak)``, at most :data:`MAX_BOOST_DB`, in hundredths of a dB.
    """
    if measure is None or not measure.measurable:
        return Gain(None, None, "unmeasurable")
    limits = {
        "target": TARGET_I - measure.integrated,
        "peak": TARGET_TP - measure.true_peak,
        "boost": MAX_BOOST_DB,
    }
    binding = min(limits, key=limits.__getitem__)  # the first of a tie: the target
    db = round(limits[binding], 2)
    reached = round(measure.integrated + db, 2)
    reason = binding if TARGET_I - reached > NOTICE_LU else None
    # a gain of less than 0.005 dB rounds to 0.00: no filter at all
    return Gain(db or None, reached, reason)


def volume_filter(db: float) -> str:
    """The ffmpeg filter that applies ``db``: ``volume=11.24dB`` (a point, whatever the locale)."""
    return f"volume={db:.2f}dB"


def title_subject(name: str, number: int) -> str:
    """Words for the audio track ``number`` of the movie ``name``, for :func:`gain_notice`."""
    return tr("la piste audio {number} de « {name} »").format(number=number, name=name)


def menu_subject(name: str) -> str:
    """Words for the music of the menu ``name``, for :func:`gain_notice`."""
    return tr("la musique du menu « {name} »").format(name=name)


def gain_notice(subject: str, gain: Gain, detail: str | None = None) -> str | None:
    """The sentence that says what ``gain`` could not do for ``subject`` (:func:`title_subject`,
    :func:`menu_subject`), or ``None`` if it reached the target. ``detail``: why a measure
    failed, when it did.
    """
    if gain.reason == "unmeasurable":
        return tr(
            "Le volume de {subject} n'est pas réglé : {why} ; le son est encodé sans réglage, "
            "à son niveau d'origine."
        ).format(
            subject=subject,
            why=detail or tr("elle est muette, ou trop faible ou trop courte pour être mesurée"),
        )
    if gain.reason == "peak":
        return tr(
            "Le volume de {subject} est réglé à {reached:.1f} LUFS et non à {target:g} : "
            "un gain plus grand ferait dépasser {peak:g} dBTP à ses crêtes."
        ).format(subject=subject, reached=gain.reached, target=TARGET_I, peak=TARGET_TP)
    if gain.reason == "boost":
        return tr(
            "Le volume de {subject} est réglé à {reached:.1f} LUFS et non à {target:g} : "
            "ce son est si faible qu'il ne serait relevé que de {boost:g} dB au plus."
        ).format(subject=subject, reached=gain.reached, target=TARGET_I, boost=MAX_BOOST_DB)
    return None
