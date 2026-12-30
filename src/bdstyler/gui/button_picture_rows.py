"""The rows of the picture of a button, in the form of its look (the Style tab of the inspector).

A button shows a picture instead of its plain box when it has one: one for its three states, which
a state that has a picture of its own does not show, and the way it is fitted into the button.
The rows are built with the field builders of :class:`~.properties_panel.PropertiesPanel`, or
with those of the same names of the Style tab of several elements (:mod:`.several_style`): a
change in a row is one undo step like any other.

The name of a row is what "Undo" says of a change made in it: the picture of the three states and
the picture of one state are not called alike.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol

from bdstyler.i18n import tr, tr_noop
from bdstyler.models import ButtonState, FitMode

from .qt_utils import IMAGE_FILTER

if TYPE_CHECKING:
    from PySide6.QtWidgets import QFormLayout, QLineEdit

#: The ways to fit a picture into its place, as the forms of an image and of a button offer them
#: (to translate when displayed: ``tr(label)``).
FIT_LABELS = {
    FitMode.CONTAIN: tr_noop("Contenir"),
    FitMode.COVER: tr_noop("Remplir (rogner)"),
    FitMode.STRETCH: tr_noop("Étirer"),
}


def fit_options() -> list[tuple[FitMode, str]]:
    """The entries of a list of the ways to fit a picture, in the language of the interface."""
    return [(fit, tr(label)) for fit, label in FIT_LABELS.items()]


#: The width that the field of a picture asks for, in pixels: a path is long, and where the name
#: of the row and that width do not fit side by side the name goes over the field.
PATH_ROOM = 180


class RowBuilder(Protocol):
    """What builds the rows of a picture: the panel, or the Style tab of several elements."""

    def _add_path(
        self,
        form: QFormLayout,
        label: str,
        path: str,
        file_filter: str,
        *,
        clearable: bool = False,
    ) -> QLineEdit: ...

    def _add_combo(
        self, form: QFormLayout, label: str, path: str, options: Sequence[tuple[Any, str]]
    ) -> object: ...


def _picture_row(
    panel: RowBuilder, form: QFormLayout, label: str, path: str, placeholder: str, hint: str
) -> None:
    edit = panel._add_path(form, label, path, tr(IMAGE_FILTER), clearable=True)
    edit.setPlaceholderText(placeholder)
    edit.setToolTip(hint)
    row = edit.parentWidget()
    assert row is not None  # the row of the field, with its buttons
    row.setMinimumWidth(PATH_ROOM)


def add_shared_rows(panel: RowBuilder, form: QFormLayout) -> None:
    """The picture that the three states share, and how it is fitted into the button: the
    fit is the one of every picture of the button, those of the states included.
    """
    _picture_row(
        panel,
        form,
        tr("Image des trois états"),
        "style.image_path",
        tr("(aucune — boîte seule)"),
        tr(
            "Une image pour les trois états. Elle est dessinée sur le fond du bouton,"
            " sous sa bordure et son texte."
        ),
    )
    panel._add_combo(form, tr("Ajustement"), "style.image_fit", fit_options())


def add_state_row(panel: RowBuilder, form: QFormLayout, state: ButtonState) -> None:
    """The picture of one state: empty, the state shows the picture of the three states."""
    _picture_row(
        panel,
        form,
        tr("Image"),
        f"style.{state.value}.image_path",
        tr("(celle des trois états)"),
        tr("L'image de cet état seul. Vide : l'état montre l'image des trois états."),
    )
