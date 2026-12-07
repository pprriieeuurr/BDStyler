"""Whether the system wants windows to move what they show.

Windows has a setting for it, "Animation effects" in its accessibility settings, which office
suites follow; elsewhere, BDStyler animates.
"""

from __future__ import annotations

import ctypes
import sys

__all__ = ["animations_wanted"]

#: SPI_GETCLIENTAREAANIMATION, of the Windows API: whether the contents of windows may move.
_CLIENT_AREA_ANIMATION = 0x1042


def animations_wanted() -> bool:
    """``False`` once the user turned the animations of the system off."""
    if sys.platform == "win32":
        wanted = ctypes.c_int(1)
        answered = ctypes.windll.user32.SystemParametersInfoW(
            _CLIENT_AREA_ANIMATION, 0, ctypes.byref(wanted), 0
        )
        if answered:
            return bool(wanted.value)
    return True  # another system, or Windows did not say: the usual case
