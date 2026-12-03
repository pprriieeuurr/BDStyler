"""BDStyler : authoring Blu-ray libre, inspiré de DVDStyler.

Organisation des sous-paquets (détails dans ``docs/ARCHITECTURE.md``) :

* :mod:`bdstyler.models`   — modèles de données purs (aucune dépendance Qt).
* :mod:`bdstyler.core`     — logique métier : projet, chapitres, navigation, conformité, pipeline.
* :mod:`bdstyler.encoders` — enveloppes ``subprocess`` : ffprobe, ffmpeg, tsMuxeR, outil d'ISO.
* :mod:`bdstyler.bdmv`     — écriture des fichiers BDMV (index, MovieObject, MPLS, CLPI, IGS).
* :mod:`bdstyler.gui`      — interface PySide6 (éditeur WYSIWYG de menus, fenêtre principale).
"""

__version__ = "0.1.0"
