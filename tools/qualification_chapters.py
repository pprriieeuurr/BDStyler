"""``--chapter-menus`` of the qualification tool: a disc whose chapters menu is generated.

``tools/make_qualification_disc.py`` builds a disc whose "Chapitres" menu is made by hand: one page
of five buttons. With ``--chapter-menus`` that menu is made by the generator of release 2.2.0
instead (since 2.2.0, **not tried on a player yet**; ``bdstyler.core.chapter_menus``): the four
chapters of the movie are named "Chapitre k · m:ss", and the menu is **two pages** of two chapter
buttons side by side, "Retour" to the main menu on both, "Suivant" on the first page and
"Précédent" on the second. The "Chapitres" button of the main menu and the end of the bonus lead to
the first page. The pages are clips of the disc like any menu, drawn by the same code.

The software judge plays the plan of the disc with the player of the application as a viewer with a
remote would, then reads the written disc back with ``bdstyler.diagnostics`` (which shares nothing
with the writer) and holds it to what the sheet says, with the jump of each button written out in
``bdstyler.core.qualification_chapter_menus`` and not derived from the plan. The sheet adds
checklist U of ``docs/QUALIFICATION.md``. The project is ``bdstyler.core.qualification``'s.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from qualification_support import Check, QualificationError

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import qualification as q
from bdstyler.core import qualification_chapter_menus as pages
from bdstyler.diagnostics import bdparse
from bdstyler.models import Project

#: Checklist of a disc made with ``--chapter-menus``, after the others.
START, END = "<!-- chapter-menus -->", "<!-- /chapter-menus -->"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--chapter-menus",
        action="store_true",
        help="the 'Chapitres' menu is made by the generator: two pages of two chapter buttons,"
        " 'Retour' on both, 'Suivant' and 'Précédent' between them (since 2.2.0, not tried on a"
        " player yet); not with --copy, --music, --interlaced, --fields, --cadence, --keep-audio,"
        " --loudness, --subtitle-look, --bitmap-subtitles, --subtitle-formats, --image-buttons,"
        " --thumbnails or --video-format 720",
    )


def selected(args: argparse.Namespace) -> bool:
    """Whether the disc of the chapter menus is asked for."""
    return bool(args.chapter_menus)


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--chapter-menus`` and another option cannot be asked together, else ``None``."""
    if not selected(args):
        return None
    asked = [
        f"--{name.replace('_', '-')}"
        for name in ("copy", "music", "interlaced", "fields", "keep_audio", "loudness")
        if getattr(args, name)
    ]
    if args.cadence:
        asked.append("--cadence")
    if args.subtitle_look:
        asked.append("--subtitle-look")
    if args.bitmap_subtitles:
        asked.append("--bitmap-subtitles")
    if args.subtitle_formats:
        asked.append("--subtitle-formats")
    if args.video_format != "1080":
        asked.append(f"--video-format {args.video_format}")
    if args.image_buttons:
        asked.append("--image-buttons")
    if args.thumbnails:
        asked.append("--thumbnails")
    if asked:
        return (
            f"--chapter-menus does not go with {asked[0]}: the chapter menu of this disc is"
            " replaced by two generated pages, and this disc must be tried alone."
        )
    return None


def configure(project: Project) -> None:
    """Puts the two generated pages in place of the "Chapitres" menu
    (``bdstyler.core.qualification_chapter_menus``); ``QualificationError`` if the project is not
    the plain disc of this tool."""
    try:
        pages.configure(project)
    except ValueError as exc:
        raise QualificationError(str(exc)) from exc


def checks(plan: DiscPlan, disc: Path, spec: q.QualificationSpec) -> list[Check]:
    """Every judge of the chapter menus that this disc adds: the plan played with the player of the
    application, then the written disc read back and held to what the sheet says."""
    found = [
        Check(verdict.name, verdict.ok, verdict.detail) for verdict in pages.judge_plan(plan, spec)
    ]
    try:
        read = bdparse.read_disc(disc)
        verdicts = pages.judge_disc(plan, spec, read)
    except (bdparse.ParseError, ValueError, KeyError, IndexError, TypeError, OSError) as exc:
        found.append(Check("the written disc is read back", False, f"{type(exc).__name__}: {exc}"))
        return found
    found.append(Check("the written disc is read back", True, f"{len(read['streams'])} streams"))
    found += [Check(verdict.name, verdict.ok, verdict.detail) for verdict in verdicts]
    return found


def banner() -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--chapter-menus``."""
    return [
        "> **Chapter menus** (`--chapter-menus`, since 2.2.0, not tried on a player yet): the"
        ' "Chapitres" menu is made by the generator of the application — **two pages** of two'
        ' chapter buttons ("Chapitre 1 · 0:00", "Chapitre 2 · 1:00", then "Chapitre 3 · 2:00",'
        ' "Chapitre 4 · 3:00" on the full disc), "Retour" to the main menu on both, "Suivant" on'
        ' the first and "Précédent" on the second. The "Chapitres" button of the main menu and the'
        " end of the bonus lead to the first page — checklist U at the end.",
        "",
    ]
