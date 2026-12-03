"""Spike : reconstruit les boutons tels qu'un lecteur les afficherait (flux IG du .m2ts) et les compare aux PNG d'origine.

    python -I ig_reconstruct.py <clip_menu.m2ts> <plan.json> <index_du_menu_dans_le_plan> <sortie.png>

Décodage RLE + palette (BT.709, plage studio) faits ICI, indépendamment de bdmvkit. Les deux images (origine et
reconstruction) sont composées sur la couleur de fond du menu pour juger de ce qu'on verrait réellement.
Sortie : erreurs moyennes / maximales par état et une planche PNG « origine / reconstruit ».
Nécessite ffmpeg dans le PATH (pour décoder les PNG d'origine).
"""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bdparse

BG = (0x0B, 0x12, 0x20)  # fond du menu d'essai (#0B1220)


def rle_rows(data: bytes, width: int, height: int) -> list[bytearray]:
    rows: list[bytearray] = []
    row = bytearray()
    pos = 0
    while pos < len(data):
        b = data[pos]
        pos += 1
        if b:
            row.append(b)
            continue
        b2 = data[pos]
        pos += 1
        if b2 == 0:
            rows.append(row)
            row = bytearray()
            continue
        top = b2 & 0xC0
        if top == 0x00:
            run, color = b2 & 0x3F, 0
        elif top == 0x40:
            run, color = ((b2 & 0x3F) << 8) | data[pos], 0
            pos += 1
        elif top == 0x80:
            run, color = b2 & 0x3F, data[pos]
            pos += 1
        else:
            run, color = ((b2 & 0x3F) << 8) | data[pos], data[pos + 1]
            pos += 2
        row.extend([color] * run)
    assert len(rows) == height and all(len(r) == width for r in rows), "RLE incohérent"
    return rows


def ycrcb_to_rgb(y: int, cr: int, cb: int) -> tuple[int, int, int]:
    yy, pb, pr = (y - 16) / 219, (cb - 128) / 224, (cr - 128) / 224
    r = yy + 1.5748 * pr
    b = yy + 1.8556 * pb
    g = (yy - 0.2126 * r - 0.0722 * b) / 0.7152
    return tuple(max(0, min(255, round(c * 255))) for c in (r, g, b))  # type: ignore[return-value]


def decode_png_rgba(path: str, w: int, h: int) -> bytes:
    done = subprocess.run(
        [
            shutil.which("ffmpeg") or "ffmpeg",
            "-v",
            "error",
            "-i",
            path,
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-",
        ],
        capture_output=True,
    )
    assert len(done.stdout) == w * h * 4, done.stderr[-200:]
    return done.stdout


def over_bg(rgb: tuple[int, int, int], alpha: int) -> tuple[int, int, int]:
    return tuple(round(BG[i] * (255 - alpha) / 255 + rgb[i] * alpha / 255) for i in range(3))  # type: ignore[return-value]


def write_png(path: Path, width: int, height: int, rows: list[bytes]) -> None:
    def chunk(tag: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

    raw = b"".join(b"\x00" + r for r in rows)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def main(clip: Path, plan_path: Path, menu_index: int, out_png: Path) -> int:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    menu = plan["menus"][menu_index]
    info = bdparse.read_m2ts(clip)
    palette: dict[int, tuple[int, int, int, int]] = {}
    objects: dict[int, dict] = {}
    for seg in info["ig_segments"]:
        p = seg["payload"]
        if seg["type"] == 0x14:
            for i in range((len(p) - 2) // 5):
                idx, y, cr, cb, t = p[2 + 5 * i : 7 + 5 * i]
                palette[idx] = (*ycrcb_to_rgb(y, cr, cb), t)
        elif seg["type"] == 0x15:
            oid, flags = int.from_bytes(p[:2], "big"), p[3]
            obj = objects.setdefault(oid, {"data": bytearray(), "w": 0, "h": 0})
            body = p[4:]
            if flags & 0x80:
                obj["w"], obj["h"] = (
                    int.from_bytes(body[3:5], "big"),
                    int.from_bytes(body[5:7], "big"),
                )
                body = body[7:]
            obj["data"].extend(body)
    print(
        f"menu « {menu['name']} » : palette {len(palette)} entrées, {len(objects)} objets ; fond de comparaison #{BG[0]:02X}{BG[1]:02X}{BG[2]:02X}"
    )
    print(f"{'bouton / état':34s} {'err moy R,G,B':>16s} {'err max':>8s} {'px |Δ|>8':>9s}")
    sheet: list[bytes] = []
    width = 0
    worst = 0
    for k, button in enumerate(menu["buttons"]):
        for slot, state in enumerate(("normal", "selected", "activated")):
            obj = objects[3 * k + slot]
            w, h = obj["w"], obj["h"]
            rows = rle_rows(bytes(obj["data"]), w, h)
            orig = decode_png_rgba(button["pictures"][state], w, h)
            sums, big, maxerr = [0, 0, 0], 0, 0
            recon_rows, orig_rows = [], []
            for y in range(h):
                rr, orr = bytearray(), bytearray()
                for x in range(w):
                    r, g, b, a = palette[rows[y][x]]
                    rc = over_bg((r, g, b), a)
                    o = orig[(y * w + x) * 4 : (y * w + x) * 4 + 4]
                    oc = over_bg((o[0], o[1], o[2]), o[3])
                    d = [abs(rc[i] - oc[i]) for i in range(3)]
                    for i in range(3):
                        sums[i] += d[i]
                    maxerr = max(maxerr, *d)
                    big += max(d) > 8
                    rr.extend(rc)
                    orr.extend(oc)
                recon_rows.append(bytes(rr))
                orig_rows.append(bytes(orr))
            n = w * h
            worst = max(worst, maxerr)
            print(
                f"{button['label'][:22]:22s} {state:11s} {sums[0] / n:5.2f},{sums[1] / n:5.2f},{sums[2] / n:5.2f} {maxerr:8d} {100 * big / n:8.2f}%"
            )
            if k == 1:  # planche : le 2e bouton, trois états, origine puis reconstruit
                sheet += orig_rows + recon_rows
                width = w
    write_png(out_png, width, len(sheet), sheet)
    print(f"planche (origine au-dessus, reconstruit en dessous, pour chaque état) : {out_png}")
    print(f"erreur maximale constatée : {worst} / 255")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])))
