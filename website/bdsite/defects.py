"""The defects of BDStyler that the site warns about, as long as the version it offers has them.

A text that is there because of a defect bears its name (``until = "linux-ffmpeg"``): a step of the
installation, a question, or a table that its page can do without and reads with ``.get``, as
``[download.defect_linux]``. The site leaves it out as soon as it offers a version without the
defect. The commit that corrects a defect says so here, before the release is out (``tests/website``
asks for it): nobody has to come back to the site afterwards.
"""

from __future__ import annotations

from typing import Any

#: The first version without each defect; empty as long as there is none.
FIXED_IN = {
    # Before this version, the packages read no video on most recent Linux systems: the application
    # made the ffmpeg of the system load its own libraries, which are older. The guide (chapters 2
    # and 11), the known limits (chapter 10 of the advanced guide) and the README of the repository
    # name this version, for those who still have an older one.
    "linux-ffmpeg": "2.1.3",
}


def current(texts: Any, version: str) -> Any:
    """The texts of the site without those of the defects that this version no longer has."""
    if isinstance(texts, dict):
        kept = {name: text for name, text in texts.items() if not _over(text, version)}
        return {name: current(text, version) for name, text in kept.items()}
    if isinstance(texts, list):
        return [current(text, version) for text in texts if not _over(text, version)]
    return texts


def _over(text: Any, version: str) -> bool:
    if not isinstance(text, dict) or "until" not in text:
        return False
    fixed = FIXED_IN[text["until"]]
    return bool(fixed) and _number(version) >= _number(fixed)


def _number(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))
