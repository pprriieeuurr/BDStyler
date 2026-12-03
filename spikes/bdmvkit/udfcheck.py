"""Analyse INDÉPENDANTE des structures UDF d'une image ISO (révision, partitions, intégrité des descripteurs).

    python -I udfcheck.py <image.iso>

Lit seulement : VRS (secteurs 16+), AVDP (secteur 256), séquence de volume principale (PVD, PD, LVD, IUVD),
cartes de partition (type 1 / type 2 « Metadata »), LVID (révisions min/max lecture/écriture).
Vérifie la somme de contrôle de chaque étiquette de descripteur et son CRC-ITU-T. Aucune dépendance.
Spécification : ECMA-167 / OSTA UDF 2.50 — la lecture de contrôle n'a pas besoin de la totalité du système de fichiers.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

SECTOR = 2048
TAGS = {
    1: "PVD",
    2: "AVDP",
    3: "VDP",
    4: "IUVD",
    5: "PD",
    6: "LVD",
    7: "USD",
    8: "TD",
    9: "LVID",
    256: "FSD",
    257: "FID",
    261: "FE",
    266: "EFE",
}


def crc_itu_t(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def read_sector(f, n: int, count: int = 1) -> bytes:
    f.seek(n * SECTOR)
    return f.read(SECTOR * count)


def tag_info(block: bytes, expected_location: int | None = None) -> dict:
    ident, version, checksum, _res, serial, crc, crc_len, location = struct.unpack(
        "<HHBBHHHI", block[:16]
    )
    ok_sum = (sum(block[:16]) - block[4]) % 256 == checksum
    body = block[16 : 16 + crc_len]
    ok_crc = len(body) == crc_len and crc_itu_t(body) == crc
    return {
        "id": ident,
        "name": TAGS.get(ident, f"?{ident}"),
        "version": version,
        "checksum_ok": ok_sum,
        "crc_ok": ok_crc,
        "location": location,
        "location_ok": expected_location in (None, location),
    }


def entity(b: bytes) -> tuple[str, bytes]:
    return b[1:24].split(b"\0")[0].decode("latin-1"), b[24:32]


def dstring(b: bytes) -> str:
    if not b or b[-1] == 0:
        return ""
    return (
        b[1 : b[-1]].decode("utf-16-be" if b[0] == 16 else "latin-1", "replace")
        if b[0] in (8, 16)
        else b[: b[-1]].decode("latin-1", "replace")
    )


def main(path: Path) -> int:
    size = path.stat().st_size
    print(f"{path.name} : {size:,} octets = {size / SECTOR:g} secteurs de {SECTOR}")
    problems: list[str] = []
    with path.open("rb") as f:
        print("\n— Volume Recognition Sequence (secteurs 16 à 24) —")
        vrs = []
        for s in range(16, 25):
            block = read_sector(f, s)
            ident = block[1:6].decode("latin-1")
            if block[0] == 0 and ident.isalnum():
                vrs.append((s, ident))
        print("  ", vrs)
        idents = [i for _, i in vrs]
        if (
            "BEA01" not in idents
            or "TEA01" not in idents
            or not any(i.startswith("NSR0") for i in idents)
        ):
            problems.append("VRS incomplète (BEA01 / NSR0x / TEA01)")
        nsr = next((i for i in idents if i.startswith("NSR0")), None)
        print(f"   NSR = {nsr} (NSR03 ⇒ UDF ≥ 2.00)")

        print("\n— Anchor Volume Descriptor Pointers —")
        avdp_locations = [256, int(size / SECTOR) - 256, int(size / SECTOR) - 1]
        main_extent = None
        for loc in avdp_locations:
            block = read_sector(f, loc)
            info = tag_info(block, loc)
            if info["id"] == 2:
                length, start = struct.unpack("<II", block[16:24])
                res_length, res_start = struct.unpack("<II", block[24:32])
                print(
                    f"   secteur {loc}: AVDP ok={info['checksum_ok'] and info['crc_ok']} | séquence principale : {length} o @ {start} | réserve : {res_length} o @ {res_start}"
                )
                if main_extent is None and info["checksum_ok"] and info["crc_ok"]:
                    main_extent = (start, length)
            else:
                print(f"   secteur {loc}: pas d'AVDP (id {info['id']})")
        if main_extent is None:
            print("\nAucun AVDP valide")
            return 2
        start, length = main_extent

        print("\n— Séquence de volume principale —")
        lvd = None
        pds = []
        integrity = None
        for k in range(length // SECTOR):
            block = read_sector(f, start + k)
            info = tag_info(block, start + k)
            flag = (
                "ok"
                if info["checksum_ok"] and info["crc_ok"] and info["location_ok"]
                else "ANOMALIE"
            )
            print(
                f"   +{k}: {info['name']:5s} (tag {info['id']}, v{info['version']}) tag/CRC/emplacement : {flag}"
            )
            if flag != "ok":
                problems.append(f"descripteur {info['name']} @ {start + k} : {info}")
            if info["id"] == 5:
                num = struct.unpack("<H", block[22:24])[0]
                contents, _ = entity(block[24:56])
                access, pstart, plen = struct.unpack("<III", block[184:196])
                pds.append(
                    {
                        "number": num,
                        "contents": contents,
                        "access": access,
                        "start": pstart,
                        "length": plen,
                    }
                )
            elif info["id"] == 6:
                lvd = block
            elif info["id"] == 8:
                break
        print("\n— Partitions (PD) —")
        for pd in pds:
            print(
                f"   n°{pd['number']} contenu {pd['contents']!r} accès {pd['access']} début secteur {pd['start']} longueur {pd['length']} secteurs"
            )
            if pd["contents"] not in ("+NSR02", "+NSR03"):
                problems.append(f"contenu de partition inattendu : {pd['contents']}")

        if lvd is None:
            print("Pas de LVD")
            return 2
        block_size = struct.unpack("<I", lvd[212:216])[0]
        domain, dsuffix = entity(lvd[216:248])
        rev = struct.unpack("<H", dsuffix[:2])[0]
        print("\n— Logical Volume Descriptor —")
        print(
            f"   volume « {dstring(lvd[84:212])} » | taille de bloc {block_size} | domaine {domain!r} révision UDF déclarée = {rev >> 8}.{rev & 0xFF:02X} (0x{rev:04X})"
        )
        map_len, n_maps = struct.unpack("<II", lvd[264:272])
        pos = 440
        maps = []
        for _ in range(n_maps):
            mtype, mlen = lvd[pos], lvd[pos + 1]
            item = {"type": mtype, "length": mlen}
            if mtype == 1:
                item["volume_seq"], item["partition"] = struct.unpack("<HH", lvd[pos + 2 : pos + 6])
            elif mtype == 2:
                ident, _ = entity(lvd[pos + 4 : pos + 36])
                item["ident"] = ident
                item["volume_seq"], item["partition"] = struct.unpack(
                    "<HH", lvd[pos + 36 : pos + 40]
                )
                if "Metadata" in ident:
                    mfile, mmirror, mbitmap, alloc_unit = struct.unpack(
                        "<IIII", lvd[pos + 40 : pos + 56]
                    )
                    item.update(
                        metadata_file=mfile,
                        metadata_mirror=mmirror,
                        metadata_bitmap=mbitmap,
                        allocation_unit=alloc_unit,
                    )
            maps.append(item)
            pos += mlen
        print(f"   {n_maps} carte(s) de partition :")
        for m in maps:
            print("    ", m)
        has_metadata = any("Metadata" in m.get("ident", "") for m in maps)
        print(f"   ⇒ partition de MÉTADONNÉES présente : {has_metadata}")

        i_len, i_loc = struct.unpack("<II", lvd[432:440])
        print("\n— Logical Volume Integrity Descriptor —")
        if i_len:
            block = read_sector(f, i_loc)
            info = tag_info(block, i_loc)
            n_part, l_iu = struct.unpack("<II", block[72:80])
            iu = block[80 + 8 * n_part : 80 + 8 * n_part + l_iu]
            iu_ident, _ = entity(iu[:32])
            files, dirs, min_r, min_w, max_w = struct.unpack("<IIHHH", iu[32:46])
            fmt = lambda v: f"{v >> 8}.{v & 0xFF:02X}"  # noqa: E731
            print(
                f"   LVID tag/CRC ok = {info['checksum_ok'] and info['crc_ok']} | impl. {iu_ident!r} | fichiers {files}, dossiers {dirs}"
            )
            print(
                f"   révisions UDF : lecture min {fmt(min_r)} | écriture min {fmt(min_w)} | écriture max {fmt(max_w)}"
            )
            integrity = (min_r, min_w, max_w)
        else:
            problems.append("pas de séquence d'intégrité")
    print("\n— Verdict —")
    if problems:
        for p in problems:
            print("  ✗", p)
    else:
        print("  aucune anomalie dans les structures examinées")
    print(
        f"  UDF déclaré : {rev >> 8}.{rev & 0xFF:02X} ; métadonnées : {has_metadata} ; intégrité : {integrity}"
    )
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
