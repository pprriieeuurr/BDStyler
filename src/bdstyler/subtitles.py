"""Sous-titres texte : lecture des fichiers SRT et mise à plat du minutage.

Module feuille, comme ``tasks.py`` : il n'importe rien du projet ni de Qt, pour servir aussi bien
à l'interface (aperçu, nombre de sous-titres) qu'à la compilation (rendu en images PGS).

Trois étapes :

* :func:`read_srt` / :func:`parse_srt` : texte SRT → :class:`Cue` (début, fin, lignes stylées,
  alignement). La lecture est tolérante — fichiers sans ligne vide entre les blocs, numéros
  absents, heures sur un chiffre, point au lieu de virgule, encodage UTF-8, UTF-16 ou
  Windows-1252 — et compte ce qu'elle ignore (minutage illisible ou inversé, texte vide) au lieu
  d'échouer ;
* styles reconnus : ``<i>``, ``<b>``, ``<u>`` (et ``{\\i1}``, ``{\\b1}``, ``{\\u1}``), alignement
  ``{\\anN}`` (pavé numérique, 2 = en bas au centre) ; les couleurs (``<font>``) et les autres
  balises sont retirées, leur texte gardé ;
* :func:`screens` : les sous-titres qui se chevauchent sont **fusionnés** en « écrans » successifs
  qui ne se chevauchent plus (un flux PGS n'affiche qu'une composition à la fois) : pendant un
  chevauchement, les deux textes sont affichés ensemble, le plus récent au-dessus (comme libass).
  Les écrans trop courts pour être lus — et pour qu'un lecteur ait le temps de les décoder — sont
  écartés.
"""

from __future__ import annotations

import codecs
import itertools
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from bdstyler.i18n import tr

__all__ = [
    "MIN_DISPLAY_S",
    "Block",
    "Cue",
    "Line",
    "ParsedSubtitles",
    "Picture",
    "Screen",
    "Span",
    "SubtitleError",
    "SubtitleStyle",
    "decode_text",
    "parse_srt",
    "read_srt",
    "screens",
]

#: Durée minimale d'un écran (s) : en dessous, illisible, et un lecteur Blu-ray a besoin d'environ
#: cinq images entre deux compositions de sous-titres pour décoder la suivante.
MIN_DISPLAY_S = 0.2
#: Alignement par défaut (pavé numérique, comme ``{\\anN}``) : en bas, au centre.
BOTTOM_CENTER = 2

_TIMING = re.compile(
    r"^\s*(?P<start>\d{1,3}:\d{1,2}(?::\d{1,2})?(?:[.,]\d{1,3})?)\s*-->\s*"
    r"(?P<end>\d{1,3}:\d{1,2}(?::\d{1,2})?(?:[.,]\d{1,3})?)"
)
_INDEX = re.compile(r"^\s*\d+\s*$")
#: Balises reconnues : ``<i>``, ``<b>``, ``<u>``, ``<s>``, ``<font …>``, ``<br>``, et les blocs
#: ASS ``{\…}`` ; tout autre ``<…>`` (« a < b ») ou ``{…}`` reste du texte.
_TAG = re.compile(r"<(/?)(i|b|u|s|font|br)\b[^>]*>|\{(\\[^}]*)\}", re.IGNORECASE)
_OVERRIDE = re.compile(r"\\([a-zA-Z]+)(\d*)")


class SubtitleError(ValueError):
    """Fichier de sous-titres illisible ; le message s'adresse à l'utilisateur."""


# --------------------------------------------------------------------------- #
# Données
# --------------------------------------------------------------------------- #
@dataclass(frozen=True, slots=True)
class Span:
    """Morceau de ligne d'un même style."""

    text: str
    italic: bool = False
    bold: bool = False
    underline: bool = False


#: Une ligne de sous-titre : des morceaux de styles éventuellement différents.
Line = tuple[Span, ...]


@dataclass(frozen=True, slots=True)
class Cue:
    """Un sous-titre du fichier : affiché de ``start`` à ``end`` (secondes)."""

    start: float
    end: float
    lines: tuple[Line, ...]
    alignment: int = BOTTOM_CENTER  # pavé numérique : 1–3 en bas, 4–6 au milieu, 7–9 en haut

    @property
    def text(self) -> str:
        return "\n".join("".join(span.text for span in line) for line in self.lines)


@dataclass(frozen=True, slots=True)
class Block:
    """Lignes affichées ensemble à un même endroit de l'image."""

    alignment: int
    lines: tuple[Line, ...]


@dataclass(frozen=True, slots=True)
class Screen:
    """Ce qui est à l'écran de ``start`` à ``end`` : un ou plusieurs blocs (un par alignement)."""

    start: float
    end: float
    blocks: tuple[Block, ...]


@dataclass(frozen=True, slots=True)
class ParsedSubtitles:
    cues: tuple[Cue, ...]
    #: Blocs ignorés (minutage illisible ou inversé, texte vide).
    skipped: int = 0


@dataclass(frozen=True, slots=True)
class SubtitleStyle:
    """Apparence des sous-titres rendus, pour une image de ``frame_width`` × ``frame_height``.

    Le rendu se fait en **blanc** cerné de **noir** (anticrénelage compris) : les couleurs réelles
    (``fill`` et ``outline``, ``#RRGGBB``) ne sont appliquées qu'à la palette du flux PGS.
    """

    font_family: str = ""  # vide : la police sans empattement du système
    size_px: int = 54  # hauteur de la police (5 % d'une image de 1080 lignes)
    outline_px: float = 3.0
    line_spacing: float = 1.08
    margin_bottom: int = 72  # dans la zone de sécurité du titre (90 % de l'image)
    margin_top: int = 72
    margin_side: int = 96
    fill: str = "#FFFFFF"
    outline: str = "#000000"
    frame_width: int = 1920
    frame_height: int = 1080


@dataclass(frozen=True, slots=True)
class Picture:
    """Image rendue d'un écran : pixels RGBA (``width`` × ``height``) placés en (``x``, ``y``)."""

    rgba: bytes = field(repr=False)
    width: int
    height: int
    x: int
    y: int


# --------------------------------------------------------------------------- #
# Lecture
# --------------------------------------------------------------------------- #
def decode_text(data: bytes) -> str:
    """Octets d'un fichier texte → texte : marque d'ordre UTF-8/UTF-16, sinon UTF-8, sinon
    Windows-1252 (fichiers français anciens)."""
    for bom, encoding in (
        (codecs.BOM_UTF8, "utf-8-sig"),
        (codecs.BOM_UTF16_LE, "utf-16"),
        (codecs.BOM_UTF16_BE, "utf-16"),
    ):
        if data.startswith(bom):
            return data.decode(encoding)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def read_srt(path: Path) -> ParsedSubtitles:
    """Lit et analyse un fichier SRT ; lève :class:`SubtitleError` s'il est illisible."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise SubtitleError(
            tr("Lecture impossible de « {name} » : {error}").format(name=path.name, error=exc)
        ) from exc
    parsed = parse_srt(decode_text(data))
    if not parsed.cues and data.strip():
        raise SubtitleError(
            tr("« {name} » ne contient aucun sous-titre SRT lisible.").format(name=path.name)
        )
    return parsed


def parse_srt(text: str) -> ParsedSubtitles:
    """Texte SRT → sous-titres, dans l'ordre chronologique."""
    cues: list[Cue] = []
    skipped = 0
    timing: re.Match[str] | None = None
    body: list[str] = []

    def flush() -> None:
        nonlocal skipped
        if timing is None:
            return
        cue = _cue(timing, body)
        if cue is None:
            skipped += 1
        else:
            cues.append(cue)

    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for number, line in enumerate(lines):
        match = _TIMING.match(line)
        if match is not None:
            flush()
            timing, body = match, []
            continue
        if timing is None:
            continue  # avant le premier minutage : numéro, lignes parasites
        nxt = lines[number + 1] if number + 1 < len(lines) else ""
        if _INDEX.match(line) and _TIMING.match(nxt):
            continue  # numéro du bloc suivant (fichier sans ligne vide entre les blocs)
        body.append(line)
    flush()
    cues.sort(key=lambda cue: cue.start)  # tri stable : l'ordre du fichier départage
    return ParsedSubtitles(tuple(cues), skipped)


def _seconds(text: str) -> float | None:
    """``HH:MM:SS,mmm`` (ou ``MM:SS.mmm``…) → secondes."""
    whole, _, fraction = text.replace(",", ".").partition(".")
    parts = whole.split(":")
    try:
        numbers = [int(part) for part in parts]
        millis = int(fraction.ljust(3, "0")[:3]) if fraction else 0
    except ValueError:
        return None
    if len(numbers) == 2:
        numbers.insert(0, 0)
    hours, minutes, seconds = numbers
    if minutes >= 60 or seconds >= 60:
        return None
    return hours * 3600 + minutes * 60 + seconds + millis / 1000


def _cue(timing: re.Match[str], body: list[str]) -> Cue | None:
    start, end = _seconds(timing.group("start")), _seconds(timing.group("end"))
    while body and not body[-1].strip():
        body.pop()
    while body and not body[0].strip():
        body.pop(0)
    if start is None or end is None or end <= start or not body:
        return None
    lines, alignment = _styled_lines("\n".join(body))
    lines = tuple(line for line in lines if any(span.text.strip() for span in line))
    if not lines:
        return None
    return Cue(start=start, end=end, lines=lines, alignment=alignment)


def _styled_lines(text: str) -> tuple[tuple[Line, ...], int]:
    """Texte balisé → lignes de morceaux stylés, et alignement ``{\\anN}`` éventuel."""
    text = text.replace("\\N", "\n").replace("\\n", "\n").replace("\\h", "\u00a0")
    italic = bold = underline = False
    alignment = BOTTOM_CENTER
    lines: list[list[Span]] = [[]]
    position = 0

    def add(chunk: str) -> None:
        for k, piece in enumerate(chunk.split("\n")):
            if k:
                lines.append([])
            if piece:
                current = lines[-1]
                last = current[-1] if current else None
                if last is not None and (last.italic, last.bold, last.underline) == (
                    italic,
                    bold,
                    underline,
                ):
                    current[-1] = Span(last.text + piece, italic, bold, underline)
                else:
                    current.append(Span(piece, italic, bold, underline))

    for match in _TAG.finditer(text):
        add(text[position : match.start()])
        position = match.end()
        closing, name, override = match.groups()
        if name is not None:
            state = not closing
            tag = name.lower()
            if tag == "i":
                italic = state
            elif tag == "b":
                bold = state
            elif tag == "u":
                underline = state
            elif tag == "br":
                add("\n")
        elif override is not None:
            for key, value in _OVERRIDE.findall(override):
                if key == "an" and value and 1 <= int(value) <= 9:
                    alignment = int(value)
                elif key == "i" and value:
                    italic = value != "0"
                elif key == "b" and value:
                    bold = value != "0"
                elif key == "u" and value:
                    underline = value != "0"
    add(text[position:])
    return tuple(tuple(_trimmed(line)) for line in lines), alignment


def _trimmed(spans: Sequence[Span]) -> list[Span]:
    """Retire les blancs en début et fin de ligne (sans toucher aux blancs intérieurs)."""
    result = list(spans)
    while result and not result[0].text.strip():
        result.pop(0)
    while result and not result[-1].text.strip():
        result.pop()
    if result:
        first = result[0]
        result[0] = Span(first.text.lstrip(), first.italic, first.bold, first.underline)
        last = result[-1]  # relu : peut être le même morceau que le premier
        result[-1] = Span(last.text.rstrip(), last.italic, last.bold, last.underline)
    return result


# --------------------------------------------------------------------------- #
# Écrans
# --------------------------------------------------------------------------- #
def screens(
    cues: Iterable[Cue],
    *,
    duration: float | None = None,
    min_display: float = MIN_DISPLAY_S,
) -> list[Screen]:
    """Sous-titres (qui peuvent se chevaucher) → écrans successifs qui ne se chevauchent pas.

    ``duration`` : fin de la vidéo ; ce qui la dépasse est coupé. Un écran plus court que
    ``min_display`` est écarté (celui qui précède reste alors affiché jusqu'au suivant, sans
    clignotement, quand ils se touchent).
    """
    kept = []
    for cue in cues:
        start, end = max(0.0, cue.start), cue.end
        if duration is not None:
            end = min(end, duration)
        if end > start:
            kept.append((start, end, cue))
    kept.sort(key=lambda item: item[0])
    bounds = sorted({time for start, end, _ in kept for time in (start, end)})
    result: list[Screen] = []
    active: list[tuple[float, float, Cue]] = []
    upcoming = 0
    for first, second in itertools.pairwise(bounds):  # balayage : chaque intervalle élémentaire
        while upcoming < len(kept) and kept[upcoming][0] <= first:
            active.append(kept[upcoming])
            upcoming += 1
        active = [item for item in active if item[1] > first]
        if not active:
            continue
        blocks = _blocks([cue for _, _, cue in active])
        previous = result[-1] if result else None
        if previous is not None and previous.end == first and previous.blocks == blocks:
            result[-1] = Screen(previous.start, second, blocks)  # même contenu : on prolonge
        else:
            result.append(Screen(first, second, blocks))
    return [screen for screen in result if screen.end - screen.start >= min_display - 1e-9]


def _blocks(active: Sequence[Cue]) -> tuple[Block, ...]:
    """Regroupe les sous-titres actifs par alignement ; en bas, le plus récent au-dessus."""
    groups: dict[int, list[Cue]] = {}
    for cue in active:  # déjà triés par début
        groups.setdefault(cue.alignment, []).append(cue)
    blocks = []
    for alignment in sorted(groups):
        ordered = groups[alignment]
        if alignment <= 3:  # en bas : chaque nouveau texte s'empile au-dessus des précédents
            ordered = list(reversed(ordered))
        lines = tuple(line for cue in ordered for line in cue.lines)
        blocks.append(Block(alignment, lines))
    return tuple(blocks)
