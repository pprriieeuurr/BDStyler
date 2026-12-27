"""Reading a disc and comparing it with its image: the check of a burn, and the check of a disc
that was burned before.

The burn ends by reading its disc again (:meth:`.engine._Burn._verify`); "check a disc" does
the same on a disc that someone burned some other day. Both go through :func:`compare_with_image`,
so that "identical" means the same thing, byte for byte, for both: the image read in chunks of an
error-correction block, its last sector completed with zeros, a stop looked for between two
chunks, a sector that does not read named with what the drive said, one that differs named too.

The image is opened once, before the drive is asked anything, and stays open until the end
(:func:`opened_image`): its size alone does not tell that it reads — another program may hold it
without sharing it, its owner may deny the reading —, and an image that is refused must not cost
a drive taken from the other programs, a tray locked or a disc formatted. Whatever the system
refuses afterwards (the disk or the share that holds the image went away) is a
:class:`~.job.BurnError` that says what is true of the disc then (:attr:`Policy.uncompared`),
never an error of the program.

What differs is a :class:`Policy`. A disc that has just been closed is not always seen by its
drive yet: the burn has :class:`remedies` for that (start the disc again, load it again), and
says that the disc is lost when the check fails (``written``). A disc that the user puts in
has been looked at by the drive already: :func:`verify` tries nothing — a check that ejected or
reloaded the disc could hide a bad one —, tells the user to take the disc out and put it back
when the very first read is refused, and writes nothing, whatever happens: only the commands
that read are sent (TEST UNIT READY, INQUIRY, READ CAPACITY, READ(10), READ DISC STRUCTURE,
PREVENT ALLOW MEDIUM REMOVAL, and START STOP UNIT to open the tray when asked).

The check of a disc reads it from its first sector, for as many sectors as the image has: a
rewritable disc or a disc with a longer session holds more than the image, and only the image is
compared.
It never goes through :func:`.engine.examine`, which says nothing of a closed disc.

No Qt import, nothing of the operating system here.
"""

from __future__ import annotations

import contextlib
import logging
import math
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from bdstyler.i18n import format_size, tr
from bdstyler.tasks import TaskContext

from .job import (
    BurnCancelled,
    BurnError,
    Disc,
    DiscState,
    Drive,
    VerifyCancelled,
    VerifyReport,
)
from .mmc import Mmc
from .scsi import (
    ILLEGAL_REQUEST,
    MEDIUM_ERROR,
    SECTOR,
    ScsiError,
    Transport,
    TransportError,
)

__all__ = [
    "CLUSTER",
    "LOAD_PATIENCE",
    "Policy",
    "Remedy",
    "Reporter",
    "chunk_of",
    "compare_with_image",
    "eject_tray",
    "image_sectors",
    "image_size",
    "lock_tray",
    "no_longer_read",
    "opened_image",
    "unavailable",
    "verify",
    "whole_sectors",
]

_LOG = logging.getLogger(__name__)

#: Sectors of an error-correction block of a Blu-ray disc: what one command writes, and reads.
CLUSTER = 32
#: Seconds given to a drive that has just taken a disc to say what it holds.
LOAD_PATIENCE = 40.0
#: Seconds between two reports of progress.
_REPORT_EVERY = 0.25


class Reporter:
    """What a job tells its user, and what the user tells it: the progress, a few times a second
    at most, and the request to stop."""

    def __init__(self, context: TaskContext | None, clock: Callable[[], float]) -> None:
        self._context = context
        self._clock = clock
        self._last = -math.inf
        #: The progress told last, from 0 to 1.
        self.fraction = 0.0

    def report(self, message: str, fraction: float, *, force: bool = True) -> None:
        """Tells the progress; a stop request is never raised from here."""
        now = self._clock()
        if not force and now - self._last < _REPORT_EVERY:
            return
        self._last = now
        self.fraction = min(1.0, max(0.0, fraction))
        context = self._context
        if context is not None and context.progress is not None:
            context.progress(message, self.fraction)

    def stop_requested(self) -> bool:
        context = self._context
        return context is not None and context.cancel is not None and context.cancel()


@dataclass(frozen=True, slots=True)
class Remedy:
    """What is tried when the drive refuses the first read of a disc that it has just closed."""

    #: Does it; ``False``: it did not work, the drive cannot be made to read.
    act: Callable[[], bool]
    #: A sector that the drive reads and cannot correct (a medium error) is not mended by
    #: loading the disc again: this remedy is dropped then.
    useless_after_medium_error: bool = False


@dataclass(frozen=True, slots=True)
class Policy:
    """What the check of a disc does, and says, that depends on whose disc it is."""

    #: A failure of the check says that the disc received data: it is lost if it is write-once.
    written: bool
    #: What a stop request raises.
    cancelled: Callable[[], BurnCancelled]
    #: What a check that its image fails says, from what happened to the image: it is shorter
    #: than it was, or the system does not read it any more (:func:`image_sectors`).
    uncompared: Callable[[str], BurnError]
    #: What the first read, refused with nothing left to try, says.
    unread: Callable[[ScsiError], BurnError]
    #: Tried in order when the first read is refused; none: the first refusal is final.
    remedies: tuple[Remedy, ...] = ()


def chunk_of(transport: Transport) -> int:
    """Sectors per command: an error-correction block, less when the adapter carries less."""
    return max(1, min(CLUSTER, transport.max_transfer // SECTOR))


def whole_sectors(
    data: bytes, count: int, position: int, changed: Callable[[int], BurnError]
) -> bytes:
    """``count`` whole sectors of the image: the last one is completed with zeros.

    ``data`` is what was read of the image from sector ``position``; ``changed`` makes the
    error of an image that stops short of that (it was shortened while it was used).
    """
    size = count * SECTOR
    if len(data) == size:
        return data
    if len(data) <= size - SECTOR:  # more than the end of a sector is missing
        raise changed(position + len(data) // SECTOR)
    return data + bytes(size - len(data))


def image_sectors(
    source: BinaryIO,
    count: int,
    position: int,
    changed: Callable[[int], BurnError],
    lost: Callable[[int, OSError], BurnError],
) -> bytes:
    """``count`` whole sectors of the image open as ``source``, from its sector ``position``:
    the last one is completed with zeros.

    The sector is looked for each time: the same image is read for the writing, then for the
    check, and again from its start when a drive is asked twice for its first sectors.
    ``changed`` makes the error of an image that stops short (:func:`whole_sectors`), ``lost``
    that of an image that the system does not read any more.
    """
    try:
        source.seek(position * SECTOR)
        data = source.read(count * SECTOR)
    except OSError as exc:
        raise lost(position, exc) from exc
    return whole_sectors(data, count, position, changed)


def no_longer_read(sector: int, error: OSError) -> str:
    """What is said of an image that the system does not read any more, once it was opened:
    where, and what the system answered."""
    return tr("L'image ne se lit plus au secteur {sector} : {detail}.").format(
        sector=sector, detail=error.strerror or error
    )


def _refused(image: Path, error: OSError) -> BurnError:
    """The system does not give the image, or its size."""
    return BurnError(
        tr("L'image « {path} » est illisible : {error}").format(
            path=image, error=error.strerror or error
        )
    )


def image_size(image: Path) -> int:
    """Bytes of ``image``; :class:`~.job.BurnError` when it cannot be read, or is empty."""
    try:
        size = image.stat().st_size
    except OSError as exc:
        raise _refused(image, exc) from exc
    if size <= 0:
        raise BurnError(tr("L'image « {path} » est vide.").format(path=image))
    return size


@contextlib.contextmanager
def opened_image(image: Path) -> Iterator[BinaryIO]:
    """``image``, open to be read, for the time of a burn or of a check;
    :class:`~.job.BurnError` when the system refuses to open it.

    An image has a size (:func:`image_size`) and may still not open: another program holds it
    without sharing it, its owner denies the reading. It is therefore opened before the drive is
    asked anything, and kept open: a file that is erased or renamed between the writing and the
    check does not take away an image that is open.
    """
    try:
        source = image.open("rb")
    except OSError as exc:
        raise _refused(image, exc) from exc
    try:
        yield source
    finally:
        # the disk that held the image may have gone: nothing is lost with a file that was read
        with contextlib.suppress(OSError):
            source.close()


def compare_with_image(
    mmc: Mmc,
    source: BinaryIO,
    *,
    start: int,
    sectors: int,
    size: int,
    chunk: int,
    base: float,
    reporter: Reporter,
    policy: Policy,
) -> None:
    """Reads ``sectors`` sectors of the disc, from sector ``start``, and compares them with
    the image open as ``source`` (:func:`opened_image`), whose size is ``size`` bytes. The check
    has the progress from ``base`` to 1.

    Raises :class:`~.job.BurnError` for a sector that does not read or that differs (named),
    whatever ``policy`` makes of a stop or of an image that fails, and
    :class:`~.scsi.TransportError` when the drive is lost.
    """

    def changed(sector: int) -> BurnError:
        """The image is shorter than it was when the check began."""
        return policy.uncompared(
            tr(
                "L'image a changé pendant la vérification : elle s'arrête au secteur {sector}."
            ).format(sector=sector)
        )

    def lost(sector: int, error: OSError) -> BurnError:
        """The disk or the share that holds the image went away."""
        _LOG.error("reading the image at sector %d: %s", sector, error)
        return policy.uncompared(no_longer_read(sector, error))

    position = 0
    remedies = list(policy.remedies)
    unreadable: ScsiError | None = None  # a medium error: the disc does not read there
    reporter.report(tr("Vérification du disque…"), base)
    while position < sectors:
        if reporter.stop_requested():
            raise policy.cancelled()
        count = min(chunk, sectors - position)
        expected = image_sectors(source, count, position, changed, lost)
        lba = start + position
        try:
            read = mmc.read(lba, count)
        except ScsiError as exc:
            if exc.sense.key == MEDIUM_ERROR and unreadable is None:
                # the drive reads the disc and cannot correct it: loading it again mends
                # nothing (a respin may still help a drive not yet settled)
                unreadable = exc
                remedies = [remedy for remedy in remedies if not remedy.useless_after_medium_error]
            if position == 0 and remedies:
                # a drive that does not see yet the disc that it has just closed
                _LOG.info("first read refused: %s", exc)
                if not remedies.pop(0).act():
                    raise policy.unread(exc) from exc
                continue
            if position == 0 and not policy.remedies and unreadable is None:
                _LOG.info("first read refused: %s", exc)
                raise policy.unread(exc) from exc
            failure = unreadable if position == 0 and unreadable is not None else exc
            _LOG.error("reading sector %d: %s", lba, exc)
            raise BurnError(
                tr(
                    "Le disque gravé ne se relit pas au secteur {sector} : {detail}. "
                    "Il ne faut pas s'y fier."
                ).format(sector=lba, detail=failure),
                written=policy.written,
            ) from exc
        if read != expected:
            bad = lba + _first_difference(read, expected) // SECTOR
            _LOG.error("sector %d differs from the image", bad)
            raise BurnError(
                tr(
                    "Le disque gravé diffère de l'image au secteur {sector} : il ne faut "
                    "pas s'y fier."
                ).format(sector=bad),
                written=policy.written,
            )
        position += count
        reporter.report(
            tr("Vérification : {done} sur {total}").format(
                done=format_size(position * SECTOR, 2), total=format_size(size, 2)
            ),
            base + (1.0 - base) * position / sectors,
            force=position == sectors,
        )


def _first_difference(left: bytes, right: bytes) -> int:
    """Offset of the first byte that differs."""
    for offset in range(0, min(len(left), len(right)), SECTOR):
        if left[offset : offset + SECTOR] != right[offset : offset + SECTOR]:
            return offset
    return min(len(left), len(right))


def lock_tray(mmc: Mmc, locked: bool) -> None:
    """Locks the eject button, or unlocks it; a drive that refuses is left as it is."""
    try:
        mmc.prevent_removal(locked)
    except (ScsiError, TransportError) as exc:
        _LOG.warning("%s", exc)


def eject_tray(mmc: Mmc) -> bool:
    """Opens the tray; ``False``: the drive did not."""
    try:
        mmc.eject()
    except (ScsiError, TransportError) as exc:
        _LOG.warning("%s", exc)
        return False
    return True


def unavailable(drive: Drive, error: TransportError) -> BurnError:
    """The system does not give the drive."""
    _LOG.info("%s", error)
    if error.in_use:
        return BurnError(
            tr(
                "Le graveur « {drive} » est utilisé par un autre programme, ou des fichiers de son "
                "disque sont ouverts : fermez-les, puis recommencez."
            ).format(drive=drive.label)
        )
    if error.denied:
        return BurnError(
            tr("Le système refuse l'accès au graveur « {drive} » : {detail}").format(
                drive=drive.label, detail=error
            )
        )
    return BurnError(
        tr("Le graveur « {drive} » ne répond pas : {detail}").format(
            drive=drive.label, detail=error
        )
    )


# --------------------------------------------------------------------------- #
# the check of a disc, without a burn
# --------------------------------------------------------------------------- #
def verify(
    transport: Transport,
    image: Path,
    drive: Drive,
    context: TaskContext | None = None,
    *,
    eject: bool = False,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> VerifyReport:
    """Reads the disc of the drive behind ``transport`` and compares it with ``image``.

    Nothing is written, and no remedy is tried (see the module). The transport is claimed for
    the time of the check and released at the end; it is not closed. ``eject``: the tray is
    opened once the check is done.

    Raises :class:`~.job.BurnError` — its ``written`` is always ``False`` — or
    :class:`~.job.VerifyCancelled` after a stop.
    """
    return _Verify(transport, image, drive, context, eject, sleep, clock).run()


class _Verify:
    """One check of a disc, step by step."""

    def __init__(
        self,
        transport: Transport,
        image: Path,
        drive: Drive,
        context: TaskContext | None,
        eject: bool,
        sleep: Callable[[float], None],
        clock: Callable[[], float],
    ) -> None:
        self.transport = transport
        self.image = image
        self.drive = drive
        self.eject = eject
        self.clock = clock
        self.mmc = Mmc(transport, sleep=sleep, clock=clock)
        self.reporter = Reporter(context, clock)
        self.size = 0
        self.sectors = 0
        #: Sectors that the drive says the disc holds; 0: it did not say.
        self.on_disc = 0

    def run(self) -> VerifyReport:
        started = self.clock()
        self.size = image_size(self.image)
        self.sectors = -(-self.size // SECTOR)
        with opened_image(self.image) as source:  # before the drive is asked anything
            self.reporter.report(tr("Préparation du graveur…"), 0.0)
            try:
                self.transport.claim()
            except TransportError as exc:
                raise unavailable(self.drive, exc) from exc
            try:
                return self._verify(started, source)
            except ScsiError as exc:
                raise BurnError(
                    tr("Le graveur a refusé une commande : {detail}.").format(detail=exc)
                ) from exc
            except TransportError as exc:
                raise BurnError(
                    tr("Le graveur ne répond plus : {detail}.").format(detail=exc)
                ) from exc
            finally:
                self.transport.release()

    def _verify(self, started: float, source: BinaryIO) -> VerifyReport:
        self._wait_for_the_disc()
        self._look_at_the_capacity()
        media_id = self.mmc.media_id()
        _LOG.info(
            "checking %s (%d sectors) on %s, disc %s",
            self.image.name,
            self.sectors,
            self.drive.name,
            media_id or "?",
        )
        lock_tray(self.mmc, True)
        try:
            compare_with_image(
                self.mmc,
                source,
                start=0,
                sectors=self.sectors,
                size=self.size,
                chunk=chunk_of(self.transport),
                base=0.0,
                reporter=self.reporter,
                policy=Policy(
                    written=False,
                    cancelled=VerifyCancelled,
                    uncompared=BurnError,  # a check never writes: the disc is as it was
                    unread=self._unread,
                ),
            )
        finally:
            lock_tray(self.mmc, False)
        ejected = eject_tray(self.mmc) if self.eject else False
        report = VerifyReport(
            drive=self.drive,
            size=self.size,
            seconds=self.clock() - started,
            media_id=media_id,
            ejected=ejected,
            disc_size=self._beyond_the_image(),
        )
        _LOG.info("checked in %.0f s", report.seconds)
        self.reporter.report(report.summary(), 1.0)
        return report

    def _wait_for_the_disc(self) -> None:
        """The drive has finished looking at its disc; an empty drive says so."""

        def waiting(progress: float | None) -> None:
            if self.reporter.stop_requested():
                raise VerifyCancelled

        try:
            self.mmc.wait_until_ready(LOAD_PATIENCE, progress=waiting)
        except ScsiError as exc:
            if exc.sense.no_medium:
                raise BurnError(Disc(DiscState.NO_DISC).describe()) from exc
            if exc.busy or exc.sense.not_ready_yet:
                raise BurnError(Disc(DiscState.NOT_READY).describe()) from exc
            _LOG.debug("%s", exc)  # the commands that follow say more

    def _look_at_the_capacity(self) -> None:
        """A blank disc holds nothing to check, and a disc smaller than the image is not the
        disc of this image; a drive that cannot say is believed to be able to read."""
        try:
            sectors, _size = self.mmc.read_capacity()
        except ScsiError as exc:
            if exc.sense.no_medium:
                raise BurnError(Disc(DiscState.NO_DISC).describe()) from exc
            if exc.sense.is_(ILLEGAL_REQUEST, 0x30, 0x10):  # a BD-RE that was never formatted
                raise self._blank() from exc
            _LOG.info("%s: the read decides", exc)
            return
        if sectors == 0:
            raise self._blank()
        self.on_disc = sectors
        if sectors < self.sectors:
            raise BurnError(
                tr(
                    "Le disque contient {disc}, moins que l'image ({image}) : ce n'est pas le "
                    "disque de cette image."
                ).format(disc=format_size(sectors * SECTOR, 2), image=format_size(self.size, 2))
            )

    def _beyond_the_image(self) -> int:
        """Bytes of the disc when it holds more than the image, the padding of the burn's last
        block aside; 0: it holds what the image has."""
        padded = -(-self.sectors // CLUSTER) * CLUSTER
        return self.on_disc * SECTOR if self.on_disc > padded else 0

    @staticmethod
    def _blank() -> BurnError:
        return BurnError(tr("Le disque du graveur est vierge : il n'y a rien à vérifier."))

    def _unread(self, error: ScsiError) -> BurnError:
        """The drive refuses to read, and no remedy is tried: the user is the remedy."""
        _LOG.error("the disc was not read: %s", error)
        return BurnError(
            tr(
                "Le graveur ne relit pas ce disque ({detail}). Sortez-le, remettez-le, puis "
                "recommencez la vérification."
            ).format(detail=error)
        )
