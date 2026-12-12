"""The style sheet rules of compiling, burning and diagnosing.

Added to those of :mod:`.theme`.
"""

from __future__ import annotations

from .tokens import Theme

__all__ = ["rules"]


def rules(colors: Theme) -> str:
    """The rules of compiling, burning and diagnosing, in ``colors``."""
    return ""
