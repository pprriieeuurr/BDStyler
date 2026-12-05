"""BDStyler: Blu-ray authoring with interactive menus, inspired by DVDStyler.

Layout of the subpackages (details in ``docs/ARCHITECTURE.md``):

* :mod:`bdstyler.models`      — pure data models (no Qt dependency).
* :mod:`bdstyler.core`        — business logic: project files, chapters, tracks, navigation, media
  import, templates, compilation pipeline, diagnosis, playback simulator.
* :mod:`bdstyler.bdmv`        — the disc: plan, compliance, writing through ``bdmvkit``, ATS, PGS
  subtitles, examination of a copied video.
* :mod:`bdstyler.encoders`    — external tools: ffprobe and ffmpeg (``subprocess``), the ISO image
  (``udfkit``).
* :mod:`bdstyler.diagnostics` — independent judges of a finished disc (no code shared with the
  writer).
* :mod:`bdstyler.raster`      — menus and subtitles drawn without Qt, for Android.
* :mod:`bdstyler.gui`         — PySide6 interface (WYSIWYG menu editor, main window).
"""

__version__ = "0.7.1"
