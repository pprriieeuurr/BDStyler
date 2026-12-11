"""``--keep-audio`` of the qualification tool: a disc whose movie keeps two sounds as they are.

``tools/make_qualification_disc.py`` builds a disc whose movie has two sound tracks, both AC-3 on
the disc (one copied, one converted). With ``--keep-audio`` the movie has **two more**, 5.1 both:
a **DTS** that the disc copies and a lossless track that the disc writes as **LPCM** (24 bits,
48 kHz) instead of converting it to AC-3 (experimental, **not tried on a player yet**: no disc that
a player has played holds either). The two tracks carry the same six tones, one in each channel,
one after the other (``SLOT`` seconds each: front left, front right, center, LFE, rear left, rear
right), so that a channel that moves, a missing one or a mute track is heard — and found by the
checks, which decode the clip and listen to each slot.

The software judges read the written disc back with readers that share no code with the writing:
ffprobe (the codecs, the channels, the rates and the depth of the four sound tracks of the movie),
the decoder of ffmpeg (which channel carries which tone), libbluray (the tracks it lists) and the
judge of ``bdstyler.diagnostics`` that reads the coding type of each track in the PMT, the clip
information and the PlayList. The sheet adds checklist M of ``docs/QUALIFICATION.md``. The project
is ``bdstyler.core.qualification``'s; the helpers shared with the main script are
``tools/qualification_support.py``'s.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from array import array
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path

from qualification_support import Check, QualificationError, run, tool

from bdstyler.core import qualification as q
from bdstyler.diagnostics import semantics

#: Checklist of a disc made with ``--keep-audio``, after the others.
START, END = "<!-- keep-audio -->", "<!-- /keep-audio -->"
#: The tones of the six channels (Hz), each on its own for ``SLOT`` seconds, then again.
TONES = q.KEEP_AUDIO_TONES
SLOT = q.KEEP_AUDIO_SLOT_S
CYCLE = SLOT * len(TONES)
RATE = 48_000
#: The channels in the order of the 5.1 layout of ffmpeg, which the tones follow.
CHANNELS = ("front left", "front right", "center", "LFE", "rear left", "rear right")
#: The sound tracks of the movie's clip, in the order of their PIDs: codec, channels, PID.
SOUNDS = (
    ("ac3", 2, "0x1100"),
    ("ac3", 6, "0x1101"),
    ("dts", 6, "0x1102"),
    ("pcm_bluray", 6, "0x1103"),
)
#: Positions (from 0) of the DTS and of the LPCM track among the sound tracks of the clip, and
#: how each is called in the checks.
DTS, LPCM = q.KEPT_AUDIO
KINDS = {DTS: "DTS", LPCM: "LPCM"}
#: Languages that the PlayList of the movie declares: four audio tracks, then three subtitles.
FILM_LANGUAGES = ["fre", "eng", "fre", "eng", "fre", "eng", "ger"]
#: Titles that the two tracks carry in the movie.
TITLES = ("Français DTS 5.1 · six tons", "English lossless 5.1 · six tones")
#: ffmpeg's encoders that the sound of the disc needs: the DTS one (not in every build), the
#: LPCM one of the Blu-ray, and the lossless one of the source.
ENCODERS = ("dca", "pcm_bluray", "flac")
#: Level at which a slot is heard in its channel (the tone is 0.35 RMS; the LFE of a DTS track
#: comes out much weaker, about 0.15 with the build of ffmpeg that was tried), the most that the
#: five other channels may reach, and how far from its tone (Hz) the frequency heard may be.
HEARD, SILENT, OFF_BY = 0.05, 0.04, 2.0
#: Level that tells the tones have started (the first sample above it starts the first slot).
ONSET = 0.03
#: The text that the checks of the judge on the sound tracks of a movie share.
SOUND_CHECKS = ": sound tracks ("


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--keep-audio",
        action="store_true",
        help="two more sound tracks in the movie, a DTS 5.1 and a lossless 5.1 that the disc"
        " keeps (DTS copied, LPCM written; experimental, not tried on a player); not with"
        " --copy, --music, --interlaced, --fields, --cadence or --video-format 720",
    )


def selected(args: argparse.Namespace) -> bool:
    return bool(args.keep_audio)


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--keep-audio`` and another option cannot be asked together, else ``None``."""
    if not selected(args):
        return None
    asked = [
        f"--{name}" for name in ("copy", "music", "interlaced", "fields") if getattr(args, name)
    ]
    if args.cadence:
        asked.append("--cadence")
    if args.video_format != "1080":
        asked.append(f"--video-format {args.video_format}")
    if asked:
        return (
            f"--keep-audio does not go with {asked[0]}: the movie has two more sound tracks, and"
            " this disc must be tried alone."
        )
    return None


def require_encoders() -> None:
    """Stops with a sentence if ffmpeg cannot make the sound of the disc (many builds have no DTS
    encoder).
    """
    listing = run([tool("ffmpeg"), "-hide_banner", "-encoders"])
    for name in ENCODERS:
        if re.search(rf"^\s*A\S*\s+{name}\s", listing, re.MULTILINE) is None:
            raise QualificationError(
                f"ffmpeg must have the {name} encoder to make the sound of --keep-audio"
                " (a DTS 5.1 and a lossless 5.1 track): use another build."
            )


# --------------------------------------------------------------------------- #
# The media
# --------------------------------------------------------------------------- #
def six_tones(seconds: int) -> str:
    """lavfi graph of a 5.1 sound whose six channels carry their tone one after the other: a sine
    of 0.5, gated to its slot, in each channel of the layout (the expression is quoted: it holds
    commas).
    """
    gated = [
        f"0.5*sin(2*PI*{hertz}*t)*gte(mod(t,{CYCLE}),{k * SLOT})"
        f"*lt(mod(t,{CYCLE}),{(k + 1) * SLOT})"
        for k, hertz in enumerate(TONES)
    ]
    return f"aevalsrc='{'|'.join(gated)}':s={RATE}:d={seconds}:c=5.1(side)"


def film_arguments(seconds: int, first_input: int) -> tuple[list[str], list[str], list[str]]:
    """What the movie's command of ffmpeg gets more: the inputs (one sound, the number
    ``first_input``), the maps (it feeds both tracks, which come after the two others) and the
    options of the output (the DTS encoder, the lossless one at 24 bits, languages and titles).
    """
    inputs = ["-f", "lavfi", "-i", six_tones(seconds)]
    maps = ["-map", f"{first_input}:a", "-map", f"{first_input}:a"]
    options = [
        "-c:a:2", "dca", "-strict", "-2",
        "-c:a:3", "flac", "-sample_fmt:a:3", "s32", "-bits_per_raw_sample:a:3", "24",
        "-metadata:s:a:2", "language=fre", "-metadata:s:a:2", f"title={TITLES[0]}",
        "-metadata:s:a:3", "language=eng", "-metadata:s:a:3", f"title={TITLES[1]}",
    ]  # fmt: skip
    return inputs, maps, options


# --------------------------------------------------------------------------- #
# The clip: what its sound tracks are
# --------------------------------------------------------------------------- #
def sound_tracks(clip: Path) -> list[dict[str, object]]:
    """The sound tracks of a clip, by PID (ffprobe)."""
    output = run(
        [
            tool("ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries",
            "stream=id,codec_name,profile,channels,sample_rate,sample_fmt,bits_per_raw_sample",
            "-of", "json", str(clip),
        ]
    )  # fmt: skip
    found: list[dict[str, object]] = json.loads(output).get("streams", [])
    return sorted(found, key=lambda stream: str(stream.get("id")))


def depth_of(stream: dict[str, object]) -> str | None:
    """The bits of a sample of a sound track, as ffprobe says them: the depth of the original for
    24 bits, the format of the samples for 16 (it gives no depth then).
    """
    raw = stream.get("bits_per_raw_sample")
    if raw not in (None, "N/A"):
        return str(raw)
    return {"s16": "16", "s32": "32"}.get(str(stream.get("sample_fmt")))


def check_tracks(clip: Path) -> list[Check]:
    """The four sound tracks: which codec, how many channels, on which PID; then the rate of the
    DTS and the rate and depth of the LPCM, which the plan and the disc must agree on.
    """
    found = sound_tracks(clip)
    kinds = [(s.get("codec_name"), int(str(s.get("channels") or 0)), s.get("id")) for s in found]
    checks = [
        Check(
            f"{clip.name}: sound tracks (codec, channels, PID)",
            kinds == list(SOUNDS),
            ", ".join(f"{codec} {channels} {pid}" for codec, channels, pid in kinds) or "none",
        )
    ]
    dts, lpcm = (found[position] if position < len(found) else {} for position in (DTS, LPCM))
    sound = (
        dts.get("profile"), dts.get("sample_rate"), lpcm.get("sample_rate"), depth_of(lpcm),
    )  # fmt: skip
    checks.append(
        Check(
            f"{clip.name}: the DTS track at 48 kHz, the LPCM track at 48 kHz and 24 bits",
            sound == ("DTS", "48000", "48000", "24"),
            f"DTS: profile {sound[0]}, {sound[1]} Hz; LPCM: {sound[2]} Hz, {sound[3]} bits",
        )
    )
    return checks


# --------------------------------------------------------------------------- #
# The clip: what is heard
# --------------------------------------------------------------------------- #
def decode(clip: Path, track: int) -> array[float]:
    """The first ``CYCLE`` seconds (and a little more) of the sound track number ``track`` of a
    clip, decoded by ffmpeg to 32-bit floats: the six channels one after the other.
    """
    done = subprocess.run(
        [
            tool("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-i", str(clip),
            "-map", f"0:a:{track}", "-t", str(CYCLE + 3), "-f", "f32le", "-",
        ],
        capture_output=True, timeout=300, check=False,
    )  # fmt: skip
    if done.returncode != 0:
        raise QualificationError(f"ffmpeg cannot decode the sound track {track + 1} of {clip.name}")
    samples: array[float] = array("f")
    samples.frombytes(done.stdout[: len(done.stdout) // 4 * 4])
    if sys.byteorder == "big":
        samples.byteswap()
    return samples


def measure(
    samples: Sequence[float], channels: int = len(TONES)
) -> list[list[tuple[float, float]]]:
    """For each slot, for each channel: the level (RMS) and the frequency (Hz, from the zero
    crossings) heard in the middle of the slot, 0.25 s away from both ends. The first slot starts
    at the first sample that is heard, so that a delay at the start of the clip does not matter.
    Empty if no sound is heard, or too little of it.
    """
    start = next((i for i, x in enumerate(samples) if abs(x) > ONSET), None)
    if start is None:
        return []
    first = start // channels  # in whole instants
    slots: list[list[tuple[float, float]]] = []
    for k in range(len(TONES)):
        low = first + round((k * SLOT + 0.25) * RATE)
        high = first + round(((k + 1) * SLOT - 0.25) * RATE)
        if high * channels > len(samples):
            return []
        slot: list[tuple[float, float]] = []
        for channel in range(channels):
            part = samples[low * channels + channel : high * channels : channels]
            level = (sum(x * x for x in part) / len(part)) ** 0.5
            crossings = sum((x < 0) != (y < 0) for x, y in pairwise(part))
            slot.append((level, crossings / 2 / ((high - low) / RATE)))
        slots.append(slot)
    return slots


def judge_slots(slots: list[list[tuple[float, float]]]) -> tuple[bool, str]:
    """Is slot ``k`` heard in channel ``k`` alone, at the frequency of its tone? The detail says
    what each channel carries, or what was heard where it is not right.
    """
    if len(slots) != len(TONES):
        return False, "no sound heard, or less than six slots of it"
    right, wrong = [], []
    for k, slot in enumerate(slots):
        level, hertz = slot[k]
        others = max(other for c, (other, _) in enumerate(slot) if c != k)
        if level >= HEARD and others <= SILENT and abs(hertz - TONES[k]) <= OFF_BY:
            right.append(f"{CHANNELS[k]} {hertz:.0f} Hz")
        else:
            wrong.append(
                f"slot {k + 1} ({CHANNELS[k]}, {TONES[k]} Hz): {level:.2f} at {hertz:.0f} Hz,"
                f" the other channels up to {others:.2f}"
            )
    return not wrong, "; ".join(wrong) if wrong else ", ".join(right)


def check_tones(clip: Path) -> list[Check]:
    """Each of the two tracks, listened to: its six tones, each in its own channel."""
    checks = []
    for track, kind in KINDS.items():
        try:
            ok, detail = judge_slots(measure(decode(clip, track)))
        except QualificationError as exc:  # a clip without that track: the check fails
            ok, detail = False, str(exc)
        checks.append(
            Check(
                f"{clip.name}: sound track {track + 1} ({kind}): the six tones, each in its own"
                f" channel (decoded by ffmpeg)",
                ok,
                detail,
            )
        )
    return checks


# --------------------------------------------------------------------------- #
# The disc: libbluray and the judge of the coding types
# --------------------------------------------------------------------------- #
def check_libbluray(target: Path) -> Check:
    """libbluray lists the DTS track and the LPCM track of the movie (``ffprobe bluray:``)."""
    done = subprocess.run(
        [
            tool("ffprobe"), "-v", "error", "-playlist", "1", "-show_entries",
            "stream=id,codec_name", "-of", "json", f"bluray:{target}",
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
    )  # fmt: skip
    found = json.loads(done.stdout or "{}").get("streams", []) if done.returncode == 0 else []
    codecs = [s.get("codec_name") for s in found if s.get("id") != "0x1fff"]
    return Check(
        f"libbluray ({target.name}): the DTS and the LPCM track of the movie",
        codecs.count("dts") == 1 and codecs.count("pcm_bluray") == 1,
        ", ".join(map(str, codecs)) or "none",
    )


def check_judged(judged: Sequence[semantics.Check]) -> Check:
    """What the judge of ``bdstyler.diagnostics`` found about the sound tracks, among its checks:
    the coding type and the attributes of each, in the PlayList, in the clip information and in
    the PMT.
    """
    sounds = [check for check in judged if SOUND_CHECKS in check.text]
    failed = semantics.failures(sounds)
    return Check(
        "sound tracks: coding type and attributes of each, in the PlayList, the clip information"
        " and the PMT (independent judge)",
        bool(sounds) and not failed,
        "; ".join([f"{len(sounds) - len(failed)} checks out of {len(sounds)}", *failed[:3]]),
    )


def checks(film_clip: Path) -> list[Check]:
    """Every judge of the sound that this disc adds, for the clip of the movie."""
    return [*check_tracks(film_clip), *check_tones(film_clip)]


def banner() -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--keep-audio``."""
    return [
        "> **Original sound kept** (`--keep-audio`, experimental, not tried on a player yet): the"
        " movie has two more sound tracks, a DTS 5.1 that the disc copies and a lossless 5.1 that"
        " it writes as LPCM (24 bits, 48 kHz), each carrying six tones, one in each channel —"
        " checklist M at the end.",
        "",
    ]
