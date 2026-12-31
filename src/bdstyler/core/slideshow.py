"""Slideshows of photos as titles (EXPERIMENTAL, since 2.11.0): the chapters that follow the photos,
and the fields that a change of a slideshow writes.

A slideshow title has one chapter a photo, at the instant from which the photo is alone on screen
(:meth:`~bdstyler.models.Slideshow.starts_ms`). These chapters are not edited on their own: every
change of the slideshow writes it and its chapters together (:func:`slideshow_fields`), and opening
a project writes them again if they disagree (:func:`sync_chapters`). The name of a chapter is that
of its photo (:attr:`~bdstyler.models.Slide.name`).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from bdstyler.i18n import tr
from bdstyler.models import (
    DEFAULT_SLIDE_MS,
    Chapter,
    Deinterlace,
    EncodingMode,
    Slide,
    Slideshow,
    Title,
)

__all__ = [
    "chapters_locked_text",
    "default_chapter_name",
    "new_slideshow_title",
    "slideshow_chapters",
    "slideshow_fields",
    "sync_chapters",
]


def default_chapter_name(number: int) -> str:
    """The name of the chapter of an unnamed photo, ``number`` from 1."""
    return tr("Photo {number}").format(number=number)


def chapters_locked_text() -> str:
    """Why the chapters of a slideshow cannot be added, removed or moved on their own."""
    return tr(
        "Les chapitres d'un diaporama suivent ses photos : ajoutez, retirez ou déplacez des "
        "photos, ou changez leur durée."
    )


def slideshow_chapters(show: Slideshow) -> list[Chapter]:
    """One chapter a photo, from where it is alone on screen, named after it."""
    return [
        Chapter(time_ms=start, name=slide.name or default_chapter_name(number))
        for number, (slide, start) in enumerate(
            zip(show.slides, show.starts_ms(), strict=True), start=1
        )
    ]


def sync_chapters(title: Title) -> None:
    """Writes the chapters of a slideshow title again if they do not stand where its photos are (a
    project edited by hand); a list that does keeps the names that it has, those of unnamed photos
    included (saved in another language). Nothing for a title that is not a slideshow.
    """
    show = title.slideshow
    if show is None:
        return
    fresh = slideshow_chapters(show)
    old = title.sorted_chapters()
    if [chapter.time_ms for chapter in old] != [chapter.time_ms for chapter in fresh]:
        title.chapters = fresh
        return
    title.chapters = [
        Chapter(time_ms=new.time_ms, name=slide.name or kept.name or new.name)
        for new, kept, slide in zip(fresh, old, show.slides, strict=True)
    ]


def slideshow_fields(title: Title, show: Slideshow) -> dict[str, Any]:
    """The fields to set together on ``title`` so that it plays ``show``: the slideshow and its
    chapters and, for a title that played a video, what belonged to that video (its subtitle files
    stay). Its name, its end of playback, its pop-up menu and the buttons that lead to it stay; the
    pictures of the buttons move with the chapters (:func:`bdstyler.core.slots.moments_following`).
    """
    fields: dict[str, Any] = {"slideshow": show, "chapters": slideshow_chapters(show)}
    if title.slideshow is None:
        fields.update(
            source_path=None,
            media=None,
            audio_tracks=[],
            subtitle_tracks=[track for track in title.subtitle_tracks if track.is_file],
            encoding=EncodingMode.AUTO,
            copy_unchecked=False,
            deinterlace=Deinterlace.AUTO,
        )
    return fields


def new_slideshow_title(
    photos: Sequence[Path], name: str = "", *, duration_ms: int = DEFAULT_SLIDE_MS
) -> Title:
    """A title ready to add that shows ``photos`` in this order, each ``duration_ms`` long."""
    show = Slideshow(slides=[Slide(path=path, duration_ms=duration_ms) for path in photos])
    return Title(name=name or tr("Diaporama"), slideshow=show, chapters=slideshow_chapters(show))
