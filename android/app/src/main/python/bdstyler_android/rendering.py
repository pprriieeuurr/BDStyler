"""The drawing functions that ``core.pipeline.prepare`` asks for, with the fonts of the APK, and the
font families that they draw with."""

from functools import partial
from pathlib import Path

from bdstyler.raster import menus, subtitles

#: Liberation Sans, the font of the menus and of the subtitles drawn on the phone.
FONTS = Path(__file__).with_name("fonts")

render_menu_assets = partial(menus.render_menu_assets, fonts=FONTS)
render_screen = partial(subtitles.render_screen, fonts=FONTS)

#: The one family that the phone draws the subtitles with, whatever the font that the project names
#: (the project keeps it, and the desktop application draws with it).
FAMILIES = ("Liberation Sans",)


def installed_fonts() -> tuple[str, ...]:
    """The font families of this device, for the check of the font of the subtitles
    (``core.pipeline.assess``): a font that a computer chose is announced here as missing.
    """
    return FAMILIES
