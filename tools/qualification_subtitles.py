"""``--subtitle-look`` of the qualification tool: a disc whose subtitles have the look of 1.5.0.

``tools/make_qualification_disc.py`` builds a disc whose subtitles are drawn as every earlier disc
has them. With ``--subtitle-look low`` or ``--subtitle-look high`` the subtitles that BDStyler
draws have **a box behind the text** (experimental), **the thick outline** and **a low or a high
margin** (60 or 120 px from the bottom and the top of the picture), and the English track of the
movie, a text track of the video, is **yellow and larger** than the French one. The German track
of the movie is a PGS track of the video, which the disc copies: the project asks it to be yellow
too, and it must keep the pictures it has, which the plan says (since 1.5.0, **none of it tried on
a player yet**). The margin is one setting for the whole disc: two discs cover its two ends.

The software judge reads the written clip back with readers that share no code with the writing:
ffmpeg takes each subtitle track of the movie out of the clip as a ``.sup`` file, and
``bdmvkit.pgs.decode`` reads its objects and its palette. ``bdstyler.core.qualification_subtitles``
measures what the look changes in those pictures and judges them: the box, the thick outline, the
margin against the title safe area, the colour of the letters, the size, and the German track as
it was made. The plan must announce the box and the track that keeps its look. The sheet adds
checklist O of ``docs/QUALIFICATION.md``. The project is ``bdstyler.core.qualification``'s.
"""

from __future__ import annotations

import argparse
import struct
import tempfile
from collections import Counter
from pathlib import Path

from qualification_support import Check, QualificationError, run, tool

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import qualification as q
from bdstyler.core import qualification_subtitles as looks

#: Checklist of a disc made with ``--subtitle-look``, after the others.
START, END = "<!-- subtitle-look -->", "<!-- /subtitle-look -->"
#: The codes of the plan's warnings that this disc must carry (``Issue.code``), written out here
#: and not read from the plan (a test makes sure that they are the plan's): the box is
#: experimental, and a PGS track that is copied keeps its own look.
BOX_NOTE = "disc.subtitle_box_experimental"
IGNORED_NOTE = "title.subtitle_look_ignored"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--subtitle-look",
        choices=looks.KEYS,
        metavar="MARGIN",
        help="the subtitles with a box (experimental), the thick outline, a low or a high margin"
        f" ({', '.join(looks.KEYS)}) and a look of their own for the English track (not tried on a"
        " player); not with --copy, --music, --interlaced, --fields, --cadence, --keep-audio,"
        " --loudness or --video-format 720",
    )


def selected(args: argparse.Namespace) -> str | None:
    """The disc that is asked for (``low`` or ``high``), ``None`` for the usual one."""
    return str(args.subtitle_look) if args.subtitle_look else None


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--subtitle-look`` and another option cannot be asked together, else ``None``."""
    if selected(args) is None:
        return None
    asked = [
        f"--{name.replace('_', '-')}"
        for name in ("copy", "music", "interlaced", "fields", "keep_audio", "loudness")
        if getattr(args, name)
    ]
    if args.cadence:
        asked.append("--cadence")
    if args.video_format != "1080":
        asked.append(f"--video-format {args.video_format}")
    if asked:
        return (
            f"--subtitle-look does not go with {asked[0]}: the subtitles of this disc have a look"
            " of their own, and this disc must be tried alone."
        )
    return None


# --------------------------------------------------------------------------- #
# Reading the clip back
# --------------------------------------------------------------------------- #
def extract(clip: Path, pid: int, folder: Path) -> bytes:
    """The subtitle stream of ``clip`` with the PID ``pid``, as a ``.sup`` file that ffmpeg writes
    from the packets of the clip (copied as they are)."""
    out = folder / f"{clip.stem}-{pid:04x}.sup"
    run(
        [
            tool("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(clip),
            "-map", f"0:#0x{pid:04x}", "-c:s", "copy", "-f", "sup", str(out),
        ]
    )  # fmt: skip
    return out.read_bytes()


def read_track(clip: Path, pid: int, folder: Path) -> looks.Reading:
    """The pictures of one subtitle track of ``clip``; ``QualificationError`` says why not."""
    from bdmvkit import pgs as kit  # on demand, as the writer does: the tool checks for it first

    try:
        return looks.read(kit.decode(extract(clip, pid, folder)))
    except (AssertionError, struct.error, IndexError, OSError) as exc:  # a stream that is not one
        raise QualificationError(
            f"the subtitle stream 0x{pid:04x} of {clip.name} cannot be read: {exc!r}"
        ) from exc


def read_tracks(clip: Path) -> list[looks.Reading]:
    """The three subtitle tracks of the movie, in the order of ``looks.TRACKS``."""
    with tempfile.TemporaryDirectory() as folder:
        return [read_track(clip, pid, Path(folder)) for pid, _ in looks.TRACKS]


# --------------------------------------------------------------------------- #
# The checks
# --------------------------------------------------------------------------- #
def check_announced(plan: DiscPlan) -> Check:
    """The plan says what this disc asks of the subtitles: one warning that the box is
    experimental, one that the German track, a PGS track that is copied, keeps its look (it is the
    third track of the movie), and no other of the two kinds.
    """
    names = {title.source_id: title.name for title in plan.titles}
    found = Counter(
        (issue.code, names.get(issue.title_id or "", issue.title_id))
        for issue in plan.warnings
        if issue.code in (BOX_NOTE, IGNORED_NOTE)
    )
    wanted = {(BOX_NOTE, None): 1, (IGNORED_NOTE, q.FILM_NAME): 1}
    third = f" {looks.GERMAN + 1} "  # the number of the German track in the sentence
    kept = [i for i in plan.warnings if i.code == IGNORED_NOTE and third in i.message]
    return Check(
        "the plan announces the box (experimental) and the track that keeps its look",
        dict(found) == wanted and len(kept) == 1,
        ", ".join(f"{code}{f' ({name})' if name else ''}: {n}" for (code, name), n in found.items())
        or "no warning",
    )


def checks(plan: DiscPlan, clip: Path, key: str) -> list[Check]:
    """Every judge of the look that this disc adds: the pictures of the three tracks of the movie
    read back from ``clip``, and the plan's warnings.
    """
    try:
        tracks = read_tracks(clip)
    except QualificationError as exc:
        found = [Check("the subtitle tracks of the movie are read back", False, str(exc))]
    else:
        counts = ", ".join(
            f"{name} {len(track.shots)}"
            for (_, name), track in zip(looks.TRACKS, tracks, strict=True)
        )
        found = [Check("the subtitle tracks of the movie are read back (pictures)", True, counts)]
        found += [Check(*v) for v in looks.judge(*tracks, looks.look_of(key))]
    return [*found, check_announced(plan)]


def banner(key: str) -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--subtitle-look``."""
    gap = looks.look_of(key).gap
    return [
        f"> **Look of the subtitles** (`--subtitle-look {key}`, since 1.5.0, not tried on a player"
        " yet): the subtitles that BDStyler draws have a **box** behind the text (experimental),"
        f" **the thick outline** and **the {key} margin** ({gap} px from the bottom and from the"
        " top of the picture). Track 2 of the movie (EN) is **yellow and larger**; track 3 (DE, a"
        " PGS track of the video) was asked to be yellow too, and keeps the look it has, which the"
        " plan says. The bonus has the box, the outline and the margin too, in white — checklist O"
        " at the end.",
        "",
    ]
