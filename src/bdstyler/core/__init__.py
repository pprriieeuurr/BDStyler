"""Business logic, independent of the graphical interface.

Available modules:

* :mod:`bdstyler.core.chapters`     — ``HH:MM:SS.mmm`` timecodes and automatic chapters.
* :mod:`bdstyler.core.navigation`   — automatic computation of the buttons' directional neighbors.
* :mod:`bdstyler.core.project_io`   — reading / writing of ``.bdstyler`` files (JSON).
* :mod:`bdstyler.core.locations`    — paths relative to the project, moved project, lost files.
* :mod:`bdstyler.core.settings`     — preferences (ffmpeg folder, recent projects).
* :mod:`bdstyler.core.media_import` — ffprobe analysis of a video → title (tracks, chapters,
  compliance), analysis reports.
* :mod:`bdstyler.core.pipeline`     — compilation: check, prepare, run, clean up.
* :mod:`bdstyler.core.disc_choices` — the choices of the disc and of its encoding (disc, quality of
  the video, look of the subtitles), with their texts.
* :mod:`bdstyler.core.video_choices` — the choices of the video of a title (the deinterlacing),
  with their texts.
* :mod:`bdstyler.core.audio_choices` — the choice of the sound of each audio track of a title
  (converted to AC-3 if needed, or the original sound kept), with its texts.
* :mod:`bdstyler.core.video_format` — the video format of a disc (1080, 720): its frame rates, and
  the change of format of a project (the rate and the menus).
* :mod:`bdstyler.core.menu_scaling` — the change of size of a menu, as a list of changes (the
  elements, their texts and strokes, the guides follow).
* :mod:`bdstyler.core.frames`       — the picture of a title at an instant: which titles can show
  one, the arithmetic of the pictures (steps, last picture), the cache of pictures.
* :mod:`bdstyler.core.chapter_detection` — chapters found in the video itself (black pictures,
  silences, scene changes): what to detect in a title, the job that runs ffmpeg and merges what
  it finds.
* :mod:`bdstyler.core.effects`      — what the effects of a menu element add to it (the outline of
  a text, a shadow, a gradient, the opacity of an image), worked out once for both renderers.

The Blu-ray compliance of media lives with the disc format: :mod:`bdstyler.bdmv.compliance`.
"""
