"""The burn of a disc, command by command: a BD-R, a BD-RE or a recordable DVD.

A blank BD-R is written from its first sector to the last one of the image, in one go, then
closed for good: this is the "sequential recording" of the Blu-ray recordable discs, the only
one that every player reads. In the order of :func:`burn`:

1. the image is opened, and stays open until the end (:func:`~.readback.opened_image`): one
   that the system refuses to give costs nothing, the drive is not even asked; then the drive is
   taken away from the other programs (:meth:`~.scsi.Transport.claim`);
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

A DVD is written the same way, in blocks of 16 sectors, the image padded to one; what differs from
one kind of DVD to another, before the first sector and to close it, is told in :mod:`.dvd`. In
short: a DVD+R is closed with its track and the disc; a DVD+RW is formatted in the background
while it is written when it is new; a DVD-R and a DVD-RW (blanked first when it holds something)
are written in one go, and the drive closes them. No DVD burn was tried on a real drive.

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
import time
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import BinaryIO, NoReturn

from bdstyler.i18n import format_size, tr
from bdstyler.tasks import TaskContext

from . import dvd, readback
from .job import (
    BurnCancelled,
    BurnError,
    BurnOptions,
    BurnReport,
    Disc,
    DiscState,
    Drive,
    VerifyReport,
    automatic_speed,
    format_speed,
    speed_of,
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
    PROFILE_DVD_ROM,
    CloseFunction,
    Configuration,
    DiscStatus,
    FormatCapacity,
    Mmc,
    SessionState,
    WriteSpeed,
    profile_name,
)
from .readback import (
    LOAD_PATIENCE,
    Policy,
    Remedy,
    Reporter,
    chunk_of,
    compare_with_image,
    eject_tray,
    image_sectors,
    image_size,
    lock_tray,
    no_longer_read,
    opened_image,
    unavailable,
)
from .scsi import (
    ILLEGAL_REQUEST,
    NOT_READY,
    RECOVERED_ERROR,
    SECTOR,
    UNIT_ATTENTION,
    ScsiError,
    Transport,
    TransportError,
)
from .volume import contents

__all__ = ["DiscFormat", "MmcBackend", "Target", "burn", "examine"]

_LOG = logging.getLogger(__name__)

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
    #: A BD-RE, a DVD+RW or a DVD-RW: it can be burned again.
    rewritable: bool = False
    #: The formats to ask of a BD-RE that never was formatted, the best one first.
    formats: tuple[DiscFormat, ...] = ()
    #: A DVD: what it asks before it is written and to close it (:mod:`.dvd`).
    steps: dvd.Steps | None = None


def examine(drive: Mmc, *, appendable: bool = False) -> tuple[Disc, Target | None]:
    """What the drive holds, and where a burn would write; the target is ``None`` unless the
    disc can be burned. A rewritable disc that holds something has one too: the burn asks first.

    ``appendable``: a BD-R that already holds closed sessions is taken too (trials only).
    Raises :class:`~.scsi.ScsiError` or :class:`~.scsi.TransportError` when the drive answers
    nonsense or cannot be asked.
    """
    configuration = drive.configuration()
    profile = configuration.current_profile
    kind = profile_name(profile)
    if not (configuration.writes_bd or configuration.writes_dvd):
        return Disc(DiscState.NOT_A_BURNER, kind=kind), None
    try:
        drive.test_unit_ready()
    except ScsiError as exc:
        if exc.sense.no_medium:
            return Disc(DiscState.NO_DISC), None
        if exc.busy or exc.sense.key == NOT_READY:
            return Disc(DiscState.NOT_READY, detail=str(exc)), None
        _LOG.debug("%s", exc)  # the commands that follow say more
    if profile in (PROFILE_BD_ROM, PROFILE_DVD_ROM):
        # a pressed disc — or a BD-R once it is closed: the drive of the trials calls so the
        # disc that it has just burned. Its kind tells the family all the same
        return Disc(DiscState.NOT_BLANK, kind=kind, pressed=profile == PROFILE_DVD_ROM), None
    if profile in (PROFILE_BD_R, PROFILE_BD_RE) and not configuration.writes_bd:
        return Disc(DiscState.NOT_A_BURNER, kind=kind, dvd_only=True), None
    if profile == PROFILE_BD_RE:
        return _examine_rewritable(drive, configuration)
    if profile in dvd.PROFILES:
        return _examine_dvd(drive, profile)
    if profile != PROFILE_BD_R:
        state = DiscState.UNSUPPORTED if profile else DiscState.NO_DISC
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


def _examine_dvd(drive: Mmc, profile: int) -> tuple[Disc, Target | None]:
    """A recordable DVD (:mod:`.dvd`)."""
    disc, place = dvd.examine(drive, profile)
    if place is None:
        return disc, None
    target = Target(
        track=place.track,
        start=place.start,
        free=place.free,
        speeds=place.speeds,
        rewritable=place.rewritable,
        steps=place.steps,
    )
    return disc, target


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
    """Burns ``image`` on the disc of the drive behind ``transport``: a blank BD-R or DVD±R, a
    BD-RE, a DVD+RW or a DVD-RW.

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
        self.erased = False  # the drive was asked to blank the disc (a DVD-RW)
        self.reserved = False  # the track of a DVD written in one go is reserved
        self.closing = False  # the closing of the session was started
        self.closed = True  # the drive recorded the closing
        self.speed: WriteSpeed | None = None  # the speed asked last
        self.kind = ""  # the kind of disc ("BD-R", "DVD+R"), once looked at
        self.reporter = Reporter(context, clock)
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
        self.reporter.report(message, fraction, force=force)

    @property
    def fraction(self) -> float:
        """The progress told last."""
        return self.reporter.fraction

    def stop_requested(self) -> bool:
        return self.reporter.stop_requested()

    # ------------------------------------------------------------------ the burn
    def run(self) -> BurnReport:
        started = self.clock()
        self.size = image_size(self.image)
        self.sectors = -(-self.size // SECTOR)
        with opened_image(self.image) as source:  # before the drive is asked anything
            self.report(tr("Préparation du graveur…"), 0.0)
            try:
                self.transport.claim()
            except TransportError as exc:
                raise unavailable(self.drive, exc) from exc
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
        if self.rewritable and (self.written or self.formatted or self.erased):
            return tr("{message} Le disque peut être gravé à nouveau.").format(message=message)
        if self.written:
            return tr("{message} Le disque est inutilisable.").format(message=message)
        if self.reserved and not self.rewritable:
            return tr(
                "{message} La piste était réservée : le disque est peut-être inutilisable."
            ).format(message=message)
        return tr("{message} Le disque n'a pas été touché.").format(message=message)

    def _burn(self, started: float, source: BinaryIO) -> BurnReport:
        disc, target = self._target()
        self.kind = disc.kind
        self.rewritable = target.rewritable
        steps = target.steps
        prepared = steps is not None and (steps.blank or bool(steps.format))
        self._share_progress(formatting=bool(target.formats) or prepared)
        _LOG.info(
            "burning %s (%d sectors) on %s, %s %s, from sector %d",
            self.image.name,
            self.sectors,
            self.drive.name,
            disc.kind or "disc",
            disc.media_id or "?",
            target.start,
        )
        if not target.formats and steps is None:  # the others once they are prepared
            self._set_speed(target)
        if self.stop_requested():
            raise BurnCancelled(written=False, rewritable=self.rewritable)
        self._lock_tray(True)
        try:
            if target.formats:
                target = self._format(target)
                self._set_speed(target)
            elif target.steps is not None:
                target = self._prepare_dvd(target, target.steps)
            write_started = self.clock()
            self._write(target, source)
            write_seconds = self.clock() - write_started
            if target.steps is not None:
                self._finish_dvd(target, target.steps)
            elif target.rewritable:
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
            if self.clock() - waited_since >= LOAD_PATIENCE:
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
        self._follow(message, tr("Arrêt demandé : le formatage doit d'abord se terminer…"))
        if self.stop_requested():
            raise BurnCancelled(written=False, rewritable=True, formatted=True)
        capacities = self.mmc.format_capacities()
        if not capacities or capacities[0].kind != FORMATTED:
            raise BurnError(self._with_fate(tr("Le graveur n'a pas formaté le disque.")))
        blocks = capacities[0].blocks
        _LOG.info("the disc is formatted: %d sectors", blocks)
        self._check_room(blocks, self.sectors)
        speeds = tuple(self.mmc.write_speeds()) or target.speeds
        return replace(target, free=blocks, speeds=speeds, formats=())

    def _follow(self, message: str, stopping: str) -> None:
        """Waits for a format or a blanking, which cannot be left half-done: a stop waits for
        its end, and ``stopping`` says so."""
        # a drive takes a moment to start what it accepted: asked at once, it could still say
        # that it is ready
        self.sleep(1.0)

        def following(progress: float | None) -> None:
            fraction = self.fraction if progress is None else _FORMAT_SHARE * progress
            self.report(stopping if self.stop_requested() else message, fraction, force=False)

        self.mmc.wait_until_ready(_FORMAT_PATIENCE, progress=following)

    def _check_room(self, blocks: int, sectors: int) -> None:
        """``sectors`` fit in ``blocks``: the disc was looked at again once prepared."""
        if sectors > blocks:
            raise BurnError(
                self._with_fate(
                    tr("L'image ({size}) ne tient pas sur le disque ({capacity}).").format(
                        size=format_size(self.size, 2), capacity=format_size(blocks * SECTOR, 2)
                    )
                )
            )

    # ------------------------------------------------------------------ preparing a DVD
    def _prepare_dvd(self, target: Target, steps: dvd.Steps) -> Target:
        """What a DVD asks before its first sector: a DVD-RW blanked, a new DVD+RW formatted,
        the write parameters and the track of a disc written in one go."""
        if steps.blank:
            target = self._blank(target)
        if steps.format:
            self._format_background(target, steps)
        if steps.blank or steps.format:
            target = replace(target, speeds=tuple(self.mmc.write_speeds()) or target.speeds)
        if steps.at_once:
            underrun = self.mmc.configuration().dvd_underrun_protection
            page = self.mmc.mode_page(0x05)
            self.mmc.select_mode_page(dvd.write_parameters(page, underrun_protection=underrun))
        self._set_speed(target)
        if steps.at_once:
            self._reserve(target)
        return target

    def _blank(self, target: Target) -> Target:
        """Blanks a DVD-RW, quickly; returns where the burn writes once it is empty."""
        message = tr("Effacement rapide du DVD-RW…")
        self.report(message, 0.0)
        self.mmc.blank()
        self.erased = True
        self._follow(message, tr("Arrêt demandé : l'effacement doit d'abord se terminer…"))
        if self.stop_requested():
            raise BurnCancelled(written=False, rewritable=True, erased=True)
        information = self.mmc.disc_information()
        track = self.mmc.track_information(information.last_track_in_last_session)
        if information.status is not DiscStatus.BLANK or track.next_writable is None:
            raise BurnError(self._with_fate(tr("Le graveur n'a pas effacé le disque.")))
        self._check_room(track.free_blocks, self._padded(target))
        return replace(
            target, track=track.number, start=track.next_writable, free=track.free_blocks
        )

    def _format_background(self, target: Target, steps: dvd.Steps) -> None:
        """Formats a new DVD+RW, or resumes a format that was stopped: it runs on while the
        disc is written, and the closing stops it."""
        message = tr("Formatage du DVD+RW…")
        self.report(message, 0.0)
        self.mmc.format_background(steps.format, restart=steps.restart)
        self.formatted = True
        self._follow(message, tr("Arrêt demandé : le formatage doit d'abord se terminer…"))
        if self.stop_requested():
            with contextlib.suppress(ScsiError, TransportError):
                self._leave(target)
            raise BurnCancelled(written=False, rewritable=True, formatted=True)

    def _reserve(self, target: Target) -> None:
        """A DVD written in one go: the drive calibrates its laser when the disc holds no
        calibration yet, then reserves the track of the whole image."""
        if not self.mmc.disc_information().calibrated:
            try:
                self.mmc.send_opc()
            except ScsiError as exc:
                # a power calibration area in trouble stops the burn; anything else is left to
                # the drive, which calibrates at the first write
                if exc.sense.asc == 0x73 and exc.sense.key != RECOVERED_ERROR:
                    raise
                _LOG.warning("laser calibration: %s", exc)
        sectors = self._padded(target)
        self._check_room(self.mmc.track_information(target.track).free_blocks, sectors)
        if self.stop_requested():
            raise BurnCancelled(written=False, rewritable=self.rewritable, erased=self.erased)
        self.mmc.reserve_track(sectors)
        self.reserved = True

    def _set_speed(self, target: Target) -> None:
        """Asks the drive for the speed of the options, or for the careful one."""
        if not target.speeds:
            return
        wanted = self.options.speed
        if wanted is None and self.options.factor is not None:
            wanted = speed_of(self.options.factor, self.kind)
        if wanted is None:
            wanted = automatic_speed([speed.kbps for speed in target.speeds], self.kind)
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
            _LOG.info("speed asked: %d kB/s (%s)", speed.kbps, format_speed(speed.kbps, self.kind))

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
        lock_tray(self.mmc, locked)

    # ------------------------------------------------------------------ writing
    def _chunk(self, target: Target | None = None) -> int:
        """Sectors per command: an error-correction block, less when the adapter carries less."""
        chunk = chunk_of(self.transport)
        if target is not None and target.steps is not None:
            return min(chunk, dvd.BLOCK)
        return chunk

    def _padded(self, target: Target) -> int:
        """Sectors written: the image, completed to a block of a DVD, to a whole command on a
        BD-RE, not completed on a BD-R."""
        bd = self._chunk() if target.rewritable else 1
        block = dvd.BLOCK if target.steps is not None else bd
        return -(-self.sectors // block) * block

    def _write(self, target: Target, source: BinaryIO) -> None:
        chunk = self._chunk(target)
        position, end = 0, self._padded(target)
        rate = _Rate(self.clock)
        slowed = False
        at_once = target.steps is not None and target.steps.at_once
        lost = partial(self._image_lost, target)
        # the drive adjusts its laser before the first sector: half a minute without news
        self.report(tr("Le graveur se prépare à écrire…"), self.write_start)
        while position < end:
            if self.stop_requested():
                self._abandon(target)
            count = min(chunk, end - position)
            inside = max(0, min(count, self.sectors - position))
            data = b""
            if inside:
                data = image_sectors(source, inside, position, self._image_changed, lost)
            data += bytes((count - inside) * SECTOR)  # what completes the last block
            lba = target.start + position
            try:
                self._send(lba, data, flush_retry=not at_once)
            except (ScsiError, TransportError) as exc:
                over = target.rewritable and not at_once
                if position == 0 and over:
                    # nothing is lost with a disc written over at will: once more, slower
                    if not slowed and self._slow_down(target):
                        slowed = True
                        _LOG.warning("first write refused (%s): tried again, slower", exc)
                        continue
                    raise self._write_failure(lba, exc) from exc
                if position == 0 and not target.rewritable and self._untouched(target):
                    raise self._refused_start(exc) from exc
                self.written = self.written or position > 0 or not target.rewritable
                raise self._write_failure(lba, exc) from exc
            self.written = True
            position += count
            self.report(
                self._writing_message(min(position, self.sectors), rate.after(position * SECTOR)),
                self.write_start + self.write_share * position / end,
                force=position == end,
            )

    def _writing_message(self, position: int, rate: float) -> str:
        done = tr("Gravure : {done} sur {total}").format(
            done=format_size(position * SECTOR, 2), total=format_size(self.size, 2)
        )
        if rate < _SLOWEST_SHOWN:
            return done
        speed = format_speed(rate / 1000, self.kind)
        text = tr("{progress} ({speed})").format(progress=done, speed=speed)
        remaining = (self.sectors - position) * SECTOR / rate
        if remaining >= 90:
            text = tr("{progress} — reste environ {minutes} min").format(
                progress=text, minutes=round(remaining / 60)
            )
        return text

    def _send(self, lba: int, data: bytes, *, flush_retry: bool = True) -> None:
        """One write; a drive that lost the thread of the commands is flushed and asked again —
        not while it writes a disc in one go, which a flush closes."""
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
                if flush_retry and exc.sense.is_(ILLEGAL_REQUEST, 0x2C, 0x00) and retries < 3:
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
        if self.reserved and not self.rewritable:  # a DVD-R: its track stays reserved
            return BurnError(self._with_fate(failure), written=False)
        if not self.kind.startswith("BD"):
            said = tr(
                "{failure} Rien d'autre n'a été écrit, et le graveur dit le disque encore "
                "vierge ; si un nouvel essai échoue aussi, prenez un disque neuf."
            )
            return BurnError(said.format(failure=failure), written=False)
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
            written=self.written,
            rewritable=target.rewritable,
            formatted=self.formatted,
            erased=self.erased,
            reserved=self.reserved,
        )

    def _leave(self, target: Target) -> None:
        """What was written goes to the disc as it can: a BD-R or a DVD+R is closed, never
        completed; a disc written over, or written in one go, is only flushed, and the
        background format of a DVD+RW stopped."""
        steps = target.steps
        if not target.rewritable and not (steps is not None and steps.at_once):
            self._end_session(target, CloseFunction.SESSION, told=False)
            return
        self.closing = True
        self.mmc.synchronize_cache()
        self.mmc.wait_until_ready()
        if steps is not None and steps.stop_format:
            self.mmc.close(CloseFunction.SESSION)
            self.mmc.wait_until_ready()

    # ------------------------------------------------------------------ closing
    def _flush(self, message: str = "") -> None:
        """What the drive still holds goes to the disc: all that a disc written over asks."""
        message = message or tr("Fin de l'écriture…")
        self.report(message, self._written_at)
        self.closing = True

        def flushing(progress: float | None) -> None:
            if progress is not None:
                self.report(message, self._written_at + self.close_share * progress)

        self.mmc.synchronize_cache()
        self.mmc.wait_until_ready(progress=flushing)

    def _close(self, target: Target) -> None:
        self.report(tr("Fermeture du disque…"), self._written_at)
        functions = target.steps.finalize if target.steps else (CloseFunction.FINALIZE,)
        if not self.finalize:
            functions = (CloseFunction.SESSION,)
        try:
            self.closed = self._end_session(target, *functions)
        except ScsiError as exc:
            _LOG.error("closing: %s", exc)
            raise BurnError(
                tr(
                    "Le disque n'a pas pu être fermé : {detail}. Il est sans doute inutilisable."
                ).format(detail=exc),
                written=True,
            ) from exc

    def _finish_dvd(self, target: Target, steps: dvd.Steps) -> None:
        """Closes a DVD once it is written."""
        if steps.finalize:  # DVD+R
            self._close(target)
        elif steps.at_once:  # DVD-R, DVD-RW: the drive closes the disc once it is flushed
            self._flush(tr("Fermeture du disque…"))
            self.closed = self._recorded(CloseFunction.FINALIZE)
        else:  # DVD+RW
            self._flush()
            self.closed = self._stop_format()

    def _stop_format(self) -> bool:
        """Stops the background format of a DVD+RW and writes its lead-out, for other drives to
        read it; ``False``: the drive did not."""
        try:
            self.mmc.close(CloseFunction.SESSION)
            self.mmc.wait_until_ready()
            return self.mmc.disc_information().background_format != 2
        except ScsiError as exc:
            _LOG.warning("stopping the format: %s", exc)
            return False

    def _end_session(self, target: Target, *functions: CloseFunction, told: bool = True) -> bool:
        """Flushes the drive, closes the track, then the session or the disc, with the first of
        ``functions`` that the drive takes.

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
        ways = list(functions)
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
                self._close_as(ways)
            except ScsiError as exc:
                if attempt == 1:
                    raise
                _LOG.info("closing again: %s", exc)
            if self._recorded(ways[0]):
                return True
            if attempt == 1:
                # a drive that says "done" and did nothing: seen at a top speed; slower, it does
                _LOG.warning("the drive did not record the closing: asked again, slower")
                self._slow_down(target)
        _LOG.error("the drive did not record the closing of the disc")
        return False

    def _close_as(self, ways: list[CloseFunction]) -> None:
        """Closes in the first of ``ways`` that the drive takes; those that it refuses are
        forgotten."""
        while True:
            try:
                self.mmc.close(ways[0])
                self.mmc.wait_until_ready()
                return
            except ScsiError as exc:
                if len(ways) == 1 or not exc.sense.is_(ILLEGAL_REQUEST, 0x24, 0x00):
                    raise
                _LOG.info("closing (function %d): %s; asked another way", ways[0], exc)
                del ways[0]

    def _careful_speed(self, target: Target) -> None:
        """Before the closing, a drive that wrote fast is brought back to the careful speed:
        what closes a disc is a few blocks, and they must not be missed."""
        if not target.speeds:
            return
        careful = automatic_speed([speed.kbps for speed in target.speeds], self.kind)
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
        if function in (CloseFunction.FINALIZE, CloseFunction.FINALIZE_30MM):
            return information.status is DiscStatus.COMPLETE
        return information.last_session is SessionState.EMPTY

    # ------------------------------------------------------------------ checking
    def _verify(self, target: Target, source: BinaryIO) -> None:
        compare_with_image(
            self.mmc,
            source,
            start=target.start,
            sectors=self.sectors,
            size=self.size,
            chunk=self._chunk(),
            base=self._written_at + self.close_share,
            reporter=self.reporter,
            policy=Policy(
                written=True,
                cancelled=lambda: BurnCancelled(
                    written=True, complete=True, rewritable=self.rewritable
                ),
                uncompared=self._uncompared,
                unread=self._unread,
                remedies=(
                    Remedy(self._respin),
                    Remedy(self._reload, useless_after_medium_error=True),
                ),
            ),
        )

    def _unread(self, error: ScsiError) -> BurnError:
        """The disc is written and closed, and the drive does not read it: it was not checked."""
        _LOG.error("the burned disc was not read again: %s", error)
        return BurnError(
            tr(
                "Le disque est gravé, mais le graveur ne le relit pas tant qu'il n'a pas été "
                "rechargé ({detail}) : il n'a pas été vérifié. Sortez-le, remettez-le, puis "
                "contrôlez-le avec « Vérifier un disque » (fenêtre de gravure) ou « bdstyler-cli "
                "burn IMAGE --verify-only » avant de vous y fier."
            ).format(detail=error),
            written=True,
        )

    def _respin(self) -> bool:
        """Stops and starts the disc: the drive reads its structure again."""
        _LOG.info("the drive starts the disc again")
        with contextlib.suppress(ScsiError):
            self.mmc.run(bytes([0x1B, 0, 0, 0, 0x00, 0]), timeout=60.0, patience=10.0)
            self.mmc.run(bytes([0x1B, 0, 0, 0, 0x01, 0]), timeout=60.0, patience=10.0)
            self.mmc.wait_until_ready(LOAD_PATIENCE)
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
        return eject_tray(self.mmc)

    # ------------------------------------------------------------------ the image
    def _image_changed(self, sector: int) -> BurnError:
        """The image is shorter than it was when the burn began."""
        return BurnError(
            self._with_fate(
                tr(
                    "L'image a changé pendant la gravure : elle s'arrête au secteur {sector}."
                ).format(sector=sector)
            ),
            written=self.written,
        )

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
        return BurnError(self._with_fate(no_longer_read(sector, error)), written=self.written)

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
            raise unavailable(drive, exc) from exc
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
            raise unavailable(drive, exc) from exc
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

    def verify(
        self,
        image: Path,
        drive: Drive,
        context: TaskContext | None = None,
        *,
        eject: bool = False,
    ) -> VerifyReport:
        transport = self._opened(drive)
        try:
            return readback.verify(transport, image, drive, context, eject=eject)
        finally:
            transport.close()
