"""Contrat commun des tâches longues : progression, annulation et erreurs d'outil.

Ce module n'importe rien du projet : ``bdmv``, ``encoders`` et ``core`` peuvent donc tous
l'utiliser sans créer de cycle de dépendances, et rien ici ne touche à Qt. La couche
interface adapte ces rappels Python à des signaux (``gui/compile_dialog.py``).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from bdstyler.i18n import join_list, tr

#: ``(message, fraction)`` — ``fraction`` va de 0.0 à 1.0 (progression globale de la tâche).
ProgressCallback = Callable[[str, float], None]
#: Interrogé régulièrement par la tâche ; renvoie ``True`` quand l'utilisateur demande l'arrêt.
CancelCheck = Callable[[], bool]


class OperationCancelled(Exception):
    """La tâche a été interrompue à la demande de l'utilisateur (ce n'est pas une erreur)."""


class ToolError(Exception):
    """Un outil externe ou une bibliothèque a échoué ; le message s'adresse à l'utilisateur."""


class BackendUnavailableError(ToolError):
    """Le backend ne peut pas servir : bibliothèque Python ou programme externe manquant."""


class BackendError(ToolError):
    """Le backend a échoué en cours d'écriture (fichier source illisible, outil en erreur…)."""


class UnsupportedPlanError(BackendError):
    """Le plan demande quelque chose que ce backend ne sait pas écrire."""

    def __init__(self, problems: Sequence[str]) -> None:
        self.problems = tuple(problems)
        super().__init__(
            tr("Plan non pris en charge : {problems}").format(problems=join_list(self.problems))
        )


@dataclass(slots=True)
class TaskContext:
    """Regroupe progression et annulation, pour que chaque étape reste lisible.

    ``report`` et ``window`` sont aussi des points d'annulation : une tâche qui rend
    régulièrement compte de sa progression s'arrête donc d'elle-même après un ``cancel``.
    """

    progress: ProgressCallback | None = None
    cancel: CancelCheck | None = None

    def check(self) -> None:
        """Lève :class:`OperationCancelled` si l'arrêt a été demandé."""
        if self.cancel is not None and self.cancel():
            raise OperationCancelled

    def report(self, message: str, fraction: float) -> None:
        self.check()
        if self.progress is not None:
            self.progress(message, min(1.0, max(0.0, fraction)))

    def window(self, start: float, end: float, message: str) -> Callable[[float], None]:
        """Rappel de sous-progression : ``f(0..1)`` est ramené dans ``[start, end]``."""

        def callback(fraction: float) -> None:
            self.report(message, start + (end - start) * fraction)

        return callback

    def scaled(self, start: float, end: float) -> TaskContext:
        """Contexte d'une sous-tâche : sa progression 0..1 occupe ``[start, end]`` de la nôtre."""
        parent = self.progress
        if parent is None:
            return self

        def mapped(message: str, fraction: float) -> None:
            parent(message, start + (end - start) * fraction)

        return TaskContext(progress=mapped, cancel=self.cancel)
