"""The appearance of the interface, as the user chooses it: dark, light or the system's, with
the names, the icons and the descriptions that the lists of the window and the Preferences show.

What follows from the choice (the colors) is made by :func:`~bdstyler.gui.design.tokens.theme`,
and :func:`~bdstyler.gui.design.theme.scheme_for` says which scheme the system's is.
"""

from __future__ import annotations

from bdstyler.i18n import tr_noop

__all__ = ["APPEARANCE_COMMANDS", "APPEARANCE_ICONS", "APPEARANCE_NAMES", "APPEARANCE_TIPS"]

#: The appearances offered, as a list of choices names them (translated when shown).
APPEARANCE_NAMES = {
    "dark": tr_noop("Sombre"),
    "light": tr_noop("Clair"),
    "system": tr_noop("Selon le système"),
}
#: The same as the commands of the window, whose names must say what they are in the search of
#: the commands (translated when shown).
APPEARANCE_COMMANDS = {
    "dark": tr_noop("Mode sombre"),
    "light": tr_noop("Mode clair"),
    "system": tr_noop("Mode du système"),
}
#: What each of them does, in the status bar and under the name in the search.
APPEARANCE_TIPS = {
    "dark": tr_noop(
        "Mode sombre : une interface sombre, qui laisse les menus et les vidéos au premier plan"
    ),
    "light": tr_noop("Mode clair : une interface claire, aux fonds pâles"),
    "system": tr_noop("Suit le mode clair ou sombre du système, et change avec lui"),
}
#: The icon of each, in :data:`~bdstyler.gui.design.icons.ICONS`.
APPEARANCE_ICONS = {
    "dark": "appearance_dark",
    "light": "appearance_light",
    "system": "appearance_system",
}
