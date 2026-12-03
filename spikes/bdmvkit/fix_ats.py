"""Spike : réécrit les ATS d'un .m2ts à partir de ses PCR (Python pur, sans dépendance).

    python -I fix_ats.py <entrée.m2ts> [sortie.m2ts]        (sans sortie : réécriture sur place)

Problème constaté : ``ffmpeg -f mpegts -mpegts_m2ts_mode 1`` écrit dans le TP_extra_header un ATS qui vaut
``(position × constante) mod 2^30`` : sans lien avec un temps d'arrivée, non monotone. Un lecteur logiciel
l'ignore ; une platine s'en sert pour cadencer ses tampons (modèle T-STD).

Correction : les PCR du flux, eux, suivent le débit réel. On pose ATS = PCR (mod 2^30) sur les paquets qui portent
un PCR et on interpole linéairement par numéro de paquet entre deux PCR (extrapolation aux extrémités). Seuls les
30 bits d'ATS sont modifiés ; les 2 bits de copy_permission_indicator sont conservés.

Limite assumée : l'interpolation suppose un débit uniforme entre deux PCR (ici ~80 ms). Un vrai multiplexeur de
disque planifie l'ATS paquet par paquet selon le modèle de tampon.
"""

from __future__ import annotations

import sys
from itertools import pairwise
from pathlib import Path

MASK30 = (1 << 30) - 1
PACKET = 192


def pcr_points(data: bytes | bytearray) -> list[tuple[int, int]]:
    """(numéro de paquet, PCR en ticks de 27 MHz) pour chaque paquet portant un PCR, dans l'ordre."""
    points: list[tuple[int, int]] = []
    for i in range(len(data) // PACKET):
        o = i * PACKET
        if data[o + 4] != 0x47:
            raise ValueError(f"synchronisation perdue au paquet {i}")
        if (data[o + 7] >> 4) & 2 and data[o + 8] >= 7 and data[o + 9] & 0x10:
            b = data[o + 10 : o + 16]
            base = (b[0] << 25) | (b[1] << 17) | (b[2] << 9) | (b[3] << 1) | (b[4] >> 7)
            points.append((i, base * 300 + (((b[4] & 1) << 8) | b[5])))
    return points


def new_ats(n_packets: int, pcrs: list[tuple[int, int]]) -> list[int]:
    if len(pcrs) < 2:
        raise ValueError("il faut au moins deux PCR pour interpoler")
    if any(b[1] <= a[1] for a, b in pairwise(pcrs)):
        raise ValueError("PCR non strictement croissants : interpolation impossible")
    ats = [0] * n_packets
    for (i0, p0), (i1, p1) in pairwise(pcrs):
        span, delta = i1 - i0, p1 - p0
        for j in range(i0, i1):
            ats[j] = p0 + (j - i0) * delta // span
    (i0, p0), (i1, p1) = pcrs[0], pcrs[1]
    for j in range(i0):  # avant le premier PCR : extrapolation arrière
        ats[j] = p0 - (i0 - j) * (p1 - p0) // (i1 - i0)
    (ia, pa), (ib, pb) = pcrs[-2], pcrs[-1]
    for j in range(ib, n_packets):  # à partir du dernier PCR : extrapolation avant
        ats[j] = pb + (j - ib) * (pb - pa) // (ib - ia)
    return [a & MASK30 for a in ats]


def fix(src: Path, dst: Path) -> dict[str, int]:
    data = bytearray(src.read_bytes())
    if len(data) % PACKET:
        raise ValueError(f"{src} n'est pas un flux BDAV (taille non multiple de 192)")
    n = len(data) // PACKET
    pcrs = pcr_points(data)
    ats = new_ats(n, pcrs)
    for j in range(n):
        o = j * PACKET
        top = data[o] & 0xC0  # copy_permission_indicator conservé
        data[o : o + 4] = ((top << 24) | ats[j]).to_bytes(4, "big")
    dst.write_bytes(data)
    return {"packets": n, "pcr_points": len(pcrs)}


if __name__ == "__main__":
    source = Path(sys.argv[1])
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else source
    print(source.name, fix(source, target))
