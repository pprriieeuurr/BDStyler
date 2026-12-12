"""Wrappers around external programs and libraries.

Principle: one module per tool, each building its commands in a *pure* way (testable without
the tool installed), imported on demand, and returning its errors as
:class:`bdstyler.tasks.ToolError`. No module here imports Qt.

Written modules:

* ``runner``  — cancellable execution of a process: standard output line by line, tail of the
  error output (each line first offered to an optional sink), ``terminate`` then ``kill``; or the
  whole standard output as bytes within a time limit (``run_capture``); independent of Qt
  (Python callbacks).
* ``ffmpeg``  — running ffmpeg followed through ``-progress`` (fraction done, explained failure);
  one picture of a video at an instant as RGBA bytes (``frame_command``, ``extract_frame``).
* ``detection`` — black pictures, silences and scene changes of a video, found by one pass of
  ffmpeg (``detection_command``, ``run_detection``, ``parse_log``).
* ``loudness`` — the loudness of an audio stream (EBU R128) by one pass of ffmpeg's ``ebur128``
  filter: the command, the summary read back, no target level (``measure_loudness``).
* ``ffprobe`` — analysis of a media file → :class:`bdstyler.models.media.MediaInfo`.
* ``tools``   — where ffmpeg and ffprobe are: preferences folder at the head of the PATH, version.
* ``iso``     — making the ``.iso`` image: ``IsoBackend`` interface and ``UdfkitBackend``
  (UDF 2.50 + metadata; see ``docs/BLURAY_MENUS.md`` §7 and ``docs/SPIKE_BDMVKIT.md``).

Burning that image is not here: :mod:`bdstyler.burn`.

Planned module: ``tsmuxer`` (``.meta`` file, titles without a menu) if needed.
"""
