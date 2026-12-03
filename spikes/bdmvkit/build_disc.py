"""Spike : ``plan.json`` (+ PNG) -> dossier BDMV avec bdmvkit -> image ISO avec udfkit.

À lancer avec le venv **isolé** du spike (bdmvkit + udfkit installés, rien d'autre) :

    <venv>\\Scripts\\python -I build_disc.py <plan.json> <dossier_disque> [--fast] [--no-iso]

Étapes : 1) encodage des titres (``bdmvkit.encode.encode_clip``, ffmpeg + x264 ``bluray-compat``) ;
2) assemblage (``Disc.add_title`` / ``add_menu`` / ``write``) ; 3) image UDF (``udfkit.bluray.write_image``).
Ce script ne dépend pas de Qt ni de bdstyler : c'est exactement la frontière « plan neutre -> disque ».
"""

import argparse
import json
import sys
import time
from pathlib import Path

from bdmvkit.disc import Disc, MenuButton
from bdmvkit.encode import AudioTrack, encode_clip


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("plan", type=Path)
    parser.add_argument("out", type=Path, help="dossier du disque (doit être absent ou vide)")
    parser.add_argument("--fast", action="store_true", help="x264 ultrafast / crf 24")
    parser.add_argument("--no-iso", action="store_true")
    args = parser.parse_args()

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    out: Path = args.out
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} n'est pas vide : choisissez un dossier neuf")
    out.mkdir(parents=True, exist_ok=True)
    clips_dir = out.parent / (out.name + "_clips")
    clips_dir.mkdir(exist_ok=True)
    fps = tuple(plan["fps"])

    disc = Disc(first_play=plan["first_play"], title_key=plan["title_key"])
    timings: dict[str, float] = {}

    # 1) titres : encodage -> clips .m2ts conformes
    for title in plan["titles"]:
        clip = clips_dir / f"title{title['number']}.m2ts"
        t0 = time.perf_counter()
        encode_clip(
            title["source"],
            str(clip),
            fps=fps,
            chapters=title["chapters"],
            audio=[
                AudioTrack(None, codec, channels, stream)
                for stream, (codec, channels, _lang) in enumerate(title["audio"])
            ],
            fast=args.fast,
        )
        timings[f"encode titre {title['number']}"] = time.perf_counter() - t0
        number = disc.add_title(
            str(clip),
            fps=fps,
            chapters=title["chapters"],
            audio=[tuple(a) for a in title["audio"]],
            end=title["end"],
        )
        assert number == title["number"], (number, title["number"])

    # 2) menus : images -> IG
    for menu in plan["menus"]:
        buttons = [
            MenuButton(
                b["id"],
                b["x"],
                b["y"],
                b["pictures"]["selected"],
                activated=b["pictures"]["activated"],
                normal=b["pictures"]["normal"],
                action=b["action"],
                nav=b["nav"],
                audio=b["audio"],
                subtitle=b["subtitle"],
            )
            for b in menu["buttons"]
        ]
        disc.add_menu(menu["id"], menu["background"], buttons, fps=fps, default=menu["default"])

    t0 = time.perf_counter()
    result = disc.write(str(out), play_all=False, fast=args.fast)
    timings["écriture BDMV (menus inclus)"] = time.perf_counter() - t0
    print("disc.write ->", json.dumps(result))

    # 3) image UDF
    if not args.no_iso:
        from udfkit import bluray

        iso = out.parent / (out.name + ".iso")
        t0 = time.perf_counter()
        stats = bluray.write_image(str(out), str(iso), plan["volume_label"])
        timings["image ISO (udfkit)"] = time.perf_counter() - t0
        print(
            "udfkit ->",
            {k: v for k, v in stats.items() if k != "extents"},
            "| fichiers :",
            len(stats.get("extents", {})),
        )
        print("ISO :", iso, f"{iso.stat().st_size:,} octets")

    print("durées :")
    for name, seconds in timings.items():
        print(f"  {name:32s} {seconds:7.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
