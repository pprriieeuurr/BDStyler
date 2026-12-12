"""What the qualification tool and its variants share: the error, the result of a check, the
external tools (ffmpeg, ffprobe), the lavfi graph of a test picture, the streams of a clip and
what ``idet`` makes of its pictures.

``tools/make_qualification_disc.py`` is the entry point; ``tools/qualification_cadence.py`` is its
variant for the 25 and 29.97 frames per second discs, ``tools/qualification_loudness.py`` the one
for the disc whose sounds sit at different levels, and there are others. All import this
module, which imports none of them (a script run as ``__main__`` must not be imported a second
time by its own helpers). No Qt here.
"""

from __future__ import annotations

import itertools
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from bdstyler.core import qualification as q

#: Rate of the discs at 23.976 frames per second (ffmpeg's text).
FPS = "24000/1001"
#: The white bar that crosses the picture of the sources that move: size and speed (px, px/s).
BAR_WIDTH, BAR_HEIGHT, BAR_SPEED = 160, 600, 720


class QualificationError(RuntimeError):
    """The tool cannot go on; the message says why."""


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


# --------------------------------------------------------------------------- #
# External tools
# --------------------------------------------------------------------------- #
def tool(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise QualificationError(f"{name} cannot be found in the PATH.")
    return path


def run(command: list[str], *, cwd: Path | None = None, timeout: float = 1800) -> str:
    done = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, check=False,
    )  # fmt: skip
    if done.returncode != 0:
        raise QualificationError(f"{Path(command[0]).name} failed: {done.stderr.strip()[-600:]}")
    return done.stdout


# --------------------------------------------------------------------------- #
# Test media
# --------------------------------------------------------------------------- #
def drawtext(textfile: str, size: int, x: str, y: str, enable: str | None = None) -> str:
    """``drawtext`` filter (font and text read from files: no tricky escaping)."""
    options = [
        "fontfile=police.ttf", f"textfile={textfile}", f"fontsize={size}", "fontcolor=white",
        "box=1", "boxcolor=black@0.65", "boxborderw=18", f"x={x}", f"y={y}",
    ]  # fmt: skip
    if enable is not None:
        options.append(f"enable='{enable}'")
    return "drawtext=" + ":".join(options)


def picture(
    folder: Path,
    source: str,
    seconds: int,
    heading: str,
    chapters: tuple[int, ...],
    key: str,
    rate: str = FPS,
    size: tuple[int, int] = (1920, 1080),
) -> str:
    """lavfi graph of a test picture: test pattern, title, current chapter, elapsed time. The
    letters and their margins are those of a 1920-pixel picture, scaled to its ``size``.
    """
    unit = size[0] / 1920
    (folder / f"{key}_titre.txt").write_text(heading, encoding="utf-8")
    (folder / "temps.txt").write_text("Temps %{pts:hms}", encoding="utf-8")
    layers = [
        f"{source}=size={size[0]}x{size[1]}:rate={rate}:duration={seconds}",
        drawtext(
            f"{key}_titre.txt", round(52 * unit), str(round(60 * unit)), str(round(50 * unit))
        ),
        drawtext(
            "temps.txt", round(52 * unit), f"w-text_w-{round(60 * unit)}", str(round(50 * unit))
        ),
    ]
    bounds = [*chapters, seconds]
    for number, (start, end) in enumerate(itertools.pairwise(bounds), 1):
        name = f"{key}_chapitre{number}.txt"
        (folder / name).write_text(
            f"CHAPITRE {number} / {len(chapters)}\nDébut attendu : {q.clock(start)}",
            encoding="utf-8",
        )
        layers.append(
            drawtext(
                name, round(96 * unit), "(w-text_w)/2", f"(h-text_h)/2-{round(80 * unit)}",
                f"between(t,{start},{end})",
            )
        )  # fmt: skip
    return ",".join(layers)


def sine(
    frequency: int, seconds: int, *, beeps: bool = False, gain_db: float | None = None
) -> list[str]:
    """The input of ffmpeg that makes a sine; ``gain_db``: made louder or quieter by that much
    (``--loudness`` gives each sound the level of its own).
    """
    beep = ":beep_factor=2" if beeps else ""
    louder = "" if gain_db is None else f",volume={gain_db:.2f}dB"
    graph = f"sine=frequency={frequency}{beep}:sample_rate=48000:duration={seconds}{louder}"
    return ["-f", "lavfi", "-i", graph]


# --------------------------------------------------------------------------- #
# Reading a clip back
# --------------------------------------------------------------------------- #
def streams(path: Path) -> list[dict[str, object]]:
    output = run(
        [
            tool("ffprobe"), "-v", "error", "-show_entries",
            "stream=index,id,codec_name,profile,level,width,height,channels,bit_rate"
            ",r_frame_rate,field_order:stream_tags=language",
            "-of", "json", str(path),
        ]
    )  # fmt: skip
    found = json.loads(output).get("streams", [])
    # ffprobe sometimes shows a "phantom" 0x1FFF stream outside the program: drop it
    return [s for s in found if s.get("id") != "0x1fff"]


#: One report of ``idet``: ffmpeg 6 writes two for a clip, the first one (the graph set up while
#: the streams are probed) all zeros, so the counts of all the reports are added.
_IDET = re.compile(r"Multi frame detection:\s+TFF:\s*(\d+)\s+BFF:\s*(\d+)\s+Progressive:\s*(\d+)")


def idet(clip: Path) -> tuple[int, int, int]:
    """How many pictures of ``clip`` ffmpeg's ``idet`` takes for two fields of different times, the
    top one first (TFF: a comb on a moving picture), for the same with the bottom one first
    (BFF), and for whole pictures (progressive).
    """
    done = subprocess.run(
        [tool("ffmpeg"), "-hide_banner", "-nostdin", "-i", str(clip), "-vf", "idet", "-an",
         "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900,
        check=False,
    )  # fmt: skip
    found = [tuple(map(int, report)) for report in _IDET.findall(done.stderr)]
    tff, bff, progressive = (sum(report[k] for report in found) for k in range(3))
    return tff, bff, progressive
