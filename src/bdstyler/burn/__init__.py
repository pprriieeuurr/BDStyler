"""Burning a disc image on a Blu-ray disc, from BDStyler itself.

* :mod:`.job`: what a burn is asked and what it answers — the drive, its disc, the options, the
  report, the errors — and :class:`~.job.Backend`, what burns on one system;
* :mod:`.scsi`, :mod:`.mmc`: the SCSI commands of the optical drives, and what they answer;
* :mod:`.engine`: the burn of a BD-R or of a BD-RE with those commands, the same on every
  system that lets BDStyler command a drive — Windows (:mod:`.windows`) and Linux
  (:mod:`.linux`);
* :mod:`.volume`: what a BD-RE holds, asked before it is written over;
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
    automatic_speed,
    format_speed,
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
    "automatic_speed",
    "backend",
    "backend_name",
    "format_speed",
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
