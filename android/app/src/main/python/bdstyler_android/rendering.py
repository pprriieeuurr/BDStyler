"""The drawing functions that ``core.pipeline.prepare`` asks for, with the fonts of the APK."""

from functools import partial
from pathlib import Path

from bdstyler.raster import menus, subtitles

_FONTS = Path(__file__).with_name("fonts")

render_menu_assets = partial(menus.render_menu_assets, fonts=_FONTS)
render_screen = partial(subtitles.render_screen, fonts=_FONTS)
