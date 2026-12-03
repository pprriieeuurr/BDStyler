"""Fabrique le disque de qualification de BDStyler : médias d'essai → projet → BDMV → ISO.

    .venv\\Scripts\\python tools\\make_qualification_disc.py [--out DOSSIER] [--quick] [--draft]

Étapes :

1. **médias d'essai** (ffmpeg) : deux vidéos 1080p 23,976 i/s dont l'image porte, incrustés, le
   titre, le chapitre en cours avec son début attendu et le temps écoulé ; une tonalité par piste
   audio (AC-3 2.0 recopiée, AAC 5.1 convertie en AC-3 5.1) ; une piste de sous-titres texte et une
   piste PGS intégrées au film, deux fichiers SRT à part (``bdstyler.core.qualification``) ;
2. **projet** ``essai.bdstyler`` (ouvrable dans BDStyler) et **compilation** par la chaîne de
   l'application (``core.pipeline``) : dossier ``BDSTYLER_ESSAI/`` et image ``BDSTYLER_ESSAI.iso`` ;
3. **contrôles logiciels** avant toute gravure : flux de chaque clip (H.264 High 4.1, pistes audio,
   pistes PGS), ATS, paquets PES bornés hors vidéo, sous-titres affichés par le décodeur de ffmpeg
   à leur instant, libbluray sur le dossier et sur l'image ;
4. **fiche de test** ``fiche-de-test.md`` : identité du disque (SHA-256), résultat des contrôles, et
   la grille à remplir devant la platine (copiée de ``docs/QUALIFICATION.md``).

``--quick`` : titres courts (≈ 1 min en tout) pour vérifier l'outil lui-même — sans contrôle
libbluray, qui ignore les titres de moins de 180 s. ``--draft`` : encodage rapide, **non
conforme** : ne pas graver. Code de retour : 0 si tous les contrôles passent.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import itertools
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows" if sys.platform == "win32" else "offscreen")

from PySide6.QtGui import QFontDatabase, QGuiApplication

from bdstyler import __version__
from bdstyler.bdmv.ats import ats_regressions
from bdstyler.bdmv.pes_check import pes_stamps, unbounded_pes
from bdstyler.bdmv.pgs import Display, write_pgs
from bdstyler.core import media_import
from bdstyler.core import qualification as q
from bdstyler.core.pipeline import (
    CompileSettings,
    Outcome,
    default_iso_backend,
    default_writer,
    execute,
    prepare,
)
from bdstyler.core.project_io import save_project
from bdstyler.gui.menu_raster import render_menu_assets
from bdstyler.gui.subtitle_raster import render_screen
from bdstyler.subtitles import SubtitleStyle, parse_srt, screens

ROOT = Path(__file__).resolve().parent.parent
GRID = ROOT / "docs" / "QUALIFICATION.md"
GRID_START, GRID_END = "<!-- grille -->", "<!-- /grille -->"
FONTS = (
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arialbd.ttf",
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf",
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    Path("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
)
FPS = "24000/1001"


class QualificationError(RuntimeError):
    """L'outil ne peut pas continuer ; le message dit pourquoi."""


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


# --------------------------------------------------------------------------- #
# Outils externes
# --------------------------------------------------------------------------- #
def tool(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise QualificationError(f"« {name} » est introuvable dans le PATH.")
    return path


def run(command: list[str], *, cwd: Path | None = None, timeout: float = 1800) -> str:
    done = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, check=False,
    )  # fmt: skip
    if done.returncode != 0:
        raise QualificationError(f"{Path(command[0]).name} a échoué : {done.stderr.strip()[-600:]}")
    return done.stdout


def check_prerequisites() -> Path:
    ffmpeg = tool("ffmpeg")
    tool("ffprobe")
    encoders = run([ffmpeg, "-hide_banner", "-encoders"])
    filters = run([ffmpeg, "-hide_banner", "-filters"])
    if "libx264" not in encoders:
        raise QualificationError("ffmpeg doit être compilé avec libx264.")
    if re.search(r"\bdrawtext\b", filters) is None:
        raise QualificationError("ffmpeg doit avoir le filtre drawtext (libfreetype).")
    for module in ("bdmvkit", "udfkit"):
        try:
            importlib.metadata.version(module)
        except importlib.metadata.PackageNotFoundError as exc:
            raise QualificationError(
                f'La bibliothèque « {module} » manque : pip install -e ".[dev,disc]".'
            ) from exc
    font = next((path for path in FONTS if path.is_file()), None)
    if font is None:
        raise QualificationError("Aucune police TrueType trouvée pour incruster le texte.")
    return font


# --------------------------------------------------------------------------- #
# Médias d'essai
# --------------------------------------------------------------------------- #
def drawtext(textfile: str, size: int, x: str, y: str, enable: str | None = None) -> str:
    """Filtre ``drawtext`` (police et texte lus dans des fichiers : aucun échappement délicat)."""
    options = [
        "fontfile=police.ttf", f"textfile={textfile}", f"fontsize={size}", "fontcolor=white",
        "box=1", "boxcolor=black@0.65", "boxborderw=18", f"x={x}", f"y={y}",
    ]  # fmt: skip
    if enable is not None:
        options.append(f"enable='{enable}'")
    return "drawtext=" + ":".join(options)


def picture(
    folder: Path, source: str, seconds: int, heading: str, chapters: tuple[int, ...], key: str
) -> str:
    """Graphe lavfi d'une image d'essai : mire, titre, chapitre en cours, temps écoulé."""
    (folder / f"{key}_titre.txt").write_text(heading, encoding="utf-8")
    (folder / "temps.txt").write_text("Temps %{pts:hms}", encoding="utf-8")
    layers = [
        f"{source}=size=1920x1080:rate={FPS}:duration={seconds}",
        drawtext(f"{key}_titre.txt", 52, "60", "50"),
        drawtext("temps.txt", 52, "w-text_w-60", "50"),
    ]
    bounds = [*chapters, seconds]
    for number, (start, end) in enumerate(itertools.pairwise(bounds), 1):
        name = f"{key}_chapitre{number}.txt"
        (folder / name).write_text(
            f"CHAPITRE {number} / {len(chapters)}\nDébut attendu : {q.clock(start)}",
            encoding="utf-8",
        )
        layers.append(
            drawtext(name, 96, "(w-text_w)/2", "(h-text_h)/2-80", f"between(t,{start},{end})")
        )
    return ",".join(layers)


def sine(frequency: int, seconds: int, *, beeps: bool = False) -> list[str]:
    beep = ":beep_factor=2" if beeps else ""
    graph = f"sine=frequency={frequency}{beep}:sample_rate=48000:duration={seconds}"
    return ["-f", "lavfi", "-i", graph]


def render_pgs(srt_text: str, out: Path) -> None:
    """Piste PGS d'essai, par la chaîne de sous-titres de BDStyler elle-même."""
    style = SubtitleStyle()
    displays = []
    for shot in screens(parse_srt(srt_text).cues):
        image = render_screen(shot.blocks, style)
        if image is None:
            raise QualificationError("Le rendu des sous-titres n'a rien dessiné (police ?).")
        displays.append(Display(shot.start, shot.end, image))
    write_pgs(out, displays)


def make_media(folder: Path, font: Path, spec: q.QualificationSpec) -> q.QualificationSources:
    ffmpeg = tool("ffmpeg")
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(font, folder / "police.ttf")
    sources = q.QualificationSources(
        film=folder / "film.mkv",
        bonus=folder / "bonus.mkv",
        film_srt=folder / "film.fr.srt",
        bonus_srt=folder / "bonus.fr.srt",
        bonus_srt_en=folder / "bonus.en.srt",
    )
    sources.film_srt.write_text(q.film_subtitles_fr(spec), encoding="utf-8")
    sources.bonus_srt.write_text(q.bonus_subtitles_fr(spec), encoding="utf-8")
    sources.bonus_srt_en.write_text(q.bonus_subtitles_en(spec), encoding="utf-8")
    english = folder / "film.en.srt"
    english.write_text(q.film_subtitles_en(spec), encoding="utf-8")
    german = folder / "film.de.sup"
    render_pgs(q.film_subtitles_de(spec), german)

    film_graph = picture(
        folder, "testsrc2", spec.film_seconds, "TITRE 1 · FILM D'ESSAI", spec.film_chapters, "film"
    )
    print("  film d'essai…", flush=True)
    run(
        [
            ffmpeg, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", film_graph,
            *sine(q.FILM_FRENCH_TONE, spec.film_seconds),
            *sine(q.FILM_ENGLISH_TONE, spec.film_seconds, beeps=True),
            "-i", english.name, "-i", german.name,
            "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:s", "-map", "4:s",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a:0", "ac3", "-b:a:0", "192k", "-ac:a:0", "2",
            "-c:a:1", "aac", "-b:a:1", "384k", "-ac:a:1", "6",
            "-c:s:0", "srt", "-c:s:1", "copy",
            "-metadata:s:a:0", "language=fre", "-metadata:s:a:0", "title=Français 2.0 · 440 Hz",
            "-metadata:s:a:1", "language=eng", "-metadata:s:a:1", "title=English 5.1 · 880 Hz",
            "-metadata:s:s:0", "language=eng", "-metadata:s:s:0", "title=English (texte)",
            "-metadata:s:s:1", "language=ger", "-metadata:s:s:1", "title=Deutsch (PGS)",
            str(sources.film),
        ],
        cwd=folder,
    )  # fmt: skip
    bonus_graph = picture(
        folder, "smptehdbars", spec.bonus_seconds, "TITRE 2 · BONUS", spec.bonus_chapters, "bonus"
    )
    print("  bonus…", flush=True)
    run(
        [
            ffmpeg, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", bonus_graph,
            *sine(q.BONUS_TONE, spec.bonus_seconds),
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "ac3", "-b:a", "192k", "-ac", "2",
            "-metadata:s:a:0", "language=fre", "-metadata:s:a:0", "title=Français 2.0 · 660 Hz",
            str(sources.bonus),
        ],
        cwd=folder,
    )  # fmt: skip
    (folder / "police.ttf").unlink()  # copie de travail pour drawtext : inutile ensuite
    return sources


# --------------------------------------------------------------------------- #
# Contrôles logiciels
# --------------------------------------------------------------------------- #
def streams(path: Path) -> list[dict[str, object]]:
    output = run(
        [
            tool("ffprobe"), "-v", "error", "-show_entries",
            "stream=index,id,codec_name,profile,level,width,height,channels,bit_rate"
            ":stream_tags=language",
            "-of", "json", str(path),
        ]
    )  # fmt: skip
    found = json.loads(output).get("streams", [])
    # ffprobe montre parfois un flux « fantôme » 0x1FFF hors programme : on l'écarte
    return [s for s in found if s.get("id") != "0x1fff"]


def check_clip(clip: Path, *, audio: dict[str, int], subtitles: int) -> list[Check]:
    """Flux d'un clip : vidéo conforme, pistes audio attendues (PID → canaux), pistes PGS, ATS."""
    found = streams(clip)
    checks: list[Check] = []
    video = [s for s in found if s.get("codec_name") == "h264"]
    v = video[0] if video else {}
    checks.append(
        Check(
            f"{clip.name} : vidéo H.264 High 4.1, 1920×1080",
            (v.get("profile"), v.get("level"), v.get("width"), v.get("height"))
            in (("High", 41, 1920, 1080),),
            f"{v.get('profile')} {v.get('level')} {v.get('width')}×{v.get('height')}",
        )
    )
    got_audio = {
        str(s.get("id")): int(str(s.get("channels") or 0))
        for s in found
        if s.get("codec_name") == "ac3"
    }
    checks.append(
        Check(
            f"{clip.name} : pistes audio AC-3 (PID : canaux)",
            got_audio == audio,
            ", ".join(f"{pid} : {ch}" for pid, ch in sorted(got_audio.items())) or "aucune",
        )
    )
    pg = sorted(str(s.get("id")) for s in found if s.get("codec_name") == "hdmv_pgs_subtitle")
    expected_pg = [f"0x{0x1200 + k:04x}" for k in range(subtitles)]
    checks.append(Check(f"{clip.name} : pistes PGS", pg == expected_pg, ", ".join(pg) or "aucune"))
    regressions = ats_regressions(clip)
    checks.append(
        Check(f"{clip.name} : ATS croissants", regressions == 0, f"{regressions} recul(s)")
    )
    return checks


def gray_frame(clip: Path, at: float, subtitle: int | None) -> bytes:
    graph = (
        f"[0:v:0][0:s:{subtitle}]overlay,scale=480:270[v]"
        if subtitle is not None
        else "[0:v:0]scale=480:270[v]"
    )
    done = subprocess.run(
        [
            tool("ffmpeg"), "-hide_banner", "-v", "error", "-i", str(clip), "-filter_complex",
            graph, "-map", "[v]", "-ss", f"{at:.3f}", "-frames:v", "1", "-f", "rawvideo",
            "-pix_fmt", "gray", "-",
        ],
        capture_output=True, timeout=300, check=True,
    )  # fmt: skip
    return done.stdout


def subtitle_visible(clip: Path, at: float, subtitle: int) -> int:
    """Pixels changés par la piste ``subtitle`` à l'instant ``at`` (0 : rien d'affiché)."""
    plain, covered = gray_frame(clip, at, None), gray_frame(clip, at, subtitle)
    return sum(1 for a, b in zip(plain, covered, strict=False) if abs(a - b) > 40)


def check_subtitles(film: Path, bonus: Path) -> list[Check]:
    """Le décodeur PGS de ffmpeg affiche chaque piste pendant un sous-titre, et rien entre deux."""
    checks = []
    first = 5.0  # premier sous-titre numéroté de chaque piste du film : 0:05 → 0:09
    for track, label in ((0, "FR (fichier SRT)"), (1, "EN (texte de la vidéo)"), (2, "DE (PGS)")):
        shown, hidden = subtitle_visible(film, first + 1, track), subtitle_visible(film, 2.0, track)
        checks.append(
            Check(
                f"film : sous-titres {label} affichés à l'heure",
                shown > 200 and hidden == 0,
                f"{shown} px à {q.clock(first + 1)}, {hidden} px à 0:02",
            )
        )
    split = 37.0  # FR n° 4 (0:35 → 0:39) : deux lignes, objet de plus de 64 Kio en deux segments
    shown = subtitle_visible(film, split, 0)
    checks.append(
        Check(
            "film : sous-titre FR n° 4 (objet en plusieurs segments) affiché",
            shown > 200,
            f"{shown} px à {q.clock(split)}",
        )
    )
    for track, label in ((0, "FR (piste 1)"), (1, "EN (piste 2, au lancement)")):
        shown = subtitle_visible(bonus, 2.0, track)
        checks.append(
            Check(f"bonus : sous-titres {label} dès 0:01", shown > 200, f"{shown} px à 0:02")
        )
    return checks


def check_pes(stream_dir: Path) -> list[Check]:
    """Aucun paquet PES « non borné » (longueur 0) hors vidéo : ffmpeg en écrivait pour les
    segments PGS de plus de 64 Kio, et une platine y a perdu ses sous-titres (QUALIFICATION, C9)."""
    clips = sorted(stream_dir.glob("*.m2ts"))
    found = [(clip.name, item) for clip in clips for item in unbounded_pes(clip)]
    detail = ", ".join(
        f"{name} : PID 0x{item.pid:04X}, paquet n° {item.packet}, {item.size} octets"
        for name, item in found[:3]
    )
    return [
        Check(
            "paquets PES bornés hors vidéo (son, sous-titres, menus)",
            not found,
            detail or f"{len(clips)} clips relus, aucun paquet non borné",
        )
    ]


#: Pistes PG du film rendues par BDStyler (``bdmv/pgs.py``) ; l'allemande (0x1202) est recopiée.
RENDERED_PG = {0x1200: "FR", 0x1201: "EN"}
PLANE_CLEARING_MS = 64.8  # effacement d'un plan 1920 × 1080 à 256 Mb/s (modèle de décodeur PG)


def check_pg_timing(film: Path) -> list[Check]:
    """Les pistes PG rendues par BDStyler portent, dans le clip fini, l'horodatage du modèle de
    décodeur : chaque composition (PCS) se décode avant son affichage (DTS), un écran au moins le
    temps d'effacer le plan, et les instants de décodage ne reculent jamais. Le disque n° 2 n'avait
    pas de DTS ; ses sous-titres FR n° 4 et suivants n'ont paru qu'un éclair (QUALIFICATION, C9)."""
    checks = []
    for pid, label in RENDERED_PG.items():
        stamps = pes_stamps(film, pid)
        decoded = [s.dts if s.dts is not None else s.pts for s in stamps]
        ordered = None not in decoded and all(
            b > a for a, b in itertools.pairwise(d for d in decoded if d is not None)
        )
        compositions = [s for s in stamps if s.first == 0x16][1:]  # l'ouverture, à 0 s : PTS seul
        leads = [
            (s.pts - s.dts) / 90 for s in compositions if s.pts is not None and s.dts is not None
        ]
        timed = bool(leads) and len(leads) == len(compositions) and min(leads) > 0
        checks.append(
            Check(
                f"film : sous-titres {label} horodatés selon le modèle de décodeur (DTS)",
                ordered and timed and max(leads) >= PLANE_CLEARING_MS,
                f"{len(leads)}/{len(compositions)} compositions avec DTS, décodées "
                f"{min(leads, default=0):.1f} à {max(leads, default=0):.1f} ms avant l'affichage"
                + ("" if ordered else " ; DTS qui reculent"),
            )
        )
    return checks


def _seconds(text: str) -> int:
    hours, minutes, seconds = (int(part) for part in text.split(":"))
    return hours * 3600 + minutes * 60 + seconds


def check_libbluray(target: Path, spec: q.QualificationSpec) -> list[Check]:
    """libbluray (via ``ffprobe bluray:``) : titres listés avec leur durée, pistes du film."""
    ffprobe = tool("ffprobe")
    listing = subprocess.run(
        [ffprobe, "-v", "info", f"bluray:{target}"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
    )  # fmt: skip
    playlists = re.findall(r"playlist (\d{5})\.mpls \((\d+:\d{2}:\d{2})\)", listing.stderr)
    durations = sorted(_seconds(duration) for _, duration in playlists)
    wanted = sorted((spec.bonus_seconds, spec.film_seconds))
    listed = len(durations) == 2 and all(
        abs(got - want) <= 2 for got, want in zip(durations, wanted, strict=True)
    )
    checks = [
        Check(
            f"libbluray ({target.name}) : les deux titres, à leur durée",
            listed,
            ", ".join(f"{name}.mpls {duration}" for name, duration in playlists) or "aucun",
        )
    ]
    done = subprocess.run(
        [
            ffprobe, "-v", "error", "-playlist", "1", "-show_entries", "stream=id,codec_name",
            "-of", "json", f"bluray:{target}",
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
    )  # fmt: skip
    found = json.loads(done.stdout or "{}").get("streams", []) if done.returncode == 0 else []
    # le flux « fantôme » 0x1FFF que ffprobe ajoute parfois n'existe pas dans le disque
    codecs = [s.get("codec_name") for s in found if s.get("id") != "0x1fff"]
    checks.append(
        Check(
            f"libbluray ({target.name}) : pistes du film",
            codecs.count("ac3") == 2 and codecs.count("hdmv_pgs_subtitle") == 3,
            ", ".join(map(str, codecs)) or "aucune",
        )
    )
    return checks


#: Codes de langue que les listes de lecture du disque d'essai doivent déclarer, dans l'ordre
#: (table des flux : audio, puis sous-titres).
LANGUAGES = {
    "00001.mpls": ["fre", "eng", "fre", "eng", "ger"],
    "00002.mpls": ["fre", "fre", "eng"],
}


def check_languages(disc: Path) -> list[Check]:
    """Langues déclarées par chaque liste de lecture (table STN) : celles que la platine affiche."""
    checks = []
    for name, wanted in LANGUAGES.items():
        data = (disc / "BDMV" / "PLAYLIST" / name).read_bytes()
        found = [code.decode() for code in re.findall(rb"fre|eng|ger", data)]
        checks.append(
            Check(f"{name} : langues des pistes (audio, puis sous-titres)", found == wanted,
                  ", ".join(found) or "aucune")
        )  # fmt: skip
    return checks


# --------------------------------------------------------------------------- #
# Fiche de test
# --------------------------------------------------------------------------- #
def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def grid() -> str:
    text = GRID.read_text(encoding="utf-8")
    start, end = text.find(GRID_START), text.find(GRID_END)
    if start < 0 or end < 0:
        raise QualificationError(f"Marques {GRID_START} / {GRID_END} absentes de {GRID.name}.")
    return text[start + len(GRID_START) : end].strip()


def write_sheet(
    out: Path,
    iso: Path | None,
    checks: list[Check],
    spec: q.QualificationSpec,
    *,
    draft: bool,
    elapsed: float,
    made: datetime,
    stamp: str,
) -> Path:
    versions = {
        "BDStyler": __version__,
        "bdmvkit": importlib.metadata.version("bdmvkit"),
        "udfkit": importlib.metadata.version("udfkit"),
        "ffmpeg": run([tool("ffmpeg"), "-hide_banner", "-version"]).splitlines()[0],
        "Système": f"{platform.system()} {platform.release()} ({platform.machine()})",
    }
    lines = [
        "# Fiche de test — disque de qualification BDStyler",
        "",
        f"Fabriqué le {made:%d/%m/%Y à %H:%M} en {q.clock(elapsed)}. Repère écrit en bas à droite"
        f" du menu principal : « {stamp} » (il distingue ce disque d'un autre disque d'essai).",
        "",
    ]
    if draft:
        lines += ["> ⚠ **Mode brouillon : vidéo NON conforme — ne pas graver.**", ""]
    lines += ["| Élément | Valeur |", "| --- | --- |"]
    lines += [f"| {name} | {value} |" for name, value in versions.items()]
    if iso is not None:
        lines += [
            f"| Image | `{iso.name}` — {iso.stat().st_size:,} octets |".replace(",", " "),
            f"| SHA-256 | `{sha256(iso)}` |",
        ]
    lines += [
        "",
        "## Contrôles logiciels (faits avant gravure)",
        "",
        "| Contrôle | Résultat | Détail |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {c.name} | {'✓' if c.ok else '✗'} | {c.detail} |" for c in checks]
    lines += [
        "",
        "## Platine, disque et gravure",
        "",
        "| Élément | À remplir |",
        "| --- | --- |",
        "| Platine (marque, modèle) | |",
        "| Version du micrologiciel | |",
        "| Disque (BD-R / BD-RE, marque) | |",
        "| Logiciel et vitesse de gravure | |",
        "| Téléviseur / amplificateur (son 5.1 ?) | |",
        "",
        grid(),
        "",
    ]
    sheet = out / "fiche-de-test.md"
    sheet.write_text("\n".join(lines), encoding="utf-8")
    return sheet


# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "out" / "qualification")
    parser.add_argument("--quick", action="store_true", help="titres courts (vérifier l'outil)")
    parser.add_argument("--draft", action="store_true", help="encodage rapide, NON conforme")
    parser.add_argument("--no-iso", action="store_true", help="dossier du disque seulement")
    args = parser.parse_args(argv)
    spec = q.QUICK if args.quick else q.FULL
    out: Path = args.out.resolve()
    started, made = time.monotonic(), datetime.now()
    stamp = f"fabriqué le {made:%d/%m/%Y à %H:%M}"
    try:
        if out.exists() and any(out.iterdir()):
            raise QualificationError(f"« {out} » n'est pas vide : choisissez un autre dossier.")
        font = check_prerequisites()
        _app = QGuiApplication.instance() or QGuiApplication([])  # gardée en vie jusqu'au bout
        if not QFontDatabase.families():
            QFontDatabase.addApplicationFont(str(font))
        print("1/4 Médias d'essai", flush=True)
        sources = make_media(out / "medias", font, spec)

        print("2/4 Projet et compilation", flush=True)
        film_info = media_import.analyze(sources.film).info
        bonus_info = media_import.analyze(sources.bonus).info
        if film_info is None or bonus_info is None:
            raise QualificationError("L'analyse des médias d'essai a échoué.")
        project = q.build_project(
            sources, film_info=film_info, bonus_info=bonus_info, spec=spec, stamp=stamp
        )
        save_project(project, out / "essai.bdstyler")
        disc = out / q.VOLUME_LABEL
        iso = None if args.no_iso else out / f"{q.VOLUME_LABEL}.iso"
        job = prepare(
            project,
            CompileSettings(disc, iso, draft=args.draft),
            render_assets=render_menu_assets,
            writer=default_writer(),
            iso_backend=default_iso_backend(),
            render_subtitles=render_screen,
        )
        for warning in job.warnings:
            print(f"  ⚠ {warning}")
        shown = {"step": ""}

        def progress(message: str, fraction: float) -> None:
            if message != shown["step"]:
                shown["step"] = message
                print(f"  {fraction:6.1%}  {message}", flush=True)

        report = execute(job, progress=progress)
        if report.outcome is not Outcome.SUCCEEDED:
            raise QualificationError(report.message)
        print(f"  {report.message}", flush=True)

        print("3/4 Contrôles logiciels", flush=True)
        stream_dir = disc / "BDMV" / "STREAM"
        film_clip, bonus_clip = stream_dir / "00001.m2ts", stream_dir / "00002.m2ts"
        checks = check_clip(film_clip, audio={"0x1100": 2, "0x1101": 6}, subtitles=3)
        checks += check_clip(bonus_clip, audio={"0x1100": 2}, subtitles=2)
        checks += check_pes(stream_dir)
        checks += check_pg_timing(film_clip)
        checks += check_subtitles(film_clip, bonus_clip)
        checks += check_languages(disc)
        if spec is q.FULL:
            checks += check_libbluray(disc, spec)
            if iso is not None:
                checks += check_libbluray(iso, spec)
        if report.iso is not None:
            checks.append(
                Check(
                    "image ISO relue et vérifiée (udfkit)",
                    report.iso.verified,
                    f"empreinte SHA-256 du manifeste : {report.iso.sha256[:16]}…",
                )
            )
        for check in checks:
            print(f"  {'✓' if check.ok else '✗'} {check.name} — {check.detail}", flush=True)

        print("4/4 Fiche de test", flush=True)
        sheet = write_sheet(
            out,
            iso,
            checks,
            spec,
            draft=args.draft,
            elapsed=time.monotonic() - started,
            made=made,
            stamp=stamp,
        )
    except QualificationError as exc:
        print(f"ÉCHEC : {exc}", file=sys.stderr)
        return 2
    failed = [check for check in checks if not check.ok]
    print(f"\nFiche : {sheet}\nDisque : {disc}" + (f"\nImage : {iso}" if iso else ""))
    print("RÉSULTAT : " + ("tout passe" if not failed else f"{len(failed)} contrôle(s) en échec"))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
