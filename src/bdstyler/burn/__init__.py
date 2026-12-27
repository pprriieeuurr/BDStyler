"""Burning a disc image on a Blu-ray disc or a DVD, from BDStyler itself.

* :mod:`.job`: what a burn is asked and what it answers — the drive, its disc, the options, the
  report, the errors, and what tells that another disc was put in between two copies — and
  :class:`~.job.Backend`, what burns and checks on one system;
* :mod:`.scsi`, :mod:`.mmc`: the SCSI commands of the optical drives, and what they answer;
* :mod:`.engine`: the burn of a Blu-ray disc or of a DVD with those commands, the same on
  every system that lets BDStyler command a drive — Windows (:mod:`.windows`) and Linux
  (:mod:`.linux`);
* :mod:`.dvd`: what each kind of recordable DVD asks before its first sector and after its last;
* :mod:`.readback`: the disc read again and compared with its image — the check that ends a
  burn, and the check of a disc burned before, which writes nothing;
* :mod:`.volume`: what a rewritable disc holds, asked before it is written over;
* :mod:`.macos`: on macOS, the burn by ``hdiutil``, started and followed;
* :mod:`.simulator`: a drive in memory, for the tests and the demonstrations;
* :mod:`.system_tool`: the other way, the burning program of the system opened on the image.

:func:`backend` gives what burns here. No Qt import in the whole package.
"""

from __future__ import annotations

import sys

from .job import (
    Backend,
    BurnCancelled,
    BurnError,
    BurnOptions,
    BurnReport,
    Disc,
    DiscState,
    Drive,
    MediaChange,
    VerifyCancelled,
    VerifyReport,
    automatic_speed,
    find_drive,
    format_duration,
    format_speed,
    next_disc_ok,
    why_not_next,
)

__all__ = [
    "Backend",
    "BurnCancelled",
    "BurnError",
    "BurnOptions",
    "BurnReport",
    "Disc",
    "DiscState",
    "Drive",
    "MediaChange",
    "VerifyCancelled",
    "VerifyReport",
    "automatic_speed",
    "backend",
    "backend_name",
    "find_drive",
    "format_duration",
    "format_speed",
    "next_disc_ok",
    "why_not_next",
]


def backend(platform: str = sys.platform) -> Backend | None:
    """What burns a disc image on this system; ``None``: BDStyler burns nothing itself here,
    and the burning program of the system is the only way (:mod:`.system_tool`)."""
    if platform == "win32":
        from . import windows
        from .engine import MmcBackend

        return MmcBackend(windows.drives, windows.open_drive)
    if platform.startswith("linux"):
        from . import linux
        from .engine import MmcBackend

        return MmcBackend(linux.drives, linux.open_drive)
    if platform == "darwin":
        from .macos import HdiutilBackend

        return HdiutilBackend()
    return None


def backend_name(platform: str = sys.platform) -> str:
    """How BDStyler burns on this system, for a report (in English); empty: it does not."""
    if platform == "win32":
        return "SCSI commands through Windows (SCSI pass-through)"
    if platform.startswith("linux"):
        return "SCSI commands through Linux (SG_IO)"
    if platform == "darwin":
        return "hdiutil of macOS, started and followed"
    return ""
