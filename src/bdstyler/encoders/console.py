"""No console window for the programs that BDStyler starts, on Windows.

The installed application has no console of its own: Windows then opens a new console window for
each console program that it starts (ffmpeg, ffprobe), unless that program is started with
:data:`NO_WINDOW`. During a compilation those windows piled up in front of the work, and closing
one stopped its program, and with it the disc.
"""

from __future__ import annotations

import subprocess
import sys

__all__ = ["NO_WINDOW"]

#: The ``creationflags`` of every program that BDStyler starts: no console window on Windows, and
#: 0 elsewhere, where ``subprocess`` accepts no other value.
NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
