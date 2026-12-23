"""What the tests of the thumbnails of the buttons share: ffmpeg as a fake camera, the sample
project's buttons that show a video, and the fixtures that make them (issue 1, since 2.1.0)."""

from __future__ import annotations

import copy
import threading
from collections.abc import Callable

from bdstyler.core.frames import FrameKey
from bdstyler.encoders.ffmpeg import Frame
from bdstyler.models import Button, Menu, Project, Rect, Title
from bdstyler.models.base import new_id

EXPERIMENTAL = (
    "Vignettes vidéo : fonction expérimentale, jamais essayée sur une platine (le cadre est "
    "gravé dans le fond du menu et la zone du bouton est transparente)."
)
#: The three buttons of the first menu of the sample project, from the top.
PLAY, SCENES, EXTRAS = "btn-play", "btn-scenes", "btn-extras"


class Camera:
    """Stands for ffmpeg: a picture of the size asked whose first byte is the instant (ms), and a
    record of what was asked. ``fails(key)`` may give an error for a key; ``on_call`` runs first.
    """

    def __init__(self) -> None:
        self.calls: list[FrameKey] = []
        self.cancels: list[Callable[[], bool]] = []
        self.threads: list[int] = []
        self.fails: Callable[[FrameKey], BaseException | None] = lambda key: None
        self.on_call: Callable[[FrameKey], None] = lambda key: None

    def __call__(self, key: FrameKey, cancel: Callable[[], bool]) -> Frame:
        self.calls.append(key)
        self.cancels.append(cancel)
        self.threads.append(threading.get_ident())
        self.on_call(key)
        error = self.fails(key)
        if error is not None:
            raise error
        assert key.height is not None
        return Frame(
            key.width, key.height, bytes([key.time_ms % 256, 1, 2, 255]) * (key.width * key.height)
        )

    @property
    def times(self) -> list[int]:
        return [key.time_ms for key in self.calls]


def show(
    project: Project, button_id: str, title: Title, time_ms: int = 0, *, menu: Menu | None = None
) -> Button:
    """The button ``button_id`` of a menu (the first), showing ``title`` at ``time_ms``."""
    button = (menu or project.menus[0]).get_button(button_id)
    assert button is not None
    button.thumbnail_title_id, button.thumbnail_time_ms = title.id, time_ms
    return button


def same_size(project: Project, button_id: str) -> None:
    """The button gets the size that the buttons of a test share (so does its box)."""
    button = project.menus[0].get_button(button_id)
    assert button is not None
    button.rect = Rect(160, 400, 480, 90)


def twin(project: Project) -> Menu:
    """A copy of the first menu, added: its buttons have the ids of those of the first."""
    second = copy.deepcopy(project.menus[0])
    second.id, second.name = new_id(), "Autre menu"
    project.add_menu(second)
    return second
