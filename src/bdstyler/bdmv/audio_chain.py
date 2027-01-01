"""The sound of a movie on the disc: what each kind of track is, and what it takes of the disc.

This is the one place that knows the rules of the sound tracks of a disc, whatever the layer that
asks: the plan decides what becomes of a track (:func:`keep_choice`), the writer counts the tracks
for the size of the disc and for the share of the picture (:func:`audio_bps`) and writes their
ffmpeg arguments (:func:`lpcm_args`), the compliance rules read the limits of an AC-3 or DTS
track. A leaf: it imports no other module of the disc layer (the plan and model types only to
describe a signature), so that the plan, the compliance rules and the writer can all import it,
whatever order a test collects them in. No Qt.

* **AC-3** is encoded at the rate of the plan (:attr:`~bdstyler.bdmv.plan.AudioPlan.bit_rate`, the
  ``ac3_bit_rate`` setting of the disc); without one, ``bdmvkit.encode.audio_args`` writes
  192 kbit/s in stereo and 448 kbit/s from 6 channels (:data:`AC3_STEREO_BPS`,
  :data:`AC3_SURROUND_BPS`: ``tests/bdmv/test_audio_chain.py`` compares them with the pinned
  library, which fails if they ever move).
* **LPCM** (EXPERIMENTAL, not tried on a player) is how a lossless source is kept, as ffmpeg's
  ``pcm_bluray`` encoder writes it (:func:`lpcm_args`: never ``bdmvkit``'s own LPCM arguments,
  which are 16-bit stereo at 48 kHz): the channels, the rate and the depth of the source, 16 or
  24 bits, with no ``-ac`` — ffmpeg must choose the layout itself, or it drops or remixes a
  channel for quad, 6.0, 6.1 and 2.1. :func:`lpcm_decision` keeps what the encoder writes exactly
  (checked on ffmpeg 6.1.1 with a parser of the PES packets that shares nothing with ffmpeg's
  decoder, ``tests/integration/test_audio_keep.py``) and refuses the rest.
* **DTS** (EXPERIMENTAL, not tried on a player) is copied as it is, and declared to ``bdmvkit``
  as what the source is — DTS, DTS-HD High Resolution or DTS-HD Master Audio —, from the profile
  that ffprobe names: ffmpeg's transport stream marks every DTS by its channels alone, and
  ``bdmvkit`` re-types it to the declared type when it writes the disc (and refuses a track of a
  kind other than the declared one). :func:`dts_decision` refuses what it cannot declare.
* **TrueHD** (EXPERIMENTAL, not tried on a player; not on a DVD) is copied as it is, with its
  Atmos objects, and an AC-3 core made from it beside it on its PID (:mod:`bdstyler.bdmv.truehd`),
  for the players and receivers that do not decode TrueHD: 5.1 from 6 channels on, stereo
  otherwise (:func:`core_channels`), at the rate of the disc or 640 kbit/s in 5.1
  (:func:`core_bps`). :func:`truehd_decision` says what can be copied; the rest is kept as LPCM.

Every refusal is a sentence for the user that names the reason, in French.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from bdstyler.bdmv.avchd import AVCHD_LPCM_RATE
from bdstyler.i18n import tr

if TYPE_CHECKING:
    from bdstyler.bdmv.plan import AudioPlan
    from bdstyler.models import AudioStreamInfo

__all__ = [
    "AC3_STEREO_BPS",
    "AC3_SURROUND_BPS",
    "CODECS",
    "DTS_CODECS",
    "LOSSLESS_CODECS",
    "LPCM_RATES",
    "MAX_AC3_BIT_RATE",
    "DtsChoice",
    "LpcmChoice",
    "Refusal",
    "TrueHdChoice",
    "ac3_bps",
    "audio_bps",
    "changed_sound",
    "core_bps",
    "core_channels",
    "declared_track",
    "describe",
    "describe_briefly",
    "dts_bps",
    "dts_coding",
    "dts_decision",
    "dts_rates",
    "is_dts_ma",
    "keep_choice",
    "layout_name",
    "lpcm_args",
    "lpcm_bps",
    "lpcm_decision",
    "lpcm_slots",
    "sound_name",
    "truehd_bps",
    "truehd_decision",
]

#: Maximum bitrate of an AC-3 track on Blu-ray, in bit/s.
MAX_AC3_BIT_RATE = 640_000
#: What ``bdmvkit.encode.audio_args`` writes without a rate: stereo, and 3 channels or more.
AC3_STEREO_BPS = 192_000
AC3_SURROUND_BPS = 448_000

#: Codecs of a track on the disc (``AudioPlan.codec``): those of ``bdmvkit.formats.CODECS``.
CODECS = ("ac3", "lpcm", "dts", "dtshd", "dtshd_ma", "truehd")
DTS_CODECS = ("dts", "dtshd", "dtshd_ma")
#: Lossless sources (ffprobe codec names) that become LPCM — a TrueHD only where it cannot be
#: copied (:func:`truehd_decision`); every ``pcm_*`` is one too.
LOSSLESS_CODECS = frozenset({"truehd", "mlp", "flac", "alac"})

#: Rates of an LPCM track on Blu-ray, and of a DTS-HD one; a DTS core runs at 48 kHz only.
LPCM_RATES = (48_000, 96_000, 192_000)
_DTS_CORE_RATES = frozenset({48_000})
_DTS_HD_RATES = frozenset(LPCM_RATES)
#: A Blu-ray LPCM track carries an even number of channel slots (a hole in the last one for 3, 5
#: and 7 channels); at 192 kHz no more than 6 of them.
_LPCM_192K_SLOTS = 6
#: The arrangements of channels (ffprobe's names) that ``pcm_bluray`` writes exactly with the
#: channel layout of the Blu-ray header it chooses for them: its own ones (``3.0``,
#: ``3.0(back)``, ``4.0``, ``quad(side)``, ``5.0(side)``, ``5.1(side)``, ``7.0``, ``7.1``, and mono,
#: which a track cannot be, see :func:`lpcm_decision`) and those it renegotiates to them
#: (``quad``, ``5.1``) with the same order of the channels. Measured with ffmpeg 6.1.1, see
#: ``tests/integration/test_audio_keep.py``: the others (2.1, 3.1, 4.1, 5.0 — the one with the
#: back channels —, 6.0, 6.1, hexagonal, 7.0(front), 7.1(wide)…) lose a channel, remix one or
#: get a header that does not say what the track holds.
_LPCM_LAYOUTS = frozenset(
    {"stereo", "3.0", "3.0(back)", "4.0", "quad", "quad(side)", "5.0(side)", "5.1", "5.1(side)"}
    | {"7.0", "7.1"}
)
#: A file that gives no layout ("unknown" for ffprobe): ffmpeg takes the usual one for the number
#: of channels, which is right for 2, 6 and 8 (stereo, 5.1, 7.1) and a guess for the others (4
#: channels: quad or 4.0? 3: 2.1 or 3.0? 5: 5.0 or 4.1?).
_LPCM_UNNAMED = frozenset({2, 6, 8})
#: ffmpeg 6.1.1's ``pcm_bluray`` encoder writes the low 16 bits of each sample of an 8-channel
#: track at 24 bits (the header still says 24 bits): the wrong bytes.
_LPCM_BROKEN = (8, 24)

#: What a DTS track takes of the transport stream, as the Blu-ray specification bounds it (the
#: core, DTS-HD High Resolution, DTS-HD Master Audio): not measured here, and for Master Audio
#: (a variable rate) an upper bound.
_DTS_CORE_BPS = 1_536_000
_DTS_HRA_BPS = 6_000_000
_DTS_MA_BPS = 24_500_000
#: A DTS-HD Master Audio stream peaks above its average: the rate that its file gives (an
#: average) is counted this much more.
_DTS_MA_PEAK = 1.5
_DTS_MAX_CHANNELS = 8
_DTS_CORE_PROFILES = frozenset({"DTS", "DTS-ES"})

#: The most that the TrueHD of a Blu-ray takes (without its core), and how much above its average
#: it is counted when the file says it, as for DTS-HD Master Audio (:data:`_DTS_MA_PEAK`).
_TRUEHD_BPS = 18_000_000
_TRUEHD_PEAK = 1.5
#: A TrueHD has 1 200 access units a second at every rate, and ffmpeg gives each one of some size
#: a PES of its own, which starts a packet: on the disc, it takes up to a packet of 192 bytes more
#: for each.
_TRUEHD_PACKING_BPS = 1_200 * 192 * 8
#: A TrueHD track holds no more than 6 channels at 192 kHz (8 at 48 and 96 kHz).
_TRUEHD_192K_CHANNELS = 6

_NAMES = {
    "ac3": "AC-3",
    "lpcm": "LPCM",
    "dts": "DTS",
    "dtshd": "DTS-HD HRA",
    "dtshd_ma": "DTS-HD MA",
    "truehd": "TrueHD",
}


@dataclass(frozen=True, slots=True)
class LpcmChoice:
    """A lossless source kept as LPCM: the channels, the rate and the depth (16 or 24 bits)."""

    channels: int
    rate: int
    depth: int


@dataclass(frozen=True, slots=True)
class DtsChoice:
    """A DTS source copied, declared as ``codec`` (``"dts"``, ``"dtshd"`` or ``"dtshd_ma"``)."""

    codec: str
    channels: int
    rate: int


@dataclass(frozen=True, slots=True)
class TrueHdChoice:
    """A TrueHD source copied, an AC-3 core made from it beside it (:func:`core_channels`)."""

    channels: int
    rate: int


@dataclass(frozen=True, slots=True)
class Refusal:
    """Why a source sound cannot be kept as it is: a sentence for the user."""

    reason: str


# --------------------------------------------------------------------------- #
# Rates
# --------------------------------------------------------------------------- #
def ac3_bps(channels: int, bit_rate: int | None = None) -> int:
    """Rate of an AC-3 track that the encoder writes: ``bit_rate`` if asked, else its default
    for ``channels`` (192 kbit/s in stereo, 448 kbit/s above).
    """
    if bit_rate is not None:
        return bit_rate
    return AC3_SURROUND_BPS if channels > 2 else AC3_STEREO_BPS


def lpcm_slots(channels: int) -> int:
    """Channel slots that an LPCM track of ``channels`` channels takes: an even number."""
    return channels + channels % 2


def lpcm_bps(channels: int, rate: int, depth: int) -> int:
    """Rate of an LPCM track: its slots, at ``rate`` samples a second of ``depth`` bits."""
    return lpcm_slots(channels) * rate * depth


def dts_bps(codec: str, source_bps: int | None = None) -> int:
    """What a copied DTS track counts for on the disc: its bound (DTS-HD Master Audio: a variable
    rate, so ``source_bps``, the average its file gives, counted 1.5 times, up to the bound; the
    bound itself if the file does not give it).
    """
    if codec == "dts":
        return _DTS_CORE_BPS
    if codec == "dtshd":
        return _DTS_HRA_BPS
    if source_bps is None:
        return _DTS_MA_BPS
    return min(_DTS_MA_BPS, round(source_bps * _DTS_MA_PEAK))


def core_channels(channels: int) -> int:
    """The channels of the AC-3 core of a TrueHD track of ``channels`` channels: 5.1 from 6 on,
    stereo otherwise, as for a sound converted to AC-3.
    """
    return 6 if channels >= 6 else 2


def core_bps(channels: int, bit_rate: int | None = None) -> int:
    """Rate of the AC-3 core of a TrueHD track of ``channels`` channels: ``bit_rate`` if the disc
    asks for one, else the highest in 5.1 (640 kbit/s, that of the cores of the discs of the
    studios) and 192 kbit/s in stereo.
    """
    if bit_rate is not None:
        return bit_rate
    return MAX_AC3_BIT_RATE if core_channels(channels) > 2 else AC3_STEREO_BPS


def truehd_bps(channels: int, sample_rate: int, source_bps: int | None = None) -> int:
    """What a copied TrueHD counts for on the disc, without its core. Its sound: a variable rate,
    so ``source_bps``, the average that its file gives, counted 1.5 times, up to the most a
    Blu-ray takes; if the file does not give it, what its samples take unpacked at 24 bits (a
    lossless coding takes less), up to the same. Then its packing on the disc: an access unit
    starts a packet of its own, which it does not fill.
    """
    if source_bps is None:
        sound = min(_TRUEHD_BPS, lpcm_bps(channels, sample_rate, 24))
    else:
        sound = min(_TRUEHD_BPS, round(source_bps * _TRUEHD_PEAK))
    return sound + _TRUEHD_PACKING_BPS


def audio_bps(audio: AudioPlan) -> int:
    """Rate of a sound track on the disc: a copied AC-3 at most at the Blu-ray maximum, an
    encoded one at the rate it is encoded at, LPCM at the rate of its samples, DTS at its bound,
    TrueHD at its own plus that of its core.
    """
    if audio.codec == "truehd":
        most = truehd_bps(audio.channels, audio.sample_rate, audio.source_bps)
        return most + core_bps(audio.channels, audio.bit_rate)
    if audio.codec == "lpcm":
        return lpcm_bps(audio.channels, audio.sample_rate, audio.bit_depth)
    if audio.codec in DTS_CODECS:
        return dts_bps(audio.codec, audio.source_bps)
    if audio.copy:
        return MAX_AC3_BIT_RATE
    return ac3_bps(audio.channels, audio.bit_rate)


# --------------------------------------------------------------------------- #
# What a source can stay as
# --------------------------------------------------------------------------- #
def layout_name(channels: int) -> str:
    """The usual name of the arrangement of ``channels`` channels."""
    names = {1: tr("mono"), 2: tr("stéréo"), 6: "5.1", 8: "7.1"}
    return names.get(channels) or tr("{count} canaux").format(count=channels)


def is_dts_ma(profile: str | None) -> bool:
    """Whether a DTS stream of this ffprobe profile is DTS-HD Master Audio (lossless), with or
    without DTS:X on top ("DTS-HD MA + DTS:X", "DTS-HD MA + DTS:X IMAX").
    """
    return profile is not None and profile.startswith("DTS-HD MA")


def dts_coding(profile: str | None) -> str | None:
    """The codec that a DTS stream of this ffprobe profile is declared as (``"dts"``, ``"dtshd"``
    or ``"dtshd_ma"``); ``None`` for what the disc cannot declare: no profile, DTS Express (a
    secondary track), DTS 96/24 (neither DTS nor DTS-HD on a disc), or a name not known.
    """
    if profile in _DTS_CORE_PROFILES:
        return "dts"
    if profile == "DTS-HD HRA":
        return "dtshd"
    return "dtshd_ma" if is_dts_ma(profile) else None


def dts_rates(profile: str | None) -> frozenset[int]:
    """The rates a DTS stream of this profile may have: 48, 96 and 192 kHz for DTS-HD, 48 kHz
    for the rest (``bdmvkit`` writes no other rate for a DTS core).
    """
    return _DTS_HD_RATES if dts_coding(profile) in ("dtshd", "dtshd_ma") else _DTS_CORE_RATES


def dts_decision(stream: AudioStreamInfo) -> DtsChoice | Refusal:
    """What a DTS ``stream`` is declared as when it is copied, or why it cannot be."""
    profile = stream.profile
    if profile is None:
        return Refusal(tr("variante du DTS inconnue : analysez de nouveau le fichier"))
    if profile == "DTS Express":
        return Refusal(tr("DTS Express : réservé aux pistes secondaires"))
    if profile == "DTS 96/24":
        return Refusal(
            tr("DTS 96/24 : ni DTS ni DTS-HD, un disque Blu-ray ne le prend pas tel quel")
        )
    codec = dts_coding(profile)
    if codec is None:
        return Refusal(
            tr("variante du DTS « {profile} » inconnue : elle ne peut pas être déclarée").format(
                profile=profile
            )
        )
    if stream.channels > _DTS_MAX_CHANNELS:
        return Refusal(tr("{channels} canaux (7.1 au plus)").format(channels=stream.channels))
    if stream.sample_rate not in dts_rates(profile):
        frequency = stream.sample_rate / 1000
        if codec == "dts":
            return Refusal(
                tr("fréquence de {frequency:g} kHz : le DTS sans extension HD est à 48 kHz").format(
                    frequency=frequency
                )
            )
        return Refusal(
            tr("fréquence de {frequency:g} kHz : le DTS-HD veut 48, 96 ou 192 kHz").format(
                frequency=frequency
            )
        )
    return DtsChoice(codec, stream.channels, stream.sample_rate)


def truehd_decision(stream: AudioStreamInfo) -> TrueHdChoice | None:
    """What a TrueHD ``stream`` is copied as on a Blu-ray, or ``None`` if it cannot be: mono, more
    than 8 channels, another rate than 48, 96 or 192 kHz, or more than 6 channels at 192 kHz.
    LPCM takes none of these either, and says why (:func:`keep_choice`).
    """
    at_192_khz = stream.sample_rate == LPCM_RATES[-1]
    most = _TRUEHD_192K_CHANNELS if at_192_khz else _DTS_MAX_CHANNELS
    if stream.sample_rate not in LPCM_RATES or not 2 <= stream.channels <= most:
        return None
    return TrueHdChoice(stream.channels, stream.sample_rate)


def _layout_refusal(stream: AudioStreamInfo) -> Refusal | None:
    """Why the channels of ``stream`` cannot be written as they are, if they cannot."""
    if stream.channels == 1:
        return Refusal(tr("piste mono : le disque la déclarerait en stéréo"))
    layout = stream.channel_layout
    if layout is None:
        if stream.channels not in _LPCM_UNNAMED:
            return Refusal(
                tr("{channels} canaux sans disposition connue : où va chaque canal ?").format(
                    channels=stream.channels
                )
            )
    elif layout not in _LPCM_LAYOUTS:
        return Refusal(
            tr("disposition des canaux « {layout} » : le LPCM Blu-ray ne la porte pas").format(
                layout=layout
            )
        )
    return None


def lpcm_decision(stream: AudioStreamInfo, avchd: bool = False) -> LpcmChoice | Refusal:
    """What a lossless ``stream`` is written as — LPCM with its channels, its rate and its depth
    (16 bits for a sample of up to 16, 24 up to 24) — or why it cannot be. ``avchd`` (a DVD): the
    plan writes it at 48 kHz, so the limit of the channels at 192 kHz does not apply.
    """
    refusal = _layout_refusal(stream)
    if refusal is not None:
        return refusal
    if stream.sample_rate not in LPCM_RATES:
        return Refusal(
            tr("fréquence de {frequency:g} kHz : le LPCM Blu-ray veut 48, 96 ou 192 kHz").format(
                frequency=stream.sample_rate / 1000
            )
        )
    if stream.codec.startswith("pcm_f"):
        return Refusal(
            tr("échantillons à virgule flottante : le LPCM Blu-ray a des entiers de 16 ou 24 bits")
        )
    bits = stream.bit_depth
    if bits is None:
        return Refusal(tr("profondeur des échantillons inconnue : analysez de nouveau le fichier"))
    if bits > 24:
        return Refusal(
            tr("échantillons de {bits} bits : le LPCM Blu-ray s'arrête à 24 bits").format(bits=bits)
        )
    depth = 16 if bits <= 16 else 24
    if (
        not avchd
        and stream.sample_rate == LPCM_RATES[-1]
        and lpcm_slots(stream.channels) > _LPCM_192K_SLOTS
    ):
        return Refusal(
            tr(
                "{channels} canaux à 192 kHz : le LPCM Blu-ray n'en porte que 6 au plus à cette "
                "fréquence"
            ).format(channels=stream.channels)
        )
    if (stream.channels, depth) == _LPCM_BROKEN:
        return Refusal(
            tr("7.1 en 24 bits : l'encodeur pcm_bluray de ffmpeg écrit des échantillons faux")
        )
    return LpcmChoice(stream.channels, stream.sample_rate, depth)


def keep_choice(
    stream: AudioStreamInfo, avchd: bool = False
) -> DtsChoice | TrueHdChoice | LpcmChoice | Refusal | None:
    """What ``stream`` becomes when its sound is kept: a DTS or a TrueHD copy, an LPCM track, or
    why it cannot be; ``None`` for a codec that has no kept form on a disc (the plan converts it).
    A TrueHD that cannot be copied (a DVD, ``avchd``, takes none) is written as LPCM where it can.
    ``avchd``: as :func:`lpcm_decision` says.
    """
    if stream.codec == "dts":
        return dts_decision(stream)
    if stream.codec == "truehd" and not avchd:
        copied = truehd_decision(stream)
        if copied is not None:
            return copied
    if stream.codec in LOSSLESS_CODECS or stream.codec.startswith("pcm_"):
        return lpcm_decision(stream, avchd)
    return None


# --------------------------------------------------------------------------- #
# On the disc
# --------------------------------------------------------------------------- #
def lpcm_args(k: int, depth: int, rate: int) -> list[str]:
    """The ffmpeg options of output audio stream ``k`` written as LPCM, ``depth`` bits (16 or 24)
    at ``rate``: the channels are the source's (no ``-ac``, see the module).
    """
    return [
        f"-c:a:{k}", "pcm_bluray",
        f"-sample_fmt:a:{k}", "s16" if depth == 16 else "s32",
        f"-ar:a:{k}", str(rate),
    ]  # fmt: skip


def declared_track(audio: AudioPlan) -> tuple[str, int, str] | tuple[str, int, str, int]:
    """The track as ``bdmvkit.Disc.add_title`` takes it: ``(codec, channels, language)``, and its
    rate when it is not 48 kHz.
    """
    if audio.sample_rate == 48_000:
        return (audio.codec, audio.channels, audio.language)
    return (audio.codec, audio.channels, audio.language, audio.sample_rate)


def sound_name(audio: AudioPlan) -> str:
    """What a track is, for a sentence: "AC-3 5.1", "DTS-HD MA 5.1", "LPCM 5.1 24 bits 48 kHz"."""
    layout = layout_name(audio.channels)
    if audio.codec == "lpcm":
        return tr("LPCM {layout} {bits} bits {frequency:g} kHz").format(
            layout=layout, bits=audio.bit_depth, frequency=audio.sample_rate / 1000
        )
    return f"{_NAMES[audio.codec]} {layout}"


def describe(audio: AudioPlan, reencoded: bool = False) -> str:
    """What becomes of a track, as the "Disc" column says it: "copiée" for an AC-3 copied,
    "DTS-HD MA 5.1 copiée" for another sound copied, the sound it is encoded as otherwise, with
    its rate when the plan asks for one ("AC-3 5.1 384 kb/s"). ``reencoded``: the AC-3 was to be
    copied and is encoded again so that its volume can be set (since 1.3.0), which is said.
    """
    if audio.copy:
        if audio.codec == "ac3":
            return tr("copiée")
        return tr("{sound} copiée").format(sound=sound_name(audio))
    sound = sound_name(audio)
    if audio.bit_rate is not None:
        sound = tr("{sound} {rate} kb/s").format(sound=sound, rate=round(audio.bit_rate / 1000))
    if reencoded:
        return tr("{sound}, ré-encodée pour en régler le volume").format(sound=sound)
    return sound


def describe_briefly(audio: AudioPlan) -> str:
    """What becomes of a track, in as few words as the "Disc" column of the title panel can
    take (that pane is 310 px wide at its narrowest: a longer text takes its room from the "Track"
    column, or makes the table scroll): "copiée" for an AC-3 copied, the kind of sound for another
    one copied (a DTS or a TrueHD track is copied as it is: it keeps its layout), else the sound
    and its layout that the track is encoded as ("AC-3 stéréo", "LPCM 5.1"). What :func:`describe`
    says on top of
    it — the layout of a DTS track, the depth and the rate of an LPCM one — is in the tooltip of
    the cell, and in the sentence of the Android editor, whose rows have the room. The bit rate of
    an AC-3 track is a setting of the disc: this text never carries it. An AC-3 that is encoded
    again so that the volume of the disc can be set (since 1.3.0) says what any encoded track says
    ("AC-3 5.1": no longer "copiée"); the tooltip of the cell says why.
    """
    if audio.copy:
        return tr("copiée") if audio.codec == "ac3" else _NAMES[audio.codec]
    return f"{_NAMES[audio.codec]} {layout_name(audio.channels)}"


def changed_sound(
    audio: AudioPlan, stream: AudioStreamInfo | None, avchd: bool = False
) -> str | None:
    """Why a track that the plan keeps (a DTS, a TrueHD or an AC-3 copied, or an LPCM one) is no
    longer what the plan says it is, as the file reads now (``stream``: the stream the plan
    designates,
    ``None`` if the file has no such one): a sentence, or ``None`` if it is. The plan was made from
    an analysis that the file may have outlived; the writer asks before it encodes anything, for a
    track declared wrongly would only be found out when the disc is written. ``avchd`` (a DVD):
    the plan writes LPCM at 48 kHz at most, whatever the rate of the source.
    """
    if stream is None:
        return tr("elle n'existe plus dans le fichier")
    choice = keep_choice(stream, avchd)
    now: tuple[str, int, int, int | None]
    if audio.codec == "ac3":  # a copy (what is encoded is not checked)
        now = (stream.codec, stream.channels, stream.sample_rate, None)
    elif isinstance(choice, DtsChoice):
        now = (choice.codec, choice.channels, choice.rate, None)
    elif isinstance(choice, TrueHdChoice):
        now = ("truehd", choice.channels, choice.rate, None)
    elif isinstance(choice, LpcmChoice):
        rate = min(choice.rate, AVCHD_LPCM_RATE) if avchd else choice.rate
        now = ("lpcm", choice.channels, rate, choice.depth)
    else:
        now = ("", 0, 0, None)
    planned = (
        audio.codec,
        audio.channels,
        audio.sample_rate,
        audio.bit_depth if audio.codec == "lpcm" else None,
    )
    if now == planned:
        return None
    name = stream.profile if stream.codec == "dts" and stream.profile else stream.codec.upper()
    return tr("le fichier a changé depuis l'analyse : la piste est maintenant {found}").format(
        found=f"{name} {layout_name(stream.channels)} {stream.sample_rate / 1000:g} kHz"
    )
