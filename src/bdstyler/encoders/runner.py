"""Lancement d'un programme externe, annulable, avec lecture de sa sortie au fil de l'eau.

``subprocess.run`` attend la fin du programme : impossible d'afficher la progression d'un
encodage de deux heures, ni de l'arrêter en cours. :func:`run_process` :

* lance le programme par ``Popen`` avec une **liste d'arguments** (jamais de shell), sans entrée
  standard et, sous Windows, sans ouvrir de fenêtre de console ;
* lit sa sortie standard **ligne à ligne** dans un fil dédié et transmet chaque ligne au rappel
  ``on_line`` *dans le fil appelant* (celui qui exécute la tâche) : le rappel n'a donc pas à se
  protéger des accès concurrents ;
* conserve la **fin** de sa sortie d'erreur (les dernières lignes : le message utile d'un échec),
  vidée elle aussi par un fil dédié pour que le programme ne bloque jamais sur un tube plein ;
* interroge ``cancel`` plusieurs fois par seconde : à la demande, le programme est arrêté
  (``terminate``, puis ``kill`` s'il traîne) et :class:`~bdstyler.tasks.OperationCancelled` est
  levée. Une exception levée par ``on_line`` arrête de même le programme avant d'être propagée :
  aucun processus n'est jamais abandonné en arrière-plan.

Aucun import de Qt : l'interface adapte ces rappels à ses signaux (``gui/compile_dialog.py``).
"""

from __future__ import annotations

import queue
import subprocess
import sys
import threading
from collections import deque
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from bdstyler.i18n import tr
from bdstyler.tasks import BackendUnavailableError, CancelCheck, OperationCancelled, ToolError

__all__ = ["LineCallback", "ProcessError", "ProcessResult", "run_process"]

#: Reçoit chaque ligne de la sortie standard, sans son saut de ligne.
LineCallback = Callable[[str], None]

#: Sous Windows, pas de console noire pour chaque programme lancé depuis l'interface.
_CREATION_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


@dataclass(frozen=True, slots=True)
class ProcessResult:
    returncode: int
    #: Dernières lignes de la sortie d'erreur (vide si le programme n'a rien signalé).
    stderr_tail: str


class ProcessError(ToolError):
    """Le programme s'est terminé sur un code de retour non nul."""

    def __init__(self, message: str, *, returncode: int, stderr_tail: str) -> None:
        super().__init__(message)
        self.returncode = returncode
        self.stderr_tail = stderr_tail


def run_process(
    command: Sequence[str | Path],
    *,
    on_line: LineCallback | None = None,
    cancel: CancelCheck | None = None,
    check: bool = True,
    cwd: Path | None = None,
    poll_interval: float = 0.1,
    stderr_lines: int = 30,
    grace_period: float = 5.0,
) -> ProcessResult:
    """Exécute ``command`` jusqu'à sa fin, son annulation ou une erreur de ``on_line``.

    ``check`` : lever :class:`ProcessError` si le code de retour n'est pas nul (sinon, le
    résultat le donne). ``poll_interval`` : délai maximal (s) entre deux consultations de
    ``cancel``. ``grace_period`` : délai (s) laissé au programme pour s'arrêter avant ``kill``.
    """
    arguments = [str(argument) for argument in command]
    if not arguments:
        raise ValueError(tr("La commande est vide."))
    name = Path(arguments[0]).name
    try:
        process = subprocess.Popen(
            arguments,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            encoding="utf-8",  # sortie des outils : UTF-8 quelle que soit la langue du système
            errors="replace",
            creationflags=_CREATION_FLAGS,
        )
    except OSError as exc:
        raise BackendUnavailableError(
            tr("Impossible de lancer « {name} » : {error}").format(name=name, error=exc)
        ) from exc

    lines: queue.Queue[str | None] = queue.Queue()  # None : la sortie standard est fermée
    tail: deque[str] = deque(maxlen=stderr_lines)

    def pump_stdout() -> None:
        _read_lines(process.stdout, lines.put)
        lines.put(None)

    readers = [
        threading.Thread(target=pump_stdout, name=f"{name}-stdout", daemon=True),
        threading.Thread(
            target=_read_lines, args=(process.stderr, tail.append), name=f"{name}-stderr",
            daemon=True,
        ),
    ]  # fmt: skip
    for reader in readers:
        reader.start()
    try:
        returncode = _follow(process, lines, on_line, cancel, poll_interval)
    except BaseException:
        _stop(process, grace_period)
        raise
    finally:
        for reader, stream in zip(readers, (process.stdout, process.stderr), strict=True):
            reader.join(timeout=grace_period)
            # un lecteur encore bloqué (tube hérité par un petit-enfant) garde son flux : le
            # fermer depuis ce fil-ci attendrait la fin de sa lecture
            if stream is not None and not reader.is_alive():
                stream.close()

    result = ProcessResult(returncode=returncode, stderr_tail="\n".join(tail))
    if check and returncode != 0:
        detail = tail[-1] if tail else tr("aucun message")
        raise ProcessError(
            tr("« {name} » s'est arrêté en erreur (code {returncode}) : {detail}").format(
                name=name, returncode=returncode, detail=detail
            ),
            returncode=returncode,
            stderr_tail=result.stderr_tail,
        )
    return result


# --------------------------------------------------------------------------- #
# Rouages
# --------------------------------------------------------------------------- #
def _follow(
    process: subprocess.Popen[str],
    lines: queue.Queue[str | None],
    on_line: LineCallback | None,
    cancel: CancelCheck | None,
    poll_interval: float,
) -> int:
    """Relaie la sortie standard jusqu'à sa fermeture, puis attend la fin du programme."""
    while True:
        if cancel is not None and cancel():
            raise OperationCancelled
        try:
            line = lines.get(timeout=poll_interval)
        except queue.Empty:
            continue
        if line is None:
            break
        if on_line is not None:
            on_line(line)
    while True:  # sortie fermée : le programme se termine (en général, il l'a déjà fait)
        try:
            return process.wait(timeout=poll_interval)
        except subprocess.TimeoutExpired:
            if cancel is not None and cancel():
                raise OperationCancelled from None


def _read_lines(stream: Iterable[str] | None, sink: Callable[[str], None]) -> None:
    """Transmet chaque ligne de ``stream`` à ``sink`` jusqu'à la fin du flux."""
    if stream is None:
        return
    try:
        for line in stream:
            sink(line.rstrip("\r\n"))
    except (OSError, ValueError):  # tube fermé pendant la lecture : arrêt forcé du programme
        return


def _stop(process: subprocess.Popen[str], grace_period: float) -> None:
    """Arrête le programme : poliment d'abord, de force s'il ne s'arrête pas à temps."""
    if process.poll() is not None:
        return
    process.terminate()  # Windows : arrêt immédiat ; POSIX : SIGTERM (ffmpeg s'arrête proprement)
    try:
        process.wait(timeout=grace_period)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
