"""Judges of a finished disc, independent of the code that wrote it.

The writer (``bdmv.bdmvkit_writer``, with ``bdmvkit``) and the image builder (``udfkit``) are
checked by readers written separately, from the public descriptions of the formats, without
reusing their code: a mistake shared by the writer and its own reader would go unnoticed.

* ``bdparse``      — reads back a ``BDMV`` folder: index, MovieObject (and its HDMV commands),
  PlayLists, clip information, transport streams, IG streams of the menus.
* ``semantics``    — does the disc read back do what was expected (titles, chapters, menus,
  buttons, neighbors, destinations, stream settings, EP tables, ``BACKUP`` copies)? Without
  expectations, do its files at least agree with one another (``check_files``)?
* ``popup``        — the pop-up menu of a movie (EXPERIMENTAL), for ``semantics``: is it where a
  player looks for it, whole, alone in its clip, and can all of it be on the screen at once?
* ``expectations`` — what a :class:`~bdstyler.bdmv.plan.DiscPlan` expects, for ``semantics``.
* ``audio_types``  — the sound of a movie that keeps a DTS or a TrueHD track or writes LPCM
  (EXPERIMENTAL): do the PMT, the clip information and the PlayList declare the coding types that
  the plan asks?
* ``video_format`` — the video format and frame rate that the files of a 720 disc declare.
* ``ig_pictures``  — the button pictures as a player decodes them, compared with the originals.
* ``udfcheck``     — the UDF structures of an ISO image (revision 2.50, metadata partition,
  integrity of the descriptors).

Standard library only (and the plan, for ``expectations``): neither Qt nor a disc library is
imported, so the judges run anywhere, the tests included. They do not prove that a player reads
the disc: only a player does (docs/SPIKE_BDMVKIT.md).
"""
