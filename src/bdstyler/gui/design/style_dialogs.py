"""The style sheet rules of the other dialogs.

Added to those of :mod:`.theme`.
"""

from __future__ import annotations

from .tokens import Theme

__all__ = ["rules"]


def rules(colors: Theme) -> str:
    """The rules of the other dialogs, in ``colors``."""
    return ""
