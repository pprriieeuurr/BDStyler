"""Ce que ffmpeg fait d'un segment PGS trop long — et pourquoi ``bdmv/pgs.py`` découpe sous 0xFFEF.

ffmpeg range chaque segment d'un ``.sup`` dans son propre paquet PES. Si le segment ne tient pas
dans les 16 bits de longueur du PES, ffmpeg écrit une longueur 0 (« non bornée »), que la norme
MPEG-2 réserve à la vidéo : une platine a perdu ainsi un sous-titre, puis les suivants (C9).
Le premier test fige ce comportement de ffmpeg (et la vigilance du juge) ; le second vérifie qu'une
piste écrite par BDStyler, même avec un objet de plus de 200 Kio, n'en produit aucun. Le dernier
vérifie que ffmpeg reporte tels quels dans les PES les PTS et DTS du modèle de décodeur.
"""

from __future__ import annotations

import shutil
import struct
import subprocess
from pathlib import Path

import pytest

from bdstyler.bdmv.pes_check import unbounded_pes
from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.subtitles import Picture

FFMPEG = shutil.which("ffmpeg")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not FFMPEG, reason="ffmpeg requis")]


def segment(kind: int, seconds: float, payload: bytes) -> bytes:
    return b"PG" + struct.pack(">IIBH", round(seconds * 90_000), 0, kind, len(payload)) + payload


def mux(tmp_path: Path, sup: Path) -> Path:
    """Le multiplexage de ``bdmv/bdmvkit_writer.py`` réduit à l'essentiel : image, piste copiée."""
    assert FFMPEG is not None
    out = tmp_path / "clip.m2ts"
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:size=1920x1080:rate=24000/1001:duration=3",
            "-i", str(sup), "-map", "0:v", "-map", "1:s",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:s", "copy",
            "-f", "mpegts", "-mpegts_m2ts_mode", "1", str(out),
        ],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    return out


def test_ffmpeg_leaves_a_too_long_segment_unbounded(tmp_path: Path) -> None:
    sup = tmp_path / "trop-long.sup"
    oversized = struct.pack(">HBB", 0, 0, 0x80) + b"\x55" * (0xFFFF - 4)  # charge 0xFFFF
    sup.write_bytes(segment(0x16, 0.0, b"\x00" * 11) + segment(0x15, 1.0, oversized))
    (found,) = unbounded_pes(mux(tmp_path, sup))
    assert found.stream_id == 0xBD and found.size == 3 + 5 + 3 + 0xFFFF  # en-tête, PTS, segment


def pes_timestamps(clip: Path) -> list[tuple[int, int, int | None]]:
    """(type de segment, PTS, DTS ou ``None``) de chaque PES du flux PG (« private stream 1 »)."""

    def stamp(field: bytes) -> int:
        return (
            (field[0] >> 1 & 7) << 30 | field[1] << 22 | (field[2] >> 1) << 15
            | field[3] << 7 | field[4] >> 1
        )  # fmt: skip

    data, found = clip.read_bytes(), []
    for offset in range(0, len(data), 192):
        packet = data[offset + 4 : offset + 192]
        if not packet[1] & 0x40:  # pas de début de PES
            continue
        start = 4 + (1 + packet[4] if packet[3] & 0x20 else 0)
        pes = packet[start:]
        if pes[:4] != bytes([0, 0, 1, 0xBD]):
            continue
        flags, length = pes[7], pes[8]
        dts = stamp(pes[14:19]) if flags & 0x40 else None
        found.append((pes[9 + length], stamp(pes[9:14]), dts))
    return found


def test_ffmpeg_keeps_the_decoder_timestamps(tmp_path: Path) -> None:
    """Aux mêmes écarts près (ffmpeg décale tout le flux d'une constante) : DTS des segments qui en
    ont un distinct de leur PTS, et aucun DTS ajouté ni déplacé — ceux du ``.sup`` croissent déjà
    strictement. Objet 1691 × 188 : décodage commencé 6727 tics avant l'affichage."""
    sup = tmp_path / "piste.sup"
    white = bytes([255]) * (1691 * 188 * 4)
    write_pgs(sup, [Display(1.0, 2.0, Picture(white, 1691, 188, 114, 850))])
    found = pes_timestamps(mux(tmp_path, sup))
    origin = found[0][1]  # ouverture, à 0 s dans le .sup

    def moved(value: int | None) -> int | None:
        return None if value is None else value - origin

    start, transfer, decode = 90_000 - 6727, 895, 1789
    assert [(kind, moved(pts), moved(dts)) for kind, pts, dts in found] == [
        (0x16, 0, None), (0x17, 1, None), (0x80, 2, None),  # ouverture : PTS = DTS
        (0x16, 90_000, start),  # PCS : affichage à 1 s
        (0x17, 90_000 - transfer, start + 1),  # WDS
        (0x14, start + 2, None),  # PDS
        (0x15, start + decode, start + 3),  # ODS
        (0x80, start + decode, None),  # fin
        (0x16, 180_000, 180_000 - transfer - 90),  # effacement à 2 s
        (0x17, 180_000 - transfer, 180_000 - transfer - 89),
        (0x80, 180_000 - 90, None),
    ]  # fmt: skip


def test_a_track_written_by_bdstyler_stays_bounded(tmp_path: Path) -> None:
    noisy = bytes([255, 255, 255, 255, 0, 0, 0, 255]) * (1800 * 120 // 2)  # ≈ 216 Kio codés
    sup = tmp_path / "piste.sup"
    write_pgs(sup, [Display(1.0, 2.0, Picture(noisy, 1800, 120, 60, 900))])
    assert unbounded_pes(mux(tmp_path, sup)) == []
