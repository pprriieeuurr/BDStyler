"""Valide la chaîne DU PAQUET (plan → disque → ISO) avec les juges indépendants du spike.

À lancer avec le venv du projet (PySide6 + bdstyler + bdmvkit + udfkit : ``pip install -e ".[dev,disc]"``) :

    .venv\\Scripts\\python spikes\\bdmvkit\\validate_pipeline.py --media <médias> --out <sortie> [--draft]

``--media`` : dossier de ``make_source_media.py`` (``feature_src.mkv`` et ``bonus_src.mkv``, au moins
180 s chacun : libbluray ignore les titres plus courts). ``--draft`` : encodage rapide, NON conforme.

Contrairement à ``make_plan.py`` + ``build_disc.py`` (le spike d'origine), ce script n'emploie que le
code de production : ``compile_project``, ``render_menu_assets``, ``BdmvkitWriter`` (avec sa correction
des ATS) et ``UdfkitBackend``. Il traduit ensuite le plan dans le format attendu par
``check_semantics.py`` — par un code *indépendant* de l'adaptateur — et fait relire le résultat par :

* ``check_semantics.py`` : le disque fait-il ce que le plan demande ? (109 vérifications) ;
* ``udfcheck.py``        : structures UDF de l'image ;
* ``ffprobe bluray:``    : libbluray, sur le dossier puis sur l'image (si ffmpeg l'embarque).

Code de retour : 0 si tout passe.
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

# Vraies polices sous Windows (aucune fenêtre n'est créée) ; à poser avant tout import de Qt.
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
    """Destination → chaîne d'action de bdmvkit, écrite ici *sans* réutiliser l'adaptateur."""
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
    if jump is None and audio is not None:  # réglage seul : il devient l'action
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
    """Le plan au format de ``plan.json`` du spike, que lit ``check_semantics.py``."""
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
    """``ffprobe bluray:<cible>`` : affiche les PlayLists utilisables ; 0 si libbluray ouvre la cible."""
    done = subprocess.run(
        ["ffprobe", "-hide_banner", "-v", "info", f"bluray:{target}"],
        capture_output=True,
        text=True,
        check=False,
    )
    lines = [ln for ln in done.stderr.splitlines() if "usable playlists" in ln or "playlist " in ln]
    print(f"libbluray ({label}) : code {done.returncode}")
    for line in lines:
        print("  ", line.split("] ", 1)[-1])
    return done.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--media", type=Path, required=True)
    parser.add_argument(
        "--out", type=Path, required=True, help="dossier de sortie (vide ou absent)"
    )
    parser.add_argument("--draft", action="store_true", help="encodage rapide, NON conforme")
    parser.add_argument(
        "--analyze", action="store_true", help="analyser d'abord les sources avec ffprobe"
    )
    args = parser.parse_args()

    started = time.perf_counter()
    app = QApplication.instance() or QApplication([])
    assert app is not None
    out: Path = args.out
    project = make_plan.build_sample_project(args.media)
    if args.analyze:  # comme l'import de l'interface : ffprobe, puis pistes et chapitres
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
    print(f"ISO : {iso.path} — {iso.size_bytes:,} octets, vérifiée : {iso.verified}")
    print(f"chaîne complète : {time.perf_counter() - started:.1f} s\n")

    plan_json = out / "plan.legacy.json"
    plan_json.write_text(json.dumps(legacy_plan(plan, assets), indent=1), encoding="utf-8")

    status = 0
    print("== check_semantics (plan ↔ disque) ==")
    status |= check_semantics.main(plan_json, disc)
    print("\n== udfcheck (structures UDF de l'image) ==")
    status |= udfcheck.main(iso.path)
    print()
    status |= libbluray(disc, "dossier")
    status |= libbluray(iso.path, "image ISO")
    print("\nRÉSULTAT :", "tout passe" if status == 0 else "ÉCHEC")
    return status


if __name__ == "__main__":
    sys.exit(main())
