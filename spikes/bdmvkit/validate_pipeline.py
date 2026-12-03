"""Validates the chain OF THE PACKAGE (plan → disc → ISO) with the independent judges of the spike.

To run with the project's venv (PySide6 + bdstyler + bdmvkit + udfkit: ``pip install -e ".[dev,disc]"``):

    .venv\\Scripts\\python spikes\\bdmvkit\\validate_pipeline.py --media <media> --out <output> [--draft]

``--media``: folder of ``make_source_media.py`` (``feature_src.mkv`` and ``bonus_src.mkv``, at least
180 s each: libbluray ignores shorter titles). ``--draft``: fast encoding, NOT compliant.

Unlike ``make_plan.py`` + ``build_disc.py`` (the original spike), this script only uses the
production code: ``compile_project``, ``render_menu_assets``, ``BdmvkitWriter`` (with its ATS
fix) and ``UdfkitBackend``. It then translates the plan into the format expected by
``check_semantics.py`` — with code *independent* of the adapter — and has the result read back by:

* ``check_semantics.py``: does the disc do what the plan asks? (109 checks);
* ``udfcheck.py``: UDF structures of the image;
* ``ffprobe bluray:``: libbluray, on the folder then on the image (if ffmpeg embeds it).

Return code: 0 if all pass.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Real fonts on Windows (no window is created); to be set before any import of Qt.
os.environ.setdefault("QT_QPA_PLATFORM", "windows" if sys.platform == "win32" else "offscreen")

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import check_semantics  # noqa: E402
import make_plan  # noqa: E402
import udfcheck  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from bdstyler.bdmv import WriteOptions, compile_project  # noqa: E402
from bdstyler.bdmv.bdmvkit_writer import BdmvkitWriter  # noqa: E402
from bdstyler.bdmv.plan import ButtonPlan, Destination, DestinationKind, DiscPlan  # noqa: E402
from bdstyler.core import media_import  # noqa: E402
from bdstyler.encoders.iso import UdfkitBackend  # noqa: E402
from bdstyler.gui.menu_raster import render_menu_assets  # noqa: E402


def action(destination: Destination) -> str:
    """Destination → bdmvkit action string, written here *without* reusing the adapter."""
    match destination.kind:
        case DestinationKind.TITLE:
            return f"title:{destination.number}"
        case DestinationKind.CHAPTER:
            return f"chapter:{destination.number}:{destination.chapter}"
        case DestinationKind.MENU:
            return f"menu:m{destination.number}"
        case _:
            return "stop"


def legacy_button(button: ButtonPlan, assets: Path) -> dict[str, Any]:
    jump = action(button.jump) if button.jump is not None else None
    audio, subtitle = button.audio, button.subtitle
    if jump is None and audio is not None:  # setting alone: it becomes the action
        jump, audio = f"audio:{audio}", None
    elif jump is None and subtitle is not None:
        jump, subtitle = ("subtitle:off" if subtitle == 0 else f"subtitle:{subtitle}"), None
    near = button.neighbors
    return {
        "id": button.id,
        "label": button.label,
        "x": button.rect.x,
        "y": button.rect.y,
        "w": button.rect.width,
        "h": button.rect.height,
        "pictures": {
            "normal": str(assets / button.images.normal),
            "selected": str(assets / button.images.selected),
            "activated": str(assets / button.images.activated),
        },
        "action": jump,
        "audio": audio,
        "subtitle": subtitle,
        "nav": {
            "up": near.up or button.id,
            "down": near.down or button.id,
            "left": near.left or button.id,
            "right": near.right or button.id,
        },
    }


def legacy_plan(plan: DiscPlan, assets: Path) -> dict[str, Any]:
    """The plan in the format of the spike's ``plan.json``, which ``check_semantics.py`` reads."""
    return {
        "volume_label": plan.volume_label,
        "fps": [plan.frame_rate.numerator, plan.frame_rate.denominator],
        "first_play": action(plan.first_play),
        "title_key": action(plan.top_menu) if plan.top_menu is not None else None,
        "titles": [
            {
                "number": title.number,
                "name": title.name,
                "source": str(title.source),
                "chapters": list(title.chapters),
                "audio": [[a.codec, a.channels, a.language] for a in title.audio],
                "end": action(title.end),
            }
            for title in plan.titles
        ],
        "menus": [
            {
                "id": menu.slug,
                "name": menu.name,
                "background": str(assets / menu.background),
                "size": [menu.width, menu.height],
                "default": menu.default_button,
                "buttons": [legacy_button(button, assets) for button in menu.buttons],
            }
            for menu in plan.menus
        ],
        "notes": [issue.message for issue in plan.warnings],
    }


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
    args = parser.parse_args()

    started = time.perf_counter()
    app = QApplication.instance() or QApplication([])
    assert app is not None
    out: Path = args.out
    project = make_plan.build_sample_project(args.media)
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

    plan_json = out / "plan.legacy.json"
    plan_json.write_text(json.dumps(legacy_plan(plan, assets), indent=1), encoding="utf-8")

    status = 0
    print("== check_semantics (plan ↔ disc) ==")
    status |= check_semantics.main(plan_json, disc)
    print("\n== udfcheck (UDF structures of the image) ==")
    status |= udfcheck.main(iso.path)
    print()
    status |= libbluray(disc, "folder")
    status |= libbluray(iso.path, "ISO image")
    print("\nRESULT:", "all passed" if status == 0 else "FAILED")
    return status


if __name__ == "__main__":
    sys.exit(main())
