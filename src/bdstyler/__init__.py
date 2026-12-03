"""BDStyler: Blu-ray authoring with interactive menus, inspired by DVDStyler.

Layout of the subpackages (details in ``docs/ARCHITECTURE.md``):

* :mod:`bdstyler.models`   — pure data models (no Qt dependency).
* :mod:`bdstyler.core`     — business logic: project, chapters, navigation, compliance, pipeline.
* :mod:`bdstyler.encoders` — ``subprocess`` wrappers: ffprobe, ffmpeg, tsMuxeR, ISO tool.
* :mod:`bdstyler.bdmv`     — writing of the BDMV files (index, MovieObject, MPLS, CLPI, IGS).
* :mod:`bdstyler.gui`      — PySide6 interface (WYSIWYG menu editor, main window).
"""

__version__ = "0.2.0"
