"""Flux de sous-titres PGS (« Presentation Graphics », fichier ``.sup``) à partir d'images de texte.

Le flux PGS est le format des sous-titres du Blu-ray : une suite d'« ensembles d'affichage », chacun
fait de segments horodatés (90 kHz) — composition (PCS), fenêtre (WDS), palette (PDS), objet image
codé par plages (ODS), fin (END). ffmpeg le recopie tel quel dans le clip (``-c:s copy``).

Notre écriture, indépendante de celle de ``bdmvkit`` (que les tests emploient comme juge, avec le
décodeur de ffmpeg) :

* **un écran = une époque** : à son début, une composition « epoch start » définit fenêtre, palette
  et objet ; à sa fin, une composition vide efface la fenêtre — sauf si l'écran suivant commence
  moins de :data:`MIN_GAP_S` plus tard : il remplace alors directement le précédent, sans
  clignotement et sans deux compositions trop rapprochées pour le décodeur d'un lecteur ;
* **palette** : 16 mélanges entre la couleur du contour et celle du texte × 15 opacités, plus le
  transparent (241 entrées sur 256), tirés du canal rouge (clair = texte, sombre = contour) et de
  l'opacité de l'image rendue en blanc cerné de noir ; couleurs en YCbCr BT.709 « studio » ;
* **objet** recadré sur ses pixels visibles, d'au moins 8 × 8 pixels (minimum de certains
  décodeurs) ; objet découpé en segments assez courts pour que chacun tienne dans un paquet PES
  **borné** (voir :data:`_MAX_SEGMENT`) ;
* **horodatage** selon le modèle de décodeur du Blu-ray, comme tsMuxeR et BDSup2Sub : chaque
  segment porte l'instant où il doit être décodé (DTS) et celui où son effet doit être prêt (PTS).
  Un écran se décode à partir de ``PTS − (effacement du plan + transfert de la fenêtre)`` — 64,8 ms
  pour effacer un plan 1920 × 1080 à 256 Mb/s, davantage si l'objet, décodé à 128 Mb/s, est plus
  long — ; palette à ce DTS, objet prêt après son décodage, fenêtre un transfert avant la
  composition (PCS), présentée à l'instant prévu ; un effacement se décode un transfert (+ 1 ms)
  avant le sien. Les DTS croissent strictement, comme ffmpeg l'exige, et ne valent 0 qu'à
  l'ouverture (ffmpeg y lit « non renseigné »). Sans DTS — tous les segments à l'instant
  d'affichage, disque n° 2 —, une platine n'a montré les sous-titres FR n° 4 et suivants qu'un
  éclair ; c'en est la cause présumée (docs/QUALIFICATION.md, C9) ;
* **ouverture** : une composition vide à 0 s ouvre le flux — ffmpeg ramène chaque entrée à 0 : sans
  elle, tous les sous-titres seraient avancés de l'instant du premier — ; champ « cadence » de la
  PCS à ``0x10``, la valeur qu'écrivent les outils courants quelle que soit la cadence.

Les calculs pixel par pixel passent par ``bytes.translate`` et de grands entiers : vitesse du C,
sans dépendance.
"""

from __future__ import annotations

import re
import struct
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from bdstyler.i18n import tr
from bdstyler.subtitles import Picture

__all__ = [
    "MIN_GAP_S",
    "Display",
    "PgsError",
    "PgsStats",
    "palette",
    "quantize",
    "rle",
    "write_pgs",
]

#: Écart minimal (s) entre deux compositions : le décodeur d'un lecteur a besoin d'environ cinq
#: images pour préparer la suivante.
MIN_GAP_S = 0.2
_PCS, _WDS, _PDS, _ODS, _END = 0x16, 0x17, 0x14, 0x15, 0x80
_EPOCH_START, _NORMAL = 0x80, 0x00
_FRAME_RATE = 0x10
_MIX = 16  # mélanges contour → texte
_OPACITY = 15  # niveaux d'opacité
_MIN_SIZE = 8
#: Charge maximale d'un segment (octets après son type et sa longueur). ffmpeg range chaque segment
#: d'un ``.sup`` dans son propre paquet PES, dont la longueur (16 bits) compte 3 octets d'en-tête,
#: 10 de PTS et DTS, puis le segment (3 + charge) : 65 535 − 16 = 0xFFEF, la limite de BDSup2Sub.
#: Au-delà, ffmpeg écrit une longueur 0 (« non bornée »), que MPEG-2 réserve à la vidéo : une
#: platine a perdu ainsi un sous-titre de 72 Kio, puis les suivants (docs/QUALIFICATION.md, C9).
_MAX_SEGMENT = 0xFFEF
#: Débits du modèle de décodeur PG, en pixels (8 bits) par seconde, ceux de tsMuxeR et BDSup2Sub :
#: composition — effacement du plan au début d'une époque, transfert d'une fenêtre — à 256 Mb/s,
#: décodage d'un objet à 128 Mb/s.
_COMPOSITION_RATE = 32_000_000
_DECODING_RATE = 16_000_000
_MARGIN = 90  # 1 ms à 90 kHz : avance supplémentaire du décodage d'un effacement (tsMuxeR)
_VISIBLE_FROM = 8  # opacité (0–255) à partir de laquelle un pixel compte

_MIX_TABLE = bytes(min(_MIX - 1, value * _MIX // 256) for value in range(256))
_OPACITY_TABLE = bytes(min(_OPACITY - 1, value * _OPACITY // 256) for value in range(256))
_VISIBLE_TABLE = bytes(1 if value >= _VISIBLE_FROM else 0 for value in range(256))
_RUN = re.compile(rb"(.)\1*", re.S)


class PgsError(ValueError):
    """Données impossibles à écrire en PGS (image hors cadre, écrans mal ordonnés…)."""


@dataclass(frozen=True, slots=True)
class Display:
    """Un écran à afficher de ``start`` à ``end`` (secondes)."""

    start: float
    end: float
    picture: Picture


@dataclass(frozen=True, slots=True)
class PgsStats:
    displays: int  # écrans écrits
    compositions: int  # compositions (affichages et effacements, ouverture comprise)
    size_bytes: int


# --------------------------------------------------------------------------- #
# Couleurs et pixels
# --------------------------------------------------------------------------- #
def _rgb(color: str) -> tuple[int, int, int]:
    text = color.lstrip("#")
    if len(text) != 6:
        raise PgsError(tr("Couleur « {color} » : #RRGGBB attendu.").format(color=color))
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def _ycrcb(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """RVB 8 bits → (Y, Cr, Cb) BT.709, plage « studio » (16–235 / 16–240)."""
    red, green, blue = (channel / 255 for channel in rgb)
    luma = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    cb = (blue - luma) / 1.8556
    cr = (red - luma) / 1.5748
    return round(16 + 219 * luma), round(128 + 224 * cr), round(128 + 224 * cb)


def palette(fill: str, outline: str) -> list[tuple[int, int, int, int, int]]:
    """Entrées (index, Y, Cr, Cb, opacité) : 0 transparent, puis ``1 + mélange × 15 + opacité``."""
    text, edge = _rgb(fill), _rgb(outline)
    entries = [(0, 16, 128, 128, 0)]
    for mix in range(_MIX):
        t = mix / (_MIX - 1)
        rgb = (
            round(edge[0] + (text[0] - edge[0]) * t),
            round(edge[1] + (text[1] - edge[1]) * t),
            round(edge[2] + (text[2] - edge[2]) * t),
        )
        y, cr, cb = _ycrcb(rgb)
        for level in range(_OPACITY):
            alpha = round((level + 1) * 255 / _OPACITY)
            entries.append((1 + mix * _OPACITY + level, y, cr, cb, alpha))
    return entries


def quantize(picture: Picture) -> tuple[bytes, int, int, int, int] | None:
    """Image RGBA (blanc cerné de noir) → (index de palette, l, h, x, y), recadrée sur ce qui est
    visible et placée dans l'image ; ``None`` si rien n'est visible."""
    width, height = picture.width, picture.height
    if len(picture.rgba) != width * height * 4:
        raise PgsError(
            tr("Image incohérente : la taille des pixels ne correspond pas aux dimensions.")
        )
    alpha = picture.rgba[3::4]
    visible = alpha.translate(_VISIBLE_TABLE)
    first, last = visible.find(1), visible.rfind(1)
    if first < 0:
        return None
    top, bottom = first // width, last // width
    left, right = width, -1
    for row in range(top, bottom + 1):
        line = visible[row * width : (row + 1) * width]
        start, end = line.find(1), line.rfind(1)
        if start >= 0:
            left, right = min(left, start), max(right, end)
    crop_w, crop_h = right - left + 1, bottom - top + 1
    red = picture.rgba[0::4]
    rows_mix, rows_opacity, rows_mask = [], [], []
    for row in range(top, bottom + 1):
        cut = slice(row * width + left, row * width + right + 1)
        rows_mix.append(red[cut].translate(_MIX_TABLE))
        rows_opacity.append(alpha[cut].translate(_OPACITY_TABLE))
        rows_mask.append(visible[cut])
    count = crop_w * crop_h
    # Par octet : 1 + mélange × 15 + opacité ≤ 240 < 256, donc aucune retenue d'un octet à l'autre ;
    # le masque (0x00 ou 0xFF par octet) remet à 0 (transparent) ce qui n'est pas visible.
    mix = int.from_bytes(b"".join(rows_mix), "big")
    opacity = int.from_bytes(b"".join(rows_opacity), "big")
    mask_bytes = b"".join(rows_mask)
    ones = int.from_bytes(mask_bytes, "big")  # 1 par pixel visible
    mask = int.from_bytes(mask_bytes.translate(bytes([0x00, 0xFF]) + bytes(254)), "big")
    indices = ((mix * _OPACITY + opacity + ones) & mask).to_bytes(count, "big")
    return _padded(indices, crop_w, crop_h, picture.x + left, picture.y + top)


def _padded(
    indices: bytes, width: int, height: int, x: int, y: int
) -> tuple[bytes, int, int, int, int]:
    """Complète un objet trop petit par du transparent (à droite et en bas)."""
    if width >= _MIN_SIZE and height >= _MIN_SIZE:
        return indices, width, height, x, y
    new_w, new_h = max(width, _MIN_SIZE), max(height, _MIN_SIZE)
    rows = [
        indices[row * width : (row + 1) * width] + bytes(new_w - width) for row in range(height)
    ]
    rows += [bytes(new_w)] * (new_h - height)
    return b"".join(rows), new_w, new_h, x, y


def rle(indices: bytes, width: int, height: int) -> bytes:
    """Codage par plages du PGS, ligne par ligne (0 = transparent, ``00 00`` en fin de ligne)."""
    out = bytearray()
    for row in range(height):
        for match in _RUN.finditer(indices[row * width : (row + 1) * width]):
            color, length = match.group()[0], match.end() - match.start()
            while length:
                n = min(length, 0x3FFF)
                if color == 0:
                    out += bytes([0, n]) if n < 64 else bytes([0, 0x40 | n >> 8, n & 0xFF])
                elif n < 3:
                    out += bytes([color]) * n
                elif n < 64:
                    out += bytes([0, 0x80 | n, color])
                else:
                    out += bytes([0, 0xC0 | n >> 8, n & 0xFF, color])
                length -= n
        out += b"\x00\x00"
    return bytes(out)


# --------------------------------------------------------------------------- #
# Segments et horodatage
# --------------------------------------------------------------------------- #
_Segment = tuple[int, int, int, bytes]  # type, PTS et DTS voulus (90 kHz), charge


def _duration(pixels: int, rate: int) -> int:
    """Durée (tics de 90 kHz, arrondie au-dessus) du traitement de ``pixels`` au débit ``rate``."""
    return -(-90_000 * pixels // rate)


def _segment(kind: int, pts: int, dts: int, payload: bytes) -> bytes:
    if len(payload) > _MAX_SEGMENT:
        raise PgsError(tr("Segment PGS trop long."))
    header = struct.pack(">IIBH", pts & 0xFFFFFFFF, dts & 0xFFFFFFFF, kind, len(payload))
    return b"PG" + header + payload


def _stamp(segments: Sequence[_Segment]) -> bytes:
    """Écrit les segments avec des DTS strictement croissants — ffmpeg décale d'un tic, en
    avertissant, un DTS qui n'avance pas — : seul le premier peut valoir 0 ; un PTS n'est jamais
    antérieur à son DTS. Les segments d'un même ensemble, décodés au même instant, s'écartent
    ainsi d'un tic (11 µs) ; hors des toutes premières millisecondes, rien d'autre ne bouge."""
    out, previous = bytearray(), -1
    for kind, pts, dts, payload in segments:
        previous = max(dts, previous + 1)
        out += _segment(kind, max(pts, previous), previous, payload)
    return bytes(out)


def _window(x: int, y: int, width: int, height: int) -> bytes:
    return struct.pack(">BBHHHH", 1, 0, x, y, width, height)  # une fenêtre, n° 0


def _composition(
    size: tuple[int, int], number: int, state: int, position: tuple[int, int] | None
) -> bytes:
    width, height = size
    objects = [position] if position is not None else []
    data = struct.pack(
        ">HHBHBBBB", width, height, _FRAME_RATE, number & 0xFFFF, state, 0, 0, len(objects)
    )
    for x, y in objects:
        data += struct.pack(">HBBHH", 0, 0, 0, x, y)  # objet 0, fenêtre 0, ni recadré ni forcé
    return data


def _show(
    pts: int,
    size: tuple[int, int],
    number: int,
    obj: tuple[bytes, int, int, int, int],
    entries: Sequence[tuple[int, int, int, int, int]],
) -> list[_Segment]:
    """Écran présenté à ``pts`` (début d'époque) : décodé à partir de ``start`` — effacement du
    plan, ou décodage de l'objet s'il est plus long, puis transfert de la fenêtre —, objet prêt
    (ODS, fin) après son décodage, fenêtre présentée un transfert avant la composition."""
    indices, width, height, x, y = obj
    plane = _duration(size[0] * size[1], _COMPOSITION_RATE)
    transfer = _duration(width * height, _COMPOSITION_RATE)
    decode = _duration(width * height, _DECODING_RATE)
    start = pts - max(plane, decode) - transfer
    ready = start + decode
    segments: list[_Segment] = [
        (_PCS, pts, start, _composition(size, number, _EPOCH_START, (x, y))),
        (_WDS, pts - transfer, start, _window(x, y, width, height)),
        (_PDS, start, start, bytes([0, 0]) + b"".join(bytes(entry) for entry in entries)),
    ]
    coded = rle(indices, width, height)
    data = (len(coded) + 4).to_bytes(3, "big") + struct.pack(">HH", width, height) + coded
    step = _MAX_SEGMENT - 4  # place laissée par l'identifiant, la version et l'indicateur
    chunks = [data[offset : offset + step] for offset in range(0, len(data), step)]
    for k, chunk in enumerate(chunks):
        flags = (0x80 if k == 0 else 0) | (0x40 if k == len(chunks) - 1 else 0)
        segments.append((_ODS, ready, start, struct.pack(">HBB", 0, 0, flags) + chunk))
    segments.append((_END, ready, ready, b""))
    return segments


def _clear(
    pts: int, size: tuple[int, int], number: int, window: tuple[int, int, int, int]
) -> list[_Segment]:
    """Composition vide présentée à ``pts`` : efface ``window``, transférée juste avant."""
    transfer = _duration(window[2] * window[3], _COMPOSITION_RATE)
    start = pts - transfer - _MARGIN
    return [
        (_PCS, pts, start, _composition(size, number, _NORMAL, None)),
        (_WDS, pts - transfer, start, _window(*window)),
        (_END, pts - _MARGIN, pts - _MARGIN, b""),
    ]


def _opening(size: tuple[int, int]) -> list[_Segment]:
    """Composition vide à 0 s, début d'époque sans fenêtre : ouvre le flux."""
    return [
        (_PCS, 0, 0, _composition(size, 0, _EPOCH_START, None)),
        (_WDS, 0, 0, b"\x00"),  # aucune fenêtre
        (_END, 0, 0, b""),
    ]


# --------------------------------------------------------------------------- #
# Écriture
# --------------------------------------------------------------------------- #
def write_pgs(
    path: Path,
    displays: Sequence[Display],
    *,
    size: tuple[int, int] = (1920, 1080),
    fill: str = "#FFFFFF",
    outline: str = "#000000",
) -> PgsStats:
    """Écrit le flux ``.sup`` des écrans ``displays`` (dans l'ordre, sans chevauchement)."""
    entries = palette(fill, outline)
    segments = _opening(size)
    number, compositions, written = 1, 1, 0
    previous_start: float | None = None
    for position, display in enumerate(displays):
        picture = display.picture
        if (
            picture.x < 0
            or picture.y < 0
            or (picture.x + picture.width > size[0] or picture.y + picture.height > size[1])
        ):
            raise PgsError(
                tr("Image hors du cadre {width}×{height} à {start:.3f} s.").format(
                    width=size[0], height=size[1], start=display.start
                )
            )
        if display.end <= display.start:
            raise PgsError(tr("Écran sans durée à {start:.3f} s.").format(start=display.start))
        if previous_start is not None and display.start < previous_start + MIN_GAP_S - 1e-9:
            raise PgsError(
                tr("Écrans trop rapprochés à {start:.3f} s.").format(start=display.start)
            )
        obj = quantize(picture)
        if obj is None:
            continue
        indices, width, height, x, y = obj
        x, y = min(x, size[0] - width), min(y, size[1] - height)  # objet complété : dans le cadre
        placed = (indices, width, height, x, y)
        segments += _show(_pts(display.start), size, number, placed, entries)
        number, compositions, written = number + 1, compositions + 1, written + 1
        previous_start = display.start
        following = displays[position + 1] if position + 1 < len(displays) else None
        if following is not None and following.start < display.end:
            raise PgsError(
                tr("Écrans qui se chevauchent à {start:.3f} s.").format(start=following.start)
            )
        if following is None or following.start - display.end >= MIN_GAP_S:
            segments += _clear(_pts(display.end), size, number, (x, y, width, height))
            number, compositions = number + 1, compositions + 1
    data = _stamp(segments)
    path.write_bytes(data)
    return PgsStats(displays=written, compositions=compositions, size_bytes=len(data))


def _pts(seconds: float) -> int:
    return round(seconds * 90_000)
