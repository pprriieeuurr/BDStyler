"""``--loudness`` of the qualification tool: a disc whose sounds sit at very different levels.

``tools/make_qualification_disc.py`` builds a disc whose sounds all sit at the level of ffmpeg's
test tones. With ``--loudness`` the sounds are made at levels of their own, far apart (the French
track of the movie about -35 LUFS, the English 5.1 track about -30, the bonus about -20, the music
of the main menu about -12: ``bdstyler.core.qualification_loudness``), and the project has the
setting that brings every sound it encodes to one level on (``normalize_loudness``, since 1.3.0,
**not tried on a player yet**). The AC-3 tracks that a disc normally copies (the French track of the
movie, the bonus) are then encoded again, and the plan says so.

The software judges read the written disc back with a meter that shares no code with the writer:
ffmpeg's ``ebur128`` filter, called from here and read with a pattern of its own, against a target
written out here (-23 LUFS; a test makes sure that it is the writer's). They check that the sources
really were at different levels (or the other checks would prove nothing), that **every sound of
every clip** — the movie's two, the bonus's, the music of the main menu — is within a LU of the
target with its true peak under -1 dBFS, that the plan announced each AC-3 track that it encodes
again, and that no sound ends before its picture. The sheet adds checklist N of
``docs/QUALIFICATION.md``. The project is ``bdstyler.core.qualification``'s.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NamedTuple

from qualification_support import Check, QualificationError, run, sine, tool

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import qualification as q
from bdstyler.core.qualification_loudness import LOUDNESS_LEVELS

#: Checklist of a disc made with ``--loudness``, after the others.
START, END = "<!-- loudness -->", "<!-- /loudness -->"
#: The level (LUFS) that a written sound must be at, written out here and not read from the
#: writer's (``bdstyler.bdmv.loudness``: a test makes sure that it is the same number), how far
#: from it it may be (LU: the AC-3 encoder adds a few tenths, the meter has its own), and the
#: highest true peak (dBFS) that it may reach (the writer keeps -2).
TARGET = -23.0
TOLERANCE = 1.0
PEAK_CEILING = -1.0
#: How far the loudest source must be from the quietest (LU): less, and a disc written without
#: the setting would pass the checks of the levels, which would then prove nothing.
SPREAD = 10.0
#: How long a sound is measured to find the gain that gives it its level (s): ten of its beeps.
MEASURED_S = 10
#: The shortest that a sound may be, next to its picture (s): an AC-3 frame is 32 ms, a picture 42,
#: and the first picture of a video that starts after its sound is held from the start of the clip,
#: which makes the picture up to half a picture longer than in its source.
LENGTH_MARGIN = 0.15
#: PID of the first sound of a clip; the next ones follow.
FIRST_SOUND = 0x1100
#: Code of the warning that announces an AC-3 track encoded again to set its volume.
ANNOUNCED = "title.audio_reencoded_loudness"
#: What a clip is: ffprobe's name for the picture and the sound.
VIDEO, AUDIO = "video", "audio"

#: What ``ebur128`` prints when the stream ends: ``I:  -23.0 LUFS``, ``LRA:  4.1 LU``,
#: ``Peak:  -9.8 dBFS`` (the true peak, with ``peak=true``), "-inf" for what is silent.
_NUMBER = r"(-?\d+(?:\.\d+)?|-?inf)"
_PATTERNS = tuple(
    re.compile(rf"^\s*{label}:\s+{_NUMBER} {unit}", re.MULTILINE)
    for label, unit in (("I", "LUFS"), ("LRA", "LU"), ("Peak", "dBFS"))
)


class Reading(NamedTuple):
    """What the meter reads in a sound: integrated loudness (LUFS), range (LU), true peak (dBFS)."""

    integrated: float
    lra: float
    peak: float

    @property
    def text(self) -> str:
        return f"I {self.integrated:.1f} LUFS, LRA {self.lra:.1f} LU, peak {self.peak:.1f} dBFS"


class Gains(NamedTuple):
    """The gain (dB) that gives each sound that the tool makes its level; ``None``: none."""

    film_french: float | None
    film_english: float | None
    bonus: float | None
    music: float | None


#: The sounds as every other qualification disc has them.
NO_GAINS = Gains(None, None, None, None)

Meter = Callable[[Sequence[str]], Reading]


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--loudness",
        action="store_true",
        help="the sounds at very different levels, and the setting that brings them to one level"
        " on (the AC-3 tracks that are copied are encoded again; not tried on a player); not with"
        " --copy, --music, --interlaced, --fields, --cadence, --keep-audio or --video-format 720",
    )


def selected(args: argparse.Namespace) -> bool:
    return bool(args.loudness)


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--loudness`` and another option cannot be asked together, else ``None``."""
    if not selected(args):
        return None
    asked = [
        f"--{name.replace('_', '-')}"
        for name in ("copy", "music", "interlaced", "fields", "keep_audio")
        if getattr(args, name)
    ]
    if args.cadence:
        asked.append("--cadence")
    if args.video_format != "1080":
        asked.append(f"--video-format {args.video_format}")
    if asked:
        return (
            f"--loudness does not go with {asked[0]}: the sounds of this disc, its music"
            " included, are made at levels of their own, and this disc must be tried alone."
        )
    return None


def require_filters() -> None:
    """Stops with a sentence if ffmpeg cannot measure a sound (the writer needs the same filter)."""
    listing = run([tool("ffmpeg"), "-hide_banner", "-filters"])
    if re.search(r"\bebur128\b", listing) is None:
        raise QualificationError(
            "ffmpeg must have the ebur128 filter to measure the sound of --loudness: use another"
            " build."
        )


# --------------------------------------------------------------------------- #
# The meter
# --------------------------------------------------------------------------- #
def parse_summary(stderr: str) -> Reading | None:
    """The reading in what ffmpeg wrote, from the last summary of ``ebur128``; ``None`` if there
    is none, or it lacks a number.
    """
    _, found_summary, summary = stderr.rpartition("Summary:")
    if not found_summary:
        return None
    found = [pattern.search(summary) for pattern in _PATTERNS]
    if not all(found):
        return None
    return Reading(*(float(match.group(1)) for match in found if match))


def meter(source: Sequence[str]) -> Reading:
    """The loudness of the sound that ffmpeg is given: its ``-i`` (and ``-map``) arguments."""
    done = subprocess.run(
        [
            tool("ffmpeg"), "-hide_banner", "-nostdin", "-v", "info", *source,
            "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-",
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900,
        check=False,
    )  # fmt: skip
    if done.returncode != 0:
        raise QualificationError(f"ffmpeg cannot read the sound: {done.stderr.strip()[-300:]}")
    reading = parse_summary(done.stderr)
    if reading is None:
        raise QualificationError("the ebur128 filter of ffmpeg gave no summary")
    return reading


def clip_sound(clip: Path, pid: int) -> list[str]:
    """What ffmpeg is given to read the sound of ``clip`` that has the PID ``pid``."""
    return ["-i", str(clip), "-map", f"0:#0x{pid:04x}"]


def source_sound(path: Path, track: int) -> list[str]:
    """What ffmpeg is given to read the sound number ``track`` (from 0) of a source."""
    return ["-i", str(path), "-map", f"0:a:{track}"]


# --------------------------------------------------------------------------- #
# The media
# --------------------------------------------------------------------------- #
def gains(measure: Meter = meter) -> Gains:
    """The gain that brings each sound that the tool makes to its level: the sine of each is
    measured (ten seconds of it, for the beeps) and what is missing to the level is the gain. The
    music is three notes then a silence, which the meter does not count: one note stands for it.
    """

    def gain(source: list[str], lufs: float) -> float:
        return round(lufs - measure(source).integrated, 2)

    levels = LOUDNESS_LEVELS
    return Gains(
        film_french=gain(sine(q.FILM_FRENCH_TONE, MEASURED_S), levels.film_french),
        film_english=gain(sine(q.FILM_ENGLISH_TONE, MEASURED_S, beeps=True), levels.film_english),
        bonus=gain(sine(q.BONUS_TONE, MEASURED_S), levels.bonus),
        music=gain(sine(q.MUSIC_NOTES[1], MEASURED_S), levels.music),
    )


# --------------------------------------------------------------------------- #
# What the disc must hold
# --------------------------------------------------------------------------- #
class Sounds(NamedTuple):
    """The sounds of a clip of the disc: its file, the title or menu it is, their PIDs."""

    clip: str
    name: str
    pids: tuple[int, ...]


def sounds_of(plan: DiscPlan) -> list[Sounds]:
    """The clips of the disc that hold sound: the titles' (one sound per track, on the PID of its
    rank), then the menus' that play a music (one). The clips of the menus follow those of the
    titles, in order.
    """
    found = [
        Sounds(
            f"{number:05d}.m2ts",
            title.name,
            tuple(FIRST_SOUND + k for k in range(len(title.audio))),
        )
        for number, title in enumerate(plan.titles, 1)
    ]
    found += [
        Sounds(f"{number:05d}.m2ts", menu.name, (FIRST_SOUND,))
        for number, menu in enumerate(plan.menus, len(plan.titles) + 1)
        if menu.music is not None
    ]
    return found


# --------------------------------------------------------------------------- #
# The checks
# --------------------------------------------------------------------------- #
def level_check(name: str, reading: Reading | None, why: str = "") -> Check:
    """One sound: within ``TOLERANCE`` of ``TARGET``, its true peak at most ``PEAK_CEILING``;
    ``reading`` ``None``: it could not be read (``why``), which fails.
    """
    if reading is None:
        return Check(name, False, why or "no reading")
    ok = abs(reading.integrated - TARGET) <= TOLERANCE and reading.peak <= PEAK_CEILING
    return Check(name, ok, reading.text)


def check_levels(plan: DiscPlan, stream_dir: Path, measure: Meter = meter) -> list[Check]:
    """Every sound of every clip, read back: a check for each, which a clip that lacks one fails
    (and does not stop the others).
    """
    checks = []
    for sounds in sounds_of(plan):
        for position, pid in enumerate(sounds.pids, 1):
            name = (
                f"{sounds.clip} ({sounds.name}): sound {position} (PID 0x{pid:04x}) at"
                f" {TARGET:g} LUFS ±{TOLERANCE:g}, true peak under {PEAK_CEILING:g} dBFS"
            )
            try:
                reading, why = measure(clip_sound(stream_dir / sounds.clip, pid)), ""
            except QualificationError as exc:
                reading, why = None, str(exc)
            checks.append(level_check(name, reading, why))
    return checks


def check_sources(sources: Sequence[tuple[str, list[str]]], measure: Meter = meter) -> Check:
    """The sounds that the tool made are at different levels (at least ``SPREAD`` LU apart), or
    the checks of the levels would pass on a disc that was not touched.
    """
    readings: list[tuple[str, float]] = []
    try:
        readings = [(name, measure(source).integrated) for name, source in sources]
    except QualificationError as exc:
        return Check("the sources are at very different levels", False, str(exc))
    spread = max(level for _, level in readings) - min(level for _, level in readings)
    detail = ", ".join(f"{name} {level:.1f}" for name, level in readings)
    return Check(
        f"the sources are at very different levels ({SPREAD:g} LU apart at least)",
        spread >= SPREAD,
        f"{detail}: {spread:.1f} LU apart",
    )


def check_announced(plan: DiscPlan) -> Check:
    """The plan says, for each AC-3 track that a disc would copy and that this one encodes again
    (the French track of the movie, the bonus's), that it does: one warning for each, none for the
    others (the English track of the movie was always converted).
    """
    names = {title.source_id: title.name for title in plan.titles}
    found = Counter(
        names.get(issue.title_id or "", issue.title_id)
        for issue in plan.warnings
        if issue.code == ANNOUNCED
    )
    wanted = {q.FILM_NAME: 1, q.BONUS_NAME: 1}
    return Check(
        "the AC-3 tracks that are encoded again are announced by the plan",
        dict(found) == wanted,
        ", ".join(f"{name}: {count}" for name, count in found.items()) or "no warning",
    )


def durations(clip: Path) -> dict[str, tuple[str, float]]:
    """The length (s) of each stream of a clip, with its kind, by PID (ffprobe's estimate)."""
    output = run(
        [
            tool("ffprobe"), "-v", "error", "-show_entries", "stream=id,codec_type,duration",
            "-of", "json", str(clip),
        ]
    )  # fmt: skip
    found: dict[str, tuple[str, float]] = {}
    for stream in json.loads(output).get("streams", []):
        pid = str(stream.get("id"))
        try:
            found[pid] = (str(stream.get("codec_type")), float(stream["duration"]))
        except (KeyError, ValueError):  # a length that ffprobe does not give
            continue
    found.pop("0x1fff", None)  # the "phantom" stream that ffprobe sometimes adds
    return found


def check_lengths(
    plan: DiscPlan,
    stream_dir: Path,
    lengths: Callable[[Path], dict[str, tuple[str, float]]] = durations,
) -> list[Check]:
    """No sound ends before the picture of its clip (a gain must not cut or shift a sound)."""
    checks = []
    for sounds in sounds_of(plan):
        name = f"{sounds.clip} ({sounds.name}): no sound shorter than the picture"
        try:
            found = lengths(stream_dir / sounds.clip)
        except QualificationError as exc:
            checks.append(Check(name, False, str(exc)))
            continue
        pictures = [length for kind, length in found.values() if kind == VIDEO]
        heard = [found.get(f"0x{pid:04x}") for pid in sounds.pids]
        if not pictures or None in heard:
            checks.append(Check(name, False, "a stream is missing: " + ", ".join(sorted(found))))
            continue
        picture = max(pictures)
        sound = [item[1] for item in heard if item is not None]
        checks.append(
            Check(
                name,
                all(length >= picture - LENGTH_MARGIN for length in sound),
                f"picture {picture:.2f} s; sound "
                + ", ".join(f"{length:.2f} s" for length in sound),
            )
        )
    return checks


def checks(plan: DiscPlan, stream_dir: Path, sources: q.QualificationSources) -> list[Check]:
    """Every judge of the loudness that this disc adds."""
    assert sources.music is not None  # the disc of --loudness has its music
    sounds = [
        ("film French", source_sound(sources.film, 0)),
        ("film English", source_sound(sources.film, 1)),
        ("bonus", source_sound(sources.bonus, 0)),
        ("music", source_sound(sources.music, 0)),
    ]
    return [
        check_sources(sounds),
        *check_levels(plan, stream_dir),
        check_announced(plan),
        *check_lengths(plan, stream_dir),
    ]


def banner() -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--loudness``."""
    return [
        "> **Normalised volume** (`--loudness`, not tried on a player yet): the sounds of the disc"
        " were made at very different levels (the movie's French track about -35 LUFS, its English"
        " 5.1 about -30, the bonus about -20, the music of the main menu about -12) and BDStyler"
        " brought each one it encodes to -23 LUFS, the two AC-3 tracks that it copies otherwise"
        " included, which it announced — checklist N at the end.",
        "",
    ]
