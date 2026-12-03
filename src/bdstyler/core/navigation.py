"""Calcul automatique de la navigation directionnelle entre boutons.

Sur un disque Blu-ray, les touches fléchées de la télécommande déplacent la sélection
vers le voisin déclaré dans ``neighbor_info`` du bouton courant. Ce module propose des
voisins par défaut à partir de la géométrie, comme le fait DVDStyler ; l'utilisateur peut
ensuite les corriger à la main.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from ..models.button import Button, Navigation
from ..models.enums import Direction

#: Poids de l'écart latéral par rapport à la distance dans la direction : un bouton
#: bien aligné est préféré à un bouton un peu plus proche mais décalé.
ACROSS_WEIGHT = 2.0


def _decompose(direction: Direction, dx: float, dy: float) -> tuple[float, float]:
    """Retourne (distance le long de la direction, écart latéral) pour le vecteur (dx, dy)."""
    if direction is Direction.RIGHT:
        return dx, abs(dy)
    if direction is Direction.LEFT:
        return -dx, abs(dy)
    if direction is Direction.DOWN:
        return dy, abs(dx)
    return -dy, abs(dx)  # UP


def auto_navigation(buttons: Sequence[Button]) -> dict[str, Navigation]:
    """Voisins proposés pour chaque bouton, indexés par identifiant de bouton.

    Pour chaque direction, on retient parmi les boutons situés *de ce côté* (centre à
    centre) celui qui minimise ``distance + 2 × écart latéral``. À égalité, le premier de
    la liste l'emporte (résultat déterministe). Une direction sans candidat reste vide :
    la touche ne déplace alors pas la sélection.
    """
    centers = {button.id: button.rect.center for button in buttons}
    result: dict[str, Navigation] = {}
    for source in buttons:
        navigation = Navigation()
        sx, sy = centers[source.id]
        for direction in Direction:
            best_id: str | None = None
            best_score = math.inf
            for candidate in buttons:
                if candidate.id == source.id:
                    continue
                cx, cy = centers[candidate.id]
                along, across = _decompose(direction, cx - sx, cy - sy)
                if along <= 0:
                    continue
                score = along + ACROSS_WEIGHT * across
                if score < best_score:
                    best_score = score
                    best_id = candidate.id
            navigation.set(direction, best_id)
        result[source.id] = navigation
    return result
