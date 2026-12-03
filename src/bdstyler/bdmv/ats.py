"""Réécriture des ATS d'un clip ``.m2ts`` à partir de ses PCR (Python pur, sans dépendance).

Un clip Blu-ray est une suite de *paquets source* de 192 octets : un en-tête de 4 octets — 2 bits
de ``copy_permission_indicator`` puis un ``arrival_time_stamp`` (ATS) de 30 bits sur l'horloge de
27 MHz — suivi d'un paquet de transport MPEG-2 de 188 octets. Une platine s'appuie sur l'ATS pour
cadencer ses tampons ; un lecteur logiciel l'ignore.

Constat (docs/SPIKE_BDMVKIT.md §5.5) : ``ffmpeg -f mpegts -mpegts_m2ts_mode 1`` écrit un ATS qui
vaut ``(position × constante) mod 2³⁰``, sans lien avec le temps. Les PCR du flux, eux, suivent le
débit réel : on pose donc ``ATS = PCR (mod 2³⁰)`` sur les paquets qui portent un PCR et on interpole
linéairement, par numéro de paquet, entre deux PCR consécutifs (extrapolation aux deux extrémités).
Seuls les 30 bits d'ATS changent ; les 2 bits de ``copy_permission_indicator`` sont conservés.

Limite assumée : l'interpolation suppose un débit uniforme entre deux PCR (≈ 80 ms). Un vrai
multiplexeur de disque planifie l'ATS paquet par paquet d'après le modèle de tampon.

Le traitement est *en flux* (deux passes, mémoire constante) : un clip de plusieurs dizaines de Gio
ne se charge jamais en mémoire. La réécriture est **idempotente** : l'ATS ne dépend que des PCR,
donc relancer l'opération sur un fichier à moitié réécrit (annulation, panne) le corrige.
"""

from __future__ import annotations

import os
import struct
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from itertools import islice, pairwise
from pathlib import Path

from bdstyler.i18n import tr
from bdstyler.tasks import TaskContext

__all__ = [
    "ATS_MODULO",
    "PACKET_SIZE",
    "AtsError",
    "AtsReport",
    "PcrPoint",
    "ats_regressions",
    "ats_values",
    "rewrite_ats",
    "scan_pcr",
]

PACKET_SIZE = 192  # paquet source = 4 octets d'en-tête + 188 octets de transport
ATS_MODULO = 1 << 30  # l'ATS tient sur 30 bits
_ATS_MASK = ATS_MODULO - 1
_SYNC_BYTE = 0x47
#: Paquets lus d'un coup (≈ 3 Mio) : compromis entre appels système et mémoire.
_CHUNK_PACKETS = 16_384


class AtsError(ValueError):
    """Le fichier n'est pas un flux BDAV exploitable (taille, synchronisation, PCR)."""


@dataclass(frozen=True, slots=True)
class PcrPoint:
    """Un PCR relevé dans le flux."""

    packet: int  # numéro du paquet source qui le porte (SPN)
    pcr: int  # valeur en ticks de 27 MHz


@dataclass(frozen=True, slots=True)
class AtsReport:
    packets: int
    pcr_points: int
    first_ats: int
    last_ats: int


# --------------------------------------------------------------------------- #
# Passe 1 : relever les PCR
# --------------------------------------------------------------------------- #
def _packet_count(path: Path) -> int:
    size = path.stat().st_size
    if size == 0 or size % PACKET_SIZE:
        raise AtsError(
            tr("{name} n'est pas un flux BDAV (taille non multiple de {packet_size})").format(
                name=path.name, packet_size=PACKET_SIZE
            )
        )
    return size // PACKET_SIZE


def scan_pcr(
    path: Path, report: Callable[[float], None] | None = None
) -> tuple[int, list[PcrPoint]]:
    """Nombre de paquets du clip et liste de ses PCR, dans l'ordre ; contrôle la synchronisation."""
    total = _packet_count(path)
    points: list[PcrPoint] = []
    index = 0
    with path.open("rb") as stream:
        while chunk := stream.read(_CHUNK_PACKETS * PACKET_SIZE):
            if len(chunk) % PACKET_SIZE:
                raise AtsError(
                    tr("{name} a changé de taille pendant la lecture").format(name=path.name)
                )
            for offset in range(0, len(chunk), PACKET_SIZE):
                packet = index + offset // PACKET_SIZE
                if chunk[offset + 4] != _SYNC_BYTE:
                    raise AtsError(
                        tr("{name} : synchronisation perdue au paquet {packet}").format(
                            name=path.name, packet=packet
                        )
                    )
                # champ d'adaptation présent (0x20), assez long pour un PCR, drapeau PCR (0x10)
                if chunk[offset + 7] & 0x20 and chunk[offset + 8] >= 7 and chunk[offset + 9] & 0x10:
                    b = chunk[offset + 10 : offset + 16]
                    base = (b[0] << 25) | (b[1] << 17) | (b[2] << 9) | (b[3] << 1) | (b[4] >> 7)
                    extension = ((b[4] & 1) << 8) | b[5]
                    points.append(PcrPoint(packet, base * 300 + extension))
            index += len(chunk) // PACKET_SIZE
            if report is not None:
                report(index / total)
    return total, points


# --------------------------------------------------------------------------- #
# Calcul des ATS
# --------------------------------------------------------------------------- #
def _check_points(points: Sequence[PcrPoint]) -> None:
    if len(points) < 2:
        raise AtsError(tr("il faut au moins deux PCR pour interpoler les ATS"))
    for earlier, later in pairwise(points):
        if later.pcr <= earlier.pcr:
            raise AtsError(
                tr(
                    "PCR non strictement croissants (paquets {first} et {second}) : le "
                    "clip contient une discontinuité, l'interpolation est impossible"
                ).format(first=earlier.packet, second=later.packet)
            )


def ats_values(points: Sequence[PcrPoint], total: int) -> Iterator[int]:
    """ATS (30 bits) des paquets ``0 .. total - 1``, dans l'ordre, sans rien garder en mémoire."""
    _check_points(points)
    first, second = points[0], points[1]
    span, delta = second.packet - first.packet, second.pcr - first.pcr
    for packet in range(first.packet):  # avant le premier PCR : extrapolation arrière
        yield (first.pcr - (first.packet - packet) * delta // span) & _ATS_MASK
    for earlier, later in pairwise(points):  # entre deux PCR : interpolation linéaire
        span, delta = later.packet - earlier.packet, later.pcr - earlier.pcr
        for packet in range(earlier.packet, later.packet):
            yield (earlier.pcr + (packet - earlier.packet) * delta // span) & _ATS_MASK
    before, last = points[-2], points[-1]  # à partir du dernier PCR : extrapolation avant
    span, delta = last.packet - before.packet, last.pcr - before.pcr
    for packet in range(last.packet, total):
        yield (last.pcr + (packet - last.packet) * delta // span) & _ATS_MASK


# --------------------------------------------------------------------------- #
# Passe 2 : réécrire les en-têtes
# --------------------------------------------------------------------------- #
def rewrite_ats(
    source: Path, destination: Path | None = None, *, context: TaskContext | None = None
) -> AtsReport:
    """Réécrit les ATS de ``source`` (sur place si ``destination`` est omis ou identique).

    Une annulation (``context.cancel``) laisse un fichier partiellement réécrit : relancer
    l'opération le corrige, elle est idempotente.
    """
    ctx = context or TaskContext()
    scan = ctx.window(0.0, 0.5, tr("Analyse des PCR : {name}").format(name=source.name))
    total, points = scan_pcr(source, scan)
    _check_points(points)
    in_place = destination is None or destination.resolve() == source.resolve()
    values = ats_values(points, total)
    first_ats = last_ats = 0
    done = 0
    write = ctx.window(0.5, 1.0, tr("Réécriture des ATS : {name}").format(name=source.name))
    reader = source.open("r+b" if in_place else "rb")
    writer = None if in_place or destination is None else destination.open("wb")
    try:
        while done < total:
            count = min(_CHUNK_PACKETS, total - done)
            buffer = bytearray(reader.read(count * PACKET_SIZE))
            if len(buffer) != count * PACKET_SIZE:
                raise AtsError(
                    tr("{name} a changé de taille pendant la lecture").format(name=source.name)
                )
            for slot, ats in enumerate(islice(values, count)):
                offset = slot * PACKET_SIZE
                # on garde les 2 bits de copy_permission_indicator (poids fort du 1er octet)
                struct.pack_into(">I", buffer, offset, ((buffer[offset] & 0xC0) << 24) | ats)
                if done + slot == 0:
                    first_ats = ats
                last_ats = ats
            if writer is None:
                reader.seek(-len(buffer), os.SEEK_CUR)
                reader.write(buffer)
            else:
                writer.write(buffer)
            done += count
            write(done / total)
    finally:
        reader.close()
        if writer is not None:
            writer.close()
    return AtsReport(packets=total, pcr_points=len(points), first_ats=first_ats, last_ats=last_ats)


# --------------------------------------------------------------------------- #
# Contrôle
# --------------------------------------------------------------------------- #
def ats_regressions(path: Path) -> int:
    """Nombre de paquets dont l'ATS « recule » par rapport au précédent (modulo 2³⁰).

    Un recul est un écart (mod 2³⁰) supérieur à la moitié de l'intervalle : un clip correct en a
    zéro ; la sortie brute de ffmpeg (incrément constant de 879 552 550) en a presque un par paquet.
    """
    _packet_count(path)  # valide la taille
    regressions = 0
    previous: int | None = None
    with path.open("rb") as stream:
        while chunk := stream.read(_CHUNK_PACKETS * PACKET_SIZE):
            for offset in range(0, len(chunk), PACKET_SIZE):
                ats = struct.unpack_from(">I", chunk, offset)[0] & _ATS_MASK
                if previous is not None and (ats - previous) % ATS_MODULO > ATS_MODULO // 2:
                    regressions += 1
                previous = ats
    return regressions
