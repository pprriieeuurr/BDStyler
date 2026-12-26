"""``--popup`` of the qualification tool: a disc whose movie has a pop-up menu.

``tools/make_qualification_disc.py`` builds a disc whose menus are pages of their own: the movie
stops when one is shown. With ``--popup`` the movie also has a **pop-up menu**, which the Pop-up key
of the remote shows over the picture while the movie plays on: a bar with a button for each sound
track, each subtitle track, "none", each chapter, the bonus, the main menu, "from the start" and
"close" (since 2.4.0, experimental, **tried on one player**, without the bonus and "from the
start"). It is the menu that BDStyler makes of any title, not
one drawn for the test, and **the bonus has none** (``bdstyler.core.qualification_popup`` says why).

The disc keeps the choices made in its menus by playing copies of the PlayList of the movie that
list the chosen tracks first: each copy needs the pop-up menu too, and buttons of its own, since a
button names a track by its place in the PlayList that plays. The disc of the tool has six PlayLists
for the movie, and as many clips that hold nothing but the menu, after those of the other menus.

The software judges are the independent ones of ``bdstyler.diagnostics``, which read the sub-path,
the clip, the pictures and what each button runs in each of these PlayLists: the sheet gathers what
they say of the menu in one line, which fails on a disc made without the option. The plan must
announce the menu as experimental and leave nothing out of it. The sheet adds checklist W of
``docs/QUALIFICATION.md``. The option goes with ``--video-format 720``, whose picture the menu must
have the size of, and with no other: the disc is one experiment at a time. The project is
``bdstyler.core.qualification``'s.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from qualification_support import Check

from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import qualification as q
from bdstyler.diagnostics import semantics
from bdstyler.diagnostics.popup import menu_clip_of

#: Checklist of a disc made with ``--popup``, after the others.
START, END = "<!-- popup -->", "<!-- /popup -->"
#: The code of the warning that announces a pop-up menu, and what all the codes about one start
#: with, written out here and not read from the plan (a test makes sure that they are the plan's).
#: Any other says that something asked for will not be on the disc.
ANNOUNCED = "popup.experimental"
CODES = "popup."
#: The options that this disc is not made with, in the order that a refusal looks at them.
NOT_WITH = (
    "copy",
    "music",
    "interlaced",
    "fields",
    "cadence",
    "keep_audio",
    "loudness",
    "subtitle_look",
    "bitmap_subtitles",
    "subtitle_formats",
    "image_buttons",
    "thumbnails",
    "chapter_menus",
)
#: Words of the checks of the judge that are about a pop-up menu: each has one of these (the
#: checks that say "menu" without them are about the menus that are pages of the disc).
JUDGED = (
    "pop-up",
    ": its tables name the IG stream of the menu, and nothing else",
    ": the menu stays on the screen until a key closes it",
    ", where its menu is",
    " pictures on the screen, one button each, none on another",
    " buttons, no number and no number key given twice",
    ": each arrow leads to a button of another group, or nowhere",
    " parts around the buttons, that no key reaches",
    " relays, each behind its button, that no key reaches",
    ": the menu of clip ",
    ": a menu alone, read whole",
)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--popup",
        action="store_true",
        help="a pop-up menu over the movie, that the Pop-up key of the remote shows while it"
        " plays: sound, subtitles, chapters, main menu (experimental, tried on one player); the"
        " bonus has none; goes with --video-format 720 and with no other option",
    )


def selected(args: argparse.Namespace) -> bool:
    return bool(args.popup)


def refusal(args: argparse.Namespace) -> str | None:
    """Why ``--popup`` and another option cannot be asked together, else ``None``."""
    if not selected(args):
        return None
    for name in NOT_WITH:
        if getattr(args, name):
            return (
                f"--popup does not go with --{name.replace('_', '-')}: a menu shown over the movie"
                " is an experiment by itself, and this disc must be tried alone (it can be a 720p"
                " one: --video-format 720)."
            )
    return None


# --------------------------------------------------------------------------- #
# The checks
# --------------------------------------------------------------------------- #
def check_announced(plan: DiscPlan) -> Check:
    """The plan gives the movie its pop-up menu and none to the bonus, announces it once, and says
    nothing else of it: it would say so if a button could not do what is asked of it, if the menu
    could not be on the disc or did not have the size of the picture.
    """
    names = {title.source_id: title.name for title in plan.titles}
    found = [
        (issue.code, names.get(issue.title_id or "", str(issue.title_id)))
        for issue in plan.warnings
        if issue.code.startswith(CODES)
    ]
    menus = [title.name for title in plan.titles if title.popup is not None]
    return Check(
        "the plan announces the pop-up menu of the movie, once, and leaves nothing out of it",
        menus == [q.FILM_NAME] and found == [(ANNOUNCED, q.FILM_NAME)],
        ", ".join(f"{code} ({name})" for code, name in found) or "no warning",
    )


def names_of(numbers: Iterable[str]) -> str:
    """The names of files, in order, those that follow each other together: ``00001, 00006 to
    00010``.
    """
    runs: list[list[str]] = []
    for number in sorted(set(numbers)):
        if runs and int(number) == int(runs[-1][-1]) + 1:
            runs[-1].append(number)
        else:
            runs.append([number])
    return ", ".join(run[0] if len(run) == 1 else f"{run[0]} to {run[-1]}" for run in runs)


def check_judged(judged: Sequence[semantics.Check], read: Mapping[str, Any]) -> Check:
    """What the independent judge found about the pop-up menu, of all its checks of the disc
    (``judged``): in each PlayList that plays the movie, the sub-path that carries it, its clip, its
    pictures and what each button runs, and that the bonus has none. The line says in which files
    the menu is (``read``: the disc, as ``bdparse`` reads it): those to look at if a player shows
    none.
    """
    about = [check for check in judged if any(words in check.text for words in JUDGED)]
    failed = semantics.failures(about)
    clips = {
        name: clip
        for name, playlist in read["playlists"].items()
        if (clip := menu_clip_of(playlist)) is not None
    }
    where = (
        f"PlayLists {names_of(clips)}, their menus in clips {names_of(clips.values())}"
        if clips
        else "no PlayList has a pop-up menu"
    )
    return Check(
        "pop-up menu: on the movie in each of its PlayLists, its buttons do what they say; none on"
        " the bonus (independent judge)",
        bool(clips) and bool(about) and not failed,
        "; ".join([f"{len(about) - len(failed)} checks out of {len(about)}", where, *failed[:3]]),
    )


def banner() -> list[str]:
    """What the test sheet says before the checks, for a disc made with ``--popup``."""
    return [
        "> **Pop-up menu over the movie** (`--popup`, since 2.4.0, experimental, tried on one"
        " player): during the movie, the Pop-up key of the remote shows a bar of buttons over"
        " the picture, which plays on — sound, subtitles, chapters, the bonus, main menu, from the"
        ' start, close (the bar tried had neither the bonus nor "from the start"). The bonus has'
        " none: the key must show nothing there — checklist W at the end.",
        "",
    ]
