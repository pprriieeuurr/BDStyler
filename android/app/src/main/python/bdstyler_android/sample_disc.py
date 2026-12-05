"""A sample disc, made by the device itself from a film that it makes too: the proof that the core
works there.

The film (four seconds of a test pattern, with a 440 Hz tone) and its subtitles (French, accents
and italics) are made with ffmpeg, and the film is analyzed with ffprobe, as the desktop
application does when a film is added; the project has a menu with a text and a button that plays
the film. The disc is compiled as the desktop application compiles it — the real encoding, not a
draft, and its ISO image (UDF 2.50, read back) —, then the judges of ``bdstyler.diagnostics``
check it against its plan.

``python -m bdstyler_android.sample_disc FOLDER`` does the same on a computer (the CI does it with
the ffmpeg of the application, through qemu): it prints the result in JSON, and fails if the disc
is not right.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bdstyler.core import media_import
from bdstyler.core.pipeline import (
    CompileSettings,
    Outcome,
    PipelineError,
    default_iso_backend,
    default_writer,
    execute,
    prepare,
)
from bdstyler.core.tracks import subtitle_file_track
from bdstyler.diagnostics import bdparse, semantics
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.files import remove_tree
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    FontStyle,
    Project,
    Rect,
    TextAlign,
    TextElement,
)
from bdstyler_android.rendering import render_menu_assets, render_screen

#: Length of the film, in seconds.
SECONDS = 4
#: The phases of the work, in order, with their share of the whole.
PHASES = {"film": 0.1, "compile": 0.85, "check": 0.05}
#: How the work goes: its phase, what the core says of it ("" when nothing), and the share of the
#: whole work that is done, from 0 to 1.
Report = Callable[[str, str, float], None]


def compile_sample_disc(folder: Path, report: Report | None = None) -> dict[str, Any]:
    """Makes the film, then the disc and its ISO image in ``folder``, emptied first, then checks
    them.

    Answers ``ok`` (the disc and its image are right), ``outcome`` and ``message`` of the
    compilation (``message`` in the language of the interface), the ``seconds`` of each phase
    done, ``iso_bytes`` and ``iso_verified`` (``None`` without an image), the number of
    ``checks`` of the judges and the text of each one that failed (``failures``), and the
    ``warnings`` of the compilation.
    """
    tell = report or _silent
    result: dict[str, Any] = {
        "ok": False, "outcome": Outcome.FAILED.value, "message": "", "seconds": {},
        "iso_bytes": None, "iso_verified": None, "checks": 0, "failures": [], "warnings": [],
    }  # fmt: skip
    seconds: dict[str, float] = result["seconds"]
    remove_tree(folder)
    folder.mkdir(parents=True)

    start = time.monotonic()
    tell("film", "", 0.0)
    film, subtitles = folder / "film.mkv", folder / "film.fr.srt"
    problem = make_film(film, subtitles)
    analysis = media_import.analyze(film) if problem is None else None
    seconds["film"] = time.monotonic() - start
    if analysis is None or analysis.info is None:
        result["message"] = problem if analysis is None else analysis.error or ""
        return result

    start, compiling = time.monotonic(), PHASES["film"]
    tell("compile", "", compiling)
    disc_dir, iso = folder / "DISC", folder / "sample.iso"
    try:
        job = prepare(
            sample_project(analysis, subtitles),
            CompileSettings(disc_dir, iso),
            render_assets=render_menu_assets,
            writer=default_writer(),
            iso_backend=default_iso_backend(),
            render_subtitles=render_screen,
        )
    except PipelineError as exc:
        seconds["compile"] = time.monotonic() - start
        result["message"] = str(exc)
        return result
    share = PHASES["compile"]
    compiled = execute(
        job, progress=lambda message, part: tell("compile", message, compiling + share * part)
    )
    seconds["compile"] = time.monotonic() - start
    result.update(
        outcome=compiled.outcome.value, message=compiled.message, warnings=list(compiled.warnings)
    )
    if compiled.iso is not None:
        result.update(iso_bytes=compiled.iso.size_bytes, iso_verified=compiled.iso.verified)
    if compiled.outcome is not Outcome.SUCCEEDED:
        return result

    start = time.monotonic()
    tell("check", "", compiling + share)
    checks = semantics.check_disc(expectations_from_plan(job.plan), bdparse.read_disc(disc_dir))
    seconds["check"] = time.monotonic() - start
    failures = semantics.failures(checks)
    result.update(checks=len(checks), failures=failures)
    result["ok"] = bool(checks) and not failures and result["iso_verified"] is True
    tell("check", "", 1.0)
    return result


def make_film(film: Path, subtitles: Path) -> str | None:
    """Writes the film and its subtitles; answers what prevented it (``None``: done)."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        return "ffmpeg: not found"
    subtitles.write_text(
        "1\n00:00:00,500 --> 00:00:03,500\n<i>Où est-il ?</i>\n« Déjà là ! »\n", encoding="utf-8"
    )
    command = [
        ffmpeg, "-hide_banner", "-nostdin", "-v", "error",
        "-f", "lavfi", "-i", f"testsrc2=size=1280x720:rate=24000/1001:duration={SECONDS}",
        "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={SECONDS}",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
        str(film),
    ]  # fmt: skip
    try:
        done = subprocess.run(
            command, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
            errors="replace", timeout=600, check=False,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"ffmpeg: {exc}"
    if done.returncode != 0:
        return f"ffmpeg ({done.returncode}): {done.stderr.strip()[-500:]}"
    return None


def sample_project(film: media_import.Analysis, subtitles: Path) -> Project:
    """The project of the sample disc: the film with its subtitles, a menu that plays it."""
    project = Project.new("Disque d'essai")
    title = media_import.new_title(film.path, film)
    title.name = "Film d'essai"
    title.subtitle_tracks.append(subtitle_file_track(subtitles))
    project.add_title(title)
    play = Action(kind=ActionKind.JUMP_TITLE, title_id=title.id)
    project.menus[0].elements += [
        TextElement(
            rect=Rect(160, 260, 1600, 140),
            text="Disque d'essai — Été",
            font=FontStyle(size=96, bold=True),
            align=TextAlign.CENTER,
        ),
        Button(rect=Rect(780, 620, 360, 90), label="Lire", actions=[play]),
    ]
    return project


def _silent(phase: str, message: str, done: float) -> None:
    pass


def main(arguments: list[str] | None = None) -> int:
    """``python -m bdstyler_android.sample_disc FOLDER``: 0 if the disc is right, 1 otherwise."""
    folders = sys.argv[1:] if arguments is None else arguments
    if len(folders) != 1:
        print("usage: python -m bdstyler_android.sample_disc FOLDER", file=sys.stderr)
        return 2
    last: list[tuple[str, str]] = []

    def show(phase: str, message: str, done: float) -> None:
        if [(phase, message)] != last:  # once per step, not at each tick of ffmpeg
            last[:] = [(phase, message)]
            print(f"{done:4.0%} {phase}: {message}", file=sys.stderr, flush=True)

    result = compile_sample_disc(Path(folders[0]).resolve(), show)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
