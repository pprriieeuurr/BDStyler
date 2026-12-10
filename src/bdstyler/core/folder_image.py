"""The ISO image of a disc folder, made to be burned: written, burned, then erased.

The burn engine reads an image (:mod:`bdstyler.burn`), and macOS' ``hdiutil`` wants one too: a
disc folder — the one that holds ``BDMV`` — is therefore imaged first, by the same ``udfkit`` that
writes the image of a compiled disc (:mod:`bdstyler.encoders.iso`), then the image is burned and
erased. ``udfkit`` 0.2.1 writes to a path, in order, and shows no size or sector before it is
done: the image is a real file, of the size of the disc (up to 25 GB, or 50), which the burn then
reads from the start, again for the check.

* :class:`TemporaryImage` is that image of one folder, for as many discs as the series burns: it
  is written once (:meth:`~TemporaryImage.build`) in a directory of its own — beside the folder if
  the volume has the room and lets it, otherwise in the system's temporary folder — and removed as
  a whole (:meth:`~TemporaryImage.remove`): the image and the two checksum files that ``udfkit``
  writes beside it. Whatever stops the build removes what it wrote.
* :func:`build_kept_image` is the image that stays, for the burning tool of the system: that tool
  runs on after BDStyler has returned, and may still read the file.

The image is written without the read-back that a compiled disc's image gets: the checksums are
still computed, but nothing compares what was written with what ``udfkit`` meant to write. What
the burn checks is therefore the identity of the disc with *this image*, not with the folder.

No Qt, and nothing of :mod:`bdstyler.burn`, which knows no disc format.
"""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
import time
from pathlib import Path

from bdstyler.bdmv.capacity import Content, image_size, measure
from bdstyler.bdmv.plan import normalize_volume_label
from bdstyler.encoders.iso import IsoBackend, UdfkitBackend
from bdstyler.files import remove_all, remove_tree
from bdstyler.i18n import format_size, join_list, tr
from bdstyler.tasks import BackendError, TaskContext, ToolError

__all__ = [
    "IMAGE_PREFIX",
    "TemporaryImage",
    "build_kept_image",
    "folder_name",
    "folder_path",
    "folder_problem",
    "image_label",
    "least_image_size",
    "left_message",
    "scratch_dir",
]

_LOG = logging.getLogger(__name__)

#: Start of the name of the directory that holds a temporary image: a crash that leaves one can
#: be told from what the user keeps.
IMAGE_PREFIX = "bdstyler-image-"
#: What the two checksum files beside an image add to it, at most.
_SIDECAR_BYTES = 1_000_000
_SIDECARS = (".sha256", ".manifest.json")
#: Times that erasing is tried, and seconds between two tries: a file that was just read is held
#: for a moment by a virus scanner or an indexer, on Windows above all.
_REMOVE_TRIES = 4
_REMOVE_PAUSE = 0.5


def folder_problem(folder: Path) -> str:
    """Why ``folder`` cannot be imaged; empty: it holds a ``BDMV`` folder, as a disc folder does
    (the ``BDMV`` folder itself is not one)."""
    if (folder / "BDMV").is_dir():
        return ""
    return tr("« {folder} » ne contient pas de dossier BDMV.").format(folder=folder)


def folder_path(folder: Path) -> Path:
    """``folder`` as the user means it: absolute, with ``.`` and ``..`` folded away, so that its
    name and its parent are those of the folder and not of the way it was typed (``..`` names
    nothing, and the parent of ``..`` is a folder inside it). Links are not followed."""
    return Path(os.path.abspath(folder))


def folder_name(folder: Path) -> str:
    """What to call ``folder`` to the user: its name; the root of a volume has none, and is shown
    by its path."""
    shown = folder_path(folder)
    return shown.name or str(shown)


def image_label(folder: Path) -> str:
    """The volume name of the image of ``folder``: its name, as a disc may write it."""
    return normalize_volume_label(folder_path(folder).name)


def least_image_size(folder: Path) -> int:
    """The least that the image of ``folder`` takes, in bytes: its files, in whole sectors. The
    tables of the filesystem come on top (about a megabyte), which only the image says. Raises
    :class:`~bdstyler.tasks.BackendError` if the folder cannot be read."""
    return _measure(folder).size


def left_message(left: list[Path]) -> str:
    """What to tell the user when ``left`` could not be erased: it is theirs to erase."""
    return tr("L'image temporaire n'a pas pu être effacée : effacez {paths} vous-même.").format(
        paths=join_list([tr("« {path} »").format(path=path) for path in left])
    )


def scratch_dir(folder: Path, content: Content) -> Path:
    """Makes, and returns, the directory where the image of ``folder`` (``content``) is written:
    in the folder that holds ``folder``, else in the temporary folder of the system.

    A place is taken if it has the room that the image may need (an upper bound), then, failing
    that, if it has what the files alone take — the image may fit, and the disc says at once if
    it does not. A place where no directory can be made (a folder that is read-only) is passed
    over, and so is a place inside ``folder``, links followed: the image would then hold its own
    directory (the parent of the root of a drive is that root). Raises :class:`ToolError` when
    there is no place.
    """
    least = content.size + _SIDECAR_BYTES
    likely = image_size(content) + _SIDECAR_BYTES
    places: list[Path] = []
    for place in (folder_path(folder).parent, Path(tempfile.gettempdir())):
        if place not in places and not _inside(place, folder):
            places.append(place)
    if not places:
        raise ToolError(
            tr(
                "L'image du disque ne peut être écrite nulle part : le dossier qui contient "
                "« {folder} » et le dossier temporaire du système sont dans ce dossier, et "
                "l'image en ferait partie."
            ).format(folder=folder_path(folder))
        )
    free = {place: _free(place) for place in places}
    _log_leftovers(places)
    refusal: OSError | None = None
    for needed in (likely, least):
        for place in places:
            room = free[place]
            if room is None or room < needed:
                continue
            try:
                return Path(tempfile.mkdtemp(prefix=IMAGE_PREFIX, dir=place))
            except OSError as exc:
                refusal = exc
                free[place] = None  # no more tries here
    if refusal is not None:  # a place had the room, and none could be made
        raise ToolError(
            tr("L'image temporaire du disque ne peut pas être écrite : {error}").format(
                error=refusal.strerror or refusal
            )
        )
    best = max((room for room in free.values() if room is not None), default=0)
    raise ToolError(
        tr(
            "Pas assez de place pour l'image du disque : il en faut au moins {needed}, et le "
            "volume qui en a le plus n'a que {free} de libre."
        ).format(needed=format_size(least, 2), free=format_size(best, 2))
    )


class TemporaryImage:
    """The image of a disc folder, written to be burned and erased afterwards.

    :meth:`build` writes it once — a second call returns the image that is there —; :meth:`remove`
    erases it, and a build after that writes a new one. ``backend`` makes the image
    (:class:`~bdstyler.encoders.iso.UdfkitBackend` without its read-back by default). A
    ``with`` block erases the image on leaving.
    """

    def __init__(self, folder: Path, backend: IsoBackend | None = None) -> None:
        self._folder = folder
        self._backend = backend if backend is not None else UdfkitBackend(verify=False)
        self._directory: Path | None = None
        self._image: Path | None = None
        #: Directories that could not be erased and are tried again at the next removal.
        self._stuck: list[Path] = []

    @property
    def folder(self) -> Path:
        return self._folder

    @property
    def path(self) -> Path | None:
        """The image; ``None``: it is not written, or is erased."""
        return self._image

    def build(self, context: TaskContext | None = None) -> Path:
        """Writes the image and returns its path. Raises :class:`~bdstyler.tasks.ToolError` —
        a folder that holds no ``BDMV``, no room, a failed write — or
        :class:`~bdstyler.tasks.OperationCancelled` after a stop; what was written is erased
        first."""
        if self._image is not None:
            return self._image
        context = context if context is not None else TaskContext()
        problem = folder_problem(self._folder)
        if problem:
            raise BackendError(problem)
        directory = self._directory = scratch_dir(self._folder, _measure(self._folder))
        label = image_label(self._folder)
        try:
            self._image = _write(
                self._backend, self._folder, label, directory / f"{label}.iso", context
            )
        except BaseException:  # a stop, a failure, Ctrl+C: nothing stays
            self.remove()
            raise
        return self._image

    def remove(self) -> list[Path]:
        """Erases the image, whole: the directory that holds it, and the checksums beside it.
        Never raises, and does nothing when there is nothing to erase.

        Returns what could not be erased, after some tries (a file still held by another
        program): the user has to erase it, :func:`left_message` says so. They are tried again
        by the next call.
        """
        directories = [*self._stuck, *([self._directory] if self._directory is not None else [])]
        self._directory = self._image = None
        self._stuck = [directory for directory in directories if not _erase(directory)]
        return list(self._stuck)

    def __enter__(self) -> TemporaryImage:
        return self

    def __exit__(self, *exception: object) -> None:
        self.remove()


def build_kept_image(
    folder: Path,
    destination: Path,
    context: TaskContext | None = None,
    *,
    backend: IsoBackend | None = None,
) -> Path:
    """Writes the image of ``folder`` in ``destination`` and keeps it, for the burning tool of the
    system: ``NAME.iso``, ``NAME-2.iso``… (the first name that is free, with its checksum files),
    ``NAME`` being :func:`image_label`. The checksum files are erased once the image is written.
    Raises as :meth:`TemporaryImage.build` does.
    """
    context = context if context is not None else TaskContext()
    problem = folder_problem(folder)
    if problem:
        raise BackendError(problem)
    if _inside(destination, folder):
        raise ToolError(
            tr(
                "L'image du disque ne peut pas être écrite dans « {destination} » : elle ferait "
                "partie du disque qu'elle contient. Gravez sans l'outil du système, ou copiez "
                "le disque dans un dossier."
            ).format(destination=destination)
        )
    room, needed = _free(destination), _measure(folder).size + _SIDECAR_BYTES
    if room is not None and room < needed:
        raise ToolError(
            tr(
                "Pas assez de place pour l'image du disque : il en faut au moins {needed}, et "
                "le volume de « {path} » n'a que {free} de libre."
            ).format(needed=format_size(needed, 2), path=destination, free=format_size(room, 2))
        )
    label = image_label(folder)
    image = _free_name(destination, label)
    written = [image, *(image.with_name(image.name + suffix) for suffix in _SIDECARS)]
    try:
        _write(
            backend if backend is not None else UdfkitBackend(verify=False),
            folder,
            label,
            image,
            context,
        )
    except BaseException:
        remove_all(written)
        raise
    remove_all(written[1:])
    return image


def _measure(folder: Path) -> Content:
    """What ``folder`` puts in an image; a folder that cannot be read, or that holds a name that
    cannot be written, is a tool error — said before anything is written."""
    try:
        content = measure(folder)
        unwritable = _unwritable_name(folder)
    except OSError as exc:
        raise BackendError(
            tr("Le dossier « {folder} » ne peut pas être lu : {error}").format(
                folder=folder, error=exc.strerror or exc
            )
        ) from exc
    if unwritable is not None:
        raise BackendError(
            tr(
                "Le nom « {path} » ne peut pas être écrit dans l'image : il n'est pas en Unicode "
                "valide (un nom d'une vieille archive ?). Renommez-le."
            ).format(path=unwritable)
        )
    return content


def _unwritable_name(folder: Path) -> str | None:
    """The path of the first file or folder under ``folder`` whose name is not text (a system
    that keeps names as bytes may hold one): the image writes names, and the manifest beside it
    says them in UTF-8. Hidden names stay out of the image, and are not looked at. Shown with
    its stray bytes escaped; ``None``: every name is text."""
    pending = [str(folder)]
    while pending:
        with os.scandir(pending.pop()) as found:
            for entry in found:
                if entry.name.startswith("."):
                    continue
                try:
                    entry.name.encode("utf-8")
                except UnicodeEncodeError:
                    return entry.path.encode("utf-8", "backslashreplace").decode("utf-8")
                if entry.is_dir():
                    pending.append(entry.path)
    return None


def _write(
    backend: IsoBackend, folder: Path, label: str, image: Path, context: TaskContext
) -> Path:
    """The image of ``folder`` written by ``backend``; a write that fails for the disk is a tool
    error like the others."""
    try:
        return backend.build(
            folder, label, image, progress=context.progress, cancel=context.cancel
        ).path
    except OSError as exc:
        raise BackendError(
            tr("L'image ISO temporaire n'a pas pu être écrite : {error}").format(
                error=exc.strerror or exc
            )
        ) from exc
    except UnicodeError as exc:  # a name that the pre-check did not see
        raise BackendError(
            tr("L'image ISO temporaire n'a pas pu être écrite : {error}").format(error=exc)
        ) from exc


def _inside(place: Path, folder: Path) -> bool:
    """``place`` is ``folder``, or a folder in it (links followed)."""
    where, whole = _real(place), _real(folder)
    return where == whole or whole in where.parents


def _real(path: Path) -> Path:
    """``path`` made absolute, its links followed."""
    try:
        return path.resolve()
    except (OSError, RuntimeError):  # a loop of links, a name that the system refuses
        return folder_path(path)


def _free_name(destination: Path, label: str) -> Path:
    """``LABEL.iso``, else ``LABEL-2.iso``…: the first name of which neither the image nor a
    checksum file exists."""
    number = 1
    while True:
        image = destination / (f"{label}.iso" if number == 1 else f"{label}-{number}.iso")
        if not any(
            os.path.lexists(image.with_name(image.name + suffix)) for suffix in ("", *_SIDECARS)
        ):
            return image
        number += 1


def _free(place: Path) -> int | None:
    """Bytes free on the volume of ``place``; ``None``: it cannot be known."""
    try:
        return shutil.disk_usage(place).free
    except OSError:
        return None


def _erase(directory: Path) -> bool:
    """Erases ``directory`` with a few tries; ``False``: something stays."""
    for attempt in range(_REMOVE_TRIES):
        try:
            remove_tree(directory)
        except OSError as exc:
            _LOG.warning("temporary image %s: not erased (try %d): %s", directory, attempt + 1, exc)
            if attempt + 1 < _REMOVE_TRIES:
                time.sleep(_REMOVE_PAUSE)
        else:
            return True
    return False


def _log_leftovers(places: list[Path]) -> None:
    """Notes in the log the directories of an earlier run that are still there (a crash, a
    power cut): they are never erased by themselves, nothing says that no other BDStyler is
    still using one."""
    for place in places:
        try:
            found = sorted(place.glob(f"{IMAGE_PREFIX}*"))
        except OSError:
            continue
        for directory in found:
            _LOG.warning("a temporary image of an earlier run may be left in %s", directory)
