"""Spike: ``plan.json`` (+ PNG) -> BDMV folder with bdmvkit -> ISO image with udfkit.

To run with the spike's **isolated** venv (bdmvkit + udfkit installed, nothing else):

    <venv>\\Scripts\\python -I build_disc.py <plan.json> <disc_folder> [--fast] [--no-iso]

Steps: 1) encoding of the titles (``bdmvkit.encode.encode_clip``, ffmpeg + x264 ``bluray-compat``);
2) assembly (``Disc.add_title`` / ``add_menu`` / ``write``); 3) UDF image (``udfkit.bluray.write_image``).
This script depends neither on Qt nor on bdstyler: it is exactly the "neutral plan -> disc" boundary.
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
    parser.add_argument("out", type=Path, help="disc folder (must be missing or empty)")
    parser.add_argument("--fast", action="store_true", help="x264 ultrafast / crf 24")
    parser.add_argument("--no-iso", action="store_true")
    args = parser.parse_args()

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    out: Path = args.out
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty: choose a new folder")
    out.mkdir(parents=True, exist_ok=True)
    clips_dir = out.parent / (out.name + "_clips")
    clips_dir.mkdir(exist_ok=True)
    fps = tuple(plan["fps"])

    disc = Disc(first_play=plan["first_play"], title_key=plan["title_key"])
    timings: dict[str, float] = {}

    # 1) titles: encoding -> compliant .m2ts clips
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
        timings[f"encode title {title['number']}"] = time.perf_counter() - t0
        number = disc.add_title(
            str(clip),
            fps=fps,
            chapters=title["chapters"],
            audio=[tuple(a) for a in title["audio"]],
            end=title["end"],
        )
        assert number == title["number"], (number, title["number"])

    # 2) menus: images -> IG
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
    timings["BDMV writing (menus included)"] = time.perf_counter() - t0
    print("disc.write ->", json.dumps(result))

    # 3) UDF image
    if not args.no_iso:
        from udfkit import bluray

        iso = out.parent / (out.name + ".iso")
        t0 = time.perf_counter()
        stats = bluray.write_image(str(out), str(iso), plan["volume_label"])
        timings["image ISO (udfkit)"] = time.perf_counter() - t0
        print(
            "udfkit ->",
            {k: v for k, v in stats.items() if k != "extents"},
            "| files:",
            len(stats.get("extents", {})),
        )
        print("ISO:", iso, f"{iso.stat().st_size:,} bytes")

    print("durations:")
    for name, seconds in timings.items():
        print(f"  {name:32s} {seconds:7.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
