"""Lancement de ffmpeg avec suivi de sa progression (``-progress``) et annulation immédiate.

En plus de son travail, ffmpeg sait écrire un compte rendu régulier (environ deux fois par
seconde) sous forme de blocs ``clé=valeur`` terminés par ``progress=continue`` — ou
``progress=end`` à la fin. :class:`ProgressReader` en tire la position atteinte dans la sortie
(``out_time_us``) et la rapporte à la durée attendue ; :func:`run_ffmpeg` branche ce lecteur sur
:func:`~bdstyler.encoders.runner.run_process` (liste d'arguments, annulation, fin de la sortie
d'erreur pour expliquer un échec).

La *construction* des commandes propres au disque reste chez leurs utilisateurs (p. ex. le clip
Blu-ray de ``bdmv/bdmvkit_writer.py``) ; ce module ne construit que des commandes génériques, comme
:func:`extract_text_subtitles` (sous-titres texte d'une vidéo → fichiers SRT, en une passe).
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Final

from bdstyler.encoders.runner import run_process
from bdstyler.encoders.tools import TOOL_HINT
from bdstyler.i18n import tr
from bdstyler.tasks import BackendUnavailableError, CancelCheck, ToolError

__all__ = [
    "PROGRESS_ARGUMENTS",
    "FfmpegError",
    "ProgressReader",
    "extract_text_subtitles",
    "extraction_command",
    "run_ffmpeg",
]

#: Options globales ajoutées à chaque commande : compte rendu sur la sortie standard, sans la
#: ligne d'état habituelle (écrite sur la sortie d'erreur, elle noierait les vrais messages).
PROGRESS_ARGUMENTS: Final = ("-progress", "pipe:1", "-nostats")
#: Lignes de la sortie d'erreur citées dans le message d'un échec.
_ERROR_LINES = 6
_OUT_TIME = re.compile(r"^(-)?(\d+):(\d{2}):(\d{2}(?:\.\d+)?)$")


class FfmpegError(ToolError):
    """ffmpeg s'est terminé en erreur ; le message cite la fin de sa sortie d'erreur."""


class ProgressReader:
    """Lit le compte rendu de ``-progress`` et rapporte la fraction accomplie (0..1).

    La position vient de ``out_time_us`` ; à défaut ``out_time_ms`` (en microsecondes lui aussi,
    malgré son nom : bizarrerie historique de ffmpeg) ou ``out_time`` (``HH:MM:SS.ffffff``). Les
    valeurs absentes (« N/A » au démarrage) ou négatives sont ignorées ; la fraction ne recule
    jamais et n'est rapportée qu'une fois par bloc (ligne ``progress=…``).
    """

    def __init__(self, duration_s: float, on_fraction: Callable[[float], None]) -> None:
        self._duration_s = duration_s
        self._on_fraction = on_fraction
        self._position_s = 0.0
        self.finished = False  # ``progress=end`` reçu

    @property
    def position_s(self) -> float:
        return self._position_s

    def feed(self, line: str) -> None:
        key, separator, value = line.partition("=")
        if not separator:
            return
        key, value = key.strip(), value.strip()
        if key in ("out_time_us", "out_time_ms", "out_time"):
            seconds = _seconds(key, value)
            if seconds is not None and seconds > self._position_s:
                self._position_s = seconds
        elif key == "progress":
            self.finished = value == "end"
            self._on_fraction(1.0 if self.finished else self.fraction())

    def fraction(self) -> float:
        if self._duration_s <= 0:
            return 0.0
        return min(1.0, self._position_s / self._duration_s)


def run_ffmpeg(
    command: Sequence[str | Path],
    *,
    duration_s: float,
    on_fraction: Callable[[float], None] | None = None,
    cancel: CancelCheck | None = None,
) -> None:
    """Exécute ``command`` (``command[0]`` : l'exécutable ffmpeg) en suivant sa progression.

    ``duration_s`` : durée attendue de la sortie, à laquelle la position est rapportée.
    :data:`PROGRESS_ARGUMENTS` est ajouté juste après l'exécutable. Lève :class:`FfmpegError`
    si ffmpeg échoue, :class:`~bdstyler.tasks.OperationCancelled` à l'annulation (ffmpeg est
    alors arrêté) ; une exception levée par ``on_fraction`` arrête ffmpeg de la même façon.
    """
    arguments = [str(argument) for argument in command]
    if not arguments:
        raise ValueError(tr("La commande est vide."))
    reader = ProgressReader(duration_s, on_fraction or _ignore)
    result = run_process(
        [arguments[0], *PROGRESS_ARGUMENTS, *arguments[1:]],
        on_line=reader.feed,
        cancel=cancel,
        check=False,
    )
    if result.returncode != 0:
        lines = result.stderr_tail.strip().splitlines()[-_ERROR_LINES:]
        detail = " | ".join(line.strip() for line in lines if line.strip()) or tr("aucun message")
        raise FfmpegError(
            tr("ffmpeg s'est arrêté en erreur (code {returncode}) : {detail}").format(
                returncode=result.returncode, detail=detail
            )
        )


def extraction_command(ffmpeg: str, source: Path, outputs: Mapping[int, Path]) -> list[str]:
    """Commande qui écrit chaque flux de sous-titres texte ``outputs`` (index → fichier) en SRT.

    Une seule lecture du fichier pour toutes les pistes : extraire, c'est lire la vidéo entière.
    ffmpeg convertit lui-même ASS, WebVTT et mov_text en SRT (italique, gras, ``{\\anN}``).
    """
    command = [ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(source)]
    for index, out in outputs.items():
        command += ["-map", f"0:{index}", "-c:s", "srt", "-f", "srt", str(out)]
    return command


def extract_text_subtitles(
    source: Path,
    outputs: Mapping[int, Path],
    *,
    duration_s: float,
    ffmpeg: str | None = None,
    on_fraction: Callable[[float], None] | None = None,
    cancel: CancelCheck | None = None,
) -> None:
    """Extrait les flux de sous-titres texte de ``source`` en fichiers SRT (voir la commande)."""
    executable = ffmpeg or shutil.which("ffmpeg")
    if executable is None:
        raise BackendUnavailableError(
            tr("« ffmpeg » est introuvable : {hint}.").format(hint=tr(TOOL_HINT))
        )
    if outputs:
        run_ffmpeg(
            extraction_command(executable, source, outputs),
            duration_s=duration_s,
            on_fraction=on_fraction,
            cancel=cancel,
        )


def _ignore(fraction: float) -> None:
    del fraction


def _seconds(key: str, value: str) -> float | None:
    """Position en secondes d'une ligne ``out_time*`` ; ``None`` si illisible ou négative."""
    if key == "out_time":
        match = _OUT_TIME.match(value)
        if match is None or match.group(1):
            return None
        hours, minutes, seconds = match.group(2, 3, 4)
        return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    try:
        microseconds = int(value)
    except ValueError:
        return None
    return microseconds / 1_000_000 if microseconds >= 0 else None
