"""Validates the chain OF THE PACKAGE (plan → disc → ISO) with the independent judges.

To run with the project's venv (PySide6 + bdstyler + bdmvkit + udfkit: ``pip install -e ".[dev,disc]"``):

    .venv\\Scripts\\python spikes\\bdmvkit\\validate_pipeline.py --media <media> --out <output> [--draft]

``--media``: folder of ``make_source_media.py`` (``feature_src.mkv`` and ``bonus_src.mkv``, at least
180 s each: libbluray ignores shorter titles). ``--draft``: fast encoding, NOT compliant.

The disc is made by the production code only (``compile_project``, ``render_menu_assets``,
``BdmvkitWriter``, ``UdfkitBackend``), then read back by:

* ``bdstyler.diagnostics.semantics``: does the disc do what the plan asks? (expectations derived
  from the plan by ``diagnostics.expectations``, not by the writer);
* ``bdstyler.diagnostics.udfcheck``: UDF structures of the image;
* ``bdstyler.diagnostics.ig_pictures``: the buttons decoded from the IG streams, against the PNGs;
* ``ffprobe bluray:``: libbluray, on the folder then on the image (if ffmpeg embeds it).

The same judges run on the small discs of the integration tests (``tests/integration``); this
script gives them a disc of real length, two menus and chapters. Return code: 0 if all pass.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

# Real fonts on Windows (no window is created); to be set before any import of Qt.
os.environ.setdefault("QT_QPA_PLATFORM", "windows" if sys.platform == "win32" else "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from bdstyler.bdmv import WriteOptions, compile_project
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter
from bdstyler.bdmv.plan import DiscPlan
from bdstyler.core import media_import
from bdstyler.core.navigation import auto_navigation
from bdstyler.diagnostics import bdparse, ig_pictures, semantics, udfcheck
from bdstyler.diagnostics.expectations import expectations_from_plan
from bdstyler.encoders.iso import UdfkitBackend
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.models import (
    Action,
    ActionKind,
    Button,
    ButtonState,
    Chapter,
    FontStyle,
    Menu,
    Project,
    Rect,
    ShapeElement,
    ShapeKind,
    TextElement,
    Title,
    TrackSelection,
)


def build_sample_project(media_dir: Path) -> Project:
    """1 movie (3 chapters, 2 audio tracks), 1 bonus, 2 menus: main + chapters."""
    project = Project.new("Spike BDStyler")
    project.disc.volume_label = "BDSTYLER_SPIKE"
    main = project.menus[0]
    main.name = "Menu principal"
    chapters_menu = Menu(name="Chapitres")
    project.add_menu(chapters_menu)

    audio = [
        TrackSelection(stream_index=1, language="fre"),
        TrackSelection(stream_index=2, language="eng"),
    ]
    film = Title(
        name="Le Film",
        source_path=media_dir / "feature_src.mkv",
        chapters=[
            Chapter(time_ms=t, name=f"Chapitre {i}") for i, t in enumerate((0, 70_000, 140_000), 1)
        ],
        audio_tracks=list(audio),
    )
    bonus = Title(
        name="Making of", source_path=media_dir / "bonus_src.mkv", audio_tracks=list(audio)
    )
    project.add_title(film)
    project.add_title(bonus)

    font = FontStyle(family="Segoe UI", size=44, bold=True)
    main.elements.append(ShapeElement(name="bandeau", rect=Rect(0, 0, 1920, 230), fill="#111C34F0"))
    main.elements.append(
        TextElement(
            name="titre",
            rect=Rect(120, 50, 1300, 110),
            text="Mon disque Blu-ray",
            font=FontStyle(family="Segoe UI", size=84, bold=True),
        )
    )
    main.elements.append(
        ShapeElement(
            name="médaillon",
            rect=Rect(1380, 330, 420, 420),
            shape=ShapeKind.ELLIPSE,
            fill="#2563EB55",
            stroke_color="#60A5FAFF",
            stroke_width=6,
        )
    )
    specs = [
        ("Lire le film", [Action(kind=ActionKind.JUMP_TITLE, title_id=film.id)]),
        ("Chapitres", [Action(kind=ActionKind.JUMP_MENU, menu_id=chapters_menu.id)]),
        ("Making of", [Action(kind=ActionKind.JUMP_TITLE, title_id=bonus.id)]),
        ("Audio : anglais", [Action(kind=ActionKind.SET_AUDIO, stream_number=2)]),
        (
            "Anglais puis lecture",
            [
                Action(kind=ActionKind.SET_AUDIO, stream_number=2),
                Action(kind=ActionKind.JUMP_TITLE, title_id=film.id),
            ],
        ),
    ]
    buttons = [
        Button(label=label, rect=Rect(120, 320 + i * 130, 560, 100), actions=actions, font=font)
        for i, (label, actions) in enumerate(specs)
    ]
    for button, nav in zip(buttons, auto_navigation(buttons).values(), strict=True):
        button.navigation = nav
    main.elements.extend(buttons)
    main.default_button_id = buttons[0].id

    chapter_buttons = [
        Button(
            label=f"Chapitre {n}",
            rect=Rect(120, 250 + (n - 1) * 130, 560, 100),
            actions=[Action(kind=ActionKind.PLAY_CHAPTER, title_id=film.id, chapter_number=n)],
            font=font,
        )
        for n in (1, 2, 3)
    ]
    chapter_buttons.append(
        Button(
            label="Retour",
            rect=Rect(120, 250 + 3 * 130, 560, 100),
            actions=[Action(kind=ActionKind.JUMP_MENU)],  # main menu
            font=font,
        )
    )
    for button, nav in zip(chapter_buttons, auto_navigation(chapter_buttons).values(), strict=True):
        button.navigation = nav
    chapters_menu.elements.append(
        TextElement(
            rect=Rect(120, 60, 1200, 110),
            text="Chapitres",
            font=FontStyle(family="Segoe UI", size=80, bold=True),
        )
    )
    chapters_menu.elements.extend(chapter_buttons)
    return project


def rgba_picture(path: Path) -> ig_pictures.Picture:
    image = QImage(str(path)).convertToFormat(QImage.Format.Format_RGBA8888)
    width, height, stride = image.width(), image.height(), image.bytesPerLine()
    data = bytes(image.constBits())
    rows = (data[row * stride : row * stride + 4 * width] for row in range(height))
    return ig_pictures.Picture(width, height, b"".join(rows))


def compare_buttons(plan: DiscPlan, disc: Path, assets: Path) -> int:
    """Largest difference (0 to 255) between a decoded button and its PNG, over black and white."""
    worst = 0
    for menu in plan.menus:
        clip = disc / "BDMV" / "STREAM" / f"{plan.menu_title_number(menu.number):05d}.m2ts"
        segments = bdparse.read_m2ts(clip)["ig_segments"]
        page = bdparse.summarize_ig(segments)["ics"]["pages"][0]
        shown = ig_pictures.pictures(segments, page["palette_id"])
        written = [button for group in page["bogs"] for button in group["buttons"]]
        for button, found in zip(menu.buttons, written, strict=True):
            for state in ButtonState:
                original = rgba_picture(assets / button.images.for_state(state))
                picture = shown[found[state.value]["start"]]
                for background in ((0, 0, 0), (255, 255, 255)):
                    difference = ig_pictures.compare(picture, original, background)
                    worst = max(worst, difference.maximum)
        print(f"menu '{menu.name}': {len(menu.buttons)} buttons × 3 states decoded")
    return worst


def libbluray(target: Path, label: str) -> int:
    """``ffprobe bluray:<target>``: shows the usable PlayLists; 0 if libbluray opens the target."""
    done = subprocess.run(
        ["ffprobe", "-hide_banner", "-v", "info", f"bluray:{target}"],
        capture_output=True,
        text=True,
        check=False,
    )
    lines = [ln for ln in done.stderr.splitlines() if "usable playlists" in ln or "playlist " in ln]
    print(f"libbluray ({label}): code {done.returncode}")
    for line in lines:
        print("  ", line.split("] ", 1)[-1])
    return done.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--media", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="output folder (empty or missing)")
    parser.add_argument("--draft", action="store_true", help="fast encoding, NOT compliant")
    parser.add_argument(
        "--analyze", action="store_true", help="analyze the sources with ffprobe first"
    )
    parser.add_argument("--all", action="store_true", help="list the checks that pass too")
    args = parser.parse_args()

    started = time.perf_counter()
    app = QApplication.instance() or QApplication([])
    assert app is not None
    out: Path = args.out
    project = build_sample_project(args.media)
    if args.analyze:  # like the import of the interface: ffprobe, then tracks and chapters
        for title in project.titles:
            assert title.source_path is not None
            analysis = media_import.analyze(title.source_path)
            if analysis.info is None:
                raise SystemExit(f"analyse impossible : {analysis.error}")
            for field, value in media_import.refreshed_fields(title, analysis.info).items():
                setattr(title, field, value)
            symbol, status = media_import.title_status(title)
            print(f"analyse : {title.name} — {symbol} {status}")
            print("\n".join(f"   {line}" for line in media_import.describe_title(title)))
    plan = compile_project(project)
    assets = out / "assets"
    render_menu_assets(project, plan, assets)
    print(f"plan : {len(plan.titles)} films, {len(plan.menus)} menus, {len(plan.warnings)} avert.")
    for issue in plan.warnings:
        print(f"  [{issue.code}] {issue.message}")

    disc = out / "disc"
    result = BdmvkitWriter().write(
        plan,
        assets,
        disc,
        options=WriteOptions(draft=args.draft),
        progress=lambda message, fraction: print(f"  {fraction:6.1%}  {message}"),
    )
    for warning in result.warnings:
        print("AVERTISSEMENT :", warning)
    iso = UdfkitBackend(date=datetime.now(UTC)).build(disc, plan.volume_label, out / "disc.iso")
    print(f"ISO: {iso.path} — {iso.size_bytes:,} bytes, verified: {iso.verified}")
    print(f"complete chain: {time.perf_counter() - started:.1f} s\n")

    status = 0
    print("== semantics (plan ↔ disc) ==")
    checks = semantics.check_disc(expectations_from_plan(plan), bdparse.read_disc(disc))
    for check in checks:
        if not check.ok or args.all:
            print(("  ✓ " if check.ok else "  ✗ ") + check.text)
    passed = sum(check.ok for check in checks)
    print(f"{passed} checks passed out of {len(checks)}")
    status |= passed != len(checks)

    print("\n== udfcheck (UDF structures of the image) ==")
    report = udfcheck.check_image(iso.path)
    print("\n".join(f"  {line}" for line in report.lines))
    for problem in report.problems:
        print("  ✗", problem)
    status |= not report.ok

    print("\n== ig_pictures (buttons decoded ↔ PNG) ==")
    worst = compare_buttons(plan, disc, assets)
    print(f"maximum difference: {worst} / 255")
    status |= worst > 4

    print()
    status |= libbluray(disc, "folder")
    status |= libbluray(iso.path, "ISO image")
    print("\nRESULT:", "all passed" if status == 0 else "FAILED")
    return status


if __name__ == "__main__":
    sys.exit(main())
