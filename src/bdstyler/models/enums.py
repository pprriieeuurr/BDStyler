"""Énumérations des modèles.

Les valeurs (``.value``) sont écrites telles quelles dans les fichiers projet :
ne jamais les renommer sans migration de schéma (voir :mod:`bdstyler.core.project_io`).
"""

from __future__ import annotations

from enum import StrEnum


class ButtonState(StrEnum):
    """Les trois états visuels d'un bouton IGS (``Interactive Graphics Stream``).

    Chacun correspond à un jeu d'objets graphiques distinct dans le flux :
    ``normal_state_info`` (repos), ``selected_state_info`` (surbrillance du
    curseur) et ``activated_state_info`` (validation par l'utilisateur).
    """

    NORMAL = "normal"
    SELECTED = "selected"
    ACTIVATED = "activated"


class Direction(StrEnum):
    """Direction de navigation à la télécommande (haut, bas, gauche, droite)."""

    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"


class MenuResolution(StrEnum):
    """Résolutions de menu proposées (taille du plan graphique IG)."""

    HD_1080 = "1920x1080"
    HD_720 = "1280x720"

    @property
    def size(self) -> tuple[int, int]:
        """Largeur et hauteur en pixels."""
        width, height = self.value.split("x")
        return int(width), int(height)


class BackgroundKind(StrEnum):
    COLOR = "color"
    IMAGE = "image"
    VIDEO = "video"


class FitMode(StrEnum):
    """Adaptation d'une image à son cadre."""

    STRETCH = "stretch"  # déformation autorisée
    COVER = "cover"  # remplit le cadre, rogne l'excédent
    CONTAIN = "contain"  # image entière, marges possibles


class ShapeKind(StrEnum):
    RECTANGLE = "rectangle"  # avec rayon de coin optionnel
    ELLIPSE = "ellipse"


class TextAlign(StrEnum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class ElementKind(StrEnum):
    """Discriminant des éléments de menu dans le JSON (champ ``kind``)."""

    TEXT = "text"
    IMAGE = "image"
    SHAPE = "shape"
    BUTTON = "button"


class EncodingMode(StrEnum):
    """Traitement vidéo/audio d'un titre importé."""

    AUTO = "auto"  # remux si conforme Blu-ray, transcodage sinon
    REMUX = "remux"  # copie directe des flux (« smart rendering » minimal)
    TRANSCODE = "transcode"  # ré-encodage forcé vers H.264 High@4.1 / AC3…


class ScanType(StrEnum):
    PROGRESSIVE = "progressive"
    INTERLACED = "interlaced"
