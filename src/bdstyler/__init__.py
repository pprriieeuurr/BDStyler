"""BDStyler: Blu-ray authoring with interactive menus, inspired by DVDStyler.

Layout of the subpackages (details in ``docs/ARCHITECTURE.md``):

* :mod:`bdstyler.models`      — pure data models (no Qt dependency).
* :mod:`bdstyler.core`        — business logic: project files, chapters, tracks, navigation, media
  import, templates, compilation pipeline, diagnosis, playback simulator.
* :mod:`bdstyler.bdmv`        — the disc: plan, compliance, writing through ``bdmvkit``, ATS, PGS
  subtitles, examination of a copied video.
* :mod:`bdstyler.encoders`    — external tools: ffprobe and ffmpeg (``subprocess``), the ISO image
  (``udfkit``).
* :mod:`bdstyler.burn`        — burning a disc image on a BD-R or a BD-RE: the SCSI commands of
  the drives (Windows, Linux), ``hdiutil`` followed on macOS, and the burning tool of the system.
* :mod:`bdstyler.diagnostics` — independent judges of a finished disc (no code shared with the
  writer).
* :mod:`bdstyler.raster`      — menus and subtitles drawn without Qt, for Android.
* :mod:`bdstyler.gui`         — PySide6 interface (WYSIWYG menu editor; the modern window and the
  legacy one).
"""

import logging

__version__ = "1.0.0rc1"

# The journal of the application (bdstyler.core.logs) is started by its entry points; until
# then, and for whoever uses the package as a library, what the modules log is dropped rather
# than written to the error output by Python's handler of last resort.
logging.getLogger(__name__).addHandler(logging.NullHandler())
