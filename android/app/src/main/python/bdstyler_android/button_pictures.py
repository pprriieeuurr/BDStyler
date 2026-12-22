"""The pictures of the buttons on the phone: the fields of the editor that name them, what the
editor shows of them, the files that they need, how the preview names a drawing that shows one,
and the button as the preview draws it when it cannot read them.

A button shows one picture for its three states (``style.image_path``), or one for a state of its
own (``style.<state>.image_path``), which that state shows in its place; ``style.image_fit`` says
how any of them is fitted into the button. The model keeps them in the style of the button, so that
a style copied to another button takes its pictures with it.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

from bdstyler.models import Button, ButtonState, ButtonStyle, StateStyle

#: The fields of a button, as the dotted paths that the editor sets, which hold a picture or say
#: how it is fitted.
FIELDS = frozenset(
    {"style.image_path", "style.image_fit"}
    | {f"style.{state.value}.image_path" for state in ButtonState}
)
#: What the name of a drawing says of a picture that cannot be looked at (there is no such file).
MISSING = "missing"


def pictures_of(button: Button) -> Iterator[Path]:
    """Each picture that a button names, the one that its states share first, then those of its
    states, in the order of the states: also those that no state shows (a state with a picture of
    its own does not show the shared one), which the project still needs.
    """
    for carrier in button.style.image_carriers():
        if carrier.image_path is not None:
            yield carrier.image_path


def style_state(style: ButtonStyle, lost: set[Path]) -> dict[str, Any]:
    """What the editor shows of the picture that the states share and of how it is fitted;
    ``lost``: the files that are not there.
    """
    return {
        "image_path": _text(style.image_path),
        "image_fit": style.image_fit.value,
        "image_missing": style.image_path in lost,
    }


def look_state(look: StateStyle, lost: set[Path]) -> dict[str, Any]:
    """What the editor shows of the picture of one state: that state's own, or none."""
    return {"image_path": _text(look.image_path), "image_missing": look.image_path in lost}


def drawing_name(button: Button, state: ButtonState) -> tuple[Any, ...]:
    """What the name of the drawing of ``button`` in ``state`` says of its picture: nothing for a
    button that shows none, else the file, when it was written and its size, and the way it is
    fitted, so that a file written again under the same name is drawn again. A file that cannot
    be looked at is said as :data:`MISSING`: the name of a drawing is never an error.
    """
    path = button.style.image_for(state)
    if path is None:
        return ()
    try:
        status = path.stat()
        stamp: Any = (status.st_mtime_ns, status.st_size)
    except (OSError, ValueError):  # a name that cannot be one (a null character) is no file
        stamp = MISSING
    return "picture", path.as_posix(), stamp, button.style.image_fit.value


def without_pictures(button: Button) -> Button:
    """The button with no picture, in any of its states: what the preview draws where it cannot
    draw them, the box that the disc shows for a picture that is not there.
    """
    style = button.style
    return replace(
        button,
        style=replace(
            style,
            image_path=None,
            normal=replace(style.normal, image_path=None),
            selected=replace(style.selected, image_path=None),
            activated=replace(style.activated, image_path=None),
        ),
    )


def _text(path: Path | None) -> str | None:
    return path.as_posix() if path is not None else None
