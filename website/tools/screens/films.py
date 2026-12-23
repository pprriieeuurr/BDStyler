"""The sample films, made with ffmpeg from the pictures of ``art/``."""

from __future__ import annotations

import subprocess
from pathlib import Path

ART = Path(__file__).resolve().parent.parent / "art"


def run(*command: str) -> None:
    done = subprocess.run(
        command, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace"
    )
    if done.returncode:
        raise SystemExit(f"{command[0]} failed: {done.stderr.strip()[-800:]}")


def still(picture: Path, seconds: float, out: Path) -> None:
    """A film of a still picture, that comes from black and goes back to it, with a silence."""
    if out.exists():
        return
    fades = f"fade=t=in:d=0.6,fade=t=out:st={seconds - 1.2}:d=0.6"
    part = out.with_name(f"{out.stem}.part.mp4")
    run(
        "ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", "25", "-i", str(picture),
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", str(seconds),
        "-vf", f"scale=1920:1080,{fades},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
        "-tune", "stillimage", "-crf", "25", "-c:a", "aac", "-b:a", "160k", str(part),
    )  # fmt: skip
    part.replace(out)


def assemble(
    parts: list[Path],
    out: Path,
    *,
    chapters: tuple[str, ...] = (),
    languages: tuple[str, ...] = ("und",),
    times: int = 1,
) -> Path:
    """Puts films end to end without encoding them again; ``languages`` are those of the sounds,
    ``chapters`` the names of the parts, ``times`` how many times all of it is repeated."""
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    listing = out.with_suffix(".txt")
    lines = [f"file '{part.as_posix()}'" for part in parts] * times
    listing.write_text("\n".join(lines) + "\n", encoding="utf-8")
    facts = out.with_suffix(".ffmeta")
    text = [";FFMETADATA1"]
    start = 0
    for name, part in zip(chapters, parts, strict=False):
        end = start + round(length(part) * 1000)
        text += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={start}", f"END={end}", f"title={name}"]
        start = end
    facts.write_text("\n".join(text) + "\n", encoding="utf-8")
    sounds: list[str] = []
    for index, language in enumerate(languages):
        sounds += ["-map", "0:a", f"-metadata:s:a:{index}", f"language={language}"]
    run(
        "ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
        "-i", str(facts), "-map", "0:v", *sounds, "-map_metadata", "1", "-map_chapters", "1",
        "-c", "copy", str(out),
    )  # fmt: skip
    listing.unlink()
    facts.unlink()
    return out


def length(film: Path) -> float:
    done = subprocess.run(
        ("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(film)),
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
    )  # fmt: skip
    return float(done.stdout)


def make_films(folder: Path) -> None:
    """The films that those of every language are made from: a minute of each picture."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication, QImage

    folder.mkdir(parents=True, exist_ok=True)
    application = QGuiApplication([])
    for number in (1, 2, 3, 4):
        picture = folder / f"{number}.png"
        if not picture.exists():
            image = QImage(str(ART / f"photo-{number}.webp"))
            image = image.scaled(
                1920,
                1080,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            image.save(str(picture))
        still(picture, 61, folder / f"part-{number}.mp4")
        still(picture, 18, folder / f"short-{number}.mp4")  # for a disc that is really compiled
    for number, seconds in ((2, 36), (3, 40)):
        still(folder / f"{number}.png", seconds, folder / f"extra-{number}.mp4")
    del application
