"""The burn of a BD-R or of a BD-RE, command by command.

A blank BD-R is written from its first sector to the last one of the image, in one go, then
closed for good: this is the "sequential recording" of the Blu-ray recordable discs, the only
one that every player reads. In the order of :func:`burn`:

1. the image is opened, and stays open until the end (:func:`_opened_image`): one that the
   system refuses to give costs nothing, the drive is not even asked; then the drive is taken
   away from the other programs (:meth:`~.scsi.Transport.claim`);
2. the disc is examined (:func:`examine`): a BD-R, blank, large enough;
3. the speed is asked (SET STREAMING) and the eject button is locked;
4. the image is written, 32 sectors per command — one error-correction block of a Blu-ray
   disc —, from the address that the drive gives (the *next writable address*). A drive whose
   buffer is full answers "long write in progress": the same sectors are sent again;
5. the buffer of the drive is flushed (SYNCHRONIZE CACHE), the track is closed, then the disc is
   finalized (CLOSE TRACK SESSION): nothing can be added, and any reader takes it. The drive
   is then asked whether the disc is closed indeed;
6. the whole disc is read again and compared with the image, byte by byte;
7. the button is unlocked, the tray opens, the drive goes back to the other programs.

No formatting, no spare area, no mode page: a BD-R needs none of them, and libburn and growisofs
do the same. There is no "simulated burn" either: a BD-R drive has no such mode.

A BD-RE is written over, as often as wanted, from its first sector:

* one that was never formatted is formatted first (FORMAT UNIT): with spare areas that take the
  place of defective blocks, of the size that the drive proposes, and a quick certification, what
  dvd+rw-format asks by default. A drive that offers a full certification only, as that of the
  trials does, is asked for none (a full one checks the whole disc for about an hour), then for
  the full one if it refuses. The drive's own full format comes last;
* one that holds something is burned only once the user agreed (:attr:`.BurnOptions.overwrite`);
  what it holds is named from its volume descriptors (:mod:`.volume`);
* the sectors are written in whole error-correction blocks, the last one completed with zeros,
  and the disc is not closed: the buffer of the drive is flushed, and the disc is read again.

A burn that fails or stops leaves a BD-RE that can be burned again.

What the trials on a real drive taught (an HL-DT-ST BU40N, BD-R of 25 GB, December 2026) is
kept here:

* before its first sector, a drive adjusts its laser on the disc: the first write takes half a
  minute, and nothing is wrong;
* at its top speed, that drive answered "done" to the closing of the session after two minutes
  and had recorded nothing, and it did not answer at all when asked to go on writing: hence the
  careful speed of :func:`~.job.automatic_speed`, the question after the closing, and the
  closing asked again at the slowest speed when the answer is no;
* asked for 4×, it refused the first sector of three BD-R ("write error") while saying them
  still blank. Written again at once at 2×, one of them took 40 minutes to close and differed
  from the image at sector 16, another did not read at sector 0, and the closing of the third
  was stopped after 23 minutes, the drive no longer answering. A BD-R whose first write fails is
  therefore not written again: the user is told to take a new one
  (:meth:`_Burn._refused_start`). A BD-RE, written over at will, is tried again at the slowest
  speed;
* at the careful speed, the discs burned with the finished engine (313 MB each) took less
  than two minutes: half a minute before the first sector, a quarter of a minute to finalize,
  and the drive read the closed disc at once, with no tray to open and close — a disc that it
  calls a BD-ROM from then on (:func:`examine`). The system mounted each of them as soon as
  the drive was released. Only the disc of the trials, closed after several sessions, had to
  be loaded again before the drive would read it: the verification still knows how to ask,
  but not for a sector that the drive reads and cannot correct (a medium error), which no
  loading mends.

A burn that is stopped while it writes leaves a disc that cannot be completed: the session is
closed properly, so that the drive does not find a half-open disc next time, and the disc is
lost. Stopped before the first sector, the disc is as it was.

An image that does not read any more (the disk or the share that holds it went away) fails the
burn as a drive does, and says what is true of the disc then: while it is written, the disc is
left as after a stop (:meth:`_Burn._image_lost`); once it is written and closed, it is burned,
and only its check is missing (:meth:`_Burn._uncompared`).

``finalize=False`` and ``appendable=True`` exist for trials on a disc that is given up: the
session is closed but not the disc, and the next burn goes after it. Such a disc holds several
images one after the other and is of no use to a player.

No Qt import, nothing of the operating system here: a :class:`~.scsi.Transport` carries the
commands.
"""

from __future__ import annotations

import contextlib
import logging
import math
import time
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import BinaryIO, NoReturn

from bdstyler.i18n import format_size, tr
from bdstyler.tasks import TaskContext

from .job import (
    BurnCancelled,
    BurnError,
    BurnOptions,
    BurnReport,
    Disc,
    DiscState,
    Drive,
    automatic_speed,
    format_speed,
)
from .mmc import (
    FORMAT_FULL,
    FORMAT_NO_SPARE_AREAS,
    FORMAT_SPARE_AREAS,
    FORMATTED,
    NO_MEDIUM,
    PROFILE_BD_R,
    PROFILE_BD_RE,
    PROFILE_BD_ROM,
    CloseFunction,
    Configuration,
    DiscStatus,
    FormatCapacity,
    Mmc,
    SessionState,
    WriteSpeed,
    profile_name,
)
from .scsi import (
    ILLEGAL_REQUEST,
    MEDIUM_ERROR,
    NOT_READY,
    SECTOR,
    UNIT_ATTENTION,
    ScsiError,
    Transport,
    TransportError,
)
from .volume import contents

__all__ = ["DiscFormat", "MmcBackend", "Target", "burn", "examine"]

_LOG = logging.getLogger(__name__)

#: Sectors of an error-correction block of a Blu-ray disc: what one command writes.
CLUSTER = 32
#: Seconds given to a drive that has just taken a disc to say what it holds.
_LOAD_PATIENCE = 40.0
#: Seconds between two reports of progress.
_REPORT_EVERY = 0.25
#: Share of the progress bar: the writing, then the closing; the check has the rest.
_WRITE_SHARE, _CLOSE_SHARE = 0.55, 0.05
_WRITE_SHARE_ALONE, _CLOSE_SHARE_ALONE = 0.93, 0.07
#: Seconds given to a drive to look again at the disc that it has just closed.
_SETTLE_PATIENCE = 120.0
#: Seconds given to the disc to come back when it is loaded again for its check.
_RELOAD_PATIENCE = 600.0
#: Seconds without a sector taken after which the drive is said to have paused.
_PAUSE = 2.0
#: Bytes per second below which a speed is not shown: the drive is starting, or adjusting.
_SLOWEST_SHOWN = 2_000_000
#: Share of the progress bar of the formatting of a BD-RE that never was.
_FORMAT_SHARE = 0.15
#: Seconds given to a drive to format a disc: a full certification of a large one is long.
_FORMAT_PATIENCE = 4 * 3600.0


@dataclass(frozen=True, slots=True)
class DiscFormat:
    """A format that FORMAT UNIT asks for: one of those that the drive offers for its disc."""

    kind: int
    #: Sectors of the disc once formatted so.
    blocks: int
    #: The certification of a format with spare areas.
    subtype: int = 0
    parameter: int = 0


@dataclass(frozen=True, slots=True)
class Target:
    """Where a burn writes: the open track of the disc and what the drive offers for it."""

    #: Number of the track, for its closing.
    track: int
    #: First sector to write.
    start: int
    #: Sectors that can be written from there.
    free: int
    #: Speeds of the drive for this disc, fastest first.
    speeds: tuple[WriteSpeed, ...] = ()
    #: A BD-RE: written over, never closed.
    rewritable: bool = False
    #: The formats to ask of a BD-RE that never was formatted, the best one first.
    formats: tuple[DiscFormat, ...] = ()


def examine(drive: Mmc, *, appendable: bool = False) -> tuple[Disc, Target | None]:
    """What the drive holds, and where a burn would write; the target is ``None`` unless the
    disc can be burned. A BD-RE that holds something has one too: the burn asks first.

    ``appendable``: a BD-R that already holds closed sessions is taken too (trials only).
    Raises :class:`~.scsi.ScsiError` or :class:`~.scsi.TransportError` when the drive answers
    nonsense or cannot be asked.
    """
    configuration = drive.configuration()
    kind = profile_name(configuration.current_profile)
    if not configuration.writes_bd:
        return Disc(DiscState.NOT_A_BURNER, kind=kind), None
    try:
        drive.test_unit_ready()
    except ScsiError as exc:
        if exc.sense.no_medium:
            return Disc(DiscState.NO_DISC), None
        if exc.busy or exc.sense.key == NOT_READY:
            return Disc(DiscState.NOT_READY, detail=str(exc)), None
        _LOG.debug("%s", exc)  # the commands that follow say more
    if configuration.current_profile == PROFILE_BD_ROM:
        # a pressed disc — or a BD-R once it is closed: the drive of the trials calls so the
        # disc that it has just burned
        return Disc(DiscState.NOT_BLANK), None
    if configuration.current_profile == PROFILE_BD_RE:
        return _examine_rewritable(drive, configuration)
    if configuration.current_profile != PROFILE_BD_R:
        state = DiscState.UNSUPPORTED if configuration.current_profile else DiscState.NO_DISC
        return Disc(state, kind=kind), None
    information = drive.disc_information()
    track = drive.track_information(information.last_track_in_last_session)
    untouched = information.status is DiscStatus.BLANK or (
        # a BD-R that was formatted and never written says "appendable", with one empty session
        information.status is DiscStatus.APPENDABLE
        and information.sessions <= 1
        and information.last_session is SessionState.EMPTY
        and track.number <= 1
    )
    writable = track.next_writable is not None and track.blank and track.free_blocks > 0
    if not writable or not (untouched or appendable):
        return Disc(DiscState.NOT_BLANK, kind=kind, media_id=drive.media_id()), None
    assert track.next_writable is not None
    # a few drives give an address before the track on a blank disc: the track starts the disc
    start = max(track.next_writable, track.start)
    speeds = tuple(drive.write_speeds())
    disc = Disc(
        DiscState.BLANK,
        kind=kind,
        capacity=track.free_blocks * SECTOR,
        media_id=drive.media_id(),
        speeds=tuple(speed.kbps for speed in speeds),
    )
    return disc, Target(track=track.number, start=start, free=track.free_blocks, speeds=speeds)


def _examine_rewritable(drive: Mmc, configuration: Configuration) -> tuple[Disc, Target | None]:
    """A BD-RE: written over as often as wanted, formatted first when it never was."""
    kind = profile_name(PROFILE_BD_RE)
    capacities = drive.format_capacities()
    if not capacities or capacities[0].kind == NO_MEDIUM:
        return Disc(DiscState.NOT_READY, detail="no format capacities"), None
    media_id = drive.media_id()
    state, label = DiscState.BLANK, ""
    formats: tuple[DiscFormat, ...] = ()
    if capacities[0].kind == FORMATTED:
        blocks = capacities[0].blocks
        held = contents(drive, blocks)
        if not held.empty:
            state, label = DiscState.OVERWRITABLE, held.name
    else:
        formats = _formats(capacities, configuration.certifications)
        if not formats:
            disc = Disc(DiscState.UNSUPPORTED, kind=kind, media_id=media_id, rewritable=True)
            return disc, None
        blocks = formats[0].blocks
    speeds = tuple(drive.write_speeds())
    disc = Disc(
        state,
        kind=kind,
        capacity=blocks * SECTOR,
        media_id=media_id,
        speeds=tuple(speed.kbps for speed in speeds),
        rewritable=True,
        unformatted=bool(formats),
        label=label,
    )
    target = Target(track=0, start=0, free=blocks, speeds=speeds, rewritable=True, formats=formats)
    return disc, target


def _formats(
    capacities: Sequence[FormatCapacity], certifications: Sequence[int]
) -> tuple[DiscFormat, ...]:
    """What to ask of a BD-RE that never was formatted, the best first: spare areas of the size
    that the drive proposes (its first line of that kind), with each of ``certifications`` in
    turn, then its own full format; no spare areas when it offers nothing else. The others take
    the size of a sector as parameter."""
    offered = {line.kind: line for line in reversed(capacities[1:])}  # the first of each kind
    found: list[DiscFormat] = []
    spare = offered.get(FORMAT_SPARE_AREAS)
    if spare is not None:
        found += [
            DiscFormat(spare.kind, spare.blocks, certification, spare.parameter)
            for certification in certifications
        ]
    full = offered.get(FORMAT_FULL)
    if full is not None:
        found.append(DiscFormat(full.kind, full.blocks, parameter=SECTOR))
    bare = offered.get(FORMAT_NO_SPARE_AREAS)
    if not found and bare is not None:
        found.append(DiscFormat(bare.kind, bare.blocks, parameter=SECTOR))
    return tuple(found)


def burn(
    transport: Transport,
    image: Path,
    drive: Drive,
    options: BurnOptions,
    context: TaskContext | None = None,
    *,
    finalize: bool = True,
    appendable: bool = False,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> BurnReport:
    """Burns ``image`` on the blank BD-R, or on the BD-RE, of the drive behind ``transport``.

    ``context`` receives the progress and says when the user wants to stop; ``finalize`` and
    ``appendable`` are for trials on a BD-R (see the module). The transport is claimed for the
    time of the burn and released at the end; it is not closed.

    Raises :class:`~.job.BurnError` (its ``written`` says whether the disc is lost), or
    :class:`~.job.BurnCancelled` after a stop.
    """
    job = _Burn(transport, image, drive, options, context, finalize, appendable, sleep, clock)
    return job.run()


class _Burn:
    """One burn, step by step."""

    def __init__(
        self,
        transport: Transport,
        image: Path,
        drive: Drive,
        options: BurnOptions,
        context: TaskContext | None,
        finalize: bool,
        appendable: bool,
        sleep: Callable[[float], None],
        clock: Callable[[], float],
    ) -> None:
        self.transport = transport
        self.image = image
        self.drive = drive
        self.options = options
        self.context = context
        self.finalize = finalize
        self.appendable = appendable
        self.sleep = sleep
        self.clock = clock
        self.mmc = Mmc(transport, sleep=sleep, clock=clock)
        self.size = 0
        self.sectors = 0
        self.written = False  # a sector was sent to the drive: the disc is not blank any more
        self.rewritable = False  # a BD-RE: what fails can be burned again
        self.formatted = False  # the drive was asked to format the disc
        self.closing = False  # the closing of the session was started
        self.closed = True  # the drive recorded the closing
        self.speed: WriteSpeed | None = None  # the speed asked last
        self._last_report = -math.inf
        self.fraction = 0.0  # the progress told last
        self._share_progress(formatting=False)

    # ------------------------------------------------------------------ progress, stop
    def _share_progress(self, *, formatting: bool) -> None:
        """Where each step lies on the progress bar: the formatting, the writing, the closing,
        and the check, which has the rest."""
        self.write_start = _FORMAT_SHARE if formatting else 0.0
        if self.options.verify:
            write, close = _WRITE_SHARE, _CLOSE_SHARE
        else:
            write, close = _WRITE_SHARE_ALONE, _CLOSE_SHARE_ALONE
        rest = 1.0 - self.write_start
        self.write_share, self.close_share = write * rest, close * rest

    @property
    def _written_at(self) -> float:
        """The place of the end of the writing on the progress bar."""
        return self.write_start + self.write_share

    def report(self, message: str, fraction: float, *, force: bool = True) -> None:
        """Tells the progress; a stop request is never raised from here."""
        now = self.clock()
        if not force and now - self._last_report < _REPORT_EVERY:
            return
        self._last_report = now
        self.fraction = min(1.0, max(0.0, fraction))
        if self.context is not None and self.context.progress is not None:
            self.context.progress(message, self.fraction)

    def stop_requested(self) -> bool:
        context = self.context
        return context is not None and context.cancel is not None and context.cancel()

    # ------------------------------------------------------------------ the burn
    def run(self) -> BurnReport:
        started = self.clock()
        try:
            self.size = self.image.stat().st_size
        except OSError as exc:
            raise _refused(self.image, exc) from exc
        if self.size <= 0:
            raise BurnError(tr("L'image « {path} » est vide.").format(path=self.image))
        self.sectors = -(-self.size // SECTOR)
        with _opened_image(self.image) as source:  # before the drive is asked anything
            self.report(tr("Préparation du graveur…"), 0.0)
            try:
                self.transport.claim()
            except TransportError as exc:
                raise _unavailable(self.drive, exc) from exc
            try:
                return self._burn(started, source)
            except ScsiError as exc:
                raise BurnError(
                    self._with_fate(
                        tr("Le graveur a refusé une commande : {detail}.").format(detail=exc)
                    ),
                    written=self.written,
                ) from exc
            except TransportError as exc:
                raise BurnError(
                    self._with_fate(tr("Le graveur ne répond plus : {detail}.").format(detail=exc)),
                    written=self.written,
                ) from exc
            finally:
                self.transport.release()

    def _with_fate(self, message: str) -> str:
        """The failure, and what it leaves of the disc."""
        if self.rewritable and (self.written or self.formatted):
            return tr("{message} Le disque peut être gravé à nouveau.").format(message=message)
        if self.written:
            return tr("{message} Le disque est inutilisable.").format(message=message)
        return tr("{message} Le disque n'a pas été touché.").format(message=message)

    def _burn(self, started: float, source: BinaryIO) -> BurnReport:
        disc, target = self._target()
        self.rewritable = target.rewritable
        self._share_progress(formatting=bool(target.formats))
        _LOG.info(
            "burning %s (%d sectors) on %s, %s %s, from sector %d",
            self.image.name,
            self.sectors,
            self.drive.name,
            disc.kind or "disc",
            disc.media_id or "?",
            target.start,
        )
        if not target.formats:  # a disc to format has its speeds once formatted
            self._set_speed(target)
        if self.stop_requested():
            raise BurnCancelled(written=False, rewritable=self.rewritable)
        self._lock_tray(True)
        try:
            if target.formats:
                target = self._format(target)
                self._set_speed(target)
            write_started = self.clock()
            self._write(target, source)
            write_seconds = self.clock() - write_started
            if target.rewritable:
                self._flush()
            else:
                self._close(target)
            verified: bool | None = None
            if self.options.verify:
                self._verify(target, source)
                verified = True
        except (BurnError, BurnCancelled, ScsiError, TransportError):
            raise
        except BaseException:
            # a fault of BDStyler itself, a Ctrl+C: the drive is well, and what was written goes
            # to the disc rather than staying half-done
            if self.written and not self.closing:
                _LOG.exception("burn interrupted: leaving the disc in order")
                with contextlib.suppress(ScsiError, TransportError):
                    self._leave(target)
            raise
        finally:
            self._lock_tray(False)
        ejected = self._eject() if self.options.eject else False
        report = BurnReport(
            drive=self.drive,
            size=self.size,
            write_seconds=write_seconds,
            total_seconds=self.clock() - started,
            verified=verified,
            media_id=disc.media_id,
            ejected=ejected,
            closed=self.closed,
        )
        _LOG.info(
            "burned in %.0f s (%.0f kB/s on average), verified: %s, closed: %s",
            report.total_seconds,
            report.average_kbps,
            verified,
            self.closed,
        )
        self.report(report.summary(), 1.0)
        return report

    def _target(self) -> tuple[Disc, Target]:
        """The disc to burn, once the drive has finished looking at it."""
        waited_since = self.clock()
        while True:
            disc, target = examine(self.mmc, appendable=self.appendable)
            if disc.state is not DiscState.NOT_READY:
                break
            if self.clock() - waited_since >= _LOAD_PATIENCE:
                break
            if self.stop_requested():
                raise BurnCancelled(written=False)
            self.sleep(0.5)
        obstacle = disc.obstacle(self.size)
        if obstacle is not None or target is None:
            if disc.detail:
                _LOG.info("%s", disc.detail)
            raise BurnError(obstacle or disc.describe())
        if disc.erases and not self.options.overwrite:
            raise BurnError(
                tr(
                    "Le {kind} du graveur contient des données : il faut confirmer qu'elles "
                    "peuvent être effacées."
                ).format(kind=disc.kind)
            )
        return disc, target

    # ------------------------------------------------------------------ formatting
    def _format(self, target: Target) -> Target:
        """Formats a BD-RE that never was; returns where the burn writes once it is."""
        message = tr("Formatage du disque vierge, une seule fois…")
        self.report(message, 0.0)
        for number, wanted in enumerate(target.formats, 1):
            asked = f"format {wanted.kind:02X}h, certification {wanted.subtype}"
            try:
                self.mmc.format_unit(
                    wanted.blocks, wanted.kind, subtype=wanted.subtype, parameter=wanted.parameter
                )
                _LOG.info("formatting: %s, %d sectors", asked, wanted.blocks)
                break
            except ScsiError as exc:
                if exc.sense.key != ILLEGAL_REQUEST or number == len(target.formats):
                    raise
                _LOG.warning("%s refused (%s): another one is tried", asked, exc)
        self.formatted = True
        # a drive takes a moment to start the format that it accepted: asked at once, it could
        # still say that it is ready
        self.sleep(1.0)

        def formatting(progress: float | None) -> None:
            fraction = self.fraction if progress is None else _FORMAT_SHARE * progress
            if self.stop_requested():  # a format cannot be left half-done
                said = tr("Arrêt demandé : le formatage doit d'abord se terminer…")
            else:
                said = message
            self.report(said, fraction, force=False)

        self.mmc.wait_until_ready(_FORMAT_PATIENCE, progress=formatting)
        if self.stop_requested():
            raise BurnCancelled(written=False, rewritable=True, formatted=True)
        capacities = self.mmc.format_capacities()
        if not capacities or capacities[0].kind != FORMATTED:
            raise BurnError(self._with_fate(tr("Le graveur n'a pas formaté le disque.")))
        blocks = capacities[0].blocks
        _LOG.info("the disc is formatted: %d sectors", blocks)
        if self.sectors > blocks:
            raise BurnError(
                self._with_fate(
                    tr("L'image ({size}) ne tient pas sur le disque ({capacity}).").format(
                        size=format_size(self.size, 2), capacity=format_size(blocks * SECTOR, 2)
                    )
                )
            )
        speeds = tuple(self.mmc.write_speeds()) or target.speeds
        return replace(target, free=blocks, speeds=speeds, formats=())

    def _set_speed(self, target: Target) -> None:
        """Asks the drive for the speed of the options, or for the careful one."""
        if not target.speeds:
            return
        wanted = self.options.speed
        if wanted is None:
            wanted = automatic_speed([speed.kbps for speed in target.speeds])
        assert wanted is not None
        # the speed asked, or the fastest one below it, or the slowest there is
        slower = [candidate for candidate in target.speeds if candidate.kbps <= wanted]
        self._ask_speed(slower[0] if slower else target.speeds[-1])

    def _ask_speed(self, speed: WriteSpeed) -> None:
        """SET STREAMING; a drive that refuses keeps its own speed."""
        try:
            self.mmc.set_write_speed(speed)
        except ScsiError as exc:
            _LOG.warning("the drive keeps its own speed: %s", exc)
        else:
            self.speed = speed
            _LOG.info("speed asked: %d kB/s (%.1fx)", speed.kbps, speed.factor)

    def _slow_down(self, target: Target) -> bool:
        """Asks for the slowest speed of the drive; ``False`` when it is the one in use."""
        if not target.speeds or self.speed == target.speeds[-1]:
            return False
        for _attempt in range(3):
            self._ask_speed(target.speeds[-1])
            if self.speed == target.speeds[-1]:
                return True
            # a drive that the system has just reset fails its next command: it is asked again
            self.sleep(1.0)
        return False

    def _lock_tray(self, locked: bool) -> None:
        try:
            self.mmc.prevent_removal(locked)
        except (ScsiError, TransportError) as exc:
            _LOG.warning("%s", exc)

    # ------------------------------------------------------------------ writing
    def _chunk(self) -> int:
        """Sectors per command: an error-correction block, less when the adapter carries less."""
        return max(1, min(CLUSTER, self.transport.max_transfer // SECTOR))

    def _write(self, target: Target, source: BinaryIO) -> None:
        chunk = self._chunk()
        position, end = 0, self.sectors
        rate = _Rate(self.clock)
        slowed = False
        lost = partial(self._image_lost, target)
        # the drive adjusts its laser before the first sector: half a minute without news
        self.report(tr("Le graveur se prépare à écrire…"), self.write_start)
        while position < end:
            if self.stop_requested():
                self._abandon(target)
            count = min(chunk, end - position)
            data = self._sectors(source, count, position, self._image_changed, lost)
            if target.rewritable and count < chunk:
                data += bytes((chunk - count) * SECTOR)  # a BD-RE takes whole blocks
            lba = target.start + position
            try:
                self._send(lba, data)
            except (ScsiError, TransportError) as exc:
                if position == 0 and target.rewritable:
                    # nothing is lost with a BD-RE, written over at will: once more, slower
                    if not slowed and self._slow_down(target):
                        slowed = True
                        _LOG.warning("first write refused (%s): tried again, slower", exc)
                        continue
                    raise self._write_failure(lba, exc) from exc
                if position == 0 and self._untouched(target):
                    raise self._refused_start(exc) from exc
                self.written = True
                raise self._write_failure(lba, exc) from exc
            self.written = True
            position += count
            self.report(
                self._writing_message(position, rate.after(position * SECTOR)),
                self.write_start + self.write_share * position / end,
                force=position == end,
            )

    def _writing_message(self, position: int, rate: float) -> str:
        done = tr("Gravure : {done} sur {total}").format(
            done=format_size(position * SECTOR, 2), total=format_size(self.size, 2)
        )
        if rate < _SLOWEST_SHOWN:
            return done
        text = tr("{progress} ({speed})").format(progress=done, speed=format_speed(rate / 1000))
        remaining = (self.sectors - position) * SECTOR / rate
        if remaining >= 90:
            text = tr("{progress} — reste environ {minutes} min").format(
                progress=text, minutes=round(remaining / 60)
            )
        return text

    def _send(self, lba: int, data: bytes) -> None:
        """One write; a drive that lost the thread of the commands is flushed and asked again."""
        retries = 0
        while True:
            started = self.clock()
            try:
                self.mmc.write(lba, data)
                taken = self.clock() - started
                if taken >= 5.0:  # the drive adjusts its laser: before the first sector, mostly
                    _LOG.info("sector %d: the drive took %.0f s", lba, taken)
                return
            except ScsiError as exc:
                if exc.sense.is_(ILLEGAL_REQUEST, 0x2C, 0x00) and retries < 3:
                    retries += 1
                    _LOG.info("sector %d: %s; flushed and sent again", lba, exc)
                    with contextlib.suppress(ScsiError):
                        self.mmc.synchronize_cache()
                        self.mmc.wait_until_ready()
                    continue
                raise

    def _untouched(self, target: Target) -> bool:
        """The drive still answers, and says that nothing was written yet."""
        try:
            track = self.mmc.track_information(target.track)
        except (ScsiError, TransportError):
            return False
        return track.blank and track.next_writable == target.start

    def _refused_start(self, error: ScsiError | TransportError) -> BurnError:
        """The first write of a BD-R failed, and the drive says the disc still blank. It is not
        written again: each BD-R that the drive of the trials wrote again at once at a slower
        speed after such a refusal did not read back from its first sectors (see the module).
        """
        _LOG.error("first write refused: %s", error)
        if isinstance(error, ScsiError):
            failure = tr("Le graveur a refusé d'écrire le premier secteur : {detail}.").format(
                detail=error
            )
        else:
            failure = tr("Le graveur ne répond plus : {detail}.").format(detail=error)
        return BurnError(
            tr(
                "{failure} Rien d'autre n'a été écrit, et le graveur dit le disque encore vierge, "
                "mais un BD-R gravé à nouveau après un tel échec ne s'est pas relu lors des "
                "essais : prenez plutôt un disque neuf."
            ).format(failure=failure),
            written=False,
        )

    def _write_failure(self, lba: int, error: ScsiError | TransportError) -> BurnError:
        """A write that failed, for the user; :attr:`written` says what is left of the disc."""
        _LOG.error("sector %d: %s", lba, error)
        if isinstance(error, ScsiError):
            message = tr("La gravure a échoué au secteur {sector} : {detail}.").format(
                sector=lba, detail=error
            )
        else:
            message = tr("Le graveur ne répond plus : {detail}.").format(detail=error)
        return BurnError(self._with_fate(message), written=self.written)

    def _abandon(self, target: Target) -> NoReturn:
        """Stops a burn at the user's request: what was written is never completed."""
        if self.written:
            if target.rewritable:
                message = tr("Arrêt de la gravure…")
            else:
                message = tr("Arrêt de la gravure : fermeture du disque…")
            self.report(message, self.fraction)
            _LOG.info("burn stopped by the user")
            with contextlib.suppress(ScsiError, TransportError):
                self._leave(target)
        raise BurnCancelled(
            written=self.written, rewritable=target.rewritable, formatted=self.formatted
        )

    def _leave(self, target: Target) -> None:
        """What was written goes to the disc as it can: a BD-R is closed, never completed; a
        BD-RE is only flushed."""
        if not target.rewritable:
            self._end_session(target, CloseFunction.SESSION, told=False)
            return
        self.closing = True
        self.mmc.synchronize_cache()
        self.mmc.wait_until_ready()

    # ------------------------------------------------------------------ closing
    def _flush(self) -> None:
        """A BD-RE is not closed: what the drive still holds goes to the disc."""
        message = tr("Fin de l'écriture…")
        self.report(message, self._written_at)
        self.closing = True

        def flushing(progress: float | None) -> None:
            if progress is not None:
                self.report(message, self._written_at + self.close_share * progress)

        self.mmc.synchronize_cache()
        self.mmc.wait_until_ready(progress=flushing)

    def _close(self, target: Target) -> None:
        self.report(tr("Fermeture du disque…"), self._written_at)
        function = CloseFunction.FINALIZE if self.finalize else CloseFunction.SESSION
        try:
            self.closed = self._end_session(target, function)
        except ScsiError as exc:
            _LOG.error("closing: %s", exc)
            raise BurnError(
                tr(
                    "Le disque n'a pas pu être fermé : {detail}. Il est sans doute inutilisable."
                ).format(detail=exc),
                written=True,
            ) from exc

    def _end_session(self, target: Target, function: CloseFunction, *, told: bool = True) -> bool:
        """Flushes the drive, closes the track, then the session or the disc.

        ``told``: the progress of the closing is reported. ``False`` is returned when the drive
        took the commands and did not record the closing.
        """
        share = self._written_at
        self.closing = True

        def flushing(progress: float | None) -> None:
            if told and progress is not None:
                self.report(tr("Fermeture du disque…"), share + self.close_share * progress / 3)

        self.mmc.synchronize_cache()
        self.mmc.wait_until_ready(progress=flushing)
        self._careful_speed(target)
        for attempt in (1, 2):
            try:
                self.mmc.close(CloseFunction.TRACK, target.track)
                self.mmc.wait_until_ready()
            except ScsiError as exc:
                # closed already, or closed by the drive with its session: the next command tells
                _LOG.info("closing the track: %s", exc)
            if told:
                self.report(tr("Fermeture du disque…"), share + self.close_share / 2)
            try:
                self.mmc.close(function)
                self.mmc.wait_until_ready()
            except ScsiError as exc:
                if attempt == 1:
                    raise
                _LOG.info("closing again: %s", exc)
            if self._recorded(function):
                return True
            if attempt == 1:
                # a drive that says "done" and did nothing: seen at a top speed; slower, it does
                _LOG.warning("the drive did not record the closing: asked again, slower")
                self._slow_down(target)
        _LOG.error("the drive did not record the closing of the disc")
        return False

    def _careful_speed(self, target: Target) -> None:
        """Before the closing, a drive that wrote fast is brought back to the careful speed:
        what closes a disc is a few blocks, and they must not be missed."""
        if not target.speeds:
            return
        careful = automatic_speed([speed.kbps for speed in target.speeds])
        if careful is None or (self.speed is not None and self.speed.kbps <= careful):
            return
        self._ask_speed(next(speed for speed in target.speeds if speed.kbps == careful))

    def _recorded(self, function: CloseFunction) -> bool:
        """The drive says that the disc is closed as asked.

        A drive looks at its disc again once it is closed, and says "becoming ready" meanwhile:
        it is given the time. One that cannot tell at all is believed.
        """
        waited_since = self.clock()
        while True:
            try:
                information = self.mmc.disc_information()
                break
            except ScsiError as exc:
                settling = exc.busy or exc.sense.key in (NOT_READY, UNIT_ATTENTION)
                if settling and self.clock() - waited_since < _SETTLE_PATIENCE:
                    self.sleep(1.0)
                    continue
                _LOG.info("%s", exc)
                # a closed BD-R that the drive now shows as a pressed disc is closed indeed
                with contextlib.suppress(ScsiError):
                    profile = self.mmc.configuration().current_profile
                    _LOG.info("the drive now shows a %s", profile_name(profile) or hex(profile))
                return True
        if function is CloseFunction.FINALIZE:
            return information.status is DiscStatus.COMPLETE
        return information.last_session is SessionState.EMPTY

    # ------------------------------------------------------------------ checking
    def _verify(self, target: Target, source: BinaryIO) -> None:
        def changed(sector: int) -> BurnError:
            """The image is shorter than it was when the burn began."""
            return self._uncompared(_stops_short(sector))

        def lost(sector: int, error: OSError) -> BurnError:
            """The disk or the share that holds the image went away."""
            _LOG.error("reading the image at sector %d: %s", sector, error)
            return self._uncompared(_no_longer_read(sector, error))

        chunk = self._chunk()
        base = self._written_at + self.close_share
        position, end = 0, self.sectors
        remedies = [self._respin, self._reload]
        unreadable: ScsiError | None = None  # a medium error: the disc does not read there
        self.report(tr("Vérification du disque…"), base)
        while position < end:
            if self.stop_requested():
                raise BurnCancelled(written=True, complete=True, rewritable=self.rewritable)
            count = min(chunk, end - position)
            expected = self._sectors(source, count, position, changed, lost)
            lba = target.start + position
            try:
                read = self.mmc.read(lba, count)
            except ScsiError as exc:
                if exc.sense.key == MEDIUM_ERROR and unreadable is None:
                    # the drive reads the disc and cannot correct it: loading it again
                    # mends nothing (a respin may still help a drive not yet settled)
                    unreadable = exc
                    with contextlib.suppress(ValueError):
                        remedies.remove(self._reload)
                if position == 0 and remedies:
                    # a drive that does not see yet the disc that it has just closed
                    _LOG.info("first read refused: %s", exc)
                    remedy = remedies.pop(0)
                    if not remedy():
                        raise self._unread(exc) from exc
                    continue
                failure = unreadable if position == 0 and unreadable is not None else exc
                _LOG.error("reading sector %d: %s", lba, exc)
                raise BurnError(
                    tr(
                        "Le disque gravé ne se relit pas au secteur {sector} : {detail}. "
                        "Il ne faut pas s'y fier."
                    ).format(sector=lba, detail=failure),
                    written=True,
                ) from exc
            if read != expected:
                bad = lba + _first_difference(read, expected) // SECTOR
                _LOG.error("sector %d differs from the image", bad)
                raise BurnError(
                    tr(
                        "Le disque gravé diffère de l'image au secteur {sector} : il ne faut "
                        "pas s'y fier."
                    ).format(sector=bad),
                    written=True,
                )
            position += count
            self.report(
                tr("Vérification : {done} sur {total}").format(
                    done=format_size(position * SECTOR, 2), total=format_size(self.size, 2)
                ),
                base + (1.0 - base) * position / end,
                force=position == end,
            )

    def _unread(self, error: ScsiError) -> BurnError:
        """The disc is written and closed, and the drive does not read it: it was not checked."""
        _LOG.error("the burned disc was not read again: %s", error)
        return BurnError(
            tr(
                "Le disque est gravé, mais le graveur ne le relit pas tant qu'il n'a pas été "
                "rechargé ({detail}) : il n'a pas été vérifié. Sortez-le, remettez-le, et "
                "contrôlez-le avant de vous y fier."
            ).format(detail=error),
            written=True,
        )

    def _respin(self) -> bool:
        """Stops and starts the disc: the drive reads its structure again."""
        _LOG.info("the drive starts the disc again")
        with contextlib.suppress(ScsiError):
            self.mmc.run(bytes([0x1B, 0, 0, 0, 0x00, 0]), timeout=60.0, patience=10.0)
            self.mmc.run(bytes([0x1B, 0, 0, 0, 0x01, 0]), timeout=60.0, patience=10.0)
            self.mmc.wait_until_ready(_LOAD_PATIENCE)
        return True

    def _reload(self) -> bool:
        """Opens the tray and waits for the disc to come back.

        Some drives read a disc that they have just closed only once it is loaded again. A tray
        with a motor closes by itself; the tray of a slim drive is pushed back by the user, who
        is asked to. ``False``: the disc did not come back in time.
        """
        _LOG.info("the disc is loaded again for its check")
        base = self._written_at + self.close_share
        self._lock_tray(False)
        try:
            self.mmc.eject()
        except ScsiError as exc:
            _LOG.info("%s", exc)
            return False
        with contextlib.suppress(ScsiError):  # a slim drive cannot: its tray waits for a hand
            self.mmc.run(bytes([0x1B, 0, 0, 0, 0x03, 0]), timeout=60.0)
        waited_since = self.clock()
        while self.clock() - waited_since < _RELOAD_PATIENCE:
            if self.stop_requested():
                raise BurnCancelled(written=True, complete=True, rewritable=self.rewritable)
            self.report(tr("Refermez le tiroir du graveur : le disque va être vérifié."), base)
            try:
                self.mmc.test_unit_ready()
            except ScsiError:
                self.sleep(1.0)
                continue
            _LOG.info("the disc is back after %.0f s", self.clock() - waited_since)
            return True
        return False

    def _eject(self) -> bool:
        try:
            self.mmc.eject()
        except (ScsiError, TransportError) as exc:
            _LOG.warning("%s", exc)
            return False
        return True

    # ------------------------------------------------------------------ the image
    @staticmethod
    def _sectors(
        source: BinaryIO,
        count: int,
        position: int,
        changed: Callable[[int], BurnError],
        lost: Callable[[int, OSError], BurnError],
    ) -> bytes:
        """``count`` whole sectors of the image open as ``source``, from its sector
        ``position``: the last one is completed with zeros.

        The sector is looked for each time: the same image is read for the writing, then for
        the check, and again from its start when a drive is asked twice for its first sectors.
        ``changed`` makes the error of an image that stops short, from the sector where it
        does, ``lost`` that of an image that the system does not read any more.
        """
        size = count * SECTOR
        try:
            source.seek(position * SECTOR)
            data = source.read(size)
        except OSError as exc:
            raise lost(position, exc) from exc
        if len(data) == size:
            return data
        if len(data) <= size - SECTOR:  # more than the end of a sector is missing
            raise changed(position + len(data) // SECTOR)
        return data + bytes(size - len(data))

    def _image_changed(self, sector: int) -> BurnError:
        """The image is shorter than it was when the burn began, while the disc is written."""
        return BurnError(self._with_fate(_stops_short(sector)), written=self.written)

    def _image_lost(self, target: Target, sector: int, error: OSError) -> BurnError:
        """The image does not read any more while the disc is written: the disk or the share
        that holds it went away. The drive is well: what was written goes to the disc as after a
        stop, so that the drive does not find a half-open disc next time."""
        _LOG.error("reading the image at sector %d: %s", sector, error)
        if self.written:
            if target.rewritable:
                message = tr("Arrêt de la gravure…")
            else:
                message = tr("Arrêt de la gravure : fermeture du disque…")
            self.report(message, self.fraction)
            with contextlib.suppress(ScsiError, TransportError):
                self._leave(target)
        return BurnError(self._with_fate(_no_longer_read(sector, error)), written=self.written)

    def _uncompared(self, failure: str) -> BurnError:
        """The disc is written and closed, and its image fails during the check (``failure``: it
        is shorter than it was, or does not read any more): the disc is burned, and was not
        compared. Nothing says that it is lost."""
        _LOG.error("the burned disc was not compared with its image: %s", failure)
        return BurnError(
            tr(
                "{failure} Le disque est gravé, mais il n'a pas pu être comparé à l'image : il "
                "n'a pas été vérifié."
            ).format(failure=failure),
            written=True,
        )


class _Rate:
    """Bytes per second over the last seconds; a drive that paused starts the measure anew."""

    def __init__(self, clock: Callable[[], float], span: float = 4.0) -> None:
        self._clock = clock
        self._span = span
        self._samples: deque[tuple[float, int]] = deque([(clock(), 0)])

    def after(self, done: int) -> float:
        """The rate now that ``done`` bytes are written; 0 while it cannot be told."""
        now = self._clock()
        samples = self._samples
        if now - samples[-1][0] >= _PAUSE:
            samples.clear()
        samples.append((now, done))
        while len(samples) > 2 and now - samples[1][0] >= self._span:
            samples.popleft()
        elapsed = now - samples[0][0]
        return (done - samples[0][1]) / elapsed if elapsed >= 1.0 else 0.0


def _first_difference(left: bytes, right: bytes) -> int:
    """Offset of the first byte that differs."""
    for offset in range(0, min(len(left), len(right)), SECTOR):
        if left[offset : offset + SECTOR] != right[offset : offset + SECTOR]:
            return offset
    return min(len(left), len(right))


def _refused(image: Path, error: OSError) -> BurnError:
    """The system does not give the image, or its size."""
    return BurnError(
        tr("L'image « {path} » est illisible : {error}").format(
            path=image, error=error.strerror or error
        )
    )


@contextlib.contextmanager
def _opened_image(image: Path) -> Iterator[BinaryIO]:
    """``image``, open to be read, for the time of a burn; :class:`~.job.BurnError` when the
    system refuses to open it.

    An image has a size and may still not open: another program holds it without sharing it,
    its owner denies the reading. It is therefore opened before the drive is asked anything —
    one that is refused must not cost a drive taken from the other programs, a tray locked or
    a disc formatted —, and kept open: a file that is erased or renamed between the writing and
    the check does not take away an image that is open.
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


def _stops_short(sector: int) -> str:
    """What is said of an image that is shorter than it was when the burn began: where it
    stops."""
    return tr("L'image a changé pendant la gravure : elle s'arrête au secteur {sector}.").format(
        sector=sector
    )


def _no_longer_read(sector: int, error: OSError) -> str:
    """What is said of an image that the system does not read any more, once it was opened:
    where, and what the system answered."""
    return tr("L'image ne se lit plus au secteur {sector} : {detail}.").format(
        sector=sector, detail=error.strerror or error
    )


def _unavailable(drive: Drive, error: TransportError) -> BurnError:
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


class MmcBackend:
    """The burning engine of BDStyler, on the drives that a system lets it command.

    ``list_drives`` gives the optical drives of the machine and ``open_drive`` what carries
    commands to one of them: those of Windows, of Linux, or of the tests.
    """

    def __init__(
        self,
        list_drives: Callable[[], list[Drive]],
        open_drive: Callable[[Drive], Transport],
    ) -> None:
        self._list = list_drives
        self._open = open_drive

    def drives(self) -> list[Drive]:
        try:
            return self._list()
        except (OSError, TransportError) as exc:
            _LOG.warning("optical drives: %s", exc)
            return []

    def _opened(self, drive: Drive) -> Transport:
        try:
            return self._open(drive)
        except TransportError as exc:
            raise _unavailable(drive, exc) from exc
        except OSError as exc:
            raise BurnError(
                tr("Le graveur « {drive} » ne répond pas : {detail}").format(
                    drive=drive.label, detail=exc.strerror or exc
                )
            ) from exc

    def disc(self, drive: Drive) -> Disc:
        transport = self._opened(drive)
        try:
            return examine(Mmc(transport))[0]
        except TransportError as exc:
            raise _unavailable(drive, exc) from exc
        except ScsiError as exc:
            raise BurnError(
                tr("Le graveur « {drive} » ne répond pas : {detail}").format(
                    drive=drive.label, detail=exc
                )
            ) from exc
        finally:
            transport.close()

    def burn(
        self,
        image: Path,
        drive: Drive,
        options: BurnOptions,
        context: TaskContext | None = None,
    ) -> BurnReport:
        transport = self._opened(drive)
        try:
            return burn(transport, image, drive, options, context)
        finally:
            transport.close()
