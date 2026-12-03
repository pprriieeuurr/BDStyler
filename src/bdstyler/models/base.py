"""Briques communes aux modèles de données."""

from __future__ import annotations

import uuid


def new_id() -> str:
    """Génère un identifiant opaque et stable (32 caractères hexadécimaux).

    Les références entre objets du projet (cible d'une action, voisin de
    navigation, bouton par défaut…) passent par ces identifiants plutôt que par
    des indices de liste : elles survivent aux insertions, suppressions et
    réordonnancements. Les numéros imposés par le format Blu-ray (numéro de
    titre, ``button_id`` sur 16 bits, numéro de PlayList…) sont calculés à la
    compilation et ne sont jamais stockés dans le projet.
    """
    return uuid.uuid4().hex
