"""Paquets PES d'un clip ``.m2ts`` relus en juge : longueurs et horodatage (Python pur, en flux).

Dans un flux de transport MPEG-2, l'en-tête de chaque paquet PES annonce sa longueur sur 16 bits
(``PES_packet_length``). La valeur 0 — longueur « ni précisée ni bornée » — n'est permise que pour
la **vidéo** (ISO/CEI 13818-1, § 2.4.3.7). ffmpeg l'écrit pourtant pour *tout* paquet trop long
pour 16 bits, quel que soit le flux : un segment de sous-titres PGS de plus de 64 Kio en devient un.
Un lecteur logiciel ne voit rien (il délimite les paquets par le début du suivant) ; une platine a
refusé un tel paquet et, avec lui, les sous-titres suivants (docs/QUALIFICATION.md, C9).

:func:`unbounded_pes` relève ces paquets hors vidéo avec leur taille réelle ; :func:`pes_stamps`
relève le PTS et le DTS de chaque paquet d'un flux — pour vérifier, dans le disque fini, que les
sous-titres portent l'horodatage du modèle de décodeur. Ce sont des juges, pour l'outil de
qualification et les tests ; ``bdmv/pgs.py`` fait le travail à la source.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from bdstyler.i18n import tr

__all__ = ["PesCheckError", "PesStamp", "UnboundedPes", "pes_stamps", "unbounded_pes"]

_PACKET = 192  # paquet source : 4 octets d'ATS, puis 188 octets de transport
_SYNC = 0x47
_CHUNK_PACKETS = 16_384  # ≈ 3 Mio lus d'un coup
_START_CODE = b"\x00\x00\x01"
_PRIMARY_VIDEO_PID = 0x1011
_SECONDARY_VIDEO_PIDS = range(0x1B00, 0x1B20)


class PesCheckError(ValueError):
    """Le fichier n'est pas un flux BDAV lisible (taille, synchronisation)."""


@dataclass(frozen=True, slots=True)
class UnboundedPes:
    """Un paquet PES hors vidéo dont l'en-tête annonce une longueur 0."""

    pid: int
    packet: int  # numéro du paquet source qui l'ouvre (0 = premier du fichier)
    stream_id: int
    size: int  # octets réellement portés après le champ de longueur


@dataclass(frozen=True, slots=True)
class PesStamp:
    """Début d'un paquet PES : horodatage (90 kHz) et premier octet porté."""

    packet: int  # numéro du paquet source qui l'ouvre
    pts: int | None  # None : absent
    dts: int | None  # None : absent, c'est-à-dire égal au PTS
    first: int | None  # premier octet après l'en-tête (flux PG : type du segment)


def _packets(path: Path) -> Iterator[tuple[int, bytes, int]]:
    """(numéro, bloc lu, position dans le bloc) de chaque paquet source ; mémoire constante."""
    if path.stat().st_size % _PACKET:
        raise PesCheckError(
            tr("« {name} » : taille qui n'est pas un multiple de {packet}.").format(
                name=path.name, packet=_PACKET
            )
        )
    first_of_chunk = 0
    with path.open("rb") as stream:
        while chunk := stream.read(_PACKET * _CHUNK_PACKETS):
            for number, base in enumerate(range(0, len(chunk), _PACKET), first_of_chunk):
                if chunk[base + 4] != _SYNC:
                    raise PesCheckError(
                        tr("« {name} » : paquet {number} non synchronisé.").format(
                            name=path.name, number=number
                        )
                    )
                yield number, chunk, base
            first_of_chunk += len(chunk) // _PACKET


def _is_video(pid: int, stream_id: int) -> bool:
    return 0xE0 <= stream_id <= 0xEF or pid == _PRIMARY_VIDEO_PID or pid in _SECONDARY_VIDEO_PIDS


def unbounded_pes(path: Path) -> list[UnboundedPes]:
    """Les paquets PES hors vidéo de longueur annoncée 0 du clip ``path``, dans l'ordre du fichier.

    Une seule lecture, mémoire constante. Lève :class:`PesCheckError` si le fichier n'est pas une
    suite de paquets source de 192 octets synchronisés.
    """
    found: list[UnboundedPes] = []
    following: dict[int, tuple[int, int, int]] = {}  # PID → (paquet, stream_id, octets vus)
    for number, chunk, base in _packets(path):
        flags = chunk[base + 5]
        pid, starts = (flags & 0x1F) << 8 | chunk[base + 6], bool(flags & 0x40)
        if not starts and pid not in following:
            continue  # le cas courant : suite d'un paquet borné, de la vidéo…
        control = chunk[base + 7] >> 4 & 3
        payload = base + 8 + (1 + chunk[base + 8] if control & 2 else 0)
        carried = max(0, base + _PACKET - payload) if control & 1 else 0
        if not starts:
            first, stream_id, size = following[pid]
            following[pid] = (first, stream_id, size + carried)
            continue
        if pid in following:  # le paquet non borné précédent s'arrête ici
            found.append(UnboundedPes(pid, *following.pop(pid)))
        header = chunk[payload : payload + 6] if carried >= 6 else b""
        if (
            header[:3] == _START_CODE
            and header[4:6] == b"\x00\x00"
            and not _is_video(pid, header[3])
        ):
            following[pid] = (number, header[3], carried - 6)
    found += [UnboundedPes(pid, *state) for pid, state in following.items()]
    return sorted(found, key=lambda item: item.packet)


def pes_stamps(path: Path, pid: int) -> list[PesStamp]:
    """PTS, DTS et premier octet porté de chaque paquet PES du flux ``pid`` du clip ``path``.

    Pour les flux dont les PES ont l'en-tête complet (son, vidéo, sous-titres, menus) ; l'en-tête
    et le premier octet doivent tenir dans le paquet de transport qui ouvre le PES — ce que font
    tous les multiplexeurs. Même lecture que :func:`unbounded_pes`.
    """
    found: list[PesStamp] = []
    for number, chunk, base in _packets(path):
        flags = chunk[base + 5]
        if not flags & 0x40 or ((flags & 0x1F) << 8 | chunk[base + 6]) != pid:
            continue
        control = chunk[base + 7] >> 4 & 3
        if not control & 1:
            continue
        start = base + 8 + (1 + chunk[base + 8] if control & 2 else 0)
        pes = chunk[start : base + _PACKET]
        if pes[:3] != _START_CODE or len(pes) < 9 or (pes[6] & 0xC0) != 0x80:
            continue
        indicators, length = pes[7], pes[8]
        pts = _timestamp(pes[9:14]) if indicators & 0x80 and len(pes) >= 14 else None
        dts = _timestamp(pes[14:19]) if (indicators & 0xC0) == 0xC0 and len(pes) >= 19 else None
        first = pes[9 + length] if len(pes) > 9 + length else None
        found.append(PesStamp(number, pts, dts, first))
    return found


def _timestamp(field: bytes) -> int:
    """PTS ou DTS : 33 bits répartis sur 5 octets, entre des bits de marquage."""
    high, middle, low = (
        field[0] >> 1 & 7,
        field[1] << 7 | field[2] >> 1,
        field[3] << 7 | field[4] >> 1,
    )
    return high << 30 | middle << 15 | low
