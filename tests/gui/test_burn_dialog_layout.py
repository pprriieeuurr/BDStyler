"""The "Burn the disc" dialog holds in its minimum width (640 px) in every language, in each of the
states that the copies and the check add: nothing needs more room than it has, no button cuts its
text, no wrapped text loses its last line, and the buttons of the row do not overlap.

The offscreen platform has no real fonts: a text that fits here with the room of a few pixels
fits for the user, whose fonts are not much wider; the tests look at what Qt asks for itself
(``minimumSizeHint``) and at what each widget got.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from bdstyler import i18n
from bdstyler.gui.burn_dialog import BurnDialog
from bdstyler.gui.design.dialog import SIDE_MARGIN

Make = Callable[..., BurnDialog]
Pump = Callable[..., None]

pytestmark = pytest.mark.usefixtures("looking_by_hand", "no_waiting_for_images")

WIDTH = 640
STATES = ["idle", "verifiable", "waiting", "burning", "verifying", "stopping", "folder"]


@pytest.fixture
def in_state(
    make_burn_dialog: Make,
    burning: SimpleNamespace,
    image: Path,
    disc_folder: Path,
    pump: Pump,
    language: None,
) -> Callable[[str, str], BurnDialog]:
    """``in_state(language, state)``: a dialog that speaks ``language``, in one of ``STATES``."""

    def build(speaks: str, state: str) -> BurnDialog:
        assert i18n.install(speaks) == speaks
        slow = {"burning": 4.0, "verifying": 4.0, "stopping": 4.0}.get(state, 0.0)
        if state == "folder":
            return make_burn_dialog(burning.Machine(burning.blank()), path=disc_folder)
        if state in ("verifiable", "verifying"):
            written = bytearray(burning.on_disc(image))
            drive = burning.rewritable(data=written, seconds_per_megabyte=slow)
            dialog = make_burn_dialog(drive)
            if state == "verifying":
                assert dialog.verify()
                pump(dialog.progress_box.isVisible)
            return dialog
        dialog = make_burn_dialog(burning.blank(seconds_per_megabyte=slow))
        if state == "waiting":
            dialog.copies_spin.setValue(3)
            assert dialog.start() and dialog.wait()
        elif state in ("burning", "stopping"):
            dialog.copies_spin.setValue(3)
            dialog.burn_button.click()
            pump(dialog.progress_box.isVisible)
            if state == "stopping":
                dialog.cancel_button.click()
        return dialog

    return build


def room_missing(dialog: BurnDialog) -> list[str]:
    """What the dialog lacks, at its minimum width, once the layout has settled; empty: nothing."""
    dialog.resize(WIDTH, dialog.height())
    QApplication.processEvents()
    missing: list[str] = []
    if dialog.width() != WIDTH:
        missing.append(f"the dialog is {dialog.width()} px wide, not {WIDTH}")
    wanted = dialog.minimumSizeHint().width()
    if wanted > WIDTH:
        missing.append(f"the layout asks for {wanted} px")
    buttons: list[QPushButton] = []
    for button in dialog.findChildren(QPushButton):
        if not button.isVisible():
            continue
        buttons.append(button)
        shown = button.fontMetrics().horizontalAdvance(button.text())
        if button.width() < shown or button.width() < button.minimumSizeHint().width():
            missing.append(f"the button « {button.text()} » is cut at {button.width()} px")
    for left, right in itertools.combinations(buttons, 2):
        # in the dialog's coordinates: the buttons of the body and of the footer
        first = QRect(left.mapTo(dialog, QPoint(0, 0)), left.size())
        second = QRect(right.mapTo(dialog, QPoint(0, 0)), right.size())
        if first.intersects(second):
            missing.append(f"« {left.text()} » overlaps « {right.text()} »")
    for label in dialog.findChildren(QLabel):
        if not label.isVisible() or not label.text():
            continue
        if label.wordWrap():
            if label.height() < label.heightForWidth(label.width()):
                missing.append(f"the text « {label.text()[:40]}… » loses its last lines")
        elif label.fontMetrics().horizontalAdvance(label.text()) > label.width():
            missing.append(f"the text « {label.text()[:40]}… » is cut at {label.width()} px")
    return missing


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("speaks", i18n.available_languages())
def test_the_dialog_holds_in_its_minimum_width(
    speaks: str, state: str, in_state: Callable[[str, str], BurnDialog]
) -> None:
    dialog = in_state(speaks, state)
    assert dialog.minimumWidth() == WIDTH
    assert room_missing(dialog) == []


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("speaks", i18n.available_languages())
def test_the_dialog_holds_in_its_minimum_width_in_a_wider_font(
    speaks: str, state: str, in_state: Callable[[str, str], BurnDialog], wider_font: None
) -> None:
    """DejaVu Sans, the font of the CI on Linux, is wider than Segoe UI or Arial: with the system
    tool and the check beside the buttons that end the dialog, the footer asked for up to 712 px
    there, and the two checks side by side for 673.
    """
    dialog = in_state(speaks, state)
    assert dialog.minimumWidth() == WIDTH
    assert room_missing(dialog) == []


@pytest.mark.parametrize("state", STATES)
def test_the_footer_holds_only_the_buttons_that_end_the_dialog(
    state: str, in_state: Callable[[str, str], BurnDialog]
) -> None:
    dialog = in_state("es", state)
    for button in (dialog.system_button, dialog.verify_button):
        assert dialog.isAncestorOf(button) and not dialog.footer.isAncestorOf(button)
    for button in (dialog.close_button, dialog.cancel_button, dialog.burn_button):
        assert dialog.footer.isAncestorOf(button)


def test_the_footer_keeps_its_buttons_at_their_own_width_at_the_right(
    in_state: Callable[[str, str], BurnDialog],
) -> None:
    """Stretched over the whole footer, "Close" and "Burn" were two slabs of half the window."""
    dialog = in_state("fr", "idle")
    dialog.resize(900, dialog.height())
    QApplication.processEvents()
    buttons = [dialog.close_button, dialog.burn_button]
    assert [button.width() for button in buttons] == [b.sizeHint().width() for b in buttons]
    assert dialog.close_button.x() < dialog.burn_button.x()
    assert dialog.burn_button.geometry().right() + 1 == dialog.footer.width() - SIDE_MARGIN
    for margins in (dialog.body_layout.contentsMargins(), dialog.footer_layout.contentsMargins()):
        assert (margins.left(), margins.right()) == (SIDE_MARGIN, SIDE_MARGIN)


def test_the_five_languages_are_there() -> None:
    assert {"fr", "en", "de", "es", "it"} <= set(i18n.available_languages())


def test_the_check_finds_a_row_of_buttons_that_needs_more_room(
    in_state: Callable[[str, str], BurnDialog],
) -> None:
    """The check is not vacuous: buttons with texts that do not fit make it say so."""
    dialog = in_state("fr", "waiting")
    assert room_missing(dialog) == []
    dialog.burn_button.setText("Graver la copie 2 sur 3, qui ne tient pas dans cette place")
    dialog.cancel_button.setText("Arrêter la série, et même toutes les autres choses du monde")
    dialog.close_button.setText("Fermer cette fenêtre dès maintenant pour de bon")
    dialog.system_button.setText("Outil du système, avec un texte vraiment trop long pour lui")
    assert any("the layout asks for" in text for text in room_missing(dialog))


def test_it_opens_as_high_as_its_content_where_the_system_draws_the_title_bar(
    make_burn_dialog: Make, burning: SimpleNamespace
) -> None:
    """The header is hidden there: the room that it took when the dialog was built is not kept,
    empty, above the footer (the dialog opened 39 px higher than its content)."""
    dialog = make_burn_dialog(burning.blank())
    QApplication.processEvents()
    assert not dialog.header.isVisible()
    assert dialog.height() == dialog.minimumSizeHint().height()
