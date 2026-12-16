"""The icons of the tablet interface of the Android application, the same drawings as the desktop's.

    python tools/android_glyphs.py write    # rewrites android/.../Glyphs.kt
    python tools/android_glyphs.py check    # return code 1 if Glyphs.kt is out of date

The window of 2.0 draws its icons from SVG paths on a 24 × 24 grid (``bdstyler.gui.design.icons``).
The tablet of the Android application draws the same ones (``GlyphIcon.kt`` reads the paths, the
rectangles and the circles of each): this script copies, into ``Glyphs.kt``, those that the tablet
uses (:data:`NAMES`), so that the two interfaces keep one set of icons. The test
``tests/test_android_glyphs.py`` runs ``check``, and tells which name of the Kotlin code has no
drawing.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bdstyler.gui.design.icons import ICONS  # noqa: E402

TARGET = (
    ROOT / "android" / "app" / "src" / "main" / "kotlin" / "fr" / "pprriieeuurr" / "bdstyler"
    / "Glyphs.kt"
)  # fmt: skip

#: The icons of the tablet, by the name they have in ``icons.ICONS``, in the order of the file.
NAMES = (
    # the title bar
    "arrow_left", "save", "save_as", "undo", "redo", "search", "more", "edit_view", "folder",
    # the toolbar
    "text", "image", "shape", "button", "video_add", "menu_new", "duplicate", "delete",
    "align_left", "align_hcenter", "align_right", "align_top", "align_vcenter", "align_bottom",
    "front", "forward", "backward", "back", "auto_nav", "bolt", "compile", "disc",
    # the sidebar and the inspector
    "menu", "star", "plus", "minus", "video", "slot", "slots_remove", "filter", "music",
    "swatches", "palette", "chevron_up", "chevron_down", "chevron_right", "close", "check",
    "info", "warning", "error", "report", "clock",
    # the status bar and the choice of the panes and of the appearance
    "zoom_in", "zoom_out", "zoom_fit", "zoom_100", "state_normal", "state_selected",
    "state_activated", "view_options", "pane_menus", "pane_layers", "pane_format",
    "appearance_dark", "appearance_light", "appearance_system",
)  # fmt: skip

HEADER = """\
package fr.pprriieeuurr.bdstyler

// Made by 'tools/android_glyphs.py write' from src/bdstyler/gui/design/icons.py: do not edit by
// hand (tests/test_android_glyphs.py checks that it is up to date).

/**
 * The drawings of the icons of the tablet, on a 24 × 24 grid, as SVG elements (`path`, `rect`,
 * `circle`): the same ones as the window of the desktop. `{a}` marks the color of an accent: on
 * the tablet, as on the desktop, an icon is drawn in one color.
 */
internal val GLYPH_DRAWINGS: Map<String, String> = mapOf(
"""


def render() -> str:
    """The text of ``Glyphs.kt``."""
    lines = [HEADER.rstrip("\n")]
    for name in NAMES:
        drawing = ICONS[name]
        if '"""' in drawing or "$" in drawing:
            raise ValueError(f"the drawing of {name!r} cannot go into a raw string of Kotlin")
        lines.append(f'    "{name}" to """{drawing}""",')
    lines.append(")")
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("write", "check"))
    command = parser.parse_args(argv).command
    text = render()
    if command == "write":
        TARGET.write_text(text, encoding="utf-8", newline="\n")
        print(f"{TARGET.relative_to(ROOT)}: {len(NAMES)} icons")
        return 0
    if not TARGET.exists() or TARGET.read_text(encoding="utf-8") != text:
        print(
            f"{TARGET.relative_to(ROOT)} is out of date: run 'python tools/android_glyphs.py write'"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
