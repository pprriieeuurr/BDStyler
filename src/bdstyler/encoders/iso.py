"""Making the ISO image of a disc: ``IsoBackend`` interface and ``udfkit`` implementation.

A BD-ROM requires UDF 2.50 *with a metadata partition*; few free tools can write it from a
folder (docs/BLURAY_MENUS.md §3 and §7). ``udfkit`` (Apache-2.0, pure Python, no dependency)
does it; the spike (docs/SPIKE_BDMVKIT.md) checked its structures with an independent parser,
its reading by libbluray and by Windows, files larger than 4 GiB and a constant memory
(≈ 21 MiB). The conformance of each backend is declared (:class:`IsoConformance`) so that the
interface can warn when falling back on a tool that does not produce real UDF 2.50.

``udfkit`` writes the image; BDStyler then computes its SHA-256 digests and reads it back
itself (:func:`hash_image`), block after block, with progress and cancellation: ``udfkit``'s
``write_manifest`` and ``verify`` read the whole image without either, minutes long on a
BD-50. The two files written beside the image keep ``udfkit``'s format byte for byte
(:func:`write_manifest`), so that ``udfkit verify`` still reads them.

The library is imported on demand: the rest of the application runs without it.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol, TypeAlias, runtime_checkable

from bdstyler.i18n import join_list, tr
from bdstyler.tasks import (
    BackendError,
    BackendUnavailableError,
    CancelCheck,
    OperationCancelled,
    ProgressCallback,
    TaskContext,
)

__all__ = [
    "ImageDigests",
    "IsoBackend",
    "IsoConformance",
    "IsoResult",
    "UdfkitBackend",
    "hash_image",
    "write_manifest",
]

SECTOR = 2048  # bytes per sector of a disc image
MANIFEST_FORMAT = "udfkit-manifest/1"
_BLOCK = 1 << 20  # bytes read at a time
_REPORTS = 1000  # progress reports per read of an image, at most

#: ``{path on the disc: (first sector, bytes)}``, as ``udfkit``'s writers return them.
Extents: TypeAlias = Mapping[str, tuple[int, int]]


class IsoConformance(StrEnum):
    """What the backend guarantees about the disc format."""

    BD_ROM = "bd-rom"  # UDF 2.50 with a metadata partition
    PARTIAL = "partial"  # readable by many players, not compliant in every respect
    NON_COMPLIANT = "non-compliant"  # e.g. "bridge" UDF 1.02: to be reported to the user


@dataclass(frozen=True, slots=True)
class IsoResult:
    path: Path
    size_bytes: int
    sectors: int  # 2,048-byte sectors
    files: int
    directories: int
    sha256: str  # checksum of the whole image (also written to ``<image>.sha256``)
    verified: bool  # the image was read back and compared with its manifest


@dataclass(frozen=True, slots=True)
class ImageDigests:
    """One read of an image: its size, its SHA-256 and the SHA-256 of each file on it."""

    size: int
    sha256: str
    files: dict[str, str]


def hash_image(
    image: Path,
    extents: Extents,
    *,
    progress: Callable[[float], None] | None = None,
    check: Callable[[], None] | None = None,
) -> ImageDigests:
    """Reads ``image`` once, block after block: the SHA-256 of the whole image and of each file
    of ``extents`` (files that do not overlap), as ``udfkit.manifest`` computes them.

    ``progress`` receives the share read (0 to 1, a thousand times at most); ``check`` is
    called after each block and raises to stop (:meth:`.TaskContext.check`). Raises
    :class:`OSError` if the image cannot be read.
    """
    total = image.stat().st_size
    spans = sorted(
        (sector * SECTOR, sector * SECTOR + size, path) for path, (sector, size) in extents.items()
    )
    digests = {path: hashlib.sha256() for path in extents}
    whole = hashlib.sha256()
    active: list[tuple[int, int, str]] = []
    upcoming, position, reported = 0, 0, 0  # the caller reports the start
    with image.open("rb") as stream:
        while block := stream.read(_BLOCK):
            end = position + len(block)
            view = memoryview(block)
            whole.update(view)
            while upcoming < len(spans) and spans[upcoming][0] < end:
                active.append(spans[upcoming])
                upcoming += 1
            for start, stop, path in active:
                low, high = max(start, position), min(stop, end)
                if low < high:
                    digests[path].update(view[low - position : high - position])
            active = [span for span in active if span[1] > end]
            position = end
            if check is not None:
                check()
            share = _REPORTS * position // total if total else _REPORTS
            if progress is not None and share != reported:
                reported = share
                progress(share / _REPORTS)
    files = {path: digest.hexdigest() for path, digest in digests.items()}
    return ImageDigests(size=position, sha256=whole.hexdigest(), files=files)


def write_manifest(image: Path, extents: Extents, digests: ImageDigests) -> tuple[Path, Path]:
    """Writes ``<image>.sha256`` and ``<image>.manifest.json`` beside ``image`` from ``digests``,
    byte for byte as ``udfkit.manifest.write_manifest`` does after its own read of the image.

    Returns the paths of the two files.
    """
    name = image.name
    document = {
        "format": MANIFEST_FORMAT,
        "image": name,
        "bytes": digests.size,
        "sha256": digests.sha256,
        "sector_size": SECTOR,
        "files": [
            {"path": path, "sector": sector, "bytes": size, "sha256": digests.files[path]}
            for path, (sector, size) in _in_disc_order(extents)
        ],
    }
    checksum = image.with_name(f"{name}.sha256")
    manifest = image.with_name(f"{name}.manifest.json")
    with checksum.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(f"{digests.sha256}  {name}\n")
    with manifest.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(document, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    return checksum, manifest


def _in_disc_order(extents: Extents) -> list[tuple[str, tuple[int, int]]]:
    """The files by first sector, then by path, as in ``udfkit``'s manifest."""
    return sorted(extents.items(), key=lambda item: (item[1][0], item[0]))


@runtime_checkable
class IsoBackend(Protocol):
    """Writes an ISO image from a disc folder (containing ``BDMV/``)."""

    name: str
    conformance: IsoConformance

    def missing_requirements(self) -> list[str]:
        """Items to install for the backend to work (empty list = ready)."""
        ...

    def build(
        self,
        folder: Path,
        label: str,
        out_iso: Path,
        *,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> IsoResult:
        """Writes ``out_iso``; ``label``: volume name (A–Z, 0–9, ``_``, 32 characters at most)."""
        ...


class UdfkitBackend:
    """UDF 2.50 + metadata image with ``udfkit``, its SHA-256 manifest and a read-back.

    ``date`` sets the timestamp of the image (the current time by default): with the same date,
    the same input gives the same image, byte for byte. ``verify`` reads the image back after
    writing and compares it with its manifest (one extra read pass); ``overwrite`` allows
    replacing an existing image. A cancellation removes the image and its manifest, at every
    step.
    """

    name = "udfkit"
    conformance = IsoConformance.BD_ROM

    def __init__(
        self, *, date: datetime | None = None, verify: bool = True, overwrite: bool = False
    ) -> None:
        self._date = date
        self._verify = verify
        self._overwrite = overwrite

    def missing_requirements(self) -> list[str]:
        try:
            importlib.import_module("udfkit")
        except ImportError:
            return [tr('la bibliothèque Python « udfkit » (pip install "bdstyler[udfkit]")')]
        return []

    def build(
        self,
        folder: Path,
        label: str,
        out_iso: Path,
        *,
        progress: ProgressCallback | None = None,
        cancel: CancelCheck | None = None,
    ) -> IsoResult:
        missing = self.missing_requirements()
        if missing:
            raise BackendUnavailableError(
                tr("Éléments manquants : {items}").format(items=join_list(missing))
            )
        if not (folder / "BDMV").is_dir():
            raise BackendError(
                tr("« {folder} » ne contient pas de dossier BDMV.").format(folder=folder)
            )
        if out_iso.exists() and not self._overwrite:
            raise BackendError(tr("L'image « {out_iso} » existe déjà.").format(out_iso=out_iso))
        bluray: Any = importlib.import_module("udfkit.bluray")
        udf_error: type[Exception] = importlib.import_module("udfkit.errors").UdfError

        context = TaskContext(progress, cancel)
        context.report(tr("Écriture de l'image ISO"), 0.0)
        try:  # udfkit removes the partial image itself, whatever stops it
            stats = bluray.write_image(
                str(folder),
                str(out_iso),
                label,
                date=self._date,
                on_progress=context.window(0.0, 0.6, tr("Écriture de l'image ISO")),
            )
        except udf_error as exc:
            hint = getattr(exc, "hint", None)
            message = tr("udfkit : {error}").format(error=exc)
            if hint:
                message = tr("{message} ({hint})").format(message=message, hint=hint)
            raise BackendError(message) from exc
        extents = {
            str(path): (int(sector), int(size)) for path, (sector, size) in stats["extents"].items()
        }
        written = [out_iso]
        try:
            hashed = 0.8 if self._verify else 1.0
            digests = _read(
                out_iso,
                extents,
                context,
                context.window(0.6, hashed, tr("Calcul des empreintes SHA-256")),
            )
            beyond = [
                path
                for path, (sector, size) in _in_disc_order(extents)
                if sector * SECTOR + size > digests.size
            ]
            if beyond:
                raise BackendError(_mismatch(beyond))
            checksum, manifest = write_manifest(out_iso, extents, digests)
            written += (checksum, manifest)
            if self._verify:
                _verify(
                    out_iso,
                    checksum,
                    manifest,
                    context,
                    context.window(0.8, 1.0, tr("Relecture et vérification de l'image")),
                )
        except OperationCancelled:
            for path in written:
                with contextlib.suppress(OSError):
                    path.unlink(missing_ok=True)
            raise
        context.report(tr("Image ISO terminée"), 1.0)
        return IsoResult(
            path=out_iso,
            size_bytes=stats["bytes"],
            sectors=stats["sectors"],
            files=stats["files"],
            directories=stats["directories"],
            sha256=digests.sha256,
            verified=self._verify,
        )


def _read(
    image: Path, extents: Extents, context: TaskContext, step: Callable[[float], None]
) -> ImageDigests:
    """:func:`hash_image` as a step of a task: its progress, its cancellation, its error."""
    step(0.0)
    try:
        return hash_image(image, extents, progress=step, check=context.check)
    except OSError as exc:
        raise _unreadable(image, exc) from exc


def _verify(
    image: Path,
    checksum: Path,
    manifest: Path,
    context: TaskContext,
    step: Callable[[float], None],
) -> None:
    """Reads ``image`` again and compares it with the files written beside it, as
    ``udfkit verify`` does: the whole image, each file, and the ``.sha256`` file."""
    try:
        document = json.loads(manifest.read_text(encoding="utf-8"))
        files = {
            str(entry["path"]): (int(entry["sector"]), int(entry["bytes"]), str(entry["sha256"]))
            for entry in document["files"]
        }
        size, sha256 = int(document["bytes"]), str(document["sha256"])
        summed = checksum.read_text(encoding="utf-8").split()[:1] == [sha256]
    except OSError as exc:
        raise _unreadable(manifest, exc) from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise BackendError(_mismatch([])) from exc
    again = _read(
        image, {path: (sector, n) for path, (sector, n, _) in files.items()}, context, step
    )
    differing = [
        path
        for path, (sector, n, digest) in sorted(
            files.items(), key=lambda item: (item[1][0], item[0])
        )
        if again.files[path] != digest or sector * SECTOR + n > again.size
    ]
    if differing or not summed or (again.size, again.sha256) != (size, sha256):
        raise BackendError(_mismatch(differing))


def _mismatch(differing: list[str]) -> str:
    return tr(
        "L'image écrite ne correspond pas à son manifeste : ne la gravez pas "
        "(fichiers différents : {differing})."
    ).format(differing=join_list(differing) or tr("aucun fichier, structures altérées"))


def _unreadable(path: Path, error: OSError) -> BackendError:
    return BackendError(
        tr("Relecture de « {path} » impossible : {error}").format(
            path=path, error=error.strerror or error
        )
    )
