"""Photographs BDStyler for the web site: its window, its templates, a disc being made and burned,
and the steps of the tutorials, in the five languages of the interface.

    python website/tools/make_screens.py --work C:/BDStyler
    python website/tools/make_screens.py --work C:/BDStyler --languages en --only home wedding

The pictures are written in ``website/static/img/<language>/`` and kept in the repository: building
the site does not run this program. It is run by hand when a window that the site shows changes.

The application runs on the "offscreen" platform of Qt, with the helpers of
``tools/make_screenshots.py``: no window appears, and the disc that is burned is burned on a drive
that exists in memory only. The steps of the tutorials are done here through the methods that the
buttons call, on the discs that the texts describe: when a step no longer exists, this program
stops, and the text has to follow.

``--work`` is the folder of the sample films, made here with ffmpeg. **Its path can be read in some
pictures**: take a neutral one (nothing with a user name). It must be missing or empty, and it is
removed at the end (``--keep`` leaves it, and the next run starts from it).
"""

from __future__ import annotations

import argparse
import faulthandler
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from screens import tutorials
from screens.films import make_films
from screens.pages import home, output, templates
from screens.stage import LANGUAGES, ROOT, SCALE, Stage
from screens.words import WORDS

IMAGES = ROOT / "website" / "static" / "img"
#: Says that a work folder was made here, and may be emptied here.
MARK = ".made-by-make_screens"
#: The screen of the "offscreen" platform. Its own is 800 x 800: once the interface is enlarged, a
#: list that opens there is folded in two columns.
SCREEN = {
    "synchronousWindowSystemEvents": False,
    "windowFrameMargins": True,
    "screens": [
        {
            "name": "screen", "x": 0, "y": 0, "width": 1920 * SCALE, "height": 1080 * SCALE,
            "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1.0,
        }
    ],
}  # fmt: skip
PARTS = {"home": home, "templates": templates, "output": output, **tutorials.PARTS}


def worker(arguments: argparse.Namespace, language: str) -> None:
    work, whole = arguments.work.resolve(), arguments.whole
    stage = Stage(
        language,
        work / WORDS[language]["project"],
        work / ".films",
        arguments.out.resolve() / language,
        whole.resolve() if whole else None,
    )
    stage.work.mkdir(parents=True, exist_ok=True)
    for part in arguments.only:
        alarm = threading.Timer(arguments.patience, give_up, (part,))
        alarm.daemon = True
        alarm.start()
        PARTS[part](stage)
        alarm.cancel()
    stage.tools.stop_all_jobs()
    leave(0)


def give_up(part: str) -> None:
    """A box that nobody answers would wait for ever: the process ends, and says where it was."""
    print(f"error: {part} did not end in time; the threads were there:", flush=True)
    faulthandler.dump_traceback(sys.stdout)
    leave(3)


def leave(code: int) -> None:
    """Ends the process at once: the windows and their threads end with it."""
    sys.stdout.flush()
    if sys.platform == "win32":
        # os._exit runs the end of each library, and that of Qt may fail without a loop of events.
        import ctypes

        ctypes.windll.kernel32.TerminateProcess(ctypes.c_void_p(-1), code)
    os._exit(code)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, required=True, help="the folder of the sample films")
    parser.add_argument("--out", type=Path, default=IMAGES)
    parser.add_argument("--languages", nargs="+", choices=list(LANGUAGES), default=list(LANGUAGES))
    parser.add_argument("--only", nargs="+", choices=list(PARTS), default=list(PARTS))
    parser.add_argument("--keep", action="store_true", help="leaves the work folder at the end")
    parser.add_argument(
        "--whole", type=Path, help="also writes there each whole window, with the area taken"
    )
    parser.add_argument(
        "--patience", type=float, default=900, help="seconds after which a part has failed"
    )
    parser.add_argument("--worker", choices=list(LANGUAGES), help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    work: Path = arguments.work.resolve()
    if arguments.worker:
        worker(arguments, arguments.worker)
    if work.exists() and any(work.iterdir()) and not (work / MARK).is_file():
        parser.error(f"{work} holds something else: give a folder that does not exist")
    work.mkdir(parents=True, exist_ok=True)
    (work / MARK).touch()
    make_films(work / ".films")
    failed = []
    for language in arguments.languages:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as config:
            (Path(config) / "screen.json").write_text(json.dumps(SCREEN), encoding="utf-8")
            environment = {
                **os.environ,
                # The path is relative: this platform reads the colon of a drive as a separator.
                "QT_QPA_PLATFORM": "offscreen:configfile=screen.json",
                "QT_SCALE_FACTOR": str(SCALE),
                "BDSTYLER_CONFIG_DIR": config,
                "PYTHONPATH": str(ROOT / "src"),
            }
            command = [
                sys.executable, str(Path(__file__).resolve()), "--worker", language,
                "--work", str(work), "--out", str(arguments.out.resolve()),
                "--only", *arguments.only, "--patience", str(arguments.patience),
            ]  # fmt: skip
            if arguments.whole:
                command += ["--whole", str(arguments.whole.resolve())]
            code = subprocess.run(
                command, env=environment, cwd=config, stdin=subprocess.DEVNULL
            ).returncode
            if code:
                print(f"error: {language} ended with {code}")
                failed.append(language)
    if not arguments.keep and not failed:
        shutil.rmtree(work)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
