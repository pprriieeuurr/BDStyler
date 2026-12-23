"""The pictures of the videos that buttons show, got before the disc is compiled.

A button that shows a video (``Button.thumbnail_title_id`` at ``thumbnail_time_ms``) has its
picture burned in the *background* of its menu, the same area of its three pictures being made
transparent (:mod:`bdstyler.core.thumbnail_area`). The renderers draw only what they are given
and never run ffmpeg, and ``core.pipeline.prepare`` calls them in the interface thread: the
pictures are extracted *before* it, here, in one batch that the interface runs in a worker
(a dialog with progress and a Cancel button), that the command line runs where it is, and that
the Android application runs before it prepares its disc. Experimental: a picture burned in the
menu has not been tried on a player yet (since 2.1.0).

* :func:`wanted_thumbnails`, :func:`thumbnail_request`: the buttons that ask for a picture, each
  with the key of the picture it needs (the size of its box, covered, at the instant of a picture
  of the video);
* :func:`extract_thumbnails`: one picture at a time, the same one only once, each one that cannot
  be had keeping the play sign with a sentence that says why. Only the user stops it:
  ``OperationCancelled`` is never caught. The pictures are by the id of the menu and of the
  button: the number of the pictures of a button in the plan (``button01``) counts the visible
  buttons only, and two menus may have a button of the same id;
* :func:`with_frames`: the pictures handed to the renderer of the menus, without giving
  ``core.pipeline.RenderAssets`` a fourth argument (``functools.partial``, by name);
* :func:`thumbnail_warnings`: what ``core.pipeline.assess`` says before anything is extracted
  (the model and one ``stat`` for each video: no process), so the dialog and ``validate`` say it
  too.

The pictures stay in memory, in the batch: nothing is written to disk, and ``FrameCache`` (which is
for the interface thread alone) is not touched, as the batch runs in another thread.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from bdstyler.core.button_pictures import button_name
from bdstyler.core.chapters import format_timecode
from bdstyler.core.frames import (
    FrameKey,
    Unavailable,
    extract_for_preview,
    frame_key,
    frame_source,
    last_frame_ms,
    snap,
    unavailable_text,
)
from bdstyler.core.thumbnail_area import ProjectFrames, layout_of
from bdstyler.encoders.ffmpeg import Frame, FrameFit
from bdstyler.encoders.runner import ProcessTimeout
from bdstyler.i18n import tr, trn
from bdstyler.models import Button, Menu, Project, Title
from bdstyler.tasks import BackendUnavailableError, CancelCheck, TaskContext, ToolError

if TYPE_CHECKING:
    from bdstyler.core.pipeline import RenderAssets

__all__ = [
    "ExtractFrame",
    "ThumbnailBatch",
    "ThumbnailRequest",
    "extract_thumbnails",
    "thumbnail_request",
    "thumbnail_warnings",
    "wanted_thumbnails",
    "with_frames",
]

#: Gets the picture that a key stands for (``core.frames.extract_for_preview``): blocking, it ends
#: in ``OperationCancelled`` once ``cancel`` says so. The tests give another, so that none needs
#: ffmpeg.
ExtractFrame = Callable[[FrameKey, CancelCheck], Frame]


@dataclass(frozen=True, slots=True)
class ThumbnailRequest:
    """A button that shows a video, and the picture that it needs."""

    menu_id: str
    button_id: str
    #: How a message calls the button: its text, its name or its number among the visible ones.
    name: str
    #: The picture: the file as it is now, the instant of the picture of the video that is shown
    #: at the instant asked, the size of the box of the button, covered.
    key: FrameKey
    #: The instant that the button asks for, as the project holds it.
    requested_ms: int
    #: The instant of the last picture of the video.
    last_ms: int
    #: The video ends before the instant asked: its last picture is the one that is taken.
    past_the_end: bool
    #: ``validate_project`` says so already (``button.thumbnail_beyond_end``): the duration that
    #: the analysis gave the title is not past the instant.
    announced: bool

    @property
    def unannounced(self) -> bool:
        """The instant is past the end of the video and nothing said so yet: the video stream ends
        before the file does, and the instant is between the two.
        """
        return self.past_the_end and not self.announced


@dataclass(frozen=True, slots=True)
class ThumbnailBatch:
    """What the extraction of the pictures gave: the pictures, and what could not be had."""

    #: The pictures, by the id of the menu and of the button (:data:`ProjectFrames`): the same
    #: object for the buttons that show the same picture.
    frames: dict[tuple[str, str], Frame] = field(default_factory=dict)
    #: The visible buttons that show a video and keep the play sign: no picture could be had.
    kept: int = 0
    #: What was found on the way (an instant past the end, an extraction that failed), one
    #: sentence each, in the order of the buttons.
    warnings: tuple[str, ...] = ()

    @property
    def extracted(self) -> int:
        """The buttons that have their picture."""
        return len(self.frames)

    def log_line(self) -> str:
        """How many buttons have their picture and how many keep the play sign, for the log."""
        parts = []
        if self.extracted:
            parts.append(
                trn("{count} extraite", "{count} extraites", self.extracted).format(
                    count=self.extracted
                )
            )
        if self.kept:
            parts.append(
                trn(
                    "{count} gardée avec le signe de lecture",
                    "{count} gardées avec le signe de lecture",
                    self.kept,
                ).format(count=self.kept)
            )
        if not parts:
            return tr("Vignettes vidéo : aucune.")
        return tr("Vignettes vidéo : {counts}.").format(counts=", ".join(parts))


# --------------------------------------------------------------------------- #
# Which buttons need a picture
# --------------------------------------------------------------------------- #
def _shown(project: Project, only: Menu | None = None) -> Iterator[tuple[Menu, Button, int, Title]]:
    """Each visible button that shows a video of the project (of the menu ``only`` if given): its
    menu, the button, its number among the visible buttons of the menu (that of its pictures in
    the plan) and its title. A hidden button is not burned; one whose title is gone is an error
    that blocks the compilation.
    """
    for menu in project.menus:
        if only is not None and menu.id != only.id:
            continue
        number = 0
        for button in menu.buttons():
            if not button.visible:
                continue
            number += 1
            title = project.get_title(button.thumbnail_title_id)
            if title is not None:
                yield menu, button, number, title


def _looked_at(
    menu: Menu, button: Button, number: int, title: Title
) -> ThumbnailRequest | str | None:
    """The request of a button that shows a video, or why it has none (words for a sentence),
    ``None`` when the compilation is refused anyway: its title waits for a video (a slot), or the
    button is wider or taller than its menu (it is never in the frame, ``element.outside``), so
    that a picture of its size is not asked for: a picture is the size of the menu at most.

    Takes one ``stat`` of the video and runs nothing. Where the button is, in the menu or over its
    edge, changes no picture: one that is dragged over the edge in the editor keeps its picture.
    """
    source = frame_source(title)
    if source is Unavailable.SLOT:
        return None
    width, height = menu.size
    if button.rect.width > width or button.rect.height > height:
        return None
    if isinstance(source, Unavailable):
        return unavailable_text(source)
    layout = layout_of(button)
    size = None if layout is None else layout.size
    if size is None:  # the box is too small for a picture
        return tr("Le bouton est trop petit pour contenir une image.")
    requested = button.thumbnail_time_ms
    duration = title.duration_ms
    return ThumbnailRequest(
        menu_id=menu.id,
        button_id=button.id,
        name=button_name(button, number),
        key=frame_key(source, snap(source, requested), size[0], size[1], FrameFit.COVER),
        requested_ms=requested,
        last_ms=last_frame_ms(source),
        past_the_end=requested >= source.duration_ms,
        announced=duration is not None and duration > 0 and requested >= duration,
    )


def thumbnail_request(project: Project, menu: Menu, button: Button) -> ThumbnailRequest | None:
    """The picture that ``button`` of ``menu`` needs, or ``None``: it shows no video, it is hidden,
    its title is a slot, is not analysed, has no video or no file, or the button is too small for
    a picture (it keeps the play sign), or larger than its menu (the compilation is refused).
    """
    for shown, each, number, title in _shown(project):
        if shown is menu and each is button:
            found = _looked_at(shown, each, number, title)
            return found if isinstance(found, ThumbnailRequest) else None
    return None


def wanted_thumbnails(project: Project, menu: Menu | None = None) -> list[ThumbnailRequest]:
    """The buttons that ask for a picture, menu after menu, in the order of the buttons: those of
    ``menu`` alone if it is given (the editor asks for the menu it shows: one ``stat`` per button
    of that menu, not of the project).
    """
    found = (_looked_at(*shown) for shown in _shown(project, menu))
    return [request for request in found if isinstance(request, ThumbnailRequest)]


# --------------------------------------------------------------------------- #
# What is said, before and after
# --------------------------------------------------------------------------- #
def _cannot(name: str, reason: str) -> str:
    """The sentence of a picture that cannot be had (the full stop of ``reason`` is dropped)."""
    return tr(
        "La vignette de « {label} » ne peut pas être extraite : {reason} ; le signe de lecture "
        "sera gravé à sa place."
    ).format(label=name, reason=reason.strip().rstrip("."))


def thumbnail_warnings(project: Project) -> tuple[str, ...]:
    """What to say of the thumbnails before the disc is made: a sentence for each visible button
    whose picture cannot be had (its video is not analysed, has no picture or is not there, or
    the button is too small), menu after menu, then, last and once, that a picture burned in the
    menu is experimental, if at least one is to be.

    The model and one ``stat`` for each video, no process: the dialog asks it when it opens.
    """
    sentences: list[str] = []
    burned = False
    for menu, button, number, title in _shown(project):
        found = _looked_at(menu, button, number, title)
        if isinstance(found, str):
            sentences.append(_cannot(button_name(button, number), found))
        elif found is not None:
            burned = True
    if burned:
        sentences.append(
            tr(
                "Vignettes vidéo : fonction expérimentale, jamais essayée sur une platine (le "
                "cadre est gravé dans le fond du menu et la zone du bouton est transparente)."
            )
        )
    return tuple(sentences)


def _past_the_end(request: ThumbnailRequest) -> str:
    return tr(
        "La vignette de « {label} » est prise à {time}, après la dernière image de la vidéo "
        "({last}) : la dernière image sera gravée."
    ).format(
        label=request.name,
        time=format_timecode(request.requested_ms),
        last=format_timecode(request.last_ms),
    )


# --------------------------------------------------------------------------- #
# Extraction
# --------------------------------------------------------------------------- #
def _never() -> bool:
    return False


def extract_thumbnails(
    project: Project,
    *,
    extract: ExtractFrame = extract_for_preview,
    context: TaskContext | None = None,
) -> ThumbnailBatch:
    """The pictures of the buttons of ``project`` that show a video, extracted one after the other.

    The same picture (the same key) is extracted once for all the buttons that show it. Each
    ``context.report`` is a cancellation point (``OperationCancelled`` ends the batch, nothing is
    kept), and ``context.cancel`` goes to ``extract``, which stops ffmpeg at once.

    A picture that cannot be had leaves its buttons with the play sign and a sentence in
    ``warnings``, and the others go on: ffmpeg that fails or finds no picture (``ToolError``), a
    file that cannot be read (``OSError``). When ffmpeg cannot be run at all, nothing more is
    tried (one sentence); when a file does not answer in time, nothing more is asked of it (one
    sentence): a stalled drive would cost the time limit once for each of its buttons.

    An instant past the end of the video is clamped to its last picture, and said here only when
    ``validate_project`` does not say it (:attr:`ThumbnailRequest.unannounced`).
    """
    context = context or TaskContext()
    cancel = context.cancel or _never
    looked = [found for shown in _shown(project) if (found := _looked_at(*shown)) is not None]
    requests = [found for found in looked if isinstance(found, ThumbnailRequest)]
    groups: dict[FrameKey, list[ThumbnailRequest]] = {}
    for request in requests:
        groups.setdefault(request.key, []).append(request)
    warnings = [_past_the_end(request) for request in requests if request.unannounced]
    frames: dict[tuple[str, str], Frame] = {}
    stalled: dict[Path, bool] = {}  # the files that did not answer: said once, when passed over
    for done, (key, wanting) in enumerate(groups.items()):
        if key.path in stalled:
            if not stalled[key.path]:
                stalled[key.path] = True
                warnings.append(
                    tr(
                        "Les autres vignettes de « {name} » ne sont pas essayées : le signe de "
                        "lecture sera gravé à leur place."
                    ).format(name=key.path.name)
                )
            continue
        context.report(tr("Extraction des vignettes…"), done / len(groups))
        try:
            frame = extract(key, cancel)
        except BackendUnavailableError as exc:
            warnings.append(
                tr(
                    "Les vignettes ne peuvent pas être extraites : {reason} ; le signe de lecture "
                    "sera gravé à leur place."
                ).format(reason=str(exc).strip().rstrip("."))
            )
            break  # without ffmpeg, the others cannot be had either
        except ProcessTimeout as exc:
            stalled[key.path] = False
            warnings.extend(_cannot(request.name, str(exc)) for request in wanting)
        except (ToolError, OSError) as exc:
            warnings.extend(_cannot(request.name, str(exc)) for request in wanting)
        else:
            for request in wanting:
                frames[(request.menu_id, request.button_id)] = frame
    if groups:
        context.report(tr("Extraction des vignettes…"), 1.0)
    return ThumbnailBatch(frames=frames, kept=len(looked) - len(frames), warnings=tuple(warnings))


def with_frames(render_assets: RenderAssets, batch: ThumbnailBatch) -> RenderAssets:
    """``render_assets`` that hands the pictures of ``batch`` to the renderer of the menus, by
    name (``frames=``): ``RenderAssets`` keeps its three arguments, which the callers and the tests
    rely on. Without a picture it is ``render_assets`` itself, which is never given an argument
    that it may not know, and writes what it always wrote.
    """
    if not batch.frames:
        return render_assets
    frames: ProjectFrames = batch.frames
    renderer: Callable[..., object] = render_assets  # it takes ``frames``, the type does not say
    return functools.partial(renderer, frames=frames)
