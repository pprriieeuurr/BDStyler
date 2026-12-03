"""Spike: makes two small source test videos with ffmpeg (no Python dependency).

    python make_source_media.py <output_folder>

* ``feature_src.mkv``: 200 s (default), 1920×1080 at 24000/1001 fps, ``testsrc2`` pattern, 2 audio tracks (440 / 880 Hz).
* ``bonus_src.mkv``: 185 s (default), same format, 2 audio tracks (330 / 660 Hz).

    python make_source_media.py <folder> [movie_seconds] [bonus_seconds]

The sounds are sine waves of different frequencies: by ear, you know which track is active.
"""

import shutil
import subprocess
import sys
from pathlib import Path


def make(out: Path, seconds: int, tones: tuple[int, int]) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg not found in the PATH")
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size=1920x1080:rate=24000/1001:duration={seconds}",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency={tones[0]}:sample_rate=48000:duration={seconds}",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency={tones[1]}:sample_rate=48000:duration={seconds}",
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-map",
        "2:a",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-ac",
        "2",
        str(out),
    ]
    subprocess.run(cmd, check=True)
    print(f"{out}  ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    # Default durations ≥ 180 s: libbluray (as seen by ffmpeg) only lists as "usable" the
    # PlayLists of at least 3 minutes — shorter clips would make the oracle silent (see the report).
    target = Path(sys.argv[1])
    feature_s = int(sys.argv[2]) if len(sys.argv) > 2 else 200
    bonus_s = int(sys.argv[3]) if len(sys.argv) > 3 else 185
    target.mkdir(parents=True, exist_ok=True)
    make(target / "feature_src.mkv", feature_s, (440, 880))
    make(target / "bonus_src.mkv", bonus_s, (330, 660))
