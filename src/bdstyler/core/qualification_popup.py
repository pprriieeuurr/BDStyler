"""The pop-up menu of the qualification disc made with ``--popup`` (since 2.4.0).

The movie of that disc has a pop-up menu: the one that the Pop-up key of the remote shows over the
picture while the movie plays on (``Title.popup``, experimental, tried on one player). It is
**the standard one** (:mod:`bdstyler.core.standard_popup`), made from the movie as the application
makes it for any title, and not a menu drawn for the test: a player is shown exactly what BDStyler
gives to whoever asks for a pop-up menu. The movie has all that such a menu offers a button for, two
sounds, three subtitle tracks, four chapters and a main menu to go back to, and it tells by itself
what each button did: the tone, the text of the subtitles, the chapter and the time burned into the
picture.

**The bonus has none.** A movie without a pop-up menu, on a disc that has one, is a case of its own:
the key must show nothing there, and the menu of the movie that played before it must be gone. A
second menu would not try anything that the first one does not, and this case would be lost.

The texts of the menu are those of the interface, in the language that is installed: French in the
tool, which installs none, as the rest of the disc and as the checklist quotes them. Pure data:
neither Qt nor processes.
"""

from __future__ import annotations

from bdstyler.core.standard_popup import standard_popup
from bdstyler.models import Project

__all__ = ["REFUSED", "configure"]

#: Why ``build_project`` refuses the menu with another option: the disc is one experiment at a time.
#: It may be a 720p one, whose menu then has that size: that is part of what it tries.
REFUSED = (
    "a disc with a pop-up menu does not go with music, an interlaced source, a copy, a cadence, a"
    " kept sound, a loudness setting, a look of the subtitles, more subtitle tracks or pictures on"
    " its buttons"
)


def configure(project: Project) -> None:
    """Gives the movie of ``project``, its first title, the standard pop-up menu; its other titles
    have none. The project must be complete, its video format included: the menu has a button for
    each chapter that the movie has and for each track that the disc can take as it is now (the
    German one, pictures made for the size of the disc, is not on a disc of another size).
    """
    film = project.titles[0]
    film.popup = standard_popup(project, film)
