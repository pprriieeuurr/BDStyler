"""The menus and the subtitles drawn without Qt, for the Android application.

``menus.render_menu_assets`` and ``subtitles.render_screen`` draw what ``gui/menu_raster.py`` and
``gui/subtitle_raster.py`` draw, in pure Python and with a single family of fonts, Liberation Sans:
their ``fonts`` argument is the folder of its four files.
"""


class RasterError(RuntimeError):
    """Drawing impossible; the message is addressed to the user."""
